# Chuyển đổi một phiên bản dữ liệu và kiểm chứng phục hồi

## Mục tiêu thực hành

Một lần đổi tên trường hoặc đổi đơn vị có thể làm ứng dụng đọc sai dữ liệu dù mọi câu lệnh ghi đều thành công. Rủi ro còn tăng khi phiên bản Java cũ và mới cùng chạy, tác vụ chuyển đổi bị ngắt giữa chừng hoặc bản sao lưu chưa từng được thử phục hồi.

Bài thực hành tổng hợp này chuyển dữ liệu phiên học từ schema v1 sang v2. Ta dùng MongoDB để minh họa converter Java và cập nhật có điều kiện, đồng thời đối chiếu các điểm khác biệt khi dữ liệu nằm trong Redis, Cassandra hoặc Neo4j.

Kết quả cần đạt gồm hai phần độc lập:

- Dữ liệu đã chuyển đổi đúng nghĩa nghiệp vụ và ứng dụng tiếp tục đọc/ghi được.
- Một môi trường tách biệt đã phục hồi từ bản sao lưu và tái dựng được dữ liệu đến mốc mục tiêu đã công bố.

Việc có tệp backup hoặc nhận được thông báo “migration completed” chưa chứng minh cả hai kết quả này.

## 1. Tình huống và hợp đồng dữ liệu

Ứng dụng lưu phiên học với thời điểm bắt đầu và thời lượng. Schema cũ dùng chuỗi thời gian có offset và số giây nguyên; schema mới dùng Unix epoch mili giây và thời lượng mili giây.

### 1.1. Schema v1

```json
{
  "_id": "session-1042",
  "tenantId": "tenant-a",
  "schemaVersion": 1,
  "revision": 7,
  "startedAt": "2026-11-29T10:10:00+07:00",
  "durationSeconds": 90
}
```

Trong MongoDB, ví dụ yêu cầu `revision` được lưu dạng số nguyên 64 bit; cách hiển thị JSON không thể hiện toàn bộ kiểu BSON. `durationSeconds` có thể là Int32 hoặc Int64 nhưng phải là số nguyên trong khoảng 0 đến 86.400.

Chuỗi `startedAt` phải có offset rõ ràng và chỉ biểu diễn thời gian chính xác đến mili giây. Giá trị thiếu offset hoặc có phần nhỏ hơn mili giây không được âm thầm đoán hoặc làm tròn.

### 1.2. Schema v2 trong giai đoạn chuyển tiếp

```json
{
  "_id": "session-1042",
  "tenantId": "tenant-a",
  "schemaVersion": 2,
  "revision": 8,
  "startedAtEpochMs": 1795921800000,
  "durationMillis": 90000,
  "startedAt": "2026-11-29T10:10:00+07:00",
  "durationSeconds": 90
}
```

Các trường cũ được giữ tạm trong giai đoạn mở rộng tương thích. Hai trường mới dùng Int64. Thời điểm epoch trong ví dụ tương ứng cùng một thời điểm với chuỗi có offset, không phải giá trị giờ địa phương được gắn nhầm UTC.

Quy tắc chuyển:

```text
durationMillis = durationSeconds × 1000
startedAtEpochMs = Instant tương ứng với startedAt, tính theo mili giây Unix
```

Việc chuẩn hóa giữ nguyên **thời điểm thực tế**, không nhất thiết giữ cách biểu diễn offset ban đầu. Nếu offset gốc có ý nghĩa nghiệp vụ riêng, phải lưu nó vào một trường riêng thay vì loại bỏ thông tin đó.

### 1.3. Hai loại version có vai trò khác nhau

| Trường | Vai trò |
|---|---|
| `schemaVersion` | Cách diễn giải cấu trúc và đơn vị của dữ liệu |
| `revision` | Phiên bản trạng thái dùng để phát hiện thay đổi đồng thời |

Hai bản ghi cùng schema v1 vẫn có revision khác nhau. Migration không được dùng mỗi điều kiện `schemaVersion = 1` để mặc định rằng không có writer nào sửa các giá trị vừa đọc.

Các định danh và tenant phải giữ nguyên. Chuyển schema không phải lý do tạo lại `_id` hoặc gộp dữ liệu của các tenant.

## 2. Xác định điều kiện thành công và mốc phục hồi

Trước khi viết converter, thống nhất các tiêu chí:

1. Mọi bản ghi hợp lệ trong phạm vi được chọn đều đọc được bằng reader v2.
2. Các giá trị nghiệp vụ trước và sau tương đương theo quy tắc đã công bố.
3. Bản ghi không hợp lệ được phân loại; không điền giá trị mặc định để che lỗi.
4. Không ghi đè thay đổi của ứng dụng đang chạy.
5. Chạy lại tác vụ không nhân đôi dữ liệu hoặc nhân thời lượng thêm một lần nữa.
6. Có thể khôi phục bản sao lưu vào một đích tách biệt và chạy ứng dụng đọc được dữ liệu đó.
7. Biết rõ có phục hồi được các ghi phát sinh sau backup hay không, đến mốc nào và với độ trễ bao nhiêu.

