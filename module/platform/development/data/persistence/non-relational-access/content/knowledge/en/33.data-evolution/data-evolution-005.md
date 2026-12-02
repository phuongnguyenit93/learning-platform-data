# Tạo hoặc thay chỉ mục khi hệ thống vẫn đang phục vụ

## Bối cảnh và mục tiêu

Trong hệ thống NoSQL đang chạy thật, một thay đổi tưởng như chỉ liên quan đến hiệu năng có thể tác động đến cả tính sẵn sàng: tạo chỉ mục cần đọc dữ liệu đã có, duy trì chỉ mục khi ghi mới, đồng bộ trạng thái giữa các nút và có thể khiến bộ tối ưu truy vấn chọn kế hoạch khác. Xóa chỉ mục cũ quá sớm có thể làm truy vấn đang hoạt động chậm đột ngột hoặc không còn được hỗ trợ.

Bài học thuộc học phần **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, tập trung vào cách ứng dụng Java truy cập MongoDB (document), Redis (key-value kết hợp tìm kiếm), Cassandra (wide-column) và Neo4j (graph). Chủ đề ở đây là **lập kế hoạch, triển khai và xác minh thay đổi chỉ mục khi ứng dụng vẫn phục vụ người dùng**, không đơn thuần là cú pháp tạo chỉ mục.

Sau bài học, bạn có thể:

1. Phân biệt việc tạo chỉ mục trên dữ liệu đã tồn tại với việc phục vụ truy vấn trong lúc chỉ mục đang xây dựng.
2. Thiết kế quy trình **mở rộng → xác minh → chuyển đổi → thu gọn** (*expand–verify–switch–contract*) cho một thay đổi chỉ mục có đường lui.
3. Chọn thao tác và dấu hiệu sẵn sàng phù hợp với MongoDB, Redis Search/Redis Query Engine, Cassandra SAI và Neo4j.
4. Đặt tiêu chí quan sát độ trễ, lỗi, I/O, dung lượng, replication và chi phí ghi trước khi phát hành.
5. Xử lý thất bại, ngừng triển khai và quay lại phương án truy vấn cũ mà không đánh đồng “lệnh tạo chỉ mục thành công” với “người dùng đã an toàn”.

## 1. Vì sao thay chỉ mục trên môi trường thật là một cuộc chuyển đổi?

Giả sử dịch vụ đơn hàng có 80 triệu bản ghi và API Java:

```text
GET /tenants/t-17/orders?from=2026-01-01&limit=50
```

Truy vấn cần lọc theo `tenantId`, lấy các đơn sau một thời điểm và sắp xếp `createdAt` giảm dần. Chỉ mục cũ trên riêng `createdAt` khiến cơ sở dữ liệu phải quét nhiều mục thuộc tenant khác. Thiết kế mới là chỉ mục ghép `(tenantId ASC, createdAt DESC)`.

Trong lúc xây dựng chỉ mục mới, vẫn có người tạo, sửa và hủy đơn. Hệ thống phải giải quyết đồng thời bốn bài toán:

- **Tính đúng đắn:** các bản ghi có trước và phát sinh trong quá trình xây dựng phải được biểu diễn đúng; điều kiện unique, partial, collation và kiểu dữ liệu phải khớp nghiệp vụ.
- **Tính sẵn sàng:** truy vấn/ghi tiếp tục thực hiện trong giới hạn SLO; một số engine vẫn cần khóa metadata hoặc khóa dữ liệu trong thời gian ngắn.
- **Chi phí tài nguyên:** quét dữ liệu, tạo cấu trúc mới, đồng bộ nút và cập nhật hai chỉ mục làm tăng CPU, I/O, RAM, dung lượng và thời gian ghi.
- **Khả năng quay lại:** mã ứng dụng còn có thể dùng đường truy vấn cũ trong giai đoạn chuyển tiếp; việc xóa chỉ mục cũ được trì hoãn đến khi có bằng chứng.

Một chỉ mục là **cấu trúc dẫn xuất từ dữ liệu gốc** nhưng vẫn có thể mang quy tắc nghiệp vụ: chỉ mục unique cưỡng chế tính duy nhất, chỉ mục TTL dẫn đến xóa dữ liệu. Vì vậy không được xem mọi thay đổi chỉ mục là thao tác tối ưu vô hại.

### Các kiểu thay đổi cần phân biệt

