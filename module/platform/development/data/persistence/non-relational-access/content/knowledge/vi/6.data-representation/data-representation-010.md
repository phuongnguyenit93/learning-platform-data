# Kiểm tra dữ liệu đầu vào và giữ bất biến trước khi gọi kho lưu trữ

## 1. Vì sao validation phải bắt đầu trước lời gọi NoSQL?

Trong một dịch vụ Java, dữ liệu từ HTTP request, hàng đợi, tác vụ định kỳ hoặc một dịch vụ khác có thể đi thẳng vào MongoDB, Redis, Cassandra hay Neo4j. Nếu chỉ kiểm tra xem driver có ghi được hay không, ứng dụng vẫn có thể lưu những dữ liệu **đúng kiểu kỹ thuật nhưng sai quy tắc nghiệp vụ**: số lượng đặt hàng âm, mã sản phẩm rỗng, đơn hàng chuyển từ `CANCELLED` về `PAID`, thời gian sự kiện sai múi giờ hoặc quan hệ đồ thị nối hai tenant khác nhau.

Chương **Biểu diễn dữ liệu** thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** khảo sát cách Java làm việc với NoSQL dạng document, key-value, wide-column và graph. Khi thiết kế đọc/ghi qua MongoDB, Redis, Cassandra, Neo4j, ta cần xử lý tính hợp lệ ngay từ ranh giới ứng dụng, **trước khi** tạo BSON document, Redis key/value, CQL bound statement hay Cypher parameters. Đồng thời, các quyết định liên quan đến dữ liệu đang thay đổi phải được thực thi lại bằng thao tác nguyên tử hoặc ràng buộc ở kho có thẩm quyền.

Mục tiêu sau bài học:

- Phân biệt **kiểm tra cấu trúc đầu vào**, **chuẩn hóa biểu diễn**, **bất biến nghiệp vụ** và **ràng buộc đồng thời của database**.
- Xây dựng luồng `request → validated command → domain operation → repository → driver` với lỗi rõ ràng và không ghi dữ liệu sai.
- Hiểu cách biểu diễn `null`, số, tiền, thời gian, ID, danh sách và dữ liệu không tin cậy trên bốn họ NoSQL.
- Sử dụng các primitive như MongoDB conditional update/unique index, Redis script nguyên tử, Cassandra conditional write và Neo4j constraints để bảo vệ bất biến trước race condition.
- Kiểm thử dữ liệu độc hại, sai kiểu, duplicate request, truy cập chéo tenant và các yêu cầu cạnh tranh.

> **Nguyên tắc cốt lõi:** Kiểm tra sớm để trả lỗi dễ hiểu và tránh gọi database vô ích; **kiểm tra sớm không thay thế bảo đảm nguyên tử và ràng buộc của kho lưu trữ** khi nhiều request cùng ghi.

## 2. Năm lớp trách nhiệm cần tách biệt

| Lớp | Câu hỏi chính | Ví dụ với lệnh giữ hàng |
|---|---|---|
| **Giải mã và kiểm tra cấu trúc** (shape/type) | Payload có đúng loại, đủ trường và trong giới hạn kích thước không? | `quantity` phải là số nguyên JSON; `sku` là chuỗi; body không quá giới hạn API |
| **Chuẩn hóa biểu diễn** (canonicalization) | Các giá trị tương đương có một cách biểu diễn nhất quán không? | `sku` theo định dạng đã công bố; thời gian UTC; mã tiền tệ in hoa nếu hợp đồng cho phép |
| **Kiểm tra giá trị và quan hệ trường** | Mỗi trường có hợp lệ và các trường có hợp nhau không? | `1 <= quantity <= 20`; `startAt < endAt`; không chấp nhận trường xung đột |
| **Bất biến nghiệp vụ và quyền** | Lệnh có được phép thực hiện trong trạng thái hiện tại không? | Tenant đã xác thực được phép đặt hàng; tồn kho không được âm; đơn không được chuyển trạng thái sai |
| **Ràng buộc khi ghi** | Nếu hai lệnh xảy ra cùng lúc, trạng thái có còn hợp lệ không? | Cập nhật tồn kho theo điều kiện `available >= quantity`; dùng khóa idempotency và unique constraint |

Các lớp phối hợp nhưng không thay thế nhau. Chẳng hạn, Bean Validation có thể từ chối `quantity = -2`, nhưng tại thời điểm ứng dụng đọc `available = 5`, một request khác có thể đã giữ 4 sản phẩm. Muốn bảo đảm không giữ quá tồn kho, thao tác giảm số lượng phải có **điều kiện nguyên tử tại nơi sở hữu tồn kho**.

~~~mermaid
flowchart TD
    I["HTTP / message / batch: dữ liệu không tin cậy"]
    D["Giải mã và giới hạn kích thước"]
    V["Validation: kiểu, khoảng, định dạng, quan hệ trường"]
    C["Chuẩn hóa theo hợp đồng API"]
    A["Authorization + domain command bất biến"]
    S["Kiểm tra quy tắc nghiệp vụ"]
    R["Repository: parameterized driver call"]
    G["Database: điều kiện ghi, uniqueness, transaction"]
    O["Kết quả: thành công hoặc lỗi đã ánh xạ"]
    I --> D --> V --> C --> A --> S --> R --> G --> O
    V -.->|"Sai dữ liệu"| O
    A -.->|"Không có quyền"| O
    G -.->|"Xung đột / duplicate / timeout"| O
~~~

**Cần lưu ý:** sơ đồ trên biểu diễn thứ tự kiểm tra logic. Các bước kiểm tra không nhất thiết gọi database lần lượt trước thao tác ghi. Với một bất biến phụ thuộc trạng thái mới nhất, nên mã hóa ngay vào bộ lọc cập nhật/transaction; một truy vấn “kiểm tra trước” tách rời chỉ có ý nghĩa phản hồi sớm hoặc hỗ trợ giao diện.

## 3. Xác định hợp đồng dữ liệu ngay tại ranh giới hệ thống

### 3.1. Không tin dữ liệu vì nó đã được deserialize