### Ví dụ mục tiêu cho phòng thực hành

- Dữ liệu gồm 10.000 phiên học có định danh ổn định, một phần cố ý sai định dạng.
- Mục tiêu chuyển đổi là các bản ghi hợp lệ; số bản ghi lỗi phải khớp danh sách lý do.
- Giai đoạn diễn tập backup đầu tiên tạm dừng writer để có một mốc `T0` dễ kiểm chứng.
- Sau `T0`, một tập thao tác nghiệp vụ được ghi vào nhật ký bền vững độc lập và được dùng cho bước replay.
- Mục tiêu phục hồi là mốc `T1` cuối tập thao tác này, không chỉ trạng thái ở `T0`.

Đây là cách làm đơn giản cho bài học. Backup online trong production cần cơ chế nhất quán và mốc log tương ứng do công cụ, topology và quy trình triển khai hỗ trợ. Một thời gian trên đồng hồ hoặc thao tác copy tùy ý thư mục dữ liệu không tự tạo ra mốc phục hồi nhất quán.

## 3. Lập bản đồ tương thích trước khi chuyển dữ liệu

Một chiến lược thực tế là **mở rộng, chuyển đổi, rồi thu gọn**.

| Giai đoạn | Reader | Writer | Dữ liệu |
|---|---|---|---|
| Ban đầu | Chỉ v1 | Chỉ v1 | v1 |
| Bản ứng dụng cầu nối | Đọc v1 và v2 | Ghi v2, giữ trường v1 đồng bộ trong cửa sổ rollback | Có thể trộn v1/v2 |
| Chạy migration | Đọc v1 và v2 | Như bản cầu nối | v1 giảm dần |
| Xác minh và theo dõi | Ưu tiên v2, vẫn hỗ trợ v1 theo chính sách | Ghi v2 tương thích | v2, trường cũ còn giữ |
| Thu gọn | Reader tối thiểu được hỗ trợ đọc được v2 | Chỉ ghi hợp đồng v2 chính thức | Có thể bỏ trường v1 |

Phải đưa toàn bộ writer sang hợp đồng cầu nối trước khi chuyển dữ liệu trên diện rộng. Một instance cũ vẫn ghi mỗi trường v1 có thể tạo cặp trường cũ/mới không còn đồng bộ hoặc đưa dữ liệu quay về hình thức cũ.

### 3.1. Chọn rõ nguồn sự thật trong giai đoạn hai định dạng

Khi `schemaVersion = 1`, reader diễn giải theo v1. Khi `schemaVersion = 2`, reader lấy trường v2 làm nguồn sự thật và có thể kiểm tra trường v1 còn giữ có tương đương hay không.

Writer cầu nối cập nhật cả hai biểu diễn trong **cùng một thao tác nguyên tử phù hợp với kho dữ liệu**, đồng thời tăng revision. Không ghi trường mới rồi ghi trường cũ bằng hai request độc lập.

### 3.2. Giới hạn khả năng quay lui

V2 dùng mili giây nên tương lai có thể biểu diễn thời lượng `1501 ms`. V1 với số giây nguyên không biểu diễn chính xác giá trị này.

Trong cửa sổ rollback cần tương thích v1, bài thực hành chỉ chấp nhận `durationMillis` chia hết cho 1.000. Khi cho phép dữ liệu có độ chính xác mới, khả năng downgrade không còn mặc định đúng. Không chia nguyên rồi bỏ phần dư để tuyên bố phục hồi nguyên vẹn.

Bản ứng dụng được chọn để rollback là một bản cầu nối đã kiểm chứng đọc được v2. Không mặc định rằng triển khai lại một binary rất cũ chỉ hiểu v1 sẽ chạy đúng với dữ liệu sau migration.

## 4. Kiểm kê dữ liệu và chạy dry-run

Dry-run đọc và tính kết quả dự kiến nhưng không ghi thay đổi. Mỗi bản ghi phải thuộc một nhóm:

| Nhóm | Ý nghĩa |
|---|---|
| `V1_CONVERTIBLE` | Đủ trường, đúng kiểu và chuyển đổi không mất nghĩa |
| `V1_INVALID` | Sai kiểu, thiếu offset, ngoài giới hạn hoặc có nguy cơ mất độ chính xác |
| `V2_VALID` | Đã ở schema mới và qua kiểm tra dữ liệu |
| `V2_INVALID` | Gắn nhãn v2 nhưng nội dung không đúng hợp đồng |
| `UNSUPPORTED_SCHEMA` | Thiếu hoặc có schemaVersion chưa được quy định |

Không mặc định bản ghi thiếu `schemaVersion` là v1 nếu hợp đồng lịch sử chưa nói như vậy. Việc suy đoán có thể biến một dạng dữ liệu khác thành dữ liệu sai nhưng có vẻ hợp lệ.

