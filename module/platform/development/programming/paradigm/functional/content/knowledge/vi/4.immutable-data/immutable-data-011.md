# Ống kính dữ liệu (lens) và quy tắc truy xuất–cập nhật

Dữ liệu bất biến (*immutable data*) giúp ta suy luận về chương trình: một giá trị đã tạo không bị sửa từ phía sau, các hàm nhận cùng đầu vào có thể cho cùng kết quả và những phép biến đổi dễ thử nghiệm độc lập. Nhưng nó đem lại một câu hỏi rất thực tế: **nếu không sửa object tại chỗ, làm thế nào thay một trường nằm sâu trong một cấu trúc lồng nhiều tầng mà vẫn giữ mọi trường khác?**

Giả sử có cấu trúc:

```text
Order
  ├── orderId
  └── customer
       ├── customerId
       └── address
            ├── street
            └── city
```

Muốn đổi `city` cho một `Order` bất biến, ta phải tạo lại những object nằm trên đường từ gốc đến trường đích. Cách thủ công có thể dài:

```java
Order updated = order.withCustomer(
    order.customer().withAddress(
        order.customer().address().withCity("Đà Nẵng")
    )
);
```

Cú pháp này vẫn đúng, nhưng nếu ứng dụng có nhiều vị trí dữ liệu sâu, việc lặp code copy dễ gây nhầm trường hoặc khó hợp thành. **Lens** (có thể gọi là *ống kính dữ liệu*) là một abstraction cho **cặp thao tác đọc và cập nhật một phần của cấu trúc**, với ba quy luật bảo đảm rằng việc nhìn và cập nhật không tạo bất ngờ.

```text
Lens<S, A>

S = toàn bộ cấu trúc
A = phần tử/trường đang tập trung vào

get : S -> A
set : (S, A) -> S
```

Lens hỗ trợ **chọn trọng tâm (*focus*)** trong dữ liệu và nối nhiều trọng tâm để đi sâu hơn. Một lens đúng luật không trực tiếp sửa giá trị nguồn: `set` trả về **cấu trúc mới** có phần được cập nhật.

Bài thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**. Nội dung liên hệ với **pure function, bất biến, hàm bậc cao, hợp thành, suy luận đẳng thức và tác dụng phụ**; đồng thời phân biệt lens với *partial lens*, prism và traversal để người học biết **khi nào không được dùng lens toàn phần**.

**Phạm vi kỹ thuật:** các chương trình chạy độc lập minh họa bằng Java 8+, không cần thư viện FP bên ngoài. Java không có lens chuẩn trong thư viện `java.util`; ta sẽ tự cài một phiên bản tối thiểu để hiểu nguyên lý. Với Java 16+, `record` có thể rút ngắn phần mô tả value object nhưng không tự tạo lens hay bất biến sâu. Những ví dụ dùng `User`, `Address`, `Order` là model của bài, không phải API chuẩn của JDK.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **lens là phép chọn và cập nhật một phần dữ liệu có cấu trúc**, không phải chỉ một getter/setter bất kỳ.
2. Phân biệt `get : S -> A`, `set : (S,A) -> S` và `modify : (S,(A -> A)) -> S`.
3. Phát biểu và kiểm tra ba quy luật **Get–Put, Put–Get, Put–Put**.
4. Hiểu vì sao **tương đương theo giá trị** thường phù hợp hơn so sánh reference `==` khi kiểm tra lens.
5. Nhận diện lens sai luật do cập nhật nhầm field, tự chuẩn hóa/truncate giá trị, thay nhiều trường khác, mutation hoặc getter/setter không đối xứng.
6. Tạo một `Lens<S,A>` nhỏ trong Java 8, rồi dùng `andThen` để tạo lens sâu từ các lens con.
7. Cập nhật trường lồng ở nhiều cấp mà không tự viết lại cây constructor ở mỗi call site.
8. So sánh lens với `withX`, copy constructor, Java records, persistent data structures và `Optional`.
9. Phân biệt **lens toàn phần** với truy cập có thể thiếu, dựa trên điều kiện hoặc trên nhiều phần tử (*prism*, *optional optic*, *traversal*).
10. Viết kiểm thử ví dụ và kiểm thử tính chất để phát hiện một implementation lens phá các luật.
11. Đánh giá chi phí copy dọc đường cập nhật, *structural sharing*, vòng đời reference và vấn đề identity.
12. Thiết kế ranh giới an toàn khi cập nhật state trong hệ thống có concurrency, validation, I/O hoặc giao dịch.

## 1. Tình huống gốc: thay trường sâu của object bất biến

Với dữ liệu mutable, một lệnh trực tiếp có thể là:

```java
order.getCustomer().getAddress().setCity("Đà Nẵng");
```

Nhưng lệnh ấy làm thay đổi object được **các nơi khác tham chiếu**:

```java
Order alias = order;

// Cả alias và order có thể nhìn thấy thành phố mới
// nếu chúng cùng đi tới Address mutable.
```

Điều này làm suy luận trở nên khó hơn: kết quả một hàm khác có thể phụ thuộc vào việc ai đã sửa object khi nào.

Trong mô hình bất biến:

```java
Order original = ...;
Order updated = ...; // Sinh từ original.
```

Sau cập nhật:

```text
original.customer.address.city = "Hà Nội"
updated.customer.address.city  = "Đà Nẵng"
```

Hai phiên bản là **hai giá trị khác nhau**, và **bản gốc không bị thay đổi**.

### Vấn đề của cập nhật lồng thủ công

Nếu một nơi muốn đổi `city`, một nơi đổi `street`, và một nơi đọc chỉ `city`, chúng phải biết những constructor/`with...` nằm giữa:

```java
Order moved = order.withCustomer(
    order.customer().withAddress(
        order.customer().address().withCity("Đà Nẵng")
    )
);
```

Lens đóng gói **đường đi tập trung**:

```java
Order moved = ORDER_CITY.set(order, "Đà Nẵng");
```

Đây là **ý tưởng sử dụng**, còn `ORDER_CITY` sẽ được xây từ các lens con ở chương trình đầy đủ.

## 2. Lens là gì theo kiểu dữ liệu?

Một lens từ cấu trúc `S` tới thành phần `A` có hai phép:

\[
get : S \rightarrow A
\]

\[
set : S \times A \rightarrow S
\]

Để nhấn mạnh rằng `set` **không sửa nguồn mà trả một `S` mới**, ta viết:

```text
get(source)                -> focus
set(source, newFocusValue) -> updatedSource
```

Một phép cập nhật dựa trên hàm có thể được **suy ra từ get/set**:

\[
modify(s,f) = set(s,f(get(s)))
\]

Tương đương với API:

```java
S modify(S source, UnaryOperator<A> change);
```

**Chú ý:** `modify` không phải phép thứ ba độc lập bắt buộc của lens cơ bản; nó có thể được định nghĩa bằng hai phép `get` và `set`.

### Lens không phải một con trỏ trỏ vào object

Một lens không cần lưu địa chỉ bộ nhớ của trường. Nó lưu **hành vi đọc và tái dựng**: từ một `S`, biết cách lấy `A`, và biết cách tạo một `S` cập nhật khi có `A` mới.

Điều đó giúp một lens được dùng lại cho nhiều bản thể của cùng kiểu `S`. Trong ví dụ cụ thể `CITY : Lens<Address,String>`, phép đọc trả `String`, không phải `Address`:

```java
String a = CITY.get(addressA);
String b = CITY.get(addressB);
```

Ta phân biệt **kiểu gốc** với **kiểu focus** để tránh hiểu lens như “công cụ sao chép một object cùng loại”.

## 3. Getter/setter thông thường chưa đủ để thành lens

JavaBean có thể có:

```java
String getCity();
void setCity(String city);
```

Cặp này **có vẻ** tương tự `get` và `set`, nhưng setter JavaBean sửa chính object, trả `void`; nó không mang hợp đồng **bất biến và các quy luật** cần thiết cho lens trong mô hình giá trị của bài.

Một lens được kỳ vọng:

```java
String city = lens.get(address);

Address updated = lens.set(address, "Huế");
```

với `address` không bị mutate.

**Lưu ý thuật ngữ:** trong một số lý thuyết, lens có những biến thể bidirectional transformation/partial và cả dạng mutable. Bài sử dụng **well-behaved immutable (monomorphic) lens**, là cách dùng phổ biến trong FP để cập nhật dữ liệu có cấu trúc.

### Monomorphic nghĩa là gì?

Ở đây:

```text
Lens<S,A>
set : (S,A) -> S
```

Không thay kiểu của nguồn/focus sau cập nhật. Những lens tổng quát hơn có thể thay kiểu:

```text
Lens<S,T,A,B>
get : S -> A
set : (S,B) -> T
```

Đó là *polymorphic lens*. Ta chưa cần nó để giải thích ba luật cơ bản và cập nhật một bản ghi Java bất biến.

## 4. Quy luật Get–Put: đọc rồi ghi lại không thay gì

Công thức:

\[
set(s,get(s)) \simeq s
\]

Nghĩa là **đọc focus hiện tại, ghi lại chính focus ấy** thì giá trị cấu trúc không đổi.

Ví dụ với `Address("Phố A", "Hà Nội")`:

```java
Address after = CITY.set(
    address,
    CITY.get(address)
);

// after.equals(address) phải là true.
```

Một implementation không tuân luật:

```java
// Getter trả city như bình thường.
// Setter vừa đổi city vừa xóa street.
Address badSet(Address source, String city) {
    return new Address("", city);
}
```

Ngay cả khi ghi lại city cũ, `street` vẫn bị xóa. **Get–Put bị phá**: setter đã sửa những thông tin không thuộc focus.

**Tác dụng của luật:** phát hiện những thao tác setter có tác dụng phụ về **nội dung các trường khác** khi caller không chủ đích thay đổi chúng.

### Không bắt buộc cùng reference

Một setter có thể tạo object mới dù focus không đổi. Get–Put thường so theo **giá trị có ý nghĩa**, ví dụ `equals`, không bắt buộc:

```java
after == address
```

phải là `true`. Nếu API của hệ thống có hợp đồng quan sát reference identity, chuyện thay reference cần được đánh giá riêng; **luật lens dựa trên một quan hệ tương đương đã chọn**, thường là value equality.

## 5. Quy luật Put–Get: ghi gì thì đọc lại được đúng đó

Công thức:

\[
get(set(s,a)) \simeq a
\]

Nghĩa là sau khi **ghi giá trị focus `a`**, đọc focus từ cấu trúc mới phải trả lại **giá trị tương đương `a`**.

Ví dụ:

```java
Address moved = CITY.set(address, "Đà Nẵng");

String actual = CITY.get(moved);

// actual.equals("Đà Nẵng") phải là true.
```

Một setter sai:

```java
Address badSet(Address source, String city) {
    return new Address(
        source.street(),
        city.trim().toUpperCase()
    );
}
```

Với input `"Đà Nẵng"`, nếu getter trả `"ĐÀ NẴNG"`, kết quả đọc lại **khác focus đã ghi** theo `String.equals`. Put–Get bị phá nếu miền `String` cho phép mọi chuỗi và không có chuẩn tương đương đặc biệt.

