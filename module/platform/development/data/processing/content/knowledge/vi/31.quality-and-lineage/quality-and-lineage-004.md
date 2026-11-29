# Đếm dữ liệu đọc, loại bỏ, cách ly và công bố

## 1. Vì sao pipeline cần bốn nhóm số đếm?

Trong chương **Chất lượng và truy vết** của module **DATA_PROCESSING**, mục tiêu của một pipeline không chỉ là chuẩn hóa, lọc, biến đổi, gom nhóm, join rồi tạo kết quả. Hệ thống còn phải giải thích được: **đã nhận bao nhiêu dữ liệu, dữ liệu nào bị bỏ qua, dữ liệu nào phải xử lý riêng và dữ liệu nào thực sự đến được đích**.

Giả sử hệ thống xử lý giao dịch từ một nguồn dữ liệu. Một giao dịch có thể:

1. Được đọc thành công từ file, bảng, API hoặc message broker.
2. Bị **loại bỏ** vì chính sách nghiệp vụ xác định không cần xử lý (ví dụ giao dịch thử nghiệm, dữ liệu trùng đã được xác nhận).
3. Bị **cách ly** vì không đủ điều kiện để xử lý an toàn (ví dụ thiếu khóa khách hàng, sai định dạng số tiền).
4. Được **công bố** vào bảng kết quả, kho dữ liệu, API hoặc topic downstream sau khi nơi nhận xác nhận thao tác thành công.

Nếu chỉ đo số kết quả cuối cùng, ta không biết chênh lệch đến từ bộ lọc hợp lệ, chất lượng dữ liệu, lỗi hạ tầng hay tác vụ còn đang chạy. Bốn phép đếm là điểm khởi đầu để kiểm chứng đầu vào–đầu ra, điều tra sai lệch và thiết kế đường truy vết (*data lineage*).

```mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["Đọc và gắn định danh đầu vào"]
    B --> C{"Phân loại bản ghi"}
    C -->|"Không thuộc phạm vi xử lý"| D["Loại bỏ có lý do"]
    C -->|"Không hợp lệ / cần rà soát"| E["Cách ly và lưu lý do"]
    C -->|"Đủ điều kiện"| F["Chuẩn hóa, join, tổng hợp"]
    F --> G["Ghi kết quả tới đích"]
    G -->|"Đã xác nhận"| H["Công bố"]
    G -->|"Lỗi / chờ retry"| I["Chờ / thất bại kỹ thuật"]
    D --> J["Báo cáo số lượng và lineage"]
    E --> J
    H --> J
    I --> J
```

**Nguyên tắc:** tên chỉ số, đơn vị đếm và mốc ghi nhận phải được định nghĩa trước khi lập trình. Một phép đếm thiếu hợp đồng sẽ không giúp đối soát đáng tin cậy, dù dashboard hiển thị rất đẹp.

## 2. Định nghĩa bốn nhóm số đếm

| Nhóm | Ký hiệu | Khi nào tăng? | Ví dụ |
| --- | --- | --- | --- |
| **Đã đọc** (*read*) | `R` | Một bản ghi/đơn vị đầu vào được hệ thống tiếp nhận đủ để gán định danh theo quy ước đã chọn | Đọc được dòng CSV, nhận được message kèm topic/partition/offset |
| **Loại bỏ** (*discarded*) | `D` | Bản ghi được xác định **không cần đưa tiếp** theo quy tắc có chủ đích, và quyết định đã được ghi nhận | Lọc giao dịch thử nghiệm, bỏ bản ghi trùng đã xác thực |
| **Cách ly** (*quarantined*) | `Q` | Bản ghi không thể xử lý theo hợp đồng và thông tin cách ly đã **được lưu/xác nhận** để điều tra hoặc xử lý lại | Thiếu mã khách hàng, schema không hợp lệ, giá trị không thể parse |
| **Công bố** (*published*) | `P` | Đầu ra đã được hệ thống đích **xác nhận nhận/ghi** theo hợp đồng công bố | Ghi thành công bảng kết quả, broker xác nhận nhận message |

Các khái niệm cần phân biệt:

- **Đọc thành công** khác **thử đọc**. Nếu kết nối tới nguồn lỗi trước khi nhận được bản ghi, ghi `read_error` hoặc `fetch_failure`, không tự cộng `R`. Nếu đã nhận đầy đủ payload nhưng parse không được, bản ghi có thể vẫn thuộc `R` và cần `Q`, miễn có đủ thông tin để cách ly.
- **Loại bỏ** là quyết định nghiệp vụ dự kiến trước. **Cách ly** là quyết định giữ lại bằng chứng để sửa, xem xét hoặc tái xử lý. Không nên đưa dữ liệu lỗi vào nhóm loại bỏ chỉ để làm tỷ lệ chất lượng trông tốt hơn.
- **Đã đưa vào hàng đợi gửi** không đồng nghĩa **đã công bố**. Với kết quả cần bảo đảm, chỉ tăng `P` khi nhận được xác nhận ghi/ack đáp ứng hợp đồng. Xác nhận từ broker cũng không nhất thiết có nghĩa consumer cuối đã xử lý thành công.
- **Lỗi kỹ thuật** như mất kết nối, hết timeout hoặc không ghi được nơi cách ly cần trạng thái `RETRY_PENDING`/`FAILED`. Chưa được tự tính là `Q` hoặc `P` khi hành động lưu chưa được xác nhận.
- **Đếm theo lần thử** và **đếm bản ghi duy nhất** có ý nghĩa khác nhau. Phải ghi rõ mỗi metric dùng đơn vị nào, đặc biệt trong hệ thống giao hàng *at-least-once*.

Một bản ghi lỗi định dạng có thể thuộc nhóm cách ly; nó không nên đồng thời bị ghi vào nhóm loại bỏ chỉ vì cũng không xuất hiện ở đầu ra. Mỗi bản ghi đầu vào cần có **một trạng thái phân loại cuối cùng** tại một mốc đối soát cụ thể.

## 3. Thiết kế quy tắc phân loại trước khi tăng bộ đếm

Một tập quy tắc đơn giản cho dữ liệu giao dịch bán hàng:

| Điều kiện | Quyết định | Mã lý do minh họa | Hành động |
| --- | --- | --- | --- |
| Bản ghi phục vụ thử nghiệm, không được phép đưa vào báo cáo | Loại bỏ | `TEST_TRANSACTION` | Ghi nhận `D`, lưu lý do trong nhật ký kiểm soát |
| Đã xác định là bản ghi lặp theo khóa idempotency | Loại bỏ hoặc bỏ qua tái xử lý theo hợp đồng | `DUPLICATE_INPUT` | Không công bố lại; tách metric lần thử và lần đọc duy nhất |
| Thiếu định danh khách hàng bắt buộc | Cách ly | `MISSING_CUSTOMER_ID` | Ghi vào khu vực cách ly và xác nhận trước khi tăng `Q` |
| Số tiền không parse được hoặc vượt quy định về độ chính xác | Cách ly | `INVALID_AMOUNT` | Giữ đủ bằng chứng và lý do phục vụ điều tra |
| Dữ liệu hợp lệ, vượt qua bộ lọc | Chấp nhận để xử lý tiếp | `ACCEPTED` | Chuẩn hóa, join hoặc tổng hợp; công bố khi đầu ra sẵn sàng |
| Ghi xuống sink thất bại tạm thời | Chờ retry | `WRITE_RETRY_PENDING` | Giữ trạng thái chưa hoàn tất; retry có giới hạn và idempotency |

Chính sách **loại bỏ số tiền bằng 0** hay **coi số tiền âm là lỗi** là quyết định nghiệp vụ tùy nguồn dữ liệu. Ví dụ bên dưới giả định chỉ nhận *giao dịch bán hàng dương*; số tiền bằng 0 bị lọc, còn số tiền không đúng định dạng hoặc thiếu định danh bắt buộc bị cách ly. Không áp dụng quy tắc này một cách máy móc cho hoàn tiền, điều chỉnh sổ cái hay nguồn dữ liệu khác.

Nên mô tả mỗi rule qua ít nhất bốn trường: `ruleId`, `ruleVersion`, `disposition` và `reasonCode`. Mã lý do dạng tập giá trị đóng giúp tổng hợp tỷ lệ lỗi ổn định hơn việc nhóm theo chuỗi exception không kiểm soát.

## 4. Công thức đối soát: chỉ đúng khi xác định cùng một đơn vị

### 4.1. Pipeline một đầu vào → tối đa một đầu ra

Giả sử pipeline không fan-out, mỗi bản ghi đã đọc được phân loại thành một trong các trạng thái loại bỏ, cách ly, công bố hoặc chưa hoàn tất. Nếu **cùng đếm theo bản ghi đầu vào duy nhất** và ghi nhận nhất quán, tại một thời điểm:

\[
R = D + Q + P + W
\]

Trong đó `W` là số bản ghi đang xử lý, đang retry, chờ xác nhận hoặc lỗi kỹ thuật chưa được giải quyết. Sau khi một batch kết thúc hoàn toàn, mọi bản ghi đều có trạng thái cuối và không còn tồn đọng:

\[
R = D + Q + P \quad (W=0)
\]

Ví dụ batch gồm 1.000 bản ghi: 80 bản ghi bỏ theo chính sách, 15 bản ghi cách ly, 905 bản ghi được công bố thành công. Đối soát `1.000 = 80 + 15 + 905` đạt. Nhưng nếu ghi nhận `R=1.000`, `D=80`, `Q=15`, `P=880`, thì còn 25 bản ghi chưa có trạng thái cuối; cần tra cứu những bản ghi đang chờ, chưa có ack hoặc bị lỗi, thay vì tùy tiện “sửa” một bộ đếm.

> Công thức `R = D + Q + P + W` là **hợp đồng đối soát theo bản ghi đầu vào trong pipeline một–một**; nó không áp dụng trực tiếp cho mọi phép join, group hoặc retry. Đếm theo lần nhận message cũng khác đếm theo bản ghi logic duy nhất.

### 4.2. Pipeline có `groupingBy`, join, window hoặc fan-out

Trong module DATA_PROCESSING, một bản ghi đầu vào có thể tạo ra **không, một hoặc nhiều** đầu ra:

- 100 giao dịch được đọc; loại bỏ 10, cách ly 5, chấp nhận 85; `groupingBy(customerId)` tạo ra **12 hàng tổng hợp** được công bố.
- Một phép `join` một–nhiều có thể biến 10 sự kiện thành 30 hàng kết quả.
- Tính tổng theo cửa sổ thời gian có thể tạo kết quả mới, cập nhật hoặc thay thế kết quả cũ.

Khi đó cần **tách hai hệ thống đếm**:

| Đối tượng đếm | Ví dụ tên metric | Ý nghĩa |
| --- | --- | --- |
| Đầu vào được tiếp nhận | `input_read_total` | Số bản ghi nguồn theo đơn vị đã chọn |
| Đầu vào bị loại | `input_discarded_total` | Số bản ghi kết thúc ở quy tắc loại |
| Đầu vào bị cách ly | `input_quarantined_total` | Số bản ghi đã lưu cách ly thành công |
| Đầu vào được chấp nhận | `input_accepted_total` | Số bản ghi hợp lệ được đưa vào các phép biến đổi tiếp |
| Đầu ra được công bố | `output_published_total` | Số **đơn vị đầu ra** mà sink đã xác nhận |
| Đầu vào còn tồn đọng | `input_pending` | Số bản ghi chưa có quyết định cuối theo trạng thái lưu bền |

Với ví dụ 100 giao dịch ở trên, công thức phân loại **đầu vào** là `100 = 10 + 5 + 85`; số **đầu ra công bố** là `12`. Không được so `100 = 10 + 5 + 12`. Cần lineage hoặc khóa nhóm để giải thích 85 giao dịch hợp lệ đã đóng góp vào 12 đầu ra như thế nào.

Phân biệt `input_accepted_total` với trạng thái **đã xử lý xong đầu vào**: nếu một đầu vào hợp lệ nhưng chưa được đưa tới cửa sổ/chưa đến hạn phát, còn phải theo dõi trạng thái hoặc checkpoint của nó. Đối soát đầu vào tại các thời điểm khác nhau cần xác định rõ bản ghi nào đã quyết định, bản ghi nào còn đang xử lý.

## 5. Ví dụ Java 17: đếm trên pipeline xử lý lô

Ví dụ sau dùng **Java Collections** và các record của Java 17. Dữ liệu được đọc từ `List<RawEvent>` đại diện cho một batch. Mỗi bản ghi nhận quyết định phân loại, ghi vào sink trong bộ nhớ, sau đó tăng bộ đếm tương ứng. Hai sink dùng `ArrayList` chỉ để minh họa, **không phải lưu trữ bền vững** và không thể thay thế xác nhận ghi từ DB hoặc message broker.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

public class DataQualityCounters {
    record RawEvent(
            String source, int partition, long offset,
            String customerId, String amountText, boolean permitted) {

        String key() {
            return source + "/" + partition + "/" + offset;
        }
    }

    record AcceptedEvent(String inputKey, String customerId,
                         BigDecimal amount) {}

    record QuarantineEntry(String inputKey, String reasonCode) {}

    enum Decision { DISCARD, QUARANTINE, PUBLISH }

    record Outcome(Decision decision, String reasonCode,
                   AcceptedEvent accepted) {

        static Outcome discard(String reason) {
            return new Outcome(Decision.DISCARD, reason, null);
        }

        static Outcome quarantine(String reason) {
            return new Outcome(Decision.QUARANTINE, reason, null);
        }

        static Outcome publish(AcceptedEvent accepted) {
            return new Outcome(Decision.PUBLISH, "ACCEPTED", accepted);
        }
    }

