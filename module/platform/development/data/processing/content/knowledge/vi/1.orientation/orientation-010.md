# Lộ trình học từ phép toán đơn giản tới luồng xử lý có khả năng phục hồi

> **Chương:** Định hướng  
> **Module:** DATA_PROCESSING  
> **Đích học tập:** Từ thao tác trên Java Collections và Stream API, tiến tới thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp; sau đó hiểu batch, streaming, xử lý phân tán, quản lý trạng thái, cửa sổ thời gian, điều tiết tải, xử lý lỗi và kiểm chứng kết quả.

Một pipeline xử lý dữ liệu thường bắt đầu rất đơn giản: nhận danh sách bản ghi, sửa định dạng, bỏ bản ghi không hợp lệ rồi tính một con số tổng. Khi dữ liệu lớn hơn, đến liên tục hoặc có lỗi giữa chừng, cùng bài toán ấy đòi hỏi thêm những quyết định về thời gian, trạng thái, khả năng xử lý tải và phục hồi. Bài này cung cấp **thứ tự học, bài thực hành và tiêu chí tự đánh giá** để đi từ bước đầu tới hệ thống đáng tin cậy.

## 1. Nhìn thấy đích đến trước khi viết code

Giả sử hệ thống nhận các sự kiện đơn hàng từ nhiều nguồn. Một bản ghi thô chứa mã đơn, khách hàng, mã sản phẩm, số tiền và thời điểm phát sinh. Đầu ra mong muốn là **doanh thu hợp lệ theo sản phẩm trong từng khoảng 5 phút**.

Để có đầu ra ấy, pipeline phải trả lời nhiều câu hỏi:

- **Chuẩn hóa:** Mã khách hàng có khoảng trắng thừa? Số tiền ở dạng chuỗi phải chuyển sang kiểu gì?
- **Lọc:** Có loại bỏ đơn hoàn tiền, đơn chưa thanh toán, dữ liệu thiếu hoặc không hợp lệ không?
- **Biến đổi:** Tên sản phẩm cần tra từ bảng tham chiếu nào? Quy đổi tiền tệ theo thời điểm nào?
- **Gom nhóm và tổng hợp:** Nhóm theo mã sản phẩm, cửa sổ thời gian hay cả hai? Cộng doanh thu bằng kiểu số nào?
- **Join:** Nếu thông tin sản phẩm đổi trong ngày, lấy thông tin hiện tại hay thông tin có hiệu lực lúc đặt hàng?
- **Độ tin cậy:** Nếu sự kiện đến muộn, bị gửi lại hoặc ứng dụng dừng giữa chừng, kết quả có giữ đúng không?

~~~mermaid
flowchart LR
    A["Sự kiện đầu vào"] --> B["Chuẩn hóa và xác thực"]
    B --> C["Lọc và biến đổi"]
    C --> D["Join dữ liệu tham chiếu"]
    D --> E["Gom nhóm theo khóa và thời gian"]
    E --> F["Tổng hợp và ghi kết quả"]
    B --> X["Ghi nhận bản ghi lỗi"]
    F --> G["Kiểm chứng và giám sát"]
~~~

Sơ đồ mô tả **logic nghiệp vụ**. Khi triển khai thực tế, từng khâu còn cần cơ chế phục hồi và quan sát riêng; việc vẽ một pipeline đúng thứ tự chưa đảm bảo nó an toàn khi chạy lại.

## 2. Bản đồ học tập theo chặng

Học theo thứ tự dưới đây. Chỉ chuyển chặng khi giải thích được kết quả và kiểm tra được bài thực hành của chặng trước.

