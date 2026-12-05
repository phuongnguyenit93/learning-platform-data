# So sánh, equals và hashCode của UUID

## 1. UUID được so sánh theo giá trị 128 bit

`UUID` là kiểu dữ liệu bất biến biểu diễn một định danh 128 bit. Trong Java, mỗi UUID gồm hai phần `long` 64 bit:

- `mostSignificantBits`: 64 bit có trọng số cao.
- `leastSignificantBits`: 64 bit có trọng số thấp.

Một UUID có thể được tạo từ chuỗi chuẩn, từ hai phần bit hoặc bằng `UUID.randomUUID()`. Dù được tạo theo cách nào, việc xác định hai UUID có giống nhau hay không dựa trên toàn bộ giá trị 128 bit.

Ba phương thức thường gặp có mục tiêu khác nhau:

- `equals(Object)` kiểm tra hai UUID có cùng giá trị hay không.
- `hashCode()` tạo mã băm để hỗ trợ cấu trúc dữ liệu dựa trên hash.
- `compareTo(UUID)` xác định thứ tự tự nhiên giữa hai UUID.

Không dùng mã băm như định danh, không dùng toán tử `==` để so sánh giá trị UUID và không giả định thứ tự tự nhiên của UUID là thứ tự thời gian.

Bài thuộc chương **UUID** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào hợp đồng equality, hash code, thứ tự tự nhiên, cách dùng UUID trong collections và các lưu ý khi lưu trữ hoặc truyền định danh. `UUID`, `Comparable`, `equals` và `hashCode` đều là API nền tảng đã có từ Java 5 và vẫn được dùng trong Java hiện đại.

## 2. Cấu trúc UUID và hai phần long

Một UUID có 128 bit, thường được hiển thị dưới dạng 36 ký tự theo nhóm hexadecimal:

```text
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
```

Ví dụ:

```java
UUID id = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

System.out.println(id);
System.out.println(id.getMostSignificantBits());
System.out.println(id.getLeastSignificantBits());
```

Hai phương thức `getMostSignificantBits()` và `getLeastSignificantBits()` trả về hai nửa 64 bit của cùng một UUID. Đây là hai thành phần dùng để biểu diễn toàn bộ giá trị, không phải hai định danh riêng.

### 2.1. Phiên bản và variant cũng nằm trong 128 bit

UUID có các bit dành cho version và variant. Các thông tin này được mã hóa bên trong hai phần 64 bit:

- `version()` cho biết version được mã hóa trong UUID.
- `variant()` cho biết biến thể layout của UUID.

`equals` không chỉ so version hoặc variant. Nó so sánh toàn bộ giá trị UUID; nếu một bit trong 128 bit khác nhau thì hai UUID không bằng nhau.

Ví dụ, hai UUID có cùng version nhưng khác phần thời gian hoặc phần ngẫu nhiên vẫn là hai giá trị khác nhau. Ngược lại, nếu hai UUID có đủ 128 bit giống nhau thì chúng bằng nhau, không phụ thuộc chúng được tạo từ chuỗi hay constructor.

### 2.2. UUID bất biến

`UUID` là immutable. Sau khi tạo, giá trị 128 bit không thay đổi. Điều này giúp UUID phù hợp làm key trong `HashMap`, phần tử trong `HashSet` hoặc khóa sắp xếp trong `TreeMap` và `TreeSet`.

Nếu một ứng dụng cần một định danh khác, hãy tạo UUID khác thay vì tìm cách thay đổi UUID hiện có. Tính bất biến cũng giúp hash code của cùng một đối tượng ổn định trong suốt vòng đời của nó.

## 3. equals: kiểm tra hai UUID có cùng giá trị

`equals(Object)` trả về `true` khi đối tượng được truyền vào là một UUID có cùng giá trị 128 bit với đối tượng hiện tại.

Ví dụ:

```java
UUID first = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

UUID second = new UUID(
        first.getMostSignificantBits(),
        first.getLeastSignificantBits()
);

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // true
```

Hai biến trỏ đến hai object khác nhau, vì vậy `==` trả `false`. Nhưng constructor đã nhận đúng hai phần bit từ UUID đầu tiên, nên `equals` trả `true`.