    static final class Counters {
        long read;
        long discarded;
        long quarantined;
        long published;

        long pending() {
            return read - discarded - quarantined - published;
        }
    }

    static Outcome classify(RawEvent raw) {
        if (!raw.permitted()) {
            return Outcome.discard("OUT_OF_SCOPE");
        }

        if (raw.customerId() == null || raw.customerId().isBlank()) {
            return Outcome.quarantine("MISSING_CUSTOMER_ID");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(raw.amountText().strip())
                .setScale(2, RoundingMode.UNNECESSARY);
        } catch (NullPointerException | NumberFormatException
                 | ArithmeticException e) {
            return Outcome.quarantine("INVALID_AMOUNT");
        }

        // Quy tắc minh họa: chỉ xử lý doanh số bán dương.
        if (amount.signum() <= 0) {
            return Outcome.discard("NON_POSITIVE_SALE");
        }

        return Outcome.publish(new AcceptedEvent(
            raw.key(), raw.customerId(), amount));
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent("sales", 0, 101, "A", "125.50", true),
            new RawEvent("sales", 0, 102, "B", "0.00", true),
            new RawEvent("sales", 0, 103, "C", "oops", true),
            new RawEvent("sales", 0, 104, "D", "20.00", false),
            new RawEvent("sales", 0, 105, "", "9.00", true),
            new RawEvent("sales", 0, 106, "E", "7.005", true),
            new RawEvent("sales", 0, 107, "F", "40.00", true)
        );

        List<AcceptedEvent> publishedSink = new ArrayList<>();
        List<QuarantineEntry> quarantineSink = new ArrayList<>();
        Counters counters = new Counters();

        for (RawEvent raw : input) {
            // Trong ví dụ, một phần tử List tương ứng một bản ghi
            // đầu vào duy nhất và đã đọc thành công.
            counters.read++;

            Outcome outcome = classify(raw);
            switch (outcome.decision()) {
                case DISCARD -> counters.discarded++;
                case QUARANTINE -> {
                    // Chỉ tăng sau thao tác ghi sink thành công.
                    quarantineSink.add(new QuarantineEntry(
                        raw.key(), outcome.reasonCode()));
                    counters.quarantined++;
                }
                case PUBLISH -> {
                    // Thao tác add() ở đây chỉ mô phỏng ghi đích.
                    publishedSink.add(outcome.accepted());
                    counters.published++;
                }
            }
        }

        System.out.printf(
            "read=%d discarded=%d quarantined=%d "
                + "published=%d pending=%d%n",
            counters.read, counters.discarded, counters.quarantined,
            counters.published, counters.pending()
        );

        System.out.println("Published records = " + publishedSink.size());
        System.out.println("Quarantine records = " + quarantineSink.size());
    }
}
```

Kết quả dự kiến:

```text
read=7 discarded=2 quarantined=3 published=2 pending=0
Published records = 2
Quarantine records = 3
```

Ở đây:
- Dữ liệu offset `101` và `107` được công bố.
- Offset `102` bị loại vì doanh số bằng 0, offset `104` nằm ngoài phạm vi theo cờ `permitted`.
- Offset `103` sai định dạng số, `105` thiếu mã khách hàng và `106` có hơn hai chữ số thập phân nên bị cách ly.
- `pending() == 0` vì mọi bản ghi trong ví dụ đều đã đi đến một nhánh cuối; trường hợp ghi sink thực bị lỗi phải quản lý thêm trạng thái chưa hoàn tất.

**Lưu ý về bảo mật và nghiệp vụ:** cờ `permitted` trong dữ liệu giả định chỉ để mô phỏng chính sách. Hệ thống thật phải xác thực quyền từ nguồn tin cậy, kiểm tra truy cập ở khâu đọc/ghi và không dựa trên một cờ do client tự khai báo.

### 5.1. Vì sao không dùng một biến `count` cho mọi việc?

Bốn chỉ số trả lời những câu hỏi riêng:

- `read`: hệ thống đã nhận bao nhiêu bản ghi theo đơn vị định nghĩa?
- `discarded`: có bao nhiêu bản ghi được bỏ theo quy tắc, và **quy tắc nào**?
- `quarantined`: có bao nhiêu bản ghi được lưu cách ly để điều tra/reprocess?
- `published`: bao nhiêu đầu ra được nơi nhận xác nhận thành công?

Chỉ ghi `processed_count` sẽ trộn lẫn thành công, bỏ qua và lỗi dữ liệu; người vận hành không thể giải thích độ lệch giữa source và sink.

### 5.2. Đưa Java Stream API vào công đoạn phân loại

Nếu muốn dùng `Stream API`, có thể biểu diễn phần **phân loại thuần** bằng `map`, sau đó `collect(groupingBy(..., counting()))` để tính thống kê cho một batch đã có đủ dữ liệu. Ví dụ với hàm `classify` ở trên:

```java
import java.util.Map;
import java.util.stream.Collectors;

