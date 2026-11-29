# Kiểm thử khôi phục checkpoint và tương thích trạng thái

## 1. Vì sao cần kiểm thử khôi phục?

Trong một pipeline **Data Processing**, dữ liệu thường đi qua nhiều bước: chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Java Collections và Stream API có thể xử lý tốt dữ liệu trong một lần chạy, nhưng với pipeline chạy lâu, có trạng thái hoặc phân tán, một lần khởi động lại phải tiếp tục đúng từ dữ liệu đã được xử lý trước đó.

Ví dụ, hệ thống đọc sự kiện thanh toán, tính tổng số tiền theo tài khoản và ghi kết quả đến cơ sở dữ liệu. Worker có thể chết sau khi cập nhật tổng tiền nhưng trước khi xác nhận đã đọc sự kiện. Nếu khôi phục thiếu trạng thái, hệ thống tính thiếu; nếu đọc lại nhưng ghi kết quả thiếu cơ chế chống trùng, hệ thống tính hoặc ghi hai lần.

**Checkpoint** là điểm khôi phục đã được ghi bền vững, gồm trạng thái xử lý và thông tin cần thiết để tiếp tục đọc đầu vào nhất quán. **Kiểm thử khôi phục** xác nhận pipeline tạo cùng kết quả nghiệp vụ sau khi gặp lỗi như khi chạy bình thường, theo đúng cam kết xử lý của hệ thống. **Kiểm thử tương thích trạng thái** xác nhận phiên bản ứng dụng mới vẫn có thể giải mã, hiểu và sử dụng trạng thái đã lưu từ phiên bản cũ.

Sau bài này, người học có thể:

- Phân biệt snapshot trạng thái, checkpoint nhất quán, offset, replay và checkpoint đã hoàn tất.
- Thiết kế test đối chiếu kết quả trước và sau sự cố tại nhiều thời điểm của checkpoint.
- Kiểm tra tương thích serializer, schema, khóa phân vùng, định danh toán tử và cấu hình cửa sổ.
- Tách cam kết exactly-once của **trạng thái nội bộ** khỏi exactly-once của **kết quả ghi ra bên ngoài**.
- Xây dựng tập kiểm thử có thể lặp lại khi nâng cấp hoặc thay đổi mức song song của pipeline.

## 2. Một checkpoint đúng cần chứa những gì?

Giả sử pipeline đọc log sự kiện có thứ tự:

~~~text
Nguồn sự kiện -> chuẩn hóa -> lọc -> aggregate theo accountId -> sink
                         |                 |
                    offset/position   tổng tiền, dedupe IDs,
                                      window/timer nếu có
~~~

| Thành phần | Vai trò khi phục hồi | Lỗi thường gặp |
| --- | --- | --- |
| Vị trí đọc của nguồn | Xác định phần đầu vào cần đọc lại | Khôi phục state tại thời điểm A nhưng offset ở thời điểm B |
| State của toán tử | Giữ tổng hợp, join buffer, khóa đã thấy, trạng thái cửa sổ | Tổng tiền bị đặt lại, bản ghi join còn chờ bị mất |
| Metadata checkpoint | Xác định phiên bản, toán tử, serializer, ID checkpoint | Đọc nhầm checkpoint hoặc dữ liệu không giải mã được |
| Watermark/timer nếu có | Bảo toàn hành vi xử lý theo event time và kích hoạt kết quả | Cửa sổ đóng sai lúc, timer kích hoạt lại hoặc bị bỏ qua |
| Trạng thái/transaction của sink | Đảm bảo kết quả bên ngoài phù hợp với snapshot | Kết quả đã ghi bị ghi lại khi replay |

Một bản sao của riêng Map hoặc List trong Java chưa đủ để trở thành checkpoint nhất quán. Trong pipeline phân tán, các toán tử và nguồn có thể đang xử lý các sự kiện khác nhau tại cùng một thời điểm thực. Cơ chế checkpoint của framework thường phối hợp nguồn, toán tử và sink qua barrier hoặc cơ chế snapshot tương ứng để lưu một **mốc logic nhất quán**. Chi tiết về offset, buffer, watermark và timer được lưu như thế nào phụ thuộc framework; bài kiểm thử phải xác minh cam kết cụ thể của hệ thống sử dụng.

