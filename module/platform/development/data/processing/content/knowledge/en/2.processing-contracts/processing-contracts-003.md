# Chọn đơn vị xử lý theo bản ghi, nhóm, lô hoặc cửa sổ

Trong một pipeline dữ liệu, câu hỏi đầu tiên không chỉ là **xử lý bằng phép biến đổi nào** mà còn là **một lần xử lý cần nhìn thấy bao nhiêu dữ liệu để tạo ra kết quả đúng**. Đơn vị xử lý là phạm vi dữ liệu mà một bước coi như đầu vào có ý nghĩa: một bản ghi, các bản ghi cùng khóa, một lô có giới hạn hoặc các sự kiện thuộc một cửa sổ. Đây là quyết định thuộc **hợp đồng xử lý** vì nó ảnh hưởng trực tiếp đến thời điểm có thể kết luận kết quả, trạng thái phải giữ, cách thử lại khi lỗi và mức độ đầy đủ của đầu ra.

Trong module **DATA_PROCESSING**, lựa chọn này xuất hiện xuyên suốt các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Java Collections và Stream API hỗ trợ tốt việc thao tác trên **tập dữ liệu hữu hạn**. Khi nguồn liên tục phát sinh sự kiện, cần thêm cơ chế quản lý trạng thái, thời gian sự kiện, cửa sổ, checkpoint và điều tiết tải; `java.util.stream.Stream` tự nó không phải một hệ thống streaming có watermark hoặc bảo đảm khôi phục trạng thái.

## 1. Bốn đơn vị xử lý và ranh giới của chúng

| Đơn vị | Ranh giới xác định phạm vi | Kết quả thường gặp | Khi nào phát ra kết quả? | Trạng thái/tài nguyên cần chú ý |
|---|---|---|---|---|
| **Bản ghi** (record) | Mỗi phần tử độc lập | Làm sạch, chuẩn hóa, lọc, ánh xạ | Ngay khi xử lý xong bản ghi | Ít trạng thái; chú ý lỗi từng bản ghi và khả năng giữ thứ tự |
| **Nhóm** (group) | Các phần tử có cùng khóa nghiệp vụ | Tổng tiền theo khách, đối chiếu theo mã đơn, join theo khóa | Khi biết nhóm đã đủ, hoặc khi cập nhật kết quả tạm | Số khóa, kích thước nhóm, dữ liệu lệch khóa, sự đầy đủ của nhóm |
| **Lô** (batch) | Một lượng phần tử hữu hạn theo số lượng, dung lượng hoặc nhịp flush | Ghi DB theo lô, gửi request hàng loạt, tính trên tập snapshot | Khi đầy lô, hết nguồn hoặc đến hạn flush | Kích thước lô, độ trễ, bộ nhớ, retry và ghi trùng khi lỗi một phần |
| **Cửa sổ** (window) | Khoảng thời gian hoặc số sự kiện theo quy tắc xác định | Doanh thu mỗi 5 phút, số lỗi mỗi phút, chỉ số trượt | Khi cửa sổ có thể được công bố theo hợp đồng | Thời gian sự kiện, sự kiện đến muộn, trạng thái và chính sách cập nhật kết quả |

**Nhóm** trả lời *những bản ghi nào thuộc cùng một đối tượng?*; **lô** trả lời *bao nhiêu bản ghi được xử lý/chuyển đi trong một lần?*; **cửa sổ** trả lời *những bản ghi nào thuộc cùng phạm vi thời gian hoặc vị trí?* Các tiêu chí này **không loại trừ nhau**. Ví dụ, có thể chuẩn hóa từng bản ghi, tính tổng **theo khách hàng trong từng cửa sổ 5 phút**, rồi ghi những kết quả đã chốt **thành lô 500 dòng**.

Một trường hợp dễ nhầm: gom 1.000 sự kiện thành lô để ghi nhanh **không đồng nghĩa** tính tổng doanh thu của 1.000 sự kiện đó có ý nghĩa nghiệp vụ. Khi đổi kích thước lô từ 1.000 lên 2.000, tổng sẽ đổi; còn tổng theo ngày hoặc theo khách hàng phải giữ nguyên với cùng dữ liệu đầu vào hợp lệ.