| Tình huống | Hành động thường phù hợp | Điểm cần kiểm tra |
|---|---|---|
Thêm chỉ mục mới để tăng tốc truy vấn | Tạo chỉ mục rồi chờ sẵn sàng; thử kế hoạch truy vấn | Tải xây dựng và tốc độ ghi |
Thay thứ tự/cột của chỉ mục ghép | Tạo định nghĩa mới cùng tồn tại với chỉ mục cũ **nếu engine cho phép** | Query planner và truy vấn tương thích |
Thêm ràng buộc unique | Kiểm tra trùng lặp, xử lý dữ liệu cũ và các luồng ghi đồng thời trước khi áp dụng | Vi phạm ràng buộc có thể làm build thất bại |
Thêm chỉ mục partial hoặc đổi collation | Đối chiếu tập bản ghi và ngữ nghĩa điều kiện | Kết quả/query plan khác dự kiến |
Thêm hoặc đổi TTL | Xác minh chính sách lưu trữ, bản ghi hết hạn và đường khôi phục dữ liệu | Dữ liệu có thể bị xóa, không chỉ tăng tốc truy vấn |
Đổi cơ chế tìm kiếm hoặc loại chỉ mục | Kiểm tra khả năng cùng tồn tại, cách backfill và cú pháp truy vấn từng engine | Có thể cần lộ trình chuyển đổi riêng |

## 2. Quy trình triển khai an toàn theo từng giai đoạn

```mermaid
flowchart TD
    A["Khảo sát: truy vấn, chỉ mục, SLO và dữ liệu"] --> B{"Đủ tài nguyên và có đường lui?"}
    B -- "Chưa" --> P["Bổ sung năng lực, sửa dữ liệu hoặc đổi kế hoạch"]
    P --> A
    B -- "Có" --> C["Tạo chỉ mục mới / chuẩn bị cấu trúc thay thế"]
    C --> D["Theo dõi xây dựng và đồng bộ dữ liệu"]
    D --> E{"Chỉ mục sẵn sàng và kết quả đúng?"}
    E -- "Không" --> R["Dừng phát hành, điều tra, giữ truy vấn cũ"]
    E -- "Có" --> F["Chuyển truy vấn theo canary rồi tăng dần lưu lượng"]
    F --> G{"SLO và kế hoạch truy vấn đạt chuẩn?"}
    G -- "Không" --> R
    G -- "Có" --> H["Giữ thời gian quan sát và xác nhận phụ thuộc"]
    H --> I["Xóa chỉ mục cũ có kiểm soát"]
```

### Giai đoạn A — Khảo sát và thiết lập đường cơ sở

Trước khi chạy DDL hoặc lệnh tìm kiếm, ghi lại:

- **Mẫu truy vấn:** predicate, thứ tự sắp xếp, phân trang, projection, giới hạn kết quả; phân biệt truy vấn đọc từ primary và replica.
- **Bộ chỉ mục hiện tại:** tên, trường và thứ tự trường, kiểu, unique, sparse/partial, collation, TTL, loại dữ liệu, cấu hình search analyzer.
- **Kế hoạch và chi phí thực tế:** lượng bản ghi được đọc so với lượng kết quả, p50/p95/p99, thời gian chờ pool kết nối, số request/giây, throughput ghi.
- **Sức chứa:** dung lượng trống và dự phòng tăng trưởng, CPU/IOPS, bộ nhớ, replication lag, mạng, compaction/backfill, áp lực cache.
- **Ràng buộc dữ liệu:** null/missing, dữ liệu cũ chưa chuẩn hóa, bản ghi trùng, tenant phân bố lệch, lượng ghi trong lúc build.
- **Đường lui:** mã ứng dụng hiện tại có dùng được chỉ mục cũ không, có `hint` ép tên chỉ mục không, thao tác quay lại có cần tái xây dựng hay không.

Lưu **kế hoạch truy vấn cùng tham số đại diện**, bao gồm tenant nhỏ, tenant lớn và khoảng thời gian rộng. Thử chỉ một tenant có dữ liệu ít thường bỏ sót truy vấn tệ nhất.

### Giai đoạn B — Dự trù tài nguyên và giới hạn vận hành

Xây dựng chỉ mục có thể làm cache dữ liệu bị đẩy ra ngoài; tốc độ ghi cũng có thể giảm vì mỗi mutation phải cập nhật thêm cấu trúc dẫn xuất. Nếu bảng/collection lớn, nên thử trên bản sao có quy mô và phân bố dữ liệu gần thật, rồi chọn khung lưu lượng thấp và giới hạn số job xây dựng đồng thời.

Thiết lập **ngưỡng dừng** dựa trên SLO và mức nền của chính dịch vụ. Ví dụ minh họa cho một hệ thống có SLO đọc p95 dưới 200 ms:

| Tín hiệu | Quan sát trước và trong triển khai | Ví dụ cổng dừng minh họa |
|---|---|---|
API đọc p95/p99 | So với 1–7 ngày cùng khung giờ | p95 vượt 200 ms liên tục 5 phút |
Lỗi/timeout | 5xx, query timeout, pool exhausted | Tỷ lệ lỗi vượt 0,5% liên tục 5 phút |
Ghi và replica | p95 ghi, hàng đợi, replication lag | Lag vượt 5 giây hoặc tăng không kiểm soát |
CPU, I/O, RAM | Utilization, IOPS, cache miss, queue | Chạm giới hạn đã phân bổ cho quá trình build |
Đĩa/compaction | Dung lượng trống, temporary files, backlog | Không còn đủ vùng dự phòng tính trước |
Trạng thái chỉ mục | Progress, trạng thái usable, lỗi build | Chưa sẵn sàng thì không chuyển lưu lượng |

