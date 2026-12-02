# Kế hoạch quay về phiên bản cũ và giới hạn khi dữ liệu đã biến đổi

## 1. Bài toán: quay lui ứng dụng có đồng nghĩa quay lui dữ liệu?

Trong hệ thống Java sử dụng MongoDB, Redis, Cassandra hoặc Neo4j, một bản phát hành thường thay đổi đồng thời mã ứng dụng, hợp đồng dữ liệu, cấu trúc lưu trữ và quy trình ghi. Khi phiên bản mới gặp lỗi, triển khai lại file JAR/container cũ là thao tác tương đối nhanh; đưa dữ liệu trở về trạng thái mà phiên bản cũ hiểu được có thể khó hơn nhiều.

Ví dụ, dịch vụ quản lý khách hàng trước đây lưu email trong MongoDB:

```json
{
  "_id": "C102",
  "email": "an@example.com"
}
```

Phiên bản mới chuyển sang cấu trúc:

```json
{
  "_id": "C102",
  "contacts": {
    "primaryEmail": "an@example.com",
    "secondaryEmails": ["an.work@example.com"]
  }
}
```

Nếu đã xóa trường `email` và cho phép thêm `secondaryEmails`, bản Java cũ có thể không đọc được email, đồng thời không có mô hình để lưu email phụ. Việc khôi phục JAR cũ **không tự khôi phục trường đã xóa**. Ngay cả khi tái tạo `email` từ `contacts.primaryEmail`, thông tin email phụ vẫn không thể biểu diễn đầy đủ trong mô hình cũ.

Vì vậy, một kế hoạch rollback phải trả lời riêng cho từng lớp:

| Lớp thay đổi | Có thể quay lui bằng cách nào? | Giới hạn chính |
| --- | --- | --- |
| Mã ứng dụng Java | Deploy lại artifact đã kiểm chứng, chuyển traffic về phiên bản tương thích | Mã cũ có thể không đọc/ghi được dữ liệu mới |
| Cờ tính năng, cấu hình và API | Tắt tính năng mới, trở lại cách đọc/ghi cũ, chặn tạo trạng thái mới | Cờ không sửa các bản ghi đã biến đổi |
| Schema, index, constraint | Giữ cấu trúc mở rộng hoặc thực hiện migration bù có kiểm soát | Drop column/property/index có thể gây lỗi hoặc tốn thời gian tạo lại |
| Dữ liệu nghiệp vụ | Biến đổi ngược, dựng bản biểu diễn tương thích, hoặc xử lý bù | Biến đổi mất thông tin có thể không đảo ngược được |
| Toàn bộ kho dữ liệu | Restore backup/snapshot, dùng point-in-time recovery (PITR) nếu được hỗ trợ | Có thể làm mất toàn bộ ghi hợp lệ sau thời điểm phục hồi |

**Rollback ứng dụng** và **rollback dữ liệu** là hai quyết định độc lập nhưng ràng buộc nhau. Đích đến quan trọng là hệ thống hoạt động đúng, bảo toàn dữ liệu mới và đáp ứng các cam kết nghiệp vụ; không nhất thiết phải đưa từng byte về quá khứ.

## 2. Phân loại biến đổi trước khi hứa khả năng rollback

Cho biến đổi `f: D1 → D2`. Một phép đảo `g: D2 → D1` chỉ khôi phục chính xác trạng thái ban đầu nếu `g(f(x)) = x` với mọi dữ liệu hợp lệ `x` trong phạm vi đã định. Trong thực tế còn có các bản ghi mới sinh ra ở D2 không thuộc ảnh của `f`; chúng có thể không có biểu diễn hợp lệ trong D1.

