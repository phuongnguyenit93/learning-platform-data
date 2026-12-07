# Record để mô hình hóa dữ liệu và giới hạn bất biến nông

Một nguyên tắc quan trọng của **lập trình hàm** là xem dữ liệu như **giá trị**: tạo dữ liệu mới thay vì sửa ngầm dữ liệu đang được nhiều nơi sử dụng. Khi lập trình bằng Java, `record` giúp diễn đạt rất rõ những đối tượng chủ yếu mang dữ liệu, tự sinh nhiều phần mã lặp và hỗ trợ so sánh theo nội dung thành phần. Tuy nhiên, **record không tự làm toàn bộ đồ thị đối tượng trở thành bất biến**.

Hãy xét một tình huống quen thuộc: cấu hình người dùng chứa tên và danh sách vai trò. Trường danh sách của record không thể được gán lại sau khi xây dựng; nhưng nếu danh sách đó là `ArrayList` do bên ngoài giữ, nội dung vẫn có thể bị sửa. Khi ấy một giá trị tưởng như ổn định có thể thay đổi ngay dưới chân những hàm khác — ảnh hưởng đến suy luận thuần, kiểm thử, cache và `equals`/`hashCode`.

Bài thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ học cả cú pháp lẫn **hợp đồng dữ liệu** của record, giới hạn bất biến nông, sao chép phòng vệ, mô hình hóa trạng thái, và đánh đổi khi chọn record trong thiết kế phần mềm theo phong cách hàm.

> **Phiên bản:** Record trở thành tính năng chính thức từ **Java 16** (từng là preview trong Java 14–15). Ví dụ dùng record thông thường nhắm đến Java 16 trở lên; một số ví dụ riêng có `sealed` yêu cầu Java 17 trở lên. Mỗi khối mã nên được hiểu là ví dụ độc lập nếu có tên kiểu trùng nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích record dùng để **mô hình hóa dữ liệu** như thế nào, các thành phần (*components*) tạo ra trường, accessor, constructor và phương thức giá trị nào.
2. Phân biệt **tham chiếu final**, **đối tượng không thể sửa qua một API**, **bất biến nông** (*shallow immutability*) và **bất biến sâu** (*deep immutability*).
3. Chỉ ra rủi ro **aliasing** khi record giữ `List`, `Map`, mảng hoặc đối tượng mutable.
4. Viết **compact canonical constructor** để xác thực và chuẩn hóa giá trị, đồng thời dùng `List.copyOf`, `Map.copyOf`, `Set.copyOf` hay sao chép cấu trúc phù hợp.
5. Hiểu hệ quả của mutable component đối với `equals`, `hashCode`, `toString`, việc dùng record làm khóa `HashMap` và khả năng memoization.
6. Thiết kế thao tác cập nhật dữ liệu theo kiểu **tạo snapshot mới**, không mutate giá trị cũ.
7. Quyết định khi nào nên dùng record, khi nào cần class thường, API tài nguyên có vòng đời, hoặc mô hình dữ liệu lồng nhau có các kiểu bất biến.

## 2. Record là một bản khai báo dữ liệu ngắn gọn

Trước record, một lớp mang dữ liệu thường cần khai báo field, constructor, getter, `equals`, `hashCode` và `toString`. Record cho phép tập trung vào **cấu trúc trạng thái**:

~~~java
public record Point(int x, int y) {}
~~~

Ta có thể tạo, đọc và so sánh hai điểm:

~~~java
Point a = new Point(3, 5);
Point b = new Point(3, 5);

System.out.println(a.x());      // 3
System.out.println(a.y());      // 5
System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // true
System.out.println(a);          // Point[x=3, y=5]
~~~

Các thành phần `x` và `y` trong header record mô tả **trạng thái được công bố**. Record có thể được dùng ở nhiều nơi: kết quả của hàm thuần, tham số truyền giữa các lớp, DTO (*data transfer object*), thông điệp, snapshot hoặc phần tử của một kiểu dữ liệu đại số.

### Những gì Java cung cấp từ header

Đối với `record Point(int x, int y)`, Java tự cung cấp theo đặc tả:

- Hai trường tương ứng với các component; chúng là **`private final`**.
- Accessor công khai `int x()` và `int y()`.
- **Canonical constructor** có tham số tương ứng với các component (nếu không khai báo khác).
- `equals`, `hashCode` và `toString` được tạo theo các component.
- `Point` ngầm kế thừa `java.lang.Record` và là kiểu **`final`**.

Đây là **mô hình ngữ nghĩa**, không phải khẳng định compiler nhất thiết sinh mã nguồn Java y hệt một lớp do ta tự viết.

~~~java
// Sử dụng:
Point point = new Point(1, 2);
int x = point.x();

// KHÔNG có accessor kiểu JavaBean do record tự sinh:
// point.getX(); // Không biên dịch nếu không tự khai báo getX().

// Không được gán lại component sau khi xây dựng:
// point.x = 10; // Không biên dịch.
~~~

**Record không chỉ là cách viết tắt cho một mutable POJO.** Nó thể hiện hợp đồng «dữ liệu của bản ghi được mô tả bởi các component», với một tập hạn chế có chủ đích trong ngôn ngữ Java.

## 3. Cấu trúc record và ranh giới với class thông thường

~~~java
public record Product(
    String sku,
    String name,
    long priceInCents
) {
    public boolean isFree() {
        return priceInCents == 0L;
    }

    public Product renamed(String newName) {
        return new Product(sku, newName, priceInCents);
    }
}
~~~

Record vẫn có thể có:

- Phương thức instance để diễn đạt **hành vi liên quan dữ liệu**.
- Phương thức/static field, khai báo kiểu lồng nhau và interface được implement.
- Canonical constructor, compact constructor hoặc constructor phụ hợp lệ.

Nhưng record có những hạn chế:

| Khả năng | Record Java |
|---|---|
| Tự động có trường thành phần `private final` | Có |
| Kế thừa một lớp ứng dụng bất kỳ | Không; ngầm extends `Record` |
| Được lớp khác mở rộng | Không; record là `final` |
| Implement interface | Có |
| Khai báo thêm instance field ngoài các component | Không |
| Khai báo thêm static field/method | Có, theo quy tắc thông thường |
| Có instance initializer | Không |
| Tự khai báo phương thức instance và accessor hợp lệ | Có |