Các con số trong bảng **chỉ là giả định bài tập**, không phải ngưỡng mặc định cho MongoDB/Redis/Cassandra/Neo4j. Đội vận hành phải thay bằng error budget, topology và khả năng phục hồi thực tế. Ngưỡng dừng cần gắn với hành động cụ thể: tạm dừng rollout ứng dụng, giảm tải job khi có cơ chế hỗ trợ, hủy build bằng thao tác được engine hỗ trợ, hoặc giữ nguyên đường truy vấn cũ. Không mặc định một lệnh xây dựng chỉ mục có thể hủy tức thì và an toàn ở mọi trạng thái.

### Giai đoạn C — Mở rộng: tạo cấu trúc mới trước

Khi công nghệ cho phép hai định nghĩa cùng tồn tại, tạo `idx_v2` trước và giữ `idx_v1`. Chỉ mục mới cần tên rõ ý nghĩa, cố định theo phiên bản để việc rà soát và dọn dẹp không phụ thuộc vào tên ngẫu nhiên.

Ở công nghệ **không cho phép cùng tồn tại hai định nghĩa trên cùng thuộc tính** hoặc không hỗ trợ thay cấu hình trực tiếp, phải có nhánh riêng: chuyển sang cột/trường mới, xây bảng đọc mới, triển khai dual-write/backfill có kiểm soát, hoặc lên lịch giai đoạn truy vấn chịu suy giảm. Không áp dụng máy móc “create v2 rồi drop v1”.

### Giai đoạn D — Xác minh trước khi chuyển đọc

Chỉ chuyển khi thỏa **cả ba** điều kiện:

1. **Hoàn tất kỹ thuật:** engine báo chỉ mục đã sẵn sàng để phục vụ trên các nút/partition liên quan; dữ liệu cũ đã được backfill theo cơ chế của engine.
2. **Đúng nghiệp vụ:** cùng bộ truy vấn mẫu cho kết quả tương đương về lọc, thứ tự, phân trang, null/missing và phân quyền tenant; các ràng buộc unique/TTL được kiểm tra riêng.
3. **Có lợi vận hành:** kế hoạch thực thi dùng chỉ mục dự kiến (hoặc một kế hoạch hiệu quả hơn), số bản ghi quét và độ trễ không tăng xấu; tốc độ ghi và tải tài nguyên vẫn trong ngân sách.

Tỷ lệ hoàn thành 100% hoặc việc DDL trả thành công **không tự chứng minh** kế hoạch truy vấn tốt. Bộ tối ưu có thể không chọn chỉ mục mới; ứng dụng có thể dùng một biến thể truy vấn khác.

### Giai đoạn E — Chuyển đổi ứng dụng và thu gọn

Phát hành thay đổi Java theo canary, chẳng hạn 1% → 10% → 50% → 100% lưu lượng, với thời gian đánh giá tại từng mức. Tỷ lệ chỉ minh họa; môi trường có lưu lượng thấp cần đo đủ số mẫu. Nếu chỉ mục phục vụ cho việc triển khai một truy vấn mới, hãy đặt đường truy vấn đó sau feature flag.

Giữ chỉ mục cũ qua ít nhất một chu kỳ lưu lượng đại diện và giai đoạn có thể rollback mã ứng dụng. Trước khi xóa, kiểm tra mọi client, worker nền, job báo cáo, job export, query hint và dashboard có phụ thuộc chỉ mục cũ hay không. Sau khi xóa phải tiếp tục quan sát vì chi phí ghi, dung lượng và lựa chọn kế hoạch truy vấn có thể thay đổi lần nữa.

## 3. MongoDB: tạo chỉ mục khi collection vẫn có truy cập

MongoDB hiện đại sử dụng quy trình xây dựng chỉ mục được tối ưu: có **khóa độc quyền ngắn ở đầu và cuối** quá trình, còn giai đoạn chính cho phép đọc/ghi xen kẽ. Vì vậy nói “không khóa” là không chính xác. Tùy phiên bản, điều kiện replica set và tải ghi, xây dựng vẫn gây áp lực đáng kể lên dịch vụ. Tùy chọn `background` cũ không còn tạo ra một chế độ build khác trong các phiên bản hiện đại.

### Ví dụ: chỉ mục ghép cho danh sách đơn hàng

Khảo sát trước:

```javascript
db.orders.getIndexes();

db.orders.find({ tenantId: "t-17" })
  .sort({ createdAt: -1 })
  .limit(50)
  .explain("executionStats");
```

Tạo chỉ mục mới mà vẫn giữ chỉ mục cũ:

```javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1 },
  { name: "orders_tenant_created_v2" }
);
```

Kiểm chứng với truy vấn có bộ lọc và sort thực tế:

```javascript
db.orders.find({
    tenantId: "t-17",
    createdAt: { $gte: ISODate("2026-01-01T00:00:00Z") }
  })
  .sort({ createdAt: -1 })
  .limit(50)
  .hint("orders_tenant_created_v2")
  .explain("executionStats");
```

`hint()` ở đây dùng **để kiểm định** chỉ mục mới trong một truy vấn có kiểm soát. Khi chuyển ứng dụng, nên đo cả kế hoạch **không ép hint**; hint gắn cứng với tên chỉ mục có thể khiến ứng dụng lỗi nếu chỉ mục bị xóa hoặc đổi tên.

Các dấu hiệu cần đọc trong `explain` gồm `winningPlan`, `totalKeysExamined`, `totalDocsExamined`, `nReturned` và `executionTimeMillis`. Không suy luận rằng mọi truy vấn có `IXSCAN` đều nhanh: nếu `totalKeysExamined` lớn gấp nhiều lần `nReturned` hoặc phải có bước sort tốn kém, thiết kế vẫn cần điều chỉnh. So sánh với nhiều bộ tham số và quan sát từ ứng dụng vì `executionTimeMillis` của một lần explain không phải phân vị latency của API.

Ví dụ Java với MongoDB synchronous driver:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;

final class OrderQueries {
    // Chạy bởi migration/admin job một lần, không chạy ở mỗi instance API.
    static void createCandidateIndex(MongoCollection<Document> orders) {
        orders.createIndex(
            Indexes.compoundIndex(
                Indexes.ascending("tenantId"),
                Indexes.descending("createdAt")
            ),
            new IndexOptions().name("orders_tenant_created_v2")
        );
    }

    // Truy vấn ứng dụng tiếp tục hoạt động khi chỉ mục mới đang được xây dựng.
    static List<Document> latestOrders(
            MongoCollection<Document> orders, String tenantId) {
        return orders.find(Filters.eq("tenantId", tenantId))
            .sort(Sorts.descending("createdAt"))
            .limit(50)
            .into(new ArrayList<>());
    }
}
```

Trong dự án thật, ứng dụng có thể triển khai nhiều replica. Nếu để mỗi replica tự tạo chỉ mục lúc khởi động, các lần triển khai dễ tranh chấp tài nguyên và khó theo dõi chủ sở hữu thay đổi schema. Hãy quản lý lệnh tạo/xóa chỉ mục qua migration job riêng, có thông tin phiên bản, log, quyền hạn và cửa kiểm tra.

**Quan sát MongoDB:** theo dõi `db.currentOp()` cho hoạt động xây dựng, CPU/I/O và temporary space, độ trễ đọc/ghi, trạng thái các replica, sự kiện log và tình trạng commit quorum. Trong replica set, MongoDB xây dựng đồng thời trên các thành viên chứa dữ liệu; quorum hoàn tất của index build khác với write concern của giao dịch. Không tự ý đổi chiến lược thành rolling index build ở production nếu không có phương án topology tương ứng.

**Trường hợp unique:** trước khi tạo chỉ mục `{ email: 1 }` với `unique: true`, cần kiểm tra bản ghi trùng, giá trị null/missing và các luồng ghi mới. MongoDB kiểm tra vi phạm đối với cả dữ liệu cũ và ghi đồng thời trước khi chấp nhận hoàn tất build; build có thể thất bại nếu vẫn còn trùng. Với sharded collection, cần xem thêm giới hạn unique theo shard key và cấu hình thực tế. **Trường hợp TTL:** xác minh chính sách retention và backup trước vì TTL khiến bản ghi hết hạn bị xóa theo cơ chế dọn dữ liệu của hệ thống.

Chỉ sau khi xác định không còn phụ thuộc vào chỉ mục cũ mới chạy, chẳng hạn:

```javascript
// Lệnh minh họa; phải thay tên bằng chỉ mục cũ đã kiểm chứng.
db.orders.dropIndex("orders_created_old");
```

## 4. Redis: thay chỉ mục tìm kiếm bằng phiên bản và alias

Redis thuần là kho key-value; không có secondary index tổng quát giống chỉ mục B-tree của RDBMS. Khi ứng dụng dùng **Redis Search/Redis Query Engine**, có thể khai báo chỉ mục trên Hash hoặc JSON qua `FT.CREATE` và dùng alias để chuyển truy vấn.

Giả sử dữ liệu được lưu dưới các key `catalog:<id>` dạng Hash có các trường `name`, `category` và `price`.

```text
FT.CREATE idx:catalog:v2 ON HASH PREFIX 1 catalog: SCHEMA name TEXT category TAG price NUMERIC SORTABLE

FT.INFO idx:catalog:v2