Ghi nhận theo tenant, khoảng định danh và lý do lỗi. Báo cáo cần đủ để sửa hoặc cách ly bản ghi lỗi mà không log toàn bộ dữ liệu nhạy cảm.

Nếu kiểm kê trong lúc dữ liệu vẫn thay đổi, tổng đếm không phải một snapshot ổn định. Với phòng thực hành, có thể lấy số liệu ở mốc tạm dừng writer; trong production cần cơ chế mốc/đối soát hoặc chấp nhận số liệu quan sát có tính thời điểm.

### Bộ dữ liệu biên nên chuẩn bị

- Thời lượng bằng 0, bằng giới hạn và vượt giới hạn.
- Số giây lưu bằng Int32, Int64, chuỗi hoặc số thực.
- Timestamp có `Z`, offset dương/âm, thiếu offset và có phần nhỏ hơn mili giây.
- Bản ghi đã v2, v2 lỗi và schema chưa hỗ trợ.
- Bản ghi bị writer thay đổi sau khi migration đọc nhưng trước khi ghi.

## 5. Converter Java thuần và có kiểm tra

Tách hàm chuyển đổi khỏi việc ghi cơ sở dữ liệu giúp dễ hiểu và kiểm chứng. Hàm dưới đây không truy cập MongoDB, không lấy thời gian hiện tại và không tự sinh định danh.

```java
import org.bson.Document;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;

public final class SessionConverter {
    private static final Instant MIN_TIME = Instant.parse("1970-01-01T00:00:00Z");
    private static final Instant MAX_TIME = Instant.parse("2101-01-01T00:00:00Z");

    public record V2(long startedAtEpochMs, long durationMillis) {}

    public static V2 fromV1(Document source) {
        Object rawSeconds = source.get("durationSeconds");
        if (!(rawSeconds instanceof Integer || rawSeconds instanceof Long)) {
            throw new IllegalArgumentException("DURATION_NOT_INTEGER");
        }

        long seconds = ((Number) rawSeconds).longValue();
        if (seconds < 0 || seconds > 86_400) {
            throw new IllegalArgumentException("DURATION_OUT_OF_RANGE");
        }

        Object rawStartedAt = source.get("startedAt");
        if (!(rawStartedAt instanceof String text)) {
            throw new IllegalArgumentException("START_TIME_NOT_STRING");
        }

        Instant instant;
        try {
            instant = OffsetDateTime.parse(text).toInstant();
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("START_TIME_INVALID_OFFSET", ex);
        }

        if (instant.isBefore(MIN_TIME) || !instant.isBefore(MAX_TIME)) {
            throw new IllegalArgumentException("START_TIME_OUT_OF_RANGE");
        }
        if (!instant.equals(instant.truncatedTo(ChronoUnit.MILLIS))) {
            throw new IllegalArgumentException("START_TIME_PRECISION_LOSS");
        }

        return new V2(
            instant.toEpochMilli(),
            Math.multiplyExact(seconds, 1_000L)
        );
    }
}
```

Khoảng thời gian 1970–2100 là quy tắc cụ thể của bộ dữ liệu thực hành, không phải giới hạn tổng quát của Java hoặc MongoDB. Nếu dữ liệu thực tế cần ngoài khoảng đó, phải điều chỉnh hợp đồng và phép kiểm tra trước khi chạy.

`Math.multiplyExact` làm rõ rằng tràn số là lỗi, không phải một kết quả âm được chấp nhận. Không gọi `Number.longValue()` trên mọi kiểu số rồi mặc định rằng phần thập phân đã được giữ nguyên.

Kết quả converter phải xác định: cùng đầu vào hợp lệ luôn cho cùng kết quả. Dấu thời gian chạy migration hoặc định danh lần chạy, nếu cần, là metadata vận hành riêng và không được dùng làm giá trị nghiệp vụ thay thế.

## 6. Ghi chuyển đổi bằng điều kiện schema và revision

Giả sử migration đã đọc một document v1 ở revision 7. Trong lúc Java tính kết quả, người dùng có thể sửa phiên học thành revision 8. Nếu migration ghi các giá trị tính từ revision 7 mà không kiểm tra, thay đổi của người dùng có thể bị mất.

