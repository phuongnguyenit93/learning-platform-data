# Kiểm soát seed và dữ liệu ngẫu nhiên để tái hiện

Một bài kiểm thử tích hợp tạo ngẫu nhiên 100 tài khoản, 300 đơn hàng rồi gửi qua API, ghi PostgreSQL và phát sự kiện Kafka. Trên máy cá nhân bài chạy xanh, nhưng CI thất bại khi một tên khách hàng chứa ký tự đặc biệt hoặc khi hai đơn hàng vô tình có cùng khóa nghiệp vụ. Nhóm phát triển bấm **rerun** thì bài lại xanh, vì lần chạy mới đã tạo một tập dữ liệu hoàn toàn khác. Không có seed, thuật toán sinh dữ liệu, danh tính ca kiểm thử và trạng thái môi trường, lỗi đó khó tái hiện.

**Kiểm soát seed và dữ liệu ngẫu nhiên để tái hiện** là cách biến dữ liệu giả ngẫu nhiên thành **đầu vào có thể sinh lại**, đồng thời giữ tính đa dạng để tìm lỗi biên. Mục tiêu không phải loại bỏ randomness, mà phân biệt **khám phá nhiều trường hợp** với **phát lại chính xác trường hợp lỗi**. Seed chỉ giải quyết một phần: test vẫn có thể không xác định vì thời gian thực, lịch thread, thứ tự SQL không được chỉ định, mạng, database sequences, background consumers hoặc tài nguyên chia sẻ.

Bài thuộc chương **Thời gian và tính xác định** của mô-đun `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi mô-đun là kiểm thử tích hợp cho API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu trong CI. Các ví dụ dùng Java/Spring Boot/PostgreSQL, phân biệt điều mà **PRNG có seed** chứng minh với điều vẫn phải kiểm bằng hạ tầng thật.

**Sau bài học, người học có thể:**

- Phân biệt random, pseudorandom, deterministic generation, reproducibility, flakiness và non-deterministic scheduling.
- Chọn master seed, test seed, case seed và worker seed có chủ đích.
- Dùng `Random`/`SplittableRandom` hoặc một thuật toán PRNG được pin để sinh fixture và replay input.
- Derive sub-seeds độc lập theo scenario/domain/record, không phụ thuộc thứ tự chạy.
- Tách dữ liệu nghiệp vụ cần replay khỏi namespace tài nguyên để tránh va chạm giữa CI workers.
- Tạo valid/invalid/edge-case fixtures có ràng buộc nghiệp vụ thay vì lệ thuộc xác suất.
- Ghi seed, generator revision, fixture fingerprint, test ID và môi trường vào failure report.
- Kiểm qua Spring, PostgreSQL Testcontainers, HTTP và Kafka mà không dùng random IDs làm mất quyền kiểm soát transaction/side effects.
- Nhận diện điều không thể tái hiện chỉ từ seed: clocks, thread interleaving, SQL row order, async delivery, thư viện và platform.
- Thiết kế property-based/fuzz tests có shrinking/replay artifacts và cô lập CI.

## 1. Vấn đề thực tế: một lỗi chỉ xuất hiện trên một mẫu dữ liệu

Giả sử endpoint nhận lô invoice:

```text
POST /api/v1/invoices/batch

Fixture generator:
  20–100 invoices / test invocation
  tên khách hàng, currency, item totals,
  Unicode notes, coupon codes, timestamps, UUIDs

CI failure:
  API accepted but committed total != sum of line items.
  Một tổ hợp rounding hiếm đã kích hoạt bug.

Rerun:
  Seed mới -> invoices mới -> không có failure.
```

Điều đó không chứng minh service đã sửa lỗi; test vừa đổi **đầu vào**. Nếu generator giữ seed có thể lưu, báo cáo có thể chứa:

```text
Test ID: InvoiceBatchIT.totalMatchesCommittedLines
Case seed (hex): 6a09e667f3bcc909
Generator revision: invoice-fixture-v3
Case index: 37
Environment: Java 21, PostgreSQL 16, UTC
```

Giá trị trên là **minh họa**; báo cáo thực tế phải ghi đúng seed đã chạy. Seed không thay việc lưu input tối thiểu nếu generator, schema hoặc môi trường sau đó thay đổi.

### 1.1. Hai chế độ khám phá và tái hiện

```mermaid
flowchart TD
    A["Chọn master seed"] --> B["Derive seed theo test/case"]
    B --> C["Generate deterministic fixture"]
    C --> D["Run API/service/database/messaging"]
    D --> E{"Invariant đúng?"}
    E -- Có --> F["Tiếp tục cases"]
    E -- Không --> G["Lưu seed, input, generator version"]
    G --> H["Shrink/minimize counterexample"]
    H --> I["Replay input"]
    I --> J["Fix + regression test"]
```

**Khám phá:** có thể đổi seed giữa CI runs để tăng vùng dữ liệu được thử.

**Tái hiện:** dùng cùng case seed, thuật toán, thứ tự sinh dữ liệu, fixtures/snapshot và điều kiện môi trường có ảnh hưởng.

## 2. Các thuật ngữ phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Randomness | Giá trị khó dự đoán từ nguồn entropy | `SecureRandom` cho token thật |
| PRNG | Chuỗi trông ngẫu nhiên từ trạng thái/seed | `new Random(1234L)` |
| Seed | Giá trị khởi tạo PRNG | `0x6A09E667F3BCC909` |
| Deterministic generation | Cùng seed/config/algorithm → cùng input | Cùng amount list |
| Reproducibility | Có thể dựng lại failure cùng điều kiện | Seed + snapshot + environment |
| Repeatability | Lặp nhiều lần trong một môi trường cho cùng hành vi | 20 reruns lỗi giống nhau |
| Randomized testing | Sinh nhiều inputs bằng PRNG | 1.000 invoices |
| Property-based testing | Kiểm bất biến trên nhiều inputs | Total = sum lines |
| Fuzz testing | Khám phá cả malformed inputs | JSON/multipart lỗi |
| Shrinking | Thu nhỏ input gây lỗi | 100 invoices → 2 invoices |
| Flaky test | Kết quả phụ thuộc yếu tố không kiểm soát | Thread timing khác CI |
| Isolation | Không va chạm state của bài khác | Tenant/schema/test IDs riêng |
| Replay artifact | Những dữ liệu lưu để chạy lại lỗi | Seed, case, serialized input |
| Oracle/invariant | Điều kiện xác định đúng sai | Một invoice không có total lệch |

**Cùng seed không đồng nghĩa mọi kết quả sẽ giống nhau.** Nếu code đọc `Instant.now()`, dựa vào `HashMap` iteration order, phụ thuộc thread scheduling hoặc nhận Kafka events ở thời điểm khác, output vẫn có thể thay đổi.

### 2.1. Các mức tái hiện khác nhau

1. **Input-level:** tái tạo cùng fields và bytes trước API call.
2. **Operation-level:** tái tạo chuỗi thao tác logic theo đúng thứ tự.
3. **Boundary-level:** tái hiện database/broker/external stub state trước mỗi operation.
4. **Execution-level:** tái hiện interleaving/concurrency/timing, cần hooks/clock/scheduler riêng.
5. **Deployment-level:** tái hiện versions/configuration/resource limits/provider behavior.

Không gắn nhãn “deterministic test” chỉ vì có seed nếu test vẫn phụ thuộc dữ liệu bên ngoài thay đổi.

## 3. PRNG seed là gì và hoạt động ra sao?

Về ý tưởng:

```text
initialState = initialize(seed, algorithm)
(value1, state1) = next(initialState)
(value2, state2) = next(state1)
...
```

Cùng seed, algorithm, version và **chuỗi calls theo đúng thứ tự** thường cho cùng kết quả.

| Java API | Đặc điểm | Lưu ý test |
|---|---|---|
| `java.util.Random` | PRNG truyền thống, có seed | Dùng instance test-owned |
| `SplittableRandom` | Chia streams, sinh nhiều dữ liệu | Không share instance giữa threads |
| `RandomGenerator`/factory | Lựa algorithm theo tên ở Java mới | Pin algorithm/JDK |
| `ThreadLocalRandom` | Tiện trong concurrent code | Không dễ seed per case |
| `SecureRandom` | Bảo mật, provider-specific | Không dùng cho replayable fixture |
| Faker library | Tên/địa chỉ/text phong phú | Pin locale/seed/version |

### 3.1. `java.util.Random` có seed

```java
long seed = 123456789L;

Random first = new Random(seed);
Random second = new Random(seed);

List<Integer> a = IntStream.range(0, 10)
    .map(i -> first.nextInt(1_000))
    .boxed()
    .toList();

List<Integer> b = IntStream.range(0, 10)
    .map(i -> second.nextInt(1_000))
    .boxed()
    .toList();

assertThat(a).isEqualTo(b);
```

Ví dụ kiểm ý tưởng: hai instances cùng seed và cùng calls sẽ tạo cùng sequence. Trong integration test, mục tiêu còn phải kiểm **business invariant** khi dùng values đó qua API và database, chứ không chỉ so hai PRNG.

### 3.2. `SplittableRandom` cho fixture

```java
long caseSeed = 0x6A09E667F3BCC909L;
SplittableRandom random = new SplittableRandom(caseSeed);

int numberOfInvoices = random.nextInt(1, 101);
long amountMinor = random.nextLong(1L, 1_000_001L);
boolean hasCoupon = random.nextBoolean();
```

`bound` là exclusive. `nextInt(1,101)` tạo 1–100; `nextLong(1,1_000_001)` tạo 1–1.000.000. Test phải chọn ranges theo domain/DB; không dùng phép modulo không cần thiết nếu muốn distribution ít thiên lệch.

### 3.3. Không dùng randomness ngầm cho fixture cần replay

```java
// Không capture seed -> khó replay:
Random random = new Random();

// Có seed rõ:
Random random = new Random(caseSeed);
```

`UUID.randomUUID()`, `Math.random()`, `ThreadLocalRandom.current()`, Faker không được seed và external API trả random IDs đều có thể tạo randomness **ngoài master seed**. Khi không kiểm soát được chúng, log giá trị thực hoặc thay bằng adapter/generator test-owned.

## 4. Seed có nhiều scope: master, test, case và worker

```text
CI invocation
    masterSeed
       ├── Test A seed
       │     ├── Case A/0 seed
       │     ├── Case A/1 seed
       │     └── ...
       ├── Test B seed
       │     ├── Case B/0 seed
       │     └── ...
       └── Test C seed
```

Mỗi ca nên sinh từ seed **derive theo logical identity** (test ID + case index + domain), thay vì tất cả bài dùng một global PRNG theo thứ tự execution. Khi JUnit thay thứ tự tests hoặc chạy song song, case A vẫn có seed của A.

### 4.1. Chiến lược seed

| Chiến lược | Giá trị | Điểm yếu |
|---|---|---|
| Một default fixed seed | Dễ replay, ổn định | Chỉ thử một vùng |
| Seed mới mỗi CI run, có log | Tăng độ phủ qua builds | Phải lưu seed |
| Seed derive từ test ID + master | Không lệ thuộc test order | Rename test đổi sample |
| Seed derive từ case index | Replay một case dễ | Case indexing phải ổn định |
| Seed từ worker index | Chia search space | CI sharding thay đổi dữ liệu |
| Seed mới nhưng không log | Không nên dùng | Failure khó tái hiện |
| Seed + serialized counterexample | Replay qua generator upgrades | Bảo vệ artifacts nếu chứa PII |

### 4.2. Default seed và CLI override

```java
final class TestSeeds {

    private static final long DEFAULT =
        0x6A09E667F3BCC909L;

    static long masterSeed() {
        String hex = System.getProperty("it.seed");
        if (hex == null || hex.isBlank()) {
            return DEFAULT;
        }
        return Long.parseUnsignedLong(hex, 16);
    }

