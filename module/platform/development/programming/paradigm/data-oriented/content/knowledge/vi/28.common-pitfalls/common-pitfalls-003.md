# Dùng Map cho mọi dữ liệu và đánh mất hợp đồng kiểu

`Map` là cấu trúc dữ liệu quan trọng: nó ánh xạ khóa sang giá trị, hữu ích cho tra cứu theo ID, cấu hình động, thuộc tính mở rộng và dữ liệu chưa biết cấu trúc ở thời điểm biên dịch. Tuy nhiên, một sai lầm phổ biến khi tiếp cận **Data-Oriented Programming (DOP)** là suy ra rằng “dữ liệu nên tách khỏi object” đồng nghĩa với “mọi bản ghi đều nên là `Map<String, Object>`”. Một `Map` quá linh hoạt có thể xóa nhòa những điều quan trọng nhất của hợp đồng dữ liệu: trường nào bắt buộc, giá trị thuộc kiểu gì, đo bằng đơn vị nào, có thể vắng mặt hay không và quan hệ giữa các trường là gì.

Ví dụ, cùng một khóa `"amount"` có thể chứa chuỗi `"12.50"` (12,50 USD), số nguyên `1250` (1.250 cent), `null` (không có số tiền) hoặc bị viết nhầm thành `"ammount"`. Compiler vẫn có thể chấp nhận toàn bộ chương trình đang truyền `Map<String,Object>` qua nhiều tầng; lỗi có thể chỉ bộc lộ ở runtime, thậm chí dưới dạng **kết quả hợp lệ về kiểu nhưng sai nghiệp vụ**.

Bài thuộc chương **Lỗi thường gặp** của module `DATA_ORIENTED_PROGRAMMING`. Module hướng tới biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi mô hình dữ liệu và cân nhắc bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD. Tư duy lấy dữ liệu làm trung tâm **không phải tư duy bỏ kiểu**: dữ liệu nên dễ quan sát và biến đổi, đồng thời phải giữ được **ý nghĩa và ràng buộc cần thiết**.

Sau bài học, bạn có thể:

1. Nhận diện lúc `Map<String,Object>` đang thay thế nhầm một record có schema ổn định.
2. Phân biệt lỗi **kiểu biểu diễn** với lỗi **ngữ nghĩa**, như USD so với cent hoặc `missing` so với số 0.
3. Giải thích vì sao generic `Map<String,T>` hữu ích nhưng không tự mô tả hợp đồng của các trường khác kiểu.
4. Thiết kế ranh giới giải mã/validation cho dữ liệu động, rồi chuẩn hóa thành `record`, domain value và kiểu biến thể rõ ràng trong Java 17.
5. Giữ quyền sở hữu, snapshot và dữ liệu nested an toàn khi cần dùng `Map`.
6. Quyết định khi nào nên giữ `Map`, khi nào dùng kiểu tĩnh, khi nào dùng SoA hoặc mảng primitive.
7. Chuyển dần khỏi các “bản ghi Map” bằng phép đo, kiểm thử tương đương và versioned adapters, không rewrite cả hệ thống.

## 1. Map không xấu; vấn đề là dùng sai vai trò

Trong Java:

```java
Map<String, Object> invoice = new HashMap<>();
invoice.put("invoiceId", "INV-001");
invoice.put("amount", "12.50");     // USD dạng chuỗi?
invoice.put("status", "PAID");       // Những giá trị nào được phép?
invoice.put("occurredAt", 1760000000000L); // Milli hay giây?
```

Code hợp lệ, nhưng type `Map<String,Object>` chỉ bảo đảm:

- Khóa ở mức generic được khai báo là `String`.
- Giá trị ở mức generic chỉ biết là `Object`.
- Runtime không tự biết tên trường, schema version, miền hợp lệ, đơn vị, trạng thái thiếu hoặc quan hệ giữa các field.

Kiểu `Map<String,Object>` **không tuyên bố** rằng `invoiceId` phải là chuỗi không rỗng, `amount` phải là tiền USD, hay `status` phải thuộc `PAID/CANCELLED/REFUNDED`. Các ràng buộc ấy phải nằm ở nơi khác: parser/schema, code validation, domain type và test.

### 1.1. Khi Map là lựa chọn đúng

| Tình huống | Vì sao Map phù hợp | Điều vẫn phải xác định |
| --- | --- | --- |
| Index tra cứu `Map<Long, Invoice>` | Key là ID, value có kiểu rõ; tập phần tử động. | Identity, uniqueness, update/ownership. |
| Metadata có khóa mở rộng `Map<String,String>` | Tập tên metadata không cố định nhưng value đồng nhất. | Giới hạn khóa, kích thước, null, quyền truy cập. |
| JSON/CSV/parser boundary chưa biết schema | Cần đọc wire data trước khi validate. | Schema version, convert types, reject/quarantine lỗi. |
| Grouping/counting `Map<Category, Long>` | Key là nhóm, value là số đếm có nghĩa rõ. | Miền category, overflow, phép tổng hợp. |
| Sparse component lookup trong ECS | Entity ID ánh xạ tới vị trí/handle. | Handle generation, row mapping, invalidation. |
| Cấu hình linh hoạt có tài liệu | Người dùng có thể thêm tên thuộc tính. | Typed parsing, default, policy unknown keys. |

`Map` đặc biệt hữu ích cho **tập cặp khóa–giá trị đồng nhất nhưng số khóa thay đổi**. Nó không đồng nghĩa với “mọi domain object nên là dictionary dị kiểu”.

### 1.2. Khi Map là dấu hiệu có thể đang làm mất hợp đồng

Nếu một tập trường hầu như luôn có mặt, có ý nghĩa cố định và được truyền qua nhiều hàm:

```text
invoiceId, amountMinor, currencyCode, occurredAtEpochMillis
```

thì đó thường là **một bản ghi có schema**, không phải một bộ thuộc tính mở rộng tùy ý. Việc giữ nó dưới dạng `Map<String,Object>` ở toàn bộ lõi nghiệp vụ khiến mọi consumer phải tự nhớ lại cùng các quy tắc.

**Quy tắc thực dụng:** Map nên biểu diễn **quan hệ ánh xạ động**; kiểu record/domain nên biểu diễn **một tập sự thật ổn định**. Cả hai có thể tồn tại cạnh nhau trong cùng thiết kế DOP.

## 2. Bảy cách hợp đồng kiểu bị thất lạc

### 2.1. Tên khóa bị viết sai nhưng compiler không biết

```java
Object amount = invoice.get("ammount"); // Sai chính tả.
```

Giá trị nhận được là `null`, giống như trường không có dữ liệu nếu caller không kiểm tra. Với record:

```java
// money.ammountMinor();  // Không biên dịch nếu method không tồn tại.
long amount = money.amountMinor();
```

Tên accessor là một phần của API được kiểm tra ở lúc biên dịch. Điều đó **không tự bảo đảm domain đúng**, nhưng nó phát hiện nhiều lỗi sớm hơn.

### 2.2. Ép kiểu dễ vỡ do JSON decoder hoặc producer khác

```java
Long cents = (Long) invoice.get("amountMinor");
```

Nếu producer/decoder đưa số nguyên hợp lệ `1250` vào Java `Integer`, cast trực tiếp sang `Long` gây `ClassCastException`. Nếu decoder dùng `BigDecimal` hoặc `BigInteger`, cũng không cast thành `Long` được.

Giải pháp không phải luôn gọi `((Number) value).longValue()`. Phép này có thể **cắt phần thập phân** hoặc **tràn**:

```java
// Sai nếu giá trị cần chính xác:
long cents = ((Number) new java.math.BigDecimal("12.75"))
    .longValue(); // 12, mất 0.75!
```

Hãy dùng phép chuẩn hóa có điều kiện chính xác, ví dụ `BigDecimal.longValueExact()` khi giá trị phải là số nguyên trong miền `long`, và xử lý lỗi rõ.

### 2.3. Vắng trường, null và zero bị đánh đồng

```java
Map<String, Object> data = new HashMap<>();
data.put("reading", null);

data.get("missingKey");       // null: trường không có.
data.get("reading");          // null: trường hiện diện nhưng có null.
data.put("reading", 0);
data.get("reading");          // 0: giá trị hợp lệ.
```

Ba trạng thái có thể có ý nghĩa khác nhau:

1. **Absent:** producer phiên bản cũ chưa hỗ trợ field.
2. **Explicit null:** producer biết field nhưng chưa có giá trị.
3. **Zero:** kết quả đo thực sự bằng 0.

`map.get(key)` không phân biệt được hai trạng thái đầu tiên. `containsKey(key)` có thể phân biệt ở boundary nếu implementation map cho phép lưu `null` (ví dụ `HashMap`); `Map.of` và `Map.copyOf` **không cho phép khóa/giá trị null**. Sau khi normalize, trạng thái cần thiết phải được mã hóa rõ bằng kiểu miền (`Optional`, `enum`, record variant) hoặc validity mask.

### 2.4. Kiểu đúng nhưng đơn vị sai

```java
invoice.put("amount", 1250L);
```

