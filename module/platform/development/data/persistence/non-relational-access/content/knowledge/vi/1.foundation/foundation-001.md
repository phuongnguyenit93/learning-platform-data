# Truy cập dữ liệu phi quan hệ là gì và nằm ở đâu trong kiến trúc ứng dụng?

## 1. Bài học này trả lời câu hỏi gì?

Trong một ứng dụng Java, dữ liệu không phải lúc nào cũng được lưu dưới dạng các bảng liên kết bằng khóa ngoại. Hồ sơ người dùng có thể là một tài liệu JSON trong MongoDB, trạng thái phiên đăng nhập có thể là một cặp khóa–giá trị trong Redis, lịch sử sự kiện quy mô lớn có thể được tổ chức theo khóa phân vùng trong Cassandra, còn quan hệ giữa người dùng và sản phẩm có thể được biểu diễn bằng đồ thị trong Neo4j.

**Truy cập dữ liệu phi quan hệ (non-relational data access)** là phần công việc mà ứng dụng thực hiện để **kết nối, biểu diễn, truy vấn, đọc, ghi, cập nhật và xử lý lỗi** khi làm việc với những kho dữ liệu này. Nó bao gồm cả quyết định dùng mô hình dữ liệu nào và cách tích hợp kho lưu trữ vào kiến trúc phần mềm. Một lời gọi đến MongoDB hoặc Redis chỉ là một bước trong toàn bộ quá trình.

Sau bài này, bạn cần có thể:

- Phân biệt khái niệm *truy cập dữ liệu* với *cơ sở dữ liệu phi quan hệ* và với logic nghiệp vụ.
- Nhận diện bốn họ mô hình thường gặp: **document**, **key–value**, **wide-column** và **graph**.
- Chỉ ra vị trí của **port/repository, adapter, driver, database** trong một ứng dụng Java nhiều lớp.
- Giải thích hành trình của một yêu cầu đọc/ghi, từ API đến kho lưu trữ và ngược lại.
- Đưa ra những câu hỏi đúng khi chọn kho dữ liệu, thiết kế truy vấn và xử lý sự cố.

Phạm vi của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** là truy cập NoSQL từ Java, với các công nghệ tiêu biểu **MongoDB, Redis, Cassandra, Neo4j**, đồng thời xem xét chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài mở đầu tập trung xây dựng bức tranh kiến trúc; cách viết truy vấn và tối ưu riêng cho từng hệ quản trị sẽ được đào sâu ở các chủ đề chuyên biệt.

## 2. Hiểu đúng về dữ liệu phi quan hệ

### 2.1. Phi quan hệ không có nghĩa là không có cấu trúc

Trong mô hình quan hệ, dữ liệu thường được tổ chức thành các bảng có hàng, cột, khóa và quan hệ; SQL là ngôn ngữ truy vấn phổ biến. Các hệ phi quan hệ sử dụng những cách tổ chức khác, chẳng hạn tài liệu lồng nhau, mục dữ liệu theo khóa, hàng có phân vùng hoặc nút và cạnh trong đồ thị.

Một hệ NoSQL vẫn có thể có:

- **Lược đồ (schema)**, dù được thực thi ở ứng dụng, trong cơ sở dữ liệu hoặc cả hai.
- **Chỉ mục, ràng buộc và quy tắc kiểm tra dữ liệu**, với khả năng khác nhau giữa các sản phẩm.
- **Giao dịch và bảo đảm nhất quán**, nhưng phạm vi và cơ chế phụ thuộc hệ thống, cấu hình và loại thao tác.
- **Ngôn ngữ truy vấn**, ví dụ MongoDB Query API, CQL của Cassandra hoặc Cypher của Neo4j.

Vì vậy, không nên đồng nhất các mệnh đề “NoSQL”, “không cần thiết kế dữ liệu”, “không có giao dịch” và “luôn nhất quán cuối cùng”. Tất cả đều có thể dẫn đến quyết định kiến trúc sai.

### 2.2. “Truy cập” là một chuỗi trách nhiệm

Ví dụ yêu cầu “đọc tùy chọn giao diện của người dùng” sẽ đi qua các bước:

