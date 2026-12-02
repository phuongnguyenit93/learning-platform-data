# Xác định câu hỏi nghiệp vụ và ý nghĩa kết quả cần tạo

## 1. Bắt đầu từ quyết định cần hỗ trợ

Trong module **DATA_PROCESSING**, một pipeline có thể chuẩn hóa dữ liệu, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections hoặc Stream API. Tuy nhiên, phép tính chạy đúng chưa chắc tạo ra thông tin đúng với nhu cầu kinh doanh. Nếu chưa xác định rõ câu hỏi nghiệp vụ và ý nghĩa đầu ra, hai pipeline dùng cùng dữ liệu vẫn có thể cho hai con số khác nhau mà mỗi con số đều hợp lý theo cách hiểu riêng.

Ví dụ, yêu cầu “Báo cáo tỷ lệ giao đúng hạn tuần trước theo khu vực” còn để ngỏ nhiều điểm:

- “Tuần trước” được xác định theo ngày tạo đơn, ngày giao hàng hay hạn giao đã cam kết?
- “Đơn hàng” gồm cả đơn hủy, đơn đang giao và đơn đã trả lại không?
- Giao đúng hạn nghĩa là **thời điểm hoàn thành giao không vượt quá hạn cam kết**, hay chỉ cần có trạng thái “đã giao”?
- Đơn chưa giao khi báo cáo được chốt nằm ở mẫu số hay bị loại khỏi thống kê?
- Một đơn có nhiều sự kiện giao hàng được đếm một hay nhiều lần?
- Dữ liệu cập nhật chậm có được sửa lại số liệu đã công bố không?

**Hợp đồng xử lý (processing contract)** là mô tả có thể kiểm chứng về *đầu vào nào được chấp nhận, đơn vị nào được đếm, quy tắc nào tạo nên kết quả và người đọc được phép hiểu kết quả như thế nào*. Hợp đồng này nối câu hỏi nghiệp vụ với thiết kế pipeline và tiêu chí nghiệm thu.

Một chuỗi công việc hợp lý là:

~~~mermaid
flowchart LR
    A["Quyết định nghiệp vụ"] --> B["Câu hỏi đo lường"]
    B --> C["Định nghĩa phạm vi và ý nghĩa chỉ số"]
    C --> D["Hợp đồng dữ liệu đầu vào"]
    D --> E["Lọc, biến đổi, join, gom nhóm, tổng hợp"]
    E --> F["Kiểm chứng và công bố kết quả"]
~~~

## 2. Biến yêu cầu mơ hồ thành câu hỏi đo được

Đừng bắt đầu bằng “viết hàm groupBy thế nào?”. Hãy xác nhận người sử dụng báo cáo sẽ ra quyết định gì từ kết quả. Một câu hỏi tốt thường chỉ rõ **đối tượng, thời gian, phép đo, chiều phân tích và mục đích sử dụng**.

| Thành phần cần làm rõ | Câu hỏi trao đổi với nghiệp vụ | Ví dụ đã chốt |
| --- | --- | --- |
| Người sử dụng và hành động | Ai xem và dùng kết quả để làm gì? | Quản lý vận hành ưu tiên xử lý khu vực có tỷ lệ giao đúng hạn thấp |
| Đơn vị quan sát (grain) | Đếm đơn hàng, kiện hàng hay lượt giao? | Mỗi mã đơn hàng được tính tối đa một lần |
| Tập đối tượng (population) | Những bản ghi nào đủ điều kiện? | Đơn có hạn giao trong tuần, không bị hủy trước khi lấy hàng |
| Chỉ số (measure) | Đếm, tính tổng, trung bình hay tỷ lệ gì? | Số đơn giao đúng hạn / số đơn đủ điều kiện |
| Chiều phân tích (dimension) | Phân nhóm theo đặc tính nào? | Khu vực giao được xác định khi tiếp nhận đơn |
| Thời gian | Dùng mốc thời gian nào, múi giờ nào, khoảng đóng/mở ra sao? | Tuần từ thứ Hai 00:00 đến trước thứ Hai kế tiếp, múi giờ Asia/Ho_Chi_Minh, theo hạn giao |
| Nguồn sự thật | Hệ thống nào có thẩm quyền cho từng trường? | Hạn giao từ dữ liệu cam kết; hoàn tất giao từ sự kiện giao hợp lệ |
| Độ mới và thời điểm chốt | Báo cáo tạm thời hay đã khóa? Sự kiện đến trễ xử lý thế nào? | Chốt bản tuần sau khi kết thúc tuần 48 giờ; bản sửa phải có phiên bản |
| Cách biểu diễn | Đơn vị, độ chính xác, nhóm rỗng và giá trị thiếu thể hiện ra sao? | Tỷ lệ phần trăm làm tròn hai chữ số; mẫu số bằng 0 thì chưa xác định |
| Điều kiện tin cậy | Khi nào kết quả bị từ chối hoặc gắn cảnh báo? | Thiếu hạn giao, trùng mã đơn, thiếu dữ liệu từ hệ thống giao hàng phải được kiểm tra |

