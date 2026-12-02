# Xóa mềm, bản ghi đánh dấu xóa và thời điểm thu hồi dung lượng

Một API Java trả về `204 No Content` sau khi xóa tài khoản không đồng nghĩa dữ liệu đã biến mất khỏi bộ nhớ, đĩa, replica và bản sao lưu. Trên thực tế, hệ thống có thể chỉ **ẩn bản ghi khỏi truy vấn thông thường**, ghi một **dấu đánh dấu xóa (tombstone)** để các bản sao không làm sống lại dữ liệu, hoặc đã loại khóa khỏi không gian tên nhưng **chưa giải phóng bộ nhớ vật lý**. Ngay cả khi dung lượng đã sẵn sàng để dùng lại, kích thước tệp lưu trữ trên hệ điều hành cũng có thể chưa giảm.

Trong chương **Độ bền và vòng đời** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, bài học này làm rõ ba khái niệm: **xóa mềm (soft delete)**, **bản ghi đánh dấu xóa (deletion marker/tombstone)** và **thời điểm thu hồi dung lượng (space reclamation)**. Ta sẽ thiết kế các thao tác đọc/ghi trong Java đối với MongoDB, Redis, Cassandra và Neo4j; phân tích TTL, replica, chỉ mục, transaction, compaction, backup và xử lý lỗi. Mục đích không phải áp một cơ chế xóa giống nhau lên mọi hệ NoSQL mà là giữ rõ **hợp đồng dữ liệu** và **bảo đảm thực tế** của từng kho.

## 1. “Đã xóa” phải được định nghĩa theo từng lớp

Hãy tưởng tượng người dùng bấm **Xóa tài khoản**. Có ít nhất năm câu hỏi khác nhau:

1. **Ẩn khỏi sản phẩm:** API đọc bình thường còn trả tài khoản không?
2. **Cấm sử dụng:** Có thể đăng nhập, ghi tiến độ, gửi sự kiện hoặc dùng khóa cũ không?
3. **Có thể khôi phục:** Trong một thời hạn cho phép, quản trị viên có thể phục hồi tài khoản không?
4. **Loại dữ liệu vật lý:** Bản ghi, chỉ mục, relationship hoặc key còn nằm trong cấu trúc lưu trữ không?
5. **Xóa mọi bản sao:** Replica, snapshot, file backup, log, cache và hệ thống downstream còn dữ liệu không?

Một lệnh `DELETE`/`DEL` chỉ trả lời được **một phần** các câu hỏi này. Ví dụ lệnh xóa mềm thường chỉ đổi trạng thái, còn MongoDB TTL mới xóa tài liệu sau thời hạn; Cassandra dùng tombstone và compaction để loại dữ liệu đã xóa; Redis có thể ẩn key trước khi thu hồi vùng nhớ; Neo4j cần xử lý cả relationship khi xóa node thật.

| Trạng thái cần phân biệt | Người dùng có thấy dữ liệu không? | Dữ liệu vật lý còn không? | Có thể cần hành động gì tiếp? |
| --- | --- | --- | --- |
| **ACTIVE** | Có | Có | Đọc/ghi theo nghiệp vụ |
| **SOFT_DELETED** | Không ở luồng thông thường | Có, vì đang giữ để khôi phục hoặc kiểm toán | Chặn quyền sử dụng, đặt thời hạn lưu giữ, lan truyền sự kiện xóa |
| **LOGICALLY_DELETED** bằng marker/tombstone ở tầng kho | Không đối với truy vấn phù hợp | Có thể vẫn còn bản cũ và dấu xóa trong cấu trúc lưu trữ | Chờ đồng bộ replica và cơ chế dọn dẹp |
| **RECLAIMABLE** | Không | Một phần dữ liệu cũ có thể đã hết điều kiện lưu giữ, đủ điều kiện thu hồi | Compaction, lazy free, TTL worker, purge job tùy hệ |
| **REUSED/PHYSICALLY_RECLAIMED** | Không | Không còn bản ghi hoạt động trong cấu trúc tương ứng; vùng chứa có thể được dùng lại | Kiểm tra file store và chính sách backup/log riêng |

**Quan trọng:** đây là mô hình khái niệm, không phải các trạng thái được tất cả driver tự tạo. Soft delete là một **quy ước ứng dụng**; tombstone của Cassandra là một **cấu trúc nội bộ có vai trò trong đồng bộ và loại dữ liệu**; thu hồi vật lý là một **hoạt động lưu trữ**. Không nên gọi cả ba là một.

```mermaid
flowchart TD
    A[ACTIVE: dữ liệu đang phục vụ] --> B[SOFT_DELETED: ẩn và khóa thao tác]
    B -->|Khôi phục được phép trước hạn| A
    B -->|Hết hạn giữ / có lệnh purge| C[HARD DELETE / TTL EXPIRE]
    C --> D[Tombstone / marker hoặc dữ liệu đủ điều kiện dọn]
    D --> E[Replica, compaction hoặc lazy cleanup]
    E --> F[Không còn giá trị khả dụng trong datastore]
    F --> G[Vùng lưu trữ có thể được tái sử dụng]
    G --> H{File trên OS đã thu nhỏ?}
    H -->|Chưa chắc| I[Có thể cần bảo trì hoặc tái xây dựng]
    H -->|Có| J[Đã trả dung lượng cho OS]
```

Nhánh phục hồi từ `SOFT_DELETED` chỉ áp dụng khi chính sách cho phép. Ở Cassandra, ghi một trường `status = 'DELETED'` **chưa phải tombstone nội bộ của Cassandra**; tombstone sinh ra từ xóa, hết TTL hoặc một số thao tác ghi giá trị xóa. Ở Redis hoặc Neo4j, thuật ngữ “tombstone” không nên bị hiểu là cơ chế compaction giống Cassandra.

## 2. Thiết kế xóa mềm theo hợp đồng nghiệp vụ

Xóa mềm là giữ lại thực thể nhưng đánh dấu nó không còn hoạt động. Một mô hình hồ sơ có thể gồm:

```json
{
  "id": "u42",
  "tenantId": "t1",
  "email": "lan@example.test",
  "active": true,
  "version": 7,
  "deletedAt": null,
  "purgeAfter": null
}
```

Khi xóa mềm, hệ thống đổi `active: false`, ghi `deletedAt` và xác định `purgeAfter`. Điều quan trọng không chỉ là cập nhật trường; **mọi đường truy cập liên quan** phải hiểu trạng thái đó.

