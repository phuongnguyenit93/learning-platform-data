# Phân loại dữ liệu nhạy cảm trước khi xử lý

## 1. Mục tiêu và bối cảnh

Trong module **DATA_PROCESSING**, một pipeline thường đọc dữ liệu từ file, database, API hoặc message broker, rồi chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc một hệ thống batch/streaming phân tán. Mỗi thao tác có thể làm dữ liệu xuất hiện ở thêm một nơi: log, bộ nhớ đệm, trạng thái cửa sổ, checkpoint, bảng trung gian, thông điệp lỗi và kết quả cuối cùng.

Nếu dữ liệu gồm email khách hàng, mã định danh, thông tin thanh toán hoặc access token, xử lý theo cùng quy tắc với dữ liệu công khai sẽ tạo rủi ro rò rỉ, truy cập trái phép và sử dụng sai mục đích. Vì vậy, pipeline cần **nhận diện, phân loại và gắn nhãn dữ liệu trước khi thực hiện các phép biến đổi nghiệp vụ**. Việc đọc tối thiểu để nhận biết loại dữ liệu phải diễn ra trong vùng có quyền truy cập phù hợp.

Sau bài học, người học có thể:

- Phân biệt **loại dữ liệu nhạy cảm** (vì sao cần bảo vệ) và **mức phân loại** (cần kiểm soát nghiêm ngặt đến đâu).
- Lập danh mục nguồn, trường và luồng dữ liệu; phân loại theo nội dung, bối cảnh sử dụng và khả năng kết hợp.
- Đưa quy tắc phân loại vào cửa nhận dữ liệu và giữ nhãn xuyên suốt các bước filter, map, join, group và aggregate.
- Chọn biện pháp giảm thiểu dữ liệu, giới hạn truy cập, mã hóa, masking, tokenization hoặc pseudonymization theo chính sách.
- Kiểm thử schema drift, dữ liệu chưa phân loại, trường văn bản tự do và dữ liệu lưu trong state/checkpoint.

> **Nguyên tắc cốt lõi:** Không quyết định dữ liệu được phép đi đâu chỉ bằng kiểu Java (`String`, `long`, `Map`), tên cột hoặc việc dữ liệu đã qua phép biến đổi. Quyết định phải dựa vào phân loại, mục đích xử lý, vai trò truy cập và chính sách áp dụng.

## 2. Phân loại dữ liệu là gì?

**Phân loại dữ liệu** là việc xác định nội dung và bối cảnh của một tập dữ liệu hoặc trường dữ liệu, sau đó gắn metadata giúp hệ thống chọn mức bảo vệ, nơi được phép xử lý, thời gian lưu trữ và điều kiện xuất dữ liệu.

Hai chiều phân loại thường đi cùng nhau nhưng không đồng nghĩa:

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Loại dữ liệu** (*category*) | Dữ liệu chứa hoặc tiết lộ điều gì? | Thông tin định danh cá nhân, tài chính, bí mật xác thực, dữ liệu sức khỏe, bí mật kinh doanh |
| **Mức nhạy cảm** (*classification level*) | Hậu quả nếu bị lộ hoặc dùng sai lớn đến đâu? | Công khai, nội bộ, mật, hạn chế nghiêm ngặt |

Một tổ chức có thể quy định bốn mức minh họa sau; tên mức và hành động chính xác phải lấy từ chính sách của tổ chức:

| Mức | Ý nghĩa tham khảo | Ví dụ | Kiểm soát điển hình |
| --- | --- | --- | --- |
| **PUBLIC** – Công khai | Được phê duyệt công bố | Mô tả sản phẩm đã xuất bản | Kiểm soát tính toàn vẹn, nguồn gốc, phiên bản |
| **INTERNAL** – Nội bộ | Chỉ chia sẻ trong phạm vi công việc | Mã SKU nội bộ, metrics vận hành chưa công bố | Xác thực, giới hạn người đọc, kiểm soát chia sẻ |
| **CONFIDENTIAL** – Mật | Tiết lộ có thể ảnh hưởng cá nhân hoặc doanh nghiệp | Email khách hàng, giá giao dịch gắn với tài khoản | Quyền tối thiểu, mã hóa, ghi nhận truy cập, giảm dữ liệu |
| **RESTRICTED** – Hạn chế nghiêm ngặt | Cần điều kiện xử lý chặt chẽ nhất | Mật khẩu/token còn hiệu lực, khóa riêng, thông tin đặc biệt nhạy cảm | Cô lập, quản lý bí mật, cấm xuất thô, phê duyệt truy cập cụ thể |