Jackson, JSON-B hoặc một framework có thể chuyển JSON thành Java object, nhưng quá trình deserialize chỉ kiểm tra được một phần về cú pháp và kiểu. Những vấn đề vẫn có thể xảy ra:

- Thiếu trường bắt buộc; kiểu wrapper `Integer` nhận `null`; dùng primitive `int` có thể che giấu thiếu dữ liệu bằng giá trị mặc định.
- Một số cấu hình chuyển chuỗi `"5"` thành số `5`, số thập phân sang số nguyên hoặc bỏ qua trường không biết. Đây là **coercion** phải được quyết định theo hợp đồng API, không mặc định là luôn đúng.
- Trường `role`, `tenantId`, `status` do client cung cấp được gán thẳng vào entity, tạo lỗ hổng **mass assignment**.
- JSON có mảng cực lớn, nesting quá sâu hoặc chuỗi quá dài, có thể tiêu tốn bộ nhớ trước khi business validation chạy.

Thiết lập giới hạn kích thước body, độ sâu và số phần tử ở tầng tiếp nhận; với JSON contract nghiêm ngặt, cấu hình hành vi với unknown properties, coercion và trường bắt buộc. Dùng DTO chuyên biệt cho từng thao tác, **không bind request trực tiếp vào entity/document của database**.

Ví dụ endpoint giữ hàng nhận:

~~~json
{
  "sku": "SKU-A123",
  "quantity": 3,
  "requestId": "de9f3c18-8421-4a21-99d5-bc4d196b708a"
}
~~~

`tenantId`, quyền đặt hàng và danh tính người gọi được lấy từ **ngữ cảnh xác thực phía server**, không lấy từ body do client tự khai. Tương tự, `createdAt`, `version` và trạng thái gốc thường do server kiểm soát.

### 3.2. Xác định cách xử lý thiếu, rỗng, null và giá trị mặc định

| Đầu vào | Ý nghĩa có thể khác nhau | Quy tắc nên công bố |
|---|---|---|
| Không có field | Client không gửi thông tin | Reject nếu bắt buộc; với PATCH có thể hiểu là “không thay đổi” |
| `null` | Chủ động xóa giá trị hoặc dữ liệu không có | Chỉ cho phép với field nullable; phân biệt null với omitted trong PATCH |
| `""` | Chuỗi rỗng | Có thể không hợp lệ cho ID, nhưng hợp lệ cho ghi chú cho phép rỗng |
| `0` | Giá trị số thật | Không tự thay thành default khi số 0 có ý nghĩa nghiệp vụ |
| `[]` | Danh sách rỗng | Có thể hợp lệ; khác với danh sách chưa gửi |
| Field bổ sung | Schema version mới hoặc lỗi client | Chọn reject, ignore có chủ đích hoặc hỗ trợ mở rộng có kiểm soát |

Ví dụ với cập nhật hồ sơ: `displayName` *không xuất hiện* có thể nghĩa là giữ nguyên, còn `displayName: null` có thể nghĩa là xóa. Dùng một DTO duy nhất với `String displayName` có thể khiến hai trường hợp đều thành `null`. Khi hợp đồng cần phân biệt, sử dụng kiểu hiện diện (presence wrapper), JSON Patch hoặc command riêng.

### 3.3. Chuẩn hóa phải có quy tắc và tránh thay đổi danh tính

Chuẩn hóa không phải “luôn trim và lowercase mọi chuỗi”. Hãy xác định rõ:

- **ID do server cấp:** thường không tự sửa vì có thể trỏ sang thực thể khác; reject khi sai định dạng.
- **Mã nghiệp vụ:** có thể yêu cầu chữ hoa hoặc dạng chuẩn; nếu chấp nhận biến thể thì canonicalize **trước khi** kiểm tra uniqueness.
- **Tên hiển thị:** Unicode hợp lệ; chỉ trim/normalize khi quy tắc sản phẩm cho phép, giữ nguyên ý nghĩa của văn bản người dùng.
- **Mật khẩu, token, chữ ký, idempotency key:** không tự ý trim/lowercase; giữ chính xác byte/chuỗi theo giao thức.
- **Email/tên miền:** không áp dụng quy tắc lowercase hoặc Unicode một cách tùy tiện cho toàn bộ giá trị; cần hợp đồng định danh rõ.

Nếu một ứng dụng cho phép `sku = " sku-a123 "` và chuẩn hóa thành `SKU-A123`, việc so sánh trùng phải dùng **cùng giá trị chuẩn ở tất cả các đường ghi**. Nếu dịch vụ A viết bản chuẩn, dịch vụ B lại giữ nguyên chuỗi, index unique có thể không ngăn hai thực thể tương đương theo nghiệp vụ.

## 4. Chọn kiểu biểu diễn phù hợp trước khi serialize

| Nhóm dữ liệu | Trong Java | Khi lưu NoSQL | Lỗi phổ biến cần tránh |
|---|---|---|---|
| Tiền/số cần chính xác thập phân | `BigDecimal` với scale và precision do nghiệp vụ xác định | MongoDB `Decimal128`; Cassandra `decimal`; biểu diễn chuỗi/số nguyên theo đơn vị nhỏ nhất ở Redis nếu được quy định; Neo4j có thể cần dạng số nguyên đơn vị nhỏ hoặc chuỗi có hợp đồng | Dùng `double` cho tiền, mất độ chính xác; convert không kiểm soát |
| Số lượng nguyên | `int`/`long` với ranh giới rõ | BSON `int32`/`int64`; CQL `int`/`bigint`; Redis integer string; Neo4j integer | Tràn số, âm hoặc giá trị vượt phạm vi nghiệp vụ |
| Thời điểm tuyệt đối | `Instant` hoặc epoch với đơn vị rõ | BSON Date, CQL timestamp, Redis ISO-8601/epoch theo hợp đồng, Neo4j temporal type | Trộn local time, timezone và timestamp; nhầm giây với mili giây |
| ID | `UUID` hoặc value object có định dạng cụ thể | BSON UUID/string, CQL uuid, Redis key, Neo4j property có constraint | Suy đoán ID từ kiểu hiển thị; cho phép key không hợp lệ |
| Trạng thái hữu hạn | Enum/domain type | Chuỗi hoặc mã số ổn định, có policy tương thích | Nhận trạng thái không được phép; thay mã enum phá dữ liệu cũ |
| Tập hợp | Collection có giới hạn số phần tử và kích thước | Document array, Redis Set/List, Cassandra collection hoặc quan hệ Neo4j theo mô hình | Mảng/collection tăng vô hạn, JSON quá lớn, truy vấn toàn bộ |
| Giá trị nhạy cảm | Loại chuyên biệt và quy tắc quyền | Mã hóa/giới hạn theo kho, kiểm soát log và projection | Ghi plain text ngoài hợp đồng, log toàn bộ input |