### Không phải cứ chuẩn hóa là “xấu”

Chuẩn hóa là quy tắc nghiệp vụ hữu ích. Nhưng nếu API nói `Lens<Address,String>` chấp nhận **bất kỳ String hợp lệ** rồi âm thầm đổi thành giá trị khác, nó không thỏa Put–Get trong miền ấy.

Hai hướng tốt hơn:

- **Chuẩn hóa trước khi set** bằng hàm riêng có tên, sau đó lens ghi đúng giá trị đã chuẩn hóa.
- Dùng **kiểu `NormalizedCity`** chỉ tạo được qua validation/normalization; lens focus vào kiểu đã giữ invariant đó.

**Lens bảo đảm quy tắc đọc–ghi; validation và chuẩn hóa cần có hợp đồng riêng.**

## 6. Quy luật Put–Put: lần ghi cuối quyết định focus

Công thức:

\[
set(set(s,a_1),a_2) \simeq set(s,a_2)
\]

Nghĩa là **ghi `a₁` rồi ghi `a₂` vào cùng focus** phải tương đương với **chỉ ghi `a₂`**.

Ví dụ:

```java
Address left = CITY.set(
    CITY.set(address, "Huế"),
    "Đà Nẵng"
);

Address right = CITY.set(
    address,
    "Đà Nẵng"
);

// left.equals(right) phải là true.
```

Implementation sai:

```java
Address badSet(Address source, String city) {
    // Giả sử Address có field historyCount.
    return new Address(
        source.street(),
        city,
        source.historyCount() + 1
    );
}
```

Nếu mỗi lần ghi city làm tăng `historyCount`, ghi hai lần tạo giá trị khác ghi một lần. **Put–Put bị phá** nếu `historyCount` thuộc trạng thái có ý nghĩa của `Address`.

### Khi cần lưu lịch sử thay đổi

Một use case audit thực sự có thể muốn ghi lại **mọi lần update**. Khi ấy hành động “ghi city và thêm event” là **phép chuyển trạng thái có hiệu ứng**, không nên giả làm lens set thuần chỉ thay focus. Có thể tách:

```text
newAddress = CITY.set(oldAddress, city)
event      = CityChanged(oldCity, city)
```

và giao việc lưu event cho tầng điều phối. Cách tách này giữ lens lawful, đồng thời audit vẫn được mô hình hóa rõ.

## 7. Ba quy luật đặt cạnh nhau

| Quy luật | Công thức | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Get–Put** | `set(s, get(s)) ≃ s` | Ghi lại giá trị cũ có vô tình sửa thứ khác không? |
| **Put–Get** | `get(set(s,a)) ≃ a` | Sau khi ghi focus, đọc lại có đúng giá trị đã ghi không? |
| **Put–Put** | `set(set(s,a),b) ≃ set(s,b)` | Lần ghi trước có để lại ảnh hưởng ngoài focus không? |

Cùng một hình ảnh:

```mermaid
flowchart LR
    S["Source S"] -->|get| A["Focus A ban đầu"]
    V["Giá trị focus mới a"] -->|ghi vào S| S2["Source S mới"]
    S -->|set với a| S2
    S2 -->|get| A2["Focus đọc lại"]
    A2 -->|Put–Get: bằng a| V
```

Ba luật là **cam kết đồng bộ giữa phép đọc và phép ghi**, không phải kiểm tra xem code có ít dòng hay không.

### Phát biểu chính xác về miền

Với một lens toàn phần, các luật được hiểu trên **mọi nguồn hợp lệ `s` và mọi focus hợp lệ `a`**. Nếu `set` có thể từ chối một focus được kiểu `A` cho phép hoặc throw do giá trị ấy, lens có thể chỉ hợp lệ trên **miền hẹp hơn**, và cần định nghĩa miền/kiểu rõ.

Đây là lý do không nên gọi một setter validate từng trường “lens toàn phần” khi không chứng minh các luật trên miền đã hứa.

## 8. Suy ra tính chất của `modify`

Vì:

\[
modify(s,f) = set(s,f(get(s)))
\]

nên nếu lens thỏa Get–Put:

\[
modify(s,id) \simeq s
\]

với `id(a)=a`.

Ví dụ:

```java
Address unchanged = CITY.modify(
    address,
    city -> city
);

// unchanged.equals(address)
```

Nếu ta thực hiện hai phép thay đổi liên tiếp:

```java
Address twoSteps = CITY.modify(
    CITY.modify(address, f),
    g
);
```

thì với các hàm thuần hợp lệ, quy luật Put–Get và Put–Put cho phép suy luận:

\[
modify(modify(s,f),g)
\simeq modify(s,g\circ f)
\]

Nghĩa là:

```text
Cập nhật focus bằng f, rồi g
    tương đương
Cập nhật focus một lần bằng (g ∘ f).
```

**Lưu ý:** không được đảo `g` và `f`. Hợp thành có **thứ tự**; `g(f(a))` không nói chung bằng `f(g(a))`.

### Khi callback có side effect

Nếu `f` hoặc `g` ghi log, tăng counter hoặc đọc clock, việc gộp/sắp xếp lại lời gọi **có thể thay đổi hành vi quan sát**. Những đẳng thức trong mục này được hiểu với **hàm hợp lệ, không có hiệu ứng ngoài và giá trị dữ liệu ổn định**.

## 9. Từ `withX` thủ công tới một lens có tên

Trong Java 8, một cách đơn giản để xây value object bất biến là có các field `private final`, constructor kiểm tra input và các phương thức `withX` trả object mới:

```java
final class Address {
    private final String street;
    private final String city;

    Address(String street, String city) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
    }

    String street() {
        return street;
    }

    String city() {
        return city;
    }

    Address withCity(String newCity) {
        return new Address(street, newCity);
    }

    Address withStreet(String newStreet) {
        return new Address(newStreet, city);
    }
}
```

Với các import Java 8 cần thiết (`java.util.Objects`), code này mô tả hai phương thức cập nhật kiểu giá trị. Nếu muốn dùng `equals` để kiểm tra luật, class còn cần triển khai **value equality**; chương trình đầy đủ sau đây sẽ bổ sung.

Một lens focus vào `city` có thể hình dung:

```java
Lens<Address, String> cityLens = Lens.of(
    Address::city,
    Address::withCity
);
```

Hai method reference lần lượt có hình dạng:

```text
Address::city     : Address -> String
Address::withCity : (Address, String) -> Address
```

Đó là sự khác biệt với JavaBean setter `void`: `withCity` trả **một `Address`**, để các lens ngoài có thể nhận giá trị cập nhật và dựng lại `Order`.

### Khi `withX` đã đủ, có cần Lens không?

Không bắt buộc. Một cấu trúc phẳng với hai field và vài nơi cập nhật thường đọc rõ hơn bằng `person.withName(name)`. Lens hữu ích hơn khi:

- Truy cập/cập nhật **các trường lồng nhiều tầng** thường xuyên.
- Muốn truyền **đường truy cập** như một giá trị/hàm bậc cao.
- Muốn tái sử dụng thao tác đọc, cập nhật, kiểm thử luật.
- Muốn hợp thành những đường đi không cần biết mọi constructor ở call site.

**Không biến Lens thành yêu cầu cú pháp cho mọi field**; giá trị thiết kế phụ thuộc mức độ lồng, số trường, số call site và khả năng đọc của đội ngũ.

## 10. Tự cài `Lens<S,A>` tối thiểu trong Java 8

Dùng `Function<S,A>` và `BiFunction<S,A,S>`:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.UnaryOperator;

public final class Lens<S, A> {
    private final Function<S, A> getter;
    private final BiFunction<S, A, S> setter;

    private Lens(
        Function<S, A> getter,
        BiFunction<S, A, S> setter
    ) {
        this.getter = Objects.requireNonNull(getter);
        this.setter = Objects.requireNonNull(setter);
    }

    public static <S, A> Lens<S, A> of(
        Function<S, A> getter,
        BiFunction<S, A, S> setter
    ) {
        return new Lens<>(getter, setter);
    }

    public A get(S source) {
        return getter.apply(source);
    }

    public S set(S source, A value) {
        return setter.apply(source, value);
    }

    public S modify(S source, UnaryOperator<A> f) {
        Objects.requireNonNull(f);
        return set(source, f.apply(get(source)));
    }

    public <B> Lens<S, B> andThen(Lens<A, B> inner) {
        Objects.requireNonNull(inner);
        return Lens.of(
            source -> inner.get(this.get(source)),
            (source, newPart) ->
                this.set(
                    source,
                    inner.set(this.get(source), newPart)
                )
        );
    }
}
```

Lưu ý: đây là **một file độc lập `Lens.java`** có `public class Lens`; chương trình một-file thực hành ở mục sau sẽ sử dụng bản `static final class Lens` tương đương, để người học không phải quản lý hai file khi chạy thử.

### API chỉ mô tả, chưa tự chứng minh các luật

`Lens.of(getter, setter)` có thể nhận cả getter/setter **sai luật**. Java type system trong ví dụ không kiểm chứng được Get–Put, Put–Get và Put–Put tại thời điểm biên dịch. Trách nhiệm của lập trình viên là **thiết kế cặp hàm đúng** và **kiểm thử trên nhiều giá trị**.

Tương tự, `Lens` không tự chuyển `null` thành lỗi có kiểu. Các method của source/focus có thể yêu cầu không null, và callback `modify` có thể ném exception; khi đó cần **nêu miền hợp lệ** cho các luật.

## 11. Hợp thành hai lens để đi sâu hơn

Giả sử:

```text
Lens<Customer, Address> CUSTOMER_ADDRESS
Lens<Address, String> ADDRESS_CITY
```

Ta ghép được:

```text
Lens<Customer, String> CUSTOMER_CITY
```

Ở dạng kiểu:

\[
Lens<S,A> \circ Lens<A,B> \longrightarrow Lens<S,B>
\]

Trong Java:

```java
Lens<Customer, String> CUSTOMER_CITY =
    CUSTOMER_ADDRESS.andThen(ADDRESS_CITY);
```

Getter của lens tổng hợp:

\[
get_{S,B}(s) = get_{A,B}(get_{S,A}(s))
\]

Setter của lens tổng hợp:

\[
set_{S,B}(s,b) =
set_{S,A}(s,\ set_{A,B}(get_{S,A}(s),b))
\]

Nói theo các bước:

1. Lấy phần `A` từ `S`.
2. Cập nhật phần `B` bên trong `A`, thu `A'`.
3. Dựng lại `S'` bằng cách đặt `A'` vào `S`.

**Không sửa `S` hoặc `A` tại chỗ**. Kết quả từ mỗi setter được truyền cho setter của lớp ngoài.

### Chuỗi ba cấp

Cho:

```text
Lens<Order, Customer> ORDER_CUSTOMER
Lens<Customer, Address> CUSTOMER_ADDRESS
Lens<Address, String> ADDRESS_CITY
```

Ta có:

```java
Lens<Order, String> ORDER_CITY =
    ORDER_CUSTOMER
        .andThen(CUSTOMER_ADDRESS)
        .andThen(ADDRESS_CITY);
```

Dùng:

```java
String oldCity = ORDER_CITY.get(order);

Order relocated = ORDER_CITY.set(
    order,
    "Đà Nẵng"
);

Order standardized = ORDER_CITY.modify(
    relocated,
    city -> city.trim()
);
```

Những snippet này giả định các value object và lens đã định nghĩa; chương trình đầy đủ sẽ chứng minh cách ghép thực tế.

## 12. Vì sao lens hợp thành vẫn giữ luật?

Ta xét hai lens đúng luật:

```text
L1 : Lens<S,A>
L2 : Lens<A,B>
L  = L1.andThen(L2) : Lens<S,B>
```

**Ý tưởng kiểm chứng Get–Put:**

```text
L.set(s, L.get(s))

= L1.set(s, L2.set(L1.get(s), L2.get(L1.get(s))))

= L1.set(s, L1.get(s))        [Get–Put của L2]

= s                            [Get–Put của L1]
```

**Ý tưởng kiểm chứng Put–Get:**

```text
L.get(L.set(s,b))

= L2.get(
    L1.get(
      L1.set(s, L2.set(L1.get(s), b))
    )
  )

= L2.get(L2.set(L1.get(s),b)) [Put–Get của L1]

= b                           [Put–Get của L2]
```

**Ý tưởng Put–Put:** khi ghi `b1`, rồi `b2`, quy luật Put–Get của lens ngoài bảo đảm bước ghi thứ hai đọc đúng cấu trúc đã cập nhật, trong khi Put–Put của cả hai lens bỏ được ảnh hưởng của `b1`. Vì thế:

\[
L.set(L.set(s,b_1),b_2)
\simeq L.set(s,b_2)
\]

Kết luận: **hợp thành những lens đúng luật tạo một lens đúng luật** trong mô hình giá trị thuần đã chọn.

### Điều kiện của lập luận

- Hai lens thật sự thỏa ba luật trên các giá trị hợp lệ.
- Getter/setter là các phép tính không có hiệu ứng bên ngoài làm sai phép thế.
- Quan hệ tương đương \(\simeq\) nhất quán với những thao tác liên quan.
- Không có vấn đề `null`, object mutable hoặc validation ẩn làm một phép cập nhật không xác định.

**Chỉ đúng kiểu generic không đủ chứng minh hợp thành đúng luật** nếu một lens thành phần vốn đã sai.

## 13. Lens lồng nhiều tầng không cần sửa các trường không liên quan

Một đường cập nhật:

```text
Order.customer.address.city
```

chỉ cần thay `city` và dựng lại những object trên đường từ `Order` tới `city`. Các trường:

```text
Order.orderId
Customer.customerId
Address.street
```

phải giữ nguyên về giá trị.

Ví dụ logic mong đợi:

```java
Order after = ORDER_CITY.set(before, "Huế");

assert before.orderId().equals(after.orderId());
assert before.customer().customerId()
    .equals(after.customer().customerId());
assert before.customer().address().street()
    .equals(after.customer().address().street());
```

Nếu setter ở một cấp **xóa `orderId` hoặc thay `street`**, có thể phá Get–Put/Put–Put hoặc các bất biến nghiệp vụ khác. Trong Java, **các luật lens không tự mô tả mọi quy tắc miền**; chúng bảo vệ quan hệ giữa getter và setter theo focus, còn class value object vẫn cần constructor giữ invariant.

### Lens chỉ lưu đường đi, không lưu một object cụ thể

`ORDER_CITY` có thể được định nghĩa một lần là hằng:

```java
static final Lens<Order, String> ORDER_CITY = ...;
```

Sau đó dùng với nhiều `Order`:

```java
Order a2 = ORDER_CITY.set(orderA, "Huế");
Order b2 = ORDER_CITY.set(orderB, "Đà Nẵng");
```

Lens không phải “cache city của `orderA`”; nó là **quy tắc đọc và dựng lại** áp dụng được cho mọi giá trị `Order` hợp lệ.

## 14. Sự khác nhau giữa `get`, `set`, `modify`, `withX`

| Thao tác | Chữ ký dạng khái niệm | Khi nào dùng? |
| --- | --- | --- |
| `get` | `S -> A` | Chỉ đọc focus |
| `set` | `(S,A) -> S` | Có sẵn giá trị focus mới |
| `modify` | `(S,(A->A)) -> S` | Muốn cập nhật dựa trên focus cũ |
| `withX` | `(S,X) -> S` hoặc method trên S | Cập nhật trực tiếp một field đã biết |
| `copy` | `S -> S` | Tạo bản sao toàn phần theo chính sách |
| `map` của collection | `(F<A>,A->B) -> F<B>` | Biến đổi các phần tử có cùng vai trò |
| `Optional.map` | `Optional<A> -> Optional<B>` | Biến đổi khi có giá trị |

Một ví dụ `modify`:

```java
Order refreshed = ORDER_CITY.modify(
    order,
    city -> city.trim().replace("  ", " ")
);
```

Điểm quan trọng: `modify` chỉ sửa **focus**. Nếu cần thay đồng thời nhiều field để giữ một bất biến chéo, một domain method có tên như `rescheduleDelivery(...)` có thể phù hợp hơn ghép vài lens set rời rạc.

## 15. Chương trình Java 8 hoàn chỉnh: `LensLawDemo.java`

Chương trình dưới đây là một lab độc lập, có đủ import và mọi kiểu cần thiết. Nó cung cấp:

- `Lens<S,A>` với `get`, `set`, `modify`, `andThen`.
- Ba value object `Address`, `Customer`, `Order` với `private final` fields.
- `equals`/`hashCode` theo giá trị và những method `withX` tạo bản mới.
- Lens đọc/cập nhật ở ba cấp và lens thành phố của đơn hàng.
- Kiểm tra ba luật trên lens đơn và lens hợp thành.
- Kiểm tra bản gốc không bị sửa, và các field không liên quan giữ nguyên.
- Một ví dụ **lens sai luật** được nhận ra bằng đối chiếu giá trị.
- Nhiều ca được sinh bằng `Random` có seed cố định để mở rộng miền thử.

Lưu thành `LensLawDemo.java` rồi chạy với JDK 8+:

```text
javac LensLawDemo.java
java LensLawDemo
```

```java
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.UnaryOperator;

public final class LensLawDemo {

    // Lens monomorphic: đọc A từ S, ghi A để dựng S mới.
    static final class Lens<S, A> {
        private final Function<S, A> getter;
        private final BiFunction<S, A, S> setter;

        private Lens(
            Function<S, A> getter,
            BiFunction<S, A, S> setter
        ) {
            this.getter = Objects.requireNonNull(
                getter, "getter"
            );
            this.setter = Objects.requireNonNull(
                setter, "setter"
            );
        }

        static <S, A> Lens<S, A> of(
            Function<S, A> getter,
            BiFunction<S, A, S> setter
        ) {
            return new Lens<>(getter, setter);
        }

        A get(S source) {
            return getter.apply(source);
        }

        S set(S source, A focus) {
            return setter.apply(source, focus);
        }

        S modify(
            S source,
            UnaryOperator<A> transform
        ) {
            Objects.requireNonNull(
                transform, "transform"
            );
            return set(
                source,
                transform.apply(get(source))
            );
        }

        <B> Lens<S, B> andThen(Lens<A, B> inner) {
            Objects.requireNonNull(inner, "inner");

            return Lens.of(
                source ->
                    inner.get(this.get(source)),

                (source, newPart) ->
                    this.set(
                        source,
                        inner.set(
                            this.get(source),
                            newPart
                        )
                    )
            );
        }
    }

    static final class Address {
        private final String street;
        private final String city;

        Address(String street, String city) {
            this.street = Objects.requireNonNull(
                street, "street"
            );
            this.city = Objects.requireNonNull(
                city, "city"
            );
        }

        String street() {
            return street;
        }

        String city() {
            return city;
        }

        Address withStreet(String newStreet) {
            return new Address(newStreet, city);
        }

        Address withCity(String newCity) {
            return new Address(street, newCity);
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Address)) return false;

            Address that = (Address) obj;

            return street.equals(that.street)
                && city.equals(that.city);
        }

        @Override
        public int hashCode() {
            return Objects.hash(street, city);
        }

        @Override
        public String toString() {
            return "Address{street=" + street
                + ", city=" + city + "}";
        }
    }

    static final class Customer {
        private final String customerId;
        private final Address address;

        Customer(
            String customerId,
            Address address
        ) {
            this.customerId = Objects.requireNonNull(
                customerId, "customerId"
            );
            this.address = Objects.requireNonNull(
                address, "address"
            );
        }

        String customerId() {
            return customerId;
        }

        Address address() {
            return address;
        }

        Customer withAddress(Address value) {
            return new Customer(customerId, value);
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Customer)) return false;

            Customer that = (Customer) obj;

            return customerId.equals(that.customerId)
                && address.equals(that.address);
        }

        @Override
        public int hashCode() {
            return Objects.hash(customerId, address);
        }

        @Override
        public String toString() {
            return "Customer{id=" + customerId
                + ", address=" + address + "}";
        }
    }

    static final class Order {
        private final String orderId;
        private final Customer customer;
        private final long totalCents;

        Order(
            String orderId,
            Customer customer,
            long totalCents
        ) {
            this.orderId = Objects.requireNonNull(
                orderId, "orderId"
            );
            this.customer = Objects.requireNonNull(
                customer, "customer"
            );
            this.totalCents = totalCents;
        }

        String orderId() {
            return orderId;
        }

        Customer customer() {
            return customer;
        }

        long totalCents() {
            return totalCents;
        }

        Order withCustomer(Customer value) {
            return new Order(
                orderId, value, totalCents
            );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Order)) return false;

            Order that = (Order) obj;

            return totalCents == that.totalCents
                && orderId.equals(that.orderId)
                && customer.equals(that.customer);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                orderId, customer, totalCents
            );
        }

        @Override
        public String toString() {
            return "Order{id=" + orderId
                + ", customer=" + customer
                + ", total=" + totalCents + "}";
        }
    }

    // Lens cho các trường ở từng cấp.
    static final Lens<Address, String> CITY =
        Lens.of(
            Address::city,
            Address::withCity
        );

    static final Lens<Address, String> STREET =
        Lens.of(
            Address::street,
            Address::withStreet
        );

    static final Lens<Customer, Address>
        CUSTOMER_ADDRESS =
            Lens.of(
                Customer::address,
                Customer::withAddress
            );

    static final Lens<Order, Customer>
        ORDER_CUSTOMER =
            Lens.of(
                Order::customer,
                Order::withCustomer
            );

    // Hợp thành để truy cập sâu:
    // Order -> Customer -> Address -> String(city).
    static final Lens<Order, String> ORDER_CITY =
        ORDER_CUSTOMER
            .andThen(CUSTOMER_ADDRESS)
            .andThen(CITY);

    static final Lens<Order, String> ORDER_STREET =
        ORDER_CUSTOMER
            .andThen(CUSTOMER_ADDRESS)
            .andThen(STREET);

    private static void assertEqualsValue(
        Object expected,
        Object actual,
        String message
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                message
                    + "\nexpected=" + expected
                    + "\nactual=" + actual
            );
        }
    }

    // Các luật kiểm tra theo value equality, không theo ==.
    private static <S, A> void checkLaws(
        String name,
        Lens<S, A> lens,
        S source,
        A first,
        A second
    ) {
        // Get–Put
        assertEqualsValue(
            source,
            lens.set(source, lens.get(source)),
            name + " violated Get–Put"
        );

        // Put–Get
        assertEqualsValue(
            first,
            lens.get(lens.set(source, first)),
            name + " violated Put–Get"
        );
        assertEqualsValue(
            second,
            lens.get(lens.set(source, second)),
            name + " violated Put–Get on second value"
        );

        // Put–Put
        assertEqualsValue(
            lens.set(source, second),
            lens.set(
                lens.set(source, first),
                second
            ),
            name + " violated Put–Put"
        );

        // modify(identity) được suy ra từ Get–Put.
        assertEqualsValue(
            source,
            lens.modify(source, value -> value),
            name + " violated modify(identity)"
        );
    }

    private static Address address(
        String street,
        String city
    ) {
        return new Address(street, city);
    }

    public static void main(String[] args) {
        Address home = address(
            "Tràng Tiền", "Hà Nội"
        );
        Customer customer = new Customer(
            "CUS-1", home
        );
        Order original = new Order(
            "ORD-9", customer, 125_000L
        );

        checkLaws(
            "CITY", CITY,
            home,
            "Huế", "Đà Nẵng"
        );

        checkLaws(
            "STREET", STREET,
            home,
            "Phố A", "Phố B"
        );

        checkLaws(
            "CUSTOMER_ADDRESS", CUSTOMER_ADDRESS,
            customer,
            address("Phố A", "Huế"),
            address("Phố B", "Đà Nẵng")
        );

        checkLaws(
            "ORDER_CUSTOMER", ORDER_CUSTOMER,
            original,
            new Customer(
                "CUS-2", address("Phố A", "Huế")
            ),
            new Customer(
                "CUS-3", address("Phố B", "Đà Nẵng")
            )
        );

        checkLaws(
            "ORDER_CITY", ORDER_CITY,
            original,
            "Huế", "Đà Nẵng"
        );

        checkLaws(
            "ORDER_STREET", ORDER_STREET,
            original,
            "Phố A", "Phố B"
        );

        Order moved = ORDER_CITY.set(
            original, "Đà Nẵng"
        );
        Order renamedStreet = ORDER_STREET.modify(
            moved,
            street -> street.toUpperCase(Locale.ROOT)
        );

        assertEqualsValue(
            "Hà Nội",
            ORDER_CITY.get(original),
            "Original must remain unchanged"
        );

        assertEqualsValue(
            "Đà Nẵng",
            ORDER_CITY.get(moved),
            "Updated city is wrong"
        );

        assertEqualsValue(
            "Đà Nẵng",
            ORDER_CITY.get(renamedStreet),
            "Changing street must preserve city"
        );

        assertEqualsValue(
            "ORD-9",
            moved.orderId(),
            "Order ID changed unexpectedly"
        );

        assertEqualsValue(
            Long.valueOf(125_000L),
            Long.valueOf(moved.totalCents()),
            "Order total changed unexpectedly"
        );

        // Kiểm tra trên nhiều giá trị focus khác nhau.
        Random random = new Random(20261207L);

        for (int i = 0; i < 200; i++) {
            String firstCity =
                "City-" + random.nextInt(1_000_000);
            String secondCity =
                "City-" + random.nextInt(1_000_000);

            checkLaws(
                "ORDER_CITY sample " + i,
                ORDER_CITY,
                original,
                firstCity,
                secondCity
            );
        }

        // Một cặp getter/setter sai luật: vô tình xóa street.
        Lens<Address, String> badCity = Lens.of(
            Address::city,
            (source, newCity) ->
                new Address("", newCity)
        );

        boolean detectedBadLens =
            !badCity.set(
                home,
                badCity.get(home)
            ).equals(home);

        if (!detectedBadLens) {
            throw new AssertionError(
                "Bad lens was not detected"
            );
        }

        System.out.println("Original: " + original);
        System.out.println("Moved: " + moved);
        System.out.println(
            "Renamed street: " + renamedStreet
        );
        System.out.println(
            "Lens laws passed: 6 named lenses"
                + " + 200 generated samples"
        );
        System.out.println(
            "Invalid lens detected by Get–Put"
        );
    }
}
```

