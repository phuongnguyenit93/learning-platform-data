# Xây dựng bộ lọc bằng biểu thức có kiểu và tham số dữ liệu

## 1. Vì sao cần bộ lọc có kiểu thay vì ghép chuỗi truy vấn?

Một API Java tìm kiếm đơn hàng thường nhận `tenantId` từ phiên đăng nhập, `status`, khoảng ngày, tổng tiền tối thiểu, mã khách hàng và danh sách SKU. MongoDB cho phép diễn đạt bộ lọc thành BSON document, ví dụ:

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  status: "PAID",
  totalMinor: { $gte: NumberLong("200000") },
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt:  ISODate("2026-12-01T00:00:00Z")
  }
});
~~~

Điều quan trọng là **`totalMinor` phải được so với số**, `createdAt` phải được so với BSON Date và `tenantId` phải là điều kiện bắt buộc do server quyết định. Nếu ứng dụng biến mọi giá trị đầu vào thành chuỗi JSON tự ghép, truy vấn dễ bị sai kiểu, sai phép so sánh, lỗi escape hoặc thậm chí cho người gọi điều khiển các toán tử mà API không cho phép.

Trong chương **Truy vấn MongoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta học cách ứng dụng Java truy cập NoSQL dạng document, key-value, wide-column và graph, với trọng tâm chọn driver, thiết kế đọc/ghi, chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi trên MongoDB, Redis, Cassandra, Neo4j. Bài này tập trung vào **MongoDB query filter** được tạo bằng API BSON/`Filters` của MongoDB Java Driver; những kho khác không mặc nhiên dùng cùng cú pháp hoặc kiểu dữ liệu.

Sau khi học, bạn có thể:

1. Biểu diễn điều kiện `eq`, `gte`, `lt`, `in`, `and`, `or`, `exists` và `elemMatch` bằng các **BSON filter builders**.
2. Chuyển đúng kiểu từ request Java sang `ObjectId`, `Date`, `Long`, `Decimal128`, `UUID` và danh sách có giới hạn.
3. Xây dựng bộ lọc động từ DTO đã kiểm tra, **không cho client gửi nguyên MongoDB operator document**.
4. Truy vấn các trường lồng nhau, mảng, null và trường thiếu mà không thay đổi ý nghĩa nghiệp vụ.
5. Gắn bộ lọc với phân quyền tenant, index, projection, sort, keyset pagination, timeout và logging an toàn.
6. Kiểm thử ý nghĩa truy vấn với dữ liệu thực, đặc biệt ở các ranh giới kiểu và trường hợp cạnh tranh.

> **Nguyên tắc:** Giá trị đầu vào là **dữ liệu**, không phải cú pháp truy vấn. Tên trường và toán tử được chọn từ danh sách do ứng dụng kiểm soát; giá trị phải được validate và chuyển sang đúng kiểu BSON trước khi gọi driver.

## 2. Ba lớp riêng biệt: input → biểu thức lọc → thực thi

~~~mermaid
flowchart TD
    C["HTTP / message: dữ liệu không tin cậy"]
    D["DTO có trường cố định, parse/validate"]
    A["Authentication + authorization\nlấy tenantId tin cậy"]
    T["Chuyển kiểu: ObjectId, Instant → Date,\nLong, Enum, danh sách có giới hạn"]
    B["Java Filters builder → Bson\nfield/operator cố định ở code"]
    Q["MongoCollection.find(Bson)\n+ sort/projection/limit"]
    I["MongoDB query planner + indexes"]
    R["Document/POJO mapping + response"]
    C --> D --> T --> B --> Q --> I --> R
    A --> B
~~~

Phân biệt rõ:

- **Validation:** `status` chỉ được là một trong `PENDING/PAID/CANCELLED`, giới hạn `limit` và khoảng thời gian; `tenantId` được lấy từ ngữ cảnh xác thực.
- **Filter expression:** Java tạo đối tượng `Bson` bằng `Filters.eq`, `Filters.and`, `Filters.gte`… Với giá trị truyền vào, driver thực hiện BSON encoding.
- **Execution:** `MongoCollection.find(filter)` gửi biểu thức đến MongoDB; query planner quyết định dùng index nào. Filter đúng kiểu chưa tự bảo đảm truy vấn nhanh hoặc caller có quyền truy cập.

Không nên dùng những đoạn nối chuỗi như:

~~~java
// Không dùng raw string từ request để ghép thành câu truy vấn.
String json = "{status: '" + statusFromRequest
        + "', tenantId: '" + tenantIdFromRequest + "'}";
// collection.find(Document.parse(json)); // Tránh cách làm này.
~~~

Ở ví dụ này, dữ liệu được nối vào **cú pháp**. Ngoài rủi ro chèn cấu trúc, `status` và `tenantId` cũng không được validate từ nguồn tin cậy. BSON builders giúp tách kiểu dữ liệu khỏi biểu thức, nhưng **không thay thế bước giới hạn field/operator và authorization**.

## 3. Hình dạng BSON filter và các phép so sánh thông dụng

### 3.1. Bộ lọc là document của toán tử, không phải SQL string

Các biểu thức `mongosh`:

~~~javascript
// Bằng đúng một trạng thái.
{ status: "PAID" }

// Tổng tiền lớn hơn hoặc bằng một ngưỡng.
{ totalMinor: { $gte: NumberLong("200000") } }

// Cùng thỏa nhiều điều kiện; MongoDB hiểu các field khác nhau là AND.
{
  tenantId: "TENANT-A",
  status: "PAID",
  totalMinor: { $gte: NumberLong("200000") }
}

// OR của hai trạng thái.
{ $or: [{ status: "PAID" }, { status: "CANCELLED" }] }
~~~

