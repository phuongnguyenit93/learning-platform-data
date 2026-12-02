# Quy định chuyển đổi đối tượng và tuần tự hóa cho kho lưu trữ đích

Một custom `KeyValueAdapter` phải xác định rõ cách biểu diễn dữ liệu mà kho đích có thể lưu và trả về. Entity trong ứng dụng thường chứa kiểu miền như `Money`, `UUID`, `Instant`, enum hoặc object lồng nhau; backend có thể chỉ hỗ trợ chuỗi, số, byte array, hash hoặc một cấu trúc value riêng. Vì vậy cần thiết kế quy tắc **ánh xạ**, **chuyển đổi kiểu** và **tuần tự hóa** trước khi triển khai adapter.

Trong `SPRING_DATA_KEY_VALUE`, `KeyValueTemplate` cung cấp API thao tác chung, còn `KeyValueAdapter` kết nối tới backend. Adapter có thể lưu object trực tiếp, lưu từng thuộc tính dưới dạng field, hoặc mã hóa một representation thành JSON/binary. Không có một định dạng tuần tự hóa bắt buộc cho mọi adapter. Lựa chọn phải phù hợp với khả năng của kho đích, cách truy vấn, yêu cầu tương thích dữ liệu và vòng đời vận hành.

## 1. Phân biệt ánh xạ, chuyển đổi và tuần tự hóa

Ba khái niệm này liên quan nhưng giải quyết các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Metadata/ánh xạ entity | Entity có những thuộc tính nào? ID và keyspace nằm ở đâu? Thuộc tính nào được lưu? | `@Id`, `@KeySpace`, `@Transient`, persistent property metadata |
| Chuyển đổi kiểu | Giá trị miền được biểu diễn bằng kiểu mà tầng lưu trữ hiểu như thế nào? | `Money` thành `BigDecimal` hoặc chuỗi; `UUID` thành chuỗi |
| Tuần tự hóa | Một object/representation được mã hóa thành định dạng nào để lưu hoặc truyền? | Object thành JSON bytes, CBOR, BSON hoặc binary payload |

Metadata mô tả cấu trúc và ý nghĩa của entity. Converter thay đổi kiểu hoặc representation của một giá trị. Serializer mã hóa representation thành định dạng truyền/lưu trữ. Adapter sau đó dùng representation phù hợp với API của backend.

Ví dụ với entity `Customer`:

```text
Customer domain object
  id: UUID
  name: String
  balance: Money
  updatedAt: Instant
```

Một thiết kế có thể diễn ra như sau:

1. Metadata nhận diện entity, ID và keyspace `customers`.
2. Converter biểu diễn `Money` bằng một cấu trúc có `amount` và `currency`.
3. Serializer mã hóa cấu trúc thành JSON bytes.
4. Adapter ghi byte array vào key tương ứng trong backend.

Một adapter khác có thể ghi các field riêng vào hash và không cần serialize toàn entity. Với `MapKeyValueAdapter`, object có thể được giữ trực tiếp trong bộ nhớ nên không cần JSON hoặc byte array. Cần xác định rõ adapter đang dùng đường nào.

## 2. Chọn ranh giới chuyển đổi trong kiến trúc

Khi thiết kế adapter, hãy quyết định thành phần nào chịu trách nhiệm cho từng bước:

| Thành phần | Trách nhiệm nên có |
|---|---|
| Domain model | Biểu diễn quy tắc và kiểu dữ liệu của nghiệp vụ |
| Spring Data mapping metadata | Xác định entity, ID, keyspace và persistent properties |
| Mapping converter/custom conversions | Chuyển kiểu thuộc tính theo quy tắc mapping được đăng ký |
| Serializer/codec | Mã hóa và giải mã representation thành JSON, byte array hoặc định dạng khác |
| Custom `KeyValueAdapter` | Chuyển keyspace/key/value thành thao tác cụ thể trên backend |
| Backend | Lưu và trả dữ liệu theo primitive/structure mà backend hỗ trợ |

