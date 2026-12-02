# Giữ bản ghi đầu tiên, cuối cùng hoặc có phiên bản cao nhất

## 1. Chọn bản ghi đại diện là một quyết định nghiệp vụ

Trong module **DATA_PROCESSING**, pipeline thường đọc dữ liệu từ tệp, database, API hoặc luồng sự kiện, rồi chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections và Stream API. Một thực thể như đơn hàng có thể xuất hiện nhiều lần do gửi lại dữ liệu, cập nhật trạng thái, chạy lại job, lỗi mạng hoặc nhận sự kiện đến muộn. Trước khi tổng hợp, cần quyết định **những dòng nào biểu diễn cùng một thực thể** và **dòng nào được giữ**.

Ví dụ, ba bản ghi cùng `orderId = "DH01"`:

| Thứ tự xuất hiện trong nguồn | Phiên bản (`revision`) | Thời gian nghiệp vụ | Tổng tiền (nghìn đồng) |
| ---: | ---: | --- | ---: |
| 10 | 1 | 09:00 | 100 |
| 11 | 3 | 09:30 | 130 |
| 12 | 2 | 09:15 | 120 |

Với cùng tập ba dòng:

- **Giữ đầu tiên theo thứ tự nguồn:** chọn revision 1 (100).
- **Giữ cuối cùng theo thứ tự nguồn:** chọn revision 2 (120).
- **Giữ phiên bản cao nhất:** chọn revision 3 (130).
- **Giữ bản ghi có thời gian nghiệp vụ mới nhất:** cũng chọn revision 3 trong ví dụ này, nhưng đó là **một tiêu chí thứ tư**, không phải luôn đồng nghĩa với “cuối cùng”.

Nếu pipeline cộng cả ba dòng, doanh thu bị tính thành 350 thay vì một trạng thái đơn hàng. Nếu tùy tiện giữ dòng cuối, một cập nhật cũ đến muộn có thể ghi đè trạng thái mới. Cần thỏa thuận rõ **khóa nhóm**, **quy tắc chọn bản ghi** và **thứ tự có thẩm quyền** trước khi lập trình.

> **Mục tiêu của bài:** hiểu khi nào dùng chiến lược giữ đầu tiên, giữ cuối cùng hoặc giữ phiên bản cao nhất; xây được bộ chọn xác định, xử lý xung đột và kiểm chứng kết quả khi chạy batch, streaming hoặc phân tán.

## 2. Phân biệt bản sao, bản sửa đổi và thực thể

Các thuật ngữ “trùng lặp” thường che giấu ba tình huống khác nhau:

| Tình huống | Ví dụ | Cách xử lý thường phù hợp |
| --- | --- | --- |
| **Bản sao vật lý của cùng sự kiện** | Event `E17` được gửi lại hai lần do retry | Chống trùng theo `eventId` hoặc định danh nguồn; không phát sinh tác dụng phụ lần hai |
| **Hai phiên bản của cùng thực thể** | Đơn `DH01` có revision 1 rồi revision 2 | Chọn bản đại diện theo quy tắc first/last/max-version, hoặc lưu lịch sử nếu cần |
| **Hai sự kiện hợp lệ khác nhau** | Đơn `DH01` có sự kiện “đã lấy hàng” và “đã giao” | Không gộp mất sự kiện nếu bài toán là lịch sử chuyển trạng thái |

**Đơn vị quan sát (grain)** phải được xác định trước. Báo cáo “mỗi đơn hàng một dòng” có thể dùng khóa `orderId`; thống kê “mỗi lần giao một dòng” có thể dùng `deliveryAttemptId`; nhật ký sự kiện thường dùng `eventId`. Việc group theo `orderId` trên bảng lịch sử không có nghĩa mọi sự kiện đều là bản sao cần xóa.

Ví dụ hệ thống nhiều khách hàng có thể tái sử dụng mã `DH01` cho các tenant khác nhau. Khi đó khóa thực thể phải là `(tenantId, orderId)`; chỉ lấy `orderId` sẽ gộp nhầm các đơn không liên quan. Ngược lại, trường `region` có thể đổi theo từng revision nên thường **không** được dùng trong khóa nhận diện cùng đơn.

### 2.1. Ba câu hỏi phải trả lời trước khi khử trùng

1. **Trùng theo khóa nào?** Khóa sự kiện, khóa thực thể hay khóa kết hợp với kỳ/phiên bản?
2. **Đầu tiên/cuối cùng theo cái gì?** Thứ tự xuất hiện trong một snapshot có tính xác định, offset log, số thứ tự nguồn, `eventTime` hay `ingestedAt`?
3. **Bản nào thắng khi cùng phiên bản hoặc cùng thời điểm?** Chấp nhận bản sao có payload giống nhau, từ chối payload xung đột hay dùng một quy tắc phá hòa đã được nghiệp vụ chấp thuận?

Chỉ biết “giữ dòng đầu” hay “giữ dòng cuối” mà không biết **dòng nào là đầu/cuối** chưa đủ tạo ra hợp đồng xử lý.

## 3. Ba chiến lược và ý nghĩa của chúng

### 3.1. Giữ bản ghi đầu tiên (first wins)

Với một khóa thực thể `k`, giả sử mỗi dòng có số thứ tự nguồn `sourceSequence`. **First wins** chọn dòng có `sourceSequence` nhỏ nhất:

\[
first(k) = \operatorname*{arg\,min}_{r:\,key(r)=k}
               sourceSequence(r)
\]

