# Trường tùy chọn, dữ liệu nhiều phiên bản và khả năng đọc tương thích

## 1. Bài toán thực tế: một ứng dụng phải đọc những bản ghi không giống nhau

Trong hệ thống **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các kho NoSQL như MongoDB, Redis, Cassandra và Neo4j. Các kho này cho phép cách tổ chức dữ liệu khác nhau: document có thể khác tập thuộc tính, giá trị Redis có thể được tuần tự hóa thành JSON, bảng Cassandra có thể bổ sung cột, còn node Neo4j có thể có hoặc không có thuộc tính. Tuy nhiên, **khả năng lưu dữ liệu linh hoạt không tự động tạo ra khả năng đọc dữ liệu tương thích**.

Giả sử phiên bản đầu của dịch vụ khách hàng lưu:

```json
{
  "_id": "customer-17",
  "fullName": "Nguyễn An",
  "phone": "0900000017"
}
```

Sau một lần nâng cấp, dữ liệu mới được ghi theo cấu trúc:

```json
{
  "_id": "customer-18",
  "schemaVersion": 2,
  "displayName": "Nguyễn Bình",
  "nickname": null,
  "marketingConsent": false,
  "phone": "0900000018"
}
```

Hai document cùng tồn tại vì dữ liệu cũ chưa được chuyển đổi, hoặc vì một phiên bản cũ của ứng dụng vẫn đang ghi. Nếu Java chỉ đọc trường `displayName`, bản ghi cũ có thể mất tên; nếu mặc định `marketingConsent = true` khi vắng mặt, hệ thống có thể thực hiện hành vi không được người dùng cho phép.

Bài học thuộc chương **Mô hình truy cập** tập trung trả lời:

1. Phân biệt **không có trường**, **trường có giá trị `null`**, **trường có giá trị rỗng** và **trường có giá trị thực** như thế nào?
2. Làm sao đọc được nhiều phiên bản dữ liệu mà vẫn trả về một mô hình Java rõ ràng?
3. Những thay đổi nào tương thích và cách nâng cấp dần khi ứng dụng, cache, chỉ mục và database chưa đồng bộ?
4. Các mô hình document, key-value, wide-column và graph có khác nhau gì trong việc biểu diễn trường tùy chọn?

## 2. Trường tùy chọn không chỉ là một giá trị `null`

Với một thuộc tính `nickname`, tối thiểu cần phân biệt:

| Trạng thái dữ liệu | Ví dụ JSON | Ý nghĩa khả dĩ |
|---|---|---|
| **Missing / absent** | `{"id":"c1"}` | Chưa từng được ghi, không có trong schema cũ, hoặc chưa biết |
| **Explicit null** | `{"id":"c1","nickname":null}` | Đã ghi nhận việc không có biệt danh, hoặc yêu cầu xóa tùy hợp đồng |
| **Giá trị rỗng** | `{"id":"c1","nickname":""}` | Có trường dạng chuỗi nhưng chứa chuỗi rỗng |
| **Có giá trị** | `{"id":"c1","nickname":"An"}` | Giá trị cụ thể |

Ba trạng thái đầu **không mặc nhiên giống nhau**. Có API xem `null` và missing như nhau, nhưng một API cập nhật từng phần thường phải phân biệt chúng.

Ví dụ, hợp đồng của `PATCH /customers/c1` có thể quy định:

```json
{}
```

Nghĩa là *không chỉnh sửa biệt danh*.

```json
{"nickname": null}
```

Nghĩa là *xóa biệt danh đang có*.

```json
{"nickname": "An"}
```

Nghĩa là *đặt biệt danh mới*.

Đó là **ngữ nghĩa API**; khi lưu vào MongoDB, ứng dụng có thể chọn `$unset` (làm trường biến mất) hoặc `$set` thành BSON `null`. Nếu cần lưu việc người dùng đã chủ động xóa, một trường trạng thái hoặc lịch sử thay đổi riêng có thể cần thiết.

Đặc biệt không làm mất các giá trị hợp lệ sau:

- `false`: người dùng *không đồng ý*, khác với *chưa được hỏi*.
- `0`: số lượng bằng không, khác với *chưa có số liệu*.
- `[]`: danh sách đã được ghi nhưng rỗng, khác với *chưa tải/chưa lưu*.
- `""`: chuỗi rỗng, có thể không hợp lệ với tên nhưng lại hợp lệ với trường khác.

