# Điền bổ sung dữ liệu theo lô có giới hạn tốc độ

## 1. Vì sao cần backfill có kiểm soát?

Trong quá trình **tiến hóa dữ liệu** (data evolution), ứng dụng thường thêm thuộc tính, đổi quy ước biểu diễn hoặc xây dựng cấu trúc phục vụ truy vấn mới. Dữ liệu được tạo sau khi phát hành phiên bản mới có thể đã theo cấu trúc mới, còn hàng triệu bản ghi cũ vẫn thiếu trường đó. **Backfill** là quá trình đọc dữ liệu hiện có, tính giá trị cần bổ sung rồi ghi ngược lại mà không làm gián đoạn hệ thống phục vụ.

Ví dụ, dịch vụ Java bán hàng sử dụng MongoDB lưu đơn hàng:

~~~json
{
  "_id": "...",
  "shipping": { "countryCode": "vn" },
  "amountCents": 185000
}
~~~

Phiên bản mới muốn dùng trường **shippingCountry** đã chuẩn hóa để thống kê và lọc theo quốc gia:

~~~json
{
  "_id": "...",
  "shipping": { "countryCode": "vn" },
  "shippingCountry": "VN",
  "amountCents": 185000
}
~~~

Có thể xử lý một lần cho toàn bộ collection, nhưng cách đó dễ tạo đỉnh tải CPU, I/O, replication và lock/contention, tăng độ trễ của API, thậm chí gây timeout. Cách an toàn hơn là **quét theo lô nhỏ, kiểm soát tốc độ, lưu tiến độ và cho phép dừng/tiếp tục**.

Trong phạm vi truy cập NoSQL của ứng dụng Java, cách thiết kế này áp dụng cho document store như MongoDB, key-value store như Redis, wide-column store như Cassandra và graph database như Neo4j. Mỗi hệ quản trị có cách quét và bảo toàn tính nhất quán khác nhau; nguyên tắc vận hành chung vẫn là chỉ bổ sung dữ liệu có thể kiểm chứng, với ngân sách tài nguyên rõ ràng.

## 2. Xác định bất biến dữ liệu và phạm vi di trú

Trước khi chạy, hãy viết rõ ba nhóm quy tắc:

| Thành phần | Quy tắc của ví dụ |
| --- | --- |
| Đối tượng | Các đơn hàng thuộc phạm vi migration, có mã quốc gia nguồn hợp lệ |
| Giá trị đích | shippingCountry = viết hoa và bỏ khoảng trắng của shipping.countryCode; ví dụ " vn " thành "VN" |
| Điều kiện cập nhật | Chỉ cập nhật nếu shippingCountry chưa tồn tại và mã nguồn vẫn bằng giá trị đã đọc |
| Bất biến | Không thay đổi shipping, amountCents hay dữ liệu kinh doanh khác |
| Bản ghi không hợp lệ | Phân loại và ghi nhận; không tự đoán giá trị quốc gia |
| Kết thúc | Toàn bộ phạm vi được quét; số thiếu/sai sau đối soát trong ngưỡng chấp nhận được (thường yêu cầu 0 với dữ liệu bắt buộc) |

**Phải tách ba trạng thái**: *chưa xử lý*, *đã xử lý thành công*, *không thể xử lý vì nguồn thiếu hoặc sai*. Nếu chỉ đếm số bản ghi được ghi thành công, công việc có thể báo hoàn tất dù còn nhiều bản ghi chưa được giải quyết.

Một thứ tự phát hành thường dùng là **expand → backfill → verify → contract**:

1. **Expand:** cho phép schema cũ và mới cùng tồn tại; thêm xử lý đọc tương thích. Triển khai ứng dụng ghi cả shipping.countryCode lẫn shippingCountry một cách nhất quán, tốt nhất trong cùng một thao tác cập nhật tài liệu.
2. **Backfill:** xử lý dữ liệu lịch sử theo lô, có giới hạn tốc độ và checkpoint. Ứng dụng tiếp tục nhận lưu lượng bình thường.
3. **Verify:** so sánh giá trị đích với nguồn, tìm bản ghi thiếu/sai, xử lý các ngoại lệ; quan sát tải hệ thống.
4. **Contract:** chỉ chuyển toàn bộ đường đọc sang trường mới và cân nhắc bỏ đường đọc cũ khi đã đối soát, theo dõi qua một khoảng thời gian phù hợp và có phương án quay lại.

Nếu bỏ bước dual-write, các cập nhật xảy ra trong lúc backfill có thể khiến giá trị mới lỗi thời ngay sau khi được ghi. Nếu bật đường đọc bắt buộc trường mới trước khi hoàn thành đối soát, một số bản ghi lịch sử có thể biến mất khỏi kết quả nghiệp vụ.

## 3. Pipeline xử lý và ranh giới của một lô

~~~mermaid
flowchart TD
    A[Ứng dụng mới ghi tương thích] --> B[Khởi tạo phạm vi và checkpoint]
    B --> C[Đọc lô kế tiếp theo khóa ổn định]
    C --> D{Nguồn hợp lệ và đích thiếu?}
    D -->|Không| E[Ghi nhận bỏ qua hoặc dữ liệu lỗi]
    D -->|Có| F[Chờ ngân sách tốc độ]
    F --> G[Ghi có điều kiện và idempotent]
    G --> H{Tất cả thao tác của lô đã kết thúc an toàn?}
    E --> H
    H -->|Không| I[Dừng, retry có giới hạn hoặc xử lý lỗi]
    I --> C
    H -->|Có| J[Lưu checkpoint bền vững]
    J --> K{Còn bản ghi trong phạm vi?}
    K -->|Có| C
    K -->|Không| L[Đối soát và xử lý sai lệch]
~~~

Một **lô** là tập bản ghi đọc cùng một lượt, ví dụ 200 document; **tốc độ ghi** là ngân sách tài nguyên độc lập, ví dụ 40 cập nhật/giây trên một worker. Lô có 200 bản ghi không có nghĩa là gửi 200 cập nhật đồng thời.

Thiết kế lô đúng cần bảo đảm:

- **Thứ tự quét ổn định:** sử dụng một khóa có thứ tự cố định và có index. Trên MongoDB, ví dụ dùng _id theo thứ tự tăng; trên bảng phân vùng, có thể chia theo token range rồi xử lý trong phạm vi tương ứng.
- **Cursor thay cho offset:** tránh phân trang bằng skip/offset khi dữ liệu lớn hoặc đang thay đổi, vì chi phí tăng và kết quả dễ dịch chuyển.
- **Không bỏ qua bản ghi:** checkpoint ghi nhận khóa cuối **đã xử lý xong**, gồm cả bản ghi được phân loại là không đủ điều kiện; không cập nhật checkpoint trước khi các ghi của lô được xác nhận.
- **Ghi lặp an toàn (idempotency):** chạy lại lô sau crash không tạo tác dụng phụ không mong muốn. Hãy ưu tiên phép gán giá trị xác định với điều kiện so sánh, thay vì tăng bộ đếm hay tạo dữ liệu mới không có khóa chống trùng.
- **Ranh giới phạm vi:** chốt một upper bound hoặc snapshot logic tại thời điểm bắt đầu, đồng thời dựa vào dual-write cho dữ liệu mới và các lượt đối soát cho dữ liệu bị thay đổi sau khi quét.

Đừng giả định mọi _id kiểu ObjectId đều phản ánh tuyệt đối thời gian tạo; ứng dụng có thể cung cấp _id thủ công hoặc dùng các loại khóa khác. Upper bound theo khóa tạo ra **phạm vi quét có thể lặp lại**, không tự nó bảo đảm không có bản ghi mới được chèn với khóa thấp hơn giới hạn. Vì vậy cần dual-write và kiểm tra hội tụ sau cùng.

## 4. Giới hạn tốc độ theo ngân sách của hệ thống