## 2. Xác định hợp đồng trước khi chọn đơn vị

Trước khi cài đặt `map`, `groupingBy`, buffer hoặc window, hãy ghi rõ:

1. **Đầu vào và bản sắc:** schema, khóa định danh bản ghi (`eventId`, `orderId`), khóa nhóm, trường thời gian, đơn vị đo, quy tắc hợp lệ.
2. **Đầu ra:** một đầu vào tạo 0, 1 hay nhiều đầu ra? Đầu ra là bản ghi cuối cùng, kết quả tích lũy hay một bản cập nhật có thể thay thế?
3. **Điều kiện đủ dữ liệu:** biết kết quả đúng chỉ từ một dòng, cần tất cả dòng của một khóa, chờ kết thúc snapshot, hay chờ qua ranh giới thời gian?
4. **Thứ tự và trùng lặp:** bước xử lý có phụ thuộc thứ tự không? Cần khóa idempotency nào để replay không làm tăng kết quả?
5. **Độ trễ và tài nguyên:** thời gian chờ lớn nhất, mức bộ nhớ cho mỗi khóa/cửa sổ, kích thước lô, giới hạn lưu trạng thái.
6. **Lỗi và khôi phục:** bản ghi sai đi đâu, xử lý lô lỗi một phần ra sao, khi nào xác nhận offset hoặc checkpoint, sự kiện muộn được sửa kết quả hay bị loại?

Ví dụ: yêu cầu “doanh thu theo khách hàng mỗi 5 phút dựa trên thời điểm đặt hàng” xác định **khóa khách hàng + cửa sổ event-time**, không chỉ `groupingBy(customerId)` và cũng không thể thay bằng lô 5.000 đơn. Yêu cầu “ghi tối đa 500 đơn mỗi lần gọi API” xác định **lô** để tối ưu thao tác I/O; không yêu cầu chờ đủ tất cả đơn của một khách hàng.

## 3. Theo bản ghi: xử lý độc lập, phản hồi sớm

Chọn bản ghi khi việc quyết định kết quả cho một phần tử **không cần xem các phần tử khác**. Các phép phổ biến là chuẩn hóa chuỗi, kiểm tra schema, chuyển đơn vị, tính trường dẫn xuất, lọc theo điều kiện độc lập. Hợp đồng cần nói rõ phép lọc có thể biến một đầu vào thành **0 hoặc 1 đầu ra**, còn `flatMap` có thể biến thành **0..n đầu ra**.

Ví dụ Java 17 với tiền biểu diễn bằng số nguyên xu (`long`) để tránh sai số do `double`:

```java
import java.time.Instant;
import java.util.List;

record RawOrder(String orderId, String customerId,
                long amountCents, Instant eventTime) {}

record CleanOrder(String orderId, String customerId,
                  long amountCents, Instant eventTime) {}

class RecordProcessing {
    static List<CleanOrder> normalize(List<RawOrder> input) {
        return input.stream()
            .filter(o -> o != null
                && o.orderId() != null
                && o.customerId() != null
                && o.eventTime() != null
                && o.amountCents() > 0)
            .map(o -> new CleanOrder(
                o.orderId().strip(),
                o.customerId().strip().toUpperCase(java.util.Locale.ROOT),
                o.amountCents(),
                o.eventTime()))
            .filter(o -> !o.orderId().isEmpty() && !o.customerId().isEmpty())
            .toList();
    }
}
```

Đây là minh họa phép biến đổi **không giữ trạng thái giữa các bản ghi**. Trong hệ thống thật, các bản ghi bị lọc vì không hợp lệ cần được đếm, ghi nhận lý do và chuyển vào kênh lỗi nếu hợp đồng yêu cầu điều tra; không nên mặc định âm thầm làm mất dữ liệu. Nếu cần phát hiện `orderId` xuất hiện nhiều lần, bước đó **không còn độc lập theo bản ghi** vì phải tham chiếu trạng thái hoặc tra cứu dữ liệu đã thấy.