**Nhãn là thuộc tính quản trị**, không phải bằng chứng dữ liệu đã an toàn. Ví dụ, một chuỗi email vẫn là dữ liệu nhận diện cá nhân dù đã được mã hóa để lưu. Một giá trị đã băm cũng có thể tiếp tục liên kết được với một người khi dùng làm khóa ổn định.

### Nhóm dữ liệu cần nhận diện

- **Định danh trực tiếp:** tên, email, số điện thoại, mã giấy tờ, địa chỉ, số tài khoản gắn người.
- **Định danh gián tiếp và dữ liệu hành vi:** IP, device ID, cookie ID, vị trí chi tiết, lịch sử giao dịch; tổ hợp nhiều trường có thể nhận diện người dù từng trường tưởng như vô hại.
- **Dữ liệu tài chính và giao dịch:** số tài khoản, chi tiết thanh toán, doanh thu theo khách hàng, thông tin thanh toán phụ thuộc cách sử dụng.
- **Thông tin cần bảo vệ đặc biệt:** dữ liệu sức khỏe, sinh trắc, thông tin liên quan trẻ em hoặc loại dữ liệu nhạy cảm khác theo luật và chính sách áp dụng.
- **Bí mật xác thực/hệ thống:** mật khẩu, API key, access token, session cookie, private key, connection string có credentials.
- **Bí mật doanh nghiệp:** mã nguồn chưa công bố, chiến lược giá, dữ liệu khách hàng của đối tác, dự báo kinh doanh.
- **Nội dung không cấu trúc:** ghi chú tự do, file đính kèm, ảnh, log, payload JSON; có thể chứa dữ liệu nhạy cảm ngoài schema dự kiến.

Không phải mọi trường cùng tên đều có cùng mức nhạy cảm. `id` của một sản phẩm được công bố khác với `id` người dùng. `location` cấp quốc gia có thể được xử lý khác GPS chính xác. Cần xét cả **ngữ nghĩa, khả năng liên kết và ngữ cảnh nghiệp vụ**.

## 3. Vì sao phải phân loại trước khi chuẩn hóa và biến đổi?

Phân loại muộn có thể khiến dữ liệu nhạy cảm đã đi vào nơi khó kiểm soát:

1. Toàn bộ bản ghi bị ghi bằng `log.info("{}", event)` trước khi phát hiện token.
2. Một phép `join` ghép lịch sử mua hàng với danh bạ, làm tập kết quả trở nên nhạy cảm hơn nguồn riêng lẻ.
3. `groupingBy(customerId)` lưu mã khách hàng trong keyed state, checkpoint và file spill.
4. Một lỗi parsing đưa payload gốc vào dead-letter queue mà không mã hóa hoặc hạn chế quyền.
5. Một job batch xuất file CSV tạm ở storage dùng chung; bộ xử lý downstream đọc được dữ liệu không cần thiết.

Việc **phân loại trước xử lý** nghĩa là gắn nhãn ngay tại cửa nhận dữ liệu hoặc sau bước giải mã tối thiểu trong vùng tin cậy, trước khi phân phối đến các thành phần xử lý nghiệp vụ. Không có nghĩa hệ thống có thể biết nội dung mà chưa đọc byte nào: thành phần phân loại vẫn phải được bảo vệ tương ứng với dữ liệu thô.

~~~text
Nguồn / hợp đồng schema
          |
          v
    Cửa nhận tin cậy
  - xác minh nguồn/schema
  - đọc tối thiểu, phân loại
  - chặn/quarantine trường lạ
          |
          v
  Gắn nhãn + kiểm tra chính sách
          |
          +--> Chỉ được phép xử lý trong vùng phù hợp
          |          |
          |          v
          |     Minimize / mask / tokenize
          |          |
          |          v
          |   filter -> map -> join -> aggregate
          |          |
          |          v
          |   Đánh giá lại nhãn dẫn xuất
          |          |
          |          v
          |   Kiểm tra quyền trước sink
          |
          +--> Không rõ / trái chính sách
                     |
                     v
              Cách ly an toàn + cảnh báo
~~~