| Đường nghiệp vụ | Khi thực thể đã xóa mềm |
| --- | --- |
| Đọc hồ sơ thông thường | Loại bản ghi đã xóa khỏi kết quả |
| Xác thực, cấp quyền, ghi dữ liệu mới | Kiểm tra trạng thái đủ mới trước thao tác; không cho dùng tài khoản đã khóa |
| Báo cáo/kiểm toán có phân quyền | Có thể vẫn đọc được dữ liệu đã xóa theo chính sách, có ghi nhận truy cập |
| Khôi phục tài khoản | Chỉ trong thời hạn hợp lệ, theo điều kiện phiên bản và quyền quản trị |
| Cleanup/purge | Chỉ xóa vật lý khi đạt điều kiện retention, legal hold và đồng bộ cần thiết |
| Đồng bộ cache/read model/graph | Gửi sự kiện với ID/version để các bản sao không hiện lại dữ liệu cũ |

### 2.1. Không lọc xóa mềm chỉ ở giao diện

Nếu màn hình chính lọc `active = true` nhưng API tìm kiếm, export, truy vấn theo email hoặc consumer không lọc, tài khoản “đã xóa” vẫn bị lộ hoặc tiếp tục tạo sự kiện. Nên tập trung quy tắc truy cập ở query port/repository phù hợp và kiểm tra ở **ranh giới nghiệp vụ quan trọng**.

Dữ liệu liên quan cũng cần quy định vòng đời: xóa mềm user có xóa mềm đơn hàng, bình luận, file đính kèm, quan hệ trong graph không? Không thể giả định giống `ON DELETE CASCADE` trong mọi NoSQL. Có thể cần giữ dữ liệu giao dịch để đối soát nhưng ẩn hoặc tách danh tính cá nhân, tùy chính sách.

### 2.2. Soft delete cần chống tranh chấp với update

Ví dụ user đang xóa tài khoản trong khi một request khác sửa email:

```text
T1 (delete): đọc active=true, version=7
T2 (update): đọc active=true, version=7
T1: đặt active=false, version=8
T2: ghi đè toàn document từ bản version=7, đặt active=true
```

Nếu T2 dùng ghi đè không kiểm tra điều kiện, user có thể “sống lại” ngoài ý muốn. Hãy dùng **conditional update / optimistic concurrency** và yêu cầu mọi luồng cập nhật phải tôn trọng `active`, `version`. Việc phục hồi phải là **use case riêng** với kiểm tra quyền, không phải hệ quả tình cờ của thao tác `save`.

### 2.3. Có nên tái sử dụng khóa sau xóa mềm?

Một user đã xóa mềm có thể vẫn giữ `email = lan@example.test`, trong khi người mới muốn đăng ký cùng email. Chính sách có thể là:

- **Không tái sử dụng:** giữ uniqueness suốt thời gian lưu bản ghi, đơn giản hơn nhưng ngăn đăng ký lại.
- **Cho tái sử dụng với điều kiện:** ràng buộc duy nhất chỉ cho các tài khoản đang hoạt động, hoặc tách bảng/node giữ quyền sở hữu email theo quy tắc rõ ràng.
- **Giữ thời gian chờ:** khóa định danh chưa được phép dùng lại cho tới khi hết thời hạn khôi phục.

Dù theo cách nào, **không tái sử dụng ID nội bộ của tài khoản** để tránh sự kiện cũ, quan hệ đồ thị hoặc cache bị gắn nhầm với người mới. Quyết định tái sử dụng email phải được bảo đảm **ở nơi lưu trữ có khả năng kiểm tra điều kiện nguyên tử**, không chỉ `findByEmail` rồi `insert` trong Java.

## 3. Tombstone của Cassandra khác cờ `deleted = true`

Một **logical deletion marker** do ứng dụng tạo là dữ liệu bình thường thể hiện trạng thái, ví dụ `active = false` hoặc `deletedAt = ...`.

Một **Cassandra tombstone** lại là thông tin nội bộ biểu diễn một thao tác xóa. Cassandra thường ghi dữ liệu theo cấu trúc LSM-tree: các SSTable bất biến có thể chứa nhiều phiên bản dữ liệu. Khi xóa một hàng hoặc một cột, hệ thống không cần ngay lập tức tìm và xóa mọi bản cũ trên tất cả SSTable/replica; nó ghi thông tin xóa với timestamp để quá trình đọc/hợp nhất biết dữ liệu cũ không còn hợp lệ.

Tombstone còn sinh từ những tình huống như:

- CQL `DELETE` trên row, column hoặc partition.
- Ghi `null` trong các trường hợp có nghĩa xóa giá trị.
- TTL của cell hết hạn; dữ liệu hết TTL trở thành dữ liệu bị đánh dấu hết hạn/xóa theo cơ chế storage của Cassandra.

**Mục đích quan trọng:** ngăn replica từng vắng mặt phục hồi rồi đưa giá trị cũ trở lại sau khi các replica khác đã ghi nhận xóa. Vì thế, tombstone không thể bị loại ngay lập tức chỉ vì truy vấn đọc không còn trả bản ghi.

| Khái niệm | Soft delete của ứng dụng | Tombstone nội bộ Cassandra |
| --- | --- | --- |
| Ai tạo? | Code nghiệp vụ đặt field/trạng thái | Storage engine từ lệnh xóa, TTL hết hạn, thao tác tương đương |
| Query thông thường có trả record không? | Có thể có nếu ứng dụng quên lọc | Giá trị bị tombstone che thường không còn được trả ra |
| Có hỗ trợ “khôi phục” trực tiếp không? | Có thể đặt lại trạng thái nếu chính sách cho phép | Không phải cơ chế “undo”; cần một ghi mới theo semantics phù hợp |
| Ảnh hưởng đến đĩa | Record vẫn còn, index vẫn có thể lưu | Bản cũ và tombstone có thể cùng tồn tại cho tới khi đủ điều kiện compaction |
| Rủi ro chính | Lộ dữ liệu đã xóa, uniqueness, phục hồi sai | Tombstone accumulation, read amplification, dữ liệu cũ sống lại nếu repair/retention sai |

## 4. MongoDB: cờ xóa mềm, partial unique index và TTL purge

MongoDB hỗ trợ thao tác nguyên tử trên **một document**. Thiết kế phổ biến là dùng `active` cho đường truy vấn thường và `deletedAt`/`purgeAfter` cho vòng đời.

### 4.1. Đọc chỉ tài khoản còn hoạt động

```javascript
db.users.find({
  tenantId: "t1",
  active: true
}).sort({ _id: 1 }).limit(50);
```

Nếu collection lớn, cần index phù hợp với điều kiện `tenantId`, `active` và cách sort. Đọc theo `_id` để xác thực một user cũng phải kiểm tra `active` thay vì mặc định cứ tìm được là còn quyền sử dụng.

Một tài liệu mẫu đã xóa mềm:

```javascript
{
  _id: "u42",
  tenantId: "t1",
  email: "lan@example.test",
  active: false,
  version: NumberLong(8),
  deletedAt: ISODate("2026-11-29T10:00:00Z"),
  purgeAfter: ISODate("2026-12-29T10:00:00Z")
}
```

