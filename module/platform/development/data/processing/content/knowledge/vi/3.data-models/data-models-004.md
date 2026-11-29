# Phân biệt sự kiện thay đổi với trạng thái hiện tại

> **Chương:** Mô hình dữ liệu  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Phân biệt dữ liệu biểu diễn **một thay đổi đã xảy ra** với dữ liệu biểu diễn **giá trị hiện tại**; chọn đúng kiểu đầu vào cho pipeline chuẩn hóa, lọc, biến đổi, join và tổng hợp bằng Java Collections/Stream API; xây dựng trạng thái từ sự kiện và xử lý trùng, sai thứ tự, đến muộn, xóa, chạy lại trong batch, streaming và hệ phân tán.

Một đơn hàng có thể trải qua nhiều bước: được tạo, thanh toán, hủy, hoàn tiền. Dòng sự kiện kể **điều gì đã xảy ra qua thời gian**; bảng trạng thái cho biết **đơn hiện đang ở tình trạng nào** tại một thời điểm quan sát. Hai loại dữ liệu ấy đều hữu ích, nhưng dùng lẫn chúng dễ gây đếm trùng, tính sai doanh thu hoặc làm mất lịch sử thay đổi.

Ví dụ, hệ thống nhận hai thông điệp:

- 09:00: Đơn O-01 được tạo, số tiền 120.000 đồng.
- 09:05: Đơn O-01 được thanh toán, số tiền 120.000 đồng.

Đó là **hai sự kiện** nhưng chỉ là **một đơn hàng**. Nếu cộng số tiền của mọi sự kiện sẽ được 240.000 đồng — sai với mục đích tính giá trị đơn đã thanh toán hiện tại. Nếu nhìn bảng trạng thái đơn, O-01 có trạng thái PAID và số tiền 120.000 đồng. Nếu muốn phân tích thời gian từ lúc tạo đến lúc thanh toán, bảng trạng thái cuối cùng thường không đủ; cần lịch sử sự kiện hoặc dữ liệu lịch sử tương đương.

## 1. Hai mô hình trả lời hai câu hỏi khác nhau

### 1.1. Sự kiện thay đổi (change event)

Sự kiện thay đổi là một bản ghi về **một thay đổi hoặc sự kiện nghiệp vụ** xảy ra trong hệ thống. Trong nhiều thiết kế, bản ghi được xem là bất biến: nếu có sửa đổi nghiệp vụ, ta ghi thêm sự kiện thay vì viết đè sự kiện trước.

Ví dụ:

| eventId | orderId | version | eventTime (UTC) | change | Trạng thái sau thay đổi |
| --- | --- | ---: | --- | --- | --- |
| E-01 | O-01 | 1 | 09:00 | OrderCreated | CREATED |
| E-02 | O-01 | 2 | 09:05 | OrderPaid | PAID |
| E-03 | O-02 | 1 | 09:06 | OrderCreated | CREATED |
| E-04 | O-02 | 2 | 09:10 | OrderCancelled | CANCELLED |

Tính chất thường gặp:

- **Có danh tính sự kiện**, ví dụ eventId, để hỗ trợ phát hiện gửi lại.
- **Có định danh thực thể**, ví dụ orderId, cho biết bản ghi tác động lên đối tượng nào.
- **Có ý nghĩa thay đổi**: tên sự kiện, kiểu thao tác, dữ liệu trước/sau hoặc phần delta; cần đọc **hợp đồng payload** để biết chính xác.
- **Có ngữ cảnh thời gian và thứ tự**: event time, thời điểm ghi nhận, sequence/version hoặc offset tùy hệ thống.
- **Một thực thể có nhiều sự kiện**; số sự kiện không đồng nghĩa số thực thể.
- **Có thể đến trùng hoặc không theo thứ tự** so với nghiệp vụ khi truyền qua hàng đợi, retry hay nhiều partition.

Không phải mọi sự kiện đều chứa toàn bộ trạng thái. Một sự kiện kiểu “tăng số lượng thêm 2” có **delta**, trong khi một sự kiện kiểu “số lượng mới bằng 8” có **giá trị sau thay đổi**. Hai dạng này đòi hỏi quy tắc áp dụng khác nhau.

### 1.2. Trạng thái hiện tại (current state)

Trạng thái hiện tại là **hình ảnh mới nhất được xác nhận theo một phạm vi/cutoff cụ thể** của mỗi thực thể. Một bảng trạng thái đơn giản có thể là:

| orderId | version mới nhất | status | total |
| --- | ---: | --- | ---: |
| O-01 | 2 | PAID | 120.000 |
| O-02 | 2 | CANCELLED | 80.000 |

Mỗi orderId có **một dòng hiện hành** (hoặc không có dòng khi đã xóa), sau khi hợp nhất các thay đổi theo quy tắc. Một dòng có thể được cập nhật bằng thao tác upsert thay vì thêm dòng mới.