Quarantine cũng là nơi chứa dữ liệu có thể nhạy cảm; không được coi đó là vùng công khai chỉ vì bản ghi bị từ chối.

## 4. Lập danh mục và gắn nhãn ở nhiều cấp

Trước khi triển khai, cần trả lời: dữ liệu đến từ đâu, ai sở hữu, chứa trường gì, dùng vào mục đích nào, có thể lưu ở đâu và ai được phép truy cập?

Một bảng danh mục cho pipeline giao dịch bán hàng:

| Trường | Loại dữ liệu | Mức khởi tạo ví dụ | Được dùng ở đâu? |
| --- | --- | --- | --- |
| `eventId` | Mã sự kiện kỹ thuật | INTERNAL | Chống xử lý trùng, truy vết qua ID không chứa thông tin cá nhân |
| `customerId` | Định danh người dùng | CONFIDENTIAL | Join trong vùng kiểm soát, state có bảo vệ |
| `email` | Định danh trực tiếp | CONFIDENTIAL | Chỉ tác vụ cần liên hệ khách hàng |
| `sku` | Mã sản phẩm nội bộ | INTERNAL | Thống kê theo sản phẩm |
| `amountCents` | Giá trị giao dịch | CONFIDENTIAL | Tổng hợp trong vùng được cấp quyền |
| `paymentToken` | Mã tham chiếu thanh toán có thể dùng để thao tác | RESTRICTED nếu có khả năng truy cập/thanh toán | Dịch vụ thanh toán được ủy quyền |
| `accessToken` | Bí mật xác thực còn hiệu lực | RESTRICTED | Không cần đi vào pipeline thống kê |
| `note` | Văn bản tự do có thể chứa dữ liệu cá nhân | RESTRICTED tạm thời tới khi kiểm tra | Vùng xử lý và phân loại riêng |

Nhãn ở **cấp dataset** cho biết mức tối thiểu để bảo vệ toàn bộ bảng hoặc topic; nhãn ở **cấp trường** giúp áp dụng chính sách chính xác hơn. Với dữ liệu JSON lồng nhau, cần đến **cấp đường dẫn** như `customer.contact.email`. Một số hệ thống còn yêu cầu nhãn theo từng bản ghi, vì hai sự kiện cùng schema có thể chứa nội dung khác mức nhạy cảm.

Tài liệu metadata hữu ích nên chứa:

- Định danh schema/phiên bản, nguồn và chủ sở hữu dữ liệu.
- `classification_level` và `categories` cho dataset/field.
- Mục đích xử lý được chấp thuận, vùng xử lý và sink cho phép.
- Chính sách truy cập, thời hạn lưu, yêu cầu xóa và thông tin xử lý chuyển tiếp.
- Căn cứ phân loại, độ tin cậy khi dùng phát hiện tự động, người hoặc quy trình phê duyệt thay đổi.

Metadata cần được quản lý có phiên bản cùng với schema. Khi thêm một trường mới, pipeline không nên âm thầm coi nó là `PUBLIC` chỉ vì chưa có nhãn.

## 5. Cách nhận diện dữ liệu nhạy cảm

Nên kết hợp nhiều phương pháp vì không có bộ phát hiện nào bao phủ mọi tình huống:

| Phương pháp | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Hợp đồng schema và data catalog | Có chủ sở hữu, kiểm tra được trong CI, ít mơ hồ | Có thể bị lệch với payload thực tế |
| Quy tắc theo tên trường/nguồn | Nhanh cho `email`, `password`, `token` | Tên gây nhầm lẫn, bỏ sót trường tên chung |
| Kiểm tra giá trị/mẫu định dạng | Nhận ra một số mẫu số điện thoại, email, khóa | Dễ false positive/false negative; mẫu hợp lệ chưa đủ chứng minh nhạy cảm |
| Bộ phát hiện DLP/NLP trong văn bản | Hữu ích cho ghi chú, log, tài liệu tự do | Cần đánh giá độ chính xác, giới hạn ngôn ngữ và bối cảnh |
| Đánh giá của data owner | Hiểu mục đích, quy định và ảnh hưởng nghiệp vụ | Không tự mở rộng theo tốc độ mọi sự kiện nếu làm thủ công |

