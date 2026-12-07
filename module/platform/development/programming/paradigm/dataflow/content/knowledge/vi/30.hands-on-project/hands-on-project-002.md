# Xây pipeline làm sạch dữ liệu với kiểm thử từng phép biến đổi

## Mục tiêu dự án

Trong dự án này, bạn sẽ xây dựng một pipeline làm sạch dữ liệu khách hàng bằng Java 17. Pipeline nhận các dòng dữ liệu thô đã được parser tách thành trường, chuẩn hóa giá trị, kiểm tra contract, tách dữ liệu không hợp lệ, loại bản ghi trùng và xuất ra ba nhóm kết quả có thể kiểm tra được.

Sau khi hoàn thành, bạn có thể:

- Thiết kế dataflow graph từ source qua nhiều transformation đến các sink.
- Định nghĩa rõ input/output contract cho từng phép biến đổi.
- Viết transformation thuần, có thể kiểm thử độc lập.
- Tách validation error khỏi lỗi hạ tầng hoặc lỗi lập trình.
- Biểu diễn nhánh accepted/rejected và stateful deduplication.
- Giữ kết quả xác định khi cùng input được chạy lại.
- Viết unit test cho từng transformation và integration test cho toàn pipeline.
- Đối chiếu số lượng record để phát hiện mất dữ liệu hoặc duplicate ngoài ý muốn.
- Nhận biết giới hạn của deduplication in-memory khi chuyển sang dữ liệu lớn hoặc streaming liên tục.

**Phạm vi:** dự án tập trung vào các phép biến đổi sau khi source đã đọc và parse record. Phần đọc file/CSV, kết nối broker, database và triển khai production được xem là boundary có thể bổ sung. Không dùng String.split(",") để parse CSV thực tế vì cách đó không xử lý đúng quoted field, dấu phẩy bên trong dấu nháy và escaped quote.

## 1. Bài toán

Một hệ thống nhận dữ liệu khách hàng từ nhiều nguồn. Dữ liệu có thể chứa khoảng trắng thừa, email viết hoa/thường không thống nhất, số điện thoại có dấu cách/dấu gạch, trường bắt buộc bị bỏ trống hoặc customer ID bị gửi lặp.

Ví dụ dữ liệu đầu vào:

| Dòng nguồn | Customer ID | Họ tên | Email | Điện thoại |
| ---: | --- | --- | --- | --- |
| 1 | c-001 | Nguyen   An | AN@example.com | +84 (912) 345-678 |
| 2 | ?? | (rỗng) | invalid-email | 123 |
| 3 | C-001 | Nguyen An Duplicate | another@example.com | +84 911 222 333 |
| 4 | c-003 | Le Chi | chi@example.com | +84 934-567-890 |

Pipeline phải tạo ba nhóm:

- **Accepted:** record hợp lệ sau khi chuẩn hóa và không trùng customer ID.
- **Rejected:** record có một hoặc nhiều lỗi validation.
- **Duplicates:** record hợp lệ nhưng customer ID đã xuất hiện trước đó.

Chính sách deduplication của dự án là **giữ record hợp lệ đầu tiên theo thứ tự source**. Record không hợp lệ không chiếm customer ID; vì vậy một record hợp lệ ở dòng sau vẫn có thể được chấp nhận.

## 2. Data contract và quy tắc nghiệp vụ

### 2.1. RawCustomer

Source phát một RawCustomer cho mỗi dòng đã parse:

| Field | Kiểu | Ý nghĩa |
| --- | --- | --- |
| sourceLine | int | Số dòng hoặc vị trí nguồn để truy vết |
| customerId | String | Mã khách hàng thô |
| fullName | String | Họ tên thô |
| email | String | Email thô |
| phone | String | Số điện thoại thô |

Các field chuỗi có thể null hoặc rỗng; normalizer chuyển null thành chuỗi rỗng để validation đưa ra lỗi có cấu trúc. Một phần tử RawCustomer null vi phạm source contract và làm pipeline fail fast.

### 2.2. Quy tắc normalization

| Field | Quy tắc |
| --- | --- |
| Customer ID | Trim, chuyển chữ hoa bằng Locale.ROOT |
| Full name | Trim và gộp nhiều whitespace liên tiếp thành một dấu cách |
| Email | Trim và chuyển chữ thường bằng Locale.ROOT |
| Phone | Trim, bỏ khoảng trắng, dấu ngoặc, dấu chấm và dấu gạch; giữ dấu + |