Đây có thể là quy tắc phù hợp khi nghiệp vụ cần giữ **lần đăng ký ban đầu**, **sự kiện chấp nhận đầu tiên** hoặc **giá trị tại thời điểm tạo**. Nhưng nó không phù hợp để dựng trạng thái hiện tại của đơn đã cập nhật: những thay đổi hợp lệ sau đó sẽ bị bỏ qua.

Với Java `Stream`:

~~~java
// Chỉ đúng khi input là List giữ nguyên thứ tự nguồn đã cam kết
// và ta muốn lấy phần tử đầu tiên có khóa tương ứng.
Optional<OrderEvent> first = events.stream()
        .filter(e -> e.orderId().equals("DH01"))
        .findFirst();
~~~

`findFirst()` hoạt động theo **encounter order** của stream có thứ tự. Nếu nguồn là `HashSet`, phép đọc song song không có thứ tự đã cam kết, hoặc dữ liệu từ nhiều partition không có thứ tự tổng, “đầu tiên” có thể thay đổi. Tốt hơn là có `sourceSequence` do nguồn cấp và chọn `min` theo trường đó.

Nếu nguồn **không bảo đảm thứ tự** giữa các dòng có cùng khóa, first wins không thể tự động cho kết quả tái lập chỉ bằng việc đổi `List` thành stream.

### 3.2. Giữ bản ghi cuối cùng (last wins)

**Last wins theo thứ tự nguồn** chọn dòng có `sourceSequence` lớn nhất:

\[
last(k) = \operatorname*{arg\,max}_{r:\,key(r)=k}
              sourceSequence(r)
\]

Cách này phù hợp khi nguồn đảm bảo các bản ghi cập nhật cho cùng khóa được ghi theo **thứ tự có thẩm quyền**, ví dụ một log theo từng khóa có thứ tự tăng và không nhận lại trạng thái cũ dưới hình thức bản cập nhật mới. Nếu nguồn chỉ phản ánh **thứ tự nhận**, một revision thấp đến muộn vẫn có thể trở thành dòng cuối và làm lùi trạng thái.

**Không đồng nhất ba loại “cuối”:**

- **Cuối trong mảng:** phần tử xuất hiện cuối của một `List`.
- **Cuối theo nguồn:** sự kiện có vị trí/sequence lớn nhất trong một nguồn có thứ tự xác định.
- **Muộn nhất theo thời gian nghiệp vụ:** bản ghi có `eventTime` lớn nhất, có quy tắc phá hòa khi cùng thời điểm.

Trên một luồng giao hàng, một sự kiện xảy ra lúc 09:15 có thể được tiếp nhận **sau** sự kiện lúc 09:30 do kết nối chậm. Last-by-arrival và max-by-event-time cho kết quả khác nhau. Hợp đồng phải chỉ rõ cách nào trả lời được câu hỏi nghiệp vụ.

### 3.3. Giữ phiên bản cao nhất (max-version wins)

Nếu mỗi cập nhật của thực thể có một **revision đơn điệu tăng** do hệ thống nguồn có thẩm quyền cấp, chọn:

\[
maxVersion(k) = \operatorname*{arg\,max}_{r:\,key(r)=k}
                   version(r)
\]

Chiến lược này thường thích hợp để dựng **trạng thái hiện hành** từ các phiên bản được nhận không đúng thứ tự. Trong ví dụ đầu bài, revision 3 thắng revision 2 dù revision 2 đến sau.

Điều kiện thiết yếu:

- Version phải có ý nghĩa và phạm vi rõ ràng: tăng **cho từng thực thể**, hay toàn hệ thống? Version có bị reset khi tái tạo thực thể không?
- Nếu các hệ thống khác nhau cùng ghi sửa đổi, cần định nghĩa ai có thẩm quyền cấp version và cách xử lý cập nhật đồng thời. Không thể tự coi hai số version từ hai nguồn độc lập là so sánh được.
- **Cùng khóa và cùng version nhưng payload khác nhau là xung đột**, không phải “hai bản sao giống nhau”. Nếu hợp đồng không có quy tắc giải quyết xung đột, cần từ chối hoặc cách ly để kiểm tra.
- **Tombstone/xóa** cũng phải tham gia phép chọn phiên bản. Nếu revision 4 là lệnh xóa, lọc bỏ bản ghi xóa *trước khi* chọn max-version có thể khiến revision 3 cũ hiện trở lại.

Nếu nguồn không cấp version đáng tin cậy, có thể cần `eventTime`, thứ tự log, sequence toàn cục hoặc cơ chế giải quyết xung đột khác. **Không tự dùng thời gian ingestion như một phiên bản nghiệp vụ.**

### 3.4. Bảng quyết định nhanh

| Mục tiêu | Tiêu chí thường chọn | Nguy cơ cần kiểm soát |
| --- | --- | --- |
| Lưu thông tin được ghi nhận đầu tiên | First theo sequence nguồn | Bỏ qua bản cập nhật hợp lệ |
| Lấy thao tác cuối của một log có thứ tự theo khóa | Last theo sequence nguồn | Sự kiện cũ đến muộn hoặc nguồn ghi lặp |
| Dựng trạng thái hiện tại khi cập nhật đến đảo thứ tự | Max-version của nguồn có thẩm quyền | Version trùng nhưng payload xung đột; xử lý tombstone |
| Tìm sự kiện xảy ra muộn nhất | Max-event-time kèm khóa phá hòa | Đồng hồ sai, timestamp trùng, sự kiện đến trễ |
| Đếm số sự kiện duy nhất | Dedup theo eventId | Không được gộp các sự kiện khác nhau chỉ vì cùng orderId |