    static String format(long seed) {
        return String.format("%016x", seed);
    }
}
```

Contract của example: `-Dit.seed` là hex **không có prefix `0x`**. `Long.parseUnsignedLong` có thể trả signed `long` âm với bit pattern cao, nhưng PRNG vẫn nhận cùng 64-bit seed. Nếu CLI muốn nhận decimal hoặc prefix, phải normalize parser và test riêng.

### 4.3. Gradle phải chuyển property sang test JVM

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    val configured = System.getProperty("it.seed")
        ?: "6a09e667f3bcc909"
    systemProperty("it.seed", configured)
}
```

```text
./gradlew test -Dit.seed=6a09e667f3bcc909
```

`-D` của Gradle daemon không nên được mặc nhiên xem như property đã truyền tới forked test JVM; cấu hình `systemProperty` giúp rõ. Nếu CI dùng environment variables, đọc/forward nhất quán, không cho nhiều nguồn seed ghi đè mà không báo.

## 5. Generator phải tạo dữ liệu hợp lệ theo nghiệp vụ

```java
record InvoiceLine(
    String sku,
    int quantity,
    long unitPriceMinor
) {
    long totalMinor() {
        return Math.multiplyExact(
            quantity, unitPriceMinor
        );
    }
}

record InvoiceFixture(
    String externalId,
    String currency,
    List<InvoiceLine> lines,
    long totalMinor
) {}

final class InvoiceFactory {
    InvoiceFixture create(
            SplittableRandom random,
            String externalId) {

        int count = random.nextInt(1, 6);
        List<InvoiceLine> lines = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            int quantity = random.nextInt(1, 11);
            long price = random.nextLong(1, 50_001);

            lines.add(new InvoiceLine(
                "SKU-" + i, quantity, price
            ));
        }

        long total = lines.stream()
            .mapToLong(InvoiceLine::totalMinor)
            .reduce(0L, Math::addExact);

        return new InvoiceFixture(
            externalId, "VND", List.copyOf(lines), total
        );
    }
}
```

Giá trị tiền ở dạng **integer minor units** để tránh `double` rounding; nghĩa của “minor units” phải theo currency/contract thực. `Math.multiplyExact/addExact` giúp generator phát hiện overflow thay vì tạo fixture sai âm thầm.

### 5.1. Oracle không nên copy nguyên lỗi của production

Nếu generator tính `totalMinor` bằng **cùng** logic production đang sai, test có thể che correlated bugs. Thay vì chỉ so field do generator tạo, hãy tính independent expected bằng công thức đơn giản hoặc đối chiếu sum của committed line-item rows và header totals.

### 5.2. Tách input, expected result và side effects

- Input: line quantities, unit prices, currency gửi API.
- Expected result: rounding/validation theo hợp đồng.
- Side effects: invoice/ledger rows, outbox/events.
- Replay metadata: seed, generator revision, locale/timezone, source snapshot.

## 6. Valid, boundary và invalid phải được thiết kế riêng

| Nhóm | Dữ liệu | Mục tiêu |
|---|---|---|
| Valid typical | Tên đơn giản, quantity 1–5 | Happy path |
| Lower/upper boundary | 0/1/max | Inclusive/exclusive limits |
| One beyond limit | Max+1 | Reject path |
| Empty/missing | Null, blank, missing field | Binding/validation |
| Unicode | Tiếng Việt, emoji, NFC/NFD | Encoding/normalization |
| Delimiters | `%`, `&`, quote, CR/LF | Escape/headers/CSV |
| Time edge | DST gap/overlap, leap day | Time contract |
| Precision | Rounding ties, very small amounts | Numeric correctness |
| Duplicate key | Hai records cùng external ID | Unique/idempotency |
| Invalid reference | Foreign ID không tồn tại | FK/error mapping |
| Large input | Size/record-count boundary | Resource limits |
| Ordering | Same timestamp, sparse IDs | Keyset/pagination |
| Invalid bytes | Corrupt/truncated UTF-8 | Parser/reject path |

### 6.1. Random không bảo đảm gặp edge case

Nếu một input đặc biệt xuất hiện xác suất 1/10.000, 100 random cases thường sẽ không gặp. **Bổ sung deterministic example tests** cho các boundary phải được bảo vệ, và dùng seeded random để thử tổ hợp field values. Property-based testing cũng cần generator phân bố hợp lý, không thay thế bộ tests bắt buộc.

### 6.2. Weighted sampling và generator revision

Có thể phân phối 70% typical, 20% boundary, 10% malformed theo mục tiêu; đây là ví dụ chứ không phải quy tắc chung. Khi thay đổi distribution hoặc logic tạo fields, nâng generator revision nếu cần replay lâu dài.

## 7. Thứ tự gọi PRNG là một phần của input

```java
SplittableRandom r = new SplittableRandom(seed);

String name = randomName(r);
long amount = r.nextLong(1, 10_001);
String note = randomNote(r);
```

Nếu refactor `randomName` để gọi thêm một `nextInt()`, amount/note phía sau có thể đổi dù seed không đổi.

### 7.1. Tách streams theo domain

```text
testId + caseIndex + "customer"
testId + caseIndex + "amounts"
testId + caseIndex + "timestamps"
testId + caseIndex + "optional-fields"
```

Khi cách sinh tên đổi, amounts vẫn ổn định. Các domain seed phải derive từ canonical encoding, không chỉ nối string mơ hồ với dấu phân cách có thể xuất hiện trong fields.

### 7.2. `split()` cũng phụ thuộc thứ tự gọi

`SplittableRandom.split()` tạo generator con từ trạng thái parent. Nếu các threads tranh nhau gọi `split()` trên shared parent, thứ tự assignment không bảo đảm và bản thân `SplittableRandom` không được thiết kế để share state đồng thời. Nên **derive seed theo logical worker/record ID trước khi submit tasks**.

## 8. Derive sub-seed ổn định bằng hash có canonical encoding

Không nên lấy sub-seed bằng `masterRandom.nextLong()` lần lượt trong mỗi test, vì thêm hoặc đảo một test sẽ dịch toàn bộ chuỗi. Cách tốt hơn là lấy **master seed + stable labels** làm đầu vào của một hàm hash xác định, rồi lấy 64-bit làm seed con.

### 8.1. Một hàm derive minh họa bằng SHA-256

```java
final class SeedDerivation {

    private SeedDerivation() {}

    static long derive(long masterSeed, String... labels) {
        try {
            MessageDigest md =
                MessageDigest.getInstance("SHA-256");

            md.update(
                ByteBuffer.allocate(Long.BYTES)
                    .putLong(masterSeed)
                    .array()
            );

            for (String label : labels) {
                byte[] bytes = Objects.requireNonNull(label)
                    .getBytes(StandardCharsets.UTF_8);

                // Length prefix avoids ambiguous concatenation.
                md.update(
                    ByteBuffer.allocate(Integer.BYTES)
                        .putInt(bytes.length)
                        .array()
                );
                md.update(bytes);
            }

            byte[] digest = md.digest();
            return ByteBuffer.wrap(digest).getLong();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 is required", e
            );
        }
    }
}
```

Với một master seed, các labels giống hệt nhau theo đúng thứ tự tạo cùng sub-seed. Prefix độ dài giúp phân biệt `["ab","c"]` với `["a","bc"]`. Nếu labels có Unicode, cần thống nhất normalization và stable encoding; code dùng UTF-8 của chuỗi được cung cấp, không tự normalize.

Đây là **hàm derive seed fixture**, không phải giao thức quản lý khóa bảo mật. Nếu có nhu cầu cryptographic key derivation cho secrets, hãy dùng cơ chế KDF/HMAC phù hợp và nguồn entropy được thiết kế cho bảo mật; đừng lấy fixture seed công khai làm khóa.

### 8.2. Derive theo test, case và domain

```java
long master = TestSeeds.masterSeed();

long seed = SeedDerivation.derive(
    master,
    "InvoiceBatchIT",
    "committedTotalMatchesLines",
    "case-37",
    "amounts",
    "generator-v3"
);

SplittableRandom amountRandom =
    new SplittableRandom(seed);
```

Một ca gồm `customer`, `amounts` và `notes` có thể có các PRNG riêng. Thêm một call trong generator tên không làm dịch chuỗi amount. Tên label và generator revision phải được lưu nếu muốn replay.

### 8.3. Không dựa vào Java `String.hashCode()` làm seed namespace duy nhất

`String.hashCode()` xác định theo Java specification nhưng chỉ có 32 bit và có collisions phổ biến. `Objects.hash(...)` cũng có collision, không thay crypto hash khi muốn phân tách nhiều domain/record labels. Một `long` sub-seed từ SHA-256 digest vẫn có xác suất collision; không coi nó là bảo đảm unique database key. Nếu uniqueness quan trọng, dùng DB constraints và scoped identifiers.

## 9. Sinh dữ liệu per record để đổi số lượng không làm dịch mẫu cũ

Nếu một generator tạo 100 invoices bằng một shared `Random`, thêm một field vào invoice thứ 1 làm thay values của 99 invoices sau. Có thể tạo seed per record:

```java
List<InvoiceFixture> fixtures = new ArrayList<>();

for (int index = 0; index < 100; index++) {
    long itemSeed = SeedDerivation.derive(
        masterSeed,
        "InvoiceBatchIT",
        "case-37",
        "invoice",
        Integer.toString(index),
        "generator-v3"
    );

    String externalId = "test-invoice-" + index;

    fixtures.add(
        factory.create(
            new SplittableRandom(itemSeed),
            externalId
        )
    );
}
```

Khi thêm một call bên trong generator của invoice 0, invoice 1 trở đi không tự dịch. Nếu cần thay `amount` mà giữ `customerName`, derive sâu hơn theo field/domain.

### 9.1. Không để iteration order quyết định seed assignment

```java
// Rủi ro nếu sourceMap iteration order không được định nghĩa:
for (String key : sourceMap.keySet()) {
    records.add(generator.make(random.nextLong(), key));
}
```

Ngay cả khi `random` có seed, dữ liệu gắn vào từng key có thể thay đổi khi `HashMap` iteration order, input population hoặc concurrent access đổi. Derive theo `key` hoặc sort keys:

```java
List<String> sortedKeys = sourceMap.keySet()
    .stream()
    .sorted()
    .toList();

for (String key : sortedKeys) {
    long recordSeed = SeedDerivation.derive(
        masterSeed, "source", key, "record-v1"
    );
    records.add(generator.make(recordSeed, key));
}
```

Khi business order có ý nghĩa, dùng comparator theo contract (không luôn alphabetic) và lưu canonical sort rule. Không dựa vào `ORDER BY` ngầm của SQL hoặc Java iteration order không được cam kết.

## 10. Seed không đồng nghĩa database ID phải cố định

Trong integration test, một row được database cấp ID qua `BIGSERIAL`/sequence/identity. PostgreSQL sequence thường không rollback cùng transaction: sau một insert thất bại, số ID tiếp theo có thể nhảy. Vì vậy:

- Không assert `order_id == 42` chỉ vì generator dùng seed 42.
- Gắn test ownership bằng `tenant_id`/`external_id`/`run_id` có uniqueness.
- Lấy DB-generated ID từ `INSERT ... RETURNING` hoặc repository save, lưu vào map fixture.
- Dùng ID trả về để kiểm foreign keys/joins/outbox.
- Assert **quan hệ và tập bản ghi** thay vì các số ID engine cấp.
- Khi cần replay, log business key và payload; không yêu cầu sequence counters bằng nhau ở mọi run.

### 10.1. Deterministic UUID cho dữ liệu logic

```java
static UUID fixtureUuid(
        String testId, String logicalKey) {

    String name = "fixture:"
        + testId + ":" + logicalKey;

    return UUID.nameUUIDFromBytes(
        name.getBytes(StandardCharsets.UTF_8)
    );
}
```

Java `UUID.nameUUIDFromBytes` tạo deterministic **name-based version 3 UUID**, không phải random v4 UUID. Nó hữu ích khi cùng logical record cần cùng ID trong một **môi trường isolated**; không dùng nó như bảo đảm unique giữa mọi CI workers khi testId và logicalKey có thể lặp.

Nếu API contract yêu cầu UUID version 4, fixture UUID v3 không phù hợp để kiểm validation; dùng generator tạo UUID với đúng version/variant bits hoặc test sử dụng UUID v4 thực được capture. Đừng gọi một name-based UUID là “random v4” trong documentation.