**MongoDB:** BSON phân biệt nhiều kiểu số và giá trị thời gian; cần kiểm soát mapping. Chẳng hạn `BigDecimal` không nên biến ngầm thành `double` khi ứng dụng cần số tiền chính xác. BSON Date có độ chính xác thời gian tính bằng mili giây; nếu nguồn có nano giây, phải chủ động quyết định cách làm tròn hoặc giữ metadata bổ sung.

**Redis:** key/value không cung cấp schema nghiệp vụ tự động cho đa số cách lưu. String `"001"`, `"1"` và `"true"` không thể được xem là tương đương nếu chưa có hợp đồng parser. Redis integer operation yêu cầu giá trị theo định dạng số nguyên phù hợp; nếu đã lưu JSON thì không thể gọi `INCR` trực tiếp lên chuỗi JSON.

**Cassandra:** CQL types là ranh giới kỹ thuật nhưng không kiểm tra được mọi invariant. Bảng sự kiện có thể nhận một timestamp hợp lệ về kiểu nhưng thuộc tương lai hàng chục năm. Partition key được tính từ thời gian phải có công thức nhất quán giữa writer và reader.

**Neo4j:** property, label và relationship mang ngữ nghĩa đồ thị. Kiểm tra endpoint của quan hệ có cùng tenant, hướng quan hệ, kiểu node và trạng thái trước khi tạo. Unique constraint kiểm soát danh tính; không tự thực hiện authorization hay mọi quy tắc đường đi trong graph.

## 5. Thiết kế DTO → command bất biến trong Java

Ta xây dựng API giữ hàng. Request chỉ mang dữ liệu từ client; command sau kiểm tra có đủ ngữ cảnh tin cậy để service/repository sử dụng. Ví dụ dùng Java 17 với `record`; mã minh họa các quy tắc riêng của hệ thống giả định.

~~~java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

// Payload từ JSON. Integer (thay vì int) giúp phát hiện thiếu/null.
record ReserveRequest(String sku, Integer quantity, String requestId) {}

// Giá trị đã qua validation, được tạo bởi server.
record ReserveCommand(
        String tenantId,
        String sku,
        int quantity,
        UUID requestId
) {
    ReserveCommand {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(requestId, "requestId");
        // Bảo vệ invariant ngay cả khi code khác tạo command trực tiếp.
        if (!tenantId.matches("TENANT-[A-Z0-9]{3,20}")
                || !sku.matches("SKU-[A-Z0-9]{3,16}")) {
            throw new IllegalArgumentException("invalid domain identity");
        }
        if (quantity < 1 || quantity > 20) {
            throw new IllegalArgumentException("quantity out of range");
        }
    }
}

final class ReserveValidator {
    private static final Pattern SKU =
            Pattern.compile("SKU-[A-Z0-9]{3,16}");
    private static final Pattern TENANT =
            Pattern.compile("TENANT-[A-Z0-9]{3,20}");

    private ReserveValidator() {}

    static ReserveCommand validate(
            ReserveRequest input,
            String authenticatedTenantId
    ) {
        if (input == null) {
            throw new IllegalArgumentException("body is required");
        }
        // Tenant lấy từ danh tính đã xác thực, KHÔNG lấy từ request body.
        if (authenticatedTenantId == null
                || !TENANT.matcher(authenticatedTenantId).matches()) {
            throw new IllegalArgumentException("invalid tenant context");
        }
        if (input.sku() == null || !SKU.matcher(input.sku()).matches()) {
            throw new IllegalArgumentException("invalid sku");
        }
        if (input.quantity() == null
                || input.quantity() < 1
                || input.quantity() > 20) {
            throw new IllegalArgumentException("quantity must be 1..20");
        }

        UUID requestId;
        try {
            requestId = UUID.fromString(
                    Objects.requireNonNull(input.requestId())
            );
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new IllegalArgumentException("invalid requestId", ex);
        }

        return new ReserveCommand(
                authenticatedTenantId,
                input.sku(),
                input.quantity(),
                requestId
        );
    }
}
~~~

Đặc điểm quan trọng:

1. **Validation hoàn tất trước khi gọi repository.** Nếu thiếu `sku` hoặc `quantity` không hợp lệ, không tạo database command.
2. **Giá trị do server quyết định được tách riêng.** Không có field `tenantId` trong `ReserveRequest`, vì client không có quyền tự đổi tenant của mình.
3. **`ReserveCommand` là giá trị bất biến theo API.** Constructor tiếp tục bảo vệ định dạng định danh và khoảng số lượng, kể cả khi code khác tạo command trực tiếp; repository có thể tin kiểu và phạm vi cơ bản, nhưng không được giả định trạng thái database vẫn như lúc validation.
4. **Dùng kiểu cụ thể:** `UUID` đã parse, `int` có ranh giới. Không truyền raw `Map<String,Object>` đến tận lớp driver rồi kiểm tra rải rác.
5. **Hợp đồng không tự chuẩn hóa ID.** Ví dụ chỉ cho phép `SKU-A123`; `sku-a123` bị từ chối. Nếu muốn chấp nhận chữ thường, phải xác lập một quy tắc chuẩn hóa thống nhất và áp dụng trước kiểm tra khác.

Ở API thực tế, dùng error object có mã lỗi/field thay vì trả nguyên stack trace. `IllegalArgumentException` trong ví dụ phục vụ giải thích; có thể thay bằng `ValidationException` chuyên biệt hoặc kết quả kiểu `Either/Result`. Không đưa thông tin nội bộ từ ngoại lệ driver vào response.

### 5.1. Kiểm tra cấu trúc nhiều trường

