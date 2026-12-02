# Khóa nghiệp vụ, định danh kỹ thuật và không gian tên

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **khóa nghiệp vụ** (business key), **định danh kỹ thuật** (technical identifier) và **không gian tên** (namespace), đồng thời xác định phạm vi duy nhất của mỗi loại.
- Chọn cách biểu diễn và tra cứu định danh khi ứng dụng Java dùng MongoDB, Redis, Cassandra hoặc Neo4j.
- Thiết kế cơ chế chống trùng khi tạo dữ liệu, đổi khóa nghiệp vụ, xử lý retry và đồng bộ nhiều mô hình đọc.
- Nhận diện các lỗi phổ biến về tenant isolation, chuẩn hóa khóa, phân vùng nóng, ràng buộc duy nhất và định danh bị thay đổi theo thời gian.

## 1. Ba khái niệm có vai trò khác nhau

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần truy cập dữ liệu NoSQL theo các mô hình document, key-value, wide-column và graph. Trước khi chọn driver hoặc câu truy vấn, ta cần trả lời: **Một thực thể được nhận diện bằng gì, và hai giá trị bằng nhau được xem là trùng trong phạm vi nào?**

Giả sử nền tảng bán hàng phục vụ nhiều cửa hàng. Một đơn hàng có dạng:

~~~json
{
  "_id": "550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0052",
  "status": "NEW",
  "total": 480000
}
~~~

Trong ví dụ:

- **Khóa nghiệp vụ** là mã đơn **SO-2026-0052**. Người dùng, bộ phận chăm sóc khách hàng và hệ thống bên ngoài dùng mã này để nói đến một đơn hàng.
- **Định danh kỹ thuật** là UUID lưu trong trường **_id**. Ứng dụng dùng nó để tham chiếu ổn định đến bản ghi, kể cả khi cách đặt mã đơn thay đổi.
- **Không gian tên** là ngữ cảnh **shop-a** (và có thể gồm môi trường, loại thực thể hoặc dịch vụ). Nó xác định phạm vi mà mã đơn có ý nghĩa; cửa hàng **shop-b** có thể cũng có đơn **SO-2026-0052**.

| Tiêu chí | Khóa nghiệp vụ | Định danh kỹ thuật | Không gian tên |
| --- | --- | --- | --- |
| Mục đích | Người dùng/hệ thống đối tác nhận biết thực thể | Hệ thống liên kết và tra cứu thực thể ổn định | Phân định phạm vi tên gọi, dữ liệu hoặc tài nguyên |
| Nguồn tạo | Quy tắc nghiệp vụ, bên ngoài hoặc người dùng | Thường do ứng dụng hoặc cơ sở dữ liệu sinh | Do kiến trúc hệ thống và ngữ cảnh xác thực quy định |
| Khả năng đổi | Có thể đổi theo chính sách nghiệp vụ | Thường phải giữ ổn định trong vòng đời thực thể | Thay đổi khi chuyển tenant, dịch vụ hoặc môi trường |
| Tính duy nhất | Phải nói rõ duy nhất **trong phạm vi nào** | Thường duy nhất trong tập thực thể hoặc toàn hệ thống | Bản thân namespace không phải ID của thực thể |
| Ví dụ | Mã đơn, mã thiết bị, số hợp đồng | UUID, MongoDB ObjectId, ULID | Tenant, collection, key prefix, keyspace |

**Không phải mọi khóa nghiệp vụ đều là khóa tự nhiên**. Mã đơn do ứng dụng phát hành có thể mang ý nghĩa nghiệp vụ nhưng vẫn là mã được sinh ra. Ngược lại, email hoặc số điện thoại nhìn có vẻ là khóa tự nhiên nhưng thường không đủ ổn định, có thể đổi chủ sở hữu và có các quy tắc chuẩn hóa phức tạp.

### 1.1. Khóa xác định một đối tượng khác với khóa truy cập kho dữ liệu

Một thực thể có thể có nhiều cách tìm đến:

~~~text
Tenant shop-a + mã đơn SO-2026-0052
                    |
                    | ánh xạ khóa nghiệp vụ
                    v
     Order ID 550e8400-e29b-41d4-a716-446655440000
                    |
                    | đọc hoặc cập nhật thực thể
                    v
               Bản ghi đơn hàng
~~~

Trong MongoDB, bản ghi có thể được truy cập bằng **_id** hoặc chỉ mục ghép của **tenantId + orderNo**. Trong Cassandra, *partition key* phải đi theo hình dạng truy vấn, nên hai cách tìm này có thể cần hai bảng. Trong Redis, một key dạng chuỗi thường mã hóa cả namespace và ID. Trong Neo4j, thuộc tính **uid** có thể nhận diện node, còn quan hệ nối giữa các node không nên phụ thuộc vào một mã nghiệp vụ dễ đổi.

Không nên đánh đồng **khóa nghiệp vụ**, **primary key của storage** và **partition key**. Chúng có thể trùng nhau trong trường hợp đơn giản, nhưng không bắt buộc.

## 2. Thiết kế khóa nghiệp vụ

### 2.1. Xác định bất biến và phạm vi duy nhất

Một yêu cầu như “mã đơn không được trùng” vẫn chưa đủ để triển khai. Cần viết thành bất biến cụ thể:

> Với mỗi tenant, tại một thời điểm, không tồn tại hai đơn hàng còn được xem là có hiệu lực cùng mang một mã đơn chuẩn hóa.

Ví dụ hai đơn dưới đây **không trùng** vì thuộc hai tenant:

| tenantId | orderNo | Ý nghĩa |
| --- | --- | --- |
| shop-a | SO-2026-0052 | Đơn của cửa hàng A |
| shop-b | SO-2026-0052 | Đơn của cửa hàng B |