1. **API** nhận yêu cầu, xác thực người dùng và kiểm tra dữ liệu đầu vào.
2. **Use case/application service** quyết định nghiệp vụ nào cần thực hiện.
3. **Port/repository interface** diễn tả thao tác cần với dữ liệu, chẳng hạn tìm tùy chọn theo mã người dùng.
4. **Adapter** chuyển lời gọi đó thành thao tác dành riêng cho MongoDB.
5. **Driver** quản lý giao thức, kết nối, thời hạn chờ và trao đổi dữ liệu với máy chủ.
6. **Database** thực thi truy vấn; adapter chuyển kết quả thành mô hình mà ứng dụng hiểu.
7. **Application** áp dụng quy tắc nghiệp vụ rồi trả kết quả cho API.

Trên đường đi, cần xét thêm phân quyền, ánh xạ kiểu, giới hạn thời gian, retry có điều kiện, quan sát lỗi và yêu cầu nhất quán. Đây đều là một phần của thiết kế truy cập dữ liệu.

## 3. Bốn mô hình lưu trữ và kiểu truy cập điển hình

| Mô hình | Cách biểu diễn | Cách truy cập thường gặp | Công nghệ Java hay tích hợp | Phù hợp khi |
|---|---|---|---|---|
| **Document** | Tài liệu gồm trường và cấu trúc lồng nhau | Tìm theo trường, lọc, cập nhật tài liệu, aggregation | **MongoDB** qua Java driver hoặc Spring Data MongoDB | Dữ liệu dạng đối tượng/tổng thể có cấu trúc linh hoạt, thường được đọc cùng nhau |
| **Key–value** | Khóa ánh xạ đến giá trị hoặc cấu trúc dữ liệu | GET/SET, TTL, bộ đếm, tập hợp, thao tác nguyên tử theo lệnh | **Redis** qua Lettuce, Jedis hoặc Spring Data Redis | Cache, phiên làm việc, trạng thái tạm, bộ đếm và truy cập nhanh theo khóa |
| **Wide-column** | Bảng phân tán theo partition key, dữ liệu được sắp trong phân vùng bằng clustering key | Đọc/ghi dựa vào khóa phân vùng và truy vấn đã thiết kế trước | **Apache Cassandra** qua Java driver | Khối lượng ghi lớn, trải nhiều nút, các truy vấn có đường truy cập dự kiến rõ ràng |
| **Graph** | Nút, quan hệ và thuộc tính | Tìm đường đi, mở rộng láng giềng, duyệt quan hệ | **Neo4j** qua Java driver hoặc Spring Data Neo4j | Quan hệ nhiều tầng là trung tâm của bài toán |

Đây là phân loại theo mô hình truy cập nổi bật, không phải ranh giới tuyệt đối. Ví dụ, Redis có nhiều cấu trúc dữ liệu ngoài chuỗi đơn giản; MongoDB hỗ trợ aggregation; Cassandra dùng CQL trông giống SQL nhưng cách mô hình hóa truy vấn và phân vùng khác đáng kể.

### Ví dụ: một yêu cầu, bốn cách biểu diễn

Giả sử hệ thống thương mại điện tử có các nhu cầu:

- **MongoDB:** lưu hồ sơ đơn hàng, gồm các dòng hàng được đọc cùng đơn; tìm đơn theo mã và tra cứu theo người mua nhờ chỉ mục phù hợp.
- **Redis:** lưu cache giỏ hàng đang hoạt động bằng khóa có thời hạn; thiết kế cách làm mới hoặc hết hạn khi dữ liệu nguồn thay đổi.
- **Cassandra:** lưu hoạt động truy cập theo người dùng và khoảng thời gian, với partition key và clustering key phục vụ đúng truy vấn báo cáo.
- **Neo4j:** lưu quan hệ người dùng–sản phẩm–danh mục để truy vấn các chuỗi tương tác và gợi ý liên quan.

Không có yêu cầu dùng đủ bốn kho trong một hệ thống. Tăng số kho dữ liệu cũng tăng chi phí vận hành, giám sát, bảo mật và đồng bộ. **Bắt đầu từ kiểu truy vấn thực tế, sau đó mới chọn mô hình lưu trữ.**

## 4. Vị trí của lớp truy cập NoSQL trong kiến trúc Java

Trong kiến trúc phân lớp, hexagonal hoặc clean architecture, công nghệ lưu trữ thường nằm ở **infrastructure/data adapter**. Phần ứng dụng thể hiện nhu cầu truy cập qua một giao diện có ý nghĩa nghiệp vụ, thay vì buộc use case biết các câu lệnh hoặc kiểu dữ liệu riêng của database.

