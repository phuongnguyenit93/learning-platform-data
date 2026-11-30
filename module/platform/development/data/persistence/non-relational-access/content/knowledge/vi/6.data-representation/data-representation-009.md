# Định danh tài liệu hoặc bản ghi và chuyển đổi định dạng khóa

Trong ứng dụng Java truy cập NoSQL, một đối tượng nghiệp vụ có thể có định danh **customerId = 6f9f2d4e-94d3-47bd-94a4-55853e534d35**, nhưng khi đi qua từng kho dữ liệu, định danh đó xuất hiện dưới những dạng khác nhau: trường **_id** của MongoDB, một phần tên key Redis, một cột **uuid** của Cassandra hoặc thuộc tính **customerId** trên node Neo4j. Nếu không quy định rõ cách mã hóa và giải mã, ứng dụng có thể lưu được dữ liệu nhưng không đọc lại được, tạo bản ghi trùng hoặc liên kết sai đối tượng.

Bài thuộc chương **Biểu diễn dữ liệu** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trọng tâm là cách Java định danh tài liệu/bản ghi, chuyển đổi khóa giữa bộ nhớ ứng dụng và document, key-value, wide-column, graph; đồng thời cân nhắc chỉ mục, tính duy nhất, nhất quán, giao dịch, mở rộng và xử lý lỗi của MongoDB, Redis, Cassandra, Neo4j.

Sau bài này, bạn có thể:

- Phân biệt **định danh nghiệp vụ**, **định danh kỹ thuật**, **khóa lưu trữ** và **khóa phân vùng/truy vấn**.
- Chọn kiểu định danh Java và quy tắc biểu diễn ổn định ở ranh giới API, message và database.
- Chuyển đúng kiểu khóa giữa **String**, **UUID**, MongoDB **ObjectId**, Redis key, Cassandra **uuid** và thuộc tính Neo4j.
- Nhận diện lỗi phát sinh từ sai kiểu BSON, mất số 0 đầu, sai namespace, khóa trùng, chuẩn hóa không nhất quán hoặc dùng ID nội bộ làm ID lâu dài.
- Thiết kế migration, đối soát và kiểm thử vòng đi–về (round-trip) của định danh.

## 1. Trước hết: một “ID” có thể phục vụ nhiều vai trò

| Khái niệm | Mục đích | Ví dụ | Độ ổn định cần có |
| --- | --- | --- | --- |
| **Định danh nghiệp vụ (business/domain ID)** | Xác định một thực thể mà nghiệp vụ quan tâm | Mã khách hàng, orderId, accountId | Ổn định theo vòng đời thực thể và các quy tắc nghiệp vụ |
| **Định danh kỹ thuật** | Tham chiếu một bản ghi/tài liệu cụ thể trong hệ | MongoDB ObjectId, ID tạo bởi ứng dụng | Phụ thuộc cách thiết kế; có thể trùng với domain ID hoặc tách riêng |
| **Khóa lưu trữ/lookup key** | Cho phép engine tìm phần dữ liệu cần đọc/ghi | MongoDB _id, Redis key, Cassandra primary key, thuộc tính Neo4j được lập chỉ mục | Phải đúng kiểu, phạm vi duy nhất và quy tắc tra cứu của engine |
| **Partition key** | Quyết định nhóm dữ liệu/đường phân phối trong hệ phân vùng | Cassandra tenant_id, MongoDB shard key nếu sharding | Phù hợp truy vấn và phân bố tải; không nhất thiết là ID của một bản ghi |
| **Khóa liên kết/tham chiếu** | Nối thực thể giữa các bản ghi/kho dữ liệu | order.customerId, relationship tới Account | Cần thống nhất namespace, loại thực thể, phạm vi tenant và semantics |
| **Khóa idempotency** | Phát hiện một thao tác bị gửi lặp | requestId, paymentOperationId | Ổn định theo *thao tác*, không thay thế ID của thực thể |

Ví dụ, một đơn hàng có **orderId** riêng, chứa **customerId** để chỉ khách hàng, còn một thao tác tạo đơn có **requestId** để chống gửi trùng. Ba định danh này giải quyết ba vấn đề khác nhau. Không nên dùng cùng một ID cho tất cả chỉ vì đều có kiểu Java **String**.

**Phạm vi duy nhất** cũng rất quan trọng: mã **C-001** có thể duy nhất toàn hệ thống hoặc chỉ duy nhất **trong một tenant**. Nếu chỉ duy nhất trong tenant, khóa logic thực sự là cặp **(tenantId, customerId)**; bỏ tenant khi lập key Redis hoặc truy vấn Neo4j có thể gây trộn dữ liệu giữa khách hàng của các tổ chức.

## 2. Một mô hình tổng quát cho quá trình chuyển đổi

~~~mermaid
flowchart LR
    A["ID ở API / message"] --> B["Kiểm tra và chuẩn hóa theo hợp đồng"]
    B --> C["Domain ID trong Java"]
    C --> D{"Adapter của kho dữ liệu"}
    D --> E["MongoDB: _id / BSON"]
    D --> F["Redis: namespace + encoded key"]
    D --> G["Cassandra: partition + clustering key"]
    D --> H["Neo4j: thuộc tính ID + constraint"]
    E --> I["Đọc / giải mã lại"]
    F --> I
    G --> I
    H --> I
    I --> J["Domain ID trong Java"]
~~~

Một hợp đồng chuyển đổi tốt cần đáp ứng:

1. **Đơn ánh trong phạm vi đã chọn:** hai định danh hợp lệ khác nhau không bị chuyển thành cùng một khóa.
2. **Có thể khôi phục hoặc tra cứu lại:** biết cách chuyển ID Java sang giá trị lưu trữ và ngược lại khi cần.
3. **Ổn định:** quy tắc không phụ thuộc locale, múi giờ, phiên bản ứng dụng hoặc cách nối chuỗi tùy hứng.
4. **Rõ kiểu:** BSON ObjectId, BSON String và CQL uuid không bị đánh đồng vì có cách hiển thị tương tự.
5. **Rõ phạm vi duy nhất:** tên loại thực thể, tenant, môi trường và version encoding được xác định.
6. **Phù hợp truy vấn:** một ID tốt về mặt hiển thị chưa chắc là partition key tốt về mặt phân bố tải.

Với domain ID kiểu UUID, ví dụ có thể dùng **UUID** trong Java; ở API JSON biểu diễn bằng chuỗi chuẩn **8-4-4-4-12** ký tự hex, ở Cassandra lưu **uuid**, ở MongoDB lưu chuỗi UUID tại **_id**, ở Neo4j lưu chuỗi thuộc tính **customerId**, và ở Redis mã hóa vào tên key. Đây là **một lựa chọn thiết kế nhất quán**, không phải quy tắc mặc định của mọi hệ NoSQL.

## 3. Chọn ID trước khi chọn định dạng lưu trữ

| Kiểu ID | Ưu điểm | Cần lưu ý |
| --- | --- | --- |
| **Số nguyên tăng dần** | Dễ đọc, dễ debug, thường gọn | Cần cơ chế cấp phát duy nhất; có thể lộ thứ tự/tổng lượng; chuyển qua JSON/JavaScript phải tránh mất chính xác với số nguyên lớn |
| **UUID** | Có thể cấp phát phía ứng dụng, không cần bộ đếm tập trung, có hỗ trợ kiểu tương ứng trong Java/Cassandra | Phân biệt các biến thể UUID; không giả định UUID v4 có thứ tự thời gian; phải quy định kiểu lưu trữ ở từng engine |
| **MongoDB ObjectId** | Là kiểu BSON 12 byte, có thể được tạo ở client, thường dùng cho MongoDB _id | Không phải String; biểu diễn hex 24 ký tự chỉ là dạng văn bản; không dùng như business ID xuyên hệ một cách mặc định |
| **Mã nghiệp vụ dạng String** | Có thể mang ý nghĩa với người dùng và phù hợp quy trình hiện có | Cần hợp đồng về hoa/thường, Unicode, dấu cách, ký tự phân cách, độ dài và khả năng đổi mã |
| **ID có cấu trúc/tổ hợp** | Diễn đạt phạm vi tenant, loại dữ liệu hoặc phiên bản | Không nối chuỗi tùy hứng; cần encoding hoặc cấu trúc rõ để không gây va chạm |

Một thiết kế thường dễ bảo trì là dùng **ID kỹ thuật bất biến** cho tham chiếu nội bộ và lưu **mã nghiệp vụ hiển thị** thành thuộc tính riêng nếu mã có thể thay đổi. Ví dụ, thay đổi số điện thoại/email không nên buộc mọi đơn hàng và khóa cache phải thay ID.

Các ID có chứa thời gian hoặc dùng để tăng tính cục bộ lưu trữ cần được đánh giá riêng theo engine. Cassandra chú trọng phân bố partition và clustering; MongoDB có ảnh hưởng của chỉ mục và shard key; Redis có cân bằng slot trong cluster; graph cần điểm bắt đầu traversal. Không có một thuật toán tạo ID tối ưu cho mọi access pattern.

## 4. Quy tắc biểu diễn UUID trong Java

Nếu nhóm chọn UUID làm domain ID, hãy quy định rõ:

- API nhận UUID ở **dạng chuỗi chuẩn**, chấp nhận hay không chấp nhận chữ hex viết hoa theo hợp đồng.
- Trong mã Java sử dụng **java.util.UUID** thay vì chuyền một chuỗi không kiểm tra qua nhiều service.
- Khi chuyển thành String, dùng **uuid.toString()** để có biểu diễn chuẩn chữ thường; tránh **toUpperCase()** hoặc cắt dấu gạch nối tùy ý.
- Khi nhận đầu vào, kiểm tra cả cú pháp lẫn phạm vi dữ liệu, không dựa vào mọi cách parser nới lỏng cú pháp.
- Bảo đảm các converter cho cùng loại ID được sử dụng nhất quán ở tất cả các adapter.

Ví dụ codec ở ranh giới API:

~~~java
import java.util.UUID;

public final class CustomerIds {
    private CustomerIds() {}

    /** Nhận UUID chuẩn; cho phép hex hoa nhưng xuất ra dạng chữ thường. */
    public static UUID parse(String input) {
        if (input == null) {
            throw new IllegalArgumentException("Thiếu customerId");
        }
        UUID parsed;
        try {
            parsed = UUID.fromString(input);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("customerId không hợp lệ", ex);
        }
        if (!parsed.toString().equalsIgnoreCase(input)) {
            throw new IllegalArgumentException(
                "customerId phải ở dạng UUID chuẩn");
        }
        return parsed;
    }

    public static String format(UUID customerId) {
        return java.util.Objects.requireNonNull(customerId).toString();
    }
}
~~~

Giả sử input là **6F9F2D4E-94D3-47BD-94A4-55853E534D35**, hàm parse cho ra cùng UUID và format trả về chuỗi chữ thường **6f9f2d4e-94d3-47bd-94a4-55853e534d35**. Việc chấp nhận hai cách viết hoa/thường chỉ an toàn vì hợp đồng nói ID là UUID; **không tự áp dụng chuẩn hóa chữ thường cho mọi String ID**.