Với xử lý batch, có thể khôi phục từ các phân đoạn đầu vào và output trung gian đã commit. Với xử lý streaming, thường phải đồng bộ state, tiến độ nguồn và sink. Khi xử lý phân tán, thêm bài toán ánh xạ state sang worker mới sau rescale hoặc thay đổi phân vùng.

### Tình huống mất đồng bộ state và offset

~~~text
T0: Đọc e0, e1; tổng A = 150
T1: Hoàn tất checkpoint C1 = (nextOffset = 2, tổng A = 150)
T2: Đọc e2; tổng A = 180; có thể đã gửi output
T3: Process chết, chưa hoàn tất checkpoint C2
T4: Khôi phục C1, đọc lại từ offset 2
T5: Xử lý lại e2; tổng A = 180
~~~

Nếu chỉ phục hồi tổng A = 150 nhưng bắt đầu từ offset 3, sự kiện e2 bị mất. Nếu phục hồi tổng A = 180 nhưng bắt đầu từ offset 2, sự kiện e2 bị tính lặp. Ghép **state và vị trí nguồn cùng một checkpoint** là bất biến nền tảng.

## 3. Xác định tiêu chí đúng trước khi viết test

Đầu tiên, chọn một bộ dữ liệu đầu vào cố định và chạy pipeline không có lỗi để lấy **baseline**. Sau đó thực thi cùng dữ liệu với các điểm dừng, phục hồi từ checkpoint và so sánh với baseline.

Các tiêu chí cần đo riêng:

1. **State cuối cùng:** giá trị aggregate, số bản ghi, bộ khóa chống trùng, nội dung join buffer và window state bằng kết quả kỳ vọng.
2. **Tiến độ nguồn:** mọi sự kiện thuộc phạm vi kiểm thử đều được xử lý theo chính sách replay; không bỏ sót hoặc nhảy quá offset.
3. **Output có hiệu lực:** các bản ghi đã commit ở sink đúng số lượng và nội dung. Nếu hệ thống chỉ bảo đảm at-least-once, test phải thể hiện rõ cách sink hoặc ứng dụng xử lý trùng.
4. **Thời gian sự kiện:** cửa sổ, watermark, timer và dữ liệu đến muộn được giải quyết theo cấu hình đã công bố.
5. **Tính bền vững:** chỉ checkpoint hoàn tất, kiểm chứng được và thuộc phiên bản tương thích mới được chọn để phục hồi; checkpoint hỏng hoặc ghi dở phải bị từ chối hoặc bỏ qua an toàn.

Không mặc định so sánh thứ tự toàn bộ output của nhiều worker vì thứ tự giữa các partition có thể thay đổi. Khi nghiệp vụ không yêu cầu thứ tự toàn cục, so sánh theo khóa, tập bản ghi, multiset hoặc tổng hợp; vẫn kiểm tra thứ tự **nội bộ mỗi khóa** nếu đó là một cam kết của pipeline.

### At-most-once, at-least-once và exactly-once

| Cam kết | Kỳ vọng khi lỗi và replay | Điểm cần kiểm tra |
| --- | --- | --- |
| At-most-once | Có thể mất dữ liệu chưa hoàn tất | Không tự coi mất dữ liệu là lỗi nếu đúng hợp đồng |
| At-least-once | Không làm mất dữ liệu có thể replay, nhưng có thể xử lý trùng | Idempotency/deduplication ở logic nghiệp vụ và sink |
| Exactly-once cho state | Mỗi sự kiện logic chỉ tác động một lần vào state đã phục hồi | State và vị trí nguồn nhất quán qua checkpoint |
| Exactly-once end-to-end | Kết quả đã commit bên ngoài cũng không bị nhân đôi | Cơ chế transaction, upsert idempotent hoặc khóa duy nhất ở sink |

**Lưu ý:** framework hỗ trợ checkpoint exactly-once không tự động biến mọi thao tác ghi HTTP, gửi email hoặc INSERT tới hệ thống ngoài thành exactly-once. Một side effect đã xảy ra ngay trước sự cố có thể xảy ra lần nữa sau replay nếu thiếu cơ chế phối hợp commit hoặc chống trùng.

