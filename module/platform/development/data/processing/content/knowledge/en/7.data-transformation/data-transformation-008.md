# Áp dụng hàm chuyển đổi dùng chung cho nhiều công đoạn

Một pipeline xử lý dữ liệu thường nhận cùng một ý nghĩa nghiệp vụ qua nhiều đường: đơn hàng được đọc từ file trong job batch, nhận từ API khi xử lý trực tuyến và phát lại từ hàng đợi khi khôi phục sự cố. Nếu mỗi công đoạn tự viết cách chuẩn hóa mã, chuyển số tiền hoặc diễn giải thời gian, cùng một bản ghi có thể cho ra các kết quả khác nhau. Sự không nhất quán ấy lan sang bước lọc, gom nhóm, join và tổng hợp; đến lúc đối soát rất khó biết kết quả sai ở đâu.

Trong chương **Biến đổi dữ liệu** của module **DATA_PROCESSING**, bài này hướng dẫn xây dựng **hàm chuyển đổi dùng chung có hợp đồng rõ ràng**, kết hợp thành các phép biến đổi bản ghi, rồi áp dụng an toàn ở nhiều công đoạn. Kiến thức liên quan trực tiếp đến Java Collections và Stream API, pipeline batch, streaming và phân tán, cũng như xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt hàm chuyển đổi một trường, hàm chuyển đổi bản ghi và một công đoạn pipeline.
2. Thiết kế hàm có đầu vào/đầu ra, quy tắc null, lỗi, kiểu dữ liệu và phiên bản rõ ràng để tái sử dụng.
3. Dùng `Function<T, R>`, method reference, `map`, `andThen` và `compose` để ghép các hàm trong Java.
4. Áp dụng cùng một bộ chuyển đổi cho batch, sự kiện trực tuyến và phát lại mà không làm thay đổi ý nghĩa dữ liệu.
5. Đặt đúng ranh giới giữa hàm thuần và truy cập I/O, tra cứu bảng đối chiếu hoặc thao tác có trạng thái.
6. Kiểm chứng kết quả sau từng công đoạn, nhận diện sai số, mất bản ghi, xử lý trùng và thay đổi phiên bản.

## 2. Vì sao nhiều công đoạn cần dùng chung một hàm?

Giả sử đơn hàng có các trường:

| Trường nguồn | Dữ liệu ví dụ | Kết quả cần có |
|---|---|---|
| `orderId` | `" O-001 "` | `"O-001"` |
| `sourceSystem` | `" pos "` | `"POS"` |
| `categoryAlias` | `" dt "` | `"DT"`; sau lookup thành `"PHONE"` |
| `amount` | `"12.50"` | `1250` đơn vị tiền nhỏ nhất |
| `occurredAt` | `"2026-11-29T01:00:00Z"` | Java `Instant` |

Cùng bản ghi có thể đi qua ba đường xử lý:

- **Batch:** đọc file đơn hàng trong ngày, chuẩn hóa rồi tổng hợp doanh thu.
- **Streaming:** nhận sự kiện mới, chuẩn hóa rồi ghép với danh mục và cập nhật số liệu theo cửa sổ.
- **Replay/đối soát:** đọc lại dữ liệu hoặc log sau sự cố để so sánh kết quả.

Nếu batch dùng `trim()` nhưng streaming bỏ khoảng trắng theo cách khác, mã danh mục có thể không join được. Nếu một nơi chuyển tiền bằng `double` rồi làm tròn, nơi khác dùng `BigDecimal`, tổng có thể lệch. Nếu một nơi dùng múi giờ máy chủ còn nơi khác dùng UTC, các cửa sổ thời gian có thể phân nhóm khác nhau.

Đưa quy tắc chuyển đổi về **một hợp đồng có thể gọi lại** giúp mọi đường xử lý dùng cùng cách hiểu dữ liệu. Tuy nhiên, chỉ nên dùng chung khi **ngữ nghĩa thực sự giống nhau**. Ví dụ, mã danh mục có thể không phân biệt chữ hoa/thường nhưng mã xác thực hoặc khóa định danh của một hệ thống khác lại phân biệt; không ép cả hai dùng chung một hàm viết hoa.

## 3. Ba cấp độ chuyển đổi

| Cấp độ | Ví dụ | Đầu vào → đầu ra | Khả năng dùng lại |
|---|---|---|---|
| Chuyển đổi trường | `normalizeCategoryAlias` | `String → String` | Nhiều nguồn và nhiều bước cần cùng quy tắc alias |
| Chuyển đổi bản ghi | `cleanOrder` | `RawOrder → CleanOrder` | Batch và streaming cùng dùng schema chuẩn hóa |
| Chuyển đổi giàu ngữ cảnh | `classifyOrder` | `CleanOrder + MappingSnapshot → ClassifiedOrder` | Nhiều job dùng một bảng mapping đã chốt phiên bản |

Một pipeline là **chuỗi công đoạn**, có thể chứa nhiều hàm chuyển đổi và cả bước không phải hàm thuần: đọc nguồn, ghi kết quả, phân vùng, nhận checkpoint hoặc gọi dịch vụ. Không nên trộn mọi việc này vào một hàm tổng quát chỉ để có một điểm gọi duy nhất.

### Hàm thuần và hàm có tác dụng phụ

Một **hàm thuần** chỉ phụ thuộc vào đối số, không sửa dữ liệu được chia sẻ và không thực hiện I/O. Với cùng giá trị đầu vào và cùng cấu hình bất biến, hàm cho cùng kết quả. Hàm như chuẩn hóa chuỗi hoặc chuyển chuỗi tiền thành đơn vị nhỏ nhất phù hợp với mô hình này.