`1250L` có thể là 1.250 USD, 1.250 cent, 1.250 VND hoặc số điểm thưởng. Kiểu `long` không mã hóa đơn vị. Một phép cộng hoặc nhân vẫn có thể chạy mà kết quả sai gấp 100 lần.

Nên đặt tên có đơn vị và domain type:

```java
record UsdCents(long value) {
    UsdCents {
        if (value < 0) throw new IllegalArgumentException();
    }
}
```

Với hệ thống nhiều tiền tệ, cần currency code và scale đúng từng đồng tiền. Không thể mặc định mọi currency có hai chữ số thập phân.

### 2.5. Enum/variant trôi về chuỗi tùy ý

```java
Map<String, Object> event = new HashMap<>();
event.put("type", "PAID");
event.put("payload", Map.of("amountMinor", 1250));
```

Nếu dùng chuỗi `"PAID"`, `"REFUNDED"`, `"CANCELED"` mà không có bộ giải mã kiểm tra, mọi hàm phải tự xét trường hợp không biết. Một biến thể mới có thể lọt qua nhánh default, bị bỏ qua mà không báo lỗi hoặc bị diễn giải thành sự kiện cũ.

Trong Java 17, `sealed interface` và `record` có thể biểu diễn các **kiểu biến thể hữu hạn**. Tuy nhiên, khi dữ liệu đi từ wire đến kiểu tĩnh, vẫn cần kiểm tra **unknown variant và version mới** ở boundary; compiler không tự kiểm chứng JSON từ bên ngoài.

### 2.6. Dữ liệu lồng nhau vẫn mutable dù Map ngoài bất biến

```java
List<String> tags = new ArrayList<>(List.of("urgent"));
Map<String, Object> input = new HashMap<>();
input.put("tags", tags);
Map<String, Object> snapshot = Map.copyOf(input);
tags.add("changed-after-snapshot");
```

`snapshot` không thể thêm hoặc xóa entry qua API map, nhưng `snapshot.get("tags")` vẫn trỏ tới **cùng List mutable**; nội dung của nó đã thay đổi. `Map.copyOf` là **shallow copy / snapshot của entries**, không phải deep freeze toàn bộ object graph.

Để đảm bảo snapshot bất biến, cần sao chép/bọc bất biến các giá trị lồng nhau theo hợp đồng, hoặc chuẩn hóa thành record chỉ chứa các thành phần đã được bảo vệ quyền sở hữu.

### 2.7. Schema version và ý nghĩa lịch sử bị mất

Một consumer đọc dữ liệu nhiều năm trước:

```text
V1: {"amountUsd": "12.50"}
V2: {"amountMinor": 1250, "currencyCode": "USD"}
```

Nếu hệ thống biến cả hai thành `Map<String,Object>` rồi mọi tầng chỉ tìm khóa `"amount"`, câu hỏi **phiên bản nào và phép đổi nào đúng?** không có câu trả lời. Cần adapter theo version, conversion chính xác và cùng một domain representation sau validation. Giữ field name cũ nhưng thay nghĩa có thể nguy hiểm hơn lỗi cast, vì chương trình không nhất thiết ném exception.

## 3. Bản đồ nguyên nhân → lỗi → biện pháp

| Triệu chứng trong code | Lỗi điển hình | Hậu quả | Thay đổi nên thử |
| --- | --- | --- | --- |
| Nhiều `(String) map.get("...")` | Khóa thiếu hoặc value sai kiểu | NPE / ClassCastException ở runtime | Decode/validate tại boundary thành record. |
| Hàm nhận `Map<String,Object>` khắp nơi | Ai cũng tự hiểu schema | Logic lặp lại, version drift | Canonical domain type và functions typed. |
| `getOrDefault("amount", 0)` | Absent bị thay bằng 0 | Sai số tiền hoặc phép đo | Presence-aware field. |
| Chữ khóa rải rác qua nhiều lớp | Typo/rename không được compiler phát hiện | Đọc thiếu trường, migration lỗi | Accessor/domain constants chỉ ở boundary. |
| `Map<String,Object>` cho variant | Nhánh default bỏ qua loại mới | Mất sự kiện quan trọng | Discriminated union/sealed hierarchy. |
| Truyền raw `Map` qua nhiều luồng | Mutable alias, copy nông | Race, snapshot không nhất quán | Immutable typed snapshot, ownership/barrier. |
| Map object cho triệu bản ghi cùng schema | Băm chuỗi, boxing, nhiều entry/object | GC/cache pressure, footprint cao có thể | Đo record/array/SoA, không đoán trước. |
| Đổi kiểu `long` nhưng giữ field `amount` | Nhầm USD và cent | Sai tiền dù không có exception | Type và tên có đơn vị, versioned adapter. |

## 4. Hợp đồng kiểu có nhiều tầng, không chỉ Java class

Không nên xem `record` là “lá chắn kỳ diệu”. Một hợp đồng dữ liệu đầy đủ có nhiều lớp:

| Tầng | Công cụ thường gặp | Điều nó có thể bảo đảm |
| --- | --- | --- |
| **Wire/parser** | JSON Schema, protobuf/Avro hoặc DTO parser | Cấu trúc, kiểu wire, field presence theo giao thức. |
| **Boundary validation** | Hàm decode và kiểm tra miền | Không âm, timestamp hợp lệ, currency hỗ trợ, version. |
| **Domain representation** | `record`, `enum`, `sealed interface`, value object | Tên trường và kiểu truy cập rõ, invariant trong constructor. |
| **Transform/processing** | Hàm thuần nhận kiểu miền | Không phải cast/đoán key ở mọi bước. |
| **Storage/serialization** | Versioned adapter và migration | Ghi đúng representation người nhận hiểu. |
| **Tests/observability** | Golden data, property tests, contract tests | Phát hiện sai ngữ nghĩa, drift và lỗi vận hành. |

**Static typing bắt được nhiều lỗi ở compile time, nhưng không chứng minh giá trị đầu vào luôn hợp lệ.** Runtime validation vẫn bắt buộc tại những ranh giới không đáng tin. Ngược lại, chỉ có JSON schema mà lõi nghiệp vụ tiếp tục truyền `Map<String,Object>` qua 40 hàm sẽ không tận dụng được các bảo đảm của kiểu miền trong phần lớn code.

### 4.1. Nguyên tắc “decode once, validate once, operate on typed data”

```mermaid
flowchart LR
    W["JSON / Map tại boundary"] --> V["Version + field presence + exact conversion"]
    V --> D["Immutable typed domain records"]
    D --> P["Pure transforms / queries / batch"]
    P --> O["Versioned encoder / storage"]
    V --> E["Reject / quarantine lỗi có lý do"]
```

“Validate once” không có nghĩa bỏ mọi kiểm tra ở mọi tầng: dữ liệu có thể còn những constraint phụ thuộc ngữ cảnh, như hạn mức và số dư. Nó có nghĩa **không buộc mọi phép biến đổi phải tự cast lại cùng một field wire thô**. Ranh giới domain giữ những invariant cốt lõi; logic nghiệp vụ vẫn kiểm tra quy tắc phụ thuộc ngữ cảnh.

### 4.2. Stringly typed và primitive obsession là hai vấn đề khác nhau

Hai thiết kế đều có thể mơ hồ:

```java
Map<String, Object> invoice;  // Không biết field nào hay kiểu nào.
record Invoice(String id, long amount, String currency) {}
```

`Invoice` dạng record tốt hơn về cấu trúc nhưng `amount` vẫn không nói rõ đơn vị; `currency` cho phép mọi chuỗi nếu không validate. Một thiết kế chặt chẽ hơn:

```java
record MoneyUsdMinor(long cents) {
    MoneyUsdMinor {
        if (cents < 0) {
            throw new IllegalArgumentException("Cents âm");
        }
    }
}
record Invoice(String invoiceId, MoneyUsdMinor amount) {}
```

Đặt kiểu riêng giúp người đọc và compiler phân biệt **đại lượng**, nhưng API vẫn cần documentation, validation và test. Đừng tạo hàng nghìn wrapper vô ích nếu đơn vị/ngữ nghĩa đã rõ ở ranh giới và không có rủi ro nhầm lẫn thực sự; cân nhắc độ phức tạp so với lợi ích.

### 4.3. Generic Map không có “kiểu khác cho từng khóa”

`Map<String, Long>` nói rằng **mọi value** trong Map có kiểu `Long` về mặt generic, không nói khóa `"amountMinor"` có giá trị non-negative và khóa `"occurredAt"` là thời gian epoch millis. `Map<String,Object>` cho phép các kiểu value khác nhau nhưng không liên hệ kiểu với tên khóa.

Muốn mô tả cấu trúc mà mỗi field có kiểu riêng, `record Invoice(String id, long amountMinor, Instant occurredAt)` thường biểu đạt trực tiếp hơn. Muốn mô tả một tập mở các giá trị đồng nhất, ví dụ `Map<String,String> labels`, Map lại phù hợp.

### 4.4. Type erasure và cast không an toàn ở boundary

Khi thư viện decoder trả `Map<?, ?>`, ép thẳng sang `Map<String,Object>` bằng unchecked cast không làm runtime tự validate tất cả key:

```java
// Không nên coi ép kiểu unchecked là validation:
@SuppressWarnings("unchecked")
Map<String, Object> raw =
    (Map<String, Object>) decodedObject;
```

Nếu thực tế map chứa khóa Integer, cast ở cấp map vẫn có thể qua do generic bị xóa ở runtime; lỗi xảy ra muộn khi consumer giả định khóa String. Hãy kiểm tra giá trị cần dùng tại boundary, với thông báo lỗi cụ thể và chính sách unknown fields/version rõ ràng.

## 5. Chọn dữ liệu có schema ổn định, field mở rộng và index một cách tách bạch

Một đơn hàng có thể đồng thời có ba loại dữ liệu:

1. **Phần cốt lõi có schema:** `invoiceId`, `Money`, `occurredAt` — record typed.
2. **Metadata mở rộng:** `labels: Map<String,String>` — key động, value string với giới hạn.
3. **Index phục vụ lookup:** `Map<String,Invoice> byInvoiceId` — ánh xạ định danh tới object typed.

```text
Invoice { invoiceId, Money, occurredAt, labels }
         |         |          |          |
       String    domain     Instant   Map<String,String>

byInvoiceId: Map<String, Invoice>
    tra cứu record theo ID, không thay thế schema của record.
```

Một sai lầm là nhìn thấy `Map` hữu ích cho lookup rồi dùng nó thay cho toàn bộ `Invoice`. **Map là quan hệ tra cứu**, còn record có thể là **một giá trị miền**.

### 5.1. Đường biên linh hoạt và lõi chặt

Ở biên import từ CSV/JSON hoặc plugin người dùng, schema chưa chắc đã biết. Một adapter dùng `Map` tạm thời là hợp lý:

```text
Plugin payload → Map<String,?> → Schema-aware adapter
                               → Typed invoice/event
                               → Domain processing
```

Đặt việc xử lý null, kiểu số, unknown keys và phiên bản ngay ở adapter. Lõi nghiệp vụ không nên cần đến `Object`, `instanceof Number`, phép cast và chuỗi tên khóa cho những field cố định.

### 5.2. Labels động không được trở thành kênh vượt quy tắc miền

Giả sử `labels` cho phép tên tùy ý; đừng đặt `labels.get("isPaid")` rồi cho nó quyết định trạng thái thanh toán. Khi một metadata key bắt đầu ảnh hưởng tới **quy tắc nghiệp vụ cốt lõi**, đó là tín hiệu cần đưa nó thành một field/schema có validation, version và owner rõ.

Metadata còn cần giới hạn:

- Độ dài và số lượng key/value, tránh payload không giới hạn.
- Bộ ký tự, case sensitivity và namespace.
- Quyền ghi/đọc; không cho caller giả mạo các field hệ thống.
- Quy tắc null/empty string và duplicate keys khi parse.
- Thời gian sống và yêu cầu bảo mật dữ liệu.

Đây là **hợp đồng của một Map động**, không phải bỏ hợp đồng vì dữ liệu linh hoạt.

## 6. Java 17: chuyển Map ở boundary thành giá trị miền có kiểu

Giả sử ứng dụng nhận event đã thanh toán hóa đơn theo giao thức V2:

```json
{
  "schemaVersion": 2,
  "invoiceId": "INV-001",
  "amountMinor": 1250,
  "currencyCode": "USD",
  "occurredAtEpochMillis": 1760000000000
}
```

Hợp đồng của ví dụ:

- `schemaVersion` bắt buộc và phải bằng 2.
- `invoiceId` là chuỗi không rỗng.
- `amountMinor` là **số nguyên chính xác không âm**, đơn vị **cent USD**.
- `currencyCode` hiện chỉ hỗ trợ `USD`. Không áp dụng scale 2 cho mọi tiền tệ.
- `occurredAtEpochMillis` là số nguyên chính xác, đơn vị mili giây từ Unix epoch, trong ví dụ phải lớn hơn 0.
- Mọi field trên bắt buộc; absent và `null` đều bị từ chối, **không gán mặc định bằng 0**.
- Bài chọn chính sách **strict V2**: field ngoài danh sách cũng bị từ chối. Hệ thống khác có thể cho phép unknown fields để forward compatibility, nhưng phải quy định có chủ đích.
- Java adapter chấp nhận các kiểu số nguyên Java thông dụng và `BigInteger`/`BigDecimal` có thể chuyển **chính xác** thành `long`; không chấp nhận `Double`, `Float` hay chuỗi số.

### 6.1. Sơ đồ chuyển đổi

```mermaid
flowchart TD
    A["Map<?,?> từ decoder"] --> B["Kiểm tra key đều là String"]
    B --> C["Kiểm tra field set + schemaVersion"]
    C --> D["Parse exact integers + validate domains"]
    D --> E["PaidInvoice(id, Money, Instant)"]
    C --> X["Reject unknown / missing / null"]
    D --> Y["Reject overflow / fraction / units sai"]
    E --> F["Typed processing: sum, group, publish"]
```

### 6.2. Chương trình Java 17 độc lập