~~~mermaid
flowchart TD
    A["HTTP API / Messaging / Scheduled job"] --> B["Application service / Use case"]
    B --> C["Port: giao diện truy cập dữ liệu"]
    C --> D["Adapter: MongoDB / Redis / Cassandra / Neo4j"]
    D --> E["Java driver / Spring Data integration"]
    E --> F[("Kho dữ liệu phi quan hệ")]
    B --> G["Domain model và quy tắc nghiệp vụ"]
    D --> H["Mapping: domain ↔ storage model"]
~~~

**Đường phụ thuộc trong mã nguồn** thường được thiết kế như sau:

- **Domain** chứa các khái niệm và quy tắc nghiệp vụ; tránh phụ thuộc vào lớp Document, Redis command hoặc Neo4j Node.
- **Application** điều phối use case và phụ thuộc vào interface của port.
- **Infrastructure** hiện thực port; nắm chi tiết collection, key, partition, query, driver và cấu hình kết nối.
- **API/controller** chuyển giao thức bên ngoài thành lời gọi ứng dụng; không trực tiếp tự thực hiện truy vấn và quyết định nghiệp vụ.

Sơ đồ trên mô tả **luồng gọi lúc chạy**; về phụ thuộc mã nguồn, adapter hiện thực interface do phía application/domain định nghĩa. Điều này cho phép thay đổi cách lưu trữ, viết test bằng fake adapter và giữ logic nghiệp vụ dễ hiểu. Với ứng dụng nhỏ, không nhất thiết tạo quá nhiều lớp; điểm cốt lõi là giữ ranh giới trách nhiệm rõ ràng.

### 4.1. Port, adapter, driver khác nhau thế nào?

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Port** | “Ứng dụng cần thao tác dữ liệu nào?” | Tìm tùy chọn theo user ID, lưu tùy chọn |
| **Adapter/repository implementation** | “Thao tác đó được thực hiện trên kho nào, bằng truy vấn gì?” | Đọc collection và thay thế document trong MongoDB |
| **Driver/client** | “Gửi lệnh đến server qua kết nối, giao thức nào?” | MongoDB Java Sync Driver, Neo4j Java Driver |
| **Data model/mapper** | “Đổi qua lại giữa kiểu dữ liệu ứng dụng và kiểu lưu trữ thế nào?” | UserPreferences ↔ BSON Document |
| **Database** | “Lệnh được thực thi và dữ liệu được giữ ở đâu?” | MongoDB collection, Redis key, Cassandra table, Neo4j graph |

Trong Spring Boot, các thư viện Spring Data có thể cung cấp repository abstraction và tự hiện thực nhiều thao tác. Dù dùng abstraction này, bạn vẫn cần hiểu truy vấn thực, chỉ mục, chi phí mạng và ngữ nghĩa nhất quán bên dưới.

## 5. Ví dụ Java: một use case với MongoDB

Giả sử ứng dụng lưu tùy chọn giao diện của người dùng vào một collection. Phía ứng dụng chỉ muốn thao tác với đối tượng **UserPreferences**; việc lưu bằng MongoDB là trách nhiệm của adapter.

### 5.1. Mô hình và port phía ứng dụng

~~~java
import java.util.Optional;

// Ví dụ dùng Java 17+; đặt các kiểu này ở những file phù hợp trong dự án.
record UserPreferences(String userId, String theme, String locale) {}

interface UserPreferencesStore {
    Optional<UserPreferences> findByUserId(String userId);
    void upsert(UserPreferences preferences);
}

final class ChangeUserPreferences {
    private final UserPreferencesStore store;

    ChangeUserPreferences(UserPreferencesStore store) {
        this.store = store;
    }

    void execute(String userId, String theme, String locale) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        if (!"light".equals(theme) && !"dark".equals(theme)) {
            throw new IllegalArgumentException("unsupported theme");
        }
        store.upsert(new UserPreferences(userId, theme, locale));
    }
}
~~~

Interface **UserPreferencesStore** nói lên *hệ thống cần gì* mà không yêu cầu lớp nghiệp vụ biết BSON, collection hoặc câu lệnh MongoDB. Trong hệ thống thực, danh tính người dùng phải được xác thực và kiểm tra quyền sở hữu trước khi thay đổi tùy chọn; ví dụ đang lược giản phần HTTP và bảo mật để làm rõ ranh giới lưu trữ.