**Điều cần kiểm tra:** cùng một bản ghi hợp lệ luôn cho cùng đầu ra; quy tắc chuẩn hóa có tính xác định; đầu ra giữ định danh cần thiết để truy vết; thứ tự chỉ được cam kết nếu nguồn và cách thực thi cho phép. `parallelStream()` có thể tăng throughput nhưng không làm một phép toán phụ thuộc thứ tự trở thành an toàn.

## 4. Theo nhóm: toàn bộ dữ liệu của một khóa có quan hệ với nhau

Chọn nhóm khi kết quả phụ thuộc các bản ghi có **cùng khóa nghiệp vụ**: tổng tiền theo khách hàng, lấy bản ghi mới nhất theo tài khoản, nối header với line item của cùng đơn, hoặc đối chiếu số lượng khai báo với số dòng thực tế. Khóa nhóm phải ổn định, được chuẩn hóa trước và có quy tắc xử lý `null`/thiếu khóa.

Với tập đầu vào **hữu hạn**, `Collectors.groupingBy` có thể tổng hợp theo khóa:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class GroupProcessing {
    static Map<String, Long> totalByCustomer(List<CleanOrder> orders) {
        return orders.stream().collect(Collectors.groupingBy(
            CleanOrder::customerId,
            Collectors.reducing(0L, CleanOrder::amountCents, Math::addExact)
        ));
    }
}
```

Giả sử đầu vào có `(KH01, 12_000)`, `(KH02, 5_000)`, `(KH01, 8_000)` thì đầu ra là `KH01 → 20_000`, `KH02 → 5_000` (đơn vị xu). `Math.addExact` chủ động báo lỗi nếu vượt giới hạn `long`; với tổng tiền rất lớn có thể dùng `BigDecimal` hoặc kiểu số đủ miền giá trị.

**Chọn nhóm không tự giải quyết câu hỏi “nhóm đã đủ chưa?”** Trong một file đã đọc hết, có thể kết luận sau cuối file **nếu** file đại diện cho đầy đủ tập dữ liệu được cam kết. Trong luồng liên tục, một khóa có thể xuất hiện mãi; nếu chỉ tích lũy bằng `Map<key, aggregate>` không giới hạn thì trạng thái có thể tăng không kiểm soát. Cần thêm mốc đóng nhóm, cửa sổ, TTL, thông báo kết thúc hoặc quy định phát kết quả cập nhật định kỳ.

Khi dùng `groupingBy` cho dữ liệu lớn, lượng bộ nhớ có thể tăng theo số khóa và giá trị lưu cho mỗi khóa. Nếu chỉ cần tổng, hãy dùng *reduce* như trên thay vì lưu `List` mọi phần tử. Với hệ thống phân tán, các bản ghi cùng khóa cần được phân vùng tương thích và phép gộp giữa các phần phải bảo đảm cùng kết quả; các khóa quá “nóng” có thể gây mất cân bằng tải.

**Riêng với join**, nhóm theo khóa chỉ là bước tổ chức dữ liệu. Còn phải xác định quan hệ 1–1, 1–n hay n–n và cách xử lý dòng không ghép được. Nếu hai phía cùng chứa nhiều bản ghi cho một khóa, join kiểu tích Descartes theo khóa có thể nhân số dòng; không được mặc định “mỗi khóa một dòng”.

## 5. Theo lô: ranh giới vận hành và hiệu năng

Lô là một tập hữu hạn được gửi hoặc xử lý cùng lần, thường để giảm chi phí gọi DB/API và điều khiển tốc độ. Một chính sách thường dùng gồm: **flush khi đủ N bản ghi, sau tối đa T thời gian, hoặc khi kết thúc nguồn**. Kích thước N là giới hạn tài nguyên, không nhất thiết phản ánh ranh giới nghiệp vụ.

Hàm sau minh họa chia nguồn hữu hạn thành các lô tối đa `maxBatchSize`. `List.copyOf` tạo ảnh chụp không sửa được trước khi buffer được tái sử dụng:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

class BatchProcessing {
    static <T> void forEachBatch(
            List<T> input, int maxBatchSize, Consumer<List<T>> sink) {
        if (maxBatchSize <= 0) {
            throw new IllegalArgumentException("maxBatchSize must be positive");
        }

        List<T> buffer = new ArrayList<>(maxBatchSize);
        for (T item : input) {
            buffer.add(item);
            if (buffer.size() == maxBatchSize) {
                sink.accept(List.copyOf(buffer));
                buffer.clear();
            }
        }
        if (!buffer.isEmpty()) {
            sink.accept(List.copyOf(buffer));
        }
    }
}
```