### Giải thích kết quả

- `ORDER_CITY.get(original)` trả `"Hà Nội"`.
- `ORDER_CITY.set(original, "Đà Nẵng")` tạo một `Order` mới có city đổi nhưng **orderId và totalCents giữ nguyên**.
- `ORDER_STREET.modify` đổi street trên một bản `Order` mới, không sửa city.
- Cùng một `ORDER_CITY` được dùng với nhiều focus string sinh từ seed cố định.
- `checkLaws` dùng `Objects.equals`, nên kiểm tra theo **giá trị `Order`/`Customer`/`Address`**.
- `badCity` minh họa vì sao một cặp getter/setter **đúng kiểu nhưng sai luật** không xứng đáng gọi là well-behaved lens.

**Không khẳng định đây là bằng chứng hình thức.** Bộ test chỉ kiểm tra các trường hợp đã chọn và các mẫu sinh hữu hạn. Khi áp dụng cho kiểu dữ liệu lớn, nên có property-based testing với generator theo miền hợp lệ và *shrinking* phản ví dụ.

### Cần kiểm tra code nào là thuần?

Trong ví dụ này, `get`, `set`, `withX` và `modify` với callback thuần chỉ thao tác trên những value object ổn định. Riêng `main` sử dụng `Random`, in console và ném `AssertionError` để chạy kiểm thử. **Tác dụng phụ của test runner không biến các phép cập nhật giá trị thành phép ghi ngoài**.

## 16. Ba bài kiểm tra luật không thay thế việc kiểm tra invariant

Giả sử `Order` có các invariant nghiệp vụ:

```text
totalCents >= 0
orderId không rỗng
shippingAddress phải hợp lệ theo vùng giao hàng
```

Một lens cập nhật `city` có thể thỏa các phương trình get/set nhưng sau khi cập nhật, đơn hàng **không còn thỏa điều kiện giao được hàng**. Ba luật lens chỉ nói về **tính nhất quán của việc truy xuất và cập nhật focus**, không tự bảo vệ mọi quy tắc nghiệp vụ đa trường.

Một thiết kế có thể cần:

```text
set city (biến đổi cấu trúc thuần)
   ->
validate shipping policy (Result/Validation)
   ->
commit ở boundary nếu hợp lệ
```

Nếu giá trị focus chỉ được phép thuộc một tập thành phố, có thể dùng **kiểu `DeliveryCity` đã được validate** thay vì `String` tổng quát. Khi toàn bộ `DeliveryCity` đều hợp lệ với `Address`, luật Put–Get dễ phát biểu hơn; nếu điều kiện còn phụ thuộc vào `Order` hoặc dịch vụ ngoài, **không thể giải quyết bằng kiểu `DeliveryCity` riêng lẻ**.

### Ràng buộc giữa nhiều trường

Nếu thay `city` bắt buộc phải đồng thời thay `postalCode` theo quy tắc địa chỉ, thì lens chỉ focus vào `city` có thể trở nên không phù hợp:

```text
set(city="Huế")
    -> cập nhật postalCode theo city
```

Vì sửa thêm trường ngoài focus có thể làm hỏng Get–Put/Put–Put hoặc các luật ở những lens khác.

Có thể:

1. Focus vào **cả một `PostalAddress`** như một value object hợp lệ.
2. Dùng **domain method** `changeDeliveryAddress(...)` kiểm tra và trả `Result<Order,Error>`.
3. Cập nhật một **kiểu cấu trúc nhỏ chứa tất cả các field cùng invariant**, thay vì giả vờ chúng độc lập.

**Lens không thay thế thiết kế invariant của miền dữ liệu.**

## 17. Trường hợp `null`: lens toàn phần không tự có cách xử lý

Giả sử:

```java
final class Customer {
    private final Address address; // Có thể null trong dữ liệu cũ.
}
```

Nếu định nghĩa:

```java
Lens<Customer, String> city = Lens.of(
    c -> c.address().city(),
    (c, value) -> c.withAddress(
        c.address().withCity(value)
    )
);
```

thì getter/setter có thể ném `NullPointerException` với customer chưa có địa chỉ. Đây **không phải lens toàn phần trên mọi `Customer` của model** vì không phải source nào cũng có city để đọc.

Đừng “chữa cháy” bằng cách tự sinh một `Address` mặc định khi `get` không thấy dữ liệu, rồi gọi đó là một lens đúng luật. Cần quyết định:

- **Address là bắt buộc:** sửa model/invariant để mọi `Customer` hợp lệ đều có address khác null.
- **Address có thể thiếu:** dùng một optic phù hợp với focus tùy chọn (*optional optic*) hoặc biểu diễn **toàn bộ `Optional<Address>`** là field để lens focus vào `Optional<Address>` như một giá trị nguyên khối.
- **Thiếu address là lỗi dữ liệu:** trả lỗi qua validation hoặc `Result`, không tự ý sinh giá trị giả.

### Lens focus vào `Optional<Address>` là hợp lệ trong miền phù hợp

Nếu model có field:

```java
private final Optional<Address> address;
```

và setter ghi nguyên `Optional<Address>`:

```text
Lens<Customer, Optional<Address>>
```

thì lens vẫn là **toàn phần**: focus `A` chính là một `Optional<Address>`, luôn hiện diện dưới dạng giá trị `Optional.empty()` hoặc `Optional.of(...)`.

Điều này **khác** với cố định nghĩa:

```text
Lens<Customer, Address>
```

khi `Address` có thể thiếu; loại thứ hai không có `get : Customer -> Address` cho mọi customer.

**Không nên nhầm “lens có focus là một Optional” với “optic truy cập focus có thể vắng mặt”.**

## 18. `Optional` optic: một focus có thể không tồn tại

Một phép truy cập có thể không tìm thấy phần tử:

```text
Customer -> maybe Address
```

Kiểu trừu tượng thường được mô tả như:

```text
getOption : S -> Optional<A>
set       : (S,A) -> S
```

Nhưng cặp chữ ký ấy **chưa đủ** để xác định mọi luật: khi focus **vắng mặt**, `set` cần hành xử thế nào? Bỏ qua, thêm phần tử, trả lỗi hay tạo object mới? Các lựa chọn khác nhau tạo các optic và hợp đồng khác nhau.

Một *optional optic* thường mang ý tưởng:

- Nếu focus có, đọc và sửa nó.
- Nếu focus không có, thao tác cập nhật có thể **không làm gì** hoặc theo một quy tắc riêng được thư viện định nghĩa.
- Các luật cho trường hợp vắng mặt khác các luật của total lens; không thể áp Put–Get với mọi nguồn/focus như khi trường luôn tồn tại.

Ví dụ `List` rỗng không có phần tử đầu; một “lens lấy phần tử đầu” **không có getter toàn phần** trên toàn bộ kiểu `List<T>`.

### Không tự ghép Optional rồi mặc định luật vẫn đúng

Đoạn pseudocode:

```java
Optional<Address> maybeAddress = customer.address();

Optional<String> city =
    maybeAddress.map(Address::city);
```

đọc dữ liệu tùy chọn thì dễ. Nhưng một phép `setCity("Huế")` cho customer không có address cần **chính sách sản phẩm**: bỏ qua hay tạo address mới với street nào? Không có một câu trả lời đúng phổ quát.

## 19. Prism và traversal: chọn đúng loại optic

Lens tập trung vào **đúng một phần luôn tồn tại**. Các optic khác khái quát hướng truy cập:

| Khái niệm | Focus kỳ vọng | Ví dụ |
| --- | --- | --- |
| **Lens** | Chính xác một focus cho mọi source hợp lệ | `Order.customer.address.city` khi các cấp bắt buộc |
| **Prism** | Một biến thể có thể khớp hoặc không | Nhánh `Success` trong `Result<Success,Error>` |
| **Optional optic** | Tối đa một focus có thể vắng mặt | Phần tử index 3 của list có thể ngắn hơn |
| **Traversal** | Không, một hoặc nhiều focus | Tất cả `OrderLine.quantity` trong danh sách |
| **Iso** | Hai chiều đảo được theo các luật isomorphism | Biểu diễn hai cách của cùng một giá trị |

Ví dụ *prism* ở kiểu tổng:

```text
PaymentResult =
    Approved(receipt)
  | Declined(error)
```

Không thể viết getter toàn phần `PaymentResult -> Receipt` vì nhánh `Declined` không có receipt. Một prism có thể **thử lấy Receipt khi khớp nhánh Approved** và **dựng nhánh Approved từ Receipt**.

Ví dụ *traversal*:

```text
Order.lines[*].quantity
```

Focus là **nhiều số lượng** trong danh sách, không phải một `A` duy nhất. Một lens `Lens<Order,List<Line>>` vẫn có thể tồn tại để cập nhật **nguyên list**, nhưng nó không tương đương một traversal hướng vào **từng Line**.

### Cách chọn theo lực lượng focus

```mermaid
flowchart TD
    A["Cần truy cập/cập nhật một phần dữ liệu"] --> B{"Focus có luôn tồn tại?"}
    B -->|Có| C{"Có đúng một focus?"}
    C -->|Có| D["Lens"]
    C -->|Không| E["Traversal hoặc collection operation"]
    B -->|Không| F{"Có tối đa một focus?"}
    F -->|Có| G["Optional optic / Prism theo cấu trúc"]
    F -->|Không| H["Traversal"]
```

Mục tiêu không phải học thuộc tất cả hệ thống optics, mà là **đừng dùng total lens nơi phép đọc không toàn phần**.

## 20. Danh sách và chỉ số: vì sao lens theo index phải thận trọng?

Muốn cập nhật phần tử thứ `i` của danh sách:

```java
List<String> items = Arrays.asList("A", "B", "C");
```

Một setter bất biến cho index hợp lệ:

```java
static <T> List<T> replaceAt(
    List<T> items,
    int index,
    T replacement
) {
    List<T> copy = new ArrayList<>(items);
    copy.set(index, replacement);
    return Collections.unmodifiableList(copy);
}
```

Với `index=1`, `get` đọc `"B"` và `set` tạo `["A","X","C"]`. Nhưng với `index=7`, getter `items.get(7)` ném `IndexOutOfBoundsException`.

Do đó:

```text
Lens<List<T>,T> at(7)
```

không phải total lens cho **mọi** danh sách. Có thể định nghĩa luật trên miền hẹp **danh sách có độ dài > 7** và những cập nhật không làm đổi độ dài, hoặc dùng optional optic.

### Setter “tự mở rộng list” có cứu Put–Get không?

Một setter có thể điền chỗ trống để thêm phần tử index 7. Nhưng Getter của list rỗng vẫn không trả được `T`, nên không thể có Get–Put cho **mọi** source nếu `get` vẫn là phép truy cập index 7.

Đừng khẳng định một setter xử lý được mọi `index` thì cả cặp đọc–ghi tự nhiên trở thành total lens.

### Đừng làm mutate nguồn trong `replaceAt`

Nếu dùng:

```java
items.set(index, replacement);
return items;
```

thì các alias của `items` nhìn thấy nội dung thay đổi. Điều đó phá mục tiêu dữ liệu bất biến của bài, ngay cả khi một số giá trị cuối trông có vẻ đúng.

## 21. Map theo key và focus có thể vắng mặt

Giả sử:

```java
Map<String, Product> products;
```

Một key `"BOOK-1"` có thể tồn tại hoặc không. Truy xuất:

```java
Product product = products.get("BOOK-1");
```

trả `null` khi vắng mặt (và có thể mơ hồ nếu Map cho phép lưu `null`).

Không nên mặc định:

```text
Lens<Map<String,Product>,Product>
```

cho key tùy ý, bởi không có `Product` để getter trả khi key không tồn tại.

Nhưng một lens **focus vào giá trị tùy chọn** có thể được thiết kế theo policy rõ ràng:

```text
Lens<Map<K,V>,Optional<V>>
```

ở những miền Map cấm giá trị `null`, với getter trả `Optional.ofNullable(map.get(k))` và setter:

- `Optional.of(v)` → bản sao Map có key = v.
- `Optional.empty()` → bản sao Map bỏ key đó.

Khi thiết kế đúng và so theo **map equality**, cách này có thể thỏa các luật trên miền đã chọn. Nhưng cần bảo đảm rằng `set(..., Optional.empty())` và `get` **phản ánh cùng ngữ nghĩa không tồn tại**, không lẫn **key vắng** với **key có value null**.

### Đừng quên loại Map và tính thứ tự

Một bản sao bằng `new HashMap<>(source)` có thể đổi encounter order nếu mã cũ dùng `LinkedHashMap`. Nếu contract có thứ tự duyệt, đó là một thay đổi đáng kể **ngoài các luật lens**. Các luật read–write chưa đủ để chứng minh mọi phép thay Map đều tương đương trong API.

## 22. `Result` phù hợp khi cập nhật có thể thất bại

Một lens chuẩn:

```text
set : (S,A) -> S
```

không có nhánh lỗi nghiệp vụ trong kiểu trả về. Nhưng cập nhật địa chỉ giao hàng có thể bị từ chối:

```text
changeCity : (Order, String) -> Result<Order,DeliveryError>
```

Ví dụ:

```java
static Result<Order, DeliveryError> changeCity(
    Order order,
    String city
) {
    // validate city theo policy và snapshot đã cung cấp
    // rồi trả Ok(ORDER_CITY.set(order, validCity))
    // hoặc Err(DeliveryError).
}
```

`Result`/`DeliveryError` trong đoạn này là kiểu giả định minh họa; Java 8 không có `Result<T,E>` chuẩn.

**Đừng ép luật lens lên một `Result` có thể Err** mà không xây đúng mô hình *partial lens/effectful lens* và định nghĩa các luật tương ứng. Một cập nhật thất bại không có cùng contract với `set` toàn phần luôn trả `S`.

### Điều phối rõ ràng hơn trong nghiệp vụ

```text
Dữ liệu request
  -> parse/normalize
  -> validate -> Result<ValidCity, Error>
  -> map(valid -> ORDER_CITY.set(order, valid))
  -> boundary lưu transaction khi Ok
```

Lens chỉ chịu trách nhiệm **thay focus trong cấu trúc**, không tự xử lý authorization, database, quy tắc giao hàng hay rollback.

## 23. Chuẩn hóa giá trị: một lỗi phổ biến của Put–Get

Một anti-pattern:

```java
Lens<Address, String> normalizedCity = Lens.of(
    Address::city,
    (addr, city) ->
        addr.withCity(city.trim().toUpperCase(Locale.ROOT))
);
```

Với `"  Huế  "`, getter sau setter trả `"HUẾ"` thay vì `"  Huế  "`. Put–Get thất bại theo `String.equals`.

Hướng tốt hơn:

```java
static String normalizeCity(String raw) {
    return raw.trim().toUpperCase(Locale.ROOT);
}

String city = normalizeCity(userInput);
Address updated = CITY.set(address, city);
```

Lúc này lens vẫn ghi chính giá trị `city` đã được chuẩn hóa. Nếu tất cả `Address.city` phải hợp lệ, constructor hoặc kiểu `City` có thể giữ invariant.

### Nếu input chỉ cho phép một số giá trị?

Hãy tách **raw input** và **domain value**:

```text
String rawCity
  -> parse/normalize/validate
  -> CityValue hợp lệ
  -> Lens<Address,CityValue>.set
```

Như vậy lens có kiểu focus phản ánh **miền hợp lệ**, và các luật được phát biểu trên chính miền đó.

**Đừng để quy tắc nghiệp vụ quan trọng bị ẩn sau một setter có tên chung chung.**

## 24. Tính thuần và bất biến sâu quan trọng hơn cú pháp `final`

Một class:

```java
final class Profile {
    final List<String> tags;

    Profile(List<String> tags) {
        this.tags = tags;
    }
}
```

không bất biến sâu: caller vẫn có thể sửa `tags`. Lens focus vào `tags` có thể trả reference mutable, và `get` của lens có thể cho caller **một đường sửa ngầm**:

```java
List<String> values = TAGS.get(profile);
values.add("admin"); // Nếu list mutable, source có thể đổi.
```

Đó là một lỗ hổng nghiêm trọng khi `tags` liên quan quyền truy cập.

Một thiết kế an toàn hơn trong Java 8:

```java
this.tags = Collections.unmodifiableList(
    new ArrayList<>(tags)
);
```

Với phần tử `String` bất biến, snapshot cấu trúc đủ cho ví dụ này. Với phần tử mutable, cần **copy/thiết kế bất biến sâu**.

### Vấn đề của getter trả reference sống

Ngay cả khi setter trả một object mới, nếu getter trả một phần tử **có thể mutate trực tiếp**, toàn bộ pipeline có thể không còn tương đương với mô hình giá trị bất biến. Lens law tests so `equals` ở một thời điểm có thể không phát hiện mutation xảy ra **sau** khi getter trả về.

**Cần đánh giá cả tính bất biến của focus `A`**, không chỉ tính bất biến của source `S`.

## 25. Luật lens và giá trị so sánh

Để kiểm thử quy luật, cần một quan hệ tương đương có ý nghĩa:

```text
a ≃ b
```

Trong Java, ba cách phổ biến:

1. **Value equality**: `.equals(...)` được cài đúng với `hashCode`, phù hợp với DTO/value object.
2. **Structural comparison**: so các field quan trọng hoặc dùng thư viện assertion hiểu object graph.
3. **Domain equivalence**: hai biểu diễn khác nhau được coi như cùng trạng thái nghiệp vụ theo tiêu chuẩn đã mô tả.

`==` trên object reference thường **quá mạnh** để kiểm tra law của immutable lens: setter có thể tạo object mới cùng giá trị.

Ngược lại, `.equals` triển khai sai, chỉ so `orderId` và bỏ `address`, có thể làm một lens bug **lọt qua test**. Vì thế:

- Triển khai `equals` đúng theo value semantics đã công bố.
- Bổ sung kiểm tra field không liên quan khi cập nhật.
- Không quên nullability, collection order và các field mang invariant.
- Kiểm thử identity chỉ khi nó là phần contract thực tế.

