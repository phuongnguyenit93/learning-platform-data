# Triển khai đọc tương thích trước khi chuyển định dạng ghi

## 1. Vì sao phải đổi phía đọc trước?

Trong ứng dụng Java dùng NoSQL, dữ liệu thường tồn tại lâu hơn một phiên bản triển khai. Một collection MongoDB, hash Redis, bảng Cassandra hoặc đồ thị Neo4j có thể đồng thời chứa các bản ghi được tạo bởi nhiều phiên bản ứng dụng. Khi thay đổi cấu trúc lưu trữ, chỉ sửa bộ ghi (writer) theo định dạng mới có thể khiến các tiến trình đọc (reader) phiên bản cũ không hiểu dữ liệu vừa được tạo.

**Đọc tương thích trước, chuyển ghi sau** (*reader-first migration*) nghĩa là triển khai bộ đọc hiểu cả định dạng hiện tại và định dạng đích, xác nhận các nơi đọc đã nâng cấp, rồi mới cho phép hệ thống bắt đầu ghi định dạng mới. Đây là một ứng dụng của phương pháp **expand → migrate → contract** trong tiến hóa dữ liệu.

Ví dụ, hồ sơ người dùng trước đây lưu tên ở `fullName`, sau đó chuyển vào `profile.displayName`.

Tài liệu V1:

```json
{ "_id": "u-101", "fullName": "Nguyễn An" }
```

Tài liệu V2:

```json
{
  "_id": "u-102",
  "profile": { "displayName": "Nguyễn Bình" },
  "schemaVersion": 2
}
```

Mã chỉ gọi `doc.getString("fullName")` sẽ trả về `null` với V2; nếu tiếp tục xử lý không kiểm tra, ứng dụng có thể hiển thị thiếu tên, lỗi null hoặc ghi đè dữ liệu. Trái lại, bộ đọc tương thích chuyển cả V1 và V2 về cùng một mô hình Java, chẳng hạn `UserView(id, displayName)`.

**Mục tiêu học tập**: nhận diện phụ thuộc giữa reader và writer; thiết kế bộ đọc hỗ trợ nhiều định dạng với quy tắc ưu tiên rõ ràng; triển khai theo từng giai đoạn có thể kiểm chứng; xử lý backfill, quan sát, dữ liệu lỗi, rollback và loại bỏ tương thích cũ đúng thời điểm.

## 2. Hiểu tương thích theo cả hai chiều

Không nên đánh đồng “đọc được dữ liệu cũ” với “mọi phiên bản ứng dụng đều tương thích”. Hai câu hỏi khác nhau quyết định tính an toàn của quá trình triển khai:

- **Reader mới đọc dữ liệu cũ được không?** Cần để nâng cấp phía đọc trước khi dữ liệu đổi dạng.
- **Reader cũ đọc dữ liệu mới được không?** Cần nếu vẫn còn reader cũ, hoặc nếu muốn rollback ứng dụng về phiên bản cũ sau khi đã ghi dữ liệu mới.

Trong ví dụ trên, giả sử writer V1 chỉ ghi `fullName`, writer V2 chỉ ghi `profile.displayName`, và writer kép ghi cả hai giá trị trong cùng một document:

| Phiên bản reader | Dữ liệu V1 | Dữ liệu V2 chỉ có trường mới | Dữ liệu ghi kép |
| --- | --- | --- | --- |
| Reader V1 chỉ đọc `fullName` | Đọc được | **Không đọc được** | Đọc được nếu `fullName` luôn được duy trì |
| Reader tương thích V1/V2 | Đọc được | Đọc được | Đọc được; cần quy định trường ưu tiên |

**Bất biến quan trọng**: không phát sinh bản ghi mà reader đang hoạt động không thể giải mã. Nếu một reader V1 vẫn có thể nhận dữ liệu V2-only thì chưa thể bật writer V2-only. Chỉ nên chuyển dạng ghi sau khi biết được **toàn bộ** consumer liên quan: API, tác vụ nền, batch, báo cáo, dịch vụ độc lập, consumer của change stream/CDC và công cụ vận hành.