Không phải dự án nào cũng cần đủ các lớp riêng biệt. Nếu backend nhận object Java và adapter giữ object trực tiếp, serializer có thể không tồn tại. Nếu backend chỉ nhận bytes, adapter cần một codec hoặc một thành phần mapping/serialization được cấu hình rõ ràng.

Điều quan trọng là không vô tình áp dụng cùng một bước hai lần. Ví dụ, nếu converter đã biến `Money` thành chuỗi, serializer nên mã hóa representation đó theo hợp đồng đã chọn; không nên lại serialize chuỗi thành một JSON string có thêm lớp escape ngoài ý muốn.

## 3. Quyết định backend lưu object, field hay payload

Ba kiểu tổ chức phổ biến có đặc điểm khác nhau:

| Cách lưu | Representation | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Object trực tiếp | Object Java trong bộ nhớ hoặc backend hỗ trợ object | Đơn giản, không cần codec riêng trong một số trường hợp | Phụ thuộc kiểu runtime, có thể giữ tham chiếu mutable, khó chia sẻ giữa tiến trình |
| Field riêng | Hash/map/document với từng thuộc tính | Có thể truy vấn hoặc cập nhật từng field nếu backend hỗ trợ | Cần quy tắc tên field, chuyển đổi từng kiểu và xử lý cấu trúc lồng nhau |
| Payload JSON/binary | Một chuỗi hoặc byte array đại diện cho toàn object | Dễ truyền, lưu, backup và quản lý format theo phiên bản | Truy vấn field phụ thuộc backend; thay đổi schema cần tương thích/migration |

Ví dụ, nếu nghiệp vụ thường xuyên lọc theo `status` và sắp xếp theo `updatedAt`, lưu field riêng có thể phù hợp hơn nếu backend có index cho các field đó. Nếu dữ liệu chỉ được đọc/ghi nguyên khối theo ID, payload JSON hoặc binary có thể đơn giản hơn.

Hãy quyết định theo mẫu truy cập thực tế, không chỉ theo sự tiện lợi của thư viện serializer.

## 4. Quy tắc chuyển đổi các kiểu miền

Converter cần có quy tắc rõ ràng cho từng kiểu đặc biệt. Một số lựa chọn thường gặp:

| Kiểu miền | Representation gợi ý | Điểm cần chú ý |
|---|---|---|
| `UUID` | Chuỗi canonical hoặc 16 bytes | Dùng cùng một format khi ghi và đọc; không thay đổi cách viết giữa các phiên bản |
| `BigDecimal` | Chuỗi thập phân hoặc kiểu decimal chính xác của backend | Tránh chuyển qua `double` nếu cần giữ độ chính xác tiền tệ |
| `Money` | Object có `amount` và `currency` | Không chỉ lưu amount rồi làm mất đơn vị tiền tệ |
| `Instant` | Epoch milliseconds/microseconds hoặc ISO-8601 UTC | Thống nhất độ chính xác và múi giờ |
| `LocalDate` | ISO date `yyyy-MM-dd` hoặc kiểu date của backend | Không tự gắn múi giờ cho kiểu chỉ chứa ngày |
| Enum | Tên/code ổn định | Tránh lưu ordinal vì đổi thứ tự enum có thể làm dữ liệu cũ đổi ý nghĩa |
| Collection | Array/list hoặc cấu trúc riêng | Xác định thứ tự, phần tử trùng và cách biểu diễn rỗng |
| Object lồng nhau | Nested document hoặc các field có đường dẫn | Xác định cách xử lý field thiếu, null và thay đổi cấu trúc |

Converter ghi và đọc phải đối xứng về mặt ý nghĩa. Nếu `Money` được ghi thành amount cùng currency, chiều đọc phải khôi phục cả hai trường. Nếu dùng code enum, phải có bảng ánh xạ ổn định và xử lý code không còn tồn tại.

## 5. Ví dụ Spring Converter cho kiểu miền