Các toán tử cơ bản:

| Điều kiện | `mongosh` | Java `Filters` | Lưu ý |
|---|---|---|---|
| Bằng | `{status:"PAID"}` | `eq("status","PAID")` | Tên field trong source code, value có kiểu |
| Khác | `{status:{$ne:"PAID"}}` | `ne("status","PAID")` | `$ne` cũng khớp field không tồn tại trong các trường hợp thông dụng |
| Lớn hơn | `{$gt:100}` | `gt("totalMinor",100L)` | Dùng đúng đơn vị/kiểu số |
| Lớn hơn/bằng | `{$gte:100}` | `gte("totalMinor",100L)` | Không nhầm `gt` và `gte` ở biên |
| Nhỏ hơn | `{$lt:100}` | `lt("totalMinor",100L)` | Rất hữu ích cho khoảng thời gian nửa mở |
| Nhỏ hơn/bằng | `{$lte:100}` | `lte("totalMinor",100L)` | Có thể làm trùng giá trị biên khi phân lô |
| Thuộc tập | `{$in:["PAID","CANCELLED"]}` | `in("status",values)` | Giới hạn số lượng phần tử |
| Không thuộc tập | `{$nin:[...]}` | `nin("status",values)` | Có thể khớp document thiếu field |
| Tất cả điều kiện | `{$and:[...]}` | `and(filters)` | Dùng khi kết hợp động |
| Một trong nhiều | `{$or:[...]}` | `or(filters)` | Nhóm logic rõ ràng |
| Field tồn tại | `{$exists:true}` | `exists("field",true)` | Không có nghĩa field khác `null` |
| Phần tử mảng | `{$elemMatch:{...}}` | `elemMatch("items",filter)` | Buộc nhiều điều kiện cùng khớp một phần tử |

Java MongoDB Sync Driver tạo `Bson` mà không cần tự viết JSON:

~~~java
import org.bson.conversions.Bson;
import java.util.Date;

import static com.mongodb.client.model.Filters.*;

Bson filter = and(
        eq("tenantId", "TENANT-A"),
        eq("status", "PAID"),
        gte("totalMinor", 200_000L),
        gte("createdAt", Date.from(
                java.time.Instant.parse("2026-11-01T00:00:00Z"))),
        lt("createdAt", Date.from(
                java.time.Instant.parse("2026-12-01T00:00:00Z")))
);
~~~

Các toán tử có thể gộp vào một đối tượng `Bson`. Không dùng SQL placeholder `?` bằng cách giả lập trong chuỗi JSON; với MongoDB Java driver, **truyền giá trị qua builder/codec** là cách thực hiện truy vấn có tham số theo ý nghĩa ứng dụng.

### 3.2. AND/OR phải giữ đúng nhóm logic

Yêu cầu “đơn thuộc tenant A, và trạng thái là PAID **hoặc** CANCELLED” là:

~~~javascript
{
  tenantId: "TENANT-A",
  $or: [
    { status: "PAID" },
    { status: "CANCELLED" }
  ]
}
~~~

Java:

~~~java
Bson filter = and(
        eq("tenantId", authenticatedTenantId),
        or(eq("status", "PAID"), eq("status", "CANCELLED"))
);
~~~

**Không** viết:

~~~javascript
{
  $or: [
    { tenantId: "TENANT-A", status: "PAID" },
    { status: "CANCELLED" }
  ]
}
~~~

Nhánh thứ hai không có ràng buộc tenant và có thể cho phép đọc đơn `CANCELLED` của tenant khác. Đặt điều kiện tenant **bên ngoài toàn bộ `or`** theo cấu trúc logic muốn diễn đạt, không chỉ ghép vào một nhánh.

## 4. BSON value có kiểu: ObjectId, chuỗi, số và thời gian

### 4.1. ObjectId không phải chuỗi 24 ký tự

Một collection lưu `_id` dạng BSON ObjectId:

~~~javascript
{ _id: ObjectId("6749d7a1234567890abcde01"), status: "PAID" }
~~~

Hai bộ lọc dưới đây **không cùng kiểu**:

~~~java
import org.bson.types.ObjectId;

// Đúng nếu _id trong collection là ObjectId:
Bson byObjectId = eq("_id",
        new ObjectId("6749d7a1234567890abcde01"));

// Không khớp BSON ObjectId vì Java String được mã hóa là BSON String:
Bson byText = eq("_id", "6749d7a1234567890abcde01");
~~~

Ở ranh giới API, kiểm tra `ObjectId.isValid(idText)` rồi parse; parse hợp lệ chỉ chứng minh định dạng, không chứng minh document tồn tại hay người gọi có quyền đọc. Nếu collection đã chọn `_id` dạng UUID hoặc String, hãy dùng đúng kiểu đó, không tự chuyển mọi ID sang ObjectId.

### 4.2. Số nguyên, tiền tệ và Decimal128

~~~java
import org.bson.types.Decimal128;
import java.math.BigDecimal;

Bson quantityFilter = gte("quantity", 3);
Bson totalInMinorUnits = gte("totalMinor", 200_000L);
Bson exactDecimal = gte("unitPrice",
        new Decimal128(new BigDecimal("125.50")));
~~~

`3` trong Java là `int` và `200_000L` là `long`. BSON có các kiểu số khác nhau; MongoDB có quy tắc so sánh số giữa một số kiểu numeric, nhưng **đọc/mapping Java và dữ liệu lưu vẫn cần thống nhất**. Không biến giá tiền chính xác thành `double` một cách vô ý. Với `Decimal128`, kiểm tra scale, precision, trường hợp ngoại lệ và khả năng biểu diễn theo hợp đồng.