Nhưng hai thao tác đồng thời tạo đơn **SO-2026-0052** trong cùng **shop-a** phải được xử lý như một xung đột hoặc như cùng một yêu cầu lặp lại, tùy hợp đồng API.

Các câu hỏi cần chốt trước khi thiết kế chỉ mục:

1. **Phạm vi:** duy nhất toàn hệ thống, trong mỗi tenant, mỗi chi nhánh, mỗi năm hay mỗi loại thực thể?
2. **Vòng đời:** sau khi xóa mềm hoặc hủy đơn, mã cũ có được tái sử dụng không?
3. **Khả năng sửa:** mã đơn được phép đổi không? Nếu có, cần giữ mã cũ làm alias để tra cứu hoặc đối soát không?
4. **Quy tắc so sánh:** phân biệt chữ hoa/chữ thường, dấu tiếng Việt, khoảng trắng và ký tự Unicode như thế nào?
5. **Thời điểm có hiệu lực:** dữ liệu đưa vào từ hệ thống khác được đánh giá theo mã gốc hay mã đã chuẩn hóa?

**Ví dụ chuẩn hóa mã đơn:** chính sách nghiệp vụ có thể quy định chỉ chấp nhận ký tự ASCII gồm A-Z, 0-9 và dấu gạch nối, loại khoảng trắng đầu/cuối, rồi viết hoa. Khi đó **" so-2026-0052 "** và **"SO-2026-0052"** có cùng dạng chuẩn. Quy tắc phải được áp dụng nhất quán lúc ghi và lúc tìm.

Không nên tự động áp dụng cùng một quy tắc cho email, tên người hoặc mã của đối tác. Chẳng hạn, việc biến mọi email thành chữ thường hoặc bỏ dấu Unicode tùy tiện có thể hợp nhất những giá trị mà nghiệp vụ hoặc hệ thống bên ngoài xem là khác nhau. Hãy lưu **giá trị hiển thị gốc** nếu cần, cùng một trường **giá trị chuẩn hóa** dành riêng cho so sánh.

~~~text
orderNo (hiển thị)       = "SO-2026-0052"
orderNoCanonical (tra cứu)= "SO-2026-0052"
unique scope             = (tenantId, orderNoCanonical)
~~~

### 2.2. Kiểm tra trước khi ghi không bảo đảm duy nhất

Luồng sau có lỗi tranh chấp:

~~~text
Request A: đọc thấy chưa có mã X
Request B: đọc thấy chưa có mã X
Request A: ghi đơn mang mã X
Request B: ghi đơn mang mã X
~~~

Kiểm tra tồn tại trước khi ghi giúp trả lỗi sớm, nhưng **không thay thế ràng buộc nguyên tử** tại kho dữ liệu. Cần dùng một trong các cơ chế phù hợp: unique index trong MongoDB, uniqueness constraint trong Neo4j, thao tác điều kiện kiểu **IF NOT EXISTS** trong Cassandra hoặc một phương án phối hợp ghi có tính đúng đắn tương đương. Redis **SET NX** có thể chặn tranh chấp trên một key, nhưng khóa có TTL không phải bằng chứng duy nhất lâu dài cho dữ liệu đã được lưu ở hệ khác.

Nếu khóa nghiệp vụ chỉ duy nhất khi **active = true**, chính sách tái sử dụng sau xóa mềm phải được định nghĩa rõ. Khi chọn chỉ mục duy nhất có điều kiện, phải xét khả năng những liên kết cũ, phiếu đối soát và sự kiện gửi lại vẫn tham chiếu mã trước đó.

## 3. Định danh kỹ thuật: ổn định, có thể tham chiếu và dễ vận hành

Định danh kỹ thuật tốt thường có các đặc tính:

- **Không đổi khi tên, mã hiển thị, email hoặc thuộc tính nghiệp vụ đổi.**
- Được tạo mà không phụ thuộc một truy vấn “lấy số lớn nhất rồi cộng một” có thể va chạm.
- Có kiểu dữ liệu và quy tắc biểu diễn thống nhất giữa API, driver, log, sự kiện và các mô hình dữ liệu.
- Được xem là **định danh**, không phải bằng chứng được phép truy cập; biết ID của một đối tượng không có nghĩa có quyền đọc nó.

| Chiến lược ID | Điểm mạnh | Lưu ý thiết kế |
| --- | --- | --- |
| UUID v4 | Có thể sinh phân tán, xác suất trùng cực thấp | Gần như ngẫu nhiên; thứ tự chèn và locality của chỉ mục cần đo |
| UUID v7 | Có thành phần thời gian, phù hợp nhiều luồng chèn có thứ tự | Cần thư viện sinh đúng chuẩn; có thể lộ thông tin thời điểm tạo |
| MongoDB ObjectId | Có sẵn khi dùng driver MongoDB; tạo được từ client | Không nên dùng thời gian suy ra từ ID thay cho trường thời gian nghiệp vụ |
| ULID | Dạng chuỗi dễ vận chuyển, có thể sắp xếp gần theo thời gian | Phải xử lý đúng biến thể/đặc tính sắp xếp và sinh đồng thời |
| ID kiểu Snowflake | Nhỏ gọn, phân tán, gần có thứ tự | Phụ thuộc cấu hình node/worker và đồng hồ; tăng độ phức tạp vận hành |

Không có thuật toán nào thay thế việc thiết kế **khóa truy cập trong từng database**. Một UUID tuyệt đối duy nhất vẫn có thể gây phân vùng dữ liệu không hợp lý nếu mọi truy vấn thiếu tenant hoặc tập trung vào một partition nóng. Các ID sinh theo thời gian cũng không nên được dùng như chứng cứ rằng hai sự kiện xảy ra theo đúng thứ tự tuyệt đối.