Với lệnh tạo đợt khuyến mại:

~~~text
promotion:
  startAt: 2026-11-29T00:00:00Z
  endAt:   2026-12-05T00:00:00Z
  discountPercent: 20
  status: DRAFT
~~~

Ràng buộc cục bộ gồm `startAt < endAt`, phần trăm giảm nằm trong khoảng nghiệp vụ và trạng thái tạo mới phải là `DRAFT`. Nhưng nếu có quy định **một sản phẩm không được có hai khuyến mại đang hiệu lực chồng thời gian**, việc query kiểm tra trước rồi insert sau dễ bị race. Cần mô hình sở hữu, transaction/lock/serialization thích hợp và xử lý xung đột ngay tại điểm commit. Không nên coi một Bean Validation custom query là bảo đảm tuyệt đối cho quy tắc chồng khoảng thời gian.

### 5.2. Giới hạn kích thước và số lượng

Kiểm tra cả **độ dài ký tự** lẫn **kích thước dữ liệu lưu/truyền**. Với Unicode, số lượng `char` trong Java, code point và byte UTF-8 là các đại lượng khác nhau. Giới hạn 200 ký tự giao diện không đồng nghĩa giới hạn 200 byte trên Redis key hoặc JSON payload.

Ví dụ chỉ khi hợp đồng yêu cầu **tối đa 256 byte UTF-8**:

~~~java
import java.nio.charset.StandardCharsets;

static void validateKey(String value) {
    if (value == null
            || value.isEmpty()
            || value.getBytes(StandardCharsets.UTF_8).length > 256) {
        throw new IllegalArgumentException("invalid key size");
    }
}
~~~

Nếu cần đếm code point hoặc giới hạn số phần tử mảng, hãy định nghĩa và kiểm tra riêng. Tránh cắt chuỗi theo byte một cách tùy tiện khiến UTF-8 hỏng hoặc làm thay đổi định danh. Giới hạn kích thước toàn request cần thực thi ngay ở lớp HTTP/message consumer để bảo vệ trước khi parser cấp phát bộ nhớ lớn.

## 6. Giữ bất biến khi có nhiều request cùng ghi: MongoDB

### 6.1. “Đã kiểm tra đủ tồn” vẫn có thể bán vượt tồn

Giả sử kho còn `available = 5`. Hai request mỗi request muốn giữ `4` sản phẩm:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as MongoDB inventory
    A->>DB: Đọc available = 5
    B->>DB: Đọc available = 5
    A->>A: 5 >= 4, hợp lệ
    B->>B: 5 >= 4, hợp lệ
    A->>DB: Trừ 4
    B->>DB: Trừ 4
    Note over DB: Nếu ghi thiếu điều kiện nguyên tử,<br/>bất biến available >= 0 có thể bị phá
~~~

Vì vậy, kiểm tra số lượng `1..20` là bước validation đầu vào; còn quy tắc `available >= quantity` phải được đặt vào điều kiện cập nhật tại MongoDB.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

public final class InventoryRepository {
    private final MongoCollection<Document> inventory;

