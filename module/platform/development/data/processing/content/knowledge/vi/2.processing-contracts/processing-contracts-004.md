# Xác định dữ liệu nguồn chuẩn và phạm vi trách nhiệm

> **Chương:** Hợp đồng xử lý  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu nguồn chuẩn có thẩm quyền** (authoritative source/source of truth), dữ liệu thô tiếp nhận, dữ liệu đã chuẩn hóa và dữ liệu dẫn xuất.
2. Xác định **nguồn nào được quyền quyết định từng dữ kiện nghiệp vụ**, ở thời điểm nào và trong phạm vi nào; xử lý khi nhiều nguồn đưa ra giá trị mâu thuẫn.
3. Viết một **hợp đồng đầu vào và đầu ra** cho pipeline, gồm schema, khóa, ngữ nghĩa sự kiện, thời gian, chất lượng, phiên bản và cách xử lý ngoại lệ.
4. Phân định trách nhiệm giữa hệ thống phát sinh dữ liệu, nhóm tiếp nhận, các bước chuẩn hóa/biến đổi/join/tổng hợp, nơi ghi kết quả và nhóm vận hành.
5. Thiết kế quy tắc **idempotency, cập nhật, phát lại, lineage và đối soát** để dữ liệu vẫn đúng khi chuyển từ Java Collections/Stream API sang batch, micro-batch hoặc xử lý luồng phân tán.

## 2. Vì sao phải xác định nguồn chuẩn trước khi viết code?

Giả sử một nền tảng thương mại có ba hệ thống cùng chứa thông tin thanh toán:

- **Dịch vụ thanh toán nội bộ (Payment Ledger)** ghi nhận các lần thu tiền đã xác nhận, phiên bản điều chỉnh và khoản hoàn tiền.
- **Dịch vụ đơn hàng (Order Service)** lưu trạng thái đơn và giá trị giỏ hàng.
- **Kho phân tích (Analytics Warehouse)** lưu số tiền đã tổng hợp theo ngày để lập dashboard.

Yêu cầu nghiệp vụ: **“Tính tổng số tiền thu thành công theo tài khoản và phút phát sinh giao dịch.”**

Nếu pipeline đọc cột `totalAmount` từ Order Service thay vì số tiền đã thu từ Payment Ledger, nó có thể tính cả các đơn chưa trả tiền, đơn trả một phần hoặc giao dịch đã được điều chỉnh. Nếu đọc bảng tổng hợp từ Analytics Warehouse rồi tổng hợp thêm, dữ liệu có thể cũ hoặc bị tính hai lần. Nếu ghép trạng thái mới nhất của một hệ thống với số tiền cũ từ hệ thống khác, kết quả cũng có thể không nhất quán.

Điểm mấu chốt: **pipeline phải biết dữ kiện nào do hệ thống nào chịu trách nhiệm xác nhận**, thay vì chọn nguồn theo tên trường giống nhau hoặc nơi truy vấn thuận tiện nhất.

### 2.1. Các khái niệm thường nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Authoritative source** / nguồn có thẩm quyền | Nơi chịu trách nhiệm xác nhận tính đúng đắn của một dữ kiện trong phạm vi quy định | Payment Ledger quyết định số tiền đã thu và phiên bản điều chỉnh |
| **System of record** / hệ thống ghi nhận chính | Nơi quản lý bản ghi nghiệp vụ và vòng đời cập nhật của nó | Order Service quản lý đơn hàng; Payment Ledger quản lý bút toán thanh toán |
| **Raw/landing data** / dữ liệu thô | Bản sao dữ liệu khi nhận, giữ thông tin nguồn và khả năng truy vết | Kafka message hoặc CDC record lưu tại vùng raw |
| **Canonical data** / dữ liệu chuẩn hóa | Biểu diễn thống nhất về kiểu, tên trường, đơn vị và ngữ nghĩa | `CapturedPayment` có `amountVnd`, `occurredAt`, `revision` |
| **Derived data** / dữ liệu dẫn xuất | Kết quả lọc, join, tính toán hoặc tổng hợp từ dữ liệu khác | Doanh thu theo tài khoản và phút |
| **Materialized view/cache** | Bản dữ liệu sao chép hoặc đã tính sẵn để đọc nhanh | Dashboard cache cập nhật theo chu kỳ |

Một bản ghi có thể là **system of record cho đối tượng này** nhưng chỉ là **bản sao tham khảo cho thuộc tính khác**. Vì thế không nên tuyên bố một database là nguồn chuẩn của *mọi* trường trong toàn bộ bài toán. Mức đủ chính xác để ký hợp đồng thường là **thực thể, trường, trạng thái, thời điểm hiệu lực và phạm vi nghiệp vụ**.

### 2.2. Quyền quyết định từng trường

Với yêu cầu ở trên, có thể lập bảng:

| Dữ kiện | Nguồn có thẩm quyền | Ngữ nghĩa | Khi mâu thuẫn |
| --- | --- | --- | --- |
| `paymentId`, `capturedAmountVnd` | Payment Ledger | Danh tính khoản thu và số tiền đã thu | Ưu tiên bản ghi Ledger hợp lệ; điều tra nếu trùng khóa khác giá trị |
| `paymentStatus`, `revision` | Payment Ledger | Trạng thái và phiên bản giao dịch | Áp dụng phiên bản hợp lệ theo thứ tự đã cam kết |
| `occurredAt` | Payment Ledger | Thời điểm nghiệp vụ ghi nhận khoản thu | Không thay bằng thời gian nhận ở consumer |
| `accountId` gắn với thanh toán | Payment Ledger, theo hợp đồng của Ledger | Chủ tài khoản được tính khoản thu | Đối soát ánh xạ nếu khác Order Service |
| `orderId` và thông tin đơn | Order Service | Khóa tham chiếu, loại hàng, đơn đặt | Join theo khóa và phiên bản dữ liệu thích hợp |
| Tên/nhóm khách hàng hiện tại | Customer Service | Thuộc tính khách hàng hiện hành | Quyết định rõ join theo hiện tại hay theo lịch sử |
| Tổng tiền theo phút | Pipeline tổng hợp | Kết quả dẫn xuất từ phiên bản giao dịch đã chọn | Có thể tái tính; không coi bản cache là nguồn nghiệp vụ gốc |