## 4. Tình huống xuyên suốt: đơn hàng có cập nhật đến muộn

Giả sử một snapshot sự kiện đơn hàng từ **một log có số thứ tự nguồn duy nhất và tăng**. Mỗi dòng có `sourceSequence`, `revision`, `occurredAt`, `region`, `amountCents` và `deleted`. Mã đơn được xem là duy nhất trong nguồn của ví dụ; tiền lưu dưới dạng **đơn vị nhỏ nhất** để tránh sai số dấu phẩy động.

| sourceSequence | orderId | revision | occurredAt (UTC) | amountCents | deleted | Ghi chú |
| ---: | --- | ---: | --- | ---: | --- | --- |
| 10 | DH01 | 1 | 20/11 09:00 | 10000 | false | Tạo đơn ban đầu |
| 11 | DH01 | 3 | 20/11 09:30 | 13000 | false | Bản cập nhật mới nhất theo revision |
| 12 | DH01 | 2 | 20/11 09:15 | 12000 | false | Cập nhật cũ được nhận muộn |
| 20 | DH02 | 1 | 20/11 10:00 | 5000 | false | Bản ghi lần đầu |
| 21 | DH02 | 1 | 20/11 10:00 | 5000 | false | Bản gửi lại cùng revision, cùng payload |
| 30 | DH03 | 1 | 20/11 11:00 | 9000 | false | Bản đang hoạt động |
| 31 | DH03 | 2 | 20/11 11:30 | 9000 | true | Phiên bản đánh dấu xóa |

Cả bảy dòng có `region = "HCM"` trong ví dụ và đã được chuẩn hóa. Có **7 dòng vật lý**, **6 cặp (orderId, revision) duy nhất** và **3 orderId**.

Kết quả của từng chiến lược:

| orderId | First theo sequence | Last theo sequence | Max-version |
| --- | --- | --- | --- |
| DH01 | revision 1, 10000 | revision 2, 12000 | **revision 3, 13000** |
| DH02 | revision 1 tại vị trí 20 | revision 1 tại vị trí 21 | revision 1; chọn bản sao chuẩn tắc |
| DH03 | revision 1, đang hoạt động | revision 2, **deleted=true** | revision 2, **deleted=true** |

Nếu bài toán là **dựng ảnh trạng thái mới nhất**, max-version được chọn cho nguồn dữ liệu này. Khi tính tổng `amountCents` của các đơn **đang hoạt động**, phải **chọn phiên bản trước, sau đó mới loại bản được đánh dấu xóa**: DH01 = 13000, DH02 = 5000, DH03 đã xóa. Tổng là **18000 cents**. Cộng toàn bộ 7 dòng hoặc lọc tombstone trước khi chọn phiên bản đều có nguy cơ làm sai báo cáo.

Lưu ý cách chọn **bản đại diện cho DH02**: cả hai lần gửi có cùng version và cùng payload, nhưng khác vị trí nguồn. Khi chọn max-version cần thêm quy tắc phá hòa có tính xác định (ví dụ chọn `sourceSequence` nhỏ hơn). Chọn bản nào không làm đổi dữ liệu nghiệp vụ trong trường hợp này, nhưng giúp metadata đầu ra không thay đổi ngẫu nhiên giữa các lần chạy.

## 5. Định nghĩa hợp đồng lựa chọn bản ghi

Trước khi viết code, có thể ghi rõ:

| Thành phần hợp đồng | Giá trị minh họa | Tác dụng |
| --- | --- | --- |
| Đơn vị đầu ra | Một bản đại diện cho mỗi `orderId` | Không còn nhiều bản sửa đổi của cùng đơn |
| Khóa thực thể | `orderId` đã chuẩn hóa, duy nhất trong nguồn | Xác định phạm vi gộp |
| Khóa bản sửa đổi | `(orderId, revision)` | Nhận diện cùng revision |
| Thứ tự nguồn | `sourceSequence` tăng và duy nhất trong snapshot | Cơ sở cho first/last |
| Quy tắc xung đột | Cùng khóa revision, payload khác nhau → **reject/quarantine** | Không tự chọn bản không có thẩm quyền |
| Quy tắc hòa | Khi revision bằng nhau và payload giống nhau, ưu tiên sequence nhỏ hơn | Tạo đầu ra xác định |
| Cờ xóa | Tombstone tham gia chọn; chỉ lọc ở bước tạo ảnh các bản còn hiệu lực | Không làm sống lại dữ liệu đã xóa |
| Phạm vi dữ liệu | Source snapshot hoặc tập offset đã chốt | Tái lập kết quả |
| Phiên bản luật | `dedupRuleVersion` và schema/version nguồn | Phân biệt retry với tính lại theo luật mới |
| Chất lượng kết quả | Số dòng nhận, số bản sao, số revision, số khóa, số xung đột | Đối soát mất/trùng |

Đối với nhiều partition, `sourceSequence` của ví dụ phải là **thứ tự tổng có thẩm quyền** hoặc thứ tự theo từng khóa do nguồn cung cấp. Kafka offset đơn lẻ **chỉ có thứ tự bên trong một partition**; không được so offset của partition 0 với offset của partition 1 để kết luận sự kiện nào “cuối cùng” trên toàn hệ thống. Có thể dùng khóa `(topic, partition, offset)` để nhận diện sự kiện, nhưng bộ ba đó chưa tự tạo ra thứ tự nghiệp vụ giữa các partition.

### Những bất biến quan trọng