Giới hạn tốc độ (rate limiting) phải tính cả **đọc, ghi và ảnh hưởng lên replica**. Với lô 200 document và 40 ghi/giây, thời gian xử lý tối thiểu của lô có 200 bản ghi cần ghi là khoảng 5 giây, chưa kể mạng và thời gian cơ sở dữ liệu phản hồi. Công thức ước lượng sơ bộ:

~~~text
Thời gian tối thiểu (giây) ≈ số bản ghi cần ghi / số ghi tối đa mỗi giây
Thông lượng thực tế = min(giới hạn worker, năng lực DB, năng lực mạng)
~~~

| Núm điều khiển | Ảnh hưởng | Cách chọn ban đầu |
| --- | --- | --- |
| Batch size | Bộ nhớ worker, thời gian quét và độ dài lô | Bắt đầu nhỏ, ví dụ 100–500 |
| Write rate | Số thao tác ghi gửi mỗi giây | Chọn mức thử nghiệm thấp, tăng dần khi p95/p99 ổn định |
| Read rate | Số truy vấn và dữ liệu đọc | Giới hạn cả truy vấn/lô; tránh quét full collection liên tục |
| Workers / concurrency | Khả năng song song, số kết nối và contention | Bắt đầu một worker; tăng theo partition/shard độc lập |
| Backoff | Giảm tải khi lỗi hoặc latency tăng | Tạm dừng hoặc giảm rate; retry có jitter |
| Batch timeout | Giới hạn thời gian một lô chiếm tài nguyên | Đặt theo latency thực tế và thời hạn chạy |

Có hai cơ chế thường gặp:

- **Fixed pacing:** cách nhau ít nhất một khoảng giữa hai thao tác. Dễ hiểu và phù hợp với worker tuần tự.
- **Token bucket:** nạp token theo một tốc độ cố định, cho phép một lượng burst nhỏ trong giới hạn. Hữu ích khi chạy nhiều worker, nhưng cần **bộ giới hạn chung** nếu tổng tải phải bị chặn ở cấp cluster.

Giới hạn theo số thao tác không đủ khi kích thước document biến thiên lớn. Nếu thao tác có thể ghi nhiều KB/MB, nên thêm hạn mức theo byte/giây, theo partition và theo số thao tác đang thực thi. Tốc độ 40 ops/s trên mỗi worker với 5 worker tương đương tối đa khoảng 200 ops/s trước khi tính retry; phải đặt ngân sách tổng rõ ràng.

**Điều chỉnh thích nghi:** đo latency p95/p99 của API sản xuất, CPU, I/O, hàng đợi kết nối, write errors, replication lag, tỷ lệ timeout và tốc độ xử lý migration. Nếu các tín hiệu vượt ngưỡng vận hành đã thống nhất, giảm tốc độ hoặc pause. Khi ổn định đủ lâu mới tăng từng bước. Ngưỡng cụ thể cần dựa trên baseline và SLO của hệ thống, không có một con số dùng chung cho mọi cụm NoSQL.

## 5. Ví dụ Java và MongoDB: quét theo _id, ghi có điều kiện, checkpoint

Giả sử MongoDB đã có index mặc định trên _id và ứng dụng mới đang dual-write. Backfill sau dùng **MongoDB Java Sync Driver**, một worker đơn, batch 200 và mức tối đa khoảng 40 thao tác cập nhật/giây. Collection **backfill_progress** lưu phạm vi trên (**upperId**), khóa cuối đã quét (**lastId**) và trạng thái. Việc cập nhật document và lưu checkpoint đều dùng xác nhận ghi **MAJORITY** để giảm nguy cơ checkpoint bền vững nhưng thay đổi dữ liệu chưa bền vững.

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.UpdateOptions;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;
import static com.mongodb.client.model.Updates.*;

public final class ShippingCountryBackfill {
    private static final String JOB = "orders.shippingCountry.v2";
    private static final int BATCH_SIZE = 200;
    private static final int WRITES_PER_SECOND = 40;