Ngưỡng tiền nên được diễn đạt theo cùng đơn vị với dữ liệu lưu: `totalMinor >= 200_000L` chỉ đúng nếu `totalMinor` thực sự là **số nguyên theo đơn vị nhỏ nhất được quy định**, không phải chuỗi `"200000"`.

### 4.3. Khoảng thời gian nửa mở: `[from, to)`

Trong ứng dụng báo cáo, lọc “trọn tháng 11 UTC” nên dùng:

~~~javascript
db.orders.find({
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt:  ISODate("2026-12-01T00:00:00Z")
  }
});
~~~

Java:

~~~java
import java.time.Instant;
import java.util.Date;

Instant from = Instant.parse("2026-11-01T00:00:00Z");
Instant to = Instant.parse("2026-12-01T00:00:00Z");
if (!from.isBefore(to)) {
    throw new IllegalArgumentException("invalid time range");
}
Bson timeRange = and(
        gte("createdAt", Date.from(from)),
        lt("createdAt", Date.from(to))
);
~~~

BSON Date lưu thời điểm tuyệt đối với độ chính xác **mili giây**. Nếu `Instant` có nano giây, phải xác định quy tắc chuyển đổi/độ chính xác trước khi lọc ở ranh giới. Không so sánh BSON Date với chuỗi ISO-8601 chỉ vì chuỗi nhìn giống thời gian.

Nếu API nhận ngày địa phương như `2026-11-29`, phải xác định **timezone nghiệp vụ** trước khi chuyển thành `Instant`; “nửa đêm UTC” khác “nửa đêm tại Việt Nam”. Không áp dụng UTC tùy tiện khi người dùng muốn ngày theo địa phương.

### 4.4. UUID, null và danh sách

Với UUID lưu BSON Binary, Java codec/`UuidRepresentation` phải phù hợp với dữ liệu đã lưu. Một UUID được biểu diễn ở REST dưới dạng String chưa tự tương đương với BSON String. Nếu dữ liệu cũ dùng legacy representation, không thay đổi codec mà chưa có migration.

Với danh sách giá trị, Java `Filters.in("status", statuses)` mã hóa các phần tử theo kiểu của chúng, không biến thành chuỗi phân tách bởi dấu phẩy. Đặt giới hạn số phần tử để tránh bộ lọc `$in` quá lớn gây nặng query planner, memory và băng thông.

## 5. Một bộ lọc động an toàn từ DTO Java

### 5.1. Hợp đồng tìm kiếm

Giả sử endpoint tìm đơn theo các tham số:

~~~http
GET /orders?status=PAID&customerId=C-19&from=2026-11-01T00:00:00Z&to=2026-12-01T00:00:00Z&minTotalMinor=200000
~~~

**Không** nhận `tenantId` trong query parameter để quyết định quyền: service lấy tenant từ thông tin xác thực. Các trường cho phép là `status`, `customerId`, `from`, `to`, `minTotalMinor` và danh sách SKU (nếu có). Trên API thật, nên giới hạn kích thước query string, độ dài từng giá trị và số danh sách ngay ở HTTP layer.

Một bản thiết kế đơn giản bằng Java 17:

~~~java
import java.time.Instant;
import java.util.List;

// DTO đã được HTTP layer giải mã; mọi field tùy chọn có thể null.
record OrderSearchRequest(
        String status,
        String customerId,
        Instant from,
        Instant to,
        Long minTotalMinor,
        List<String> skus
) {}
~~~

Khi dùng record hoặc Bean Validation, vẫn cần kiểm tra quan hệ giữa field: `from < to`, giới hạn khoảng thời gian và chỉ cho phép status đã công bố.

### 5.2. Bộ lọc xây bằng `List<Bson>`

~~~java
import org.bson.conversions.Bson;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Filters.in;
import static com.mongodb.client.model.Filters.lt;

public final class OrderQueryFactory {
    private static final Set<String> ALLOWED_STATUS =
            Set.of("PENDING", "PAID", "CANCELLED");
    private static final Pattern ID_PATTERN =
            Pattern.compile("[A-Z0-9-]{1,40}");

    private OrderQueryFactory() {}

    public static Bson build(
            String authenticatedTenantId,
            OrderSearchRequest input
    ) {
        if (input == null || authenticatedTenantId == null
                || !ID_PATTERN.matcher(authenticatedTenantId).matches()) {
            throw new IllegalArgumentException("invalid search context");
        }

        List<Bson> filters = new ArrayList<>();
        // Điều kiện bắt buộc trên TOÀN bộ biểu thức.
        filters.add(eq("tenantId", authenticatedTenantId));

        if (input.status() != null) {
            if (!ALLOWED_STATUS.contains(input.status())) {
                throw new IllegalArgumentException("invalid status");
            }
            filters.add(eq("status", input.status()));
        }

        if (input.customerId() != null) {
            if (!ID_PATTERN.matcher(input.customerId()).matches()) {
                throw new IllegalArgumentException("invalid customerId");
            }
            filters.add(eq("customerId", input.customerId()));
        }

        if (input.from() != null && input.to() != null) {
            if (!input.from().isBefore(input.to())
                    || Duration.between(input.from(), input.to())
                            .compareTo(Duration.ofDays(366)) > 0) {
                throw new IllegalArgumentException("invalid date window");
            }
        }
        if (input.from() != null) {
            filters.add(gte("createdAt", Date.from(input.from())));
        }
        if (input.to() != null) {
            filters.add(lt("createdAt", Date.from(input.to())));
        }

        if (input.minTotalMinor() != null) {
            if (input.minTotalMinor() < 0) {
                throw new IllegalArgumentException("invalid minTotalMinor");
            }
            filters.add(gte("totalMinor", input.minTotalMinor()));
        }

        if (input.skus() != null && !input.skus().isEmpty()) {
            if (input.skus().size() > 20
                    || input.skus().stream().anyMatch(
                            s -> s == null
                                    || !ID_PATTERN.matcher(s).matches())) {
                throw new IllegalArgumentException("invalid sku list");
            }
            filters.add(in("items.sku", List.copyOf(input.skus())));
        }

        return and(filters);
    }
}
~~~