Trạng thái giúp trả lời “đơn O-01 bây giờ ra sao?”, “có bao nhiêu đơn đang thanh toán thành công?”, “tồn kho hiện tại là bao nhiêu?”. Nó **không tự kể** một trạng thái đã trải qua bao nhiêu lần chuyển đổi hoặc thời điểm mỗi chuyển đổi xảy ra.

**Lưu ý:** “Hiện tại” là khái niệm phụ thuộc **mốc quan sát**. Một bản snapshot được chụp lúc 09:07 có thể cho O-02 là CREATED; snapshot lúc 09:12 có thể cho O-02 là CANCELLED. Hai kết quả không mâu thuẫn nếu mốc thời gian khác nhau.

### 1.3. So sánh nhanh

| Tiêu chí | Sự kiện thay đổi | Trạng thái hiện tại |
| --- | --- | --- |
| Câu hỏi chính | Điều gì xảy ra, khi nào, theo thứ tự nào? | Mỗi thực thể đang có giá trị gì? |
| Mô hình dữ liệu | Nhiều bản ghi cho một thực thể | Một bản ghi mới nhất cho một thực thể/khóa |
| Kiểu ghi | Thường append; bổ sung sự kiện sửa | Upsert/replace hoặc delete |
| Khóa thường dùng | eventId, entityId, version | entityId, version hiện hành |
| Dùng cho | Audit, replay, thay đổi theo thời gian, tín hiệu cập nhật | Tra cứu, join với thông tin mới nhất, thống kê trạng thái |
| Trùng lặp | Một event có thể được phát lại | Nếu upsert đúng khóa/phiên bản, không phát sinh nhiều dòng trạng thái |
| Dữ liệu đến muộn | Cần xét thứ tự và lịch sử | Không được ghi đè bản mới bằng bản cũ |
| Khôi phục | Replay từ log đủ điều kiện | Khôi phục snapshot và cập nhật tiếp |
| Giới hạn | Dữ liệu có thể rất lớn, cần retention | Khó tái dựng lịch sử nếu chỉ giữ bản mới nhất |

## 2. Xác định rõ nghĩa của một thông điệp “thay đổi”

Nhìn thấy trường after hay operation = UPDATE chưa đủ để kết luận thuật toán áp dụng. Cần phân biệt các dạng sau:

| Dạng | Ví dụ | Quy tắc áp dụng |
| --- | --- | --- |
| **Sự kiện nghiệp vụ** | OrderPaid, OrderCancelled | Diễn giải theo nghiệp vụ; có thể cần kiểm tra trạng thái trước đó |
| **Full after-image** | orderId=O-01, version=2, status=PAID, total=120000 | Có thể thay thế projection cũ khi phiên bản mới hơn |
| **Partial patch** | orderId=O-01, version=2, status=PAID | Chỉ sửa trường có mặt; không coi trường vắng mặt là null |
| **Delta** | product=SP1, quantityDelta=-2 | Áp dụng phép biến đổi vào state trước; cần idempotency và đúng thứ tự |
| **CDC before/after** | before.status=CREATED, after.status=PAID | Có thể cập nhật projection và hiệu chỉnh aggregate theo giá trị cũ/mới |
| **Tombstone / delete** | orderId=O-01, operation=DELETE, version=3 | Xóa hoặc đánh dấu đã xóa; cần giữ đủ thông tin phiên bản để ngăn hồi sinh dữ liệu cũ |

**CDC (Change Data Capture)** thường lấy thay đổi từ cơ sở dữ liệu nguồn, có thể ghi nhận INSERT/UPDATE/DELETE cùng before/after tùy công cụ và cấu hình. Nó phản ánh thao tác lưu trữ; một lần UPDATE của bảng không nhất thiết là một sự kiện nghiệp vụ độc lập. Ngược lại, sự kiện nghiệp vụ “OrderPaid” có ý nghĩa miền nghiệp vụ ngay cả khi thao tác lưu trữ bên dưới gồm nhiều câu lệnh SQL.

**Event sourcing** là cách thiết kế trong đó sự kiện được xem là nguồn dữ liệu để tái tạo state theo quy tắc nghiệp vụ. Có một luồng CDC không đồng nghĩa ứng dụng đang dùng event sourcing; cũng không bảo đảm mọi sự kiện nghiệp vụ hoặc tất cả phiên bản trước đây đều được lưu đủ lâu để replay.

### Mẫu sự kiện dạng full after-image

~~~json
{
  "eventId": "E-02",
  "orderId": "O-01",
  "version": 2,
  "eventTime": "2026-11-29T09:05:00Z",
  "type": "OrderPaid",
  "after": {
    "status": "PAID",
    "total": "120000"
  }
}
~~~

Hợp đồng ở ví dụ này quy định trường after luôn chứa **đầy đủ các trường cần để dựng projection hiện tại**: status và total. Nếu payload chỉ là một patch, việc chọn thông điệp có version lớn nhất **không đủ** để dựng trạng thái vì các trường khác có thể bị thiếu.

## 3. Từ lịch sử thay đổi tới trạng thái: phép materialize

**Materialization** là việc biến luồng sự kiện thành bảng trạng thái có thể tra cứu hoặc tính toán nhanh. Có thể hình dung:

~~~mermaid
flowchart LR
    A["Dòng thay đổi append-only"] --> B["Chuẩn hóa và kiểm tra hợp đồng"]
    B --> C["Khử trùng lặp eventId"]
    C --> D["Xác định thứ tự/version theo entityId"]
    D --> E["Áp dụng thay đổi vào state"]
    E --> F["Bảng trạng thái theo orderId"]
    E --> G["Cập nhật aggregate / projection"]
    B --> H["Sự kiện lỗi / cách ly"]
    E --> I["Checkpoint và giám sát"]
~~~

Về mặt khái niệm, với tập sự kiện của một đơn:

\[
S_{n} = apply(S_{n-1}, e_n)
\]

Ở đây \(S_n\) là trạng thái sau thay đổi thứ n và \(apply\) phụ thuộc loại event. Với full after-image, có thể chọn projection mới nhất theo version. Với delta, thường phải áp dụng **từng thay đổi hợp lệ theo đúng thứ tự** để có trạng thái đúng.

### Quy tắc xử lý cơ bản

1. **Kiểm tra eventId và entityId.** Nếu thiếu danh tính, không tự đoán bản ghi nào là bản gửi lại.
2. **Kiểm tra schema.** Phiên bản schema, kiểu dữ liệu, đơn vị, tiền tệ và các trường bắt buộc phải rõ ràng.
3. **Chống trùng.** Nếu eventId xuất hiện lại với payload y hệt, bỏ qua lần phát lại; nếu cùng eventId mà nội dung mâu thuẫn, đánh dấu lỗi dữ liệu.
4. **Chọn thứ tự đáng tin cậy theo thực thể.** Có thể dùng version tăng đơn điệu do nguồn kiểm soát hoặc log sequence có bảo đảm phù hợp. Thời điểm eventTime một mình không luôn xác định thứ tự nghiệp vụ.
5. **Áp dụng đúng ngữ nghĩa payload.** Full after-image cập nhật state; partial patch cần giữ trường cũ; delta cần biến đổi state; delete phải loại bỏ hoặc đánh dấu xóa.
6. **Xuất trạng thái và số liệu phái sinh.** Hỗ trợ rollback/correction nếu trước đó đã công bố aggregate khác.
7. **Lưu state và tiến độ nhất quán.** Sau crash, replay không làm tính lặp hay đánh mất các thay đổi đã được xác nhận.

## 4. Ví dụ Java 17: dựng current state từ after-image

Giả sử mỗi OrderChange chứa **đầy đủ projection** của đơn sau thay đổi: status và total. Mỗi orderId có version tăng đơn điệu và không có hai nội dung hợp lệ khác nhau cho cùng version. Trong hợp đồng này, để lấy trạng thái hiện hành có thể chọn thay đổi có version cao nhất, bất kể thứ tự nhận thông điệp.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class CurrentOrderStateDemo {
    enum Status { CREATED, PAID, CANCELLED }

    record OrderChange(
            String eventId,
            String orderId,
            long version,
            Instant eventTime,
            Status afterStatus,
            BigDecimal total) {

        OrderChange {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(eventTime);
            Objects.requireNonNull(afterStatus);
            Objects.requireNonNull(total);
            if (eventId.isBlank() || orderId.isBlank()
                    || version < 1 || total.signum() < 0) {
                throw new IllegalArgumentException("Invalid change");
            }
        }
    }

    static Map<String, OrderChange> materialize(
            List<OrderChange> changes) {

        // Bước 1: phát lại cùng eventId và cùng payload chỉ tính một lần.
        // Cùng eventId nhưng payload khác nhau là xung đột.
        Map<String, OrderChange> unique = changes.stream()
            .collect(Collectors.toMap(
                OrderChange::eventId,
                Function.identity(),
                (a, b) -> {
                    if (!a.equals(b)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + a.eventId()
                        );
                    }
                    return a;
                },
                LinkedHashMap::new
            ));

        // Bước 2: full after-image, chọn version mới nhất cho mỗi order.
        // Hai sự kiện khác nhau cùng order/version là vi phạm hợp đồng.
        return unique.values().stream()
            .collect(Collectors.toMap(
                OrderChange::orderId,
                Function.identity(),
                (a, b) -> {
                    if (a.version() == b.version()) {
                        throw new IllegalStateException(
                            "Conflicting order/version: "
                                + a.orderId() + "/" + a.version()
                        );
                    }
                    return a.version() > b.version() ? a : b;
                },
                TreeMap::new
            ));
    }

    public static void main(String[] args) {
        List<OrderChange> changes = List.of(
            new OrderChange("E1", "O1", 1,
                Instant.parse("2026-11-29T09:00:00Z"),
                Status.CREATED, new BigDecimal("120.00")),
            new OrderChange("E4", "O2", 2,
                Instant.parse("2026-11-29T09:10:00Z"),
                Status.CANCELLED, new BigDecimal("80.00")),
            new OrderChange("E2", "O1", 2,
                Instant.parse("2026-11-29T09:05:00Z"),
                Status.PAID, new BigDecimal("120.00")),
            new OrderChange("E3", "O2", 1,
                Instant.parse("2026-11-29T09:06:00Z"),
                Status.CREATED, new BigDecimal("80.00")),
            new OrderChange("E5", "O3", 1,
                Instant.parse("2026-11-29T09:08:00Z"),
                Status.PAID, new BigDecimal("30.00")),
            // Hàng đợi gửi lại E2: cùng eventId, cùng toàn bộ payload.
            new OrderChange("E2", "O1", 2,
                Instant.parse("2026-11-29T09:05:00Z"),
                Status.PAID, new BigDecimal("120.00"))
        );

        Map<String, OrderChange> current = materialize(changes);

        // Đây là tổng giá trị của đơn có trạng thái PAID hiện tại,
        // chưa phải mô hình đầy đủ của doanh thu kế toán.
        BigDecimal currentlyPaidTotal = current.values().stream()
            .filter(order -> order.afterStatus() == Status.PAID)
            .map(OrderChange::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long rawPaidChangeCount = changes.stream()
            .filter(e -> e.afterStatus() == Status.PAID)
            .count();

        System.out.println("Current orders = " + current.size());
        System.out.println("Raw PAID changes = " + rawPaidChangeCount);
        System.out.println("Paid current total = " + currentlyPaidTotal);
    }
}
~~~

