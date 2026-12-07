# Bao bọc thư viện khả biến bằng ranh giới dữ liệu bất biến

Trong Java, nhiều ứng dụng muốn xây **lõi nghiệp vụ bằng các giá trị bất biến và hàm thuần**, nhưng vẫn phải làm việc với thư viện hướng đối tượng có JavaBean, setter, `Date`, danh sách có thể sửa, entity ORM, bộ đệm, listener hoặc một client lưu trạng thái. Nếu trực tiếp truyền đối tượng thư viện đi khắp hệ thống, việc một thành phần gọi setter có thể thay đổi kết quả của thành phần khác dù các hàm xử lý bên ngoài trông giống như chỉ đọc.

Một chiến lược thực dụng là tạo **ranh giới bất biến** (*immutable data boundary*): khi đi **vào** lõi, biến dữ liệu của thư viện thành một **snapshot có ý nghĩa miền**; khi đi **ra**, tạo các đối tượng mutable mới để thư viện sử dụng mà không được quyền thay đổi dữ liệu thuộc lõi. Lớp adapter/facade tiếp tục chịu trách nhiệm gọi API, xử lý lỗi, transaction và vòng đời tài nguyên.

Đây là bài thuộc chương **Tích hợp hướng đối tượng** trong module **FUNCTIONAL_PROGRAMMING**. Bài kết nối những khái niệm pure function, dữ liệu bất biến, hàm bậc cao, hợp thành và quản lý side effect với thiết kế Java thường gặp: interface, façade, adapter, repository, DTO, JavaBean và hệ thống lưu trữ. Mục tiêu không phải buộc thư viện OOP trở nên thuần, mà là **ngăn mutability lan không kiểm soát qua ranh giới kiến trúc**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một JavaBean mutable có thể khiến logic nghiệp vụ khó suy luận và khó kiểm thử.
2. Phân biệt **gán tham chiếu**, **unmodifiable view**, **shallow copy**, **defensive copy** và **bất biến sâu theo miền**.
3. Xây mapper đọc đối tượng thư viện thành value object bất biến và mapper ghi chuyển ngược thành graph mutable mới.
4. Dùng `Instant`, `List.copyOf`, `record` và constructor kiểm tra bất biến đúng phạm vi của chúng.
5. Đóng gói SDK trong adapter/facade hoặc interface port mà lõi không cần phụ thuộc class thư viện.
6. Tách **lõi tính toán thuần** khỏi **phần điều phối đọc/ghi có hiệu ứng**.
7. Phân biệt dữ liệu bất biến với **snapshot nhất quán**, **dữ liệu mới nhất** và **transaction nguyên tử**.
8. Kiểm soát các rủi ro callback, listener, entity ORM, stream tài nguyên, client không thread-safe và retry.
9. Thiết kế xử lý lỗi không đánh đồng không tìm thấy với lỗi hạ tầng.
10. Kiểm thử bằng cách cố tình sửa đối tượng ở **cả hai phía** sau khi chuyển đổi.

## 2. Vấn đề thực tế: một bean bị nhiều nơi cùng sửa

Giả sử thư viện sản phẩm cung cấp class có setter:

```java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

class LegacyProduct {
    String sku;
    long priceCents;
    Date updatedAt;
    List<String> tags = new ArrayList<>();

    void setPriceCents(long value) {
        this.priceCents = value;
    }
}
```

Mã ứng dụng có thể giữ một tham chiếu:

```java
LegacyProduct fromSdk = new LegacyProduct();
fromSdk.priceCents = 10_000L;

LegacyProduct inBusinessLogic = fromSdk;
fromSdk.setPriceCents(5_000L);

System.out.println(inBusinessLogic.priceCents); // 5000
```

Hai biến cùng trỏ **một đối tượng**. Bởi vậy, nếu service A tính thuế từ `inBusinessLogic` rồi service B sửa `fromSdk`, tính toán tiếp theo có thể cho kết quả khác dù code gọi hàm của service A không thay đổi.

Không chỉ setter trực tiếp, dữ liệu mutable có thể rò qua getter trả danh sách, đối tượng con, `Date`, mảng, proxy hoặc cache.

### Tách hai nhóm trách nhiệm

```mermaid
flowchart LR
  A["Thư viện OOP: đối tượng mutable"] --> B["Adapter: kiểm tra + chụp snapshot"]
  B --> C["Domain: giá trị bất biến"]
  C --> D["Hàm nghiệp vụ thuần"]
  D --> E["Lệnh / giá trị miền"]
  E --> F["Adapter: DTO mutable mới"]
  F --> G["Thư viện / DB có hiệu ứng"]
```

Ranh giới có thể tận dụng OOP ở phần adapter, còn phần domain ưu tiên **tính thay thế biểu thức**: cùng đầu vào bất biến, cùng kết quả, không có side effect quan sát được.

## 3. OOP và FP có thể bổ sung nhau

Việc dùng adapter không phủ nhận thiết kế hướng đối tượng. Nó tận dụng **encapsulation** để ngăn chi tiết hạ tầng lan ra ngoài và tận dụng **hàm thuần** để giảm độ phức tạp của quy tắc nghiệp vụ.

| Nhu cầu | Cơ chế OOP | Ý nghĩa FP |
| --- | --- | --- |
| Giấu chi tiết SDK | Interface, adapter, façade | Chỉ truyền giá trị/hiệu ứng được công bố |
| Biểu diễn dữ liệu | Class bất biến, record | Value thay cho state thay đổi |
| Cấu hình hành vi | Strategy, interface chức năng | Higher-order function, composition |
| Điều phối I/O | Service, repository | Functional core / imperative shell |
| Xử lý thất bại | Exception, type phân nhánh | Error as data, typed results |
| Kiểm thử | Dependency injection, fake | Hàm xác định theo giá trị |

Sự khác biệt quan trọng không nằm ở cú pháp `record` hay `->` mà ở **hợp đồng về trạng thái**. Một lambda đọc cache mutable không tự nhiên là hàm thuần; một class với constructor và getter có thể là một value object bất biến đúng nghĩa.

## 4. Những đường rò trạng thái mutable cần nhận diện

1. **Getter trả tham chiếu gốc:** `getTags()` trả `ArrayList` nội bộ.
2. **Setter giữ alias:** `setTags(list)` lưu list caller truyền.
3. **Phần tử mutable trong list:** `List.copyOf` không ngăn sửa bean phần tử.
4. **`Date` hoặc `Calendar`:** caller có thể thay thời điểm qua setter.
5. **Mảng và `ByteBuffer`:** view đọc không nhất thiết là bản sao.
6. **ORM entity:** đọc getter có thể lazy load, setter có thể tạo dirty state.
7. **Listener/callback:** SDK gửi event chứa đối tượng có thể tiếp tục bị sửa.
8. **Client stateful:** connection, session, token, cursor hoặc transaction.
9. **Dữ liệu chia sẻ xuyên request/thread:** state mutable gây race.
10. **Resource có vòng đời:** `InputStream`/`ResultSet`/`Stream` từ I/O phải được đóng đúng hợp đồng.

Mỗi đường rò có cách xử lý khác nhau; không có `deepCopy` tổng quát nào tự giải quyết mọi ngữ nghĩa miền.

## 5. Quyền sở hữu là nền tảng của ranh giới

Trước khi sao chép một đối tượng, hãy hỏi:

- **Ai tạo object?** SDK hay ứng dụng?
- **Ai còn giữ reference?** Cả hai hay chỉ một bên?
- **Ai được quyền sửa?** Trước, trong và sau khi gọi?
- **Dữ liệu cần ổn định bao lâu?** Một lời gọi, request hay nhiều giờ?
- **Có thể bị sửa đồng thời không?** Nếu có, snapshot được chụp như thế nào?
- **Có identity cần giữ không?** Graph đối tượng có vòng hoặc chia sẻ node?
- **Có cam kết copy/ownership trong tài liệu SDK không?**

Các dạng ownership:

| Trường hợp | Thực tế | Chiến lược |
| --- | --- | --- |
| Mượn dữ liệu mutable từ SDK | SDK có thể tiếp tục sửa | Chụp snapshot trước khi giữ lâu |
| Trao ownership độc quyền theo hợp đồng | Bên gửi ngừng sử dụng | Có thể giảm copy nếu giao thức đáng tin cậy |
| Chia sẻ mutable giữa nhiều thread | Có thể xảy ra race | Đồng bộ hoặc message bất biến |
| Dữ liệu thuần đã immutable | Không có khả năng sửa giá trị | Có thể chia sẻ an toàn nếu công bố đúng |

Java không có trình biên dịch tự kiểm tra toàn bộ ownership. Điều này phải được quy định trong thiết kế API, đóng gói và kiểm thử.

## 6. `final`, unmodifiable view và snapshot không giống nhau

Biến `final` chỉ ngăn **gán lại tham chiếu**:

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("A"); // Vẫn hợp lệ.
```

`Collections.unmodifiableList` chặn sửa **qua view**, nhưng thay đổi ở nguồn vẫn hiện ra:

```java
import java.util.*;

List<String> source = new ArrayList<>();
source.add("A");

List<String> liveView = Collections.unmodifiableList(source);
source.add("B");

System.out.println(liveView); // [A, B]
```

`List.copyOf` (Java 10+) cung cấp một collection không sửa được với cấu trúc độc lập khỏi sửa đổi sau đó của nguồn:

```java
List<String> snapshot = List.copyOf(source);
source.add("C");

System.out.println(snapshot); // [A, B]
```

Tuy nhiên, **phần tử vẫn có thể mutable**:

```java
class MutableTag {
    String label;
    MutableTag(String label) { this.label = label; }
}

MutableTag tag = new MutableTag("sale");
List<MutableTag> shallow = List.copyOf(List.of(tag));

tag.label = "expired";
System.out.println(shallow.get(0).label); // expired
```

Khi cần bất biến, phải chụp **các thành phần mutable quan sát được**, không chỉ list bên ngoài. `List.copyOf` cũng không chấp nhận phần tử null; chính sách dữ liệu thiếu cần được xác định.

## 7. Ví dụ thư viện giả lập: DTO chứa nhiều alias

Ta dùng hai class mô phỏng SDK bên ngoài. Chúng cố tình giữ các tham chiếu truyền vào mà **không defensive copy**:

```java
import java.util.Date;
import java.util.List;

final class LegacyTag {
    private String label;

    LegacyTag(String label) {
        this.label = label;
    }

    String getLabel() { return label; }
    void setLabel(String value) { label = value; }
}

final class LegacyProduct {
    private String id;
    private String title;
    private long priceCents;
    private Date updatedAt;
    private List<LegacyTag> tags;

    LegacyProduct(
            String id,
            String title,
            long priceCents,
            Date updatedAt,
            List<LegacyTag> tags) {
        this.id = id;
        this.title = title;
        this.priceCents = priceCents;
        this.updatedAt = updatedAt;
        this.tags = tags;
    }

    String getId() { return id; }
    String getTitle() { return title; }
    long getPriceCents() { return priceCents; }
    Date getUpdatedAt() { return updatedAt; }
    List<LegacyTag> getTags() { return tags; }

    void setTitle(String title) { this.title = title; }
    void setPriceCents(long value) { this.priceCents = value; }
    void setUpdatedAt(Date date) { updatedAt = date; }
    void setTags(List<LegacyTag> value) { tags = value; }
}
```

Rủi ro:

- `getUpdatedAt()` lộ `Date` mutable.
- `getTags()` lộ list mutable.
- `LegacyTag.setLabel` có thể đổi phần tử dù list là unmodifiable view.
- Client/caller có thể sửa bean **sau khi** đã truyền vào mapper hoặc service.
- Nếu SDK giữ chính object, đổi bean ở một nơi có thể ảnh hưởng kết quả nơi khác.

Đừng cho rằng mọi SDK đều có thiết kế này: cần đọc hợp đồng thật. Nhưng một wrapper đúng nên chịu được dạng API có thể thay đổi phổ biến ấy.

## 8. Mô hình miền: kiểu giá trị bất biến

Trong Java 16+, `record` giúp mô tả một snapshot:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record ProductSnapshot(
        String id,
        String title,
        long priceCents,
        Instant updatedAt,
        List<String> tags) {

    ProductSnapshot {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(updatedAt, "updatedAt");
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));

        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank id");
        }
        if (title.isBlank()) {
            throw new IllegalArgumentException("Blank title");
        }
        if (priceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}
```

`String` và `Instant` là bất biến, `long` là giá trị primitive và các phần tử tag là `String`. Vì vậy, không có tham chiếu bean, Date hay danh sách mutable phía thư viện nằm trong graph của snapshot.

**Record không tự động bất biến sâu:** nếu component là `List<LegacyTag>` hoặc `Date`, final component field vẫn có thể chứa mutable object. Chính việc chọn kiểu và defensive copy trong constructor làm cho ví dụ này an toàn.

### Tính hợp lệ khác với tính bất biến

Một record mặc định có thể chứa giá âm, mã rỗng hoặc giá trị null nếu không kiểm tra. Do đó constructor/factory cần bảo vệ **bất biến nghiệp vụ**, không chỉ bảo vệ ownership.

Giá tiền dùng `long` ở đây giả định lưu bằng **đơn vị nhỏ nhất của tiền tệ**, với giới hạn phù hợp. Nó không tự giải quyết đa tiền tệ, thuế, tỷ giá, làm tròn hoặc tràn số. Khi miền cần số thập phân chính xác, có thể chọn `BigDecimal` và value object tiền tệ có quy tắc rõ.

## 9. Ánh xạ chiều vào: DTO mutable thành snapshot

Mapper chỉ đọc những dữ liệu cần thiết, chuyển từng phần tử mutable thành giá trị:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

final class ProductMapper {
    private ProductMapper() {}

    static ProductSnapshot fromLegacy(LegacyProduct source) {
        Objects.requireNonNull(source, "source");

        String id = Objects.requireNonNull(source.getId(), "id");
        String title = Objects.requireNonNull(source.getTitle(), "title");
        Date mutableDate =
            Objects.requireNonNull(source.getUpdatedAt(), "updatedAt");
        List<LegacyTag> mutableTags =
            Objects.requireNonNull(source.getTags(), "tags");

        Instant time = mutableDate.toInstant();
        List<String> labels = new ArrayList<>(mutableTags.size());

        for (LegacyTag tag : mutableTags) {
            Objects.requireNonNull(tag, "tag");
            labels.add(
                Objects.requireNonNull(tag.getLabel(), "tag.label")
            );
        }

        return new ProductSnapshot(
            id, title, source.getPriceCents(), time, labels
        );
    }
}
```

Phân tích:

1. Không giữ tham chiếu `LegacyProduct` hoặc `LegacyTag` trong snapshot.
2. Chuyển `Date` thành `Instant` một lần, không chia sẻ Date mutable.
3. Chuyển nhãn tag về `String` bất biến.
4. Tạo list mới và constructor snapshot hóa bằng `List.copyOf`.
5. Reject null đối với những field bắt buộc.

Đây là **defensive copying theo ngữ nghĩa miền**, không nhất thiết phải clone mọi `String` hoặc `BigDecimal` vốn đã bất biến.

### Nếu SDK trả `null` có ý nghĩa?

Đừng tự đoán. Có thể:

- Biểu diễn thuộc tính vắng mặt bằng `Optional<T>`.
- Tạo một giá trị mặc định **chỉ khi** hợp đồng cho phép.
- Trả validation error có cấu trúc.
- Báo lỗi tích hợp nếu SDK thiếu trường bắt buộc.

Không nên đổi mọi null thành chuỗi rỗng chỉ để mapper không ném exception.

## 10. Chứng minh chiều vào không rò mutation

```java
import java.util.*;

Date date = new Date(1_700_000_000_000L);
LegacyTag first = new LegacyTag("sale");
List<LegacyTag> sourceTags = new ArrayList<>();
sourceTags.add(first);

LegacyProduct source = new LegacyProduct(
    "P-01", "Java", 12_000, date, sourceTags
);

ProductSnapshot stable = ProductMapper.fromLegacy(source);

// Chỉnh sửa dữ liệu nguồn sau thời điểm snapshot:
date.setTime(0L);
first.setLabel("expired");
sourceTags.add(new LegacyTag("new"));
source.setTitle("Changed");