// Minh họa đặt trong phạm vi có biến List<RawEvent> input:
Map<Decision, Long> classifiedCounts = input.stream()
    .map(DataQualityCounters::classify)
    .collect(Collectors.groupingBy(
        Outcome::decision,
        Collectors.counting()
    ));
```

Đoạn này dùng các kiểu lồng trong `DataQualityCounters`; khi đặt ở lớp ngoài cần import hoặc khai báo tên kiểu đầy đủ cho phù hợp. Nó tính số quyết định **đề xuất**, chưa xác minh kết quả ghi sink. Trong hệ thống thật, **không tăng `published` hoặc `quarantined` chỉ vì `classify` trả về quyết định tương ứng**. Những bộ đếm đó phải phản ánh thao tác ghi đã thành công theo hợp đồng.

Khi xử lý `parallelStream()`, tránh vừa phân loại vừa tăng các biến `long` dùng chung trong `forEach` vì sẽ gây race condition. Có thể dùng collector cho thống kê thuần, hoặc cập nhật bộ đếm an toàn khi thao tác sink hoàn tất. `LongAdder` phù hợp cho metric thông lượng dưới tranh chấp cao, nhưng **không thay thế nhật ký trạng thái bền vững và giao dịch nguyên tử**.

## 6. Cách ly là một luồng dữ liệu có quản lý

**Quarantine** không đơn giản là `catch (Exception) { ... }` rồi bỏ qua lỗi. Để có thể điều tra và tái xử lý, một bản ghi cách ly nên mang metadata có cấu trúc:

| Trường | Mục đích |
| --- | --- |
| `inputRecordId` | Khóa đầu vào ổn định: nguồn + partition + offset hoặc khóa bản ghi |
| `sourceId`, `batchId` / `jobId` | Xác định nơi và lần xử lý |
| `eventTime`, `ingestTime` | Phân biệt thời gian phát sinh và thời gian nhận |
| `schemaVersion`, `ruleVersion` | Biết bản ghi bị kiểm tra theo hợp đồng nào |
| `reasonCode`, `ruleId` | Nhóm nguyên nhân có thể thống kê |
| `payloadReference` hoặc dữ liệu được kiểm soát | Đủ thông tin sửa hoặc replay mà không lan truyền dữ liệu nhạy cảm |
| `quarantinedAt`, `retryCount`, `resolutionStatus` | Theo dõi vòng đời và thao tác khắc phục |

Ví dụ bản ghi cách ly:

```json
{
  "inputRecordId": "sales/0/103",
  "batchId": "sales-2026-11-29",
  "ruleId": "AMOUNT_FORMAT",
  "ruleVersion": "v3",
  "reasonCode": "INVALID_AMOUNT",
  "payloadReference": "protected-store://sales/0/103",
  "resolutionStatus": "OPEN"
}
```

`protected-store://...` ở đây chỉ là **giá trị minh họa**, không phải lược đồ lưu trữ cần triển khai. Nơi cách ly phải có phân quyền, chính sách giữ/xóa dữ liệu, mã hóa phù hợp và giới hạn thông tin hiển thị trong log. Không nên đưa toàn bộ thông tin cá nhân hoặc credential vào metric label hay cảnh báo.

Khi sửa dữ liệu và chạy lại:

1. Xác định bản ghi cách ly ban đầu, lý do và phiên bản quy tắc.
2. Tạo một lần xử lý lại có `reprocessRunId` riêng nhưng **giữ liên kết** tới `inputRecordId` gốc.
3. Dùng khóa idempotency để không công bố trùng nếu lần trước đã thành công nhưng mất xác nhận.
4. Ghi trạng thái bản ghi cách ly đã xử lý, giữ lịch sử. **Không âm thầm trừ bộ đếm `quarantined_total` của lần chạy cũ**; đây là counter lịch sử, không phải số bản ghi cách ly đang mở.

Nên có cả hai loại chỉ số: `quarantined_total` cho số trường hợp phát sinh trong khoảng thời gian, và `quarantine_open` cho số trường hợp đang chờ giải quyết.

## 7. Lineage giúp đối chiếu từ đầu vào đến đầu ra