Ví dụ:

- c-001 → C-001
- Nguyen   An → Nguyen An
- AN@example.com → an@example.com
- +84 (912) 345-678 → +84912345678

Normalization không tự suy đoán mã quốc gia, không tự sửa email sai và không tự thêm dấu + cho số điện thoại thiếu country code.

### 2.3. Quy tắc validation

- Customer ID phải khớp [A-Z0-9][A-Z0-9-]{2,31}.
- Full name không được rỗng và tối đa 100 ký tự sau normalization.
- Email phải có dạng cơ bản local@domain.tld và tối đa 254 ký tự.
- Phone phải ở dạng E.164: dấu +, chữ số đầu tiên sau + từ 1 đến 9 và tổng số chữ số từ 8 đến 15.

Đây là contract ứng dụng của bài tập, không phải bộ kiểm tra đầy đủ mọi quy tắc của RFC email hay mọi kế hoạch đánh số điện thoại quốc gia.

### 2.4. Quy tắc deduplication

- Khóa trùng là customerId sau normalization.
- Chỉ record vượt qua validation mới tham gia deduplication.
- Record hợp lệ đầu tiên được giữ lại.
- Record hợp lệ tiếp theo có cùng ID được đưa vào duplicates.
- Thứ tự accepted giữ theo lần xuất hiện đầu tiên trong source.

### 2.5. Conservation rule

Mỗi record nguồn không null phải xuất hiện đúng một lần trong một nhóm kết quả:

\[
inputCount = acceptedCount + rejectedCount + duplicateCount
\]

Đẳng thức này là kiểm tra tổng quát quan trọng. Nó không thay thế kiểm tra theo record ID, nhưng giúp phát hiện trường hợp pipeline vô tình làm rơi record.

## 3. Dataflow graph

Graph của dự án:

```mermaid
flowchart TD
    SRC["Parsed source records"] --> NORM["Normalize fields"]
    NORM --> VALID["Validate contract"]
    VALID --> GATE{"Validation passed?"}
    GATE -->|No| REJECT["Rejected sink"]
    GATE -->|Yes| DEDUP["Deduplicate by customerId"]
    DEDUP -->|First valid ID| ACCEPT["Accepted sink"]
    DEDUP -->|ID already seen| DUP["Duplicate sink"]
```

Mỗi node có một trách nhiệm:

1. **Source:** phát record thô và giữ source position để truy vết.
2. **Normalize:** tạo representation nhất quán, không sửa object đầu vào.
3. **Validate:** thu thập tất cả lỗi của một record thay vì dừng ở lỗi đầu tiên.
4. **Branch:** chuyển record lỗi sang rejected sink; record hợp lệ đi tiếp.
5. **Deduplicate:** giữ state các customer ID đã gặp.
6. **Sinks:** xuất accepted, rejected và duplicate để downstream xử lý.

Normalization và validation là các phép biến đổi thuần: cùng input phải cho cùng output, không ghi database hoặc thay đổi global state. Deduplication là stage có state và phụ thuộc thứ tự source theo chính sách first-wins.

## 4. Cấu trúc project

Tạo project Maven với cấu trúc:

```text
dataflow-customer-cleaning/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── example/
    │           └── dataflow/
    │               └── CustomerCleaningPipeline.java
    └── test/
        └── java/
            └── example/
                └── dataflow/
                    └── CustomerCleaningPipelineTest.java
```

### 4.1. pom.xml

Dùng Java 17 và JUnit 5:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example.dataflow</groupId>
    <artifactId>dataflow-customer-cleaning</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

## 5. Cài đặt pipeline

Tạo CustomerCleaningPipeline.java:

```java
package example.dataflow;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class CustomerCleaningPipeline {
    private static final Pattern CUSTOMER_ID =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,31}");

    // Application-level email shape check, not a complete RFC validator.
    private static final Pattern EMAIL =
        Pattern.compile("[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}");

    private static final Pattern E164_PHONE =
        Pattern.compile("\\+[1-9]\\d{7,14}");

    private CustomerCleaningPipeline() {}

    public record RawCustomer(
        int sourceLine,
        String customerId,
        String fullName,
        String email,
        String phone
    ) {}

    public record NormalizedCustomer(
        int sourceLine,
        String customerId,
        String fullName,
        String email,
        String phone
    ) {}

    public record CleanCustomer(
        int sourceLine,
        String customerId,
        String fullName,
        String email,
        String phone
    ) {}

    public record ValidationError(
        String field,
        String code,
        String message
    ) {}

    public record RejectedRecord(
        RawCustomer raw,
        NormalizedCustomer normalized,
        List<ValidationError> errors
    ) {
        public RejectedRecord {
            errors = List.copyOf(errors);
        }
    }

    public record DuplicateRecord(
        String customerId,
        int firstSourceLine,
        int duplicateSourceLine
    ) {}

    public record Result(
        List<CleanCustomer> accepted,
        List<RejectedRecord> rejected,
        List<DuplicateRecord> duplicates
    ) {
        public Result {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
            duplicates = List.copyOf(duplicates);
        }
    }

    // Stage 1: pure normalization. The input record is never mutated.
    static NormalizedCustomer normalize(RawCustomer raw) {
        Objects.requireNonNull(raw, "raw customer must not be null");

        return new NormalizedCustomer(
            raw.sourceLine(),
            trimToEmpty(raw.customerId()).toUpperCase(Locale.ROOT),
            collapseWhitespace(raw.fullName()),
            trimToEmpty(raw.email()).toLowerCase(Locale.ROOT),
            normalizePhone(raw.phone())
        );
    }

    static String trimToEmpty(String value) {
        return value == null ? "" : value.trim();
    }

    static String collapseWhitespace(String value) {
        return trimToEmpty(value).replaceAll("\\s+", " ");
    }

    static String normalizePhone(String value) {
        return trimToEmpty(value).replaceAll("[\\s().-]", "");
    }

    // Stage 2: return every validation error for this row.
    static List<ValidationError> validate(NormalizedCustomer customer) {
        Objects.requireNonNull(customer, "normalized customer must not be null");
        List<ValidationError> errors = new ArrayList<>();

        if (!CUSTOMER_ID.matcher(customer.customerId()).matches()) {
            errors.add(new ValidationError(
                "customerId",
                "INVALID_CUSTOMER_ID",
                "Customer ID must contain 3 to 32 uppercase letters, digits or hyphens."
            ));
        }

        if (customer.fullName().isBlank()) {
            errors.add(new ValidationError(
                "fullName",
                "REQUIRED",
                "Full name is required."
            ));
        } else if (customer.fullName().length() > 100) {
            errors.add(new ValidationError(
                "fullName",
                "TOO_LONG",
                "Full name must not exceed 100 characters."
            ));
        }

        if (customer.email().length() > 254
            || !EMAIL.matcher(customer.email()).matches()) {
            errors.add(new ValidationError(
                "email",
                "INVALID_EMAIL",
                "Email must have a valid application-level address shape."
            ));
        }

        if (!E164_PHONE.matcher(customer.phone()).matches()) {
            errors.add(new ValidationError(
                "phone",
                "INVALID_PHONE",
                "Phone must be normalized to E.164 format."
            ));
        }

        return List.copyOf(errors);
    }

    // Stage 3: convert only a validated row to the accepted domain type.
    static CleanCustomer toClean(NormalizedCustomer customer) {
        return new CleanCustomer(
            customer.sourceLine(),
            customer.customerId(),
            customer.fullName(),
            customer.email(),
            customer.phone()
        );
    }

    // Stage 4: route, deduplicate and collect the three output streams.
    public static Result clean(List<RawCustomer> source) {
        Objects.requireNonNull(source, "source must not be null");

        Map<String, CleanCustomer> firstByCustomerId = new LinkedHashMap<>();
        List<RejectedRecord> rejected = new ArrayList<>();
        List<DuplicateRecord> duplicates = new ArrayList<>();

        for (RawCustomer raw : source) {
            if (raw == null) {
                throw new IllegalArgumentException(
                    "Source must not emit null records."
                );
            }

            NormalizedCustomer normalized = normalize(raw);
            List<ValidationError> errors = validate(normalized);

            if (!errors.isEmpty()) {
                rejected.add(new RejectedRecord(raw, normalized, errors));
                continue;
            }

            CleanCustomer clean = toClean(normalized);
            CleanCustomer first = firstByCustomerId.putIfAbsent(
                clean.customerId(),
                clean
            );

            if (first != null) {
                duplicates.add(new DuplicateRecord(
                    clean.customerId(),
                    first.sourceLine(),
                    clean.sourceLine()
                ));
            }
        }

        return new Result(
            new ArrayList<>(firstByCustomerId.values()),
            rejected,
            duplicates
        );
    }
}
```