### 3.1. equals so sánh cả hai nửa 64 bit

Có thể hiểu hợp đồng equality như sau:

```text
UUID a equals UUID b
khi và chỉ khi:
a.mostSignificantBits == b.mostSignificantBits
và
a.leastSignificantBits == b.leastSignificantBits
```

Không chỉ so sánh một nửa UUID. Nếu chỉ so `mostSignificantBits`, hai UUID khác nhau ở 64 bit còn lại có thể bị nhận nhầm là cùng định danh.

### 3.2. equals xử lý null và object khác kiểu

`equals` tuân theo hợp đồng chung của `Object`:

- Một UUID bằng chính nó.
- UUID không bằng `null`.
- UUID không bằng một object thuộc kiểu không tương thích.
- Equality phải đối xứng, bắc cầu và nhất quán.

Ví dụ:

```java
UUID id = UUID.randomUUID();

System.out.println(id.equals(id));       // true
System.out.println(id.equals(null));     // false
System.out.println(id.equals("text"));   // false
```

Nếu biến có thể null, kiểm tra an toàn:

```java
static boolean sameUuid(UUID left, UUID right) {
    return left == right
            || (left != null && left.equals(right));
}
```

Đoạn code tương thích Java 5 và không phụ thuộc tiện ích `Objects.equals` được thêm ở phiên bản Java sau.

### 3.3. Không dùng == để kiểm tra equality

Toán tử `==` trên object kiểm tra hai tham chiếu có trỏ tới cùng một object hay không. Nó không gọi `equals` và không so sánh nội dung UUID.

| Biểu thức | Ý nghĩa |
| --- | --- |
| `first == second` | Hai biến có cùng tham chiếu object |
| `first.equals(second)` | Hai UUID có cùng giá trị 128 bit |
| `first.compareTo(second) == 0` | Hai UUID bằng nhau theo thứ tự tự nhiên |

Trong code nghiệp vụ, dùng `equals` khi câu hỏi là "hai định danh có cùng giá trị không?". Chỉ dùng `==` khi thực sự cần kiểm tra identity của object, trường hợp này hiếm khi cần với UUID.

## 4. hashCode: mã băm của UUID

`hashCode()` trả về một giá trị kiểu `int` để các cấu trúc dữ liệu hash tổ chức phần tử. Hash code không phải UUID rút gọn và không phải giá trị định danh duy nhất.

Hợp đồng quan trọng:

- Nếu hai object bằng nhau theo `equals`, chúng phải có cùng `hashCode`.
- Hai object không bằng nhau vẫn có thể có cùng `hashCode`.
- Hash code không được đảm bảo duy nhất.
- Không nên xem giá trị hash code là dữ liệu định danh ổn định để lưu hoặc truyền giữa hệ thống.

Vì UUID có 128 bit nhưng `hashCode` chỉ có 32 bit, việc nhiều UUID khác nhau có cùng hash code là điều có thể xảy ra. Đây là hash collision, không có nghĩa hai UUID bị trùng giá trị.

### 4.1. equals và hashCode phải nhất quán

Ví dụ:

```java
UUID first = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

UUID second = new UUID(
        first.getMostSignificantBits(),
        first.getLeastSignificantBits()
);

System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
```

Hai UUID bằng nhau phải có hash code giống nhau. Nếu một lớp tự xây dựng wrapper chứa UUID và ghi đè `equals`, lớp đó cũng phải ghi đè `hashCode` theo cùng dữ liệu equality.

### 4.2. Hash collision không làm HashMap trả nhầm key

`HashMap` sử dụng hash code để tìm vùng chứa ứng viên, sau đó dùng equality để phân biệt các key. Khi hai key khác nhau có cùng hash code, chúng vẫn có thể tồn tại đồng thời.

```java
Map<UUID, String> names = new HashMap<UUID, String>();

UUID first = UUID.randomUUID();
UUID second = UUID.randomUUID();

names.put(first, "first");
names.put(second, "second");

System.out.println(names.get(first));
System.out.println(names.get(second));
```

Không cần tự kiểm tra hash code trước khi gọi `put` hoặc `get`. Hãy để collection thực hiện quy trình hash và equals theo hợp đồng của nó.

