# Phân biệt thu thập, xử lý, lưu trữ và trình bày dữ liệu

Trong một hệ thống dữ liệu, từ lúc thông tin xuất hiện ở nguồn đến lúc người dùng nhìn thấy báo cáo thường có bốn nhóm công việc: **thu thập (ingestion/collection)**, **xử lý (processing)**, **lưu trữ (storage)** và **trình bày hoặc cung cấp dữ liệu (presentation/serving)**. Các nhóm này có thể chạy nối tiếp, xen kẽ hoặc đồng thời, nhưng chúng giải quyết những câu hỏi khác nhau. Phân biệt rõ giúp thiết kế pipeline đúng trách nhiệm, xác định nơi kiểm tra chất lượng, theo dõi lỗi và chọn công nghệ phù hợp.

Đối với module **DATA_PROCESSING**, trọng tâm là phần xử lý: **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp**, trước hết bằng Java Collections và Stream API, sau đó mở rộng tư duy sang batch, streaming và hệ phân tán. Tuy vậy, xử lý chỉ có ý nghĩa khi biết dữ liệu đến từ đâu, kết quả được giữ ở đâu và ai sử dụng kết quả.

## 1. Bốn khâu giải quyết bốn câu hỏi

| Khâu | Câu hỏi chính | Công việc tiêu biểu | Sản phẩm đầu ra |
| --- | --- | --- | --- |
| **Thu thập** | Dữ liệu đi **vào** hệ thống bằng cách nào? | Đọc file CSV/JSON, gọi API, nhận sự kiện từ message broker, lấy thay đổi từ cơ sở dữ liệu (CDC); gắn thời điểm nhận và thông tin nguồn | Bản ghi/sự kiện đầu vào cùng metadata nguồn |
| **Xử lý** | Làm gì để dữ liệu **đúng, nhất quán và có ích** cho mục tiêu sử dụng? | Kiểm tra quy tắc, chuẩn hóa kiểu/đơn vị, loại bản ghi không hợp lệ, lọc, map, join, group, aggregate | Dữ liệu đã biến đổi, dữ liệu lỗi được phân luồng, chỉ số/tập kết quả |
| **Lưu trữ** | Giữ dữ liệu **ở đâu và theo cách nào** để đọc lại an toàn? | Ghi object storage, database, data warehouse, cache; thiết kế khóa, chỉ mục, phân vùng, thời hạn lưu và quyền truy cập | Dữ liệu bền vững hoặc trạng thái có thể truy xuất |
| **Trình bày** | Người hoặc hệ thống khác **nhận và hiểu** kết quả ra sao? | API trả JSON, dashboard, biểu đồ, báo cáo, bảng tra cứu, file xuất; đặt tên chỉ số, đơn vị, bộ lọc | Thông tin có ngữ cảnh, có thể đọc hoặc dùng cho quyết định |

Một đường đi thường gặp là:

```mermaid
flowchart LR
    A["Nguồn: API, file, DB, sự kiện"] --> B["1. Thu thập"]
    B --> C[("Lưu bản gốc / raw")]
    C --> D["2. Xử lý: chuẩn hóa, lọc, join, tổng hợp"]
    D --> E[("3. Lưu kết quả / curated")]
    E --> F["4. Trình bày: API, báo cáo, dashboard"]
    D --> G["Bản ghi lỗi / cách ly"]
```

Đây là **sơ đồ trách nhiệm**, không phải yêu cầu mọi hệ thống phải có đúng một lần của từng khâu. Có thể lưu dữ liệu thô *trước* xử lý để truy vết; xử lý streaming có thể phát kết quả trực tiếp đến ứng dụng; dashboard cũng có thể thực hiện truy vấn tổng hợp khi người dùng mở trang. Nhãn của một công nghệ không quyết định duy nhất vai trò: cùng một database có thể chứa dữ liệu thô, kết quả đã xử lý hoặc trạng thái trung gian.

## 2. Thu thập: đưa dữ liệu vào và giữ được nguồn gốc

Thu thập bắt đầu từ **nguồn sinh dữ liệu**: ứng dụng ghi giao dịch, cảm biến phát sự kiện, bảng dữ liệu trong một hệ thống khác hoặc file do đối tác chuyển đến. Công việc cần trả lời: lấy dữ liệu bằng cách nào, tần suất bao nhiêu, có thể nhận lại khi lỗi không và biết được bản ghi đến từ nguồn nào không?