- Sau lựa chọn, số bản ghi đại diện tối đa bằng số khóa thực thể duy nhất.
- Mỗi khóa chỉ có **một** bản được chọn, với chính sách rõ ràng về tombstone.
- Bản chọn first có thứ tự nguồn **nhỏ nhất** trong nhóm; last có thứ tự **lớn nhất**; max-version có version **lớn nhất**.
- Với cùng khóa và version, các bản sao hợp lệ phải có payload nhất quán. Nếu xung đột, công đoạn dừng/cách ly theo hợp đồng.
- Thay thứ tự duyệt bộ nhớ không được làm đổi kết quả khi thứ tự so sánh và quy tắc phá hòa đã được cố định.
- Không làm mất dòng nguồn thô cần thiết cho audit hoặc dựng lại lịch sử nếu có yêu cầu truy vết.

## 6. Java 17: ba chiến lược bằng Comparator và Stream API

Ví dụ sau sử dụng Java 17. Nó cố định định nghĩa `sourceSequence` là một thứ tự toàn phần duy nhất của **snapshot một log đã chốt**. Hai bản cùng `(orderId, version)` chỉ được xem là bản gửi lại hợp lệ khi **payload nghiệp vụ giống nhau**. Ở đây payload gồm thời gian nghiệp vụ, mã khu vực, số tiền và cờ xóa; số thứ tự nguồn là metadata vận chuyển nên không tham gia so payload.

~~~java
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class SelectOrderRevision {
    private SelectOrderRevision() {}

    public enum Choice { FIRST, LAST, HIGHEST_VERSION }

    public record Event(
            String orderId,
            long version,
            Instant occurredAt,
            long sourceSequence,
            String region,
            long amountCents,
            boolean deleted) {}

    private record RevisionKey(String orderId, long version) {}

    private record Payload(
            Instant occurredAt, String region,
            long amountCents, boolean deleted) {}

    // Bảo vệ giả định về nguồn trước khi chọn bản đại diện.
    private static Collection<Event> validateAndDedupSource(
            List<Event> input) {

        Map<Long, Event> bySourceSequence = new HashMap<>();
        Map<RevisionKey, Payload> byRevision = new HashMap<>();

        for (Event e : input) {
            Objects.requireNonNull(e, "event");
            if (e.orderId() == null || e.orderId().isBlank()
                    || e.version() <= 0
                    || e.sourceSequence() < 0
                    || e.occurredAt() == null
                    || e.region() == null || e.region().isBlank()
                    || e.amountCents() < 0) {
                throw new IllegalArgumentException("Invalid event: " + e);
            }

            // Đọc lại đúng sự kiện ở cùng vị trí không tạo sự kiện mới.
            Event atPosition =
                    bySourceSequence.putIfAbsent(e.sourceSequence(), e);
            if (atPosition != null && !atPosition.equals(e)) {
                throw new IllegalArgumentException(
                        "Conflicting source sequence: " + e.sourceSequence());
            }

            // Cùng entity/version phải có cùng nội dung nghiệp vụ.
            RevisionKey key = new RevisionKey(e.orderId(), e.version());
            Payload payload = new Payload(
                    e.occurredAt(), e.region(),
                    e.amountCents(), e.deleted());
            Payload earlier = byRevision.putIfAbsent(key, payload);
            if (earlier != null && !earlier.equals(payload)) {
                throw new IllegalArgumentException(
                        "Conflicting revision: " + key);
            }
        }
        return bySourceSequence.values();
    }

    private static Comparator<Event> ranking(Choice choice) {
        return switch (choice) {
            // Bản tốt nhất là bản có sequence nhỏ nhất.
            case FIRST -> Comparator
                    .comparingLong(Event::sourceSequence)
                    .reversed();

            // Bản tốt nhất là bản có sequence lớn nhất.
            case LAST -> Comparator
                    .comparingLong(Event::sourceSequence);

            // Version cao nhất thắng; nếu cùng version và payload,
            // chọn sequence nhỏ nhất để phá hòa có tính xác định.
            case HIGHEST_VERSION -> Comparator
                    .comparingLong(Event::version)
                    .thenComparing(Comparator
                            .comparingLong(Event::sourceSequence)
                            .reversed());
        };
    }

    public static SortedMap<String, Event> select(
            List<Event> input, Choice choice) {

        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(choice, "choice");

        Comparator<Event> rank = ranking(choice);
        SortedMap<String, Event> selected =
                validateAndDedupSource(input).stream()
                .collect(Collectors.toMap(
                        Event::orderId,
                        Function.identity(),
                        (a, b) -> rank.compare(a, b) >= 0 ? a : b,
                        TreeMap::new));

        return Collections.unmodifiableSortedMap(selected);
    }

    public static long activeAmountCents(
            SortedMap<String, Event> selected) {
        return selected.values().stream()
                .filter(e -> !e.deleted()) // Chỉ lọc sau khi chọn.
                .mapToLong(Event::amountCents)
                .sum();
    }

    public static void main(String[] args) {
        Instant t0900 = Instant.parse("2026-11-20T09:00:00Z");
        Instant t0915 = Instant.parse("2026-11-20T09:15:00Z");
        Instant t0930 = Instant.parse("2026-11-20T09:30:00Z");
        Instant t1000 = Instant.parse("2026-11-20T10:00:00Z");
        Instant t1100 = Instant.parse("2026-11-20T11:00:00Z");
        Instant t1130 = Instant.parse("2026-11-20T11:30:00Z");

        List<Event> source = List.of(
                new Event("DH01", 1, t0900, 10, "HCM", 10000, false),
                new Event("DH01", 3, t0930, 11, "HCM", 13000, false),
                new Event("DH01", 2, t0915, 12, "HCM", 12000, false),
                new Event("DH02", 1, t1000, 20, "HCM", 5000, false),
                new Event("DH02", 1, t1000, 21, "HCM", 5000, false),
                new Event("DH03", 1, t1100, 30, "HCM", 9000, false),
                new Event("DH03", 2, t1130, 31, "HCM", 9000, true));

        for (Choice choice : Choice.values()) {
            SortedMap<String, Event> result = select(source, choice);
            System.out.println(choice + ": " + result.values().stream()
                    .map(e -> e.orderId() + "=v" + e.version()
                            + "@" + e.sourceSequence())
                    .toList());
        }

        var current = select(source, Choice.HIGHEST_VERSION);
        System.out.println(activeAmountCents(current)); // 18000
    }
}
~~~

