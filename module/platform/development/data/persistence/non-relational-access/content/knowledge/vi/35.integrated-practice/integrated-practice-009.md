# Thiết kế thao tác cập nhật đồng thời không làm mất dữ liệu

## Mục tiêu thực hành

Ứng dụng Java có thể nhận nhiều yêu cầu cùng sửa một bản ghi: hai tab trình duyệt, hai instance dịch vụ, một tác vụ nền và một người dùng đang thao tác. Nếu mỗi bên đọc một bản cũ rồi ghi lại toàn bộ dữ liệu, kết quả của bên trước có thể bị bên sau ghi đè mà không có lỗi nào được báo.

Bài thực hành tổng hợp này thiết kế cập nhật kế hoạch học tập trên một thực thể có nhiều trường liên quan. Ta dùng MongoDB làm ví dụ Java chính, sau đó đối chiếu cách bảo vệ điều kiện cập nhật bằng Redis, Cassandra và Neo4j. Đích đến là một hợp đồng rõ ràng: thao tác nào được áp dụng, thao tác nào bị từ chối, và phải làm gì nếu phản hồi bị mất.

Sau bài học, bạn có thể:

- Nhận diện lost update và tách nó khỏi các vấn đề như ghi trùng hoặc mất dữ liệu sau sự cố.
- Chọn giữa cập nhật nguyên tử theo phép toán, optimistic concurrency và giao dịch có khóa phù hợp.
- Thiết kế version, kết quả xung đột, idempotency key và chính sách retry.
- Bảo vệ bất biến trong một aggregate và nhận ra giới hạn khi bất biến trải qua nhiều thực thể.
- Kiểm chứng bằng các yêu cầu thật sự chạy đồng thời thay vì chỉ thử tuần tự.

## 1. Tình huống: hai người sửa một kế hoạch

Một kế hoạch tuần có dữ liệu:

```json
{
  "planId": "plan-42",
  "tenantId": "tenant-a",
  "title": "Ôn tập Java",
  "targetMinutes": 300,
  "completedMinutes": 120,
  "version": 7
}
```

Bất biến nghiệp vụ:

```text
0 <= completedMinutes <= targetMinutes <= 10080
```

10.080 là số phút của một tuần trong mô hình kế hoạch này. Tiêu đề phải có độ dài hợp lệ và phiên bản phải là số nguyên không âm trong giới hạn kiểu số đã chọn.

Giả sử hai người cùng đọc phiên bản 7:

| Thời điểm | Người A | Người B |
|---|---|---|
| t1 | Đọc completed = 120, title cũ | Đọc completed = 120, title cũ |
| t2 | Thêm tiến độ, muốn completed = 150 | Đổi tiêu đề |
| t3 | Ghi cả bản với completed = 150 | |
| t4 | | Ghi cả bản cũ với tiêu đề mới và completed = 120 |

Tiến độ A vừa ghi biến mất. Cơ sở dữ liệu vẫn có thể đã thực hiện từng lệnh ghi một cách nguyên tử; vấn đề nằm ở khoảng cách giữa lần đọc cũ và lần ghi sau.

Đây là lost update. Nó khác với:

- **Ghi trùng:** cùng yêu cầu tăng tiến độ được áp dụng hai lần sau retry.
- **Mất dữ liệu do sự cố:** ghi đã xác nhận nhưng không còn sau một loại hỏng hóc hoặc failover.
- **Write skew:** các thao tác sửa những thực thể khác nhau nhưng cùng phá một bất biến chung.

Một giải pháp tốt phải nêu rõ nó xử lý vấn đề nào. Version/CAS không tự giải quyết mọi vấn đề trong danh sách này.

## 2. Chốt hợp đồng cập nhật

Ta định nghĩa thao tác sửa toàn bộ trạng thái có liên quan:

```text
UpdatePlan(
    tenantId,
    planId,
    expectedVersion,
    newTitle,
    newTargetMinutes,
    newCompletedMinutes,
    operationId
)
```

Hợp đồng:

1. Chỉ áp dụng nếu thực thể đúng tenant/plan đang có `version = expectedVersion`.
2. Giá trị mới phải thỏa bất biến; kiểm tra này diễn ra trước khi gửi ghi.
3. Nếu áp dụng thành công, mọi trường trong thay đổi được ghi cùng nhau và version tăng đúng một bước.
4. Nếu điều kiện không còn đúng, không thay đổi thực thể và trả kết quả không áp dụng.
5. `operationId` nhận diện một yêu cầu logic trong một cửa sổ đã công bố; version và operationId có vai trò khác nhau.
6. Mọi writer, kể cả script vận hành và tác vụ nền, phải tuân thủ cùng quy tắc version.