Ngược lại, một hàm vừa chuyển đổi vừa truy vấn database, ghi log nghiệp vụ, tăng bộ đếm mutable hay gọi API từ xa có tác dụng phụ. Khi chạy lại, chạy song song hoặc retry, các tác dụng phụ có thể phát sinh thêm một lần và khiến kết quả khó dự đoán. Nên tách **lấy dữ liệu tham chiếu** ra khỏi **hàm ánh xạ theo dữ liệu tham chiếu**.

## 4. Hợp đồng của một hàm chuyển đổi dùng chung

Trước khi chia sẻ một hàm cho nhiều công đoạn, ghi rõ:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Kiểu đầu vào và đầu ra | Hàm nhận chuỗi, record hay object? Trả kiểu nào? |
| Ý nghĩa nghiệp vụ | Đơn vị tiền là đồng, cent hay số thập phân? Mã có phân biệt hoa thường không? |
| Quy tắc chuẩn hóa | Có được xóa khoảng trắng, viết hoa, chuẩn hóa Unicode không? |
| Null và dữ liệu rỗng | Từ chối, trả kết quả đánh dấu lỗi hay sử dụng giá trị mặc định hợp lệ? |
| Dữ liệu sai | Ném exception, trả `Result`, đưa vào luồng lỗi hay bỏ qua có thống kê? |
| Tính xác định | Có phụ thuộc múi giờ máy, thời điểm hiện tại, locale hay bảng mapping đang thay đổi không? |
| Khả năng chạy đồng thời | Có trạng thái mutable được chia sẻ giữa các thread/worker không? |
| Phiên bản | Khi quy tắc hoặc bảng mapping đổi, có tái lập được kết quả cũ không? |
| Kiểm chứng | Những trường hợp kiểm thử và bất biến nào chứng minh kết quả đúng? |

Ví dụ một hợp đồng chuyển tiền:

> Đầu vào là chuỗi thập phân không âm, dùng dấu chấm, tối đa hai chữ số sau dấu thập phân; đầu ra là `long` biểu diễn đơn vị tiền nhỏ nhất với hệ số 100. Không nhận dấu phân tách hàng nghìn, dạng số mũ, chuỗi rỗng, số âm hoặc giá trị vượt phạm vi `long`. Dữ liệu không hợp lệ tạo lỗi rõ ràng và không bị làm tròn âm thầm.

Hợp đồng trên là **ví dụ cho nghiệp vụ giả định có hai chữ số thập phân**. Không phải mọi loại tiền tệ đều có hai chữ số thập phân. Hệ thống thật cần định nghĩa hệ số, đơn vị và quy tắc làm tròn theo nghiệp vụ.

### Đừng nhầm “dùng chung” với “dùng cho mọi trường”

Hàm `normalizeCode(String)` viết hoa có thể thích hợp cho mã nguồn `sourceSystem` và alias danh mục **nếu** cả hai đều không phân biệt hoa thường. Nhưng không nên áp dụng bừa cho email, tên riêng, mật khẩu, mã SKU phân biệt chữ hoa hay giá trị cần giữ nguyên dấu. Chia sẻ **hợp đồng** trước rồi mới chia sẻ **implementation**.

## 5. Tổ chức pipeline từ những hàm nhỏ

```mermaid
flowchart TD
    A[File, API hoặc message] --> B[Đọc và giải mã nguồn]
    B --> C[cleanOrder: chuẩn hóa các trường]
    C --> D[Kiểm tra dữ liệu và quy tắc nghiệp vụ]
    D --> E[classifyOrder: tra snapshot danh mục]
    E --> F{Bản ghi hợp lệ?}
    F -->|Có| G[Filter và định tuyến]
    F -->|Không| H[Luồng lỗi và thống kê]
    G --> I[GroupBy, join, tổng hợp theo cửa sổ]
    I --> J[Ghi đầu ra và checkpoint]
    E -. dùng mappingVersion .-> K[Mapping snapshot đã kiểm tra]
```

**Điểm tái sử dụng chính** là các hàm chuẩn hóa trường, chuyển bản ghi và tra cứu theo snapshot. Bước đọc nguồn và ghi đầu ra có thể khác nhau giữa file, message broker và database; không cần ép chúng có chung implementation. Sau khi chuyển đổi, các bước lọc, gom nhóm và join có thể dựa vào kiểu dữ liệu chuẩn thay vì liên tục giải mã lại chuỗi thô.

## 6. Java 17+: ví dụ hoàn chỉnh, có thể gọi lại từ nhiều công đoạn

