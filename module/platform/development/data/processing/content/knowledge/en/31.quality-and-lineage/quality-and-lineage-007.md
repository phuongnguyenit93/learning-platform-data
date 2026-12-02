# Phân biệt cảnh báo chất lượng với điều kiện bắt buộc dừng

Một pipeline xử lý dữ liệu có thể đọc 100.000 đơn hàng, chuẩn hóa địa chỉ, lọc bản ghi lỗi, join với danh mục sản phẩm rồi tính doanh thu. Giả sử đầu vào có 0,5% khách hàng thiếu số điện thoại và có hai đơn hàng trùng mã giao dịch. Cả hai đều là vấn đề chất lượng dữ liệu, nhưng **không nhất thiết phải được xử lý theo cùng một cách**:

- Thiếu số điện thoại có thể chỉ cần phát cảnh báo nếu trường này là tùy chọn, không làm sai kết quả tính doanh thu.
- Trùng mã giao dịch có thể là **điều kiện bắt buộc dừng xuất bản kết quả** nếu bảng đích yêu cầu mỗi giao dịch duy nhất và dữ liệu trùng có nguy cơ làm tăng doanh thu hai lần.

Trong mô-đun **DATA_PROCESSING**, nơi pipeline sử dụng Java Collections và Stream API để chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, cần phân biệt giữa **quan sát chất lượng** và **quyết định có được phép tiếp tục**. Cùng một quy tắc kiểm tra có thể dẫn tới cảnh báo hoặc dừng, tùy hợp đồng dữ liệu, tác động nghiệp vụ và ngưỡng đã thống nhất.

Bài học thuộc chương **Chất lượng và truy vết**: ngoài việc đánh giá dữ liệu, ta cần ghi nhận *vì sao một lô được chấp nhận, bị cảnh báo hay bị chặn* và có thể lần theo nguồn gốc quyết định ấy.

## 1. Ba khái niệm nền tảng: phép kiểm tra, phát hiện và hành động

Đầu tiên, cần tách ba lớp thường bị gộp chung:

1. **Quality check (phép kiểm tra):** một quy tắc có thể đo hoặc kiểm chứng, ví dụ `orderId` không được rỗng, `amount >= 0`, tỷ lệ null của `phone` không quá 5%.
2. **Quality finding (kết quả phát hiện):** số liệu quan sát được, chẳng hạn 23/10.000 bản ghi thiếu `phone` hoặc có 12 khóa `orderId` bị trùng.
3. **Enforcement action (hành động áp dụng):** tiếp tục, cảnh báo, cô lập bản ghi lỗi, thử lại, dừng bước ghi đích hoặc dừng toàn bộ job.

Một **warning** là tín hiệu rằng dữ liệu hoặc trạng thái vận hành có vấn đề cần được chú ý, nhưng chính sách hiện tại vẫn cho phép một phạm vi xử lý nhất định tiếp tục. Một **hard stop** hay *quality gate bắt buộc dừng* là quyết định **không cho phép bước/phạm vi được bảo vệ tiếp tục** cho đến khi điều kiện chấp nhận được đáp ứng hoặc có quy trình ngoại lệ được phê duyệt.

> Không nên mặc định rằng mọi lần phát hiện lỗi ở một bản ghi đều phải làm chết toàn bộ pipeline. Cũng không nên mặc định cứ đưa bản ghi lỗi vào hàng đợi cách ly là toàn bộ batch có thể công bố thành công. **Hợp đồng chất lượng quyết định phạm vi ảnh hưởng và hành động.**

### Bốn trạng thái vận hành hữu ích

| Trạng thái | Ý nghĩa | Hành động điển hình |
| --- | --- | --- |
| **PASS** | Đạt tất cả quy tắc có hiệu lực. | Tiếp tục/cho phép xuất bản theo quy trình. |
| **WARN** | Có phát hiện cần theo dõi nhưng chưa vi phạm ngưỡng chặn. | Tiếp tục theo phạm vi cho phép, phát cảnh báo và theo dõi xu hướng. |
| **BLOCK** | Có vi phạm bắt buộc hoặc vượt ngưỡng dừng. | Không commit/publish dữ liệu chưa được chấp nhận; xử lý hoặc cách ly theo chính sách. |
| **UNKNOWN** | Không đủ bằng chứng để đánh giá, hoặc phép kiểm tra chưa chạy được. | Theo chính sách rủi ro: có thể chặn khi bắt buộc phải kiểm chứng, hoặc cảnh báo nếu phép kiểm tra không thiết yếu. |

`UNKNOWN` khác `PASS`: không đo được tỷ lệ bản ghi trùng không chứng minh rằng không có bản ghi trùng. Với các quy tắc đảm bảo an toàn tài chính, quyền truy cập hoặc ràng buộc dữ liệu bắt buộc, hệ thống thường cần **fail closed**: không cho xuất bản khi không đánh giá được.

## 2. Khi nào cảnh báo, khi nào phải dừng?

