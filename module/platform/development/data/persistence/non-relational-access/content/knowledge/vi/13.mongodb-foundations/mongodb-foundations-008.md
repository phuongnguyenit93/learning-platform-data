# Write concern, read concern và read preference phục vụ các yêu cầu khác nhau

Một dịch vụ Java vừa trả thành công yêu cầu đổi trạng thái đơn hàng sang `PAID`. Ngay sau đó, màn hình lịch sử vẫn hiển thị `CREATED` vì đọc từ một secondary chưa bắt kịp. Một trường hợp khác: client ghi thành công vào primary nhưng primary gặp sự cố trước khi bản ghi được nhân bản đầy đủ; sau election, dữ liệu có thể bị rollback. Hai hiện tượng này liên quan nhưng **không cùng nguyên nhân**. Để thiết kế đúng, cần phân biệt **write concern**, **read concern** và **read preference** của MongoDB.

Bài học thuộc chương **MongoDB căn bản** trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong hành trình học cách ứng dụng Java truy cập các kiểu lưu trữ NoSQL gồm document, key–value, wide-column và graph, nội dung này đi sâu vào MongoDB: cách chọn bảo đảm ghi/đọc và chọn node phục vụ truy vấn phù hợp với yêu cầu nghiệp vụ. Các lựa chọn cũng ảnh hưởng đến tính nhất quán khi đồng bộ Redis cache, Cassandra read model hoặc Neo4j graph projection; không một tùy chọn MongoDB riêng lẻ nào biến những hệ khác thành một giao dịch chung.

Sau bài học, người học có thể:

- Giải thích chính xác mỗi tham số trả lời câu hỏi nào và tại sao không được dùng thay nhau.
- So sánh `w:1`, `w:"majority"`, journaling, `wtimeout`, các read concern `local`, `majority`, `snapshot`, `linearizable`, cùng các read preference `primary` và `secondary`.
- Cấu hình concern/preference trong MongoDB Java Driver tại client, database, collection, session hoặc transaction ở phạm vi thích hợp.
- Chọn tổ hợp phù hợp cho đọc chi tiết sau ghi, báo cáo, catalogue, ghi thanh toán và đường đọc chịu được eventual consistency.
- Kiểm thử replica lag, primary failover, concurrent writes, timeout và những tình huống kết quả ghi chưa xác định thay vì dựa vào nhãn “strong/eventual”.

## 1. Ba câu hỏi độc lập của một thao tác MongoDB

| Cấu hình | Câu hỏi được giải đáp | Tác động chính | Không có nghĩa là |
| --- | --- | --- | --- |
| **Write concern** | “Server cần những xác nhận nào trước khi báo **ghi thành công**?” | Ngưỡng acknowledgment, journal, write concern timeout; đánh đổi độ trễ/độ bền | Chọn node phục vụ truy vấn đọc; bảo đảm mọi replica đã cập nhật |
| **Read concern** | “Một thao tác đọc được phép quan sát **mức dữ liệu nào**, với bảo đảm gì?” | Khả năng thấy dữ liệu chưa majority-committed, snapshot, tuyến tính theo phạm vi hỗ trợ | Chọn secondary hay primary; tự làm dữ liệu mới nhất xuất hiện |
| **Read preference** | “**Node nào** được ưu tiên phục vụ đọc?” | Routing, phân tải, vị trí địa lý, độ trễ và rủi ro đọc bản sao chậm | Thay đổi trực tiếp độ bền của write; tự thay thế read concern |

Hình dung luồng của một replica set ba thành viên:

```text
Java service
   |
   | update Order
   v
Primary P --------> Secondary S1
   |                 |
   +---------------> Secondary S2
        replication có độ trễ

   Write concern:  khi nào Java được báo ACK sau ghi?
   Read concern:   trạng thái dữ liệu nào được phép trả từ node đọc?
   Read preference: chọn P, S1 hay S2 để xử lý truy vấn?
```

Các mũi tên thể hiện ý tưởng replication, không phải cam kết thứ tự hay thời gian đồng bộ cụ thể. Trong replica set, **write được xử lý trên primary**; read preference có thể đưa các truy vấn đọc tới secondary. Sau khi primary thất bại, một thành viên đủ điều kiện có thể được bầu thành primary mới theo quy tắc election và trạng thái replica set.

### Cần tách thêm bốn khái niệm

- **Atomicity:** một lệnh sửa **một document** được áp dụng nguyên tử ở phạm vi document; nó không tự sửa nhiều collection hay Redis.
- **Durability:** dữ liệu được xác nhận tồn tại sau những loại sự cố nào. Mức xác nhận ghi, journal và topology đều liên quan.
- **Visibility/freshness:** một reader có thể nhìn thấy version nào và khi nào, đặc biệt khi chọn secondary hoặc thay đổi read route.
- **Isolation/causality:** nhiều thao tác trong session/transaction có thể cần cùng snapshot hoặc tuân thứ tự nhân quả.

Vì vậy, lời khẳng định “MongoDB bảo đảm nhất quán” là chưa đủ. Hợp đồng cần nêu **operation + write concern + read concern + read preference + session/transaction + topology + failure scenario**.

## 2. Write concern: khi nào một lệnh ghi được xác nhận?

Trong MongoDB, write concern xác định mức acknowledgment của thao tác ghi. Các ví dụ thường gặp:

| Tùy chọn | Điều được xác nhận | Đánh đổi và giới hạn |
| --- | --- | --- |
| `{w: 0}` | Client không yêu cầu acknowledgment theo kiểu ghi có xác nhận | Không biết server đã chấp nhận lệnh hay chưa; không phù hợp với dữ liệu nghiệp vụ cần kiểm soát |
| `{w: 1}` | Primary xác nhận ghi theo semantics của write concern | Có nguy cơ mất ghi đã ACK sau failover/rollback trong một số kịch bản |
| `{w: "majority"}` | Yêu cầu phần lớn thành viên **có dữ liệu và có quyền vote** liên quan xác nhận ghi theo quy tắc replica set | Tăng độ trễ khi replica chậm; không có nghĩa mọi secondary đã nhận hoặc mọi read ngay lập tức thấy bản mới |
| `{w: N}` | Yêu cầu số thành viên cụ thể xác nhận | Có thể timeout nếu số node có thể xác nhận không đủ |
| `{j: true}` | Yêu cầu acknowledgment có xét journaling theo semantics storage engine/cấu hình | Journal không thay thế replication hoặc backup |
| `{wtimeout: ...}` | Giới hạn thời gian chờ đủ write acknowledgment | Timeout **không tự rollback** dữ liệu đã được áp dụng |

Tài liệu và hành vi của phiên bản server, storage engine, cấu hình journal và topology quyết định ý nghĩa chính xác. Trong thiết kế thực tế, ghi nhận **cả giá trị mặc định được triển khai**, không giả định mọi môi trường có cùng default.

### `w:1` và nguy cơ rollback

Ví dụ:

```text
T0  Primary P nhận update Order version=4 -> version=5
T1  Client nhận ACK từ P với w:1
T2  P mất kết nối trước khi version=5 được nhân bản đủ
T3  Replica set bầu primary mới không có version=5
T4  P quay lại và đồng bộ theo lịch sử mới; version=5 có thể bị rollback
```

Điểm quan trọng không phải `w:1` “chắc chắn mất dữ liệu” mà là **ACK ở mức đó không đủ để loại trừ kiểu rollback trên**. Với thao tác thanh toán, ghi ledger hoặc trạng thái có tác dụng phụ quan trọng, cần đánh giá mức bảo đảm mạnh hơn và cách thiết kế nghiệp vụ chống lặp.

### `w:"majority"` có bảo đảm gì?

Với một replica set ba thành viên dữ liệu có vote phù hợp, một majority thường tương ứng với **hai thành viên**. Ghi đạt majority không cần đợi cả ba thành viên trong mọi tình huống. Đây là nền tảng giúp dữ liệu đã majority-committed chống được những kiểu rollback thông thường khi bầu primary mới, trong các giả định vận hành và cấu hình được MongoDB hỗ trợ.

Không suy diễn rằng:

- Mọi secondary đã bắt kịp tại thời điểm ACK.
- Mọi query theo `secondary` sẽ lập tức thấy document mới.
- Ghi đã tới mọi ổ đĩa, mọi backup hoặc tất cả datacenter.
- Hệ thống sẽ không bao giờ timeout khi một nhóm replica bị cách ly.
- Một lệnh ghi MongoDB và một lệnh ghi Redis tự trở thành transaction nguyên tử.

Đánh đổi là **latency và availability**: nếu không thể nhận đủ majority acknowledgment, application có thể chờ rồi nhận write concern error. Việc primary có đang giữ dữ liệu cũng không tự bảo đảm điều kiện write concern đã đạt.

### Journaling và write concern timeout

Một cấu hình minh họa:

```javascript
db.runCommand({
  update: "orders",
  updates: [
    {
      q: { _id: "O-17", tenantId: "T-1", version: 4 },
      u: { $set: { status: "PAID" }, $inc: { version: 1 } }
    }
  ],
  writeConcern: { w: "majority", j: true, wtimeout: 3000 }
});
```

- `w:"majority"` yêu cầu mức acknowledgment nhân bản.
- `j:true` yêu cầu điều kiện journaling theo cấu hình server.
- `wtimeout:3000` là giới hạn chờ write concern tính bằng mili giây; nó không nhất thiết là deadline toàn bộ request hay thời gian server thực thi logic của lệnh.
- Nếu **đã áp dụng update** nhưng không nhận đủ acknowledgment trước hạn, client có thể nhận **write concern error** dù một phần hoặc toàn bộ dữ liệu đã ghi. **Không coi timeout là lệnh bị hủy hoặc chưa ghi.**

Trong Java Driver, các khái niệm tương ứng là `WriteConcern.ACKNOWLEDGED`, `WriteConcern.MAJORITY`, `withJournal(...)` và `withWTimeout(...)`. Không cấu hình `w:0` cho thao tác cần đọc `matchedCount`/`modifiedCount` để phân loại kết quả nghiệp vụ; response của unacknowledged write không thể cung cấp bằng chứng đó.

## 3. Read concern: bản ghi nào được phép quan sát?

Read concern đặt ra ràng buộc đối với dữ liệu một thao tác đọc có thể trả về. Một số mức quan trọng:

| Read concern | Trọng tâm | Lưu ý thiết kế |
| --- | --- | --- |
| `local` | Đọc dữ liệu cục bộ sẵn có trên node, có thể gồm write chưa majority-committed | Độ trễ có thể thấp; dữ liệu quan sát được có thể không tồn tại sau rollback |
| `majority` | Chỉ trả dữ liệu được majority-committed theo semantics MongoDB | Không phải “mới nhất theo thời gian thực” khi đọc secondary |
| `snapshot` | Đọc từ một snapshot nhất quán tại mốc logic phù hợp trong phạm vi hỗ trợ | Hữu ích cho transaction/báo cáo nhiều thao tác; cần hiểu phiên bản và ràng buộc |
| `linearizable` | Bảo đảm đọc tuyến tính theo thời gian thực cho phạm vi thao tác được hỗ trợ, đặc biệt một document trên primary với tiền đề phù hợp | Chi phí/availability cao hơn; không áp dụng như setting tổng quát cho mọi query hay secondary |
| `available` | Mức đọc ưu tiên tính sẵn sàng ở trường hợp hỗ trợ, đặc biệt cần hiểu sharded cluster | Có thể có giới hạn về tính nhất quán và khả năng quan sát orphaned documents; thường không chọn cho dữ liệu cần chuẩn xác |