### 5.2. Adapter hiện thực bằng MongoDB Java Sync Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import java.util.Optional;

import static com.mongodb.client.model.Filters.eq;

final class MongoUserPreferencesStore implements UserPreferencesStore {
    private final MongoCollection<Document> collection;

    MongoUserPreferencesStore(MongoDatabase database) {
        this.collection = database.getCollection("user_preferences");
    }

    @Override
    public Optional<UserPreferences> findByUserId(String userId) {
        Document doc = collection.find(eq("_id", userId)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new UserPreferences(
            doc.getString("_id"),
            doc.getString("theme"),
            doc.getString("locale")
        ));
    }

    @Override
    public void upsert(UserPreferences preferences) {
        Document doc = new Document("_id", preferences.userId())
            .append("theme", preferences.theme())
            .append("locale", preferences.locale());

        collection.replaceOne(
            eq("_id", preferences.userId()),
            doc,
            new ReplaceOptions().upsert(true)
        );
    }
}
~~~

Điểm đáng chú ý:

1. **Collection và BSON** chỉ xuất hiện trong adapter. Phần application nhận lại UserPreferences.
2. Truy vấn theo **_id** sử dụng chỉ mục duy nhất được MongoDB tạo cho trường này. Đây là ví dụ có đường truy cập rõ ràng; truy vấn theo trường khác cần xem xét chỉ mục riêng.
3. **replaceOne(..., upsert(true))** tạo tài liệu nếu chưa tồn tại hoặc thay thế toàn bộ tài liệu phù hợp. Ví dụ chọn thay thế cả tài liệu; khi chỉ muốn cập nhật vài trường, cần cân nhắc **updateOne** với toán tử phù hợp để tránh mất các trường ngoài dự kiến.
4. Một lệnh ghi đơn lẻ có ngữ nghĩa nguyên tử trên phạm vi một tài liệu trong MongoDB. Điều đó không tự bảo đảm giao dịch nguyên tử với việc phát sự kiện hay ghi sang kho dữ liệu khác.
5. Ví dụ chưa xử lý version, cạnh tranh cập nhật, timeout và mapping lỗi. Ở hệ thống có nhiều tác nhân cập nhật, cần xác định rõ chiến lược chống ghi đè và điều kiện retry.

**Vị trí khởi tạo kết nối:** ứng dụng thường tạo một **MongoClient** có cấu hình và quản lý vòng đời ở tầng infrastructure (chẳng hạn Spring bean), rồi truyền **MongoDatabase** cho adapter. Không nên tạo client mới cho từng HTTP request. Thông tin đăng nhập và URI phải đến từ cơ chế cấu hình/bí mật phù hợp, không gắn cứng vào mã nguồn.

### 5.3. Nếu chuyển sang công nghệ khác thì sao?

Use case và interface có thể giữ nguyên, nhưng adapter và mô hình lưu trữ sẽ thay đổi:

- **Redis adapter** có thể lưu dữ liệu đã mã hóa theo khóa như user-preferences:{id}, cần quy định TTL và cách đọc nhiều trường.
- **Cassandra adapter** cần xác định partition key, kiểu truy vấn được phép và cấu trúc bảng phục vụ các trường hợp đọc/ghi.
- **Neo4j adapter** sẽ phù hợp hơn khi trường dữ liệu chính là các nút và quan hệ cần duyệt, ít hợp lý nếu chỉ để lưu vài cặp giá trị đơn giản.

Đổi adapter không luôn là “thay một thư viện”: mỗi kho có ngữ nghĩa cập nhật, index, nhất quán và giới hạn riêng. Một port thiết kế quá chung, chẳng hạn “query bất kỳ”, thường che mất các khác biệt quan trọng này.

## 6. Thiết kế truy cập bắt đầu từ câu hỏi nghiệp vụ

Lấy ví dụ hệ thống cần lưu đơn hàng:

| Câu hỏi cần trả lời | Ảnh hưởng đến thiết kế |
|---|---|
| Có cần đọc toàn bộ đơn cùng các dòng hàng theo mã đơn không? | Có thể cân nhắc gom các dòng hàng vào tài liệu đơn hàng; xác định giới hạn kích thước và kiểu cập nhật |
| Có cần liệt kê 20 đơn mới nhất của một người dùng không? | Cần mô hình truy vấn theo người dùng và thời điểm, cùng chỉ mục/thứ tự phù hợp |
| Có bao nhiêu đơn mỗi giây và dữ liệu tăng trong bao lâu? | Tác động đến thông lượng, dung lượng, phân vùng và chính sách lưu trữ |
| Các tác nhân có cập nhật cùng đơn không? | Cần xét điều kiện cập nhật, version và phạm vi giao dịch |
| Sau khi ghi, ai cần đọc ngay kết quả mới nhất? | Cần xác định yêu cầu nhất quán và mức trễ chấp nhận được |
| Đơn hàng có thể mất hoặc chỉ là cache có thể tái tạo? | Quyết định nguồn dữ liệu chuẩn, độ bền, backup và phục hồi |

Chọn theo **access pattern**: thao tác nào phổ biến, khóa nào có sẵn, cần tìm theo điều kiện nào, khối lượng bao nhiêu và độ trễ nào phải đạt. Đó là lý do thiết kế NoSQL đôi khi bắt đầu từ truy vấn cụ thể rồi mới lựa chọn cấu trúc lưu trữ.

### Không phải mọi dữ liệu đều nên lưu chung trong một kho

Một ứng dụng có thể dùng cơ sở dữ liệu quan hệ làm nguồn dữ liệu chuẩn cho thanh toán, MongoDB cho một số tổng thể tài liệu và Redis cho cache. Cách dùng nhiều công nghệ được gọi là **polyglot persistence**. Nó có lợi khi mỗi kho giải quyết một nhu cầu rõ ràng, nhưng đòi hỏi cơ chế đồng bộ, kiểm soát lỗi và vận hành tương ứng.

Ví dụ dữ liệu đơn hàng chuẩn nằm ở database A, còn Redis chỉ lưu bản sao để tăng tốc đọc. Khi đơn hàng thay đổi, ứng dụng phải quyết định cách làm mới hoặc vô hiệu hóa cache. Không thể coi việc ghi database A và Redis là một giao dịch nguyên tử chỉ vì cả hai được gọi trong cùng một hàm Java.

## 7. Những khác biệt kỹ thuật ảnh hưởng trực tiếp đến kiến trúc

### 7.1. Cách tổ chức dữ liệu và truy vấn

**MongoDB:** Tài liệu thuận tiện khi dữ liệu lồng nhau thường được đọc/ghi cùng nhau. Nhưng nhúng quá nhiều dữ liệu làm tài liệu phình to; tham chiếu quá nhiều có thể tăng số lượt đọc. Cần biết những trường được lọc/sắp xếp, index và giới hạn kích thước tài liệu.

**Redis:** Đường đọc phổ biến bắt đầu từ một khóa cụ thể. TTL và chính sách loại bỏ dữ liệu giúp quản lý cache, nhưng cũng có nghĩa dữ liệu có thể biến mất nếu thiết kế như cache. Không nên mặc định mọi cấu hình Redis đều bảo đảm độ bền như hệ thống lưu trữ nguồn; phải xét chế độ persistence và replication.

**Cassandra:** Việc truy vấn phụ thuộc mạnh vào partition key và clustering key. Thiết kế phân vùng không phù hợp có thể gây hotspot hoặc phân vùng quá lớn. CQL có cú pháp quen thuộc nhưng không cung cấp cùng kiểu join/truy vấn tùy ý như một RDBMS điển hình.

**Neo4j:** Khi câu hỏi xoay quanh “ai liên quan đến ai qua mấy bước”, biểu diễn bằng nút và cạnh thuận tiện. Cần xác định điểm bắt đầu duyệt, độ dài đường đi, ràng buộc và index cho các nút đầu vào; truy vấn đồ thị không giới hạn có thể rất đắt.

### 7.2. Nhất quán không phải một công tắc chung

Khi nói “đọc được dữ liệu mới nhất”, phải đặt câu hỏi **ở đâu, sau thao tác nào, với cấu hình và kiểu đọc nào**. Một vài ví dụ:

- MongoDB có các mức **read concern/write concern** và lựa chọn đọc theo topology; các tùy chọn này ảnh hưởng đến độ bền, khả năng quan sát và hành vi khi xảy ra lỗi.
- Cassandra cho phép cấu hình **consistency level** theo thao tác, đánh đổi giữa xác nhận từ các replica, độ trễ và khả năng đáp ứng; cơ chế so sánh/ghi có điều kiện dùng ngữ nghĩa khác ghi thông thường.
- Redis có thao tác nguyên tử cho từng lệnh và các khả năng transaction/script riêng, nhưng cập nhật đồng thời hai hệ thống độc lập vẫn cần giải pháp phối hợp.
- Neo4j hỗ trợ giao dịch ACID trong phạm vi database theo các bảo đảm được tài liệu của hệ thống xác định.