Đặt mã dưới đây trong `MapContractDemo.java` rồi chạy với JDK 17. Ví dụ không yêu cầu thư viện JSON: đầu vào `Map` mô phỏng kết quả sau khi một decoder đã đọc JSON. Với JSON thật cần cấu hình parser, giới hạn payload và chính sách duplicate keys **trước** khi có Map.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class MapContractDemo {
    private MapContractDemo() {}

    enum Currency { USD }

    record Money(long amountMinor, Currency currency) {
        Money {
            if (amountMinor < 0) {
                throw new IllegalArgumentException(
                    "Số tiền đơn vị cent không được âm");
            }
            Objects.requireNonNull(currency, "currency");
        }
    }

    record PaidInvoice(
        String invoiceId, Money amount, Instant occurredAt
    ) {
        PaidInvoice {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException("invoiceId rỗng");
            }
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(occurredAt, "occurredAt");
        }
    }

    private static final Set<String> V2_FIELDS = Set.of(
        "schemaVersion",
        "invoiceId",
        "amountMinor",
        "currencyCode",
        "occurredAtEpochMillis"
    );

    private static String requiredString(
            Object raw, String field) {
        if (!(raw instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                "Thiếu hoặc sai chuỗi: " + field);
        }
        return text;
    }

    // Không dùng Number.longValue() với Double/BigDecimal bất kỳ.
    private static long exactLong(Object raw, String field) {
        if (raw instanceof Byte ||
            raw instanceof Short ||
            raw instanceof Integer ||
            raw instanceof Long) {
            return ((Number) raw).longValue();
        }
        try {
            if (raw instanceof BigInteger bigInteger) {
                return bigInteger.longValueExact();
            }
            if (raw instanceof BigDecimal bigDecimal) {
                return bigDecimal.longValueExact();
            }
        } catch (ArithmeticException overflowOrFraction) {
            throw new IllegalArgumentException(
                "Số không nguyên/chính xác trong long: " + field,
                overflowOrFraction);
        }
        throw new IllegalArgumentException(
            "Thiếu hoặc sai kiểu số nguyên: " + field);
    }

    // Chấp nhận Map<?,?> và kiểm tra kiểu key ở boundary.
    public static PaidInvoice decodeUnknown(Map<?, ?> raw) {
        Objects.requireNonNull(raw, "raw");
        Map<String, Object> keysAsStrings = new HashMap<>();
        for (Map.Entry<?, ?> entry : raw.entrySet()) {
            if (!(entry.getKey() instanceof String key)) {
                throw new IllegalArgumentException(
                    "Mọi field name phải là chuỗi");
            }
            keysAsStrings.put(key, entry.getValue());
        }
        return decodeV2(keysAsStrings);
    }

    // Giới hạn knowledge of Map vào một adapter.
    private static PaidInvoice decodeV2(Map<String, ?> raw) {
        if (!raw.keySet().equals(V2_FIELDS)) {
            Set<String> missing = new HashSet<>(V2_FIELDS);
            missing.removeAll(raw.keySet());
            Set<String> unknown = new HashSet<>(raw.keySet());
            unknown.removeAll(V2_FIELDS);
            throw new IllegalArgumentException(
                "V2 fields sai, thiếu=" + missing +
                ", không biết=" + unknown);
        }

        long version = exactLong(
            raw.get("schemaVersion"), "schemaVersion");
        if (version != 2L) {
            throw new IllegalArgumentException(
                "Chỉ hỗ trợ schemaVersion=2");
        }
        String id = requiredString(
            raw.get("invoiceId"), "invoiceId");
        long minor = exactLong(
            raw.get("amountMinor"), "amountMinor");
        String currencyCode = requiredString(
            raw.get("currencyCode"), "currencyCode");
        if (!"USD".equals(currencyCode)) {
            throw new IllegalArgumentException(
                "Currency chưa hỗ trợ: " + currencyCode);
        }

        long millis = exactLong(
            raw.get("occurredAtEpochMillis"),
            "occurredAtEpochMillis");
        if (millis <= 0) {
            throw new IllegalArgumentException(
                "Timestamp trong ví dụ phải > 0");
        }

        return new PaidInvoice(
            id,
            new Money(minor, Currency.USD),
            Instant.ofEpochMilli(millis));
    }

    // Lõi xử lý không cần Map, string keys hay cast.
    static long totalUsdMinor(List<PaidInvoice> invoices) {
        Objects.requireNonNull(invoices, "invoices");
        long total = 0L;
        for (PaidInvoice invoice : invoices) {
            Objects.requireNonNull(invoice, "invoice");
            if (invoice.amount().currency() != Currency.USD) {
                throw new IllegalArgumentException(
                    "Không cộng trực tiếp hai loại tiền");
            }
            total = Math.addExact(
                total, invoice.amount().amountMinor());
        }
        return total;
    }

    private static void expectRejected(Map<?, ?> input) {
        try {
            decodeUnknown(input);
            throw new AssertionError("Lẽ ra phải từ chối: " + input);
        } catch (IllegalArgumentException expected) {
            // Boundary từ chối dữ liệu không đúng hợp đồng.
        }
    }

    public static void main(String[] args) {
        Map<String, Object> raw = new HashMap<>();
        raw.put("schemaVersion", 2);
        raw.put("invoiceId", "INV-001");
        raw.put("amountMinor", new BigDecimal("1250"));
        raw.put("currencyCode", "USD");
        raw.put("occurredAtEpochMillis", 1760000000000L);

        PaidInvoice paid = decodeUnknown(raw);
        if (paid.amount().amountMinor() != 1250L ||
            paid.amount().currency() != Currency.USD ||
            !paid.invoiceId().equals("INV-001")) {
            throw new AssertionError("Normalize V2 sai");
        }

        // Lõi nghiệp vụ chỉ nhận bản ghi typed.
        List<PaidInvoice> invoices = new ArrayList<>();
        invoices.add(paid);
        invoices.add(new PaidInvoice(
            "INV-002",
            new Money(250L, Currency.USD),
            Instant.ofEpochMilli(1760000001000L)));
        if (totalUsdMinor(invoices) != 1500L) {
            throw new AssertionError("Tổng phải là 1500 cent");
        }

        Map<String, Object> missing = new HashMap<>(raw);
        missing.remove("amountMinor");
        expectRejected(missing);

        Map<String, Object> explicitNull = new HashMap<>(raw);
        explicitNull.put("amountMinor", null);
        expectRejected(explicitNull);

        Map<String, Object> fraction = new HashMap<>(raw);
        fraction.put("amountMinor", new BigDecimal("1250.5"));
        expectRejected(fraction);

        Map<String, Object> overflow = new HashMap<>(raw);
        overflow.put("amountMinor",
            new BigInteger("9223372036854775808"));
        expectRejected(overflow);

        Map<String, Object> floatNumber = new HashMap<>(raw);
        floatNumber.put("amountMinor", 1250.0);
        expectRejected(floatNumber);

        Map<String, Object> wrongCurrency = new HashMap<>(raw);
        wrongCurrency.put("currencyCode", "EUR");
        expectRejected(wrongCurrency);

        Map<String, Object> extraField = new HashMap<>(raw);
        extraField.put("debug", "unrecognized");
        expectRejected(extraField);

        Map<String, Object> wrongVersion = new HashMap<>(raw);
        wrongVersion.put("schemaVersion", 3);
        expectRejected(wrongVersion);

        Map<Object, Object> nonStringKey = new HashMap<>(raw);
        nonStringKey.put(123, "not-a-field-name");
        expectRejected(nonStringKey);

        System.out.println(paid);
        System.out.println("Total USD cents = " +
            totalUsdMinor(invoices)); // 1500
    }
}
```

### 6.3. Điều gì được mã hóa thành kiểu?

Sau `decodeUnknown`, phần xử lý có `PaidInvoice` với:

- `invoiceId()` là `String` có ràng buộc không rỗng.
- `amount()` là `Money`, bên trong có `long amountMinor` không âm và `Currency` được kiểm tra.
- `occurredAt()` là `Instant`, không còn số thô không rõ đơn vị.

Các hàm nghiệp vụ truy cập bằng accessor. Một lời gọi `paid.get("amountMinor")` không còn tồn tại trên kiểu `PaidInvoice`, nên compiler phát hiện. Nếu muốn cộng tiền, `Math.addExact` kiểm tra overflow thay vì để `long` tự wrap.

Trong ví dụ chỉ hỗ trợ USD. Nếu cần nhiều tiền tệ, thiết kế `Currency`/`Money` có thể mở rộng, nhưng **không được cộng khác currency hoặc gán thang đo 2 chữ số cho mọi đồng tiền** mà không có hợp đồng conversion.

### 6.4. Điều gì vẫn chỉ kiểm tra được khi chạy?

Một JSON parser không thể tự tạo một `PaidInvoice` hợp lệ chỉ nhờ tên class. Adapter vẫn phải xử lý:

- Field thiếu và `null`.
- Kiểu số do decoder tạo ra: `Integer`, `Long`, `BigInteger`, `BigDecimal`...
- Tràn `long` hoặc có phần lẻ khi chuyển sang số nguyên.
- Currency không hỗ trợ và schema version không được biết.
- Kích thước payload, duplicate keys trong JSON, dữ liệu không đáng tin và giới hạn tài nguyên.

`decodeUnknown` nhận `Map<?,?>` để tránh unchecked cast ở boundary; nó **không thể phát hiện duplicate keys đã bị JSON parser ghi đè khi tạo Map**. Cần cấu hình chính sách duplicate keys ở parser thật trước bước adapter. Các lỗi bất thường của parser/transport cũng phải được xử lý theo kiến trúc thực tế; lớp ví dụ chỉ ném `IllegalArgumentException` đối với dữ liệu không đạt hợp đồng.

### 6.5. Vì sao chấp nhận BigDecimal nguyên nhưng từ chối Double?

`BigDecimal("1250.00").longValueExact()` chuyển ra 1250 vì giá trị toán học là số nguyên chính xác. `BigDecimal("1250.5")` bị từ chối. Đó là một **chính sách số học** có chủ đích, không nhất thiết là chính sách **token-level** của JSON.

Một parser có thể tạo `Double(1250.0)` từ JSON number dù về giá trị nó là số nguyên. Demo cố ý từ chối `Double` để tránh vô tình chấp nhận số thực mất chính xác khi `Double` có giá trị lớn. Trong sản phẩm cần chọn và tài liệu hóa cách decode number sao cho contract rõ, ví dụ parse JSON integer bằng một API exact, không phụ thuộc hành vi ngầm của decoder.

### 6.6. Cẩn thận với giá trị có thể thiếu theo ba trạng thái

Ví dụ yêu cầu tất cả năm field bắt buộc nên absent và explicit null đều bị từ chối. Nhưng nếu ứng dụng cần phân biệt cả ba trường hợp, chỉ dùng `Optional<T>` thường không đủ vì `Optional.empty()` không phân biệt **absent** với **explicit null**. Có thể dùng kiểu sum type:

```java
import java.util.Objects;

sealed interface FieldState<T>
    permits Missing, ExplicitNull, Present {}

record Missing<T>() implements FieldState<T> {}
record ExplicitNull<T>() implements FieldState<T> {}
record Present<T>(T value) implements FieldState<T> {
    Present {
        Objects.requireNonNull(value, "value");
    }
}
```

Chỉ thêm ba trạng thái này khi **nghiệp vụ thực sự cần phân biệt**. Đừng phức tạp hóa mọi field optional nếu contract chỉ có “có giá trị” hoặc “không có giá trị”.

## 7. Biến thể dữ liệu: dùng kiểu tổng thay cho Map mang tag tùy ý

Ví dụ một stream có sự kiện thanh toán và hoàn tiền:

```json
{"type":"CAPTURED","invoiceId":"INV-001","amountMinor":1250}
{"type":"REFUNDED","invoiceId":"INV-001","amountMinor":250}
```

Nếu xử lý bằng một `Map` và mỗi handler tự kiểm tra chuỗi `type`, có thể dễ dàng bỏ sót loại mới hoặc đọc `amountMinor` với ý nghĩa sai. Một biểu diễn typed:

```java
import java.time.Instant;

final class PaymentEvents {
    private PaymentEvents() {}

    sealed interface PaymentEvent
        permits Captured, Refunded {
        String invoiceId();
    }

    record Captured(
        String invoiceId, long amountMinor, Instant occurredAt
    ) implements PaymentEvent {}

    record Refunded(
        String invoiceId, long amountMinor, Instant occurredAt,
        String originalCaptureId
    ) implements PaymentEvent {}