Ví dụ dùng `record` bất biến để phân tách schema thô, schema sạch và schema đã phân loại. Bảng đối chiếu có khóa là bộ `(sourceSystem, categoryAlias)` để cùng một alias ở hai nguồn có thể có ý nghĩa khác nhau. Các hàm chuyển đổi **không đọc/ghi I/O** và không sửa dữ liệu nguồn.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class SharedTransformDemo {
    record RawOrder(
            String orderId,
            String sourceSystem,
            String categoryAlias,
            String amountText,
            String occurredAt
    ) {}

    record CleanOrder(
            String orderId,
            String sourceSystem,
            String categoryAlias,
            long amountCents,
            Instant occurredAt
    ) {}

    record ClassifiedOrder(
            String orderId,
            String categoryCode,
            long amountCents,
            Instant occurredAt
    ) {}

    record LookupKey(String sourceSystem, String categoryAlias) {}

    static String requiredId(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Thiếu orderId");
        }
        return raw.strip();
    }

    // Chỉ dùng cho các trường mà hợp đồng cho phép bỏ
    // khoảng trắng đầu/cuối và không phân biệt hoa/thường.
    static String normalizeCode(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Mã không được rỗng");
        }
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    // Đầu vào: số tiền dạng decimal, tối đa 2 chữ số lẻ.
    // Ví dụ "12.50" -> 1250. Không làm tròn âm thầm.
    static long parseCents(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Thiếu số tiền");
        }
        String value = raw.strip();
        if (!value.matches("\\d+(?:\\.\\d{1,2})?")) {
            throw new IllegalArgumentException(
                    "Số tiền không đúng định dạng: " + value);
        }
        try {
            return new BigDecimal(value)
                    .movePointRight(2)
                    .longValueExact();
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Số tiền vượt phạm vi long: " + value, ex);
        }
    }

    // Hợp đồng: ISO-8601 với thời điểm xác định.
    static Instant parseOccurredAt(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Thiếu occurredAt");
        }
        try {
            return Instant.parse(raw.strip());
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    "Thời điểm không hợp lệ: " + raw, ex);
        }
    }

    // Chuyển record thô sang schema sạch, gọi lại các hàm trường.
    static CleanOrder cleanOrder(RawOrder raw) {
        return new CleanOrder(
                requiredId(raw.orderId()),
                normalizeCode(raw.sourceSystem()),
                normalizeCode(raw.categoryAlias()),
                parseCents(raw.amountText()),
                parseOccurredAt(raw.occurredAt())
        );
    }

    // Mapping được truyền vào thay vì truy cập DB hoặc state ẩn.
    static ClassifiedOrder classifyOrder(
            CleanOrder clean,
            Map<LookupKey, String> mapping
    ) {
        LookupKey key = new LookupKey(
                clean.sourceSystem(), clean.categoryAlias());
        String categoryCode = mapping.get(key);
        if (categoryCode == null) {
            throw new IllegalArgumentException(
                    "Chưa có mapping danh mục cho " + key);
        }
        return new ClassifiedOrder(
                clean.orderId(), categoryCode,
                clean.amountCents(), clean.occurredAt()
        );
    }

    // Tái sử dụng cùng transformer cho nhiều tập đầu vào.
    static Map<String, Long> totalByCategory(
            List<RawOrder> orders,
            Function<RawOrder, ClassifiedOrder> transformer
    ) {
        return orders.stream()
                .map(transformer)
                .collect(Collectors.toMap(
                        ClassifiedOrder::categoryCode,
                        ClassifiedOrder::amountCents,
                        (a, b) -> Math.addExact(a, b),
                        TreeMap::new
                ));
    }

    public static void main(String[] args) {
        // Snapshot tham chiếu đã được chuẩn hóa và kiểm tra
        // tính duy nhất của LookupKey tại bước nạp cấu hình.
        Map<LookupKey, String> mapping = Map.of(
                new LookupKey("POS", "DT"), "PHONE",
                new LookupKey("CRM", "01"), "PHONE",
                new LookupKey("POS", "MT"), "LAPTOP"
        );

        Function<RawOrder, CleanOrder> clean =
                SharedTransformDemo::cleanOrder;
        Function<CleanOrder, ClassifiedOrder> classify =
                order -> classifyOrder(order, mapping);
        Function<RawOrder, ClassifiedOrder> sharedTransformer =
                clean.andThen(classify);

        List<RawOrder> online = List.of(
                new RawOrder("O-1", " pos ", " dt ",
                        "12.50", "2026-11-29T01:00:00Z"),
                new RawOrder("O-2", "crm", "01",
                        "7.25", "2026-11-29T01:02:00Z")
        );
        List<RawOrder> replay = List.of(
                new RawOrder("O-3", "POS", "DT",
                        "1.10", "2026-11-29T01:10:00Z"),
                new RawOrder("O-4", "POS", "mt",
                        "3.00", "2026-11-29T01:12:00Z")
        );

        System.out.println(totalByCategory(online, sharedTransformer));
        System.out.println(totalByCategory(replay, sharedTransformer));
    }
}
```

Kết quả kỳ vọng:

```text
{PHONE=1975}
{LAPTOP=300, PHONE=110}
```

Hai tập `online` và `replay` sử dụng **cùng một `sharedTransformer`**, nên mã `pos`, `POS`, ` dt ` và `DT` được xử lý theo cùng hợp đồng. Giá trị tiền được đổi sang đơn vị nhỏ nhất trước khi tổng hợp; `Math.addExact()` phát hiện tràn `long` thay vì âm thầm tạo số sai. `TreeMap` chỉ giúp thứ tự hiển thị có tính ổn định trong ví dụ; kết quả nghiệp vụ không phụ thuộc thứ tự bản đồ.

**Giới hạn có chủ ý của ví dụ:** nó áp dụng chính sách **fail-fast** khi gặp bản ghi sai hoặc thiếu mapping; một exception sẽ dừng phép tổng hợp hiện tại. Hệ thống thật cần quyết định chính sách bản ghi lỗi, theo dõi số lượng lỗi và bảo toàn các bản ghi để đối soát. Ví dụ sử dụng bảng mapping tĩnh đã kiểm tra; mã sản xuất cần quy trình nạp, xác thực và quản lý phiên bản mapping.

### Vì sao chia thành ba hàm?

- `normalizeCode`, `parseCents` và `parseOccurredAt` có hợp đồng riêng; dùng ở bất cứ công đoạn nào nhận dữ liệu cùng định dạng.
- `cleanOrder` kết hợp các hàm trường thành một phép chuyển schema, nên mọi pipeline có thể nhận cùng kiểu `CleanOrder`.
- `classifyOrder` bổ sung ngữ nghĩa từ bảng đối chiếu; bảng này được **truyền vào** để có thể dùng snapshot khác nhau khi cần tái lập một batch cũ.

Nếu mục tiêu chỉ tính doanh thu theo nguồn, có thể dùng `cleanOrder` mà chưa cần `classifyOrder`. Nếu mục tiêu báo cáo theo danh mục, ghép thêm `classifyOrder`. Việc tách nhỏ khiến hàm dùng chung được tái sử dụng đúng mức, không buộc mọi luồng phải làm toàn bộ công việc.

## 7. Kết hợp hàm với `Function`, `map`, `compose` và `andThen`

Trong Java:

```java
Function<String, String> strip = String::strip;
Function<String, String> upper =
        value -> value.toUpperCase(Locale.ROOT);