Quyết định phụ thuộc đồng thời vào **mức độ nghiêm trọng**, **phạm vi ảnh hưởng**, **khả năng phục hồi** và **hợp đồng dữ liệu**.

| Tiêu chí | Thiên về cảnh báo | Thiên về bắt buộc dừng |
| --- | --- | --- |
| Tác động nghiệp vụ | Giảm chất lượng phân tích phụ, không đổi kết quả cốt lõi. | Có thể sai số tiền, báo cáo tài chính, khóa tham chiếu hoặc quyền sử dụng dữ liệu. |
| Trường dữ liệu | Trường tùy chọn, có giá trị mặc định đã thống nhất. | Trường bắt buộc, khóa định danh, tham số tính toán quan trọng. |
| Tính đảo ngược | Có thể bổ sung dữ liệu sau mà không gây tác dụng phụ. | Ghi đích khó hoàn tác hoặc có thể kích hoạt hành động bên ngoài. |
| Mức vi phạm | Nằm trong dung sai đã định nghĩa và theo dõi được. | Bất kỳ vi phạm nào của quy tắc tuyệt đối, hoặc vượt ngưỡng chặn. |
| Khả năng kiểm chứng | Có đủ số liệu và mẫu lỗi để điều tra sau. | Không thể kiểm chứng một điều kiện bắt buộc; phát hiện thiếu metadata kiểm toán thiết yếu. |
| Phạm vi lỗi | Một số bản ghi có thể cách ly mà không làm sai dữ liệu còn lại. | Lỗi cấu trúc/schema, sai thứ tự join, nguồn không đáng tin khiến cả lô không thể diễn giải. |

**Một ví dụ phụ thuộc ngữ cảnh:** trường `email` trống có thể là cảnh báo đối với báo cáo doanh thu, nhưng là lỗi chặn đối với job gửi hóa đơn điện tử nếu hợp đồng yêu cầu địa chỉ email hợp lệ để giao chứng từ. Không nên gắn cố định một nhãn "nghiêm trọng" cho mọi hệ thống.

### Hard stop không nhất thiết dừng tiến trình JVM

Điều kiện bắt buộc dừng có thể áp dụng ở một trong nhiều ranh giới:

- **Record gate:** từ chối hoặc cách ly một bản ghi, trong khi các bản ghi hợp lệ vẫn được xử lý.
- **Chunk gate:** rollback/không commit nhóm bản ghi khi điều kiện của chunk không đạt.
- **Partition gate:** tạm dừng công bố kết quả của một phân vùng theo khách hàng, ngày hoặc nguồn.
- **Dataset/publication gate:** cho phép tiếp tục nhập vào vùng staging nhưng **không cho quảng bá phiên bản dữ liệu** thành phiên bản tin cậy.
- **Job gate:** dừng cả job khi vi phạm một hợp đồng bắt buộc liên quan toàn bộ dữ liệu.

Cần ghi rõ **dừng cái gì**, thay vì chỉ ghi “FAIL” chung chung. Ví dụ, giữ dịch vụ ingest tiếp tục nhận sự kiện vào vùng an toàn là một lựa chọn hợp lý, trong khi quality gate vẫn chặn việc cập nhật bảng doanh thu đã chứng nhận.

## 3. Thiết kế quality contract trước khi đặt ngưỡng

**Data quality contract** là thỏa thuận giữa nguồn, nhóm xử lý và người dùng dữ liệu về các đặc tính dữ liệu cần có. Tối thiểu, mỗi quy tắc nên có:

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| `ruleId` / phiên bản | Định danh ổn định để kiểm toán và so sánh qua thời gian. | `DQ-ORD-001 / v3`. |
| Đối tượng kiểm tra | Tập dữ liệu, schema, cột hoặc quan hệ được đo. | `sales_staging.order_id`. |
| Điều kiện và mẫu số | Phát biểu có thể kiểm chứng và cách tính. | `duplicate_count / examined_rows`. |
| Phạm vi/chu kỳ đánh giá | Khi nào và trên bao nhiêu dữ liệu. | Mỗi batch sau khi đọc hết tệp. |
| Ngưỡng warning | Thời điểm cần cảnh báo sớm. | Tỷ lệ null `phone` lớn hơn 2%. |
| Ngưỡng blocking | Thời điểm bị từ chối tiếp tục. | Tỷ lệ null `phone` lớn hơn 20%, nếu nghiệp vụ yêu cầu. |
| Tính bắt buộc | Quy tắc tuyệt đối hay cho phép dung sai. | Khóa giao dịch rỗng: không chấp nhận. |
| Hành động | Ghi log, cách ly, retry, chặn publish, dừng job. | Dừng bước ghi bảng chuẩn. |
| Chủ sở hữu / đường xử lý | Ai nhận cảnh báo và quyết định sửa. | Nhóm dữ liệu giao dịch. |
| Bằng chứng | Input version, bộ đếm, mẫu lỗi, lineage và trạng thái xử lý. | Run ID, checkpoint, tập bản ghi bị reject. |