Kết quả:

~~~text
Current orders = 3
Raw PAID changes = 3
Paid current total = 150.00
~~~

**Giải thích:** Dòng O2 version 2 đến trước version 1, nhưng trạng thái cuối vẫn là CANCELLED. Dòng E2 được gửi hai lần; bản lặp không tạo đơn thứ hai. Số raw PAID changes bằng 3 vì E2 có mặt hai lần và E5 một lần, còn giá trị PAID từ **trạng thái mỗi đơn hiện tại** chỉ là 120.00 + 30.00 = 150.00.

Ví dụ xử lý được **các bản full after-image có version đáng tin cậy** trên một danh sách hữu hạn. Nó không suy ra version bị thiếu; nếu bản mới nhất thất lạc, state vẫn có thể cũ dù hàm trả kết quả hợp lệ. Nó cũng không dựng được projection thiếu trường nếu sự kiện là partial patch hay delta.

### Lưu ý khi dùng Java Collections và Stream API

- **Collectors.toMap** áp dụng phép gộp khi trùng khóa. Phải đưa ra chính sách rõ ràng cho trường hợp hai eventId trùng nhưng payload khác, và cùng orderId/version khác nhau.
- **TreeMap** trong ví dụ chỉ giúp đầu ra theo thứ tự orderId khi in/kiểm thử; thứ tự sắp xếp khóa không phải thứ tự thời gian sự kiện.
- **Stream API** hỗ trợ thao tác map, filter, groupingBy, reducing trên collection hữu hạn; bản thân nó không cung cấp checkpoint, state bền vững, watermark hay bảo đảm giao nhận kiểu hệ streaming.
- **BigDecimal** được dùng để giữ giá trị thập phân, nhưng ứng dụng vẫn cần hợp đồng currency/scale/rounding cho tiền thật.
- **Tổng đơn hiện ở PAID** không đồng nhất với tổng doanh thu đã ghi nhận trong sổ cái: hoàn tiền, chuyển trạng thái, ghi nhận doanh thu hay giao dịch chỉnh sửa có thể có nghiệp vụ riêng. Dùng event thanh toán/hoàn tiền hoặc ledger đã chuẩn hóa nếu mục tiêu là kế toán.

## 5. Vì sao không thể chọn version lớn nhất với delta?

Giả sử một mặt hàng tồn kho ban đầu là 10. Hệ thống gửi:

| Version | Delta | Ý nghĩa | Tồn sau khi áp dụng |
| --- | ---: | --- | ---: |
| 1 | +5 | Nhập thêm 5 | 15 |
| 2 | -3 | Xuất 3 | 12 |
| 3 | -2 | Xuất 2 | 10 |

Nếu lấy **duy nhất version 3** rồi xem delta -2 là trạng thái cuối, kết quả vô nghĩa. Phải bắt đầu từ một snapshot có cơ sở rồi áp dụng các delta đúng thứ tự và đúng một lần:

\[
quantity_{\text{final}} = quantity_{\text{base}} + \sum_{v=1}^{3}\Delta_v
\]

Với delta:

- Không được bỏ một version bị thiếu; nếu còn thiếu version 2, giá trị sau version 3 không thể được xác nhận là đúng.
- Không được áp dụng lại cùng một event delta khi retry; nếu không, tồn kho bị trừ/cộng thêm lần nữa.
- Với phép biến đổi **không giao hoán**, như “đặt giá bán bằng x”, “giảm giá 10%” và “làm tròn”, thứ tự còn quan trọng hơn phép cộng.
- Nếu nhận version 3 trước version 2, có thể buffer/chờ sự kiện thiếu, yêu cầu khôi phục từ nguồn, hoặc đọc snapshot mới hơn. Không tự gắn version 3 lên state hiện hành khi chưa chắc quy tắc áp dụng cho phép.
- Nếu cần state ở version 3, có thể dùng **snapshot tại version 2 + delta version 3**. Snapshot phải ghi rõ version/cutoff, không chỉ giá trị quantity.