**Không nên dùng record cho mọi đối tượng.** Một connection, transaction hoặc đối tượng có vòng đời và identity thường cần mô hình khác. Record phù hợp nhất khi trạng thái là **dữ liệu được công bố rõ ràng**, chứ không phải một thực thể quản lý tài nguyên mutable với nhiều bước chuyển trạng thái.

## 4. Từ khóa final chỉ bảo vệ việc gán tham chiếu

Giả sử một record chứa danh sách:

~~~java
import java.util.List;

public record UserRoles(String username, List<String> roles) {}
~~~

Trường `roles` là `final`, nên ta không thể thay nó bằng một danh sách khác sau khi tạo record. Nhưng **đối tượng list đang được trỏ tới** vẫn có thể mutable:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(List.of("reader"));
UserRoles user = new UserRoles("linh", input);

// Không có setter cho record component:
// user.roles = List.of("admin"); // Sai.

input.add("admin");
System.out.println(user.roles()); // [reader, admin]

user.roles().remove("reader");
System.out.println(input);        // [admin]
~~~

Hai biến `input` và `user.roles()` trỏ tới **cùng một đối tượng `ArrayList`**. Không có sự gán lại trường `roles` nào xảy ra: chỉ có **mutation vào nội dung của object**.

Đây là **bất biến nông** (*shallow immutability*):

\[
\text{final reference}\ \not\Rightarrow\
\text{immutable referenced object}.
\]

### Sơ đồ aliasing

~~~text
          input ─────────────┐
                            ▼
                      ArrayList#42
                      ["reader"]
                            ▲
                            │
       user.roles ──────────┘

Sau input.add("admin"):
       cả hai đường đều nhìn thấy ["reader", "admin"].
~~~

**Bất biến sâu** yêu cầu cả các đối tượng còn có thể quan sát được qua record không bị sửa theo cách phá hợp đồng. Đây không phải tính năng tự động của `record`; nó phải được **thiết kế theo từng component**.

## 5. Hai lối lọt mutation: lúc tạo và lúc đọc

Có hai kiểu rò rỉ tham chiếu thường gặp:

1. **Đầu vào** (*incoming alias*): constructor giữ tham chiếu mutable do bên ngoài truyền vào.
2. **Đầu ra** (*outgoing alias*): accessor trả lại tham chiếu mutable mà bên ngoài có thể sửa.

~~~java
record Team(String name, List<String> members) {}

List<String> source = new ArrayList<>();
Team team = new Team("A", source);

source.add("Minh");       // Sửa qua incoming alias.
team.members().add("Lan"); // Sửa qua outgoing alias.
~~~

Ở cả hai trường hợp, `Team` vẫn có cùng tham chiếu object, nhưng **giá trị quan sát được** thay đổi theo thời gian. Điều đó làm yếu khả năng suy luận như với một hàm thuần:

~~~java
int originalCount = team.members().size();
// Một đoạn code khác sửa source.
int laterCount = team.members().size();
// Hai lần có thể khác nhau dù 'team' vẫn là cùng reference.
~~~

Để giảm rủi ro, không đủ chỉ khai báo field là `final`. Ta cần quyết định **quyền sở hữu và khả năng sửa** của các đối tượng được giữ trong record.

## 6. Sao chép phòng vệ bằng List.copyOf

Một lựa chọn thực dụng cho danh sách các phần tử bất biến là **copy ngay trong constructor**:

~~~java
import java.util.List;
import java.util.Objects;

public record SafeUserRoles(
    String username,
    List<String> roles
) {
    public SafeUserRoles {
        username = Objects.requireNonNull(username, "username");
        roles = List.copyOf(Objects.requireNonNull(roles, "roles"));
    }
}
~~~

Đây là **compact canonical constructor**. Ta viết thân constructor mà không cần liệt kê lại toàn bộ danh sách tham số. Với các component, Java sẽ gán giá trị tham số (có thể đã được chuẩn hóa hoặc thay bằng snapshot) cho trường tương ứng theo quy tắc của compact constructor.

Thử nghiệm:

~~~java
List<String> external = new ArrayList<>(List.of("reader"));
SafeUserRoles safe = new SafeUserRoles("linh", external);

external.add("admin");
System.out.println(safe.roles()); // [reader]

// List.copyOf trả một danh sách không cho phép sửa qua API List.
// safe.roles().add("writer"); // Ném UnsupportedOperationException.
~~~

`List.copyOf` được thiết kế để trả một **unmodifiable list** chứa các phần tử tương ứng tại thời điểm lấy snapshot. Với đầu vào mutable thông thường, thay đổi nội dung danh sách nguồn sau đó không làm thay đổi danh sách snapshot.

### Những lưu ý chính xác về List.copyOf

- Danh sách nguồn `null` gây `NullPointerException`.
- **Phần tử `null`** trong danh sách cũng không được chấp nhận.
- Danh sách trả về **không cho phép thêm/xóa/sửa phần tử bằng các thao tác List**.
- Java **không cam kết luôn tạo một object mới**: có thể tái sử dụng một danh sách đã là unmodifiable phù hợp.
- **Chỉ sao chép cấu trúc danh sách**; không tự clone hay deep-copy đối tượng phần tử.

Vì vậy, nói «`List.copyOf` luôn deep copy» là **sai**. Nó giải quyết một lớp rủi ro aliasing, nhưng cần thêm điều kiện về **các phần tử được chứa**.

## 7. Compact constructor: kiểm tra và chuẩn hóa bất biến

Record có thể xác thực miền dữ liệu và chuẩn hóa tham số trước khi trạng thái cuối cùng được cố định:

~~~java
import java.util.List;
import java.util.Objects;