Đếm số lượng cho biết **có chênh lệch**, còn lineage giúp tìm **chênh lệch xuất phát từ đâu**. Mỗi thao tác cần giữ được các mối liên hệ cần thiết:

```mermaid
flowchart LR
    S1["Input sales/0/101"] --> T1["Normalize v3"]
    S2["Input sales/0/107"] --> T1
    T1 --> J["Join customer snapshot v8"]
    J --> G["Group by customer / window"]
    G --> O["Published aggregate key K"]
    E["Input sales/0/103"] --> Q["Quarantine INVALID_AMOUNT"]
```

Một bản ghi audit/lineage có thể chứa `runId`, `inputRecordId`, `sourceSnapshot`, `transformationVersion`, `referenceDatasetVersion`, `outputRecordId`, `sinkCommitId` và quyết định phân loại. Đây là **thông tin logic cần thiết**; cách triển khai bảng audit, event log, manifest hoặc hệ thống lineage tùy kiến trúc.

Ví dụ join với dữ liệu khách hàng: nếu 5 bản ghi đầu vào hợp lệ không có đối tượng join, đừng mặc định chúng “biến mất”. Quy tắc phải nêu rõ: loại bỏ có chủ đích, cách ly do thiếu dữ liệu tham chiếu, giữ lại với `left join`, hoặc chờ dữ liệu đến muộn. Ghi lại `joinMatchStatus` hoặc lý do tương ứng giúp truy ra nguyên nhân giảm số hàng.

Đối với xử lý cửa sổ (*windowing*), theo dõi `windowId`, `windowStart`, `windowEnd` và quy tắc xử lý sự kiện đến muộn. Nếu hệ thống xuất cập nhật thay thế bản tổng hợp cũ, cần phân biệt **số lần publish sự kiện cập nhật** với **số bản ghi kết quả hiện tồn tại** trong sink.

## 8. Giao dịch, retry và tính chính xác của bộ đếm

### 8.1. At-least-once có thể làm bộ đếm tăng lặp

Trong xử lý streaming hoặc batch có checkpoint, cùng một message có thể được giao lại sau khi consumer lỗi hoặc ack thất bại. Khi đó:

```text
input_read_attempts_total = 1020
unique_input_records      = 1000
input_discarded            =   80
input_quarantined          =   15
input_published_once       =  905
```

Ví dụ cho thấy số **lần nhận** là 1.020 nhưng chỉ có 1.000 **bản ghi logic duy nhất**. Hai mươi lần nhận lại không được cộng vào vế đối soát theo bản ghi duy nhất. Nên dùng khóa `sourceId + partition + offset` khi giao thức bảo đảm khóa này ổn định và duy nhất trong phạm vi cần đếm; với nguồn có khả năng reset offset hay thay thế snapshot, cần bổ sung định danh phiên bản thích hợp.

Cơ chế thông dụng là lưu một bảng trạng thái hoặc sổ cái theo `inputRecordId`:

```text
RECEIVED -> CLASSIFIED -> PUBLISH_PENDING -> PUBLISHED
                     \-> QUARANTINE_PENDING -> QUARANTINED
                     \-> DISCARDED
```

Chỉ có một quyết định cuối cho mỗi đầu vào trong cùng phạm vi xử lý. Một lần retry có thể tạo thêm bản ghi **attempt** trong nhật ký kỹ thuật, nhưng không tạo thêm bản ghi logic đã công bố nếu thao tác đích đã thành công trước đó.

### 8.2. Không tăng counter trước khi kết quả ghi được xác nhận

Một chống mẫu:

```java
publishedCounter.increment();
sink.write(record); // Nếu thất bại, metric báo thừa.
```

Phần minh họa ở đây dùng tên hàm giả định. Thứ tự phù hợp hơn về mặt ý nghĩa là:

```java
sink.write(record);           // Chỉ khi có xác nhận thành công
publishedCounter.increment(); // mới ghi nhận kết quả publish.
```

Tuy nhiên, ngay cả thứ tự thứ hai vẫn có một **khoảng hở khi crash**: sink có thể ghi xong nhưng tiến trình chết trước khi tăng metric. Vì vậy, đối với yêu cầu đối soát chính xác, không coi counter trong RAM là nguồn sự thật. Có thể dùng:
- Sổ cái trạng thái lưu bền theo khóa idempotency cùng giao dịch với bản ghi đích nếu cùng cơ sở dữ liệu.
- Transactional outbox khi cần công bố event sau khi ghi nghiệp vụ; lưu ý phần chuyển tiếp vẫn cần idempotency ở nơi tiêu thụ.
- Checkpoint hoặc manifest có phiên bản để tái lập số đếm và đối soát sau khôi phục.
- Đối chiếu bản ghi thực tế ở sink với trạng thái audit trong trường hợp phát hiện chênh lệch.