**Quy tắc:** trước khi tạo default hoặc chuyển đổi kiểu, phải xác định ý nghĩa của từng trạng thái với nghiệp vụ. Không tự động dùng giá trị mặc định dễ chịu chỉ để tránh lỗi giải tuần tự hóa.

## 3. Vì sao dữ liệu tồn tại nhiều phiên bản?

Các nguồn gây ra nhiều hình dạng dữ liệu:

- Ứng dụng nâng cấp từ `fullName` sang `displayName` nhưng document cũ chưa được cập nhật.
- Một phiên bản bổ sung `marketingConsent`; các bản ghi trước đó không có trường này.
- Nhiều instance triển khai rolling deployment: instance cũ và mới tạm thời cùng đọc/ghi.
- Dữ liệu được nhập từ nguồn khác, snapshot/backup cũ được khôi phục, hoặc cache giữ bản sao có schema cũ.
- Một hệ thống phát sự kiện; consumer xử lý lại thông điệp được tạo từ phiên bản trước.

Cần phân biệt ba khái niệm thường đều có chữ “version”:

| Thuộc tính | Câu hỏi nó giải quyết | Ví dụ |
|---|---|---|
| **`schemaVersion`** | Bản ghi tuân theo cấu trúc nào? | `1` dùng `fullName`; `2` dùng `displayName` |
| **`revision` hoặc `etag`** | Bản ghi đã bị cập nhật kể từ lần đọc chưa? | `revision: 12` dùng cho optimistic locking |
| **Phiên bản API/sự kiện** | Bên gọi và bên nhận dùng hợp đồng trao đổi nào? | `/api/v2` hoặc `CustomerUpdatedV2` |

Không dùng `schemaVersion` thay cho số revision. Hai bản ghi cùng schema v2 có thể có revision lần lượt 3 và 100. Ngược lại, một bản ghi sau khi di trú sang schema v2 có thể vẫn giữ nguyên giá trị nghiệp vụ.

### 3.1. Các dạng thay đổi schema

| Thay đổi | Minh họa | Nguy cơ tương thích |
|---|---|---|
| Thêm trường tùy chọn | Thêm `nickname` | Reader cũ cần bỏ qua trường chưa biết; reader mới cần xử lý missing |
| Thêm trường bắt buộc | Thêm `countryCode` bắt buộc | Dữ liệu cũ thiếu giá trị; phải có quy tắc suy ra hoặc backfill hợp lệ |
| Đổi tên | `fullName` → `displayName` | Reader cũ không nhận tên mới; reader mới không nhận tên cũ |
| Đổi kiểu | `phone` chuỗi → danh sách số điện thoại | Deserializer và logic cũ có thể lỗi |
| Đổi ý nghĩa | `status="ACTIVE"` đổi ngữ nghĩa | Dù không đổi kiểu, kết quả nghiệp vụ có thể sai |
| Xóa trường | Bỏ `phone` | Consumer cũ còn phụ thuộc trường sẽ bị lỗi |
| Đổi cấu trúc lồng | `phone` → `contacts.phone` | Cần adapter đọc hai cấu trúc và viết lại truy vấn/index |

Thêm trường thường dễ hơn đổi tên hoặc đổi kiểu, **nhưng chỉ tương thích nếu reader chịu được trường mới và writer/validator không giả định mọi bản ghi đều có trường đó**.

## 4. Hợp đồng đọc tương thích: đọc dữ liệu cũ thành mô hình hiện tại

Thiết kế một **canonical read model** thống nhất để phần còn lại của ứng dụng Java không phải biết hết các phiên bản lưu trữ.

```mermaid
flowchart LR
    A[Document v1] --> C[Version-aware reader]
    B[Document v2] --> C
    C --> D[Validate and normalize]
    D --> E[CustomerView hiện tại]
    E --> F[Service / API / nghiệp vụ]
```

Một hợp đồng rõ ràng cho ví dụ:

- `schemaVersion` **vắng mặt** được hiểu là **v1**, *chỉ vì ta biết dữ liệu cũ của hệ thống từng được ghi theo quy tắc đó*.
- v1 lấy tên từ `fullName`; v2 lấy tên từ `displayName`.
- `nickname` có thể missing, null hoặc chuỗi; không gộp các trạng thái trước khi tầng nghiệp vụ quyết định.
- `marketingConsent` vắng mặt nghĩa là **UNKNOWN**; `false` là **DENIED**, `true` là **GRANTED**. Hành vi an toàn khi UNKNOWN là không gửi marketing, nhưng vẫn ghi nhận UNKNOWN riêng để có thể hỏi lại.
- Trường bắt buộc sai kiểu hoặc schema version chưa được hỗ trợ phải được ghi nhận như lỗi dữ liệu; không lặng lẽ chuyển về chuỗi rỗng.