## 4. Thiết kế test phục hồi bằng điểm chèn lỗi

Một kịch bản kiểm thử nên kiểm soát được thời gian, đầu vào, checkpoint được chọn và thời điểm xảy ra lỗi:

1. Khởi tạo nguồn hữu hạn và state sạch; chạy một lượt **không lỗi** để lấy baseline.
2. Chạy lại từ đầu, hoàn tất checkpoint C tại vị trí xác định.
3. Tiếp tục xử lý thêm một số sự kiện rồi **tiêm lỗi** tại vị trí đã chọn: dừng process, ném exception, mất kết nối hoặc làm worker không phản hồi.
4. Hủy đối tượng xử lý cũ để tránh vô tình dùng state trong bộ nhớ. Tạo instance mới, phục hồi từ đúng checkpoint C và replay phần log chưa thuộc C.
5. Chạy đến khi nguồn kết thúc hoặc đạt mốc kiểm tra; so sánh state, output đã commit, offset, lỗi và metric với baseline.
6. Lặp lại cùng test ở nhiều ranh giới checkpoint; mỗi test phải dùng namespace, thư mục checkpoint và sink thử nghiệm độc lập.

| Điểm chèn lỗi | Điều cần chứng minh |
| --- | --- |
| Trước khi bắt đầu checkpoint | Phục hồi từ checkpoint hoàn tất trước đó |
| Đang ghi snapshot | Bản ghi dở không được xem là checkpoint hợp lệ |
| Snapshot đã ghi nhưng chưa được xác nhận hoàn tất | Không sử dụng nhầm checkpoint chưa hoàn tất |
| Ngay sau khi checkpoint hoàn tất | Không bỏ hoặc nhân đôi phần đầu vào tại ranh giới |
| Sau khi sink ghi nhưng trước khi xác nhận xử lý | Replay không tạo output có hiệu lực bị trùng trái hợp đồng |
| Đang checkpoint nhiều partition | Không khôi phục từ các mốc state/offset lệch nhau |
| Khởi động lại nhiều lần liên tiếp | Phục hồi có thể lặp lại mà không tích lũy lỗi |

Với sink giao dịch, kiểm tra riêng các trạng thái *prepare/pre-commit*, commit và abort theo giao thức cụ thể. Với sink upsert, kiểm tra khóa upsert ổn định và giá trị cuối cùng. Với sink append-only, cần phép đối chiếu đủ phát hiện bản ghi bị lặp.

## 5. Ví dụ Java 17 và JUnit 5: mô phỏng checkpoint nhất quán

Ví dụ sau mô hình hóa pipeline aggregate số tiền theo tài khoản. Checkpoint gồm **chỉ số bản ghi tiếp theo**, **tổng theo tài khoản** và **tập event ID đã xử lý**. Trong quá trình xử lý, bản ghi trùng ID vẫn làm vị trí log tiến lên nhưng không cộng tiền lần nữa.

Đây là test ở cấp logic, sử dụng snapshot bất biến trong bộ nhớ để làm rõ bất biến state + offset. Nó không thay thế test checkpoint bền vững, cơ chế barrier phân tán hoặc commit sink của một framework thực tế.

