# Kiểm thử toàn luồng bằng nguồn và nơi ghi được cô lập

## 1. Bài toán và mục tiêu

Trong một hệ thống **DATA_PROCESSING**, dữ liệu thường đi qua nhiều bước trước khi được công bố:

~~~text
Nguồn dữ liệu
   ↓ đọc
Chuẩn hóa → kiểm tra tính hợp lệ → lọc → loại trùng
   ↓
Biến đổi → gom nhóm / join / tổng hợp
   ↓
Tạo kết quả → ghi vào đích
~~~

Kiểm thử riêng hàm chuẩn hóa hoặc hàm tổng hợp chỉ chứng minh từng hàm hoạt động với đầu vào được truyền trực tiếp. Một lỗi ghép nối giữa các bước vẫn có thể khiến kết quả cuối sai: trường dữ liệu bị đổi tên, bản ghi bị lọc trước khi chuẩn hóa, bản ghi trùng bị tính nhiều lần, hoặc nơi ghi nhận kết quả không đúng thứ tự.

**Kiểm thử toàn luồng bằng nguồn và nơi ghi được cô lập** chạy quy trình xử lý thực từ điểm đọc đến điểm xuất, nhưng sử dụng nguồn dữ liệu và đích ghi riêng cho từng bài kiểm thử. Ta chủ động được dữ liệu đầu vào, quan sát được toàn bộ dữ liệu đầu ra và không tạo tác dụng phụ lên hệ thống thật.

Sau bài này, người học có thể:

- Xác định ranh giới kiểm thử toàn luồng của một pipeline batch hoặc streaming.
- Thay adapter đọc/ghi bằng các triển khai thử nghiệm có hành vi rõ ràng.
- Thiết kế fixture, kết quả kỳ vọng (*test oracle*) và bất biến của pipeline.
- Kiểm tra trường hợp thành công, dữ liệu lỗi, đầu vào rỗng và việc không công bố kết quả một phần.
- Phân biệt việc cô lập I/O với việc giả lập toàn bộ logic nghiệp vụ; biết khi nào cần môi trường tích hợp gần production hơn.

## 2. Ranh giới kiểm thử: giữ thật phần xử lý, cô lập phần kết nối

Một cách tổ chức dễ kiểm thử là cho pipeline nhận các cổng đọc và ghi thông qua constructor:

~~~mermaid
flowchart LR
    A["Nguồn thử nghiệm<br/>Memory / File / DB test"] --> B["Pipeline thực<br/>normalize → filter → dedup → aggregate"]
    B --> C["Đích thử nghiệm<br/>Memory / Temp file / DB test"]
    D["Fixture có kiểm soát"] --> A
    C --> E["Assertions: dữ liệu, số lần ghi, lỗi"]
~~~

Thử nghiệm đi qua **tất cả các bước xử lý thực** và gọi đến cổng ghi thật của pipeline. Chỉ những phần giao tiếp với bên ngoài được thay bằng triển khai dành cho test. Nếu mock cả hàm lọc, hàm gom nhóm và hàm biến đổi thì ta không còn kiểm chứng toàn luồng nữa.

| Thành phần | Cách xử lý trong kiểm thử | Điều cần xác minh |
|---|---|---|
| Source (file, API, queue, database) | Dùng danh sách bất biến, file tạm hoặc nguồn trong môi trường test | Pipeline đọc đúng và đủ dữ liệu được chuẩn bị |
| Chuẩn hóa, lọc, biến đổi, join, tổng hợp | Chạy code thật | Kết quả nghiệp vụ đúng qua từng công đoạn |
| State, clock, scheduler nếu có | Cấp trạng thái riêng và đồng hồ điều khiển được | Không phụ thuộc dữ liệu/timing từ lần chạy khác |
| Sink (file, bảng, topic, API) | Dùng bộ ghi thu thập kết quả hoặc đích riêng của test | Dữ liệu được xuất đúng; không ghi thừa hoặc ghi khi thất bại |
| Dịch vụ ngoài không thuộc phạm vi bài | Stub có hợp đồng rõ ràng hoặc container dịch vụ test | Không gọi tài nguyên production |

Đây là kiểm thử **toàn luồng trong ranh giới của pipeline**. Nó có thể chạy rất nhanh bằng in-memory source/sink, nhưng chưa xác nhận rằng driver JDBC, cấu hình Kafka, phân quyền cloud hoặc kết nối mạng production hoạt động. Muốn kiểm chứng thêm các adapter đó, dùng kiểm thử tích hợp với database, broker hay object storage dành riêng cho test.

## 3. Thiết kế một ca kiểm thử có thể lặp lại