### 10.2. Kiểm unique business key mới là trọng tâm

Ngay cả UUID đủ dài vẫn không thay unique constraint của `(tenantId, externalOrderId)`. Seeded random có thể tạo duplicate test input để kiểm idempotency; test phải phân biệt duplicate **có chủ đích** với collision vô tình giữa hai CI workers.

## 11. Tách reproducibility seed khỏi resource namespace

Có hai mục tiêu có thể xung đột:

1. **Replay:** cùng seed/case tạo cùng payload.
2. **Isolation:** hai CI shards đang chạy cùng test không ghi đè rows/topics/keys của nhau.

Nếu mọi worker dùng cùng seed để tạo `tenantId`, `orderId` và Redis key, chúng có thể truy cập **cùng tài nguyên**. Khi đó cùng seed lại gây flaky test vì hai workers tranh state.

### 11.1. Mô hình hai lớp

```text
Logical fixture:
    masterSeed + testId + caseIndex + generatorVersion
          -> business payload / expected invariant

Physical resource identity:
    CI invocation + shard + test attempt + scenario UUID
          -> tenant ID, schema, topic, bucket prefix, cache key

Binding:
    map logical fixtures to test-owned physical resources
    store mapping in failure report when needed.
```

Ví dụ invoice amount/quantity được derive từ seed cố định, còn `tenantId` được cấp riêng mỗi invocation. Khi replay, **business input vẫn như cũ**, còn physical IDs có thể khác. Assertion so business facts theo mapping, không so toàn bộ JSON gồm random namespace field nếu ID đó không thuộc invariant.

### 11.2. Scoped storage keys

```text
it/<ci-run>/<shard>/<scenario-id>/invoices/<logical-index>
it/<ci-run>/<shard>/<scenario-id>/outbox/<event-id>
it/<ci-run>/<shard>/<scenario-id>/cache/<key>
```

Trong production object stores, raw path/prefix không phải authorization. Với test, prefix chỉ là một lớp ownership; vẫn cần tenant/service authorization, unique IDs và cleanup theo owner.

### 11.3. Khi cần bit-for-bit replay toàn request

Nếu lỗi phụ thuộc ID cụ thể (ví dụ hash partition routing, UUID parsing hoặc string length), không được loại physical ID khỏi replay. Capture **exact serialized request/response** với sensitive fields được bảo vệ, hoặc đưa resource namespace vào seed/replay artifact và chạy trong isolated container/bucket. Quy tắc là **xác định tính chất cần replay**: payload logic hay mọi bytes trên wire.

## 12. Sinh UUID qua PRNG có seed cần chú ý version/variant

`new UUID(random.nextLong(), random.nextLong())` sinh object UUID từ 128 random bits, nhưng version và variant bits **không nhất thiết** là version 4 hợp lệ. Nếu API validate UUID v4, generator phải set đúng bits hoặc dùng nguồn UUID v4 rồi capture value.

Có thể viết helper test-only:

```java
static UUID seededV4Uuid(SplittableRandom random) {
    long msb = random.nextLong();
    long lsb = random.nextLong();

    msb = (msb & 0xffffffffffff0fffL)
        | 0x0000000000004000L;

    lsb = (lsb & 0x3fffffffffffffffL)
        | 0x8000000000000000L;

    return new UUID(msb, lsb);
}
```

Helper đặt version bits bằng 4 và variant RFC 4122/Leach-Salz (bits đầu của LSB là `10`). Những UUID này **dự đoán được khi biết seed**; chỉ dùng cho test identity, không dùng cho tokens, API keys, session IDs hoặc mục tiêu bảo mật. Với Java/Spring versions khác, phải test `uuid.version()==4` và variant nếu domain yêu cầu.

### 12.1. UUID seed lặp giữa các tests

Hai tests dùng `seed=123` và lần gọi `seededV4Uuid` đầu tiên có thể tạo cùng UUID. Chỉ thêm UUID format đúng không giải quyết isolation. Derive seed từ test+case+record hoặc thêm namespace theo run/tenant; tạo uniqueness constraints để bắt collision, không tắt constraints cho tests.

## 13. Random time và `Clock` là hai nguồn không xác định khác nhau

Một generator có thể tạo `createdAt` từ seed, nhưng service vẫn gọi `Instant.now()` khi xử lý và so với expiry. Nếu test chạy ở thời điểm khác, cùng input có thể cho outcome khác.

### 13.1. Inject `Clock` vào code cần điều khiển thời gian

```java
@Service
final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
```

Test bean:

```java
@TestConfiguration
class FixedTimeConfig {

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T00:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

`@Primary` chỉ cần khi context có clock bean khác và test muốn chọn fixed one; đảm bảo test configuration được import/active đúng cách, không vô tình ảnh hưởng các integration tests cần real time.

### 13.2. Clock cố định trong JVM không thay PostgreSQL `now()`

Nếu SQL dùng `now()`/`CURRENT_TIMESTAMP` từ database, một `Clock.fixed` ở Spring service **không** chỉnh thời gian DB. Muốn test expiry đồng nhất, một lựa chọn là truyền explicit timestamp vào SQL, hoặc so với DB clock theo contract, hoặc dùng controlled DB environment. Đừng assert app clock và DB clock đồng nhất khi không hề kiểm soát cả hai.

### 13.3. DST và timezone là domain inputs

`Instant` là thời điểm trên timeline; `LocalDateTime` không gắn timezone; `ZonedDateTime` có zone rules. Một test với `America/New_York` ở thời điểm DST overlap có thể có hai instants ứng với một local time. Random timestamps nên được tạo dưới zone/contract có chủ đích; đừng phụ thuộc `ZoneId.systemDefault()` của máy CI.

## 14. Randomness và concurrency là hai nguồn độc lập

Cùng seed không đảm bảo cùng interleaving:

```java
SplittableRandom shared = new SplittableRandom(seed);

// Không phù hợp: share instance state giữa threads.
pool.submit(() -> buildFixture(shared));
pool.submit(() -> buildFixture(shared));
```

`SplittableRandom` không thread-safe cho shared concurrent mutation. Kể cả dùng `Random` với calls synchronized/thread-safe ở một số implementation, **thứ tự thread nào lấy value nào** có thể khác. Thay bằng seed cho mỗi logical worker:

```java
List<Callable<Result>> tasks = new ArrayList<>();

for (int workerId = 0; workerId < 4; workerId++) {
    int stableWorkerId = workerId;

    long workerSeed = SeedDerivation.derive(
        masterSeed,
        "ParallelTransfersIT",
        "case-12",
        "logical-worker",
        Integer.toString(stableWorkerId)
    );

    tasks.add(() -> {
        SplittableRandom local =
            new SplittableRandom(workerSeed);

        return performTransferScenario(
            stableWorkerId, local
        );
    });
}
```

Kết quả input mỗi worker ổn định, không phụ thuộc thread scheduling. Nhưng **commit order, lock waits, rollback victim, message delivery** vẫn có thể khác. Nếu bug phụ thuộc một interleaving, dùng barrier/latch, fault injection hoặc deterministic scheduler test harness và log execution trace theo ranh giới.

### 14.1. Thread ID không phải logical worker ID

`Thread.currentThread().getId()`, thread name và executor scheduling không bảo đảm giống giữa các lần chạy. Nếu derive seed từ thread ID, replay có thể đổi. Gán ID logic khi dựng test tasks, không phụ thuộc OS/JVM runtime thread identity.

## 15. Ngẫu nhiên hoá thứ tự test không thay đổi business order

Một số frameworks có thể randomize test method order bằng seed. Việc đó hữu ích phát hiện hidden dependencies giữa tests, nhưng không nên để sự đúng đắn của suite phụ thuộc một order cố định.

- Mỗi test phải seed và cleanup state do nó sở hữu.
- Nếu một test chỉ pass khi chạy sau test khác, đó thường là fixture lifecycle bug.
- Khi test order bị random hóa, lưu seed/order algorithm và danh sách test IDs nếu muốn replay.
- Parallel JUnit scheduling còn tạo interleavings ngoài order; seed sắp xếp tests không ép execution order thực tế.
- Nếu test hợp lý phải chạy tuần tự do dùng shared non-isolatable resource, dùng resource lock/serialized suite có lý do, không dùng `sleep`.

### 15.1. Bài kiểm độc lập với order

Chạy `TestA`, `TestB` theo AB và BA, với cùng business seeds/fixtures và physical namespaces khác nhau. Cả hai orders phải cho same logical invariant. Nếu một thứ tự fail, kiểm shared static RNG, global database cleanup, context cache, topic offsets, Redis keys và race background workers.

## 16. Faker, locale, normalization và dữ liệu Unicode

Seeded faker có thể sinh dữ liệu có hình thức thực tế, nhưng phải pin **library version, locale, provider configuration và seed**. Nếu đổi Faker version hoặc danh sách tên, cùng seed có thể cho tên khác.

### 16.1. Unicode cần explicit cases

```java
List<String> names = List.of(
    "Nguyễn Thị Ánh",
    "Đặng Quốc Bảo",
    "Cafe\u0301",
    "Café",
    "Tên có dấu \"ngoặc kép\"",
    "Hàng một\nHàng hai",
    "100% hoàn tất",
    "A&B",
    "🙂"
);
```

`"Cafe\u0301"` và `"Café"` có thể được Unicode normalized thành cùng dạng NFC; trong đoạn code `\\u0301` phải được viết đúng như Java source unicode escape/combining sequence theo mong muốn. Không tự giả hai chuỗi là bằng nhau theo `String.equals` trước normalization.

```java
String canonical = Normalizer.normalize(
    input, Normalizer.Form.NFC
);
```

Test user-facing encoding nên có cases cố định cho NFC/NFD, UTF-8, HTML escaping, filename/header safety và overlong strings. Generator random dùng để kết hợp Unicode cases với metadata khác; không thay edge-case examples.

### 16.2. Ngôn ngữ mặc định trên máy CI không phải fixture contract

`Locale.getDefault()`/`Charset.defaultCharset()` và `ZoneId.systemDefault()` có thể khác môi trường. Khi test currency formatting hoặc CSV export, truyền explicit `Locale.forLanguageTag("vi-VN")`, `StandardCharsets.UTF_8` và `ZoneId` đã chọn theo nghiệp vụ. Cần ghi locale/zone vào failure report nếu output phụ thuộc chúng.

## 17. Property-based testing: seed giúp khám phá rồi replay

Ví dụ thay vì liệt kê mọi amount combination, một property test sinh nhiều `quantity`/`price` và kiểm luật:

```text
Property:
  For any valid invoice lines,
  committed invoice total must equal the sum of committed lines
  under the defined rounding/discount policy.
```

Một framework property-based như jqwik cung cấp generators, sampling, shrinking và thường báo seed dùng cho property khi thất bại. Ví dụ API minh họa:

```java
@Provide
Arbitrary<Long> positivePrices() {
    return Arbitraries.longs()
        .between(1L, 1_000_000L);
}