Mọi mức read concern phải được xem xét cùng **topology, thời điểm ghi, write concern và loại truy vấn**. Đặc biệt, `majority` là ranh giới loại dữ liệu chưa được commit đa số; nó **không** tự yêu cầu hệ thống trả về chính xác “phiên bản mới nhất đã ghi ở nơi khác ngay lúc này”.

### Phân biệt hai câu hỏi thường bị gộp

**Câu hỏi A:** “Tôi có thể đọc nhầm giá trị sẽ bị rollback không?”

- `local` có thể quan sát dữ liệu cục bộ chưa majority-committed.
- `majority` giúp hạn chế đọc dữ liệu chưa đạt mức commit theo ngữ nghĩa tương ứng.

**Câu hỏi B:** “Tôi có thấy ngay bản ghi vừa được client khác ghi không?”

- Phụ thuộc reader đang kết nối primary/secondary nào, dữ liệu đã replicate/majority commit tới đâu, session và yêu cầu causal/linearizable.
- `readConcern: "majority"` **không đủ**, một mình nó, để cam kết đọc mới nhất trên secondary ở mọi thời điểm.

### Read concern trong transaction

Khi nhiều thao tác đọc/ghi phải nhìn một tập dữ liệu nhất quán, có thể dùng transaction với `readConcern: "snapshot"` cùng các ràng buộc transaction của MongoDB. Khả năng và ý nghĩa của snapshot read ngoài transaction hoặc trong sharded cluster có thể thay đổi theo phiên bản, nên phải kiểm chứng theo deployment thực tế.

Nếu cần cập nhật hai collection như `orders` và `outbox` trong cùng transaction, cần chọn read concern/write concern của transaction, không chỉ chỉnh read concern của một collection rồi kỳ vọng transaction sẽ có tính chất đó. Việc một transaction commit thành công không đồng nghĩa Redis, Cassandra hoặc Neo4j đã áp dụng dữ liệu dẫn xuất.

## 4. Read preference: đọc tại primary, secondary hay node có độ trễ thấp?

Read preference xác định các node **đủ điều kiện** nhận thao tác đọc.

| Mode | Đường đọc ưu tiên | Rủi ro/điểm dùng |
| --- | --- | --- |
| `primary` | Chỉ primary | Dễ gắn với đường đọc nguồn mới nhất; có thể chịu tải đọc lớn trên primary; lỗi khi không có primary khả dụng |
| `primaryPreferred` | Primary nếu được; fallback secondary nếu không có primary phù hợp | Khi fallback, dữ liệu có thể cũ hơn |
| `secondary` | Chỉ secondary | Phù hợp analytics/đọc chịu stale; không dùng cho read-after-write nghiêm ngặt nếu chưa có causal/snapshot policy |
| `secondaryPreferred` | Ưu tiên secondary, fallback primary khi không có secondary đủ điều kiện | Đường đọc có thể chuyển node và độ mới khác nhau |
| `nearest` | Node đủ điều kiện có độ trễ mạng thấp theo cách driver lựa chọn | “Gần” không đồng nghĩa “mới” hoặc “ổn định”; có thể chọn primary hoặc secondary |

Một thay đổi như `primary → secondaryPreferred` không sửa giá trị read concern, nhưng có thể khiến một màn hình đọc **phiên bản cũ** sau khi ghi vừa được ACK ở primary. Vì thế, phải đánh giá read preference theo từng đường API, không coi đây chỉ là tùy chỉnh hiệu năng.

### Tag sets và max staleness

Trong replica set/cluster có địa lý hoặc nhóm node khác nhau, read preference có thể phối hợp với **tag sets** để ưu tiên những node mang nhãn nhất định, và **maxStalenessSeconds** để hạn chế chọn secondary bị chậm quá mức theo phép ước lượng staleness của driver/server.

Các lựa chọn này có ý nghĩa vận hành nhưng không thay thế một invariant nghiệp vụ:

- Tag set là tiêu chí routing/topology, không phải điều kiện “đã có version=9”.
- Max staleness là giới hạn/ước lượng độ chậm theo semantics MongoDB; **không phải** cam kết đọc mới trong đúng số giây cho mọi request hoặc thay thế causal consistency.
- Nếu không còn node thỏa điều kiện, client có thể chờ hoặc báo lỗi chọn server thay vì âm thầm vi phạm hợp đồng.
- Chỉ dùng tag/latency option phù hợp driver và phiên bản server được triển khai.

### Ghi luôn trên primary

Trong replica set, các write application bình thường được route tới primary theo cơ chế MongoDB. Đặt `ReadPreference.secondary()` cho một collection **không làm update được gửi sang secondary**. Nó thay đổi nơi đọc; việc ghi vẫn phải tuân routing và điều kiện ghi của engine. Một số thao tác không hỗ trợ mọi read preference; trong transaction, yêu cầu routing có thể nghiêm ngặt hơn.

## 5. Kết hợp ba tham số: điều gì thực sự được bảo đảm?

Không nên chọn ba tham số độc lập mà không xét **hành vi của toàn bộ đường truy cập**. Ma trận minh họa:

| Tình huống | Write concern | Read concern | Read preference | Điều cần hiểu |
| --- | --- | --- | --- | --- |
| Ghi nháp ít quan trọng, đọc từ primary | `w:1` | `local` | `primary` | Nhanh, nhưng ACK ghi vẫn có thể bị rollback sau failover |
| Trạng thái đơn quan trọng | `majority` | `majority` | `primary` | Ghi chống rollback tốt hơn, đọc tránh dữ liệu chưa majority-committed; không mặc nhiên là linearizable |
| Feed/catalog chấp nhận trễ | `majority` | `majority` hoặc `local` theo hợp đồng | `secondaryPreferred` | Tách tải đọc, **cần công bố độ trễ/stale read** |
| Một document cần linearizable read theo tiền đề hỗ trợ | `majority` cho ghi liên quan | `linearizable` | `primary` | Kiểm thử điều kiện server/version, đặt timeout, chấp nhận đánh đổi availability |
| Nhiều thao tác cần cùng snapshot | `majority` trên commit transaction | `snapshot` trong transaction | `primary` theo yêu cầu transaction | Bảo đảm trong phạm vi một transaction MongoDB; không xuyên kho |
| Báo cáo không nhạy thời gian | Theo dữ liệu nguồn | `majority` | `secondary` | Giảm tải primary, cần kiểm soát lag và cutoff |
| Đường đọc session có quan hệ nhân quả | `majority` | `majority` | Chọn node phù hợp session/topology | Session causal có thể chờ secondary bắt kịp thay vì trả phiên bản cũ |

Các dòng là **hướng chọn để thử nghiệm**, không phải cấu hình mặc định bắt buộc. Một hệ thống có nhu cầu availability cao cho catalog có thể chấp nhận stale, trong khi cập nhật số dư phải chịu thêm độ trễ để có invariant mạnh hơn. Cần ghi rõ mục tiêu SLO và failure scenarios khi quyết định.

### Ví dụ: `majority` cho cả đọc và ghi nhưng vẫn thấy bản cũ?

Giả sử A ghi version 12 và nhận `w:"majority"` ACK. B sau đó đọc từ secondary S2 bằng `readConcern:"majority"` mà **không có session/causal relationship với A**. Nếu S2 chưa bắt kịp, B có thể quan sát version trước đó. Việc hai phía đều dùng từ “majority” không tự bảo đảm read-after-write trên mọi secondary.

Muốn B phụ thuộc đúng kết quả của A, hãy thiết kế **cùng causal session/cluster time** khi phù hợp, chọn đường đọc nguồn có bảo đảm đủ mạnh hoặc dùng protocol nghiệp vụ kiểm tra minimum version. Đường đọc secondary có ràng buộc causal có thể phải **chờ** cho tới khi node đủ tiến độ, rồi timeout nếu không đáp ứng.

## 6. Cấu hình trong MongoDB Java Driver: client, database, collection

Đối với MongoDB Java Sync Driver, có thể đặt concern và preference ở cấu hình client rồi override ở collection/operation thích hợp.

Ví dụ Java sau minh họa các phạm vi cài đặt (URI, credentials, TLS được cấp từ cấu hình môi trường; không hardcode production secret):

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class MongoConsistencySettings {
    public static void run(String uri) {
        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .readPreference(ReadPreference.primary())
            .readConcern(ReadConcern.MAJORITY)
            .writeConcern(
                WriteConcern.MAJORITY
                    .withJournal(true)
                    .withWTimeout(3, TimeUnit.SECONDS))
            .build();

        try (MongoClient client = MongoClients.create(settings)) {
            MongoCollection<Document> orders = client
                .getDatabase("shop")
                .getCollection("orders");

            MongoCollection<Document> catalogReader = client
                .getDatabase("shop")
                .getCollection("products")
                .withReadPreference(ReadPreference.secondaryPreferred())
                .withReadConcern(ReadConcern.MAJORITY);

            // Orders: dùng policy mặc định primary / majority.
            // Catalog: cho phép secondary-first, cần xác định stale-read SLO.
            System.out.println(orders.getNamespace());
            System.out.println(catalogReader.getNamespace());
        }
    }
}
```

Các thuộc tính cụ thể trong URI có thể cũng biểu đạt concern/preference. Khi kết hợp URI và builder, phải xác định **giá trị thực sau khi cấu hình** và tránh vô tình override một option bằng option khác. Ví dụ dùng một client cho mục đích minh họa; production có thể chia repository/cấu hình theo yêu cầu nhưng phải quản lý vòng đời connection pool và tạo client một cách có kiểm soát.

### Thiết lập ở phạm vi nào?

- **Client:** chính sách mặc định cho nhiều database/collection; phù hợp khi phần lớn operation dùng cùng yêu cầu.
- **Database/collection:** override cho những nhóm dữ liệu có hợp đồng riêng, ví dụ command order so với catalog.
- **Transaction:** dùng `TransactionOptions` để cấu hình phù hợp cho transaction; không xem override trên collection là thay thế transaction options.
- **Session:** quản lý ngữ cảnh nhân quả và/hoặc giao dịch; session không chỉ là “một kết nối TCP”.
- **Một số operation:** có thể chọn max time, hint, filter, batch/operation options; không phải mọi option đều được thiết lập như nhau trên mọi API.

**Đừng dùng concern để che lỗi query.** Một query không có index vẫn có thể chậm dù đọc secondary; `majority` không thay thế thiết kế index, partition/shard key hay giới hạn số document trả về.

## 7. Bài toán read-your-writes: client session và causal consistency

Một tình huống thường gặp trong UI:

1. Người dùng sửa tên hồ sơ.
2. Backend ghi vào MongoDB và xác nhận thành công.
3. UI gọi lại API đọc hồ sơ nhưng router chọn secondary chưa áp dụng bản ghi.
4. Người dùng thấy tên cũ, nghĩ thao tác lưu thất bại.

Một cách giải quyết là **causally consistent session** khi các thao tác có quan hệ nhân quả thật sự. MongoDB sử dụng thông tin phiên/cluster time để bảo vệ thứ tự đọc theo điều kiện hỗ trợ; trong các bảo đảm causal được tài liệu hóa, **read concern `majority` và write concern `majority`** là kết hợp quan trọng.

Ví dụ Java Sync Driver:

```java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