    static long signedDelta(PaymentEvent event) {
        if (event instanceof Captured captured) {
            return captured.amountMinor();
        }
        if (event instanceof Refunded refunded) {
            return Math.negateExact(refunded.amountMinor());
        }
        throw new IllegalArgumentException("Event chưa hỗ trợ");
    }
}
```

**Lưu ý:** `PaymentEvents` là lớp minh họa độc lập nhưng các record bên trong **chưa validate miền**; ứng dụng thật phải kiểm tra ID, amount không âm, currency, tham chiếu capture và timestamp tại constructor/boundary. Java 17 hỗ trợ `sealed`, `record` và `instanceof` pattern matching; pattern-matching `switch` còn là preview ở Java 17 nên ví dụ không dùng.

Một tagged union giúp code business biết các trường hợp đang hỗ trợ; nhưng **event version lạ từ wire** vẫn cần cơ chế reject, quarantine hoặc route hợp lệ ở boundary. Không dùng sealed hierarchy như lý do để bỏ version compatibility tests.

### 7.1. Không biến mọi thứ thành một enum chung

Ngược lại, không nên tạo một record khổng lồ với hàng chục field nullable cho mọi biến thể:

```java
record EverythingEvent(
    String type, Long capturedMinor, Long refundMinor,
    String captureId, String refundReason, String deviceId
) {}
```

Nó vẫn cho phép các trạng thái vô nghĩa như `type=CAPTURED` nhưng chỉ có `refundReason`. Các variant record riêng làm các tổ hợp hợp lệ dễ diễn đạt hơn, còn các ràng buộc liên trường vẫn phải được validate.

## 8. Map, bất biến và quyền sở hữu dữ liệu

**“Ít mutable state”** là một mục tiêu quan trọng của DOP, nhưng lựa chọn cấu trúc `Map` không tự bảo đảm bất biến hoặc tránh aliasing.

### 8.1. Bốn thứ thường bị nhầm lẫn

| Biện pháp | Điều nó làm | Điều nó không tự làm |
| --- | --- | --- |
| `Collections.unmodifiableMap(map)` | Tạo view không cho sửa qua view. | Nếu bản gốc được sửa, view có thể phản ánh thay đổi; không deep-freeze value. |
| `Map.copyOf(map)` | Tạo/nhận map bất biến theo API, không chứa null key/value. | Không deep-copy object là value; không làm mutable nested list thành bất biến. |
| `record` | Fields là `final`, accessor có kiểu tĩnh. | Không deep-copy một `List` hoặc `Map` mutable được truyền vào. |
| Immutable domain value với defensive copy | Bảo vệ cấu trúc sở hữu và các value phù hợp. | Không tự giải quyết publication/transaction nếu các nguồn ngoài vẫn mutable. |

Nếu một record có field `List<Reading>`, constructor nên xác định quyền sở hữu: nhận danh sách đã bất biến hay chụp một bản bằng `List.copyOf`? Nếu phần tử `Reading` cũng chứa mutable array/list, `List.copyOf` vẫn chỉ là **sao chép phần danh sách**, không đóng băng bên trong.

### 8.2. Record với metadata Map<String,String> được bảo vệ

```java
import java.util.Map;
import java.util.Objects;

record InvoiceMetadata(String invoiceId, Map<String, String> labels) {
    InvoiceMetadata {
        if (invoiceId == null || invoiceId.isBlank()) {
            throw new IllegalArgumentException("Invoice ID không hợp lệ");
        }
        Objects.requireNonNull(labels, "labels");
        if (labels.size() > 32) {
            throw new IllegalArgumentException("Quá nhiều labels");
        }
        for (var entry : labels.entrySet()) {
            if (entry.getKey() == null ||
                entry.getKey().isBlank() ||
                entry.getKey().length() > 64 ||
                entry.getValue() == null ||
                entry.getValue().length() > 256) {
                throw new IllegalArgumentException(
                    "Label không hợp lệ");
            }
        }
        // Các String là immutable; copy Map để caller không sửa sau.
        labels = Map.copyOf(labels);
    }
}
```

Ví dụ này giữ **Map đúng vai trò metadata mở rộng**, còn `invoiceId` là field rõ của record. `Map.copyOf` không thay đổi field count hoặc ý nghĩa của invoice. Giới hạn trên là **chính sách minh họa**, không phải ngưỡng chuẩn cho mọi hệ thống.

### 8.3. Test aliasing

```java
Map<String, String> mutable = new java.util.HashMap<>();
mutable.put("source", "api");
InvoiceMetadata record = new InvoiceMetadata("INV-100", mutable);

mutable.put("source", "changed");
if (!"api".equals(record.labels().get("source"))) {
    throw new AssertionError("Dữ liệu bị alias qua Map nguồn");
}
```

Với một Map chứa các object mutable thay vì String, cần copy/validate sâu hơn. **Không** tự bọc lớp ngoài rồi giả định thread khác không sửa nested values trong khi kernel đang xử lý.

### 8.4. Tránh "một Map dùng chung và ai cũng có quyền put"

Một tình huống khó debug:

```text
Producer tạo Map chứa amountMinor.
Service A put thêm trạng thái nội bộ.
Service B xóa currencyCode khi “làm sạch”.
Service C tính tổng và thấy thiếu currencyCode.
```

Không thể biết rõ ai sở hữu state hay thời điểm nó đổi nếu các tầng dùng cùng một tham chiếu mutable. Một kiến trúc tốt hơn là mỗi bước nhận **giá trị đã xác thực**, trả một giá trị mới hoặc ghi vào buffer thuộc quyền sở hữu rõ ràng. Khi cần tối ưu để tránh copy lớn, dùng single-writer ownership, batch buffer hoặc immutable snapshot theo hợp đồng, không quay lại mutable shared Map vô kiểm soát.

## 9. Tác động hiệu năng: Map, record và dữ liệu theo cột

Lạm dụng `Map<String,Object>` còn có thể làm runtime tốn chi phí:

- Mỗi trường là một lookup theo key; hash và so sánh tên field.
- Với `HashMap`, cấu trúc bucket/node và reference gây footprint và pointer chasing.
- `Object` khiến primitive thường cần boxing hoặc wrapper.
- Ép kiểu/kiểm tra runtime và xử lý null lặp ở từng hàng.
- Dữ liệu cùng tên trường có thể nằm rải rác thay vì trên một vùng mảng liên tục.

Tuy nhiên, **không nên tuyên bố Map luôn chậm hơn record hoặc SoA**:

- `HashMap` tra cứu key động hiệu quả theo kỳ vọng khi hash phân bố tốt.
- Dữ liệu thưa có thể không phù hợp với mảng dày đặc.
- Với tập nhỏ, chi phí phụ có thể không đáng kể so với I/O/network.
- `record` trong Java cũng là object; `List<Record>` không tự thành một mảng primitive liên tục.
- SoA cần chi phí packing, đồng bộ các cột, xử lý validity và có thể tốn thêm khi thêm/xóa/sắp xếp.
- JVM/JIT, kích thước dữ liệu, tần suất update và GC quyết định kết quả thực.

### 9.1. Ba representation cho một workload

Giả sử cần đếm những phép đo có giá trị `>= threshold`:

| Representation | Ví dụ logic | Đánh đổi chính |
| --- | --- | --- |
| **Map per row** | `{"id": 1, "reading": 7}` | Mềm dẻo, nhưng nhiều lookup/cast và object. |
| **Typed record per row** | `Reading(long id, Integer reading)` | Schema rõ; trong Java vẫn có thể là nhiều object/reference. |
| **SoA theo cột** | `id[]`, `reading[]`, `present[]` | Locality tốt khi đọc cột, nhưng phải giữ đồng bộ chỉ mục và quản lý dữ liệu thiếu. |

**Ví dụ SoA cho vòng lặp nóng:**

```java
long[] ids;
int[] readings;
boolean[] present;
int size;
```

Mọi cột phải dùng **cùng row index**, `size` chỉ số hàng hợp lệ, và `present[i]` phân biệt missing với 0. Với kiểu dữ liệu đã ổn định và xử lý một vài cột qua nhiều vòng, SoA có thể tăng locality. Nhưng chỉ nên chọn sau khi đã xác minh truy cập và đo kết quả.

### 9.2. Một so sánh có thể gây hiểu nhầm

Nếu benchmark:

```text
Map:    đọc Map, validate kiểu, cộng.
Record: đọc record đã validate, cộng.
```

thì đường Map đang đo thêm **validation** mà đường record không thực hiện ở hot loop. Đó có thể phản ánh đường production cũ thực sự lặp validation, nhưng không phải phép so chỉ riêng cấu trúc Map vs record.

Để phân tích kỹ, đo ít nhất:

1. **Boundary parsing + validation + compute** cho cả hai hướng từ cùng input.
2. **Compute-only** trên hai representation đã chuẩn hóa.
3. **Packing/unpacking + compute** nếu chuyển sang SoA.
4. **Memory/allocation/GC** và throughput/latency cuối pipeline.

Khi thay cả khả năng co giãn schema, tính đúng với dữ liệu thưa và quyền sở hữu, chi phí thiết kế cũng quan trọng chứ không chỉ `ns/op`.

### 9.3. Microbenchmark cần phản ánh đúng điều kiện

Nếu dùng JMH:

- Chuẩn bị dữ liệu trong `@State`/`@Setup` cho phép đo compute-only.
- Không tạo `Map` trong hot loop nếu mục tiêu là lookup; làm benchmark **riêng** khi muốn đo creation.
- Trả kết quả hoặc dùng `Blackhole` để tránh dead-code elimination.
- Dùng cùng tập giá trị, cùng số bản ghi, tỉ lệ missing và thứ tự đọc.
- Có warmup/forks, lưu kết quả thô và độ dao động.
- Đo thêm workload cold/hot keys, lookup trùng và phân bố lệch.
- Tính chi phí end-to-end khi pipeline phải decode/map/serialize.

Một tối ưu chỉ đáng triển khai khi **tính đúng và hợp đồng dữ liệu giữ nguyên**; nếu Map bị thay bằng mảng nhưng các hàng bị lệch chỉ mục, tốc độ tốt hơn không có giá trị.

## 10. Map không thay thế kiến trúc lưu trữ của ECS

Trong ECS, việc một entity có nhiều component có thể khiến người mới tưởng “entity là Map từ tên component sang Object”. Một implementation như vậy có thể dễ thử nghiệm:

```java
Map<Long, Map<String, Object>> entityComponents;
```

Nhưng với hàng triệu entity và system cập nhật cùng loại component, các vấn đề xuất hiện:

- `String` field lookup lặp trong vòng nóng.
- Không kiểm tra được kiểu của `Position`, `Velocity` tại compile time.
- Không có ràng buộc một component có cùng identity/entity generation.
- Cache locality kém nếu hàng/component trải trên nhiều object.
- Khi xóa entity và tái sử dụng ID, tham chiếu cũ có thể đọc nhầm dữ liệu mới.

Một hướng DOP/ECS khác có thể dùng:

```text
EntityHandle = (entityId, generation)
Position: entityIds[] + x[] + y[]
Velocity: entityIds[] + vx[] + vy[]
Index: Map<EntityHandle, rowIndex>   (nếu cần lookup)
```

Trong đó `Map` vẫn có thể tồn tại **như index**, còn các component được biểu diễn bằng dữ liệu có kiểu và hợp đồng vòng đời rõ. Trong archetype/chunk ECS, entity có các component liên quan có thể được lưu trong cùng chunk, rồi system chỉ duyệt các entity có đúng component cần dùng.

**Không** bắt buộc chuyển mọi ứng dụng sang ECS. Với service đơn hàng, một `Map<String,Invoice>` và các immutable records có thể là giải pháp hợp lý hơn rất nhiều so với một hệ component động.

### 10.1. Batch và SIMD cần dữ liệu đồng nhất

Nếu mỗi phần tử của vòng lặp là `Map<String,Object>` chứa một kiểu runtime khác nhau, JIT khó thực hiện cùng một phép tính primitive đơn giản cho cả batch hơn so với một `int[]`. Nhưng ngay cả với `int[]`, SIMD không được bảo đảm: nhánh, dependency, kiểu phép tính và điều kiện JIT quyết định.

Trong pipeline thực:

```mermaid
flowchart LR
    A["Map/JSON input"] --> B["Boundary validation"]
    B --> C["Typed event/record"]
    C --> D["Pack selected columns"]
    D --> E["Batch loop: CPU/cache/SIMD nếu phù hợp"]
    E --> F["Typed result"]