Thay đổi tương thích còn liên quan đến **ngữ nghĩa**. Hai trường cùng có tên gần giống nhau không bảo đảm mang cùng ý nghĩa. Nếu `fullName` chứa họ tên đầy đủ còn `displayName` chỉ là biệt danh, không thể sao chép giá trị một cách tùy tiện: cần xác định quy tắc chuyển đổi và xử lý dữ liệu thiếu thông tin trước khi triển khai.

## 3. Thiết kế bộ đọc tương thích và hợp đồng dữ liệu

Thay vì để từng controller hay repository tự kiểm tra field, nên tập trung ánh xạ ở lớp đọc document. Lớp này phải bảo đảm:

1. Trả về **một mô hình miền ổn định** để logic nghiệp vụ không quan tâm tài liệu lưu kiểu V1 hay V2.
2. Ưu tiên `profile.displayName` nếu trường này tồn tại và hợp lệ; chỉ dùng `fullName` khi **thiếu** trường mới.
3. Phân biệt **thiếu trường** với **trường có mặt nhưng sai kiểu, `null` hoặc rỗng**. Dữ liệu hỏng không được lặng lẽ che giấu bằng fallback.
4. Không suy luận cấu trúc chỉ từ `schemaVersion`: nhãn phiên bản có thể thiếu, sai hoặc cập nhật chưa hoàn tất.
5. Giữ một chính sách duy nhất cho document có cả hai trường nhưng giá trị khác nhau; ghi nhận xung đột để xử lý tận gốc.

Ví dụ với **MongoDB Java Sync Driver** và **Java 17+** (giả định `_id` là chuỗi trong tập dữ liệu minh họa):

```java
import org.bson.Document;

public final class UserDocumentMapper {
    private UserDocumentMapper() {}

    public record UserView(String id, String displayName) {}

    public static UserView read(Document doc) {
        Object rawId = doc.get("_id");
        if (!(rawId instanceof String id) || id.isBlank()) {
            throw new IllegalArgumentException("Missing or invalid _id");
        }

        if (doc.containsKey("profile")) {
            Object rawProfile = doc.get("profile");
            if (!(rawProfile instanceof Document profile)) {
                throw new IllegalArgumentException("Invalid profile object");
            }
            if (profile.containsKey("displayName")) {
                String name = requireName(
                    profile.get("displayName"), "profile.displayName"
                );
                return new UserView(id, name);
            }
        }

        if (doc.containsKey("fullName")) {
            return new UserView(
                id, requireName(doc.get("fullName"), "fullName")
            );
        }

        throw new IllegalArgumentException("No supported name field");
    }

    private static String requireName(Object raw, String field) {
        if (!(raw instanceof String name) || name.isBlank()) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return name;
    }
}
```

Ở đây, document chứa `profile.displayName` hợp lệ sẽ được đọc theo V2 ngay cả khi còn `fullName`. Nếu trường mới tồn tại nhưng rỗng hoặc không phải chuỗi, bộ đọc báo lỗi thay vì quay về tên cũ và che mất lỗi dữ liệu. Riêng document có `profile` là object nhưng chưa chứa `displayName` vẫn có thể fallback sang V1. Ứng dụng thực tế cần biến lỗi ánh xạ thành lỗi có kiểm soát (ví dụ đánh dấu bản ghi cần sửa, trả lỗi dịch vụ phù hợp, hoặc chuyển bản ghi vào luồng xử lý ngoại lệ), tránh làm hỏng cả lô xử lý.

Nếu `_id` thực tế là `ObjectId`, UUID hoặc kiểu khác, phải chuyển đổi nó bằng quy tắc thống nhất thay vì dùng đoạn kiểm tra `String` của ví dụ. Khi đường đọc dựa trên Jackson/POJO codec, cùng quy tắc tương thích cần được triển khai trong adapter hoặc deserializer tương ứng.

### Xử lý khi hai định dạng cùng tồn tại