| Loại thay đổi | Ví dụ NoSQL | Khả năng quay về |
| --- | --- | --- |
| Chuyển đổi không mất thông tin | Đổi `email` thành `contacts.primaryEmail`, lưu đủ cả hai trong thời gian chuyển tiếp | Có thể dựng lại bản cũ nếu chưa nhận trạng thái mới không tương thích |
| Chuyển đổi có điều kiện | Đổi số dạng chuỗi sang số nguyên; hợp lệ với `"12"`, không hợp lệ với `"N/A"` | Chỉ đảo được với tập dữ liệu đã kiểm chứng; phải lưu giá trị gốc hoặc danh sách ngoại lệ |
| Chuẩn hóa mất thông tin | Gộp người dùng trùng, làm tròn số, chuyển tên sang chữ thường, tách `fullName` theo dấu cách | Không tái tạo chắc chắn các giá trị ban đầu nếu không lưu bản gốc |
| Thay đổi miền giá trị | Thêm trạng thái `SUSPENDED` mà mã cũ chỉ biết `ACTIVE/INACTIVE` | Không thể để mã cũ xử lý trạng thái mới một cách an toàn khi chưa có quy tắc tương thích |
| Xóa, hết hạn và tổng hợp | Xóa document, Redis key hết TTL, Cassandra row hết TTL, cộng dồn sự kiện rồi xóa chi tiết | Cần backup hoặc nguồn sự kiện đáng tin; có trường hợp mất dữ liệu không thể cứu |
| Tái cấu trúc quan hệ | Gộp node/relationship trong Neo4j hoặc đổi identity của entity | Có nguy cơ mất nguồn gốc, thứ tự và quan hệ ban đầu |

Một thay đổi có thể *đảo được về mặt cú pháp* nhưng vẫn *không thể đảo được về mặt nghiệp vụ*. Ví dụ `SUSPENDED → INACTIVE` có thể viết thành một câu lệnh cập nhật, nhưng sẽ làm mất sự khác biệt giữa khóa tạm thời và vô hiệu hóa tài khoản.

Trước khi phát hành, cần xác định ba câu hỏi: (1) dữ liệu nào có thể quay về chính xác; (2) dữ liệu nào chỉ có thể tạo hình chiếu tương thích để ứng dụng cũ tiếp tục chạy; (3) dữ liệu nào buộc phải **roll forward**, tức sửa lỗi và phát hành một phiên bản mới có khả năng đọc dữ liệu hiện tại.

## 3. Hợp đồng tương thích giữa ứng dụng và dữ liệu

Không đủ để nói rằng “hai schema tương thích”. Phải kiểm tra khả năng **đọc** và **ghi**, bao gồm mọi writer: REST service, batch job, consumer sự kiện, migration tool và tác vụ quản trị.

| Ứng dụng | Dữ liệu | Điều kiện để vận hành an toàn |
| --- | --- | --- |
| V1 | D1 | Trạng thái chuẩn ban đầu |
| V2 chuyển tiếp | D1 | V2 đọc được trường cũ, xử lý khi trường mới chưa tồn tại |
| V2 chuyển tiếp | D1 + D2 | V2 đọc hỗn hợp, ghi đồng bộ trường cần thiết, backfill có thể chạy lại |
| V1 | D1 + D2 | Chỉ an toàn nếu V1 vẫn đọc được D1 và mọi writer bảo đảm D1 không bị lỗi thời |
| V1 | D2 thuần túy | Thường không an toàn nếu đã xóa D1 hoặc xuất hiện trạng thái V1 không hiểu |

Ký hiệu D1 và D2 ở đây mô tả hình dạng/hợp đồng bản ghi; một tập hợp MongoDB có thể chứa đồng thời cả hai. Với Cassandra, việc thêm cột có thể tương thích về lưu trữ nhưng client cũ vẫn lỗi nếu giả định định dạng hay tập giá trị cố định. Với Neo4j, thuộc tính hoặc quan hệ mới có thể phá vỡ kết quả truy vấn cũ dù database vẫn chấp nhận truy vấn.

Phải trả lời thêm hai tình huống dễ bỏ sót:

- **Ghi đồng thời:** trong lúc rolling deployment có cả V1 và V2, writer V1 chỉ cập nhật `email` còn writer V2 chỉ cập nhật `contacts.primaryEmail` sẽ tạo hai sự thật khác nhau. Cần triển khai bản V1 tương thích có ghi cả hai trường, dùng một writer chuẩn, hoặc tạm ngăn ghi trong cửa sổ chuyển tiếp.
- **Trạng thái mới:** dù trường `email` còn đó, phiên bản cũ vẫn có thể sai khi gặp email phụ, trạng thái enum mới, đường dẫn graph mới hoặc kiểu dữ liệu mới. Hãy chặn tính năng tạo trạng thái đó cho đến khi kết thúc cửa sổ rollback.