public final class CausalProfileOperations {
    private final MongoClient client;

    public CausalProfileOperations(MongoClient client) {
        this.client = client;
    }

    public Document updateAndRead(String profileId, String newDisplayName) {
        MongoCollection<Document> profiles = client
            .getDatabase("shop")
            .getCollection("profiles")
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY)
            .withReadPreference(ReadPreference.secondaryPreferred());

        try (ClientSession session = client.startSession(
                ClientSessionOptions.builder().causallyConsistent(true).build())) {
            profiles.updateOne(session,
                eq("_id", profileId),
                set("displayName", newDisplayName));

            // Đọc tiếp trong cùng causal session; nếu reader là secondary,
            // nó có thể phải chờ đạt mốc sau ghi theo semantics causal.
            return profiles.find(session, eq("_id", profileId)).first();
        }
    }
}
```

**Giới hạn của ví dụ:** method chưa xác minh `matchedCount`, quyền, version hay điều kiện chống lost update; nó chỉ minh họa cách truyền **cùng session** vào write và read. Application thực cần kiểm tra kết quả ghi, tránh update đồng thời ghi đè, bảo đảm server hỗ trợ sessions và xử lý lỗi/timeout. Nếu client ghi xong rồi request đọc tiếp được xử lý bởi **một service instance khác**, session không tự chuyển qua HTTP; phải thiết kế truyền ngữ cảnh nhân quả/ minimum version hoặc chọn đường đọc khác. Không giả định secondary sẽ bắt kịp trong một thời gian không giới hạn.

### Monotonic reads

Nếu một màn hình lần đầu đọc version 12 trên primary, lần sau chuyển sang secondary và đọc version 11, người dùng có cảm giác dữ liệu “lùi thời gian”. Nếu yêu cầu không được lùi phiên bản, có thể:

- Giữ causal context của cùng chuỗi thao tác khi công nghệ và kiến trúc cho phép.
- Đọc ở primary với chính sách nhất quán phù hợp.
- Mang `minimumExpectedVersion` ở application và không trả kết quả cũ hơn; có cơ chế retry có deadline hoặc báo tạm thời không đủ mới.
- Chọn dùng read model chỉ khi có watermark/độ trễ được công bố.

Phương án minimum version là **giao thức của ứng dụng**, không phải một MongoDB read concern mới. Nó cần bảo vệ được thao tác đọc khi phiên bản không đủ mới và tránh vòng retry vô tận.

## 8. Linearizable và snapshot: chọn vì invariant, không vì tên “mạnh”

### Khi nào cần linearizable read?

Giả sử hệ thống cần xác minh một cờ `accountLocked` ở một document trước khi cho phép một hành động nhạy cảm. Nếu yêu cầu là: “Sau khi một writer đã xác nhận khóa tài khoản, mọi reader bắt đầu sau đó phải quan sát khóa” thì đây gần với đòi hỏi **linearizability** cho giá trị nguồn.

MongoDB có `readConcern: "linearizable"` cho những loại đọc được hỗ trợ trong replica set. Để có bảo đảm tuyến tính đúng phạm vi, cần xem các điều kiện như **đọc từ primary, loại thao tác đơn document, write concern thích hợp của các write liên quan**, và đặt giới hạn thời gian do thao tác có thể phải xác minh primary còn thuộc đa số. Không suy rộng thành transaction tuyến tính cho mọi phép tổng hợp hoặc nhiều document.

Ví dụ Java về cách gắn read concern:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;

public final class CriticalStateReader {
    private final MongoCollection<Document> states;

    public CriticalStateReader(MongoCollection<Document> source) {
        this.states = source
            .withReadConcern(ReadConcern.LINEARIZABLE)
            .withReadPreference(ReadPreference.primary());
    }

    public Document findOneById(String id) {
        return states.find(eq("_id", id))
            .maxTime(2, TimeUnit.SECONDS)
            .first();
    }
}
```

Ví dụ minh họa một **single-document read theo `_id`** trong trường hợp được hỗ trợ. Read timeout cần được xử lý như lỗi kỹ thuật hoặc không đủ bằng chứng, **không trả `false` cho `accountLocked`**. Không đặt cấu hình linearizable toàn cục khi chỉ một API cần mức bảo đảm đó, vì khả năng phục vụ và độ trễ có thể bị ảnh hưởng trong sự cố.

### Snapshot phục vụ yêu cầu khác

Giả sử cần lập báo cáo từ hai collection `orders` và `orderItems`, yêu cầu mọi truy vấn đọc tương ứng cùng một mốc dữ liệu thay vì lần đầu đọc version A, lần sau đọc version B. `snapshot` trong transaction có thể phục vụ nhất quán snapshot trong phạm vi được hỗ trợ:

```text
Transaction T (snapshot)
  READ orders: trạng thái tại snapshot X
  READ orderItems: dữ liệu tương ứng snapshot X
  COMMIT/END transaction

Ngoài transaction:
  READ orders lúc X
  READ orderItems lúc Y
  --> có thể quan sát hai mốc khác nhau
```