@Property(tries = 200)
void singleLineTotalMatchesCalculation(
        @ForAll("positivePrices") long price,
        @ForAll @IntRange(min = 1, max = 100)
        int quantity) {

    long expected = Math.multiplyExact(
        price, quantity
    );

    long actual = pricingService.calculate(
        quantity, price
    );

    assertThat(actual).isEqualTo(expected);
}
```

Đây là ví dụ framework-level; cần dependency/import jqwik tương ứng, không nằm sẵn trong JUnit Jupiter. Với integration tests, mỗi sample cần transaction/fixture ownership và thời gian chạy hợp lý; tránh chạy 200 `@SpringBootTest` contexts, hãy tái sử dụng context và tạo per-sample data cẩn thận.

### 17.1. Khả năng replay phụ thuộc framework

Mỗi framework có cách capture seed/config/case khác nhau. Với jqwik, khi property fail, báo cáo có thể chứa thông tin để tái tạo và shrinking trace tùy version. Không mặc định rằng **mỗi** framework hoặc phiên bản cho đúng một CLI flag giống nhau. Bài quan trọng là lưu:

- Property/test ID và engine/library version.
- Seed thực đã được engine sử dụng.
- Số tries/size/distribution settings và generator revision.
- Serialized counterexample, đặc biệt bản đã shrink.
- Database/external state cần dựng lại.

### 17.2. Framework seed khác master seed của suite

Nếu một test tự dùng `SplittableRandom` nhưng jqwik cũng tự seed engine, có **hai nguồn ngẫu nhiên**. Một global `-Dit.seed` không tự điều khiển jqwik engine trừ khi cấu hình adapter tương ứng. Nên chỉ rõ seed nào thuộc fixture builder và seed nào thuộc test engine.

## 18. Shrinking và counterexample có giá trị hơn một seed đơn độc

Giả sử thất bại ở 100 invoices, với 3.200 fields. Sau shrinking, một phản ví dụ có thể là:

```json
{
  "currency": "USD",
  "lines": [
    {"quantity": 1, "unitPriceMinor": 1},
    {"quantity": 1, "unitPriceMinor": 1}
  ],
  "discountMinor": 1
}
```

**Ví dụ này chỉ minh họa cấu trúc**, không mặc định có lỗi tổng tiền với chính dữ liệu ấy. Bộ shrinker thực phải giữ ràng buộc nghiệp vụ (không tạo quantity âm, missing required field ngoài chủ đích). Một counterexample tối giản dễ debug và trở thành regression test cố định.

### 18.1. Giảm đầu vào nhưng giữ preconditions

Nếu bug chỉ xuất hiện khi:

- Hai items có cùng external ID và một item bị xử lý retry.
- Timestamp của item B bằng item A, nhưng ID B lớn hơn.
- Total sau discount chạm boundary rounding.

Shrinker phải bảo toàn các quan hệ ấy. Shrink từng field độc lập không biết domain có thể tạo input không hợp lệ, làm test fail vì 400 validation thay vì bug ban đầu.

### 18.2. Replay thứ tự ưu tiên

1. **Exact serialized failing input** (nhanh nhất nếu payload đã được lưu an toàn).
2. **Minimized counterexample** đã được thêm vào regression suite.
3. **Case seed + generator revision** để tái hiện sample.
4. **Master seed + test ID/caseIndex** nếu muốn tái hiện toàn campaign.

Nếu generator đã thay đổi, file replay input được capture thường đáng tin hơn việc hy vọng same seed tạo lại cùng sample.

## 19. Randomized test và fuzz test không có cùng oracle

**Randomized valid input test:** sinh các payload hợp lệ, assert business invariants như totals, ordering, idempotency, database state.

**Fuzz/robustness test:** có thể sinh JSON malformed, invalid UTF-8, unexpected fields, partial multipart, oversized nested data; assert service không crash, không lộ secret, không commit partial state, và trả lỗi đúng contract. Không phải mọi invalid payload đều phải thành cùng status; framework parser có thể trả 400/413/415/422 theo endpoint và cấu hình.

### 19.1. Tách generator theo loại input

```text
ValidInvoiceGenerator(seed, constraints)
InvalidInvoiceMutator(seed, validFixture)
TransportPayloadFuzzer(seed, HTTP framing policy)
```

Một mutation có thể chỉ đổi một điều: khai sai currency, thiếu field, đảo thứ tự arrays, duplicate key, hoặc gửi JSON với invalid encoding. Ghi mutation label để replay; tránh fuzz random bytes lên shared external provider có thể gây outage hoặc gửi dữ liệu nhạy cảm.

### 19.2. Seed không thay resource budget

Fuzz với payload 1 GB, ZIP bomb hoặc recursion không giới hạn có thể phá CI. Bắt buộc giới hạn input bytes, số records, expanded sizes, recursion depth, timeout, memory/CPU budget và container ownership. Test lỗi parser nên có thể tái hiện mà không gây resource exhaustion thật.

## 20. PostgreSQL fixtures: dữ liệu phải tạo từ seed nhưng được commit thật

Một integration test dùng Spring + PostgreSQL nên:

1. Derive fixture data từ master/test/case seed.
2. Chọn tenant/run IDs thuộc test-owned namespace.
3. Insert rows qua JDBC/JPA/migrations đúng schema production.
4. **Commit seed transaction trước khi gọi API/background worker**.
5. Gửi request/commands mang test-owned keys.
6. Chờ asynchronous effects bằng bounded observable conditions.
7. Query DB committed state qua transaction độc lập.
8. Assert invariant và chính xác tập rows thuộc scenario.
9. Dọn data do test sở hữu sau khi background workers đã dừng.

### 20.1. Migrations và constraints không phụ thuộc seed

```sql
CREATE TABLE invoice_headers (
    invoice_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_id TEXT NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    UNIQUE (tenant_id, external_id)
);

CREATE TABLE invoice_lines (
    invoice_id UUID NOT NULL
        REFERENCES invoice_headers(invoice_id),
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL
        CHECK (unit_price_minor >= 0),
    PRIMARY KEY (invoice_id, line_no)
);
```

Schema ví dụ, chưa có outbox, precision/currency policy, tenant authorization và lifecycle. Sinh 100 invoices cùng external ID ngẫu nhiên trên **shared tenant** có thể tạo duplicate ngoài ý muốn; unique constraint phát hiện va chạm, nhưng test cần xác định đó là input case có chủ ý hay fixture isolation bug.

### 20.2. SQL `ORDER BY` phải được định nghĩa

```sql
-- Không bảo đảm row order:
SELECT invoice_id, total_minor
FROM invoice_headers
WHERE tenant_id = :tenant_id;
```

Cùng seed không buộc PostgreSQL trả rows theo một thứ tự. Khi thứ tự có ý nghĩa, thêm `ORDER BY external_id, invoice_id` hoặc key nghiệp vụ phù hợp. Khi thứ tự không có ý nghĩa, assert bằng sets/maps đã chuẩn hóa thay vì `containsExactly(...)` dựa vào order ngầm.

### 20.3. Timestamp do DB sinh có thể khác giữa runs

`DEFAULT now()` và generated identity/sequence values không bị điều khiển bởi PRNG seed. Không so exact JSON snapshot chứa `created_at`/`BIGSERIAL` khi contract chỉ quan tâm business values. Nếu cần kiểm time field, inject time đúng boundary hoặc assert khoảng/ràng buộc đã định nghĩa.

## 21. Spring TestContext và random seed: vòng đời bean quan trọng

Một `@SpringBootTest` có thể cache `ApplicationContext` qua nhiều test classes. Nếu tạo singleton fixture generator:

```java
@Bean
SplittableRandom sharedRandom() {
    return new SplittableRandom(123L);
}
```

mỗi test lấy values tiếp theo từ cùng singleton, nên **test order và parallel execution quyết định fixture**. Bản thân `SplittableRandom` không thread-safe; dùng shared instance trong concurrent tests còn làm sai thread-safety.

**Tốt hơn:** tạo generator ở scope invocation/test method:

```java
@Test
void acceptsSeededInvoice(TestInfo info) {
    long caseSeed = SeedDerivation.derive(
        TestSeeds.masterSeed(),
        info.getTestClass().orElseThrow().getName(),
        info.getTestMethod().orElseThrow().getName(),
        "case-0"
    );

    SplittableRandom rng = new SplittableRandom(caseSeed);
    InvoiceFixture invoice = new InvoiceFactory()
        .create(rng, "it-case-0");

    // Invoke application and assert business invariant.
}
```

`TestInfo`/JUnit display names có thể thay đổi nếu tests được rename/parameterized; hãy dùng explicit stable test ID nếu muốn replay bất chấp refactor. Với `@ParameterizedTest`, thêm invocation case index/arguments identity thay vì coi mọi invocation có cùng seed.

### 21.1. `@DirtiesContext` không sửa dữ liệu bị leak

`@DirtiesContext` ảnh hưởng Spring context cache, không rollback rows đã commit, xóa Kafka messages hoặc giải phóng mọi external object. Một seeded test phải có ownership và cleanup riêng; không “reset context” rồi tin environment về ban đầu.

### 21.2. Test-managed transaction với worker threads

`@Transactional` trên test method thường thuộc thread test, không tự áp dụng cho `@Async`/ExecutorService worker threads. Nếu tạo fixture trong transaction test chưa commit rồi worker gọi repository, worker có thể không thấy dữ liệu hoặc bị block. Seed fixtures trong committed transaction trước khi mở async work. Sau worker complete, đọc committed state; đừng dựa vào rollback cuối test để dọn writes từ các threads khác.

## 22. PostgreSQL Testcontainers: tái hiện được engine nhưng chưa tự tái hiện state

Một cấu hình test minh họa:

```java
@Testcontainers
@SpringBootTest(
    classes = InvoicingApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class RandomInvoiceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("invoice_it");

    @DynamicPropertySource
    static void dbProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    // Migrations/fixtures/app endpoints cần có.
}
```

`InvoicingApplication`, endpoint, schemas và mappers là collaborators của ứng dụng. PostgreSQL container giúp dùng engine thật với constraints, transaction isolation và SQL semantics production, nhưng việc replay còn đòi:

- Same logical input rows, application version/schema migration state.
- Same seed/generator config và HTTP request serialization rules.
- Data ownership / cleanup; container có thể reuse/cached context.
- Cùng configuration về timezone/locale/DB extension/collation nếu ảnh hưởng.
- Control của async consumers và external dependencies.
- Assert theo business invariants, không dựa vào DB row order hoặc generated IDs không ổn định.

### 22.1. Testcontainers mapped ports không phải input logic

Mapped host ports thường được cấp động; cùng seed không cho cùng port. Nếu failure thuộc connection pool/network behavior, log endpoint/config mà không đưa secrets. Khi dựng lại test, không hardcode `localhost:5432` trong shared CI; dùng `postgres.getJdbcUrl()`/`@DynamicPropertySource`.

### 22.2. Context cache và container lifecycle

Static `@Container` theo JUnit class có thể dừng trong khi Spring cache còn `ApplicationContext` được reuse, khiến datasource trỏ port đã chết. Cùng seed không giải quyết `Connection refused`. Phải đồng bộ lifecycle container/context hoặc tránh reuse context không còn backend sống.

## 23. Kiểm API bằng seeded payload và assertion độc lập

Một test có thể tạo invoice từ seed, gửi multipart/JSON request qua MockMvc, rồi query DB:

```java
@Test
void storesInvoiceLinesWithCorrectSum() throws Exception {
    long caseSeed = SeedDerivation.derive(
        TestSeeds.masterSeed(),
        "RandomInvoiceIT",
        "storesInvoiceLinesWithCorrectSum",
        "case-0", "v3"
    );

    UUID tenantId = UUID.randomUUID(); // Physical isolation.
    String externalId = "case-" + UUID.randomUUID();

    InvoiceFixture invoice = new InvoiceFactory().create(
        new SplittableRandom(caseSeed),
        externalId
    );

    try {
        mvc.perform(post("/api/v1/invoices")
                .contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsBytes(invoice))
                .with(jwt().jwt(token -> token
                    .claim("tenant_id", tenantId.toString())
                ))
            )
            .andExpect(status().isCreated());

        long dbTotal = queryCommittedInvoiceTotal(
            tenantId, externalId
        );

        long expected = invoice.lines().stream()
            .mapToLong(InvoiceLine::totalMinor)
            .reduce(0L, Math::addExact);

        assertThat(dbTotal)
            .as("caseSeed=%016x, externalId=%s",
                caseSeed, externalId)
            .isEqualTo(expected);
    } finally {
        cleanupInvoiceScenario(tenantId);
    }
}
```

**Skeleton:** domain API có thể yêu cầu DTO khác `InvoiceFixture`; `jwt()` là Spring Security test support và không xác minh chữ ký token. `queryCommittedInvoiceTotal`/`cleanupInvoiceScenario` là helpers cần triển khai, cleanup phải xử lý outbox/background effects trước khi xóa. `UUID.randomUUID` ở đây được dùng **cho physical isolation**; payload nghiệp vụ random sinh từ `caseSeed` có thể replay, còn externalId thì cần capture nếu bug liên quan exact identifier.

### 23.1. Cẩn thận khi cleanup sau request lỗi

Nếu request trả 500 sau khi đã tạo outbox/DB rows, `finally` vẫn cần xóa **chỉ** rows thuộc tenant/case và đợi async workers quiescent. Không `DELETE FROM invoice_headers` không có WHERE trong shared database. Khi lỗi cần giữ evidence, log/capture sanitized input trước cleanup.

### 23.2. Không để API serializer tự sinh thêm random data

Nếu Jackson DTO mapper tự gắn timestamp/random ID, input trên wire có thể khác `InvoiceFixture` dù seed giống. Capture serialized request bytes hoặc đặt rõ những fields chỉ server sinh; dùng JSON comparison canonicalization khi order fields không thuộc contract.

## 24. Messaging: seed cho payload không kiểm được delivery order

Một event fixture có thể có:

```json
{
  "eventId": "5a574e08-893e-42df-a99c-281c3566a13b",
  "aggregateId": "order-logical-17",
  "sequence": 3,
  "type": "OrderConfirmed",
  "amountMinor": 12500
}
```

Đây là minh họa payload, không phải event được sinh từ seed cụ thể. Nếu Kafka producer dùng random partition routing hoặc broker assign offsets khác, **cùng payload và seed** vẫn có delivery order/offset/timestamp khác. Test phải phân biệt:

- **Input randomness:** event IDs/amounts/sequence do generator cung cấp.
- **Protocol semantics:** partition key, retries, ack, duplicate delivery.
- **Worker scheduling:** consumer threads, rebalance, retries.
- **Database effects:** idempotency ledger/aggregates/outbox.

### 24.1. Test event ordering có chủ đích

Muốn kiểm xử lý `sequence=3` đến trước `sequence=2`, đừng mong random scheduling tự tạo order ấy. Gửi hai events theo một kịch bản điều phối (hoặc gọi handler với controlled gates) và đợi đúng terminal processing evidence. Assert version gap/reordering behavior cùng aggregate ID. Nếu dùng Kafka thật, lưu topic/partition/key/offset và xác định guarantees theo partition; barrier JVM không điều khiển broker multi-process.

### 24.2. Event IDs phải vừa replayable vừa isolated

Nếu hai CI workers dùng cùng event ID trong một **shared consumer inbox**, worker B có thể bị dedupe như sự kiện của A. Dùng namespace test-run/tenant hoặc broker isolation, và log mapping event ID. Khi test replay trong isolated environment cần exact eventId cũ, đưa ID đó vào artifact.

## 25. External HTTP dependencies: seed không cố định dữ liệu bên ngoài

Một test gửi địa chỉ được seed tới public geocoding API vẫn có thể nhận kết quả khác khi provider đổi database hoặc giới hạn quota. Để kiểm business integration có tính xác định:

- Stub HTTP service với request/response contract rõ, có thể dùng fixture response được pin.
- Derive request payload từ seed nhưng xác định external response theo scenario/mocks.
- Với timeout/rate-limit cases, điều khiển response sequence bằng stateful stub/test hook.
- Ghi request ID, endpoint stub version và response scenario vào replay artifact.
- Chỉ smoke test số ít với provider sandbox thật, chấp nhận một mức biến thiên được mô tả.

Một HTTP stub có dynamic random responses cũng cần được seed/capture nếu failure phụ thuộc chúng. Khi provider sinh server ID hay timestamp, log result hoặc assert theo contract thay vì hardcode exact output.

### 25.1. Idempotency key không nên bị random lại trên retry

Nếu `POST payment` timeout, retry cùng logical operation phải dùng **same idempotency key**, không gọi `UUID.randomUUID()` lần nữa. Đặt key từ stable operation identity, scope đúng tenant, và test outcome unknown/reconciliation. Seed có thể giúp tạo key của logical operation, nhưng isolation/ownership với provider sandbox vẫn phải bảo đảm.

## 26. `SecureRandom` và randomness của production không dùng để tái hiện fixture

Một token bảo mật và một tên test user là hai yêu cầu khác nhau:

- **Test fixture name/amount:** cần tính tái hiện, có thể sử dụng PRNG với seed được lưu.
- **API key, password reset token, CSRF secret, session identifier:** cần không dự đoán được trong production; không dùng seed công khai để tạo.
- **UUID dùng làm business ID:** không tự coi khó đoán là authorization; dùng PRNG deterministic ở test chỉ khi type/schema semantics cho phép.
- **Mã hóa/signature:** cần entropy/key management hợp chuẩn, test dùng keys dành riêng cho test hoặc fake cryptographic boundary tùy phạm vi.

### 26.1. Đừng “sửa flakiness” bằng seed cố định trong production security code

```java
// KHÔNG làm như sau cho token thật:
static final Random TOKENS = new Random(12345L);