System.out.println(stable.title());              // Java
System.out.println(stable.tags());               // [sale]
System.out.println(stable.updatedAt().toEpochMilli());
// 1700000000000
```

Các chỉnh sửa sau khi tạo snapshot **không làm thay đổi giá trị bên trong snapshot**. Tuy nhiên, việc này chưa chứng minh mapper an toàn khi thư viện thay đổi object đồng thời **trong quá trình** mapper đang đọc; vấn đề đó cần hợp đồng snapshot nhất quán.

## 11. Ánh xạ chiều ra: tạo graph mutable mới

Khi SDK cần nhận `LegacyProduct`, mapper nên tạo mới những thành phần mutable:

```java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

// Đặt phương thức này bên trong lớp ProductMapper.
static LegacyProduct toLegacy(ProductSnapshot source) {
    Objects.requireNonNull(source, "source");

    List<LegacyTag> tags = new ArrayList<>();
    for (String label : source.tags()) {
        tags.add(new LegacyTag(label));
    }

    return new LegacyProduct(
        source.id(),
        source.title(),
        source.priceCents(),
        Date.from(source.updatedAt()),
        tags
    );
}
```

`String` không cần clone vì immutable. `Date`, list và từng `LegacyTag` cần tạo object mới vì SDK có quyền sửa chúng.

```java
ProductSnapshot snapshot = new ProductSnapshot(
    "P-01", "Java", 12_000,
    java.time.Instant.ofEpochMilli(1_700_000_000_000L),
    java.util.List.of("sale")
);

LegacyProduct outbound = ProductMapper.toLegacy(snapshot);
outbound.setPriceCents(0);
outbound.getUpdatedAt().setTime(0L);
outbound.getTags().get(0).setLabel("changed");
outbound.getTags().clear();

System.out.println(snapshot.priceCents()); // 12000
System.out.println(snapshot.tags());       // [sale]
```

**Đây là cách ly hai chiều:** thư viện có thể sửa DTO được trao mà không sửa mô hình của lõi.

Nếu gọi `toLegacy` hai lần, mỗi kết quả nên có graph mutable riêng, ngoại trừ các thành phần immutable được chia sẻ có chủ đích.

## 12. Các vòng chuyển đổi không nhất thiết bảo toàn identity

Dạng chuyển đổi:

\[
LegacyProduct \rightarrow ProductSnapshot \rightarrow LegacyProduct
\]

không có nghĩa bản cuối là **cùng object** với bản đầu. Nó có thể giữ đúng ID, title, price và tag theo nghiệp vụ nhưng đổi implementation list, danh tính bean và metadata thuộc SDK.

Các phép chuyển kiểu cũng có giới hạn:

- `Date` có độ phân giải mili giây; `Instant` có thể chính xác đến nano giây.
- `long` có miền hữu hạn; tổng hoặc phép nhân có thể tràn.
- `BigDecimal.equals` phân biệt scale, dù hai giá trị có thể bằng nhau theo `compareTo`.
- Một bean có thể chứa field transient hoặc flag riêng phục vụ framework.

Vì vậy, kiểm thử round-trip cần xác định **những thuộc tính nào phải bảo toàn** và **những thông tin nào chỉ thuộc vòng đời SDK**, không mặc định so sánh object bằng `==`.

## 13. Đóng gói SDK bằng port và facade

Chỉ mapper là chưa đủ nếu mọi service vẫn gọi trực tiếp SDK. Có thể đặt một **interface port** do ứng dụng sở hữu:

```java
interface ProductPort {
    ProductSnapshot load(String id);
    void save(ProductSnapshot value);
}
```

Adapter triển khai port bằng thư viện:

```java
final class LegacyProductAdapter implements ProductPort {
    private final LegacyCatalogClient sdk;

    LegacyProductAdapter(LegacyCatalogClient sdk) {
        this.sdk = java.util.Objects.requireNonNull(sdk);
    }

    @Override
    public ProductSnapshot load(String id) {
        LegacyProduct raw = sdk.fetch(id);
        return ProductMapper.fromLegacy(raw);
    }

    @Override
    public void save(ProductSnapshot value) {
        LegacyProduct raw = ProductMapper.toLegacy(value);
        sdk.save(raw);
    }
}
```

`LegacyCatalogClient` trong đoạn này đại diện cho class SDK có `fetch` và `save`, là **ví dụ minh họa chữ ký**. Chương trình độc lập ở phần sau sẽ định nghĩa đầy đủ một client giả lập để chạy.

Lõi biết `ProductPort` và `ProductSnapshot`, không cần biết `LegacyProduct` hoặc `Date`. Điều này giúp thay SDK, tạo fake cho unit test và điều chỉnh API mà không viết lại logic miền.

### Facade không làm I/O thành thuần

`load(id)` vẫn đọc trạng thái có thể thay đổi; `save(value)` vẫn có hiệu ứng. Interface chỉ làm rõ **vị trí và hợp đồng** của những hiệu ứng ấy.

## 14. Adapter, façade và anti-corruption layer khác nhau ra sao?

```mermaid
flowchart TB
  U["Controller / CLI"] --> A["Application Service"]
  A --> C["Pure Domain Functions"]
  A --> P["Port thuộc ứng dụng"]
  P --> D["Adapter / Facade"]
  D --> M["Mapper"]
  D --> S["SDK / DAO / ORM mutable"]
```

- **Adapter:** chuyển một giao diện/thể hiện dữ liệu sang hợp đồng mà ứng dụng cần.
- **Façade:** tạo một bề mặt dễ dùng, che sự phức tạp về chuỗi lời gọi SDK.
- **Anti-corruption layer:** bảo vệ mô hình khái niệm của miền khỏi thuật ngữ, trạng thái và quy tắc của hệ thống bên ngoài.
- **Port:** hợp đồng của ứng dụng, thường triển khai bằng một adapter bên ngoài.

Một lớp có thể làm nhiều vai trò, không cần dựng bốn tầng class rỗng chỉ vì có bốn tên pattern.

Nếu SDK dùng trạng thái số `2` nhưng miền cần `SUSPENDED`, mapper nên chuyển thành một enum có tên rõ nghĩa. **Cách ly ngữ nghĩa** cũng quan trọng như **cách ly tham chiếu**.

## 15. Lõi thuần và phần điều phối hiệu ứng

Logic giảm giá có thể nhận snapshot và trả snapshot mới:

```java
final class ProductRules {
    private ProductRules() {}

    static ProductSnapshot discount(
            ProductSnapshot original,
            long reductionCents) {
        if (reductionCents < 0
                || reductionCents > original.priceCents()) {
            throw new IllegalArgumentException("Invalid reduction");
        }

        return new ProductSnapshot(
            original.id(),
            original.title(),
            Math.subtractExact(
                original.priceCents(), reductionCents
            ),
            original.updatedAt(),
            original.tags()
        );
    }
}
```

Không có thao tác ghi vào original, không truy cập mạng, không gọi đồng hồ. Với dữ liệu đầu vào tương đương, kết quả tương đương. Đây là ví dụ **pure function** theo mô hình giá trị được định nghĩa.

Application service chỉ làm phần điều phối:

```java
final class ProductService {
    private final ProductPort port;

    ProductService(ProductPort port) {
        this.port = port;
    }

    void applyDiscount(String id, long reductionCents) {
        ProductSnapshot before = port.load(id);
        ProductSnapshot after =
            ProductRules.discount(before, reductionCents);
        port.save(after);
    }
}
```

Nhưng **load và save không tự nguyên tử**. Nếu hai request cùng đọc một giá trị cũ rồi ghi, có thể bị lost update. Khi có concurrency cần versioning/transaction ở tầng hạ tầng, không chỉ bất biến ở model.

### Đồng hồ là một phụ thuộc có hiệu ứng

Nếu cần `updatedAt` mới, thay vì gọi `Instant.now()` ẩn trong hàm tính giá, có thể truyền `Instant now` từ tầng điều phối:

```java
static ProductSnapshot withTime(
        ProductSnapshot source,
        java.time.Instant now) {
    return new ProductSnapshot(
        source.id(), source.title(), source.priceCents(),
        now, source.tags()
    );
}
```

Hàm vẫn thuần khi `now` là đầu vào tường minh.

## 16. Chương trình Java hoàn chỉnh, có thể chạy

Đây là ví dụ độc lập trên **Java 17+**, mô phỏng SDK cố ý giữ và sửa bean mutable. Adapter chỉ trao đổi qua giá trị bất biến với ứng dụng.

```java
import java.time.Instant;
import java.util.*;