Giải thích từng lựa chọn:

- `tenantId` là tham số **tin cậy từ authentication context**, không phải field do người dùng tự chọn. Điều kiện này luôn xuất hiện trước khi gọi database.
- Danh sách field và operator nằm **cố định trong code**; `input.status()` được mã hóa thành giá trị BSON String, không thể tự biến thành `$ne`.
- `status` là tập giá trị hữu hạn. Nếu cần biểu thức `OR` nhiều trạng thái, validate từng giá trị rồi dùng `in("status", statuses)` với giới hạn.
- `Date.from(Instant)` tạo BSON Date phù hợp thông qua codec; `Long` tạo giá trị số nguyên, không phải chuỗi.
- `skus` giới hạn tối đa 20 phần tử và kiểm tra từng mã; `in("items.sku", skus)` khớp document có ít nhất một item có SKU thuộc tập. Nó **không bắt buộc cùng item thỏa các điều kiện khác** nếu các điều kiện kia lọc đường dẫn mảng khác, xem mục 7.
- Khi không có bộ lọc tùy chọn, biểu thức vẫn có `tenantId`, tránh truy vấn vô tình toàn bộ collection.

Đây là mã minh họa cho một DTO đã được parse. Trong ứng dụng thật cần kiểm soát **cửa sổ một phía** (`from` có mà `to` không có), độ lớn toàn request, giới hạn cursor, quyền theo customer/role và schema cụ thể. Cách validate `tenantId` bằng regex là thêm kiểm tra format, **không tự tạo được tính tin cậy** nếu nguồn vẫn là giá trị do client cung cấp.

### 5.3. Gọi repository với projection, sort và limit

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Projections.excludeId;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public final class OrderSearchRepository {
    private final MongoCollection<Document> orders;

    public OrderSearchRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> search(
            String authenticatedTenantId,
            OrderSearchRequest request
    ) {
        Bson filter = OrderQueryFactory.build(
                authenticatedTenantId, request);

        List<Document> page = new ArrayList<>();
        try (MongoCursor<Document> cursor = orders.find(filter)
                .projection(fields(
                        include("orderNumber", "status", "totalMinor",
                                "createdAt"),
                        excludeId()))
                .sort(descending("createdAt", "_id"))
                .limit(50)
                .maxTime(2, TimeUnit.SECONDS)
                .iterator()) {
            while (cursor.hasNext()) {
                page.add(cursor.next());
            }
        }
        return page;
    }
}
~~~

Chỉ trả những field cần dùng có thể giảm dữ liệu truyền và giảm lộ thông tin, nhưng projection **không thay thế authorization**. `excludeId()` chỉ phù hợp khi response không cần dùng `_id` làm cursor; nếu ứng dụng phân trang bằng `_id` thì phải giữ nó trong dữ liệu nội bộ cho việc xây next-page token, dù không nhất thiết hiển thị raw ID cho client.

`limit(50)` giới hạn số document trả về nhưng không đảm bảo server chỉ quét tối đa 50 bản ghi. Cần index và query plan; `maxTime` là deadline phía database cho hoạt động được hỗ trợ, không phải bảo đảm toàn bộ HTTP request hoàn thành trong 2 giây, và cần cấu hình timeout mạng/request riêng.

## 6. Null, field không tồn tại và so sánh không bằng

### 6.1. `eq("paidAt", null)` có thể khớp hai trường hợp

Trong MongoDB, truy vấn:

~~~javascript
db.orders.find({ paidAt: null });
~~~

thường khớp **document có `paidAt: null`** và document **không có field `paidAt`**. Nếu hợp đồng phân biệt “chưa từng có field” và “field hiện diện nhưng null”, phải thể hiện thêm điều kiện:

~~~javascript
// Field đã tồn tại, bất kể giá trị là null hay khác null.
db.orders.find({ paidAt: { $exists: true } });

// Field hoàn toàn không tồn tại.
db.orders.find({ paidAt: { $exists: false } });

// Field được lưu rõ với kiểu BSON Null.
db.orders.find({ paidAt: { $type: 10 } });
~~~

Java:

~~~java
import org.bson.BsonType;

Bson missing = exists("paidAt", false);
Bson present = exists("paidAt", true);
Bson explicitNull = type("paidAt", BsonType.NULL);
~~~

Nếu chuẩn hóa schema để tất cả đơn luôn có `paidAt` và chỉ cho phép null hoặc Date, query và UI sẽ dễ hiểu hơn. Ngược lại, dữ liệu legacy thường có field thiếu; cần có chính sách migration hoặc mapping rõ.

### 6.2. `$ne` và `$nin` có thể khớp field thiếu

~~~javascript
// Có thể bao gồm document không có status.
{ status: { $ne: "PAID" } }

// Chỉ lấy trạng thái nằm trong tập đã định nghĩa thì rõ ràng hơn:
{ status: { $in: ["PENDING", "CANCELLED"] } }
~~~

“Không phải PAID” không luôn tương đương “đang PENDING hoặc CANCELLED” nếu còn dữ liệu thiếu trạng thái, null hoặc schema cũ. Tùy nghiệp vụ, thêm `exists/type` hoặc dùng tập enum đã validate. Đừng dùng phủ định như một cách bỏ qua validation.