    public static void main(String[] args) throws InterruptedException {
        String uri = System.getenv("MONGO_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("MONGO_URI is required");
        }

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase db = client.getDatabase("shop");
            MongoCollection<Document> orders = db.getCollection("orders")
                    .withWriteConcern(WriteConcern.MAJORITY);
            MongoCollection<Document> progress = db.getCollection("backfill_progress")
                    .withWriteConcern(WriteConcern.MAJORITY);

            // Chạy ví dụ với một worker duy nhất; cần lease nếu nhiều worker.
            Document state = progress.find(eq("_id", JOB)).first();
            if (state == null) {
                Document newest = orders.find().sort(descending("_id")).first();
                if (newest == null) return;

                progress.insertOne(new Document("_id", JOB)
                        .append("upperId", newest.getObjectId("_id"))
                        .append("phase", "running"));
                state = progress.find(eq("_id", JOB)).first();
            }

            ObjectId upperId = state.getObjectId("upperId");
            ObjectId lastId = state.getObjectId("lastId");

            while (true) {
                Bson range = (lastId == null)
                        ? lte("_id", upperId)
                        : and(gt("_id", lastId), lte("_id", upperId));

                List<Document> batch = orders.find(range)
                        .sort(ascending("_id"))
                        .limit(BATCH_SIZE)
                        .into(new ArrayList<>());

                if (batch.isEmpty()) break;

                // Không đánh dấu checkpoint nếu có lệnh ghi bị exception.
                for (Document order : batch) {
                    Document shipping = order.get("shipping", Document.class);
                    if (shipping == null || order.containsKey("shippingCountry")) {
                        continue;
                    }

                    Object source = shipping.get("countryCode");
                    if (!(source instanceof String)) continue;
                    String raw = (String) source;
                    String code = raw.trim().toUpperCase(Locale.ROOT);
                    if (!code.matches("[A-Z]{2}")) continue;

                    // Nhịp tối đa 40 writes/s cho worker đơn; ghi thực tế
                    // có thể chậm hơn vì thời gian MongoDB phản hồi.
                    Thread.sleep(Math.max(1L, 1000L / WRITES_PER_SECOND));

                    orders.updateOne(
                            and(eq("_id", order.getObjectId("_id")),
                                eq("shipping.countryCode", raw),
                                exists("shippingCountry", false)),
                            set("shippingCountry", code)
                    );
                }

                ObjectId completedThrough =
                        batch.get(batch.size() - 1).getObjectId("_id");

                progress.updateOne(
                        eq("_id", JOB),
                        combine(set("lastId", completedThrough),
                                set("updatedAt", new Date())),
                        new UpdateOptions().upsert(false)
                );
                lastId = completedThrough;
            }

            // scan_done chỉ là đã quét, chưa phải đã đối soát xong.
            progress.updateOne(
                    eq("_id", JOB),
                    combine(set("phase", "scan_done"),
                            set("updatedAt", new Date()))
            );
        }
    }
}
~~~

**Cách chạy và điều kiện áp dụng:**

1. Cấu hình biến môi trường MONGO_URI, chạy thử trên môi trường có dữ liệu đại diện, sau đó phát hành worker với tài khoản có quyền tối thiểu để đọc orders và cập nhật đúng trường cần thiết, quản lý backfill_progress.
2. Chỉ chạy **một instance** của đoạn code này. Nếu nhiều instance cùng dùng một checkpoint mà không có lease/ownership, phạm vi xử lý và tiến độ có thể đè lên nhau.
3. Khi worker dừng sau một số thao tác đã thành công nhưng trước khi checkpoint được lưu, khởi động lại sẽ đọc lại lô. Điều kiện **shippingCountry chưa tồn tại** giúp tránh ghi lặp.
4. Điều kiện **shipping.countryCode = raw** phòng trường hợp dữ liệu nguồn thay đổi giữa lúc đọc và ghi. Nếu điều kiện không còn khớp, thao tác ghi bỏ qua; những sai lệch còn lại phải được tìm và xử lý ở giai đoạn đối soát.
5. Mỗi lô checkpoint sau khi tất cả thao tác của lô đã trả về an toàn. Nếu có exception, worker dừng tại lô đó; công cụ vận hành nên lưu thêm số lần thử, loại lỗi, số bản ghi đã cập nhật/bỏ qua để chẩn đoán.
6. Với nguồn hỗn hợp hoặc schema phức tạp, mã nguồn ở trên chỉ minh họa đường dữ liệu hợp lệ. Cần phân loại rõ bản ghi thiếu shipping, countryCode sai kiểu, countryCode không hợp lệ hoặc shippingCountry đã có nhưng sai, rồi xử lý theo chính sách dữ liệu.