Các ngưỡng phải dựa trên ý nghĩa nghiệp vụ, lịch sử dữ liệu, mức chấp nhận rủi ro và SLA, không chọn chỉ vì “tròn số”. Ngưỡng cho các quy tắc **bất biến** như khóa chính không rỗng có thể bằng 0; một số đặc tính **thống kê** như phân bố vùng địa lý có thể phù hợp hơn với cảnh báo xu hướng.

### Ví dụ ma trận quy tắc cho pipeline đơn hàng

| Rule | Điều kiện | Cảnh báo | Bắt buộc dừng | Hành động minh họa |
| --- | --- | --- | --- | --- |
| `DQ-01` Khóa giao dịch | `orderId` phải khác rỗng và duy nhất trong phạm vi hợp đồng. | Không áp dụng nếu ràng buộc tuyệt đối. | Có bất kỳ khóa rỗng/trùng nào trong tập dữ liệu chuẩn. | Chặn công bố tập kết quả; lưu khóa gây lỗi để điều tra. |
| `DQ-02` Giá trị tiền | `amount >= 0`; bản ghi sai có thể đưa vào quarantine. | Có bản ghi bị loại nhưng tỷ lệ không vượt 1%. | Tỷ lệ bị loại lớn hơn 1%. | Cách ly bản ghi sai; chặn batch nếu vượt ngưỡng. |
| `DQ-03` Trường liên hệ | `phone` có thể rỗng. | Tỷ lệ null lớn hơn 2%. | Không chặn theo hợp đồng báo cáo doanh thu hiện tại. | Cảnh báo; theo dõi tỷ lệ theo nguồn. |
| `DQ-04` Độ mới dữ liệu | Trễ so với mốc yêu cầu. | Trễ hơn 15 phút. | Trễ hơn 2 giờ đối với bản báo cáo có SLA này. | Cảnh báo sớm, chặn chứng nhận báo cáo quá hạn. |
| `DQ-05` Đối soát tổng tiền | Tổng đầu vào hợp lệ phải khớp tổng đầu ra theo quy tắc làm tròn. | Không thay thế được kiểm tra cứng. | Sai lệch vượt dung sai tiền tệ được phê duyệt. | Chặn công bố và điều tra bước filter/join/aggregate. |

Các giá trị 1%, 2%, 15 phút và 2 giờ **chỉ là ví dụ chính sách**, không phải ngưỡng mặc định của Java hay của bất kỳ framework nào. Cần ghi rõ cách tính: `> 1%` khác `>= 1%`, và 1% của 100 bản ghi khác 1% của một triệu bản ghi xét về tác động tuyệt đối.

## 4. Mô hình đánh giá: đo đạc → phân loại → quyết định → thực thi

```mermaid
flowchart TD
    A[Source / Batch / Stream] --> B[Chuẩn hóa và kiểm tra chất lượng]
    B --> C[Quality findings: count, ratio, evidence]
    C --> D{Vi phạm điều kiện bắt buộc?}
    D -->|Có| E[BLOCK: giữ ở staging / cách ly / dừng publish]
    D -->|Không| F{Vượt ngưỡng cảnh báo?}
    F -->|Có| G[WARN: tiếp tục theo chính sách + alert]
    F -->|Không| H[PASS: cho phép bước tiếp]
    E --> I[Audit / Lineage / Ownership]
    G --> I
    H --> I
```

Quy trình nên tách thành hai bước độc lập:

1. **Đánh giá thuần túy:** nhận dữ liệu, tính số liệu và tạo `QualityReport`; chưa ghi tác dụng phụ ra hệ thống đích.
2. **Thực thi quyết định:** quality gate đọc báo cáo, xét rule version và quyết định commit/publish, cách ly hoặc tạm dừng phạm vi được bảo vệ.

Nhờ vậy, cùng một phép kiểm tra có thể được dùng trong kiểm thử, monitoring, batch và bước kiểm chứng cuối kỳ. Phần kiểm tra không lén ghi dữ liệu trong lúc đang đánh giá; hành động dừng có thể được thử nghiệm riêng.

### Ưu tiên quyết định

Khi nhiều quy tắc cùng chạy, có thể dùng thứ tự:

```text
BLOCK > WARN > PASS
UNKNOWN -> quyết định theo chính sách fail-open / fail-closed đã công bố
```

Nếu 15 quy tắc PASS, 3 quy tắc WARN và 1 quy tắc BLOCK, **quyết định tổng phải là BLOCK** đối với phạm vi mà rule blocking áp dụng. Không được lấy trung bình severity hoặc cho phép quá bán quy tắc PASS để che lỗi bắt buộc.

Một quy tắc chỉ được **nâng hoặc hạ độ nghiêm trọng** bằng thay đổi policy có kiểm soát: ghi phiên bản, người phê duyệt, lý do và thời điểm hiệu lực. Không âm thầm tắt gate chỉ vì dữ liệu đầu vào đang xấu.

## 5. Ví dụ Java 17: tách quality findings khỏi quyết định xuất bản

Ví dụ dưới đây dùng Java Collections để đánh giá một batch đơn hàng **trước bước ghi đích**. Giả định hợp đồng:

- `orderId` rỗng hoặc trùng trong batch là vi phạm bắt buộc, dẫn đến `BLOCK`.
- `amount` rỗng hoặc âm là bản ghi cần loại khỏi tập chuẩn và đưa vào quarantine. Nếu tỷ lệ lỗi **lớn hơn 2%** toàn batch, kết quả là `BLOCK`; nếu nhỏ hơn hoặc bằng 2%, kết quả `WARN` và chỉ các bản ghi hợp lệ mới được phép ghi trong triển khai thật.
- `phone` rỗng là phát hiện cảnh báo, không tự chặn báo cáo doanh thu.
- Batch rỗng bị chặn trong ví dụ vì hệ thống đang mong đợi dữ liệu cho một kỳ đã lên lịch; ở hệ thống khác, lô rỗng có thể là trạng thái hợp lệ.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class QualityGateDemo {
    enum Decision { PASS, WARN, BLOCK }

    record OrderRow(String orderId, BigDecimal amount, String phone) {}

    record QualityReport(
            Decision decision,
            int examinedRows,
            int invalidAmounts,
            int missingPhones,
            int keyViolations,
            double invalidAmountRate,
            List<String> reasons) {}

    static QualityReport evaluate(
            List<OrderRow> rows, double maxInvalidAmountRate) {

        if (maxInvalidAmountRate < 0 || maxInvalidAmountRate > 1) {
            throw new IllegalArgumentException(
                    "maxInvalidAmountRate phải nằm trong [0, 1]");
        }

        if (rows.isEmpty()) {
            return new QualityReport(
                    Decision.BLOCK, 0, 0, 0, 0,
                    0.0, List.of("Batch rỗng, không thể xác nhận đầu vào"));
        }

        Set<String> seenKeys = new HashSet<>();
        int invalidAmounts = 0;
        int missingPhones = 0;
        int keyViolations = 0;

        for (OrderRow row : rows) {
            String key = row.orderId() == null
                    ? "" : row.orderId().trim();

            if (key.isEmpty() || !seenKeys.add(key)) {
                keyViolations++;
            }

            if (row.amount() == null || row.amount().signum() < 0) {
                invalidAmounts++;
            }

            if (row.phone() == null || row.phone().isBlank()) {
                missingPhones++;
            }
        }

        double invalidRate = (double) invalidAmounts / rows.size();
        List<String> reasons = new ArrayList<>();

        if (keyViolations > 0) {
            reasons.add("Khóa orderId rỗng hoặc trùng: " + keyViolations);
        }
        if (invalidAmounts > 0) {
            reasons.add("Amount không hợp lệ: " + invalidAmounts);
        }
        if (missingPhones > 0) {
            reasons.add("Thiếu phone: " + missingPhones);
        }

        Decision decision;
        if (keyViolations > 0 || invalidRate > maxInvalidAmountRate) {
            decision = Decision.BLOCK;
        } else if (invalidAmounts > 0 || missingPhones > 0) {
            decision = Decision.WARN;
        } else {
            decision = Decision.PASS;
        }

        return new QualityReport(
                decision, rows.size(), invalidAmounts,
                missingPhones, keyViolations, invalidRate,
                List.copyOf(reasons));
    }

    public static void main(String[] args) {
        List<OrderRow> clean = List.of(
                new OrderRow("O-1", new BigDecimal("120"), "0901000001"),
                new OrderRow("O-2", new BigDecimal("50"), "0901000002"));

        List<OrderRow> warning = List.of(
                new OrderRow("O-3", new BigDecimal("90"), null),
                new OrderRow("O-4", new BigDecimal("20"), "0901000004"));

        List<OrderRow> blocked = List.of(
                new OrderRow("O-5", new BigDecimal("90"), "0901000005"),
                new OrderRow("O-5", new BigDecimal("30"), "0901000006"));

        System.out.println(evaluate(clean, 0.02).decision());   // PASS
        System.out.println(evaluate(warning, 0.02).decision()); // WARN
        System.out.println(evaluate(blocked, 0.02).decision()); // BLOCK
    }
}
```

Ở đây, `evaluate` **chỉ tạo báo cáo**; chưa làm bước ghi dữ liệu hay cách ly bản ghi lỗi. Khi tích hợp vào pipeline thực tế:

1. Dựa trên `QualityReport` để phát sinh log/metric và ghi dữ liệu kiểm toán.
2. Khi `BLOCK`, không chạy bước xuất bản được bảo vệ; lưu tập đầu vào hoặc kết quả staging để điều tra.
3. Khi `WARN` do `amount` sai, **thực sự tách** bản ghi không hợp lệ vào quarantine và chỉ ghi phần được chấp nhận. Không được lấy nguyên danh sách đầu vào đem ghi vì kết quả gate cho phép tiếp tục.
4. Khi `PASS`, vẫn thực hiện các kiểm tra về transaction, schema và tính nhất quán đầu ra nếu nằm trong hợp đồng tổng thể.

### Vì sao không chỉ dùng `stream().filter(...)` rồi bỏ qua lỗi?

Đoạn mã sau có thể làm mất bằng chứng về dữ liệu bị loại:

```java
List<OrderRow> accepted = input.stream()
        .filter(row -> row.amount() != null
                && row.amount().signum() >= 0)
        .toList();