```

Nếu bước pack mỗi batch tốn nhiều hơn kernel tiết kiệm được, việc giữ typed records và xử lý trực tiếp có thể hiệu quả hơn. Hãy đo điểm hòa vốn và reuse, không tuyên bố “dùng Map là sai, SoA luôn đúng”.

## 11. Di chuyển khỏi Map dàn trải mà không viết lại toàn hệ thống

Khi một codebase đang dùng `Map<String,Object>` ở hàng trăm chỗ, không nên đổi tất cả trong một commit. Mục tiêu là **thu hẹp vùng dữ liệu động** và tăng bảo đảm kiểu ở các đường xử lý quan trọng, theo từng lát cắt có thể kiểm tra.

### Pha A — Kiểm kê schema thực tế

Tập hợp những field được dùng:

```text
invoiceId: các nguồn, nơi đọc, nơi ghi
amount: chuỗi USD hay cent? có phiên bản?
currencyCode: bắt buộc từ khi nào?
occurredAt: seconds hay milliseconds?
status/type: tập giá trị, có unknown không?
labels: metadata mở rộng hay field nghiệp vụ?
```

Không chỉ tìm kiếm chữ `get("amount")`; cần xem JSON parser, data warehouse, cache, event logs, retry jobs và consumers. Không có hợp đồng lịch sử, việc đổi sang record có thể tạo kết luận giả “mọi dữ liệu đều là V2”.

### Pha B — Chọn một đường xử lý, tạo adapter

```mermaid
flowchart TD
    A["Map input cũ"] --> B["Adapter versioned"]
    B --> C["Typed canonical record"]
    C --> D["Một đường processing"]
    D --> E["Output cũ hoặc versioned writer"]
    A --> F["Đường xử lý Map cũ"]
    F --> V["Reference output để đối chiếu"]
    D --> V
```

Đừng đổi boundary format chỉ vì đổi biểu diễn bên trong. Có thể giữ API/event V1 cho consumer cũ, normalize vào typed domain rồi serialize về representation mà consumer hiểu.

### Pha C — Differential testing và shadow

- Cùng một **snapshot input**, chạy logic cũ và logic mới ở chế độ không side effect.
- So từng field quan trọng, không chỉ tổng hoặc số bản ghi.
- Đối chiếu absent/null/default, variant không biết, numeric overflow, currency và version.
- Nếu kết quả float, định nghĩa sai số chấp nhận, không tùy tiện làm tròn cho test xanh.
- Với event có side effect, chỉ **một đường** thực sự publish/commit; tránh phát lặp.
- Ghi nguyên nhân mismatch và input ID được phép lưu để tái lập, tuân thủ bảo mật.

### Pha D — Đo và triển khai dần

- Đo baseline Map, typed record và/hoặc SoA trên dữ liệu đại diện.
- Cân nhắc chi phí adapter, GC, memory và end-to-end latency.
- Đưa đường mới qua feature flag/canary sau khi hợp đồng tương đương.
- Theo dõi mismatch, error rate, p95/p99, throughput và memory.
- Giữ rollback cho đến khi không còn consumer phụ thuộc kiểu/format cũ.
- Chỉ sau đó mới bỏ các đường xử lý Map đã được thay thế.

Nếu representation mới **không nhanh hơn** nhưng giúp phát hiện sai dữ liệu sớm và giảm maintenance, vẫn có thể là lựa chọn tốt, với điều kiện chi phí và mức độ phức tạp được cân nhắc rõ. Mục tiêu DOP gồm **tính đúng và khả năng hiểu**, không chỉ benchmark.

### 11.1. Khi nào không nên migration ngay?

- Map thật sự chứa tập field mở rộng do plugin/người dùng định nghĩa.
- Không có nguồn chứng cứ để gán unit/semantics cho dữ liệu lịch sử.
- Lỗi performance nằm chủ yếu ở network/DB; đổi layout JVM chưa có giả thuyết rõ.
- Ngữ nghĩa của một key đang tranh chấp giữa nhiều nhóm.
- Không thể chạy shadow hoặc rollback ở đường gây side effect.

Trong những trường hợp này, bước tốt hơn có thể là **viết schema và validation ở boundary**, thêm observability, sửa ownership và thu thập golden data trước khi thay representation.

## 12. Kiểm thử hợp đồng thay vì chỉ kiểm tra cast thành công

Để biết một adapter từ `Map` sang kiểu miền là đúng, phải kiểm thử **cả giá trị hợp lệ và cách từ chối giá trị sai**. Việc `ClassCastException` không còn xảy ra chỉ là bước đầu.

### 12.1. Ma trận lỗi đầu vào

| Nhóm | Input ví dụ | Kết quả cần kiểm tra |
| --- | --- | --- |
| Trường bắt buộc | Thiếu `invoiceId` hoặc `amountMinor` | Từ chối, có lý do; không mặc định. |
| Explicit null | `amountMinor = null` | Từ chối; không coi là 0. |
| Đúng số 0 | `amountMinor = 0` | Hợp lệ nếu domain cho phép hóa đơn 0 cent. |
| Sai kiểu | `amountMinor = "1250"` | Từ chối nếu schema V2 yêu cầu number. |
| Số thực | `amountMinor = 1250.5` hoặc `1250.0D` | Từ chối theo chính sách exact integral. |
| Decimal exact | `BigDecimal("1250.00")` | Chấp nhận nếu adapter cho phép giá trị nguyên chính xác. |
| Số quá lớn | `BigInteger` lớn hơn `Long.MAX_VALUE` | Từ chối, không wrap/truncate. |
| Số âm | `amountMinor = -1` | Từ chối theo domain ví dụ. |
| Đơn vị | `currencyCode = "EUR"` | Từ chối do ví dụ chỉ hỗ trợ USD. |
| Timestamp | Vắng, âm, hoặc thời gian tính bằng giây đặt nhầm ở field millis | Kiểm tra type/range và ngữ nghĩa; field millis sai đơn vị có thể cần nguồn dữ liệu khác để phát hiện. |
| Version | `schemaVersion = 1` hay 3 | Từ chối hoặc định tuyến adapter khác, không đoán. |
| Trường thừa | `debug = ...` | Từ chối theo **strict policy của ví dụ**. |
| Key sai kiểu | Key là `Integer` thay vì String | Từ chối tại boundary. |
| Key lặp trong JSON | Hai trường `amountMinor` cùng tên | Parser phải có chính sách; Map đã tạo không giữ được cả hai. |
| Labels mở rộng | Quá nhiều keys, key rỗng, value null hoặc oversized | Từ chối theo hợp đồng metadata. |
| Alias/mutation | Caller sửa nested list sau khi tạo snapshot | Typed snapshot không bị thay đổi nếu yêu cầu bất biến. |

### 12.2. JUnit Jupiter 5: các kiểm tra cơ bản

Đặt `MapContractDemoTest.java` trong cùng package với demo, với JUnit Jupiter 5 được cấu hình trong test source set:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MapContractDemoTest {
    static Map<String, Object> valid() {
        Map<String, Object> raw = new HashMap<>();
        raw.put("schemaVersion", 2);
        raw.put("invoiceId", "INV-001");
        raw.put("amountMinor", new BigDecimal("1250.00"));
        raw.put("currencyCode", "USD");
        raw.put("occurredAtEpochMillis", 1760000000000L);
        return raw;
    }

    @Test
    void acceptsExactIntegerAndKeepsDomainMeaning() {
        var event = MapContractDemo.decodeUnknown(valid());
        assertEquals("INV-001", event.invoiceId());
        assertEquals(1250L, event.amount().amountMinor());
        assertEquals(
            MapContractDemo.Currency.USD,
            event.amount().currency());
        assertEquals(
            Instant.ofEpochMilli(1760000000000L),
            event.occurredAt());
    }

    @Test
    void missingNullAndZeroRemainDistinct() {
        Map<String, Object> missing = valid();
        missing.remove("amountMinor");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(missing));

        Map<String, Object> explicitNull = valid();
        explicitNull.put("amountMinor", null);
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(explicitNull));

        Map<String, Object> zero = valid();
        zero.put("amountMinor", 0);
        assertEquals(0L, MapContractDemo
            .decodeUnknown(zero).amount().amountMinor());
    }

    @Test
    void rejectsFractionOverflowWrongCurrencyAndUnknownFields() {
        Map<String, Object> badFraction = valid();
        badFraction.put(
            "amountMinor", new BigDecimal("1250.01"));
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(badFraction));

        Map<String, Object> huge = valid();
        huge.put("amountMinor",
            new BigInteger("9223372036854775808"));
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(huge));

        Map<String, Object> wrongCurrency = valid();
        wrongCurrency.put("currencyCode", "EUR");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(wrongCurrency));

        Map<String, Object> extra = valid();
        extra.put("surprise", "new");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(extra));
    }

    @Test
    void rejectsFloatingNumbersAndNumericStrings() {
        Map<String, Object> floating = valid();
        floating.put("amountMinor", 1250.0D);
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(floating));

        Map<String, Object> numericString = valid();
        numericString.put("amountMinor", "1250");
        assertThrows(IllegalArgumentException.class,
            () -> MapContractDemo.decodeUnknown(numericString));
    }

    @Test
    void sourceMapMutationCannotRewriteAnAlreadyDecodedValue() {
        Map<String, Object> raw = valid();
        var decoded = MapContractDemo.decodeUnknown(raw);
        raw.put("amountMinor", 9999L);
        assertEquals(1250L, decoded.amount().amountMinor());
    }
}
```