FT.SEARCH idx:catalog:v2 "@category:{laptop}" LIMIT 0 10
```

Lệnh tạo chỉ mục bắt đầu quá trình đưa dữ liệu đã có vào chỉ mục. Với dữ liệu cũ, công việc lập chỉ mục có thể diễn ra **bất đồng bộ**; vì vậy các tìm kiếm trên `idx:catalog:v2` lúc đầu chưa chắc bao quát toàn bộ tập dữ liệu. Dùng `FT.INFO` để xem tình trạng indexing, `percent_indexed`/`num_docs` (tùy phiên bản) và đối chiếu số lượng, mẫu kết quả theo nghiệp vụ.

Khi chỉ mục mới đã phục vụ đúng, chuyển alias mà client Java đang truy vấn:

```text
FT.ALIASUPDATE catalog_search idx:catalog:v2

FT.SEARCH catalog_search "@category:{laptop}" LIMIT 0 10
```

`FT.ALIASUPDATE` gán alias sang chỉ mục mới, thay liên kết với chỉ mục cũ nếu alias đã có. Đây là điểm chuyển đổi cho các request **bắt đầu sau lệnh**; nó không bảo đảm mọi request đang chạy đồng thời có cùng một snapshot. Mã ứng dụng nên truy vấn qua `catalog_search` để khi rollback có thể trỏ lại `idx:catalog:v1` sau khi xác minh chỉ mục đó còn hợp lệ.

Chỉ dọn `idx:catalog:v1` sau khi qua thời gian quan sát:

```text
FT.DROPINDEX idx:catalog:v1
```

Lưu ý `FT.DROPINDEX` **không kèm `DD`** chỉ xóa cấu trúc chỉ mục; thêm `DD` có ý nghĩa xóa cả document liên quan và có thể gây mất dữ liệu. Trước khi chuyển, đo thêm RAM dùng cho hai chỉ mục đồng thời, tốc độ lập chỉ mục, latency của `FT.SEARCH`/`FT.PROFILE` và ảnh hưởng của việc cập nhật các Hash.

Nếu hệ thống chỉ dùng Redis key-value truyền thống mà chưa bật thành phần Search, phương án có thể là tự duy trì tập/set/hash phụ trợ hoặc một search service khác. Khi ấy cần thiết kế dual-write, backfill và chuyển đọc riêng; không thể đem trực tiếp lệnh `FT.CREATE` áp dụng cho mọi deployment Redis.

## 5. Cassandra: quan tâm loại chỉ mục, phân vùng và schema agreement

Cassandra được tối ưu cho các truy vấn có thể định tuyến theo **partition key**. Secondary indexing không tự khắc phục được phân vùng sai hoặc truy vấn quét quá rộng. Các dạng chỉ mục có giới hạn khác nhau: legacy secondary index (2i) và **Storage-Attached Indexing (SAI)**, trong đó SAI được hỗ trợ trên Apache Cassandra 5.0 và một số sản phẩm liên quan. Phải kiểm tra chính xác phiên bản và loại index hiện có trước khi sửa.

Ví dụ thêm chỉ mục SAI trên một cột của bảng có sẵn:

```sql
CREATE CUSTOM INDEX IF NOT EXISTS orders_customer_idx
ON shop.orders (customer_id)
USING 'StorageAttachedIndex';
```

Đây là cú pháp minh họa cho Apache Cassandra 5.0; chỉ dùng khi schema, kiểu cột, truy vấn và phân bố dữ liệu thật phù hợp. Khi tạo trên bảng đã có dữ liệu, phải tính chi phí lập chỉ mục các SSTable cũ, các mutation mới, compaction và tải I/O trên từng node. Không chuyển đường đọc chỉ dựa trên việc lệnh CQL trả thành công; cần kiểm tra trạng thái index qua thông tin vận hành của bản Cassandra đang dùng, **schema agreement**, log/index build và chạy truy vấn kiểm chứng với tải đại diện.

Đặc biệt, **SAI không hỗ trợ `ALTER INDEX`** để đổi trực tiếp định nghĩa. Tài liệu Cassandra hướng dẫn drop rồi tạo lại khi cần thay cấu hình; một số kiểu chỉ mục/cột cũng không cho phép hai định nghĩa cạnh tranh cùng tồn tại. Vì thế phải phân tích khả năng áp dụng mẫu `v1/v2` cho **đúng schema và engine**:

1. Nếu có thể thêm chỉ mục cho **cột khác** và truy vấn mới vẫn có đường đọc cũ, tạo trước rồi chuyển dần như quy trình chung.
2. Nếu thay định nghĩa **trên cùng cột** và không thể xây song song, cân nhắc một cột/bảng đọc thay thế có dual-write/backfill hoặc một cửa sổ vận hành cho drop/recreate và xây dựng lại.
3. Nếu đổi cả partition key hoặc nhu cầu truy vấn căn bản, thường cần **thiết kế bảng theo truy vấn mới**; thêm index không thay thế công việc chuyển mô hình dữ liệu.

Với Cassandra, rollback có thể đòi hỏi xây dựng lại chỉ mục cũ; đó là lý do cần xác định trước khối lượng dữ liệu, mức chịu tải và điều kiện phục hồi. Tránh `ALLOW FILTERING` như một cách “vá” sau khi drop chỉ mục: nó có thể biến truy vấn thành đọc/quét lớn và làm hại toàn cluster.

## 6. Neo4j: chờ trạng thái ONLINE rồi kiểm tra PROFILE

Neo4j cung cấp các kiểu search-performance index như range, text, point và full-text. Một chỉ mục mới thường trải qua trạng thái `POPULATING` trước khi trở thành `ONLINE`; khi còn `POPULATING`, nó chưa được dùng để phục vụ truy vấn theo cơ chế chỉ mục thông thường.

Ví dụ một truy vấn ứng dụng cần tìm đơn hàng theo tenant và khoảng thời gian. Chỉ mục cũ có thể chỉ bao gồm `createdAt`; tạo thêm chỉ mục ghép mới:

```cypher
CREATE RANGE INDEX order_tenant_created_v2 IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.createdAt);