**Lưu ý:** Đây là một **hợp đồng giả định để học**, không phải khẳng định mọi doanh nghiệp đều có Payment Ledger hoặc cùng một cách định nghĩa “thu thành công”. Nếu nghiệp vụ yêu cầu “doanh thu đã quyết toán”, “doanh thu sau hoàn tiền” hay “giá trị đơn đặt”, nguồn và công thức phải được chốt lại với chủ sở hữu nghiệp vụ.

## 3. Phạm vi trách nhiệm của pipeline

Trong DATA_PROCESSING, pipeline có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Nhưng **quyền biến đổi dữ liệu không có nghĩa là quyền tự quyết định sự thật nghiệp vụ**.

Hãy phân ranh giới theo đường đi của dữ liệu:

~~~mermaid
flowchart LR
    P["Hệ thống nguồn\nxác nhận sự kiện"] --> I["Ingestion\nnhận và ghi raw"]
    I --> V["Validation & normalization\nkiểm tra hợp đồng"]
    V --> D["Dedup & versioning\nnhận diện sự kiện/phiên bản"]
    D --> J["Enrichment/Join\ntham chiếu theo quy tắc"]
    J --> A["Aggregation\náp dụng cửa sổ và trạng thái"]
    A --> O["Serving/Sink\nghi idempotent"]
    V --> Q["Quarantine\nbản ghi lỗi + lý do"]
    A --> R["Reconciliation\nđối soát và backfill"]
    O --> R
~~~

Mỗi mũi tên cần một **hợp đồng bàn giao**: dữ liệu đã đạt điều kiện nào, ai chịu trách nhiệm ở bước kế tiếp, cần giữ thông tin gì để truy vết và chạy lại.

| Thành phần / vai trò | Chịu trách nhiệm chính | Không nên tự ý làm |
| --- | --- | --- |
| **Chủ sở hữu nghiệp vụ** | Phê duyệt định nghĩa KPI, trạng thái hợp lệ, điều chỉnh và sai số có thể chấp nhận | Chuyển nghĩa “đã thu” thành “đã đặt” chỉ vì có dữ liệu sẵn |
| **Hệ thống nguồn và chủ dữ liệu** | Tính đúng của dữ kiện gốc, danh tính bản ghi, schema, phiên bản, thông báo thay đổi | Sửa lặng lẽ định nghĩa trường mà không báo downstream |
| **Ingestion / connector** | Nhận dữ liệu, lưu bản gốc/metadata, offset hoặc cursor, retry và khả năng phát lại | Diễn giải sai sự kiện hoặc “sửa” số tiền không có quy tắc |
| **Validation / normalization** | Kiểm tra bắt buộc, ép kiểu có kiểm soát, chuẩn hóa tên, đơn vị, thời gian; đưa lỗi vào vùng cách ly | Tự điền số tiền hoặc khóa định danh bị thiếu bằng phỏng đoán |
| **Dedup / versioning** | Phân biệt gửi lặp với cập nhật hợp lệ; áp dụng khóa và thứ tự phiên bản | Loại bỏ mọi sự kiện có cùng `paymentId` nếu đó là cập nhật hợp pháp |
| **Enrichment / join** | Ghép khóa, kiểm tra độ đầy đủ, chọn snapshot/as-of join đúng quy tắc | Coi giá trị join từ bảng tham chiếu là sự thật thay thế cho trường có thẩm quyền |
| **Aggregation / state** | Tính cửa sổ, tổng hợp, phản ánh các hiệu chỉnh, xử lý dữ liệu muộn | Tự ý đóng cửa sổ theo processing time khi yêu cầu dùng event time |
| **Sink / hệ thống phục vụ** | Ghi đúng khóa, idempotency, phiên bản, tính khả dụng và quyền truy cập kết quả | Cộng lặp số liệu sau restart/replay |
| **Vận hành / độ tin cậy** | Theo dõi độ trễ, tỷ lệ lỗi, backpressure, checkpoint, khôi phục và đối soát | Xác nhận kết quả “đúng” chỉ dựa trên việc job chạy xanh |

Trong tổ chức nhỏ, một nhóm có thể đảm nhiệm nhiều vai trò. Điều quan trọng là **mỗi quyết định có người chịu trách nhiệm rõ ràng**: ai cấp quyền chọn nguồn, ai phê duyệt thay đổi schema, ai xử lý sai lệch và ai quyết định chạy lại dữ liệu lịch sử.

## 4. Bản hợp đồng xử lý cần mô tả những gì?

Hợp đồng đủ sử dụng phải trả lời được **đọc gì, tin gì, biến đổi ra sao, ghi gì, khi nào và làm gì lúc sai**.

### 4.1. Danh mục hợp đồng