### 4.1. Java: biểu diễn đủ ba trạng thái của trường tùy chọn

`java.util.Optional<T>` phù hợp để diễn tả có/không có giá trị trong nhiều hàm đọc, nhưng `Optional.ofNullable(value)` gộp *missing* và *null* thành `Optional.empty()`. Với cập nhật từng phần hoặc dữ liệu cần phân biệt ba trạng thái, có thể tạo kiểu tường minh (Java 17+):

```java
sealed interface OptionalText
        permits Missing, ExplicitNull, TextValue {}

record Missing() implements OptionalText {}
record ExplicitNull() implements OptionalText {}
record TextValue(String value) implements OptionalText {}

final class OptionalTextReader {
    static OptionalText read(
            org.bson.Document document, String field) {
        if (!document.containsKey(field)) {
            return new Missing();
        }

        Object value = document.get(field);
        if (value == null) {
            return new ExplicitNull();
        }
        if (value instanceof String text) {
            return new TextValue(text);
        }
        throw new IllegalArgumentException(
            "Sai kiểu dữ liệu ở trường " + field);
    }
}
```

Cách kiểm tra `containsKey` trước `get` rất quan trọng: `Map.get` hoặc `Document.get` có thể trả về `null` cho cả trường thiếu và trường có giá trị null.

### 4.2. Java: chuyển v1 và v2 sang một `CustomerView`

Ví dụ dưới đây giả định `_id` và `schemaVersion` được ghi dưới dạng String/Int32 tương ứng; thực tế phải hiệu chỉnh nếu hệ thống dùng BSON `ObjectId` hoặc định dạng số khác.

```java
import org.bson.Document;

enum ConsentState {
    UNKNOWN, GRANTED, DENIED
}

record CustomerView(
    String id,
    String displayName,
    OptionalText nickname,
    ConsentState marketingConsent
) {}

final class CustomerReader {
    static CustomerView read(Document source) {
        int version = readVersion(source);

        String name = switch (version) {
            case 1 -> requireText(source, "fullName");
            case 2 -> requireText(source, "displayName");
            default -> throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + version);
        };

        return new CustomerView(
            requireText(source, "_id"),
            name,
            OptionalTextReader.read(source, "nickname"),
            readConsent(source)
        );
    }

    private static int readVersion(Document document) {
        if (!document.containsKey("schemaVersion")) {
            return 1; // Chỉ hợp lệ với dữ liệu legacy đã được xác minh.
        }
        Object value = document.get("schemaVersion");
        if (value instanceof Integer version) {
            return version;
        }
        throw new IllegalArgumentException(
            "schemaVersion phải là BSON Int32");
    }

    private static String requireText(
            Document document, String field) {
        Object value = document.get(field);
        if (value instanceof String text && !text.isBlank()) {
            return text;
        }
        throw new IllegalArgumentException(
            "Thiếu hoặc sai kiểu trường bắt buộc: " + field);
    }

    private static ConsentState readConsent(Document document) {
        if (!document.containsKey("marketingConsent")) {
            return ConsentState.UNKNOWN;
        }
        Object value = document.get("marketingConsent");
        if (!(value instanceof Boolean consent)) {
            throw new IllegalArgumentException(
                "marketingConsent phải là Boolean khi xuất hiện");
        }
        return consent
            ? ConsentState.GRANTED : ConsentState.DENIED;
    }

}
```

Trong ví dụ, phần khai báo `OptionalText`, `Missing`, `ExplicitNull`, `TextValue` và `OptionalTextReader` ở khối trước được dùng lại. `readVersion` không chấp nhận `null` như v1: nếu một writer đã chủ động ghi `schemaVersion: null` thì đó là dữ liệu lỗi, khác với bản ghi legacy **không có trường**.

Mô hình đọc này có thể sử dụng trong repository/DAO hoặc mapper của tầng truy cập dữ liệu:

```java
Document stored = collection.find(
    com.mongodb.client.model.Filters.eq("_id", "customer-17")
).first();

if (stored != null) {
    CustomerView customer = CustomerReader.read(stored);
    // Service làm việc với CustomerView, không phải tự phân nhánh v1/v2.
}
```