| Chặng | Kỹ năng trung tâm | Bài thực hành tối thiểu | Dấu hiệu sẵn sàng đi tiếp |
| --- | --- | --- | --- |
| 0. Hợp đồng dữ liệu | Xác định schema, khóa, đơn vị, thời gian, dữ liệu lỗi | Mô tả một bản ghi đơn hàng hợp lệ | Nêu được quy tắc nhận/từ chối và kỳ vọng đầu ra |
| 1. Phép toán cơ bản | Duyệt, chuẩn hóa, lọc, biến đổi với Collections | Biến danh sách đơn thô thành đơn hợp lệ | Không làm thất lạc hoặc sửa ngầm dữ liệu |
| 2. Stream API | map, filter, flatMap, distinct, collect | Viết lại bài trên bằng Stream API | Đọc được luồng biến đổi và tránh tác dụng phụ |
| 3. Join và tổng hợp | Map lookup, groupingBy, reducing | Tính doanh thu theo sản phẩm | Giải thích được khóa nhóm và chính sách trùng lặp |
| 4. Batch hoàn chỉnh | Pipeline hữu hạn, chạy lại, kiểm tra kết quả | Xử lý một tệp theo lô | Cùng dữ liệu và cấu hình cho cùng kết quả |
| 5. Dữ liệu liên tục | Event, offset, event time, processing time | Thiết kế xử lý sự kiện đến từng đợt | Phân biệt Java Stream API với streaming dữ liệu |
| 6. Trạng thái và cửa sổ | State, watermark, late event, TTL | Tính doanh thu mỗi 5 phút | Biết lúc nào kết quả tạm thời hay đã chốt |
| 7. Điều tiết tải và phục hồi | Backpressure, retry, idempotency, checkpoint | Thử nghẽn và khởi động lại | Không mất sự kiện hợp lệ hoặc đếm lặp ngoài chính sách |
| 8. Phân tán và kiểm chứng | Partition, shuffle, replay, metrics | Mô phỏng nhiều phân vùng đầu vào | Diễn giải được độ đúng, khả năng mở rộng và giới hạn |

**Nguyên tắc xuyên suốt:** Mỗi chặng giữ một bộ dữ liệu ví dụ cố định và kết quả mong đợi. Khi thay đổi cách thực thi từ vòng lặp sang Stream API, từ batch sang streaming hoặc từ một máy sang nhiều máy, dùng bộ dữ liệu ấy làm điểm đối chiếu.

## 3. Chặng 0–1: Hợp đồng dữ liệu và phép toán đơn giản

Trước khi viết phép cộng, hãy quyết định một đơn hàng là gì:

| Thành phần | Ví dụ | Quy tắc đề xuất |
| --- | --- | --- |
| Mã đơn | D01 | Không rỗng; dùng để phát hiện gửi lặp |
| Mã khách hàng | KH01 | Bỏ khoảng trắng đầu/cuối; không rỗng |
| Mã sản phẩm | SP1 | Phải tồn tại trong dữ liệu tham chiếu |
| Số tiền | 120.00 | Dùng **BigDecimal**; trong ví dụ chỉ nhận số dương |
| Thời điểm phát sinh | 2026-11-29T03:04:50Z | Lưu theo Instant/UTC; giữ ý nghĩa thời gian sự kiện |
| Trạng thái | PAID | Xác định rõ trạng thái nào được đưa vào doanh thu |

Quy tắc số tiền dương phù hợp với **bài tập doanh thu đơn giản**. Hệ thống có hoàn tiền hoặc điều chỉnh cần một mô hình riêng, chẳng hạn sự kiện âm có loại và nguyên nhân rõ ràng; không được loại bỏ chúng một cách tùy tiện.

Ở chặng đầu, dùng một vòng lặp với danh sách và Map để:

1. Chuẩn hóa từng trường và kiểm tra kiểu dữ liệu.
2. Đưa bản ghi hợp lệ vào danh sách kết quả; ghi nhận bản ghi lỗi kèm lý do.
3. Loại trùng theo một chính sách có giải thích được (ví dụ giữ bản ghi hợp lệ đầu tiên cho mỗi mã đơn).
4. Đối chiếu số bản ghi đầu vào bằng tổng số hợp lệ, lỗi và trùng, với các nhóm được định nghĩa không chồng nhau.

Đừng bắt đầu bằng tối ưu hóa hay chạy song song. Vòng lặp dễ quan sát giúp làm rõ ý nghĩa nghiệp vụ và là **mốc so sánh** cho các cách viết tiếp theo.

## 4. Chặng 2–3: Ghép thành pipeline với Java Stream API