### 4.3. Không lưu hashCode làm định danh

Không làm những việc sau:

- Lưu `uuid.hashCode()` thay cho UUID trong database.
- Dùng hash code làm URL identifier hoặc khóa API.
- Dùng hash code làm token xác thực.
- Giả định hash code giống nhau có nghĩa UUID giống nhau.
- Tạo UUID mới từ hash code nếu cần giữ định danh cũ.

Nếu cần lưu UUID, lưu đầy đủ 128 bit hoặc chuỗi biểu diễn chuẩn. Hash code chỉ là công cụ hỗ trợ cấu trúc dữ liệu trong bộ nhớ.

### 4.4. Không phụ thuộc thuật toán hash code nội bộ

API công bố hợp đồng của `hashCode`, không yêu cầu ứng dụng phụ thuộc vào công thức tính cụ thể. JDK có thể thay đổi cách triển khai mà vẫn giữ đúng hợp đồng.

Vì vậy, test nên kiểm tra hai UUID bằng nhau có hash code bằng nhau, không nên hard-code một số hash code cụ thể làm dữ liệu tương thích lâu dài.

## 5. compareTo: thứ tự tự nhiên của UUID

`UUID` triển khai `Comparable<UUID>`, do đó có thể gọi:

```java
int result = first.compareTo(second);
```

Ý nghĩa:

- Giá trị âm: UUID hiện tại đứng trước UUID được truyền vào.
- Zero: hai UUID bằng nhau theo thứ tự tự nhiên.
- Giá trị dương: UUID hiện tại đứng sau UUID được truyền vào.

Không phụ thuộc vào việc kết quả phải chính xác là `-1` hoặc `1`. Theo hợp đồng Comparable, chỉ cần xét âm, zero hoặc dương.

### 5.1. So sánh most-significant trước, least-significant sau

Thứ tự tự nhiên của UUID xét hai phần 64 bit theo thứ tự:

1. So sánh `mostSignificantBits`.
2. Nếu hai phần này bằng nhau, so sánh `leastSignificantBits`.

Các giá trị được so theo ngữ nghĩa `long` có dấu của Java. Vì thế thứ tự này không nên bị hiểu là thứ tự thời gian tạo UUID hoặc thứ tự từ điển của chuỗi UUID.

Ví dụ:

```java
UUID a = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
);

UUID b = UUID.fromString(
        "223e4567-e89b-12d3-a456-426614174000"
);

int order = a.compareTo(b);

if (order < 0) {
    System.out.println("a comes before b");
} else if (order > 0) {
    System.out.println("a comes after b");
} else {
    System.out.println("same UUID");
}
```

Dùng `compareTo` khi cần sắp xếp UUID theo natural order của Java. Nếu nghiệp vụ cần thứ tự khác, chẳng hạn so sánh chuỗi canonical hoặc thứ tự theo một trường thời gian được lưu riêng, hãy định nghĩa Comparator tường minh.

### 5.2. compareTo nhất quán với equals

Với `UUID`, `compareTo` trả zero khi hai phần 64 bit bằng nhau; điều đó tương ứng với `equals` trả true.

```java
if (first.compareTo(second) == 0) {
    System.out.println(first.equals(second)); // true
}
```

Tính nhất quán này quan trọng khi UUID được dùng trong collection có thứ tự như `TreeSet` và `TreeMap`. Hai UUID bằng nhau sẽ không trở thành hai key riêng chỉ vì cách so sánh tự nhiên khác equality.

### 5.3. Natural order không phải thứ tự thời gian

Không dựa vào `compareTo` để suy ra UUID nào được tạo trước. UUID v4 được tạo ngẫu nhiên nên không mang thứ tự thời gian. Với các loại UUID có cấu trúc thời gian, thứ tự tự nhiên vẫn tuân theo hợp đồng so sánh hai phần bit, không phải cam kết thay thế cho timestamp hoặc thứ tự sự kiện của hệ thống.

Nếu cần sắp xếp sự kiện theo thời gian, lưu timestamp hoặc sequence riêng và sắp xếp theo trường đó. UUID nên làm định danh; không tự biến nó thành đồng hồ nghiệp vụ.