Spring Data có thể sử dụng `Converter<S, T>` để chuyển kiểu. `@WritingConverter` và `@ReadingConverter` giúp chỉ rõ chiều ghi/đọc khi converter được đăng ký trong mapping conversion infrastructure.

Ví dụ `Money` được chuyển thành chuỗi có định dạng cố định:

```java
import java.math.BigDecimal;

public record Money(BigDecimal amount, String currency) {
}
```

Converter chiều ghi:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class MoneyToStringConverter implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.amount().toPlainString() + "|" + source.currency();
    }
}
```

Converter chiều đọc:

```java
import java.math.BigDecimal;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class StringToMoneyConverter implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        String[] parts = source.split("\\|", 2);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid money representation");
        }

        return new Money(new BigDecimal(parts[0]), parts[1]);
    }
}
```

Hai converter trên minh họa một format đơn giản. Trong ứng dụng thực tế, cần xác thực mã tiền tệ, giới hạn độ dài, quy tắc scale và lỗi dữ liệu. Dấu phân cách cũng phải được escape hoặc thay bằng representation có cấu trúc nếu giá trị có thể chứa ký tự đó.

**Khai báo converter chưa đồng nghĩa converter được tự động sử dụng.** Phải đăng ký chúng với `CustomConversions`/mapping conversion infrastructure mà `KeyValueTemplate` hoặc adapter thực sự dùng. Nếu custom adapter tự nhận entity rồi tự serialize bằng Jackson, các converter Spring Data sẽ không tự chạy trừ khi adapter chủ động gọi mapping converter đã cấu hình.

Tên lớp cấu hình và cách tạo `CustomConversions` có thể khác theo phiên bản Spring Data. Hãy dùng API của phiên bản trong dự án và kiểm tra adapter đang dùng có nhận cùng converter registry hay không.

## 6. Tuần tự hóa JSON bằng Jackson

Nếu backend nhận byte array, adapter có thể dùng serializer để mã hóa một storage document thành JSON bytes. Nên cân nhắc lưu một DTO dành cho persistence thay vì serialize trực tiếp domain aggregate.

Ví dụ storage document:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record CustomerDocument(
        int schemaVersion,
        String id,
        String name,
        BigDecimal balance,
        String currency,
        Instant updatedAt
) {
}
```

Codec Jackson:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public class CustomerDocumentCodec {

    private final ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();

    public byte[] encode(CustomerDocument document)
            throws JsonProcessingException {
        return mapper.writeValueAsBytes(document);
    }

    public CustomerDocument decode(byte[] payload)
            throws JsonProcessingException {
        return mapper.readValue(payload, CustomerDocument.class);
    }
}
```

`JavaTimeModule` hỗ trợ các kiểu ngày giờ Java như `Instant`. Cấu hình `ObjectMapper` hoàn tất trước khi dùng và không thay đổi module sau khi đã bắt đầu serialize/deserialize.

Codec trên dùng kiểu đích cố định `CustomerDocument`. Nếu một keyspace chứa nhiều loại entity, adapter cần một cơ chế xác định kiểu đích, ví dụ registry ánh xạ keyspace hoặc type alias ổn định. Không nên deserialize tùy ý theo tên class được lấy trực tiếp từ payload không đáng tin cậy.

## 7. Tích hợp codec vào custom adapter

Custom adapter cần chuyển keyspace và ID thành địa chỉ backend, rồi encode/decode value theo hợp đồng đã chọn. Đoạn mã sau là **mã giả minh họa ranh giới**, không phải chữ ký API hoàn chỉnh của một backend cụ thể:

```java
public Object get(Object id, String keyspace) {
    byte[] payload = targetStore.get(
            keyspace,
            keyCodec.encode(id)
    );

    if (payload == null) {
        return null;
    }

    StoredDocument stored = documentCodec.decode(payload);
    Class<?> targetType = typeRegistry.requireType(stored.typeAlias());

    return mappingConverter.read(targetType, stored.document());
}