Java Stream API giúp mô tả chuỗi thao tác trên dữ liệu hữu hạn trong bộ nhớ. Ví dụ sau dùng **Java 17+** và minh họa chuẩn hóa, lọc, khử trùng lặp, join với bảng tham chiếu và cộng doanh thu theo tên sản phẩm.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class PipelineDemo {
    record RawOrder(String id, String customerId,
                    String productId, String amountText) {}

    record Order(String id, String customerId,
                 String productId, BigDecimal amount) {}

    static Optional<Order> normalize(RawOrder raw) {
        if (raw == null || raw.id() == null || raw.customerId() == null
                || raw.productId() == null || raw.amountText() == null) {
            return Optional.empty();
        }

        String id = raw.id().trim();
        String customer = raw.customerId().trim();
        String product = raw.productId().trim();
        if (id.isEmpty() || customer.isEmpty() || product.isEmpty()) {
            return Optional.empty();
        }

        try {
            BigDecimal amount = new BigDecimal(raw.amountText().trim());
            if (amount.signum() <= 0) return Optional.empty();
            return Optional.of(new Order(id, customer, product, amount));
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
            new RawOrder("D01", " KH01 ", "SP1", "120.00"),
            new RawOrder("D02", "KH02", "SP2", "80.00"),
            new RawOrder("D03", "KH01", "SP1", "30.00"),
            new RawOrder("D04", "KH03", "SP2", "-10.00"),
            new RawOrder("D01", "KH01", "SP1", "120.00")
        );
        Map<String, String> productNames = Map.of(
            "SP1", "Sách", "SP2", "Bút"
        );

        // Giữ đơn hợp lệ đầu tiên theo id trên luồng tuần tự.
        Map<String, Order> unique = input.stream()
            .map(PipelineDemo::normalize)
            .flatMap(Optional::stream)
            .filter(o -> productNames.containsKey(o.productId()))
            .collect(Collectors.toMap(
                Order::id,
                Function.identity(),
                (first, ignored) -> first,
                LinkedHashMap::new
            ));

        // Lookup mã sản phẩm rồi gom nhóm và cộng tiền.
        Map<String, BigDecimal> totals = unique.values().stream()
            .collect(Collectors.groupingBy(
                o -> productNames.get(o.productId()),
                LinkedHashMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, Order::amount, BigDecimal::add
                )
            ));

        totals.forEach((product, amount) ->
            System.out.println(product + ": " + amount)
        );
    }
}
~~~

Kết quả:

~~~text
Sách: 150.00
Bút: 80.00
~~~

Đọc ví dụ theo các bước nghiệp vụ:

- **map + flatMap:** Chuẩn hóa và chỉ giữ những bản ghi tạo được Order hợp lệ; Optional.empty đại diện bản ghi không qua kiểm tra.
- **filter:** Chỉ giữ sản phẩm có trong Map tham chiếu; đây là phép **inner join bằng tra cứu khóa** cho một bảng nhỏ đã có sẵn trong bộ nhớ.
- **toMap:** Loại trùng theo mã đơn; phép gộp chọn giá trị đầu tiên của luồng tuần tự có thứ tự.
- **groupingBy + reducing:** Nhóm theo tên sản phẩm, cộng tiền bằng BigDecimal thay vì double để tránh sai số nhị phân khi tính tiền.

**Giới hạn cố ý của ví dụ:** Bản ghi bị loại chưa được trả về cùng mã lỗi; Map sản phẩm không có lịch sử hiệu lực; việc giữ bản ghi đầu tiên chỉ xử lý lặp trong một lần chạy, không tự chống trùng khi khởi động lại. Đây là bài thực hành về **biến đổi dữ liệu**, chưa phải chương trình streaming có bảo đảm giao nhận.

Một số thao tác cần phân biệt khi tiến xa hơn:

| Thao tác | Câu hỏi cần trả lời |
| --- | --- |
| filter | Loại bản ghi theo điều kiện nào? Có phải lưu lý do loại không? |
| map / flatMap | Một đầu vào thành một đầu ra, không đầu ra, hay nhiều đầu ra? |
| distinct / toMap | Thế nào là cùng một bản ghi: toàn bộ giá trị hay một khóa nghiệp vụ? |
| groupingBy | Khóa nhóm là sản phẩm, khách hàng hay tổ hợp nhiều chiều? |
| reducing | Tổng, đếm, min/max, trung bình có trọng số hay phép kết hợp khác? |
| join | Khóa tra cứu có thể thiếu, trùng hoặc đổi theo thời gian không? |

**Bài tập tăng dần:** Tính thêm số đơn theo sản phẩm; đổi khóa nhóm thành cặp (khách hàng, sản phẩm); tạo kết quả cho sản phẩm không phát sinh đơn; quyết định xem missing product được loại, báo lỗi hay giữ nhãn “không xác định”. So sánh đầu ra với vòng lặp ở chặng 1.

## 5. Chặng 4: Cố định tính đúng của một batch

**Batch** là xử lý một tập dữ liệu hữu hạn, ví dụ một tệp đơn hàng của ngày hôm trước. Nó có điểm bắt đầu và điểm kết thúc rõ; có thể chạy lại cùng đầu vào.

Để bài batch đáng tin cậy, thêm các điều kiện:

- **Đầu vào cố định:** Gắn phiên bản hoặc checksum cho tệp và dữ liệu tham chiếu. Nếu join theo danh mục sản phẩm thay đổi, kết quả cũng có thể thay đổi dù tệp đơn hàng giữ nguyên.
- **Quy tắc xác định:** Chính sách loại trùng, sắp xếp và cách làm tròn phải nhất quán. Tránh dùng giờ hệ thống hiện tại làm dữ liệu đầu vào ngầm.
- **Đầu ra có thể xuất bản an toàn:** Ghi ra tệp tạm rồi thay thế kết quả hoàn chỉnh, hoặc upsert theo khóa batch, để chạy lại không tự cộng thêm lần nữa.
- **Kiểm chứng đối soát:** Ghi số bản ghi nhận, hợp lệ, lỗi, trùng; kiểm tra doanh thu theo sản phẩm và tổng doanh thu từ cùng tập đầu vào.

Một tiêu chí quan trọng: **chạy batch hai lần với cùng đầu vào, tham chiếu và cấu hình phải cho cùng kết quả**, kể cả khi đầu ra trước đó đã tồn tại. Đây là bước chuẩn bị trực tiếp cho bài toán retry khi xử lý dữ liệu liên tục.

## 6. Chặng 5: Chuyển tư duy từ batch sang streaming

Trong **data streaming**, các sự kiện tiếp tục đến và thường không có điểm kết thúc tự nhiên. Hệ thống cần cập nhật kết quả khi dữ liệu đến mà không giữ toàn bộ lịch sử trong RAM.

**Java Stream API** ở phần trước là API duyệt và biến đổi phần tử; tên gọi “Stream” không có nghĩa chương trình tự hỗ trợ luồng sự kiện vô hạn, watermark, checkpoint hay backpressure. Các cơ chế này thường đến từ thiết kế hệ thống, hàng đợi, hoặc nền tảng xử lý streaming.

| Thuộc tính | Batch | Streaming |
| --- | --- | --- |
| Đầu vào | Tập hữu hạn có thể chốt | Luồng liên tục hoặc rất dài |
| Kết quả | Thường hoàn tất sau khi chạy | Có thể cập nhật dần và sửa kết quả tạm |
| Thời gian | Phạm vi tệp/lô thường rõ | Phải xác định event time, processing time và đến muộn |
| Trạng thái | Có thể tính lại trong mỗi lần chạy | Cần duy trì giữa các sự kiện, có giới hạn và phục hồi |
| Lỗi | Có thể chạy lại cả lô | Thường phải retry, replay hoặc khôi phục từ vị trí đọc |

Phân biệt hai mốc thời gian:

- **Event time:** lúc giao dịch thực sự phát sinh, lấy từ sự kiện.
- **Processing time:** lúc chương trình xử lý sự kiện; thay đổi theo độ trễ mạng, hàng đợi và tải hệ thống.