| Nhóm | Nội dung cần ghi rõ | Ví dụ |
| --- | --- | --- |
| **Mục đích nghiệp vụ** | Metric, công thức, trường hợp tính/không tính | Tổng số tiền thanh toán đã thu; hoàn tiền tính riêng |
| **Nguồn và thẩm quyền** | Tên hệ thống, dataset/topic, chủ sở hữu, mức trường | Payment Ledger, sự kiện `PaymentCaptured` |
| **Phạm vi** | Môi trường, tenant, vùng, điều kiện lọc | Chỉ giao dịch VND của tenant X |
| **Schema** | Field, kiểu, nullability, đơn vị, enum, version | `amountVnd: long`, dương, không null |
| **Định danh** | Khóa nghiệp vụ, ID sự kiện, revision, cách nhận diện trùng | `eventId` cho delivery; `paymentId+revision` cho phiên bản |
| **Ngữ nghĩa thời gian** | `eventTime`, timezone, processing time, cửa sổ, dữ liệu muộn | UTC, cửa sổ `[t, t+1 phút)` |
| **Chất lượng và ngoại lệ** | Luật validate, ngưỡng lỗi, quarantine, retry | Thiếu `paymentId` → cách ly; mạng lỗi → retry |
| **Biến đổi và join** | Quy tắc làm sạch, bảng ánh xạ, snapshot và cardinality | Join `orderId` một-một tại event time |
| **Tính nhất quán** | Upsert/delete, cập nhật, checkpoint, replay, idempotency | Latest valid revision per payment |
| **Đầu ra** | Khóa đích, schema, lịch publish, update/correction | `(accountId, minuteStart) → amountVnd` |
| **Vận hành** | Freshness, SLA/SLO, retention, backfill, cảnh báo | Báo động khi lag vượt ngưỡng thỏa thuận |
| **Truy vết và bảo vệ** | Lineage, audit, owner, phân quyền, dữ liệu nhạy cảm | Trace từ bản ghi đích về các event nguồn |

Đặc tả kiểu dữ liệu chỉ là **một phần** của hợp đồng. Hai hệ thống đều có trường `amount: long` vẫn có thể khác nghĩa: tiền đơn đặt, tiền đã thu, tiền sau chiết khấu hoặc tiền đã hoàn.

### 4.2. Ví dụ hợp đồng minh họa

Đây là **ví dụ mô tả nghiệp vụ** nằm trong tài liệu, không phải file metadata của bài học hay cấu hình bắt buộc của framework nào.

~~~yaml
contract: captured-payments-v1
owner:
  business: payment-operations
  producer: payment-ledger
  consumer: data-processing
source:
  kind: event-log
  name: ledger.payment-captured
  authority:
    - paymentId
    - accountId
    - capturedAmountVnd
    - occurredAt
    - revision
  delivery: at-least-once
  ordering: per-paymentId-when-supported
schema:
  eventId: {type: string, required: true}
  paymentId: {type: string, required: true}
  accountId: {type: string, required: true}
  revision: {type: integer, required: true, minimum: 1}
  capturedAmountVnd: {type: integer, required: true, minimum: 1}
  currency: {type: string, const: VND}
  occurredAt: {type: instant, required: true, timezone: UTC}
  schemaVersion: {type: integer, const: 1}
processing:
  dedupDeliveryKey: eventId
  businessVersionKey: [paymentId, revision]
  latestRevisionPolicy: highest-valid-revision
  eventTimeField: occurredAt
  window: tumbling-1-minute-UTC
  lateEvents: reconcile-or-republish-per-policy
output:
  name: account-captured-amount-by-minute
  key: [accountId, minuteStartUtc]
  writeMode: versioned-upsert
exceptions:
  malformedRecord: quarantine-with-reason
  conflictingSameRevision: quarantine-and-alert
  transientSinkFailure: bounded-retry
checks:
  - per-payment-only-latest-valid-revision-counted
  - reconciliation-with-ledger-by-period
~~~

Các trường `ordering`, `lateEvents` và cách checkpoint phải được **kiểm chứng theo hạ tầng thực tế**. Ví dụ trên chưa gán SLA số học; không thể tự tuyên bố “đúng thời gian thực” chỉ vì nguồn là event log. Khi triển khai, cần bổ sung giá trị được thỏa thuận về độ trễ tối đa, tỷ lệ bản ghi lỗi cho phép và thời gian lưu dữ liệu.

### 4.3. Xác định khóa: ID sự kiện khác ID đối tượng

Giả sử Payment Ledger phát ra:

| `eventId` | `paymentId` | `revision` | `capturedAmountVnd` | Ý nghĩa |
| --- | --- | ---: | ---: | --- |
| EVT-101 | PAY-01 | 1 | 100000 | Khoản thu ban đầu |
| EVT-102 | PAY-02 | 1 | 200000 | Khoản thu ban đầu |
| EVT-102 | PAY-02 | 1 | 200000 | Cùng sự kiện được gửi lại |
| EVT-103 | PAY-02 | 2 | 180000 | Điều chỉnh khoản thu PAY-02 |
| EVT-104 | PAY-03 | 1 | 50000 | Một khoản thu khác |

**Quy tắc quan trọng:**

- Hai bản ghi có cùng `eventId` và nội dung giống nhau: **bản gửi lại**, chỉ xử lý một lần.
- Hai bản ghi có cùng `paymentId` nhưng `revision` khác nhau: **các phiên bản của cùng khoản thu**; không được loại bỏ bản điều chỉnh.
- Hai bản ghi có cùng `(paymentId, revision)` nhưng số tiền khác: **xung đột dữ liệu**; không thể chọn bừa một bản rồi xem như đúng.
- Các `revision` có thể đến không theo thứ tự; **thứ tự nhận bản ghi** không đồng nghĩa với **phiên bản mới nhất**.

Trong ví dụ, tổng giá trị trạng thái cuối cùng của PAY-01, PAY-02 và PAY-03 là:

~~~text
100000 + 180000 + 50000 = 330000 VND
~~~