**Một test luật tốt cần một phép so sánh đủ phân biệt những sai lệch mà người dùng quan tâm.**

## 26. Hiệu năng: sao chép dọc đường, không nhất thiết sao chép toàn bộ

Một cập nhật bất biến lồng ba cấp có thể tạo:

```text
Address' = new Address(oldStreet, newCity)
Customer'= new Customer(oldId, Address')
Order'   = new Order(oldOrderId, Customer', oldTotal)
```

Không cần sao chép mọi object liên quan khác trong hệ thống.

Sơ đồ:

```mermaid
flowchart LR
    O["Order gốc"] --> C["Customer gốc"]
    C --> A["Address gốc"]
    O2["Order mới"] --> C2["Customer mới"]
    C2 --> A2["Address mới"]
    A --> Shared["Các giá trị bất biến khác"]
    A2 --> Shared
```

Đây là một hình dung về **structural sharing**: những phần **bất biến và không bị thay** có thể được chia sẻ thay vì deep-copy. Ở ví dụ `Address` chỉ có `String`, các string không thay vẫn có thể được cả hai phiên bản tham chiếu.

Tuy nhiên:

- Mỗi cập nhật tạo một số object mới, làm tăng allocation/GC pressure.
- Số lượng object được tạo phụ thuộc **độ sâu đường cập nhật** và cấu trúc các kiểu `withX`.
- Nếu getter/setter deep-copy cả collection lớn, chi phí có thể tăng mạnh.
- Nhiều lần `modify` liên tiếp có thể tạo nhiều phiên bản trung gian.
- Lens tự nó **không** tạo ra persistent vector/map tối ưu; điều đó do cấu trúc dữ liệu và thư viện thực hiện.

### Một mô hình chi phí đơn giản

Nếu đường focus sâu \(d\) tầng, và mỗi tầng chỉ tạo một node mới, chi phí cấp phát riêng cho đường đi có thể xem gần đúng:

\[
Allocation_{\text{path}} = O(d)
\]

Nhưng nếu một setter ở giữa phải copy một `ArrayList` có \(n\) phần tử, chi phí cập nhật có thể là:

\[
T_{\text{copy list}} = O(n)
\]

Đừng áp \(O(d)\) cho mọi cấu trúc chỉ vì có lens; phải xem **setter thực tế làm gì**.

## 27. Chia sẻ cấu trúc đúng và sai

**Chia sẻ an toàn** khi phần được chia sẻ **bất biến**:

```java
Address originalAddress = ...;
Customer originalCustomer =
    new Customer("C1", originalAddress);

Customer renamedCustomer =
    originalCustomer.withAddress(
        originalAddress.withCity("Huế")
    );
```

Những `String` không thay có thể dùng chung reference; không ai sửa nội dung string.

**Chia sẻ nguy hiểm** khi source hoặc focus chứa mutable object:

```java
List<String> sharedTags = new ArrayList<>();
Profile a = new Profile(sharedTags);
Profile b = a.withOtherField("value");
```

Nếu `a` và `b` đều giữ cùng `sharedTags` mutable, một nơi sửa list khiến cả hai version đổi. Đây không còn là một mô hình snapshot bất biến như dự kiến.

### Lens không sửa lỗi của một model mutable

Không có cách định nghĩa `Lens.of(...)` thần kỳ nào biến một `List` mutable được share thành immutable. Cần sửa **ownership, defensive copy và loại dữ liệu** trước khi dựa vào luật.

## 28. Cập nhật bất biến và concurrency

Trong một ứng dụng có trạng thái chia sẻ, có thể giữ **giá trị snapshot bất biến** bên trong `AtomicReference`:

```java
AtomicReference<Order> state =
    new AtomicReference<>(initialOrder);

state.updateAndGet(current ->
    ORDER_CITY.set(current, "Huế")
);
```

Đoạn này dùng Java 8 `AtomicReference.updateAndGet`. `Order` và `ORDER_CITY` là các kiểu/giá trị của chương trình ví dụ.

**Điểm quan trọng:** `AtomicReference` là **vùng trạng thái mutable tại boundary**; `ORDER_CITY.set` có thể là phép tính thuần tạo value mới. Cách kết hợp này hỗ trợ cập nhật nguyên tử đối với **một reference**, nhưng không tự bảo đảm transaction trên database hoặc nhiều biến trạng thái độc lập.

### Update function có thể chạy hơn một lần

Các API CAS/update có thể đánh giá lại callback khi có contention:

```java
state.updateAndGet(current -> {
    sendEmail(); // RẤT KHÔNG NÊN
    return ORDER_CITY.set(current, "Huế");
});
```

`sendEmail()` là hiệu ứng minh họa. Nếu callback bị retry, email có thể gửi hơn một lần dù giá trị cuối chỉ được cập nhật một lần.

Đúng hơn:

```java
state.updateAndGet(current ->
    ORDER_CITY.set(current, "Huế")
);
```

và xử lý side effect ở một bước điều phối được thiết kế với idempotency/outbox hoặc chính sách phù hợp.

**Hàm cập nhật CAS cần an toàn khi bị gọi lại.** Đây là một lợi thế thực tế của functional update, không phải lý do đưa I/O vào callback.

## 29. Lens và dữ liệu trong cơ sở dữ liệu

Cập nhật:

```java
Order changed = ORDER_CITY.set(
    orderSnapshot, "Huế"
);
```

chỉ tạo **một object mới trong bộ nhớ**. Nó **không** ghi vào bảng `orders` hoặc `addresses`.

Trong một workflow có DB:

```text
load Order snapshot
    -> pure lens update
    -> validate updated Order
    -> persist with expected version / transaction
```

Điều phải xét:

- Snapshot có thể đã cũ khi ghi.
- Có nhiều lệnh sửa cùng `Order` không?
- Cần optimistic locking hoặc compare-and-set ở database?
- Nếu thay city phải cập nhật mã vùng/postal code thì ai giữ invariant?
- Audit, authorization và side effect chạy ở bước nào?
- Nếu persist thất bại, `Order` mới trong bộ nhớ chưa chắc là trạng thái thật.

### Giao dịch không thuộc trách nhiệm của lens

`Lens<S,A>` có thể giúp tách **quy tắc biến đổi dữ liệu** khỏi **cách đọc/ghi trạng thái**, nhưng nó không quyết định isolation level, retry, outbox hay idempotency. Đây vẫn là nhiệm vụ của application service và adapter.

## 30. Java `record`, builder và thư viện lens: chọn công cụ thích hợp

Với Java 16+, có thể mô tả dữ liệu bằng:

```java
record Address(String street, String city) {
    Address withCity(String value) {
        return new Address(street, value);
    }
}
```

`record` tự sinh accessor, `equals`, `hashCode`, `toString` theo components, nhưng:

- **Không tự sinh `withCity`.**
- **Không tự tạo Lens**.
- Nếu component là `List` mutable, record vẫn có thể **không bất biến sâu**.
- Constructor/invariant và chính sách copy vẫn cần được kiểm tra.

Trong Java 8, `final class` với constructor và `withX` là lựa chọn phổ biến.

| Cách tiếp cận | Ưu điểm | Hạn chế |
| --- | --- | --- |
| `withX` thủ công | Rõ, đơn giản, ít abstraction | Lặp nesting khi cập nhật sâu |
| Copy constructor/builder | Dễ tạo object nhiều field | Setter nhiều tầng vẫn dài |
| Lens tự xây | Học luật, tái sử dụng/get/set/modify/compose | Thêm generic, phải tự kiểm luật |
| Thư viện optics | Có thể có lens/prism/traversal và công cụ hỗ trợ | Learning curve, phụ thuộc thư viện |
| Persistent collections | Chia sẻ cấu trúc, cập nhật collection hiệu quả | Cần chọn API/cấu trúc phù hợp |
| Domain method có tên | Giữ invariant chéo rõ | Không tổng quát cho mọi đường đi |

**Tiêu chí chọn:** nếu chỉ có một cập nhật đơn giản, dùng `withX`. Nếu có nhiều đường truy cập sâu và thao tác tái sử dụng, lens có thể giảm trùng lặp. Nếu cập nhật có validation/cross-field effect, domain method/`Result` thường mô tả ý định chính xác hơn.

## 31. Hai lens khác nhau có giao hoán không?

Giả sử:

```text
CITY   : Lens<Address,String>
STREET : Lens<Address,String>
```

Với một `Address` chỉ có hai field độc lập, có thể suy luận:

```java
Address left = STREET.set(
    CITY.set(address, "Huế"),
    "Phố B"
);

Address right = CITY.set(
    STREET.set(address, "Phố B"),
    "Huế"
);
```

Hai kết quả theo giá trị có thể bằng nhau, bởi mỗi setter chỉ thay **field riêng của mình** và giữ field còn lại.

Nhưng đây là **tính chất bổ sung của hai focus độc lập** (*disjointness*), **không phải một trong ba luật của một lens riêng lẻ**.

### Khi focus chồng lên nhau

Xét:

```text
CUSTOMER_ADDRESS : Lens<Customer,Address>
CUSTOMER_CITY    : Lens<Customer,String>
```

Một lens focus cả Address, lens kia focus city **bên trong Address**. Nếu cập nhật city trước rồi ghi một Address cũ vào `CUSTOMER_ADDRESS`, giá trị city mới có thể bị ghi đè.

```text
setCity("Huế")
    -> setAddress(oldAddress)
    -> city trở lại giá trị cũ
```

Đổi thứ tự hai thao tác có thể tạo kết quả khác. **Không được suy ra mọi hai lens hợp thành đều giao hoán**.

### Lens không tự giải quyết cập nhật đồng thời

Với hai thread thay hai field, nếu cả hai đều đọc **cùng snapshot cũ** rồi ghi lại object mới mà không có cơ chế phối hợp, cập nhật sau có thể ghi đè kết quả trước. Cần CAS/transaction hoặc chiến lược hợp nhất có luật; cấu trúc bất biến chỉ làm mỗi snapshot ổn định, không tự giải quyết **lost update**.

## 32. Một quy trình thiết kế lens có trách nhiệm

Để xây một lens cho domain type, nên đi theo thứ tự:

1. **Xác định source `S`:** cấu trúc nào được coi như một value object?
2. **Xác định focus `A`:** focus có hiện diện đúng một lần cho **mọi `S` hợp lệ** không?
3. **Phát biểu equality:** dùng value equality, structural equality hay một tiêu chuẩn miền?
4. **Viết getter:** có đọc được `A` mà không mutate hoặc gọi I/O?
5. **Viết setter:** có dựng được `S` mới với focus đã cung cấp và giữ trường khác?
6. **Kiểm tra miền đầu vào:** `null`, chuỗi rỗng, giá trị vượt range, điều kiện giữa nhiều field?
7. **Kiểm tra ba luật:** Get–Put, Put–Get, Put–Put với nhiều `S`, `A₁`, `A₂`.
8. **Kiểm tra nguồn không đổi:** sau `set`/`modify`, object gốc và alias của nó vẫn có nội dung cũ?
9. **Kiểm tra hợp thành:** từ `Lens<S,A>` và `Lens<A,B>`, lens sâu còn đúng luật không?
10. **Kiểm tra performance:** setter có tạo bản sao cả collection lớn không?
11. **Kiểm tra thread safety:** callback chỉ biến đổi giá trị, không có side effect khi CAS retry?
12. **Xác định boundary:** cập nhật có cần validation/I/O/transaction nào bên ngoài lens không?