**Vì sao không lấy ngay tất cả bản ghi thiếu trường ở câu truy vấn đọc?** Nếu chỉ tìm các document có shippingCountry không tồn tại, một bản ghi lỗi hoặc cập nhật đồng thời có thể tiếp tục thiếu trường sau khi cursor đã đi qua. Ví dụ dùng **quét khóa trong phạm vi cố định**, rồi quyết định cập nhật ở từng bản ghi và thực hiện một vòng đối soát riêng. Điều này làm tăng số bản ghi đọc nhưng đơn giản hóa ý nghĩa checkpoint và báo cáo tổng số đã kiểm tra.

Trong sản xuất, có thể tối ưu bằng bulkWrite theo lô để giảm round trip, song phải xử lý **partial success** và chỉ lưu checkpoint sau khi biết chính xác toàn bộ lô đã thành công hoặc an toàn để phát lại. Không coi việc gửi bulk request thành công là bằng chứng mọi document đã cập nhật.

## 6. Cơ chế tiếp tục, retry và xử lý lỗi

Một backfill có thể kéo dài nhiều giờ hoặc nhiều ngày; phải thiết kế từ đầu cho việc gián đoạn.

| Tình huống | Hành vi nên dùng |
| --- | --- |
| Worker crash giữa lô | Đọc lại từ checkpoint gần nhất; thao tác idempotent bảo vệ dữ liệu |
| Mất kết nối / timeout | Retry có giới hạn với exponential backoff và jitter; nếu không rõ kết quả ghi thì phát lại có điều kiện |
| Lỗi xác thực / quyền / schema | Dừng, báo lỗi và sửa nguyên nhân; không retry vô hạn |
| Replication lag, API latency cao | Hạ rate hoặc pause, tiếp tục khi tải hồi phục |
| Nguồn thiếu/sai định dạng | Ghi lý do và số lượng; chuyển vào danh sách đối soát, không suy đoán |
| Đích đã tồn tại nhưng khác nguồn | Không ghi đè âm thầm; ghi nhận conflict, xác định trường nào là nguồn chân lý |
| Rebalance, failover hoặc thay đổi topology | Dùng retry theo hướng dẫn driver, đọc lại trạng thái, không tiến checkpoint khi chưa biết kết quả |
| Job được chạy lại sau khi phase = scan_done | Chuyển sang verify/reconciliation; tránh coi quét một lần là hoàn tất nghiệp vụ |

Với nhiều worker, tách dữ liệu thành các phạm vi **không giao nhau** và mỗi phạm vi có checkpoint riêng. Một lease có thời hạn và mã thế hệ (fencing token) giúp tránh worker cũ tiếp tục ghi sau khi worker mới nhận quyền. Với Redis hoặc database không hỗ trợ giao dịch đa bản ghi, yêu cầu idempotency và checkpoint độc lập càng quan trọng.

Checkpoint cũng phải được sao lưu hoặc đặt trong bộ lưu trữ bền vững. Nếu vừa cập nhật tiến độ vừa phát sự kiện bên ngoài, cần thêm outbox hoặc khóa chống trùng ở hệ thống nhận; một checkpoint đơn thuần không tạo ra exactly-once cho toàn bộ chuỗi tác động.