Các test này dùng Java 17 và JUnit Jupiter 5, nhưng **không có nghĩa chúng đã được chạy khi tài liệu được soạn**. Khi đưa vào dự án, cần build và chạy test bằng công cụ đang dùng; test thêm cấu hình parser thực tế, serialization, persistence và concurrency nếu có.

### 12.3. Kiểm thử schema và consumer-driven contracts

Một adapter chính xác trong unit test vẫn có thể bị phá khi API được thay đổi:

```text
Producer V1 xuất amountUsd dạng String.
Producer V2 xuất amountMinor dạng integer + currencyCode.
Consumer cũ chỉ hiểu amountUsd.
Consumer mới decode cả V1 và V2 theo adapter riêng.
```

Hãy kiểm thử ma trận producer–consumer và fixture JSON thật. Với schema registry, biết “schema hợp lệ cấu trúc” chưa đủ để chứng minh **đơn vị tiền** hoặc **ý nghĩa trường** không đổi. Nếu converter không thể chuyển chính xác một trường cũ vì thiếu nguồn chứng cứ, phải có trạng thái unknown/quarantine hoặc quy trình sửa có audit, không đoán bằng default.

### 12.4. Property-based và metamorphic testing

Một số thuộc tính:

1. Với mọi `long cents >= 0` trong miền hỗ trợ, các biểu diễn `Long(cents)`, `BigInteger.valueOf(cents)` và `BigDecimal.valueOf(cents)` phải chuẩn hóa thành cùng `Money`.
2. Với `BigDecimal` có phần lẻ khác 0 hoặc nằm ngoài miền `long`, adapter không được trả một kết quả đã truncate.
3. Hai Map có cùng năm field/value nhưng thứ tự iteration khác phải chuẩn hóa thành `PaidInvoice` bằng nhau.
4. Sửa Map nguồn **sau** khi decode không làm thay đổi record đã tạo.
5. Nếu `labels` đã snapshot, sửa Map nguồn không làm đổi labels trong record.
6. Khi dữ liệu được pack thành SoA rồi unpack, từng `(id,amount,currency,time,presence)` phải tương đương, không chỉ tổng.

Property-based testing có thể dùng generator ngẫu nhiên có seed tái lập và shrink lỗi về input nhỏ. Hãy có các **golden examples** kiểm tra bằng tay để tránh việc oracle và implementation cùng mắc một lỗi ngữ nghĩa.

## 13. Bảo mật và vận hành: dữ liệu động không có nghĩa mọi khóa đều đáng tin

Khi Map được tạo từ input bên ngoài, cần quan tâm đến rủi ro không liên quan trực tiếp tới kiểu Java:

- **Field injection/over-posting:** người gửi thêm `isAdmin`, `settled` hoặc `internalStatus`; nếu copy toàn bộ Map vào domain/state và cho business logic dùng, có thể vượt quyền.
- **Trường trùng trong JSON:** decoder có thể chọn giá trị đầu/cuối hoặc từ chối; phải có chính sách minh bạch cho field nhạy cảm.
- **Quá nhiều field hoặc nested depth:** Map không giới hạn có thể gây áp lực CPU/heap; áp dụng giới hạn parser và validation.
- **Key có encoding/case khác nhau:** `amountMinor`, `AmountMinor` hoặc Unicode tương tự có thể tạo hai trường khác nhau.
- **Dữ liệu nhạy cảm trong log:** không log toàn bộ Map của khách hàng chỉ để debug lỗi cast. Ghi code lỗi, schema version và ID theo chính sách, ẩn danh/redact giá trị cần bảo vệ.
- **Không rõ chủ sở hữu schema:** nhiều đội thêm/đổi field không có version hoặc contract tests sẽ tạo schema drift lâu dài.

Việc **allowlist các field cốt lõi** khi decode và **giới hạn namespace metadata** có thể hữu ích. Tuy nhiên, chính sách reject unknown fields như demo có tradeoff với forward compatibility; phải chọn theo giao thức. Không bật “ignore mọi unknown field” nếu chúng có khả năng thay đổi semantics của dữ liệu đang được xử lý.

## 14. Những sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao có hại | Cách sửa |
| --- | --- | --- |
| Tưởng DOP đồng nghĩa dùng Map thay mọi class | Xóa schema khỏi type system, đẩy lỗi sang runtime | Typed immutable data + pure transforms vẫn là DOP. |
| Xem `Map<String,Object>` là “tự mô tả schema” | Object không nói field/đơn vị/nullable | Schema + validation + domain records. |
| Cast trực tiếp `(Long)map.get("amountMinor")` | Decoder có thể tạo Integer/BigDecimal | Exact conversion có validation. |
| Dùng `Number.longValue()` để tránh cast | Truncate decimal hoặc overflow | `longValueExact()` khi hợp đồng đòi số nguyên. |
| `getOrDefault(key, 0)` cho mọi field | Missing bị biến thành zero | Presence/nullable policy rõ. |
| Giữ tên `amount` khi đổi USD thành cent | Giá trị đúng kiểu nhưng sai đơn vị | Tên/kiểu ghi rõ đơn vị và version. |
| Chỉ kiểm tra `type` trong một vài handler | Biến thể mới có thể bị bỏ qua | Sealed variants + boundary unknown policy. |
| Sử dụng raw Map/unchecked cast | Không validate key/value ở runtime | Kiểm tra `Map<?,?>` tại boundary. |
| Map mutable chia sẻ qua nhiều service/luồng | Alias và race, khó biết nguồn thay đổi | Ownership rõ, defensive copy, snapshot/lock. |
| Tin `Map.copyOf` sẽ deep-freeze nested lists | Giá trị mutable vẫn thay đổi | Copy sâu hoặc immutable domain values. |
| Tạo Map mới cho hàng triệu row đồng dạng | Có thể tăng allocation/GC và pointer chasing | Đo typed records, primitive arrays, SoA theo workload. |
| Chuyển mọi Map thành dense array | Dữ liệu thưa và key động có thể lãng phí | Giữ Map khi nó là index/metadata phù hợp. |
| Thay Map bằng record rồi bỏ validation | Type field không bảo đảm domain/unit | Constructor và boundary checks. |
| Tối ưu cache bằng sort riêng một cột SoA | Identity bị lệch giữa các cột | Dùng permutation chung và test từng row. |
| Đo kernel SoA đã có dữ liệu mà bỏ pack | Báo tốc độ end-to-end quá lạc quan | Đo cả pack + compute + output. |
| Bỏ qua event/consumer lịch sử | Migration phá replay/tương thích | Versioned adapters và contract tests. |
| Dùng `Map` labels làm nguồn sự thật về thanh toán | Metadata tùy ý quyết định logic cốt lõi | Field miền có validation và owner. |
| Log raw Map khi gặp lỗi | Có thể lộ dữ liệu hoặc sinh log quá lớn | Log có chọn lọc, redaction và giới hạn. |