    public InventoryRepository(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public boolean reserve(ReserveCommand cmd) {
        UpdateResult result = inventory.updateOne(
                and(eq("tenantId", cmd.tenantId()),
                    eq("sku", cmd.sku()),
                    gte("available", cmd.quantity())),
                inc("available", -cmd.quantity())
        );
        return result.getModifiedCount() == 1;
    }
}
~~~

Giả định collection đã có **unique index cho cặp `(tenantId, sku)`**, mỗi SKU có đúng một document kiểm soát tồn kho của tenant. `updateOne` trên một document với điều kiện và `$inc` là thao tác nguyên tử theo phạm vi document; hai request tranh chấp không thể cùng giảm từ giá trị đã không còn đủ điều kiện. Nếu `modifiedCount = 0`, ứng dụng cần xác định nên báo hết hàng, không tồn tại hoặc xung đột theo hợp đồng; một truy vấn phụ có thể hỗ trợ phân loại lỗi nhưng không được dùng làm điều kiện an toàn của lần ghi đã xảy ra.

**Điều chưa giải quyết:** Nếu cùng request được gửi lại sau timeout, lệnh có thể trừ hàng **lần thứ hai**. `requestId` trong `ReserveCommand` chưa được dùng trong ví dụ trên; nó chỉ có ý nghĩa idempotency khi hệ thống **lưu và kiểm tra bền vững**, với ràng buộc unique và quyết định nghiệp vụ trong một giao dịch/đơn vị nguyên tử thích hợp.

Một quy trình đầy đủ khi cần tránh trừ hai lần:

1. Dùng khóa nghiệp vụ `(tenantId, requestId)` và lưu dấu vết request; cùng ID nhưng payload khác phải được xem là xung đột.
2. Trong **một MongoDB transaction hỗ trợ đa document**, tạo record reservation/idempotency có unique index và giảm inventory có điều kiện; chỉ commit khi cả hai thành công.
3. Nếu điều kiện tồn kho không thỏa, không đánh dấu reservation thành công.
4. Khi nhận duplicate hoặc lỗi commit chưa rõ kết quả, tra cứu trạng thái record theo request ID, rồi trả lại kết quả đã xác nhận. Retry transaction theo loại lỗi được driver hỗ trợ, tránh lặp tác dụng phụ ngoài database trong callback.

Nếu chỉ cần ghi một document, có thể thiết kế chứa cả trạng thái idempotency cần thiết trong cùng document và cập nhật nguyên tử, nhưng phải cân nhắc kích thước/bộ nhớ của tập ID tăng trưởng. Không có một công thức áp dụng cho mọi mô hình dữ liệu.

### 6.2. Ràng buộc schema và chỉ mục tại database

MongoDB hỗ trợ collection validation bằng `$jsonSchema` và unique index. Ví dụ minh họa cho dữ liệu tồn kho:

~~~javascript
db.runCommand({
  collMod: "inventory",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "sku", "available"],
      properties: {
        tenantId: { bsonType: "string" },
        sku: { bsonType: "string" },
        available: { bsonType: ["int", "long"], minimum: 0 }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true }
);
~~~

Đây là ví dụ **cấu hình cho collection đang tồn tại**; triển khai thật cần kiểm tra/migrate dữ liệu cũ và chọn cách tạo collection/index an toàn. Database validation giúp ngăn writer khác ghi dữ liệu sai schema; unique index ngăn trùng cặp key. Nhưng cả hai không tự xử lý logic chuyển trạng thái đơn hàng, quyền truy cập hay duplicate command có nội dung khác.

### 6.3. Optimistic concurrency cho thay đổi trạng thái

Khi cập nhật trạng thái, nên mô hình hóa **chuyển trạng thái hợp lệ**, không để client tự gán bất kỳ chuỗi nào:

~~~javascript
db.orders.updateOne(
  {
    _id: "O-108",
    tenantId: "TENANT-ABC",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
~~~

Nếu không sửa được document nào, trạng thái/phiên bản có thể đã đổi hoặc đối tượng không tồn tại. Dựa trên kết quả đó, service trả lỗi xung đột hoặc thực hiện retry có chủ đích. Không “sửa cho đúng” bằng cách đọc lại rồi ghi đè trạng thái mới nếu chưa xác định transition hợp lệ.

## 7. Redis: kiểm tra key/value và đặt phép kiểm tra cạnh ghi

Redis thường chứa cache, bộ đếm, session hoặc trạng thái ngắn hạn. Vì key-value không mang schema nghiệp vụ rõ như DTO, writer phải thống nhất:

- **Namespace và phiên bản key**: ví dụ `rate:v1:{tenantId}:{userId}`; không ghép ID chưa kiểm tra khiến key không nhất quán hoặc chạm namespace khác.
- **Định dạng value**: số nguyên thập phân, JSON có version hay binary; parser phải biết giá trị nào được chấp nhận.
- **Giới hạn TTL/kích thước**: thời hạn hợp lệ, số phần tử cho phép, kích thước payload và cách xử lý key đã có kiểu khác.
- **Tính nhất quán**: cache có thể cũ; không đưa dữ liệu cache vào quyết định nghiệp vụ quan trọng nếu không có hợp đồng xác thực độ mới.

### 7.1. Lệnh kiểm tra rồi ghi tách rời tạo race

Ví dụ cần chặn người dùng vượt `10` lần gọi trong một cửa sổ thời gian. Mã giả:

~~~text
count = Redis.GET(key)
if count < 10:
    Redis.INCR(key)
    accept()
~~~

Hai request có thể cùng đọc `9` rồi cả hai tăng thành `11`. Validation đầu vào đã hợp lệ nhưng invariant “không quá 10” bị phá do **check–then–act**.

Một cách thực thi nguyên tử trên **một Redis server/key** là dùng Lua script (đây chỉ là một ví dụ về fixed window limiter, không phải cấu hình chống gian lận hoàn chỉnh):

~~~lua
-- KEYS[1]: key đã xây dựng từ ID có kiểm tra
-- ARGV[1]: limit dương, ARGV[2]: TTL tính theo giây, đều đã validate
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if (not limit) or (not ttl) or limit < 1 or ttl < 1 then
    return redis.error_reply("invalid arguments")
end

local current = tonumber(redis.call("GET", KEYS[1]) or "0")
if not current then
    return redis.error_reply("invalid stored counter")
end
if current >= limit then
    return 0
end

local updated = redis.call("INCR", KEYS[1])
if updated == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return 1
~~~

Lua script chạy tuần tự với những lệnh khác trên cùng Redis server, nên phần kiểm tra và tăng không bị một command khác xen vào. Tuy vậy:

- Lua atomicity ở **phạm vi thực thi Redis**, không tạo transaction chung với MongoDB hoặc hệ thống thanh toán.
- Script được viết riêng cho limiter đơn giản; khi counter có dữ liệu được ghi từ luồng khác hoặc TTL hết hạn giữa các thao tác ngoài script, phải có quy tắc vận hành thống nhất.
- Trong Redis Cluster, các thao tác script nhiều key phải tuân thủ giới hạn định tuyến hash slot.
- Rate limit là công cụ bảo vệ tải; nếu cần hạn mức tài chính hoặc tồn kho bền vững, phải đánh giá lại yêu cầu persistence/failover và nguồn gốc có thẩm quyền.

### 7.2. Kiểm tra serialization và stale cache

Giả sử cache lưu đơn hàng JSON:

~~~json
{
  "schemaVersion": 2,
  "orderId": "O-108",
  "status": "PAID",
  "version": 8
}
~~~

Khi đọc cache, ứng dụng nên kiểm tra `schemaVersion`, các trường tối thiểu và giá trị enum hợp lệ trước khi dùng. Nếu parse lỗi hoặc version không hỗ trợ, **coi là cache miss và nạp lại từ nguồn**; không “sửa đại” trường quan trọng rồi trả kết quả. Với dữ liệu dẫn xuất có thể cũ, quyết định quan trọng phải dựa vào nơi có thẩm quyền hoặc quy trình xác thực version phù hợp.

## 8. Cassandra: kiểu CQL, partition key và invariant theo phạm vi

### 8.1. Kiểm tra dữ liệu trước khi bind CQL

Với wide-column, thiết kế schema gắn chặt với truy vấn và khóa phân vùng. Ví dụ dữ liệu cảm biến:

~~~sql
CREATE TABLE measurements_by_device_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    measured_at timestamp,
    event_id uuid,
    value decimal,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        measured_at, event_id
    )
) WITH CLUSTERING ORDER BY (
    measured_at DESC, event_id DESC
);
~~~

Trước khi gọi Cassandra Java Driver, service cần xác minh:

1. `tenantId` lấy từ identity được xác thực và quyền đối với `deviceId` đã được kiểm tra.
2. `eventId` có cấu trúc và tính bất biến được quy định để retry không tạo một event mới.
3. `measuredAt` là thời điểm hợp lệ theo phạm vi thiết bị: không quá xa tương lai và không quá cũ so với retention, theo chính sách nghiệp vụ.
4. `bucketDay` phải **được tính** từ `measuredAt` theo UTC thống nhất; không nhận tùy ý từ client. Nếu chọn bucket dựa trên thời điểm nhận (ingest time) thì mọi reader/writer phải cùng hợp đồng đó.
5. `value` có range, scale, độ chính xác và đơn vị đo được kiểm soát; không nhận `NaN`/vô cực từ dữ liệu float đầu vào nếu đang lưu decimal.
6. `payload` (nếu có) có giới hạn dung lượng; không gom hàng triệu sự kiện vào một CQL collection không giới hạn.

Ví dụ Java dùng CqlSession và prepared statement:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class MeasurementRepository {
    private final CqlSession session;
    private final PreparedStatement insert;

    public MeasurementRepository(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO measurements_by_device_day " +
                "(tenant_id, device_id, bucket_day, measured_at, event_id, value) " +
                "VALUES (?, ?, ?, ?, ?, ?)"
        );
    }