Nếu chỉ loại trùng theo `paymentId` và giữ bản đầu, PAY-02 vẫn là 200000 VND. Nếu chỉ loại trùng `eventId` rồi cộng mọi sự kiện, PAY-02 sẽ bị tính cả revision 1 và 2: 200000 + 180000. Cả hai cách đều sai đối với **tổng tiền của phiên bản hiện hành**.

Ngược lại, nếu nguồn phát **sự kiện biến động (delta)** thay vì snapshot số tiền hiện hành, việc cộng giá trị có thể hợp lệ. Hợp đồng phải ghi rõ sự kiện mang **giá trị thay thế (snapshot/upsert)** hay **thay đổi cộng dồn (delta)**; không suy ra điều đó từ tên trường.

## 5. Ví dụ Java: tách dữ liệu nguồn, chuẩn hóa và tổng hợp

Đoạn Java 17 sau mô phỏng một **batch hữu hạn** đã được nhận từ Ledger, bao gồm bản gửi lặp và bản điều chỉnh. Nó minh họa các ranh giới trách nhiệm: dữ liệu thô giữ nguyên, hàm chuẩn hóa kiểm tra hợp đồng, lựa chọn phiên bản mới nhất và tổng hợp theo khóa.

Trong ví dụ này, mọi khoản thu thuộc cùng một thời điểm chốt báo cáo; mã chọn phiên bản cuối cùng trước khi tổng hợp. Pipeline streaming thực sự còn cần state bền vững, checkpoint, late-event policy và xử lý việc một bản cập nhật chuyển `accountId` hoặc `occurredAt` sang cửa sổ khác.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

public class SourceContractExample {
    // Dữ liệu nhận từ nguồn: còn là chuỗi, chưa được xác thực.
    record RawPayment(
        String eventId,
        String paymentId,
        String accountId,
        String revision,
        String amountVnd,
        String occurredAt,
        String currency
    ) {}

    // Dữ liệu canonical sau khi kiểm tra hợp đồng.
    record Payment(
        String eventId,
        String paymentId,
        String accountId,
        int revision,
        long amountVnd,
        Instant occurredAt
    ) {}

    record WindowKey(String accountId, Instant minuteStartUtc) {}