Các thời điểm trên chỉ minh họa một chính sách giữ dữ liệu; thời hạn thực tế phải đến từ quy định sản phẩm/vận hành.

### 4.2. Unique index chỉ cho tài khoản đang hoạt động

Nếu yêu cầu là **email duy nhất trong mỗi tenant đối với tài khoản active**, có thể dùng *partial unique index*:

```javascript
db.users.createIndex(
  { tenantId: 1, email: 1 },
  {
    unique: true,
    partialFilterExpression: { active: true }
  }
);
```

Điều kiện index này khác với unique index áp dụng cho **mọi** user. Khi chuyển `active` từ `true` sang `false`, document không còn thuộc tập được index kiểm tra uniqueness đó; một tài khoản active khác có thể nhận cùng email theo quy tắc nghiệp vụ.

**Cảnh báo:** nếu hệ thống còn đường ghi có thể tự chuyển bản ghi cũ trở lại `active: true`, unique constraint có thể từ chối restore vì email đã được người khác sử dụng. Restore vì vậy phải kiểm tra xung đột và không âm thầm ghi đè người dùng mới. Nếu chưa có dữ liệu `active` chuẩn hóa, cần xử lý schema migration trước khi dựa vào partial index này.

### 4.3. Java Sync Driver: xóa mềm theo phiên bản

Ví dụ sau giả sử `MongoCollection<Document> users` và `version` của các record đều được lưu cùng kiểu số. Chỉ người dùng đang hoạt động và có version mong đợi được chuyển sang trạng thái đã xóa:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;
import org.bson.Document;

long expectedVersion = 7L;
Instant now = Instant.now();
Instant purgeAt = now.plus(30, ChronoUnit.DAYS);

UpdateResult result = users.updateOne(
    and(
        eq("_id", "u42"),
        eq("tenantId", "t1"),
        eq("active", true),
        eq("version", expectedVersion)
    ),
    combine(
        set("active", false),
        set("deletedAt", Date.from(now)),
        set("purgeAfter", Date.from(purgeAt)),
        inc("version", 1L)
    )
);

if (result.getMatchedCount() == 1) {
    // Trạng thái đã thay đổi từ active sang soft-deleted.
} else {
    // Không tồn tại / đã xóa / version đã thay đổi;
    // không được tự coi lỗi driver là kết quả điều kiện không khớp.
}
```

Bộ lọc + cập nhật thực thi nguyên tử ở phạm vi một document. Nếu có workflow xóa dữ liệu liên quan nằm ở document khác, phải xem transaction, outbox hoặc quy trình bù trừ. Đặc biệt, **exception/timeout** sau lệnh không chứng minh server chưa xóa; dùng operation ID, version hoặc tra cứu authoritative state để đối soát.

### 4.4. MongoDB TTL index xóa vật lý không tức thời

Đối với record đã xóa mềm và đến hạn purge, có thể tạo TTL index:

```javascript
db.users.createIndex(
  { purgeAfter: 1 },
  { expireAfterSeconds: 0 }
);
```

Chỉ những document có `purgeAfter` ở kiểu Date hợp lệ mới thuộc cơ chế TTL tương ứng. Khi thời điểm này qua đi, **TTL monitor** sẽ xóa document đủ điều kiện theo lịch làm việc và tải hệ thống; **không cam kết xóa đúng mili-giây** tại `purgeAfter`. Vì vậy:

- API vẫn cần lọc `active: true` từ khi xóa mềm, không chờ TTL mới ẩn dữ liệu.
- Document active không nên có `purgeAfter` ngoài ý muốn.
- Nếu cần giữ hồ sơ do yêu cầu pháp lý hoặc chờ xóa dữ liệu liên quan, phải điều chỉnh/không đặt `purgeAfter` phù hợp, không sử dụng TTL tự động bất chấp legal hold.
- TTL xóa document trong collection, **không tự xóa** mọi file, cache, Neo4j relationship, Cassandra event hay bản backup.

### 4.5. Vì sao `storageSize` không giảm ngay?

Sau hard delete hoặc TTL delete, MongoDB có thể giải phóng các vùng bên trong cấu trúc lưu trữ để **tái sử dụng cho dữ liệu mới**. Với WiredTiger, kích thước tệp trên hệ điều hành hoặc chỉ số cấp phát không nhất thiết giảm ngay tương ứng số document bị xóa. Phân mảnh, index và cơ chế cấp phát ảnh hưởng kết quả.

Đừng tuyên bố “TTL xóa 1 GB thì ổ đĩa trả lại 1 GB ngay”. Các thao tác bảo trì như compact/tái tạo collection hoặc chiến lược xây dựng lại dữ liệu có chi phí và điều kiện riêng; chỉ thực hiện theo tài liệu và kế hoạch vận hành phù hợp phiên bản. Replica, snapshot và backup cần được xem xét độc lập.

## 5. Redis: hết TTL, `DEL`, `UNLINK` và bộ nhớ vật lý

Redis thường là kho key–value trong bộ nhớ (có tùy chọn persistence). Redis không sử dụng **Cassandra-style SSTable tombstone** cho mỗi key bị xóa. Khi nói “xóa key Redis”, nên tách **key không còn được tra cứu** và **vùng bộ nhớ đã được giải phóng**.

### 5.1. Soft delete với Redis hash

Ví dụ lưu profile dưới dạng hash:

```redis
HSET profile:u42 active 1 city "Huế" version 7