Không thể bảo đảm chính xác một lần (*exactly-once*) chỉ bằng cách đặt `AtomicLong`, `LongAdder`, `CompletableFuture` hay retry nhiều lần.

### 8.3. Đếm khi có nhiều worker song song

Nếu nhiều worker cùng xử lý, có thể thu thập metric ở từng worker và cộng theo `runId`, `partitionId`, `windowId`. Bộ đếm đồng thời giúp **quan sát**, nhưng các cập nhật metric và thay đổi dữ liệu phải được xem xét riêng.

Cần quy định:
- Mỗi worker sở hữu phạm vi khóa/partition nào? Bản ghi có thể được xử lý trùng giữa hai worker không?
- Trạng thái bản ghi được ghi lúc nào để worker khác khôi phục sau sự cố?
- Kết quả merge/gom nhóm có đảm bảo quy tắc kết hợp và không mất hay đếm đôi?
- Nếu một window đã công bố được cập nhật, metric đếm theo lần công bố hay trạng thái hiện hành?

Nếu theo dõi throughput bằng Prometheus, dùng counter tăng dần như `input_read_total`, `input_discarded_total`, `input_quarantined_total`, `output_published_total` với nhãn có số lượng giá trị giới hạn, ví dụ `pipeline`, `stage`, `reason_code`. Đừng đưa `recordId`, `requestId` hoặc mọi `customerId` vào nhãn metric vì sẽ gây **cardinality bùng nổ**; cần truy vết từng bản ghi qua log/audit riêng.

## 9. Kiểm chứng chất lượng bằng tỷ lệ và chênh lệch

Sau khi thống nhất mẫu số, có thể tính:

\[
\text{discardRate} = \frac{D}{R}, \qquad
\text{quarantineRate} = \frac{Q}{R}
\]

Với phép xử lý một–một đã hoàn tất và cùng đơn vị, `publishRate = P/R`. Đối với xử lý có group hoặc join, **không lấy số đầu ra công bố chia cho đầu vào** rồi gọi đó là tỷ lệ thành công của bản ghi; thay bằng tỷ lệ đầu vào được chấp nhận hoặc tỷ lệ công bố thành công trên số đầu ra dự kiến.

Một bảng tổng hợp nên biểu diễn ít nhất:

| Chỉ số | Ví dụ | Cách diễn giải |
| --- | ---: | --- |
| Input đã đọc | 100.000 | Theo bản ghi duy nhất trong batch |
| Bị loại | 8.000 | Chính sách loại bỏ có chủ đích |
| Bị cách ly | 1.500 | Cần điều tra/reprocess |
| Được chấp nhận | 90.500 | Đầu vào hợp lệ đi tiếp vào phép xử lý |
| Chờ xử lý | 0 | Không còn quyết định đầu vào dang dở |
| Đầu ra công bố | 12.400 | Số hàng tổng hợp sau `groupingBy` |
| Tỷ lệ cách ly | 1,5% | `1.500 / 100.000` |
| Tỷ lệ loại bỏ | 8% | `8.000 / 100.000` |

Báo cáo nên có thời điểm chốt (*cutoff*), `runId`, tập dữ liệu nguồn, phiên bản quy tắc và thời gian lấy snapshot. Nếu truy vấn source và sink tại hai thời điểm khác nhau, chênh lệch có thể do dữ liệu còn đang cập nhật chứ chưa chắc có lỗi.

**Cảnh báo chất lượng** có thể dựa trên tỷ lệ cách ly tăng bất thường, số lượng pending vượt ngưỡng, tốc độ publish giảm, backlog quarantine tăng hoặc tập mã lỗi mới xuất hiện. Ngưỡng cần dựa trên đặc điểm nguồn và giai đoạn vận hành; không có một ngưỡng chung phù hợp mọi pipeline.

## 10. Mở rộng theo batch, streaming và phân tán

### Batch hữu hạn

- Chốt phạm vi dữ liệu theo `fileId`, `snapshotId`, `batchId`, giới hạn thời gian hoặc manifest.
- Lưu tổng số đầu vào và các quyết định cuối; đối soát trước khi đánh dấu batch thành công.
- Nếu dừng giữa chừng, ghi trạng thái `PARTIAL` và vị trí đã xử lý; tránh công bố “batch thành công” chỉ vì công đoạn đọc đã xong.
- Có thể dùng Java Collections và Stream API cho biến đổi/gom nhóm khi khối lượng cho phép; đếm theo batch và công đoạn.

### Streaming liên tục