Snapshot không đồng nghĩa tuyến tính mới nhất tại mọi thời điểm và không giải quyết nhất quán giữa MongoDB và Redis. Trong transaction có ghi, write concern và rollback/commit outcome còn cần kiểm tra riêng.

## 9. Java transaction: khác với việc chỉ đặt concerns trên collection

Ví dụ một lệnh thanh toán ghi thay đổi đơn và một outbox event trong **cùng MongoDB transaction**:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderAndOutboxWriter {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public OrderAndOutboxWriter(MongoClient client) {
        this.client = client;
        this.orders = client.getDatabase("shop").getCollection("orders");
        this.outbox = client.getDatabase("shop").getCollection("outbox");
    }

    public void markPaid(String tenantId, String orderId,
                         long expectedVersion, String operationId) {
        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                var result = orders.updateOne(session,
                    and(eq("_id", orderId),
                        eq("tenantId", tenantId),
                        eq("status", "CREATED"),
                        eq("version", expectedVersion)),
                    combine(set("status", "PAID"), inc("version", 1)));

                if (result.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Business precondition not met");
                }

                outbox.insertOne(session, new Document()
                    .append("_id", tenantId + ":" + operationId)
                    .append("tenantId", tenantId)
                    .append("orderId", orderId)
                    .append("type", "ORDER_PAID")
                    .append("version", expectedVersion + 1));
                return null;
            }, options);
        }
    }
}
```

Mục đích là trình bày **TransactionOptions và ranh giới commit**. Trong code production, cần phân loại `Business precondition not met` thành outcome riêng, kiểm tra operation ID trùng, validation/authorization, overflow version, timeout và các trường hợp commit result chưa rõ. Driver có thể retry transaction callback tùy lỗi và phiên bản; vì vậy **không đặt thao tác gửi email, gọi payment gateway hay publish event không-idempotent bên trong callback**.

Write concern của transaction thường được áp dụng tại **commit** theo semantics của MongoDB; không suy rằng mọi write đơn lẻ trong transaction tự phát ra một majority acknowledgment riêng. Cơ chế outbox giải quyết việc lưu event cùng commit ở **MongoDB**, sau đó một publisher gửi sang Redis/Cassandra/Neo4j theo mô hình eventual propagation có retry và idempotency; đó không phải transaction phân tán đồng thời trên cả bốn kho.

## 10. Timeout, failover và kết quả ghi chưa xác định

Một cảnh báo cần luôn xuất hiện trong thiết kế Java: **timeout không đồng nghĩa chưa ghi**.

```text
T0  Java gửi update với write concern majority
T1  Primary thực hiện update
T2  Một số replica phản hồi, hoặc server đang chờ thêm ACK
T3  Network lỗi / wtimeout / client deadline
T4  Java thấy exception
T5  Trạng thái thật có thể đã ghi, đang chờ replication hoặc đã rollback
```

Tại T4, không được tự động:

- Trả `409 Conflict` và nói trạng thái nghiệp vụ không đúng.
- Kết luận “database chắc chắn chưa ghi”.
- Gửi lại `$inc`, `INCR` Redis hoặc gọi payment provider mà không có bảo vệ.
- Coi mọi `MongoException` là cùng một lỗi tạm thời có thể retry.

### Ba nguồn timeout khác nhau

| Nguồn | Điều đang chờ | Cách diễn giải |
| --- | --- | --- |
| Server selection timeout | Driver chưa chọn được node phù hợp | Có thể chưa gửi operation; xác minh phase và các retry trước đó |
| Operation/network timeout | Đã gửi hoặc chưa rõ request đến server? | Outcome ghi có thể không xác định |
| Write concern timeout | Ghi có thể đã áp dụng nhưng mức acknowledgment yêu cầu chưa đạt kịp | Không rollback write chỉ vì hết `wtimeout` |

MongoDB Java Driver có cơ chế **retryable writes** cho những loại thao tác được hỗ trợ; semantics, mặc định và giới hạn phụ thuộc phiên bản/server/topology. Một số write concern/error label như `RetryableWriteError` hoặc `UnknownTransactionCommitResult` có thể giúp phân loại, nhưng không được suy từ một nhãn rằng mọi side effect ngoài database là an toàn khi replay. **Mục tiêu là retry idempotent theo operation ID và đối soát kết quả**, không phải retry bằng mọi giá.

### Thực hành xử lý với order

- Mỗi request có `operationId` ổn định.
- Conditional update dùng `version` và business status trong filter.
- Khi có ACK đầy đủ, ghi nhận thay đổi theo write concern đã chọn.
- Khi có `matchedCount=0` từ response hợp lệ, đó là **điều kiện không đạt**, cần phân loại trong phạm vi quyền truy cập.
- Khi timeout/commit unknown, tra cứu operation ID/outbox hoặc trạng thái nguồn theo chính sách đọc đủ tin cậy; retry chỉ khi chứng minh idempotency.
- Với dữ liệu phân tán sang Redis/Cassandra/Neo4j, xử lý riêng độ trễ propagation và duplicate event; không ghi lại payment chỉ vì cache chưa cập nhật.

Đường đọc đối soát cũng phải cân nhắc read concern/preference. Đọc từ một secondary chậm rồi “không thấy gì” không đủ chứng minh primary chưa ghi. Trong trường hợp một request ghi cũ còn đang bay, ngay cả lần đọc không thấy trên primary cũng chưa luôn đủ để tạo lệnh **không idempotent** mới; idempotency token phải được kiểm tra/ghi trong ranh giới phù hợp.

## 11. Kiểm chứng trên replica set: không chỉ thử ở standalone

Một phép thử một process MongoDB standalone có thể kiểm tra mapping/CRUD nhưng không tái tạo **replica lag, majority acknowledgment hay primary election**. Muốn xác nhận hợp đồng nhất quán, cần môi trường replica set thực sự, đồng thời kiểm tra các lựa chọn routing.

### Ma trận kiểm thử gợi ý

| Test | Thiết lập | Thao tác | Oracle |
| --- | --- | --- | --- |
| Baseline write | Replica set 3 thành viên đủ điều kiện, mọi node khỏe | Ghi `w:1`, `w:majority` | So thời gian ACK, phiên bản và trạng thái replication |
| Read primary/secondary | Secondary có lag có kiểm soát | Ghi version 5, đọc `primary` và `secondary` | Đường đọc nào có thể thấy version cũ? |
| Read concern local/majority | Ghi chưa majority-committed trong môi trường test | So đọc `local` với `majority` | Không tuyên bố giống nhau về mức dữ liệu được phép đọc |
| Majority durability | Primary failover sau khi đã xác nhận ghi majority | Đọc lại sau election | Ghi đáp ứng hợp đồng không bị mất theo giả định hỗ trợ |
| `w:1` rollback risk | Cô lập primary ở giai đoạn chưa nhân bản đủ | Chứng minh khả năng rollback trong kịch bản phù hợp | Không kết luận `w:1` bảo đảm chống mất ghi |
| Causal session | Ghi majority rồi đọc secondary trong cùng session | Lặp có và không có causal context | Đường causal không trả dữ liệu vi phạm thứ tự hoặc timeout theo deadline |
| Linearizable single-document | Write majority, read primary với `linearizable` | Đọc sau ACK, tiêm lỗi primary | Kết quả đúng hoặc timeout; không trả giá trị cũ trái hợp đồng |
| Snapshot transaction | Đọc hai collection trong cùng transaction | Có writer đồng thời | Kết quả nhất quán theo snapshot được chọn |
| Write concern timeout | Làm chậm replica đáp ứng majority | Ghi với `wtimeout` ngắn | Response lỗi không tự suy ra write chưa có hiệu lực |
| Session/routing đổi node | Đọc từ secondary A rồi B | Yêu cầu không lùi version | Application xử lý stale theo giao thức |
| Repeated payment request | Chặn response sau write; retry cùng operation ID | Xác minh source/outbox | Không tạo hai giao dịch nghiệp vụ |

**Phương pháp:** ghi cụ thể phiên bản MongoDB, Java Driver, số node/data-bearing voters, vị trí đặt node, read/write concern, read preference, retry policy và thời điểm tiêm lỗi. Với hai client song song, ghi `operationId`, `expectedVersion`, node được chọn, kết quả ACK/timeout, thời gian và version sau phục hồi.

### Dùng phép thử có bằng chứng

Một kết quả nên là **PASS**, **FAIL** hoặc **INCONCLUSIVE**:

- **PASS:** lịch sử quan sát không vi phạm invariant với đủ thông tin về điều kiện thử.
- **FAIL:** có bằng chứng vi phạm, như hai CAS cùng báo thành công hoặc một reader theo hợp đồng linearizable thấy giá trị sai.
- **INCONCLUSIVE:** không đủ thông tin biết một ghi bị timeout đã commit chưa, hoặc fault injection không tạo ra tình huống cần kiểm chứng.

Không suy luận từ một lần thử thành công rằng cấu hình luôn bảo đảm mọi hành vi dưới mọi topology. Kết hợp tài liệu phiên bản, mô hình thiết kế, stress/concurrency test và theo dõi replication lag/failover thực tế.

### An toàn khi fault injection

Chỉ gây chậm replica, cô lập network hoặc kill primary trên cụm thử được cấp quyền. Không thử bầu leader/partition trên cluster sản xuất dùng chung nếu không có quy trình vận hành và hạn chế blast radius. Một bài test “tắt một node” thường chưa đủ để tái tạo mất phản hồi sau khi server đã commit; có thể dùng proxy test điều khiển request/response và lưu lịch sử thao tác.

## 12. Chọn chính sách theo use case và SLO

Một bảng quyết định thực tế:

| Use case | Mục tiêu | Hướng cấu hình cần đánh giá | Phép thử xác nhận |
| --- | --- | --- | --- |
| Chuyển trạng thái thanh toán | Tránh rollback write quan trọng và lost update | `w:majority`, CAS version, read path mạnh; transaction nếu có nhiều document nguồn | Concurrent CAS, response loss, primary failover |
| Đọc trạng thái đơn sau update | Người dùng không thấy lùi phiên bản | Primary + read concern phù hợp hoặc causal session/minimum version | Ghi xong đọc lại qua nhiều instance/replica |
| Trang sản phẩm ít thay đổi | Ưu tiên tải và latency, chấp nhận stale ngắn | `secondaryPreferred` với read concern theo hợp đồng | Replica lag và fallback sang primary |
| Tổng hợp báo cáo | Đọc cùng kỳ/snapshot, tránh trộn mốc thời gian | `snapshot` transaction hoặc chốt batch/watermark | Concurrent writers, query nhiều collection |
| Tra cứu cảnh báo tài khoản nhạy cảm | Không được thấy cờ đã bị gỡ/sửa ở một thời điểm không phù hợp | Xem yêu cầu tuyến tính ở một document/primary và mức write tương ứng | Linearizable read trên topology, timeout/failover |
| Cache Redis hoặc graph projection | Có thể eventual nhưng phải biết độ trễ | MongoDB làm nguồn chuẩn, outbox + versioned events | Consumer chậm, duplicate event, stale read model |

**Không cấu hình máy móc “mọi thứ đều majority + primary + snapshot”.** Chính sách mạnh có chi phí và những giới hạn riêng. Ngược lại, tối ưu bằng secondary cho tất cả truy vấn có thể làm các API quan trọng trả dữ liệu lùi phiên bản. Chỉ số vận hành hữu ích gồm P95/P99 latency, server-selection timeout, write-concern errors, replica lag, failover duration, causal-read wait, stale-read rate tính theo version, transaction abort rate và reconciliation lag.

Một checklist review trước triển khai:

1. Xác định business invariant, nguồn dữ liệu chuẩn và hậu quả nếu đọc cũ/mất ghi.
2. Liệt kê từng API đọc/ghi, filter, index, shard key và phạm vi transaction.
3. Chọn write concern theo durability/availability mong muốn; làm rõ journal/wtimeout.
4. Chọn read concern theo mức dữ liệu được phép quan sát và nhu cầu snapshot/linearizable.
5. Chọn read preference theo topology và mức stale cho phép, kể cả fallback.
6. Xác định causal session, minimum version, operation ID và consistency contract xuyên service.
7. Kiểm thử bình thường, concurrency, replica lag, election, timeout và recovery.
8. Theo dõi metrics/log từ driver, cập nhật lại kết luận khi thay đổi server/driver/topology.

## 13. Bài tập tình huống: ba API dùng cùng MongoDB replica set

Ứng dụng Java quản lý đơn hàng có replica set ba node. Một collection `orders` chứa:

```json
{
  "_id": "O-17",
  "tenantId": "T-1",
  "status": "CREATED",
  "version": 4,
  "amountMinor": 300000,
  "currency": "VND"
}
```

Ba endpoint có yêu cầu khác nhau:

1. `POST /orders/O-17/pay`: chỉ chuyển `CREATED → PAID` khi `version=4`, không được nhân đôi thao tác thanh toán khi retry.
2. `GET /orders/O-17`: ngay sau khi client được báo thành công, phải hiển thị phiên bản ít nhất bằng phiên bản mà client vừa cập nhật.
3. `GET /catalog/recommendations`: dữ liệu catalog có thể cũ tối đa một khoảng độ trễ được quy định, ưu tiên giảm tải primary.

Đồng thời có một báo cáo đọc cả `orders` và `orderItems`; hai truy vấn phải có cùng một mốc dữ liệu để tránh tổng tiền và số lượng không khớp. Một job nền đồng bộ đơn đã thanh toán sang Redis và Neo4j.

**Yêu cầu thực hành:**

1. Cho mỗi endpoint, chọn `writeConcern`, `readConcern`, `readPreference` và giải thích điều gì **được bảo đảm**, điều gì **không được bảo đảm**.
2. Với `GET /orders/O-17`, mô tả hai cách đạt read-your-writes khi request đọc/ghi vào cùng service instance và khi chúng vào hai instance khác nhau.
3. Viết code Java cho conditional update theo `_id + tenantId + status + version`; nêu cách xử lý `matchedCount=0` và write concern timeout.
4. Đề xuất read concern/transaction cho báo cáo nhiều collection; giải thích khác nhau giữa `snapshot` và `linearizable`.
5. Thiết kế test primary failover với `w:1` và `w:majority`; thêm test secondary lag, causal read, replay cùng operation ID.
6. Giải thích vì sao write concern majority ở MongoDB không khiến Redis cache và Neo4j graph cập nhật ngay, và đề xuất cách xử lý bằng outbox, versioned event và reconciliation.

**Gợi ý đáp án:**

- API thanh toán có thể dùng MongoDB conditional write với `status`/`version` và `w:"majority"`; dùng `operationId` và quy trình thanh toán idempotent. Không trả success nếu write outcome chưa rõ; tra cứu source/outbox và kết quả thanh toán.
- API đọc ngay sau ghi dùng đường primary với read policy phù hợp hoặc causal session khi chuỗi thao tác dùng chung session. Nếu khác service instance, phải truyền mốc version/causal context hoặc chủ động truy vấn nguồn tới khi đạt `minimumVersion` trong deadline, thay vì giả định session tự xuyên request.
- Catalog có thể đọc `secondaryPreferred` và ghi nhận replica lag. `secondaryPreferred` không tự bảo đảm “cũ tối đa N giây”; SLO phải được kiểm chứng/giám sát, có fallback khi cần.
- Báo cáo dùng snapshot transaction phù hợp để tránh hai phép đọc từ những mốc khác nhau. Linearizable single-document read là yêu cầu khác, không thay thế snapshot nhiều document.
- `w:1` có rủi ro rollback khi primary mất trước replication; `w:majority` mạnh hơn trong phạm vi ACK ghi. Read concern majority trên secondary vẫn có thể đọc dữ liệu cũ nếu chưa bắt kịp.
- Redis và Neo4j là kho dẫn xuất trong ví dụ: cập nhật qua outbox/consumer có idempotency, thứ tự version và metrics đo độ trễ. MongoDB transaction không tự commit được dữ liệu trong hai kho đó.

**Điểm cần nhớ:** **write concern** xác định **khi nào ghi được xác nhận**, **read concern** quy định **mức dữ liệu được phép đọc**, còn **read preference** quyết định **đọc ở node nào**. Chọn chúng theo invariant và độ trễ cho phép, không theo tên mức “mạnh/yếu”. Mọi kết luận phải gắn với operation, session/transaction, cấu hình, topology và bằng chứng kiểm thử thực tế.