**Lưu ý với các mapper tự động:** Jackson, Spring Data hoặc BSON POJO codec có cách xử lý riêng với trường vắng mặt, default, setter và `null`. Kiểm tra cấu hình thực tế; không giả định việc deserialize trực tiếp vào một Java record luôn giữ được dấu vết của các trường bị thiếu. Nếu dùng Jackson tree model, `JsonNode.path("x")` có thể trả `MissingNode`, còn trường được ghi là `null` tương ứng với `NullNode`.

### 4.3. Bảo toàn trường chưa biết và xử lý phiên bản tương lai

Reader có thể **bỏ qua thuộc tính mới không ảnh hưởng đến hợp đồng hiện tại** để đọc tương thích theo hướng tiến. Tuy nhiên, gặp `schemaVersion = 3` khi chỉ hiểu v1/v2 không đủ bằng chứng để tự đọc như v2: v3 có thể đã thay đổi ý nghĩa của một thuộc tính.

Khi phát hiện phiên bản chưa hỗ trợ, cần xác định rõ chính sách: từ chối với lỗi có mã phân loại, đưa thông điệp vào hàng chờ xử lý, hoặc sử dụng cách đọc phần chung chỉ khi hợp đồng cho phép. Log/metric nên ghi version và loại lỗi, không ghi dữ liệu nhạy cảm tùy tiện.

Nếu một service đọc document rồi **thay thế toàn bộ document** chỉ từ `CustomerView`, các trường mới mà nó không hiểu có thể bị xóa. Với hệ thống nhiều version writer, ưu tiên cập nhật đúng trường cần đổi hoặc bảo toàn trường chưa biết khi ghi lại.

## 5. Cập nhật từng phần: tách “không gửi” khỏi “yêu cầu xóa”

Ví dụ handler Java nhận body của PATCH đã được parse thành `Document patch`. Để cập nhật biệt danh trong MongoDB:

```java
if (patch.containsKey("nickname")) {
    Object requested = patch.get("nickname");
    Bson update;

    if (requested == null) {
        // Hợp đồng PATCH quy định null là xóa biệt danh.
        update = Updates.unset("nickname");
    } else if (requested instanceof String name) {
        update = Updates.set("nickname", name);
    } else {
        throw new IllegalArgumentException(
            "nickname phải là string hoặc null");
    }

    collection.updateOne(Filters.eq("_id", customerId), update);
}
// Nếu patch không chứa nickname: không phát lệnh cập nhật trường này.
```

Khối mã giả định đã import `org.bson.conversions.Bson`, `com.mongodb.client.model.Updates` và `Filters`, đồng thời đã kiểm tra xác thực/phân quyền. Nó minh họa **ngữ nghĩa cập nhật**; trong mã sản xuất vẫn cần kiểm tra `matchedCount`, xử lý lỗi và timeout, áp dụng validation và có thể dùng optimistic locking.

Nếu cần phân biệt “đã chủ động từ chối khai biệt danh” với “chưa hỏi”, việc dùng `$unset` sẽ làm mất khác biệt đó; thay bằng giá trị `null` hoặc thêm trường trạng thái theo hợp đồng dữ liệu.

Để tránh mất cập nhật khi hai người sửa cùng lúc, một chiến lược là giữ `revision` riêng:

```javascript
db.customers.updateOne(
  { _id: "customer-18", revision: 7 },
  {
    $set: { displayName: "Bình Nguyễn" },
    $inc: { revision: 1 }
  }
);
```

Nếu `matchedCount = 0`, bản ghi có thể đã bị thay đổi hoặc không tồn tại; ứng dụng phải phân biệt trường hợp và xử lý xung đột thích hợp. Không tăng `schemaVersion` sau **mọi** cập nhật: đó là nhiệm vụ của `revision`.

## 6. Khác biệt giữa bốn mô hình lưu trữ NoSQL

### 6.1. MongoDB: document không đồng nhất và truy vấn missing/null

MongoDB cho phép các document trong cùng collection có những trường khác nhau. Nhưng điều kiện tìm kiếm bằng `null` cần được hiểu đúng:

```javascript
// Khớp document có nickname = null HOẶC không có nickname.
db.customers.find({ nickname: null });

// Chỉ document không có trường nickname.
db.customers.find({ nickname: { $exists: false } });

// Chỉ document chứa trường nickname có kiểu BSON Null.
db.customers.find({ nickname: { $type: "null" } });

// Trường nickname có tồn tại, kể cả khi giá trị là null.
db.customers.find({ nickname: { $exists: true } });
```