public class ImmutableBoundaryDemo {
    static final class LegacyTag {
        String label;
        LegacyTag(String label) { this.label = label; }
    }

    static final class LegacyProduct {
        String id;
        String title;
        long cents;
        Date updatedAt;
        List<LegacyTag> tags;

        LegacyProduct(
                String id, String title, long cents,
                Date updatedAt, List<LegacyTag> tags) {
            this.id = id;
            this.title = title;
            this.cents = cents;
            this.updatedAt = updatedAt;
            this.tags = tags;
        }
    }

    static final class LegacyClient {
        final Map<String, LegacyProduct> store = new HashMap<>();

        LegacyProduct fetch(String id) {
            LegacyProduct value = store.get(id);
            if (value == null) {
                throw new IllegalArgumentException("Unknown " + id);
            }
            return value; // Lộ tham chiếu mutable của cache.
        }

        void save(LegacyProduct supplied) {
            store.put(supplied.id, supplied); // Giữ cùng object.
            supplied.tags.add(new LegacyTag("server-added"));
        }
    }

    record ProductValue(
            String id, String title, long cents,
            Instant updatedAt, List<String> tags) {
        ProductValue {
            Objects.requireNonNull(id);
            Objects.requireNonNull(title);
            Objects.requireNonNull(updatedAt);
            tags = List.copyOf(Objects.requireNonNull(tags));
            if (id.isBlank() || title.isBlank() || cents < 0) {
                throw new IllegalArgumentException("Invalid product");
            }
        }
    }

    interface ProductGateway {
        ProductValue load(String id);
        void save(ProductValue value);
    }

    static final class Adapter implements ProductGateway {
        private final LegacyClient sdk;

        Adapter(LegacyClient sdk) {
            this.sdk = Objects.requireNonNull(sdk);
        }

        @Override
        public ProductValue load(String id) {
            LegacyProduct raw = sdk.fetch(id);
            List<String> tags = new ArrayList<>();
            for (LegacyTag tag : raw.tags) {
                tags.add(Objects.requireNonNull(tag.label));
            }
            return new ProductValue(
                raw.id, raw.title, raw.cents,
                raw.updatedAt.toInstant(), tags
            );
        }

        @Override
        public void save(ProductValue value) {
            List<LegacyTag> tags = new ArrayList<>();
            for (String tag : value.tags()) {
                tags.add(new LegacyTag(tag));
            }
            sdk.save(new LegacyProduct(
                value.id(), value.title(), value.cents(),
                Date.from(value.updatedAt()), tags
            ));
        }
    }

    static ProductValue lowerPrice(
            ProductValue value,
            long reductionCents) {
        if (reductionCents < 0
                || reductionCents > value.cents()) {
            throw new IllegalArgumentException("Invalid reduction");
        }
        return new ProductValue(
            value.id(), value.title(),
            Math.subtractExact(value.cents(), reductionCents),
            value.updatedAt(), value.tags()
        );
    }

    public static void main(String[] args) {
        LegacyClient sdk = new LegacyClient();
        ProductGateway gateway = new Adapter(sdk);

        ProductValue initial = new ProductValue(
            "P-01", "Java", 10000,
            Instant.parse("2026-01-01T00:00:00Z"),
            List.of("book")
        );

        gateway.save(initial);
        ProductValue snapshot = gateway.load("P-01");

        // Một caller khác sửa trực tiếp bean của SDK.
        LegacyProduct raw = sdk.fetch("P-01");
        raw.title = "Changed outside";
        raw.updatedAt.setTime(0L);
        raw.tags.get(0).label = "changed";

        System.out.println(snapshot.title()); // Java
        System.out.println(snapshot.tags());
        // [book, server-added]

        ProductValue cheaper = lowerPrice(snapshot, 2000);
        System.out.println(snapshot.cents()); // 10000
        System.out.println(cheaper.cents());  // 8000

        gateway.save(cheaper);
        System.out.println(cheaper.tags());
        // [book, server-added] (không bị SDK chỉnh sửa)
    }
}
```

Ứng dụng chấp nhận SDK giữ/sửa DTO của riêng nó, nhưng **không đưa graph mutable ấy vào lõi**. Snapshot được tạo **sau khi** SDK đã thêm tag `server-added`, nên nhãn ấy có mặt trong snapshot; sau đó các mutation của SDK không đổi snapshot.

Ví dụ chỉ có in-memory client một luồng và không có transaction/locking. Nó chứng minh cách ly ownership, không chứng minh tính đúng của cập nhật đồng thời.

## 17. Những điều boundary bảo đảm và không bảo đảm

Nếu mapper được viết đúng theo dữ liệu miền, một snapshot có thể bảo đảm:

- Sửa object nguồn **sau khi chụp xong** không đổi giá trị miền.
- Sửa DTO gửi sang SDK **sau khi chuyển ngược** không đổi giá trị miền.
- Lõi không giữ tham chiếu SDK, bean, Date hoặc mutable collection.
- Logic nghiệp vụ có thể được thử với dữ liệu tạo tại chỗ không cần SDK.

Nhưng ranh giới không tự bảo đảm:

- Snapshot được đọc nguyên tử từ một đối tượng đang bị sửa đồng thời.
- Giá trị ở snapshot là **bản mới nhất** của hệ thống lưu trữ.
- Đọc/ghi tạo thành một transaction.
- SDK thread-safe hoặc được gọi đúng vòng đời session.
- Lệnh ghi chắc chắn thành công, không thể ghi trùng hoặc không bị conflict.
- Mọi giá trị immutable đều hợp lệ theo nghiệp vụ.
- Phép round-trip bảo toàn hoàn toàn độ chính xác hoặc metadata ngoài miền.

**Bất biến của kết quả** là một cam kết khác với **tính nhất quán của nguồn và độ tin cậy của quá trình ghi**.


## 18. Snapshot đang bị đọc đồng thời có thể không nhất quán

Một record bất biến là **ổn định sau khi được tạo**, nhưng bản ghi đó có thể được tạo từ những trường đọc ở **các thời điểm khác nhau**.

Giả sử thread A cập nhật `LegacyProduct.title`, `priceCents` và `tags`, còn thread B đang chạy `ProductMapper.fromLegacy`. Thread B có thể thấy:

- Tiêu đề của phiên bản mới.
- Giá của phiên bản cũ.
- Danh sách tag đang bị thay đổi trong lúc lặp.

Kết quả có thể là một snapshot bất biến nhưng **chưa từng tồn tại như một trạng thái nhất quán của nguồn**. Nếu nguồn là `ArrayList` và bị sửa cấu trúc đồng thời, còn có thể phát sinh `ConcurrentModificationException`; điều này không phải bảo đảm phát hiện race đáng tin cậy.

### Các lựa chọn cho snapshot nhất quán

1. Đọc và chuyển đổi trong **một thread duy nhất sở hữu dữ liệu**.
2. Dùng một **lock được cả bên đọc và bên ghi tuân thủ**; lock do adapter tự chọn nhưng SDK không dùng không bảo vệ được gì.
3. Dùng **transaction** và mức cô lập của database phù hợp.
4. Nhận **projection/snapshot API** do SDK cung cấp với hợp đồng nhất quán.
5. Sử dụng **versioned read** hoặc giao thức retry có xác thực version nếu nguồn hỗ trợ nguyên tử.
6. Chuyển dữ liệu qua **immutable messages** thay vì chia sẻ bean sống giữa threads.

`List.copyOf` không tự giải quyết việc đọc đồng thời nhiều field trước đó. Nó chỉ chụp cấu trúc collection tại một thời điểm theo những bảo đảm thực tế của nguồn.

### Safe publication

Khi một snapshot thực sự bất biến được tạo xong, việc chia sẻ giữa thread thường đơn giản hơn. Tuy nhiên, vẫn cần tuân thủ **Java Memory Model**, tránh rò `this` khi xây dựng và không cất những đối tượng mutable không an toàn vào graph.

## 19. Lost update: bất biến không thay thế optimistic locking

Một trình tự thường gặp:

```text
T1 đọc giá = 100, version = 5
T2 đọc giá = 100, version = 5
T2 ghi giá = 90,  version trở thành 6
T1 ghi giá = 80,  không kiểm tra version
=> Cập nhật của T2 có thể bị ghi đè
```

Bản `ProductSnapshot` của mỗi thread đều bất biến; **lost update vẫn xảy ra** nếu hệ thống ghi mà không kiểm tra cạnh tranh.

Một hợp đồng mạnh hơn:

```java
interface VersionedProductPort {
    ProductSnapshot load(String id);