## 7. Embedded document và array: phải hiểu ý nghĩa của từng phần tử

### 7.1. Bộ lọc đường dẫn trường lồng nhau

Giả sử một document có:

~~~javascript
{
  tenantId: "TENANT-A",
  shipping: {
    address: { city: "Đà Nẵng", countryCode: "VN" }
  }
}
~~~

Truy vấn:

~~~javascript
{ "shipping.address.countryCode": "VN" }
~~~

Java:

~~~java
Bson sameCountry = eq("shipping.address.countryCode", "VN");
~~~

Đường dẫn `shipping.address.countryCode` phải do code chọn; không nhận trực tiếp chuỗi field path từ request mà không có allowlist. Với nested arrays và các kiểu không đồng nhất, cần test trên dữ liệu thật vì cách biểu diễn khác nhau có thể thay đổi kết quả.

### 7.2. Hai điều kiện trên array có thể khớp hai phần tử khác nhau

Xét đơn hàng:

~~~javascript
{
  items: [
    { sku: "BOOK-01", quantity: 1 },
    { sku: "PEN-02",  quantity: 9 }
  ]
}
~~~

Truy vấn:

~~~javascript
{
  "items.sku": "BOOK-01",
  "items.quantity": { $gte: 5 }
}
~~~

có thể trả document này, vì `BOOK-01` khớp **phần tử thứ nhất**, còn `quantity >= 5` khớp **phần tử thứ hai**. Nếu yêu cầu là “có một item vừa là BOOK-01 vừa có quantity >= 5”, phải dùng **`$elemMatch`**:

~~~javascript
{
  items: {
    $elemMatch: {
      sku: "BOOK-01",
      quantity: { $gte: 5 }
    }
  }
}
~~~

Java:

~~~java
Bson sameItem = elemMatch("items", and(
        eq("sku", "BOOK-01"),
        gte("quantity", 5)
));
~~~

Không nên dùng một bộ lọc với nhiều dotted paths trên cùng array rồi mặc định chúng luôn khớp **cùng một phần tử**. Đây là lỗi logic dễ lọt qua test nếu dữ liệu thử chỉ có một item trong mỗi đơn.

### 7.3. `$in`, `$all` và việc mảng rỗng

~~~javascript
// Có ít nhất một tag nằm trong tập được cho.
{ tags: { $in: ["priority", "gift"] } }

// Có cả hai tag (không nhất thiết theo thứ tự trong mảng).
{ tags: { $all: ["priority", "gift"] } }
~~~

Không được coi `$in` và `$all` là tương đương. Với list do người dùng truyền, cần giới hạn số lượng và kiểm soát phần tử rỗng. Nếu API diễn đạt “không chọn filter nào”, thường **bỏ điều kiện** thay vì gửi `$in: []` (vốn không khớp giá trị nào).

## 8. Tìm kiếm chuỗi và Regex: dữ liệu vẫn phải là literal

### 8.1. Vì sao regex từ client nguy hiểm?

Nếu cho phép người dùng truyền `q="(a+)+"` và đưa thẳng vào regex, pattern có thể làm thay đổi ý nghĩa tìm kiếm hoặc tạo tải CPU rất cao tùy bộ máy regex và dữ liệu. Nếu API chỉ hỗ trợ tìm **tiền tố literal**, cần escape chuỗi như dữ liệu:

~~~java
import java.util.regex.Pattern;

public static Bson prefixName(String userText) {
    if (userText == null || userText.isBlank()
            || userText.length() > 40) {
        throw new IllegalArgumentException("invalid prefix");
    }
    Pattern literalPrefix =
            Pattern.compile("^" + Pattern.quote(userText));
    return regex("displayName", literalPrefix);
}
~~~

`Pattern.quote` khiến ký tự regex từ người dùng được hiểu là **ký tự literal** trong mẫu Java. Dù vậy, regex chưa chắc dùng index hiệu quả, đặc biệt với tìm kiếm không neo đầu hoặc tùy chọn không phân biệt hoa thường; cần benchmark trên phiên bản MongoDB/driver thực tế. Với tính năng tìm kiếm văn bản đa ngôn ngữ, xem xét search index/phương án tìm kiếm phù hợp thay vì lạm dụng regex.

### 8.2. Collation, case folding và unicode

So sánh chuỗi còn phụ thuộc collation và quy tắc chuẩn hóa. Một hệ muốn tìm username không phân biệt hoa/thường cần một hợp đồng rõ:

- Lưu `usernameCanonical` với quy tắc chuẩn hóa đã thống nhất.
- Hoặc sử dụng collation/index tương thích cho truy vấn equality phù hợp.
- Không dựa vào việc `toLowerCase()` mặc định theo locale của máy chủ cho mọi ngôn ngữ.
- Không cho một request chọn collation tùy ý để biến quy tắc uniqueness hoặc lựa chọn index thành hành vi không dự đoán.

Regex case-insensitive không phải phương án thay thế trực tiếp cho **unique index case-insensitive** hay chuẩn hóa ID.

## 9. Dynamic sort và projection cũng phải qua allowlist

Bộ lọc typed chưa đủ bảo vệ ứng dụng nếu client có thể gửi tùy ý tên field để sắp xếp, project hoặc chọn pipeline. Ví dụ `sortField` là một giá trị chuỗi từ HTTP request:

~~~java
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Sorts.ascending;
import static com.mongodb.client.model.Sorts.descending;