Một record Java có thể dùng:

~~~java
import java.util.UUID;

public record Customer(UUID id, String displayName) {}
~~~

Khi đi qua database, **adapter** chuyển kiểu cụ thể. Không buộc domain record phải dùng ObjectId chỉ vì một adapter lưu dữ liệu tại MongoDB.

## 5. MongoDB: _id là một giá trị BSON có kiểu

Mỗi document của MongoDB có trường **_id** và có chỉ mục duy nhất tương ứng. MongoDB có thể nhận nhiều loại giá trị _id được hỗ trợ, không bắt buộc mọi document phải dùng ObjectId. Mặc định nhiều đường tạo document/driver sử dụng ObjectId khi ứng dụng không cung cấp _id, nhưng đây không phải quy tắc để ép mọi domain ID về ObjectId.

### 5.1. Dùng domain UUID lưu thành BSON String

Giả sử collection **customers** được thiết kế để lưu UUID chuẩn dưới dạng **String** trong trường **_id**:

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.UUID;
import static com.mongodb.client.model.Filters.eq;

// customers là MongoCollection<Document> được inject dùng chung.
UUID customerId = UUID.randomUUID();
Document doc = new Document("_id", customerId.toString())
    .append("displayName", "An");
customers.insertOne(doc);

Document found =
    customers.find(eq("_id", customerId.toString())).first();
if (found != null) {
    UUID reloaded = CustomerIds.parse(found.getString("_id"));
    System.out.println(reloaded.equals(customerId)); // true
}
~~~

Ở đây **_id là BSON String**, dù nội dung có hình dạng UUID. MongoDB sẽ so sánh theo **kiểu BSON và giá trị thực**, nên truy vấn bằng đối tượng UUID được driver mã hóa thành kiểu nhị phân có thể không khớp với tài liệu có _id dạng String. Tương tự, truy vấn bằng ObjectId sẽ không khớp với _id vốn là chuỗi hex. Phải thống nhất codec đọc/ghi.

Việc lưu UUID thành BSON String phù hợp khi ưu tiên khả năng debug và dễ trao đổi với API; đổi lại, nó có chi phí lưu trữ và đặc điểm chỉ mục khác cách biểu diễn UUID bằng BSON Binary subtype 4. Nếu muốn lưu UUID dưới dạng binary, phải quy định **UUID representation**, cấu hình codec tương thích và thực hiện migration có chủ đích. Không trộn hai dạng trong cùng tập dữ liệu rồi giả định có thể tìm bằng một điều kiện duy nhất.

### 5.2. Dùng ObjectId: phân biệt 12 byte với 24 ký tự hex

Khi hệ thống chọn **ObjectId** làm _id kỹ thuật, một API có thể nhận ID ở dạng hex và adapter chuyển về ObjectId để truy vấn:

~~~java
import org.bson.types.ObjectId;
import java.util.regex.Pattern;

public final class MongoObjectIds {
    private static final Pattern HEX_24 =
        Pattern.compile("[0-9a-fA-F]{24}");

    private MongoObjectIds() {}

    public static ObjectId parseHex(String value) {
        if (value == null || !HEX_24.matcher(value).matches()) {
            throw new IllegalArgumentException("ObjectId hex không hợp lệ");
        }
        return new ObjectId(value);
    }

    public static String asHex(ObjectId id) {
        return java.util.Objects.requireNonNull(id).toHexString();
    }
}
~~~

~~~java
// Collection chứa _id là BSON ObjectId.
String idFromRequest = "673b9f77c4755e63d9b58a31";
ObjectId id = MongoObjectIds.parseHex(idFromRequest);
Document found = customers.find(eq("_id", id)).first();
~~~

**ObjectId("673b...")** và **String "673b..."** không có cùng kiểu BSON, dù giao diện hiển thị cùng các ký tự. Vì vậy không nên tự động chuyển mọi ID 24 ký tự hex thành ObjectId nếu collection đã lưu _id là String. Schema và hợp đồng API phải xác định kiểu trước.

MongoDB **_id** là định danh document; nếu doanh nghiệp có **customerCode** có thể đổi, hãy lưu ở field riêng và tạo chỉ mục/ràng buộc phù hợp. Một thao tác cập nhật không thể đơn giản đổi **_id** của document; việc thay định danh kỹ thuật thường đòi hỏi quy trình di chuyển và sửa tất cả tham chiếu.

### 5.3. Ánh xạ với Spring Data MongoDB

Với Spring Data, annotation và converter có thể ảnh hưởng kiểu trường _id. Nếu yêu cầu _id phải là **String UUID**, một cách tránh chuyển kiểu ngoài dự kiến là khai báo ánh xạ **@MongoId(FieldType.STRING)** (kiểm tra phiên bản Spring Data đang sử dụng):

~~~java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "customers")
public record CustomerDocument(
    @MongoId(FieldType.STRING) String id,
    String displayName
) {}
~~~

Adapter chuyển **Customer.id()** sang **id.toString()** trước khi lưu và dùng **CustomerIds.parse(...)** khi đọc. Cần kiểm tra cách mapping hoạt động trên phiên bản Spring Data cụ thể. Đặc biệt, kiểu **String @Id** trong một số mapping của Spring Data MongoDB có thể được chuyển thành ObjectId nếu chuỗi hợp lệ, nên không nên chỉ nhìn kiểu Java **String** rồi kết luận BSON _id chắc chắn là String.

## 6. Redis: khóa là tên có cấu trúc, không chỉ một trường id