# Khi xóa mềm:
HSET profile:u42 active 0 deletedAt "2026-11-29T10:00:00Z" version 8
EXPIRE profile:u42 86400
```

Ứng dụng phải kiểm tra `active` khi đọc; `HGETALL` vẫn thấy hash trong thời hạn giữ. `EXPIRE 86400` đặt TTL 24 giờ cho **toàn bộ key**, không chỉ trường `deletedAt`. Hai lệnh `HSET` và `EXPIRE` trong ví dụ là **hai thao tác độc lập**; nếu cần bảo đảm cùng áp dụng và tránh race, có thể dùng Lua script hoặc giao dịch phù hợp, đồng thời hiểu giới hạn thực thi/phục hồi.

**Không dùng TTL của Redis như bản ghi khử trùng vĩnh viễn** cho thao tác quan trọng: key có thể hết hạn hoặc bị eviction tùy cấu hình bộ nhớ/persistence. Một tài khoản bị xóa không nên được coi “chưa từng tồn tại” chỉ vì marker TTL đã biến mất.

### 5.2. TTL hết hạn vào lúc nào?

Redis có cơ chế loại key hết hạn khi được truy cập (*passive/lazy expiration*) và chủ động kiểm tra key hết hạn (*active expiration*). Vì vậy thời gian đặt `EXPIRE` là mốc **không còn hợp lệ về mặt logic khi hết hạn**, không phải cam kết rằng toàn bộ byte đã được thu hồi tại chính xác giây đó.

```redis
TTL profile:u42
PTTL profile:u42
EXISTS profile:u42
```

`TTL`/`PTTL` báo thời gian còn lại hoặc mã đặc biệt cho key không tồn tại/không có expiry. Khi key hết hạn, một `GET`/`HGET` hợp lệ không nên trả giá trị hết hạn chỉ vì vùng nhớ chưa được thu hồi. Nhưng cần đo dung lượng thực tế riêng.

### 5.3. `DEL` và `UNLINK` khác nhau ở thu hồi bộ nhớ

```redis
DEL profile:u42
UNLINK cached:large:user:export:42
```

- `DEL` loại key khỏi keyspace và thực hiện việc giải phóng bộ nhớ của giá trị theo đường xử lý tương ứng; với cấu trúc lớn, chi phí giải phóng có thể đáng kể.
- `UNLINK` tách key khỏi keyspace để lệnh trả về nhanh hơn trong nhiều trường hợp; việc thu hồi bộ nhớ của giá trị được chuyển sang đường xử lý bất đồng bộ khi phù hợp.
- Cả hai làm key không còn được tìm qua keyspace sau khi thao tác được server áp dụng, nhưng **mức bộ nhớ hiển thị trong metric và lượng RAM trả cho hệ điều hành** có thể thay đổi muộn hơn vì allocator và phân mảnh.

Không suy từ `UNLINK` trả thành công rằng mọi bản sao Redis, AOF/RDB backup hoặc dữ liệu downstream đã hết giá trị. Replication và persistence có lịch áp dụng/bảo quản riêng.

### 5.4. Đo memory thay vì nhìn mỗi số key

```redis
MEMORY USAGE profile:u42
INFO memory
DBSIZE
```

`DBSIZE` cho biết số key ở database đang xét (và có đặc điểm riêng trong Redis Cluster), **không** đo bao nhiêu byte RAM có thể trả cho OS. `INFO memory` và các metric allocator/fragmentation giúp phân biệt lượng bộ nhớ Redis cấp phát với RSS và memory used. Khi xóa nhiều key lớn, có thể cần đo thêm độ trễ lệnh, pending lazy free và fragmentation; không nên tối ưu chỉ theo `DBSIZE`.

## 6. Cassandra: TTL và `DELETE` tạo tombstone; compaction mới thu hồi

Cassandra lưu dữ liệu trong memtable/SSTable theo LSM-tree và nhân bản trên nhiều node. Với dữ liệu đã xóa, hệ cần giữ thông tin xóa đủ lâu để **replica chưa bắt kịp không đưa bản cũ trở lại**.

### 6.1. Phân biệt soft delete của ứng dụng với hard delete CQL

Giả sử bảng hồ sơ:

```sql
CREATE TABLE profiles_by_id (
    tenant_id text,
    user_id text,
    display_name text,
    status text,
    deleted_at timestamp,
    PRIMARY KEY ((tenant_id, user_id))
);
```

Soft delete chỉ cập nhật trạng thái:

```sql
UPDATE profiles_by_id
SET status = 'DELETED',
    deleted_at = '2026-11-29T10:00:00Z'
WHERE tenant_id = 't1' AND user_id = 'u42';
```

Đây là **dữ liệu thông thường**; khi đọc theo khóa, ứng dụng vẫn có thể nhận hàng và phải loại theo `status`. Cassandra không tự tạo một “bộ lọc active” cho mọi truy vấn. Nếu cần liệt kê chỉ người dùng active ở quy mô lớn, hãy thiết kế **bảng theo mẫu truy vấn** hoặc cơ chế index phù hợp, không quét mọi partition rồi lọc `status` trong Java.

Ngược lại, lệnh xóa thật theo CQL:

```sql
DELETE FROM profiles_by_id
WHERE tenant_id = 't1' AND user_id = 'u42';
```

Lệnh này ghi thông tin xóa tương ứng; các phiên bản cũ trên SSTable có thể vẫn còn vật lý trong thời gian sau đó. Khi một bản đọc đủ điều kiện đồng bộ và hòa giải nhận biết tombstone, dữ liệu đã bị xóa không nên xuất hiện lại như hàng active.

### 6.2. TTL cũng tạo dữ liệu cần dọn sau khi hết hạn

Ví dụ luồng sự kiện chỉ cần giữ trong một thời hạn:

```sql
CREATE TABLE activity_by_user_day (
    tenant_id text,
    user_id text,
    event_day date,
    occurred_at timestamp,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_day),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

```sql
INSERT INTO activity_by_user_day (
    tenant_id, user_id, event_day,
    occurred_at, event_id, event_type
)
VALUES (
    't1', 'u42', '2026-11-29',
    '2026-11-29T10:00:00Z', now(), 'LESSON_VIEW'
)
USING TTL 604800;
```

TTL 604800 giây tương đương 7 ngày. Trong Cassandra, TTL thường áp dụng cho các cell được ghi theo câu lệnh; khi hết hạn, chúng trở thành dữ liệu hết hiệu lực được biểu diễn/đối xử theo cơ chế tombstone. **Hết TTL không đồng nghĩa SSTable lập tức nhỏ đi**. Dữ liệu cũ, tombstone và các bản sao cần trải qua điều kiện thu hồi và compaction.

Một bảng với quá nhiều TTL trên các cell có thời điểm hết hạn đan xen có thể tạo lượng tombstone đáng kể. Với workload thời gian, thiết kế **time bucket**, TTL/retention nhất quán và chiến lược compaction thích hợp là phần của mô hình dữ liệu, không chỉ là cài thêm một TTL mặc định.

### 6.3. `gc_grace_seconds` là thời gian an toàn, không phải hẹn giờ xóa vật lý

Cassandra có thuộc tính bảng `gc_grace_seconds`, thường được cấu hình bằng một khoảng thời gian đủ để replica từng offline nhận được thông tin xóa thông qua các cơ chế đồng bộ/repair. Không được diễn giải `gc_grace_seconds = N` thành “đúng N giây sau `DELETE`, tombstone được xóa ngay”.

Để tombstone và dữ liệu cũ được thu hồi, còn cần xét:

1. Tombstone đã đủ điều kiện theo thời gian giữ và chính sách liên quan chưa?
2. Các replica cần thiết đã có cơ hội đồng bộ thông tin xóa an toàn chưa?
3. Compaction đã chọn được các SSTable phù hợp để loại bỏ dữ liệu cũ và marker chưa?
4. Các SSTable chồng lấp hoặc phiên bản cũ khác có khiến việc loại tombstone không an toàn không?
5. Có repair/backup/restore hoặc node vắng mặt kéo dài làm tăng rủi ro tái xuất hiện dữ liệu cũ (*zombie data*) không?