public static Bson safeSort(String sortCode) {
    return switch (sortCode) {
        case "recent" -> descending("createdAt", "_id");
        case "oldest" -> ascending("createdAt", "_id");
        case "largest-total" -> descending("totalMinor", "_id");
        default -> throw new IllegalArgumentException("invalid sort");
    };
}
~~~

Ứng dụng chỉ nhận ba **mã sort đã công bố**; caller không được đưa thẳng `sortCode` làm tên field và không thể yêu cầu sort theo trường nhạy cảm. Nếu sort field có thể trùng nhau giữa nhiều document, thêm khóa phụ ổn định như `_id` để tránh thứ tự trang không xác định.

Projection cũng nên cố định theo **view/role**: chẳng hạn endpoint danh sách chỉ trả `_id, status, createdAt, totalMinor`; không trả metadata thanh toán hoặc nội dung nhạy cảm chỉ vì client tự cung cấp danh sách fields.

## 10. Pagination: tránh bỏ sót/nhân đôi và không quét dữ liệu vô hạn

### 10.1. `skip`/`limit` đơn giản nhưng có chi phí

~~~javascript
db.orders.find({ tenantId: "TENANT-A" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(1000)
  .limit(50);
~~~

`skip` lớn có thể khiến database phải đi qua nhiều kết quả trước khi trả trang, tùy kế hoạch thực thi. Nếu có bản ghi mới xuất hiện giữa hai lần lấy trang, việc dựa vào offset có thể khiến phần tử bị **trùng hoặc bỏ sót**. Với tập dữ liệu lớn và luồng “load more”, cân nhắc **keyset/cursor pagination**.

### 10.2. Keyset pagination với sort ổn định

Giả sử sort giảm dần theo `createdAt` rồi `_id`. Trang đầu trả phần tử cuối có `createdAt=2026-11-20T10:00:00Z` và `_id=A`. Trang sau cần lọc:

~~~javascript
{
  tenantId: "TENANT-A",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T10:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T10:00:00Z"),
      _id: { $lt: ObjectId("6749d7a1234567890abcde01") }
    }
  ]
}
~~~

Java:

~~~java
import java.util.Date;
import org.bson.types.ObjectId;

public static Bson afterCursor(
        String authenticatedTenantId,
        Date lastCreatedAt,
        ObjectId lastId
) {
    return and(
        eq("tenantId", authenticatedTenantId),
        or(
            lt("createdAt", lastCreatedAt),
            and(
                eq("createdAt", lastCreatedAt),
                lt("_id", lastId)
            )
        )
    );
}
~~~

Nếu có thêm điều kiện `status` hoặc `customerId`, chúng phải giữ nguyên từ trang đầu sang trang sau. Cursor nên chứa/được ràng buộc với bộ lọc và hướng sort, có kiểm tra toàn vẹn nếu truyền cho client. Khi dữ liệu bị cập nhật/xóa giữa các trang, keyset giảm một số vấn đề của offset nhưng **không tạo snapshot nhất quán của toàn bộ tập kết quả** nếu API không áp dụng cơ chế tương ứng.

Index minh họa cho truy vấn theo tenant và thời gian:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_recent" }
);
~~~

Nếu phần lớn truy vấn có `status` equality, có thể cần index khác với `status` trước `createdAt`. Không tạo nhiều index theo mọi hoán vị mà chưa đo workload.

## 11. Index và query plan: đúng kiểu chưa đủ để chạy nhanh

Một bộ lọc logic đúng vẫn có thể scan hàng triệu document. Xem kế hoạch:

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}).sort({ createdAt: -1, _id: -1 })
  .limit(50)
  .explain("executionStats");
~~~

Đánh giá:

- `totalDocsExamined` so với `nReturned`: truy vấn có đọc quá nhiều document không?
- `totalKeysExamined` và `winningPlan`: index có phục vụ được điều kiện equality, range, sort không?
- Có `COLLSCAN` hay sort tốn bộ nhớ không? Index chỉ có ích khi phù hợp trường, thứ tự và hướng sort.
- Điều kiện `tenantId` có nằm trong index và query hay không?
- Các biến thể filter động có làm query plan và latency thay đổi đáng kể không?

Một index khả dĩ cho mẫu truy vấn cố định:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_recent" }
);
~~~

Tuy nhiên, nếu request **không lọc `status`**, index này có thể không phục vụ sort `createdAt` hiệu quả giống index chỉ theo `tenantId, createdAt, _id`. Quy tắc equality–sort–range có ích khi thiết kế, nhưng quyết định cuối phải dựa trên `explain`, cardinality, phân bố dữ liệu, workload và phiên bản MongoDB. Mỗi index cũng tăng dung lượng lưu và chi phí INSERT/UPDATE/DELETE.

Các bộ lọc `$or`, `$in` có danh sách dài, regex không neo đầu hoặc phép toán phức tạp cần giám sát riêng. Dùng `limit` không phải là giấy phép bỏ qua index.

## 12. An toàn truy vấn: operator injection, tenant và giới hạn tài nguyên

### 12.1. Operator injection từ JSON filter tùy ý

Một ví dụ nguy hiểm khi API nhận raw JSON map:

~~~json
{
  "username": { "$ne": null }
}
~~~

Nếu service định nhận `username` dạng chuỗi nhưng cho phép object với toán tử `$ne` rồi dùng làm query, người gọi có thể thay đổi nghĩa so sánh. Những biến thể nguy hiểm khác có thể liên quan `$or`, `$where` hoặc operator không nằm trong hợp đồng endpoint.

**Cách an toàn:** DTO khai báo `username: String`, từ chối object, validate format rồi build `Filters.eq("username", value)`. Nếu API cho phép lọc có cấu trúc, phải dùng một **ngôn ngữ filter giới hạn**: enum field, enum operator, value type và giới hạn độ phức tạp; compiler nội bộ dịch sang BSON. Không truyền trực tiếp raw BSON/JSON do client điều khiển sang `find`.