Phần ghi MongoDB cần kiểm tra cả schema và revision:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class SessionMigrator {
    private final MongoCollection<Document> sessions;

    public SessionMigrator(MongoCollection<Document> sessions) {
        this.sessions = sessions;
    }

    public boolean convertOne(Document source) {
        if (!Integer.valueOf(1).equals(source.get("schemaVersion"))) {
            throw new IllegalArgumentException("Expected schema v1");
        }
        if (!(source.get("revision") instanceof Long revision)
                || revision < 0 || revision == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid revision");
        }
        if (!(source.get("_id") instanceof String id)
                || !(source.get("tenantId") instanceof String tenantId)) {
            throw new IllegalArgumentException("Invalid identity");
        }

        SessionConverter.V2 converted = SessionConverter.fromV1(source);

        UpdateResult result = sessions.updateOne(
            and(
                eq("_id", id),
                eq("tenantId", tenantId),
                eq("schemaVersion", 1),
                eq("revision", revision)
            ),
            combine(
                set("startedAtEpochMs", converted.startedAtEpochMs()),
                set("durationMillis", converted.durationMillis()),
                set("schemaVersion", 2),
                inc("revision", 1L)
            ),
            new UpdateOptions().upsert(false)
        );

        return result.getMatchedCount() == 1;
    }
}
```

Collection phải dùng write concern có xác nhận và phù hợp với mục tiêu độ bền của migration. Không dùng ghi không xác nhận rồi coi việc request được gửi đi là bản ghi đã chuyển thành công.

Giá trị `false` ở đây nghĩa là điều kiện không còn khớp; cần đọc lại:

- Nếu đã v2, kiểm tra hợp lệ rồi xếp vào nhóm đã chuyển.
- Nếu vẫn v1 nhưng revision mới, tính lại từ dữ liệu mới và thử trong giới hạn.
- Nếu đã xóa, xử lý theo hợp đồng xóa của ứng dụng.
- Nếu dữ liệu không hợp lệ, ghi nhận lý do thay vì ghi đè bằng bản cũ.

Ví dụ giữ các trường cũ trong giai đoạn mở rộng; không `replaceOne` toàn document vì thao tác đó có thể vô tình làm mất các trường không thuộc converter.

### Tính lặp an toàn của migration

Tác vụ chỉ chuyển bản ghi đang v1. Khi chạy lại, bản ghi đã v2 được đưa qua validator v2 rồi bỏ qua, không lấy `durationMillis` nhân thêm 1.000.

Không chỉ kiểm tra nhãn schema rồi bỏ qua hoàn toàn: một bản ghi v2 vẫn có thể chứa sai kiểu hoặc giá trị ngoài giới hạn. Trong giai đoạn còn giữ cả hai biểu diễn, đối chiếu chúng để phát hiện writer không đồng bộ.

## 7. Chia lô, checkpoint và kiểm soát tải

Không nạp toàn bộ collection vào bộ nhớ. Với bộ dữ liệu có `_id` là chuỗi cùng kiểu và bất biến, có thể quét theo khóa:

```text
lastId = checkpoint của lần chạy hoặc giá trị khởi đầu

Lặp:
    đọc tối đa 100 bản ghi có _id > lastId theo thứ tự _id tăng dần
    với từng bản ghi:
        phân loại schema và kiểm tra dữ liệu
        nếu v1 hợp lệ: thử chuyển bằng schema + revision
        ghi nhận kết quả áp dụng / xung đột / lỗi dữ liệu
    chờ các ghi trong lô có kết quả xác nhận
    lưu checkpoint và thống kê lô
    điều chỉnh tốc độ nếu độ trễ hoặc tải cụm tăng