Quy tắc thứ sáu thường quyết định tính đúng của thiết kế. Nếu một tác vụ nền cập nhật tiến độ mà không tăng version, người dùng giữ bản cũ vẫn có thể ghi đè thay đổi ấy.

### Version nên được quản lý thế nào?

Version có thể là số tăng dần hoặc một token mới cho mỗi thay đổi. Trong ví dụ chính, ta dùng số nguyên 64 bit:

- Khởi tạo bằng `0L` trong BSON để định dạng nhất quán.
- Mỗi thay đổi được chấp nhận tăng version.
- Không cho client tự đặt version tùy ý; client chỉ gửi version mà mình đã đọc.
- Kiểm tra tràn số trước khi tăng.
- Không xóa rồi tạo lại cùng định danh với version quay về 0 nếu client cũ vẫn có thể gửi cập nhật. Có thể dùng định danh thế hệ mới hoặc không tái sử dụng planId.

Version chỉ có ý nghĩa nếu nó thay đổi cùng trạng thái được bảo vệ. Một cột `updatedAt` có độ phân giải thấp hoặc đồng hồ giữa nhiều máy không thay thế đáng tin cậy cho version.

## 3. Chọn cơ chế theo ý nghĩa thao tác

| Loại yêu cầu | Cơ chế thường phù hợp | Điều phải kiểm tra thêm |
|---|---|---|
| Tăng một giá trị theo delta | Phép tăng nguyên tử tại cơ sở dữ liệu | Bất biến giới hạn, idempotency khi retry |
| Lưu một bản chỉnh sửa dựa trên dữ liệu đã đọc | CAS theo version | Xung đột và cách người dùng hợp nhất thay đổi |
| Kiểm tra rồi sửa nhiều trường phụ thuộc | CAS trên toàn aggregate hoặc khóa trong giao dịch | Tất cả writer có cùng ranh giới bảo vệ |
| Sửa nhiều thực thể có bất biến chung | Giao dịch/điểm điều phối phù hợp hoặc thiết kế lại aggregate | Isolation thực tế, thứ tự khóa, lỗi giữa các hệ thống |

### 3.1. Đừng chuyển phép tăng thành đọc rồi ghi

Đối với thao tác “cộng thêm 10 phút”, ý nghĩa tự nhiên là delta:

```text
completedMinutes := completedMinutes + 10
```

Nếu cơ sở dữ liệu cung cấp phép tăng nguyên tử, hãy để cơ sở dữ liệu thực hiện phép tính. Không đọc `120`, cộng trong Java rồi ghi `130` bằng một lệnh không có điều kiện.

Nhưng phép tăng nguyên tử vẫn có thể vi phạm `completed <= target` nếu không kiểm tra giới hạn cùng thao tác. Cũng có thể cộng hai lần nếu cùng yêu cầu bị gửi lại sau timeout.

### 3.2. Đừng tự động ghi lại bản cũ sau xung đột

Với thao tác “lưu bản chỉnh sửa mà tôi đã thấy”, CAS phù hợp hơn. Nếu version đã khác, ứng dụng cần đọc lại và để người dùng hoặc logic nghiệp vụ quyết định cách hợp nhất.

Một cách xử lý sai là đọc version mới rồi gắn version đó vào nguyên payload cũ để gửi lại. Cách này chỉ biến lost update âm thầm thành lost update sau một vòng retry.

## 4. Ví dụ chính: MongoDB với version và findOneAndUpdate

### 4.1. Mô hình document

Ta lưu các trường liên quan trong cùng một document. `planId` của API được dùng làm `_id` có tính duy nhất toàn collection; `tenantId` là trường phân quyền bắt buộc trong điều kiện ghi.

```javascript
{
  _id: "plan-42",
  tenantId: "tenant-a",
  title: "Ôn tập Java",
  targetMinutes: 300,
  completedMinutes: 120,
  version: NumberLong(7)
}
```

Nếu định danh kế hoạch chỉ duy nhất trong từng tenant, hãy dùng `_id` ghép theo một quy tắc không mơ hồ hoặc một unique index trên cặp tenant/plan tương ứng với schema. Không giả định `_id` chỉ duy nhất trong phạm vi tenant.

Các trường nằm trong cùng document nên việc kiểm tra filter và cập nhật chúng được MongoDB thực hiện nguyên tử ở ranh giới document.