Function<String, String> normalizeA = strip.andThen(upper);
Function<String, String> normalizeB = upper.compose(strip);
```

Cả hai tương đương cho hợp đồng minh họa:

```text
normalizeA(x) = upper(strip(x))
normalizeB(x) = upper(strip(x))
```

- `a.andThen(b)` nghĩa là thực hiện `a` **trước**, sau đó `b`.
- `b.compose(a)` nghĩa là thực hiện `a` **trước**, sau đó `b`.
- `stream.map(f)` áp dụng `f` cho **từng phần tử**; nó không tự loại bản ghi lỗi.
- `stream.filter(predicate)` chỉ giữ phần tử thỏa điều kiện, làm thay đổi số bản ghi.
- `stream.flatMap(f)` dùng khi **một phần tử đầu vào sinh ra không, một hoặc nhiều phần tử đầu ra**.

Đối với `RawOrder → CleanOrder → ClassifiedOrder`, thứ tự có ý nghĩa: không thể phân loại theo `LookupKey` sạch trước khi chuẩn hóa nguồn và alias. Với xử lý đa luồng, các hàm được gọi trong `map` nên tránh sửa state chia sẻ hoặc phụ thuộc vào thứ tự không được cam kết.

### Tái sử dụng qua method reference

Hai cách sau đều gọi cùng bộ quy tắc:

```java
List<CleanOrder> cleanA =
        online.stream().map(SharedTransformDemo::cleanOrder).toList();

Function<RawOrder, CleanOrder> clean =
        SharedTransformDemo::cleanOrder;
List<CleanOrder> cleanB =
        online.stream().map(clean).toList();
```

Chọn cách thứ hai khi cần truyền transformer sang các thành phần khác hoặc xây dựng chuỗi `andThen`. Nếu chỉ dùng tại một điểm, method reference trực tiếp thường dễ đọc hơn. Không cần tạo lớp tiện ích hoặc cấu trúc generic phức tạp cho mọi phép gọi nhỏ.

## 8. Chia sẻ hàm giữa các công đoạn khác nhau

| Nơi sử dụng | Hàm có thể dùng chung | Dữ liệu sau chuyển đổi |
|---|---|---|
| Đọc file batch | `cleanOrder` | Schema chuẩn để lọc, join, tổng hợp |
| Nhận message streaming | `cleanOrder` | Event đã kiểm tra và có thời điểm chuẩn |
| Đối soát/replay | `cleanOrder` với cùng version | Kết quả có thể so sánh với lần xử lý trước |
| Join danh mục | `normalizeCode` rồi `classifyOrder` | Khóa danh mục chuẩn |
| Xác định cửa sổ thời gian | `parseOccurredAt`, hoặc `Instant` đã có từ `CleanOrder` | Tránh diễn giải lại chuỗi timestamp |
| Tổng hợp doanh thu | `parseCents` tại ranh giới nhập; về sau dùng `long` | Không lặp lại thao tác parse ở `groupBy` |
| Kiểm tra dữ liệu | Dùng cùng parser để tạo test case hợp lệ/lỗi | Quy tắc kiểm chứng nhất quán |

**Không nên parse nhiều lần:** nếu bản ghi đã được chuyển thành `CleanOrder`, công đoạn tiếp theo nên dùng `amountCents` và `occurredAt` đã có kiểu dữ liệu chính xác. Gọi lại parser từ chuỗi gốc ở mỗi bước vừa tốn CPU vừa tạo khả năng mỗi nơi áp một phiên bản quy tắc khác nhau.

### Ngữ cảnh pipeline và dependency injection

Không phải mọi phép biến đổi đều chỉ nhận một đối số. Phân loại theo bảng danh mục, chuyển đổi tỷ giá hoặc áp lịch nghiệp vụ cần thêm ngữ cảnh:

```java
// Snapshot được cấp trước khi xử lý, không truy vấn DB trong mapper.
Function<CleanOrder, ClassifiedOrder> classify =
        order -> SharedTransformDemo.classifyOrder(order, mapping);