Nếu ứng dụng cần truy vấn theo trạng thái thiếu/đã xóa, hãy lựa chọn biểu diễn dữ liệu nhất quán rồi mới thiết kế chỉ mục. Đánh giá `partial index`, `sparse index` và điều kiện truy vấn bằng `explain("executionStats")`; các loại chỉ mục không có cùng cách xử lý document thiếu trường. Thêm validation ở tầng ứng dụng hoặc collection validator khi phù hợp để tránh dữ liệu sai kiểu đi vào hệ thống.

Thay đổi kiểu `phone` từ String sang Object sẽ ảnh hưởng cả mapper Java lẫn filter, projection và chỉ mục hiện có. Schema linh hoạt không loại bỏ chi phí di trú.

### 6.2. Redis: khóa linh hoạt nhưng format giá trị vẫn là hợp đồng

Với Redis, nếu lưu chuỗi JSON trong key `customer:17`, Redis chỉ thấy một chuỗi bytes; **Java phải chịu trách nhiệm hiểu version của JSON**:

```text
SET customer:17 '{"schemaVersion":2,"displayName":"Nguyễn An"}'
GET customer:17
```

Thay đổi thứ tự hoặc tên trường JSON có thể khiến phiên bản reader cũ không hiểu dữ liệu, dù lệnh `GET` vẫn thành công.

Nếu dùng Redis Hash:

```text
HSET customer:17 displayName "Nguyễn An"
HGET customer:17 nickname
HEXISTS customer:17 nickname
```

`HGET` trả giá trị nil khi field không tồn tại. Hash không có giá trị `null` JSON theo cách tự nhiên; nếu cần phân biệt “missing” và “explicit null”, có thể dùng JSON được tuần tự hóa, cờ trạng thái riêng hoặc quy ước encoding rõ ràng.

Cache có thể tồn tại qua thời điểm triển khai schema mới. Cần chọn chiến lược **version trong value**, **version trong tên khóa** (ví dụ `customer:v2:17`), xóa cache theo sự kiện hoặc TTL hợp lý. Việc đổi prefix giúp tránh reader mới giải mã nhầm cache cũ, nhưng làm giảm hit rate khi chuyển đổi và có thể gây tăng tải đến kho chính. TTL giới hạn thời gian tồn tại, không phải công cụ tự động đảm bảo mọi cache luôn mới.

### 6.3. Cassandra: thêm cột và điều khiển cập nhật bằng unset

Với Cassandra, thêm một cột thông thường không đòi hỏi ghi lại ngay tất cả các hàng cũ:

```sql
ALTER TABLE customer_profile ADD nickname text;

SELECT customer_id, display_name, nickname
FROM customer_profile
WHERE customer_id = 'customer-17';
```

Hàng cũ chưa có `nickname` sẽ được đọc như giá trị không có/`null` ở tầng ứng dụng. Trong CQL, thao tác ghi `NULL` cho một cột có nghĩa là xóa dữ liệu logic và có thể tạo **tombstone**; nó không có cùng biểu diễn “JSON null tồn tại” như BSON. Cassandra Java Driver 4 có thao tác `unset` với bound statement để **không gửi thay đổi cho một biến** trong câu lệnh cập nhật, khác với `setToNull`. Sự phân biệt đó rất quan trọng khi xử lý PATCH.

Tuy nhiên, chỉ thêm cột không đồng nghĩa có thể truy vấn tùy ý theo cột đó. Mô hình Cassandra vẫn ưu tiên partition key và clustering columns; một trường tùy chọn mới cũng không tự tạo access path. Nếu muốn tìm tất cả khách hàng có `nickname`, cần thiết kế lại truy vấn/bảng hoặc sử dụng cơ chế indexing thích hợp đã được đánh giá.

Khi di trú, kiểm tra tác động tới kích thước partition, tombstone, compaction, TTL, consistency level, đồng thời tránh quét/ghi lại toàn bộ dữ liệu với tốc độ gây ảnh hưởng tải nghiệp vụ.

### 6.4. Neo4j: node không có thuộc tính và quan hệ tùy chọn

Node có thể có tập thuộc tính khác nhau. Neo4j không lưu property với giá trị `null` như một trạng thái độc lập: thao tác gán `null` có nghĩa là **xóa property**.

```cypher
MATCH (u:User {id: $userId})
SET u.nickname = null
RETURN u;
```

Kiểm tra thuộc tính vắng mặt:

```cypher
MATCH (u:User)
WHERE u.nickname IS NULL
RETURN u.id;
```

Nếu nghiệp vụ cần phân biệt “chưa thu thập” và “đã xác nhận không có”, mô hình hóa trạng thái bằng property riêng, nhãn hoặc quan hệ theo nghĩa miền dữ liệu; không trông chờ vào property-null.