String generateResetToken() {
    return Long.toHexString(TOKENS.nextLong());
}
```

Khi seed bị đoán, sequence có thể bị dự đoán. Với production tokens, dùng `SecureRandom` hoặc thư viện/token facility phù hợp, không ép deterministic output chỉ vì test muốn so exact value.

### 26.2. Test security randomness theo property

Với code production dùng `SecureRandom`:

- Assert token format/length/entropy budget do contract quy định.
- Assert không có token được reuse trong số mẫu đủ lớn theo policy, nhưng tránh coi thống kê một sample nhỏ là bằng chứng cryptographic security.
- Assert token hết hạn, rotation và authorization behavior đúng.
- Dùng test-only injected token generator khi cần token **biết trước** để kiểm workflow, nhưng không làm thay đổi production bean ngoài test.
- Không log/đưa raw real security tokens vào replay artifact.

`SecureRandom.setSeed(...)` có thể bổ sung entropy hoặc ảnh hưởng provider theo cách không bảo đảm replay giống nhau; không sử dụng nó như API portable để tạo exact seeded test fixtures.

## 27. Canonicalization và fixture fingerprint

Một failure report ghi `caseSeed` rất có ích, nhưng để xác minh đang replay **đúng payload**, nên có fingerprint của dữ liệu đã gửi.

### 27.1. Hash bytes thật của HTTP request

```java
static String sha256Hex(byte[] bytes) {
    try {
        MessageDigest md =
            MessageDigest.getInstance("SHA-256");

        return HexFormat.of()
            .formatHex(md.digest(bytes));
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
            "SHA-256 unavailable", e
        );
    }
}

byte[] requestBytes =
    objectMapper.writeValueAsBytes(request);

String requestSha256 = sha256Hex(requestBytes);
```

`HexFormat` cần Java 17+. Digest này là SHA-256 của **chính bytes được serialize**; nó không chứng minh server nhận được đúng bytes nếu test sử dụng một body khác, và nó không chứng minh JSON semantic equivalence. Khi lưu replay artifact, ghi request bytes hoặc fingerprint cùng serializer version/settings.

### 27.2. JSON có thể giống nghĩa nhưng khác byte representation

Hai JSON objects có cùng key/value semantics có thể khác thứ tự fields, whitespace, Unicode escapes hoặc dạng số:

```json
{"a":1,"b":2}
```

```json
{"b":2,"a":1}
```

SHA-256 trên raw UTF-8 bytes của hai snippets trên khác nhau. Nếu invariant chỉ liên quan JSON semantics, có thể parse thành model rồi so bằng canonical representation được định nghĩa hoặc so từng field; nếu muốn exact wire replay, lưu **raw bytes** đã gửi. Không tự cho rằng bật sort map keys ở Jackson đã giải quyết mọi canonical JSON rules (numbers, Unicode, duplicate keys, arrays).

### 27.3. Không hash dữ liệu chưa được chuẩn hóa rồi so sau normalization

Nếu ứng dụng normalize tên người dùng từ NFD sang NFC, raw input hash khác canonical stored representation; cần ghi rõ digest thuộc ranh giới nào:

- `requestSha256`: bytes trước gửi API.
- `normalizedPayloadSha256`: canonical model sau validation.
- `storedRowFingerprint`: trạng thái database business fields.
- `eventPayloadSha256`: bytes payload phát ra broker.

Không gọi chung tất cả là “fixture checksum” vì sẽ khiến test báo mismatch khi representation thay đổi có chủ đích.

## 28. Replay artifact: những gì phải lưu khi CI fail

Một record ví dụ:

```json
{
  "testId": "InvoiceBatchIT.randomizedAmounts",
  "masterSeedHex": "6a09e667f3bcc909",
  "caseIndex": 37,
  "caseSeedHex": "9a7d14e37f820105",
  "generatorId": "invoice-fixture-v3",
  "generatorLibrary": "in-repo",
  "javaVersion": "21",
  "applicationRevision": "git-revision-placeholder",
  "schemaRevision": "migration-version-placeholder",
  "dbEngine": "PostgreSQL 16",
  "timeZone": "UTC",
  "locale": "vi-VN",
  "requestSha256": "sha256-hex-placeholder",
  "resourceNamespace": "ci-run/shard/scenario",
  "failureCategory": "TOTAL_MISMATCH",
  "caseArtifact": "sanitized-invoice-case-37.json"
}
```

Các digest/revision/artifact values ở đây là **placeholders minh họa**, không phải hashes thực. Khi chạy thật, phải ghi values được tính. Không đặt raw PII, access tokens, DB passwords, presigned URLs hoặc financial payload nhạy cảm vào logs; có thể lưu dữ liệu đã tạo giả/được redact trong artifact storage với ACL và retention.

### 28.1. Seed, generator version và schema là bộ tối thiểu

Khi replay một failure có source data từ PostgreSQL, cần nhiều hơn input PRNG seed: schema migrations, initial dataset, container image version, application revision và các config có ảnh hưởng. Nếu reproducer thất bại ở environment mới, hãy kiểm **input fingerprint** trước khi kết luận bug đã biến mất.

### 28.2. Không lộ seed nếu nó thuộc security boundary

Fixture PRNG seed thường có thể log. Nhưng nếu seed cũng bị reuse sai để tạo token/secret, công bố seed sẽ là lộ secret; cách đúng là tách hẳn generators, không che seed của test rồi tiếp tục dùng token yếu.

### 28.3. Phân biệt test invocation và logical case

`ciRunId`, `shard` và `attempt` có thể thay đổi khi replay; `testId`, `caseIndex`, `generator revision` và logical payload seed nên giữ nguyên. Khi failure phụ thuộc cross-test contention, cũng cần record physical namespace/interleaving and resource ownership, vì logical input một mình không đủ.

## 29. Một loop có thể replay **đúng case index**

Nếu CI chạy 100 random cases, khi case 37 fail, không nên bắt người dùng rerun cả 100 cases và hy vọng thứ tự side effects giống cũ. Với derivation per-case, có thể chỉ chạy case 37.

```java
@Test
void randomizedInvoicesAreConsistent() throws Exception {
    long masterSeed = TestSeeds.masterSeed();
    int selectedCase = Integer.parseInt(
        System.getProperty("it.case", "-1")
    );

    for (int index = 0; index < 100; index++) {
        if (selectedCase >= 0 && selectedCase != index) {
            continue;
        }

        long caseSeed = SeedDerivation.derive(
            masterSeed,
            "InvoiceBatchIT",
            "randomizedInvoicesAreConsistent",
            Integer.toString(index),
            "generator-v3"
        );

        InvoiceFixture fixture = new InvoiceFactory()
            .create(
                new SplittableRandom(caseSeed),
                "logical-invoice-" + index
            );

        long actual = executeAndReadCommittedTotal(
            fixture, index
        );

        assertThat(actual)
            .as(
                "case=%d master=%016x caseSeed=%016x",
                index, masterSeed, caseSeed
            )
            .isEqualTo(fixture.totalMinor());
    }
}
```

**Quan trọng:** helper `executeAndReadCommittedTotal` phải cấp phát tenant/external operation ID per case, cleanup đúng ownership và assert cả header/lines side effects; ở đây chỉ là skeleton. Nếu `selectedCase` ngoài phạm vi 0–99, test trên sẽ không chạy case nào và **false green**. Production-quality harness phải validate selectedCase == -1 hoặc nằm trong range và báo lỗi nếu không.

### 29.1. Cho test JVM nhận chọn case

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    systemProperty(
        "it.seed",
        System.getProperty(
            "it.seed", "6a09e667f3bcc909"
        )
    )

    systemProperty(
        "it.case",
        System.getProperty("it.case", "-1")
    )
}
```