### 12.2. Tenant là điều kiện bất biến của mọi nhánh

~~~java
// Đúng theo mục tiêu: ràng buộc tenant bao trùm hai nhánh.
Bson tenantSafe = and(
        eq("tenantId", authenticatedTenantId),
        or(eq("status", "PAID"), eq("status", "CANCELLED"))
);
~~~

Trong service đa tenant, `authenticatedTenantId` phải đến từ ngữ cảnh xác thực/ủy quyền của server. Không dùng header/query/body `tenantId` chưa xác thực để phân quyền. MongoDB filter **không tự thay thế authorization**: API còn phải kiểm tra quyền xem loại đơn, khách hàng, trường nhạy cảm và thao tác.

### 12.3. Resource exhaustion là một lỗi bảo mật/vận hành

Giới hạn:

1. Số phép OR và số phần tử `$in`, chiều dài chuỗi, khoảng ngày, độ sâu biểu thức.
2. Số bản ghi/trang tối đa và số trang/bucket một request được truy cập.
3. Timeouts và deadline ở HTTP/driver/database; có cơ chế hủy hoặc dừng khi caller không chờ nữa.
4. Số request đồng thời/circuit breaker khi database quá tải.
5. Các trường được phép sort/project, và số lượng query mẫu được tạo động.

Không log toàn bộ filter chứa dữ liệu cá nhân, access token hoặc dữ liệu nhạy cảm. Khi đo hiệu năng, ưu tiên log tên loại filter, count predicate, tên index, request/correlation ID đã xử lý và latency; tránh tạo metric tag có giá trị người dùng/cardinality vô hạn.

## 13. Filter cho UPDATE/DELETE: vẫn phải kiểm soát cạnh tranh

Mặc dù bài này tập trung đọc, cùng `Bson filter` còn được dùng trong `updateOne`, `deleteOne` và `findOneAndUpdate`. Ví dụ cập nhật trạng thái đơn theo version:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.types.ObjectId;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public static boolean markPaid(
        MongoCollection<Document> orders,
        String authenticatedTenantId,
        ObjectId orderId,
        long expectedVersion
) {
    UpdateResult result = orders.updateOne(
        and(
            eq("_id", orderId),
            eq("tenantId", authenticatedTenantId),
            eq("status", "PENDING"),
            eq("version", expectedVersion)
        ),
        combine(
            set("status", "PAID"),
            inc("version", 1L)
        )
    );
    return result.getModifiedCount() == 1;
}
~~~

Trên một document MongoDB, điều kiện và cập nhật có thể được thực hiện nguyên tử trong phạm vi được hỗ trợ. Hai request cùng `version=7` tranh chấp: chỉ request có điều kiện còn đúng tại thời điểm cập nhật được áp dụng. Tuy vậy, `modifiedCount=0` chưa phân biệt được **đơn không tồn tại**, **đã đổi trạng thái**, **version cũ** hay **lần ghi trước của cùng request đã thành công nhưng response bị mất**.

Nếu thao tác có tác dụng phụ hoặc retry, thiết kế **idempotency key**, expectedVersion và kết quả từ nguồn có thẩm quyền. Không dùng một truy vấn `find` kiểm tra version trước rồi `updateOne` không điều kiện: sẽ tái tạo lỗi TOCTOU.

## 14. Kiểm thử semantics và kiểu của bộ lọc

### 14.1. Tập dữ liệu test cố ý khó

~~~javascript
db.test_orders.insertMany([
  {
    _id: ObjectId("6749d7a1234567890abcde01"),
    tenantId: "TENANT-A", status: "PAID",
    totalMinor: NumberLong("200000"),
    createdAt: ISODate("2026-11-01T00:00:00Z"),
    items: [
      { sku: "BOOK-01", quantity: 1 },
      { sku: "PEN-02",  quantity: 9 }
    ],
    paidAt: null
  },
  {
    _id: ObjectId("6749d7a1234567890abcde02"),
    tenantId: "TENANT-A", status: "PENDING",
    totalMinor: NumberLong("199999"),
    createdAt: ISODate("2026-11-30T23:59:59Z"),
    items: [{ sku: "BOOK-01", quantity: 6 }]
    // Không có paidAt
  },
  {
    _id: ObjectId("6749d7a1234567890abcde03"),
    tenantId: "TENANT-B", status: "PAID",
    totalMinor: NumberLong("500000"),
    createdAt: ISODate("2026-11-15T10:00:00Z")
  }
]);
~~~

**Chỉ chạy ví dụ trên database kiểm thử.** Collection `test_orders` minh họa sự khác biệt null/missing, tenant, giá trị tại biên, và hai điều kiện trên array.

### 14.2. Ma trận kiểm thử quan trọng