### 3.1. Có nên cho khách hàng nhìn thấy ID kỹ thuật?

Có thể đưa ID kỹ thuật ra URL công khai nếu hợp đồng API cho phép, ví dụ **/orders/{orderId}**. Lợi ích là URL vẫn ổn định khi mã đơn thay đổi. Tuy nhiên:

- Mọi đường đọc và cập nhật vẫn phải xác thực tenant, quyền sở hữu và quyền truy cập.
- Không nên xem ID khó đoán là cơ chế bảo mật thay cho authorization.
- Không đưa thông tin nhạy cảm như email, số điện thoại, token truy cập vào ID hoặc key để tiện tra cứu.
- Phân biệt **external identifier** từ đối tác với **technical ID nội bộ** để tránh phụ thuộc trực tiếp vào quy ước của một nhà cung cấp.

Nếu một đối tượng cần nhiều mã tham chiếu, có thể lưu **orderId** ổn định cùng bảng ánh xạ **(tenantId, externalSystem, externalOrderNo) → orderId**. Tùy nghiệp vụ, một orderId có thể có nhiều alias, nhưng mỗi alias đang hoạt động không được trỏ đến hai đơn khác nhau.

## 4. Không gian tên: đặt khóa vào đúng bối cảnh

**Namespace** là phần ngữ cảnh làm cho một tên hoặc khóa có ý nghĩa. Có nhiều mức khác nhau:

- **Môi trường:** development, staging, production.
- **Dịch vụ hoặc miền dữ liệu:** catalog, order, inventory.
- **Tenant hoặc tổ chức:** shop-a, shop-b.
- **Loại thực thể và phiên bản schema:** order, session, cache-v2.

Một hệ thống có thể xác định khóa logic như:

~~~text
(environment, service, tenantId, entityType, entityId)
~~~

Không nhất thiết phải nối tất cả trường này thành một chuỗi. Cách biểu diễn vật lý tùy database. Namespace giúp tránh va chạm và tổ chức dữ liệu, nhưng **không tự bảo đảm an toàn giữa các tenant**: còn cần xác thực, phân quyền và các ràng buộc truy vấn đúng phạm vi.

| Công nghệ | Cấu trúc namespace/truy cập thường gặp | Nhầm lẫn cần tránh |
| --- | --- | --- |
| MongoDB | Database, collection; trường tenantId; compound unique index | Tên collection không tự thực thi quyền từng tenant khi chung collection |
| Redis | Prefix trong key; có thể kết hợp ACL key pattern | Prefix là quy ước đặt tên, không phải ranh giới bảo mật độc lập |
| Cassandra | Keyspace, table; tenantId là một phần partition key khi phù hợp | Keyspace không phải cách thay thế cho thiết kế phân vùng theo truy vấn |
| Neo4j | Database, label, thuộc tính tenantId, constraint | Label/thuộc tính tenantId không tự lọc quyền nếu query quên điều kiện |

### 4.1. Quy tắc đặt tên và mã hóa thành phần

Ví dụ key Redis cho cache đơn hàng có thể là:

~~~text
nra:prod:order:shop-a:550e8400-e29b-41d4-a716-446655440000
~~~

Trong đó **nra** là prefix của module hoặc dịch vụ, **prod** là môi trường, **order** là loại dữ liệu, **shop-a** là tenant, phần cuối là ID ổn định.

Nếu thành phần đến từ bên ngoài có thể chứa dấu hai chấm, dấu cách hoặc ký tự đặc biệt, cách nối chuỗi trực tiếp có thể tạo key mơ hồ. Cần chọn một quy ước giải mã không nhập nhằng: giới hạn ký tự hợp lệ, mã hóa từng segment, hoặc sử dụng dạng cấu trúc có phân cách và escaping rõ ràng. Ví dụ:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.UUID;

public final class RedisKeys {
    private RedisKeys() {}

    private static String segment(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty key segment");
        }
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    public static String orderCache(
            String environment, String tenantId, UUID orderId) {
        return "nra:" + segment(environment)
                + ":order:" + segment(tenantId)
                + ":" + orderId;
    }
}
~~~

Mã hóa Base64 URL-safe ở ví dụ trên chỉ tránh nhập nhằng khi phân tách; **không mã hóa bảo mật và không ẩn thông tin nhạy cảm**. Với dữ liệu bí mật, nên dùng một mã tham chiếu không mang nghĩa hoặc một hàm băm có khóa thích hợp tùy yêu cầu. Đừng đưa token, mật khẩu hoặc thông tin nhạy cảm trực tiếp vào tên key, log hay metric.

### 4.2. Chọn namespace theo tenant: tập trung hay tách riêng?

Có hai cách phổ biến:

1. **Chung kho, phân biệt bằng tenantId:** ít schema/collection/table hơn, thuận tiện vận hành, nhưng mọi truy vấn và ràng buộc phải có tenantId.
2. **Tách database, collection, keyspace hoặc triển khai theo nhóm tenant:** có thể giúp chia mức quản lý và giới hạn một số ảnh hưởng lẫn nhau; đổi lại tốn thêm tài nguyên, migration, sao lưu và giám sát.

Không cần tạo một collection hoặc keyspace riêng cho mọi tenant nếu số tenant lớn và truy vấn có thể được xử lý an toàn bằng khóa ghép. Ngược lại, các yêu cầu về cô lập vận hành hoặc khối lượng bất cân xứng có thể là lý do hợp lý để tách.