**Rủi ro zombie:** một replica bị offline lâu vẫn giữ giá trị cũ; nếu các replica khỏe đã loại tombstone quá sớm và chưa repair đúng, khi replica cũ quay lại dữ liệu cũ có thể được đồng bộ trở lại. Vì thế **không giảm `gc_grace_seconds` tùy tiện chỉ để hết tombstone nhanh hơn**. Việc giảm grace có các tiền điều kiện rất chặt về repair, trạng thái replica và cơ chế loại dữ liệu của đúng phiên bản Cassandra.

### 6.4. Tại sao quá nhiều tombstone khiến đọc chậm?

Giả sử API dùng Cassandra đọc 20 sự kiện mới nhất trong một partition. Nếu partition có hàng nghìn cell hết TTL xen kẽ, hệ có thể phải xem nhiều tombstone/phiên bản cũ mới tìm được 20 bản ghi còn sống. Đó là **read amplification**: số mục phải kiểm tra lớn hơn nhiều số mục trả về.

Các tác động thường gặp:

- Độ trễ đọc tăng, đặc biệt với partition lớn hoặc truy vấn theo phạm vi.
- CPU, I/O và chi phí compaction tăng.
- Truy vấn có thể sinh cảnh báo về số tombstone được quét; với ngưỡng/cấu hình liên quan có thể bị từ chối hoặc timeout.
- Dung lượng SSTable không giảm chỉ vì `SELECT` trả ít kết quả hơn.

Nên giám sát số tombstone quét, kích thước partition, compaction backlog, read latency và lịch repair. Hạn chế thiết kế “ghi thật nhiều hàng với TTL ngắn nhưng vẫn đọc một partition rất rộng”; tách dữ liệu theo ngày/giờ và chọn chiến lược compaction dựa trên workload có thể phù hợp hơn.

### 6.5. Java Driver 4.x: xóa theo khóa và không nhầm kết quả

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement delete = cqlSession.prepare("""
    DELETE FROM profiles_by_id
    WHERE tenant_id = ? AND user_id = ?
    """);

BoundStatement statement = delete.bind("t1", "u42");
cqlSession.execute(statement);
```

Lệnh hoàn thành theo consistency level cấu hình **không chứng minh** SSTable trên tất cả replica đã được thu nhỏ. Nếu Java bị timeout, lệnh xóa có thể đã được một số replica nhận; cần chính sách retry/đối soát theo operation ID hoặc dữ liệu chuẩn, không suy rằng “chưa có xóa”. Khi cần bảo đảm điều kiện nghiệp vụ trước xóa, hãy đánh giá LWT hoặc mô hình trạng thái phù hợp; CQL `DELETE` thông thường không cung cấp giao dịch tổng quát xuyên nhiều partition.

## 7. Neo4j: xóa thuộc tính, xóa node và xóa quan hệ là các hành vi khác nhau

Trong Neo4j, node có label/property và được nối bằng relationship. **Xóa mềm một node** bằng property không tự xóa các relationship đi qua node đó. Một truy vấn graph khác vẫn có thể tới node đã đánh dấu xóa nếu không lọc.

### 7.1. Soft delete node bằng property

```cypher
MATCH (u:User {id: $userId})
WHERE u.active = true
SET u.active = false,
    u.deletedAt = datetime()
RETURN u.id AS userId, u.deletedAt AS deletedAt;
```

Các đường đọc bình thường nên bảo vệ cả **node bắt đầu** và **node được duyệt tới**:

```cypher
MATCH (u:User {id: $userId, active: true})
      -[:FOLLOWS]->(v:User {active: true})
RETURN v.id AS followedId
ORDER BY followedId
LIMIT $limit;
```

Nếu chỉ lọc `u.active` mà bỏ `v.active`, truy vấn vẫn có thể trả người đã xóa mềm. Đây là khác biệt quan trọng giữa **lọc document** và **lọc cả hai phía của graph traversal**.

Một index phục vụ đường đọc thường xuyên có thể là:

```cypher
CREATE INDEX active_user_by_tenant IF NOT EXISTS
FOR (u:User) ON (u.tenantId, u.active);
```

Có index không có nghĩa mọi truy vấn graph đều nhanh: cần biết điểm bắt đầu, độ sâu traversal, độ phân nhánh và kế hoạch truy vấn. Cấu trúc index phụ thuộc tần suất lọc/sort và phân bố dữ liệu thực tế.

### 7.2. Xóa thật: `DELETE` so với `DETACH DELETE`

```cypher
// Chỉ có thể xóa node nếu không còn relationship liên quan.
MATCH (u:User {id: $userId})
DELETE u;
```

```cypher
// Xóa node cùng các relationship đang nối tới nó.
MATCH (u:User {id: $userId})
DETACH DELETE u;
```

`DELETE u` thất bại nếu node còn relationship; `DETACH DELETE` loại cả các relationship liên quan trong phạm vi transaction. Trên node có số cạnh rất lớn, thao tác detach có thể tốn nhiều công việc, lock và tài nguyên giao dịch. Cần thiết kế chia batch/quy trình bảo trì khi phù hợp, không gọi xóa toàn bộ một supernode qua HTTP request có deadline rất ngắn.

**Lưu ý:** việc xóa một node thật không tự xóa dữ liệu bản sao nằm trong Redis, MongoDB, Cassandra hoặc file backup. Ngược lại, xóa mềm bằng `active=false` không có nghĩa relationship đã bị xóa vật lý.

### 7.3. Dung lượng Neo4j có trở lại hệ điều hành ngay không?

Khi node/relationship/property được xóa, Neo4j có thể dùng lại các record ID/vùng lưu trữ theo cơ chế store. Điều đó không bảo đảm file store trên đĩa giảm ngay lập tức. Mức thay đổi thực tế phụ thuộc engine/phiên bản, index, checkpoint và quy trình bảo trì/tái xây dựng; nếu cần thu nhỏ đáng kể sau một đợt purge lớn, phải lập kế hoạch vận hành riêng và kiểm tra công cụ được hỗ trợ.

Với **unique constraint**, xóa mềm node vẫn giữ các property định danh và có thể giữ giá trị ràng buộc. Nếu nghiệp vụ cho phép tái sử dụng email của user đã xóa, cần thiết kế uniqueness chỉ cho active identity theo cách được Neo4j hỗ trợ hoặc tách node “quyền sở hữu định danh”. Không giả định Neo4j có cùng `partialFilterExpression` như MongoDB.

### 7.4. Java Driver: xóa có kiểm soát

```java
import org.neo4j.driver.Session;
import java.util.Map;