```

Không dùng một chuỗi cursor so sánh tùy ý nếu `_id` có nhiều kiểu BSON hoặc thứ tự không tương ứng với cách chia phạm vi của bạn. Với ObjectId, dùng giá trị ObjectId làm mốc thay vì chuyển sang chuỗi rồi tự so sánh.

### 7.1. Checkpoint không thay thế đối soát

Nếu tiến trình dừng sau khi ghi nhưng trước khi lưu checkpoint, lô có thể được đọc lại. Điều kiện schema và validator làm lần chạy lại an toàn.

Nếu một bản ghi có xung đột nhưng checkpoint đã đi qua `_id` của nó, cần danh sách xử lý lại hoặc vòng quét cuối tìm v1 còn sót. Không tuyên bố hoàn tất chỉ vì cursor đã tới cuối collection.

Sau khi mọi writer không còn tạo v1, tập v1 trở thành tập cần thu hẹp. Vòng đối soát cuối phải phân biệt:

- V1 hợp lệ còn chưa chuyển.
- V1 lỗi đã có quyết định xử lý.
- V2 hợp lệ.
- V2 lỗi hoặc schema ngoài phạm vi.

Một checkpoint chỉ ghi “đã đọc đến đây” không chứng minh “mọi bản ghi trước đây đều thành công”.

### 7.2. Giới hạn vận hành

Bắt đầu bằng lô nhỏ và concurrency thấp, rồi tăng theo kết quả đo. Theo dõi độ trễ API, replication lag theo môi trường, lỗi ghi, tốc độ chuyển và tỷ lệ xung đột.

Đặt điều kiện tạm dừng cụ thể cho bài thực hành, chẳng hạn khi lỗi dữ liệu vượt ngưỡng dự kiến hoặc độ trễ ứng dụng vượt ngân sách trong một khoảng liên tục. Ngưỡng phải được chọn từ yêu cầu của hệ thống; không có con số dùng chung cho mọi cụm.

Tạm dừng migration không nhất thiết phải dừng ứng dụng cầu nối. Sự tương thích giữa v1/v2 giúp ứng dụng tiếp tục hoạt động trong khi nhóm vận hành điều tra.

## 8. Chứng minh dữ liệu sau chuyển có cùng ý nghĩa

### 8.1. Đếm bản ghi chỉ là lớp đầu

Số lượng trước và sau bằng nhau vẫn có thể che các lỗi:

- Nhân nhầm với 1.000 hai lần.
- Dịch thời điểm thêm bảy giờ do xử lý timezone sai.
- Chuyển dữ liệu của tenant này sang tenant khác.
- Mất một bản ghi và nhân đôi một bản ghi khác.
- Gắn schema v2 nhưng để trường mới rỗng hoặc sai kiểu.

Vì vậy cần đối chiếu theo định danh và giá trị chuẩn hóa.

### 8.2. Dấu vân tay ngữ nghĩa

Một biểu diễn chuẩn cho mỗi phiên học có thể là:

```text
(tenantId, sessionId, startedAtEpochMs, durationMillis)
```

Từ v1, converter tạo bộ giá trị này. Từ v2, validator đọc cùng bộ giá trị. Hai bên phải bằng nhau cho bản ghi không có thay đổi nghiệp vụ xen vào.

Nếu dùng hash:

1. Quy định thứ tự trường, kiểu số, encoding và cách phân cách không mơ hồ.
2. Băm biểu diễn chuẩn bằng một hàm hash phù hợp.
3. So sánh theo từng ID hoặc theo các phạm vi có thể truy nguyên.
4. Khi lệch, đọc và so sánh giá trị thật để chẩn đoán.

Không băm raw JSON rồi yêu cầu hash bằng nhau vì tên trường, thứ tự và đơn vị đã thay đổi có chủ ý. Không dùng phép cộng hash đơn giản làm bằng chứng duy nhất rằng không có bản ghi mất hoặc trùng.

`revision` thường thay đổi do migration nên không đưa vào phép so sánh ngữ nghĩa nghiệp vụ nếu mục tiêu là chứng minh thời điểm/thời lượng được giữ. Thay vào đó, kiểm tra revision tăng theo hợp đồng riêng.

### 8.3. Đối chiếu khi có writer đồng thời

Nếu một bản ghi thay đổi hợp lệ giữa hai lần đọc, giá trị mới có thể khác baseline mà không phải lỗi migration. Cần đối chiếu tại cùng mốc hoặc gắn baseline với revision và kiểm tra lịch sử thao tác.

Trong phòng thực hành, có thể tạm dừng writer tại mốc xác minh để có tập kỳ vọng rõ ràng. Với production, cần cơ chế snapshot/log hoặc phương pháp đối soát biết đến các thay đổi phát sinh; không gán mọi sai khác cho converter.

### 8.4. Kiểm thử qua API thật

Ngoài kiểm tra trường dữ liệu, chạy reader của ứng dụng:

- Đọc theo ID ở trạng thái v1 và v2.
- Tính tổng thời lượng theo cùng một quy tắc.
- Hiển thị thời điểm trong timezone người dùng mà không dịch sai Instant.
- Sửa một bản ghi trong lúc migration chạy và kiểm tra không mất thay đổi.

Reader fallback theo schema khá trực tiếp khi đọc một document theo ID. Truy vấn khoảng thời gian khó hơn: chỉ lọc `startedAtEpochMs` sẽ bỏ qua bản ghi còn v1. Cần truy vấn chuyển tiếp phù hợp hoặc chỉ kích hoạt endpoint mới sau khi đủ dữ liệu đã chuyển.

Nếu truy vấn mới cần index như `(tenantId, startedAtEpochMs, _id)`, lập kế hoạch tạo index, đo tải và kiểm tra query plan. Chuyển schema đúng không tự bảo đảm truy vấn mới có độ trễ chấp nhận được.

## 9. Chuẩn bị backup có thể phục hồi

Backup cần đi cùng thông tin phục hồi, không chỉ tên tệp:

| Thông tin | Mục đích |
|---|---|
| Định danh backup và mốc nhất quán | Xác định đúng trạng thái được bảo vệ |
| Phạm vi namespace/tenant | Biết dữ liệu nào có hoặc không có trong bản sao |
| Phiên bản công cụ, server và định dạng | Kiểm tra khả năng restore vào môi trường đích |
| Schema, index, constraint, cấu hình cần thiết | Khôi phục khả năng đọc/ghi và tính duy nhất |
| Checksum và kích thước artifact | Phát hiện truyền thiếu hoặc hỏng tệp |
| Khóa giải mã và quyền truy cập theo quy trình | Bảo đảm bản sao không trở thành dữ liệu không thể đọc |
| Mốc log/replay tương ứng | Tái dựng các thay đổi sau backup mà không có khoảng trống |
| Quy trình đã được thử và thời gian phục hồi | Đánh giá khả năng đáp ứng mục tiêu RTO |

Checksum đúng chỉ chứng minh artifact khớp với checksum đã ghi nhận. Nó không chứng minh dữ liệu bên trong đúng nghĩa hoặc backup có thể restore bằng công cụ đích.

Với MongoDB, có thể dùng cơ chế backup vật lý hoặc logic phù hợp với topology và yêu cầu nhất quán. Nếu chọn công cụ dump/restore, phải kiểm tra cách lấy mốc nhất quán khi writer chạy, phạm vi metadata được sao lưu và khả năng replay. Một dump được tạo trong lúc ghi liên tục không tự có snapshot xuyên mọi dữ liệu chỉ vì lệnh kết thúc với mã thành công.

Không dùng thao tác copy tùy ý các file dữ liệu đang mở để thay cho quy trình backup được hỗ trợ. Không gộp thử restore và migration lên nguồn production chỉ để tiết kiệm một môi trường.

## 10. Diễn tập phục hồi từ T0 đến T1

### 10.1. Phân biệt ba hành động

| Hành động | Ý nghĩa | Không tự giải quyết |
|---|---|---|
| Rollback ứng dụng | Chạy lại một bản ứng dụng tương thích đã chọn | Không khôi phục dữ liệu đã ghi sai |
| Downgrade dữ liệu | Chuyển v2 về biểu diễn v1 khi còn đảo được chính xác | Không khôi phục các thông tin đã mất hoặc ghi sau backup |
| Restore và replay | Khôi phục bản sao rồi áp dụng thay đổi đến mốc mục tiêu | Cần backup và log đủ, đúng thứ tự/ngữ nghĩa |

Một phép chuyển `seconds -> millis` có thể đảo chính xác với dữ liệu chuyển từ v1. Nhưng sau khi v2 nhận `1501 ms`, phép đảo về giây nguyên không còn không mất dữ liệu. Vì vậy kiểm chứng khả năng phục hồi không được chỉ dựa vào một hàm chia ngược.

### 10.2. Chọn nguồn replay đủ tin cậy

Bài thực hành sử dụng một nguồn sự kiện/thao tác bền vững với định danh ổn định và quy tắc commit/ack rõ ràng. Nó không phải access log chỉ ghi “đã nhận request”.

Nguồn replay cần cho biết thao tác nào thuộc phạm vi đã cam kết, nội dung đủ để dựng lại trạng thái và thứ tự cần thiết theo từng thực thể. Nếu source là log authoritative còn Cassandra/MongoDB là projection, phải làm rõ điều đó trong kiến trúc. Nếu source chỉ là nhật ký phụ của một cơ sở dữ liệu chính, cần cơ chế bảo đảm không có khoảng trống giữa ghi dữ liệu và ghi log.

Một lựa chọn production có thể dựa trên log/CDC hoặc outbox, nhưng phải giữ được vị trí đọc, thời hạn log và nội dung đúng. Ví dụ việc đọc một full document ở thời điểm muộn hơn không mặc định tạo lại đúng trạng thái lịch sử của từng thay đổi trước đó.

### 10.3. Các bước diễn tập

1. **Tạo mốc T0.** Trong phòng thực hành, dừng nhận ghi trong thời gian đã công bố, chờ các ghi đang chạy hoàn tất, ghi baseline và mốc log, rồi tạo backup nhất quán. Xác nhận khoảng bao phủ của log bắt đầu sau mốc này.
2. **Chạy chuyển đổi.** Đưa ứng dụng cầu nối vào hoạt động; migration chuyển dữ liệu hợp lệ bằng điều kiện schema/revision. Ghi kết quả và bản ghi lỗi.
3. **Tạo dữ liệu sau T0.** Chạy một tập thao tác đã định danh, gồm tạo mới, sửa và xóa nếu miền nghiệp vụ hỗ trợ. Nguồn replay giữ được các thao tác đã cam kết đến mốc T1.
4. **Chốt kỳ vọng T1.** Ghi lại tập định danh, dấu vân tay ngữ nghĩa và các kết quả API tại mốc đối chiếu. Nếu cần, tạm dừng writer của phòng thực hành để tập này ổn định.
5. **Restore vào đích tách biệt.** Khôi phục backup T0 vào namespace/cụm thử nghiệm. Chặn các tác dụng phụ ra ngoài và dùng cấu hình đích riêng.
6. **Kiểm tra trạng thái T0.** Đối chiếu baseline, schema, index/constraint và khả năng đọc bằng ứng dụng tương thích.
7. **Chuyển dữ liệu phục hồi sang v2.** Dùng converter đã kiểm chứng trên bản restore, xử lý cùng quy tắc lỗi và tương thích.
8. **Replay đến T1.** Áp dụng nguồn thay đổi sau T0 qua logic tương thích, giữ operation ID/event ID và cơ chế chống áp dụng trùng. Không gửi lại email hoặc gọi dịch vụ thanh toán khi tái dựng dữ liệu.
9. **Đối chiếu trạng thái cuối.** So sánh ngữ nghĩa, ID, bản ghi xóa và kết quả API với tập kỳ vọng T1. Sai khác phải được giải thích bằng bằng chứng.
10. **Ghi thời gian và giới hạn.** Tổng hợp thời gian cấp môi trường, restore, chuyển đổi, replay và xác minh. Đó mới là số liệu cho thời gian phục hồi của quy trình đã thử.

```mermaid
flowchart LR
    A[Backup nhất quán T0] --> B[Restore ở đích tách biệt]
    B --> C[Kiểm tra baseline T0]
    C --> D[Chuyển schema bằng converter]
    D --> E[Replay thay đổi sau T0]
    E --> F[Đối chiếu ngữ nghĩa tại T1]
    G[Log bền vững và mốc replay] --> E