    public void append(
            UUID tenantId,
            UUID deviceId,
            Instant measuredAt,
            UUID eventId,
            BigDecimal value
    ) {
        // Ví dụ: validation nghiệp vụ cần được gọi ở service trước method này.
        LocalDate bucketDay =
                measuredAt.atZone(ZoneOffset.UTC).toLocalDate();

        session.execute(insert.bind(
                tenantId, deviceId, bucketDay, measuredAt, eventId, value
        ));
    }
}
~~~

Prepared statement với bound values giúp tách câu CQL và giá trị, tránh ghép literal từ request vào query. **Prepared statement không tự xác thực quyền hay toàn bộ invariant**. Các tham số không được `null` nếu nằm trong primary key; cần kiểm tra trước để trả lỗi ứng dụng dễ hiểu. Quy tắc giữ thời gian/dữ liệu phải nhất quán khi nhiều client viết chung một bảng.

### 8.2. Conditional write/LWT và giới hạn của nó

Nếu muốn dùng event ID chống ghi trùng theo cùng primary key, Cassandra có thể dùng:

~~~sql
INSERT INTO measurements_by_device_day (
  tenant_id, device_id, bucket_day, measured_at, event_id, value
) VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` là conditional write dùng lightweight transaction (LWT) trong phạm vi key liên quan và có chi phí cao hơn ghi thường; phải kiểm tra cờ `[applied]` và xử lý khi không được áp dụng. Nó chỉ ngăn trùng **trong phạm vi primary key giống hệt**, không mặc nhiên bảo đảm `eventId` duy nhất trên mọi ngày, tenant, bảng hoặc phân vùng. Nếu producer có thể gửi cùng event ID với timestamp khác, cần một chiến lược định danh/deduplication khác.

Đừng cố áp dụng “check by SELECT rồi INSERT” để bảo đảm duy nhất khi nhiều writer cùng chạy: các SELECT độc lập có thể đều thấy chưa tồn tại. Với invariant xuyên nhiều partition, cần cân nhắc lại nơi sở hữu dữ liệu hoặc một cơ chế điều phối phù hợp.

## 9. Neo4j: invariant của node, quan hệ và tenant

NoSQL graph thêm một lớp ý nghĩa: dữ liệu có thể có đúng kiểu property nhưng **sai quan hệ**. Ví dụ người dùng tenant A được nối với nhóm bảo mật tenant B, hoặc một node `User` tự theo dõi chính mình trong khi nghiệp vụ cấm.

### 9.1. Chuẩn bị tham số và kiểm tra endpoint

Một thao tác tạo quan hệ theo tenant:

~~~cypher
MATCH (from:User {tenantId: $tenantId, userId: $fromId})
MATCH (to:User   {tenantId: $tenantId, userId: $toId})
WHERE from.userId <> to.userId
MERGE (from)-[:FOLLOWS]->(to)
~~~

Ở service, `tenantId` đến từ authentication context, còn `fromId`/`toId` phải được kiểm tra định dạng và quyền thao tác. Cypher dùng **parameterized query** cho giá trị; không ghép chuỗi ID trực tiếp vào query để tránh injection. Nếu client được phép chọn label/relationship type động thì cần một allowlist đóng và mã nguồn kiểm soát, vì nhiều thành phần cú pháp không thể thay bằng parameter như giá trị property.

`MERGE` giúp diễn đạt mong muốn tìm hoặc tạo quan hệ, nhưng **không phải giải pháp chung cho mọi race, tính duy nhất hay tất cả invariant nghiệp vụ**. Phải đánh giá constraints và mức tranh chấp trong graph thực tế.

### 9.2. Constraint chỉ bảo vệ phần có thể diễn đạt ở database

Ví dụ Neo4j Cypher 5:

~~~cypher
CREATE CONSTRAINT user_identity_unique IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;
~~~

Constraint ngăn hai node `User` có cùng cặp giá trị `(tenantId,userId)` khi các thuộc tính này hiện diện. Nếu cần bắt buộc thuộc tính luôn tồn tại, cần bổ sung kiểm tra ở ứng dụng và/hoặc ràng buộc property existence phù hợp với khả năng edition/version triển khai. Unique constraint **không tự kiểm tra** quyền của người gửi, hướng quan hệ hay cấm chu trình; những invariant đó cần được thiết kế ở tầng nghiệp vụ và transaction.

### 9.3. Không tạo dữ liệu nhạy cảm từ body

Ví dụ API có payload:

~~~json
{
  "userId": "U-123",
  "role": "ADMIN",
  "tenantId": "TENANT-OTHER"
}
~~~

Nếu endpoint chỉ được phép sửa tên hiển thị, ứng dụng phải bỏ hoặc từ chối `role`/`tenantId` theo contract; **không** dùng `SET u += $body` với toàn bộ map không kiểm soát. Hãy xây dựng map property cụ thể từ validated command để ngăn mass assignment và cập nhật quyền ngoài ý muốn.

## 10. Bất biến xuyên kho và giới hạn của pre-validation

Trong hệ dùng MongoDB, Redis, Cassandra và Neo4j cùng lúc, một đơn hàng có thể được ghi ở MongoDB, cache ở Redis, lưu projection theo khách ở Cassandra và tạo cạnh mua hàng ở Neo4j. Giả sử client gửi yêu cầu thanh toán:

1. Validate số tiền/đơn vị tiền tệ, order ID và ngữ cảnh tenant.
2. Kiểm tra tại nguồn gốc rằng đơn còn được thanh toán, sử dụng điều kiện ghi/transaction thích hợp.
3. Lưu trạng thái đã thanh toán và sự kiện outbox trong cùng đơn vị commit có thẩm quyền khi cần phát sự kiện chắc chắn.
4. Worker cập nhật Redis/Cassandra/Neo4j qua hành vi idempotent, có retry, checkpoint và đối soát.

Không thể dùng một lệnh `MongoClient` rồi mong Redis, Cassandra và Neo4j cùng rollback khi một đích lỗi. Các phép kiểm tra tại API cũng không thể biến một hệ cập nhật bất đồng bộ thành nhất quán tức thời.

| Loại bất biến | Ví dụ | Nơi/kiểu bảo vệ phù hợp |
|---|---|---|
| Định dạng, khoảng giá trị | `quantity 1..20`, SKU theo regex | API/DTO/domain constructor trước driver |
| Danh tính và phân quyền | Người dùng chỉ tạo đơn trong tenant mình | Authentication + authorization tại service và truy vấn có tenant scope |
| Duy nhất | Một SKU thuộc đúng một tenant; một request ID chỉ xử lý một lần | Unique index/constraint hoặc cơ chế điều phối có thẩm quyền |
| Trạng thái hợp lệ khi cạnh tranh | Chỉ chuyển `PENDING → PAID` nếu version đúng | Conditional update/transaction tại nguồn gốc |
| Phụ thuộc nhiều document | Ghi reservation và trừ tồn kho cùng thành công | Transaction nếu kho hỗ trợ và mô hình cho phép |
| Dữ liệu dẫn xuất cập nhật đúng | Một sự kiện không tăng doanh số hai lần | Consumer idempotent, version/checkpoint, đối soát với nguồn |
| Hành động xuyên nhiều hệ | Thanh toán, cập nhật cache và đồ thị | Nguồn có thẩm quyền + outbox/CDC/saga theo yêu cầu; giám sát hội tụ |

**Chú ý về TOCTOU (time-of-check to time-of-use):** giữa lúc kiểm tra và lúc sử dụng, dữ liệu có thể đổi. Vì vậy, với bất biến phụ thuộc trạng thái đang thay đổi, điều kiện bắt buộc phải gắn vào **thao tác thay đổi được commit**, không chỉ nằm trong một phương thức validate được gọi trước đó.

## 11. Xử lý lỗi để người gọi hiểu và không làm hỏng dữ liệu

Nên phân biệt **input lỗi**, **quy tắc nghiệp vụ bị từ chối** và **lỗi hạ tầng**:

| Tình huống | Ví dụ | Phản hồi/hành động tham khảo |
|---|---|---|
| Payload sai cấu trúc | JSON không hợp lệ, `quantity` là object | `400 Bad Request` với mã lỗi trường |
| Giá trị không hợp lệ | `quantity = -1`, thời gian kết thúc trước bắt đầu | `422 Unprocessable Content` hoặc `400` theo hợp đồng API |
| Thiếu quyền | Tenant khác hoặc scope không cho phép | `403` / `404` theo mô hình tiết lộ thông tin được chọn |
| Xung đột trạng thái | Version đã thay đổi, đơn không còn `PENDING` | `409 Conflict` hoặc mã lỗi domain phù hợp |
| Request trùng | `requestId` đã được xử lý với payload giống hệt | Trả kết quả đã lưu; nếu payload khác, trả xung đột |
| Uniqueness constraint violation | Hai writer tạo cùng business key | Chuyển sang lỗi xung đột rõ nghĩa; không lộ thông tin chi tiết DB |
| Timeout/không rõ commit | Ghi thành công nhưng response bị mất | Tra cứu theo idempotency key/nguồn gốc trước khi retry mù quáng |
| Database không sẵn sàng | Pool cạn, replica lỗi, partition không reachable | Retry có giới hạn/backoff và deadline; báo lỗi tạm thời phù hợp |

Các HTTP status trên là **gợi ý thiết kế**, không phải luật chung. Quan trọng là API công bố hợp đồng ổn định. Không ghi nguyên payload có token, mật khẩu, thông tin cá nhân hoặc secret vào log validation. Khi theo dõi lỗi, nên thống kê mã lỗi/field và correlation ID; giới hạn logging dữ liệu không tin cậy để tránh log injection và tràn log.

## 12. Kiểm thử theo tầng và theo tình huống cạnh tranh

### 12.1. Ma trận kiểm tra tối thiểu

| Ca kiểm thử | Dữ liệu / điều kiện | Kỳ vọng |
|---|---|---|
| Thiếu field | Không có `quantity` hoặc `sku` | Reject trước khi repository chạy |
| Sai kiểu | `quantity: "3"` trong API yêu cầu JSON number | Reject nếu hợp đồng cấm coercion |
| Ngoài biên | `quantity = 0`, `quantity = 21` | Reject; biên `1` và `20` được chấp nhận |
| ID sai định dạng | SKU ký tự lạ hoặc UUID không parse được | Reject có mã lỗi ổn định |
| Truy cập chéo tenant | Client cố truyền `tenantId` khác | Không chấp nhận quyền từ body; truy vấn bị scope theo tenant đã xác thực |
| Chuỗi quá lớn | `sku`/ghi chú vượt giới hạn byte/ký tự | Reject sớm, không tạo giá trị cache/document khổng lồ |
| Duplicate request | Hai lần cùng `requestId` | Không trừ tồn kho hai lần nếu hợp đồng idempotency đã được triển khai |
| Đồng thời thiếu tồn | Tồn 5, hai request mỗi request đặt 4 | Tối đa một request thành công |
| Đua phiên bản | Hai request đổi từ version 7 | Chỉ cập nhật hợp lệ, request còn lại nhận conflict |
| Lỗi Redis cache | Cache chứa schemaVersion không biết | Bỏ cache và đọc nguồn, nếu hợp đồng cho phép |
| Cassandra event trùng | Cùng eventId nhưng payload/timestamp khác | Theo quy tắc dedup, không mặc nhiên coi là cùng khóa nếu partition thay đổi |
| Neo4j quan hệ sai | Hai node khác tenant hoặc self-loop bị cấm | Không tạo cạnh |

### 12.2. Kiểm tra concurrency có ý nghĩa

Với inventory trong MongoDB, tạo dữ liệu thử nghiệm `available=5` và chạy đồng thời hai lệnh `reserve(quantity=4)` với ID request khác nhau. Kiểm tra **bất biến cuối cùng**: `available` không âm, chỉ một lệnh được commit, kết quả idempotency phản ánh đúng từng request. Chỉ chạy test đơn luồng sẽ bỏ lỡ lỗi check–then–act.

Với Redis limiter, chạy nhiều lệnh cùng key và kiểm tra số lần được chấp thuận không vượt limit trong một cửa sổ được định nghĩa rõ; đồng thời thử restart/failover nếu có yêu cầu độ bền. Với Cassandra, kiểm tra nhiều producer, bản ghi muộn và tính duy nhất trong phạm vi primary key; với Neo4j, thử hai request tạo cùng node/quan hệ, đo hiệu quả constraint và transaction.

Test cần chạy trên môi trường và phiên bản database phù hợp, không chỉ mock repository, vì mock không tái hiện được race và semantics của driver. Tuy nhiên, **unit test validator** vẫn rất hữu ích để bắt nhanh biên, null, ký tự lạ, overflow và các tổ hợp trường sai.

### 12.3. Câu hỏi khi review code

1. Mọi đường ghi (HTTP, consumer, job, admin tool) có đi qua cùng hợp đồng validation hoặc một mức bảo vệ tương đương không?
2. Giá trị nào lấy từ danh tính server và giá trị nào do client cung cấp? Có field nhạy cảm nào bind trực tiếp vào entity không?
3. Việc normalize có thể làm đổi danh tính, tạo collision hoặc phá chữ ký không?
4. Kiểu Java có bảo toàn số chính xác, timestamp và sự khác biệt null/omitted không?
5. Có đoạn mã nào `SELECT/GET → if → UPDATE/SET` để bảo vệ invariant giữa nhiều request không?
6. Index/constraint/transaction ở database có khớp với phạm vi business key và tenant không?
7. Duplicate, retry và timeout chưa rõ kết quả có làm thao tác được áp dụng hai lần không?
8. Dữ liệu cache/projection sai phiên bản được xử lý theo hợp đồng nào?
9. Payload quá lớn, mảng không giới hạn, key tăng vô hạn có bị chặn trước khi tạo áp lực lên database không?
10. Lỗi validation có rõ cho client và an toàn cho log không?

## 13. Bài tập thực hành

**Bài tập A — Số tiền trong đơn hàng.** Client gửi `{"price": 0.1, "currency": "VND"}`, server lưu giá trị bằng Java `double`. Vấn đề gì có thể xảy ra?

**Gợi ý:** `double` dùng dấu phẩy động nhị phân, không phù hợp tính tiền cần chính xác. Dùng kiểu/cách biểu diễn theo đơn vị tiền tệ được quy định (ví dụ số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` có scale phù hợp), kiểm tra giá trị không âm và giới hạn. Không tự cho rằng VND có cùng số chữ số thập phân với mọi tiền tệ.