try (Session session = neo4jDriver.session()) {
    long changed = session.executeWrite(tx -> {
        var result = tx.run("""
            MATCH (u:User {id: $id, active: true})
            SET u.active = false, u.deletedAt = datetime()
            RETURN count(u) AS changed
            """, Map.of("id", "u42"));

        return result.single().get("changed").asLong();
    });
}
```

`executeWrite` có thể retry callback khi driver xử lý lỗi tạm thời. Không phát sự kiện bên ngoài hoặc gọi dịch vụ khác trong callback; side effect cần được điều phối qua một nguồn sự kiện bền vững. Muốn biết ai đã xóa và vì sao, ghi audit trong ranh giới phù hợp theo chính sách, không đưa bí mật vào log.

## 8. Thời điểm thu hồi dung lượng: so sánh trực tiếp bốn hệ

Một phép đo như “số bản ghi không còn tìm thấy” **không tương đương** với “đã thu hồi vật lý tất cả byte”. Bảng dưới tách **mốc không còn đọc được** khỏi **mốc vùng lưu trữ có thể được tái sử dụng**.

| Công nghệ | Xóa mềm thường dùng | Xóa logic/hard delete | Khi nào không còn trả dữ liệu? | Khi nào dung lượng được thu hồi? |
| --- | --- | --- | --- | --- |
| **MongoDB** | `active=false`, `deletedAt` | `deleteOne/deleteMany`, TTL monitor | Ngay khi bộ lọc loại soft-deleted; hoặc sau khi hard delete được áp dụng ở đường đọc đủ mới | Vùng nội bộ có thể được tái sử dụng sau xóa; file trên OS không nhất thiết thu nhỏ ngay |
| **Redis** | Hash field `active=0` hoặc marker riêng | `DEL`, `UNLINK`, key hết TTL | Khi ứng dụng lọc active hoặc key đã bị xóa/hết hạn logic | `DEL` giải phóng theo đường xử lý lệnh; `UNLINK` có thể free async; allocator/RSS có thể trễ |
| **Cassandra** | Cột `status='DELETED'` | CQL `DELETE` hoặc TTL hết hạn tạo tombstone | Bản đọc phù hợp không trả giá trị bị tombstone che | Chỉ khi đủ điều kiện tombstone GC và compaction an toàn; không phải đúng giờ `gc_grace` |
| **Neo4j** | Property `active=false`/label riêng | `DELETE` / `DETACH DELETE` | Khi truy vấn lọc đúng; hoặc sau commit xóa node/relationship | Các vùng/record có thể được tái sử dụng; file store không chắc thu nhỏ ngay |

Còn một tầng khác là **dung lượng của backup/snapshot**: mỗi hệ có cơ chế lưu bản sao, checkpoint, log và retention riêng. Ngay cả khi database đang chạy đã thu hồi dung lượng, backup cũ vẫn có thể chứa dữ liệu đã xóa.

### 8.1. Một dòng thời gian minh họa

```text
Ngày 0:  Người dùng yêu cầu xóa
         -> source of truth đánh dấu SOFT_DELETED, API ẩn dữ liệu
Ngày 0+: Consumer xóa/invalidate cache, ẩn node/quan hệ khỏi gợi ý
Ngày 1:  Kiểm tra không còn tác vụ ghi dùng ID cũ
Ngày 30: Nếu được phép và hết thời hạn khôi phục -> purge job/TTL delete
Ngày 30+: Engine/replica/compaction/lazy free chạy theo chính sách riêng
Ngày 30..N: Backup/snapshot hết thời hạn giữ riêng theo lịch
```

Đây **không phải SLA mặc định** của bất kỳ hệ nào. Nếu người dùng cần xóa ngay vì yêu cầu riêng, không được áp dụng lịch minh họa 30 ngày một cách máy móc. Việc xóa trong bản backup và ngăn khôi phục từ backup cũ phải được thiết kế bằng chính sách phù hợp.

## 9. Retention, TTL, backup và yêu cầu xóa dữ liệu

Cần tách bốn khái niệm:

- **Retention policy:** dữ liệu được phép/cần giữ bao lâu, từ mốc nào và dưới điều kiện nào.
- **TTL:** cơ chế sản phẩm làm dữ liệu hết hiệu lực hoặc đủ điều kiện xóa sau một khoảng thời gian; thường không xác nhận xóa vật lý ngay.
- **Purge/compaction:** thao tác loại dữ liệu đã hết hiệu lực ra khỏi cấu trúc lưu trữ đang phục vụ.
- **Backup retention:** thời gian các snapshot/bản sao lưu/lịch sử log vẫn được giữ và cách chúng được quản lý khi restore.

Câu hỏi cần trả lời trước khi chọn TTL:

1. TTL tính từ **lúc tạo**, **lúc cập nhật**, **lúc xóa mềm** hay **lúc hết thời gian khôi phục**?
2. Nếu đối tượng có **legal hold** hoặc tranh chấp, cơ chế nào ngăn purge?
3. Nếu backup từ tuần trước được restore, làm sao đảm bảo **không hồi sinh bản ghi đã xóa**?
4. Có dữ liệu dẫn xuất trong cache, search index, graph, activity feed, object storage, analytics hoặc audit log không?
5. Khi người dùng yêu cầu xác nhận đã xóa, ta đang xác nhận **ẩn khỏi sản phẩm**, **xóa ở nguồn chuẩn**, hay **xóa khỏi toàn bộ bản sao**?

Đặc biệt, không tuyên bố một dữ liệu đã được “xóa vĩnh viễn khỏi mọi nơi” chỉ vì lệnh xóa ở database trả thành công. Các bản snapshot/backups thường được quản lý bằng vòng đời riêng; cần quy trình restore kèm replay dấu xóa/sự kiện purge và hạn chế truy cập dữ liệu cũ. Khi có yêu cầu pháp lý về xóa dữ liệu cá nhân, thiết kế phải căn cứ vào chính sách tuân thủ có thẩm quyền, không chỉ thông số driver.

## 10. Tránh “sống lại” sau xóa do cạnh tranh hoặc sự kiện trễ

Có hai cơ chế “sống lại” rất khác nhau:

1. **Ứng dụng ghi đè trạng thái xóa:** request cũ đọc `active=true, version=7`, rồi ghi lại document sau khi một request khác đã xóa mềm ở version=8.
2. **Dữ liệu cũ/replica/read model quay trở lại:** consumer áp dụng sự kiện `UPDATED(version=7)` sau sự kiện `DELETED(version=8)`; Cassandra có rủi ro zombie nếu quản lý tombstone/repair không an toàn; backup cũ được restore mà không áp dụng lại lệnh xóa.

Một quy tắc hữu ích là **version tăng đơn điệu theo thực thể**, sự kiện có `eventId` và mọi projection chỉ áp dụng event phù hợp:

```text
Sự kiện 201: USER_UPDATED   id=u42, version=7
Sự kiện 202: USER_DELETED   id=u42, version=8
Sự kiện 201 được phát lại sau sự kiện 202