Không nên đưa ra cam kết “strong consistency” hoặc “eventual consistency” cho toàn bộ ứng dụng chỉ từ tên sản phẩm. Cam kết thực tế phải gắn với đường đọc/ghi, topology, cấu hình và trường hợp lỗi.

### 7.3. Giao dịch và lỗi phân tán

Một luồng “ghi đơn hàng rồi phát sự kiện” có thể gặp lỗi sau khi database đã ghi thành công nhưng trước khi broker nhận sự kiện. Ngược lại, ứng dụng có thể timeout khi ghi và **không biết** database đã áp dụng lệnh hay chưa. Các hướng thiết kế thường dùng gồm:

- **Idempotency:** ghi lại cùng một yêu cầu nhiều lần mà không tạo thêm tác dụng ngoài ý muốn; ví dụ dùng mã nghiệp vụ duy nhất.
- **Điều kiện cập nhật/version:** tránh tác nhân ghi sau âm thầm ghi đè thay đổi của tác nhân trước.
- **Outbox/event-driven synchronization:** phối hợp cập nhật nguồn chuẩn với việc xuất bản sự kiện một cách có thể khôi phục, khi có nhu cầu đồng bộ các hệ.
- **Retry có giới hạn:** chỉ retry các trường hợp có thể phục hồi, có backoff và cân nhắc tính idempotent; không retry vô hạn mọi lỗi.

Đó là mối quan tâm của cả application và infrastructure, không chỉ của driver.

## 8. Đường đọc và đường ghi trong ứng dụng thực tế

Đọc và ghi có thể có đặc điểm rất khác nhau. Ví dụ luồng đọc hồ sơ:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant R as Repository adapter
    participant D as Database
    C->>A: GET /profiles/{id}
    A->>R: findById(id)
    R->>D: Truy vấn theo khóa/index
    D-->>R: Tài liệu hoặc không tìm thấy
    R-->>A: Optional<Profile>
    A-->>C: Dữ liệu hợp lệ hoặc 404
~~~

Khi triển khai, một số quyết định xuyên suốt cần được nêu rõ:

| Vấn đề | Câu hỏi thiết kế cần giải đáp |
|---|---|
| **Kết nối** | Client có được dùng chung và quản lý vòng đời đúng không? Pool, timeout, TLS được cấu hình thế nào? |
| **Ánh xạ dữ liệu** | Trường thiếu, kiểu sai, schema cũ/mới được xử lý thế nào? |
| **Hiệu năng** | Truy vấn dùng khóa/index gì, số round trip bao nhiêu, có giới hạn kết quả không? |
| **Nhất quán** | Sau ghi cần đọc ngay kết quả nào? Có cache hoặc replica trong đường đọc không? |
| **An toàn** | Ai được phép đọc/ghi, tài khoản DB được cấp quyền tối thiểu chưa, dữ liệu nhạy cảm có được bảo vệ không? |
| **Xử lý lỗi** | Phân biệt không tìm thấy với timeout, lỗi kết nối, xung đột cập nhật và dữ liệu không hợp lệ ra sao? |
| **Quan sát** | Có theo dõi độ trễ, tỷ lệ lỗi, timeout, truy vấn chậm, saturation và trace theo thao tác không? |

Một kết quả **không tìm thấy** thường thuộc luồng nghiệp vụ hợp lệ (ví dụ 404); **timeout** và **connection failure** là sự cố truy cập. Trả về dữ liệu rỗng cho mọi exception sẽ che giấu hỏng hóc. Trong API đồng bộ, việc có nên trả 5xx, có thể retry hay dùng dữ liệu cache cũ phải dựa trên yêu cầu nghiệp vụ cụ thể.

### Khác biệt giữa cache và nguồn dữ liệu chuẩn

~~~mermaid
flowchart LR
    A["Application"] --> B{"Cache hit?"}
    B -- "Có" --> C["Trả dữ liệu cache"]
    B -- "Không" --> D["Đọc nguồn dữ liệu chuẩn"]
    D --> E["Ghi cache với TTL/phạm vi phù hợp"]
    E --> F["Trả kết quả"]
~~~