**Chiến lược an toàn:** dùng nhãn từ schema đã duyệt làm điểm bắt đầu, kiểm tra schema drift và giá trị bất thường trong vùng tin cậy, sau đó chặn hoặc đưa dữ liệu chưa rõ vào quarantine. Có thể áp dụng nhãn tạm thời `RESTRICTED` khi chưa xác định được; quyết định tiếp tục xử lý hay chặn phải do chính sách quy định.

Không lưu nguyên chuỗi nghi vấn vào log cảnh báo. Thay vào đó, ghi mã schema, tên trường, loại vi phạm, ID sự kiện được phê duyệt và metric số lượng. Nếu cần mẫu phục vụ điều tra, lưu riêng dưới quyền hạn và thời hạn giữ chặt chẽ.

## 6. Ví dụ Java 17: kiểm tra nhãn trước khi dùng Stream API

Ví dụ sau triển khai một **hợp đồng phân loại tĩnh** cho dữ liệu bán hàng. Các trường chưa có trong schema bị từ chối trước khi thực hiện phép tổng hợp. Pipeline chỉ dùng SKU và số tiền trong vùng xử lý được cấp quyền; email, customer ID và token không được đưa vào bản ghi trung gian của tác vụ này.

> Ví dụ dùng `Map<String, ?>` để dễ đọc. Trong hệ thống thật, schema registry, validation, data catalog và kiểm soát truy cập phải đảm bảo metadata không bị sửa tùy tiện từ payload người gửi.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class ClassifiedSalesPipeline {
    enum Level { PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED }
    enum Category { PERSONAL, FINANCIAL, CREDENTIAL, BUSINESS }

    record Rule(Level level, Set<Category> categories) {
        Rule {
            Objects.requireNonNull(level);
            categories = Set.copyOf(categories);
        }
    }

    // Do data owner phê duyệt; giữ phiên bản cùng schema nguồn.
    private static final Map<String, Rule> SCHEMA = Map.of(
        "eventId", new Rule(Level.INTERNAL, Set.of()),
        "customerId", new Rule(Level.CONFIDENTIAL,
                Set.of(Category.PERSONAL)),
        "email", new Rule(Level.CONFIDENTIAL,
                Set.of(Category.PERSONAL)),
        "sku", new Rule(Level.INTERNAL,
                Set.of(Category.BUSINESS)),
        "amountCents", new Rule(Level.CONFIDENTIAL,
                Set.of(Category.FINANCIAL)),
        "accessToken", new Rule(Level.RESTRICTED,
                Set.of(Category.CREDENTIAL)),
        "note", new Rule(Level.RESTRICTED,
                Set.of(Category.PERSONAL))
    );

    // Chỉ chứa trường cần thiết ở giai đoạn tính toán nội bộ.
    // Bản ghi này vẫn có dữ liệu mật: amountCents.
    record InternalSale(String sku, long amountCents) {}
    record ProductSummary(String sku, long count, long revenueCents) {}

    static Map<String, Rule> classify(Map<String, ?> row) {
        Objects.requireNonNull(row);
        if (!row.keySet().containsAll(Set.of("sku", "amountCents"))) {
            throw new IllegalArgumentException("Missing required field");
        }

        Map<String, Rule> labels = new HashMap<>();
        for (String name : row.keySet()) {
            Rule rule = SCHEMA.get(name);
            if (rule == null) {
                // Không đính kèm nội dung payload vào exception.
                throw new IllegalArgumentException(
                        "Unclassified field: " + name);
            }
            labels.put(name, rule);
        }
        return Map.copyOf(labels);
    }

    static InternalSale projectInControlledZone(Map<String, ?> raw) {
        classify(raw); // Bắt buộc trước mọi phép xử lý nghiệp vụ.
        Object skuValue = raw.get("sku");
        Object amountValue = raw.get("amountCents");
        if (!(skuValue instanceof String sku) || sku.isBlank()
                || !(amountValue instanceof Long amount) || amount < 0) {
            throw new IllegalArgumentException("Invalid field type/value");
        }
        return new InternalSale(sku, amount);
    }

    // Output chỉ được xuất sau khi đánh giá chính sách công bố
    // cho chính bảng tổng hợp này.
    static List<ProductSummary> aggregateForReview(
            List<Map<String, ?>> rawEvents, long minimumCount) {
        if (minimumCount < 2) {
            throw new IllegalArgumentException("Invalid minimumCount");
        }
        return rawEvents.stream()
                .map(ClassifiedSalesPipeline::projectInControlledZone)
                .collect(Collectors.groupingBy(
                        InternalSale::sku,
                        Collectors.summarizingLong(InternalSale::amountCents)))
                .entrySet().stream()
                .filter(e -> e.getValue().getCount() >= minimumCount)
                .map(e -> new ProductSummary(
                        e.getKey(),
                        e.getValue().getCount(),
                        e.getValue().getSum()))
                .toList();
    }
}
~~~