Riêng Redis, việc dùng nhiều logical database bằng **SELECT** không thay thế thiết kế namespace hoặc ACL; Redis Cluster sử dụng database số 0. Trong Redis Cluster, các key có chung nội dung trong cặp dấu ngoặc nhọn **{...}** được đưa vào cùng hash slot để phục vụ một số thao tác đa key. Không đặt toàn bộ khóa của một tenant vào cùng slot chỉ cho tiện: tenant lớn có thể tạo **hot slot** và giảm khả năng phân tán. Chỉ nhóm các key thật sự cần thực hiện thao tác cùng slot sau khi đã đánh giá tải.

## 5. MongoDB: tách _id ổn định khỏi khóa nghiệp vụ

Với MongoDB, trường **_id** là định danh của document và có ràng buộc duy nhất trong collection. Nếu không cung cấp **_id**, driver thường sinh ObjectId. Ứng dụng cũng có thể chọn UUID dạng chuỗi hoặc một kiểu BSON phù hợp, nhưng cần nhất quán kiểu lưu và kiểu truy vấn.

Đơn hàng có thể được lưu như sau:

~~~json
{
  "_id": "550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0052",
  "orderNoCanonical": "SO-2026-0052",
  "status": "NEW"
}
~~~

Khi nghiệp vụ yêu cầu **mã đơn duy nhất trong mỗi tenant**, lập **unique compound index** trên **(tenantId, orderNoCanonical)**. Ví dụ dùng MongoDB Java Sync Driver:

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import java.util.UUID;
import org.bson.Document;

// Chạy bước tạo index trong khâu provision/migration, không tạo lại mỗi request.
MongoCollection<Document> orders = database.getCollection("orders");
orders.createIndex(
        Indexes.compoundIndex(
                Indexes.ascending("tenantId"),
                Indexes.ascending("orderNoCanonical")),
        new IndexOptions().unique(true));

Document order = new Document("_id", UUID.randomUUID().toString())
        .append("tenantId", "shop-a")
        .append("orderNo", "SO-2026-0052")
        .append("orderNoCanonical", "SO-2026-0052")
        .append("status", "NEW");

try {
    orders.insertOne(order);
} catch (MongoWriteException ex) {
    if (ex.getError().getCode() == 11000) {
        // Duplicate key: xác định khóa trùng và chuyển thành lỗi nghiệp vụ.
        throw new IllegalStateException("Mã đơn đã tồn tại", ex);
    }
    throw ex;
}
~~~

Ví dụ tập trung vào cơ chế unique index. Trong ứng dụng thực tế, **tenantId** phải đến từ ngữ cảnh đã xác thực, **orderNoCanonical** phải được tạo bằng chính sách chuẩn hóa thống nhất và cần xác định rõ chỉ mục nào gây lỗi 11000 trước khi trả thông báo cụ thể. Không mặc định mọi lỗi ghi là trùng khóa.

Hai kiểu đọc thường gặp:

~~~javascript
// Đọc theo ID kỹ thuật và tenant đã được xác thực.
db.orders.findOne({
  _id: "550e8400-e29b-41d4-a716-446655440000",
  tenantId: "shop-a"
});

// Đọc theo khóa nghiệp vụ đã chuẩn hóa.
db.orders.findOne({
  tenantId: "shop-a",
  orderNoCanonical: "SO-2026-0052"
});
~~~

**_id** đã duy nhất trong collection, nhưng thêm tenantId vào điều kiện đọc là phần của hợp đồng phân quyền và phân tách tenant; kế hoạch thực thi chỉ mục cần được đo trên workload thực tế. Với khối lượng lớn, có thể thiết kế thêm chỉ mục phục vụ các truy vấn danh sách như **(tenantId, status, createdAt)**, độc lập với chỉ mục unique.

Khi đổi mã đơn, unique index ngăn gán mã mới đã có trong cùng tenant. Nếu ứng dụng duy trì thêm collection ánh xạ alias hoặc ghi audit liên quan, hãy cân nhắc transaction MongoDB khi yêu cầu cập nhật nguyên tử nhiều document và khi môi trường triển khai đáp ứng điều kiện hỗ trợ transaction.

## 6. Redis: key có namespace, nhưng không đồng nghĩa khóa nghiệp vụ bền vững

Redis định danh một giá trị bằng **key** trong database Redis. Key thường gồm prefix và các segment:

~~~text
nra:prod:order:shop-a:<orderId>        -> cache nội dung đơn
nra:prod:order-no:shop-a:<orderNo>     -> ánh xạ mã đơn sang orderId
nra:prod:session:shop-a:<sessionId>    -> phiên đăng nhập có TTL
~~~

Các ví dụ dùng dấu ngoặc nhọn góc như placeholder, không phải cú pháp hash tag Redis Cluster; khi dùng thật phải thay bằng các thành phần đã được mã hóa an toàn.

Nếu Redis chỉ làm **cache**, đường đọc có thể như sau:

~~~mermaid
flowchart LR
    API[Java API] -->|GET cache key| Redis[(Redis)]
    Redis -->|Cache miss| API
    API -->|Đọc theo tenant và ID| Source[(Kho nguồn)]
    API -->|SET với TTL| Redis
~~~

Khi mã nghiệp vụ thay đổi, phải xử lý vô hiệu hóa ánh xạ cũ, làm mới cache và tránh trả dữ liệu quá hạn. Nếu cache bị xóa hoặc mất dữ liệu, bản ghi có thẩm quyền vẫn phải tra cứu được từ kho nguồn.

Một thao tác Redis hữu ích cho **chống yêu cầu trùng tạm thời**:

~~~redis
SET nra:prod:request:shop-a:req-123 in-progress NX EX 300
~~~