Ví dụ đơn phát sinh 10:04:50 nhưng được nhận 10:06:00. Báo cáo theo **event time** phải gắn nó vào khoảng 10:00–10:05; báo cáo theo **processing time** có thể gắn nó vào 10:05–10:10. Không quy định rõ lựa chọn này thì hai hệ thống đều “chạy đúng code” nhưng cho kết quả khác.

## 7. Chặng 6: Quản lý state, window và dữ liệu đến muộn

Tính doanh thu theo từng cửa sổ 5 phút đòi hỏi giữ **trạng thái** của các nhóm đang mở. Ví dụ khóa state có thể là (productId, windowStart), giá trị là tổng tiền và số đơn hợp lệ.

Với cửa sổ cố định (*tumbling window*) 5 phút, các khoảng có biên trái bao gồm và biên phải loại trừ: [10:00, 10:05), [10:05, 10:10). Sự kiện đúng 10:05:00 thuộc cửa sổ thứ hai. Cửa sổ trượt (*sliding window*) có thể khiến một sự kiện nằm trong nhiều cửa sổ; cửa sổ phiên (*session window*) thường dựa vào quãng ngắt giữa các sự kiện.

~~~java
// Minh họa tìm điểm bắt đầu cửa sổ cố định 5 phút theo UTC.
long windowSizeSeconds = 5 * 60;
long start = Math.floorDiv(eventTime.getEpochSecond(),
                           windowSizeSeconds) * windowSizeSeconds;
Instant windowStart = Instant.ofEpochSecond(start);
~~~

Đây mới là cách **gắn nhãn cửa sổ**; nó không tự xử lý dữ liệu đến muộn hoặc tự giải phóng state.

- **Watermark** biểu thị ước lượng tiến độ event time của luồng: engine xem các sự kiện có thời gian trước watermark là đã muộn theo chính sách được chọn. Ví dụ minh họa, watermark được tính bằng thời điểm sự kiện lớn nhất từng thấy trừ 2 phút; cách triển khai thực tế còn phải xét từng phân vùng, sự kiện ngừng đến và cấu hình của engine.
- **Allowed lateness** quyết định cửa sổ còn có thể nhận cập nhật trong bao lâu sau khi watermark vượt cuối cửa sổ. Cần nêu rõ trường hợp kết quả đã gửi đi được cập nhật/retract hay bỏ qua.
- **State TTL** giới hạn thời gian giữ khóa/cửa sổ để tránh tăng bộ nhớ vô hạn. TTL quá ngắn sẽ làm mất khả năng nhận dữ liệu muộn hoặc khử trùng lặp; quá dài tăng chi phí.
- **Join theo thời gian** phải chọn đúng phiên bản dữ liệu tham chiếu có hiệu lực tại thời điểm sự kiện nếu nghiệp vụ yêu cầu; tra Map hiện tại có thể làm thay đổi cách diễn giải đơn cũ.

Bài thực hành: Gửi ba sự kiện của cùng sản phẩm với event time 10:01, 10:04:50, 10:06 nhưng đến theo thứ tự 10:06, 10:01, 10:04:50. Dự đoán kết quả theo event time với cửa sổ 5 phút, sau đó thử chính sách cho phép đến muộn khác nhau và ghi rõ đầu ra được cập nhật như thế nào.

## 8. Chặng 7: Điều tiết tải, xử lý lỗi và phục hồi

Trong thực tế, tốc độ đầu vào có thể vượt tốc độ ghi cơ sở dữ liệu hoặc tính toán. Nếu chỉ gom sự kiện vào hàng đợi vô hạn, hệ thống có thể hết bộ nhớ.

**Backpressure** là cách truyền tín hiệu hoặc điều khiển tốc độ để nguồn/khâu trước giảm phát hoặc dừng tạm khi khâu sau chưa theo kịp. Có thể kết hợp hàng đợi hữu hạn, giới hạn số tác vụ đồng thời, yêu cầu/ack theo đợt và điều chỉnh tốc độ đọc. Chọn chính sách khi hàng đợi đầy: chờ, giảm tải có kiểm soát hay từ chối có báo cáo; không âm thầm làm mất bản ghi cần bảo toàn.

Tách loại lỗi vì cơ chế xử lý khác nhau:

| Tình huống | Cách xử lý điển hình | Điều cần kiểm tra |
| --- | --- | --- |
| Dữ liệu sai định dạng, thiếu khóa | Ghi vào vùng cách ly/dead-letter kèm lý do | Không retry vô hạn bản ghi không thể tự sửa |
| Kho lưu trữ tạm thời không sẵn sàng | Retry có giới hạn, tăng thời gian chờ, có jitter | Không làm bão tải hoặc ghi trùng |
| Worker dừng đột ngột | Khôi phục từ checkpoint và vị trí nguồn đã ghi nhận | State và offset tương ứng với kết quả đã bền vững |
| Nguồn gửi sự kiện lặp | Dùng khóa nghiệp vụ, dedup có TTL hoặc sink idempotent | Không tính doanh thu hai lần |
| Sự kiện đến quá muộn | Chấp nhận cập nhật, chuyển nhánh xử lý riêng hoặc loại theo chính sách | Người dùng biết báo cáo là tạm/chốt |

Ba mức giao nhận thường gặp: *at-most-once* có thể mất sự kiện khi lỗi, *at-least-once* có thể phát lại và tạo trùng, còn *exactly-once* đòi hỏi cơ chế phối hợp giữa nguồn, trạng thái và đầu ra tương thích. Không thể tuyên bố “exactly-once” chỉ vì đã bật checkpoint; sink bên ngoài còn phải có giao dịch hoặc cơ chế ghi idempotent thích hợp.

Hình dung kịch bản: đã cộng doanh thu vào cơ sở dữ liệu nhưng chương trình dừng trước khi xác nhận đã xử lý sự kiện. Khi chạy lại, sự kiện có thể xuất hiện lần nữa. Nếu câu lệnh là “cộng thêm 120” vô điều kiện, kết quả sai; nếu ghi/upsert theo khóa (eventId hoặc productId + windowStart, tùy thiết kế) cùng cơ chế dedup đúng, hệ thống có thể phục hồi mà không nhân đôi doanh thu.

**Bài thực hành bắt buộc:** Chạy xử lý với 100 sự kiện xác định, chủ động gây lỗi sau khi xử lý một phần, khởi động lại, gửi thêm bản ghi lặp và làm chậm nơi ghi kết quả. Kiểm tra tổng cuối cùng so với kết quả batch chuẩn và đo số lượng sự kiện còn chờ. Giải thích được cơ chế cho phép các phép thử đó vượt qua.

## 9. Chặng 8: Mở rộng phân tán nhưng giữ nguyên ý nghĩa

Khi một tiến trình không đủ tải, dữ liệu có thể được chia **partition** theo khóa để nhiều worker xử lý song song. Ví dụ, muốn tổng hợp doanh thu theo sản phẩm thì các sự kiện cùng productId cần được gom về đúng nơi giữ trạng thái của sản phẩm ấy, thường qua một bước phân phối lại (*shuffle*). Việc khử trùng lặp theo orderId có thể cần khóa phân vùng khác, vì vậy thiết kế nhiều bước phân tán có thể phải chuyển dữ liệu giữa các khâu.

Các câu hỏi phải trả lời trước khi tăng số worker:

- Có bảo toàn thứ tự **trong một partition** không? Đừng mặc định có thứ tự toàn cục giữa các partition.
- Nếu một khóa cực kỳ phổ biến (*hot key*), một worker có trở thành điểm nghẽn không?
- Khi rebalance hoặc worker thất bại, state và vị trí tiêu thụ được chuyển/khôi phục thế nào?
- Các phép tính có tính kết hợp phù hợp để gộp từng phần không? Phép cộng BigDecimal thường có thể gộp tổng, nhưng phép “giữ bản ghi đầu tiên” phụ thuộc quy tắc thứ tự.
- Nhiều worker có cùng phiên bản schema, công thức và dữ liệu tham chiếu hay không?

Chỉ tối ưu song song sau khi có kết quả đối chiếu đúng với bản chạy đơn tiến trình. Tăng throughput nhưng đổi âm thầm ngữ nghĩa join, thứ tự hoặc khử trùng lặp là một lỗi chất lượng dữ liệu.