**Bài tập B — Ghi đè trạng thái.** Hai request cùng nhận đơn `PENDING`; một yêu cầu hủy và một yêu cầu thanh toán. Cả hai đều validate thành công ở service trước khi cập nhật. Làm thế nào ngăn chuyển trạng thái sai?

**Gợi ý:** Đặt trạng thái mong đợi và `version` vào điều kiện cập nhật tại nguồn có thẩm quyền; thao tác không match trả xung đột, sau đó ứng dụng quyết định lộ trình nghiệp vụ tiếp theo.

**Bài tập C — Redis rate limit.** Hai request đều đọc bộ đếm `9` và muốn tăng lên tối đa `10`. Vì sao gọi `GET` rồi `INCR` chưa đủ?

**Gợi ý:** Race condition. Dùng thao tác nguyên tử phù hợp như Lua script/primitive thiết kế đúng; kiểm tra key, limit, TTL và định nghĩa hành vi khi Redis failover.

**Bài tập D — Cassandra duplicate.** Consumer nhận lại sự kiện cùng `eventId` nhưng tính `bucketDay` theo thời điểm nhận mới, khác ngày gốc. `IF NOT EXISTS` có chống được hai hàng không?

**Gợi ý:** Không nếu primary key khác do bucket khác. Cần chuẩn hóa cách chọn bucket, định danh sự kiện và/hoặc cơ chế dedup tại nơi có thẩm quyền.