Ví dụ `forEachBatch(orders, 500, dao::upsertOrders)` có ý nghĩa **nếu** `upsertOrders` nhận danh sách và hỗ trợ ghi lặp an toàn. Với 1.050 bản ghi, ba lô có kích thước 500, 500, 50; lô cuối không bị bỏ quên. Đây là ví dụ *batching trên tập hữu hạn*, chưa bao gồm flush theo thời gian, retry hay kiểm soát nguồn vô hạn.

Trong một pipeline streaming, phải nêu giới hạn chờ cho lô chưa đầy; nếu chỉ flush khi đủ 500 sự kiện thì nguồn thưa có thể khiến một bản ghi chờ vô hạn. Khi sink xử lý chậm hơn nguồn, cần buffer có giới hạn và **backpressure**, hoặc giới hạn nhận thêm từ upstream. Buffer vô hạn chuyển vấn đề chậm thành nguy cơ tràn bộ nhớ.

Khi lô ghi lỗi sau khi một phần thành công, gọi lại cả lô có thể ghi trùng. Hợp đồng phải chọn cách xử lý: transaction nguyên tử, `upsert` theo khóa cố định, idempotency key, hoặc đánh dấu trạng thái từng phần tử. Chỉ xác nhận offset/checkpoint tương ứng sau khi trạng thái xử lý đã được lưu an toàn theo bảo đảm của hệ thống. **Lô 500 bản ghi** không tự động đồng nghĩa **transaction 500 bản ghi**.

## 6. Theo cửa sổ: gom dữ liệu trong một phạm vi có quy tắc

Cửa sổ dùng khi kết quả có phạm vi xác định bằng **thời gian** hoặc **số sự kiện**. Ba kiểu thời gian thường gặp:

| Kiểu cửa sổ | Quy tắc | Ví dụ | Điểm cần rõ trong hợp đồng |
|---|---|---|---|
| **Tumbling** (không chồng lấn) | Mỗi sự kiện thuộc đúng một khoảng cố định | `[10:00, 10:05)`, `[10:05, 10:10)` | Kích thước, mốc căn chỉnh, múi giờ |
| **Sliding** (trượt, có thể chồng lấn) | Mở cửa sổ dài W sau mỗi bước S | W = 10 phút, S = 1 phút | Một sự kiện có thể đóng góp nhiều cửa sổ |
| **Session** (phiên) | Gom chuỗi sự kiện cùng khóa nếu khoảng im lặng không vượt ngưỡng | Phiên hoạt động kết thúc sau 30 phút không có sự kiện | Khóa phiên, khoảng trống, việc hợp nhất phiên khi có sự kiện muộn |

Còn **count window** dựa vào số lượng sự kiện, ví dụ cứ 100 giao dịch tính một kết quả; phải nói rõ thứ tự và phạm vi đếm (toàn hệ thống hay từng khóa). Count window không tương đương cửa sổ “mỗi 5 phút”.

### Event-time và processing-time

- **Event-time** là thời điểm sự kiện thực sự xảy ra trong dữ liệu (`eventTime`). Thích hợp cho báo cáo nghiệp vụ cần đúng giai đoạn xảy ra, nhưng phải tính đến sự kiện đến muộn và dữ liệu sai timestamp.
- **Processing-time** là lúc hệ thống xử lý được sự kiện. Dễ phát kết quả nhanh nhưng khi mạng chậm hoặc replay, cùng một sự kiện có thể rơi vào cửa sổ khác.

Ví dụ khách `KH01` phát sinh đơn 150 xu lúc `10:01`, 200 xu lúc `10:03` và 300 xu lúc `10:07`. Với tumbling window 5 phút theo event-time: `[10:00, 10:05)` có tổng 350 xu; `[10:05, 10:10)` có tổng 300 xu. Dùng khoảng **nửa mở** `[start, end)` giúp sự kiện đúng `10:05:00` chỉ thuộc cửa sổ thứ hai.