### 5.1. Vì sao normalizer không sửa record đầu vào?

RawCustomer là record immutable, nhưng vẫn có thể chứa reference đến các giá trị được chia sẻ. Tạo NormalizedCustomer mới giúp ranh giới giữa raw và normalized rõ ràng, thuận tiện cho audit và kiểm thử. Nếu cần giảm allocation ở workload lớn, có thể đánh giá lại representation sau khi có profile; không nên hy sinh traceability trước khi biết chi phí thực tế.

### 5.2. Vì sao validation trả về danh sách lỗi?

Một record có thể sai nhiều field cùng lúc. Thu thập tất cả lỗi giúp người gửi sửa một lần thay vì nhận lỗi đầu tiên rồi gửi lại nhiều lần. Validation error là kết quả nghiệp vụ bình thường; exception dành cho lỗi hạ tầng, vi phạm invariant nội bộ hoặc input source contract.

### 5.3. Vì sao dedup chạy sau validation?

Nếu record sai email/phone vẫn chiếm customer ID, một record hợp lệ ở dòng sau có thể bị đánh dấu duplicate và mất cơ hội được chấp nhận. Pipeline chỉ đưa record đã hợp lệ vào firstByCustomerId.

### 5.4. Vì sao dùng LinkedHashMap?

LinkedHashMap giữ thứ tự insert của các customer ID đầu tiên. Điều này làm output ổn định và hỗ trợ chính sách first-wins. Nếu thứ tự không phải contract, có thể chọn cấu trúc khác theo yêu cầu hiệu năng.

## 6. Kiểm thử từng phép biến đổi

Tạo CustomerCleaningPipelineTest.java:

```java
package example.dataflow;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

import example.dataflow.CustomerCleaningPipeline.CleanCustomer;
import example.dataflow.CustomerCleaningPipeline.DuplicateRecord;
import example.dataflow.CustomerCleaningPipeline.NormalizedCustomer;
import example.dataflow.CustomerCleaningPipeline.RawCustomer;
import example.dataflow.CustomerCleaningPipeline.Result;
import example.dataflow.CustomerCleaningPipeline.ValidationError;

class CustomerCleaningPipelineTest {
    private static RawCustomer validRaw(
        int line,
        String customerId,
        String email
    ) {
        return new RawCustomer(
            line,
            customerId,
            "Nguyen An",
            email,
            "+84 912 345 678"
        );
    }

    @Test
    void normalizeTrimsAndCanonicalizesEveryField() {
        RawCustomer raw = new RawCustomer(
            1,
            " c-001 ",
            "  Nguyen   Van    An ",
            " AN@Example.COM ",
            "+84 (912) 345-678"
        );

        NormalizedCustomer normalized =
            CustomerCleaningPipeline.normalize(raw);

        assertEquals("C-001", normalized.customerId());
        assertEquals("Nguyen Van An", normalized.fullName());
        assertEquals("an@example.com", normalized.email());
        assertEquals("+84912345678", normalized.phone());
        assertEquals(1, normalized.sourceLine());
    }

    @Test
    void normalizeConvertsNullFieldsToEmptyStrings() {
        RawCustomer raw = new RawCustomer(2, null, null, null, null);

        NormalizedCustomer normalized =
            CustomerCleaningPipeline.normalize(raw);

        assertEquals("", normalized.customerId());
        assertEquals("", normalized.fullName());
        assertEquals("", normalized.email());
        assertEquals("", normalized.phone());
    }

    @Test
    void normalizationIsIdempotent() {
        RawCustomer raw = new RawCustomer(
            3,
            " c-003 ",
            " Le   Chi ",
            " CHI@EXAMPLE.COM ",
            "+84 (934)-567-890"
        );

        NormalizedCustomer once = CustomerCleaningPipeline.normalize(raw);
        RawCustomer normalizedAsRaw = new RawCustomer(
            once.sourceLine(),
            once.customerId(),
            once.fullName(),
            once.email(),
            once.phone()
        );
        NormalizedCustomer twice =
            CustomerCleaningPipeline.normalize(normalizedAsRaw);

        assertEquals(once, twice);
    }

    @Test
    void validationAcceptsAValidNormalizedCustomer() {
        NormalizedCustomer normalized = CustomerCleaningPipeline.normalize(
            validRaw(1, "C-001", "an@example.com")
        );

        assertTrue(CustomerCleaningPipeline.validate(normalized).isEmpty());
    }

    @Test
    void validationCollectsAllFieldErrors() {
        NormalizedCustomer invalid = CustomerCleaningPipeline.normalize(
            new RawCustomer(2, "??", "   ", "invalid-email", "123")
        );

        List<ValidationError> errors =
            CustomerCleaningPipeline.validate(invalid);

        Set<String> codes = errors.stream()
            .map(ValidationError::code)
            .collect(Collectors.toSet());

        assertEquals(
            Set.of(
                "INVALID_CUSTOMER_ID",
                "REQUIRED",
                "INVALID_EMAIL",
                "INVALID_PHONE"
            ),
            codes
        );
        assertEquals(4, errors.size());
    }

    @Test
    void conversionPreservesNormalizedValues() {
        NormalizedCustomer normalized = CustomerCleaningPipeline.normalize(
            validRaw(5, "c-005", "five@example.com")
        );

        CleanCustomer clean = CustomerCleaningPipeline.toClean(normalized);

        assertEquals(normalized.sourceLine(), clean.sourceLine());
        assertEquals(normalized.customerId(), clean.customerId());
        assertEquals(normalized.fullName(), clean.fullName());
        assertEquals(normalized.email(), clean.email());
        assertEquals(normalized.phone(), clean.phone());
    }

    @Test
    void pipelineSeparatesAcceptedRejectedAndDuplicateRecords() {
        List<RawCustomer> input = List.of(
            new RawCustomer(
                1,
                " c-001 ",
                " Nguyen   An ",
                " AN@example.com ",
                "+84 (912) 345-678"
            ),
            new RawCustomer(
                2,
                "??",
                " ",
                "invalid-email",
                "123"
            ),
            new RawCustomer(
                3,
                "C-001",
                "Nguyen An Duplicate",
                "another@example.com",
                "+84 911 222 333"
            ),
            new RawCustomer(
                4,
                "c-003",
                " Le Chi ",
                "chi@example.com",
                "+84 934-567-890"
            )
        );

        Result result = CustomerCleaningPipeline.clean(input);

        assertEquals(2, result.accepted().size());
        assertEquals(1, result.rejected().size());
        assertEquals(1, result.duplicates().size());

        assertEquals("C-001", result.accepted().get(0).customerId());
        assertEquals("Nguyen An", result.accepted().get(0).fullName());
        assertEquals("C-003", result.accepted().get(1).customerId());

        DuplicateRecord duplicate = result.duplicates().get(0);
        assertEquals("C-001", duplicate.customerId());
        assertEquals(1, duplicate.firstSourceLine());
        assertEquals(3, duplicate.duplicateSourceLine());

        assertEquals(
            4,
            result.accepted().size()
                + result.rejected().size()
                + result.duplicates().size()
        );
    }

    @Test
    void invalidFirstOccurrenceDoesNotBlockLaterValidRecord() {
        List<RawCustomer> input = List.of(
            new RawCustomer(1, "C-010", " ", "bad", "bad"),
            validRaw(2, "c-010", "ten@example.com")
        );

        Result result = CustomerCleaningPipeline.clean(input);

        assertEquals(1, result.rejected().size());
        assertEquals(1, result.accepted().size());
        assertEquals("C-010", result.accepted().get(0).customerId());
        assertTrue(result.duplicates().isEmpty());
    }

    @Test
    void emptySourceProducesThreeEmptyOutputs() {
        Result result = CustomerCleaningPipeline.clean(List.of());

        assertTrue(result.accepted().isEmpty());
        assertTrue(result.rejected().isEmpty());
        assertTrue(result.duplicates().isEmpty());
    }

    @Test
    void nullSourceRecordViolatesTheSourceContract() {
        List<RawCustomer> input = java.util.Arrays.asList(
            validRaw(1, "C-001", "one@example.com"),
            null
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> CustomerCleaningPipeline.clean(input)
        );
    }

    @Test
    void resultCollectionsAreImmutable() {
        Result result = CustomerCleaningPipeline.clean(
            List.of(validRaw(1, "C-001", "one@example.com"))
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> result.accepted().clear()
        );
    }
}
```