Ví dụ:

```text
./gradlew test \
  --tests "example.InvoiceBatchIT.randomizedInvoicesAreConsistent" \
  -Dit.seed=6a09e667f3bcc909 \
  -Dit.case=37
```

Ví dụ dòng lệnh dùng continuation kiểu POSIX shell; trên Windows PowerShell cần chạy một dòng hoặc dùng đúng continuation ký tự của shell. `--tests` filter có thể khác tên package thực và Gradle/plugin version. Đối với bài chỉ cho sửa Markdown, đây là hướng dẫn tham khảo, không phải lệnh đã chạy.

### 29.2. Đặt invariant độc lập với generator

Nếu `fixture.totalMinor()` được chính generator tính bằng cùng business algorithm bug, assertion có thể không mạnh. Với domain đơn giản, tính expected bằng một reference path độc lập hoặc query `SUM(quantity * price)` từ committed line rows và đối chiếu header. Những properties không phụ thuộc việc generator chọn sample nào mới có giá trị lâu dài.

## 30. Kiểm chứng generator **thật sự** deterministic

Tạo test cho chính fixture generator:

```java
@Test
void sameCaseSeedProducesSameInvoice() {
    InvoiceFactory factory = new InvoiceFactory();
    long seed = 0x2B992DDFA23249D6L;

    InvoiceFixture first = factory.create(
        new SplittableRandom(seed),
        "invoice-1"
    );

    InvoiceFixture second = factory.create(
        new SplittableRandom(seed),
        "invoice-1"
    );

    assertThat(second).isEqualTo(first);
}
```

`record` và immutable list giúp so structural equality. Nếu fixture chứa `Instant.now()` hoặc random global UUID, test sẽ phát hiện dependency ngoài seed.

### 30.1. Kiểm domain isolation

Nếu amount được derive từ domain `amounts` và name từ `names`, thêm một call vào generator names không được thay list amounts; viết test so sub-seed outputs. Nếu test order thay đổi nhưng fixture khác, kiểm global state/singleton PRNG.

### 30.2. Không bắt buộc hai seeds phải cho hai payload khác nhau

Hai seeds khác nhau **có thể** sinh cùng payload với xác suất > 0, đặc biệt domain nhỏ (boolean, small enum). Đừng assert `fixture(seedA) != fixture(seedB)` cho một sample duy nhất như bảo đảm; nếu muốn kiểm generator diversity, dùng thống kê trên nhiều seeds với thresholds và chấp nhận test có bản chất statistical, hoặc design deterministic coverage buckets.

### 30.3. Golden fixture snapshot cần version rõ

Một snapshot test lưu exact generated JSON bytes có thể phát hiện generator thay đổi, nhưng nếu đổi library/serializer version có chủ đích, snapshot cần review/update. Không bỏ qua mismatch bằng cách tự update snapshots trong CI rồi vẫn báo pass; phân biệt generator change với production business regression.

## 31. Flaky test còn lại dù seed cố định: tìm nguồn khác

Một test với cùng seed vẫn fail 1/100 lần có thể do:

- Async consumer chưa xử lý xong khi assertion chạy.
- Test thread quản lý DB transaction khác worker thread.
- Order của hai concurrent requests khác.
- SQL query thiếu `ORDER BY`.
- Shared H2/Testcontainers/Redis/Kafka resources giữa tests.
- Clock/timezone/DST thay đổi qua môi trường.
- External HTTP provider timeout/rate limit.
- Global static state hoặc singleton faker/random tiếp tục giữa methods.
- Thread pool connection starvation, deadlocks hoặc partial retries.
- Testcontainers container restart/cached Spring context endpoint cũ.
- Test assertion chỉ kiểm `COUNT(*)` quá sớm.
- Production code dùng `Math.random()`/`UUID.randomUUID()`/clock ngoài injected providers.
- Input generator và test engine có hai seeds khác nhau.

### 31.1. Phân loại before changing seed

1. So captured request fingerprint của lần xanh và lần đỏ.
2. Nếu khác: generator/seed/serialization/order/locale là nghi vấn.
3. Nếu giống, so DB initial fixture snapshot và schema/config.
4. Nếu initial state giống, so operation trace, commits, outbox, Kafka offsets và thread interleaving.
5. Nếu failure chỉ trên CI, kiểm pool size, CPU/cgroup limits, timeouts và container lifecycle.
6. Sửa underlying race/observation/cleanup; đừng chỉ “pin seed” rồi coi xong.

## 32. Stress campaign và regression replay là hai bộ kiểm khác

**Regression tests:** chạy input cố định gây bug trước đây; yêu cầu ổn định, nhanh và cho diagnostics rõ.

**Exploratory seeded campaign:** chạy nhiều seeds để tìm combinations chưa biết; lưu seed/case khi fail; giới hạn thời gian/CPU.

**High-contention stress:** chạy nhiều workers và attempts; seed ổn định đầu vào nhưng thread scheduling không xác định; nếu thất bại cần operation trace/fault hook để giữ counterexample về concurrency.

### 32.1. Tổ chức CI theo nhịp độ

| Nhóm | Dữ liệu | Thời điểm |
|---|---|---|
| Fast commit tests | Golden fixtures, fixed seeds, edge cases | Mỗi push |
| PostgreSQL integration | Fixed/replayable seeded scenarios | Mỗi push/PR |
| Property-based core | Bounded tries, known seed + captured errors | PR/nightly theo budget |
| Rotating seed campaign | Master seed theo CI run, luôn log | Nightly/periodic |
| Contention stress | Seeds + concurrent threads + trace | Nightly/targeted |
| Provider sandbox smoke | Few test-owned requests, no destructive fuzz | Theo release/deployment |

Một test PR dài không chắc tạo thêm chất lượng nếu mỗi failure không replay được. Ưu tiên **ít cases nhưng có oracle và metadata rõ** hơn hàng triệu values vô nghĩa.

## 33. CI song song: shard độc lập nhưng có replay contract

Giả sử build có bốn shards:

```text
CI_RUN_ID=123456
SHARD_INDEX=0,1,2,3
MASTER_SEED=6a09e667f3bcc909

Case seed:
  derive(masterSeed, testId, caseIndex, generatorRev)

Physical namespace:
  ciRunId + shardIndex + scenarioInvocationId
```

**Không đưa `shardIndex` vào case seed** nếu mục tiêu là case 37 tạo cùng logical payload bất kể CI chọn shard nào. Chỉ đưa vào seed khi bạn chủ ý muốn phân chia search space theo shard; khi đó phải lưu shard identity để replay, và re-sharding có thể đổi data.

### 33.1. Cleanup có ownership

- PostgreSQL: tenant/testRun ID per scenario, committed cleanup sau khi workers dừng.
- Kafka: topic/group namespace hoặc IDs có scope; không reset offsets shared group.
- Redis: prefix test-owned keys; không `FLUSHDB` môi trường chia sẻ.
- Object store: bucket/prefix/versions theo run; không xóa bucket của worker khác.
- HTTP stubs: session/correlation riêng và reset sau callbacks terminal.
- Executors: cancel/join trước khi xóa DB fixture.
- Test hooks: map theo scenario ID, không dùng global singleton flag.

### 33.2. Cùng seed trên hai shards có thể hợp lệ

Hai CI shards có thể chạy cùng regression input để kiểm repeatability, miễn physical namespaces không trùng. Điều cần tránh là hai shards cùng ghi `externalOrderId=logical-37` vào **same tenant** trong một shared database khi uniqueness constraint chặn một shard. Không “sửa” bằng cách tắt unique constraint — hãy tách tenant/scope.

## 34. Ma trận kiểm thử seed, fixture và khả năng tái hiện

Các ca sau giúp phân biệt **deterministic inputs**, **environment isolation**, **concurrency** và **failure replay**. Không nhất thiết tất cả đều phải chạy qua HTTP + Kafka + PostgreSQL; chọn tầng hẹp nhất có khả năng phát hiện lỗi, thêm test full stack cho ranh giới quan trọng.

| ID | Scenario | Assertion trọng tâm |
|---|---|---|
| D01 | Hai `Random` cùng seed/calls | Cùng sequence |
| D02 | Hai `SplittableRandom` cùng seed/calls | Cùng sequence trong runtime đã pin |
| D03 | Seed khác, domain nhỏ | Không assert mọi sample bắt buộc khác |
| D04 | Dùng random default không capture seed | Review/test phát hiện source ngoài seed |
| D05 | Master seed từ CLI | Test JVM nhận đúng seed |
| D06 | Seed hex có bit cao | Parse/format 64-bit đúng |
| D07 | Seed syntax lỗi | Fail fast, không im lặng chọn default |
| D08 | Same master+testId+caseIndex | Same derived case seed |
| D09 | Đảo thứ tự JUnit methods | Fixture case không đổi |
| D10 | Thêm một test mới | Seeds các bài cũ không đổi |
| D11 | Thêm một record field | Các record seeds khác vẫn ổn |
| D12 | Thay thuật toán generator | Revision đổi, replay artifact giữ |
| D13 | Hash labels ghép mơ hồ | Length-prefix tránh alias |
| D14 | Unicode labels NFC/NFD | Normalization policy rõ |
| D15 | Random generator singleton state | Không phụ thuộc thứ tự tests |
| D16 | Hai threads share `SplittableRandom` | Thay bằng per-worker derived seeds |
| D17 | Two logical workers swapped scheduling | Mỗi worker nhận cùng input |
| D18 | Same seed, different thread interleaving | Không tuyên bố deterministic race |
| D19 | Name-based UUID fixture | Version=3 được nhận diện đúng |
| D20 | Seeded UUID v4 helper | Version/variant đúng |
| D21 | Hai CI shards cùng seed | Physical IDs không va chạm |
| D22 | Database sequence ID gaps | Test không hardcode generated ID |
| D23 | SQL không có ORDER BY | Test không phụ thuộc row order |
| D24 | HashMap/Set iteration thay đổi | Sort/derive by logical key |
| D25 | Fixed `Clock` trong JVM | Application time ổn định |
| D26 | PostgreSQL `now()` khác Clock | Không giả hai clocks cùng thay |
| D27 | UTC vs local timezone | Locale/timezone explicit |
| D28 | DST gap/overlap | Có deterministic edge cases |
| D29 | Faker version/locale thay | Generator revision/captured input |
| D30 | Unicode accents và combining forms | NFD/NFC test rõ |
| D31 | Random valid invoice | Total/committed lines hợp lệ |
| D32 | One beyond max input | Validation reject theo contract |
| D33 | Duplicate external ID | Unique/idempotency semantics |
| D34 | Generator accidental duplicate | Phân biệt deliberate collision |
| D35 | JSON key order khác | Semantic vs byte fingerprint rõ |
| D36 | Exact request bytes được replay | SHA-256 request khớp |
| D37 | Shrink tạo invalid input | Preserve domain preconditions |
| D38 | jqwik engine seed khác fixture seed | Capture cả hai khi cần |
| D39 | CaseIndex=37 single replay | Input giống campaign case 37 |
| D40 | CaseIndex không hợp lệ | Fail, không false green |
| D41 | Case 37 chạy riêng khác vì prior cases | Per-case isolation/cleanup |
| D42 | @Transactional test và async worker | Seed data commit trước |
| D43 | PostgreSQL Testcontainer port động | DynamicPropertySource đúng |
| D44 | Spring cached context dùng port đã dừng | Container/context lifecycle khớp |
| D45 | Kafka event cùng seed trên shared group | Namespace/eventId riêng |
| D46 | Duplicate event delivery | Completed deliveries và idempotency |
| D47 | HTTP timeout với external ID do provider cấp | Capture/reconcile unknown outcome |
| D48 | Test đỏ rồi rerun cùng seed lại xanh | Phân tích state/clock/interleaving |
| D49 | Nightly rotating seed fail | Persist seed + minimized case |
| D50 | Bốn CI workers chạy song song | No cross-worker database/cache leaks |
| D51 | Seed được reuse cho reset token | Security violation, tách generator |
| D52 | Byte fingerprint giống nhưng DB state khác | Diagnose initial state/migration |
| D53 | Exact body và DB giống, Kafka order khác | Trace partition/offset/delivery |
| D54 | Random campaign vượt timeout/memory | Bounded cases/resources |
| D55 | Outbox job còn chạy khi fixture cleanup | Stop/join before cleanup |