**NX** chỉ đặt key nếu key chưa tồn tại; **EX 300** đặt thời hạn 300 giây. Việc đặt key là nguyên tử ở Redis cho key đó, nhưng không khiến thao tác ghi đơn hàng ở database khác thành một transaction. Nếu tiến trình dừng sau khi đặt key hoặc TTL hết khi công việc chưa hoàn thành, vẫn cần cơ chế khôi phục và đối soát. Với yêu cầu idempotency bền vững, nên lưu trạng thái yêu cầu và kết quả ở một nơi có hợp đồng bền vững phù hợp; không chỉ dựa vào một khóa TTL.

Những sai lầm thường gặp:

- Dùng **KEYS** để liệt kê toàn bộ key trên production theo prefix; thao tác này có thể gây gián đoạn khi nhiều key. **SCAN** phù hợp hơn cho duyệt từng phần, nhưng có thể lặp/trễ và không phải cơ chế truy vấn nghiệp vụ ổn định.
- Nhét trực tiếp email, access token hoặc nội dung người dùng vào tên key.
- Dùng TTL cho ánh xạ duy nhất mà vẫn kỳ vọng nó bảo đảm khóa nghiệp vụ vĩnh viễn.
- Giả định prefix ngăn truy cập giữa tenant dù tài khoản Redis và ứng dụng không có kiểm soát quyền tương ứng.
- Coi tất cả thao tác trên nhiều key là nguyên tử; muốn bảo đảm điều kiện trên nhiều key cần xem xét transaction/Lua và, với Redis Cluster, quy tắc cùng hash slot.

## 7. Cassandra: partition key phục vụ đường đọc, không nhất thiết là business key

Cassandra dùng **primary key** gồm **partition key** và có thể có **clustering columns**. Partition key quyết định vị trí phân phối dữ liệu; clustering columns tổ chức bản ghi trong partition. Vì vậy, khóa vật lý phải được thiết kế từ **câu truy vấn cần hỗ trợ**, không chỉ từ mong muốn “mỗi đơn có một ID”.

Giả sử ứng dụng cần hai kiểu đọc:

- **Lấy đơn theo (tenantId, orderId)**.
- **Giải mã (tenantId, orderNo) thành orderId**.

Một phương án mô hình hóa là hai bảng truy cập:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    order_no text,
    status text,
    PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE order_id_by_number (
    tenant_id text,
    order_no_canonical text,
    order_id uuid,
    PRIMARY KEY ((tenant_id, order_no_canonical))
);
~~~

Trong bảng thứ nhất, tổ hợp tenant và ID xác định partition, nên đọc theo hai giá trị này hiệu quả. Trong bảng thứ hai, tổ hợp tenant và mã chuẩn hóa cho phép tìm orderId từ mã nghiệp vụ. Đây là hai **read models** với hai khóa truy cập khác nhau; tránh truy vấn tự do không theo key rồi bật **ALLOW FILTERING** như một giải pháp tổng quát.

Để tranh chấp tạo cùng mã nghiệp vụ không ghi đè ánh xạ âm thầm, có thể dùng thao tác **lightweight transaction (LWT)**:

~~~sql
INSERT INTO order_id_by_number
    (tenant_id, order_no_canonical, order_id)
VALUES ('shop-a', 'SO-2026-0052',
        550e8400-e29b-41d4-a716-446655440000)
IF NOT EXISTS;
~~~

LWT cho phép đặt điều kiện nguyên tử trên partition liên quan; kết quả trả về cho biết thao tác có được áp dụng hay không. Nó tốn chi phí hơn ghi thông thường và **không tự làm cho việc ghi thêm bảng orders_by_id trở thành một transaction nghiệp vụ xuyên nhiều bảng**. Cần thiết kế rõ trình tự tạo, trạng thái đang xử lý, retry, phục hồi khi đã giữ chỗ mã nhưng chưa ghi nội dung và cơ chế đối soát.

Một lỗi thiết kế khác là để **tenantId** đơn lẻ làm partition key cho toàn bộ lịch sử đơn hàng của tenant lớn. Partition có thể phát triển quá mức hoặc nóng. Nếu cần liệt kê đơn theo tenant, nên thiết kế một bảng riêng có **bucket** (ví dụ theo tháng hoặc một phân hoạch kiểm soát được) và clustering key phù hợp với truy vấn, thay vì dồn mọi hàng vào một partition không giới hạn.

Ví dụ:

~~~sql
CREATE TABLE orders_by_tenant_month (
    tenant_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Việc chọn bucket theo tháng chỉ là giả định ban đầu; phải kiểm tra số bản ghi và kích thước partition trên tải thực tế. **Cassandra không cung cấp cơ chế unique index tùy ý như MongoDB**; khi cần duy nhất theo business key, phải mô hình hóa và điều phối ghi có chủ đích.

## 8. Neo4j: ID thuộc tính ổn định cho node và quan hệ

Trong graph, một node có thể đại diện cho đơn hàng, khách hàng, thiết bị hoặc hợp đồng. Neo4j có định danh do database quản lý, nhưng **không nên dựa vào ID nội bộ hoặc elementId làm ID nghiệp vụ lâu dài qua các lần di chuyển, sao chép hay thay đổi vòng đời dữ liệu**. Thay vào đó, lưu một thuộc tính **uid** ổn định và thiết lập constraint.

Ví dụ Cypher cho Neo4j 5:

~~~cypher
CREATE CONSTRAINT order_uid IF NOT EXISTS
FOR (o:Order)
REQUIRE o.uid IS UNIQUE;

CREATE CONSTRAINT order_number_by_tenant IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderNoCanonical) IS UNIQUE;
~~~

Constraint thứ nhất bảo vệ ID kỹ thuật, constraint thứ hai bảo vệ mã đơn theo tenant. Nếu ứng dụng cần bảo đảm không có thuộc tính bị thiếu, cần thêm quy tắc schema và validation thích hợp; **uniqueness constraint** không tự chứng minh mọi node đều có giá trị thuộc tính.