    ProductSnapshot saveIfVersionMatches(
        ProductSnapshot updated,
        long expectedVersion
    );
}
```

Nhưng chỉ khai báo interface **không tạo ra giao dịch**. Adapter phải sử dụng API/DB có thao tác **so sánh và ghi nguyên tử**, ví dụ:

```sql
UPDATE products
SET price_cents = ?, version = version + 1
WHERE id = ? AND version = ?;
```

Nếu số dòng được cập nhật là 0, có thể báo version conflict. Cú pháp SQL chỉ là minh họa, cách thực thi cụ thể tùy database và transaction.

### Kiểm tra rồi ghi riêng là chưa đủ

```text
adapter đọc version
adapter so sánh trong Java
adapter gọi save không điều kiện
```

Có một khoảng race giữa so sánh và ghi. **Optimistic locking phải được tầng lưu trữ thực thi đúng hợp đồng**, không phải chỉ là một điều kiện `if` ở application service.

### Snapshot là dữ liệu ổn định, không phải dữ liệu mới nhất

Một snapshot có thể rất hữu ích để tính quy tắc trong một lượt request, nhưng ngay sau khi tạo thì source đã có thể đổi. Những điều kiện biến động như tồn kho, số dư và hạn mức phải được xác nhận lại tại **thời điểm thực thi** theo nghiệp vụ.

## 20. ORM và entity được quản lý

Entity JPA/Hibernate thường mang nhiều yếu tố hơn một đối tượng dữ liệu:

- Identity do persistence context quản lý.
- Setter, dirty checking, lazy fields và proxy.
- Quan hệ có thể vòng, cascade hoặc orphan removal.
- Transaction và optimistic version.
- Truy vấn có thể xảy ra ngay khi gọi một getter.
- Collection do framework quản lý, không phải `ArrayList` bình thường.

Đưa entity trực tiếp vào hàm tính giá có thể khiến một hàm tưởng như chỉ đọc **vô tình truy vấn DB** hoặc tác động đến trạng thái đang được quản lý.

### Ranh giới repository–domain

```mermaid
flowchart TB
  ORM["EntityManager / ORM Entity"] -->|"query trong transaction"| MAP["Repository Adapter + Mapper"]
  MAP --> SNAP["Immutable Domain Snapshot"]
  SNAP --> PURE["Pure Domain Rules"]
  PURE --> CMD["Update Command"]
  CMD --> WRITE["Repository: version + transaction"]
  WRITE --> ORM
```

Trong repository adapter:

1. Truy vấn đúng thuộc tính để tránh tải thừa và các truy vấn N+1.
2. Chuyển entity/proxy thành snapshot trong phạm vi transaction phù hợp.
3. Tách giá trị miền khỏi persistence context.
4. Ghi bằng command rõ ID/version/trường cần đổi.
5. Để ORM/DB bảo đảm transaction, versioning và lưu trữ.

Không đưa record miền thẳng vào `EntityManager.merge` với giả định nó sẽ hoạt động như entity được quản lý. `merge` có hợp đồng riêng về entity, định danh và state; mapper phải chuyển lệnh thành thao tác phù hợp.

## 21. JavaBean/JSON: tạo object được chưa phải dữ liệu hợp lệ

Một framework JSON có thể bind request vào JavaBean:

```java
class UpdatePriceRequest {
    private String id;
    private Long newPriceCents;

    public UpdatePriceRequest() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getNewPriceCents() { return newPriceCents; }
    public void setNewPriceCents(Long value) {
        this.newPriceCents = value;
    }
}
```

Khi deserialize thành công, vẫn có thể có `null`, ID rỗng, giá âm hoặc số tiền vượt giới hạn.

Chuyển sang lệnh bất biến:

```java
record SetPrice(String id, long newPriceCents) {
    SetPrice {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing id");
        }
        if (newPriceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}

// Phương thức minh họa cần đặt trong một class.
static SetPrice toCommand(UpdatePriceRequest raw) {
    java.util.Objects.requireNonNull(raw, "request");
    Long newPrice = java.util.Objects.requireNonNull(
        raw.getNewPriceCents(), "newPriceCents"
    );
    return new SetPrice(raw.getId(), newPrice);
}
```

Bước này thiết lập hai điều kiện: **giá trị hợp lệ** và **không giữ bean mutable sau khi chuyển**. Nhưng vẫn còn điều kiện như quyền sửa giá, hạn mức, version hay thời điểm ghi; những điều kiện đó thuộc bước điều phối và nghiệp vụ, không chỉ constructor.

`record` có từ Java 16. Hỗ trợ deserialize record trực tiếp tùy framework/version/cấu hình; đừng mặc định mọi thư viện JSON đều tự động tuân các quy tắc validation của ứng dụng.

## 22. Listener và callback: không phát tán reference của SDK

Một SDK có thể thông báo thay đổi:

```java
interface LegacyListener {
    void onChanged(LegacyProduct product);
}
```

Nếu ta truyền thẳng `LegacyProduct` cho callback nghiệp vụ, callback giữ tham chiếu và có thể thấy dữ liệu đổi ngoài ý muốn.

Một bridge:

```java
import java.util.Objects;
import java.util.function.Consumer;

final class ProductListenerAdapter implements LegacyListener {
    private final Consumer<ProductSnapshot> consumer;

    ProductListenerAdapter(Consumer<ProductSnapshot> consumer) {
        this.consumer = Objects.requireNonNull(consumer);
    }