Ý nghĩa chính của ví dụ:

1. `SCHEMA` gắn **loại** và **mức** cho từng trường. `classify()` kiểm tra mọi trường nhận được; trường mới chưa được phê duyệt bị chặn.
2. `projectInControlledZone()` chỉ tạo dữ liệu cần cho tác vụ thống kê, không truyền nguyên toàn bộ event vào các phép `map`, `groupingBy` và state tiếp theo.
3. `amountCents` vẫn là dữ liệu mật trong `InternalSale`. Việc bỏ email hoặc biến dữ liệu thành một record khác **không tự động hạ phân loại**.
4. `aggregateForReview()` lọc các nhóm có quá ít bản ghi làm ví dụ kiểm soát bổ sung. **Ngưỡng số lượng không tự chứng minh ẩn danh**: các nhóm, giá trị ngoại lệ và phép kết hợp dữ liệu khác vẫn có thể tiết lộ thông tin; cần đánh giá rủi ro và phê duyệt policy trước khi công bố.

Các ràng buộc cần hoàn thiện khi áp dụng thực tế: dữ liệu tiền lớn cần chiến lược kiểm soát overflow hoặc kiểu số phù hợp; validate đơn vị tiền, loại bản ghi, phiên bản schema và ràng buộc nghiệp vụ; không gửi exception/payload chưa lọc đến hệ thống log dùng chung. Test phải xác nhận trường lạ bị từ chối và dữ liệu nhạy cảm không đi vào output không được phép.

### Kiểm tra schema drift trong unit test

~~~java
import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ClassifiedSalesPipelineTest {
    @Test
    void rejectsUnexpectedSensitiveField() {
        Map<String, Object> event = Map.of(
                "sku", "P-01",
                "amountCents", 1_500L,
                "newSecret", "not-for-analytics");

        assertThrows(IllegalArgumentException.class,
                () -> ClassifiedSalesPipeline.projectInControlledZone(event));
    }
}
~~~

Test này xác nhận hành vi **fail closed** trước biến đổi. Các test khác cần kiểm tra đúng đường đi của dữ liệu, mã lỗi không chứa giá trị bí mật, thay đổi schema đã được phê duyệt và policy ở sink.

## 7. Nhãn phải đi theo dữ liệu qua từng phép xử lý

Chỉ gắn nhãn lúc ingest là chưa đủ. Pipeline cần quy tắc **lan truyền nhãn (label propagation)** và đánh giá lại kết quả dẫn xuất:

| Phép xử lý | Rủi ro phân loại | Quy tắc thực hành |
| --- | --- | --- |
| Chuẩn hóa `trim()`, chuyển chữ hoa, parse ngày | Không làm mất khả năng nhận diện | Giữ nhãn nhạy cảm ban đầu |
| `filter()` bỏ bớt bản ghi | Bản ghi còn lại vẫn có thuộc tính nhạy cảm | Giữ nhãn cho các trường còn lại |
| `map()` chọn ít cột | Có thể giảm dữ liệu nhưng vẫn giữ định danh | Tính nhãn theo trường được giữ; đánh giá rủi ro suy luận |
| `join()` hai nguồn | Kết hợp có thể nhận diện người hoặc lộ quan hệ mới | Đánh giá nhãn kết quả, mục đích join và quyền cả hai nguồn |
| `groupingBy()` theo khách hàng | Key và trạng thái nhóm có thể chứa định danh | Bảo vệ key, map/state, checkpoint và spill tương ứng |
| `aggregate()` | Nhóm nhỏ, ngoại lệ hoặc giao cắt tập có thể suy ra cá nhân | Kiểm tra ngưỡng, phân nhóm, đầu ra truy vấn và mục đích sử dụng |
| `distinct()`, sort, window, cache | Có thể giữ lại bản ghi thô trong bộ nhớ hoặc disk | Bảo vệ vùng trung gian và đặt giới hạn retention |
| Serialize, export, publish | Nhãn có thể bị mất khi qua giao thức mới | Áp dụng kiểm tra policy tại điểm xuất dữ liệu |