Ví dụ tạo hoặc tìm một Order theo khóa nghiệp vụ:

~~~cypher
MERGE (o:Order {
  tenantId: $tenantId,
  orderNoCanonical: $orderNoCanonical
})
ON CREATE SET
  o.uid = $newUid,
  o.orderNo = $orderNo,
  o.createdAt = datetime()
RETURN o.uid AS orderId;
~~~

**$newUid** được sinh một lần cho yêu cầu tạo và dùng lại khi retry thích hợp. MERGE kết hợp constraint giúp tránh tạo hai node cùng business key, nhưng khi nhiều giao dịch đua nhau vẫn cần xử lý lỗi constraint hoặc transient error và có chính sách retry hữu hạn. Khi thay mã đơn, giữ **uid** cũ để các quan hệ và tham chiếu bên ngoài không đứt.

~~~cypher
MATCH (o:Order {uid: $orderId, tenantId: $tenantId})
SET o.orderNo = $newOrderNo,
    o.orderNoCanonical = $newOrderNoCanonical
RETURN o.uid AS orderId;
~~~

Việc đổi mã ở ví dụ trên được constraint kiểm soát trùng. Trong ứng dụng thực, nên dùng transaction, kiểm tra quyền và có thể dùng thêm điều kiện version để chặn cập nhật mất dữ liệu khi nhiều người sửa đồng thời.

## 9. Thiết kế contract truy cập trong Java

Ở tầng ứng dụng, nên tách rõ kiểu **TenantId**, **OrderId** và **OrderNumber**. Chỉ dùng tất cả dưới dạng String dễ khiến code truyền nhầm mã đơn vào chỗ cần ID kỹ thuật.

~~~java
import java.util.UUID;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
    }
}