### 6.1. Bản đồ test theo transformation

| Transformation/behavior | Test | Điều được xác minh |
| --- | --- | --- |
| Normalize | normalizeTrimsAndCanonicalizesEveryField | Trim, whitespace, case và phone formatting |
| Null field | normalizeConvertsNullFieldsToEmptyStrings | Null field được đưa về representation rỗng |
| Idempotence | normalizationIsIdempotent | Chuẩn hóa lần hai không đổi kết quả |
| Validate valid | validationAcceptsAValidNormalizedCustomer | Record hợp lệ không có lỗi |
| Validate invalid | validationCollectsAllFieldErrors | Thu thập đầy đủ lỗi field |
| Convert | conversionPreservesNormalizedValues | Mapping sang clean model không làm đổi dữ liệu |
| Branch + dedup | pipelineSeparatesAcceptedRejectedAndDuplicateRecords | Ba output stream và first-wins |
| Validation trước dedup | invalidFirstOccurrenceDoesNotBlockLaterValidRecord | Record invalid không chiếm khóa |
| Empty source | emptySourceProducesThreeEmptyOutputs | Empty input kết thúc với ba output rỗng |
| Source contract | nullSourceRecordViolatesTheSourceContract | Null record bị từ chối rõ ràng |
| Output contract | resultCollectionsAreImmutable | Caller không thể sửa output collection |

## 7. Chạy dự án

Từ thư mục dataflow-customer-cleaning, chạy:

```bash
mvn test
```

Chỉ chạy test của pipeline:

```bash
mvn -Dtest=CustomerCleaningPipelineTest test
```

Đóng gói project:

```bash
mvn package
```

Kết quả mong đợi là Maven compile source Java 17 và JUnit báo tất cả test thành công. Nếu môi trường chưa có Maven, cài Maven tương thích và cấu hình JDK 17 trước khi chạy.

## 8. Ví dụ kết quả của pipeline

Với bốn dòng đầu vào ở phần 1, kết quả logic:

### 8.1. Accepted

| Source line | Customer ID | Họ tên | Email | Phone |
| ---: | --- | --- | --- | --- |
| 1 | C-001 | Nguyen An | an@example.com | +84912345678 |
| 4 | C-003 | Le Chi | chi@example.com | +84934567890 |

### 8.2. Rejected

Record ở dòng 2 có bốn lỗi:

| Field | Error code | Lý do |
| --- | --- | --- |
| customerId | INVALID_CUSTOMER_ID | Không khớp pattern ID |
| fullName | REQUIRED | Họ tên rỗng sau normalization |
| email | INVALID_EMAIL | Không có dạng email hợp lệ |
| phone | INVALID_PHONE | Không phải E.164 |

### 8.3. Duplicates

| Customer ID | First source line | Duplicate source line |
| --- | ---: | ---: |
| C-001 | 1 | 3 |

### 8.4. Đối chiếu conservation

\[
4 = 2 + 1 + 1
\]

Toàn bộ bốn record đã được phân loại. Dòng 3 không bị coi là validation error vì dữ liệu của nó hợp lệ; nó được phân loại duplicate theo khóa đã chuẩn hóa.

## 9. Kiểm tra chất lượng pipeline

Ngoài việc test từng method, hãy kiểm tra các invariant end-to-end:

### 9.1. Không sửa raw input

Raw record cần giữ nguyên để điều tra nguồn. Normalizer tạo object mới; test có thể giữ raw trước/sau và xác minh equality không đổi.

### 9.2. Normalization có tính xác định

Cùng raw input phải tạo cùng normalized output. Không dùng default locale của máy để chuyển chữ thường/chữ hoa; dùng Locale.ROOT để kết quả không phụ thuộc cấu hình locale của host.

### 9.3. Validation không che lỗi

Một record có nhiều field sai cần trả đủ lỗi. Thứ tự lỗi có thể được định nghĩa ổn định nếu consumer cần hiển thị theo thứ tự field.

### 9.4. Deduplication ổn định

Với cùng source order, cùng customer ID hợp lệ đầu tiên được giữ. Nếu source order thay đổi, first-wins có thể chọn record khác; đây là semantics được công bố, không phải kết quả ngẫu nhiên.

### 9.5. Không để duplicate biến mất