Các giá trị enum chưa biết, kiểu dữ liệu không phù hợp, trường thiếu và giả định về quan hệ phải có test tương thích từ cả hai hướng. Không dùng việc “query chạy được” làm bằng chứng đủ.

## 4. Chuẩn bị kế hoạch trước khi phát hành

Một kế hoạch có thể thực thi cần xác định rõ:

1. **Mốc phiên bản:** artifact Java V1/V2, cấu hình, cờ tính năng, phiên bản driver, câu lệnh migration, định nghĩa index/schema/constraint và phiên bản hợp đồng sự kiện.
2. **Nguồn dữ liệu:** các collection, key prefix, Cassandra keyspace/table và Neo4j label/relationship bị ảnh hưởng; xác định dữ liệu gốc và dữ liệu dẫn xuất. Redis chỉ là cache thì có thể tái tạo; Redis giữ dữ liệu phiên làm việc hoặc hàng đợi thì không thể tùy tiện xóa.
3. **Mục tiêu khôi phục:** RTO là thời gian ngưng hoặc suy giảm dịch vụ có thể chấp nhận; RPO là lượng dữ liệu có thể mất tính theo thời gian. Nếu RPO bằng 0, restore snapshot cũ mà bỏ qua những ghi mới không đáp ứng mục tiêu.
4. **Mốc quyết định và người chịu trách nhiệm:** ai kích hoạt rollback, ngưỡng lỗi/latency/data mismatch, ai dừng các writer, ai xác nhận dữ liệu, ai phê duyệt mở traffic.
5. **Bảo đảm phục hồi:** có snapshot/backup đúng phạm vi, biết điểm khôi phục và đã thử restore trong môi trường cô lập; có nhật ký sự kiện hoặc nguồn dữ liệu khác nếu cần hợp nhất những ghi phát sinh sau backup.
6. **Giới hạn thời gian:** xác định “cửa sổ rollback” kết thúc trước khi chạy bước xóa trường cũ hoặc mở tính năng sinh dữ liệu mà mã cũ không thể biểu diễn.

Ví dụ các điều kiện kích hoạt có thể là tỷ lệ lỗi ghi tăng vượt ngưỡng SLO trong 10 phút, mất cân bằng giữa hai biểu diễn email, hoặc số sự kiện không xử lý được tăng liên tục. Ngưỡng thực tế cần lấy từ baseline và mức rủi ro của dịch vụ, không sao chép tùy ý từ ví dụ.

Các dấu mốc kỹ thuật cần ghi trong release log gồm: thời điểm bắt đầu/hoàn tất backfill, thời điểm bật đọc cấu trúc mới, thời điểm cho phép trạng thái mới, thời điểm ngừng đồng bộ trường cũ, và thời điểm xóa dữ liệu cũ. Chúng quyết định đường quay lui còn tồn tại hay không.

## 5. Thiết kế migration để duy trì cửa sổ rollback

### 5.1. Expand → migrate → switch → contract

```mermaid
flowchart TD
    A["V1 và dữ liệu D1"] --> B["Expand: thêm trường mới, giữ trường cũ"]
    B --> C["V1/V2 tương thích; ghi đồng bộ"]
    C --> D["Backfill idempotent; đối soát dữ liệu"]
    D --> E["Chuyển ưu tiên đọc sang D2; giám sát"]
    E --> F{"Vẫn cần quay về V1?"}
    F -->|"Có lỗi, dữ liệu còn tương thích"| G["Tắt tính năng mới; trở về bản tương thích"]
    G --> C
    F -->|"Không; kết thúc cửa sổ rollback"| H["Contract: ngừng ghi D1, xóa D1 có kiểm soát"]
    H --> I["Rollback V1 không còn được bảo đảm"]
```

Ở giai đoạn **expand**, thêm cấu trúc cần thiết và deploy mã đọc được cả D1 lẫn D2. Ở giai đoạn **migrate**, backfill theo lô nhỏ và theo dõi độ trễ; phải an toàn khi chạy lại hoặc bị ngắt giữa chừng. Ở giai đoạn **switch**, đọc D2 có fallback D1, song mọi writer vẫn phải giữ D1 nhất quán. Chỉ khi chắc chắn không cần bản cũ mới thực hiện **contract**.