Đối với **quan hệ tùy chọn**, dùng `OPTIONAL MATCH` khi muốn giữ node gốc dù không tìm thấy cạnh:

```cypher
MATCH (u:User {id: $userId})
OPTIONAL MATCH (u)-[:HAS_ADDRESS]->(a:Address)
RETURN u.id AS userId, a.city AS city;
```

Nếu không có quan hệ địa chỉ, `city` trả về `null` trong kết quả. Điều đó **không chứng minh rằng thành phố được cố ý đặt null**; nó có thể chỉ là do không khớp quan hệ.

## 7. Triển khai thay đổi schema khi phiên bản cũ và mới chạy song song

Một chiến lược thường dùng là **expand → migrate → contract**.

```mermaid
flowchart LR
    A[Reader chỉ hiểu v1] --> B[Triển khai reader hiểu v1 và v2]
    B --> C[Writer bắt đầu ghi v2]
    C --> D[Backfill v1 theo lô]
    D --> E[Kiểm tra không còn reader cũ]
    E --> F[Gỡ hỗ trợ schema v1 khi an toàn]
```

**Giai đoạn 1 — Expand (mở rộng khả năng đọc).** Triển khai reader mới có thể đọc v1 và v2. Nếu có writer cũ vẫn hoạt động, phải kiểm tra writer đó có đọc lại rồi ghi đè toàn bộ document không: có thể làm mất thuộc tính mới.

**Giai đoạn 2 — Thay đổi writer.** Khi các reader đang chạy đều hiểu v2, cho writer bắt đầu ghi cấu trúc mới. Nếu còn client thật sự phụ thuộc `fullName`, cần duy trì trường tương thích/dual-write trong một khoảng thời gian hoặc đưa lớp chuyển đổi vào đường truy cập phù hợp. Dual-write phải có quy tắc một nguồn giá trị chính để tránh `fullName` và `displayName` khác nhau.

**Giai đoạn 3 — Backfill có kiểm soát.** Chuyển bản ghi v1 sang v2 theo lô có giới hạn tốc độ. Công việc cần idempotent; câu cập nhật nên kiểm tra version/revision hoặc điều kiện phù hợp để không ghi đè cập nhật mới diễn ra trong lúc migration. Đo tiến độ bằng số bản ghi từng version và số lỗi chuyển đổi.

**Giai đoạn 4 — Contract (thu hẹp hỗ trợ).** Chỉ bỏ trường cũ và code đọc v1 sau khi xác nhận không còn writer/reader cũ và không còn thông điệp, snapshot, cache hoặc tài liệu có thể được xử lý lại theo schema v1. Kế hoạch rollback cũng phải tính đến việc writer đã phát sinh v2.

Trình tự trên là hướng triển khai mẫu. Trong hệ thống nhiều dịch vụ, việc nâng cấp **reader trước writer** đặc biệt quan trọng khi reader cũ có thể gặp bản ghi mới. Thời gian song song của hai schema cũng có thể kéo dài hơn một đợt triển khai.

### 7.1. Ví dụ backfill an toàn hơn với điều kiện phiên bản

Giả sử dữ liệu v1 luôn không có `schemaVersion` và đều chứa `fullName` hợp lệ. Có thể chuyển từng document theo ID và điều kiện dữ liệu legacy còn nguyên:

```javascript
db.customers.updateOne(
  {
    _id: "customer-17",
    schemaVersion: { $exists: false },
    fullName: "Nguyễn An"
  },
  {
    $set: {
      displayName: "Nguyễn An",
      schemaVersion: 2
    }
  }
);
```

Việc kiểm tra `schemaVersion` và `fullName` giúp giảm khả năng một job đọc dữ liệu cũ rồi vô tình ghi đè document đã được nâng cấp hoặc vừa bị sửa tên. Trên hệ thống thật, nếu `revision` được quản lý nhất quán thì kiểm tra revision thích hợp hơn. Sau mỗi batch cần theo dõi số bản ghi khớp điều kiện, số bản ghi bị bỏ qua và số lỗi; không coi `matchedCount = 0` là “đã di trú thành công” khi chưa kiểm tra nguyên nhân.

## 8. Nhất quán, giao dịch và lỗi khi nhiều phiên bản cùng tồn tại

**Đổi schema cũng là thay đổi hành vi hệ thống**, vì nhiều component có thể nhìn các phiên bản khác nhau:

- **Cache trễ:** MongoDB đã lưu v2 nhưng Redis còn giữ JSON v1. Reader hiện tại phải đọc được v1 hoặc cache được vô hiệu hóa theo hợp đồng.
- **Search index trễ:** một trường mới chưa được đánh chỉ mục cho toàn bộ document. Kết quả lọc/tìm kiếm có thể khác giữa bản ghi cũ và mới.
- **Đọc từ replica:** tùy cơ chế nhân bản và mức read concern/consistency, truy vấn có thể nhìn thấy trạng thái khác thời điểm ghi.
- **Triển khai không đồng bộ:** service A ghi v2, service B chưa được nâng cấp. Cần kiểm tra khả năng đọc chéo trong khoảng thời gian rolling deployment.
- **Dữ liệu bị ghi một phần:** một quy trình đổi nhiều document, nhiều bảng hoặc nhiều kho có thể gặp lỗi giữa chừng. Không có giao dịch tự động xuyên MongoDB, Redis, Cassandra và Neo4j.
- **Retry/backfill chạy lại:** phải xác định tác vụ idempotent và tránh sinh giá trị sai hoặc ghi đè thay đổi mới.

Với thao tác trên một document MongoDB, cập nhật các trường trong **cùng một lệnh update** có tính atomic ở cấp document; vẫn cần optimistic locking nếu có writer cạnh tranh. Trong các kho khác, giới hạn transaction/atomicity khác nhau theo thao tác và cấu hình. Không suy diễn “đã cập nhật schemaVersion” đồng nghĩa dữ liệu phụ thuộc ở cache/search đã đồng bộ.

Trường `marketingConsent` là ví dụ có rủi ro nghiệp vụ: nếu missing có nghĩa UNKNOWN, thao tác gửi marketing phải xem UNKNOWN như **chưa được phép gửi**, trong khi báo cáo chất lượng dữ liệu vẫn phải tách UNKNOWN khỏi DENIED để tránh đánh lừa về tỷ lệ đồng ý.

## 9. Kiểm thử tương thích và quan sát trong vận hành

Tối thiểu nên xây dựng bộ **fixture dữ liệu lưu trữ** với những trường hợp sau:

| Trường hợp | Kỳ vọng |
|---|---|
| Document v1 thiếu `schemaVersion`, có `fullName` | Đọc thành CustomerView hiện tại, tên đúng |
| Document v2 có `displayName`, thêm thuộc tính lạ | Reader xử lý theo hợp đồng, không tự xóa trường lạ khi cập nhật |
| `nickname` thiếu | Đọc thành `Missing` |
| `nickname: null` | Đọc thành `ExplicitNull` |
| `nickname: ""` | Đọc thành `TextValue("")`; hợp lệ hay không tùy validation |
| `marketingConsent: false` | Đọc thành `DENIED`, không phải UNKNOWN |
| `marketingConsent` thiếu | Đọc thành `UNKNOWN`, không gửi marketing |
| `displayName` sai kiểu hoặc v2 thiếu tên | Báo lỗi dữ liệu có thể theo dõi được |
| `schemaVersion: 3` chưa được hỗ trợ | Từ chối hoặc đưa vào luồng xử lý đã định nghĩa |
| PATCH thiếu `nickname` | Giữ nguyên giá trị cũ |
| PATCH đặt `nickname: null` | Xóa theo hợp đồng, không bị hiểu là “không thay đổi” |
| Backfill chạy lặp/cạnh tranh với sửa dữ liệu | Không nhân đôi tác dụng và không ghi đè bản cập nhật mới |

Đối với chương trình kiểm thử tích hợp Java, nên chạy những fixture này qua driver/codec thật của từng database quan trọng, vì hành vi `null`, missing, unset và giải tuần tự hóa có thể khác môi trường giả lập. Thử thêm tình huống một phiên bản ứng dụng cũ còn hoạt động khi writer mới bắt đầu ghi.