**Bài tập E — Neo4j mass assignment.** API sửa tên người dùng nhưng service dùng `SET u += $requestBody`. Client thêm `role: "ADMIN"`. Cách sửa?

**Gợi ý:** DTO riêng cho sửa tên, chỉ chấp nhận field `displayName`, kiểm tra quyền, build map parameter rõ ràng và cập nhật property cho phép; không truyền map toàn bộ request vào graph.

## 14. Ghi nhớ

- **Validate trước driver** để từ chối dữ liệu sai kiểu, sai phạm vi, sai định dạng, thiếu quyền hoặc vượt giới hạn tài nguyên.
- **Tách DTO không tin cậy và domain command đã xác thực**; không nhận quyền, tenant, version hay trạng thái do server quản lý trực tiếp từ request body.
- **Bảo toàn biểu diễn** của số chính xác, thời gian, ID, null và enum trước khi chuyển sang BSON, Redis value, CQL hoặc Cypher.
- **Giữ invariant dưới concurrency tại nơi commit** bằng conditional update, unique constraint, transaction, LWT hoặc primitive nguyên tử thích hợp. Pre-validation một mình không chống được race.
- **Retry và idempotency là phần của tính đúng đắn**: timeout không chứng minh lần ghi chưa thành công; request lặp phải được xử lý theo khóa và kết quả bền vững nếu nghiệp vụ yêu cầu.
- **Cùng một quy tắc cho mọi đường ghi** và kiểm chứng bằng test biên, test cạnh tranh, kiểm thử schema evolution cùng giám sát lỗi thực tế.