Sau khi trao đổi, chuyển yêu cầu thành một câu mô tả có thể kiểm thử:

> Với từng **khu vực**, trong **tuần được chọn theo hạn giao**, hãy tính **tỷ lệ đơn được giao không muộn hơn hạn đã cam kết** trên **tất cả đơn đủ điều kiện đến hạn trong tuần**, kể cả đơn giao muộn hoặc chưa giao tại thời điểm chốt; loại các đơn bị hủy trước khi lấy hàng. Công bố kèm số đơn ở tử số, mẫu số và thời điểm chốt dữ liệu.

Cách viết này giúp người duyệt phát hiện sai lệch về ý nghĩa *trước* khi lập trình.

## 3. Định nghĩa chính xác kết quả: ví dụ tỷ lệ giao đúng hạn

### 3.1. Đơn vị đếm và điều kiện đủ tư cách

Giả sử có hai nguồn dữ liệu:

| Nguồn | Các trường thiết yếu | Vai trò |
| --- | --- | --- |
| Đơn hàng đã được chuẩn hóa | order_id, region, promised_at, canceled_before_pickup | Xác định mỗi đơn, khu vực, hạn giao đã cam kết và điều kiện loại trừ |
| Sự kiện giao hàng hợp lệ | event_id, order_id, delivered_at, trạng thái sự kiện | Xác định thời điểm hoàn tất giao, sau khi khử trùng và xử lý sự kiện đính chính |

Quy tắc nghiệp vụ được chốt cho ví dụ:

1. **Khóa đếm là order_id**: mỗi đơn đủ điều kiện đóng góp đúng một vào mẫu số. Những lần quét trạng thái, gửi lại sự kiện hay nhiều nỗ lực giao không được làm tăng số đơn.
2. **Khoảng tuần dựa trên promised_at**: lấy từ 00:00 thứ Hai đến **trước** 00:00 thứ Hai tuần tiếp theo theo giờ Việt Nam. Ngày tạo đơn hoặc ngày hoàn tất giao không quyết định đơn thuộc tuần nào.
3. **Hạn giao là cam kết đã được chốt với khách trước khi thực hiện giao**. Nếu hệ thống cho phép đổi cam kết, cần quy định phiên bản cam kết nào có hiệu lực; ví dụ này dùng phiên bản đã xác nhận tại thời điểm tiếp nhận giao.
4. **Loại đơn hủy trước khi lấy hàng**. Đơn đã bắt đầu giao nhưng hủy về sau cần quy tắc riêng được nghiệp vụ phê duyệt; không tự áp dụng cùng cách loại trừ.
5. **Một đơn được coi là giao đúng hạn** khi có thời điểm hoàn tất giao hợp lệ và delivered_at ≤ promised_at. Bản ghi chưa có giao hoàn tất tại thời điểm chốt được giữ trong mẫu số và chưa đóng góp vào tử số, với điều kiện nguồn sự kiện đã được xác nhận đầy đủ đến mốc chốt.
6. **Khu vực** là mã khu vực đã chuẩn hóa tại thời điểm tiếp nhận đơn, tránh việc thay đổi vùng quản lý sau này làm thay đổi báo cáo cũ.

Không nên tự biến trường thiếu thành giá trị kinh doanh. Ví dụ, promised_at bị thiếu là lỗi chất lượng đầu vào cần được đánh dấu và xử lý; đó không phải là một đơn “không đúng hạn” hay một đơn có thể âm thầm bỏ khỏi mẫu số. Ngược lại, delivered_at chưa xuất hiện **sau khi đã xác minh độ đầy đủ của nguồn sự kiện** có thể mang ý nghĩa “chưa giao tại thời điểm chốt”.