### 4.2. Java cập nhật có điều kiện

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class PlanRepository {
    public record Change(
        String tenantId,
        String planId,
        long expectedVersion,
        String title,
        int targetMinutes,
        int completedMinutes
    ) {}

    public record Result(boolean applied, Document current) {}

    private final MongoCollection<Document> plans;

    public PlanRepository(MongoCollection<Document> plans) {
        this.plans = plans
            .withReadConcern(ReadConcern.MAJORITY)
            .withWriteConcern(WriteConcern.MAJORITY.withJournal(true));
    }

    public Result update(Change change) {
        validate(change);

        Bson filter = and(
            eq("_id", change.planId()),
            eq("tenantId", change.tenantId()),
            eq("version", change.expectedVersion())
        );

        Bson update = combine(
            set("title", change.title()),
            set("targetMinutes", change.targetMinutes()),
            set("completedMinutes", change.completedMinutes()),
            inc("version", 1L)
        );

        Document after = plans.findOneAndUpdate(
            filter,
            update,
            new FindOneAndUpdateOptions()
                .upsert(false)
                .returnDocument(ReturnDocument.AFTER)
        );

        return new Result(after != null, after);
    }

    private static void validate(Change change) {
        if (change.tenantId() == null || change.tenantId().isBlank()
                || change.planId() == null || change.planId().isBlank()) {
            throw new IllegalArgumentException("Missing identity");
        }
        if (change.expectedVersion() < 0
                || change.expectedVersion() == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid version");
        }
        if (change.title() == null || change.title().isBlank()
                || change.title().length() > 160) {
            throw new IllegalArgumentException("Invalid title");
        }
        if (change.completedMinutes() < 0
                || change.completedMinutes() > change.targetMinutes()
                || change.targetMinutes() > 10_080) {
            throw new IllegalArgumentException("Invalid minute bounds");
        }
    }
}
```

Lớp này minh họa CAS, chưa triển khai operationId hoặc biên nhận idempotency. Tầng API phải xác thực quyền của người gọi với tenant/plan trước khi gọi repository. Giới hạn tiêu đề trong ví dụ tính theo đơn vị `String.length()` của Java; nếu sản phẩm giới hạn theo ký tự người dùng nhìn thấy, cần quy tắc đếm khác.

Ý nghĩa của `after == null` là không có document khớp toàn bộ filter tại lúc thao tác được thực hiện. Nguyên nhân có thể là version đã đổi, plan không tồn tại hoặc tenant không khớp. Nếu đọc bổ sung để trả thông báo chi tiết, kết quả đọc ấy là trạng thái ở thời điểm sau; nó không tạo ra một ảnh chụp lịch sử hoàn hảo của lần cập nhật trước.

Không bật upsert cho thao tác sửa theo version: một yêu cầu mang bản cũ không được tự tạo kế hoạch mới.

### 4.3. Điều gì xảy ra khi hai người cùng sửa?

```text
A: filter version = 7 -> khớp -> ghi các trường và version = 8
B: filter version = 7 -> không còn khớp -> không thay đổi document
```

Cơ sở dữ liệu không cho cả hai cùng áp dụng dựa trên một version cũ. B có thể tải bản 8 và xem khác biệt, nhưng việc hợp nhất phải dựa trên ý nghĩa của trường đã sửa.

### 4.4. Write concern không thay thế CAS

`majority` và yêu cầu journal thể hiện mức xác nhận ghi mà ứng dụng yêu cầu trong môi trường hỗ trợ. Cần kiểm chứng cấu hình replica set, journaling và kiểu sự cố mà hệ thống phải chịu.

Một ghi không có điều kiện vẫn có thể làm mất cập nhật dù được nhiều replica xác nhận. Ngược lại, một CAS đúng vẫn cần chính sách độ bền phù hợp nếu kết quả phải tồn tại qua sự cố.

Không công bố bảo đảm tuyệt đối trước mọi hỏng hóc chỉ từ một tùy chọn driver. Ghi lại ranh giới mất dữ liệu chấp nhận được và kiểm thử phục hồi theo topology thật.

## 5. MongoDB: phép tăng nguyên tử có kiểm tra giới hạn

Nếu API nhận một delta dương thay vì một bản thay thế toàn bộ, có thể kiểm tra giới hạn và tăng trong cùng thao tác:

```javascript
// delta phải là số nguyên dương đã được kiểm tra giới hạn.
db.plans.findOneAndUpdate(
  {
    _id: "plan-42",
    tenantId: "tenant-a",
    $expr: {
      $lte: [
        { $add: ["$completedMinutes", delta] },
        "$targetMinutes"
      ]
    }
  },
  {
    $inc: { completedMinutes: delta, version: NumberLong(1) }
  },
  { returnDocument: "after", upsert: false }
)
```

Mọi writer thay đổi target hoặc completed đều phải giữ bất biến và tăng version. Như vậy một bản chỉnh sửa toàn bộ đã đọc trước phép tăng sẽ bị CAS từ chối.

Đây chưa phải thao tác “cộng đúng một lần”. Gửi lại chính yêu cầu `delta = 10` bằng một lần gọi độc lập có thể cộng thêm 10 lần nữa. Cơ chế retryable writes của driver, nếu được bật và hỗ trợ, có phạm vi giao thức riêng; nó không biến mọi lần gửi lại từ trình duyệt hoặc dịch vụ thành cùng một yêu cầu nghiệp vụ.

Nếu nghiệp vụ cần cộng đúng một lần trong cửa sổ retry, thêm operationId và biên nhận như phần sau.

## 6. Redis: so sánh và ghi trong một script

Redis có thể lưu một aggregate nhỏ dưới dạng String JSON. Ta giữ nguyên chuỗi đã đọc và chỉ thay thế nếu chuỗi hiện tại vẫn bằng chuỗi kỳ vọng.

```lua
-- KEYS[1]: khóa kế hoạch
-- ARGV[1]: nguyên JSON đã đọc
-- ARGV[2]: JSON mới đã được Java kiểm tra, version tăng một bước