Các metrics hữu ích gồm tỷ lệ document theo `schemaVersion`, số lỗi đọc do version lạ/sai kiểu, số bản ghi backfill thành công/thất bại, độ trễ đọc p95/p99, cache miss sau chuyển schema và độ trễ đồng bộ index. Log nên chứa ID nội bộ và mã lỗi đủ để truy vết, tránh ghi dữ liệu cá nhân nếu không cần thiết.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Hướng xử lý |
|---|---|---|
| Xem missing, null và `false` là như nhau | Mất ý nghĩa nghiệp vụ, sai logic quyền/đồng ý | Định nghĩa từng trạng thái; dùng kiểu tường minh khi cần |
| Mặc định mọi `schemaVersion` vắng mặt hoặc null đều là v1 | Che lấp bản ghi lỗi; khó phát hiện writer hỏng | Chỉ coi *missing* là legacy khi có bằng chứng |
| Cho reader cũ đọc dữ liệu v2 có đổi tên trường | Lỗi deserialize hoặc mất tên | Triển khai reader tương thích trước writer |
| Viết lại toàn bộ document từ DTO ít trường | Xóa mất trường mới mà reader không biết | Cập nhật từng phần hoặc giữ nguyên trường chưa biết |
| Thêm cột Cassandra rồi coi như có chỉ mục truy vấn | Phải scan/filter dữ liệu lớn | Thiết kế access path và kiểm tra bằng truy vấn thật |
| Dùng `null` để biểu diễn “đã xóa” trong property Neo4j | Neo4j xóa property, mất phân biệt trạng thái | Lưu trạng thái riêng nếu cần |
| Di trú toàn bộ trong một lượt ghi không kiểm soát | Tăng tải, tạo xung đột với ghi mới | Backfill theo lô, kiểm tra điều kiện, retry idempotent |
| Dùng một trường `version` cho schema và optimistic locking | Khó phân biệt đổi kiểu với ghi cạnh tranh | Tách `schemaVersion` và `revision` |
| Bỏ reader legacy ngay sau khi deploy v2 | Snapshot, sự kiện cũ và cache còn cần được đọc | Chỉ thu hẹp hỗ trợ sau khi xác nhận đầy đủ vòng đời dữ liệu |

## 11. Bài tập thực hành

**Tình huống:** Collection `orders` hiện có hai định dạng:

Document v1 (không có `schemaVersion`):

```json
{
  "_id": "o-100",
  "total": 150000,
  "address": "12 Đường A"
}
```

Document v2:

```json
{
  "_id": "o-101",
  "schemaVersion": 2,
  "totalAmount": 150000,
  "shippingAddress": {
    "line1": "12 Đường A",
    "city": "Hà Nội"
  },
  "deliveryNote": null
}
```

Hãy thực hiện các yêu cầu:

1. Phác thảo `OrderView` trong Java và bộ chuyển đổi v1/v2, nêu rõ cách đọc `total` và `totalAmount`, `address` và `shippingAddress`.
2. Giải thích ba tình huống `deliveryNote` thiếu, có `null` và có chuỗi rỗng. Tình huống nào có thể được dùng để “không thay đổi” trong PATCH?
3. Viết bảng kiểm thử có ít nhất một bản ghi sai kiểu, một bản ghi phiên bản chưa hỗ trợ và một bản ghi thiếu trường bắt buộc.
4. Thiết kế thứ tự triển khai reader/writer/backfill khi có hai instance Java đang chạy ở các version khác nhau. Xác định điểm không thể rollback về reader cũ nếu writer mới đã ghi dữ liệu mà reader cũ không hiểu.
5. Nếu chuyển cache Redis từ JSON v1 sang v2, lựa chọn giữa đọc song song hai format, đổi tên khóa hoặc invalidate. Phân tích trade-off về cache hit, tính đúng và tải lên database.

### Câu hỏi tự kiểm tra

- Vì sao `Document.get("field") == null` không đủ để kết luận field **vắng mặt**?
- Nếu `marketingConsent = false`, có được gán mặc định thành UNKNOWN hay không? Vì sao?
- `schemaVersion` khác gì `revision`, và vì sao chúng có nhịp thay đổi khác nhau?
- Vì sao dùng `Optional<String>` có thể làm mất thông tin trong PATCH?
- Vì sao thêm một thuộc tính tùy chọn vào node Neo4j hoặc cột Cassandra không tự giải quyết khả năng lọc theo thuộc tính đó?
- Một bản ghi có schema mới hơn khả năng của reader: lúc nào có thể bỏ qua trường mới, lúc nào phải từ chối?

**Ghi nhớ:** Dữ liệu NoSQL có thể không đồng nhất qua các thời điểm và các instance ứng dụng. Hệ thống Java đọc tương thích khi nó có hợp đồng rõ ràng cho missing/null/giá trị, nhận biết schema version, chuyển dữ liệu cũ sang mô hình hiện tại có kiểm tra, nâng cấp reader trước writer và theo dõi vòng đời của dữ liệu cũ. Cùng một ý nghĩa nghiệp vụ phải được mã hóa phù hợp với đặc điểm MongoDB, Redis, Cassandra và Neo4j.