## 7. Biến thể theo từng loại NoSQL

Nguyên tắc trên được giữ nguyên, nhưng cách quét và cập nhật cần phù hợp đặc tính lưu trữ.

| Hệ quản trị | Đọc theo lô | Ghi an toàn / giới hạn cần lưu ý |
| --- | --- | --- |
| **MongoDB** | Duyệt _id có index và upper bound; batchSize/limit | updateOne có điều kiện; cân nhắc bulkWrite, write concern, replication lag và tải shard |
| **Redis** | SCAN/HSCAN với cursor; COUNT chỉ là gợi ý về số phần tử | HSETNX khi phù hợp; Lua/WATCH cho điều kiện phức tạp; pipeline có giới hạn; giữ TTL của key và theo dõi latency |
| **Cassandra** | Chia theo token range hoặc khóa phân vùng; đọc phân trang bằng paging state | Ghi theo partition; chú ý write amplification, compaction, tombstone, TTL, consistency level và khả năng phải dùng LWT |
| **Neo4j** | Duyệt theo khóa nghiệp vụ có index hoặc chia miền khóa; giao dịch nhỏ | SET có điều kiện trên node/relationship; hạn chế transaction lớn, memory, page cache và lock contention |

### Redis: SCAN có thể lặp phần tử

Ví dụ một hash có field mới **countryCodeNormalized**, thao tác **HSETNX** chỉ điền field nếu chưa tồn tại:

~~~text
SCAN cursor MATCH order:* COUNT 200
HGET order:123 countryCode
HSETNX order:123 countryCodeNormalized VN
~~~

SCAN không cung cấp snapshot ổn định: khóa có thể xuất hiện nhiều lần, thay đổi hoặc bị xóa trong khi quét. Do đó ghi phải idempotent, cần đối soát sau lượt SCAN đến cursor 0, và không xem COUNT là giới hạn cứng của số kết quả mỗi lượt. Với Redis Cluster, quét theo từng node phù hợp; pipeline chỉ nhóm một lượng lệnh vừa phải. Một lần HSET field trên hash thường giữ TTL của key, nhưng việc tái tạo hoặc đổi key có thể làm mất quy ước TTL; phải kiểm tra cụ thể thao tác đang dùng.

### Cassandra: phân hoạch công việc thay vì quét cả bảng tùy tiện

Cassandra tối ưu cho truy vấn theo partition key. Backfill lớn cần thiết kế token ranges hoặc danh sách partition key có sẵn, phân phối phạm vi theo node/worker, điều chỉnh page size và số yêu cầu đồng thời. Không mặc định dùng ALLOW FILTERING để quét toàn bộ bảng sản xuất. Paging state giúp tiếp tục một truy vấn tương thích trong thời gian thích hợp, nhưng khi cần resume dài hạn nên lưu ranh giới partition/token và dữ liệu tiến độ độc lập; paging state không phải checkpoint lâu dài bất biến qua mọi thay đổi truy vấn/driver/schema.

Cập nhật cột mới có thể tạo thêm ghi, tombstone hoặc tương tác TTL. Nếu dữ liệu nguồn có TTL, hãy quyết định trước trường mới có cần hết hạn cùng lúc hay không. LWT (IF NOT EXISTS/điều kiện) tăng chi phí; chỉ dùng khi cần bảo toàn cạnh tranh ghi và đã thử tải. Điều chỉnh consistency level theo yêu cầu dữ liệu và chi phí vận hành.

### Neo4j: chia theo khóa được lập chỉ mục

Dùng khóa nghiệp vụ bất biến, ví dụ customerId, để chọn một khoảng node, đọc theo thứ tự tăng rồi xử lý trong các giao dịch nhỏ:

~~~cypher
MATCH (c:Customer)
WHERE c.customerId > $lastId AND c.customerId <= $upperId
RETURN c.customerId, c.countryCode, c.countryCodeNormalized
ORDER BY c.customerId
LIMIT $batchSize
~~~