### 3.2. Công thức, đơn vị và trường hợp biên

Với từng khu vực r và tuần w:

\[
N_{r,w} = \text{số order\_id đủ điều kiện có hạn giao trong tuần }w
\]

\[
T_{r,w} = \text{số đơn trong }N_{r,w}\text{ có delivered\_at} \leq \text{promised\_at}
\]

\[
OTD_{r,w} =
\begin{cases}
100 \times T_{r,w}/N_{r,w}\ \text{(\%)}, & N_{r,w} > 0\\
\text{không xác định}, & N_{r,w} = 0
\end{cases}
\]

Phân biệt rõ **0%** (có đơn đến hạn nhưng không đơn nào giao đúng hạn) với **không xác định** (không có đơn đủ điều kiện để tính tỷ lệ). Làm tròn tỷ lệ đến hai chữ số thập phân **sau khi** tính từ các số đếm nguyên.

Một kết quả ví dụ:

| order_id | Khu vực | Hạn giao (giờ VN) | Giao xong (giờ VN) | Hủy trước lấy hàng? | Diễn giải |
| --- | --- | --- | --- | --- | --- |
| DH01 | Bắc | 17/11/2026 18:00 | 17/11/2026 17:45 | Không | Đủ điều kiện, đúng hạn |
| DH02 | Bắc | 18/11/2026 18:00 | 18/11/2026 19:30 | Không | Đủ điều kiện, trễ hạn |
| DH03 | Bắc | 20/11/2026 18:00 | Chưa có khi chốt | Không | Đủ điều kiện, chưa giao |
| DH04 | Nam | 21/11/2026 18:00 | 21/11/2026 18:00 | Không | Đủ điều kiện, đúng hạn (đúng mốc cam kết) |
| DH05 | Nam | 22/11/2026 18:00 | — | Có | Không tính vào mẫu số |

Tuần ví dụ là khoảng **[16/11/2026 00:00, 23/11/2026 00:00)** theo giờ Việt Nam. Giả sử dữ liệu được chốt tại **25/11/2026 00:00** (48 giờ sau khi tuần kết thúc) và nguồn sự kiện đã được đối soát.

| Khu vực | Số đơn đủ điều kiện (N) | Số giao đúng hạn (T) | Tỷ lệ OTD |
| --- | ---: | ---: | ---: |
| Bắc | 3 | 1 | 33,33% |
| Nam | 1 | 1 | 100,00% |
| Toàn bộ | 4 | 2 | 50,00% |

Tỷ lệ toàn bộ được tính **2 / 4 = 50%**, không phải trung bình đơn giản của 33,33% và 100%. Khi gộp nhóm, phải **cộng tử số và mẫu số trước**, rồi mới chia; trung bình các tỷ lệ khu vực có thể tạo sai lệch vì quy mô khu vực khác nhau.

### 3.3. Ý nghĩa mà người đọc được phép suy ra

Kết quả “Bắc đạt 33,33%” nghĩa là **1 trong 3 đơn đủ điều kiện có hạn giao trong tuần, thuộc Bắc, được giao không trễ hơn hạn cam kết** theo dữ liệu tại thời điểm chốt. Nó **không** tự động có nghĩa rằng chỉ 33,33% đơn đã hoàn tất giao là đúng hạn, cũng không đo tỷ lệ đơn được tạo trong tuần hay chứng minh nguyên nhân giao trễ.

Khi gửi cho người ra quyết định, cần đi kèm N và T. Tỷ lệ 50% của hai đơn có độ chắc chắn và mức độ ưu tiên phân tích khác tỷ lệ 50% của hàng chục nghìn đơn. Có thể bổ sung số đơn giao trễ, chưa giao và tỷ lệ dữ liệu bị loại để giải thích, nhưng các trường đó phải có định nghĩa riêng, không được suy đoán từ OTD.

## 4. Từ định nghĩa nghiệp vụ tới hợp đồng đầu ra

Một dòng kết quả có thể được mô tả bằng các trường sau:

| Trường | Kiểu / ý nghĩa | Ràng buộc |
| --- | --- | --- |
| week_start | Ngày thứ Hai mở đầu tuần, theo Asia/Ho_Chi_Minh | Dùng quy tắc cắt khoảng nhất quán |
| week_end_exclusive | Ngày thứ Hai kế tiếp, không bao gồm trong tuần | week_end_exclusive > week_start |
| region | Mã khu vực đã chuẩn hóa | Thuộc danh mục mã khu vực hợp lệ |
| eligible_orders | Số đơn đủ điều kiện | Số nguyên ≥ 0 |
| on_time_orders | Số đơn giao đúng hạn | 0 ≤ on_time_orders ≤ eligible_orders |
| on_time_rate_pct | 100 × on_time_orders / eligible_orders, làm tròn 2 chữ số | NULL khi eligible_orders = 0; ngược lại từ 0 đến 100 |
| as_of | Mốc dữ liệu dùng để tính bản báo cáo | Có múi giờ rõ ràng, không bị thay đổi ngầm |
| result_version | Phiên bản kết quả tại mốc as_of | Tăng/đổi khi phát hành số liệu điều chỉnh |
| quality_status | Tình trạng kiểm tra chất lượng dữ liệu | Ví dụ: complete, provisional, blocked; quy định nghĩa từng giá trị |

**Khóa kết quả** có thể là (week_start, region, result_version). Nếu giao diện chỉ cho phép một bản hiện hành của mỗi tuần và khu vực, phải công bố quy tắc lựa chọn phiên bản mới nhất. Với một khu vực không có đơn trong tuần, hợp đồng cần chọn một trong hai cách: không phát sinh dòng hoặc phát sinh dòng có eligible_orders = 0 và on_time_rate_pct = NULL. Tuyệt đối không hiển thị 0% như thể đã có đơn và không đơn nào đúng hạn.

Các tiêu chí bất biến (invariants) cần được kiểm tra tự động:

- Không có hai dòng kết quả trùng cùng khóa; không đếm một order_id hai lần trong một nhóm.
- Tất cả phép lọc theo thời gian dùng cùng múi giờ và khoảng **[bắt đầu, kết thúc)**.
- 0 ≤ T ≤ N; số đếm không âm; tỷ lệ khớp với hai số đếm trong giới hạn làm tròn.
- Tổng N và T của các khu vực phải bằng N và T toàn bộ khi danh mục khu vực đầy đủ và các nhóm không giao nhau.
- Lỗi schema, hạn giao thiếu, mã khu vực lạ và thiếu nguồn dữ liệu phải có chính sách xử lý được công bố (từ chối, cách ly hoặc đánh dấu chưa hoàn tất), không được âm thầm làm biến dạng tỷ lệ.

## 5. Thiết kế các bước xử lý theo hợp đồng

Từ định nghĩa trên, pipeline có thể tổ chức như sau:

1. **Đọc và chuẩn hóa**: xác thực schema, order_id, mã khu vực, thời điểm ở dạng Instant và các quy tắc múi giờ; kiểm tra cam kết thời gian và dấu hiệu hủy.
2. **Khử trùng và giải quyết trạng thái**: nhận diện các sự kiện cùng event_id; xác định thời điểm giao hoàn tất có hiệu lực cho mỗi order_id theo quy tắc nghiệp vụ, kể cả sự kiện đính chính.
3. **Join**: ghép một bản ghi đơn hàng đã chuẩn hóa với trạng thái giao tương ứng bằng order_id. Kiểm tra quan hệ một-một ở cấp đơn sau khi xử lý sự kiện, tránh nhân bản dòng do join một-nhiều.
4. **Lọc**: chọn các đơn có promised_at thuộc khoảng tuần và không hủy trước khi lấy hàng. Các đơn chưa giao vẫn phải có mặt ở kết quả trung gian.
5. **Biến đổi**: tạo cờ is_on_time = (delivered_at tồn tại và delivered_at ≤ promised_at).
6. **Gom nhóm, tổng hợp**: nhóm theo tuần và khu vực; đếm số đơn đủ điều kiện và cộng số cờ đúng hạn.
7. **Kiểm chứng và xuất**: kiểm tra bất biến, số lượng nguồn, độ đầy đủ, rồi xuất cùng as_of, result_version và quality_status.