```

Nếu chỉ giữ `accepted` mà không ghi `input.size()`, số rejected, lý do rejected và bản ghi cần đối soát, ta không thể giải thích vì sao tổng đầu ra khác tổng đầu vào. Hãy xem việc lọc như **một quyết định có bằng chứng**, chứ không phải thao tác loại bỏ âm thầm.

Với tập dữ liệu lớn, không nhất thiết materialize toàn bộ đầu vào vào một `List`. Có thể kiểm tra theo chunk, partition, stream hay bảng staging; nhưng phải bảo đảm số liệu cuối cùng và quy tắc chặn ở mức toàn batch được đánh giá **trước khi công bố kết quả cuối cùng**.

## 6. Dung sai lỗi và error budget: tránh ngưỡng thiếu ngữ cảnh

Một tỷ lệ lỗi không nói hết câu chuyện. Giả sử số bản ghi lỗi là 10:

- Trong batch có 100 bản ghi, tỷ lệ lỗi là 10%.
- Trong batch có 1.000.000 bản ghi, tỷ lệ lỗi là 0,001%.

Mặc dù tỷ lệ khác nhau, một lỗi đơn lẻ ở quy tắc tuyệt đối như duplicate payment key vẫn có thể nguy hiểm. Ngược lại, với dữ liệu phân tích không quan trọng, một tỷ lệ null nhỏ có thể chỉ cần cảnh báo.

Một policy có thể dùng **ngưỡng kết hợp**:

```text
WARN  nếu invalid_count > 0 và invalid_rate <= 1%
BLOCK nếu invalid_rate > 1% hoặc invalid_count > 500
BLOCK nếu duplicate_payment_id > 0  (quy tắc tuyệt đối)
```

Đây là ví dụ minh họa, cần tùy chỉnh theo nghiệp vụ. Quy tắc phải ghi rõ:

- **Mẫu số:** số bản ghi đọc được, số bản ghi dự kiến, số bản ghi hợp lệ hay số bản ghi trong cửa sổ? Không được đổi mẫu số tùy tiện khi báo cáo.
- **Ranh giới:** mỗi tệp, mỗi job, mỗi partition, cửa sổ 5 phút hay ngày nghiệp vụ?
- **Cách đếm:** một bản ghi có hai lỗi được tính là một *invalid row* hay hai *violations*?
- **Trường hợp thiếu đầu vào:** batch có 0 bản ghi là hợp lệ, cảnh báo hay chặn?
- **Bước đo:** trước hay sau khi lọc, join và deduplicate? Các phép biến đổi làm thay đổi số lượng và ý nghĩa mẫu số.
- **Độ trễ dữ liệu:** dữ liệu chưa đến không đồng nghĩa dữ liệu thiếu vĩnh viễn.

### Cảnh báo sớm bằng nhiều mức ngưỡng

Ví dụ với freshness:

| Độ trễ tính từ mốc chờ dữ liệu | Quyết định | Lý do |
| --- | --- | --- |
| Dưới hoặc bằng 15 phút | PASS | Trong SLA giả định. |
| Trên 15 phút, đến 120 phút | WARN | Nguồn có dấu hiệu chậm; vẫn cho phép bước phụ thuộc chịu trễ. |
| Trên 120 phút | BLOCK | Không công bố báo cáo có cam kết độ mới theo hợp đồng. |

Nên có quy tắc chống rung (*hysteresis*) khi cảnh báo dựa trên phép đo biến động: chỉ bật cảnh báo sau nhiều kỳ vi phạm, chỉ tắt khi trở lại dưới một ngưỡng an toàn. Nhưng với **gate chặn bất biến** (như sai khóa thanh toán), không dùng hysteresis để trì hoãn phát hiện chỉ nhằm giảm cảnh báo.

## 7. Batch: kiểm tra trước commit và quản lý partial success

Trong batch ETL, dễ kiểm tra được **độ đầy đủ của cả lô** sau khi đọc xong nguồn. Một phương án phổ biến:

```mermaid
flowchart LR
    SRC[(Nguồn đã định danh)] --> RAW[Raw / staging]
    RAW --> CHECK[Kiểm tra schema, khóa, tỷ lệ lỗi]
    CHECK --> GATE{Quality gate}
    GATE -->|PASS / WARN| TRANSFORM[Chuẩn hóa / join / aggregate]
    TRANSFORM --> RECON[Đối soát tổng và số lượng]
    RECON --> PUB{Đủ điều kiện công bố?}
    PUB -->|Có| TARGET[(Bảng đích đã chứng nhận)]
    PUB -->|Không| HOLD[Giữ bản staging + báo lỗi]
    GATE -->|BLOCK| HOLD
    CHECK --> Q[(Quarantine + reason)]