Nếu cache đã có version=8, reject event có version=7.
Nếu sự kiện xóa cần chặn tái tạo key, phải giữ deletion watermark
đủ lâu hoặc ở nơi lưu trữ bền vững để không quên version=8.
```

Đơn thuần xóa hẳn key cache ở version=8 rồi không giữ bất kỳ marker nào có thể tạo một **lỗ hổng**: sự kiện cũ version=7 đến sau, consumer thấy key không tồn tại và **tạo lại key**. Giải pháp là giữ **tombstone nghiệp vụ/deletion watermark** với thời gian sống phù hợp, hoặc dựa vào nguồn chuẩn có kiểm tra version trước khi tạo lại. Đây là “tombstone” trong **hệ thống sự kiện**, không phải cấu trúc SSTable của Cassandra.

### 10.1. Xóa an toàn theo trạng thái

Một use case xóa nên có các kết quả rõ ràng:

```text
APPLIED       Chuyển thành công ACTIVE -> SOFT_DELETED
ALREADY_GONE  Đã xóa theo cùng operation/đã không còn active
CONFLICT      Phiên bản hoặc điều kiện nghiệp vụ đã thay đổi
NOT_ALLOWED   Không đủ quyền/đang có legal hold
UNKNOWN       Không nhận đủ thông tin để biết ghi đã thành công chưa
```

Đây là **mô hình kết quả ứng dụng**, không phải mã trả về của mọi driver. Nếu timeout sau khi đã xóa, không nên tự khẳng định `APPLIED` hoặc `CONFLICT`; đọc lại trạng thái theo `operationId` và mức nhất quán phù hợp. Khi hard delete đã diễn ra, truy vấn trả “không thấy bản ghi” cũng không chứng minh mọi bản sao/backup đã bị loại.

## 11. Xóa xuyên MongoDB, Redis, Cassandra và Neo4j

Một hệ thống học tập có thể lưu user chuẩn ở MongoDB, cache profile ở Redis, nhật ký hoạt động ở Cassandra và quan hệ bạn học ở Neo4j. Không có giao dịch ACID chung mặc định cho bốn kho. Cách thiết kế thực tế là:

```mermaid
sequenceDiagram
    participant API as Java API
    participant M as MongoDB nguồn chuẩn
    participant O as Outbox / worker
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j
    API->>M: Soft delete + version + durable delete event
    M-->>API: Xác nhận theo write policy
    O->>M: Đọc sự kiện xóa đã commit
    O->>R: Invalidate / đặt marker version mới
    O->>C: Ẩn/xóa activity theo chính sách retention
    O->>N: Ẩn hoặc purge node/relationships
    O->>M: ACK/checkpoint event sau xử lý phù hợp