### 34.1. Nhóm tests theo mục tiêu

**Generator-level (D01–D20):** nhanh, không cần Spring context; đảm bảo seed domain, UUID, Unicode và independent streams.

**Repository/API integration (D21–D43):** cần PostgreSQL thật, controller/service/transaction và expected business invariants.

**Async/CI replay (D44–D55):** cần kiểm lifecycle containers, broker/HTTP boundaries, namespace ownership, failure artifacts và giới hạn chạy song song.

Không thay thế unit-level seed tests bằng hàng trăm calls tới DB; nhưng cũng không tuyên bố fixture deterministic đồng nghĩa PostgreSQL/event processing deterministic.

## 35. Chẩn đoán test còn flaky dù có seed

| Triệu chứng | Nghi ngờ | Hướng kiểm |
|---|---|---|
| Cùng seed nhưng JSON request khác | Thứ tự PRNG calls/serializer/locale | Compare request SHA, generator version |
| Cùng seed nhưng amount khác sau refactor | Generator tiêu thụ thêm random call | Domain-level derived seeds |
| Test A pass riêng, fail khi chạy sau B | Singleton random/shared static cache | Per-test generator, ownership |
| Replay case 37 một mình không lỗi | Cases 0–36 tạo shared DB state | Seed/cleanup mỗi case |
| Input IDs khác CI rerun | `UUID.randomUUID`/DB sequence | Mapping physical vs logical IDs |
| Same business seed nhưng key collision CI | Shared tenant/topic/cache namespace | Unique per-invocation namespace |
| Test total chỉ sai khi locale khác | Number formatting/currency defaults | Explicit locale/rounding policy |
| Timestamp khác ở mỗi run | `Instant.now`/DB `now()` | Inject Clock/explicit DB time |
| PostgreSQL query trả rows khác order | Không có `ORDER BY` | Order by stable keys hoặc set compare |
| HTTP JSON byte hash khác, semantics như nhau | Key order/whitespace/encoding | Define canonical form vs raw bytes |
| Kafka offset khác khi seed giống | Broker partition/consumer state | Assert event content and IDs |
| Trùng Kafka inbox trên shard B | Event IDs/consumer group shared | Isolation, per-worker IDs |
| Error xảy ra 1/100 lần cùng seed | Thread scheduling/async timing | Latch/probe/await committed state |
| Test TimeoutException khi CI đông | Pool starvation/dependency latency | Thread/DB pool diagnostics |
| PostgreSQL `Connection refused` trên suite | Context cache dùng container đã dừng | Lifecycle alignment |
| Lỗi biến mất khi thay seed | Input-driven bug hoặc state đã reset | Replay captured payload và DB state |
| Shrinker không reproduce | Generator changed/precondition lost | Persist minimized example |
| Fuzzer vượt RAM | Unbounded payload/expanded data | Size/count/time limits |
| Fixed seed làm tests mãi xanh nhưng bug mới không phát hiện | Coverage bị đóng băng | Rotating seed campaigns |
| CI logs có payload nhạy cảm | Artifact logging không kiểm soát | Sanitize, ACL, retention |
| Case thứ 100 có corrupted data | PRNG shared state/aliasing mutable objects | Independent immutable fixtures |
| Cùng seed nhưng expected value khác | Oracle dùng clock/random/global state | Independent reference calculation |
| Job/consumer chạy sau cleanup | Background worker chưa quiescent | Stop/join trước delete |
| EventId deterministic trùng người dùng thật | Test IDs không scoped, shared environment | Separate sandbox/namespace |
| CI repeat xanh sau khi có lỗi đỏ | Rerun tự tạo input mới | Preserve failing seed/counterexample |

### 35.1. Quy trình điều tra năm lớp

1. **Input:** master/case seed, generator revision, serialized request bytes và input SHA.
2. **State:** database fixtures đã commit, schema migration, cache/topic contents, external stub state.
3. **Operation:** service calls, transaction commits/rollbacks, HTTP response/error, outbox actions.
4. **Scheduling:** threads/barriers, consumer delivery, retry, clock/timeout, pool pressure.
5. **Environment:** JDK, locale/zone, container images, Testcontainers/SDK/Spring versions, CI resources.

Nếu lớp 1 khác, sửa/ghi lại generator trước. Nếu lớp 1 giống nhưng lớp 2 khác, kiểm fixture cleanup/isolation. Nếu 1–2 giống mà outcome khác, tìm nondeterministic execution hoặc dependency behavior; không chỉ thay seed.

## 36. Bài thực hành: invoice API có random fixture và replay ca lỗi

**Bối cảnh:** service `invoicing` nhận `POST /api/v1/invoices` qua Spring MVC. Request có 1–5 lines, quantity 1–10, unitPriceMinor trong giới hạn; server ghi `invoice_headers`/`invoice_lines` vào PostgreSQL và tạo outbox event. CI chạy nhiều scenarios có rotating master seed; một ngày test tổng tiền sai ở case 37 khi discount/rounding kết hợp.

### 36.1. Thiết kế generator

```text
masterSeed         = system property it.seed
testId             = InvoiceBatchIT.randomizedInvoicesAreConsistent
caseIndex          = 0..99
generatorRevision  = invoice-fixture-v3

Derived caseSeed   = SHA-256(masterSeed,testId,caseIndex,revision)[0:64bit]
Derived domains:
  customerSeed     = derive(caseSeed, customer)
  amountsSeed      = derive(caseSeed, amounts)
  discountSeed     = derive(caseSeed, discount)
  noteSeed         = derive(caseSeed, note)

Physical resource:
  tenantId         = new UUID per test invocation
  externalId       = business logical ID mapped to that tenant
  outbox eventId   = test-owned operation ID
```

Generator cần có logic tạo payload hợp lệ; edge cases quan trọng như amount 0/maximum và duplicate external IDs phải nằm trong explicit scenarios. Ghi seed dạng hex, case index và generator revision khi test fail.

### 36.2. Given–When–Then

```text
Given:
  PostgreSQL Testcontainer với migrations thật.
  Tenant T và invoice logical key K thuộc test invocation.
  Case 37 được tạo từ masterSeed M + generator v3.
  Input JSON bytes B, digest H=SHA-256(B).
  DB không có invoice tương ứng K.

When:
  POST /api/v1/invoices bằng B và auth tenant T.
  Service validate, persist header/lines/outbox rồi commit.
  Test đọc DB state qua committed transaction riêng.

Then:
  Một header cho (T,K), đúng N lines.
  Header total bằng sum theo rounding/discount contract.
  Outbox event payload tương ứng cùng invoice/business version.
  Không có rows lạc sang tenant khác.
  Test failure message chứa M, caseIndex, caseSeed và H.
```

### 36.3. Failure replay ở local

Thứ tự:

1. Lấy master seed, case index, generator revision, artifact hash từ CI.
2. Chạy đúng JUnit method với `-Dit.seed` và `-Dit.case` nếu build đã forward properties.
3. Xác minh SHA-256 của request bytes bằng artifact cũ.
4. Nếu hash khác, so generator revision, JDK/locale/serializer settings và refactor seed labels.
5. Khi hash giống, dựng database migrations/fixture state và external stubs theo recorded env.
6. Nếu lỗi không xảy ra dù input/state giống, kiểm thread order, worker completion, time/clock và side effects.
7. Shrink invoice payload gây lỗi mà vẫn giữ validation preconditions.
8. Đưa minimized invoice làm fixed regression test, đồng thời giữ randomized campaign để khám phá lỗi khác.

### 36.4. Chú ý về case isolation

Nếu cases 0–36 đã tạo outbox rows trong cùng tenant và case 37 chạy trong database **chưa được cleanup**, việc replay case 37 riêng có thể không giống campaign. Có hai cách:

- Tạo tenant/run ID và cleanup **per case** trước khi next case; mỗi case độc lập.
- Hoặc coi cả campaign là một scenario stateful và lưu **full sequence of inputs and committed effects** từ 0 đến 37, không chỉ seed của case 37.

Trong phần lớn integration tests, cách thứ nhất đơn giản hơn. Một property test tốt nên independent giữa samples trừ khi mục tiêu chính là stateful model-based testing.

### 36.5. Kiểm outbox bất đồng bộ đúng ranh giới

Một test assert outbox row đã commit không đồng nghĩa Kafka consumer đã nhận event. Nếu test cần terminal consumer effect, dùng Awaitility chờ event-specific processed marker; không `Thread.sleep(1000)`. Ghi offset/partition/delivery attempt chỉ khi nó liên quan failure. Khi cleanup, dừng consumer/relay của test trước khi xóa invoice rows để tránh writes xuất hiện sau test.

## 37. Bài tập mở rộng: cố định input nhưng vẫn khám phá lỗi

### 37.1. Lab A — Viết `SeedDerivation` và kiểm domain isolation

**Yêu cầu:** từ master seed M sinh 10 case seeds cho `InvoiceIT`, hai domain `name` và `amount` trên mỗi case. Chứng minh:

- Cùng M/testId/case/domain → cùng seed/dữ liệu.
- Đảo thứ tự chạy cases không đổi giá trị của case 3.
- Thêm một `random.nextInt()` vào generator `name` không đổi `amount`.
- Case label chứa dấu `:` hoặc `/` không tạo collision do cách concat string.
- Dữ liệu tạo vẫn thỏa contract của invoice.

**Đầu ra:** unit tests của generator, bảng hash/seed theo case, tài liệu encoding labels và generator revision.

### 37.2. Lab B — Seeded Unicode fixtures

**Yêu cầu:** tạo 20 customer names/notes từ seed, trộn có chủ đích tiếng Việt, NFC/NFD, quote/CRLF, emoji và upper length boundary. Gửi qua HTTP JSON, đọc committed PostgreSQL rows và serialize response.

**Tiêu chí:** exact Unicode roundtrip theo normalization contract; invalid controls bị reject/escape phù hợp; không bị lỗi do platform default encoding. Test cases bắt buộc không phụ thuộc random xác suất xuất hiện.

### 37.3. Lab C — Hai CI shards, một business seed

**Yêu cầu:** hai JUnit test invocations cùng master seed và testId/caseIndex; tạo cùng logical invoice payload nhưng physical tenant IDs khác. Cùng chạy trên một PostgreSQL container chia sẻ.

**Tiêu chí:** hashes logical fields giống; keys/tenant/resources không va chạm; unique constraints vẫn bật; cả hai có thể commit; cleanup A không xóa rows B; mỗi test chạy riêng và song song đều xanh.

### 37.4. Lab D — Một lỗi chỉ xuất hiện khi case 37 chạy sau các cases trước

**Yêu cầu:** cố tình tạo một shared mutable singleton state hoặc DB outbox leak qua samples 0–36; nhận thấy case 37 không fail khi chạy riêng, dù cùng seed. Thiết kế lại per-case transaction/namespace và dọn async writers.

**Tiêu chí:** từng case độc lập khi chạy riêng; exact request SHA giống khi chạy đơn và trong campaign; CI không phụ thuộc test order.

### 37.5. Lab E — Property-based shrinking

**Yêu cầu:** dùng jqwik/QuickTheories/engine tương đương để sinh invoice lines và thử property header total = sum committed lines. Cố ý thêm bug rounding vào test-only implementation, thu minimal counterexample.

**Tiêu chí:** failure report chứa engine seed, generator version và minimized input; bug được tái hiện bằng fixed regression case không cần rerun random search. Shrinker không biến valid invoice thành malformed input gây một lỗi khác.

### 37.6. Lab F — Time và seed