Đây là sự khác biệt nền tảng giữa **full state replacement** và **state transition**.

## 6. Một thay đổi trạng thái có thể làm thay đổi aggregate đã công bố

Giả sử dashboard hiển thị tổng giá trị của các đơn **hiện đang PAID**. Khi O1 chuyển từ CREATED sang PAID, tổng cần cộng thêm 120. Khi một đơn khác chuyển từ PAID sang CANCELLED, tổng cần giảm đi giá trị cũ của đơn ấy. Nếu chỉ cộng 120 mỗi lần thấy thông điệp mang status PAID, hệ thống có thể sai vì gửi lại thông điệp hoặc có thay đổi tiếp theo.

Công thức cập nhật an toàn theo **old state → new state** cho aggregate đơn hiện PAID:

\[
\Delta A =
\begin{cases}
-amount_{old} & \text{nếu old.status=PAID}\\
0 & \text{trường hợp khác}
\end{cases}
+
\begin{cases}
amount_{new} & \text{nếu new.status=PAID}\\
0 & \text{trường hợp khác}
\end{cases}
\]

Cách nhìn này gọi là **retraction + addition**: rút tác động cũ và đưa tác động mới vào tổng. Với khóa khác, ví dụ tổng theo từng sản phẩm, thay đổi productId còn phải rút tổng ở **nhóm cũ** và cộng vào **nhóm mới**.

| Old state | New state | Cách sửa tổng đơn PAID |
| --- | --- | --- |
| Không tồn tại | PAID 120 | +120 |
| CREATED 120 | PAID 120 | +120 |
| PAID 120 | PAID 150 | -120 + 150 = +30 |
| PAID 120 | CANCELLED 120 | -120 |
| CANCELLED 120 | PAID 120 | +120 |
| PAID 120 | PAID 120 (event lặp) | 0, vì bỏ bản lặp |
| PAID 120 | Deleted | -120 và xử lý dấu xóa |

Ở đây chính sách “canceled đơn → không còn tính vào tổng đang PAID” là một **định nghĩa cho ví dụ**. Hệ thống tài chính thật có thể giữ nguyên doanh thu đã ghi nhận và phát sinh sự kiện hoàn tiền/đảo bút toán. Không được áp công thức này thay thế hợp đồng kế toán.

### Join có thể phải dùng trạng thái lịch sử

Giả sử sự kiện giao dịch được ghi lúc 09:00, sản phẩm đổi danh mục lúc 10:00, và báo cáo theo danh mục được tính lại lúc 11:00. Join với bảng **danh mục hiện tại** có thể khiến giao dịch 09:00 được gắn danh mục mới. Nếu yêu cầu “danh mục tại thời điểm giao dịch”, cần **temporal/as-of join** theo khoảng hiệu lực hoặc snapshot phù hợp.

Câu hỏi cần chốt: báo cáo mô tả “đơn thuộc danh mục *hiện nay*” hay “đơn thuộc danh mục *khi phát sinh*”? Cả hai có thể đúng theo hợp đồng riêng, nhưng không được chọn ngầm.

## 7. Thứ tự, thời gian và dữ liệu đến muộn

Một change event có thể mang nhiều mốc:

| Trường | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| eventTime / occurredAt | Thời điểm nghiệp vụ phát sinh | Window theo event time, báo cáo lịch sử |
| recordedAt | Thời điểm nguồn ghi nhận | Audit độ trễ ghi nhận |
| ingestedAt | Thời điểm pipeline tiếp nhận | Theo dõi vận chuyển, ingest lag |
| processing time | Thời điểm worker xử lý | Đo trễ xử lý, timeout |
| version/sequence | Thứ tự thay đổi theo thực thể do nguồn cung cấp | Chọn/áp dụng trạng thái mới nhất |
| offset/partition | Vị trí trong log phân vùng | Replay, checkpoint, quản lý tiến độ |

**Không mặc định eventTime là tiêu chí “lần cập nhật mới nhất”.** Đồng hồ các nguồn có thể lệch, bản ghi được ghi muộn, eventTime giống nhau, hoặc có chỉnh sửa hồi tố. Đối với state, version/sequence có bảo đảm trên cùng entity thường đáng tin hơn. Nếu nguồn không cung cấp thứ tự cần thiết, phải thiết kế chính sách giải quyết xung đột và thừa nhận giới hạn.

### Window theo event time khác với bảng trạng thái hiện tại

Hai câu hỏi dưới đây cần hai cách tính:

1. **“Có bao nhiêu lần đơn đổi sang PAID trong khoảng [09:00, 10:00)?”** Đếm sự kiện chuyển đổi hợp lệ phát sinh trong cửa sổ, kèm chính sách dedup và correction.
2. **“Đến cuối 10:00 có bao nhiêu đơn đang PAID?”** Dựng trạng thái **tại cutoff 10:00** rồi đếm số đơn PAID, có tính các thay đổi tạo, hủy hoặc đổi trạng thái trước cutoff.