~~~java
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckpointRecoveryTest {
    record Event(String id, String accountId, long amountCents) {}

    record Checkpoint(
            int nextIndex,
            Map<String, Long> totals,
            Set<String> seenIds) {
        Checkpoint {
            totals = Map.copyOf(totals);
            seenIds = Set.copyOf(seenIds);
        }
    }

    static final class Processor {
        int nextIndex;
        final Map<String, Long> totals = new HashMap<>();
        final Set<String> seenIds = new HashSet<>();

        void accept(Event event) {
            if (seenIds.add(event.id())) {
                totals.merge(
                        event.accountId(), event.amountCents(), Math::addExact);
            }
            nextIndex++; // Tiến độ nguồn, kể cả bản ghi trùng ID.
        }

        Checkpoint snapshot() {
            return new Checkpoint(nextIndex, totals, seenIds);
        }

        static Processor restore(Checkpoint checkpoint) {
            Processor result = new Processor();
            result.nextIndex = checkpoint.nextIndex();
            result.totals.putAll(checkpoint.totals());
            result.seenIds.addAll(checkpoint.seenIds());
            return result;
        }
    }

    @Test
    void restoresStateAndSourcePositionAfterCrash() {
        List<Event> log = List.of(
                new Event("e1", "A", 100),
                new Event("e2", "A", 50),
                new Event("e2", "A", 50), // Duplicate trong nguồn.
                new Event("e3", "B", 70));

        Processor baseline = new Processor();
        log.forEach(baseline::accept);

        Processor interrupted = new Processor();
        interrupted.accept(log.get(0));
        interrupted.accept(log.get(1));
        Checkpoint completed = interrupted.snapshot(); // nextIndex = 2
        interrupted.accept(log.get(2)); // Chưa nằm trong checkpoint.

        // Giả lập mất toàn bộ tiến trình và state chưa checkpoint.
        Processor recovered = Processor.restore(completed);
        for (int i = completed.nextIndex(); i < log.size(); i++) {
            recovered.accept(log.get(i));
        }

        assertEquals(Map.of("A", 150L, "B", 70L),
                recovered.snapshot().totals());
        assertEquals(baseline.snapshot().totals(),
                recovered.snapshot().totals());
        assertEquals(baseline.snapshot().seenIds(),
                recovered.snapshot().seenIds());
        assertEquals(log.size(), recovered.snapshot().nextIndex());
    }
}
~~~

Phép thử sẽ phát hiện lỗi nếu restore giữ lại tổng đã cập nhật sau checkpoint, nhưng vẫn replay bản ghi từ offset của checkpoint. Nó cũng phát hiện lỗi nếu snapshot lưu tổng mà không lưu tập ID dùng để chống trùng.

Trong hệ thống thật, nên bổ sung các kiểm thử cấp tích hợp: đóng và khởi động lại JVM hoặc container, đọc checkpoint từ storage bền vững, chạy nguồn có thể replay và xác nhận trạng thái đã commit ở sink. Không dùng lại đối tượng nguồn, sink hoặc bộ nhớ đệm của lượt chạy trước.

## 6. Tương thích trạng thái khi nâng cấp phiên bản

Checkpoint là dữ liệu lâu sống hơn một phiên bản chương trình. Nếu bản cũ ghi cấu trúc V1 và bản mới chỉ hiểu V2, pipeline có thể không khởi động được, hoặc nguy hiểm hơn, chạy thành công nhưng hiểu sai dữ liệu.

Tương thích phải được xem xét ở cả **dữ liệu tuần tự hóa**, **ý nghĩa nghiệp vụ** và **cách gắn state vào toán tử**:

| Thay đổi từ V1 sang V2 | Nguy cơ | Hướng kiểm thử |
| --- | --- | --- |
| Thêm field tùy chọn có giá trị mặc định rõ ràng | Đọc thiếu field, áp dụng default sai | Khôi phục snapshot V1 thật, xác nhận default và kết quả |
| Đổi tên field | Mất dữ liệu nếu decoder không biết tên cũ | Test alias/migration có kiểm soát |
| Đổi kiểu int sang long | Serializer cũ và mới không cùng biểu diễn | Kiểm tra khả năng đọc payload V1; test tràn số và chuyển đổi |
| Xóa field, đổi đơn vị tiền hoặc timezone | Schema vẫn đọc được nhưng nghĩa dữ liệu thay đổi | Kiểm tra bất biến nghiệp vụ và migration tường minh |
| Đổi loại state (Map/List/Value), key serializer | Có thể không đọc hoặc không phân phối lại được state | Test restore tương thích theo engine, fail rõ ràng nếu không |
| Đổi định danh toán tử, tên state hoặc topology | State cũ không được gắn lại đúng toán tử | Test mapping/UID ổn định và hành vi khi đổi topology |
| Đổi partition key, mức song song, số partition | Key chuyển worker, hash hoặc phân vùng thay đổi | Test rescale và phân bố lại state theo khóa |
| Đổi window, watermark, TTL hoặc timer | Kết quả thời gian khác dù schema không đổi | Test cửa sổ dở dang, timer, dữ liệu muộn và TTL |