Với **dữ liệu đã có đủ trong bộ nhớ**, ta có thể tự phân cửa sổ theo timestamp bằng Java Collections/Stream API:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record WindowKey(String customerId, Instant startInclusive) {}

class WindowProcessing {
    static Map<WindowKey, Long> totalsPerFiveMinutes(List<CleanOrder> input) {
        long sizeMs = Duration.ofMinutes(5).toMillis();
        return input.stream().collect(Collectors.toMap(
            order -> {
                long epochMs = order.eventTime().toEpochMilli();
                long windowStartMs = Math.floorDiv(epochMs, sizeMs) * sizeMs;
                return new WindowKey(order.customerId(),
                                     Instant.ofEpochMilli(windowStartMs));
            },
            CleanOrder::amountCents,
            Math::addExact
        ));
    }
}
```

Hàm trên tạo khóa kết hợp `(customerId, windowStart)` và tính tổng theo từng khóa. Mốc căn chỉnh là epoch UTC; `floorDiv` cũng xử lý đúng timestamp âm trước epoch. **Giới hạn:** hàm chỉ xử lý dữ liệu hữu hạn đã tập hợp sẵn. Nó không tự nhận biết sự kiện đến muộn, phát kết quả theo watermark, dọn trạng thái hay phục hồi sau lỗi. Những việc đó cần hợp đồng và runtime xử lý luồng phù hợp.

### Đóng cửa sổ, watermark và dữ liệu đến muộn

Trong nguồn không kết thúc, đi qua `10:05` theo đồng hồ xử lý **chưa chứng minh** rằng mọi sự kiện có event-time trước `10:05` đã đến. Một cơ chế *watermark* ước lượng mức tiến triển của event-time, chẳng hạn watermark đã vượt mốc đóng cửa sổ thì hệ thống có thể phát kết quả theo chính sách đã chọn. Watermark không bảo đảm tuyệt đối rằng sẽ không còn sự kiện cũ.

Cần phân biệt ba tình huống:

1. **Kết quả sơ bộ:** cửa sổ đang mở được cập nhật mỗi khi có sự kiện mới; downstream phải hiểu đây là giá trị có thể thay đổi.
2. **Kết quả khi đóng cửa sổ:** phát theo watermark/chính sách hoàn tất; nếu cho phép cập nhật muộn, phải có định danh cửa sổ và version hoặc thao tác upsert/retraction.
3. **Sự kiện quá muộn:** sau giới hạn lateness đã cấu hình, đẩy vào kênh xử lý riêng, bỏ theo chính sách đã phê duyệt hoặc chạy đối soát lại; phải đo lường số lượng và ảnh hưởng.

Trạng thái mỗi cửa sổ cần được giới hạn và thu hồi khi không còn cần cập nhật. Với sliding window hoặc session window, số cửa sổ đang hoạt động và yêu cầu gộp trạng thái có thể lớn hơn tumbling window. Chọn `processing-time` để giảm phức tạp là một thay đổi **ý nghĩa kết quả** cần được người dùng dữ liệu chấp thuận.

## 7. Phối hợp các đơn vị trong một pipeline

Một hệ thống nhận sự kiện thanh toán có thể đi theo chuỗi:

```text
Raw payment events
  -> [BẢN GHI] kiểm tra schema, chuẩn hóa customerId/amount/eventTime
  -> [BẢN GHI + TRẠNG THÁI] loại eventId đã xử lý (nếu hợp đồng yêu cầu)
  -> [NHÓM + CỬA SỔ] tổng amount theo (customerId, 5 phút event-time)
  -> [LÔ] gom tối đa 500 kết quả hoàn tất để upsert xuống kho dữ liệu
  -> [KẾT QUẢ] báo cáo có windowStart, windowEnd và phiên bản cập nhật