Giả sử pipeline nhận giao dịch bán hàng và xuất tổng tiền theo khách hàng. Ta định nghĩa quy tắc nghiệp vụ trước khi viết test:

1. Chỉ xử lý giao dịch có trạng thái `PAID`, không phân biệt chữ hoa/thường và khoảng trắng ngoài.
2. Mã khách hàng được `trim` và chuyển thành chữ hoa theo `Locale.ROOT`.
3. Trong các giao dịch `PAID`, mỗi `eventId` chỉ được tính một lần, lấy lần xuất hiện đầu tiên.
4. Chỉ cộng số tiền dương; tiền được biểu diễn bằng `BigDecimal` để tránh sai số của `double`.
5. Kết quả được sắp xếp theo mã khách hàng để so sánh ổn định.
6. Chỉ gọi sink sau khi tính xong toàn bộ kết quả. Nếu chuyển đổi một giao dịch bị lỗi, pipeline phải dừng trước khi công bố bất kỳ batch nào.

Ví dụ fixture và kết quả mong đợi:

| Sự kiện | Khách hàng | Số tiền | Trạng thái | Kết quả xử lý |
|---|---|---:|---|---|
| e1 | ` a ` | 10.00 | ` paid ` | A nhận 10.00 |
| e2 | A | 2.50 | PAID | A nhận thêm 2.50 |
| e2 (lặp) | A | 2.50 | PAID | Bỏ qua do trùng ID |
| e3 | ` b ` | 7.00 | PAID | B nhận 7.00 |
| e4 | B | 50.00 | VOID | Bỏ qua do trạng thái |
| e5 | B | -9.00 | PAID | Bỏ qua do số tiền không dương |

**Oracle:** sink nhận đúng hai hàng `A → 12.50` và `B → 7.00`, theo thứ tự A, B; được gọi ghi đúng một lần.

Một test có chất lượng cần kiểm tra cả **giá trị đầu ra** lẫn **tác dụng phụ**. Chỉ kiểm tra rằng phương thức chạy không ném lỗi sẽ bỏ sót sai tổng, ghi lặp, hoặc không ghi gì.

## 4. Ví dụ hoàn chỉnh bằng Java 17 và JUnit 5

Ví dụ dưới đây đặt nguồn, nơi ghi, pipeline và các test trong một tệp `FullPipelineTest.java`. Để tập trung vào kiểm thử, ví dụ dùng hai interface nhỏ `Source` và `Sink`; trong ứng dụng thật chúng có thể được triển khai bởi JDBC, đọc file, Kafka hoặc HTTP.

~~~java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class FullPipelineTest {
    record RawEvent(
            String eventId,
            String customerCode,
            String amountText,
            String state
    ) {}

    record CustomerTotal(String customerCode, BigDecimal total) {}

    interface Source {
        List<RawEvent> read();
    }

    interface Sink {
        void publish(List<CustomerTotal> rows);
    }

    static final class MemorySource implements Source {
        private final List<RawEvent> fixture;

        MemorySource(List<RawEvent> fixture) {
            this.fixture = List.copyOf(fixture);
        }

        @Override
        public List<RawEvent> read() {
            return fixture;
        }
    }

    static final class MemorySink implements Sink {
        private List<CustomerTotal> snapshot = List.of();
        private int publishCalls;

        @Override
        public void publish(List<CustomerTotal> rows) {
            snapshot = List.copyOf(rows);
            publishCalls++;
        }

        List<CustomerTotal> snapshot() {
            return snapshot;
        }

        int publishCalls() {
            return publishCalls;
        }
    }

    static final class SalesPipeline {
        private final Source source;
        private final Sink sink;

        SalesPipeline(Source source, Sink sink) {
            this.source = source;
            this.sink = sink;
        }

        void run() {
            Set<String> seenPaidIds = new HashSet<>();
            Map<String, BigDecimal> totals = new HashMap<>();

            for (RawEvent raw : source.read()) {
                if (!"PAID".equalsIgnoreCase(raw.state().trim())) {
                    continue;
                }
                if (!seenPaidIds.add(raw.eventId())) {
                    continue;
                }

                String customer = raw.customerCode()
                        .trim()
                        .toUpperCase(Locale.ROOT);
                if (customer.isEmpty()) {
                    throw new IllegalArgumentException("empty customerCode");
                }

                BigDecimal amount = new BigDecimal(raw.amountText().trim());
                if (amount.signum() <= 0) {
                    continue;
                }
                totals.merge(customer, amount, BigDecimal::add);
            }

            // Chỉ công bố sau khi toàn bộ batch đã xử lý thành công.
            List<CustomerTotal> output = totals.entrySet()
                    .stream()
                    .sorted(Map.Entry.comparingByKey())
                    .map(e -> new CustomerTotal(e.getKey(), e.getValue()))
                    .toList();

            sink.publish(output);
        }
    }

    @Test
    void completeFlowPublishesExpectedTotalsOnce() {
        Source source = new MemorySource(List.of(
                new RawEvent("e1", " a ", " 10.00 ", " paid "),
                new RawEvent("e2", "A", "2.50", "PAID"),
                new RawEvent("e2", "A", "2.50", "PAID"),
                new RawEvent("e3", " b ", "7.00", "PAID"),
                new RawEvent("e4", "B", "50.00", "VOID"),
                new RawEvent("e5", "B", "-9.00", "PAID")
        ));
        MemorySink sink = new MemorySink();

        new SalesPipeline(source, sink).run();

        assertEquals(List.of(
                new CustomerTotal("A", new BigDecimal("12.50")),
                new CustomerTotal("B", new BigDecimal("7.00"))
        ), sink.snapshot());
        assertEquals(1, sink.publishCalls());
    }

    @Test
    void invalidAmountDoesNotPublishPartialResults() {
        Source source = new MemorySource(List.of(
                new RawEvent("e1", "A", "10.00", "PAID"),
                new RawEvent("e2", "B", "not-a-number", "PAID")
        ));
        MemorySink sink = new MemorySink();

        assertThrows(NumberFormatException.class,
                () -> new SalesPipeline(source, sink).run());
        assertEquals(List.of(), sink.snapshot());
        assertEquals(0, sink.publishCalls());
    }

    @Test
    void emptyInputPublishesAnEmptySnapshot() {
        MemorySink sink = new MemorySink();

        new SalesPipeline(new MemorySource(List.of()), sink).run();

        assertEquals(List.of(), sink.snapshot());
        assertEquals(1, sink.publishCalls());
    }
}
~~~