### 5.4. compareTo không phải so sánh chuỗi hiển thị

Chuỗi UUID được hiển thị theo các nhóm hexadecimal. So sánh từ điển của chuỗi và thứ tự tự nhiên của UUID là hai quy tắc khác nhau.

Nếu yêu cầu thật sự là sắp xếp theo chuỗi canonical:

```java
Comparator<UUID> byCanonicalText = new Comparator<UUID>() {
    public int compare(UUID left, UUID right) {
        return left.toString().compareTo(right.toString());
    }
};
```

Comparator trên thể hiện chính sách so sánh văn bản. Chỉ dùng khi yêu cầu nghiệp vụ nói rõ cần thứ tự từ điển của chuỗi; không thay thế natural order mặc định chỉ vì chuỗi dễ nhìn hơn.

## 6. UUID trong HashMap và HashSet

UUID phù hợp làm key hoặc phần tử vì nó immutable và có `equals`/`hashCode` tương ứng.

### 6.1. HashMap tra cứu bằng UUID

```java
Map<UUID, String> customerNames =
        new HashMap<UUID, String>();

UUID customerId = UUID.randomUUID();

customerNames.put(customerId, "Lan");

UUID sameId = new UUID(
        customerId.getMostSignificantBits(),
        customerId.getLeastSignificantBits()
);

System.out.println(customerNames.get(sameId)); // Lan
```

Dù `sameId` là object khác, HashMap vẫn tìm được value vì hai key có hash code tương ứng và bằng nhau theo equals.

### 6.2. HashSet loại phần tử trùng giá trị

```java
Set<UUID> processed = new HashSet<UUID>();

UUID id = UUID.randomUUID();

System.out.println(processed.add(id)); // true
System.out.println(processed.add(id)); // false

UUID copy = new UUID(
        id.getMostSignificantBits(),
        id.getLeastSignificantBits()
);

System.out.println(processed.add(copy)); // false
```

`HashSet` không yêu cầu hai phần tử phải cùng object. Nó dùng hash code và equality để xác định giá trị đã tồn tại.

### 6.3. Key phải giữ equality ổn định

UUID immutable nên phù hợp làm key. Với wrapper tự viết, không sửa trường tham gia `equals`/`hashCode` sau khi object đã được đưa vào HashMap hoặc HashSet. Nếu equality thay đổi, collection có thể không tìm được phần tử ở bucket ban đầu.

## 7. UUID trong TreeSet và TreeMap

Collection có thứ tự dùng Comparator được cung cấp hoặc natural order của phần tử. Khi không truyền Comparator, `TreeSet<UUID>` và `TreeMap<UUID, V>` sử dụng `UUID.compareTo`.

Ví dụ:

```java
Set<UUID> sortedIds = new TreeSet<UUID>();

UUID first = UUID.randomUUID();
UUID second = UUID.randomUUID();

sortedIds.add(first);
sortedIds.add(second);

for (UUID id : sortedIds) {
    System.out.println(id);
}
```

Nếu thêm một UUID khác object nhưng cùng giá trị với phần tử đã có, TreeSet không thêm phần tử thứ hai vì `compareTo` trả zero.

### 7.1. Comparator quyết định tính duy nhất trong collection có thứ tự

TreeSet và TreeMap xem hai phần tử là cùng vị trí key nếu comparator trả zero. Nếu comparator chỉ so một phần của UUID, nó có thể làm hai UUID khác nhau bị xem là cùng một key.

Ví dụ không nên dùng:

```java
Comparator<UUID> byVersionOnly = new Comparator<UUID>() {
    public int compare(UUID left, UUID right) {
        if (left.version() < right.version()) {
            return -1;
        }
        if (left.version() > right.version()) {
            return 1;
        }
        return 0;
    }
};
```

Comparator này chỉ phân biệt version. Hai UUID khác nhau nhưng cùng version sẽ bị xem là bằng nhau trong TreeSet hoặc TreeMap dùng comparator đó. Nếu mục tiêu là lưu tất cả UUID, hãy dùng natural order hoặc comparator có tie-breaker đầy đủ.

### 7.2. Sort danh sách UUID