Đếm event theo window không tự bằng đếm state ở cuối window. Một đơn có thể PAID hai lần sau khi được mở lại; event count = 2, số đơn hiện PAID = 1.

Với streaming, **watermark** là một ước lượng tiến độ event time dùng để kích hoạt/chốt cửa sổ theo chính sách, không phải bằng chứng đã nhận đủ mọi thay đổi. Nếu late event làm thay đổi state quá khứ, báo cáo có thể cần phát bản sửa, cập nhật upsert hoặc ghi một luồng correction riêng.

## 8. Xóa dữ liệu: delete không chỉ là “không thấy dòng”

Khi đơn hoặc khách hàng bị xóa tại nguồn, hệ thống nhận dữ liệu có thể cần một **tombstone** — tín hiệu theo khóa rằng thực thể đã bị xóa.

Ví dụ:

~~~json
{
  "eventId": "E-10",
  "orderId": "O-02",
  "version": 3,
  "operation": "DELETE",
  "eventTime": "2026-11-29T09:12:00Z"
}
~~~

Nếu xóa ngay dòng O-02 mà không giữ thông tin version/cutoff, một bản UPDATE version 2 đến chậm có thể làm **hồi sinh** dòng cũ. Có thể lưu **dấu xóa kèm version 3** đủ lâu để chặn điều này, hoặc dựa vào cơ chế ordering/compaction có bảo đảm thích hợp. TTL của tombstone phải được chọn theo phạm vi replay và độ trễ có thể xảy ra.

Trong một số hệ thống log dạng compacted, một **tombstone record** còn có định dạng riêng như giá trị null theo khóa; ý nghĩa và thời gian giữ phải đọc theo hợp đồng của hệ thống nguồn. Không dùng một biểu diễn delete cho mọi hệ mà không kiểm tra.

Nếu có chính sách xóa dữ liệu cá nhân, việc giữ event lịch sử, snapshot và bản sao phục hồi còn phải tuân thủ quy tắc lưu giữ/xóa phù hợp. Chỉ xóa ở bảng current state chưa đủ để xóa mọi dấu vết trong các kho phụ thuộc.

## 9. Batch và streaming: cách xây projection khác nhau

### 9.1. Batch: dựng lại từ một tập thay đổi hữu hạn

Một job batch có thể:

1. Chọn snapshot ban đầu tại version/cutoff đã biết.
2. Đọc các change event trong phạm vi tương ứng, kiểm tra schema và lọc bản ghi lỗi.
3. Dedup theo eventId, kiểm soát version/sequence, áp dụng đúng kiểu event.
4. Dựng current state hoặc state tại một thời điểm.
5. Join tham chiếu theo đúng nghĩa hiện tại/lịch sử, sau đó grouping và tổng hợp.
6. Đối soát tổng bản ghi đọc, hợp lệ, lặp, lỗi, xóa và số entity ở đầu ra.
7. Ghi ra snapshot mới một cách có thể chạy lại an toàn.

**Kết quả lặp lại được** khi đầu vào, snapshot khởi tạo, quy tắc chuẩn hóa, dữ liệu tham chiếu và cutoff giống nhau. Dựng current state từ chỉ một phần event log mà không có snapshot nền thường không đủ.

### 9.2. Streaming: cập nhật projection liên tục

Streaming thường giữ một **state store theo entityId**. Mỗi event mới cập nhật state và có thể phát một thay đổi đến sink dạng upsert.

~~~mermaid
flowchart TB
    A["Nguồn: CDC / business events"] --> B["Parse, schema validation"]
    B --> C["Dedup + kiểm tra version"]
    C --> D["State store theo entityId"]
    D --> E["Changelog trạng thái"]
    E --> F["Upsert sink: current state"]
    E --> G["Sửa aggregate theo old → new"]
    C --> H["Late/conflict/dead-letter"]
    D --> I["Checkpoint / snapshot"]
~~~

Cần đặc biệt chú ý:

- **At-least-once delivery:** Một event có thể phát lại khi retry. Dedup/state version và sink idempotent giúp tránh tác động lặp.
- **Checkpoint:** State và vị trí đọc phải khôi phục nhất quán; nếu đã ghi đầu ra nhưng chưa xác nhận offset, khởi động lại không được tạo hai lần cùng tác động.
- **Backpressure:** Khi sink chậm, hàng đợi/state có thể tăng. Dùng giới hạn lưu đệm và điều tiết nguồn theo khả năng hệ thống.
- **Retention và TTL:** Dữ liệu khử trùng lặp lưu quá ngắn có thể khiến replay cũ bị áp lại. Với full after-image, kiểm tra version có thể chặn bản cũ; với delta, còn phải bảo vệ việc áp dụng đúng một lần.
- **Đến muộn:** Chính sách xử lý phải khác nhau giữa “bản after-image cũ hơn state” và “delta bị thiếu trong chuỗi”.
- **Phân vùng:** Nếu thứ tự cần bảo đảm theo orderId, chọn partition key/ordering thích hợp để các cập nhật cùng đơn được xử lý nhất quán; xử lý phân tán không mặc định cung cấp thứ tự toàn cục.