### Đọc kết quả kiểm thử

- `completeFlowPublishesExpectedTotalsOnce` chạy từ nguồn thử nghiệm qua lọc, chuẩn hóa, loại trùng và tổng hợp đến nơi ghi. Hai assertion phát hiện cả sai số liệu lẫn số lần công bố không đúng.
- `invalidAmountDoesNotPublishPartialResults` cố ý đặt dữ liệu lỗi **sau** một bản ghi hợp lệ. Nếu pipeline ghi từng bản ghi ngay khi xử lý, ca này sẽ phát hiện kết quả đã thoát ra ngoài trước khi lỗi xảy ra.
- `emptyInputPublishesAnEmptySnapshot` làm rõ hợp đồng: chạy một batch rỗng vẫn phát hành snapshot rỗng. Trong hệ thống yêu cầu bỏ qua batch rỗng, thay đổi quy tắc và assertion cho nhất quán.

`MemorySource` giữ một bản sao bất biến của fixture; `MemorySink` lưu lại snapshot đầu ra và số lần gọi. Mỗi phương thức kiểm thử tự tạo source, sink và pipeline mới nên không phụ thuộc thứ tự chạy test.

Ví dụ chứng minh **không công bố một phần khi lỗi xảy ra trước lời gọi sink**. Nó chưa bảo đảm tính nguyên tử nếu một sink thật bị lỗi giữa chừng khi ghi: khi đó cần transaction, ghi vào staging rồi commit, hoặc cơ chế xuất có thể khôi phục.

### Tại sao không kiểm tra từng bước bằng mock?

Nếu test tự thiết lập kết quả giả cho `normalize()`, `filter()` hay `aggregate()`, assertion cuối có thể đúng dù code xử lý thật đã hỏng. Với kiểm thử toàn luồng, ta chuẩn bị **bản ghi thô ở nguồn** và chỉ quan sát **kết quả đã công bố ở sink**. Có thể thêm assertion trên metrics hoặc dead-letter output nếu chúng là một phần hợp đồng, nhưng tránh buộc test vào chi tiết triển khai nội bộ không cần thiết.

## 5. Cô lập nguồn và nơi ghi ở nhiều cấp độ

### In-memory: kiểm thử nhanh logic phối hợp

Nguồn dạng `List` và sink dạng bộ thu thập phù hợp với xử lý batch thuần Java, Java Collections và Stream API. Mỗi test cần tạo fixture mới, dùng cấu trúc bất biến khi có thể, và luôn kiểm tra số lần ghi nếu hợp đồng yêu cầu.