Sơ đồ thể hiện mô hình **cache-aside** đơn giản. Nó chưa mô tả đồng thời ghi, cache stampede, cache chứa dữ liệu cũ hoặc chính sách không cache kết quả rỗng. Với thao tác cập nhật, cần quy định rõ việc vô hiệu hóa cache và chấp nhận độ trễ đồng bộ; Redis không tự biết rằng một tài liệu MongoDB vừa thay đổi.

## 9. Sai lầm thường gặp khi bắt đầu dùng NoSQL

| Nhận định/thiết kế dễ sai | Cách nhìn và hướng xử lý |
|---|---|
| “NoSQL không cần schema.” | Dữ liệu vẫn có hợp đồng về trường, kiểu và phiên bản; thiết kế validation và tiến hóa dữ liệu. |
| “Có database mới thì chuyển mọi bảng sang đó.” | So sánh theo loại truy vấn, giao dịch, khả năng vận hành, dữ liệu hiện hữu và chi phí chuyển đổi. |
| “Dùng repository là khỏi cần hiểu truy vấn.” | Xem câu lệnh sinh ra, index, số lần round trip, phân trang và giới hạn kết quả. |
| “Chỉ cần tăng số node là tăng tốc.” | Phân vùng lệch, hotspot, truy vấn sai và network vẫn có thể là nút thắt. |
| “Timeout nghĩa là ghi thất bại.” | Timeout có thể xảy ra sau khi server đã ghi; thiết kế idempotency và xác minh trạng thái khi cần. |
| “Dữ liệu cache giống hệt nguồn chuẩn.” | Chấp nhận/giới hạn dữ liệu cũ, TTL, invalidation và khả năng cache miss. |
| “Truy vấn nghiệp vụ nên đặt trong controller.” | Đưa logic use case vào application và truy cập kỹ thuật vào adapter/repository phù hợp. |

## 10. Bài tập tự áp dụng

**Bối cảnh:** Bạn thiết kế dịch vụ Java lưu hồ sơ tài khoản, token phiên đăng nhập, lịch sử lượt xem sản phẩm và mạng lưới quan hệ theo dõi giữa người dùng.

1. Viết ra **ba truy vấn chính** cho từng loại dữ liệu, gồm khóa đầu vào, điều kiện tìm kiếm và yêu cầu độ trễ.
2. Chọn mô hình document, key–value, wide-column hoặc graph cho từng nhu cầu; giải thích vì sao. Có thể giữ một số dữ liệu ở hệ quan hệ hoặc gom bớt kho lưu trữ nếu phù hợp.
3. Vẽ luồng **controller → application → port → adapter → driver → database** cho một thao tác đọc.
4. Chỉ ra dữ liệu nào là **nguồn chuẩn**, dữ liệu nào có thể tái tạo, và điều gì xảy ra nếu cache hỏng hoặc lệnh ghi timeout.
5. Nêu một chỉ mục/partition key cần thiết và một tình huống cạnh tranh cập nhật cần kiểm soát.

**Một phương án tham khảo:** hồ sơ được đọc nguyên khối có thể lưu bằng document; phiên ngắn hạn có thể dùng key–value kèm TTL; lịch sử sự kiện rất lớn có thể cân nhắc wide-column với phân vùng theo mẫu truy vấn; mạng quan hệ nhiều bước có thể cân nhắc graph. Đây là giả thuyết kiến trúc ban đầu: quyết định cuối cùng cần dựa trên lưu lượng, kích thước dữ liệu, nghiệp vụ giao dịch và yêu cầu vận hành thực tế.

## 11. Ghi nhớ trước khi đi sâu vào driver

Truy cập NoSQL trong Java là **một ranh giới kiến trúc** nối yêu cầu nghiệp vụ với mô hình lưu trữ cụ thể. Bắt đầu từ câu hỏi ứng dụng cần đọc/ghi dữ liệu gì; chọn mô hình, khóa và chỉ mục phục vụ câu hỏi đó; diễn tả nhu cầu qua port có ý nghĩa; hiện thực truy cập trong adapter bằng driver phù hợp; sau đó kiểm chứng nhất quán, độ bền, bảo mật, hiệu năng và hành vi khi lỗi.

Khi nắm được vị trí và trách nhiệm của từng lớp, bạn có cơ sở để học các thao tác MongoDB, Redis, Cassandra và Neo4j mà không nhầm cú pháp truy vấn với quyết định kiến trúc.