Ví dụ một hệ thống bán hàng nhận sự kiện `order-paid` từ hàng đợi. Bước thu thập cần quan tâm đến `eventId`, `orderId`, thời điểm sự kiện (`eventTime`), thời điểm nhận (`ingestedAt`), tên nguồn và vị trí đọc tiếp (offset/cursor). Những thông tin này cho phép theo dõi, xử lý lại và phát hiện sự kiện bị gửi trùng.

Ở cửa vào có thể kiểm tra sơ bộ như thiếu trường bắt buộc, kích thước payload hoặc định dạng không đọc được. Tuy nhiên, **thu thập thành công không có nghĩa dữ liệu đúng về mặt nghiệp vụ**: một sự kiện có cú pháp hợp lệ vẫn có thể có số tiền âm sai quy tắc, mã khách hàng không tồn tại hoặc bị gửi hai lần.

Trong thực tế có hai kiểu phổ biến:

- **Kéo (pull):** đọc bảng, gọi API hoặc quét file theo lịch, giữ cursor để lần sau chỉ lấy phần mới.
- **Đẩy (push):** nguồn gửi HTTP request, message hoặc event khi có thay đổi; bên nhận cần kiểm soát tốc độ và khả năng nhận lại.

Điểm kiểm tra của khâu này: độ trễ từ nguồn đến nơi nhận, số lượng bản ghi đã nhận, số lần thử lại, phần dữ liệu thiếu và khả năng truy tìm nguồn gốc.

## 3. Xử lý: tạo ý nghĩa mới từ dữ liệu đầu vào

Xử lý áp dụng quy tắc để dữ liệu có cấu trúc và ý nghĩa phù hợp với nhu cầu sử dụng. Đây là khâu chính của module DATA_PROCESSING.

| Thao tác | Ví dụ với dữ liệu đơn hàng | Điều cần quyết định |
| --- | --- | --- |
| **Chuẩn hóa (normalize)** | Đổi `paid`, `PAID`, ` Paid ` về `PAID`; thống nhất múi giờ và kiểu số | Quy tắc chuẩn là gì? Có làm mất thông tin gốc không? |
| **Lọc (filter)** | Chỉ lấy đơn đã thanh toán để tính doanh thu | Loại trừ vì không hợp lệ hay vì không thuộc chỉ số? |
| **Biến đổi (map/transform)** | Tính ngày giao dịch từ timestamp; đổi kiểu chuỗi thành `BigDecimal` | Đơn vị, độ chính xác và múi giờ mục tiêu nào? |
| **Join/enrich** | Ghép `customerId` với bảng khách hàng để lấy nhóm khách | Khóa ghép có duy nhất không? Không tìm thấy thì xử lý ra sao? |
| **Gom nhóm (group)** | Chia giao dịch theo ngày và nhóm khách | Dùng khóa nhóm nào? Có xét ngày theo múi giờ không? |
| **Tổng hợp (aggregate)** | Tính tổng tiền, số đơn, trung bình theo nhóm | Định nghĩa chỉ số và cách xử lý trùng/lỗi là gì? |

**Phân biệt hai thao tác dễ nhầm:** *lọc theo nghiệp vụ* (ví dụ bỏ đơn `CANCELLED` khỏi doanh thu) khác với *cách ly dữ liệu lỗi* (ví dụ số tiền không đọc được). Đơn bị hủy có thể là bản ghi hợp lệ cần lưu để phân tích tỷ lệ hủy; dữ liệu lỗi cần được giữ lý do để kiểm tra và sửa nguồn. Không nên gom cả hai vào một nhóm “bị xóa”.

Thứ tự cũng ảnh hưởng kết quả: phải biết kiểu dữ liệu và quy tắc hợp lệ trước khi tính tổng; phải xác định khóa và độ duy nhất của bảng tra cứu trước khi join, nếu không một giao dịch có thể bị nhân đôi trong phép tổng hợp. Đối với tiền, `BigDecimal` thường thích hợp hơn `double` để tránh sai số nhị phân; đối với thời gian, phải quyết định múi giờ báo cáo thay vì cắt chuỗi ngày một cách tùy tiện.

## 4. Lưu trữ: giữ bản gốc, kết quả và trạng thái cần thiết

Lưu trữ là quyết định **ghi gì, ở đâu, truy xuất thế nào và trong bao lâu**. Một pipeline thực tế thường cần nhiều lớp lưu trữ:

- **Raw:** giữ dữ liệu đầu vào gần nguyên bản để đối soát, phát lại hoặc áp dụng quy tắc xử lý mới. Nên kèm nguồn, thời gian và phiên bản schema.
- **Curated/processed:** lưu bản ghi đã kiểm tra và chuẩn hóa, cùng bảng tổng hợp phục vụ truy vấn. Cần khóa định danh, kiểu dữ liệu rõ ràng và phiên bản cách tính chỉ số.
- **State/checkpoint:** giữ tiến độ đọc, khóa đã thấy, trạng thái phép join hoặc tổng cửa sổ trong hệ xử lý có trạng thái. Đây là dữ liệu kỹ thuật hỗ trợ khôi phục, khác với bảng báo cáo nghiệp vụ.
- **Serving/cache:** lưu kết quả đã tổ chức để API hoặc dashboard đọc nhanh. Cache vẫn phải có quy tắc làm mới để tránh hiển thị dữ liệu cũ.

Lưu trữ liên quan đến tính bền vững, giao dịch, kiểm soát truy cập, phân vùng, sao lưu, thời hạn lưu và cách ghi lặp mà không làm sai kết quả. **Một `Map` hoặc `List` trong bộ nhớ Java chỉ minh họa việc giữ kết quả tạm thời; nó không thay thế database hoặc object storage bền vững.**

Ví dụ, `INSERT` doanh thu đã tổng hợp mỗi lần chạy có thể gây nhân đôi dữ liệu nếu job chạy lại. Thiết kế một khóa duy nhất như `(ngày, nhóm_khách, phiên_bản_chỉ_số)` rồi thực hiện upsert/ghi thay thế theo khóa sẽ dễ kiểm soát hơn. Với dữ liệu có thể thay đổi muộn, cần chính sách cập nhật lại các ngày đã tính.

## 5. Trình bày: đưa kết quả vào đúng ngữ cảnh sử dụng

Trình bày là nơi dữ liệu trở thành **thông tin có thể hiểu hoặc tiêu thụ**. Cùng một kết quả đã xử lý có thể được sử dụng theo nhiều cách: dashboard doanh thu, API cung cấp số liệu cho hệ khác, báo cáo CSV hay cảnh báo vượt ngưỡng.

Ví dụ dashboard hiển thị “Doanh thu thanh toán theo ngày”. Nhãn này chỉ đáng tin khi đi kèm các quyết định: ngày tính theo múi giờ nào, có bao gồm hoàn tiền không, đơn hủy có bị loại không, cập nhật đến thời điểm nào và giá trị dùng VND hay đơn vị khác. Một biểu đồ đẹp không sửa được phép tổng hợp sai ở phía trước.

Trình bày có thể kích hoạt thêm **xử lý tại thời điểm truy vấn**, như `SELECT ... GROUP BY ...` trong database; khi đó lệnh tổng hợp vẫn là thao tác xử lý, còn việc lựa chọn biểu đồ, định dạng, phân quyền và diễn giải kết quả thuộc khâu trình bày. Giữ ranh giới trách nhiệm giúp biết nơi cần sửa khi số liệu hiển thị không khớp.

## 6. Ví dụ xuyên suốt bằng Java Collections và Stream API

Giả sử dữ liệu đơn hàng đến dưới dạng CSV đơn giản với các cột:

```text
orderId,customerId,amountVnd,eventTime,status
```

Quy tắc ví dụ: một đơn `PAID` đóng góp doanh thu bằng `amountVnd`; đơn `CANCELLED` hợp lệ nhưng không tính doanh thu; số tiền âm là không hợp lệ trong loại sự kiện này; ngày báo cáo theo múi giờ `Asia/Ho_Chi_Minh`. Trường hợp hoàn tiền phải được mô hình hóa bằng quy tắc/sự kiện riêng. Nhiệm vụ: nhận các dòng CSV, kiểm tra và chuẩn hóa, join phân khúc khách hàng, lọc đơn đã thanh toán, rồi tính doanh thu theo **ngày × phân khúc**.