Một chính sách có thể kiểm thử được là: `profile.displayName` là nguồn sự thật sau khi writer mới được kích hoạt; `fullName` là trường phục vụ tương thích; nếu hai giá trị khác nhau, **đọc V2, tăng bộ đếm xung đột và điều tra**. Chính sách này chỉ an toàn khi writer V1 đã ngừng: nếu writer V1 vẫn cập nhật `fullName` sau khi V2 xuất hiện thì reader ưu tiên V2 có thể trả về giá trị **cũ**.

Chính vì vậy, trước khi writer mới được bật, cần xác nhận không còn tiến trình chỉ biết sửa `fullName`, hoặc thiết kế cơ chế đồng bộ/cạnh tranh ghi đáng tin cậy. Khi có cập nhật đồng thời, nên dùng **optimistic concurrency** (trường `revision`, cập nhật có điều kiện) hoặc giao thức ghi phù hợp để tránh một writer ghi đè dữ liệu mới bằng ảnh chụp cũ. `schemaVersion` chỉ mô tả biểu diễn dữ liệu, không thay thế điều khiển cạnh tranh.

## 4. Trình tự triển khai không làm gián đoạn dịch vụ

| Giai đoạn | Reader đang chạy | Writer được phép | Việc cần xác nhận |
| --- | --- | --- | --- |
| **0. Kiểm kê** | V1 | Chỉ ghi V1 | Liệt kê mọi reader/writer, dạng dữ liệu, job, thời hạn rollback; có baseline lỗi |
| **1. Expand phía đọc** | Triển khai reader V1/V2 dần dần | **Vẫn chỉ ghi V1** | Reader mới đọc V1 đúng, không tăng lỗi/độ trễ bất thường |
| **2. Chốt độ phủ** | Toàn bộ reader đã tương thích | V1; chưa ghi V2-only | Không còn reader V1 chưa nâng cấp; job/consumer gián tiếp đã cập nhật |
| **3. Chuyển ghi có kiểm soát** | V1/V2 | Writer V2; ghi kép nếu cần giữ đường rollback V1 | Không còn writer V1 có thể cập nhật lệch; có cờ bật/tắt và số liệu |
| **4. Backfill, đối soát** | V1/V2 | V2 hoặc ghi kép trong cửa sổ tương thích | Bản ghi cũ được chuyển, kiểm tra tính đầy đủ và xung đột, theo dõi lỗi |
| **5. Contract** | Có thể bỏ hỗ trợ V1 | Chỉ ghi V2 | Không còn dữ liệu/consumer phụ thuộc V1; đã qua cửa sổ rollback cần thiết |

**Độ phủ triển khai là điều kiện bắt buộc**, không đơn thuần là “đã deploy bản mới”. Trong rolling deployment, canary hoặc blue/green, một instance cũ vẫn có thể tồn tại sau khi đã nâng cấp phần lớn dịch vụ. Job chạy mỗi tuần, bản cài đặt offline hoặc consumer tạm dừng rồi khởi động lại cũng có thể đọc dữ liệu mới về sau.

Nên điều khiển việc bật writer V2 bằng feature flag hoặc cấu hình độc lập với lần deploy reader. Khi chuyển cờ, thay đổi theo nhóm nhỏ (canary), quan sát rồi mở rộng. Không xóa trường cũ ngay trong đợt bật writer; việc đó làm mất khả năng tương thích với cả consumer chưa tìm thấy và phiên bản ứng dụng cần rollback.

### Ghi kép có kiểm soát trong MongoDB

Đoạn Java sau minh họa việc cập nhật cả hai đường dẫn **trong một thao tác cập nhật document**. MongoDB bảo đảm tính nguyên tử ở mức một document; điều này tránh trạng thái chỉ cập nhật một trong hai field do hai lệnh ghi rời rạc.

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

public final class UserWriter {
    private UserWriter() {}