Không chia sẻ các biến `static` có thể thay đổi hoặc một singleton sink giữa các test; dữ liệu tồn dư làm kết quả phụ thuộc thứ tự chạy.

### File: kiểm thử định dạng và quyền sở hữu dữ liệu

Khi pipeline thực sự đọc/ghi CSV, JSON hay Parquet, tạo thư mục tạm dành riêng cho từng test (chẳng hạn với `@TempDir` của JUnit 5), ghi fixture vào đó rồi cho pipeline chạy với đường dẫn vào/ra tạm. Đọc lại **nội dung** tệp đầu ra và so sánh theo schema, encoding, bản ghi và thứ tự nếu thứ tự là một phần hợp đồng. Sau test, thư mục tạm được dọn tự động.

Một test file có thể bắt được lỗi parse và serialize mà test in-memory không thể bắt, ví dụ ký tự Unicode, newline, dấu phân cách, timezone hoặc số thập phân.

### Database, queue và dịch vụ phân tán: kiểm thử adapter

Khi cần xác minh tương tác thực với JDBC, Kafka hoặc dịch vụ lưu trữ, dùng database/schema, topic và bucket test riêng; có thể khởi tạo dịch vụ bằng Testcontainers hoặc emulator phù hợp. Mỗi ca kiểm thử phải có:

- Tên tài nguyên riêng hoặc khóa phân vùng riêng để tránh đọc/ghi lẫn test khác.
- Dữ liệu khởi tạo có phiên bản, seed ổn định và cơ chế dọn sạch sau chạy.
- Điểm quan sát xác định: query vào bảng đích, consume từ topic test hoặc đọc tệp đã xuất.
- Cơ chế chờ có giới hạn theo điều kiện hoàn tất, thay cho `Thread.sleep(...)` với thời gian đoán mò.

Chọn cấp kiểm thử theo lỗi muốn phát hiện: in-memory xác minh quy tắc và cách ghép nối; file/DB/broker test xác minh thêm adapter, schema, transaction và hành vi hạ tầng.

## 6. Ma trận tình huống cần bao phủ

| Tình huống | Chuẩn bị ở source | Kỳ vọng quan sát tại sink |
|---|---|---|
| Luồng cơ bản | Nhiều bản ghi hợp lệ, nhiều khách hàng | Tổng và số lượng bản ghi xuất chính xác |
| Chuẩn hóa | Khác chữ hoa/thường, khoảng trắng, Unicode nếu schema cho phép | Khóa được chuẩn hóa đúng, không tách nhóm sai |
| Lọc và định tuyến | Trạng thái bị loại hoặc số tiền không đạt điều kiện | Không xuất các bản ghi bị loại; kiểm tra nhánh lỗi nếu có |
| Trùng dữ liệu | Cùng ID lặp trong một batch hoặc khi phát lại | Không tính hai lần theo chính sách dedup |
| Đầu vào rỗng | Danh sách rỗng | Hành vi rỗng theo hợp đồng: ghi snapshot rỗng hoặc không ghi |
| Dữ liệu lỗi | Trường thiếu, sai định dạng, khóa join không tồn tại | Báo lỗi, dead-letter hoặc skip đúng chính sách; không rò rỉ kết quả một phần |
| Lỗi tại sink | Sink ném lỗi khi công bố | Trạng thái retry/rollback và mã lỗi theo hợp đồng |
| Chạy lặp | Cùng fixture, cùng cấu hình và trạng thái khởi tạo | Kết quả có thể tái lập; xác minh idempotency nếu đích có khả năng ghi lặp |
| Biên số và thời gian | Giá trị lớn, làm tròn, timezone, sự kiện sát biên cửa sổ | Tổng và phân bổ thời gian đúng quy định |

Không phải mọi pipeline đều phải thực hiện toàn bộ các trường hợp. Chọn theo **hợp đồng xử lý**; chẳng hạn không kiểm tra join nếu luồng không có phép join. Với phép join, cần fixture cho khóa khớp, không khớp, nhiều kết quả khớp và bản ghi tham chiếu thiếu.

## 7. Mở rộng cho streaming và xử lý phân tán

Trong xử lý streaming, source và sink cô lập vẫn hữu ích nhưng kết quả còn phụ thuộc thời gian và state. Một bài test tốt nên kiểm soát **event time**, **processing time**, watermark và thời điểm đóng cửa sổ:

1. Phát sự kiện tại các mốc thời gian xác định, kể cả sự kiện đến muộn và đến không đúng thứ tự.
2. Điều khiển clock hoặc watermark bằng công cụ test của framework; tránh phụ thuộc đồng hồ thực.
3. Ghi nhận các bản cập nhật hoặc kết quả cuối của mỗi window tại sink thử nghiệm.
4. Kiểm tra kết quả trước và sau khi window đóng; kiểm tra chính sách late event.
5. Với stateful pipeline, khởi tạo trạng thái riêng, rồi thử restart/khôi phục checkpoint nếu đó là yêu cầu của hệ thống.

Trong pipeline phân tán, cần thêm các phép thử cho replay, retry, partition, xử lý không đúng thứ tự và áp lực tải. Phân biệt rõ:

- **Determinism:** cùng đầu vào và trạng thái khởi tạo cho cùng một kết quả logic, bất kể lịch chạy.
- **Idempotency:** xử lý lại cùng một sự kiện hoặc batch không làm sai kết quả công bố.
- **Delivery guarantee:** at-most-once, at-least-once hay exactly-once là cam kết của toàn bộ đường xử lý và nơi ghi, không thể suy ra từ một test dùng in-memory sink.

Nếu thứ tự đầu ra không được bảo đảm (như kết quả từ nhiều partition), hãy so sánh theo khóa và giá trị hoặc dùng multiset theo số lần xuất hiện. Chỉ assertion theo thứ tự khi thứ tự thật sự thuộc hợp đồng.

## 8. Những lỗi thiết kế kiểm thử thường gặp

**Test vô tình dùng tài nguyên thật.** Pipeline tự tạo kết nối đến database hoặc queue từ biến môi trường khiến test không cô lập. Khắc phục bằng cách truyền cấu hình và source/sink qua dependency injection; dùng cấu hình test riêng và tên tài nguyên test có thể nhận biết.

**Kiểm tra quá ít.** Chỉ xác nhận pipeline chạy không lỗi hoặc sink được gọi một lần sẽ không phát hiện sai giá trị, thiếu bản ghi, trùng bản ghi và sai khóa nhóm. Cần so sánh toàn bộ kết quả có liên quan cùng bất biến về số lần ghi.

**Fixture bị chia sẻ.** Test chạy song song có thể tác động lên file, database, topic hoặc cache của nhau. Cấp tài nguyên riêng cho từng test, xóa state sau test và không phụ thuộc thứ tự chạy.

**Ngụy tạo tính nguyên tử.** In-memory sink nhận một danh sách chỉ cho thấy pipeline gọi publish sau khi tính xong. Nó không chứng minh transaction của sink thật có rollback. Kiểm tra transaction bằng adapter và hạ tầng test tương ứng.

**Dựa vào thời gian chờ cố định.** Trong streaming, `sleep(1000)` có thể khiến test lúc đúng lúc sai. Dùng test clock, watermark điều khiển được hoặc chờ điều kiện đầu ra với timeout giới hạn.

**Kết quả mong đợi tính lại bằng chính thuật toán đang thử.** Nếu test dùng lại cùng hàm tổng hợp để tạo expected output, lỗi của hàm có thể xuất hiện ở cả actual và expected. Với fixture nhỏ, hãy tính trước expected theo hợp đồng như `A = 10.00 + 2.50 = 12.50`.

## 9. Tiêu chí hoàn thành

Trước khi coi kiểm thử toàn luồng của một pipeline DATA_PROCESSING là đáng tin cậy, kiểm tra rằng:

- Test khởi tạo được nguồn, nơi ghi, trạng thái và thời gian một cách độc lập.
- Dữ liệu đưa vào đi qua toàn bộ các bước xử lý thật thuộc phạm vi kiểm thử.
- Expected output được xác định từ yêu cầu nghiệp vụ, bao gồm số bản ghi và khóa nhóm.
- Assertions kiểm tra **nội dung đầu ra** cùng các tác dụng phụ quan trọng: số lần ghi, không ghi khi lỗi, nhánh lỗi nếu có.
- Trường hợp biên và thất bại được thử theo chính sách của pipeline.
- Chạy lại test với cùng fixture cho kết quả ổn định; test không phụ thuộc production hoặc dữ liệu còn lại từ lần trước.
- Các bảo đảm của sink thật như transaction, retry và idempotency được kiểm chứng bằng kiểm thử tích hợp thích hợp.

Điểm cốt lõi là đặt **dữ liệu có thể kiểm soát ở đầu vào** và **kết quả có thể quan sát ở đầu ra**, đồng thời chạy nguyên vẹn logic xử lý giữa hai đầu. Nhờ vậy, một thay đổi nhỏ ở bước chuẩn hóa, lọc, gom nhóm hay xuất dữ liệu có thể được kiểm chứng theo tác động lên kết quả cuối của toàn pipeline.