### 6.1. Giải thích cách bộ chọn hoạt động

- `validateAndDedupSource` kiểm tra dữ liệu và bỏ những bản đọc lại **giống hệt ở cùng sourceSequence**. Bản gửi lại ở **vị trí nguồn khác** nhưng cùng revision và payload vẫn tồn tại ở mức vật lý; nó không làm tăng số thực thể ở đầu ra.
- `ranking(FIRST)` đảo comparator theo sequence để `rank.compare(a,b) >= 0` chọn **sequence thấp hơn**. `LAST` chọn sequence cao hơn.
- `ranking(HIGHEST_VERSION)` ưu tiên version cao nhất. Nếu hai dòng cùng version và payload, chọn vị trí nguồn nhỏ hơn làm quy tắc phá hòa. Nếu cùng version mà payload khác nhau, mã **ném lỗi trước khi lựa chọn**.
- `Collectors.toMap` ghép theo `orderId` và dùng hàm chọn bản thắng có tính xác định theo comparator. Kết quả là `TreeMap` để duyệt theo orderId ổn định; **thứ tự key của map không quyết định bản ghi nào thắng**.
- `activeAmountCents` chỉ loại tombstone **sau khi** đã chọn bản theo chiến lược. Nếu xóa được biểu diễn bằng bản sửa đổi mới nhất, thứ tự này ngăn việc “phục sinh” bản cũ.

Kết quả mong đợi:

~~~text
FIRST:           [DH01=v1@10, DH02=v1@20, DH03=v1@30]
LAST:            [DH01=v2@12, DH02=v1@21, DH03=v2@31]
HIGHEST_VERSION: [DH01=v3@11, DH02=v1@20, DH03=v2@31]
18000
~~~

**Giới hạn cố ý của ví dụ:** record `Event` đòi đủ các trường kể cả đối với tombstone; nhiều hệ thống CDC thực tế phát tombstone với payload tối thiểu hoặc null. Khi đó phải thiết kế schema sự kiện và cách áp dụng xóa riêng. `sourceSequence` phải duy nhất và có thứ tự trong phạm vi dữ liệu đang chọn; nếu đọc nhiều log độc lập, không thể dùng trực tiếp các con số này như một thứ tự chung. Code không ghi database, không quản lý checkpoint và không bảo đảm chống ghi trùng vào sink; những nhiệm vụ đó thuộc hợp đồng vận hành của pipeline.

### 6.2. Vì sao không dùng merge function đơn giản?

Hai cách viết sau nhìn gọn nhưng dễ gây sai lệch:

~~~java
// (a, b) -> a: giữ bản đầu theo thứ tự gặp khi gộp.
// (a, b) -> b: giữ bản cuối theo thứ tự gặp khi gộp.
Map<String, Event> result = source.stream()
        .collect(Collectors.toMap(
                Event::orderId,
                Function.identity(),
                (a, b) -> b));
~~~

Nếu chỉ có một `List` tuần tự và hợp đồng xác định **thứ tự của List là thẩm quyền**, `(a,b) -> b` có thể đáp ứng last wins. Nhưng với tập đầu vào được đọc từ `HashMap`, `unordered()`, nhiều nguồn phân vùng hoặc merge từ các worker, encounter order có thể thay đổi. Một lần chạy lại có thể giữ bản khác mà không hề thay dữ liệu nghiệp vụ. Khi cần tính tái lập, hãy đưa thứ tự ra **thành một trường có nguồn gốc rõ ràng**, rồi so sánh tường minh.

## 7. Chọn bản ghi trước hay sau normalize, filter và join?

### 7.1. Khóa chuẩn hóa và nhận diện trùng

Nếu mã `orderId` được phép có khoảng trắng bao quanh, `" DH01 "` và `"DH01"` có thể đại diện cùng một thực thể **chỉ khi hợp đồng cho phép chuẩn hóa đó**. Ngược lại, tùy tiện đổi chữ hoa/thường hoặc bỏ dấu gạch có thể hợp nhất hai ID khác nhau. Cần giữ cả khóa nguồn và khóa chuẩn nếu cần audit các xung đột.

**Không dùng toàn bộ record làm khóa trùng thực thể** nếu mục tiêu là “một bản sửa đổi được chọn trên mỗi orderId”: hai revision có nội dung khác nhau sẽ không bao giờ bằng nhau. Cũng không dùng chỉ `orderId` để dedup event khi muốn giữ lịch sử từng thay đổi.

### 7.2. Lọc trạng thái sau lựa chọn

Giả sử `DH03` có revision 1 còn hoạt động và revision 2 là tombstone. Nếu viết:

~~~java
// Sai nếu mục tiêu là dựng trạng thái hiện hành:
source.stream()
        .filter(e -> !e.deleted())
        .collect(/* chọn bản có version cao nhất */);
~~~