Không có quy tắc chung rằng thêm field luôn tương thích: điều đó phụ thuộc serializer, định nghĩa schema và giá trị mặc định của framework đang dùng. Ví dụ Avro, Protobuf, Kryo, Java Serialization và serializer state chuyên dụng có nguyên tắc tiến hóa khác nhau. Phải kiểm tra với **đúng serializer và cấu hình production**.

### Ví dụ một phép migration có kiểm soát

V1 lưu tổng tiền, vị trí đọc và danh sách ID đã xử lý. V2 bổ sung metadata *lastTouchedMs*, không tham gia tính tổng. Migration có thể tạo metadata rỗng mà không làm đổi ý nghĩa phép tính:

~~~java
record StateV1(
        int nextIndex,
        Map<String, Long> totals,
        Set<String> seenIds) {}

record StateV2(
        int nextIndex,
        Map<String, Long> totals,
        Set<String> seenIds,
        Map<String, Long> lastTouchedMs) {}

static StateV2 migrateV1(StateV1 oldState) {
    return new StateV2(
            oldState.nextIndex(),
            Map.copyOf(oldState.totals()),
            Set.copyOf(oldState.seenIds()),
            Map.of()); // Metadata mới: chưa có lịch sử thời gian.
}
~~~

Đoạn code chỉ minh họa **biến đổi dữ liệu đã giải mã**. Test tương thích thực tế còn phải đọc được **bytes checkpoint do V1 thật sự ghi**, chạy bộ giải mã/migration V2, sau đó xử lý tiếp dữ liệu mới. Nếu metadata mới dùng để xóa state theo TTL, không thể tự coi thời gian trống là thời điểm hiện tại: phải định nghĩa chính sách chuyển đổi rõ ràng và kiểm thử dữ liệu cũ không bị xóa sớm hoặc giữ vô hạn ngoài ý muốn.

Đừng tự động cho phép phục hồi khi không thể xác định định dạng hoặc phiên bản. Lỗi tương thích cần hiển thị rõ, giữ nguyên checkpoint cũ để có thể rollback hoặc chạy công cụ migration được kiểm chứng.

## 7. Golden checkpoint và thử nghiệm upgrade/rollback

Một test migration chỉ tạo StateV1 bằng code V2 hiện tại có thể bỏ sót khác biệt serializer. Tốt hơn, tạo **golden checkpoint** bằng chương trình V1 thật, gắn nhãn phiên bản và cố định fixture:

1. Chạy V1 với nguồn xác định; dừng ở checkpoint/savepoint đã hoàn tất, lưu cả artifact và metadata có thể kiểm chứng.
2. Khởi chạy V2 từ artifact đó; xác nhận serializer đọc được và mọi toán tử nhận đúng state.
3. Tiếp tục xử lý phần dữ liệu còn lại; đối chiếu tổng hợp, side output, timer và kết quả sink với baseline nghiệp vụ.
4. Thử trạng thái biên: state rỗng, giá trị lớn, key Unicode, dữ liệu trùng, cửa sổ chưa đóng, state đã/đang gần hết TTL.
5. Nếu yêu cầu rollback, thử từ checkpoint thích hợp cho V1. Không giả định rằng V1 đọc được checkpoint do V2 ghi; rollback có thể yêu cầu giữ checkpoint V1 trước nâng cấp.

Nên giữ các fixture quan trọng qua nhiều phiên bản: ví dụ V1 → V2 và V2 → V3, cũng như V1 → V3 nếu sản phẩm cam kết hỗ trợ nâng cấp bỏ qua một phiên bản. Ghi checksum/hash artifact để phát hiện fixture bị thay đổi vô tình; không đặt thông tin bí mật từ dữ liệu thật vào repository kiểm thử.

**Checkpoint và savepoint không nhất thiết có cùng mục đích hay hợp đồng di chuyển.** Một số framework thiết kế savepoint cho nâng cấp có kiểm soát, trong khi checkpoint thông thường ưu tiên phục hồi sau lỗi. Hãy kiểm tra tài liệu của engine và chọn đúng loại artifact để test nâng cấp.

## 8. Kiểm thử trong pipeline stateful, window và distributed

Phép aggregate đơn giản chưa bao phủ đầy đủ một pipeline xử lý dữ liệu thực. Mỗi kiểu trạng thái cần tình huống riêng.