    @Override
    public void onChanged(LegacyProduct product) {
        ProductSnapshot event = ProductMapper.fromLegacy(product);
        consumer.accept(event);
    }
}
```

Mỗi callback nhận snapshot của event tại lúc adapter chuyển. Điều đó giảm việc callback giữ bean mutable của SDK.

Tuy nhiên, cần xem thêm:

- **Thread:** SDK gọi listener trên thread nào, callback có phải thread-safe không?
- **Thời điểm:** SDK còn sửa chính bean ấy khi callback đang chụp không?
- **Lỗi:** exception của callback được SDK xử lý thế nào?
- **Vòng đời:** ai đăng ký/hủy đăng ký listener?
- **Dữ liệu:** một event có đủ thông tin để tạo snapshot đầy đủ không?
- **Thứ tự:** SDK có bảo đảm event order không?

### Không giấu tác dụng phụ trong receiver

```java
// Nếu SDK có thể gọi listener song song, ví dụ này không an toàn:
// List<ProductSnapshot> shared = new ArrayList<>();
// new ProductListenerAdapter(shared::add);
```

Một `Consumer<ProductSnapshot>` vẫn có thể cập nhật trạng thái chung. Không vì callback được viết bằng lambda mà mặc định nó thuần hay thread-safe.

Nếu cần lưu event, nên đưa qua một queue hoặc cơ chế xử lý có đồng bộ rõ ràng ở tầng adapter, rồi dùng các hàm miền thuần trên snapshot.

## 23. Client có trạng thái: lifetime cũng thuộc hợp đồng

Nhiều SDK client có state:

- Session, token, headers.
- Connection hoặc transaction hiện hành.
- Retry counter, cursor.
- Cache và thông tin rate limit.
- Bộ đệm, queue, scheduler.

Một mapper đúng không sửa được lỗi khi ứng dụng **chia sẻ sai một client không thread-safe** cho nhiều request.

| Tài nguyên | Phạm vi có thể phù hợp |
| --- | --- |
| Client thread-safe theo tài liệu SDK | Có thể dùng chung ở mức ứng dụng |
| Client chỉ dùng một thread | Sử dụng trong thread sở hữu |
| Transaction/session mutable | Theo đơn vị công việc hoặc request |
| `InputStream`/`ResultSet` | Trong `try-with-resources` |
| Builder mutable | Tạo mới theo mỗi lần xây dữ liệu |
| Listener lâu sống | Đăng ký và hủy đăng ký theo lifecycle |

Đừng suy từ tên `Client` hay `Repository` rằng đối tượng an toàn khi dùng đồng thời. **Phải dựa vào hợp đồng thư viện thật**.

### Không đưa client vào snapshot

```java
// Không nên trộn capability I/O với value của miền:
// record ProductSnapshot(String id, LegacyCatalogClient client) {}
```

Như vậy, hàm chỉ nhận snapshot cũng có quyền gọi mạng và phụ thuộc state SDK. Snapshot tốt chỉ giữ **thông tin nghiệp vụ**; capability thực hiện hiệu ứng nằm ở service/adapter/port.

## 24. Lỗi bên ngoài: absence không giống failure

Một thao tác tải sản phẩm có thể có những trạng thái:

| Trạng thái | Ví dụ | Cách biểu diễn có thể phù hợp |
| --- | --- | --- |
| Tìm thấy | Sản phẩm hợp lệ | `ProductSnapshot` |
| Không tìm thấy theo hợp đồng | ID không có trong kho | `Optional.empty()` hoặc lỗi NotFound |
| DTO thiếu dữ liệu bắt buộc | Field null, giá âm | Validation/Mapping error |
| Hạ tầng lỗi | Timeout, mất kết nối | Exception có cause hoặc Result có kiểu |
| Version conflict | Đã có writer khác cập nhật | Conflict có cấu trúc |
| Hủy hoặc bị ngắt | Yêu cầu stop/timeout | Chính sách cancellation/interrupt riêng |

Không nên làm:

```java
// Rủi ro: che cả lỗi mạng thành "không tìm thấy".
// Optional<ProductSnapshot> find(String id) {
//     try { ... } catch (Exception ignored) {
//         return Optional.empty();
//     }
// }
```

`Optional.empty()` không mang nguyên nhân. Một hệ thống có retry hoặc phân loại lỗi không thể xử lý đúng khi timeout và not-found cùng biến thành empty.

### Bọc exception phải giữ cause

```java
class ProductIntegrationFailure extends RuntimeException {
    ProductIntegrationFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Nếu đổi lỗi của SDK sang loại lỗi ứng dụng, hãy giữ throwable gốc làm `cause` để không mất stack trace, thêm ngữ cảnh an toàn và không lộ bí mật vào message.

Đặc biệt, `InterruptedException` cần truyền lên hoặc khôi phục cờ ngắt nếu không thể truyền theo hợp đồng. `CancellationException` không nên tự động bị đổi thành lỗi có thể retry như timeout tạm thời.

## 25. Hợp đồng bất biến không thay thế chính sách retry

Giả sử một lệnh `decreaseStock` đã được server thực hiện, nhưng client mất kết nối trước khi nhận phản hồi. Adapter wrap lỗi và application service tự retry.

Nếu lệnh **không idempotent**, thao tác có thể làm tồn kho giảm hai lần.

Một chính sách retry đáng tin cậy có thể cần:

- Mã yêu cầu/idempotency key ổn định.
- Version và điều kiện ghi nguyên tử.
- Khả năng truy vấn trạng thái của lệnh đã thực hiện.
- Phân loại lỗi tạm thời với lỗi không thể phục hồi.
- Backoff, timeout, giới hạn số lần thử.
- Không retry khi đã có cancellation/interrupt.
- Theo dõi và log một cách không làm lộ thông tin.

**Bất biến của lệnh đầu vào** giúp biết chính xác ta muốn gửi gì, nhưng không thể bảo đảm lệnh được thực thi một lần duy nhất ở hệ thống khác.

## 26. Cách xây functional core / imperative shell

Một cấu trúc dễ kiểm soát:

```text
HTTP / SDK / DB
  -> đọc, xác thực, chụp snapshot
  -> hàm miền thuần
  -> tạo quyết định / command bất biến
  -> adapter dịch command thành DTO mutable
  -> I/O: transaction, retry, audit
```

Một hàm miền thuần có thể trả **quyết định** thay vì thực hiện lệnh ngay:

```java
record PriceChange(
    String productId,
    long oldPriceCents,
    long newPriceCents
) {}

static PriceChange decideDiscount(
        ProductSnapshot product,
        long reductionCents) {
    if (reductionCents < 0
            || reductionCents > product.priceCents()) {
        throw new IllegalArgumentException("Invalid reduction");
    }

    return new PriceChange(
        product.id(),
        product.priceCents(),
        Math.subtractExact(product.priceCents(), reductionCents)
    );
}
```

Application service có thể:

1. Tải snapshot qua port.
2. Gọi `decideDiscount`.
3. Kiểm tra quyền, version và điều kiện cập nhật.
4. Gửi command qua adapter.
5. Xử lý kết quả ghi.

Tính thuần nằm ở bước 2; toàn bộ use case vẫn có hiệu ứng. Không nên vì dùng hàm thuần mà bỏ qua transaction ở bước 4.

## 27. Mảng, ByteBuffer và dữ liệu nhị phân

Một số SDK trao byte array hoặc byte buffer có thể sửa:

```java
import java.util.Objects;

final class BinaryPayload {
    private final byte[] bytes;

    BinaryPayload(byte[] data) {
        bytes = Objects.requireNonNull(data, "data").clone();
    }

    byte[] copyBytes() {
        return bytes.clone();
    }
}
```

`clone()` trên `byte[]` tạo bản sao các byte nguyên thủy; copy ở constructor và accessor ngăn sửa từ hai phía.

`ByteBuffer.asReadOnlyBuffer()` **không nhất thiết là snapshot**: view đọc có thể chia sẻ backing storage với buffer có thể sửa khác. Nếu cần nội dung cố định, sao chép dữ liệu cần thiết hoặc có giao thức ownership độc quyền.

### Khi payload rất lớn

Không nhất thiết deep-copy hàng trăm MB chỉ để tính một metadata field. Có thể:

- Đọc/chụp đúng vùng dữ liệu cần thiết.
- Xử lý theo block bằng streaming.
- Chuyển quyền sở hữu độc quyền nếu API hỗ trợ.
- Dùng cấu trúc bất biến chia sẻ bộ nhớ có hợp đồng rõ.
- Đo cấp phát, GC và thông lượng.

Bất biến là **mục tiêu ngữ nghĩa**, không phải yêu cầu bắt buộc tạo bản sao vật lý của mọi byte ở mọi nơi.

## 28. Cache snapshot: giảm rò mutation, không giải quyết dữ liệu cũ

Một cache cất `LegacyProduct` rồi đưa reference cho nhiều caller có thể bị một caller sửa trực tiếp. Cache chứa snapshot bất biến tránh được kiểu lỗi ấy:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.Map;

final class ProductCache {
    private final Map<String, ProductSnapshot> values =
        new ConcurrentHashMap<>();

    void put(ProductSnapshot value) {
        values.put(value.id(), value);
    }