Redis thường tra cứu từ **key**. Key có thể ở dạng chuỗi/byte, và ứng dụng Java cần một quy tắc mã hóa nhất quán để cùng một định danh luôn tạo cùng tên key.

Một quy tắc thực tế:

**<loại dữ liệu>:<phiên bản>:<tenant>:<ID đã mã hóa>**

Ví dụ, key cho hồ sơ khách hàng có thể là **customer:v1:t:...:id:...**. Phần namespace giúp tránh xung đột với session, cart hoặc counter; phiên bản cho phép chuyển cách biểu diễn theo kế hoạch. Cần quy định quy tắc cho cả **tenantId** và **customerId**, không nối đầu vào chưa kiểm soát bằng ký tự phân cách.

### 6.1. Mã hóa chuỗi thành một thành phần key

Ví dụ dùng Base64 URL-safe không padding để mã hóa UTF-8 của một thành phần ID:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class RedisKeyCodec {
    private RedisKeyCodec() {}

    private static String part(String raw) {
        Objects.requireNonNull(raw, "ID không được null");
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(raw.getBytes(StandardCharsets.UTF_8));
    }

    public static String customerKey(String tenantId, String customerId) {
        return "customer:v1:t:" + part(tenantId)
            + ":id:" + part(customerId);
    }

    public static String decodePart(String encoded) {
        byte[] bytes = Base64.getUrlDecoder().decode(encoded);
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

Đối với hai giá trị **tenantId = "north:1"** và **customerId = "C:001"**, dấu **:** bên trong ID sẽ được mã hóa thành ký tự khác, tránh làm parser hiểu nhầm ranh giới namespace. Base64 URL-safe cho ánh xạ có thể đảo ngược của chuỗi UTF-8, **không phải mã hóa bảo mật**. Vì vậy không đưa token bí mật, password hoặc PII nhạy cảm vào key chỉ vì đã Base64 hóa.

Ví dụ dùng Spring Data Redis:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

// redis là StringRedisTemplate do Spring quản lý.
String key = RedisKeyCodec.customerKey(
    "tenant-01", "6f9f2d4e-94d3-47bd-94a4-55853e534d35"
);
redis.opsForValue().set(key, "active", Duration.ofMinutes(30));
String loaded = redis.opsForValue().get(key);
~~~

TTL ở đây là chính sách của ví dụ, không phải thành phần của định danh. Cùng một key với TTL khác vẫn trỏ tới cùng mục dữ liệu; thay cách mã hóa key cần tính đến key cũ và thời hạn còn lại.

Nếu sử dụng Redis Cluster, chuỗi trong dấu **{...}** có thể được dùng làm **hash tag** để điều khiển hash slot. Chỉ dùng hash tag có chủ đích khi các thao tác nhiều key thực sự cần ở cùng slot; gom quá nhiều key về một slot có thể tạo điểm nóng. Không đưa ký tự từ input chưa kiểm soát trực tiếp vào biểu thức hash tag.

### 6.2. Những quy tắc namespace cần chốt

| Quyết định | Ví dụ quy ước | Vì sao |
| --- | --- | --- |
| Loại đối tượng | **customer**, **session**, **rate-limit** | Tránh một ID trùng tên làm ghi đè dữ liệu khác loại |
| Phiên bản encoding | **v1**, **v2** | Hỗ trợ migration key format từng giai đoạn |
| Phạm vi tenant | **t:<encodedTenant>** | Không trộn ID giống nhau giữa các tenant |
| Định dạng ID | UUID canonical hoặc encoded String | Tránh đổi hoa/thường, dấu phân cách và Unicode tùy hứng |
| Độ dài key | Giới hạn và kiểm soát input | Key quá dài tăng chi phí bộ nhớ/mạng |
| Dữ liệu nhạy cảm | Không đưa raw secret/PII vào key; dùng token ngẫu nhiên hoặc phép băm có khóa nếu bài toán cần | Key có thể xuất hiện trong log, metrics, diagnostic |

Không nên chuẩn hóa mọi String ID bằng **trim()** hoặc **toLowerCase()** mà không có hợp đồng. Nếu ID **"A 1"** và **"A1"** có nghĩa khác nhau thì xóa dấu cách sẽ làm mất định danh.

## 7. Cassandra: PRIMARY KEY gồm partition key và clustering columns

Với Cassandra, nói “ID bản ghi” mà không xem **PRIMARY KEY** có thể gây hiểu lầm. Khóa chính CQL có thể gồm **partition key** và **clustering columns**. Partition key quyết định vị trí dữ liệu; clustering columns xác định thứ tự và sự khác biệt của các hàng trong partition.

Ví dụ thiết kế bảng đọc sự kiện theo tenant và thời gian:

~~~sql
CREATE TABLE activity.events_by_tenant (
    tenant_id uuid,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

Trong bảng này:

- **tenant_id** là partition key.
- **occurred_at** và **event_id** là clustering columns.
- Một hàng được định danh bởi **(tenant_id, occurred_at, event_id)**, không chỉ riêng **event_id**.
- Hai hàng có cùng event_id nhưng khác thời điểm hoặc tenant vẫn có thể cùng tồn tại.
- Mọi sự kiện của một tenant vào cùng một partition theo schema ví dụ; nếu tenant có khối lượng sự kiện lớn, phải đánh giá kích thước partition/hot partition và có thể thêm bucket thời gian vào partition key.

Java Driver nên truyền giá trị **UUID** đúng kiểu CQL **uuid**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;

// session là CqlSession dùng chung đã tạo trong bootstrap.
UUID tenantId = CustomerIds.parse(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35"
);
UUID eventId = UUID.randomUUID();
Instant occurredAt = Instant.now();

PreparedStatement insert = session.prepare(
    "INSERT INTO activity.events_by_tenant "
        + "(tenant_id, occurred_at, event_id, payload) "
        + "VALUES (?, ?, ?, ?)"
);
session.execute(insert.bind(
    tenantId, occurredAt, eventId, "customer.created"
));
~~~

Kiểu CQL **uuid** và **text** là khác nhau: một câu truy vấn đặt **String** vào vị trí cột uuid qua driver có thể thất bại khi mã hóa/binding. Cần parse String từ API thành Java UUID *trước* khi bind. Nếu schema dùng **timeuuid**, phải cung cấp giá trị đúng semantics của time-based UUID; **UUID.randomUUID()** thường tạo UUID phiên bản 4 và không được coi là timeuuid chỉ vì cùng class Java UUID.

### 7.1. Truy vấn phải bắt đầu từ access pattern

Nếu cần lấy sự kiện theo tenant trong khoảng thời gian, bảng trên có thể hỗ trợ:

~~~java
PreparedStatement select = session.prepare(
    "SELECT occurred_at, event_id, payload "
        + "FROM activity.events_by_tenant "
        + "WHERE tenant_id = ? "
        + "AND occurred_at >= ? AND occurred_at < ?"
);

var rows = session.execute(select.bind(
    tenantId, fromInclusive, toExclusive
));
~~~

Giả sử **fromInclusive** và **toExclusive** là **Instant** hợp lệ, và cột thời gian dùng **timestamp**. Việc lấy một sự kiện chỉ bằng **event_id** cần một bảng/đường lookup phù hợp khác; Cassandra không tự biến cột clustering này thành chỉ mục toàn cục. Thay đổi kiểu ID hay partition key là **thay đổi data model và migration**, không chỉ đổi một converter Java.

## 8. Neo4j: dùng thuộc tính nghiệp vụ ổn định thay vì ID nội bộ

Neo4j lưu node và relationship trong property graph. Để định danh một node **Customer** xuyên request và môi trường, có thể dùng thuộc tính **customerId** do ứng dụng sở hữu và tạo constraint duy nhất:

~~~cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE;
~~~

Constraint bảo đảm không có hai node **Customer** mang cùng giá trị **customerId** trong phạm vi database theo semantics constraint. **Uniqueness** không tự yêu cầu mọi node phải có thuộc tính đó; nếu nghiệp vụ đòi thuộc tính luôn hiện diện, cần kiểm tra khi ghi và dùng ràng buộc phù hợp với edition/phiên bản.

Một thao tác Java qua Neo4j Java Driver:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import java.util.UUID;

// driver là Neo4j Driver dùng chung.
UUID customerId = UUID.randomUUID();
try (Session neo4jSession = driver.session()) {
    neo4jSession.executeWrite(tx -> {
        tx.run(
            "MERGE (c:Customer {customerId: $id}) "
                + "SET c.displayName = $name",
            Values.parameters(
                "id", customerId.toString(),
                "name", "An"
            )
        ).consume();
        return null;
    });
}
~~~

Nếu toàn hệ thống dùng domain UUID canonical String, thuộc tính **customerId** của Neo4j nên dùng đúng chuỗi đó. Nếu ID chỉ duy nhất **trong tenant**, cần thiết kế khóa logic **(tenantId, customerId)** và ràng buộc duy nhất tương ứng; không tạo constraint riêng trên customerId nếu giá trị được phép trùng giữa các tenant.

**Không sử dụng hàm id(n) hay elementId(n) như domain ID bền vững xuyên dữ liệu export/import hoặc thao tác tái tạo node.** Các định danh do Neo4j quản lý có phạm vi và vòng đời riêng; khi dữ liệu được di chuyển hoặc node bị xóa rồi tạo lại, chúng không phải hợp đồng tham chiếu nghiệp vụ. Nếu API gửi ID cho client giữ lâu dài, hãy gửi **customerId** ổn định do ứng dụng quản lý.

Quan hệ có thể nối các node theo pattern:

~~~cypher
MATCH (a:Customer {customerId: $fromId})
MATCH (b:Customer {customerId: $toId})
MERGE (a)-[:KNOWS]->(b);
~~~

Cách tìm node bắt đầu bằng thuộc tính có constraint/index phù hợp. Khi nhiều thao tác đồng thời tạo quan hệ, phải kiểm tra semantics của MERGE và ranh giới transaction; không dùng giá trị ID như một cách thay thế cho việc kiểm soát cập nhật đồng thời.

## 9. Cùng một khách hàng trên bốn kho dữ liệu: bản đồ khóa

Giả sử khách hàng có UUID **6f9f2d4e-94d3-47bd-94a4-55853e534d35** và tenant **tenant-01**. Các adapter có thể biểu diễn định danh như sau:

| Nơi lưu | Định danh/khóa tại hệ đó | Kiểu thực tế | Truy vấn theo ID |
| --- | --- | --- | --- |
| Java domain | **UUID customerId** | java.util.UUID | So sánh UUID đúng kiểu |
| API JSON | **"6f9f2d4e-94d3-47bd-94a4-55853e534d35"** | JSON string | Parse + validation thành UUID |
| MongoDB | **_id** chứa chuỗi UUID | BSON String | eq("_id", customerId.toString()) |
| Redis | **customer:v1:t:<encodedTenant>:id:<encodedId>** | Redis String key | Tạo lại khóa từ cùng codec |
| Cassandra | **tenant_id** và **customer_id** | CQL uuid/uuid theo schema | Bind UUID theo partition/primary key được thiết kế |
| Neo4j | **Customer.customerId** và **Customer.tenantId** | Property String | MATCH theo property, dùng unique constraint theo phạm vi |

Bảng là **một ví dụ kiến trúc có chủ đích**; Cassandra có thể cần bảng theo access pattern khác, và MongoDB có thể dùng ObjectId riêng thay vì UUID tại _id. Nếu lựa chọn khác, phải định nghĩa mapping hai chiều và lưu bảng ánh xạ khi cần. Không thể mong một chuỗi UUID sẽ tự có cùng kiểu dữ liệu và cách truy cập ở mọi engine.

### Một bản ghi mapping cần tách ID nguồn và ID đích

Khi hệ thống cũ sử dụng MongoDB ObjectId, trong khi domain mới chuyển sang UUID, có thể cần bảng ánh xạ:

| oldMongoObjectId | newCustomerUuid | trạng thái |
| --- | --- | --- |
| 673b9f77c4755e63d9b58a31 | 6f9f2d4e-94d3-47bd-94a4-55853e534d35 | Đã chuyển |

Bảng này cho phép giữ một UUID ổn định khi nhiều tài liệu cũ tham chiếu cùng ObjectId. **Không tạo UUID mới mỗi lần đọc cùng một ObjectId**. Nếu không duy trì ánh xạ ổn định, các sự kiện, đơn hàng và cache có thể cùng trỏ tới những “khách hàng khác nhau” dù xuất phát từ một hồ sơ.

## 10. Các lỗi chuyển đổi ID thường gặp

| Lỗi | Ví dụ | Hậu quả | Cách phòng tránh |
| --- | --- | --- | --- |
| **Sai kiểu BSON** | MongoDB _id là ObjectId nhưng query bằng String | Không tìm thấy tài liệu | Kiểm tra schema/codec và query đúng kiểu |
| **Mất số 0 ở đầu** | Mã "00042" bị parse thành số 42 | Không tìm được key hoặc đụng mã khác | Giữ String nếu số 0 có ý nghĩa |
| **Không nhất quán hoa/thường** | "AC-7" và "ac-7" bị coi giống nhau sau lowercase | Gộp hai ID có nghĩa khác nhau | Chốt quy tắc case-sensitive trước khi chuẩn hóa |
| **Va chạm khi nối chuỗi** | tenant="a:b", id="c" và tenant="a", id="b:c" | Hai cặp đầu vào tạo tên key giống nhau nếu nối tùy hứng | Mã hóa từng thành phần hoặc dùng cấu trúc có độ dài |
| **Bỏ tenant trong khóa** | customerId giống nhau ở hai tenant | Rò hoặc ghi đè dữ liệu giữa tenant | Định nghĩa scope đầy đủ và ràng buộc quyền truy cập |
| **Dùng ID nội bộ Neo4j** | Lưu elementId lâu dài trong hệ khác | Tham chiếu không bền sau thao tác vòng đời/di chuyển | Dùng thuộc tính domain ID ổn định |
| **Dùng UUID sai CQL type** | Bind String vào cột uuid hoặc UUID v4 cho timeuuid | Lỗi type/binding hay sai semantics | Parse đúng UUID, chọn CQL uuid/timeuuid có chủ đích |
| **Chuẩn hóa Unicode tùy nơi** | Một service NFC, service khác giữ raw string | Hai key được nhìn “giống” nhưng bytes khác nhau | Quy định normalization và áp dụng trước khi ghi |
| **Ép số nguyên lớn qua floating point** | ID 64-bit đưa qua JavaScript Number | Mất độ chính xác, có thể đổi định danh | Trao đổi ID lớn dưới dạng chuỗi hoặc kiểu bảo toàn chính xác |
| **Thay key format không có migration** | v1 ghi một key, v2 chỉ đọc key mới | Mất khả năng tra cứu dữ liệu cũ | Dual-read/migrate/đối soát rồi kết thúc v1 theo kế hoạch |

**Bảo mật:** ID không nên bị hiểu là bằng chứng người gọi có quyền truy cập. Dù biết UUID hay ObjectId của người khác, API vẫn phải xác thực và kiểm tra quyền theo tenant/ngữ cảnh. Các ID tuần tự hoặc đoán được làm việc liệt kê dễ hơn nhưng ID ngẫu nhiên cũng không thay được authorization.

## 11. Tác động của định danh đến chỉ mục, phân vùng và giao dịch

Một khóa dùng đúng kiểu chưa chắc đã là khóa truy cập hiệu quả:

- **MongoDB:** _id được index; các lookup theo business code khác cần index riêng. Nếu dùng sharding, lựa chọn shard key ảnh hưởng định tuyến và phân phối tải; không mặc định dùng _id là shard key tối ưu cho mọi query.
- **Redis:** tên key ảnh hưởng bộ nhớ và cách tổ chức namespace; trong Redis Cluster, hash slot và thao tác nhiều key có các ràng buộc riêng. ID quá dài tăng chi phí và có thể lộ thông tin trong log.
- **Cassandra:** partition key ảnh hưởng vị trí dữ liệu và kích thước partition. Chọn tenant duy nhất làm partition key trong hệ có tenant khổng lồ có thể tạo hot/large partition; cần bucketing hoặc bảng truy vấn khác.
- **Neo4j:** business ID cần index/constraint để tìm node bắt đầu. Hiệu năng tìm quan hệ còn phụ thuộc bậc node, hướng relationship, mẫu truy vấn và số bước traversal.

Tính duy nhất và thao tác tạo dữ liệu cũng khác nhau. MongoDB _id có ràng buộc duy nhất; Redis **SET** thông thường có thể ghi đè key nếu không dùng điều kiện **NX**; Cassandra **INSERT** mặc định có semantics upsert với primary key và không tự cấm ghi lại cùng key; Neo4j **MERGE** phải đi kèm constraint phù hợp nếu cần bảo đảm tính duy nhất dưới cạnh tranh. Không thể chuyển một câu **create-if-absent** từ hệ này sang hệ khác bằng cách đổi cú pháp mà bỏ qua semantics.

### ID thực thể và ID thao tác khi retry

Giả sử client gửi request tạo đơn, server đã ghi thành công nhưng phản hồi bị timeout. Nếu thử lại bằng một **orderId mới**, ứng dụng có thể tạo hai đơn. Thiết kế có thể yêu cầu client gửi cùng **idempotencyKey** qua các lần retry, rồi server gắn khóa đó với kết quả thao tác và kiểm tra bằng cơ chế nguyên tử của engine.

**orderId** chỉ định thực thể; **idempotencyKey** chỉ định *lần yêu cầu nghiệp vụ*. Hai ID có thể khác nhau. Một khóa UUID ngẫu nhiên không tự động làm thao tác an toàn nếu không có ràng buộc duy nhất, xử lý cạnh tranh và chính sách lưu khóa.

## 12. Quy trình chuyển định dạng khóa khi hệ đang hoạt động

Ví dụ MongoDB đang dùng ObjectId cho customer nhưng API mới muốn UUID chung giữa MongoDB, Redis và Neo4j. Quy trình nên theo các bước:

1. **Kiểm kê:** xác định nơi ID cũ xuất hiện — _id, reference field, API URL, event, Redis key, cache, batch, log, khóa ngoại logic ở các hệ khác.
2. **Chốt hợp đồng ID mới:** định nghĩa ai cấp phát, phạm vi duy nhất, kiểu lưu trữ và biểu diễn ở API; xác định ID cũ có còn tồn tại như alias không.
3. **Tạo ánh xạ ổn định:** mỗi old ID được gán đúng một new ID, có chỉ mục và điều kiện không trùng. Giữ bảng mapping cho tới khi hết mọi tham chiếu cần dùng.
4. **Bổ sung đường đọc tương thích:** adapter chấp nhận ID mới và khi cần cho phép tra ID cũ qua mapping; tránh chuyển String thành ObjectId chỉ dựa vào hình dạng.
5. **Backfill dữ liệu và tham chiếu:** di chuyển theo batch, giới hạn tải, có checkpoint, khôi phục khi lỗi; không bỏ sót dữ liệu phát sinh khi quá trình đang chạy.
6. **Chuyển đường ghi:** tạo dữ liệu mới bằng ID mới, kiểm soát dual-write nếu có; định nghĩa nguồn dữ liệu chính và xử lý ghi một bên thất bại.
7. **Đối soát và cutover:** kiểm số lượng, tính duy nhất, liên kết, truy vấn và consistency, thử rollback; dừng đường cũ khi đã đủ bằng chứng.
8. **Thu hồi key/codec cũ:** chỉ xóa sau khi hết hạn tương thích, dữ liệu cache, message tồn đọng và retention theo chính sách.

~~~mermaid
flowchart TD
    A["ObjectId cũ và các tham chiếu"] --> B["Bảng ánh xạ ObjectId ↔ UUID"]
    B --> C["Backfill MongoDB / Redis / Neo4j"]
    C --> D["Adapter đọc được ID cũ và mới"]
    D --> E["Đối soát uniqueness, reference, behavior"]
    E --> F{"Đạt tiêu chí?"}
    F -- "Chưa" --> C
    F -- "Đạt" --> G["Chuyển đường ghi sang ID mới"]
    G --> H["Theo dõi, kết thúc hỗ trợ ID cũ"]
~~~

Việc chuyển khóa chính/định danh có thể ảnh hưởng dữ liệu đang ghi đồng thời. Không nên đổi trực tiếp kiểu trường _id hàng loạt rồi coi mọi tham chiếu đã tự cập nhật. Với các hệ phân tán, phải thử các trường hợp thông điệp đến trễ, ghi lặp và lỗi một phần.

### Ví dụ đổi Redis key từ v1 sang v2

Trong giai đoạn chuyển tiếp, có thể áp dụng **read v2 trước, nếu chưa có thì read v1**, sau đó copy giá trị sang v2 với TTL còn lại phù hợp. Không phải cứ copy giá trị là đủ: cache/session có thể có expiry, version, dữ liệu đang được cập nhật và yêu cầu xóa đồng thời.

Nếu v1 chứa thông tin không mã hóa và v2 mã hóa namespace, cần đảm bảo logic tạo key v1 chỉ phục vụ migration, rồi xóa theo chính sách. Bỏ hẳn v1 ngay có thể khiến mọi session/cache cũ không đọc được.

## 13. Kiểm thử chuyển đổi định danh

Một bộ test hợp lý cần kiểm chứng ở nhiều tầng:

| Cấp độ | Test quan trọng |
| --- | --- |
| **Codec thuần Java** | ID → encoding → decoding trả đúng giá trị ban đầu; kiểm tra null, Unicode, hoa/thường, dấu phân cách, số 0 đầu |
| **MongoDB integration** | Ghi với _id BSON String rồi đọc bằng String; ghi ObjectId rồi đọc bằng ObjectId; chứng minh hai kiểu không bị nhầm |
| **Redis integration** | Hai cặp tenant/id khác nhau tạo key khác nhau; TTL, NX hoặc điều kiện ghi có đúng semantics |
| **Cassandra integration** | Bind UUID vào cột uuid đúng, hàng nằm đúng partition, truy vấn theo clustering hợp lệ |
| **Neo4j integration** | Constraint/lookup theo business ID, duplicate create và referential behavior được kiểm soát |
| **Migration/contract** | Old ID và new ID ánh xạ 1–1; xử lý retry, dual-read, backfill, xóa và rollback |

Ví dụ test unit không cần database cho Redis key codec:

~~~java
String a = RedisKeyCodec.customerKey("a:b", "c");
String b = RedisKeyCodec.customerKey("a", "b:c");
if (a.equals(b)) {
    throw new AssertionError("Va chạm do nối key");
}

String original = "khách:hàng/01";
String encoded = java.util.Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(original.getBytes(java.nio.charset.StandardCharsets.UTF_8));
if (!RedisKeyCodec.decodePart(encoded).equals(original)) {
    throw new AssertionError("Codec không round-trip");
}
~~~

Đừng chỉ test “khóa tạo ra có tiền tố customer”. Điều phải chứng minh là **cùng ID tạo cùng khóa, ID khác nhau không đụng nhau trong phạm vi hỗ trợ và mọi adapter nhận đúng kiểu lưu trữ**.

## 14. Tình huống áp dụng và câu hỏi tự kiểm tra

**Tình huống 1 — MongoDB.** Collection có document **_id: ObjectId("673b9f77c4755e63d9b58a31")**, nhưng repository mới tìm bằng String **"673b9f77c4755e63d9b58a31"** và trả rỗng. Nguyên nhân có thể là gì? Cần kiểm tra những gì ở Spring Data mapping?

**Tình huống 2 — Redis.** Nhóm tạo key bằng cách nối **"customer:" + tenant + ":" + id**. Cho tenant/id lần lượt là **("a:b", "c")** và **("a", "b:c")**. Vì sao hai cặp này nguy hiểm? Đề xuất cách encoding.

**Tình huống 3 — Cassandra.** Bảng dùng **PRIMARY KEY ((tenant_id), occurred_at, event_id)**. Lập trình viên muốn tìm event theo **event_id** từ API và viết **WHERE event_id = ?**. Vì sao đây không phải một lookup tự nhiên của schema?

**Tình huống 4 — Neo4j.** API trả **elementId(node)** cho client để lưu lâu dài, rồi hệ thống chuyển dữ liệu sang instance Neo4j mới. Có thể giả định các ID cũ vẫn trỏ đúng node không? Cần thiết kế gì?

**Tình huống 5 — Chuyển đổi key.** Một ứng dụng từ ID chuỗi **"00042"** chuyển sang Java **long 42**, sau đó dùng ID đó để tạo Redis key. Điều gì có thể xảy ra?

**Tình huống 6 — Tính duy nhất.** Redis dùng **SET key value** và Neo4j dùng **MERGE** cho cùng domain ID; nhóm cho rằng cả hai mặc định bảo đảm không có tạo trùng dưới cạnh tranh. Nhận định này thiếu điều kiện gì?

**Tình huống 7 — Migration.** Có 200.000 tài liệu MongoDB ObjectId đã được tham chiếu trong nhiều order. Nhóm muốn gán UUID mới khi đọc mỗi customer, không lưu mapping. Vì sao cách này không giữ được định danh?

### Gợi ý trả lời

1. Giá trị hiển thị giống nhau nhưng **BSON ObjectId khác BSON String**. Kiểm tra kiểu _id thực tế, annotation và converter của Spring Data, phương thức query và cách chuyển ID ở adapter.
2. Cùng chuỗi **customer:a:b:c** có thể được tạo từ hai cặp khác nhau. Cần mã hóa từng thành phần độc lập hoặc dùng cấu trúc có độ dài/namespace rõ, đồng thời giữ tenant trong key.
3. Cassandra phân vùng theo **tenant_id**, thứ tự theo occurred_at/event_id. Chỉ biết event_id không cho phép định tuyến lookup theo partition key; cần thay access pattern hoặc thiết kế bảng tra cứu theo eventId.
4. Không. Phải dùng thuộc tính domain ID ổn định, lập constraint/index và quản lý mapping của ID cũ nếu đã phát ra ngoài hệ.
5. Mất các số 0 đầu, key mới khác key cũ; nếu mã dạng chuỗi có ngữ nghĩa riêng, các ID khác có thể bị gộp khi ép sang số.
6. Redis SET thông thường ghi đè key; muốn create-if-absent phải dùng điều kiện phù hợp. Neo4j MERGE cần constraint duy nhất và xử lý cạnh tranh/transaction đúng thiết kế; cả hai phải định nghĩa phạm vi duy nhất.
7. Mỗi lần đọc có thể tạo một UUID khác nhau cho cùng customer; mọi reference sẽ không ổn định. Cần ánh xạ một-một bất biến từ ObjectId sang UUID, backfill và đối soát.

## Ghi nhớ

**Định danh của thực thể phải được xác định ở mức nghiệp vụ; định dạng khóa trong từng engine là quyết định triển khai.** Java nên dùng kiểu có ý nghĩa rõ, chuyển đổi tại adapter và kiểm tra round-trip. MongoDB phân biệt BSON ObjectId với String; Redis cần namespace và encoding không va chạm; Cassandra đòi thiết kế khóa theo partition và clustering; Neo4j nên dựa trên thuộc tính ID ổn định với constraint thích hợp. Khi đổi định dạng hoặc đổi kho dữ liệu, phải bảo toàn ID, phạm vi duy nhất, liên kết và khả năng đọc dữ liệu lịch sử qua một kế hoạch migration có đối soát.