| Trường hợp | Điều kiện | Kỳ vọng |
|---|---|---|
| Phân quyền tenant | Truy vấn tenant A với `status=PAID` | Không bao giờ trả document tenant B |
| Biên số | `minTotalMinor=200000` | Khớp giá trị bằng 200000, loại 199999 |
| Biên ngày | `from=2026-11-01T00:00:00Z` | Bao gồm document đúng tại `from` |
| Biên ngày kết thúc | `to=2026-12-01T00:00:00Z` | Không bao gồm document tại đúng `to` |
| Sai kiểu ID | Chuỗi hex 24 ký tự dùng như BSON String | Không khớp ObjectId; phải parse đúng kiểu |
| Null so với missing | `{paidAt:null}` so với `{$type:10}` | Hai truy vấn có thể trả khác nhau |
| Array cross-element | `items.sku=BOOK-01` + `items.quantity>=5` | Có thể khớp do hai phần tử khác nhau |
| `elemMatch` | Cùng một item `BOOK-01` có quantity>=5 | Chỉ khớp khi cả hai thuộc cùng phần tử |
| Status không hợp lệ | `status=UNKNOWN` | Reject từ validator trước khi gọi DB |
| Operator injection | `status={"$ne":null}` | Reject kiểu JSON object khi DTO yêu cầu chuỗi |
| `$in` quá lớn | 10.000 mã SKU | Reject do vượt hạn mức endpoint |
| Sort không được hỗ trợ | `sort=secretField` | Reject, không đưa raw field vào database |
| Pagination trùng thời gian | Hai document cùng `createdAt` | Dùng `_id` phá hòa, cursor ổn định |
| Retry update | Hai lệnh cùng `expectedVersion` | Không ghi đè state từ lệnh đã thắng |

### 14.3. Unit test và integration test khác nhau

**Unit test** cho `OrderQueryFactory.build(...)` kiểm tra validation, danh sách filter, field được phép và dữ liệu typed. Có thể serialize BSON filter thông qua codec registry của driver để so cấu trúc logic, tránh khẳng định sai về cách Java builder tối ưu hóa biểu thức.

**Integration test** trên phiên bản MongoDB phù hợp cần xác minh kết quả query thực: cách khớp `null`/missing, mảng với `elemMatch`, ObjectId vs String, date precision, collation, index và `explain`. Mock collection không chứng minh được query planner hoặc semantics trên server.

Không nên viết test mà tất cả document đều có cùng kiểu chuẩn duy nhất rồi kết luận filter an toàn với dữ liệu legacy. Hãy cố ý tạo trường bị thiếu, BSON Long/Int khác nhau, mảng nhiều phần tử và các ngày ngay sát ranh giới.

## 15. Lỗi thường gặp và checklist review code

| Lỗi | Biểu hiện | Cách sửa |
|---|---|---|
| Ghép JSON/BSON query bằng string | Sai escape, có thể bị điều khiển operator | DTO cố định + `Filters`/codec |
| Truyền raw JSON object làm value | `$ne`/`$or` đổi ngữ nghĩa truy vấn | Validate đúng scalar/list type; không nhận operator từ client |
| Lọc `_id` String khi lưu ObjectId | Không tìm thấy document dù ID trông giống nhau | Parse và lưu đúng BSON type |
| So sánh ngày dạng String | Khoảng ngày sai hoặc query không dùng index theo date | `Instant` → `Date`, kiểm tra timezone/precision |
| Dùng `double` với tiền | Sai số, điều kiện ở biên không ổn định | Long minor units/Decimal128 theo hợp đồng |
| Để client chọn tên field trong query | Đọc/sort theo trường nhạy cảm, tăng tải | Allowlist/enum field và sort |
| Đặt tenant chỉ trong một nhánh OR | Có thể lộ dữ liệu tenant khác | Bao toàn bộ OR bằng AND tenant tin cậy |
| `eq(field,null)` để kiểm tra explicit null | Khớp cả field thiếu | Dùng `$type:10` hoặc schema rõ |
| Nhiều điều kiện dotted path lên cùng array | Khớp hai phần tử khác nhau | Dùng `$elemMatch` |
| Regex không escape/không giới hạn | Regex injection và truy vấn chậm | Literal prefix, quota, search index khi phù hợp |
| Không có `limit`/index | COLLSCAN lớn, hết tài nguyên | Giới hạn request, sort, projection, `explain` |
| Tạo filter động nhưng không xét nhánh rỗng | Có thể thành scan toàn collection | Điều kiện tenant bắt buộc và chính sách filter tối thiểu |
| `skip` lớn và sort không ổn định | Trang chậm, trùng/bỏ sót | Keyset pagination, phá hòa bằng `_id` |
| Kiểm tra version bằng FIND rồi ghi không điều kiện | Lost update | Dùng `updateOne` với expectedVersion trong filter |

Checklist trước khi merge:

1. **Trường và operator** có được chọn từ code/allowlist, không từ raw query của client?
2. **Tenant và quyền** có bao toàn bộ biểu thức, đặc biệt các nhánh `OR`?
3. **Kiểu BSON** có đúng: ObjectId, UUID, String, Int64, Decimal128, Date, null?
4. **Giới hạn** có đủ: kích thước request, `$in`/`$or`, khoảng ngày, regex, limit, deadline?
5. **Mảng và nested field** có dùng `$elemMatch` khi phải khớp cùng phần tử?
6. **Sort và pagination** có thứ tự ổn định, cursor an toàn và không scan quá lớn?
7. **Index phù hợp** đã được đo bằng `explain` trên dữ liệu giống production?
8. **Test** có trường thiếu/null, mixed type legacy, các biên thời gian và tenant khác?
9. **Đọc/ghi cạnh tranh** có dùng điều kiện version/transaction đúng khi filter được dùng để cập nhật?

**Kết luận:** Một MongoDB query an toàn và đúng không bắt đầu từ chuỗi JSON được ghép, mà từ **hợp đồng đầu vào có kiểu**, **ngữ cảnh phân quyền đáng tin cậy**, **biểu thức BSON do ứng dụng kiểm soát** và **kiểm thử với index/query plan thực**. `Filters` giúp Java biểu đạt equality, range, logic, mảng, null và ObjectId rõ ràng; nhưng hiệu quả cuối cùng còn phụ thuộc thiết kế schema, cách lưu BSON, việc giới hạn tài nguyên, xử lý concurrency và quyền truy cập của từng người dùng.