record OrderId(UUID value) {
    OrderId {
        if (value == null) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}

record OrderNumber(String canonicalValue) {
    OrderNumber {
        if (canonicalValue == null || canonicalValue.isBlank()) {
            throw new IllegalArgumentException("orderNo is required");
        }
    }
}

record BusinessOrderKey(TenantId tenant, OrderNumber number) {}

interface OrderLookup {
    OrderSnapshot findById(TenantId tenant, OrderId id);
    OrderSnapshot findByBusinessKey(BusinessOrderKey key);
}

record OrderSnapshot(OrderId id, TenantId tenant,
                     OrderNumber orderNumber, String status) {}
~~~

Đây là hợp đồng minh họa cho Java 17. Trong triển khai thật, có thể dùng **Optional** hoặc kiểu kết quả riêng để diễn đạt “không tìm thấy”; cần định nghĩa lỗi phân quyền, lỗi timeout và lỗi tranh chấp rõ ràng. Việc xác nhận **tenant** không được phó mặc cho tham số do client gửi, mà phải đối chiếu với ngữ cảnh đăng nhập và chính sách truy cập.

Tách **OrderLookup** khỏi chi tiết kho dữ liệu giúp ứng dụng dùng driver phù hợp mà vẫn giữ đúng ý nghĩa ID:

| Hành động từ ứng dụng | Trên MongoDB | Trên Redis | Trên Cassandra | Trên Neo4j |
| --- | --- | --- | --- | --- |
| Tìm bằng ID kỹ thuật | Filter theo _id + tenant | GET key cache có tenant + ID | SELECT theo partition key tương ứng | MATCH theo uid + tenant |
| Tìm bằng khóa nghiệp vụ | Compound index (tenant, business key) | Tra ánh xạ key nếu được duy trì | Bảng truy cập riêng theo business key | MATCH/MERGE với constraint scope |
| Chống trùng lúc tạo | Unique index | SET NX cho trường hợp giới hạn; không mặc nhiên bền vững | LWT IF NOT EXISTS theo khóa phù hợp | Uniqueness constraint + transaction |
| Thay khóa nghiệp vụ | Update giữ nguyên _id | Invalidate cache và ánh xạ cũ | Điều phối cập nhật các bảng truy cập | Update thuộc tính, giữ nguyên uid |

### 9.1. Idempotency không giống uniqueness

**Uniqueness** nói rằng hai thực thể không được chiếm cùng business key trong cùng scope. **Idempotency** nói rằng **gửi lại cùng một yêu cầu** không được gây tác động nghiệp vụ lặp ngoài ý muốn.

Ví dụ:

- Hai request khác nhau cùng muốn tạo **SO-2026-0052**: có thể là **xung đột**.
- Một request có **Idempotency-Key: req-123** bị gửi lại sau timeout: hệ thống nên trả về kết quả của thao tác ban đầu, nếu cùng nội dung và chính sách cho phép.

Muốn làm đúng, cần xác định scope của idempotency key (thường gồm tenant, loại thao tác và key), lưu trạng thái, kết quả hoặc tham chiếu giao dịch, thời gian sống thích hợp và xử lý request trùng nhưng payload khác. Unique index đơn thuần không cho biết một request trùng có cùng ý định hay không.

### 9.2. Quy trình tạo đơn an toàn

Một luồng tạo đơn điển hình có thể gồm:

1. Xác thực tenant, kiểm tra quyền và chuẩn hóa mã nghiệp vụ theo quy tắc đã công bố.
2. Xác định idempotency key và kiểm tra xem cùng yêu cầu đã hoàn tất hay đang xử lý.
3. Sinh **OrderId** ổn định; thực hiện thao tác ghi có bảo vệ uniqueness tại nguồn dữ liệu có thẩm quyền.
4. Nếu trùng business key, quyết định trả lỗi xung đột hay kết quả yêu cầu cũ theo hợp đồng idempotency.
5. Khi ghi thành công, phát sự kiện thay đổi để xây các mô hình đọc/cache; ưu tiên **outbox** hoặc CDC phù hợp nhằm tránh bỏ sót thay đổi.
6. Theo dõi độ trễ đồng bộ, retry có giới hạn và cơ chế đối soát khi cache/bảng ánh xạ bị sai.

~~~mermaid
flowchart TD
    Request[Create Order API] --> Auth[Kiểm tra tenant và quyền]
    Auth --> Normalize[Chuẩn hóa orderNo]
    Normalize --> Idempotency[Kiểm tra request lặp]
    Idempotency --> Write[Atomic unique check + ghi vào source]
    Write -->|Thành công| Event[Outbox / CDC]
    Event --> Projections[Redis cache / bảng tra cứu / index]
    Write -->|Trùng mã| Conflict[Conflict hoặc kết quả cũ hợp lệ]
    Projections --> Read[Đọc theo ID hoặc business key]
~~~

Với MongoDB, unique index nằm cùng collection dữ liệu chuẩn nên bảo vệ được bất biến trong một lần insert/update. Với Cassandra lưu nhiều bảng, việc giữ chỗ mã và hoàn tất bản ghi cần được thiết kế như một workflow có thể phục hồi. Với Redis làm cache, trật tự cập nhật cache không được trở thành nguồn duy nhất quyết định đơn nào tồn tại.

## 10. Đổi mã, chuyển tenant và thay đổi mô hình dữ liệu

### 10.1. Đổi khóa nghiệp vụ

Giả sử **SO-2026-0052** được đổi thành **SO-2026-0099**. Một triển khai đúng cần giữ nguyên **orderId**, kiểm tra mã mới chưa bị chiếm, ghi lịch sử thay đổi nếu cần và vô hiệu hóa cache/alias cũ. Có hai chính sách phổ biến:

- **Mã cũ không còn tra cứu được:** sau khi chuyển đổi thành công, chỉ mã mới hợp lệ; sự kiện/callback cũ cần xử lý rõ ràng.
- **Mã cũ là alias:** lưu ánh xạ từ mã cũ sang ID, đánh dấu alias lịch sử và định nghĩa khi nào có thể ngừng giữ nó.

Không nên dùng lại mã cũ chỉ vì document đã đổi tên khi hệ thống đối tác vẫn gửi thông điệp chứa mã cũ. Nếu chấp nhận tái sử dụng, phải chứng minh quy trình xử lý tham chiếu lịch sử không thể vô tình gán sự kiện cũ cho thực thể mới.

### 10.2. Chuyển đối tượng sang tenant khác

Trong hệ thống nhiều tenant, **tenantId** có thể là một phần của business key, partition key hoặc Redis key. Chuyển tenant vì vậy thường **không phải chỉ cập nhật một thuộc tính**. Có thể cần di chuyển bản ghi giữa partition/bảng, cập nhật chỉ mục duy nhất trong scope mới, đổi prefix cache, thay quyền và sửa mọi ánh xạ phụ.

Nên coi đây là một nghiệp vụ riêng có bước kiểm tra xung đột ở tenant đích, xử lý lỗi, theo dõi tiến độ và cơ chế khôi phục. Tham chiếu cũ không được tiếp tục cấp quyền ở tenant nguồn sau khi quá trình chuyển quyền hoàn tất.

### 10.3. Migration khóa và chỉ mục

Khi chuyển từ khóa tự nhiên sang ID kỹ thuật, chiến lược phổ biến là:

1. Bổ sung ID kỹ thuật cho dữ liệu cũ bằng một quá trình backfill có thể chạy lại an toàn.
2. Tạo chỉ mục/constraint và kiểm tra dữ liệu trùng trước khi kích hoạt uniqueness.
3. Trong giai đoạn tương thích, đọc được cả mã cũ và ID mới qua một ánh xạ đã được kiểm chứng.
4. Chuyển API, sự kiện và quan hệ phụ thuộc sang ID ổn định; theo dõi lỗi phân giải và dữ liệu mồ côi.
5. Chỉ bỏ cơ chế cũ khi không còn bên tiêu thụ cần nó và đã đối soát số lượng bản ghi.

Không chuyển đột ngột kiểu **_id** từ ObjectId sang UUID trong khi các dịch vụ và dữ liệu liên quan vẫn giả định kiểu cũ. Đó là thay đổi hợp đồng dữ liệu xuyên nhiều thành phần, cần kế hoạch tương thích.

## 11. Chất lượng, bảo mật và vận hành

| Tình huống | Sai lầm | Cách kiểm soát |
| --- | --- | --- |
| Hai request tạo cùng mã | Đọc trước rồi ghi, không có atomic constraint | Unique index, constraint hoặc conditional write tại nơi bảo vệ bất biến |
| Dữ liệu khác tenant | Chỉ lọc theo ID toàn cục | Ràng buộc tenant từ auth context, kiểm thử chéo tenant |
| Tên key có dấu phân cách | Nối trực tiếp giá trị không kiểm soát | Chuẩn hóa hoặc mã hóa từng segment, quy ước ổn định |
| Mã nghiệp vụ bị đổi | Dùng mã làm ID cho mọi quan hệ | Giữ technical ID, chuyển alias/mapping có kiểm soát |
| Cassandra partition phình lớn | Dùng tenantId làm partition key cho toàn bộ lịch sử | Thiết kế theo truy vấn và bucket có giới hạn |
| Redis key hết hạn | Xem cache làm bằng chứng duy nhất về sự tồn tại | Tra lại nguồn có thẩm quyền, xử lý cache miss |
| Neo4j thay đổi lưu trữ | Lưu elementId làm ID tích hợp lâu dài | Thuộc tính uid ổn định + constraint |
| Retry sau timeout | Coi timeout là thất bại chắc chắn | Idempotency, tra trạng thái, retry có giới hạn |
| Đổi schema hoặc model đọc | Cache/index tiếp tục dùng khóa cũ | Version key/schema, rebuild và theo dõi lag |

Các chỉ số cần quan sát có thể bao gồm:

- **Số lần xung đột uniqueness**, được phân loại theo tenant và loại khóa, tránh log giá trị nhạy cảm.
- **Tỷ lệ resolve business key → ID thất bại** hoặc ra nhiều kết quả ngoài ý muốn.
- **Độ trễ tạo/đọc** theo từng đường truy vấn và p95/p99 khi tải tăng.
- **Số lượng cache miss và cache stale**, độ trễ đồng bộ ánh xạ, số sự kiện chờ xử lý.
- **Kích thước partition, lưu lượng theo tenant, hot key/hot slot**, mức độ phân tán tải.

Khi kiểm thử, cần có các trường hợp đồng thời: hai request cùng mã, cùng mã khác tenant, retry sau timeout, đổi mã trong khi có truy vấn, xóa mềm, key có ký tự đặc biệt và chuyển tenant. Với các cơ sở dữ liệu có nhiều bản sao, phải đánh giá consistency level, write/read concern hoặc transaction semantics theo sản phẩm và phiên bản; không suy luận rằng mọi thao tác ghi thành công đều hiển thị tức thì trong tất cả mô hình đọc.

## 12. Bài tập thiết kế

Một nền tảng giám sát thiết bị hỗ trợ nhiều nhà máy. Mỗi thiết bị có:

- **deviceId:** ID nội bộ cố định; hệ thống tự sinh.
- **assetCode:** mã quản lý tài sản do từng nhà máy cấp; có thể đổi.
- **tenantId:** nhà máy đang quản lý thiết bị.
- **serialNumber:** số sê-ri từ nhà sản xuất; có thể trống hoặc trùng trong những trường hợp nhập liệu lỗi, chưa được kiểm chứng là duy nhất.

Ứng dụng cần đọc thiết bị theo deviceId, tìm bằng assetCode trong tenant, cache trạng thái mới nhất bằng Redis, lưu dữ liệu đo bằng Cassandra và biểu diễn quan hệ thiết bị–khu vực–nhân viên trong Neo4j.

Hãy thiết kế một giải pháp trả lời các câu hỏi:

1. Khóa nào là định danh kỹ thuật, khóa nào là khóa nghiệp vụ, và không gian tên cho assetCode là gì?
2. MongoDB cần những trường và unique index nào để ngăn hai thiết bị có cùng assetCode trong một tenant?
3. Đặt key Redis để tránh trùng giữa tenant và hỗ trợ xóa cache khi đổi assetCode như thế nào?
4. Cassandra nên dùng partition key nào để lấy số đo theo **(tenantId, deviceId, khoảng thời gian)** mà không tạo partition tăng vô hạn?
5. Neo4j cần thuộc tính và constraint nào để quan hệ luôn trỏ đến đúng thiết bị sau khi assetCode đổi?
6. Nếu hai request đồng thời đổi hai thiết bị sang cùng assetCode, hệ thống phải phản hồi và ghi log ra sao?

**Gợi ý hướng giải:**

- Chọn **deviceId** là ID kỹ thuật, dùng **(tenantId, assetCodeCanonical)** làm khóa nghiệp vụ. Không dựa vào serialNumber như một khóa duy nhất khi chưa có bằng chứng về chất lượng dữ liệu.
- Ở MongoDB, đặt unique index ghép trên **tenantId + assetCodeCanonical**, với chính sách rõ ràng cho thiết bị chưa được gán mã và cho xóa mềm; tiếp tục đọc bằng **tenantId + deviceId**.
- Cache Redis theo **tenant + deviceId** cho trạng thái; nếu có ánh xạ từ assetCode sang ID thì quản lý và xóa ánh xạ cũ khi đổi mã. TTL phù hợp với độ mới yêu cầu.
- Với Cassandra, có thể dùng partition key **(tenantId, deviceId, timeBucket)** và clustering key theo timestamp (thêm eventId nếu cần xử lý nhiều phép đo cùng thời điểm); kích thước bucket cần dựa trên tần suất ghi.
- Trong Neo4j, lưu **uid = deviceId** làm thuộc tính ổn định và constraint duy nhất; dùng assetCode như thuộc tính có thể cập nhật. Quan hệ vẫn nối đúng node vì ID kỹ thuật không đổi.
- Hai thao tác tranh cùng mã cần được kho dữ liệu nguồn xử lý bằng constraint nguyên tử: một thao tác thành công, thao tác kia nhận lỗi xung đột nghiệp vụ hoặc retry hợp lệ; ghi metric và mã lỗi có cấu trúc, tránh lộ thông tin của tenant khác.

## Kết luận

**Khóa nghiệp vụ** cho biết một thực thể được nhận diện theo quy tắc của miền nghiệp vụ; **định danh kỹ thuật** cung cấp một tham chiếu ổn định khi dữ liệu thay đổi; **không gian tên** xác định nơi một khóa có ý nghĩa và cần được so sánh. Khi triển khai với MongoDB, Redis, Cassandra và Neo4j, hãy thiết kế các giá trị này cùng với unique constraint, partition key, mẫu truy vấn và cơ chế phân quyền tương ứng. Sự rõ ràng ngay ở tầng định danh giúp ứng dụng Java chống trùng, xử lý retry, đổi mã và mở rộng hệ thống mà vẫn giữ nguyên danh tính của thực thể.