Quy tắc bảo thủ thường là nhãn của dữ liệu dẫn xuất ít nhất bằng mức cao nhất của các đầu vào có thể ảnh hưởng đến kết quả, **cho đến khi có đánh giá và cơ chế giảm nhạy cảm được phê duyệt**. Không tự hạ nhãn chỉ vì đã `map`, băm hoặc tổng hợp.

Ví dụ, `COUNT(*) BY city` tưởng như vô danh; nếu một thành phố chỉ có một khách hàng trong tập dữ liệu, người có dữ liệu bổ sung vẫn có thể suy đoán. Tương tự, cột `emailHash` có thể liên kết nhiều bảng bằng cùng giá trị băm, nên vẫn cần phân loại.

## 8. Chọn kiểm soát theo mục đích xử lý

Phân loại có ích khi dẫn đến hành động cụ thể ở mỗi ranh giới:

| Biện pháp | Dùng khi nào | Điều cần nhớ |
| --- | --- | --- |
| **Data minimization** | Tác vụ chỉ cần vài trường | Loại bỏ dữ liệu không cần ngay sau khi nhận ở vùng tin cậy |
| **Masking/redaction** | Hiển thị, log, báo cáo cần giữ định dạng một phần | Không hiển thị dữ liệu gốc; masking không nhất thiết chống suy luận |
| **Pseudonymization** | Cần liên kết bản ghi mà hạn chế lộ định danh gốc | Khóa ánh xạ/token/HMAC phải được quản lý, quyền truy cập vẫn cần hạn chế |
| **Tokenization** | Thay bí mật bằng tham chiếu do dịch vụ chuyên trách quản lý | Token có thể vẫn nhạy cảm nếu cho phép thao tác hoặc truy hồi giá trị |
| **Mã hóa in transit/at rest** | Bảo vệ lúc truyền và lưu ở storage, checkpoint | Phải quản lý khóa, phân quyền và bảo vệ dữ liệu khi giải mã trong bộ nhớ |
| **RBAC/ABAC và policy tại sink** | Nhiều vai trò, môi trường, vùng dữ liệu | Mức nhạy cảm + mục đích + vai trò mới quyết định truy cập |
| **Retention và xóa** | Giảm tồn đọng sau khi hết mục đích | Áp dụng cả bản sao, state, checkpoint, DLQ và output trung gian |
| **Audit và alert** | Cần phát hiện vi phạm hoặc điều tra | Log metadata tối thiểu, hạn chế lộ payload và quyền xem log |

Không coi `SHA-256(email)` là bảo đảm ẩn danh: email có không gian đoán được và hash ổn định dễ bị dò hoặc đối chiếu. HMAC có khóa quản lý đúng cách có thể giảm nguy cơ dò từ điển khi cần khóa liên kết, nhưng giá trị HMAC ổn định vẫn là dữ liệu có thể liên kết, phải được phân loại. Việc xoay khóa HMAC còn ảnh hưởng đến phép join, deduplication, state và reprocessing.

**Ẩn danh (anonymization)** là mục tiêu mạnh hơn pseudonymization; cần xem xét khả năng nhận diện trực tiếp, gián tiếp, kết hợp nguồn khác và các hình thức suy luận. Không suy diễn rằng một thao tác kỹ thuật đơn lẻ đủ để hạ nhãn xuống `PUBLIC`.

## 9. Các vị trí dễ bỏ sót trong batch, streaming và hệ phân tán

### Batch và Java Collections/Stream API

Một job có thể ghi file tạm, dump heap, stack trace, file kết quả của partition hoặc cache. Lệnh `peek(System.out::println)` dùng khi debug thường vô tình lộ toàn bộ record. Các object Java có `toString()` tự sinh, kể cả record, có thể đưa email/token vào log nếu in trực tiếp.

Các bước `sorted`, `distinct`, `groupingBy`, `collect` có thể giữ nhiều bản ghi hoặc khóa trong bộ nhớ. Khi dữ liệu nhạy cảm có mặt trong những cấu trúc này, kiểm soát quyền chạy job, dump, storage trung gian và đầu ra debug là yêu cầu thực chất.