```

**Điều kiện của sơ đồ:** sự kiện xóa phải được lưu **bền vững gắn với thay đổi nguồn chuẩn**, ví dụ transactional outbox cùng ranh giới commit được hỗ trợ. Nếu Java ghi trạng thái xóa rồi chết trước khi phát message, downstream có thể không nhận được yêu cầu nếu không có outbox hoặc cơ chế tương đương.

Các consumer cần:

- **Idempotency:** xử lý lại cùng `eventId` mà không sinh lỗi hoặc tác dụng phụ không mong muốn.
- **Ordering/version:** không để sự kiện cũ làm sống lại user sau sự kiện xóa.
- **Retry và checkpoint:** nếu xóa Redis thành công nhưng Neo4j lỗi, phải tiếp tục xử lý Neo4j và không ghi nhận hoàn tất giả.
- **Mốc lưu marker:** deletion watermark không được hết hạn sớm hơn cửa sổ phát lại sự kiện cũ.
- **Quy tắc restore:** khi khôi phục từ backup, tái áp dụng các sự kiện xóa cần thiết trước khi dữ liệu cũ được công khai.
- **Kiểm toán:** ghi kết quả từng đích và lý do chưa purge nhưng tránh log thông tin cá nhân không cần thiết.

Nếu purge diễn ra sau một khoảng thời gian dài, cần cân nhắc giữ một **định danh xóa tối thiểu không chứa dữ liệu nhạy cảm** ở kho phù hợp để chống replay, thay vì giữ toàn bộ hồ sơ đã xóa vô thời hạn. Cửa sổ retention, legal hold và loại dữ liệu cần được xét cùng nhau.

## 12. Dung lượng không giảm: chẩn đoán theo từng lớp

Giả sử hệ thống xóa 2 triệu tài khoản, API không còn trả chúng nhưng ổ đĩa vẫn gần đầy. Cần đặt câu hỏi theo thứ tự:

| Câu hỏi | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| Đã hard delete chưa? | Record chỉ có `active=false` | Kiểm tra purge job/TTL và chính sách giữ |
| Các bản sao đã bắt kịp chưa? | Replica lag, worker backlog | Đồng bộ/replay/checkpoint theo datastore |
| Dữ liệu có tombstone chưa được compaction không? | Tombstone scan cao, SSTable vẫn lớn | Cassandra compaction/repair, gc grace, TTL và partition shape |
| Bộ nhớ đã được free logic nhưng chưa trả OS không? | Redis key giảm, used memory/RSS chênh nhau | Allocator fragmentation, lazy free, memory metrics |
| Engine giữ vùng để tái sử dụng không? | Document/node count giảm, store file không giảm | MongoDB/Neo4j storage reuse và quy trình maintenance |
| Index còn lớn không? | Dung lượng index không theo số record hiện tại | Đánh giá index size, fragmentation và kế hoạch bảo trì |
| Backup/snapshot còn giữ dữ liệu không? | Backup repository vẫn lớn | Chính sách backup retention và quy trình restore |

Một quy trình đo tốt ghi nhận **trước và sau**: số bản ghi active/deleted, số key hoặc node/relationship, dung lượng logical vs allocated, thời gian purge, CPU/I/O, p95/p99 latency và trạng thái replica. Không đặt mục tiêu “thu lại dung lượng ngay” bằng cách chạy compaction nặng trong giờ cao điểm khi vẫn đang phục vụ lưu lượng quan trọng.

## 13. Kiểm thử vòng đời và sự cố

Unit test mock repository không đủ để chứng minh TTL, compaction, failover hoặc độ trễ replica. Cần kiểm thử tích hợp với dữ liệu thật và tình huống lỗi có kiểm soát.

| Trường hợp | Điều cần xác minh |
| --- | --- |
| User bị soft delete | Tất cả đường đọc public, tìm kiếm, export và kiểm tra quyền đều loại/khóa user |
| Request update đồng thời với delete | Version/điều kiện ngăn cập nhật cũ làm `active=true` trở lại |
| Khôi phục trong thời hạn | Có quyền và không bị conflict định danh; user có version mới sau restore |
| MongoDB TTL đã đến hạn | Document cuối cùng được xóa theo cơ chế TTL nhưng không giả định đúng mili-giây |
| MongoDB xóa nhiều record | `count` giảm; đo thêm storage/index size, không suy từ số record ra byte OS |
| Redis `EXPIRE`/`DEL`/`UNLINK` | Key không còn khả dụng theo semantics; memory và RSS có thể giảm ở thời điểm khác |
| Redis consumer nhận event cũ sau delete | Version marker ngăn cache tái tạo user đã xóa |
| Cassandra xóa/hết TTL nhiều row | Truy vấn không trả row hết hiệu lực; tombstone scan và compaction được đo |
| Cassandra một replica vắng mặt lâu | Repair/grace được kiểm soát, không để zombie data |
| Neo4j soft delete user nhiều cạnh | Mọi traversal liên quan lọc node đã xóa; không lộ qua đề xuất |
| Neo4j `DETACH DELETE` trên node fan-out lớn | Đo contention, thời gian thực thi, tài nguyên transaction |
| Worker chết giữa xóa nhiều kho | Outbox replay, idempotency và trạng thái mục tiêu hội tụ |
| Restore từ backup cũ | Các yêu cầu xóa sau thời điểm backup được phát lại trước khi mở đọc công khai |

Khi đo, không dùng một tỷ lệ phần trăm dung lượng giảm làm tiêu chí duy nhất. Cần kiểm tra **ẩn dữ liệu đúng, không bị khôi phục ngoài ý muốn, đủ khả năng đối soát và tuân thủ thời hạn retention**. Xóa có thể làm thay đổi performance: lượng tombstone, index, lock và workload của cleanup đều cần nằm trong capacity plan.

## 14. Bài tập vận dụng: xóa tài khoản sau 30 ngày có thể khôi phục

Nền tảng học tập cần thực hiện quy trình:

1. User `u42` yêu cầu xóa tài khoản; ngay lúc đó không được đăng nhập và không còn xuất hiện trong tìm kiếm hoặc gợi ý.
2. Trong 30 ngày đầu, người có quyền có thể **khôi phục** tài khoản nếu địa chỉ email chưa bị cấp cho người khác.
3. Sau 30 ngày, nếu không có legal hold, hệ thống thực hiện **purge** dữ liệu cá nhân ở MongoDB nguồn chuẩn, Redis cache, Cassandra activity feed và Neo4j graph theo chính sách.
4. Có thể xảy ra mất mạng sau khi MongoDB ghi `deletedAt` nhưng trước khi worker cập nhật Redis.
5. Sau khi xóa thành công, một sự kiện `USER_UPDATED(version=7)` bị phát lại, trong khi sự kiện xóa có `version=8`.
6. Sau 45 ngày, hệ thống phải khôi phục một backup được tạo trước lúc user xóa.

Hãy thiết kế:

- Schema nguồn chuẩn: `active`, `deletedAt`, `purgeAfter`, `version`, `operationId` và trạng thái legal hold.
- API xóa mềm, khôi phục, purge với các kết quả `APPLIED`, `ALREADY_GONE`, `CONFLICT`, `UNKNOWN`.
- MongoDB conditional update và TTL index. Vì sao TTL không phải cơ chế khóa quyền truy cập tức thời?
- Redis nên dùng `DEL` hay `UNLINK` cho cache lớn? Có cần marker phiên bản để chống event cũ tái tạo key?
- Cassandra dùng soft delete hay `DELETE`/TTL cho activity feed? Thời điểm nào tombstone được loại và vì sao `gc_grace_seconds` không phải đồng hồ thu hồi chính xác?
- Neo4j xóa mềm node có đủ chưa nếu truy vấn vẫn duyệt tới node qua relationship? Khi nào cần `DETACH DELETE`?
- Khi restore backup cũ, làm sao áp dụng lại danh sách xóa để không công khai user đã xóa?
- Metric nào chứng minh user không thể truy cập sau ngày 0, dữ liệu được purge theo hạn và bộ nhớ thực sự được tái sử dụng theo tiến trình?

**Gợi ý đối chiếu:** MongoDB là nguồn chuẩn, soft delete bằng update có điều kiện `active=true, version=7`; API kiểm tra quyền theo trạng thái authoritative. Outbox chứa `USER_DELETED(version=8)`; consumer xử lý theo event ID/version, không để bản cập nhật version=7 tạo lại cache/graph. Restore dùng điều kiện version và kiểm tra email uniqueness. Purge sau hạn thực hiện theo policy, không giao phó toàn bộ cho một lệnh TTL; Cassandra giữ tombstone để đồng bộ và chờ điều kiện compaction an toàn; Redis giải phóng key/memory theo semantics lệnh và allocator; Neo4j xóa cả quan hệ nếu đã đến thời điểm hard delete. Backup restore cần **replay các dấu xóa** trước khi phục vụ yêu cầu đọc.

## 15. Checklist trước khi triển khai xóa

1. **Mục đích:** Ẩn, chặn sử dụng, cho phép khôi phục, hay xóa khỏi hệ thống đang chạy và backup?
2. **Trạng thái:** Soft delete được lưu ở đâu, ai có quyền đọc và trường hợp nào được phục hồi?
3. **Điều kiện ghi:** Có dùng version/operation ID để tránh request cũ làm sống lại record không?
4. **Query/index:** Mọi đường đọc public, search và traversal graph có lọc bản đã xóa không?
5. **Khóa định danh:** Email/username có được tái sử dụng? Constraint nào giữ tính đúng đắn?
6. **TTL/retention:** Mốc bắt đầu tính hạn, legal hold, chính sách backup và điều kiện purge là gì?
7. **Replication:** Replica/consumer bị chậm hoặc tạm offline có thể làm hiện lại dữ liệu cũ không?
8. **Thu hồi vật lý:** Cassandra tombstone/compaction, Redis lazy free/allocator, MongoDB/Neo4j store reuse được đo thế nào?
9. **Lỗi:** Timeout sau xóa, worker chết trước ACK, restore backup cũ và event trễ được xử lý ra sao?
10. **Bằng chứng:** Có metric/log kiểm toán về đã ẩn, đã purge, đã đối soát và các ngoại lệ được cho phép không?

## 16. Kết luận

**Xóa mềm**, **đánh dấu xóa** và **thu hồi dung lượng** là ba bước có thể cách nhau rất lâu. Soft delete là một quyết định nghiệp vụ; Cassandra tombstone là dấu thông tin xóa phục vụ storage/replication; TTL và hard delete làm dữ liệu hết hiệu lực hoặc rời khỏi đường đọc; compaction, lazy free hoặc tái sử dụng record mới quyết định khi nào vùng lưu trữ có thể được dùng lại.

Khi xây dựng Java service với MongoDB, Redis, Cassandra và Neo4j, hãy luôn ghi rõ **mốc xóa logic**, **phạm vi dữ liệu phải bị ẩn**, **đường khôi phục hợp lệ**, **thời gian giữ**, **cơ chế dọn vật lý** và **xử lý các bản sao/sự kiện đến trễ**. Một chức năng xóa chỉ hoàn chỉnh khi không còn rò rỉ dữ liệu qua truy vấn, không bị phục hồi ngoài ý muốn và có bằng chứng vận hành cho từng giai đoạn của vòng đời dữ liệu.