Duplicate được ghi vào output riêng với first/duplicate source line. Nếu chỉ bỏ qua record trùng, hệ thống mất khả năng audit và không thể biết có bao nhiêu record bị loại.

### 9.6. Kiểm tra dữ liệu đầu ra

Với mỗi accepted record:

- Customer ID khớp pattern.
- Full name không rỗng và không vượt giới hạn.
- Email đã canonicalize.
- Phone đúng E.164 theo contract.
- Không có hai accepted record cùng customer ID.

## 10. Mở rộng thành pipeline streaming

Implementation hiện tại nhận List<RawCustomer> và giữ accepted/rejected/duplicate trong memory để dễ học và kiểm thử. Deduplication cần nhớ các ID đã gặp, vì vậy memory tăng theo số customer ID duy nhất.

Khi chuyển sang stream lớn hoặc chạy liên tục:

1. Source đọc từng record theo batch hoặc demand.
2. Normalize và validate theo từng item.
3. Rejected sink ghi lỗi theo batch.
4. Deduplication dùng keyed state store hoặc database có unique key.
5. Accepted sink ghi theo transaction/batch.
6. Checkpoint state dedup cùng source offset theo mốc nhất quán.
7. Backpressure giới hạn số record và byte đang in-flight.

### 10.1. Stateful deduplication

Một state store production có thể lưu:

| Key | Value |
| --- | --- |
| normalized customer ID | First source position / accepted record ID |

Nếu state có TTL, phải định nghĩa thời gian một customer ID được coi là trùng. TTL ngắn có thể cho phép duplicate xuất hiện lại sau khi state hết hạn; TTL dài tăng storage.

### 10.2. Exactly-once và sink

Checkpoint state dedup không tự bảo đảm database sink chỉ ghi một lần. Cần transaction, unique constraint, idempotency key hoặc outbox tùy boundary. Nếu process crash sau khi sink commit nhưng trước checkpoint completion, record có thể được replay.

### 10.3. Backpressure

Nếu rejected sink chậm, pipeline không nên tiếp tục tích lũy rejected record vô hạn trong list. Dùng bounded buffer, batch write và policy khi sink lỗi. Accepted và rejected sink có thể có capacity khác nhau.

### 10.4. Schema evolution

Khi thêm field mới như country hoặc đổi phone policy, cần version contract và cập nhật test normalization/validation. Giữ raw payload hoặc source reference để có thể audit quyết định làm sạch.

## 11. Những lỗi cần tránh

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gộp normalize và validate vào một hàm lớn | Khó test và khó xác định lỗi | Tách stage có contract riêng |
| Sửa trực tiếp raw record | Mất dữ liệu gốc để audit | Tạo normalized model mới |
| Dùng default locale | Output khác nhau giữa môi trường | Dùng Locale.ROOT |
| Dùng regex quá rộng rồi gọi là validation hoàn chỉnh | Chấp nhận dữ liệu sai | Ghi rõ contract và giới hạn validator |
| Chỉ trả lỗi đầu tiên | Người gửi phải sửa nhiều vòng | Thu thập toàn bộ field errors |
| Dedup trước validation | Record invalid chiếm khóa | Validate rồi mới dedup |
| Dedup bằng email nhưng mô tả theo customer ID | Kết quả trái contract | Chọn một business key và test rõ |
| Dùng HashMap khi output order là contract | Thứ tự không được bảo đảm | Dùng LinkedHashMap hoặc sort rõ ràng |
| Bỏ record trùng mà không ghi nhận | Mất audit trail | Tạo duplicate output |
| Lưu toàn bộ stream trong memory | OOM khi dữ liệu tăng | Streaming và external state store |
| TTL dedup không rõ | Duplicate xuất hiện lại | Xác định retention/dedup window |
| Không kiểm tra conservation | Record bị mất mà test vẫn qua | Đối chiếu accepted + rejected + duplicates |
| Dùng split đơn giản để parse CSV | Sai dữ liệu có dấu phẩy/quote | Dùng CSV parser có hỗ trợ chuẩn |
| Coi validation error là infrastructure error | Retry không cần thiết | Phân loại row rejection và pipeline failure |

## 12. Bài tập mở rộng

### Bài 1: thêm trường country

Thêm countryCode vào raw và clean model.

1. Normalization nên trim hay uppercase?
2. Validation cần quy định độ dài và bảng mã nào?
3. Những test hiện tại cần cập nhật?

### Bài 2: đổi dedup key