if #ARGV[1] == 0 or #ARGV[2] == 0
    or #ARGV[1] > 65536 or #ARGV[2] > 65536 then
    return 'INVALID_SIZE'
end

local current = redis.call('GET', KEYS[1])
if not current then
    return 'MISSING'
end

if current ~= ARGV[1] then
    return 'CONFLICT'
end

redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 'UPDATED'
```

Script không cho client khác chen vào giữa kiểm tra và ghi trên node thực thi. Chỉ có một lệnh ghi cuối cùng sau các kiểm tra; đây là lựa chọn chủ động vì Lua không tự rollback những ghi đã thực hiện nếu một lệnh sau đó lỗi.

Các điểm cần giữ đúng:

- Reader giữ nguyên raw JSON để làm điều kiện, không parse rồi serialize lại bản cũ với thứ tự trường khác.
- Payload mới phải chứa version mới và thỏa các bất biến; mọi writer dùng cùng quy tắc.
- Khóa sai kiểu tạo lỗi dữ liệu, không chuyển thành `MISSING`.
- `KEEPTTL` yêu cầu môi trường Redis hỗ trợ và giữ chính sách hạn dùng hiện có. Với dữ liệu kế hoạch cần tồn tại lâu dài, phải có chính sách độ bền và vòng đời tương ứng; không tự cấp một TTL ngắn.
- Trong Redis Cluster, các khóa tham gia cùng script phải đáp ứng quy tắc cùng hash slot. Một script một khóa như trên không tạo giao dịch xuyên nhiều slot.

Nếu muốn dùng `WATCH`/`MULTI`/`EXEC`, thao tác theo dõi và giao dịch phải dùng đúng kết nối; giao dịch bị hủy do thay đổi khóa cần được xử lý như xung đột. Không dùng `GET` rồi `SET` từ Java để thay thế script hoặc giao dịch có điều kiện.

Việc script trả `UPDATED` chứng minh thao tác đã được thực hiện tại node xử lý, không tự chứng minh dữ liệu đã fsync hoặc sẽ tồn tại qua mọi failover. Replication, AOF/RDB và mức xác nhận cần được đánh giá riêng.

## 7. Cassandra: LWT thay cho ghi đè không điều kiện

Với Cassandra, một cập nhật thông thường cùng primary key sử dụng cơ chế phân xử theo timestamp. Nó không tự từ chối một bản chỉnh sửa dựa trên version cũ.

Một bảng cho aggregate có thể là:

```cql
CREATE TABLE learning.plans_by_id (
    tenant_id uuid,
    plan_id uuid,
    title text,
    target_minutes int,
    completed_minutes int,
    version bigint,
    PRIMARY KEY ((tenant_id, plan_id))
);
```

Thao tác CAS:

```cql
UPDATE learning.plans_by_id
SET title = ?,
    target_minutes = ?,
    completed_minutes = ?,
    version = ?