### Minh họa bằng Java Collections và Stream API

Đoạn mã sau tính một tuần từ danh sách **đã chuẩn hóa, khử trùng, join và chốt tại cùng mốc as_of**. Mỗi Order đại diện cho một order_id duy nhất; region và promisedAt hợp lệ. deliveredAt có thể là null khi chưa giao. Quy tắc hủy và thời gian đúng với ví dụ ở trên.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public class OnTimeDelivery {
    public record Order(
            String orderId,
            String region,
            Instant promisedAt,
            Instant deliveredAt,
            boolean canceledBeforePickup) {}

    public record Kpi(
            long eligibleOrders,
            long onTimeOrders,
            BigDecimal onTimeRatePct) {}

    public static Map<String, Kpi> calculate(
            List<Order> normalizedOrders, LocalDate weekStart) {

        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("weekStart must be Monday");
        }

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant from = weekStart.atStartOfDay(zone).toInstant();
        Instant until = weekStart.plusDays(7).atStartOfDay(zone).toInstant();

        Map<String, List<Order>> byRegion = normalizedOrders.stream()
                .filter(o -> !o.canceledBeforePickup())
                .filter(o -> !o.promisedAt().isBefore(from)
                          && o.promisedAt().isBefore(until))
                .collect(Collectors.groupingBy(
                        Order::region, TreeMap::new, Collectors.toList()));

        Map<String, Kpi> result = new LinkedHashMap<>();
        byRegion.forEach((region, orders) -> {
            long eligible = orders.size();
            long onTime = orders.stream()
                    .filter(o -> o.deliveredAt() != null
                              && !o.deliveredAt().isAfter(o.promisedAt()))
                    .count();

            BigDecimal rate = eligible == 0 ? null
                    : BigDecimal.valueOf(onTime)
                        .multiply(BigDecimal.valueOf(100))
                        .divide(BigDecimal.valueOf(eligible),
                                2, RoundingMode.HALF_UP);

            result.put(region, new Kpi(eligible, onTime, rate));
        });
        return result;
    }
}
~~~

**Ranh giới của ví dụ mã:** Hàm chỉ tính trên một snapshot đã được chuẩn bị đúng. Việc khử trùng theo event_id, chọn giao hoàn tất hợp lệ, xác minh order_id không trùng, xử lý promisedAt hoặc region bị thiếu, join và quản lý phiên bản phải được hoàn tất **trước khi gọi**. Hàm trả các khu vực có ít nhất một đơn đủ điều kiện; nếu sản phẩm yêu cầu mọi khu vực kể cả nhóm rỗng, cần ghép với danh mục khu vực và đặt tỷ lệ nhóm rỗng là NULL.

Một lỗi phổ biến là viết trực tiếp “đếm sự kiện giao thành công trong tuần / đếm sự kiện giao trong tuần”. Phép tính đó đo **sự kiện giao**, theo **thời điểm phát sinh giao**, và thường loại mất đơn chưa giao; vì thế không đáp ứng hợp đồng tỷ lệ theo **đơn đến hạn** trong ví dụ.

## 6. Khi thực hiện bằng batch, streaming hoặc xử lý phân tán

**Batch** phù hợp với báo cáo tuần đã chốt: lấy dữ liệu đầu vào của cùng một mốc as_of, xử lý, kiểm tra, xuất một phiên bản. Cần lưu tham số kỳ báo cáo và phiên bản nguồn để tái lập kết quả khi chạy lại. Nếu sự kiện đến muộn làm thay đổi dữ liệu, phát hành một bản điều chỉnh có dấu vết thay vì âm thầm thay số cũ.

**Streaming** phù hợp khi cần theo dõi trong tuần, nhưng chỉ số sẽ thay đổi khi có sự kiện giao mới. Cần lưu trạng thái theo order_id (cam kết giao, trạng thái hủy, sự kiện giao hợp lệ), xác định **event time** và **processing time**, dùng cửa sổ theo promised_at, và quy định thời gian cho phép sự kiện đến trễ. Trong khi cửa sổ chưa chốt, gắn nhãn **provisional**; watermark hay độ trễ 48 giờ chỉ là chính sách chốt, không chứng minh nguồn đã đầy đủ tuyệt đối. Sự kiện sau mốc chốt được sửa kết quả theo chính sách điều chỉnh đã công bố.