Đoạn chương trình sau chạy độc lập với **Java 17 trở lên**:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DataStagesExample {
    record Order(String id, String customerId, BigDecimal amountVnd,
                 LocalDate day, String status) {}

    record Sale(LocalDate day, String segment, BigDecimal amountVnd) {}

    private static Order parseOrder(String raw) {
        String[] p = raw.split(",", -1); // CSV tối giản, chưa hỗ trợ ô có dấu phẩy
        if (p.length != 5 || p[0].isBlank() || p[1].isBlank()) {
            throw new IllegalArgumentException("Thiếu cột hoặc mã định danh");
        }

        BigDecimal amount = new BigDecimal(p[2].trim());
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Số tiền âm");
        }

        LocalDate day = OffsetDateTime.parse(p[3].trim())
            .atZoneSameInstant(ZoneId.of("Asia/Ho_Chi_Minh"))
            .toLocalDate();

        String status = p[4].trim().toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("Trạng thái không hợp lệ");
        }

        return new Order(p[0].trim(), p[1].trim(), amount, day, status);
    }

    public static void main(String[] args) {
        // 1. THU THẬP: mô phỏng các dòng đã được nhận từ một nguồn CSV.
        List<String> received = List.of(
            "O-101,C-1,120000,2026-11-28T10:00:00+07:00,paid",
            "O-102,C-2,85000,2026-11-28T11:00:00+07:00,PAID",
            "O-103,C-1,40000,2026-11-28T11:30:00+07:00,CANCELLED",
            "O-104,C-1,20000,2026-11-29T09:00:00+07:00,PAID",
            "O-105,C-2,50000,2026-11-29T11:00:00+07:00,PAID",
            "O-106,C-2,-1000,2026-11-29T12:00:00+07:00,PAID"
        );

        // 2a. XỬ LÝ: parse, chuẩn hóa, kiểm tra, cách ly dòng lỗi.
        List<Order> valid = new ArrayList<>();
        List<String> quarantined = new ArrayList<>();
        for (String row : received) {
            try {
                valid.add(parseOrder(row));
            } catch (IllegalArgumentException | DateTimeParseException ex) {
                quarantined.add(row); // thực tế cần kèm mã lỗi và nguồn
            }
        }

        // Bảng tra cứu nhỏ, mô phỏng dữ liệu khách hàng để join.
        Map<String, String> segmentByCustomer = Map.of(
            "C-1", "Thân thiết", "C-2", "Mới"
        );

        // 2b. XỬ LÝ: filter -> enrich/join -> group -> sum.
        Map<LocalDate, Map<String, BigDecimal>> revenue = valid.stream()
            .filter(order -> order.status().equals("PAID"))
            .map(order -> new Sale(
                order.day(),
                segmentByCustomer.getOrDefault(order.customerId(), "Chưa rõ"),
                order.amountVnd()
            ))
            .collect(Collectors.groupingBy(
                Sale::day, TreeMap::new,
                Collectors.groupingBy(
                    Sale::segment, TreeMap::new,
                    Collectors.reducing(
                        BigDecimal.ZERO, Sale::amountVnd, BigDecimal::add
                    )
                )
            ));

        // 3. LƯU TRỮ: revenue hiện chỉ là snapshot trong RAM.
        // Hệ thực tế sẽ ghi kết quả vào bảng/kho với khóa duy nhất.

        // 4. TRÌNH BÀY: in số liệu đã tính theo ngày và phân khúc.
        revenue.forEach((day, segments) ->
            segments.forEach((segment, total) ->
                System.out.printf("%s | %s | %s VND%n",
                    day, segment, total.toPlainString())
            )
        );
        System.out.println("Số dòng cách ly: " + quarantined.size());
    }
}
```

Kết quả dự kiến (đã sắp theo ngày và tên phân khúc nhờ `TreeMap`):

```text
2026-11-28 | Mới | 85000 VND
2026-11-28 | Thân thiết | 120000 VND
2026-11-29 | Mới | 50000 VND
2026-11-29 | Thân thiết | 20000 VND
Số dòng cách ly: 1
```

**Nhìn theo trách nhiệm:** `received` đại diện đầu vào thu thập; `parseOrder`, `filter`, `map`, `groupingBy` và `reducing` là xử lý; `revenue` minh họa dữ liệu cần lưu; `printf` là bước trình bày. Dữ liệu khách hàng trong `segmentByCustomer` là một nguồn tham chiếu để *join*; với nguồn lớn có thể phải dùng database hoặc hệ xử lý phân tán thay vì tải toàn bộ bảng vào RAM.

Đoạn code nhằm minh họa ranh giới khâu, **chưa phải pipeline sản xuất**: chưa xử lý CSV có trường được trích dẫn, chưa chống sự kiện trùng, chưa ghi bền vững, chưa có checkpoint và chưa triển khai đọc song song. Trong hệ thật, chỉ đếm dòng lỗi là chưa đủ: cần giữ `eventId`/offset, nguyên nhân cách ly và chính sách xử lý lại. Phép join cũng cần chính sách cho mã khách không tìm thấy (ví dụ giữ nhóm `Chưa rõ`, gửi cảnh báo hoặc cách ly theo yêu cầu nghiệp vụ).

## 7. Batch, streaming, phân tán: ba cách tổ chức việc xử lý

**Batch và streaming mô tả cách dữ liệu đến/được xử lý theo thời gian; phân tán mô tả nơi công việc chạy.** Chúng không phải bốn khâu mới và không loại trừ nhau.

| Kiểu | Đặc điểm | Ví dụ | Vấn đề đi kèm |
| --- | --- | --- | --- |
| **Batch** | Tập dữ liệu có ranh giới, chạy theo lịch hoặc theo lô | Mỗi đêm đọc file đơn hàng trong ngày, tính báo cáo | Chạy lại khi thất bại; dữ liệu đến muộn; đối soát số lượng |
| **Streaming** | Sự kiện đến liên tục, cập nhật kết quả tăng dần | Cập nhật tổng số đơn trả tiền theo cửa sổ 5 phút | Trạng thái, sự kiện trễ/sai thứ tự, checkpoint, điều tiết tải |
| **Xử lý phân tán** | Chia dữ liệu và tính toán trên nhiều máy/tiến trình | Gom nhóm hàng tỷ sự kiện theo khách hàng trên cluster | Phân vùng khóa, truyền dữ liệu giữa nút, mất nút, đồng nhất kết quả |

Một pipeline streaming có thể chạy trên một máy hoặc nhiều máy. Một job batch cũng có thể phân tán. **`java.util.stream.Stream` không đồng nghĩa với streaming sự kiện:** Java Stream API giúp khai báo thao tác trên nguồn dữ liệu như `List`, thường xử lý một tập phần tử hữu hạn trong tiến trình Java; `parallelStream()` dùng các luồng thực thi trong một JVM, không tự tạo hệ streaming phân tán hay quản lý checkpoint, watermark, trạng thái bền vững.

Khi chuyển từ danh sách hữu hạn sang luồng sự kiện liên tục, cần xác định thêm:

1. **Thời gian sự kiện và cửa sổ:** tính “mỗi 5 phút” theo `eventTime` hay thời điểm nhận? Cửa sổ trượt, cố định hay theo phiên? Watermark/giới hạn cho phép muộn ảnh hưởng lúc chốt kết quả.
2. **Trạng thái:** phép đếm/tổng theo khóa phải nhớ kết quả trước đó; trạng thái cần được giới hạn kích thước, có thời gian hết hạn và có thể phục hồi sau lỗi.
3. **Điều tiết tải (backpressure):** nếu tốc độ đến vượt khả năng xử lý/ghi, phải có cơ chế giảm tốc, xếp hàng có giới hạn hoặc mở rộng tài nguyên; tránh giữ vô hạn trong bộ nhớ.
4. **Lỗi và phát lại:** đặt checkpoint/offset, dùng retry có giới hạn và luồng cách ly cho dữ liệu lỗi; xác định tác động của phát lại đến dữ liệu đã ghi.
5. **Tính đúng khi ghi:** `at-least-once` có thể tạo bản ghi trùng; muốn kết quả đúng cần khóa idempotency, upsert, hoặc cơ chế giao dịch/commit phù hợp. Không tuyên bố “exactly-once” chỉ vì một hàm xử lý chạy một lần trong code.

## 8. Kiểm chứng đầu ra qua ranh giới các khâu

Pipeline đáng tin phải đối soát được dữ liệu từ nguồn đến kết quả. Có thể dùng các bất biến sau để phát hiện lỗi:

| Điểm kiểm tra | Cách kiểm tra ở ví dụ | Ý nghĩa |
| --- | --- | --- |
| Sau thu thập và kiểm tra hợp lệ | `6 dòng nhận = 5 dòng hợp lệ + 1 dòng cách ly` | Không âm thầm làm mất dữ liệu khi parse |
| Sau lọc nghiệp vụ | `5 dòng hợp lệ = 4 PAID + 1 CANCELLED` | Tách dữ liệu bị loại theo quy tắc khỏi dữ liệu lỗi |
| Sau tổng hợp | `120000 + 85000 + 20000 + 50000 = 275000 VND` | Tổng nhóm phải bằng tổng giao dịch PAID được tính |
| Sau lưu trữ | Đọc lại bảng theo ngày và phân khúc, kiểm tra đủ bốn nhóm | Xác nhận kết quả ghi được và không nhân đôi khi chạy lại |
| Khi trình bày | Tổng dashboard là `275000 VND`, có ngày/múi giờ/định nghĩa rõ ràng | Người xem hiểu đúng chỉ số và kỳ dữ liệu |

Với `BigDecimal`, hãy so sánh giá trị bằng `compareTo(...) == 0` nếu không muốn khác biệt về số chữ số thập phân làm hỏng kiểm tra. Cần kiểm tra thêm **tính đầy đủ** (nguồn gửi bao nhiêu, ingest bao nhiêu), **tính duy nhất** (event/order có trùng không), **độ tươi** (đã nhận đến thời điểm nào) và **độ nhất quán** (tổng theo nhóm có khớp tổng toàn cục không). Khi có sự kiện đến muộn, chỉ số cần được cập nhật hoặc đánh dấu là tạm tính theo chính sách cửa sổ.

Đối với pipeline lớn, những phép kiểm tra này nên đi cùng log, metric, cảnh báo và kiểm thử dữ liệu: số bản ghi nhận/xử lý/cách ly, độ trễ, kích thước hàng đợi, số lần retry, checkpoint gần nhất và phiên bản quy tắc xử lý. Có thể dùng bộ dữ liệu kiểm thử nhỏ với đáp án biết trước như ví dụ trên trước khi chạy dữ liệu thật.

## 9. Một số tình huống dễ phân loại nhầm

| Tình huống | Khâu chịu trách nhiệm chính | Vì sao? |
| --- | --- | --- |
| Nhận JSON từ API và ghi `receivedAt` | Thu thập | Đưa dữ liệu vào và ghi nhận nguồn gốc |
| Ghi nguyên bản JSON vào kho object | Lưu trữ | Giữ lại dữ liệu để có thể đọc/phát lại |
| Đổi chuỗi `"  PAID "` thành `"PAID"` | Xử lý | Chuẩn hóa biểu diễn |
| Join đơn với bảng khách để lấy phân khúc | Xử lý | Bổ sung thông tin và tạo kết quả mới |
| Ghi tổng doanh thu theo khóa ngày vào database | Lưu trữ | Làm kết quả có thể đọc lại và cập nhật an toàn |
| Chạy SQL `SUM()` khi người dùng mở dashboard | Xử lý **bên trong** luồng phục vụ | Phép tổng hợp vẫn là tính toán, dù được kích hoạt bởi giao diện |
| Hiển thị tổng doanh thu kèm múi giờ và đơn vị | Trình bày | Giúp người dùng diễn giải kết quả |
| Ghi sự kiện vào message broker có lưu log | Thu thập **và** lưu trữ trung gian | Một thành phần có thể thực hiện hai trách nhiệm |

### Tự kiểm tra cách hiểu

Giả sử mỗi giờ hệ thống nhận file giao dịch, lưu bản gốc, đổi timestamp về giờ Việt Nam, loại bản ghi lỗi, chỉ chọn giao dịch thanh toán, nối với bảng khách hàng, tính tổng theo ngày, ghi bảng kết quả và trả về dashboard. Hãy lần lượt chỉ ra: đâu là thu thập; đâu là lưu trữ raw; các thao tác xử lý nào đã dùng; kết quả được lưu ở đâu; khâu nào phục vụ người xem. Sau đó tự hỏi: nếu file được gửi hai lần hoặc đến trễ một ngày, phần nào cần phát hiện và phần nào cần cập nhật để doanh thu không bị sai?

**Ghi nhớ:** thu thập trả lời *dữ liệu vào bằng cách nào*; xử lý trả lời *dữ liệu được kiểm tra và biến đổi ra sao*; lưu trữ trả lời *dữ liệu và trạng thái được giữ, truy xuất và khôi phục thế nào*; trình bày trả lời *kết quả được cung cấp và diễn giải ra sao*. Thiết kế tốt xác định rõ hợp đồng dữ liệu và điểm kiểm tra giữa các trách nhiệm, kể cả khi chúng cùng chạy trong một chương trình hoặc một nền tảng.