```

Ba câu hỏi tương ứng là: **dòng nào hợp lệ**, **các dòng nào góp vào cùng kết quả**, **mỗi lần chuyển kết quả đi chứa bao nhiêu dòng**. Ví dụ trên có cả nhóm lẫn cửa sổ: nếu chỉ nhóm theo khách hàng thì đánh mất ranh giới 5 phút; nếu chỉ chia theo 5 phút mà không có khóa khách hàng thì trộn doanh thu nhiều khách; nếu biến lô ghi 500 dòng thành đơn vị tính tổng thì kết quả phụ thuộc cấu hình hiệu năng.

Trong pipeline phân tán, có thể phân vùng theo `(customerId, window)` để các phần kết quả gộp được về đúng khóa. Với phép tổng, cộng các tổng con là hợp lệ nếu không làm mất/trùng sự kiện và kiểm soát tràn số; với phép chọn phần tử “đầu tiên”, thứ tự và quy tắc tie-break phải xác định rõ. Cần truyền một định danh kết quả ổn định như `(customerId, windowStart, windowEnd)` để sink có thể upsert và khôi phục an toàn.

## 8. Chọn nhanh qua tình huống thực tế

| Yêu cầu | Đơn vị chính | Vì sao | Sai lầm cần tránh |
|---|---|---|---|
| Chuyển `customerId` thành chữ hoa và loại dòng thiếu mã | Bản ghi | Mỗi dòng có thể quyết định độc lập | Giấu lỗi dữ liệu nếu cần truy vết |
| Đối chiếu tổng các dòng chi tiết của **một đơn** | Nhóm theo `orderId` | Cần các dòng liên quan tới cùng đơn | Kết luận sớm khi đơn chưa nhận đủ chi tiết |
| Ghi 20.000 dòng sang DB, tối đa 500 dòng/request | Lô | Giới hạn thao tác I/O | Quên flush lô cuối hoặc retry gây ghi trùng |
| Cảnh báo khi số lỗi tăng bất thường trong 10 phút gần nhất | Cửa sổ trượt | Cần lượng lỗi theo phạm vi thời gian | Đánh đồng thời gian nhận với thời gian xảy ra |
| Tính doanh thu mỗi ngày cho từng cửa hàng từ sự kiện liên tục | Nhóm + cửa sổ event-time | Cần cả khóa cửa hàng và ngày nghiệp vụ | Không định nghĩa múi giờ, sự kiện muộn, thời điểm chốt |
| Tính tổng tập giao dịch chốt sổ cuối tháng | Nhóm trên lô snapshot hữu hạn | Có ranh giới chốt dữ liệu và khóa cần tổng hợp | Cho rằng file đã đầy đủ khi snapshot chưa được xác nhận |

**Quy tắc chọn:** nếu bản ghi đủ thông tin để ra kết quả, ưu tiên xử lý theo bản ghi. Nếu nhiều bản ghi thuộc một đối tượng quyết định kết quả, dùng nhóm theo khóa. Nếu mục tiêu là giới hạn lượng công việc/I/O trong một lần, dùng lô. Nếu kết quả có nghĩa trong một phạm vi thời gian/sự kiện, dùng cửa sổ và xác định phương pháp đóng. Khi yêu cầu có nhiều tiêu chí, **phối hợp** các đơn vị thay vì chọn một tên duy nhất.

## 9. Mẫu hợp đồng cho một phép tổng hợp theo cửa sổ

Ví dụ mô tả hợp đồng trước khi chọn framework:

| Thuộc tính | Quy định ví dụ |
|---|---|
| Input | `eventId`, `customerId`, `amountCents > 0`, `eventTime` ISO-8601 UTC |
| Đơn vị biến đổi | Mỗi sự kiện hợp lệ, chuẩn hóa `customerId` |
| Khóa tổng hợp | `(customerId, windowStart)` |
| Cửa sổ | Tumbling 5 phút, ranh giới `[start, end)`, theo event-time UTC |
| Output | `customerId`, `windowStart`, `windowEnd`, `totalCents`, `revision` |
| Trùng sự kiện | Deduplicate theo `eventId` trong phạm vi lưu trạng thái được định nghĩa |
| Đóng/cập nhật | Phát kết quả theo watermark; nếu sửa kết quả muộn thì tăng `revision` và upsert theo khóa output |
| Dữ liệu quá muộn | Chuyển sang kênh đối soát, có số đếm giám sát |
| Ghi đích | Lô tối đa 500 kết quả hoặc flush định kỳ; ghi idempotent |
| Khôi phục | Checkpoint trạng thái cùng tiến độ nguồn; replay không làm cộng trùng |

Các giá trị như *5 phút*, *500 bản ghi* và độ trễ chấp nhận là **quyết định của hợp đồng minh họa**, phải được xác nhận với nghiệp vụ và năng lực hạ tầng; không có một cấu hình áp dụng cho mọi bài toán. `revision` chỉ cần khi đầu ra có thể cập nhật; nếu chỉ phát một kết quả cuối cùng, có thể chọn hợp đồng bất biến khác.

## 10. Kiểm chứng đơn vị đã chọn

Thiết kế kiểm thử theo những đặc tính mà ranh giới xử lý phải bảo toàn:

| Kiểm thử | Dữ liệu đưa vào | Điều phải quan sát |
|---|---|---|
| **Bất biến theo thứ tự** | Đảo thứ tự các đơn độc lập hoặc các phần tử của phép tổng giao hoán | Kết quả tương đương nếu hợp đồng không phụ thuộc thứ tự |
| **Bất biến theo chia lô** | Chạy cùng dữ liệu với lô 1, 100, 500 | Kết quả nghiệp vụ không đổi; không mất lô cuối |
| **Đúng nhóm** | Hai khóa xen kẽ, khóa xuất hiện nhiều lần | Không trộn kết quả giữa khóa; biết cách xử lý khóa thiếu |
| **Biên cửa sổ** | Sự kiện ở `10:04:59.999` và `10:05:00.000` | Vào hai cửa sổ kề nhau theo quy tắc `[start, end)` |
| **Đến muộn/trễ quá mức** | Sự kiện event-time cũ đến sau watermark | Cập nhật hoặc chuyển kênh riêng đúng chính sách |
| **Replay/trùng lặp** | Gửi lại cùng `eventId` và thực thi lại lô sau lỗi | Không nhân đôi số tiền nếu cam kết kết quả idempotent |
| **Tải lớn** | Nhiều khóa, một khóa rất nóng, sink chậm | Bộ nhớ/trạng thái được giới hạn; backpressure hoạt động; độ trễ được đo |
| **Lỗi dữ liệu** | `null`, amount âm, timestamp sai, tổng vượt giới hạn | Kênh lỗi và cách xử lý số học nhất quán với hợp đồng |

Đặc biệt, thử tính **bất biến khi chia lô** giúp phân biệt lỗi thiết kế nghiệp vụ với điều chỉnh hiệu năng: thay đổi kích thước lô có thể thay đổi số lượt gọi DB và độ trễ, nhưng **không được đổi doanh thu cuối cùng**. Với cửa sổ, thử replay cùng tập sự kiện theo **thứ tự đến khác nhau** để xác minh kết quả cuối và chính sách cập nhật khi đến muộn.

### Câu hỏi tự kiểm tra

1. Vì sao `groupingBy(customerId)` trên một luồng vô hạn có thể không bao giờ tạo được kết quả “cuối cùng”?
2. Cùng 10.000 sự kiện được ghi theo lô 100 và lô 1.000. Những đại lượng nghiệp vụ nào phải giữ nguyên, những chỉ số vận hành nào có thể khác?
3. Tại sao cửa sổ event-time `[10:00, 10:05)` có thể cần nhận thêm sự kiện sau 10:05 theo đồng hồ máy?
4. Nếu cần doanh thu theo **mỗi khách hàng trong từng ngày**, khóa kết quả cần những thành phần nào? Ngày được xác định theo múi giờ nào?
5. Khi ghi một lô thất bại sau khi sink đã lưu một phần, điều kiện nào giúp chạy lại mà không ghi trùng?

Một thiết kế tốt định nghĩa được **dữ liệu nào thuộc cùng kết quả**, **khi nào kết quả đủ điều kiện phát ra** và **điều gì xảy ra khi dữ liệu đến muộn, trùng hoặc gặp lỗi**. Từ hợp đồng ấy mới chọn được bản ghi, nhóm, lô, cửa sổ hoặc sự kết hợp phù hợp.