    ProductSnapshot get(String id) {
        return values.get(id);
    }
}
```

Nhưng vấn đề cache vẫn có:

- Dữ liệu có thể **stale** so với DB/SDK.
- Invalidation và TTL thuộc chiến lược riêng.
- Cập nhật cạnh tranh có thể ghi đè bản mới bằng bản cũ.
- `ConcurrentHashMap` giúp an toàn thao tác map theo hợp đồng, không tự biến toàn bộ quy trình cache+database thành transaction.
- Nếu value chứa phần tử mutable, cache vẫn bị thay đổi qua alias.

Có thể dùng version trong value/cache entry để tránh ghi đè mù quáng. Nhưng version và CAS chỉ có ích khi được nguồn dữ liệu hỗ trợ đúng hợp đồng.

## 29. Mapper thủ công, thư viện tự động và đánh đổi

| Phương án | Lợi ích | Giới hạn |
| --- | --- | --- |
| Dùng trực tiếp DTO SDK ở lõi | Ít mã ban đầu | Coupling lớn, aliasing, khó test |
| Mapper thủ công tập trung | Rõ chính sách copy/validate | Cần cập nhật khi schema đổi |
| Mapper sinh code | Giảm boilerplate khi có nhiều DTO | Phải xác minh deep copy, null, kiểu thời gian |
| Reflection/serialization copy | Có thể dễ thử ở vài tình huống | Khó kiểm soát identity, performance, metadata |
| Adapter + immutable domain + port | Cách ly SDK và hiệu ứng tốt | Thêm tầng và allocation |
| Ownership độc quyền không copy | Có thể hiệu quả với dữ liệu lớn | Đòi hỏi hợp đồng rất chặt |

**Đừng tự giả định** một thư viện mapper tự động sẽ:

- Sao chép sâu các bean lồng.
- Chuyển Date sang Instant với đúng độ chính xác.
- Hiểu ý nghĩa dữ liệu thiếu.
- Bảo toàn version/identity.
- Xử lý ORM proxy/circular graph đúng ý định.
- Tạo transaction hoặc bảo đảm thread safety.

Dù dùng mapper tự động, các **test về mutation hai chiều** vẫn cần thiết.

## 30. Chi phí hiệu năng: khi nào boundary đáng giá?

Snapshot thường tạo thêm allocation. Nhưng so sánh chi phí cần bao gồm **giảm lỗi và đơn giản hóa logic** chứ không chỉ số object được tạo.

Các câu hỏi hữu ích:

1. Mỗi request có bao nhiêu phần tử cần chuyển?
2. Những phần tử nào thực sự mutable? Có thể giữ lại `String`, `Instant`, `BigDecimal` bất biến không?
3. Mapper có vô tình kích hoạt N+1 query từ ORM?
4. Có phải chụp toàn bộ graph hay chỉ vài trường nghiệp vụ?
5. Dữ liệu có bị sửa đồng thời không; bản sao có nhất quán không?
6. Có thể cache snapshot không; chính sách invalidation ra sao?
7. Dữ liệu được chia sẻ qua bao nhiêu module/threads?
8. Benchmark phản ánh workload thực tế, warm-up và phân bổ bộ nhớ không?

Với script đơn giản gọi SDK một lần rồi thoát, một mapper nhỏ có thể đủ; không cần dựng một kiến trúc phức tạp. Với hệ thống nghiệp vụ nhiều quy tắc và SDK stateful, chi phí một boundary rõ thường đáng giá.

## 31. Kiểm thử chống aliasing ở cả hai phía

Một test chỉ kiểm tra giá trị ngay sau khi map **chưa đủ**. Nó cần cố tình sửa nguồn/đích sau thời điểm chuyển đổi.

### Các nhóm trường hợp

- Input `Date`, list, nested beans và mutable field.
- Sửa input sau `fromLegacy`; snapshot không đổi.
- Sửa DTO sau `toLegacy`; snapshot không đổi.
- Hai DTO xuất ra phải độc lập về graph mutable.
- Input null, tag null, giá âm hoặc ID rỗng phải được xử lý theo hợp đồng.
- Tách lỗi không tìm thấy khỏi lỗi hạ tầng.
- Version conflict thật ở repository, không chỉ kiểm tra if trong memory.
- Concurrency: chụp snapshot trong phạm vi đã bảo đảm.
- Listener: lifecycle, event order, lỗi từ callback.
- Thời gian: độ chính xác milli/nano theo hợp đồng.

### Mẫu JUnit 5: chiều vào

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.junit.jupiter.api.Test;

class ProductMapperTest {
    @Test
    void changesToInputDoNotAffectSnapshot() {
        Date date = new Date(1_700_000_000_000L);
        LegacyTag tag = new LegacyTag("sale");
        List<LegacyTag> tags = new ArrayList<>();
        tags.add(tag);

        LegacyProduct source = new LegacyProduct(
            "P-1", "Java", 2000, date, tags
        );

        ProductSnapshot snapshot =
            ProductMapper.fromLegacy(source);

        date.setTime(0L);
        tag.setLabel("changed");
        tags.clear();
        source.setTitle("changed");

        assertEquals("Java", snapshot.title());
        assertEquals(List.of("sale"), snapshot.tags());
        assertEquals(1_700_000_000_000L,
                     snapshot.updatedAt().toEpochMilli());
        assertThrows(UnsupportedOperationException.class,
                     () -> snapshot.tags().add("another"));
    }

    @Test
    void changesToOutputDoNotAffectSnapshot() {
        ProductSnapshot snapshot = new ProductSnapshot(
            "P-1", "Java", 2000L,
            java.time.Instant.ofEpochMilli(1_700_000_000_000L),
            List.of("sale")
        );

        LegacyProduct outbound =
            ProductMapper.toLegacy(snapshot);

        outbound.setPriceCents(0L);
        outbound.getUpdatedAt().setTime(0L);
        outbound.getTags().get(0).setLabel("changed");

        assertEquals(2000L, snapshot.priceCents());
        assertEquals(List.of("sale"), snapshot.tags());
    }
}
```

JUnit 5 là phụ thuộc ngoài Java SE. Mẫu trên dựa vào các lớp minh họa ở phần trước; trong ứng dụng thực, phải định nghĩa package/visibility tương ứng.

### Kiểm thử hàm thuần riêng

```java
ProductSnapshot before = new ProductSnapshot(
    "P-1", "Java", 3000L,
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    java.util.List.of("book")
);

ProductSnapshot after = ProductRules.discount(before, 500L);

System.out.println(before.priceCents()); // 3000
System.out.println(after.priceCents());  // 2500
```

Bài test về giảm giá không cần SDK/DB; chỉ cần input bất biến và kiểm tra output. Còn application service nên được test với fake `ProductPort` để xác minh thứ tự đọc–tính–ghi và cách xử lý lỗi.

## 32. Những ngộ nhận thường gặp

| Ngộ nhận / lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| “`final` biến object thành immutable” | Object bên trong vẫn sửa được | Xét toàn bộ graph |
| “`List.copyOf` deep-copy mọi bean” | Phần tử mutable vẫn đổi được | Ánh xạ mỗi bean thành value |
| “Unmodifiable view là snapshot” | Sửa nguồn làm view thay đổi | Tạo snapshot độc lập |
| “`record` tự validate dữ liệu” | Có thể chứa null/giá âm | Constructor/factory kiểm tra |
| “Giữ Date trong field final là an toàn” | Getter/alias có thể sửa Date | Dùng Instant hoặc defensive copy hai chiều |
| “Adapter trả snapshot nên load là pure” | Load vẫn đọc I/O/state ngoài | Tách hiệu ứng khỏi hàm miền |
| “Snapshot luôn nhất quán” | Đọc nhiều field có thể race | Transaction/lock/ownership |
| “Snapshot luôn mới nhất” | Dữ liệu stale | Version, xác thực ở lúc ghi |
| “Kiểm tra version rồi save riêng là atomic” | Vẫn bị lost update | CAS/optimistic locking tại DB |
| “DTO SDK không thay đổi sau khi save” | SDK có thể giữ và mutate | Tạo graph mutable độc lập |
| “ORM getter luôn chỉ đọc bộ nhớ” | Lazy load có thể gọi DB | Chụp trong repository boundary |
| “DTO deserialize được là hợp lệ” | Thiếu trường, sai miền | Validation vào value/command |
| “Mọi lỗi SDK là not-found” | Mất timeout/permission | Phân loại lỗi có cause |
| “Exception wrapper chỉ cần message” | Mất stack/cause gốc | Constructor với Throwable cause |
| “Listener dùng lambda nên thread-safe” | Callback vẫn mutate shared state | Thread policy, immutable event |
| “Read-only ByteBuffer là bản sao” | Chia sẻ backing storage | Copy dữ liệu hoặc ownership rõ |
| “Deep-copy mọi graph luôn tốt” | Tốn bộ nhớ và CPU | Chọn đúng phạm vi, đo workload |
| “Không cần idempotency vì command immutable” | Retry có thể nhân đôi hiệu ứng | Idempotency key/transaction |
| “Facade nào cũng cần 5 tầng pattern” | Tăng coupling nội bộ/boilerplate | Chọn abstraction có mục đích |

## 33. Checklist triển khai một ranh giới mới

1. Đọc hợp đồng SDK: kiểu mutable, khả năng giữ tham chiếu, thread safety và tài nguyên.
2. Xác định **tầng sở hữu** SDK, transaction/session và exception.
3. Thiết kế **model miền** bằng kiểu rõ ý nghĩa: ID, tiền, thời gian, trạng thái, version.
4. Chọn **value object** bất biến, kiểm tra constructor/factory.
5. Viết mapper inbound: chuyển từng phần tử mutable thành dữ liệu miền.
6. Viết mapper outbound: tạo DTO, list, bean con và Date mới nếu SDK có thể sửa.
7. Tách **hàm thuần** để tính quy tắc từ snapshot.
8. Chỉ đặt port/facade khi có ranh giới hợp đồng thực tế.
9. Phân loại absence, validation, timeout, conflict và cancellation.
10. Xác định concurrency của SDK và cách chụp snapshot nhất quán.
11. Thiết kế cập nhật với transaction/version thật, tránh check-then-act.
12. Giữ resource ownership: close, unsubscribe, giải phóng transaction đúng lúc.
13. Kiểm thử mutation đầu vào và đầu ra sau chuyển đổi.
14. Kiểm thử lỗi và transaction bằng tích hợp thực khi có thể.
15. Đo chi phí copy/ORM lazy loading và tối ưu theo dữ liệu thật.

## 34. Bài tập thực hành

### Bài 1 — Tính bất biến giả

```java
record Wrapper(List<LegacyTag> tags) {
    Wrapper {
        tags = List.copyOf(tags);
    }
}
```

Đã bất biến sâu chưa?

**Đáp án:** Chưa. Cấu trúc list không sửa được nhưng mỗi `LegacyTag` vẫn mutable. Chuyển từng tag thành `String` hoặc value object bất biến, rồi tạo list snapshot.

### Bài 2 — Date ở constructor và getter

Một class giữ `Date` trong trường `private final`, constructor lưu thẳng Date đầu vào, getter trả thẳng field. Có bao nhiêu đường sửa trạng thái?

**Đáp án:** Ít nhất hai: sửa Date từ tham chiếu caller còn giữ và sửa Date qua getter. Cần defensive copy khi nhận và trả hoặc lưu `Instant`.

### Bài 3 — Mapper có phải hàm thuần?

`ProductMapper.fromLegacy(bean)` không thay đổi bean. Có đủ để kết luận đó là hàm thuần không?

**Đáp án:** Không nếu `bean` mutable. Cùng một tham chiếu `bean` có thể cho kết quả khác nhau khi state ngoài đổi; nhưng kết quả snapshot sau khi tạo có thể được dùng trong các hàm thuần.

### Bài 4 — Ghi ngược ra SDK

SDK nhận `LegacyProduct` và thêm tag vào `getTags()`. Vì sao không truyền list tag gốc của snapshot miền cho SDK?

**Đáp án:** SDK có quyền mutate DTO. Tạo list mutable và từng bean tag mới để không rò quyền sửa từ thư viện vào miền.

### Bài 5 — Đọc đồng thời

Thread A sửa title và price, thread B chạy mapper. Record kết quả có bảo đảm là một phiên bản nguyên tử không?

**Đáp án:** Không. Cần một giao thức ownership, lock dùng chung, transaction hoặc snapshot API của nguồn.

### Bài 6 — Lost update

T1 và T2 đều đọc version 5, T2 ghi thành version 6, T1 tiếp tục ghi. Bất biến của record có ngăn ghi đè không?

**Đáp án:** Không. Phải có optimistic locking/CAS **nguyên tử** ở DB/SDK hoặc transaction thích hợp.

### Bài 7 — Lỗi tra cứu

SDK trả null khi không có sản phẩm, ném exception khi timeout. Port có nên trả `Optional.empty()` cho cả hai?

**Đáp án:** Không. Null có thể chuyển thành `Optional.empty()` cho not-found theo hợp đồng. Timeout là failure khác, cần giữ exception/cause hoặc lỗi có kiểu.

### Bài 8 — Getter của ORM

Vì sao hàm miền chỉ gọi `entity.getOrders()` vẫn có thể phát sinh I/O?

**Đáp án:** Quan hệ có thể lazy-load thông qua persistence context. Hãy chuyển entity sang snapshot trong repository/transaction phù hợp trước khi đưa vào lõi.

### Bài 9 — Listener

SDK gửi cùng một bean mutable cho nhiều sự kiện. Làm sao bảo vệ pipeline nghiệp vụ?

**Đáp án:** Tạo immutable event/snapshot ở adapter cho từng lần phát, quản lý thread và vòng đời listener, và bảo đảm chụp nhất quán theo hợp đồng SDK.

### Bài 10 — Cần copy 300 MB không?

SDK trả một ByteBuffer 300 MB, hàm miền chỉ cần 16 byte header. Có nên sao chép toàn bộ payload?

**Đáp án:** Không nhất thiết. Trích và copy đúng dữ liệu header theo contract; nếu cần toàn bộ thì cân nhắc stream/chunking hoặc ownership độc quyền. Read-only view không tự là snapshot.

### Bài 11 — Có cần facade đầy đủ không?

Một script ngắn gọi một phương thức thread-safe của SDK, không chia sẻ object mutable và không có logic nghiệp vụ. Có cần cả port, facade, mapper và repository không?

**Đáp án:** Không bắt buộc. Chọn abstraction theo rủi ro thật và chi phí bảo trì; một adapter nhỏ hoặc lời gọi trực tiếp có thể đủ.

### Bài 12 — Hàm thuần

`ProductRules.discount(snapshot, 500)` nhận snapshot bất biến và trả giá trị mới, không đọc đồng hồ/DB. Vì sao dễ kiểm thử hơn khi tính giá trực tiếp trong SDK client?

**Đáp án:** Đầu vào và kết quả rõ; không cần mock mạng hay session, không có trạng thái mutable chung; có thể so sánh kết quả theo giá trị.

### Bài 13 — Retry lệnh trừ kho

Server đã thực hiện lệnh trừ kho nhưng response timeout. Adapter có thể retry vô điều kiện vì lệnh đầu vào là immutable không?

**Đáp án:** Không. Tính bất biến của command không bảo đảm at-most-once/exactly-once execution. Cần idempotency key, kiểm tra trạng thái hoặc transaction/version được hỗ trợ.

### Bài 14 — Ranh giới đúng

Những thông tin nào nên nằm trong `ProductSnapshot`: title, price, version, SDK connection, session token, last-used cursor?

**Đáp án:** Những **giá trị nghiệp vụ cần thiết** như title/price và có thể version để ghi có điều kiện. SDK connection, session token và cursor là capability/chi tiết hạ tầng mutable, nên nằm ở adapter hoặc tài nguyên riêng, không ở domain snapshot.

## 35. Tổng kết

**Bao bọc thư viện khả biến bằng ranh giới dữ liệu bất biến** là chiến lược kết hợp hướng đối tượng và lập trình hàm thực dụng: dùng interface, facade, adapter để đóng gói SDK; chuyển đối tượng mutable thành snapshot có ý nghĩa miền khi đọc; tạo các DTO mutable độc lập khi ghi; giữ lõi tính toán trên những giá trị bất biến và phép biến đổi thuần.

`final`, `record`, `Collections.unmodifiableList` và `List.copyOf` không tự bảo đảm bất biến sâu cho graph có phần tử mutable. `Date`, byte array, buffer, ORM entity và listener cần chính sách ownership, lifetime và chuyển đổi riêng. Một record bất biến vẫn có thể chứa dữ liệu sai hoặc là snapshot không nhất quán nếu được tạo từ nguồn đang bị sửa đồng thời.

Ranh giới đúng **không thay thế** transaction, optimistic locking, quản lý cancellation, lỗi tích hợp hoặc idempotency. Những trách nhiệm đó thuộc tầng có khả năng thực hiện hiệu ứng. Lợi ích lớn nhất là **chỉ cho trạng thái mutable tồn tại tại nơi có hợp đồng và người chịu trách nhiệm rõ ràng**, để phần lõi có thể dễ suy luận, hợp thành và kiểm thử.

**Không cần loại bỏ mutation khỏi mọi thư viện; cần ngăn quyền sửa và những phụ thuộc ẩn đi xuyên qua ranh giới của mô hình nghiệp vụ.**