```mermaid
flowchart TD
    A["Chọn source S và focus A"] --> B{"Focus luôn tồn tại?"}
    B -->|Không| X["Chọn Optional/Prism/Traversal hoặc đổi model"]
    B -->|Có| C["Viết getter và setter thuần"]
    C --> D["Kiểm tra Get–Put, Put–Get, Put–Put"]
    D --> E{"Các luật đạt?"}
    E -->|Không| F["Sửa setter/getter/invariant"]
    F --> D
    E -->|Có| G["Kiểm thử hợp thành + source bất biến"]
    G --> H["Đánh giá hiệu năng và boundary I/O"]
```

**Một guideline thực dụng:** khi một thao tác được đặt tên theo nghiệp vụ như `approvePayment`, `reserveStock`, `changeDeliveryRegion`, thường không nên biến toàn bộ nó thành `lens.set` vì tên `set` không diễn đạt điều kiện nghiệp vụ, lỗi và side effect.

## 33. Kiểm thử luật bằng ví dụ và property-based testing

Một test mẫu chỉ xét một source và hai focus:

```java
Address start = new Address("Phố A", "Hà Nội");

Address same = CITY.set(
    start, CITY.get(start)
);

if (!same.equals(start)) {
    throw new AssertionError("Get–Put failed");
}
```

Nó xác minh một trường hợp, **không chứng minh cho mọi input**.

Để tăng độ phủ, sinh nhiều giá trị **hợp lệ theo invariant của model**:

```text
S = các Address có street/city khác null
A = các String đại diện thành phố trong miền hợp lệ

Với mọi source được sinh:
  thử Get–Put.

Với mọi source và focus được sinh:
  thử Put–Get.

Với mọi source và hai focus được sinh:
  thử Put–Put.
```

Nếu property thất bại, dùng *shrinking* để thu nhỏ phản ví dụ: chọn source ít field khác biệt hơn, chuỗi ngắn hơn, tập phần tử nhỏ hơn.

### Ví dụ bảng kiểm tra luật có mục đích

| Source | Focus ghi lần 1 | Focus ghi lần 2 | Luật cần chú ý |
| --- | --- | --- | --- |
| `("A","Hà Nội")` | `"Huế"` | `"Đà Nẵng"` | Cả ba |
| `("","")` nếu miền cho phép | `""` | `"Huế"` | Không xóa field khác |
| `("A","  Huế  ")` | `" Huế "` | `"Huế"` | Setter có chuẩn hóa ngầm không? |
| `("A","Hà Nội")` | `"Hà Nội"` | `"Hà Nội"` | Ghi lại focus |
| Bản ghi có field liên quan | Focus hợp lệ | Focus khác | Put–Put và invariant |
| Focus là object bất biến lồng | `A₁` | `A₂` | Bất biến sâu, equality |
| Lens 3 cấp | `"Huế"` | `"Đà Nẵng"` | Luật còn đúng sau composition |

### Không dùng generator tạo object không hợp lệ tùy tiện

Nếu `Address` cấm `null`, generator sinh `null` cho `city` rồi setter ném exception **không chứng minh lens sai luật trên miền đã định nghĩa**. Muốn kiểm tra `null`, phải hỏi trước: `null` có phải giá trị hợp lệ của `A` hay không?

Tương tự, nếu domain dùng kiểu `NonEmptyCity` thay `String`, generator cần tạo những `NonEmptyCity` hợp lệ. **Đường biên miền** là một phần của định nghĩa luật, không phải chi tiết test ngẫu nhiên.

### Không nhầm test luật với test nghiệp vụ

Một `CITY` lens đúng luật vẫn có thể cho đặt thành phố mà hãng giao hàng không hỗ trợ. Kiểm thử luật xác minh **cơ chế get/set**; test nghiệp vụ xác minh **policy giao hàng**. Cần cả hai nếu hệ thống có ràng buộc thực tế.

## 34. Bài tập thực hành có lời giải

### Bài 1. Xác định source và focus

Cho:

```text
Order.customer.address.city
```

Khi muốn dùng lens để đọc/cập nhật `city` trực tiếp từ `Order`, `S` và `A` là gì?

**Lời giải:** `S = Order`, `A = String` nếu city biểu diễn bằng `String`. Lens là `Lens<Order,String>`, không phải `Lens<Address,Address>`.

### Bài 2. Viết ba chữ ký thao tác

Hãy điền kiểu cho `get`, `set`, `modify` của `Lens<Person,Address>`.

**Lời giải:**

```text
get    : Person -> Address
set    : (Person, Address) -> Person
modify : (Person, Address -> Address) -> Person
```

Setter trả `Person` mới, không trả `void`.

### Bài 3. Kiểm tra Get–Put

Cho một `Address(street="A", city="Hà Nội")`. Ghi lại `CITY.get(address)` qua `CITY.set`.

**Lời giải:** Kết quả phải **bằng `address` theo giá trị**. Nếu `street` bị xóa thì vi phạm Get–Put.

### Bài 4. Kiểm tra Put–Get

Cho:

```java
Address after = CITY.set(address, "Huế");
```

Phải khẳng định điều gì?

**Lời giải:** `CITY.get(after).equals("Huế")` là `true` với focus hợp lệ. Bản gốc không nhất thiết cùng reference với `after`.

### Bài 5. Kiểm tra Put–Put

Cho:

```java
Address left =
    CITY.set(CITY.set(address, "Huế"), "Đà Nẵng");

Address right =
    CITY.set(address, "Đà Nẵng");
```

**Lời giải:** `left.equals(right)` phải là `true`; lần ghi `"Huế"` không để lại ảnh hưởng quan sát bên ngoài focus.

### Bài 6. Tìm luật bị phá bởi chuẩn hóa ngầm

Setter:

```java
Address setCity(Address src, String text) {
    return src.withCity(text.trim());
}
```

Getter trả `city` nguyên văn.

**Lời giải:** Put–Get bị phá với focus `" Huế "`: đọc lại cho `"Huế"` khác giá trị đã ghi. Cần chuẩn hóa trước khi gọi lens hoặc dùng focus type đã được chuẩn hóa.

### Bài 7. Setter xóa field khác

```java
Address badSet(Address src, String newCity) {
    return new Address("", newCity);
}
```

**Lời giải:** Get–Put bị phá khi `src.street` khác rỗng. Trường `street` không thuộc focus phải được giữ.

### Bài 8. Setter tăng biến đếm cập nhật

Một `Address` có thêm `updateCount`, setter city tăng biến này mỗi lần gọi.

**Lời giải:** Put–Put bị phá nếu `updateCount` thuộc giá trị quan sát: ghi hai lần tăng 2, ghi một lần tăng 1. Lịch sử nên là hiệu ứng riêng ngoài lens.

### Bài 9. Viết `modify` dựa trên `get` và `set`

**Lời giải:**

```java
S modify(S source, UnaryOperator<A> change) {
    return set(source, change.apply(get(source)));
}
```

Đây là code khái niệm trong class generic `Lens<S,A>`. Với lambda thuần và lens lawful, `modify(source, x -> x)` giữ giá trị nguồn.

### Bài 10. Hợp thành hai lens

Có:

```text
CUSTOMER_ADDRESS : Lens<Customer,Address>
ADDRESS_CITY     : Lens<Address,String>
```

Tạo `CUSTOMER_CITY`.

**Lời giải:**

```java
Lens<Customer, String> CUSTOMER_CITY =
    CUSTOMER_ADDRESS.andThen(ADDRESS_CITY);
```

Focus sau hợp thành là `String`, source vẫn là `Customer`.

### Bài 11. Hợp thành ba cấp

Có `ORDER_CUSTOMER`, `CUSTOMER_ADDRESS`, `ADDRESS_CITY`. Viết đường tới city.

**Lời giải:**

```java
Lens<Order, String> ORDER_CITY =
    ORDER_CUSTOMER
        .andThen(CUSTOMER_ADDRESS)
        .andThen(ADDRESS_CITY);
```

Thứ tự là từ **ngoài vào trong**, không đảo `ADDRESS_CITY` lên đầu vì không khớp kiểu.

### Bài 12. Phép cập nhật có mutate source không?

```java
Order next = ORDER_CITY.set(order, "Huế");
```

Đề nghị kiểm tra gì?

**Lời giải:** `ORDER_CITY.get(order)` vẫn trả thành phố cũ; `ORDER_CITY.get(next)` trả `"Huế"`; những field không liên quan trong `Order` vẫn có giá trị cũ. Bài toán lens bất biến không yêu cầu `order == next`.

### Bài 13. `Optional<Address>` khác optional optic thế nào?

Một customer có field `Optional<Address> address`.

**Lời giải:** `Lens<Customer,Optional<Address>>` có thể là total lens focus vào **giá trị Optional**; nhưng `Lens<Customer,Address>` không toàn phần khi `address` rỗng. Muốn focus `Address` nếu có, cần optional optic hoặc quy tắc khác.

### Bài 14. Getter index trên List

Một lens đọc phần tử thứ 5 từ `List<String>` có toàn phần với mọi list không?

**Lời giải:** Không; list ngắn hơn 6 phần tử không có phần tử đó. Có thể giới hạn miền list có đủ độ dài hoặc dùng optional optic.

### Bài 15. Cập nhật tất cả phần tử có phải lens đơn không?

Muốn tăng mọi `quantity` trong `Order.lines`.

**Lời giải:** Đây là bài toán focus **nhiều phần tử**, phù hợp với `map`/traversal; `Lens<Order,List<Line>>` chỉ focus vào **toàn bộ list** như một giá trị.

### Bài 16. Prism cho kiểu nào?

Kiểu:

```text
Result<T,E> = Ok(T) | Err(E)
```

Muốn focus vào giá trị `T` chỉ khi Result là `Ok`.

**Lời giải:** `Ok` là một **biến thể**, có thể khớp hoặc không. Prism (hoặc một optic phù hợp) mô tả tốt hơn total lens `Lens<Result<T,E>,T>` vì nhánh `Err` không có `T`.

### Bài 17. `final List` có bất biến sâu không?

```java
final List<String> tags = externalList;
```

**Lời giải:** Không. Biến không thể gán lại nhưng nội dung list vẫn bị thay bởi alias. Cần defensive copy và wrapper không sửa được; với phần tử mutable cần xử lý sâu hơn.

### Bài 18. `Collections.unmodifiableList` có luôn là snapshot không?

**Lời giải:** Không. `unmodifiableList(original)` là view chặn sửa qua wrapper, nhưng chỉnh sửa `original` vẫn phản ánh lên view. Snapshot cấu trúc có thể tạo bằng `unmodifiableList(new ArrayList<>(original))`.

### Bài 19. `equals` và `==` khi kiểm tra luật

Với một setter tạo object mới nhưng giống hệt dữ liệu cũ, `==` có thể false.