thì revision 2 bị loại quá sớm; revision 1 có thể bị giữ như thể đơn chưa từng bị xóa. Với yêu cầu dựng ảnh trạng thái mới nhất, cần **giữ tombstone tham gia chọn revision**, sau đó mới xét có nên hiện thực thể trong danh sách hoạt động hay không.

Tương tự, nếu một đơn phiên bản cũ có `status = ACTIVE` còn phiên bản mới có `status = CANCELLED`, lọc `ACTIVE` trước khi chọn max-version sẽ làm báo cáo chứa đơn đã hủy. Cần xác định chỉ số đang đo **trạng thái hiện tại** hay **tất cả sự kiện từng ACTIVE**; hai câu hỏi đòi thứ tự xử lý khác nhau.

### 7.3. Khử trùng trước khi join và aggregate

Nếu một bản ghi đơn hàng có ba revision và bảng khu vực có hai phiên bản hiệu lực, join trực tiếp có thể tạo sáu dòng. Tổng hợp `SUM(amount)` sẽ bị nhân bản, ngay cả khi phép cộng chính xác. Với báo cáo trạng thái hiện hành:

1. Chuẩn hóa và kiểm tra schema/khóa.
2. Khử trùng vật lý và xử lý xung đột revision.
3. Chọn một bản có hiệu lực cho mỗi thực thể theo hợp đồng.
4. Áp chính sách tombstone, trạng thái và lọc nghiệp vụ.
5. Join bảng tham chiếu đúng phiên bản hoặc theo thời điểm hiệu lực.
6. GroupBy và tổng hợp, kiểm tra số dòng và bất biến.

Với thống kê “số lần cập nhật trong ngày”, **không được gộp các revision hợp lệ**: khi đó cần khử bản sao theo eventId nhưng giữ mọi sự kiện cập nhật khác nhau. Việc xếp thứ tự các bước phải đi theo **grain của kết quả**.

## 8. Batch, streaming và xử lý phân tán

### 8.1. Batch: kết quả tái lập được

Batch thường xử lý một tập dữ liệu hữu hạn, có thể nhóm theo `orderId` rồi chọn bản. Để chạy lại cho cùng kết quả, cần cố định:

- Source snapshot/manifest, schema và phiên bản bảng mã.
- Khóa thực thể, phiên bản luật chuẩn hóa và chiến lược first/last/max-version.
- Trường sắp thứ tự có thẩm quyền, quy tắc phá hòa và cách xử lý xung đột.
- Phạm vi thời gian, chính sách tombstone và phiên bản kết quả đầu ra.

Khi chạy lại với cùng dữ liệu, chiến lược chọn phải **bất biến khi đảo thứ tự đọc** nếu hợp đồng dựa trên `sourceSequence` hoặc `version`, chứ không dựa vào encounter order. Nếu dữ liệu đầu vào thay đổi vì backfill, kết quả mới có thể khác hợp lệ và cần phiên bản công bố mới.

### 8.2. Streaming: cập nhật không theo thứ tự và thời gian giữ state

Streaming thường có **at-least-once delivery**, khiến sự kiện có thể được nhận lại sau retry hoặc restart. Nếu chọn max-version, trạng thái theo khóa có thể lưu `maxVersion` và payload đã chọn. Một sự kiện version thấp đến sau phải được nhận diện là **cũ**, không ghi đè trạng thái hiện hành; cùng version/payload thì là bản sao; cùng version/payload khác thì thành xung đột.

Ví dụ logic khái niệm cho một thực thể:

~~~text
event.version > state.version
    -> cập nhật state bằng event (kể cả tombstone)

event.version == state.version và payload giống nhau
    -> không thay đổi state (duplicate)

event.version == state.version và payload khác nhau
    -> phát hiện xung đột, cách ly/cảnh báo

event.version < state.version
    -> sự kiện cũ; không ghi đè trạng thái hiện hành
~~~

Với **first wins**, trạng thái theo khóa giữ sequence nhỏ nhất; với **last wins**, giữ sequence lớn nhất theo thứ tự đã thống nhất. Nếu nguồn không cung cấp thứ tự tổng ổn định, kết quả “first/last được nhận” có thể phụ thuộc lịch chạy và retry. Cần xác định liệu kết quả tạm được phép điều chỉnh khi có bản đến muộn hay không.

Bài toán giữ state dài hạn có giới hạn bộ nhớ. Nếu áp TTL 24 giờ rồi quên khóa đã thấy, một bản sao xuất hiện sau 48 giờ có thể được nhận như mới. Vì vậy, **khả năng dedup chỉ được đảm bảo trong phạm vi retention/state đã chốt**. Với cửa sổ sự kiện, phải xác định khóa cửa sổ, `eventTime`, watermark, độ trễ cho phép và chính sách cập nhật khi late event xuất hiện. Watermark **không thay thế** version hay event ID.

### 8.3. Phân tán: quy tắc kết hợp phải độc lập thứ tự worker

Khi nhiều partition xử lý song song, thứ tự mà các worker hoàn tất là không xác định. Một merge `(a,b) -> b` dựa trên thứ tự kết quả đến có thể làm thay đổi bản được giữ theo lịch thực thi. Nếu chọn bản thắng bằng **một thứ tự tổng ổn định**, việc gộp các tập trung gian có thể thực hiện theo bất kỳ thứ tự nào mà vẫn ra cùng kết quả.