```

**Lưu ý về thứ tự:** với nhiều bài toán cần kiểm tra lại sau biến đổi: dữ liệu trước join có thể đầy đủ, nhưng phép join một-nhiều làm nhân đôi bản ghi hoặc phép group-by làm sai tổng. Do đó thường có **gate trước xử lý** và **gate sau đối soát**, mỗi gate dựa trên hợp đồng riêng.

Đối với job cho phép skip một số bản ghi, cần ghi nhận cả số bản ghi chấp nhận và số bản ghi cách ly. Ví dụ:

```text
raw_rows       = 100000
accepted_rows  = 99700
rejected_rows  =   300
accepted + rejected = raw_rows
rejected_rate  = 0.30%

Business rule: cho phép reject <= 0.50%
Action: WARN + quarantine 300 bản ghi
Publish: chỉ 99.700 bản ghi hợp lệ, sau bước đối soát
```

Chỉ thực hiện công bố khi hoàn tất mọi điều kiện: số đếm nhất quán, kết quả đối soát đạt và writer đã commit thành công. Nếu commit nhiều chunk và một chunk cuối vi phạm blocking gate, **không mặc định dữ liệu ở các chunk trước được rollback**. Cần vùng staging, giao dịch/phiên bản xuất bản hoặc cờ chứng nhận dataset để tránh dữ liệu chưa đạt chất lượng bị đọc như dữ liệu cuối cùng.

### Hard stop và khả năng khởi động lại

- Lưu `runId`, `datasetVersion`, tham số job, vị trí/offset đã xử lý và lỗi gốc.
- Nếu phải chạy lại, xác định dữ liệu nào đã commit, dữ liệu nào còn đang staging và khóa idempotency để ngăn ghi trùng.
- Chỉ mở gate lại sau khi sửa dữ liệu nguồn hoặc rule policy theo quy trình có kiểm soát; giữ lịch sử lần đánh giá trước.
- Với giao dịch hay dữ liệu quan trọng, không sửa số liệu đầu ra trực tiếp để làm đẹp metric rồi ghi đè dấu vết nguồn gốc.

Spring Batch hoặc một orchestration engine có thể lưu trạng thái job, retry/skip và checkpoint. Tuy nhiên, **trạng thái Job COMPLETED không tự chứng minh dữ liệu đạt hợp đồng chất lượng**; cần gate/đối soát nghiệp vụ độc lập.

## 8. Streaming: gate theo sự kiện, cửa sổ và phân vùng

Với luồng sự kiện liên tục, không thể đợi “toàn bộ nguồn kết thúc” mới kiểm tra. Cần quyết định **ranh giới đánh giá**:

- **Per-event:** từ chối ngay sự kiện có schema/khóa không hợp lệ, chuyển vào dead-letter queue hoặc quarantine. Các sự kiện khác có thể tiếp tục.
- **Per-key hoặc per-partition:** chỉ đóng băng kết quả của khách hàng/nguồn có vấn đề, nếu hợp đồng cho phép.
- **Theo cửa sổ:** đo tỷ lệ lỗi của mỗi cửa sổ thời gian hoặc mỗi nhóm dữ liệu.
- **Theo dataset snapshot:** chặn việc công bố một snapshot đã tổng hợp từ luồng, dù ingest vẫn tiếp tục.
- **Toàn stream:** chỉ dừng job khi lỗi có tính hệ thống, không còn khả năng xử lý an toàn hoặc tiêu thụ tiếp sẽ làm sai dữ liệu ở quy mô lớn.

### Watermark và dữ liệu đến muộn

Ví dụ cần đo tỷ lệ sự kiện thiếu khóa theo cửa sổ **event time** 10:00–10:05. Sự kiện có thời gian nghiệp vụ 10:03 nhưng đến lúc 10:07 vẫn có thể thuộc cửa sổ 10:00–10:05. Vì thế:

- Định nghĩa cửa sổ và chính sách watermark/allowed lateness phù hợp SLA.
- Đặt quy tắc phát và sửa kết quả khi có dữ liệu đến muộn.
- Không tuyên bố tỷ lệ lỗi cuối cùng chỉ dựa trên số liệu cửa sổ còn chưa đóng.
- Theo dõi riêng *late events*, *dropped events* và *invalid events*: sự kiện đến muộn không nhất thiết là sự kiện sai về chất lượng.

Một quality gate nhìn vào dữ liệu chưa đầy đủ quá sớm có thể chặn nhầm. Ngược lại, chờ không giới hạn để có số liệu “tuyệt đối chính xác” sẽ làm tăng độ trễ đầu ra. Cần quyết định **độ trễ chấp nhận được** cho việc đánh giá.

### Backpressure và tín hiệu vận hành

Cảnh báo queue lag cao, tốc độ tiêu thụ thấp hoặc checkpoint lâu là **cảnh báo sức khỏe pipeline**. Chúng liên quan đến chất lượng đầu ra (ví dụ freshness) nhưng không phải lúc nào cũng là vi phạm nội dung dữ liệu. Nếu queue lag vượt giới hạn mà hệ thống không còn đáp ứng SLA bắt buộc, policy có thể chuyển từ WARN sang BLOCK việc công bố bản snapshot “mới nhất”.

Không nên liên tục kill/restart toàn bộ stream chỉ vì một bản ghi lỗi cố định. Với lỗi có thể cách ly, nên lưu raw event, lý do và offset vào DLQ rồi xử lý tiếp theo hợp đồng; chính sách retry cần có giới hạn để tránh kẹt một bản ghi *poison pill*.

## 9. Lineage và audit: giải thích vì sao một pipeline được phép chạy

**Data lineage** cho biết dữ liệu đầu ra đến từ những nguồn nào và đã đi qua các bước xử lý nào. Kết hợp với báo cáo chất lượng, lineage giúp trả lời:

- Batch này dùng phiên bản input nào, tệp/partition nào, offset nào?
- Quy tắc nào đánh giá, phiên bản policy nào được dùng?
- Có bao nhiêu bản ghi bị lọc, skip hoặc chuyển quarantine?
- Quyết định cuối là PASS, WARN hay BLOCK? Ai đã xác nhận việc xử lý?
- Bảng đích/partition nào nhận dữ liệu và trạng thái commit có thành công không?
- Sau khi sửa dữ liệu, một lần chạy lại có dùng cùng rule và nguồn không?

Một bản ghi audit có cấu trúc có thể như sau:

```json
{
  "runId": "daily-sales-2026-11-29-attempt-1",
  "dataset": "sales_staging",
  "inputVersion": "source-A:2026-11-29:hash-abc",
  "ruleId": "DQ-02",
  "ruleVersion": "v3",
  "scope": "batch:2026-11-29",
  "examinedRows": 100000,
  "invalidRows": 300,
  "invalidRate": 0.003,
  "warnThreshold": 0.0,
  "blockThreshold": 0.005,
  "decision": "WARN",
  "action": "QUARANTINE_INVALID_AND_CONTINUE",
  "quarantineRef": "quarantine/sales/2026-11-29",
  "outputCommit": "PENDING_RECONCILIATION"
}
```

Đây là ví dụ biểu diễn dữ liệu audit, không phải schema chuẩn bắt buộc. Giá trị `warnThreshold: 0.0` có nghĩa ví dụ cảnh báo khi có bất kỳ invalid row nào, còn `blockThreshold: 0.005` chặn khi tỷ lệ lớn hơn 0,5%.

**Lineage nên liên kết tới bằng chứng** chứ không sao chép dữ liệu nhạy cảm vào log. Với dữ liệu cá nhân, có thể dùng mã định danh, hash phù hợp, phân quyền và retention policy để hỗ trợ điều tra mà không lộ số điện thoại, email hoặc thông tin giao dịch.

### Khi có ngoại lệ nghiệp vụ

Đôi khi người chịu trách nhiệm dữ liệu chấp nhận phát hành dataset có cảnh báo cao hoặc xử lý trường hợp khẩn cấp. Nếu policy cho phép override, tối thiểu cần ghi lại:

1. Rule và finding bị override, dữ liệu/phiên bản bị ảnh hưởng.
2. Người hoặc hệ thống có thẩm quyền phê duyệt và lý do.
3. Thời gian hiệu lực, phạm vi và biện pháp giảm thiểu.
4. Kết quả đối soát sau khi phát hành hoặc kế hoạch sửa dữ liệu.

Không cho phép quy trình “sửa trực tiếp `status = PASS`” để che `BLOCK` trong audit. Kết quả kiểm tra gốc và quyết định ngoại lệ phải là hai thông tin tách biệt.

## 10. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đánh đồng mọi null với lỗi nghiêm trọng | Dừng lô không cần thiết hoặc loại bỏ dữ liệu hợp lệ. | Phân loại trường bắt buộc/tùy chọn theo hợp đồng. |
| Đánh đồng `WARN` với `PASS` | Người dùng không biết dữ liệu còn rủi ro. | Ghi cảnh báo, số liệu, chủ sở hữu và trạng thái xử lý. |
| Kiểm tra tỷ lệ lỗi mà không giữ mẫu số | Số liệu khó so sánh, ngưỡng có thể bị “lách” sau khi filter. | Ghi định nghĩa mẫu số, thời điểm kiểm tra và phạm vi. |
| Đặt gate sau khi đã ghi trực tiếp vào bảng đích | Phát hiện BLOCK quá muộn, khó thu hồi kết quả. | Dùng staging và cơ chế publish/commit có kiểm soát. |
| Dùng skip vô hạn cho mọi exception | Che giấu lỗi hệ thống, mất dữ liệu âm thầm. | Phân loại lỗi dữ liệu và lỗi hạ tầng, đặt skip/retry limit. |
| Tắt rule để giảm số lượng alert | Mất khả năng bảo vệ hợp đồng chất lượng. | Điều chỉnh policy có phiên bản và phê duyệt. |
| Chỉ lưu “job failed” | Không biết lỗi ở quy tắc hoặc bản ghi nào. | Log ruleId, nguồn, số liệu, runId và lineage. |
| Chặn toàn bộ streaming job vì một sự kiện xấu | Tăng backlog, gây gián đoạn không cần thiết. | Gate theo event/partition và DLQ khi hợp đồng cho phép. |
| Coi timeout khi kiểm tra là PASS | Có thể công bố dữ liệu chưa kiểm chứng. | Dùng `UNKNOWN` với chính sách fail-closed ở gate bắt buộc. |
| Mở lại job mà không đối soát kết quả đã ghi | Nguy cơ ghi trùng hoặc thiếu dữ liệu. | Lưu checkpoint, commit status và idempotency key. |

## 11. Tình huống tự kiểm tra

**Tình huống A.** Một báo cáo doanh thu có 5% bản ghi thiếu số điện thoại, nhưng phone là trường tùy chọn và báo cáo không dùng trường này để tính toán. Có cần dừng toàn bộ batch không?

**Gợi ý:** Không tự động dừng. Theo hợp đồng minh họa, cần tạo WARN, ghi tỷ lệ theo nguồn và xử lý cải thiện dữ liệu. Nếu job khác cần phone bắt buộc, chính sách của job đó có thể là BLOCK.

**Tình huống B.** Pipeline nhập 2 triệu đơn hàng, phát hiện 1 đơn hàng trùng mã thanh toán. Tỷ lệ trùng rất nhỏ. Có thể bỏ qua vì “dưới 1%” không?

**Gợi ý:** Không nếu khóa thanh toán duy nhất là ràng buộc tuyệt đối. Dung sai thống kê không thay thế hard invariant; cần cách ly/đối soát và chặn phạm vi xuất bản bị ảnh hưởng.

**Tình huống C.** Một job có hai phép kiểm tra: số điện thoại null 5% → WARN, đối soát tổng tiền không khớp → BLOCK. Quyết định cuối nên là gì?

**Gợi ý:** BLOCK đối với tập dữ liệu được bảo vệ; vẫn lưu cả phát hiện WARN và BLOCK để điều tra đầy đủ. Không bỏ qua kiểm tra blocking chỉ vì những kiểm tra khác đạt.

**Tình huống D.** Trong luồng Kafka, 10 sự kiện của cửa sổ 12:00–12:05 đến muộn sau khi hệ thống đã tính tỷ lệ lỗi. Có nên thay đổi số đo không?

**Gợi ý:** Phụ thuộc watermark, allowed lateness và chính sách phát lại/cập nhật kết quả. Cần ghi rõ số đo ở trạng thái tạm thời hay cuối cùng; không mặc định số liệu tại phút 12:05 là kết quả bất biến.

**Tình huống E.** Bộ kiểm tra uniqueness bị lỗi kết nối và không trả về kết quả, nhưng các phép kiểm tra khác PASS. Có được xuất bản dữ liệu tài chính không?

**Gợi ý:** Nếu uniqueness là ràng buộc bắt buộc, trạng thái là UNKNOWN và policy nên fail closed tại publication gate. Ghi nhận lỗi kiểm tra và thử lại; không tự chuyển UNKNOWN thành PASS.

## 12. Checklist thiết kế một quality gate đáng tin cậy

Trước khi cho pipeline dữ liệu đi vào vận hành, trả lời được các câu hỏi sau:

- **Contract:** rule nào bắt buộc, rule nào cảnh báo, ngưỡng là bao nhiêu, ai sở hữu?
- **Scope:** kiểm tra theo record, chunk, partition, batch hay cửa sổ? BLOCK chặn điều gì?
- **Measurement:** mẫu số, thời điểm đo, số đếm và xử lý các bản ghi lỗi có nhất quán không?
- **Action:** WARN đi tới hệ thống cảnh báo nào? BLOCK giữ dữ liệu ở đâu? Có quarantine và retry không?
- **Consistency:** dữ liệu đã ghi trước lúc gate thất bại được xử lý thế nào? Có staging/commit/idempotency?
- **Traceability:** có lưu `runId`, `ruleVersion`, input/output version, checkpoint, lý do và bằng chứng không?
- **Recovery:** ai xử lý vấn đề, khi nào kiểm tra lại và làm sao mở gate không gây ghi trùng?
- **Verification:** có kiểm thử cả PASS, WARN, BLOCK, UNKNOWN, dữ liệu đến muộn và lỗi hệ thống kiểm tra không?

**Ghi nhớ:** Một **cảnh báo chất lượng** giúp phát hiện và theo dõi rủi ro khi pipeline vẫn được phép tiếp tục trong phạm vi hợp đồng. Một **điều kiện bắt buộc dừng** là quality gate ngăn công bố hoặc xử lý tiếp dữ liệu có thể gây sai lệch không chấp nhận được. Sự khác biệt đến từ **hợp đồng, ngưỡng, mức tác động và ranh giới thực thi**, không chỉ từ tên lỗi. Để pipeline DATA_PROCESSING đáng tin cậy, mọi quyết định cần đi cùng số liệu, quarantine phù hợp, đối soát kết quả và lineage có thể kiểm chứng.