public record Account(
    String id,
    String displayName,
    List<String> permissions
) {
    public Account {
        id = Objects.requireNonNull(id, "id").trim();
        displayName = Objects.requireNonNull(
            displayName, "displayName"
        ).trim();
        permissions = List.copyOf(
            Objects.requireNonNull(permissions, "permissions")
        );

        if (id.isEmpty()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        if (displayName.isEmpty()) {
            throw new IllegalArgumentException(
                "displayName must not be blank"
            );
        }
    }
}
~~~

Ví dụ:

~~~java
Account account = new Account(
    "  U-07 ",
    "  An  ",
    List.of("READ")
);

System.out.println(account.id());          // U-07
System.out.println(account.displayName()); // An
~~~

Hợp đồng được thiết lập khi **constructor thành công**:

- `id` và `displayName` không `null`, không rỗng sau khi cắt khoảng trắng.
- `permissions` không null, không chứa phần tử null và không thể sửa cấu trúc qua accessor.
- Sau đó không có API gán lại các component.

### Quy tắc quan trọng của compact constructor

~~~java
record NonNegative(int value) {
    NonNegative {
        if (value < 0) {
            throw new IllegalArgumentException("value < 0");
        }

        // Giá trị tham số được dùng để khởi tạo trường về cuối.
        // Không gán this.value ở đây.
    }
}
~~~

Trong compact constructor, ta **không gán trực tiếp** `this.value`; việc khởi tạo các component field được Java thực hiện theo quy tắc của constructor này. Có thể **gán lại tham số component** để chuẩn hóa, như `id = id.trim()`, miễn là hợp đồng Java được tuân thủ.

Một compact constructor có phạm vi truy cập hợp lệ theo record; ví dụ trên là record package-private. Với record public, canonical constructor công bố tương ứng cần có mức truy cập public.

## 8. Constructor phụ phải ủy quyền cho canonical constructor

Record có thể cung cấp constructor bổ sung để tạo giá trị thuận tiện hơn, nhưng constructor không phải canonical phải **gọi constructor khác của cùng record**, dẫn cuối cùng đến canonical constructor.

~~~java
import java.util.List;

public record Settings(
    String locale,
    List<String> features
) {
    public Settings {
        features = List.copyOf(features);
    }

    public Settings(String locale) {
        this(locale, List.of());
    }

    public Settings() {
        this("vi");
    }
}
~~~

~~~java
Settings a = new Settings();
Settings b = new Settings("en");
Settings c = new Settings("fr", List.of("search"));

System.out.println(a.locale());   // vi
System.out.println(b.features()); // []
~~~

Điểm đáng giá của đường ủy quyền là **mọi giá trị đều đi qua cùng quy tắc bảo vệ** ở canonical constructor. Không nên tạo những cách khởi tạo khác nhau khiến một số instance bỏ qua việc xác thực hoặc sao chép phòng vệ.

## 9. List.copyOf không làm các phần tử trở nên bất biến

Giả sử danh sách chứa **đối tượng mutable**:

~~~java
import java.util.List;

final class MutableNote {
    private String text;

    MutableNote(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    void rename(String newText) {
        text = newText;
    }
}

record Notes(List<MutableNote> values) {
    Notes {
        values = List.copyOf(values);
    }
}
~~~

Mặc dù danh sách không thể thêm/xóa, **đối tượng phần tử vẫn có thể đổi nội dung**:

~~~java
MutableNote note = new MutableNote("draft");
Notes notes = new Notes(List.of(note));

note.rename("published");
System.out.println(notes.values().get(0).text()); // published

notes.values().get(0).rename("archived");
System.out.println(note.text()); // archived
~~~

`Notes` bất biến ở **cấu trúc danh sách** nhưng chưa bất biến sâu. Có hai đường xử lý:

1. Dùng phần tử vốn bất biến, chẳng hạn `String`, `BigInteger` hoặc các record có toàn bộ thành phần quan sát được bất biến.
2. **Chuyển mỗi phần tử mutable thành snapshot bất biến** trước khi lưu vào record.

~~~java
import java.util.List;

record NoteSnapshot(String text) {}

record SafeNotes(List<NoteSnapshot> values) {
    SafeNotes {
        values = List.copyOf(values);
    }

    static SafeNotes fromMutable(List<MutableNote> source) {
        List<NoteSnapshot> snapshots = source.stream()
            .map(note -> new NoteSnapshot(note.text()))
            .toList();
        return new SafeNotes(snapshots);
    }
}
~~~

Khi xây `NoteSnapshot` từ `String`, dữ liệu được giữ không còn tham chiếu tới `MutableNote`. Lưu ý: chính sách «snapshot» phải xem xét **những thuộc tính nào có thể quan sát được**; nếu phần tử có nested mutable object khác, chỉ sao chép `text` chưa bao phủ toàn bộ mô hình mong muốn.

## 10. Map.copyOf và Set.copyOf: sao chép nông các collection khác

Ý tưởng tương tự áp dụng với `Map` và `Set`:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

record AccessPolicy(
    Map<String, Integer> limits,
    Set<String> allowedActions
) {
    AccessPolicy {
        limits = Map.copyOf(Objects.requireNonNull(limits));
        allowedActions = Set.copyOf(
            Objects.requireNonNull(allowedActions)
        );
    }
}
~~~

Khi các **key, value và phần tử** là kiểu bất biến như `String`/`Integer`, cấu trúc `AccessPolicy` có thể dùng như một snapshot ổn định. Nếu value là `ArrayList` hoặc một object mutable, `Map.copyOf` không deep-copy chúng.

| Công cụ | Sao chép/cố định cái gì? | Không làm gì? |
|---|---|---|
| `List.copyOf(source)` | Danh sách không sửa được và các phần tử hiện có | Không clone mỗi phần tử |
| `Set.copyOf(source)` | Tập không sửa được | Không clone phần tử; không bảo đảm thứ tự duyệt |
| `Map.copyOf(source)` | Bản đồ không sửa được | Không clone key/value; không bảo đảm thứ tự duyệt |
| `Collections.unmodifiableList(source)` | Cung cấp **view** cấm sửa qua wrapper | Không tách nội dung khỏi mutable backing list |

Các phương thức `copyOf` không chấp nhận phần tử null theo hợp đồng tương ứng; với `Map`, key/value null không hợp lệ. `Set.copyOf` có thể gặp các phần tử bằng nhau trong nguồn và chọn một đại diện không được quy định; đừng dùng cách này nếu cần giữ số lần lặp hoặc thứ tự.

### Khác biệt snapshot và view

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
~~~

**View không sửa được** chỉ bảo vệ trước thao tác qua view, không bảo đảm dữ liệu nền không bị sửa qua một alias khác. Với thiết kế snapshot, `copyOf` thường phù hợp hơn `unmodifiableList` đặt lên một collection mutable do bên ngoài sở hữu.

## 11. Mảng là trường hợp đặc biệt dễ làm sai

Java array là **mutable**, và `final byte[]` chỉ ngăn gán lại tham chiếu, không cấm sửa phần tử.

~~~java
record Payload(byte[] bytes) {}

byte[] source = {1, 2, 3};
Payload payload = new Payload(source);

source[0] = 9;
System.out.println(payload.bytes()[0]); // 9

payload.bytes()[1] = 8;
System.out.println(source[1]); // 8
~~~

Để che các alias bên ngoài, một record chứa array có thể **clone ở hai hướng**:

~~~java
import java.util.Objects;

record SafePayload(byte[] bytes) {
    SafePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

~~~java
byte[] raw = {1, 2, 3};
SafePayload safe = new SafePayload(raw);

raw[0] = 9;
System.out.println(safe.bytes()[0]); // 1

byte[] obtained = safe.bytes();
obtained[1] = 8;
System.out.println(safe.bytes()[1]); // 2
~~~

Sao chép ở **constructor** chặn mutation từ nguồn; sao chép ở **accessor** chặn mutation từ người đọc. Với array **đa chiều hoặc chứa object mutable**, `clone()` cũng chỉ là **shallow copy**, chưa đủ để đảm bảo tính bất biến sâu.

### Bẫy: record mặc định không so sánh nội dung array

~~~java
SafePayload a = new SafePayload(new byte[]{1, 2});
SafePayload b = new SafePayload(new byte[]{1, 2});

System.out.println(a.equals(b)); // false!
~~~

Hai array riêng biệt có cùng các byte nhưng `equals` mặc định của record **so sánh array theo tham chiếu**, tương tự `Object.equals` đối với array. Việc override accessor để trả bản clone **không thay đổi** cách record mặc định tính `equals`/`hashCode` trên component field.

Nếu giá trị của miền dữ liệu thực sự là **nội dung các byte**, có thể:

- Ưu tiên một **kiểu bất biến bọc byte** có hợp đồng so sánh nội dung.
- Hoặc định nghĩa `equals` và `hashCode` cùng dùng `Arrays.equals`/`Arrays.hashCode`.

~~~java
import java.util.Arrays;
import java.util.Objects;

record ContentBytes(byte[] bytes) {
    ContentBytes {
        bytes = Objects.requireNonNull(bytes).clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof ContentBytes that
                && Arrays.equals(this.bytes, that.bytes));
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

Khi override phương thức giá trị, phải giữ **tính nhất quán giữa `equals` và `hashCode`**. Với array đa chiều hoặc object có vòng lặp tham chiếu, chính sách so sánh/sao chép cần thiết kế sâu hơn; đừng mặc định chỉ đổi `Objects.equals` sang `Arrays.equals` là giải quyết mọi thứ.

## 12. equals, hashCode và toString của record diễn đạt điều gì?

Với những component thông thường, record tạo ra **so sánh theo từng component**, thay vì dựa vào danh tính object:

~~~java
record Money(String currency, long cents) {}

Money a = new Money("VND", 25_000);
Money b = new Money("VND", 25_000);
Money c = new Money("USD", 25_000);

System.out.println(a == b);      // false: hai object khác nhau
System.out.println(a.equals(b)); // true: cùng nội dung component
System.out.println(a.equals(c)); // false
~~~

Khái niệm quan trọng:

- `==` trên hai biến object kiểm tra **danh tính tham chiếu**.
- `equals` được record tạo để xét **nội dung các component** theo quy tắc của Java.
- `hashCode` phải phù hợp với `equals`: hai object bằng nhau cần có cùng hash code.
- `toString` cung cấp biểu diễn dễ đọc của tên record và các component.

Tuy vậy, «theo nội dung component» **không có nghĩa deep equality cho mọi kiểu component**. Với `String` và `List<String>` bất biến, quy tắc sẵn có có thể phù hợp. Với array hoặc object có `equals` dựa trên identity, kết quả sẽ khác kỳ vọng nếu người thiết kế tưởng rằng Java tự so sánh sâu.

### Không dựa vào định dạng toString để lưu dữ liệu

~~~java
record OrderSummary(String id, long totalInCents) {}

System.out.println(new OrderSummary("O-1", 3000));
// OrderSummary[id=O-1, totalInCents=3000]
~~~

`toString` hữu ích để gỡ lỗi; nó **không phải định dạng lưu trữ hoặc giao thức serialization ổn định**, và có thể làm lộ dữ liệu nhạy cảm nếu dùng trực tiếp trong log. Với giao tiếp ngoài hệ thống, nên dùng một format và schema được quản lý rõ.

## 13. Mutable component làm hỏng giả định về khóa HashMap

Một trường hợp nguy hiểm là dùng record chứa collection mutable làm **khóa hash**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BasketKey(List<String> products) {}

List<String> products = new ArrayList<>(List.of("book"));
BasketKey key = new BasketKey(products);

Map<BasketKey, String> values = new HashMap<>();
values.put(key, "quote-01");

products.add("pen"); // Nội dung dùng tính equals/hashCode thay đổi.

// Việc tra cứu qua key có thể thất bại vì key hash đã thay đổi.
System.out.println(values.get(key)); // Không nên dựa vào kết quả này.
~~~

`HashMap` dựa vào hash code để định vị bucket. Nếu nội dung được dùng tính `hashCode` bị sửa **sau khi chèn key**, quy tắc tra cứu có thể không còn ổn định. Dù record object vẫn là **cùng tham chiếu**, đó không phải một khóa hash an toàn.

Thiết kế tốt hơn:

~~~java
record StableBasketKey(List<String> products) {
    StableBasketKey {
        products = List.copyOf(products);
    }
}

List<String> original = new ArrayList<>(List.of("book"));
StableBasketKey stableKey = new StableBasketKey(original);

Map<StableBasketKey, String> quotes = new HashMap<>();
quotes.put(stableKey, "quote-01");

original.add("pen");
System.out.println(quotes.get(stableKey)); // quote-01
~~~

Ví dụ này ổn định vì danh sách chứa **`String` bất biến** và bản thân cấu trúc list đã được snapshot. Nếu danh sách chứa object mutable có `hashCode` thay đổi, chỉ `List.copyOf` vẫn chưa đủ.

### Tác động tới memoization

Memoization giả định cùng đầu vào giá trị dẫn tới kết quả tương đương (trong phạm vi chính sách cache). Nếu record đầu vào có thành phần mutable, một lần thay đổi ngầm có thể làm cache **trả kết quả lỗi thời** hoặc **không tìm được mục cache**, tùy chiến lược khóa.

Không xem `record` hoặc `final` là «chứng nhận purity». Hàm xử lý record vẫn cần được đánh giá theo **mọi dữ liệu và hiệu ứng mà nó quan sát**.

## 14. Bất biến sâu cần được định nghĩa theo miền dữ liệu

Hãy so sánh ba thiết kế:

~~~java
record A(List<String> items) {}

record B(List<String> items) {
    B {
        items = List.copyOf(items);
    }
}

record C(List<NoteSnapshot> items) {
    C {
        items = List.copyOf(items);
    }
}
~~~

| Thiết kế | Có chặn thay cấu trúc List từ bên ngoài? | Có bảo đảm toàn bộ dữ liệu ổn định? |
|---|---|---|
| `A` | Không | Không |
| `B` | Có, với snapshot từ nguồn mutable | Có nếu `String` được dùng và không có thành phần khác mutable |
| `C` | Có, với snapshot từ nguồn mutable | Có nếu bản thân `NoteSnapshot` thực sự bất biến |

Mẫu `B` và `C` giúp giảm nguồn mutation, nhưng một model lớn có thể chứa **đồ thị object**, vòng tham chiếu, handle, cache mutable hoặc object của thư viện ngoài. Không có nút bấm «deep immutable» áp dụng đúng cho tất cả:

1. Xác định **những thuộc tính nào có ý nghĩa** trong trạng thái.
2. Xác định **ai có thể giữ alias** tới từng đối tượng.
3. Dùng kiểu vốn bất biến cho các giá trị nguyên tử.
4. Sao chép đúng **tầng mutable cần bảo vệ**.
5. Không lộ reference mutable qua accessor hoặc phương thức khác.
6. Kiểm chứng quy tắc đối với nested elements và data được thay đổi từ bên ngoài.

**Bất biến sâu là một hợp đồng thiết kế**, không chỉ là một thuộc tính cú pháp của record.

## 15. Record hỗ trợ cập nhật theo kiểu tạo giá trị mới

Record không có setter tự sinh, nên thay vì:

~~~java
// Không có setter tự sinh:
// order.setQuantity(10);
~~~

ta tạo một record mới:

~~~java
record OrderLine(
    String sku,
    int quantity,
    long unitPriceInCents
) {
    OrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPriceInCents < 0) {
            throw new IllegalArgumentException("negative price");
        }
    }

    OrderLine withQuantity(int newQuantity) {
        return new OrderLine(sku, newQuantity, unitPriceInCents);
    }

    long subtotalInCents() {
        return Math.multiplyExact(quantity, unitPriceInCents);
    }
}

OrderLine original = new OrderLine("P-01", 2, 5_000);
OrderLine updated = original.withQuantity(3);

System.out.println(original.quantity()); // 2
System.out.println(updated.quantity());  // 3
System.out.println(updated.subtotalInCents()); // 15000
~~~

Đây là **cập nhật bất biến** theo phong cách hàm. Hàm `withQuantity` và `subtotalInCents` chỉ dựa vào các thành phần dữ liệu (khi chúng ổn định) và không thay đổi instance cũ.

### Vì sao không chỉnh field trực tiếp?

Tạo snapshot mới giúp:

- Dễ so sánh trạng thái trước/sau.
- Giảm rủi ro một lời gọi sửa dữ liệu mà caller khác đang đọc.
- Hỗ trợ cách suy luận đầu vào → đầu ra của hàm thuần.
- Dễ xây pipeline `map`/`filter`/`reduce` hoặc xử lý trạng thái theo kiểu không phá dữ liệu cũ.

Nhưng **không miễn phí**: số lần cấp phát và copy các cấu trúc lớn có thể đáng kể. Trong trường hợp cần tối ưu, có thể dùng cấu trúc persistent data structures hoặc mutation cục bộ có kiểm soát để tạo snapshot bất biến ở ranh giới.

## 16. Record là kiểu tích; sealed hierarchy giúp mô hình hóa lựa chọn

Về mặt mô hình dữ liệu, record với các component có thể được xem như một **kiểu tích** (*product type*):

\[
\operatorname{Point}=\operatorname{Int}\times\operatorname{Int}.
\]

Nó nói rằng một giá trị `Point` có **cả** tọa độ `x` **và** `y`.

Nhưng đôi khi dữ liệu có các trường hợp **hoặc cái này, hoặc cái kia** (*sum type*). Với Java 17 trở lên, có thể kết hợp `sealed interface` và record:

~~~java
sealed interface PaymentResult
    permits Paid, Declined {}

record Paid(String transactionId, long amountInCents)
    implements PaymentResult {}

record Declined(String reason)
    implements PaymentResult {}
~~~

Mỗi instance là một trong những trường hợp đã khai báo:

~~~java
PaymentResult paid = new Paid("T-01", 50_000);
PaymentResult declined = new Declined("Insufficient funds");
~~~

Mô hình này giống ý tưởng **algebraic data types (ADT)**:

\[
\operatorname{PaymentResult}
=\operatorname{Paid}\;+\;\operatorname{Declined}.
\]

Nó giúp **đưa trạng thái hợp lệ vào kiểu dữ liệu**, thay vì tạo một object có hàng loạt field nullable và ngầm dùng vài tổ hợp cụ thể:

~~~java
// Thiết kế khó suy luận:
record PaymentResponse(
    boolean successful,
    String transactionId,
    String declineReason
) {}
// Có thể tạo successful=true nhưng declineReason vẫn khác null.
~~~

Với các record riêng, ta phân biệt các nhánh bằng kiểu. Tuy vậy, record **không tự xác minh mọi invariant của mỗi nhánh**: chẳng hạn `Paid` vẫn cần kiểm tra `transactionId` và số tiền nếu đó là quy tắc nghiệp vụ.

## 17. Đưa kiểm tra dữ liệu về biên tạo record

Một record là nơi thích hợp để xác thực các bất biến **có thể xác định chỉ từ các component**:

~~~java
import java.util.Objects;

record EmailAddress(String value) {
    EmailAddress {
        value = Objects.requireNonNull(value).trim();
        if (!value.contains("@")) {
            throw new IllegalArgumentException("invalid email");
        }
    }
}
~~~

Ví dụ này chỉ minh họa quy tắc kiểm tra tối giản, **không phải bộ kiểm tra địa chỉ email đầy đủ**. Với validation phức tạp, cần đặc tả miền rõ ràng và quy trình riêng.

### Constructor ném lỗi hay trả kiểu lỗi?

Constructor Java có thể ném `IllegalArgumentException` khi dữ liệu không hợp lệ. Nếu dữ liệu đi từ người dùng và lỗi là một **kết quả dự kiến**, ứng dụng có thể dùng một **factory** trả kiểu kết quả có lỗi thay vì dựa toàn bộ vào exception:

~~~java
record ParseResult<T>(
    T value,
    String error
) {
    static <T> ParseResult<T> success(T value) {
        return new ParseResult<>(value, null);
    }

    static <T> ParseResult<T> failure(String error) {
        return new ParseResult<>(null, error);
    }
}
~~~

Đây chỉ là mô hình minh họa; nó còn cho phép các trạng thái không mong muốn như cả `value` và `error` cùng khác null. Trong code thực tế, nên chọn kiểu **Result/Either có các nhánh được phân biệt** (ví dụ sealed hierarchy), để hạn chế trạng thái bất hợp lệ ngay trong kiểu.

Điểm quan trọng: **record không quyết định chính sách xử lý lỗi**. Ta cần phân biệt xác thực ở biên, lỗi nghiệp vụ dự kiến và lỗi lập trình. Điều đó gắn với tư duy lập trình hàm về **mô hình hóa lỗi thành dữ liệu** khi phù hợp.

## 18. Mô hình một pipeline thuần trên record

Khi record giữ toàn bộ dữ liệu quan sát được dưới dạng bất biến, ta có thể biến đổi và tổng hợp bằng hàm thuần:

~~~java
import java.util.List;

record InvoiceLine(
    String sku,
    int quantity,
    long unitPriceInCents
) {
    long subtotal() {
        return Math.multiplyExact(quantity, unitPriceInCents);
    }
}

record Invoice(
    String id,
    List<InvoiceLine> lines
) {
    Invoice {
        lines = List.copyOf(lines);
    }

    long totalInCents() {
        return lines.stream()
            .mapToLong(InvoiceLine::subtotal)
            .reduce(0L, Math::addExact);
    }
}
~~~

~~~java
Invoice invoice = new Invoice(
    "INV-01",
    List.of(
        new InvoiceLine("A", 2, 3_000),
        new InvoiceLine("B", 1, 5_000)
    )
);

System.out.println(invoice.totalInCents()); // 11000
~~~

Vì `lines` là unmodifiable list của các `InvoiceLine` có component bất biến (trong ví dụ), tổng tiền không thay đổi do một lời gọi từ bên ngoài âm thầm mutate list. Sử dụng `Math.multiplyExact`/`Math.addExact` khiến **tràn số nguyên** được báo bằng exception thay vì lặng lẽ đổi kết quả.

### Tách functional core khỏi tác dụng phụ

~~~java
// Core xử lý dữ liệu:
long computeTotal(Invoice invoice) {
    return invoice.totalInCents();
}

// Ở biên ứng dụng (chữ ký minh họa):
// Invoice invoice = repository.load(invoiceId);
// long total = computeTotal(invoice);
// paymentGateway.charge(total);
~~~

Record giúp **lõi tính toán** có đầu vào rõ. Nhưng truy vấn repository hay gửi lệnh thanh toán vẫn có I/O, timeout, quyền truy cập và chính sách lỗi. **Bản thân record không làm tác dụng phụ biến mất**; nó chỉ góp phần làm dữ liệu được truyền qua ranh giới ổn định và dễ suy luận.

## 19. Sao chép dữ liệu: không nên nhầm với clone sâu mọi thứ

Khi gặp cấu trúc lớn, thiết kế bất biến thường có đánh đổi:

| Cách làm | Lợi ích | Giới hạn |
|---|---|---|
| Truyền trực tiếp mutable collection | Ít copy, cấp phát thấp | Dễ rò rỉ alias và làm biến động dữ liệu |
| `Collections.unmodifiableList` | Chặn sửa qua wrapper | View vẫn nhìn thấy mutation từ nguồn |
| `List.copyOf` | Snapshot cấu trúc; accessor không cho sửa | Nông; element mutable vẫn đổi được |
| Map từng element sang record bất biến | Kiểm soát dữ liệu sâu hơn | Phải xác định đúng tầng mutable; có chi phí |
| Sao chép array ở constructor và accessor | Chặn sửa array một chiều từ hai phía | Tốn copy; equals/hashCode vẫn cần xử lý |
| Persistent collections | Chia sẻ cấu trúc giữa các phiên bản dữ liệu | Thêm thư viện/độ phức tạp; không tự bất biến hóa phần tử |

Không có lựa chọn tốt nhất cho mọi tình huống. Một DTO nhỏ được truyền qua nhiều luồng xử lý thường hưởng lợi lớn từ tính bất biến. Một phép xử lý cục bộ với dữ liệu khổng lồ có thể dùng mutation **trong phạm vi sở hữu độc quyền**, sau đó xuất ra snapshot bất biến rõ ràng.

### Sao chép không giải quyết mọi vấn đề đồng thời

Nếu một mutable list đang được sửa **đồng thời** trong lúc snapshot, chỉ gọi `List.copyOf` không tự bảo đảm một snapshot nhất quán theo mọi mô hình concurrency. Cần **đồng bộ, snapshot tại ranh giới sở hữu hoặc dùng cấu trúc dữ liệu có hợp đồng concurrent** phù hợp.

Lập trình hàm giảm chia sẻ mutable state nhưng không tự đảm bảo an toàn đa luồng khi đầu vào ban đầu vẫn có alias có thể sửa.

## 20. Record và DTO, entity, domain value object

Record thường thích hợp cho:

- **Value object**: `Point`, `Money`, `DateRange` nếu invariant được xác thực.
- **Thông điệp / response / DTO** mang dữ liệu qua ranh giới rõ.
- **Snapshot cấu hình** sau khi đọc và chuẩn hóa nguồn ngoài.
- **Kết quả phép tính** được dựng mới ở mỗi bước.
- **Nhánh dữ liệu của ADT**, kết hợp sealed interface khi phù hợp.

Record có thể không phù hợp khi cần:

- **Danh tính thực thể độc lập với mọi field**: hai thực thể có cùng thuộc tính chưa chắc là cùng thực thể nghiệp vụ.
- **State mutable có vòng đời**: session, listener, file handle, connection hoặc lock.
- **Kế thừa một lớp cha cụ thể** hoặc mô hình mutable bean với setter.
- **Ràng buộc framework** yêu cầu constructor rỗng, proxy subclass hoặc field mutation; nhiều mô hình ORM/JPA managed entity truyền thống có những yêu cầu như vậy.

Không có kết luận «record không dùng được với mọi framework». Nhiều thư viện hỗ trợ record làm DTO, projection hoặc cấu trúc dữ liệu theo mức phiên bản và cấu hình riêng. Chỉ cần **kiểm tra hợp đồng framework** thay vì mặc định record thay thế an toàn mọi entity class.

### Value equality không phải identity nghiệp vụ

~~~java
record CustomerSnapshot(
    String customerId,
    String displayName
) {}

CustomerSnapshot oldVersion =
    new CustomerSnapshot("C-1", "An");
CustomerSnapshot newVersion =
    new CustomerSnapshot("C-1", "Bình");

System.out.println(oldVersion.equals(newVersion)); // false
System.out.println(
    oldVersion.customerId().equals(newVersion.customerId())
); // true
~~~

Hai snapshot có cùng **customerId** nhưng nội dung khác nhau. Nếu nghiệp vụ cần nhận diện cùng khách hàng qua các phiên bản, hãy so **ID miền**, không mặc định `record.equals` là phép so sánh danh tính thực thể.

## 21. Những hiểu lầm phổ biến

| Nhận định dễ nhầm | Cách hiểu đúng |
|---|---|
| «Record mặc định deep immutable» | Chỉ field của component là final; object tham chiếu vẫn có thể mutable |
| «final List bảo đảm không ai thêm phần tử» | Final chỉ ngăn gán lại tham chiếu, không cấm List mutation |
| «List.copyOf deep-copy mọi phần tử» | Nó tạo unmodifiable snapshot cấu trúc, không clone từng element |
| «Collections.unmodifiableList là snapshot độc lập» | Đó là view, có thể phản ánh mutation từ backing list |
| «Getter của record luôn che alias mutable» | Accessor mặc định trả component reference |
| «Đã clone array trong constructor thì an toàn» | Accessor mặc định vẫn có thể trả array để sửa |
| «Record.equals so sánh sâu mảng» | Array thường được so theo tham chiếu nếu không tùy biến |
| «toString là dạng JSON/serialization chuẩn» | Không; đó là biểu diễn hỗ trợ quan sát/debug |
| «Record có thể thêm instance field để lưu cache» | Record không cho khai báo thêm instance field ngoài component |
| «Hai record có cùng ID là cùng entity» | `equals` mặc định xét toàn bộ component, ID nghiệp vụ là câu hỏi khác |
| «Tạo record mới không tốn chi phí» | Có cấp phát/copy; cần cân nhắc trên đường nóng |
| «Dùng record chắc chắn hàm thuần» | Hàm vẫn có thể đọc I/O, thời gian, mutable component hoặc global state |

## 22. Kiểm thử hợp đồng bất biến

Kiểm thử record nên bao phủ **trạng thái tạo được**, **dữ liệu đầu vào mutable**, **accessor** và **so sánh giá trị**.

### Một ví dụ với Java assertions

~~~java
import java.util.ArrayList;
import java.util.List;

class RecordTest {
    public static void main(String[] args) {
        List<String> external = new ArrayList<>(List.of("reader"));
        SafeUserRoles user = new SafeUserRoles("linh", external);

        external.add("admin");
        assert user.roles().equals(List.of("reader"));

        boolean rejectedMutation = false;
        try {
            user.roles().add("writer");
        } catch (UnsupportedOperationException expected) {
            rejectedMutation = true;
        }
        assert rejectedMutation;

        SafeUserRoles same = new SafeUserRoles(
            "linh", List.of("reader")
        );
        assert user.equals(same);
        assert user.hashCode() == same.hashCode();
    }
}
~~~

Chạy ví dụ có `assert` bằng Java 16+ với tùy chọn `-ea` để bật assertion; trong dự án thực tế, dùng JUnit hoặc bộ kiểm thử phù hợp sẽ tiện hơn. Thêm test cho:

- Constructor từ chối `null` hoặc dữ liệu vi phạm invariant.
- List nguồn đổi sau khi xây record.
- Người đọc cố mutate list/array trả ra từ accessor.
- Các phần tử nested mutable có được snapshot thực sự hay không.
- Hai snapshot cùng nội dung có `equals`/`hashCode` nhất quán.
- Mutable component có làm biến động khóa cache hoặc `HashMap` hay không.

### Kiểm tra sao chép array

~~~java
byte[] data = {1, 2, 3};
ContentBytes bytes = new ContentBytes(data);

data[0] = 99;
assert bytes.bytes()[0] == 1;

byte[] readBack = bytes.bytes();
readBack[1] = 88;
assert bytes.bytes()[1] == 2;

assert bytes.equals(new ContentBytes(new byte[]{1, 2, 3}));
~~~

Kiểm thử này kết hợp **incoming defensive copy**, **outgoing defensive copy** và **value equality theo nội dung** — ba vấn đề khác nhau cần giải quyết đồng thời khi một record chứa array.

## 23. Bài tập vận dụng

**Bài 1 — Cấu trúc record.** Với `record Point(int x, int y) {}`, Java tự cung cấp những field, phương thức và constructor nào? Có tự sinh `getX()` không?

**Bài 2 — Bất biến nông.** Xét `record Group(List<String> names) {}`. Tạo `Group` từ một `ArrayList`, rồi thêm phần tử vào list nguồn. Kết quả `group.names()` có đổi không? Vì sao field `final` không ngăn điều đó?

**Bài 3 — List.copyOf.** Viết compact constructor cho `record Group(List<String> names)` để chặn mutation từ list nguồn. Khi người đọc gọi `group.names().add("X")` sẽ xảy ra gì?

**Bài 4 — Snapshot hay view.** Phân biệt `Collections.unmodifiableList(source)` với `List.copyOf(source)` khi `source` vẫn được một nơi khác mutate sau đó.

**Bài 5 — Nested mutable object.** `List.copyOf` có giúp record chứa `List<MutableNote>` trở thành deep immutable không? Đề xuất cách dùng `NoteSnapshot`.

**Bài 6 — Mảng.** Vì sao record `record Bytes(byte[] value) {}` có hai đường rò rỉ mutation? Viết constructor và accessor phòng vệ.

**Bài 7 — Array equality.** Hai `new Bytes(new byte[]{1,2})` và `new Bytes(new byte[]{1,2})` có nhất thiết `equals` không? Nếu muốn so theo nội dung, cần sửa những gì?

**Bài 8 — Đổi giá trị bất biến.** Viết `withQuantity` cho record `OrderLine` sao cho có object mới và object cũ không đổi. Điều gì xảy ra nếu số lượng mới không hợp lệ?

**Bài 9 — HashMap key.** Dùng một record có component `List<String>` mutable làm khóa `HashMap`. Nếu list đổi nội dung sau khi chèn, những vấn đề nào có thể xuất hiện?

**Bài 10 — Mô hình lựa chọn.** Dùng sealed interface và hai record để mô tả `Success(value)` hoặc `Failure(reason)`. Cách này tránh trạng thái bất hợp lệ nào so với một record có hai field nullable?

**Bài 11 — Phù hợp kiểu dữ liệu.** Trong ba đối tượng `Money`, `DbConnection` và một JPA managed entity mutable, đối tượng nào thường phù hợp nhất để biểu diễn bằng record? Vì sao?

**Bài 12 — Suy luận functional.** Vì sao `record Config(List<String> flags)` không đủ để bảo đảm một hàm đọc `config.flags()` là thuần? Viết điều kiện cần để đầu vào ổn định.

### Gợi ý đáp án

1. Có các trường `private final` cho `x`, `y`; accessor `x()`, `y()`; canonical constructor; `equals`/`hashCode`/`toString`. Không tự sinh `getX()`.
2. **Có thể đổi**, vì record giữ tham chiếu tới cùng `ArrayList`. `final` không cấm mutation bên trong list.
3. `record Group(List<String> names) { Group { names = List.copyOf(names); } }`. Phép thêm vào accessor trả về `UnsupportedOperationException`.
4. `unmodifiableList` tạo view nên vẫn thấy nguồn đổi; `List.copyOf` tạo snapshot cấu trúc unmodifiable từ nguồn mutable.
5. **Không.** Các `MutableNote` vẫn là object mutable. Cần tạo mỗi `NoteSnapshot(note.text())` rồi lưu một `List.copyOf` của các snapshot.
6. Cả đầu vào và accessor có thể lộ tham chiếu array. Clone `value` khi nhận và khi trả; với array đa chiều phải cân nhắc sao chép sâu hơn.
7. **Không nhất thiết**, vì record mặc định so array theo tham chiếu. Nếu cần so nội dung, override **cả** `equals` và `hashCode` tương thích, ví dụ dùng `Arrays.equals`/`Arrays.hashCode`.
8. `withQuantity(n) { return new OrderLine(sku, n, unitPriceInCents); }`. Constructor mới kiểm invariant và có thể ném ngoại lệ nếu `n <= 0`.
9. `hashCode`/`equals` của key có thể biến động, khiến tra cứu sai hoặc không tìm được mục đã chèn. Dùng snapshot bất biến sâu đủ cho miền.
10. Dùng `sealed interface Result permits Success, Failure {}` với `record Success<T>(T value) implements Result ...` cần điều chỉnh tham số kiểu cho hợp đồng cụ thể. Dễ nhất: `sealed interface Outcome permits Success, Failure {}`, `record Success(String value) implements Outcome {}`, `record Failure(String reason) implements Outcome {}`. Mô hình tránh trường hợp cả value và reason đều có hoặc đều thiếu khi hai nhánh vốn loại trừ nhau.
11. `Money` là value object phù hợp khi invariant rõ; connection có vòng đời và mutable state; managed entity truyền thống thường cần identity/ORM lifecycle và các yêu cầu khác.
12. Record vẫn giữ mutable list có thể bị sửa ngoài. Muốn hàm chỉ phụ thuộc tham số và có kết quả ổn định, phải bảo đảm danh sách được snapshot không sửa được và các phần tử/nguồn hiệu ứng được quan sát cũng ổn định.

## 24. Checklist thiết kế record theo phong cách hàm

1. **Dữ liệu hay thực thể có vòng đời?** Đây là value object/snapshot hay một object mutable cần identity và lifecycle riêng?
2. **Component rõ ràng?** Record header đã mô tả chính xác trạng thái mà `equals` và `hashCode` cần quan sát chưa?
3. **Invariant:** Canonical/compact constructor có kiểm `null`, khoảng giá trị và quy tắc nghiệp vụ cần thiết không?
4. **Final chưa đủ:** Có component tham chiếu tới `List`, `Map`, `Set`, array hoặc object mutable không?
5. **Incoming aliases:** Đã sao chép phòng vệ ngay khi nhận dữ liệu mutable chưa?
6. **Outgoing aliases:** Accessor hoặc phương thức khác có trả một reference mutable cần che không?
7. **Deep vs shallow:** Các phần tử nested có thực sự bất biến hay chỉ collection vỏ ngoài không sửa được?
8. **Value equality:** Quan hệ `equals`/`hashCode` mặc định có đúng nghĩa miền dữ liệu, đặc biệt với array không?
9. **Stable hash key:** Component dùng trong khóa hash có thể đổi sau khi đưa vào collection không?
10. **Update strategy:** Có thể tạo record mới với dữ liệu cập nhật thay vì phá snapshot cũ không?
11. **Chi phí:** Có đang sao chép những cấu trúc lớn vô ích hoặc cần persistent structure không?
12. **Concurrency:** Nguồn có bị sửa đồng thời lúc tạo snapshot; cần đồng bộ để lấy trạng thái nhất quán không?
13. **Ranh giới hệ thống:** Khi serialize/ORM/logging, record có thực sự tương thích và không lộ dữ liệu nhạy cảm không?
14. **Tính thuần:** Hàm đọc record còn phụ thuộc I/O, thời gian, closure mutable hoặc tài nguyên bên ngoài không?
15. **Kiểm thử:** Đã thử mutate từ nguồn và accessor, nested object, equals/hashCode, lỗi constructor, update snapshot chưa?

**Kết luận:** Java record cung cấp một **kiểu dữ liệu gọn với các component có tham chiếu final**, constructor và các phương thức giá trị được hỗ trợ bởi ngôn ngữ. Nó là công cụ rất tốt để xây **value object, snapshot và mô hình trạng thái theo phong cách hàm**. Nhưng **bất biến nông không đồng nghĩa bất biến sâu**: một `List`, mảng hay object mutable nằm trong record vẫn có thể đổi nếu còn alias. Bằng cách xác thực ở constructor, sao chép phòng vệ đúng tầng, không lộ tham chiếu mutable và xác định rõ ngữ nghĩa `equals`/`hashCode`, ta có thể biến record thành những khối dữ liệu **ổn định, dễ hợp thành và dễ kiểm thử**, thay vì chỉ là một lớp viết ngắn hơn.