**Xử lý phân tán** phải giữ nguyên ý nghĩa đếm đúng một lần mỗi order_id dù dữ liệu được phân vùng và retry. Có thể phân vùng trạng thái sự kiện theo order_id trước, sau đó tổng hợp theo (tuần, khu vực). Khi đầu ra chậm, cần điều tiết tải (backpressure) và kiểm soát bộ nhớ trạng thái; khi lỗi hoặc xử lý lại, dùng checkpoint, khóa sự kiện và đầu ra idempotent để tránh cộng đúp. Không giải quyết các vấn đề này bằng cách đổi công thức nghiệp vụ.

Trong cả ba cách triển khai, cùng một snapshot và cùng bộ quy tắc phải cho **cùng N, T và tỷ lệ**. Khác biệt về độ mới, trạng thái tạm thời hoặc bản điều chỉnh phải được thể hiện ở metadata đầu ra.

## 7. Kiểm thử ý nghĩa trước khi nghiệm thu

Bộ kiểm thử không chỉ kiểm tra hàm chạy được; mỗi trường hợp cần gắn với một quy tắc nghiệp vụ:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| promised_at đúng bằng đầu tuần | Được tính trong tuần đó |
| promised_at đúng bằng mốc đầu tuần kế tiếp | Không thuộc tuần trước; thuộc tuần kế tiếp |
| delivered_at đúng bằng promised_at | Đúng hạn |
| delivered_at muộn một giây so với promised_at | Trễ hạn |
| Đơn chưa giao tại as_of, nguồn đã xác nhận đầy đủ | Có trong mẫu số, không có trong tử số |
| Đơn hủy trước khi lấy hàng | Loại khỏi tử số và mẫu số |
| Một sự kiện giao được gửi lại nhiều lần | Chỉ một đơn được đếm |
| Join làm phát sinh hai bản ghi cho cùng order_id | Báo lỗi hoặc chuẩn hóa lại; không cộng hai lần |
| Thiếu promised_at hoặc vùng không hợp lệ | Đưa vào xử lý lỗi theo chính sách; không tự ý bỏ |
| Một khu vực không có đơn đủ điều kiện | Không phát sinh dòng hoặc trả tỷ lệ NULL theo hợp đồng đã chọn |
| Sự kiện giao đến trễ sau công bố | Xử lý theo chính sách công bố phiên bản điều chỉnh |
| Tổng hợp hai khu vực có quy mô khác nhau | Cộng N và T trước khi tính tỷ lệ chung |

**Bài tự kiểm tra:** Khu vực A có 2 đơn đến hạn, cả 2 giao đúng hạn; khu vực B có 8 đơn đến hạn, 1 đơn đúng hạn. Tỷ lệ chung là bao nhiêu? Theo hợp đồng, N = 2 + 8 = 10, T = 2 + 1 = 3, nên tỷ lệ chung **30,00%**. Trung bình đơn giản của 100% và 12,50% là 56,25%, không phản ánh 10 đơn được đo.

Trước khi chuyển sang thiết kế kỹ thuật, chủ sở hữu nghiệp vụ và nhóm dữ liệu nên cùng xác nhận:

- Người sử dụng và quyết định được hỗ trợ đã rõ.
- Đơn vị đếm, tập đối tượng, mốc thời gian và nguồn dữ liệu có thể kiểm chứng.
- Công thức, quy tắc loại trừ, cách xử lý dữ liệu thiếu/trùng/đến trễ và trường hợp mẫu số bằng 0 đã được thống nhất.
- Mẫu đầu ra thể hiện được **giá trị, ý nghĩa, phạm vi, thời điểm chốt, phiên bản và chất lượng**.
- Bộ ví dụ có cả trường hợp đúng, sai, ranh giới và bản ghi lỗi, với kết quả mong đợi cụ thể.

Khi những điểm này đã được chốt, các quyết định triển khai như lọc bằng Stream, join, groupBy, thiết kế cửa sổ thời gian, quản lý trạng thái hay kiểm chứng pipeline đều có một tiêu chuẩn rõ ràng để đối chiếu: **kết quả trả về phải trả lời đúng câu hỏi nghiệp vụ đã thống nhất**.