```

Không bỏ qua thao tác xóa trong replay. Một quy trình chỉ phát lại insert/update có thể làm bản ghi đã xóa xuất hiện trở lại sau restore.

### 10.4. Khi không có log sau backup

Nếu chỉ có backup T0, phạm vi phục hồi là trạng thái T0 theo khả năng của backup đó. Các ghi hợp lệ sau T0 không tự trở lại. Không gọi việc restore sạch lỗi là “không mất dữ liệu” khi đã bỏ toàn bộ thay đổi sau mốc sao lưu.

Trong tình huống thật, có thể chọn sửa tiến thay vì restore toàn bộ, hoặc phục hồi sang một đích để trích xuất phần dữ liệu cần sửa. Quyết định phụ thuộc bản chất lỗi, độ phủ backup/log và khả năng đối chiếu; không tự đè dữ liệu hiện tại bằng bản cũ khi chưa phân tích phần ghi hợp lệ sẽ mất.

## 11. Đối chiếu với Redis, Cassandra và Neo4j

Cùng một converter nghiệp vụ có thể dùng lại, nhưng cơ chế đọc/ghi và phục hồi khác nhau.

| Kho | Chuyển dữ liệu an toàn | Những gì phải kiểm chứng khi phục hồi |
|---|---|---|
| MongoDB | Cập nhật document theo schema và revision; transaction khi cần ranh giới nhiều document | Tính nhất quán backup, BSON types, index/validator và mốc replay |
| Redis | Đọc theo lô bằng cơ chế duyệt phù hợp, thay thế có điều kiện bằng Lua hoặc WATCH; giữ chính sách TTL | RDB/AOF, hạn dùng tuyệt đối/tương đối, các khóa đã hết hạn và giới hạn replication |
| Cassandra | Bảng phục vụ truy vấn mới hoặc thêm cột theo chiến lược tương thích; điều phối writer và backfill theo partition | Schema, snapshot/phạm vi node, metadata timestamp/TTL, log phù hợp và tính đầy đủ của replica |
| Neo4j | Chuyển thuộc tính/quan hệ theo lô giao dịch, có định danh và điều kiện tránh đè writer | Công cụ backup/restore được hỗ trợ cho phiên bản/edition/topology, constraint/index và toàn vẹn quan hệ |

### 11.1. Redis: chú ý TTL và quét lặp

Duyệt namespace trong lúc ghi không phải một snapshot hoàn hảo. Quy trình phải chịu được khóa được thấy lại hoặc thay đổi trong thời gian quét; điều kiện revision/token và vòng đối soát cuối vẫn cần thiết.

Nếu cập nhật bằng `SET`, phải giữ TTL theo chính sách, không vô tình biến khóa có hạn thành khóa vĩnh viễn. Sau restore, một khóa có thời điểm hết hạn đã qua có thể không còn là dữ liệu sống. Vì vậy phép so số lượng cần biết dữ liệu nào đáng lẽ đã hết hạn tại thời điểm đối chiếu.

Nếu Redis chỉ là cache có thể tái dựng, ưu tiên đánh giá dựng lại từ nguồn sự thật thay vì coi snapshot cache là cơ chế phục hồi duy nhất của nghiệp vụ.

### 11.2. Cassandra: đổi mẫu truy cập thường cần bảng mới

Đổi kiểu cột hoặc partition key không chỉ là thay tên trường trong JSON. Nếu schema v2 thay đổi mẫu đọc và phân vùng, có thể cần bảng mới, backfill có giới hạn, dual-write hoặc nguồn sự kiện để bù phần thay đổi phát sinh.

Snapshot của các node và khả năng replay phải được tổ chức thành một quy trình có phạm vi nhất quán phù hợp. Không mặc định một snapshot trên một node là backup đầy đủ của mọi dữ liệu ứng dụng.

Khi export/import, cần kiểm tra cách giữ timestamp và TTL. Một importer ghi lại dữ liệu như ghi mới có thể làm thay đổi thời điểm hết hạn hoặc cách phân xử với dữ liệu khác. Dữ liệu đã hết TTL lúc restore cần được đánh giá theo hợp đồng lưu giữ, không chỉ so số hàng.

### 11.3. Neo4j: kiểm tra cả cấu trúc đồ thị

Đổi một thuộc tính là trường hợp đơn giản. Nếu chuyển thuộc tính thành node/relationship, cần kiểm tra số lượng, định danh, hướng quan hệ và các quan hệ bị thiếu/trùng. Đếm node bằng nhau không đủ.

Dùng quy trình backup/restore được hỗ trợ cho môi trường cụ thể. Một bản export nghiệp vụ có thể không chứa đầy đủ schema hoặc thông tin vận hành cần thiết để thay thế một backup hệ thống.

## 12. Điều kiện thu gọn và kết thúc cửa sổ rollback

Chỉ bỏ các trường v1 khi đã có đủ bằng chứng:

- Reader và writer đang được hỗ trợ đều hiểu v2.
- Không còn writer cũ; các hàng lỗi đã có quyết định xử lý.
- Chạy lại migration không phát sinh thay đổi nghiệp vụ ngoài dự kiến.
- Truy vấn v2 có index/mô hình truy cập phù hợp và đạt ngân sách độ trễ.
- Diễn tập restore/replay đã đạt mốc mục tiêu hoặc giới hạn thiếu hụt đã được chấp nhận rõ ràng.
- Đã kết thúc cửa sổ cần giữ biểu diễn cũ.

Trước khi dọn trường cũ, triển khai writer không còn tạo lại chúng. Việc dọn cũng phải tránh ghi đè cập nhật đồng thời và có quan sát tiến độ.

Nếu v2 chính thức vẫn coi các trường v1 là dữ liệu phụ tùy chọn, việc xóa chúng có thể giữ nguyên `schemaVersion = 2`. Nếu thay đổi làm reader v2 cũ không còn đọc được, cần một hợp đồng/phiên bản mới phù hợp. Không chọn số version chỉ dựa vào cảm giác thay đổi lớn hay nhỏ.

## 13. Các ca kiểm chứng bắt buộc

| Kịch bản | Kết quả cần đạt |
|---|---|
| Chuyển một bản v1 hợp lệ | Giữ ID/tenant, cùng Instant, thời lượng đổi đúng đơn vị |
| Chạy converter lặp | Cùng kết quả cho cùng đầu vào |
| Chạy migration hai lần | Lần sau không nhân đơn vị thêm hoặc tăng revision của bản đã hợp lệ |
| Timestamp thiếu offset | Bị phân loại lỗi, không tự gắn timezone máy |
| Có độ chính xác nhỏ hơn mili giây | Bị từ chối hoặc theo chính sách đã khai báo, không mất dữ liệu âm thầm |
| Writer sửa giữa đọc và ghi | CAS không ghi đè bản mới; đọc lại và phân loại |
| Dừng giữa lô | Resume/checkpoint và vòng đối soát không bỏ sót bản ghi |
| V2 có nhãn đúng nhưng trường sai | Validator phát hiện, không bỏ qua |
| Restore backup thiếu/hỏng | Không được công bố phục hồi thành công |
| Replay trùng một sự kiện | Không nhân đôi tác động nghiệp vụ |
| Replay có xóa | Bản ghi đã xóa không xuất hiện lại ở trạng thái cuối |
| Không đủ log đến T1 | Báo đúng mốc đạt được và phần thiếu |
| V2 phát sinh 1501 ms | Không downgrade sang giây nguyên mà tuyên bố giữ nguyên |

Báo cáo nên phân biệt ba cột: giá trị kỳ vọng, giá trị đo được và bằng chứng. Không điền “PASS” cho một bước chưa chạy chỉ vì thiết kế có vẻ hợp lý.

## 14. Hồ sơ bàn giao

Một bài thực hành hoàn chỉnh cần bàn giao:

1. Hợp đồng v1/v2 và bản đồ tương thích reader/writer.
2. Converter xác định, bộ dữ liệu biên và báo cáo dry-run.
3. Điều kiện ghi chống đè writer, cấu hình mức xác nhận và cơ chế checkpoint/đối soát.
4. Số liệu chuyển đổi theo trạng thái, danh sách lỗi có lý do và kết quả so ngữ nghĩa.
5. Định danh backup, phạm vi, checksum, phiên bản công cụ và mốc log tương ứng.
6. Biên bản diễn tập restore ở đích tách biệt, kết quả replay đến mốc mục tiêu và thời gian từng bước.
7. Quyết định kết thúc cửa sổ rollback, điều kiện dọn trường cũ và cách ứng phó nếu phát hiện lỗi muộn.

Một migration được coi là sẵn sàng vận hành khi dữ liệu mới giữ đúng nghĩa, writer đang chạy không bị ghi đè và quy trình phục hồi đã tạo lại được trạng thái có thể kiểm chứng. Đó là nền tảng để thay đổi mô hình lưu trữ NoSQL trong ứng dụng Java mà vẫn biết rõ có thể khôi phục đến đâu khi có sự cố.