WHERE tenant_id = ? AND plan_id = ?
IF version = ?;
```

Java tính `newVersion = expectedVersion + 1` sau khi kiểm tra tràn và validate trạng thái mới. Điều kiện `IF version = ?` kích hoạt LWT, thay vì dựa vào một lần đọc riêng trước đó.

Ví dụ phần cấu hình statement với API driver tương ứng:

```java
BoundStatement bound = preparedCas.bind(
    newTitle, newTarget, newCompleted, newVersion,
    tenantId, planId, expectedVersion
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet result = session.execute(bound);
boolean applied = result.wasApplied();
```

Ví dụ giả định miền cập nhật có điều kiện được thiết kế cho một datacenter. Với nhiều datacenter và writer ở nhiều nơi, phải chọn serial consistency và consistency của pha ghi phù hợp với bảo đảm cần có; không sao chép `LOCAL_SERIAL` rồi tuyên bố có cùng ngữ nghĩa toàn cầu.

Điều cần tuân thủ:

- Mọi writer của các trường được bảo vệ phải tham gia cùng giao thức LWT/version. Không trộn ghi đè vô điều kiện vào cùng trạng thái rồi kỳ vọng CAS luôn bảo vệ được.
- Kiểm tra `[applied]` hoặc `wasApplied()`; một lệnh không lỗi ở mức giao tiếp chưa đủ chứng minh điều kiện đã áp dụng.
- LWT tốn thêm điều phối và chịu ảnh hưởng contention. Đo độ trễ và tỷ lệ xung đột trước khi dùng cho khóa bị cập nhật liên tục.
- Không dùng counter Cassandra như một cột số nguyên thông thường trong cùng ví dụ rồi thêm `IF version`. Counter có quy tắc và giới hạn riêng; retry cũng cần được phân tích.
- Điều kiện ở đây bảo vệ một aggregate theo primary key, không tạo giao dịch nhất quán cho mọi partition khác của ứng dụng.

Sau timeout, gửi lại cùng CAS có thể nhận `applied = false` vì lần đầu đã thành công và version đã tăng. Không diễn giải mọi kết quả false là bằng chứng thao tác ban đầu chưa từng chạy. Cần token/biên nhận hoặc đối soát nếu API phải trả đúng kết quả của yêu cầu cũ.

## 8. Neo4j: lấy khóa trước khi kiểm tra version

Trong graph, thay đổi thuộc tính node cũng có thể làm mất cập nhật nếu ứng dụng đọc một giá trị rồi ghi lại giá trị tính sẵn từ bản cũ.

Trước tiên cần định danh node không mơ hồ. Với môi trường Neo4j hỗ trợ cú pháp tương ứng:

```cypher
CREATE CONSTRAINT study_plan_key IF NOT EXISTS
FOR (p:StudyPlan)
REQUIRE (p.tenantId, p.planId) IS UNIQUE;
```

Một mẫu cập nhật có điều kiện dùng khóa ghi node trước khi đọc version để quyết định:

```cypher
MATCH (p:StudyPlan {tenantId: $tenantId, planId: $planId})
SET p._cas_lock_ = true
REMOVE p._cas_lock_
WITH p
WHERE p.version = $expectedVersion
SET p.title = $title,
    p.targetMinutes = $targetMinutes,
    p.completedMinutes = $completedMinutes,
    p.version = p.version + 1
RETURN p.planId AS planId,
       p.version AS version,
       p.targetMinutes AS targetMinutes,
       p.completedMinutes AS completedMinutes
```

`_cas_lock_` là thuộc tính kỹ thuật được dành riêng. Mẫu ghi rồi xóa thuộc tính tạm nhằm lấy write lock trên node; khóa được giữ trong giao dịch. Version được kiểm tra sau bước lấy khóa. Trước khi gửi query, Java vẫn validate trạng thái mới và giới hạn version.

Chạy toàn bộ query trong cùng giao dịch ghi và đọc hết kết quả cần thiết trước khi kết thúc giao dịch. Không tách lấy khóa, kiểm tra và cập nhật thành các request đã commit riêng. Nếu không có hàng trả về, thao tác cập nhật nghiệp vụ không áp dụng; cần xử lý thiếu node/xung đột theo hợp đồng.

Không coi một query bất kỳ có dạng `WHERE version = ... SET ...` là tự động tương đương CAS mà chưa hiểu thời điểm đọc thuộc tính và lấy khóa. Với biểu thức phụ thuộc trực tiếp như `SET p.completedMinutes = p.completedMinutes + $delta`, Neo4j có cơ chế khóa cho cập nhật phụ thuộc thuộc tính; nhưng điều đó không tự bảo vệ mọi bất biến đọc từ nhiều node hoặc mọi phép kiểm tra đã diễn ra trước đó.

Managed transaction của driver có thể chạy lại callback khi gặp lỗi có thể retry. Callback không được gửi email, trừ tiền bên ngoài hoặc phát thông báo trực tiếp nếu những tác dụng phụ ấy không chịu được thực hiện lại.

## 9. Idempotency: không áp dụng hai lần cùng một yêu cầu

Version trả lời: “Bản dữ liệu mà tôi dựa vào còn hiện hành không?”

OperationId trả lời: “Yêu cầu logic này đã được xử lý trước đó chưa, và kết quả là gì?”

Hai câu hỏi bổ sung cho nhau. Ví dụ một lần cộng tiến độ có thể thực hiện thành công nhưng phản hồi bị mất; client gửi lại cùng operationId phải nhận được kết quả đã lưu, thay vì cộng lần nữa.

### 9.1. Biên nhận cần chứa gì?

```json
{
  "tenantId": "tenant-a",
  "operationId": "op-81",
  "planId": "plan-42",
  "requestHash": "hash-cua-yeu-cau-chuan-hoa",
  "outcome": "APPLIED",
  "resultVersion": 8,
  "result": {
    "targetMinutes": 300,
    "completedMinutes": 150
  },
  "expiresAt": "thoi-diem-ket-thuc-cua-so-idempotency"
}
```

Hash phải gắn với yêu cầu chuẩn hóa: tenant, tài nguyên, loại thao tác, expectedVersion nếu có và nội dung thay đổi. Cùng operationId nhưng hash khác phải bị từ chối; không trả kết quả của yêu cầu cũ cho một yêu cầu khác.

Việc chuẩn hóa cần một quy tắc xác định, không băm tùy tiện JSON do client gửi với thứ tự trường hoặc cách biểu diễn số thay đổi. Hash phục vụ đối chiếu nội dung, không thay thế xác thực và phân quyền.

### 9.2. Dữ liệu và biên nhận phải được phối hợp

Một mẫu sai:

```text
1. Cộng tiến độ thành công.
2. Tiến trình chết.
3. Chưa ghi biên nhận.
4. Retry thấy không có biên nhận và cộng lại.
```

Với MongoDB trong triển khai hỗ trợ giao dịch, có thể đặt thay đổi kế hoạch và biên nhận trong cùng transaction. Tạo unique index cho cặp định danh biên nhận:

```javascript
db.operation_receipts.createIndex(
  { tenantId: 1, operationId: 1 },
  { unique: true }
)
```

Quy trình khái niệm:

```text
Bắt đầu transaction
    Nếu đã có biên nhận:
        so requestHash
        trả kết quả đã lưu nếu hash đúng
    Nếu chưa có:
        thực hiện cập nhật có điều kiện
        ghi biên nhận với kết quả theo hợp đồng
Commit transaction
```

Các thao tác MongoDB phải dùng cùng client session của transaction. Không có giao dịch chung chỉ vì các lời gọi nằm cạnh nhau trong cùng một phương thức Java.

Nếu hai request cùng operationId chạy đồng thời, unique index và xung đột transaction cần được xử lý đúng: một bên có thể phải hủy rồi đọc biên nhận của bên thắng hoặc retry transaction theo chính sách. Không bắt duplicate-key rồi mặc định thành công mà chưa đối chiếu hash và kết quả.

Nếu commit trả kết quả chưa xác định, dùng cơ chế xử lý transaction/retry commit của driver phù hợp với phiên bản đang dùng và tiếp tục đối chiếu bằng operationId. Không tạo operationId mới chỉ vì chưa nhận được phản hồi.

Transaction callback có thể được gọi nhiều lần. Chỉ thực hiện các thao tác an toàn với cơ chế retry; các tác dụng phụ bên ngoài nên được biểu diễn bằng outbox ghi cùng transaction rồi xử lý ở bước riêng với deduplication thích hợp.

### 9.3. Cách lưu biên nhận ở các mô hình khác

| Kho | Hướng thiết kế có thể xem xét | Giới hạn phải chứng minh |
|---|---|---|
| Redis | Gộp trạng thái và một tập biên nhận có giới hạn trong một giá trị, rồi một lần thay thế có điều kiện; hoặc thiết kế script phù hợp | Kích thước, cùng slot nếu nhiều khóa, không có rollback Lua, persistence và cửa sổ lưu |
| Cassandra | Đưa điều kiện và trạng thái cần điều phối vào ranh giới partition/LWT phù hợp | Không mặc định batch hai partition là giao dịch idempotency có isolation |
| Neo4j | Ghi node/thuộc tính biên nhận trong cùng transaction với thay đổi; ràng buộc duy nhất cho operationId | Khóa, xung đột constraint và retry callback |

Đây là các hướng thiết kế, không phải ba bảo đảm tương đương có thể dùng thay nhau mà không thử nghiệm. Đặc biệt, ghi dữ liệu và receipt bằng hai lệnh rời luôn có khoảng trống nếu tiến trình dừng ở giữa.

### 9.4. Cửa sổ idempotency có giới hạn

Nếu biên nhận chỉ giữ 24 giờ, API không thể hứa trả lại kết quả cũ sau một tháng. Khi nhận yêu cầu quá cửa sổ, cần chính sách rõ: từ chối, chuyển sang đối soát hoặc dùng nguồn lịch sử lâu dài hơn.

TTL hoặc cơ chế xóa biên nhận cũng có hành vi theo từng kho. Không lấy việc một bản ghi receipt còn hiện diện hoặc vừa bị xóa làm định nghĩa duy nhất của thời hạn nghiệp vụ; lưu và kiểm tra deadline nếu hợp đồng đòi hỏi.

Một trường `lastOperationId` trên kế hoạch chỉ nhận diện được thao tác gần nhất. Sau vài lần cập nhật khác, nó không đủ để trả kết quả của một operationId cũ. Tập biên nhận riêng giải quyết bài toán lịch sử trong phạm vi lưu giữ đã chọn.

## 10. Phân loại kết quả và retry

Một API có thể dùng các trạng thái sau:

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| `APPLIED` | Có bằng chứng thao tác áp dụng theo mức xác nhận yêu cầu | Trả version và kết quả mới |
| `REPLAYED` | Tìm thấy biên nhận hợp lệ của cùng yêu cầu | Trả kết quả đã lưu, không ghi lần nữa |
| `NOT_APPLIED` | Điều kiện hiện tại không cho phép áp dụng | Đọc lại/hợp nhất hoặc trả xung đột |
| `INVALID` | Payload hoặc bất biến không hợp lệ | Sửa yêu cầu, không retry nguyên trạng |
| `OUTCOME_UNKNOWN` | Không đủ bằng chứng kết luận do lỗi mạng/commit | Đối chiếu operationId, xử lý trong deadline |

Không chuyển timeout thành `NOT_APPLIED`. Mức xác nhận replication không đạt cũng không đồng nghĩa ghi đã được rollback.

### Khi nào retry được?

Retry lỗi tạm thời với số lần tối đa, tổng deadline và khoảng chờ có jitter. Giữ nguyên operationId và nội dung của yêu cầu logic.

Với xung đột version, chỉ retry sau khi đọc lại và tính lại theo ngữ nghĩa được cho phép. Nếu kết quả tính lại làm thay đổi yêu cầu, cần quy tắc operationId phù hợp; không tái sử dụng một key idempotency với payload/hash khác.

- Một delta có thể tính lại trên trạng thái mới nếu nghiệp vụ cho phép và có chống áp dụng trùng.
- Một lệnh thay tiêu đề có thể hợp nhất nếu xác nhận các trường người dùng quan tâm chưa bị sửa.
- Một yêu cầu thay cả target và completed không nên tự động ghi lại khi chưa giải quyết thay đổi của người khác.

Đặt giới hạn contention: nếu nhiều yêu cầu cùng tranh một version, việc liên tục đọc lại rồi retry có thể tạo bão tải. Sau một số lần, trả xung đột rõ ràng hoặc chuyển sang cách xử lý tuần tự phù hợp với sản phẩm.

## 11. Bất biến nhiều thực thể: CAS một bản ghi chưa đủ

Giả sử mỗi kế hoạch có CAS riêng, nhưng đội nhóm có quy tắc tổng target của mọi kế hoạch không vượt 1.000 phút.

Hai yêu cầu có thể:

```text
A đọc tổng = 900, tăng kế hoạch X thêm 80.
B đọc tổng = 900, tăng kế hoạch Y thêm 80.
A CAS trên X thành công.
B CAS trên Y thành công.
Tổng mới = 1060.
```

Không có lost update trên X hay Y, nhưng bất biến chung bị phá. Cần một điểm điều phối chung, ví dụ một aggregate ngân sách nhóm mà cả hai thao tác phải cập nhật có điều kiện, hoặc cơ chế giao dịch/khóa với isolation phù hợp.

Không giả định mọi transaction đều loại bỏ write skew. Ví dụ một giao dịch sử dụng snapshot cho các bản đọc và chỉ ghi vào các document khác nhau có thể cần thêm một bản ghi guard chung để tạo xung đột mong muốn. Hãy phân tích đúng isolation của kho và luồng thao tác.

Với nhiều node/record cần khóa, chọn thứ tự lấy khóa ổn định để giảm deadlock và có chính sách retry khi hệ thống hủy giao dịch. Với Cassandra, xem lại việc gom aggregate vào một partition điều phối; với Redis Cluster, không vượt qua giới hạn slot bằng một giả định về Lua; với nhiều kho khác nhau, thiết kế quy trình bù trừ/outbox/đối soát theo yêu cầu.

Khóa phân tán có lease cũng không tự giải quyết mọi trường hợp: một tiến trình có thể tạm dừng rồi tiếp tục sau khi lease đã hết. Nếu chọn giải pháp này, tài nguyên đích cần cơ chế từ chối writer cũ như fencing token khi phù hợp. Đừng thêm distributed lock cho một CAS một bản ghi vốn đã đủ.

## 12. Kịch bản thực hành và tiêu chí kiểm chứng

### 12.1. Dàn dựng cạnh tranh thật

Dùng hai kết nối hoặc hai instance Java. Cho cả hai đọc cùng version rồi dùng một barrier/latch để cùng bắt đầu ghi. Nếu chỉ chạy lần lượt, bạn chưa kiểm chứng khoảng tranh chấp gây lost update.

| Kịch bản | Kết quả phải quan sát |
|---|---|
| Hai bản chỉnh sửa cùng expectedVersion | Chính xác một bản áp dụng, bản còn lại không áp dụng |
| 100 bản chỉnh sửa cùng expectedVersion | Không quá một lần chuyển từ version ấy; mọi kết quả được phân loại |
| Tiến độ tăng trước, bản chỉnh sửa cũ đến sau | Bản cũ bị từ chối, tiến độ không quay về giá trị cũ |
| Target giảm dưới completed | Yêu cầu bị từ chối, dữ liệu hiện tại không đổi |
| Trạng thái nghiệp vụ trở lại giá trị trước | Version vẫn mới; client giữ version cũ không được chấp nhận |
| Writer nền sửa dữ liệu | Writer đó cũng tăng/kiểm tra version theo hợp đồng |

### 12.2. Retry và biên nhận

Thử phản hồi bị mất sau khi ghi đã được thực hiện. Gửi lại cùng operationId và cùng requestHash:

- Kết quả cũ được trả lại nếu có biên nhận hợp lệ.
- Thao tác tăng tiến độ không bị áp dụng hai lần.
- Cùng operationId nhưng payload khác bị từ chối.
- Yêu cầu vượt cửa sổ idempotency đi theo chính sách đã công bố.
- Nếu biên nhận không có hoặc lịch sử không đủ, ứng dụng không dựng một kết luận thành công/thất bại không có bằng chứng.

Với 100 thao tác delta hợp lệ, mỗi thao tác có operationId riêng và được cố tình gửi lại nhiều lần, tổng tăng cuối phải bằng tổng delta của các thao tác được áp dụng duy nhất, miễn là không chạm giới hạn target. Chọn dữ liệu ban đầu đủ khoảng trống để kết quả kỳ vọng không bị lẫn với trường hợp từ chối do giới hạn.

### 12.3. Kiểm tra ranh giới giao dịch và sự cố

Thử dừng tiến trình tại các vị trí: trước ghi, sau ghi trước phản hồi, trong lúc commit và sau commit trước khi trả API. Với thiết kế có receipt, xác minh dữ liệu và receipt cùng hiện diện hoặc cùng không hiện diện theo cơ chế giao dịch đã chọn.

Nếu mô hình không hỗ trợ ngữ nghĩa đó trực tiếp, báo cáo phải nêu cách nhận diện và phục hồi trạng thái trung gian. Không chỉ đưa một ca chạy thành công rồi khẳng định không có khoảng trống.

Kiểm thử bất biến nhiều thực thể riêng. Một bộ test CAS đơn bản ghi xanh không chứng minh hệ thống không có write skew.

### 12.4. Theo dõi khi tăng tải

Đo ít nhất tỷ lệ áp dụng, xung đột, retry, replay, kết quả không xác định và thời gian xử lý p95/p99. Theo dõi contention trên khóa nóng, thời gian transaction và deadlock/timeout theo từng kho.

Không dùng planId hoặc operationId làm nhãn metric có số lượng giá trị không giới hạn. Có thể đưa chúng vào log/trace theo chính sách dữ liệu và kiểm soát nội dung nhạy cảm.

## 13. Kết quả cần bàn giao

Bản thực hành cần có:

1. Định nghĩa aggregate, bất biến và các writer tham gia cập nhật.
2. Hợp đồng expectedVersion và operationId, gồm cửa sổ lưu biên nhận.
3. Một triển khai CAS chạy được trên kho đã chọn, có kiểm tra kết quả không áp dụng.
4. Cách xử lý timeout, commit chưa xác định và gửi lại từ nhiều tầng.
5. Dàn dựng cạnh tranh bằng nhiều kết nối và bằng chứng không mất cập nhật.
6. Phân tích độ bền riêng với tính nguyên tử và tính nhất quán của cập nhật.
7. Mô tả ranh giới mà thiết kế không tự bảo vệ, đặc biệt bất biến nhiều thực thể và tác dụng phụ bên ngoài.

Thiết kế đạt yêu cầu khi người đọc trả lời được: điều kiện nào được kiểm tra cùng lần ghi, writer nào có thể làm điều kiện mất hiệu lực, một yêu cầu cũ được nhận diện bằng gì, và ứng dụng dựa vào bằng chứng nào khi mạng không trả lời. Những câu trả lời đó giúp thao tác truy cập NoSQL từ Java giữ được dữ liệu đúng ngay cả khi nhiều bên cùng cập nhật.