### 9.3. Snapshot + changelog

Một snapshot tại version \(v\) cùng **các thay đổi sau v** có thể giảm chi phí tái dựng state. Tuy nhiên phải xác định ranh giới chụp snapshot và bắt đầu đọc changelog **một cách nhất quán**, để không bỏ sót hoặc áp trùng thay đổi xảy ra ngay lúc chuyển tiếp.

Snapshot chỉ chứa **state ở cutoff**. Changelog chứa **các thay đổi sau cutoff**. Nếu cần trạng thái lịch sử trước cutoff hoặc thời gian chuyển trạng thái, phải giữ thêm lịch sử/temporal table hoặc sự kiện đủ lâu theo yêu cầu.

## 10. Khử trùng lặp, replay và kiểm chứng tính đúng

Đừng đánh đồng ba khóa:

- **eventId:** định danh duy nhất của một thông điệp thay đổi logic, dùng để dedup bản phát lại.
- **entityId:** định danh thực thể có nhiều thay đổi, dùng để materialize state.
- **version/sequence:** thứ tự thay đổi **trong phạm vi entity hoặc nguồn có quy ước rõ**, dùng để chặn bản cũ, phát hiện xung đột hoặc áp delta theo chuỗi.

Để kiểm tra một pipeline:

| Trường hợp | Kết quả mong đợi với full after-image | Kết quả mong đợi với delta |
| --- | --- | --- |
| EventId lặp, payload giống nhau | Không tăng thêm thực thể hoặc aggregate | Không cộng/trừ lần thứ hai |
| EventId lặp, payload khác | Báo xung đột | Báo xung đột |
| Version 3 đến trước version 2 | Không ghi đè version 3 bằng 2 | Chờ/bổ sung version thiếu hoặc replay theo thứ tự |
| Hai payload khác nhau cùng entity/version | Báo xung đột dữ liệu | Báo xung đột dữ liệu |
| Bản ghi thiếu schema field | Cách ly hoặc áp theo quy tắc version/schema | Cách ly; không tự xem thành delta bằng 0 |
| DELETE mới hơn UPDATE | Giữ trạng thái xóa; không hồi sinh | Áp delete theo hợp đồng và bảo vệ phiên bản |
| Crash sau khi ghi sink | Replay không làm nhân đôi hiệu lực | Replay không áp lại delta |
| Chỉ có snapshot cũ, thiếu changelog | Kết quả chưa đủ mới; đánh dấu incompleteness | Không được tuyên bố state cuối chính xác |

### Bài kiểm chứng với dữ liệu mẫu

Dùng các sự kiện Java ở phần 4 làm **bộ dữ liệu chuẩn**. Các bất biến cần kiểm tra:

- Có 6 thông điệp đầu vào, 5 eventId duy nhất, 3 orderId duy nhất.
- Trạng thái cuối: O1 = PAID/v2, O2 = CANCELLED/v2, O3 = PAID/v1.
- Tổng giá trị đơn có trạng thái PAID ở projection = 150.00.
- Thay đổi thứ tự nhận các after-image (mà không đổi eventId/payload) vẫn cho cùng projection.
- Gửi lại E2 không tăng tổng; đổi payload của E2 mà giữ eventId phải bị phát hiện.
- Thay O2 version 2 bằng một bản version 3 hợp lệ sẽ cập nhật state theo bản mới.
- Nếu thêm DELETE version 4 cho O2 thì UPDATE version 3 đến muộn không được làm O2 xuất hiện trở lại.

Với pipeline thật, đối soát nên có số thông điệp đọc, số hợp lệ, số trùng, số xung đột, số bị cách ly, số state insert/update/delete, độ trễ theo từng partition, độ trễ sự kiện và số gap version còn chờ. **Tổng số event không bắt buộc bằng tổng số entity**; tính đúng nằm ở cách từng event tác động lên trạng thái theo hợp đồng.

## 11. Bài thực hành mở rộng trong DATA_PROCESSING

### Bài 1 — Nhận diện mô hình

Cho ba nguồn: bảng Orders chỉ có dòng mới nhất, log CDC có UPDATE before/after, và luồng nghiệp vụ OrderPaid. Với mỗi nguồn, ghi rõ khóa, thứ tự, khả năng tái dựng state, khả năng phân tích lịch sử và chính sách join. Nêu ví dụ một câu hỏi không thể trả lời từ bảng current state.

**Tiêu chí đạt:** Phân biệt được “dòng hiện tại”, “thao tác cập nhật DB” và “sự kiện nghiệp vụ”, không gộp cả ba thành một loại.

### Bài 2 — Viết bộ materializer