Ví dụ max-version với quy tắc phá hòa đã xác định cho phép tính bản tốt nhất cục bộ mỗi partition rồi lấy **max theo cùng comparator** trên những bản tốt nhất. Nhưng việc phát hiện **cùng version có payload xung đột** phải được bảo toàn qua các partition; chỉ giữ một đại diện ở local stage mà bỏ thông tin xung đột có thể khiến lỗi không bao giờ được thấy. Có thể phân vùng theo khóa thực thể và kiểm tra xung đột tại cùng nơi, hoặc dùng bước đối soát toàn cục.

Nếu thứ tự theo `sourceSequence` chỉ có nghĩa **trong từng partition**, không được merge bằng so sánh các số offset rời rạc. Cần nguồn cấp thứ tự theo khóa hoặc một quy tắc nghiệp vụ khác. Khi repartition, rebalance hay retry, checkpoint phải khớp với trạng thái dedup và vị trí nguồn; không được nhận lại sự kiện rồi cộng doanh thu thêm một lần.

**Backpressure** và lỗi downstream không được làm thay đổi tiêu chí chọn bản. Nếu kho lưu bản đại diện chậm, worker có thể giảm tốc nhận, lưu checkpoint đúng vị trí hoặc đưa sự kiện lỗi vào nhánh quarantine theo hợp đồng; không được âm thầm thả những revision “không tiện xử lý”.

## 9. Kiểm chứng dữ liệu, kết quả và lỗi

### 9.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Một khóa chỉ xuất hiện một lần | Cả ba chiến lược đều giữ dòng đó |
| Cùng orderId, nhiều revision | First/last/max-version chọn đúng theo nguồn/phiên bản |
| Cập nhật cũ đến muộn | Last theo arrival có thể khác max-version; không được đánh đồng |
| Cùng sourceSequence và payload hoàn toàn giống | Có thể coi là đọc lại cùng vị trí |
| Cùng sourceSequence nhưng payload khác | Từ chối xung đột nguồn |
| Cùng orderId + revision, payload giống, khác sequence | Được nhận là bản gửi lại hợp lệ; chọn theo chiến lược và tie-breaker |
| Cùng orderId + revision, payload khác | Báo lỗi hoặc quarantine theo hợp đồng |
| Revision cao nhất là tombstone | Không phục sinh revision cũ khi xuất ảnh trạng thái |
| Hai tenant cùng orderId | Không gộp nếu khóa đúng là (tenantId, orderId) |
| Có bản ghi thiếu khóa hoặc version sai | Không âm thầm chọn; đưa vào xử lý lỗi |
| Đảo thứ tự trong List | Cùng kết quả khi dùng sequence/version có thẩm quyền |
| Chạy song song hoặc đổi partition | Cùng bản đại diện theo comparator tổng ổn định |
| State TTL hết hạn rồi bản gửi lại đến | Phản ánh đúng giới hạn dedup; kiểm tra rủi ro trùng |
| Replay sau crash | Không cập nhật/cộng trùng trong sink; state và checkpoint nhất quán |
| Đếm trạng thái sau chọn | Số đơn và tổng tiền không bị nhân bản bởi revision |

### 9.2. Những phép đối soát cần đo

Với bộ dữ liệu ở phần 4:

\[
N_{\text{physical}} = 7,\quad
N_{\text{unique revisions}} = 6,\quad
N_{\text{entity keys}} = 3
\]

Với max-version:

\[
N_{\text{selected}} = 3,\quad
N_{\text{active}} = 2,\quad
N_{\text{deleted}} = 1
\]

Kiểm tra `N_selected = N_active + N_deleted` trong snapshot khi mỗi thực thể có một đại diện, và `N_selected = N_entity keys` nếu mọi khóa hợp lệ đều được giữ đại diện, kể cả tombstone. Nên ghi thêm `duplicateDeliveryCount`, `conflictingRevisionCount`, số bản bị loại do cũ hơn, số bản đã xóa và phiên bản nguồn.

**Không nên coi số dòng giảm sau dedup là thành công duy nhất.** Một pipeline có thể giảm từ 7 xuống 3 mà vẫn giữ sai revision DH01 hoặc phục sinh DH03. Cần kiểm tra **đúng khóa, đúng bản thắng, đúng trạng thái nghiệp vụ và đúng tổng hợp sau chọn**.

### 9.3. Kiểm thử tính chất

Với mọi tập hợp đầu vào hợp lệ và không có xung đột:

- **Hoán vị:** đổi thứ tự các phần tử không đổi bản được chọn khi tiêu chí là sequence/version có thẩm quyền.
- **Phân lô:** chia tập đầu vào thành nhiều nhóm rồi gộp theo đúng comparator không làm đổi bản thắng; phải bảo toàn bước phát hiện xung đột.
- **Đọc lặp:** phát lại đúng các sự kiện (cùng ID/sequence và payload) không đổi tập bản đại diện.
- **Đơn điệu max-version:** thêm một revision *thấp hơn* phiên bản đang chọn không được làm đổi trạng thái hiện hành; thêm revision cao hơn hợp lệ sẽ thay kết quả.
- **Tombstone:** sau khi chọn revision xóa cao nhất, bản active cũ không được xuất trong báo cáo trạng thái hiện hành.
- **Chạy lại:** cùng source cut và rule version cho cùng kết quả; sink không append trùng vì retry.

Một phép kiểm thử minh họa với code Java trên:

~~~java
import java.util.*;

List<SelectOrderRevision.Event> reordered =
        new ArrayList<>(source);
Collections.reverse(reordered);

for (SelectOrderRevision.Choice choice
        : SelectOrderRevision.Choice.values()) {
    var original = SelectOrderRevision.select(source, choice);
    var reversed = SelectOrderRevision.select(reordered, choice);
    if (!original.equals(reversed)) {
        throw new AssertionError("Non-deterministic choice: " + choice);
    }
}