Sau đó cập nhật với điều kiện node còn thiếu trường mới và nguồn vẫn bằng giá trị đã đọc; checkpoint chỉ tiến sau commit. Dùng index/constraint cho customerId. Không lấy internal node id làm khóa resume lâu dài vì định danh nội bộ có thể được tái sử dụng. Chạy một transaction bao trùm hàng triệu node dễ tạo áp lực heap, log và lock.

## 8. Theo dõi tiến độ và chứng minh hoàn tất

**Metrics tối thiểu** nên thể hiện cả trạng thái của job và sức khỏe database:

- **Tiến độ:** tổng bản ghi quét, bản ghi được cập nhật, đã có trường đích, thiếu nguồn, giá trị nguồn sai, conflict, retry, lỗi cuối, checkpoint hiện tại và tốc độ bản ghi/giây.
- **Tác động vận hành:** số query/read và write theo giây, độ trễ p95/p99 của API nghiệp vụ, CPU, disk throughput/IOPS, hàng đợi kết nối, replication lag, số lỗi timeout, hiệu năng theo shard/partition.
- **Chất lượng dữ liệu:** số thiếu trường đích, số sai giá trị tính lại, số bản ghi có TTL hoặc trạng thái đặc biệt chưa xử lý, số bản ghi mới vẫn không được dual-write đúng.

Cần tránh lấy tỷ lệ **đã quét / tổng ước lượng** làm bằng chứng duy nhất. Một bản ghi đã quét có thể được bỏ qua vì đầu vào không hợp lệ hoặc phát sinh conflict. Tách các số đếm thành các nhóm rõ ràng và kiểm tra tổng số.

Với ví dụ MongoDB, có thể kiểm tra số bản ghi có mã quốc gia nguồn ở dạng chuỗi nhưng vẫn thiếu shippingCountry:

~~~javascript
db.orders.countDocuments({
  "shipping.countryCode": { $type: "string" },
  "shippingCountry": { $exists: false }
})
~~~

Và kiểm tra sai lệch giữa mã nguồn với mã đích đã chuẩn hóa:

~~~javascript
db.orders.aggregate([
  { $match: { "shipping.countryCode": { $type: "string" } } },
  { $project: {
      expected: { $toUpper: { $trim: { input: "$shipping.countryCode" } } },
      actual: "$shippingCountry"
  }},
  { $match: { $expr: { $ne: ["$expected", "$actual"] } } },
  { $count: "mismatched" }
])
~~~

Hai truy vấn kiểm tra trên có thể quét nhiều dữ liệu và gây tải đáng kể trên collection lớn. Chạy theo phạm vi khóa, lấy mẫu trước, lập lịch ở thời điểm có ngân sách tải và đối soát toàn bộ theo kế hoạch phù hợp. Bộ kiểm tra thực tế còn phải xác định tập giá trị hợp lệ, xử lý trường null và quy tắc chuẩn hóa Unicode/locale đúng với miền dữ liệu; ví dụ mã quốc gia hai ký tự ở đây chỉ dùng ký tự ASCII.

Khi scan đầu tiên xong, chạy **reconciliation pass** để tìm và sửa phần thiếu hoặc sai lệch còn lại, có rate limit như backfill. Chỉ đóng migration khi đủ bằng chứng: phạm vi đầu vào đã bao phủ, các ngoại lệ có quyết định xử lý, dual-write hoạt động, số sai lệch đáp ứng tiêu chí và hệ thống tiếp tục ổn định. Ghi trạng thái kiểm chứng riêng với trạng thái scan_done để tránh hiểu nhầm.

## 9. Kịch bản thử nghiệm trước môi trường sản xuất

Thử với tập dữ liệu có bản ghi hợp lệ, thiếu nguồn, sai kiểu, trường đích đã có, đích khác nguồn và khóa ngoài phạm vi. Các bài kiểm tra quan trọng:

1. **Chạy lại toàn bộ job:** không thay đổi dữ liệu đã đúng và không tạo bản ghi trùng.
2. **Dừng giữa lô:** khởi động lại từ checkpoint, không bỏ sót dữ liệu và không áp dụng tác dụng phụ nhiều lần.
3. **Đổi shipping.countryCode khi job đang chạy:** cập nhật ứng dụng và backfill không làm trường mới lùi về giá trị cũ.
4. **Thử lỗi database và timeout:** retry có giới hạn, không tiến checkpoint sớm, dashboard thể hiện số lỗi.
5. **Thử tải gần thực tế:** giữ SLO API và replication lag trong ngân sách khi kết hợp lưu lượng ứng dụng với backfill.
6. **Đối soát đầu-cuối:** dữ liệu đích đúng theo quy tắc, các lỗi nguồn được phân loại và có người chịu trách nhiệm.

Có thể đặt một feature flag hoặc tham số cấu hình để thay batch size, rate limit và pause/resume mà không phải triển khai lại toàn bộ ứng dụng. Mọi lần chạy nên có mã job, phiên bản chuyển đổi, người/phần mềm sở hữu, mốc bắt đầu và tiêu chí thành công rõ ràng.

## 10. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Một câu lệnh cập nhật toàn bộ dữ liệu vào giờ cao điểm | Đỉnh tải, chậm API, replica tụt lại | Chia lô và hạn chế tốc độ theo SLO |
| Dùng skip/offset lớn trên dữ liệu đang thay đổi | Quét chậm, dễ lặp hoặc hụt bản ghi | Cursor theo khóa ổn định, checkpoint |
| Ghi checkpoint trước khi cập nhật lô xong | Sau crash có thể bỏ sót dữ liệu | Checkpoint sau xác nhận ghi thành công |
| Chỉ giới hạn batch size, không hạn chế QPS/concurrency | Nhiều lô hoặc worker vẫn gây burst | Rate limiter toàn cục và giới hạn song song |
| Mặc định backfill chạy đúng một lần | Ghi lặp hoặc dữ liệu sai sau retry | Thiết kế idempotency và kiểm tra điều kiện ghi |
| Cập nhật dữ liệu nguồn trong lúc backfill nhưng không dual-write | Giá trị mới nhanh chóng lỗi thời | Dual-write nhất quán, đối soát lặp lại |
| Coi scan_done là hoàn tất chuyển đổi | Bản ghi lỗi và conflict bị bỏ qua | Verify, reconciliation, theo dõi SLO |

## 11. Bài thực hành vận dụng

Hãy giả lập collection orders có khoảng vài chục nghìn document với các dạng dữ liệu nguồn khác nhau, và bổ sung trường shippingCountry. Thiết lập worker Java theo các điều kiện: mỗi lần đọc 200 document, tối đa 40 cập nhật/giây, checkpoint sau mỗi lô, ghi có điều kiện và có thể pause/resume. Sau lượt đầu, giả lập một số cập nhật đồng thời từ ứng dụng và một lần worker dừng bất ngờ; chạy lại rồi đối soát số thiếu/sai.

Kết quả cần nộp gồm: bảng số liệu **scanned / updated / skipped / invalid / conflicts / retried**, trạng thái checkpoint trước và sau restart, đồ thị latency và tải database khi chạy backfill, số sai lệch cuối cùng cùng cách xử lý. Giải thích vì sao dữ liệu không bị ghi lặp, vì sao không mất bản ghi sau crash và vì sao giới hạn theo bản ghi/giây chưa chắc đủ trong một cụm nhiều shard.

**Ghi nhớ:** Backfill an toàn là một quá trình chuyển đổi dữ liệu có thể dừng, tiếp tục, kiểm tra và giới hạn ảnh hưởng lên hệ thống đang phục vụ. Tốc độ hoàn thành chỉ là một chỉ số; tính đúng đắn của dữ liệu và SLO sản xuất quyết định cách vận hành.