    public static void writeCompatible(
            MongoCollection<Document> users, String id, String newName) {
        users.updateOne(
            eq("_id", id),
            combine(
                set("profile.displayName", newName),
                set("fullName", newName),
                set("schemaVersion", 2)
            )
        );
    }
}
```

Đây là **dual-write trong một document**, phù hợp khi bản ghi có thể phải được đọc lại bởi phiên bản cũ trong thời gian chuyển tiếp. Nó không bảo đảm an toàn nếu một writer cũ còn chạy và chỉ cập nhật `fullName` sau đó. Cần ngừng hoặc nâng cấp writer cũ trước khi duy trì hai dạng đồng thời, đồng thời kiểm soát sửa đổi cạnh tranh. Với nhiều document, nhiều collection hoặc các hệ lưu trữ khác nhau, tính nguyên tử của một document không đủ để bảo đảm đồng bộ toàn cục.

Sau khi toàn bộ consumer đều đọc được V2 và hết cửa sổ rollback về V1, writer có thể chỉ ghi `profile.displayName`; quy trình loại bỏ `fullName` được thực hiện riêng sau khi xác nhận không còn bên sử dụng.

## 5. Backfill dữ liệu cũ theo cách có thể kiểm tra

Triển khai reader tương thích **không tự chuyển dữ liệu cũ**. Sau khi writer mới ổn định, cần backfill các document V1 còn lại sang V2 để tránh duy trì fallback vô thời hạn.

Ví dụ lệnh MongoDB để minh họa phép chuyển cho dữ liệu có `fullName` kiểu chuỗi, chưa có trường mới, và `profile` đang thiếu hoặc đã là object:

```javascript
db.users.updateMany(
  {
    fullName: { $type: "string" },
    "profile.displayName": { $exists: false },
    $or: [
      { profile: { $exists: false } },
      { profile: { $type: "object" } }
    ]
  },
  [
    { $set: {
      "profile.displayName": "$fullName",
      schemaVersion: 2
    } }
  ]
);
```

Ví dụ chỉ áp dụng khi nghiệp vụ xác nhận hai trường có cùng ngữ nghĩa và dữ liệu cũ hợp lệ. Với khối lượng lớn, nên chuyển thành các **lô nhỏ, giới hạn tốc độ, lưu checkpoint, đo tải và khả năng tiếp tục**, thay vì chạy một lượt `updateMany` trên toàn collection đang nóng. Nếu vẫn có thể xảy ra cập nhật đồng thời, backfill cần dùng điều kiện phiên bản hoặc thao tác so khớp trạng thái vừa đọc, nếu không có thể sao chép giá trị `fullName` đã cũ đè lên trường V2 mới hơn.

Các tính chất cần đạt:

- **Idempotent**: chạy lại không làm hỏng bản ghi đã chuyển; chỉ điền trường mới khi còn thiếu, không ghi đè trường V2 hợp lệ.
- **Có giới hạn và tiếp tục được**: mỗi lô ghi lại phạm vi đã xử lý, giới hạn throughput, có retry với backoff cho lỗi tạm thời.
- **Có đối soát**: đếm bản ghi thiếu V2, bản ghi V2 lỗi, bản ghi có hai giá trị xung đột; đối chiếu trên toàn bộ tập dữ liệu hoặc mẫu có thiết kế.
- **Có chính sách với ngoại lệ**: tên `null`, sai kiểu, dữ liệu trống hay cấu trúc `profile` bất thường được đưa vào danh sách cần sửa; không tự suy đoán thông tin.
- **Không tạo log nhạy cảm**: dùng ID nội bộ và mã lý do phù hợp, tránh in trực tiếp họ tên hoặc dữ liệu cá nhân vào metric/log.

Một truy vấn theo dõi **riêng số bản ghi thiếu trường V2**:

```javascript
db.users.countDocuments({
  "profile.displayName": { $exists: false }
});
```

Số này bằng 0 chưa đủ chứng minh dữ liệu đều đúng: cần kiểm tra thêm kiểu dữ liệu, chuỗi rỗng, bản ghi xung đột, dữ liệu chưa từng được đọc và những collection/keyspace liên quan. Tương tự, `schemaVersion: 2` không chứng minh nội dung thực tế đạt hợp đồng V2.

## 6. Kiểm thử theo ma trận phiên bản và hành vi lỗi

Mục tiêu kiểm thử là bảo đảm hệ thống hoạt động khi **dữ liệu V1 và V2 cùng tồn tại**, đồng thời nhận diện sai lệch dữ liệu thay vì chỉ kiểm tra đường đi thành công.

| Trường hợp kiểm thử | Kỳ vọng |
| --- | --- |
| Chỉ có `fullName` hợp lệ | Reader mới trả về tên V1 |
| Chỉ có `profile.displayName` hợp lệ | Reader mới trả về tên V2 |
| Có cả hai, giá trị bằng nhau | Reader mới trả về V2; không có xung đột |
| Có cả hai, giá trị khác nhau | Reader mới theo chính sách ưu tiên V2; phát hiện xung đột |
| Trường mới tồn tại nhưng `null`, rỗng, sai kiểu | Báo lỗi dữ liệu; không fallback âm thầm |
| Thiếu cả hai trường | Báo lỗi dữ liệu có kiểm soát |
| V1 có thêm trường không liên quan | Không ảnh hưởng việc đọc tên |
| Reader V1 gặp bản ghi ghi kép | Vẫn đọc `fullName` được |
| Reader V1 gặp bản ghi chỉ ghi V2 | Không tương thích; dùng để xác định ngưỡng chuyển writer |
| Writer cũ và mới cập nhật cùng người dùng | Kiểm tra mất cập nhật, ưu tiên và cơ chế concurrency |

Ví dụ kiểm thử đơn vị với JUnit 5 cho chính mapper ở trên:

```java
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class UserDocumentMapperTest {
    @Test
    void readsOldAndNewDocuments() {
        Document oldDoc = Document.parse("""
            {"_id": "u1", "fullName": "An"}
            """);
        Document newDoc = Document.parse("""
            {"_id": "u2", "profile": {"displayName": "Binh"}}
            """);

        assertEquals("An", UserDocumentMapper.read(oldDoc).displayName());
        assertEquals("Binh", UserDocumentMapper.read(newDoc).displayName());
    }

    @Test
    void prefersValidNewField() {
        Document doc = Document.parse("""
            {"_id": "u3", "fullName": "Old",
             "profile": {"displayName": "New"}}
            """);
        assertEquals("New", UserDocumentMapper.read(doc).displayName());
    }

    @Test
    void rejectsInvalidNewFieldWithoutMaskingIt() {
        Document doc = Document.parse("""
            {"_id": "u4", "fullName": "Old",
             "profile": {"displayName": null}}
            """);
        assertThrows(IllegalArgumentException.class,
            () -> UserDocumentMapper.read(doc));
    }
}
```

Đoạn kiểm thử minh họa ma trận quan trọng, nhưng trong hệ thống thật còn cần **integration test** với phiên bản MongoDB/driver đang dùng, contract test giữa các service, dữ liệu mẫu từ production đã loại thông tin nhạy cảm, và kiểm thử rolling deployment nơi V1/V2 cùng chạy. Đặc biệt, cần kiểm thử thao tác ghi và đọc sau cập nhật đồng thời thay vì chỉ kiểm tra mapper độc lập.

## 7. Quan sát và quyết định chuyển giai đoạn

Cần theo dõi trạng thái chuyển đổi bằng các số liệu gắn với mục tiêu cụ thể:

| Tín hiệu | Câu hỏi trả lời |
| --- | --- |
| `reader_legacy_fallback_total` | Reader mới còn phải đọc V1 bao nhiêu lần? |
| `reader_invalid_document_total` | Có bao nhiêu bản ghi không đúng hợp đồng đã thỏa thuận? |
| `reader_field_conflict_total` | Có tình huống `fullName` và `profile.displayName` khác nhau không? |
| `writer_v2_total` và lỗi ghi | Writer mới đã hoạt động đúng và ổn định chưa? |
| Số bản ghi thiếu V2, sai kiểu | Backfill còn lại bao nhiêu việc? |
| Số instance/job/consumer V1 còn hoạt động | Có thể bật V2-only hoặc xóa V1 chưa? |
| Latency, error rate, queue lag, tải database | Quá trình chuyển đổi có ảnh hưởng SLO không? |

Đặt nhãn metric có cardinality thấp (phiên bản reader, loại lỗi, tên collection). Không đặt `_id`, tên người dùng hoặc payload làm nhãn. Đối với bản ghi xung đột, có thể ghi log kiểm soát truy cập với mã định danh phục vụ điều tra.

Quyết định chuyển sang writer V2-only cần dựa trên bằng chứng: inventory consumer đã hoàn tất, không còn reader V1 nhận dữ liệu mới, khả năng rollback đã được đánh giá, lỗi đọc tương thích ở mức chấp nhận, và thử nghiệm canary không làm suy giảm SLO. Quyết định bỏ fallback V1 cần thêm xác nhận rằng backfill đã hoàn thành, không còn writer V1 và không còn dữ liệu cần đường đọc cũ. **Không suy ra việc hoàn tất migration chỉ vì metric fallback bằng 0**: có thể nhiều bản ghi cũ chưa từng được truy cập.

## 8. Rollback khi đã có dữ liệu mới

Rollback ứng dụng và rollback định dạng dữ liệu là hai công việc khác nhau:

- **Trước khi bật writer V2**: có thể quay về bản ứng dụng cũ nếu dữ liệu vẫn chỉ ở V1 và không có thay đổi hợp đồng liên quan.
- **Khi writer đang ghi kép**: về lý thuyết reader V1 còn đọc được, nhưng phải xác nhận `fullName` được đồng bộ, writer cũ không gây lệch dữ liệu, và tính năng mới không tạo ngữ nghĩa mà reader cũ hiểu sai.
- **Sau khi có document V2-only**: quay về reader V1 có thể gây lỗi. Phương án an toàn thường là tắt cờ ghi V2-only, giữ/khôi phục reader tương thích, sửa nguyên nhân và chỉ đổi dạng dữ liệu ngược khi có quy trình đối soát riêng.

Ví dụ về tình huống không thể khôi phục đơn giản: một bản ghi V2 chỉ chứa `profile.displayName` đã được cập nhật trong lúc `fullName` cũ không còn được duy trì. Nếu copy lại một giá trị `fullName` cũ để “rollback”, ứng dụng có thể hiển thị sai dữ liệu. Vì vậy cần định nghĩa **cửa sổ rollback** và điều kiện cho phép loại bỏ trường cũ trước khi triển khai.

## 9. Áp dụng nguyên tắc cho các mô hình NoSQL khác

Mẫu thiết kế vẫn giống nhau nhưng công cụ và rủi ro khác nhau theo storage:

| Hệ lưu trữ | Cách mở rộng phía đọc | Điểm cần chú ý khi chuyển ghi |
| --- | --- | --- |
| **MongoDB (document)** | Mapper đọc `profile.displayName`, fallback `fullName`; hỗ trợ document khác schema trong cùng collection | Ghi kép bằng một update document; backfill theo lô; đánh giá index và validation rule trước khi bỏ field cũ |
| **Redis (key-value/hash)** | `HGET` field mới, kiểm tra sự hiện diện rồi fallback field cũ; hoặc đọc được cả hai key version | Duy trì TTL/expiration và tính nguyên tử khi cập nhật nhiều field/key; tránh key mới và cũ có tuổi thọ khác nhau |
| **Cassandra (wide-column)** | Bổ sung cột mới, logic đọc fallback cột cũ trong thời kỳ chuyển đổi | Tránh giả định toàn bộ replica/driver đã có schema mới ngay lập tức; chú ý consistency level, TTL, tombstone và truy vấn phụ thuộc cột |
| **Neo4j (graph)** | Mapper/Cypher đọc property mới, fallback property cũ; ví dụ `coalesce(n.displayName, n.fullName)` khi hai giá trị không `null` | `coalesce` không tự coi chuỗi rỗng là lỗi; cần xác định index, constraint và phiên bản query trước khi bỏ property |

Ở Redis, phân biệt `HGET` trả về không có field với field có dữ liệu rỗng; ở Cassandra, không đọc một cột mới khi schema chưa được đồng bộ trên các node cần thiết; ở Neo4j, cảnh giác với các truy vấn `MATCH` và index chỉ dựa vào property mới. Dù công nghệ nào, **tương thích của reader phải được xác nhận trên mọi đường đọc** trước khi writer tạo dữ liệu mà reader cũ không hiểu.

## 10. Bài thực hành: đổi cấu trúc tên người dùng trong hệ thống đang chạy

Một dịch vụ Java quản lý 5 triệu tài liệu MongoDB, có API trực tuyến, job xuất báo cáo ban đêm và consumer sự kiện thay đổi hồ sơ. Nhóm muốn chuyển `fullName` thành `profile.displayName` mà không ngừng dịch vụ.

**Yêu cầu thực hành**:

1. Lập inventory của ba đường đọc, mọi đường ghi và các bản deploy còn chạy. Xác định đường nào chỉ hiểu V1.
2. Tạo mapper đọc cả V1/V2, định nghĩa cách xử lý `null`, sai kiểu, thiếu field và xung đột; chạy bộ kiểm thử trong mục 6.
3. Deploy reader trước và giữ writer V1. Kiểm tra API, job báo cáo, consumer sự kiện đều đã nâng cấp.
4. Bật writer mới theo canary, giữ ghi kép trong cửa sổ rollback nếu cần. Đo lỗi đọc/ghi, dữ liệu lệch và độ trễ.
5. Backfill dữ liệu cũ theo lô, theo dõi số bản ghi thiếu V2, kiểm tra bản ghi sai cấu trúc và trường hợp cập nhật đồng thời.
6. Chỉ sau khi đối soát xong mới đề xuất bỏ `fullName` và nhánh fallback. Ghi rõ tại sao có thể rollback hoặc tại sao phải dùng bản reader tương thích.

**Tiêu chí đạt**: tất cả reader hiểu V1/V2 trước khi xuất hiện tài liệu V2-only; không có cập nhật cũ làm giá trị V2 trở nên lỗi thời; backfill có thể chạy lại; có bằng chứng về lỗi và độ phủ dữ liệu; loại bỏ V1 chỉ khi không còn phụ thuộc.

## 11. Những lỗi triển khai cần tránh

- **Bật V2-only ngay khi deploy một phần reader**: instance cũ, job định kỳ hoặc consumer chậm vẫn đọc dữ liệu mới và lỗi.
- **Nhầm `null` với thiếu field**: fallback che giấu tài liệu V2 đã hỏng, khiến kiểm soát chất lượng không phát hiện sự cố.
- **Để writer V1 cập nhật trong lúc reader ưu tiên V2**: cùng một hồ sơ có hai giá trị khác nhau; hiển thị dữ liệu cũ dù thao tác ghi vừa thành công.
- **Dùng `schemaVersion` làm bảo đảm duy nhất**: nhãn phiên bản không thay thế kiểm tra field, kiểu và ngữ nghĩa thực tế.
- **Chạy backfill hàng loạt khi dữ liệu vẫn thay đổi**: làm tăng tải và có thể tạo race condition hoặc ghi đè dữ liệu mới nếu thiếu điều kiện cập nhật.
- **Xóa field cũ trước khi hết cửa sổ rollback**: ứng dụng cũ không còn đọc được dữ liệu, khiến rollback code trở thành một thay đổi dữ liệu phức tạp.
- **Chỉ theo dõi tỷ lệ fallback đọc**: số 0 không chứng tỏ toàn bộ dữ liệu đã chuyển; cần quét và đối soát dữ liệu thực tế.

**Nguyên tắc cần nhớ**: mở rộng khả năng đọc trước; chỉ đổi cách ghi khi biết ai đang đọc và ai đang ghi; chuyển dữ liệu có kiểm soát; bỏ nhánh tương thích cũ khi có bằng chứng rằng không còn dữ liệu hoặc consumer phụ thuộc nó.