**Yêu cầu:** fixture sinh `expiresAt` từ seed; service kiểm `Instant.now(clock)`. Chạy cùng input với hai `Clock.fixed` values trước và sau expiry boundary.

**Tiêu chí:** outcome chỉ thay khi clock input thay; không dùng `Thread.sleep`; kiểm DB-generated timestamp `now()` không bị nhầm là controlled Java clock.

### 37.7. Lab G — Messaging replay

**Yêu cầu:** sinh deterministic event payload và same logical event ID trong một isolated Kafka group. Deliver hai lần theo kế hoạch, xác minh consumer idempotency và committed effect. Chạy lại với same seed nhưng consumer scheduling/offset khác.

**Tiêu chí:** business effect vẫn đúng, dù broker offsets khác; đợi cả hai deliveries terminal; không chỉ kiểm row tồn tại sau event đầu tiên.

### 37.8. Lab H — Failure artifact và bảo vệ dữ liệu

**Yêu cầu:** viết logger test-only lưu seed/testId/case/generator revision/request SHA, sanitized payload và environment summary khi assertion fail.

**Tiêu chí:** artifact cho phép replay input; không chứa token/password/PII; giữ retention/ACL; nếu generator version đổi, hash mismatch được phát hiện và hướng dẫn dùng exact input.

## 38. Câu hỏi tự đánh giá

1. Seed là gì, vì sao PRNG không giống nguồn random bảo mật?
2. Hai `new Random(seed)` có luôn tạo cùng chuỗi nếu gọi cùng methods/thứ tự không?
3. Vì sao thêm một call vào generator có thể làm đổi những fields sau đó?
4. Tại sao không nên để toàn suite share một `SplittableRandom` singleton?
5. Seed global và seed per-case khác nhau về khả năng replay thế nào?
6. Vì sao seed của một case nên derive theo stable test ID và case index?
7. Dùng Java `String.hashCode()` làm duy nhất namespace cho triệu records có đảm bảo tránh collision không?
8. Length-prefixed labels trong hàm derive giúp ngăn sự nhập nhằng nào?
9. `SplittableRandom.split()` trên một parent dùng chung giữa threads có an toàn và deterministic assignment không?
10. Vì sao thread ID là nguồn seed kém ổn định giữa các lần chạy?
11. `UUID.nameUUIDFromBytes` tạo UUID version nào?
12. Tại sao `new UUID(nextLong(),nextLong())` không bảo đảm UUID v4?
13. Một UUID được sinh từ seeded PRNG có nên dùng làm password reset token không?
14. Cùng seed ở hai CI shards có thể gây unique constraint violation theo cách nào?
15. Business fixture seed và physical resource namespace nên được tách thế nào?
16. Nếu lỗi phụ thuộc chính chuỗi UUID trong request, cần lưu gì để replay?
17. PostgreSQL `BIGSERIAL` có bảo đảm ID giống sau rollback/rerun không?
18. Vì sao SQL SELECT thiếu ORDER BY làm test không tái hiện dù input giống?
19. Nếu input là `HashMap`, thứ tự iteration có nên quyết định ai nhận random value nào không?
20. `Clock.fixed` có làm PostgreSQL `now()` đổi theo không?
21. Vì sao một input timestamp từ seed vẫn có thể cho result khác khi service gọi `Instant.now()`?
22. `ZoneId.systemDefault()` có phù hợp test cần ổn định trên CI nhiều quốc gia không?
23. Generator locale hoặc Faker version thay đổi thì seed cũ có đủ replay không?
24. Unicode NFC và NFD khác nhau thế nào trong exact-byte assertions?
25. Vì sao boundary examples cần test cố định thay vì chờ random sampling?
26. Vì sao generator tạo expected value bằng cùng logic production có thể che bug?
27. Property-based testing khác randomized example tests thế nào?
28. Shrinking giúp gì, và tại sao shrinker phải giữ domain preconditions?
29. Khi generator library nâng version, exact serialized counterexample có giá trị gì?
30. jqwik engine seed và `it.seed` của fixture có nhất thiết là cùng một giá trị không?
31. Vì sao không được assert mọi cặp seeds khác nhau phải sinh payload khác nhau?
32. SHA-256 của raw JSON bytes khác với semantic JSON equivalence thế nào?
33. Replay artifact cần ghi những fields nào ngoài seed?
34. Vì sao log seed không nên kèm raw access tokens/PII?
35. Một test có 100 cases muốn chạy riêng case 37 cần thiết kế gì?
36. Khi case 37 chỉ fail sau 36 cases trước, điều đó gợi ý nguồn state nào?
37. `@Transactional` trên test method có tự áp dụng cho worker thread không?
38. Spring TestContext cache có thể gây connection tới Testcontainer đã stop như thế nào?
39. Cùng event payload và seed có bảo đảm Kafka offset/consumer execution order giống không?
40. Vì sao phải chờ duplicate consumer invocation terminal trước khi assert inbox row count?
41. Cùng seed nhưng test fail không ổn định 1/100 lần thì nên kiểm gì trước tiên?
42. Rotating seed campaign khác fixed regression seeds ở mục đích nào?
43. Khi đổi CI sharding, có nên để business case seed phụ thuộc shard ID không?
44. Nếu provider HTTP thật đổi dữ liệu theo giờ, seed fixture có kiểm soát được provider response không?
45. Khi retry một payment timeout, vì sao phải giữ same idempotency key?
46. Test fixture sinh ra invalid JSON nhưng không ghi mutation label có khó replay không?
47. Đâu là trade-off giữa lưu toàn bộ request bytes và chỉ lưu SHA-256?
48. Khi muốn kiểm cả wire bytes, có thể chỉ giữ semantic payload mà bỏ các headers/IDs không?
49. Nếu một test không dùng random mà vẫn flaky, seed có thể giải quyết nguyên nhân không?
50. Làm sao phân biệt “không tái hiện được input” và “input giống nhưng môi trường/operation khác”?

## 39. Checklist để kiểm soát seed và dữ liệu ngẫu nhiên trong integration tests

- [ ] Mỗi randomized test có stable logical test ID và case index.
- [ ] Master seed có default rõ, override được qua CI/local và được log.
- [ ] CLI seed parser có contract format, test invalid values/64-bit edges.
- [ ] Gradle/Surefire/test runner chuyển seed property tới test JVM đúng cách.
- [ ] Mỗi case derive seed riêng, không cần chạy các cases trước để tạo cùng input.
- [ ] Seed derivation có canonical field encoding và domain labels rõ.
- [ ] Generator revision/algorithm/JDK dependency được pin hoặc lưu trong artifact.
- [ ] PRNG không dùng shared mutable singleton giữa các tests/threads.
- [ ] `SplittableRandom` instances có ownership một thread/invocation khi dùng.
- [ ] Logical worker/record IDs quyết định sub-seed, không dùng OS thread ID.
- [ ] Việc thêm field/record không vô tình dịch toàn bộ chuỗi random khác domain.
- [ ] Random data tuân domain constraints khi test valid path.
- [ ] Invalid data generator/mutator tách riêng, có mutation label.
- [ ] Boundary cases quan trọng có fixed tests, không đợi random chance.
- [ ] Fixture generator không tự copy lỗi từ oracle/business logic production.
- [ ] Monetary calculations có numeric type và rounding policy rõ.
- [ ] UUID fixture có đúng version/variant khi API validate.
- [ ] Seeded UUID không bị dùng cho secrets hoặc tokens thật.
- [ ] `SecureRandom` production không bị thay bằng fixed PRNG chỉ để pass tests.
- [ ] Test logical payload và physical resource IDs được phân biệt.
- [ ] CI workers cùng seed vẫn có tenant/schema/topic/cache/object namespace riêng.
- [ ] Không reset shared DB sequences/Redis/Kafka state để ép random IDs giống nhau.
- [ ] Database-generated IDs được lấy qua return values, không hardcode.
- [ ] SQL queries assert order chỉ khi có `ORDER BY` phù hợp.
- [ ] Collections không có order được normalize/sort trước exact comparisons nếu cần.
- [ ] Clock/timezone/locale/charset được inject/ghi theo contract.
- [ ] Java `Clock.fixed` không bị nhầm là đã kiểm soát SQL `now()`.
- [ ] Faker/provider library version, locale và seed config được lưu khi dùng.
- [ ] Các Unicode/encoding edge cases bắt buộc có fixtures riêng.
- [ ] Spring test seed data đã commit trước khi async workers đọc.
- [ ] Không rely vào rollback của test thread để dọn committed worker effects.
- [ ] PostgreSQL Testcontainers dùng engine/schema migrations thật khi phù hợp.
- [ ] Spring context cache và container lifecycle không trỏ stale mapped port.
- [ ] API assertion kiểm committed DB state và side effects, không chỉ HTTP status.
- [ ] JSON raw bytes vs semantic comparison được phân biệt trong digest/assertions.
- [ ] Messaging test không suy Kafka ordering/offset từ PRNG seed.
- [ ] External provider responses được stub/pin khi cần deterministic contract tests.
- [ ] Idempotency key giữ ổn định qua retries của cùng logical operation.
- [ ] Property-based test capture engine seed, tries, distribution và counterexample.
- [ ] Shrinking giữ valid domain preconditions và lỗi gốc.
- [ ] Test hỗ trợ chạy riêng case index và reject invalid selected index.
- [ ] Single-case replay không phụ thuộc state do cases trước tạo.
- [ ] Failure artifact có seed, case, generator revision, input fingerprint và environment.
- [ ] Exact sanitized request/counterexample được giữ khi cần replay dài hạn.
- [ ] Không log tokens/passwords/PII hoặc shared sandbox secrets.
- [ ] Replay đầu tiên kiểm input SHA trước khi so business result.
- [ ] Nếu input giống nhưng result khác, kiểm state, clock, scheduling, network và containers.
- [ ] Asynchronous assertions có bounded waits dựa vào business completion evidence.
- [ ] Background writers/consumers dừng trước khi xóa test-owned fixtures.
- [ ] Cleanup xóa đúng tenant/scenario/run, không truncate shared tables hoặc flush shared Redis.
- [ ] Fixed regression seeds chạy nhanh ở PR; rotating-seed campaigns có giới hạn trên nightly.
- [ ] Stress concurrency reports không tự nhận deterministic chỉ nhờ seed.
- [ ] Test chạy riêng, theo thứ tự khác, full suite và CI song song mà không phụ thuộc nhau.
- [ ] Bản báo cáo ghi rõ ranh giới được xác minh và những gì seed không kiểm soát.

## Kết luận

**Seed có giá trị khi nó biến dữ liệu ngẫu nhiên thành dữ liệu có thể sinh lại, nhưng không nên biến seed thành giải pháp thay thế cho quản lý trạng thái và concurrency.** Cùng seed chỉ cho cùng input khi thuật toán, chuỗi calls, labels, generator revision và môi trường sinh dữ liệu được giữ phù hợp. Một test vẫn có thể flaky vì đồng hồ thật, SQL thiếu thứ tự, threads, broker hoặc shared fixtures.

Thiết kế bền vững nên bắt đầu từ **master seed → seed theo test/case/domain/record**, dùng generator có ràng buộc nghiệp vụ, tách logical payload khỏi resource namespace và ghi seed + minimized counterexample + request fingerprint vào artifact. Fixed regression cases giữ những lỗi đã tìm thấy; rotating-seed campaigns khám phá các tổ hợp mới; deterministic edge cases bảo vệ những boundary mà xác suất random khó chạm tới.

Trong **integration test**, hãy dùng **JUnit, Spring TestContext và PostgreSQL Testcontainers** để kiểm các input sinh từ seed qua API, service, committed database và messaging, đồng thời kiểm chính xác quyền sở hữu dữ liệu của từng CI worker. Khi cần tái hiện lỗi, phải kiểm cả input bytes, source snapshot, external stub state, clock, executor/consumer behavior và configuration. Chính cách phân tách ấy giúp một lần chạy CI thất bại trở thành **một phản ví dụ có thể tái hiện, phân tích và giữ làm regression test**, thay vì một lỗi biến mất sau khi bấm rerun.