```

Khi toàn bộ `mapping` là snapshot bất biến, transformer tạo từ lambda này vẫn cho cùng kết quả với cùng bản ghi. Nếu lambda đọc một `HashMap` đang được sửa từ thread khác, kết quả có thể khác nhau giữa các phần tử của cùng batch và gặp lỗi race condition. Hãy tải và kiểm tra snapshot trước, sau đó công bố phiên bản hoàn chỉnh cho pipeline dùng.

## 9. Xử lý lỗi ở ranh giới chuyển đổi

Hàm dùng chung phải có **chính sách lỗi**, vì một lỗi trong `map` thường làm terminal operation thất bại nếu không được xử lý. Với batch lớn hoặc streaming, việc dừng cả luồng vì một mã thiếu có thể không phù hợp, nhưng bỏ qua bản ghi âm thầm cũng gây mất dữ liệu.

Ba kiểu hợp đồng phổ biến:

| Cách thiết kế | Hành vi | Phù hợp khi |
|---|---|---|
| Fail-fast bằng exception | Dừng xử lý ở lỗi đầu tiên | Dữ liệu đầu vào phải sạch, cấu hình sai cần chặn ngay |
| Kết quả có trạng thái | `Success<T>` hoặc `Failure(code, reason, raw)` | Cần tiếp tục xử lý và đối soát từng bản ghi lỗi |
| Phân nhánh lỗi ở pipeline | Đưa lỗi sang quarantine/dead-letter, metric, log | Streaming cần không làm tắc toàn luồng bởi một record |

Một hợp đồng kết quả có thể định nghĩa:

```java
sealed interface TransformResult<T>
        permits TransformSuccess, TransformFailure {}

record TransformSuccess<T>(T value)
        implements TransformResult<T> {}

record TransformFailure<T>(String errorCode, String description)
        implements TransformResult<T> {}
```

Đoạn trên minh họa **kiểu dữ liệu**. Khi triển khai thực tế, có thể bổ sung định danh bản ghi, giá trị thô hoặc tham chiếu tới đầu vào để điều tra. Không đặt mọi lỗi vào chung một chuỗi tự do nếu các hệ thống sau cần thống kê theo loại.

Quy trình có thể là:

```text
raw record
  -> validate/convert
       -> Success(record sạch) -> filter -> join -> aggregate -> sink
       -> Failure(code, context) -> quarantine + error metrics