### Streaming, trạng thái và cửa sổ thời gian

State keyed theo `customerId`, bộ đệm join hai luồng, dữ liệu đến muộn và trạng thái cửa sổ đều có thể chứa dữ liệu cá nhân. State có thể được ghi thành checkpoint hoặc changelog, kể cả khi sink công khai chỉ xuất tổng hợp.

Phải phân loại cả:

- Khóa state, value state, list/map state, timer metadata có thông tin nhận diện.
- Checkpoint/savepoint, state backend, changelog và backup; điều chỉnh retention theo khả năng khôi phục.
- Event lỗi, retry queue, dead-letter queue, payload bị từ chối và replay log.
- Dữ liệu của worker khác sau rescale, khi pipeline chuyển key sang partition mới.

Khi cấu trúc event hoặc nhãn dữ liệu thay đổi, cả logic restore/replay cần được kiểm tra: một bản ghi cũ có thể được đọc lại với quy tắc xử lý mới; metadata phân loại không được thất lạc trong quá trình migration.

### Tính liên tục giữa các ranh giới

Một topic được gắn nhãn đúng ở nguồn không bảo đảm file CSV xuất ra từ job cũng được gắn nhãn. Mỗi lần vượt ranh giới (dịch vụ, máy, bucket, data warehouse, đối tác, môi trường dev/test) cần xác nhận nhãn và quyền nhận dữ liệu. Áp dụng mã hóa, quyền tối thiểu và policy enforcement ở nơi đọc, nơi xử lý, nơi lưu tạm và nơi xuất.

## 10. Quy trình triển khai thực tế

1. **Kiểm kê:** vẽ luồng dữ liệu từ nguồn đến mọi sink, kể cả nhánh lỗi, job backfill, log và checkpoint. Xác định data owner và mục đích của từng bước.
2. **Định nghĩa taxonomy:** thống nhất loại dữ liệu, mức nhạy cảm, chính sách và quy tắc khi chưa rõ nhãn; lưu trong catalog/schema được duyệt.
3. **Gắn nhãn tại ingest:** kiểm tra schema version, nhận diện trường và mẫu dữ liệu, đánh dấu nguồn tin cậy. Cô lập khi phát hiện trường lạ hoặc policy vi phạm.
4. **Giảm dữ liệu trước biến đổi:** chỉ giữ trường cần cho tác vụ trong vùng xử lý phù hợp; đừng đưa token hoặc email vào một job chỉ tính doanh thu sản phẩm.
5. **Lan truyền và xét lại nhãn:** bảo vệ các bước join, aggregate, window và output dẫn xuất; đánh giá rủi ro nhóm nhỏ hoặc dữ liệu liên kết.
6. **Kiểm soát sink và lưu trữ:** đối chiếu label với khả năng nhận của sink, quyền, mục đích, retention và địa điểm lưu; từ chối xuất nếu không phù hợp.
7. **Giám sát và kiểm chứng:** theo dõi drift, lỗi phân loại, trường bị từ chối, truy cập trái phép; kiểm tra lại khi thay schema hoặc chính sách.

Không dựa duy nhất vào một hàm Java để bảo đảm an ninh. Chính sách phải tồn tại tại nhiều lớp: cơ chế xác thực/ủy quyền, cấu hình storage, quản lý bí mật, quy trình duyệt schema, telemetry và kiểm thử tích hợp.

## 11. Bộ kiểm thử cho tính đúng đắn và bảo mật

| Tình huống | Kỳ vọng |
| --- | --- |
| Event đúng schema, đủ nhãn | Được xử lý đúng mục đích, chỉ trường cần thiết đi tiếp |
| Payload thêm `accessToken` hoặc trường lạ | Bị từ chối hoặc quarantine an toàn theo policy |
| Giá trị nhạy cảm nằm trong `note` | Bộ kiểm tra nội dung phát hiện/cách ly theo khả năng và chính sách đã xác nhận |
| Thiếu nhãn metadata hoặc version schema | Không tự coi là công khai |
| `join` tạo khả năng nhận diện mới | Nhãn và quyền đầu ra được đánh giá lại |
| Nhóm tổng hợp chỉ có một bản ghi | Không xuất theo policy bảo vệ nhóm nhỏ |
| Lỗi parsing hoặc retry | Không đưa raw token/email vào log hoặc queue mở quyền |
| Checkpoint, state, file spill, DLQ | Quyền truy cập, mã hóa và thời hạn lưu phù hợp |
| Nâng cấp schema hoặc replay event cũ | Nhãn được ánh xạ đúng, không hạ mức ngoài phê duyệt |
| Xuất sang sink không nhận dữ liệu `CONFIDENTIAL` | Sink hoặc bước enforcement chặn và có audit metadata |