SHOW INDEXES
YIELD name, state, populationPercent
WHERE name = 'order_tenant_created_v2'
RETURN name, state, populationPercent;
```

Sau khi chỉ mục `ONLINE`, đo kế hoạch thực tế:

```cypher
PROFILE
MATCH (o:Order)
WHERE o.tenantId = $tenantId AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt DESC
LIMIT 50;
```

Kiểm tra toán tử truy cập, số hàng trung gian, database hits và tổng thời gian. Nếu kế hoạch vẫn không dùng chỉ mục như kỳ vọng, xem xét dạng predicate, cardinality, thống kê, việc ép index hint, thứ tự trường và phiên bản Neo4j. **Không coi việc tạo thành công là bắt buộc planner phải dùng.**

Điểm cần tránh: đặt tên mới cho **cùng schema và cùng loại index** chưa chắc tạo ra hai bản độc lập; `IF NOT EXISTS` có thể bỏ qua thao tác khi định nghĩa tương ứng đã tồn tại. Muốn thay chỉ mục, hãy kiểm tra `SHOW INDEXES` và điều kiện trùng schema/constraint, thay vì chỉ đổi hậu tố tên.

Khi mã ứng dụng đã chuyển và chỉ mục cũ không còn phụ thuộc, xóa theo tên đã xác định:

```cypher
DROP INDEX order_created_old IF EXISTS;
```

Nếu chỉ mục cũ do **constraint sở hữu** thì việc xóa index không giống xóa performance index độc lập; cần kiểm tra cột `owningConstraint` và đánh giá ảnh hưởng ngữ nghĩa trước khi sửa constraint.

## 7. Sự khác biệt giữa bốn nền tảng

| Đặc điểm | MongoDB | Redis Search / Query Engine | Cassandra (SAI) | Neo4j |
|---|---|---|---|---|
Đơn vị chỉ mục | Collection, field/compound key | Hash/JSON theo prefix/schema tìm kiếm | Cột trong bảng CQL, liên kết với memtable/SSTable | Label/type và property |
Xây trên dữ liệu cũ | Quét collection; đọc/ghi xen kẽ nhưng có khóa ngắn | Backfill tài liệu cũ bất đồng bộ | Xây trên dữ liệu cũ theo cơ chế index/SSTable; tải theo node | `POPULATING` rồi `ONLINE` |
Kiểm chứng | `getIndexes`, `currentOp`, `explain` | `FT.INFO`, tìm kiếm mẫu, `FT.PROFILE` | Schema agreement, trạng thái build/log/metrics, tracing | `SHOW INDEXES`, `PROFILE` |
Chuyển truy vấn | Query planner hoặc đổi truy vấn/hint | Alias bằng `FT.ALIASUPDATE` | Đổi truy vấn sau khi chỉ mục/đường đọc sẵn sàng | Planner hoặc Cypher hint có kiểm soát |
Vấn đề đặc biệt | Commit quorum, unique, TTL, shard | Hai index cùng tốn RAM; `DD` có thể xóa dữ liệu | Partition key, loại index và giới hạn alter | `POPULATING`, index trùng schema, constraint |

**Không có một lệnh “CREATE INDEX ONLINE” chung** cho cả bốn hệ thống. “Online” phải được định nghĩa bằng hành vi thực tế: trong giai đoạn xây dựng, yêu cầu nào vẫn được phục vụ, chi phí tải tăng bao nhiêu, khi nào dữ liệu cũ đã xuất hiện đủ và làm sao chứng minh chỉ mục thực sự được dùng.

## 8. Kiểm thử tính đúng đắn và hiệu năng bằng bộ truy vấn đại diện

Một bộ thử nghiệm có giá trị cần đi qua từng nhóm dữ liệu và luồng ghi:

| Nhóm thử | Ví dụ đầu vào | Bằng chứng mong đợi |
|---|---|---|
Dữ liệu cũ | Đơn hàng có trước ngày tạo chỉ mục | Đủ bản ghi, đúng sort và filter |
Dữ liệu phát sinh trong build | Tạo/sửa/xóa đơn khi index đang xây | Kết quả sau khi index sẵn sàng khớp nguồn |
Cardinality lệch | Tenant có 10 đơn và tenant có 10 triệu đơn | Không có đường truy vấn nào vượt SLO |
Giới hạn thời gian | Đầu/cuối ngày, timestamp null, múi giờ | Không lệch ranh giới hoặc thứ tự |
Thay đổi dữ liệu | Cập nhật trường indexed, xóa bản ghi, TTL nếu có | Không còn kết quả “ma”, dữ liệu mất chỉ đúng chính sách |
Ràng buộc | Email trùng, giá trị thiếu, kiểu không chuẩn | Unique đúng hoặc build bị chặn có lý do |
Ứng dụng cũ/mới đồng thời | Hai phiên bản Java trong rolling deployment | Cả hai truy vấn được cho phép và đúng |
Mất nút/tăng tải | Replica/node lag, I/O bão hòa | Quy trình dừng và khôi phục theo runbook |

Trong kiểm thử kết quả, có thể so **tập ID** giữa đường đọc cũ và mới khi cùng phạm vi nghiệp vụ; với truy vấn có thứ tự, so cả thứ tự và phân trang. Đừng chỉ so tổng số bản ghi nếu bản ghi có thể bị mất ở một nhóm và trùng ở nhóm khác. Khi dữ liệu đang thay đổi liên tục, cần snapshot/cửa sổ ổn định hoặc tiêu chí đồng bộ theo watermark để so sánh có ý nghĩa.

### Đo đến API Java, không dừng ở lệnh database

Phân vị API phản ánh cả network, pool, serialization, logic lọc tại ứng dụng và retry; số đo trong database phản ánh một phần khác của đường đi. Vì vậy việc `explain` tốt lên không đủ để kết luận sản phẩm nhanh hơn.

Gắn trace/metrics với **phiên bản ứng dụng, tên truy vấn và mốc triển khai chỉ mục**. Với canary, so sánh theo cùng loại tenant, payload và khoảng thời gian; tránh so nhóm canary ít dữ liệu với nhóm control nhiều dữ liệu. Theo dõi query timeout, error budget và write latency trong cả lúc build lẫn sau khi xóa index cũ.

## 9. Xử lý tình huống xấu và rollback

| Tình huống | Hành động trước mắt | Hướng quay lại |
|---|---|---|
Index build làm tải hệ thống vượt ngưỡng | Dừng tăng lưu lượng, đánh giá giảm tải/hủy build theo tài liệu engine | Giữ đường truy vấn cũ; chỉ xóa cấu trúc mới khi an toàn |
Tạo unique index báo duplicate | Giữ constraint/ứng dụng cũ, tìm và sửa dữ liệu xung đột | Không chuyển nghiệp vụ sang giả định unique mới |
Redis Search chưa index hết dữ liệu cũ | Không chuyển alias, tiếp tục quan sát hoặc sửa lỗi backfill | Alias vẫn trỏ index cũ |
Neo4j index chưa `ONLINE` hoặc `FAILED` | Không phát hành truy vấn phụ thuộc index mới | Giữ chỉ mục và query cũ |
Cassandra không thể giữ hai định nghĩa cùng cột | Dừng bước thay thế theo mẫu song song | Dùng phương án bảng/cột thay thế hoặc cửa sổ đổi index đã hoạch định |
Query mới chậm ở một tenant lớn | Rollback feature flag/canary, lưu query plan và mẫu truy vấn | Giữ index cũ cho tới khi xử lý xong |
Đã xóa chỉ mục cũ rồi mới phát hiện phụ thuộc | Khôi phục đường truy vấn/định nghĩa từ runbook, đánh giá tải rebuild | Không thể giả định rollback tức thời; cần thời gian lập chỉ mục lại |

**Ranh giới rollback:** quay lại phiên bản Java trước đây chưa chắc khôi phục được hành vi nếu đã xóa index cũ. Việc xây lại index có thể tốn nhiều tài nguyên và thời gian. Với unique/TTL, tác động nghiệp vụ hoặc bản ghi bị xóa có thể không đảo ngược chỉ bằng lệnh `DROP INDEX`. Vì vậy thời điểm thu gọn là một quyết định triển khai riêng, có xác nhận và kế hoạch khôi phục dữ liệu thích hợp.

### Một runbook rút gọn có thể mang vào production

1. Ghi mã thay đổi, owner, topology, tên chỉ mục cũ/mới và liên kết dashboard; chụp baseline p95/p99, lỗi, write latency và disk.
2. Xác minh phiên bản engine, quyền thao tác, truy vấn phụ thuộc, dữ liệu không vi phạm constraint và tài nguyên đủ cho cả hai cấu trúc.
3. Khởi chạy migration bằng một job có kiểm soát; ghi timestamp và kết quả, tránh chạy tự động trên mọi Java instance.
4. Theo dõi build/backfill cho tới khi đạt trạng thái dùng được trên phạm vi phục vụ; chạy bộ test đúng đắn và query plan.
5. Chuyển canary có feature flag hoặc alias; tăng lưu lượng khi SLO giữ ổn định.
6. Quan sát đủ chu kỳ nghiệp vụ, rà soát phụ thuộc còn lại rồi mới phê duyệt drop index cũ.
7. Lưu bằng chứng cuối: trạng thái chỉ mục, kế hoạch truy vấn, độ trễ, lỗi, dung lượng, các thao tác rollback đã kiểm nghiệm.

## 10. Bài tập tình huống

Một dịch vụ Java dùng MongoDB phục vụ 3.000 req/s cho API liệt kê đơn hàng. Chỉ mục hiện có là `{ createdAt: -1 }`. Cần thêm `{ tenantId: 1, createdAt: -1 }`. Trong buổi kiểm thử, chỉ mục mới xây xong nhưng p95 ghi tăng 40%; nhóm phát triển muốn lập tức drop chỉ mục cũ để bớt chi phí.

Hãy trả lời:

1. Cần so sánh những chỉ số nào để xác định việc tăng p95 ghi do quá trình build tạm thời hay do chi phí duy trì hai chỉ mục?
2. Vì sao việc build xong chưa đủ để chấp nhận triển khai?
3. Cần kiểm tra những truy vấn nào trước khi xóa chỉ mục `createdAt` cũ?
4. Nếu ứng dụng đang sử dụng `hint("orders_created_old")` ở một job xuất báo cáo, điều gì xảy ra khi drop index và cách xử lý an toàn là gì?
5. Nếu chỉ mục mới là unique hoặc TTL, bước chuẩn bị nào phải bổ sung?

**Gợi ý đáp án:** so phân vị ghi, throughput, CPU/IOPS, cache, replica lag ở cả khi build và sau build; dùng `explain` và đo API cho nhiều tenant; rà soát mọi truy vấn sort theo `createdAt` mà **không có** điều kiện `tenantId` và các job nền; bỏ/sửa hint trước khi drop; với unique phải xử lý trùng lặp, với TTL phải xác nhận retention và khả năng khôi phục. Nếu chi phí hai chỉ mục làm vượt SLO, giảm tốc độ rollout và cân nhắc lại thiết kế; không xóa chỉ mục cũ khi chưa biết các phụ thuộc.

## 11. Ghi nhớ khi thực hành

- Tạo chỉ mục trên dữ liệu đang phục vụ là một **thay đổi vận hành có trạng thái**, cần theo dõi cho tới lúc sẵn sàng thực sự.
- Cứu cánh của chỉ mục mới là **truy vấn đúng và SLO tốt hơn**, không phải một lệnh DDL chạy thành công.
- Khi có thể, tạo cấu trúc mới trước, kiểm chứng rồi mới chuyển đọc và xóa cấu trúc cũ. Kiểm tra khả năng cùng tồn tại theo **đúng loại chỉ mục/phiên bản**.
- Thiết kế rollback cả ở tầng Java (feature flag, query/hint), tầng database (index còn giữ hay cần rebuild) và tầng dữ liệu (unique, TTL).
- Ưu tiên bằng chứng từ truy vấn thật, dữ liệu thật và theo dõi vận hành liên tục, nhất là với tenant lớn và ghi đồng thời.

## Tài liệu tham khảo

1. MongoDB, [Index Builds on Populated Collections](https://www.mongodb.com/docs/manual/core/index-creation/) — hành vi khóa, xây dựng index trên replica set, commit quorum và tác động hiệu năng.
2. Redis, [Indexing](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/) và [FT.ALIASUPDATE](https://redis.io/docs/latest/commands/FT.ALIASUPDATE/) — backfill dữ liệu cũ và đổi alias chỉ mục.
3. Apache Cassandra, [CREATE CUSTOM INDEX](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/create-custom-index.html) và [Working with SAI](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-working-with.html) — cú pháp và giới hạn thay đổi SAI.
4. Neo4j, [Create indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/) và [Show indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/list-indexes/) — trạng thái `POPULATING`/`ONLINE` và quan sát index.

Các ví dụ trình bày cú pháp phổ biến của các phiên bản được nêu; trước khi chạy trên hệ thống thật, hãy xác nhận đặc điểm phiên bản, dịch vụ managed/self-hosted và cấu hình cluster đang dùng.