```

Số bản ghi phải được **đối soát**, chẳng hạn:

```text
input = success + rejected
```

Điều kiện trên tính ở ranh giới chuyển đổi một-đầu-vào-một-kết-quả. Nếu các bước trước đó đã lọc hoặc loại trùng, hoặc một bản ghi có thể sinh ra nhiều bản ghi mới, phải điều chỉnh bất biến theo ngữ nghĩa thực tế. Khi ghi song song hai nhánh thành công/lỗi, cần thiết kế cách xác nhận tiến độ và retry tránh mất hoặc nhân đôi bản ghi.

### Ngoại lệ không phải là điều khiển luồng miễn phí

Exception phù hợp với lỗi nghiêm trọng hoặc trường hợp hiếm. Nếu một nguồn có hàng triệu bản ghi và vài phần trăm mã lỗi, việc ném exception cho mỗi bản ghi có thể tạo overhead lớn và làm log khó đọc. Một `TransformResult` có mã trạng thái rõ ràng có thể thuận tiện hơn. Tuy nhiên vẫn cần chặn lỗi lập trình, cấu hình mapping mâu thuẫn hoặc vi phạm invariant; không chuyển mọi exception thành “dữ liệu xấu” rồi tiếp tục.

## 10. Tính xác định, idempotence và thứ tự biến đổi

Để cùng một dữ liệu có thể được phát lại và đối soát, các hàm dùng chung nên có tính **xác định**:

- Chọn `Locale.ROOT` hoặc locale được hợp đồng chỉ định thay vì locale mặc định của máy.
- Chuyển thời điểm về kiểu `Instant`/`ZonedDateTime` theo quy tắc nhất quán; làm rõ múi giờ của chuỗi không chứa offset.
- Dùng `BigDecimal` hoặc đơn vị tiền nguyên để xử lý dữ liệu cần độ chính xác; tránh tính tiền bằng `double`.
- Không gọi `Instant.now()`, số ngẫu nhiên, API ngoài hoặc đọc cấu hình mutable trực tiếp trong hàm thuần nếu kết quả cần tái lập; đưa các giá trị phụ thuộc ngữ cảnh vào dưới dạng đối số.
- Lưu phiên bản bộ quy tắc và dữ liệu tham chiếu khi chúng ảnh hưởng đến kết quả.

### Idempotence chỉ áp dụng khi hợp đồng cho phép

Một hàm chuẩn hóa alias có thể được thiết kế sao cho:

```text
normalizeCode(normalizeCode(x)) = normalizeCode(x)
```

Nhưng không thể mặc định mọi phép chuyển đổi đều idempotent. Ví dụ, phép `amountInCents = amountDecimal * 100` không được chạy hai lần trên số đã chuyển sang cent; đó là lý do kiểu dữ liệu/record sau chuyển đổi phải phân biệt với đầu vào. Tương tự, cộng vào bộ đếm tổng hợp có tác dụng phụ, chạy lại có thể làm tăng số lần đóng góp nếu không có idempotency key hoặc cơ chế chống xử lý trùng.

### Thứ tự chuyển đổi có thể đổi kết quả

Ví dụ nếu tính doanh thu chỉ cho danh mục `PHONE`:

```text
Sai:  lọc rawCategory = "PHONE" -> bỏ mất "DT", "dt"
Đúng: chuẩn hóa alias -> lookup mã chuẩn -> lọc categoryCode = "PHONE"
```

Với giá trị tiền, nên parse và kiểm tra tính hợp lệ **trước** tổng hợp. Với thời điểm, cần xác định event time **trước** phân cửa sổ. Không đổi thứ tự `map` và `filter` chỉ vì trông chúng giống hai thao tác độc lập; kiểm tra xem predicate đang dựa trên dạng thô hay dạng đã biến đổi.

## 11. Batch, streaming và xử lý phân tán

### 11.1. Batch

Batch thường có một phạm vi dữ liệu xác định, nên dễ:

1. Chốt phiên bản mã nguồn, quy tắc chuyển đổi và snapshot mapping.
2. Đọc nguồn theo từng phần; chuyển record rồi xử lý/ghi phần đã hợp lệ.
3. Thống kê số đầu vào, số lỗi, số đầu ra và tổng giá trị trước/sau.
4. Lưu metadata cho lần chạy để khi xử lý lại có thể dùng đúng logic cũ hoặc chủ đích nâng phiên bản.

Trong ví dụ Java, `List<RawOrder>` chỉ là đầu vào nhỏ để minh họa. Với dữ liệu lớn, cần iterator/reader theo batch, đóng tài nguyên I/O đúng lúc và không tích toàn bộ record vào `List`. Map tổng hợp vẫn dùng bộ nhớ phụ thuộc số nhóm, dù đã chuyển dữ liệu theo dòng.

### 11.2. Streaming

Trong luồng liên tục, hàm chuyển đổi có thể được gọi hàng nghìn lần mỗi giây, ngay trước bước phân vùng hoặc cập nhật state. Nếu một worker dùng mapping mới còn worker khác dùng mapping cũ, cùng mã nguồn có thể được gán thành hai khóa chuẩn khác nhau; các phép `groupBy` theo cửa sổ sẽ bị chia lệch.

Cần định nghĩa điểm kích hoạt phiên bản (ví dụ ranh giới batch, checkpoint hoặc event time), cách phân phối snapshot và quy tắc với sự kiện đến muộn. **Thay đổi logic hoặc bảng mapping** có thể yêu cầu di chuyển hoặc tính lại state hiện có; chỉ cập nhật hàm ở đầu vào không tự chuyển đổi các khóa cũ đã lưu trong state.

Hàm dùng chung không tự tạo ra khả năng **exactly-once**. Nếu consumer đọc lại sự kiện sau lỗi, việc chuyển đổi thuần có thể lặp an toàn về **giá trị**, nhưng phép ghi sink hoặc cập nhật tổng cần idempotency/checkpoint/transaction theo bảo đảm hệ thống.

### 11.3. Xử lý phân tán

Khi triển khai lên nhiều partition/worker:

- Phiên bản hàm và dữ liệu tham chiếu phải tương thích trên mọi worker của cùng một đợt xử lý.
- Ưu tiên record bất biến và hàm không chứa trạng thái mutable chia sẻ, nhất là khi dùng Java `parallelStream()`.
- Đảm bảo dependency có thể được phân phối/khởi tạo trên worker; tránh capture kết nối DB, stream I/O hoặc object không thể serialize trong closure khi framework cần gửi function qua mạng.
- Nếu phải tra cứu remote mỗi record, đặt cache, giới hạn request, timeout và backpressure; tránh biến mapper thành nút nghẽn I/O.
- Quan sát độ lệch khóa sau chuẩn hóa: gộp nhiều alias thành một mã chuẩn có thể làm xuất hiện hot key tại bước phân vùng hoặc gom nhóm.

Việc dùng Java Stream API trên một JVM và một hệ thống stream processing phân tán là hai mô hình khác nhau. Các hàm chuyển đổi thuần có thể dùng chung về **ngữ nghĩa** hoặc đóng gói thư viện, nhưng lifecycle của consumer, checkpoint và state do hệ chạy tương ứng quản lý.

## 12. Thiết kế thư viện chuyển đổi dùng chung

Với module DATA_PROCESSING, có thể tổ chức theo các nhóm trách nhiệm:

| Thành phần | Trách nhiệm | Tránh chứa |
|---|---|---|
| `CodeNormalization` | Chuẩn hóa mã theo hợp đồng cho từng loại trường | Truy vấn database, sửa bảng mapping |
| `MoneyParsing` | Chuyển chuỗi tiền sang kiểu chính xác | Đọc tỷ giá hiện tại hoặc thay đổi đơn vị âm thầm |
| `TimeParsing` | Parse timestamp, xác thực timezone/offset | Gọi đồng hồ hệ thống trong phép parse thuần |
| `RecordTransformers` | Ghép các hàm trường thành bản ghi sạch | Logic I/O nguồn hoặc ghi sink |
| `MappingResolver` | Đối chiếu bằng snapshot được truyền vào | Cache toàn cục mutable không có version |
| `PipelineOrchestrator` | Kết nối reader, transformer, error route, aggregator, sink | Sao chép quy tắc chuẩn hóa |

Không bắt buộc phải tạo sáu lớp cho một chương trình nhỏ. Cách tách phù hợp dựa trên **mức thay đổi và hợp đồng nghiệp vụ**: hai hàm chỉ dùng ở cùng một chỗ có thể ở chung lớp; một quy tắc áp dụng ở nhiều job nên có tên rõ ràng, ví dụ kiểm thử và phiên bản được quản lý.

### Chọn giao diện hàm phù hợp

Java hỗ trợ:

- `Function<T,R>`: chuyển `T` thành `R`.
- `UnaryOperator<T>`: trường hợp đầu vào và đầu ra cùng kiểu `T`.
- `Predicate<T>`: điều kiện lọc, trả `boolean`.
- `BiFunction<T,U,R>`: cần hai đối số, như record và cấu hình.
- Method reference: gọi lại phương thức đã có khi chữ ký phù hợp.

Không cần bọc mọi phép biến đổi thành một `Function` mới nếu lời gọi phương thức trực tiếp dễ đọc hơn. Khi cần cấu hình, có thể dùng lambda đóng trên **snapshot bất biến** hoặc một lớp transformer mang dependency đã kiểm soát. Cần phân biệt “code dùng chung” với việc chia sẻ **trạng thái chạy**.

### Một API được dùng chung phải tiến hóa có kiểm soát

Đổi quy tắc `parseCents()` từ hai chữ số lẻ sang tự động làm tròn có thể thay đổi doanh thu lịch sử. Đổi `normalizeCode()` thành bỏ dấu có thể gộp nhầm khóa. Những thay đổi như vậy cần:

1. Sửa và ghi rõ hợp đồng mới.
2. Bổ sung ca kiểm thử dữ liệu điển hình và dữ liệu biên.
3. Đánh giá hệ quả lên lookup, join, các khóa partition và state.
4. Xác định cần giữ version cũ cho replay hay migrate dữ liệu.
5. Theo dõi chỉ số chất lượng trước/sau rollout.

Không giả định chỉ vì hàm “nằm trong thư viện chung” mà mọi thay đổi đều tương thích ngược.

## 13. Hiệu năng và quan sát

Hàm dùng chung **không đảm bảo** chạy nhanh hơn hay chậm hơn hàm sao chép. Điểm quan trọng là đo đúng chi phí theo từng bước:

| Điểm đo | Chỉ số hữu ích | Ý nghĩa |
|---|---|---|
| Parse/normalize | Thời gian xử lý mỗi record, allocation, CPU | Phát hiện parse lặp hoặc thao tác chuỗi đắt |
| Mapping/lookup | Cache hit/miss, độ trễ, số mã unmapped | Xác định nút nghẽn tra cứu và chất lượng mã |
| Error route | Tỷ lệ lỗi theo mã lỗi, nguồn và version | Nhận biết lỗi cấu hình so với dữ liệu nguồn |
| Group/aggregate | Số khóa, độ lệch partition, state size | Gộp alias có thể tạo hot key |
| Đầu cuối pipeline | Throughput, p95/p99 latency, queue lag | Phát hiện nghẽn và backpressure |
| Đối soát | Input, accepted, rejected, output, tổng tiền | Xác định mất bản ghi, nhân đôi hoặc sai số |

Với phép biến đổi gần như tuyến tính trên mỗi record, CPU thường tăng theo số bản ghi nhân với chi phí xử lý mỗi record. Đừng gọi parser hoặc chuẩn hóa khóa nhiều lần trong một nhánh pipeline khi kết quả đã tồn tại trong bản ghi đã sạch. Ngược lại, không cache mọi kết quả theo khóa nếu cardinality rất cao khiến bộ nhớ tăng không giới hạn.

Đối với các hàm có tham chiếu tới dữ liệu ngoài, hãy đo **thời gian chờ I/O** riêng với CPU chuyển đổi. Khi downstream chậm, cần điều tiết lượng record in-flight, không tích hàng đợi vô hạn chỉ vì mapper có tốc độ xử lý cao.

## 14. Kiểm chứng tính đúng đắn của phép chuyển đổi

### Kiểm thử theo hợp đồng

| Đầu vào / tình huống | Kết quả mong đợi |
|---|---|
| `" dt "`, `"Dt"`, `"DT"` theo hợp đồng viết hoa | Cùng khóa `"DT"` |
| `null` hoặc chuỗi trắng ở trường bắt buộc | Lỗi rõ ràng, không thành mã mặc định tùy tiện |
| `"12.50"` | `1250` đơn vị nhỏ nhất |
| `"12.345"`, `"1,000"`, số âm | Từ chối theo hợp đồng ví dụ |
| Giá trị tiền vượt `long` | Bị phát hiện, không wrap-around |
| Timestamp ISO-8601 có `Z` | Được parse thành `Instant` tương ứng |
| Timestamp không có múi giờ | Từ chối nếu hợp đồng yêu cầu thời điểm xác định |
| POS/`DT` và CRM/`01` | Cùng ra `PHONE` theo snapshot minh họa |
| Alias không tìm thấy | Lỗi mapping hoặc trạng thái rejected theo chính sách |
| Hai batch dùng cùng version hàm và mapping | Cùng record cho kết quả chuyển đổi bằng nhau |
| Replay có trùng eventId | Bước xử lý đầu ra phát hiện/chống trùng nếu nghiệp vụ yêu cầu |

### Bất biến cần bảo toàn

Với pipeline mỗi bản ghi sinh đúng một kết quả thành công hoặc một kết quả lỗi:

```text
count(input) = count(success) + count(rejected)
```

Với một nguồn có phép tổng hợp tiền, kiểm chứng tổng trên tập bản ghi hợp lệ:

```text
sum(amountCents của các bản ghi hợp lệ)
  = sum(amountCents theo từng nhóm trong kết quả tổng hợp)