Mở rộng ví dụ Java để đầu ra gồm danh sách đơn PAID, đơn CANCELLED và tổng số tiền. Thêm kiểm tra thời điểm, chuẩn hóa orderId và cách ly dữ liệu lỗi. Thử trộn thứ tự thông điệp và bản gửi lại. Đảm bảo chương trình giải thích rõ vì sao chọn version nào cho mỗi đơn.

**Tiêu chí đạt:** Có kết quả expected, phép kiểm tra xung đột, và không lấy số lượng thông điệp làm số lượng đơn.

### Bài 3 — Chuyển từ after-image sang delta

Thiết kế bảng tồn kho dựa trên snapshot và các event +n/-n có version. Khi nhận version 4 trước version 3, đừng cộng ngay; xây hàng đợi chờ hoặc cách yêu cầu phát lại. Kiểm tra tính đúng khi một event bị gửi hai lần.

**Tiêu chí đạt:** Tồn cuối khớp với kết quả tính tuần tự từ snapshot và không sai khi retry.

### Bài 4 — Tổng hợp có sửa trạng thái

Tạo cửa sổ event time và bảng tổng tiền các đơn hiện PAID theo productId. Cho một đơn chuyển từ PAID sang CANCELLED sau khi giá trị đầu tiên đã công bố. Phát update/retract chính xác thay vì cộng dồn mọi event. Đo số lần xuất bản lại và đánh dấu provisional/final.

**Tiêu chí đạt:** Số liệu sau cập nhật bằng batch dựng trạng thái theo cùng cutoff và cùng chính sách late event.

### Bài 5 — Mô phỏng restart và phân tán

Chia sự kiện theo orderId vào hai partition; gây crash sau ghi sink nhưng trước xác nhận offset; khôi phục từ snapshot/checkpoint. Xác minh current state và aggregate vẫn đúng. Giải thích cách tránh dữ liệu cũ từ partition/worker khác ghi đè version mới.

**Tiêu chí đạt:** Replay không tạo thêm đơn, không tăng tổng sai, và có bằng chứng về version, offset, checkpoint, backpressure.

## 12. Checklist chọn dữ liệu đầu vào cho từng phép xử lý

| Nhu cầu pipeline | Nên dùng | Câu hỏi phải chốt |
| --- | --- | --- |
| “Đã có bao nhiêu thay đổi trạng thái hôm nay?” | Change events | Event time, eventId, dedup, sự kiện sửa/xóa |
| “Đơn nào đang PAID?” | Current state | Cutoff, version, định nghĩa trạng thái |
| “Tổng giá trị các đơn đang PAID?” | Current state hoặc projection từ events | Cách retraction khi sửa/hủy |
| “Doanh thu tài chính đã ghi nhận?” | Ledger/sự kiện tài chính được chuẩn hóa | Hoàn tiền, đảo bút toán, ghi nhận và đối soát |
| “Tồn kho tại thời điểm T?” | Snapshot lịch sử + changelog phù hợp | Thứ tự delta, gap, cutoff và sự kiện muộn |
| “Thời gian từ tạo đơn đến thanh toán?” | Lịch sử event hoặc bảng lịch sử thời gian | Timezone, event time, trạng thái lặp lại |
| “Join đơn theo tên sản phẩm hiện tại?” | State hiện tại của sản phẩm | Có chấp nhận danh mục thay đổi về sau? |
| “Join đơn theo danh mục lúc đặt hàng?” | Lịch sử sản phẩm/temporal join | Khoảng hiệu lực, sửa dữ liệu hồi tố |
| “Đếm số lượt click mỗi phút?” | Events sau dedup theo eventId | Event time, window, watermark |
| “Số khách hàng hiện đang hoạt động?” | State theo khách hàng hoặc mô hình session | Định nghĩa active, timeout và TTL |

### Tự đánh giá

Trước khi đưa pipeline vào chạy, hãy trả lời được:

1. Bản ghi đang mang **chuyện đã xảy ra**, **delta**, **patch**, hay **toàn bộ state**?
2. Khóa nào nhận diện **thực thể**, khóa nào nhận diện **sự kiện** và trường nào quyết định **thứ tự cập nhật**?
3. Nếu cùng một event được gửi lại, nếu version cũ đến sau, hoặc nếu xảy ra delete, state sẽ thế nào?
4. Aggregate là **đếm biến cố** hay **đếm thực thể ở một thời điểm**? Có cần rút tác động cũ khi state đổi không?
5. Sau restart hoặc phân vùng lại, có thể đối chiếu kết quả với batch chuẩn từ cùng snapshot/cutoff không?

**Kết luận của bài học:** Dòng sự kiện và bảng trạng thái là **hai cách nhìn bổ sung** vào cùng miền dữ liệu. Trong DATA_PROCESSING, phép chuẩn hóa, lọc, biến đổi, join và tổng hợp chỉ đúng khi biết rõ đang xử lý **biến cố** hay **giá trị hiện hành**. Chọn đúng mô hình cùng version, dedup, event time, snapshot, watermark, state và cơ chế phục hồi sẽ giúp kết quả vẫn có nghĩa khi đi từ Java Collections/Stream API tới batch, streaming và hệ phân tán.