var selected = SelectOrderRevision.select(
        source, SelectOrderRevision.Choice.HIGHEST_VERSION);
if (selected.get("DH01").version() != 3
        || !selected.get("DH03").deleted()) {
    throw new AssertionError("Wrong winning revision");
}
~~~

Đoạn kiểm thử cần đặt trong một phương thức có biến `source` được khai báo như phần 6; trong dự án thực, nên triển khai bằng framework kiểm thử và dữ liệu biến thiên nhiều hơn. Cần bổ sung ca xung đột cùng revision và các điều kiện cửa sổ/state nếu pipeline chạy streaming.

## 10. Các lỗi thường gặp khi triển khai

**Dùng `distinct()` để chọn phiên bản mới nhất.** `Stream.distinct()` dựa trên `equals()/hashCode()`, thường loại dòng giống hệt chứ **không chọn bản có version cao nhất theo khóa thực thể**. Với record chứa cả version và amount, hai revision khác nhau vẫn là hai phần tử khác nhau. Cần định nghĩa khóa nhóm và comparator hoặc collector phù hợp.

**Dùng `(old, current) -> current` trên nguồn không ổn định thứ tự.** Khi thực thi phân tán hoặc nguồn không có encounter order xác định, bản thắng có thể đổi giữa hai lần chạy. Phải so theo số thứ tự/version có thẩm quyền.

**Cho version lớn hơn luôn thắng dù version đến từ hai nguồn không tương thích.** Các số revision độc lập không biểu diễn thứ tự toàn cục. Cần hợp đồng hợp nhất dữ liệu giữa các nguồn hoặc một hệ thống phân xử.

**Lọc bản ghi xóa trước khi xác định trạng thái mới nhất.** Cách này làm sống lại các phiên bản cũ. Tombstone tham gia chọn, sau đó mới quyết định đầu ra hiển thị.

**Gộp theo ID sai đơn vị.** Hai lần giao hợp lệ của cùng đơn bị tính thành một nếu grain cần là lần giao; hai tenant bị gộp nếu thiếu `tenantId` trong khóa.

**Tự động chọn một payload khi cùng version có xung đột.** Việc chọn theo “đến cuối” có thể che giấu lỗi nguồn và tạo kết quả khác khi retry. Cần phát hiện và xử lý xung đột theo chính sách được duyệt.

**Tin rằng dedup tại bộ nhớ bảo đảm không ghi trùng.** Nếu crash sau ghi sink nhưng trước checkpoint, cùng sự kiện có thể chạy lại. Cần upsert/idempotent sink, transaction hoặc ranh giới commit phù hợp.

**Không giới hạn rõ thời gian lưu state.** Sau khi state dedup bị xóa theo TTL, sự kiện cũ vẫn có thể quay lại. Cần đối chiếu TTL với thời gian retry, độ trễ và retention của nguồn.

## 11. Bài tập tự kiểm tra

Một hệ thống theo dõi một đơn `DH09` nhận các dòng sau theo `sourceSequence`:

| Sequence | Revision | Trạng thái | Thời gian nghiệp vụ |
| ---: | ---: | --- | --- |
| 50 | 1 | CREATED | 08:00 |
| 51 | 4 | SHIPPED | 09:30 |
| 52 | 3 | PACKED | 09:00 |
| 53 | 4 | SHIPPED | 09:30 |

Giả sử hai dòng revision 4 có payload giống hệt nhau và mọi dữ liệu hợp lệ.

**Câu hỏi 1:** First theo sequence chọn dòng nào? — **Revision 1 tại sequence 50**.

**Câu hỏi 2:** Last theo sequence chọn dòng nào? — **Revision 4 tại sequence 53**, dù đó là bản gửi lại nội dung đã có.

**Câu hỏi 3:** Max-version chọn dòng nào? — **Revision 4**; nếu quy tắc phá hòa chọn sequence nhỏ nhất giữa các bản sao cùng phiên bản, chọn **sequence 51**.

**Câu hỏi 4:** Nếu dòng sequence 53 có cùng revision 4 nhưng trạng thái `CANCELLED` thay vì `SHIPPED` thì xử lý thế nào? — **Xung đột cùng revision**. Không tự chọn 53; cần cách xử lý được nguồn và nghiệp vụ xác nhận.

**Câu hỏi 5:** Nếu revision 5 là tombstone nhưng dữ liệu đến muộn, để dựng trạng thái hiện hành phải làm gì? — Cho tombstone tham gia chọn max-version, sau đó xuất trạng thái đã xóa hoặc loại khỏi danh sách active. Không lọc tombstone trước khi chọn.

**Câu hỏi 6:** Nếu bài toán là số lần chuyển trạng thái từ CREATED sang PACKED rồi SHIPPED, có được gộp tất cả thành một dòng trước khi tính không? — **Không**. Đó là phân tích **lịch sử sự kiện**, cần giữ các chuyển trạng thái hợp lệ và chỉ loại bản gửi lại theo định danh sự kiện hoặc revision.

Khi thiết kế bước **khử trùng lặp**, hãy chốt rõ **thực thể nào được coi là một, trường nào quyết định bản đầu/cuối, nguồn version nào có thẩm quyền, xử lý xung đột và tombstone thế nào, cũng như có thể tái lập kết quả sau retry hay không**. Khi những điều kiện đó được thể hiện thành hợp đồng và kiểm thử, pipeline Java Stream, batch, streaming hoặc phân tán mới có thể loại bản sao mà vẫn giữ đúng lịch sử và trạng thái nghiệp vụ.