```java
List<UUID> ids = new ArrayList<UUID>();

ids.add(UUID.randomUUID());
ids.add(UUID.randomUUID());
ids.add(UUID.randomUUID());

Collections.sort(ids);

for (int i = 0; i < ids.size(); i++) {
    System.out.println(ids.get(i));
}
```

`Collections.sort` sử dụng natural order của UUID vì UUID triển khai Comparable. Nếu cần chính sách khác, truyền Comparator vào overload tương ứng.

## 8. equals, hashCode và compareTo liên hệ thế nào?

Ba phương thức không thay thế nhau:

| Phương thức | Câu hỏi được trả lời | Nơi dùng điển hình |
| --- | --- | --- |
| `equals` | Hai UUID có cùng giá trị 128 bit không? | So sánh nghiệp vụ, HashMap/HashSet |
| `hashCode` | Mã băm để định vị bucket là gì? | HashMap/HashSet |
| `compareTo` | UUID nào đứng trước theo natural order? | Sort, TreeMap, TreeSet |

Các quan hệ quan trọng:

- Nếu `a.equals(b)` là true thì `a.hashCode() == b.hashCode()` phải true.
- Nếu `a.compareTo(b) == 0` thì với UUID, `a.equals(b)` cũng true.
- Nếu hai UUID khác nhau, hash code vẫn có thể trùng.
- `hashCode` không xác định thứ tự sắp xếp.
- `compareTo` không thay thế equality trong mọi ngữ cảnh.

### 8.1. Ma trận hành vi

| Tình huống | equals | hashCode | compareTo |
| --- | --- | --- | --- |
| Cùng object | true | Cùng giá trị | 0 |
| Hai object khác nhau nhưng cùng 128 bit | true | Bằng nhau | 0 |
| Khác 128 bit | false | Có thể bằng hoặc khác | Âm hoặc dương, không bằng 0 |
| Một bên null | false khi gọi equals trên UUID không null | Không áp dụng | Gọi compareTo(null) không hợp lệ |

Bảng cho thấy không thể dùng hash code để kết luận hai UUID bằng nhau. Với hai UUID khác nhau, compareTo có thể âm hoặc dương tùy thứ tự bit; điều quan trọng là không trả zero.

## 9. Lưu trữ và trao đổi UUID

Khi lưu UUID, giữ toàn bộ định danh:

- Dùng chuỗi canonical do `toString()` tạo ra.
- Hoặc lưu đủ 16 byte theo một quy ước byte order được tài liệu hóa.
- Khi dùng hai cột 64 bit, giữ cả most-significant và least-significant bits.
- Quy định rõ cách parse và serialize để các dịch vụ dùng cùng một định dạng.

Không lưu riêng `hashCode` hoặc một nửa UUID nếu nghiệp vụ yêu cầu định danh đầy đủ.

### 9.1. Dùng chuỗi canonical

```java
UUID id = UUID.randomUUID();

String stored = id.toString();
UUID restored = UUID.fromString(stored);

System.out.println(id.equals(restored)); // true
```

Chuỗi chuẩn thuận tiện cho log, URL, JSON và trao đổi giữa các hệ thống. Không nên tự tách nhóm hoặc biến đổi chuỗi nếu không có hợp đồng format rõ ràng.

### 9.2. Lưu dạng nhị phân

UUID có đúng 128 bit, tương đương 16 byte. Khi lưu dạng nhị phân, hai hệ thống phải thống nhất thứ tự byte và cách ánh xạ hai nửa 64 bit. Nếu mỗi hệ thống dùng quy tắc endian khác nhau, cùng một dãy byte có thể bị diễn giải thành UUID khác.

Nếu cần liên thông nhiều ngôn ngữ, ghi rõ format trong schema hoặc giao thức. Không mặc định mọi thư viện đều serialize UUID theo cùng một thứ tự byte chỉ vì cùng dùng tên UUID.