    static String required(String name, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    static Payment normalize(RawPayment raw) {
        required("eventId", raw.eventId());
        required("paymentId", raw.paymentId());
        required("accountId", raw.accountId());
        if (!"VND".equals(raw.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        int revision = Integer.parseInt(required("revision", raw.revision()));
        long amount = Long.parseLong(required("amountVnd", raw.amountVnd()));
        Instant occurredAt = Instant.parse(required("occurredAt", raw.occurredAt()));

        if (revision < 1 || amount <= 0) {
            throw new IllegalArgumentException("Invalid revision or amount");
        }
        return new Payment(
            raw.eventId(), raw.paymentId(), raw.accountId(),
            revision, amount, occurredAt
        );
    }

    static Payment selectLatest(Payment left, Payment right) {
        if (left.revision() == right.revision()) {
            // Cùng version phải phản ánh cùng một trạng thái nghiệp vụ.
            if (!Objects.equals(left.accountId(), right.accountId())
                    || left.amountVnd() != right.amountVnd()
                    || !left.occurredAt().equals(right.occurredAt())) {
                throw new IllegalStateException(
                    "Conflicting revision for " + left.paymentId()
                );
            }
            return left;
        }
        return left.revision() > right.revision() ? left : right;
    }

    public static void main(String[] args) {
        List<RawPayment> raw = List.of(
            new RawPayment("EVT-101", "PAY-01", "A", "1",
                "100000", "2026-11-29T10:00:05Z", "VND"),
            new RawPayment("EVT-102", "PAY-02", "A", "1",
                "200000", "2026-11-29T10:00:40Z", "VND"),
            new RawPayment("EVT-102", "PAY-02", "A", "1",
                "200000", "2026-11-29T10:00:40Z", "VND"),
            new RawPayment("EVT-103", "PAY-02", "A", "2",
                "180000", "2026-11-29T10:00:40Z", "VND"),
            new RawPayment("EVT-104", "PAY-03", "A", "1",
                "50000", "2026-11-29T10:01:10Z", "VND")
        );

        // Dữ liệu sản xuất cần cách ly record lỗi thay vì làm hỏng cả job.
        List<Payment> canonical = raw.stream()
            .map(SourceContractExample::normalize)
            .toList();

        // Gộp phiên bản theo paymentId: retry và revision không bị nhầm.
        Map<String, Payment> latestByPayment = canonical.stream()
            .collect(Collectors.toMap(
                Payment::paymentId,
                Function.identity(),
                SourceContractExample::selectLatest
            ));

        Map<WindowKey, Long> totals = latestByPayment.values().stream()
            .collect(Collectors.groupingBy(
                p -> new WindowKey(
                    p.accountId(),
                    p.occurredAt().truncatedTo(ChronoUnit.MINUTES)
                ),
                Collectors.summingLong(Payment::amountVnd)
            ));

        totals.entrySet().stream()
            .sorted(Comparator.comparing(e -> e.getKey().minuteStartUtc()))
            .forEach(e -> System.out.printf(
                "%s | %s | %d VND%n",
                e.getKey().accountId(),
                e.getKey().minuteStartUtc(),
                e.getValue()
            ));
    }
}
~~~

Kết quả mong đợi:

~~~text
A | 2026-11-29T10:00:00Z | 280000 VND
A | 2026-11-29T10:01:00Z | 50000 VND
~~~

Đối chiếu: PAY-01 = 100000 VND; PAY-02 phiên bản 2 = 180000 VND; PAY-03 = 50000 VND.

### 5.1. Phân biệt ví dụ học tập với thiết kế production

- `java.util.stream.Stream` ở đây là **Stream API chạy trên collection trong JVM**, không tự cung cấp event log, watermark, state backend hoặc exactly-once của hệ thống streaming phân tán.
- `normalize` đang **ném exception** khi gặp dữ liệu hỏng để bài ngắn và dễ đọc. Pipeline thực tế nên ghi bản lỗi kèm tên nguồn, `eventId`, lý do, thời điểm nhận vào **quarantine/dead-letter queue**, theo ngưỡng lỗi được hợp đồng phê duyệt.
- Mã chọn revision lớn nhất theo `paymentId` và giả định dữ liệu là **snapshot toàn bộ trạng thái khoản thu**. Nếu một bản cập nhật có thể chuyển khoản thu sang phút/tài khoản khác, streaming phải **rút đóng góp ở khóa cũ và ghi đóng góp mới** hoặc tái tính cửa sổ liên quan.
- Ví dụ không mô hình hóa **hoàn tiền, hủy, chargeback, thay đổi tỷ giá hay thanh toán đa tiền tệ**. Những loại này cần sự kiện và công thức riêng; không được tự ép số âm thành “captured amount”.
- `long` đủ cho phạm vi ví dụ nhưng có thể **tràn khi tổng hợp dữ liệu lớn**. Hệ thống thực tế phải kiểm soát overflow (ví dụ `Math.addExact`, `BigInteger` hoặc kiểu thập phân chính xác theo hợp đồng).
- `Instant.parse` yêu cầu thời điểm theo định dạng ISO-8601 được chấp nhận. Các nguồn dùng múi giờ địa phương phải được chuyển đổi theo **quy tắc được phê duyệt**, không đoán timezone từ máy đang chạy.
- Để lưu trạng thái qua retry/restart và giữa nhiều phân vùng, cần triển khai **idempotency, checkpoint và phiên bản ghi đích** bằng khả năng giao dịch tương ứng của nền tảng.

### 5.2. Vì sao ranh giới giữa chuẩn hóa và tính toán quan trọng?

Hàm `normalize(RawPayment)` có thể kiểm thử riêng: nguồn phát giá trị nào thì parser, kiểu dữ liệu, timezone và ràng buộc xử lý ra sao. Phần `latestByPayment` chỉ giải quyết **ngữ nghĩa phiên bản**. Phần `groupingBy` chỉ giải quyết **phép tổng hợp** trên các khoản thu đã hợp lệ.

Khi một báo cáo sai, cách phân tách này giúp điều tra có căn cứ: lỗi ở dữ liệu nguồn, chuyển kiểu, loại trùng, lựa chọn revision, ghép dữ liệu tham chiếu hay cửa sổ thời gian? Nếu trộn tất cả vào một hàm “lấy dữ liệu rồi cộng”, rất khó xác định bên nào chịu trách nhiệm.

## 6. Xử lý mâu thuẫn giữa các nguồn

Một nguồn có thẩm quyền **không đồng nghĩa với nguồn luôn đúng tuyệt đối hoặc luôn sẵn sàng**. Hợp đồng cần mô tả cách phát hiện và phân xử mâu thuẫn.

### 6.1. Quy trình ra quyết định

1. **Xác định dữ kiện đang tranh chấp:** ví dụ số tiền đã thu, trạng thái giao dịch, tên khách hàng hay ngày tạo đơn.
2. **Tra bảng thẩm quyền theo trường và ngữ cảnh:** nguồn nào quyết định sự kiện đó, phiên bản nào có hiệu lực?
3. **Kiểm tra danh tính và thời điểm:** hai bản ghi có cùng `paymentId`, `revision`, `eventId` không? Chúng đang nói về snapshot hay biến động?
4. **Xác minh đường truyền dữ liệu:** có bị trễ đồng bộ, mất thông điệp, gửi lặp, đổi schema, đổi múi giờ hoặc cache chưa cập nhật không?
5. **Áp dụng chính sách đã phê duyệt:** nhận phiên bản mới hợp lệ; cách ly xung đột; yêu cầu chủ dữ liệu sửa nguồn; chạy đối soát/backfill nếu cần.
6. **Ghi dấu quyết định:** nguồn, phiên bản, bằng chứng, người/nhóm chấp thuận và phạm vi dữ liệu bị ảnh hưởng.

Ví dụ: Order Service nói đơn hàng trị giá 200000 VND, nhưng Payment Ledger ghi đã thu 180000 VND. Đối với chỉ số **tiền đã thu**, pipeline dùng 180000 VND theo hợp đồng. Sai lệch còn lại có thể là trả một phần, giảm giá, điều chỉnh hoặc lỗi cần điều tra; pipeline không tự sửa Ledger thành 200000 VND.

### 6.2. Khi nguồn chuẩn bị lỗi hoặc mất kết nối

Có ba cách ứng xử thông dụng, cần chọn từ trước:

| Cách xử lý | Khi phù hợp | Hệ quả |
| --- | --- | --- |
| **Chờ hoặc retry có giới hạn** | Cần độ đúng cao và có thể chấp nhận độ trễ | Freshness giảm; phải theo dõi lag và timeout |
| **Dùng snapshot/copy được phê duyệt** | Bản sao có provenance, watermark và giới hạn độ cũ rõ ràng | Đầu ra phải thể hiện tính tạm thời/độ cũ |
| **Cách ly hoặc ngừng công bố phần bị ảnh hưởng** | Mâu thuẫn không thể giải quyết tự động | Tránh công bố số liệu không có căn cứ; cần kênh xử lý sự cố |

**Không nên tự động lấy “giá trị bất kỳ còn truy vấn được” làm nguồn thay thế.** Nếu nghiệp vụ cần fallback, hợp đồng phải nêu **thứ tự nguồn, giới hạn độ cũ, điều kiện dùng, cách gắn nhãn kết quả và cách tái đối soát** khi nguồn chuẩn phục hồi.

## 7. Thời gian, phiên bản và join là một phần của hợp đồng

### 7.1. Ba thời điểm phải phân biệt

| Thời điểm | Mô tả | Dùng để làm gì |
| --- | --- | --- |
| **Event time** | Lúc nghiệp vụ xảy ra theo nguồn có thẩm quyền | Xác định cửa sổ báo cáo theo phút giao dịch |
| **Ingestion time** | Lúc hệ thống dữ liệu nhận bản ghi | Đo độ trễ truyền nhận và giám sát nguồn |
| **Processing time** | Lúc bộ xử lý tính toán bản ghi | Theo dõi vận hành và xử lý theo lịch máy |

Với yêu cầu “tiền thu theo phút phát sinh”, **event time là thời gian để nhóm**. Bản ghi có `occurredAt=10:00:40Z` nhưng đến lúc 10:02:15Z vẫn thuộc cửa sổ `[10:00, 10:01)` nếu chính sách dữ liệu muộn cho phép.

**Watermark** trong streaming là cơ chế ước lượng tiến triển thời gian sự kiện để điều khiển phát kết quả/đóng cửa sổ theo chính sách. Nó **không chứng minh chắc chắn mọi sự kiện cũ đã đến**. Hợp đồng cần quyết định: cho phép cập nhật cửa sổ cũ, cách ly sự kiện quá muộn hay xử lý lại bằng batch.

### 7.2. Event sourcing, CDC và snapshot

Nguồn có thể cung cấp nhiều dạng dữ liệu, và mỗi dạng có cách diễn giải riêng:

- **Event log:** chuỗi sự kiện nghiệp vụ đã xảy ra. Cần chỉ rõ sự kiện là thay đổi trạng thái, delta hay snapshot.
- **CDC (Change Data Capture):** thay đổi của bảng dữ liệu, thường biểu diễn `insert/update/delete`. Một `update` có thể thay thế giá trị cũ; `delete` hoặc tombstone cần được xử lý theo ngữ nghĩa, không tự cộng vào báo cáo.
- **Snapshot định kỳ:** trạng thái tại một thời điểm chốt. Hai snapshot liên tiếp có thể khác nhau dù không có event riêng được consumer nhìn thấy.

Đừng cộng toàn bộ bản ghi CDC `UPDATE` như thể chúng là khoản thu mới. Nếu đối tượng PAY-02 đổi từ 200000 sang 180000 VND, đây là **trạng thái mới thay thế trạng thái cũ**, nên kết quả cần giảm 20000 VND ở nhóm liên quan, không tăng thêm 180000 VND.

### 7.3. Join theo thời điểm hiệu lực

Giả sử tài khoản A được đổi nhóm khách hàng từ “Standard” sang “Premium” vào ngày D. Tính doanh thu lịch sử theo **nhóm tại thời điểm giao dịch** cần phiên bản khách hàng có hiệu lực ở event time, thường gọi là **temporal/as-of join**.

Nếu nghiệp vụ muốn báo cáo “toàn bộ doanh thu lịch sử của khách hiện đang Premium”, join với **giá trị hiện hành** lại là đúng. Cả hai kiểu join có thể được triển khai hợp lệ, nhưng trả lời **hai câu hỏi khác nhau**. Vì thế hợp đồng phải nêu:

- **Khóa join:** `accountId`, `orderId` hay composite key?
- **Quan hệ:** một-một, một-nhiều, nhiều-một; xử lý trùng bên tham chiếu?
- **Mốc hiệu lực:** current state, snapshot ngày chốt hay phiên bản tại event time?
- **Thiếu dữ liệu tham chiếu:** chờ bổ sung, dùng `UNKNOWN` đã thỏa thuận hay cách ly?
- **Nguồn chuẩn của thuộc tính join:** ví dụ Customer Service cho phân nhóm, Order Service cho loại hàng.

Một join một-nhiều ngoài ý muốn có thể **nhân đôi số tiền** dù nguồn giao dịch không trùng; cần kiểm tra cardinality trước và sau join.

## 8. Batch, micro-batch và streaming chia sẻ cùng hợp đồng

Một khi chốt được nguồn chuẩn và trách nhiệm, hợp đồng phải giữ ngữ nghĩa thống nhất qua ba kiểu thực thi.

| Khía cạnh | Batch | Micro-batch | Streaming liên tục |
| --- | --- | --- | --- |
| **Phạm vi đầu vào** | Snapshot hoặc tập bản ghi đến mốc chốt | Nhiều lô nhỏ từ nguồn đang tăng | Dòng sự kiện liên tục |
| **Cách ghi nhận đã đọc** | Manifest, partition, job run, snapshot ID | Offset/batch ID và checkpoint | Offset/cursor, state và checkpoint |
| **Quy tắc chuẩn hóa** | Theo version hợp đồng và dữ liệu lô | Áp dụng mỗi lô | Áp dụng mỗi sự kiện |
| **Loại trùng/phiên bản** | Trên toàn phạm vi dữ liệu được chốt | Cần trạng thái qua các lô | Cần trạng thái bền vững theo khóa |
| **Dữ liệu đến muộn** | Backfill/tái tính phân vùng | Cập nhật cửa sổ qua nhiều lô | Event-time windows, watermark, correction |
| **Đầu ra có thể ghi lại** | Partition overwrite hoặc upsert xác định | Upsert/checkpoint nhất quán | Upsert/transaction hoặc idempotent sink |
| **Đối soát** | Kiểm theo job/snapshot | Theo batch và theo kỳ nghiệp vụ | Theo cửa sổ, offset và kỳ nghiệp vụ |

Hợp đồng không nhất thiết bắt buộc cùng engine. Có thể dùng Java Collections/Stream API để mô phỏng hoặc xử lý batch nhỏ; hệ thống phân tán giúp mở rộng năng lực nhưng vẫn cần các quy tắc nghiệp vụ và chất lượng dữ liệu như trên.

### 8.1. Khả năng chạy lại và tính đúng một lần

Nguồn cung cấp **at-least-once delivery** có thể gửi lại thông điệp sau khi consumer lỗi. Nếu sink ghi xong nhưng checkpoint chưa được commit, lô/sự kiện có thể được xử lý lại.

Để kết quả cuối cùng không đổi khi replay, một thiết kế có thể dùng:

1. **Khóa nhận diện ổn định** cho bản ghi hoặc trạng thái nghiệp vụ.
2. **State/checkpoint nhất quán**, lưu phiên bản cuối đã áp dụng theo khóa.
3. **Upsert phiên bản** vào bảng đích hoặc transaction có phạm vi phù hợp với nguồn, state và sink.
4. **Backfill có phiên bản và ranh giới rõ ràng**, cho phép tính lại mà không cộng hai lần.

“Exactly once” phải được kiểm tra **end-to-end**. Engine đảm bảo exactly-once cho trạng thái nội bộ vẫn không tự động khiến mọi hệ thống API ngoài cũng hỗ trợ exactly-once. Nếu sink chỉ hỗ trợ lệnh cộng dồn không idempotent, cần thêm một lớp bảo vệ hoặc thay cách ghi.

## 9. Truy vết nguồn gốc, độ tin cậy và thay đổi hợp đồng

### 9.1. Lineage và metadata tối thiểu

Một kết quả tổng hợp không nên chỉ có `accountId` và `sum`. Tùy yêu cầu lưu trữ, nên có metadata hoặc liên kết truy vết:

- `contractVersion`, `sourceSystem`, `sourceDataset`, `schemaVersion`.
- `sourceEventId` hoặc manifest/offset phạm vi đọc; `paymentId`, `revision` khi phù hợp.
- `jobRunId` / `checkpointId` / `batchId`.
- `eventTimeRange`, `ingestedAt`, `processedAt`, `publishedAt`.
- `outputRevision`, trạng thái kết quả (tạm thời/đã chốt/đã hiệu chỉnh).
- Bằng chứng kiểm định: số đầu vào, số lỗi, số trùng, số điều chỉnh, tổng tiền đối soát.

Không nhất thiết sao chép danh sách mọi `eventId` vào từng dòng tổng hợp vì có thể quá lớn. Thay vào đó, có thể lưu **manifest, partition, offsets, run ID và chỉ mục truy vết** đủ để tái dựng nguồn đã đóng góp.

Đối với dữ liệu cá nhân hoặc tài chính nhạy cảm, cần giới hạn quyền truy cập, thời gian lưu, mức chi tiết trong log và xử lý xóa/ẩn danh phù hợp với chính sách hiện hành. **Khả năng truy vết không đồng nghĩa với việc log toàn bộ payload nhạy cảm**.

### 9.2. Thay đổi hợp đồng: phiên bản và tương thích

| Thay đổi từ producer | Khả năng tương thích | Việc cần làm |
| --- | --- | --- |
| Thêm trường tùy chọn có default rõ ràng | Thường có thể tương thích | Xác nhận parser cũ vẫn hoạt động; cập nhật tài liệu |
| Đổi tên/xóa trường đang bắt buộc | Có thể phá vỡ consumer | Version mới, kế hoạch chuyển đổi hoặc giai đoạn hỗ trợ song song |
| Đổi đơn vị từ VND sang nghìn VND | Thay đổi ngữ nghĩa nguy hiểm dù kiểu không đổi | Bắt buộc sửa hợp đồng, kiểm tra và chuyển đổi có kiểm soát |
| Đổi `eventTime` từ UTC sang giờ địa phương | Nguy cơ lệch cửa sổ | Version/luật timezone và kiểm thử ngày chuyển múi giờ |
| Đổi sự kiện snapshot thành delta | Nguy cơ cộng trùng hoặc thiếu | Phân biệt loại event, cập nhật logic trạng thái và backfill |
| Thêm trạng thái hoàn/hủy | Ảnh hưởng công thức KPI | Phê duyệt định nghĩa mới, bổ sung xử lý và đối soát |

Thay đổi **tên hay kiểu** có thể phát hiện bằng schema registry; thay đổi **ý nghĩa** thường cần người sở hữu nghiệp vụ ký xác nhận. Contract test nên kiểm tra cả trường hợp đúng, sai, trùng, đến muộn, phiên bản không theo thứ tự và nguồn thay đổi bất thường.

### 9.3. Các tín hiệu vận hành cần đo

Định nghĩa “chất lượng tốt” phải được biến thành phép đo. Ví dụ:

| Chỉ số | Mục đích |
| --- | --- |
| Số bản ghi nhận/đọc thành công | Biết phạm vi thực xử lý |
| Tỷ lệ sai schema/trường bắt buộc | Phát hiện producer thay đổi hoặc dữ liệu hỏng |
| Số delivery duplicate và version conflict | Phân biệt retry với lỗi nguồn |
| Source lag, processing lag, output freshness | Phát hiện dữ liệu cũ hoặc backlog |
| Sự kiện muộn/quá muộn, số cửa sổ bị chỉnh sửa | Đánh giá chính sách thời gian |
| Sai lệch đối soát theo kỳ và nguồn | Phát hiện lỗi logic hoặc mất dữ liệu |
| Số lỗi retry, DLQ, backfill đang chờ | Theo dõi nợ xử lý và khôi phục |
| Dung lượng state, checkpoint duration, sink errors | Theo dõi năng lực và độ bền pipeline |

Không đặt ngưỡng cảnh báo kiểu “lag 5 phút là lỗi” nếu nghiệp vụ và độ trễ nguồn chưa thống nhất; ngưỡng phải dựa trên **SLO và đặc điểm thực tế của nguồn**.

## 10. Checklist nghiệm thu hợp đồng

Trước khi công bố kết quả pipeline, hãy xác nhận các câu sau bằng bằng chứng:

| Câu hỏi | Bằng chứng chấp nhận |
| --- | --- |
| Dữ liệu nguồn chuẩn đã được xác nhận theo từng trường chưa? | Bảng authority, chủ dữ liệu và chủ nghiệp vụ phê duyệt |
| Schema, đơn vị, thời gian, khóa, nullability rõ ràng chưa? | Contract version, mẫu hợp lệ/sai và test parser |
| Có phân biệt retry với bản cập nhật chính đáng chưa? | Test trùng `eventId`; nhiều `revision`; xung đột cùng version |
| Join có làm nhân số tiền hoặc gắn sai lịch sử không? | Test cardinality, missing key và as-of join |
| Pipeline phản ứng ra sao khi record lỗi hoặc nguồn gián đoạn? | Quarantine, retry giới hạn, cảnh báo và quy trình khôi phục |
| Kết quả có ổn định khi restart/replay/backfill không? | Test ghi rồi lỗi trước checkpoint; chạy lại cùng snapshot |
| Dữ liệu đến muộn ảnh hưởng output như thế nào? | Test cửa sổ event time, quá muộn và output correction |
| Có thể truy ngược một dòng tổng hợp về nguồn không? | Run ID, offsets/manifest, source ID và contract version |
| KPI có đối soát được với nguồn chuẩn không? | Tổng theo kỳ, số bản ghi hợp lệ, độ lệch và biên bản xử lý |
| Ai giải quyết dữ liệu mâu thuẫn và phê duyệt đổi nghĩa? | Owner và kênh escalation được ghi trong hợp đồng |

Ví dụ các bài kiểm tra cụ thể cho bộ dữ liệu ở mục 4:

~~~text
Input: PAY-01 rev1 = 100000
       PAY-02 rev1 = 200000
       PAY-02 rev1 gửi lại = 200000
       PAY-02 rev2 = 180000
       PAY-03 rev1 = 50000

Expected:
  A, [10:00, 10:01) = 280000 VND
  A, [10:01, 10:02) = 50000 VND
  Sum = 330000 VND

Additional checks:
  - PAY-02 rev2 đến trước rev1 -> vẫn chọn rev2.
  - PAY-02 rev2 cùng version nhưng khác amount -> báo conflict.
  - Sai currency hoặc thiếu paymentId -> quarantine.
  - Replay toàn bộ tập -> kết quả cuối không thay đổi.
  - Join nhân đôi account -> phát hiện, không nhân đôi amount.
~~~

## 11. Tự kiểm tra

**Câu 1.** Order Service ghi giá trị đơn là 500000 VND, Payment Ledger ghi mới thu 300000 VND. Nếu yêu cầu là “tiền đã thu”, pipeline nên dùng nguồn nào và vì sao?

**Gợi ý đáp án:** Theo hợp đồng giả định, Payment Ledger có thẩm quyền với khoản thu đã xác nhận. Giá trị đơn là dữ kiện khác; cần giữ cả hai để giải thích hoặc đối soát, không thay thế một giá trị bằng giá trị còn lại.

**Câu 2.** Một record CDC của PAY-02 đổi số tiền từ 200000 thành 180000. Có nên cộng thêm 180000 vào báo cáo không?

**Gợi ý đáp án:** Không, nếu CDC mô tả **trạng thái thay thế**. Cần rút/điều chỉnh 200000 cũ và áp dụng 180000 mới; chỉ cộng delta khi hợp đồng nói rõ sự kiện là delta.

**Câu 3.** Hai event có cùng `paymentId` nhưng khác `revision` có nhất thiết là trùng cần loại bỏ không?

**Gợi ý đáp án:** Không. Có thể là các phiên bản hợp lệ của cùng khoản thanh toán. Khóa loại trùng theo lần giao (`eventId`) khác với khóa bản ghi nghiệp vụ và phiên bản.

**Câu 4.** Dịch vụ báo cáo cần phân nhóm khách hàng theo trạng thái **tại ngày giao dịch**. Join với bảng customer hiện hành đã đủ chưa?

**Gợi ý đáp án:** Chưa. Cần lịch sử phiên bản hoặc snapshot tại thời điểm hiệu lực phù hợp để thực hiện temporal/as-of join.

**Câu 5.** Batch và streaming đọc cùng một nguồn đã chuẩn hóa nhưng đưa ra tổng khác nhau. Bắt đầu điều tra từ đâu?

**Gợi ý đáp án:** So sánh định nghĩa metric, snapshot/offset phạm vi đọc, phiên bản hợp đồng, khóa dedup, lịch sử revision, event time và chính sách late event, quy tắc join, thời điểm chốt/correction, sau đó đối soát từng cấp với nguồn có thẩm quyền.

---

**Ghi nhớ:** Trước khi chuẩn hóa, lọc, biến đổi, join hay tổng hợp, phải xác định **nguồn có thẩm quyền cho từng dữ kiện, ngữ nghĩa và phiên bản của dữ liệu, cùng trách nhiệm của từng bước**. Một pipeline có thể chạy rất nhanh, phân tán và không phát sinh lỗi kỹ thuật nhưng vẫn tính sai nếu đọc nhầm nguồn, hiểu sai sự kiện hoặc không có hợp đồng để đối soát.