Không nên gộp thêm schema, backfill hàng triệu bản ghi, đổi luồng đọc và xóa trường cũ trong cùng một lần deploy. Nếu một bước gây lỗi, việc tách giai đoạn giúp khoanh vùng, quyết định quay lui và bảo vệ dữ liệu mới.

### 5.2. Ví dụ Java với MongoDB

Giả sử dịch vụ Java đã thống nhất cách ghi đồng bộ trên **mọi writer**, các document đều có `contacts` dạng object, và `_id` là chuỗi. Khi thay email, cập nhật hai đường dẫn trong **một document** của MongoDB bằng một lệnh nguyên tử:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

public final class CustomerEmailWriter {
    private final MongoCollection<Document> customers;

    public CustomerEmailWriter(MongoCollection<Document> customers) {
        this.customers = customers;
    }

    public void changeEmail(String customerId, String newEmail) {
        UpdateResult result = customers.updateOne(
            eq("_id", customerId),
            combine(
                set("email", newEmail),
                set("contacts.primaryEmail", newEmail)
            )
        );
        if (result.getMatchedCount() != 1) {
            throw new IllegalStateException("Customer not found: " + customerId);
        }
    }
}
```

MongoDB bảo đảm tính nguyên tử của cập nhật trong **một document**; điều này không có nghĩa rằng cập nhật MongoDB và Redis, Cassandra hoặc Neo4j trong cùng một request cũng nguyên tử. Nếu có nhiều nguồn lưu trữ, cần chiến lược đồng bộ theo sự kiện, idempotency, retry, đối soát và đường bù lỗi phù hợp. Tránh “dual-write” giữa hai database mà không định nghĩa cách xử lý khi một bên ghi thành công và bên kia thất bại.

Đoạn Java trên chỉ minh họa quy tắc ghi trong giai đoạn chuyển tiếp. Trước khi dùng thực tế phải kiểm tra schema, input validation, quyền truy cập, cơ chế tránh ghi đè cập nhật đồng thời và cách writer phiên bản cũ được nâng cấp để cũng giữ hai trường nhất quán.

Backfill nên có điều kiện bảo vệ dữ liệu mới. Ví dụ, với mỗi document đã đọc, chỉ sao chép email cũ sang trường mới nếu giá trị gốc chưa thay đổi và trường đích chưa tồn tại:

```javascript
db.customers.updateOne(
  {
    _id: "C102",
    email: "an@example.com",
    "contacts.primaryEmail": { $exists: false }
  },
  { $set: { "contacts.primaryEmail": "an@example.com" } }
)
```

Đây là minh họa cho một bản ghi. Trong job thực tế, đọc từng batch có checkpoint, giới hạn tốc độ, chạy lại an toàn, ghi nhận số bản ghi `matched/modified/skipped/failed`, và xác minh mọi writer vẫn tuân thủ hợp đồng trong suốt thời gian backfill.

Để tìm sự khác biệt giữa hai trường khi chúng cùng tồn tại:

```javascript
db.customers.aggregate([
  { $match: { email: { $exists: true },
              "contacts.primaryEmail": { $exists: true } } },
  { $match: {
      $expr: { $ne: ["$email", "$contacts.primaryEmail"] }
  }},
  { $count: "mismatchedCustomers" }
])
```

Ngoài số bản ghi lệch, phải đếm cả bản ghi **thiếu một trong hai trường**, bản ghi sai kiểu và bản ghi có nhiều phiên bản logic; chỉ nhìn vào những bản ghi đủ hai trường sẽ bỏ sót dữ liệu lỗi. Với dữ liệu nhạy cảm, dùng số lượng và mã định danh kỹ thuật trong log thay vì ghi giá trị email.

## 6. Runbook rollback có thể thực hiện khi xảy ra sự cố

Một quy trình rollback khả thi là tài liệu thao tác có thứ tự, có checkpoint và người chịu trách nhiệm, không chỉ là nút “Redeploy previous version”.

| Bước | Thao tác | Bằng chứng cần có trước khi tiếp tục |
| --- | --- | --- |
| 1. Tuyên bố sự cố | Xác định phạm vi lỗi, mốc phát hành, tỷ lệ yêu cầu lỗi, mốc bắt đầu dữ liệu mới | Log/trace/metric và quyết định của incident commander |
| 2. Chặn thay đổi không tương thích | Tắt cờ tính năng sinh trạng thái D2 mà V1 không đọc được; dừng migration/consumer có liên quan | Không còn sự kiện mới thuộc loại không tương thích |
| 3. Ổn định ghi | Cho hệ thống drain request đang chạy; nếu cần thì tạm đóng endpoint ghi hoặc đưa hàng đợi vào chế độ tạm dừng | Không có write in-flight chưa xác định kết quả; đã xác định checkpoint |
| 4. Kiểm tra khả năng quay lui | Chạy phép kiểm tra tương thích D1/D2, đếm dữ liệu không thể biểu diễn bằng V1, xem trạng thái dual-write | Không tồn tại bản ghi gây crash/mất thông tin cho phiên bản đích |
| 5. Chuyển phiên bản ứng dụng | Deploy artifact cũ **đã được xác nhận tương thích**, hạ cờ đọc về D1; vẫn giữ dữ liệu mới | Readiness/health check, giao dịch mẫu, consumer hoạt động đúng |
| 6. Đối soát | So sánh số bản ghi, checksum logic, số event chưa xử lý, invariant nghiệp vụ | Không mất dữ liệu, không ghi đè dữ liệu mới, metric trở lại ngưỡng |
| 7. Mở lưu lượng | Mở traffic theo tỷ lệ nhỏ rồi tăng dần; giữ người trực và giám sát | SLO ổn định, latency/lỗi ghi/độ trễ đồng bộ đã hồi phục |
| 8. Lập biên bản | Lưu mốc thời gian, các thay đổi dữ liệu, quyết định rollback hay roll forward | Có thể tái hiện, điều tra nguyên nhân và lên kế hoạch sửa |

Khi lựa chọn quay về V1, **đừng tự động đảo toàn bộ dữ liệu**. Nếu D1 vẫn được đồng bộ đúng, bản V1 tương thích có thể chạy trên kho dữ liệu hỗn hợp. Một lượt “reverse migration” chỉ được chạy khi đã chứng minh tính đúng đắn, có checkpoint và biết rõ cách xử lý các cập nhật đồng thời.

Nếu rollback yêu cầu khôi phục snapshot, cần quyết định chính xác sẽ xử lý **những ghi hợp lệ sau snapshot** như thế nào. Khôi phục một database nguyên khối tại thời điểm T có thể làm mất đơn hàng, thanh toán hoặc cập nhật khách hàng diễn ra sau T. Restore trong môi trường cô lập, kiểm tra dữ liệu và phương án hợp nhất/replay trước khi thay đổi môi trường phục vụ người dùng.

## 7. Giới hạn khi dữ liệu đã biến đổi: chọn rollback hay roll forward

Khi đã vượt qua ranh giới tương thích, lựa chọn an toàn thường là giữ dữ liệu D2 và phát hành bản sửa V2. Không có cách đảo thông tin đã mất chỉ nhờ deploy mã cũ.

| Tình huống phát hiện | Có thể làm | Không nên mặc định làm |
| --- | --- | --- |
| Thêm trường D2; D1 vẫn nguyên và đồng bộ | Tắt đọc D2, quay về bản V1 tương thích | Xóa D2 chỉ để “trông giống dữ liệu cũ” |
| Đổi tên trường, chưa sinh dữ liệu đặc thù V2 | Chạy migration ngược có đối soát, hoặc đọc từ D1 còn giữ | Chạy script ghi đè tất cả mà không bảo vệ thay đổi mới |
| V2 tạo giá trị enum/trạng thái không hợp lệ với V1 | Vô hiệu hóa tính năng tạo trạng thái đó; triển khai V1 có xử lý mở rộng hoặc sửa V2 | Ép mọi trạng thái mới về một giá trị cũ một cách mù quáng |
| Đã gộp bản ghi/quan hệ và xóa nguồn | Chỉ khôi phục khi có dữ liệu gốc/nhật ký bù đáng tin, kiểm tra xung đột | Giả định có thể tự tách chính xác từ bản ghi gộp |
| Đã xóa trường, key hết hạn hoặc backup không đủ mới | Phục hồi chọn lọc từ bản sao hợp lệ nếu có, đối chiếu các ghi phát sinh sau đó | Restore thẳng kho sản xuất từ snapshot cũ |
| Migration giữa hai kho; ghi một bên thành công | Tìm event/checkpoint, chạy replay idempotent hoặc thao tác bù được thiết kế trước | Coi hai database tự động có giao dịch chung |

Phân biệt ba phương án:

- **Rollback phiên bản:** trả application, cấu hình hay luồng traffic về phiên bản tương thích đã biết; không nhất thiết sửa dữ liệu.
- **Migration ngược hoặc thao tác bù:** sửa dữ liệu để khôi phục một invariant được chứng minh. Thao tác bù không nhất thiết là phép nghịch đảo; ví dụ hoàn tiền sau thanh toán khác với xóa dấu vết thanh toán.
- **Roll forward:** sửa mã/sự kiện/migration để hệ thống mới tiếp tục xử lý các dữ liệu đã phát sinh. Đây thường là lựa chọn khi V1 không thể biểu diễn đầy đủ trạng thái mới.

Quyết định nên dựa trên dữ liệu thực tế: số bản ghi nằm ngoài miền của V1, khả năng khôi phục chính xác, lượng ghi sau snapshot, độ trễ hàng đợi, thời gian triển khai và ảnh hưởng nghiệp vụ. “Rollback luôn nhanh hơn” là giả định nguy hiểm.

## 8. Các giới hạn đặc thù của MongoDB, Redis, Cassandra và Neo4j

| Công nghệ | Các điểm cần kiểm tra trước rollback | Rủi ro riêng |
| --- | --- | --- |
| **MongoDB** | Hình dạng document hỗn hợp, validator, index mới, transaction, backup/oplog/PITR khi môi trường hỗ trợ | Writer cũ bỏ trường mới hoặc đọc sai cấu trúc; restore collection dễ đè lên ghi mới |
| **Redis** | Key prefix, serialization format, TTL, cơ chế eviction, snapshot RDB/AOF, dữ liệu có phải cache tái tạo được hay không | Key hết hạn/evict không thể “undo”; xóa cache hàng loạt gây cache stampede; session/queue không phải cache thuần |
| **Cassandra** | Mẫu truy vấn, partition/clustering key, TTL, tombstone, schema migration và driver, tính nhất quán của từng bản sao lưu | Dữ liệu TTL hết hạn và đã bị dọn dẹp có thể không còn; truy vấn cũ không tương thích mô hình khóa mới; restore cần tính tới replica và thời điểm nhất quán |
| **Neo4j** | Label/property/relationship type, constraint/index, identity node, truy vấn Cypher phụ thuộc cấu trúc graph, backup/log giao dịch theo cấu hình | Gộp/xóa node hoặc relationship có thể mất quan hệ và nguồn gốc; constraint cũ có thể chặn ghi dữ liệu mới |

**MongoDB:** Khi bổ sung index hoặc validator, cân nhắc khả năng mã cũ ghi document thiếu trường mới. Drop index có thể hồi phục cú pháp nhưng việc xây dựng lại index lớn tốn thời gian và tài nguyên. Nếu dùng backup/PITR, kiểm tra chính xác tính năng, retention và thứ tự phục hồi phù hợp với phiên bản triển khai.

**Redis:** Nếu dữ liệu chỉ là cache dẫn xuất, có thể chuyển namespace cache theo version và cho hệ thống làm ấm lại; cần rate limit để tránh dồn tải về database gốc. Nếu Redis nắm trạng thái phiên, khóa phân tán, dữ liệu chờ xử lý hoặc nguồn dữ liệu chính, việc “FLUSHDB để rollback” có thể gây mất dữ liệu và hỏng nghiệp vụ.

**Cassandra:** Thiết kế truy vấn gắn chặt với partition key và clustering key. Chuyển khóa hoặc gom/denormalize bảng thường cần dual-read/dual-write và backfill theo partition; không nên kỳ vọng một lệnh đổi schema sẽ hoàn nguyên dữ liệu đã ghi. TTL, tombstone và compaction khiến việc phục hồi bản ghi đã xóa đặc biệt nhạy cảm với backup và quy trình restore.

**Neo4j:** Với phép chuyển `(:Customer)-[:HAS_ADDRESS]->(:Address)` sang thuộc tính lồng trong node Customer, phải xét các địa chỉ dùng chung và mọi relationship khác trước khi xóa node Address. Nếu node gốc đã xóa, việc dựng lại graph đòi hỏi identity và cấu trúc quan hệ được lưu trước đó.

Đối với hệ thống kết hợp nhiều kho, phải đánh dấu **ranh giới nhất quán**: MongoDB có đơn hàng gốc, Redis giữ cache đơn hàng, Neo4j giữ quan hệ gợi ý, Cassandra giữ lịch sử sự kiện. Khôi phục từng kho về những thời điểm khác nhau có thể tạo trạng thái logic mâu thuẫn; cần biết kho nào là nguồn sự thật, sự kiện nào có thể replay, và kho dẫn xuất nào có thể rebuild.

## 9. Tình huống thực tế: lệnh quay về V1 bị từ chối

Giả sử hệ thống Java lưu khách hàng trong MongoDB và Redis cache hồ sơ:

1. **09:00:** V1 đang chạy; trường `email` tồn tại, Redis chứa bản cache tương thích V1.
2. **09:15:** Deploy phiên bản chuyển tiếp: đọc cả `email` và `contacts.primaryEmail`, ghi cả hai trường, backfill theo lô; Redis dùng namespace cache mới để tránh sai định dạng.
3. **09:45:** Đối soát cho thấy dữ liệu D1 và D2 nhất quán. Bật cờ ưu tiên đọc `contacts.primaryEmail`.
4. **10:00:** Bật tính năng thêm nhiều email phụ. Một số người dùng tạo `secondaryEmails`; đó là trạng thái V1 không biểu diễn được.
5. **10:12:** Bản V2 lỗi khi gửi email. Tự động quay lại V1 gốc có nguy cơ bỏ qua email phụ và khiến hành vi gửi thông báo sai.

Lúc 10:12, runbook phải tắt ngay tính năng gây lỗi, ngăn sinh dữ liệu mới không tương thích, sau đó thống kê những khách hàng có email phụ. Nếu có bản V1 đã được vá để đọc hoặc bỏ qua có chủ đích những trường mới mà không làm hỏng invariant, có thể triển khai bản tương thích đó sau khi kiểm tra. Nếu chưa có, nên **roll forward** bằng bản V2 sửa lỗi gửi email; giữ nguyên dữ liệu email phụ và xử lý an toàn cache theo namespace.

Nếu V2 đã xóa `email` và dừng ghi trường cũ, ranh giới rollback còn chặt hơn: cần dựng D1 từ D2 theo phép ánh xạ có kiểm soát trước khi bản V1 đọc được. Khi phép ánh xạ không tồn tại hoặc dữ liệu chưa được sao lưu, phải báo rõ không thể khôi phục chính xác thay vì gọi restore snapshot cũ là “rollback không mất dữ liệu”.

## 10. Diễn tập, kiểm chứng và tiêu chí hoàn tất

Kế hoạch rollback chỉ đáng tin sau khi đã chạy thử với dữ liệu giả lập và các trường hợp bất thường:

- **Kiểm tra tương thích:** V1 và V2 đọc/ghi bản ghi cũ, bản ghi mới, document thiếu trường, sai kiểu, trạng thái enum mới và bản ghi đang được backfill; xác minh cả các batch job và consumer.
- **Kiểm tra idempotency:** chạy backfill hai lần, ngắt giữa chừng rồi chạy lại; kết quả nghiệp vụ không đổi và không ghi đè cập nhật mới.
- **Kiểm tra đồng thời:** cho hai phiên bản cùng ghi một khách hàng, kiểm tra phiên bản trường và bất biến D1/D2; nếu không thể chứng minh an toàn, phải chọn một writer hoặc đóng ghi trong lúc cutover.
- **Kiểm tra lỗi từng phần:** mô phỏng MongoDB thành công nhưng Redis/Cassandra/Neo4j thất bại, event trùng hoặc giao sai thứ tự; xác nhận replay, dedup và bù lỗi.
- **Thử restore cô lập:** đo RTO thực tế, điểm phục hồi đáp ứng RPO, độ nhất quán snapshot và khả năng đối soát những giao dịch sau snapshot; không coi “đã có file backup” là đã kiểm chứng.
- **Kiểm tra hiệu năng:** quan sát p95/p99 latency, lỗi đọc/ghi, replication lag, backlog sự kiện, tốc độ migration và tác động khi Redis phải làm ấm lại.

Trước khi kết thúc cửa sổ rollback, nhóm triển khai nên có bảng xác nhận:

| Câu hỏi quyết định | Điều kiện đạt |
| --- | --- |
| Có thể tắt tính năng D2 gây lỗi tức thời không? | Cờ đã được thử và tất cả writer liên quan tôn trọng cờ |
| V1 đích có đọc được dữ liệu hiện tại không? | Bộ kiểm thử tương thích trên dữ liệu đại diện và đối soát production đạt |
| Còn dữ liệu V2 không thể biểu diễn ở V1 không? | Không, hoặc đã có xử lý tương thích không làm mất dữ liệu |
| D1 và D2 có đồng bộ không? | Thống kê thiếu/lệch bằng 0 hoặc ngoại lệ đã phân loại và xử lý |
| Snapshot và nhật ký phục hồi có dùng được không? | Đã restore thử, xác định điểm khôi phục và cách giữ ghi mới |
| Sau rollback, hệ thống có thể tiếp tục ghi an toàn không? | Các producer/consumer, cache và background job đã được kiểm tra |
| Ai xác nhận thành công và khi nào đóng sự cố? | Có người chịu trách nhiệm, tiêu chí quan sát và biên bản quyết định |

### Bài tập áp dụng

Một dịch vụ Java chuyển dữ liệu đơn hàng từ document MongoDB chứa danh sách mặt hàng sang nhiều bảng Cassandra để tối ưu truy vấn, đồng thời Redis giữ cache tổng tiền. Sau khi chuyển 60% dữ liệu, đội vận hành phát hiện một lỗi làm tròn tổng tiền, còn Cassandra đã nhận thêm một số cập nhật trạng thái đơn hàng chưa được đồng bộ về MongoDB.

Hãy xây dựng kế hoạch gồm: (1) xác định nguồn sự thật cho đơn hàng, tổng tiền và trạng thái; (2) tắt những writer không tương thích; (3) thu thập checkpoint/event và đối soát dữ liệu chuyển một phần; (4) đánh giá có thể rollback ứng dụng mà vẫn giữ Cassandra hay phải roll forward; (5) xác định cách xử lý cache Redis và tiêu chí xác nhận không mất đơn hàng mới.

**Tiêu chí đánh giá:** kế hoạch phải nêu ranh giới mất dữ liệu, cách tránh ghi đè các cập nhật sau migration, cách kiểm tra idempotency và cách chứng minh RPO/RTO. Câu trả lời chỉ ghi “restore backup và deploy JAR cũ” là chưa đủ, vì không giải quyết các cập nhật phát sinh trong thời gian chuyển đổi.

## 11. Những nguyên tắc cần giữ

Rollback đáng tin cậy được **thiết kế từ trước lúc migration**, bằng tương thích hai chiều có giới hạn, giữ bản biểu diễn cũ đủ lâu, backfill có thể chạy lại và quan sát được. Khi đã xóa dữ liệu gốc, tạo trạng thái mà phiên bản cũ không hiểu, hoặc hết hạn bản sao có thể phục hồi, khả năng quay về có thể mất vĩnh viễn. Khi đó, sửa lỗi tiến lên với dữ liệu hiện có thường bảo toàn thông tin tốt hơn.

Với MongoDB, Redis, Cassandra và Neo4j, kỹ thuật backup, schema evolution và driver là công cụ hỗ trợ; quyết định rollback chỉ hợp lệ khi chứng minh được **dữ liệu hiện tại vẫn đáp ứng hợp đồng của ứng dụng đích** và quá trình chuyển đổi không vi phạm những invariant nghiệp vụ.