## 10. Kiểm chứng kết quả ở từng mức

Độ tin cậy cần được chứng minh bằng kiểm tra, đối soát và khả năng quan sát, không chỉ bằng việc chương trình không ném exception.

| Cấp kiểm tra | Ví dụ | Tiêu chí đạt |
| --- | --- | --- |
| Phép toán đơn | Số tiền “120.00” thành BigDecimal, mã “ KH01 ” thành “KH01” | Chuẩn hóa chính xác, dữ liệu lỗi có lý do |
| Pipeline | 5 đơn trong ví dụ, gồm đơn âm và đơn lặp | Sách = 150.00, Bút = 80.00 |
| Tính bất biến | Tổng tiền các nhóm bằng tổng tiền của tập đơn hợp lệ đã dedup | Không thất thoát hoặc cộng hai lần |
| Thời gian | Sự kiện 10:04:50 được nhận lúc 10:06 | Vào đúng cửa sổ theo chính sách event time |
| Phục hồi | Dừng worker sau ghi một phần, xử lý lại | Kết quả cuối cùng vẫn đúng, không xuất bản dữ liệu dở dang |
| Áp lực tải | Nguồn nhanh hơn sink trong khoảng ngắn | Hàng đợi và độ trễ có kiểm soát, không âm thầm rơi dữ liệu |
| Phân tán | So sánh 1 worker và nhiều worker cùng input/config | Kết quả tương đương theo quy tắc nghiệp vụ |

Các chỉ số hữu ích gồm số sự kiện nhận/loại/lặp, độ trễ xử lý, độ trễ event time so với watermark, số bản ghi đang chờ, số lần retry, kích thước state, số sự kiện trễ và độ trễ checkpoint. Đặt cảnh báo theo mức phù hợp với yêu cầu nghiệp vụ; không thể suy ra một ngưỡng đúng cho mọi hệ thống.

## 11. Đề án xuyên suốt để hoàn thành lộ trình

**Bài toán:** Xây dựng pipeline tính doanh thu theo sản phẩm, cho phép nâng cấp lần lượt từ danh sách trong RAM lên tệp batch, rồi luồng sự kiện liên tục và nhiều worker.

Thực hiện theo bốn vòng nâng cấp:

1. **Bản nền:** Định nghĩa RawOrder/Order, bảng sản phẩm, bộ dữ liệu gồm bản ghi hợp lệ, sai và lặp. Dùng Collections và Java Stream API để chuẩn hóa, lọc, join, gom nhóm, tổng hợp. Lưu expected output.
2. **Bản batch:** Đọc tệp theo lô, xuất kết quả cùng thống kê bản ghi lỗi, dùng chính sách khử trùng lặp xác định và kiểm tra chạy lại cùng đầu vào.
3. **Bản streaming:** Thêm event time, cửa sổ 5 phút, watermark, chính sách dữ liệu muộn, state có TTL và đầu ra có thể cập nhật. Mô phỏng sự kiện đến lệch thứ tự.
4. **Bản có phục hồi và phân tán:** Thêm đầu ra idempotent, checkpoint/replay, retry giới hạn, hàng đợi hữu hạn và phân vùng theo khóa. Chạy kịch bản lỗi/áp lực tải và so với expected output.

**Bộ sản phẩm cuối cùng** nên có: sơ đồ pipeline, hợp đồng dữ liệu, bảng quy tắc lỗi/trùng/đến muộn, ví dụ code cho từng giai đoạn, bộ đầu vào–đầu ra cố định, hướng dẫn chạy thử lỗi, cùng bảng đối chiếu batch và streaming.

Bạn đã sẵn sàng đi tiếp trong module DATA_PROCESSING khi trả lời được: **Kết quả có nghĩa gì? Khi dữ liệu sai hoặc đến muộn thì sao? Khi lỗi và chạy lại liệu có mất/đếm lặp? Khi chia tải ra nhiều worker, vì sao kết quả vẫn đúng?** Trả lời bốn câu hỏi ấy bằng quy tắc, ví dụ và phép kiểm thử là mục tiêu thực tế của lộ trình.