- Không chờ `R = D + Q + P` cho toàn bộ stream vì sẽ luôn có phần tử đang đi qua các công đoạn.
- Đối soát theo partition/offset đã checkpoint, khoảng thời gian sự kiện, window hoặc các tập input đã đóng.
- Theo dõi watermark và dữ liệu đến muộn; xác định cách phân loại sự kiện bị bỏ qua do quá hạn.
- Dùng backpressure, giới hạn tác vụ đang chạy và chính sách retry/dead-letter để tránh tồn đọng vô hạn.

### Xử lý phân tán

- Tổng hợp metric theo các partition hoặc worker **không trùng phạm vi**; tránh cộng lần thử lại làm số bản ghi logic tăng.
- Có kế hoạch khôi phục trạng thái phân loại và checkpoint khi worker chuyển chủ sở hữu partition.
- Lưu lineage từ `sourceId` và `inputRecordId` đến `outputId`/sink để truy ra ảnh hưởng khi thay đổi một quy tắc hoặc dữ liệu tham chiếu.
- Đối soát theo một snapshot hoặc checkpoint nhất quán; phép cộng số đếm từ các worker đang ở các mốc khác nhau có thể cho sai lệch tạm thời.

## 11. Các lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Tăng `published` ngay khi gọi API ghi bất đồng bộ | Bản ghi đang retry hoặc ghi thất bại vẫn bị tính thành công | Chỉ ghi nhận sau ack phù hợp, đồng thời duy trì audit bền |
| Lấy `R - P` và gọi tất cả là “bản ghi lỗi” | Gộp cả loại bỏ hợp lệ, cách ly và pending | Phân loại theo trạng thái cuối cùng và lý do |
| Dùng `R = D + Q + P` sau `groupingBy` | Báo sai lệch giả vì số đầu ra không bằng số đầu vào | Tách `input_accepted` và `output_published` |
| Trùng message sau retry nhưng đếm là đầu vào mới | Số lượng và tỷ lệ chất lượng méo | Tách attempt count và unique count, dùng idempotency |
| Quarantine bằng log rồi bỏ payload | Không thể rà soát hoặc chạy lại | Lưu bản ghi/quy chiếu được bảo vệ và mã lý do có cấu trúc |
| Sửa `LongAdder` và tưởng đó là transaction | Crash làm counter khác dữ liệu thật | Sổ cái trạng thái, checkpoint, đối soát sink |
| Dùng collection mutable dùng chung trong `parallelStream` | Race condition, kết quả không ổn định | Collector hoặc thao tác đồng thời có bảo đảm rõ |
| Gắn `recordId` lên mọi metric label | Metric tăng số chuỗi thời gian quá lớn | Metric nhãn thấp cardinality, truy vết chi tiết ở audit |

## 12. Bài thực hành và tiêu chí kiểm chứng

**Bài tập 1 — Batch một–một:** Từ ví dụ Java 17, thêm nhóm `reason_code` cho từng bản ghi loại bỏ và cách ly. Thử các tình huống thiếu customer ID, số tiền lỗi, giao dịch ngoài phạm vi, rồi xác nhận `R = D + Q + P` khi không có pending.

**Bài tập 2 — Retry an toàn:** Mô phỏng sink thất bại ở một bản ghi đã hợp lệ. Để bản ghi ở trạng thái chờ; chạy lại mà không tăng `P` hai lần nếu sink đã ghi thành công trước đó. Xây dựng một sổ cái giả lập theo khóa đầu vào để kiểm tra idempotency.

**Bài tập 3 — Gom nhóm và lineage:** Với 100 giao dịch, cho `D=10`, `Q=5`, `A=85`, sau đó group theo khách hàng thành 12 dòng công bố. Tạo bảng ánh xạ các `inputRecordId` hợp lệ đến từng `outputGroupId`, giải thích vì sao không dùng công thức `100 = 10 + 5 + 12`.

**Bài tập 4 — Streaming:** Mô phỏng một nguồn có thể phát lại message. Đếm riêng số lần nhận và số đầu vào duy nhất theo khóa offset; tạo thống kê theo checkpoint và thử restart worker. Kiểm tra số liệu vẫn đối soát được ở mốc đã chốt.

Một bài làm đạt yêu cầu phải xác định **đơn vị đếm, trạng thái cuối, mốc ghi nhận, chính sách retry và đường truy vết**. Nhờ đó, pipeline DATA_PROCESSING có thể chứng minh rõ dữ liệu nào đã đọc, loại bỏ, cách ly hoặc công bố, đồng thời giải thích được những trường hợp còn chờ và chênh lệch do biến đổi một–nhiều.