| Kiểu pipeline | Dữ liệu/điều kiện cần tạo | Oracle sau phục hồi |
| --- | --- | --- |
| Aggregate theo khóa | Nhiều accountId, có trùng event ID | Tổng và bộ dedupe theo từng khóa đúng |
| Window theo event time | Bản ghi sát biên cửa sổ, watermark tiến lên | Mỗi cửa sổ phát kết quả theo chính sách, không mất timer |
| Join hai luồng | Một phía join tới trước checkpoint, phía còn lại tới sau | Bản ghi chờ join được phục hồi và ghép đúng một lần theo hợp đồng |
| Batch có bước trung gian | Crash sau khi ghi một phần partition output | Chỉ output đã commit được dùng tiếp, retry không tạo dữ liệu sai |
| Backpressure | Sink chậm và queue/buffer đầy khi checkpoint | Pipeline xử lý lỗi an toàn, không mất trạng thái và không treo vĩnh viễn |
| Distributed/rescale | Đổi song song 2 → 3 worker hoặc chuyển key | Mỗi key thuộc đúng state sau phân phối lại, tổng toàn cục không đổi |
| TTL/compaction | State sắp hết hạn và checkpoint qua nhiều mốc giờ | Xóa/giữ state đúng cấu hình; restore không làm sống lại dữ liệu đã hết hạn ngoài hợp đồng |

Đối với event time, cần phân biệt **thứ tự sự kiện trong nguồn**, **thời gian sự kiện**, **thời gian xử lý** và **watermark**. Test nên dùng nguồn điều khiển được watermark hoặc đồng hồ giả (fake clock), tránh phụ thuộc vào lệnh sleep và thời gian thực. Dữ liệu muộn phải đi vào đúng nhánh xử lý theo chính sách: drop, side output hoặc cập nhật lại kết quả cửa sổ.

Với Java Stream API, collect/groupingBy tạo kết quả trong một lượt xử lý mà không có tính năng checkpoint tự động. Nếu tự xây pipeline stateful trên Java Collections, cần thiết kế rõ cách lưu, khôi phục, xác thực và commit snapshot. Với engine streaming như Flink, Spark Structured Streaming hoặc Kafka Streams, nên dùng cơ chế checkpoint/state store chính thức và chạy test integration với runtime thực tế; các chi tiết hỗ trợ serializer, watermark, savepoint và transaction có thể khác nhau.

## 9. Tránh test cho kết quả xanh giả

Các sai lầm thường gặp:

- **Chỉ kiểm tra process khởi động lại:** pipeline có thể phục hồi thành công về mặt kỹ thuật nhưng âm thầm mất tổng tiền hoặc timer.
- **Chỉ so sánh số lượng bản ghi đọc:** duplicate có thể làm thay đổi giá trị tiền hoặc kết quả join dù số đếm cuối cùng có vẻ đúng.
- **Dùng lại state trong RAM:** test không thực sự kiểm chứng serialization và khôi phục từ storage.
- **Chỉ chèn lỗi sau checkpoint hoàn tất:** bỏ sót snapshot ghi dở, transaction đang pre-commit và replay sau side effect.
- **Tạo fixture V1 bằng serializer V2:** bỏ qua lỗi không đọc được định dạng dữ liệu cũ.
- **Kiểm tra đúng state nhưng không kiểm tra sink:** không phát hiện output bị phát trùng ra hệ thống ngoài.
- **Dùng thời gian thực hoặc nguồn không xác định:** test lúc đỗ lúc trượt, khó phân biệt lỗi phục hồi với race condition.
- **Bỏ qua thay đổi cấu hình:** code không đổi nhưng partitioner, TTL, time zone hoặc số worker vẫn có thể làm sai kết quả.

Khi gặp checkpoint hỏng, test cần xác nhận hệ thống chọn checkpoint hoàn tất trước đó **nếu framework hỗ trợ**, hoặc báo lỗi rõ và dừng an toàn. Không được âm thầm lấy một snapshot không kiểm chứng làm state hợp lệ.

## 10. Bộ kiểm thử đề xuất cho CI

Chia thành ba lớp để tối ưu thời gian phản hồi và khả năng phát hiện lỗi:

| Lớp | Chạy khi nào | Phạm vi |
| --- | --- | --- |
| Unit/property-based | Mỗi thay đổi logic state | Snapshot/restore bất biến, duplicate ID, migration thuần, boundary dữ liệu |
| Integration với engine + storage + sink thử nghiệm | Mỗi PR ảnh hưởng checkpoint hoặc state | Kill/restart thật, snapshot bền vững, offset, replay, output có hiệu lực |
| Upgrade/rescale/end-to-end | Trước release và khi đổi serializer/topology | Golden checkpoint đa phiên bản, đổi song song, rollback đã công bố, window/timer |

Với property-based testing, sinh chuỗi sự kiện và vị trí crash khác nhau. Thuộc tính trung tâm là:

~~~text
normalize(output_commit(run_without_crash, inputs))
    == normalize(output_commit(run_with_crash_restore, inputs))

state_final(run_without_crash, inputs)
    == state_final(run_with_crash_restore, inputs)
~~~

Hai vế chỉ phải bằng nhau trong phạm vi cam kết đã định nghĩa; ví dụ output append-only của pipeline at-least-once có thể có bản ghi lặp nếu sink không idempotent. Dùng cùng dữ liệu và seed để tái hiện lỗi. Ngoài assert nội dung, ghi lại checkpoint ID, offset, phiên bản state, thời điểm inject lỗi và lý do phục hồi thất bại.

Khi cần đo vận hành, theo dõi **thời gian tạo checkpoint**, **thời gian phục hồi**, **dung lượng state**, **số lần checkpoint thất bại**, **lag sau restart** và **số output bị trùng hoặc bị từ chối**. Không suy ra mất dữ liệu chỉ từ checkpoint interval: nếu nguồn vẫn giữ log có thể replay và offset/state được đồng bộ đúng, công việc từ checkpoint gần nhất có thể được xử lý lại.

## 11. Checklist nghiệm thu

Một thay đổi liên quan checkpoint hoặc cấu trúc state được coi là sẵn sàng khi:

- [ ] Có baseline xác định và oracle dựa trên kết quả nghiệp vụ.
- [ ] Test khôi phục từ checkpoint đã hoàn tất sau lỗi trước, trong và sau checkpoint.
- [ ] State, vị trí nguồn và output sink được xác nhận nhất quán theo cam kết xử lý.
- [ ] Đã chạy kịch bản replay trùng, khởi động lại nhiều lần và checkpoint hỏng/ghi dở.
- [ ] Đã kiểm tra window, join, timer, watermark, TTL hoặc rescale nếu pipeline sử dụng chúng.
- [ ] Đã đọc thử golden checkpoint thật của phiên bản cần hỗ trợ và test tiếp tục xử lý sau nâng cấp.
- [ ] Chính sách xử lý thay đổi không tương thích và rollback đã được kiểm chứng.
- [ ] Test chạy độc lập, tái hiện được, có log đủ để xác định checkpoint và điểm lỗi.

## 12. Câu hỏi tự kiểm tra

1. Tại sao việc phục hồi aggregate state mà không phục hồi offset tại cùng một mốc có thể làm mất hoặc lặp dữ liệu?
2. Nếu checkpoint state exactly-once nhưng sink gửi HTTP request không idempotent, liệu output có exactly-once không? Cần kiểm thử thêm điều gì?
3. Thêm field lastTouchedMs vào state có luôn tương thích ngược không? Vì sao TTL làm thay đổi câu trả lời?
4. Tại sao dùng checkpoint bytes do V1 tạo đáng tin cậy hơn tự tạo đối tượng V1 bằng code V2?
5. Khi tăng số worker từ 2 lên 3, cần so sánh những gì để xác nhận keyed state được khôi phục chính xác?

Khả năng phục hồi đáng tin cậy chỉ được chứng minh khi pipeline **tiếp tục đúng kết quả nghiệp vụ sau lỗi**, đồng thời **đọc được trạng thái lịch sử theo cam kết nâng cấp**. Kiểm thử cần bao phủ cả state, offset, sink, thời gian sự kiện và các ranh giới phiên bản, thay vì chỉ xác nhận rằng tiến trình đã khởi động lại.