## 10. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `==` để so sánh hai UUID | So sánh tham chiếu, không phải giá trị | Dùng `equals` |
| Chỉ so most-significant bits | Có thể nhận nhầm hai UUID khác nhau | So toàn bộ UUID bằng equals |
| Coi hashCode là định danh duy nhất | Hash collision làm hai UUID khác nhau có cùng hash | Lưu đủ 128 bit hoặc chuỗi canonical |
| Dùng hashCode làm khóa database | Mất thông tin và có nguy cơ trùng khóa | Dùng UUID đầy đủ |
| Nghĩ hash code bằng nhau nghĩa là equals true | Vi phạm cách hiểu hợp đồng hash | Dùng equals để kết luận equality |
| Ghi đè equals nhưng quên hashCode trong wrapper | HashMap/HashSet hoạt động sai | Triển khai hai phương thức theo cùng trường equality |
| So sánh UUID bằng hashCode để sắp xếp | Hash code không biểu diễn natural order | Dùng compareTo hoặc Comparator |
| Nghĩ compareTo là thứ tự thời gian | Sắp xếp sự kiện sai | Dùng timestamp/sequence riêng |
| Nghĩ compareTo giống thứ tự chuỗi | Thứ tự có thể khác | Dùng Comparator theo toString nếu cần lexical order |
| Comparator chỉ so version | TreeSet/TreeMap có thể loại UUID khác nhau | Thêm tie-breaker trên toàn bộ giá trị |
| Cho null vào compareTo | Ném NullPointerException | Kiểm tra null hoặc dùng Comparator có quy tắc null |
| Lưu một nửa UUID | Không còn đủ thông tin định danh | Lưu cả hai nửa 64 bit |
| Serialize binary không quy định byte order | Các hệ thống có thể diễn giải UUID khác nhau | Định nghĩa format 16 byte rõ ràng |

## 11. Ví dụ tổng hợp: equality, hash lookup và natural order