```

Các phép `filter`, loại trùng và join nhiều-nhiều có thể thay đổi số dòng; bất biến phải đặt **đúng ranh giới** để không kết luận sai. Nếu join theo danh mục có thể match nhiều dòng mapping, việc nhân đôi số tiền là lỗi thiết kế lookup khi nghiệp vụ chỉ cho một mã chuẩn trên mỗi khóa.

### Thử nghiệm thay đổi phiên bản

Khi nâng quy tắc:

1. Chạy bộ dữ liệu mẫu với version cũ và mới.
2. So sánh số dòng thành công/lỗi, mã chuẩn, số tiền và cửa sổ thời gian.
3. Liệt kê trường hợp khác nhau cùng nguyên nhân thay đổi.
4. Xác định liệu cần backfill, cập nhật state hoặc giữ phiên bản cũ cho dữ liệu lịch sử.
5. Chỉ dùng phiên bản mới khi đã xác nhận các khác biệt nghiệp vụ được chấp nhận.

Đây là kiểm chứng **hành vi xử lý dữ liệu**; không thể chỉ dựa vào việc code biên dịch thành công để biết dữ liệu có còn đúng.

## 15. Những sai lầm thường gặp

1. **Sao chép quy tắc chuyển đổi vào mỗi job.** Về lâu dài, các bản sao sai khác nhau dù cùng tên trường.
2. **Dùng một hàm chuẩn hóa cho mọi kiểu mã.** Một số khóa phân biệt chữ hoa, dấu hoặc số 0 đầu chuỗi.
3. **Dùng `double` và làm tròn sau khi tổng hợp tiền.** Lỗi số học dấu phẩy động có thể ảnh hưởng kết quả.
4. **Trả giá trị mặc định khi parse lỗi mà không báo trạng thái.** Bản ghi không hợp lệ âm thầm thành số 0 hoặc khóa `UNKNOWN`.
5. **Truy vấn DB bên trong mỗi lời gọi `map`.** Tạo N+1 requests và phụ thuộc độ trễ, dễ gây quá tải.
6. **Để mapper ghi mutable state chung.** Khó kiểm soát với `parallelStream`, retry và worker phân tán.
7. **Trộn thay đổi phiên bản mapping trong cùng batch.** Không thể tái lập kết quả lịch sử theo một snapshot.
8. **Đọc lại chuỗi thô ở các bước sau.** Trùng chi phí và rủi ro mỗi bước dùng hàm parse khác nhau.
9. **Cho rằng hàm thuần bảo đảm exactly-once cho cả pipeline.** Sink và state cần cơ chế commit/dedup riêng.
10. **Chỉ kiểm tra ví dụ hợp lệ.** Không phát hiện null, overflow, locale, timestamp không múi giờ và mapping thiếu.

## 16. Câu hỏi và bài tập vận dụng

**Bài 1 — Tách hàm.** Một pipeline hiện có một phương thức `processOrder()` vừa parse tiền, đổi mã danh mục, gọi database và ghi báo cáo. Hãy đề xuất ranh giới các hàm thuần dùng chung và các bước I/O để có thể gọi lại từ batch lẫn streaming.

**Bài 2 — Hàm không đúng hợp đồng.** Có hai trường `categoryAlias` và `apiToken`. Một nhóm phát triển muốn gọi `toUpperCase(Locale.ROOT)` cho cả hai. Hãy giải thích tại sao có thể đúng với alias nhưng sai với token.

**Bài 3 — Thứ tự phép biến đổi.** Nguồn chứa `"DT"` và `"PHONE"`, cả hai ánh xạ thành `PHONE`. Hãy so sánh kết quả khi lọc `rawCode == "PHONE"` trước lookup và lọc `canonicalCode == "PHONE"` sau lookup.

**Bài 4 — Xử lý lỗi.** Trong 10.000 bản ghi, có 20 mã danh mục chưa map, 5 chuỗi tiền sai và 3 timestamp không hợp lệ. Thiết kế `TransformResult` để ghi trạng thái rõ ràng, tránh tính một bản ghi hai lần nếu có nhiều lỗi và nêu bất biến đối soát số dòng.

**Bài 5 — Replay.** Bảng mapping danh mục được đổi vào ngày hôm sau. Cùng tập đơn hàng cũ được phát lại để kiểm tra tổng. Cần giữ những thông tin nào về phiên bản hàm, mapping và dữ liệu nguồn để kết quả có thể so sánh?

**Bài 6 — Phân tán.** Hai worker đang xử lý cùng cửa sổ thời gian nhưng sử dụng hai phiên bản chuẩn hóa khóa. Điều gì có thể xảy ra với `groupBy` theo danh mục? Bạn sẽ chọn cách phát hành phiên bản và di chuyển state nào?

## 17. Ghi nhớ

Hàm chuyển đổi dùng chung giúp các công đoạn **cùng thực thi một hợp đồng dữ liệu**, từ khi đọc nguồn đến khi lọc, join, gom nhóm, tổng hợp và đối soát. Để dùng an toàn trong DATA_PROCESSING, hãy giữ hàm nhỏ, có kiểu dữ liệu và quy tắc lỗi rõ ràng, tránh trạng thái mutable và I/O ẩn, truyền dữ liệu tham chiếu dưới dạng snapshot có phiên bản, và chỉ chuyển đổi trường khi ngữ nghĩa của chúng thực sự tương đồng. Sau cùng, kiểm chứng bằng các bản ghi hợp lệ/lỗi, các bất biến đếm và giá trị cùng phép so sánh trước/sau thay đổi phiên bản; việc chia sẻ code chỉ có ý nghĩa khi kết quả nghiệp vụ vẫn nhất quán.