**Lời giải:** Kiểm tra luật theo **value equality** được thiết kế đúng, thường là `.equals`. Nếu identity là điều caller quan sát quan trọng, phải đánh giá thêm ở tầng API.

### Bài 20. Hai lens độc lập có luôn giao hoán không?

`CITY` và `STREET` trên Address hai field độc lập có thể ghi theo thứ tự nào cũng được. Điều đó có đúng cho mọi cặp lens?

**Lời giải:** Không. Với lens focus chồng như `CUSTOMER_ADDRESS` và `CUSTOMER_CITY`, ghi cả Address sau khi đổi city có thể ghi đè city. Ba luật lens riêng lẻ **không tự chứng minh** mọi cặp lens giao hoán.

### Bài 21. `Result` cần ở đâu trong luồng cập nhật?

Người dùng nhập city không hợp lệ với chính sách giao hàng.

**Lời giải:** Parse/validate ở hàm trả `Result<ValidCity,Error>`, sau đó dùng `map` để `ORDER_CITY.set` với value hợp lệ. Lens không nên tự ghi DB hoặc âm thầm sửa dữ liệu khi validation thất bại.

### Bài 22. `AtomicReference.updateAndGet` có gọi callback nhiều lần không?

**Lời giải:** Có thể đánh giá lại dưới contention. Vì vậy callback cập nhật phải an toàn khi chạy lại; không gửi email hoặc tăng counter ngoài trong callback. Lens set thuần phù hợp hơn.

### Bài 23. Lens có tự tối ưu copy cấu trúc không?

Setter của lens focus vào phần tử list đang tạo `new ArrayList<>(list)` mỗi lần.

**Lời giải:** Không. Lens là abstraction đọc/ghi; hiệu năng phụ thuộc implementation của setter. Copy list có chi phí \(O(n)\), còn cấu trúc persistent phù hợp có thể tối ưu cập nhật bằng structural sharing.

### Bài 24. Lợi ích của Lens so với `withX`

Khi chương trình chỉ có một field phẳng cập nhật ở một nơi, Lens có bắt buộc tốt hơn không?

**Lời giải:** Không. `withX` có thể rõ ràng và ít abstraction hơn. Lens hữu ích khi có nhiều đường cập nhật lồng, tái sử dụng, hợp thành và cần kiểm thử luật một lần cho nhiều call site.

### Bài 25. Tại sao không thể xem `set` là một transaction?

```java
Order next = ORDER_CITY.set(snapshot, "Huế");
```

**Lời giải:** Chỉ tạo giá trị trong bộ nhớ; database có thể đã thay đổi. Persist cần kiểm soát version/transaction, authorization và retry đúng contract.

### Bài 26. Sửa một lens có getter và setter bất đối xứng

Getter:

```java
String getCity(Address a) {
    return a.city().toLowerCase(Locale.ROOT);
}
```

Setter:

```java
Address setCity(Address a, String city) {
    return a.withCity(city);
}
```

**Lời giải:** Put–Get có thể thất bại với focus `"HUẾ"` vì getter trả chữ thường. Nếu cần chuẩn hóa, hãy dùng model có invariant, `CityValue`, hoặc đưa chuẩn hóa ra ngoài lens.

### Bài 27. Cập nhật city rồi street bằng `modify`

Hãy thực hiện hai cập nhật từ cùng `Order`, không mutate bản gốc.

**Lời giải:**

```java
Order updated = ORDER_CITY.set(
    original, "Huế"
);

updated = ORDER_STREET.modify(
    updated,
    oldStreet -> oldStreet.trim()
);
```

Gán lại biến local `updated` **không** sửa `original`. Nếu hai phép cập nhật focus độc lập, có thể cân nhắc tổ chức lại nhưng vẫn phải giữ contract.

### Bài 28. Test nào bắt được setter vô tình đổi tổng tiền?

Một implementation `Order.withCustomer` làm `totalCents=0` mỗi lần được gọi.

**Lời giải:** Get–Put trên `ORDER_CUSTOMER` với source có tổng khác 0 sẽ thất bại, nếu `Order.equals` có so `totalCents`. Bổ sung test trực tiếp về field không liên quan để tránh lỗi ở chính comparator.

## 35. Các ngộ nhận thường gặp

| Ngộ nhận | Phân tích đúng |
| --- | --- |
| “Cặp getter/setter nào cũng là lens.” | Cần luật read–write và miền hợp lệ. |
| “Lens là con trỏ tới field.” | Lens biểu diễn hai phép đọc/dựng giá trị, có thể hợp thành. |
| “`set` phải sửa object cũ.” | Với immutable lens, `set` trả `S` mới; source không bị mutate. |
| “Get–Put yêu cầu `==`.” | Thường kiểm tra tương đương theo giá trị, không theo reference. |
| “Get–Put và Put–Get là cùng luật.” | Một luật ghi lại cái đọc; luật kia đọc lại cái ghi. |
| “Put–Put nghĩa ghi hai lần luôn như nhau.” | Lần ghi sau phải thay thế ảnh hưởng của lần ghi trước **trên focus và các quan sát liên quan**. |
| “Setter có thể tự chuẩn hóa input tùy thích.” | Put–Get có thể bị phá; tách normalize/validation. |
| “Hợp thành generic type đúng thì chắc chắn lawful.” | Mỗi lens thành phần vẫn phải thỏa luật. |
| “Mọi field lồng đều có thể là total lens.” | Field có thể vắng cần optic phù hợp hoặc model invariant. |
| “Lens vào list index nào cũng toàn phần.” | Index ngoài miền không có getter hợp lệ. |
| “Optional field và optional optic là một.” | Focus `Optional<A>` toàn phần khác focus `A` có thể thiếu. |
| “Traversal là lens cho một field.” | Traversal có thể focus nhiều phần tử, lens focus đúng một. |
| “`final` đảm bảo bất biến sâu.” | Mutable nested object vẫn có thể đổi qua alias. |
| “`record` tự tạo mọi lens.” | Record không tự cung cấp lens/withers. |
| “Lens tự tạo persistent collection tối ưu.” | Chi phí do setter và cấu trúc dữ liệu quyết định. |
| “Snapshot trong bộ nhớ chính là dữ liệu DB mới nhất.” | Cần transaction/version/conditional update khi ghi. |
| “CAS callback chỉ chạy một lần.” | Có thể retry; callback cần pure và an toàn khi lặp. |
| “Luật lens thay thế validation nghiệp vụ.” | Lens laws không tự bảo toàn invariant chéo hoặc policy từ môi trường. |
| “Mọi hai lens đều giao hoán.” | Chỉ những cập nhật độc lập, có điều kiện, mới có thể giao hoán. |
| “Phải dùng lens để code mang phong cách hàm.” | Dùng abstraction khi giải quyết độ phức tạp thật sự. |

## 36. Checklist trước khi dùng lens trong hệ thống

1. **Source `S` và focus `A` có được xác định rõ không?**
2. **Focus có hiện diện đúng một lần cho mọi nguồn hợp lệ không?**
3. **Getter có trả focus ổn định, không tự gọi I/O hoặc mutate không?**
4. **Setter có trả source mới thay vì sửa object cũ không?**
5. **Có định nghĩa equality dùng kiểm tra luật không?**
6. **Get–Put có đúng trên nhiều source hợp lệ không?**
7. **Put–Get có đúng với cả focus khác giá trị cũ không?**
8. **Put–Put có đúng khi ghi hai giá trị khác nhau không?**
9. **`modify(id)` có giữ nguyên source theo giá trị không?**
10. **Hợp thành lens có còn qua ba luật không?**
11. **Setter có làm đổi field không liên quan không?**
12. **Getter và setter có dùng cùng representation không?**
13. **Có normalize/truncate/clamp ngầm trong setter không?**
14. **Miền `null`, rỗng, giá trị biên đã được nêu rõ không?**
15. **Nếu focus vắng, đã cân nhắc optional optic/prism chưa?**
16. **Nếu focus nhiều phần tử, đã cân nhắc traversal/`map` chưa?**
17. **Nếu update có lỗi nghiệp vụ, đã dùng validation/Result phù hợp chưa?**
18. **Có invariant giữa nhiều field cần domain method riêng không?**
19. **Source và focus có bất biến sâu trong thực tế không?**
20. **Có alias mutable từ constructor/getter không?**
21. **Copy constructor có giữ các field ngoài focus không?**
22. **Có hiểu chi phí sao chép dọc đường hoặc copy list không?**
23. **Có cần persistent collection hoặc structural sharing không?**
24. **Có kiểm tra nhu cầu quan sát reference identity không?**
25. **Có tránh side effect trong callback `modify` và CAS update không?**
26. **Có kiểm tra lost update khi thay snapshot đồng thời không?**
27. **Có người sở hữu transaction, authorization và lưu DB không?**
28. **Có property-based tests với generator dữ liệu hợp lệ không?**
29. **Có test riêng invariant nghiệp vụ ngoài lens laws không?**
30. **Lens có làm code dễ hiểu hơn `withX`/domain method hay không?**

## 37. Tổng kết: nhìn, cập nhật và hợp thành có luật

Một immutable lens tối thiểu có hai phép:

```text
get : S -> A
set : (S,A) -> S
```

Từ đó suy ra:

```text
modify(s,f) = set(s, f(get(s)))
```

Ba quy luật cốt lõi:

\[
set(s,get(s)) \simeq s
\]

\[
get(set(s,a)) \simeq a
\]

\[
set(set(s,a_1),a_2) \simeq set(s,a_2)
\]

Khi những quy luật này đúng trên miền hợp lệ, việc đọc/cập nhật một phần cấu trúc trở nên **có thể suy luận, kiểm thử và hợp thành**. Các lens nhỏ như `Lens<Order,Customer>`, `Lens<Customer,Address>` và `Lens<Address,String>` ghép thành `Lens<Order,String>` để đổi city mà vẫn giữ giá trị bản gốc.

**Điểm cần nhớ:** lens là công cụ **mô hình hóa phép truy xuất–cập nhật một focus luôn tồn tại**, không phải cơ chế tự bảo đảm bất biến sâu, validation, transaction hay I/O. Với focus có thể thiếu hoặc nhiều phần tử, phải chọn optic hoặc collection operation phù hợp. Với rule liên quan nhiều field, hãy dùng value object và domain method giữ invariant. Trong Java, **`withX` đơn giản có thể đủ**; lens phát huy tác dụng khi đường cập nhật lồng nhiều tầng và cần tái sử dụng.

**Kết luận:** dữ liệu bất biến giúp những phiên bản giá trị không bị thay đổi từ phía sau; **lens giúp cập nhật từng phần của chúng một cách hợp thành và có luật**. Ba quy luật Get–Put, Put–Get, Put–Put chính là tiêu chuẩn phân biệt một abstraction đọc–ghi đáng tin cậy với một cặp hàm tùy ý. Khi hiểu luật, miền hợp lệ, cấu trúc chia sẻ và ranh giới tác dụng phụ, ta có thể dùng lens như một công cụ FP thực chất để thiết kế phần mềm rõ nghĩa, dễ kiểm chứng và an toàn hơn trước thay đổi.