Ví dụ sau tạo hai object có cùng giá trị UUID, dùng một object để ghi vào map và object còn lại để tra cứu:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public class UuidEqualityDemo {

    public static void main(String[] args) {
        UUID original = UUID.randomUUID();

        UUID copy = new UUID(
                original.getMostSignificantBits(),
                original.getLeastSignificantBits()
        );

        System.out.println("same reference=" + (original == copy));
        System.out.println("equals=" + original.equals(copy));
        System.out.println(
                "same hash=" + (original.hashCode() == copy.hashCode())
        );
        System.out.println("compareTo=" + original.compareTo(copy));

        Map<UUID, String> values = new HashMap<UUID, String>();
        values.put(original, "record");

        System.out.println("lookup=" + values.get(copy));

        List<UUID> ids = new ArrayList<UUID>();
        ids.add(UUID.randomUUID());
        ids.add(copy);
        ids.add(UUID.randomUUID());

        Collections.sort(ids);

        for (int i = 0; i < ids.size(); i++) {
            System.out.println(ids.get(i));
        }
    }
}
```

Kết quả quan trọng:

- `original == copy` là false vì hai object được tạo riêng.
- `original.equals(copy)` là true vì cùng 128 bit.
- Hai hash code bằng nhau theo hợp đồng.
- `compareTo` trả zero.
- HashMap tra cứu bằng `copy` vẫn tìm được value đã ghi bằng `original`.
- Danh sách được sắp xếp theo natural order của UUID.

Ví dụ cho thấy equality và hash code là nền tảng cho hash-based collections, còn compareTo phục vụ thứ tự.

## 12. Kiểm thử hợp đồng UUID

Khi kiểm thử code sử dụng UUID, tập trung vào quan hệ giữa các phương thức thay vì một giá trị hash cụ thể:

1. Tạo hai UUID object riêng có cùng hai phần bit.
2. Xác nhận equals trả true.
3. Xác nhận hash code bằng nhau.
4. Xác nhận compareTo trả zero.
5. Thay một phần bit và xác nhận equals trả false.
6. Kiểm tra HashMap tra cứu được bằng object tương đương.
7. Kiểm tra HashSet không nhận phần tử trùng giá trị.
8. Kiểm tra TreeSet không nhận hai UUID có cùng giá trị.
9. Kiểm tra comparator tùy chỉnh có phân biệt đầy đủ key hay không.
10. Kiểm tra null theo hợp đồng của API được gọi.

Không hard-code hash code của một UUID cụ thể. Bài kiểm thử nên xác nhận hợp đồng, không khóa ứng dụng vào chi tiết triển khai JDK.

## 13. Checklist trước khi dùng UUID làm key

- Dùng `equals` để kiểm tra cùng giá trị 128 bit.
- Dùng `hashCode` chỉ để hỗ trợ hash-based collection.
- Không dùng hash code làm định danh, khóa database hoặc token.
- Giữ nguyên cả hai nửa 64 bit khi lưu dạng số.
- Dùng `compareTo` khi natural order của UUID là thứ tự mong muốn.
- Không coi natural order là thứ tự thời gian hoặc thứ tự từ điển của chuỗi.
- Khi dùng Comparator riêng cho TreeSet/TreeMap, bảo đảm hai UUID khác nhau không bị trả về zero ngoài ý muốn.
- Giữ UUID immutable khi làm key; wrapper chứa UUID cũng phải có equality ổn định.
- Quy định định dạng canonical hoặc byte order khi trao đổi giữa hệ thống.
- Kiểm thử các quan hệ equals/hashCode/compareTo thay vì giá trị hash cụ thể.

## 14. Bài tập tự kiểm tra

1. UUID trong Java có độ dài bao nhiêu bit?
2. Hai phần long của UUID biểu diễn điều gì?
3. `equals` kiểm tra điều gì?
4. Vì sao `==` không phù hợp để so sánh giá trị UUID?
5. Nếu hai UUID bằng nhau theo equals, hash code của chúng phải có quan hệ gì?
6. Hai UUID khác nhau có thể có cùng hash code không?
7. Vì sao hash code không thể thay UUID làm định danh?
8. `compareTo` trả giá trị âm, zero và dương có ý nghĩa gì?
9. UUID.compareTo xét hai phần bit theo thứ tự nào?
10. Vì sao natural order không phải thứ tự thời gian?
11. Vì sao compareTo bằng zero tương ứng equals true với UUID?
12. HashMap dùng hashCode và equals trong tra cứu như thế nào?
13. HashSet xác định một UUID đã tồn tại bằng cách nào?
14. TreeSet dựa vào điều gì để xác định hai phần tử cùng vị trí?
15. Vì sao Comparator chỉ so version có thể làm mất UUID trong TreeSet?
16. Nên lưu UUID dạng chuỗi hay binary theo nguyên tắc nào?

**Gợi ý đáp án:**

1. 128 bit.
2. Most-significant 64 bit và least-significant 64 bit.
3. Hai UUID có cùng toàn bộ giá trị 128 bit hay không.
4. Vì == so sánh tham chiếu object.
5. Chúng phải có cùng hash code.
6. Có. Hash collision được phép.
7. Hash code chỉ có 32 bit và không duy nhất.
8. Âm là đứng trước, zero là bằng theo thứ tự, dương là đứng sau.
9. Most-significant bits trước, rồi least-significant bits.
10. UUID không cam kết thứ tự tự nhiên phản ánh thời điểm tạo.
11. Natural order của UUID so sánh đủ hai phần 64 bit.
12. Dùng hash để tìm bucket ứng viên rồi equality để phân biệt key.
13. Dựa trên hash code và equals.
14. Comparator hoặc natural order trả zero.
15. Vì nhiều UUID khác nhau có thể cùng version.
16. Giữ đủ 128 bit và quy định rõ format/byte order.

## 15. Tài liệu tham khảo

- [Java SE API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html): cấu trúc UUID, equals, hashCode, compareTo, version, variant và biểu diễn chuỗi.
- [Java SE API — Comparable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html): hợp đồng thứ tự tự nhiên và compareTo.
- [Java SE API — Object](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html): hợp đồng equals và hashCode.
- [Java SE API — HashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html): cách dùng hash code và equality cho key.
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html): collection có thứ tự dựa trên Comparator hoặc natural ordering.

**Ghi nhớ:** `equals` so sánh toàn bộ 128 bit; `hashCode` chỉ là mã băm 32 bit và có thể collision; `compareTo` xác định thứ tự tự nhiên theo hai nửa UUID. Dùng equals cho equality, hashCode cho HashMap/HashSet và compareTo cho sắp xếp. Không dùng hash code làm định danh hoặc suy ra thứ tự thời gian từ UUID.