public void put(Object value, Object id, String keyspace) {
    Object document = mappingConverter.write(value);
    StoredDocument stored = documentEnvelope.wrap(
            typeRegistry.aliasFor(value.getClass()),
            document
    );

    byte[] payload = documentCodec.encode(stored);
    targetStore.put(keyspace, keyCodec.encode(id), payload);
}
```

Trong ví dụ:

- `targetStore` đại diện cho API của backend.
- `keyCodec` chuẩn hóa ID thành dạng key mà backend chấp nhận.
- `mappingConverter` là thành phần ánh xạ object và storage representation nếu adapter được cấu hình dùng nó.
- `typeRegistry` dùng alias ổn định để xác định kiểu entity; không dựa vào tên class tùy ý trong payload.
- `documentCodec` thực hiện JSON/binary serialization.

Một custom adapter thực tế cần triển khai đầy đủ hợp đồng `KeyValueAdapter` của phiên bản Spring Data đang dùng. Đặc biệt, phải bảo đảm các phương thức ghi, đọc, lấy toàn bộ value, đếm và xóa sử dụng nhất quán cùng quy tắc keyspace/key/value.

## 8. Key encoding tách biệt với value serialization

Keyspace và ID tạo địa chỉ lưu trữ; value serializer chỉ mã hóa nội dung được lưu tại địa chỉ đó. Không nên trộn hai trách nhiệm này.

Ví dụ:

```text
keyspace = customers
id       = UUID("...")
backend key = "customers:<canonical-uuid>"
value        = JSON bytes của CustomerDocument
```

Quy tắc key cần ổn định:

- Cùng một ID phải tạo ra cùng representation khi ghi và đọc.
- Không bỏ mất keyspace nếu backend dùng chung một namespace vật lý cho nhiều entity.
- Nếu keyspace có tenant, phải xác thực tenant context và dùng cùng quy tắc ở mọi thao tác.
- Tránh ký tự phân cách không được escape nếu backend key được ghép từ nhiều phần.
- Đánh giá giới hạn độ dài key và quy tắc encoding của backend.

Thay đổi key encoding có thể làm ứng dụng không tìm thấy dữ liệu cũ dù value payload không đổi. Đây là một migration riêng với migration schema của JSON/document.

## 9. Quy tắc field, null và giá trị thiếu

Khi lưu object thành document hoặc hash, cần phân biệt ba trạng thái:

1. Field không xuất hiện.
2. Field xuất hiện với giá trị `null`.
3. Field xuất hiện với giá trị mặc định như `0`, `false` hoặc chuỗi rỗng.

Ba trạng thái này có thể mang ý nghĩa khác nhau. Ví dụ, field `discount` không có có thể biểu thị dữ liệu được tạo từ schema cũ; `discount = null` có thể biểu thị chưa xác định; `discount = 0` có thể biểu thị không giảm giá.

Hãy quy định rõ:

- Field nào bắt buộc và field nào có thể vắng mặt.
- Null có được lưu hay được bỏ qua.
- Giá trị mặc định được áp dụng khi đọc dữ liệu cũ như thế nào.
- Unknown field có bị bỏ qua, giữ lại hay gây lỗi.
- Collection rỗng khác collection không tồn tại như thế nào.

Nếu backend lưu từng field riêng, các quy tắc này phải được áp dụng trong mapping layer hoặc adapter. Nếu lưu JSON, serializer/deserializer cần được cấu hình và kiểm thử theo cùng quy ước.

## 10. Phiên bản schema và tương thích dữ liệu cũ

Định dạng lưu trữ tồn tại lâu hơn một lần triển khai ứng dụng. Khi đổi tên field, kiểu dữ liệu hoặc cấu trúc nested object, adapter cần đọc được dữ liệu đã ghi bằng phiên bản trước hoặc có migration.

Một document có thể mang phiên bản schema:

```json
{
  "schemaVersion": 2,
  "id": "C-100",
  "name": "Linh",
  "balance": "125000.00",
  "currency": "VND"
}
```

Khi đọc, ứng dụng kiểm tra `schemaVersion` và chuyển document cũ sang representation hiện tại:

```java
CustomerDocument migrate(StoredDocument stored) {
    return switch (stored.schemaVersion()) {
        case 1 -> migrateV1ToV2(stored);
        case 2 -> readV2(stored);
        default -> throw new UnsupportedSchemaVersionException(
                stored.schemaVersion()
        );
    };
}
```

`StoredDocument`, `migrateV1ToV2`, `readV2` và `UnsupportedSchemaVersionException` là các kiểu/hàm do ứng dụng định nghĩa để minh họa chiến lược. Với dữ liệu quan trọng, nên có test fixture của từng schema cũ và quy trình migration có thể chạy lại an toàn.

Các chiến lược phổ biến:

- **Backward-compatible reader:** code mới đọc được format cũ và mới.
- **Expand and contract:** thêm field mới, đọc cả hai format, chuyển dữ liệu, rồi mới bỏ field cũ.
- **Batch migration:** đọc từng phần, chuyển đổi và ghi lại theo checkpoint.
- **Versioned keyspace:** ghi dữ liệu mới vào namespace mới rồi chuyển luồng đọc sau khi xác minh.

Không nên chỉ đổi DTO rồi giả định mọi payload đã lưu sẽ tự thay đổi theo schema mới.

## 11. Định dạng enum, số và thời gian cần ổn định

Một số lựa chọn representation có thể làm dữ liệu cũ mất ý nghĩa nếu không được quy định:

- **Enum:** lưu tên hoặc code ổn định như `ACTIVE`, không lưu ordinal `0`, `1`, `2` nếu thứ tự khai báo enum có thể thay đổi.
- **Tiền tệ:** lưu amount bằng decimal chính xác và currency riêng; tránh chuyển qua floating-point nếu cần độ chính xác.
- **Thời gian:** thống nhất UTC và độ chính xác. Nếu backend lưu epoch, xác định milliseconds hay microseconds; nếu lưu chuỗi, dùng format có timezone rõ ràng.
- **Boolean:** không chuyển tùy tiện giữa `true/false`, `1/0` và chuỗi.
- **Binary:** ghi rõ encoding, độ dài và version của payload.
- **Collection:** quy định list có giữ thứ tự không, set có loại trùng không, map có chuẩn hóa key không.

Converter đọc cần xử lý dữ liệu cũ hoặc dữ liệu sai format bằng lỗi có ngữ cảnh, thay vì âm thầm trả giá trị mặc định có thể làm sai nghiệp vụ.

## 12. An toàn khi giải mã dữ liệu

Serializer là ranh giới nhận dữ liệu từ backend. Nếu dữ liệu có thể bị sửa bởi tiến trình khác, import ngoài hoặc người dùng có quyền ghi, cần coi payload là input không đáng tin cậy.

Các nguyên tắc quan trọng:

- Chỉ giải mã về những kiểu đã biết hoặc được whitelist qua type registry.
- Tránh bật polymorphic default typing rộng cho payload không đáng tin cậy.
- Không dùng Java native deserialization cho dữ liệu không tin cậy.
- Giới hạn kích thước payload, độ sâu object và kích thước collection để tránh tiêu thụ tài nguyên quá mức.
- Xác thực schema version, field bắt buộc, enum code và phạm vi số trước khi tạo domain object.
- Không ghi secret, token hoặc dữ liệu nhạy cảm vào payload nếu backend/log/backup không có kiểm soát tương ứng.
- Nếu cần mã hóa, quản lý key mã hóa và version key riêng với schema version; có kế hoạch rotate key.

Mã hóa không thay thế validation. Một payload được giải mã thành công vẫn có thể chứa dữ liệu không hợp lệ về nghiệp vụ.

## 13. Xử lý lỗi conversion và serialization

Lỗi có thể phát sinh ở nhiều bước:

| Bước | Ví dụ lỗi | Hướng xử lý |
|---|---|---|
| Key encoding | ID null hoặc không biểu diễn được | Kiểm tra ID trước khi gọi backend |
| Mapping/conversion | Không có converter cho kiểu miền | Đăng ký converter đúng chiều và kiểm thử round-trip |
| Serialization | JSON không hợp lệ, kiểu không được hỗ trợ, payload quá lớn | Kiểm tra codec, schema và giới hạn payload |
| Deserialization | Field thiếu, type alias không biết, schema version lạ | Dùng migration hoặc báo lỗi dữ liệu có ngữ cảnh |
| Backend write/read | Timeout, từ chối kiểu value hoặc lỗi kết nối | Xử lý exception theo translator và chính sách backend |

Không nên bắt mọi exception rồi trả `null`. `null` thường mang nghĩa không tìm thấy value; nếu deserialize thất bại mà trả `null`, ứng dụng sẽ nhầm dữ liệu hỏng với dữ liệu không tồn tại.

Khi bọc lỗi, giữ exception gốc làm cause và thêm thông tin thao tác, keyspace cùng schema version nếu phù hợp. Tránh đưa toàn bộ payload có thể chứa dữ liệu nhạy cảm vào message hoặc log.

## 14. Kiểm thử quy tắc lưu và đọc

Một adapter cần kiểm thử cả representation và hành vi round-trip. Các nhóm kiểm thử nên có:

1. **Round-trip:** encode rồi decode trả lại giá trị tương đương về mặt domain.
2. **Precision:** `BigDecimal`, tiền tệ và thời gian không mất độ chính xác.
3. **Null/missing/default:** phân biệt field thiếu, null và giá trị mặc định.
4. **Enum compatibility:** code enum cũ vẫn đọc đúng sau khi thêm hoặc đổi tên enum.
5. **Nested objects/collections:** cấu trúc lồng nhau và thứ tự collection được bảo toàn theo hợp đồng.
6. **Schema compatibility:** payload của các phiên bản cũ được đọc hoặc migration đúng.
7. **Unknown type/version:** dữ liệu không nhận diện được bị từ chối có kiểm soát.
8. **Malformed payload:** JSON/binary hỏng không bị biến thành kết quả “không tìm thấy”.
9. **Key stability:** cùng keyspace/ID luôn tạo cùng backend key.
10. **Adapter integration:** put/get/delete/count sử dụng cùng quy tắc mapping và codec trên backend thực tế.

Nên giữ một số payload mẫu đã phát hành như golden fixtures. Khi thay serializer hoặc converter, chạy lại các fixture này để phát hiện thay đổi format ngoài ý muốn.

## 15. Ghi nhớ

- Metadata mô tả entity, ID và keyspace; converter thay đổi kiểu/representation; serializer mã hóa representation thành JSON hoặc binary.
- `KeyValueAdapter` quyết định cách đưa value vào backend. Không có quy tắc rằng mọi adapter đều phải serialize JSON.
- Converter Spring Data chỉ được dùng khi mapping infrastructure/adapter thực sự đăng ký và gọi chúng; custom adapter tự serialize object sẽ không tự động áp dụng converter.
- Chọn lưu object, field riêng hay payload theo mẫu truy vấn, khả năng backend và yêu cầu tương thích dữ liệu.
- Giữ riêng key encoding và value serialization; thay đổi một trong hai có thể cần migration riêng.
- Quy định rõ null, field thiếu, enum, decimal, thời gian, collection và schema version.
- Dữ liệu đã lưu cần tương thích qua nhiều phiên bản ứng dụng; dùng versioning, reader tương thích hoặc migration có checkpoint.
- Giải mã dữ liệu không tin cậy bằng type registry/whitelist, giới hạn payload và validation; tránh polymorphic deserialization rộng.
- Kiểm thử round-trip, dữ liệu cũ, lỗi payload và integration với backend đích trước khi dựa vào adapter trong production.