Nghiệp vụ yêu cầu email cũng phải duy nhất.

1. Có thể dùng một map duy nhất không?
2. Làm thế nào báo record vi phạm cả customer ID và email?
3. Cần xác định thứ tự ưu tiên và semantics first-wins ra sao?

### Bài 3: quarantine sink

Rejected record cần được ghi vào một file riêng.

1. Nên lưu raw hay normalized record?
2. Cần những metadata nào để replay sau khi sửa dữ liệu?
3. Làm sao tránh ghi một reject nhiều lần khi pipeline retry?

### Bài 4: chuyển sang streaming

Source phát một triệu record và sink chỉ xử lý 5.000 record/giây.

1. Vì sao implementation List hiện tại có thể tốn memory lớn?
2. Nên giới hạn batch và in-flight thế nào?
3. Dedup state cần lưu ở đâu?

### Bài 5: kiểm thử property

Thiết kế property cho normalizer và pipeline:

1. Normalization idempotent nghĩa là gì?
2. Conservation property kiểm tra điều gì?
3. Làm sao tạo input có duplicate và invalid record tái hiện được?

### Đáp án tham khảo

- **Bài 1:** Thường trim và uppercase country code theo contract ISO alpha-2 nếu nghiệp vụ chọn chuẩn đó. Validation kiểm tra đúng hai chữ cái và membership trong danh mục versioned. Cập nhật RawCustomer, NormalizedCustomer, CleanCustomer, normalize, validate, fixture và round-trip tests.
- **Bài 2:** Có thể dùng hai index hoặc state store với unique constraints cho cả hai key. Khi một record vi phạm nhiều key, trả danh sách duplicate reason thay vì chỉ một. Phải định nghĩa transaction/priority để kết quả không phụ thuộc thứ tự kiểm tra tùy tiện.
- **Bài 3:** Lưu raw payload để điều tra và normalized representation để hiểu kết quả validation; kèm source position, error codes, schema version, ingestion time và correlation ID. Dùng event ID hoặc unique source position để idempotent khi retry.
- **Bài 4:** List giữ input và outputs cùng lúc, dedup map tăng theo số ID duy nhất. Dùng bounded batches, demand/concurrency limit và state store có checkpoint. Sink throughput thấp phải truyền backpressure về source.
- **Bài 5:** Idempotent nghĩa là normalize(normalize(x)) cho cùng kết quả normalized. Conservation kiểm tra mỗi input được phân loại đúng một lần. Dùng seed cố định hoặc fixture có sourceLine/ID rõ để tái hiện lỗi.

## 13. Tiêu chí hoàn thành dự án

- [ ] Project biên dịch với Java 17.
- [ ] Có data contract cho raw, normalized, clean và rejected record.
- [ ] Normalizer không sửa raw input và có test riêng.
- [ ] Validation trả đầy đủ lỗi cho một record và có test riêng.
- [ ] Conversion sang clean model có test riêng.
- [ ] Pipeline tách accepted, rejected và duplicate.
- [ ] Deduplication giữ record hợp lệ đầu tiên theo source order.
- [ ] Record invalid không chiếm dedup key.
- [ ] Empty source tạo ba output rỗng.
- [ ] Null source record làm pipeline fail fast theo contract.
- [ ] Output collections không bị caller sửa ngoài ý muốn.
- [ ] Conservation equation đúng với fixture tích hợp.
- [ ] Có hướng dẫn chạy mvn test.
- [ ] Đã ghi nhận giới hạn memory của bản List/in-memory và hướng mở rộng streaming.

## Tổng kết

Dự án xây dựng một dataflow pipeline có thể kiểm thử từng phép biến đổi: normalize, validate, route, convert và deduplicate. Mỗi stage có input/output contract rõ ràng; validation error được tách khỏi pipeline failure; nhánh accepted/rejected được biểu diễn tường minh; deduplication giữ record hợp lệ đầu tiên theo source order. Unit test kiểm tra riêng từng transformation, còn integration test xác minh output groups, first-wins và conservation equation. Implementation List/in-memory phù hợp để học và xử lý batch hữu hạn vừa phải; khi chuyển sang stream lớn cần bounded processing, external keyed state, checkpoint nhất quán, idempotent sink và backpressure. Hãy giữ raw record cùng source position để mỗi quyết định làm sạch có thể truy vết và tái hiện.