## 15. Quy tắc quyết định nhanh

Hãy dùng các câu hỏi dưới đây theo thứ tự:

1. **Tập tên field có ổn định và có ngữ nghĩa miền không?** Nếu có, ưu tiên `record`/value object hoặc DTO có schema, không dùng `Map<String,Object>` xuyên suốt.
2. **Tập khóa có thật sự mở và các value có cùng một kiểu/hợp đồng?** Nếu có, `Map<K,V>` có thể là biểu diễn tốt.
3. **Có nhiều loại sự kiện với cấu trúc khác nhau?** Dùng discriminator có validation; trong lõi, cân nhắc `sealed interface` và các variant records.
4. **Dữ liệu còn ở wire/parser boundary chưa đáng tin?** Có thể dùng `Map<?,?>` tạm thời, nhưng kiểm tra key/value, version và semantic contract trước khi vào lõi.
5. **Dữ liệu được duyệt hàng triệu lần theo một vài field?** Đo typed records so với primitive/SoA batch, tính cả conversion, cache và GC.
6. **Có nhu cầu tra cứu theo ID?** `Map<ID,TypedValue>` là hợp lệ; không cần biến `TypedValue` thành Map.
7. **Có cần bất biến/snapshot?** Xác định ownership và defensive copy, đặc biệt với nested collections và nhiều luồng.

Không có cấu trúc nào luôn tối ưu. **Mục tiêu là dữ liệu có hợp đồng rõ và một representation tương xứng với cách truy cập thực tế**.

## 16. Checklist rà soát codebase

```text
Các Map có đại diện record schema ổn định hay key/value động?
SERVICE/domain contract có field names, units, versions, nullable?
Map<String,Object> có đi qua quá nhiều tầng nghiệp vụ?
Có nơi nào cast Number bằng longValue()/intValue() không?
Có typo string key hoặc key đổi tên không cập nhật consumer?
Missing, explicit null và zero có được phân biệt đúng?
JSON decoder thực tế tạo Integer/Long/BigDecimal/Double nào?
Có xử lý overflow, fraction, invalid enum và unknown version?
Map có nested mutable List/Map/array được chia sẻ không?
Map.copyOf/record có thật sự bảo vệ ownership cần thiết?
Metadata động có giới hạn và bị cấm ghi đè system field không?
Index Map<ID,Value> có dùng key stable và generation nếu cần?
Có phân biệt Map index với bản ghi domain có schema?
Những đường xử lý nóng có profiler/GC/allocation evidence?
Nếu thay bằng SoA, các cột/validity có cùng permutation không?
Microbenchmark có tính packing và so cùng workload/semantics?
Có golden JSON/V1/V2 fixtures, schema contract tests và fuzz?
Unknown fields có policy rõ: reject, ignore hoặc preserve?
Parser có giới hạn depth/size và chính sách duplicate keys?
Có feature flag, shadow validation và rollback cho migration?
Khi production gặp sai field, log có redaction và metrics lý do?
```

## 17. Bài tập thực hành: loại bỏ Map dàn trải trong một luồng đơn hàng

Một dịch vụ nhận JSON sự kiện:

```json
{
  "schemaVersion": 2,
  "orderId": "ORD-100",
  "amountMinor": 2500,
  "currencyCode": "USD",
  "status": "PAID",
  "labels": {"channel": "app", "campaign": "spring"},
  "occurredAtEpochMillis": 1760000000000
}
```

Ứng dụng hiện xử lý bằng `Map<String,Object>` từ controller, qua pricing, fraud, reporting, cho đến publisher. Một số consumer đọc nhầm `amountMinor` là USD nguyên, bộ lọc fraud dùng `getOrDefault("amountMinor", 0)`, và một worker đôi khi chèn `labels["paid"] = "true"` để xác định trạng thái thanh toán.

### 17.1. Yêu cầu

1. Liệt kê những field nên đưa vào typed record và phần nào phù hợp để giữ dưới dạng `Map<String,String>`. Giải thích vì sao `labels["paid"]` không nên là nguồn sự thật cho trạng thái thanh toán.
2. Viết hợp đồng cho `amountMinor` (đơn vị, miền, null, overflow), `occurredAtEpochMillis` (đơn vị thời gian) và `status` (tập giá trị).
3. Đề xuất adapter nhận `Map<?,?>`, kiểm tra schema version và phân biệt missing/null/zero. Không dùng `(Long) get(...)` hoặc chuyển `BigDecimal` bằng `longValue()`.
4. Dùng Java 17 `record` cho `Order` và `Money`; mô tả constructor validation. Nếu hỗ trợ nhiều status/variant, dùng `enum` hoặc sealed hierarchy khi thích hợp.
5. Đặt chính sách unknown fields: fail-fast hay ignore/preserve? Thảo luận tradeoff giữa forward compatibility và rủi ro nhận nhầm field nhạy cảm.
6. Thiết kế `InvoiceMetadata` với `Map<String,String>` có giới hạn và defensive copy. Viết test caller sửa Map gốc mà record vẫn giữ nguyên.
7. Lập ma trận lỗi: thiếu amount, explicit null, 0 cent, số âm, BigDecimal có phần lẻ, số tràn, currency lạ, timestamp sai đơn vị, duplicate JSON key và status không biết.
8. Đề xuất một chiến lược migrate từng đường processing, có adapter typed, differential tests và shadow compute-only; không publish hai lần.
9. Nếu reporting đọc 5 triệu sự kiện mỗi ngày và chỉ cần `amountMinor`/`currencyCode`, lập phép đo so Map per row, typed record và SoA batch. Tính cả chi phí parse/pack, allocation và GC.
10. Mô tả trường hợp **không cần bỏ Map**: một tập nhãn tùy ý, index tra cứu theo orderId hoặc các cấu hình có schema động đã được validate.

### 17.2. Một hướng lời giải có thể kiểm chứng

Biểu diễn miền có thể là:

```java
import java.time.Instant;
import java.util.Map;

enum OrderStatus { NEW, PAID, CANCELLED, REFUNDED }

record Order(
    String orderId,
    long amountMinorUsd,
    OrderStatus status,
    Instant occurredAt,
    Map<String, String> labels
) {
    Order {
        if (orderId == null || orderId.isBlank() ||
            amountMinorUsd < 0 ||
            status == null ||
            occurredAt == null ||
            labels == null) {
            throw new IllegalArgumentException("Order không hợp lệ");
        }
        labels = Map.copyOf(labels);
    }
}
```

Mã này cho thấy các field cố định nên hiện diện trong kiểu, còn labels động vẫn dùng Map. Đây **chưa phải** hợp đồng sản phẩm hoàn chỉnh: phải thêm giới hạn key/labels, xác minh currency nếu không chỉ có USD, xử lý schema version và unknown status tại adapter, xác định chính sách refund/amount âm, và lập test cho semantic change. Tên `amountMinorUsd` nói rõ đơn vị **cent USD** trong ví dụ; không dùng cùng field này cho một order EUR.

Một kế hoạch thực dụng:

```text
1. Chụp golden inputs V2 và hành vi hiện tại (đúng + sai).
2. Dựng adapter strict với thông báo lỗi có reason code.
3. Tạo typed Order và chuyển chỉ một đường reporting.
4. So kết quả Map vs typed trên cùng input snapshot.
5. Đo end-to-end, allocation và độ trễ theo workload.
6. Rollout có flag và quan sát invalid/mismatch.
7. Mở rộng sang những đường khác, giữ labels và index Map.
```

**Kết luận:** Lỗi không phải ở bản thân `Map` mà ở việc **dùng Map dị kiểu để thay cho mọi hợp đồng dữ liệu**, khiến tên trường, kiểu, đơn vị, trạng thái thiếu, phiên bản và quyền sở hữu bị phân tán trong code. Trong Data-Oriented Programming, hãy dùng Map ở đúng vai trò dữ liệu động hoặc index, đưa phần schema ổn định thành record/value object đã validate, chuẩn hóa input tại boundary và giữ các hàm xử lý nhận kiểu rõ ràng. Sau khi bảo đảm tính đúng, mới chọn layout theo phép đo — Map, typed records, SoA, ECS, batch hay SIMD. Một thiết kế tốt không phải là thiết kế có ít class nhất, mà là thiết kế trong đó **người đọc, compiler, test và runtime cùng hiểu đúng dữ liệu đang có nghĩa gì**.