Ngoài unit test, nên có integration test kiểm tra quyền thật của bucket/topic/database và dead-letter queue; rà log sau khi chạy một bộ sự kiện giả có gắn giá trị nhạy cảm mô phỏng; kiểm tra pipeline sau restart và thay đổi parallelism. Dùng dữ liệu tổng hợp trong test, không chép credentials hoặc dữ liệu khách hàng thật vào fixture.

### Checklist trước khi chạy job

- [ ] Mọi nguồn, trường, nhánh lỗi, trạng thái và sink đã có chủ sở hữu và chính sách phân loại.
- [ ] Quy tắc xử lý trường chưa rõ nhãn được định nghĩa và đã test.
- [ ] Dữ liệu không cần cho mục đích đã được loại khỏi phép biến đổi và state.
- [ ] Keyed state, checkpoint, log, DLQ, cache và output tạm có bảo vệ phù hợp.
- [ ] Các phép join và aggregate được đánh giá lại về khả năng nhận diện và suy luận.
- [ ] Sink chỉ nhận dữ liệu được phép theo nhãn, vai trò, mục đích và retention.
- [ ] Thay đổi schema, replay và backfill không khiến quy tắc phân loại bị bỏ qua.
- [ ] Người chịu trách nhiệm có thể kiểm tra nguồn gốc nhãn và giải thích quyết định cho phép/chặn.

## 12. Tình huống luyện tập

Một pipeline đọc hai topic:

- `orders`: `orderId`, `customerId`, `sku`, `amountCents`, `note`.
- `customer_profile`: `customerId`, `email`, `city`.

Yêu cầu nghiệp vụ là công bố **doanh thu tổng theo SKU mỗi ngày** cho nhóm vận hành, không cần danh tính khách hàng.

Hãy tự phân tích:

1. Trường nào được phép đi vào nhánh tính doanh thu? Có cần join `customer_profile` hay không?
2. `note` có thể chứa dữ liệu nhạy cảm nào? Nên đặt kiểm soát ở đâu trước khi `map` hoặc log?
3. Nếu `groupingBy(sku)` chứa những SKU chỉ bán cho một khách hàng, nhãn output có thể hạ xuống `PUBLIC` ngay không?
4. Khi worker streaming lưu `customerId` và `note` trong checkpoint, phải bảo vệ những thành phần nào?
5. Nếu ngày mai có thêm trường `paymentToken`, pipeline nên xử lý sự kiện như thế nào trước khi quy tắc phân loại được duyệt?

Phương án điển hình: nhận dữ liệu trong vùng tin cậy, xác minh nhãn, **không join profile khi không cần**, chỉ giữ `sku`, thời gian phục vụ nhóm ngày và `amountCents` trong bước tổng hợp có kiểm soát; đánh giá rủi ro nhóm nhỏ và kiểm tra quyền trước khi xuất. `note`, `email`, `customerId` và `paymentToken` không được đưa vào nhánh tính doanh thu nếu không có mục đích rõ ràng và policy cho phép.

## 13. Tổng kết

Phân loại dữ liệu nhạy cảm là **đầu vào của thiết kế pipeline**, liên quan trực tiếp đến việc dữ liệu được phép đi qua những bước nào và lưu ở đâu. Người xây dựng pipeline cần biết loại dữ liệu, mức nhạy cảm và mục đích xử lý, sau đó gắn nhãn từ ingest, giảm dữ liệu, duy trì/đánh giá nhãn qua các phép biến đổi và kiểm tra tại sink.

Đối với Java Collections, Stream API, batch và streaming phân tán, nguyên tắc chung là: **chỉ xử lý dữ liệu cần thiết trong phạm vi được cấp quyền, bảo vệ cả dữ liệu trung gian và kiểm thử rằng nhãn không mất đi qua join, aggregate, state, checkpoint hoặc replay**. Đây là nền tảng để các bước bảo mật phía sau hoạt động có căn cứ.
