# ETL và ELT theo vị trí thực hiện phép biến đổi

> **Chương:** Thiết kế luồng  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Phân biệt ETL và ELT theo nơi thực hiện phép biến đổi; chọn cách bố trí chuẩn hóa, lọc, map, join, grouping và aggregate; thiết kế pipeline xử lý batch, streaming, phân tán có kiểm chứng, trạng thái, giới hạn tải và cơ chế phục hồi.

Một hệ thống xử lý thanh toán đọc dữ liệu từ API, file hoặc nhật ký sự kiện. Dữ liệu đầu vào có thể chứa mã sản phẩm thừa khoảng trắng, số tiền dạng chuỗi, bản ghi gửi lặp và giao dịch chưa thanh toán. Đầu ra mong muốn là tổng số tiền đã thanh toán hợp lệ theo từng sản phẩm.

Có hai cách bố trí các công đoạn:

- **ETL (Extract – Transform – Load):** Trích xuất dữ liệu, **biến đổi trước khi nạp** dữ liệu đã xử lý vào hệ thống đích phục vụ.
- **ELT (Extract – Load – Transform):** Trích xuất dữ liệu, **nạp vào vùng raw/landing của hệ thống đích trước**, rồi biến đổi tại hoặc gần hệ thống đích để tạo bảng sạch và bảng kết quả.

Điểm phân biệt chính là **vị trí thực hiện phép biến đổi so với ranh giới nạp dữ liệu**. Cả ETL và ELT có thể chạy theo batch, gần thời gian thực hoặc streaming. Cả hai cũng có thể dùng Java, SQL hay engine phân tán; ngôn ngữ và công cụ tự chúng không quyết định tên kiến trúc.

## 1. Nhìn thấy hai luồng xử lý

~~~mermaid
flowchart TB
    subgraph ETL["ETL: biến đổi trước khi nạp curated"]
        A["Nguồn"] --> B["Extract"]
        B --> C["Transform ở ứng dụng/engine riêng"]
        C --> D["Load bảng curated vào hệ đích"]
    end
    subgraph ELT["ELT: nạp raw rồi biến đổi ở đích"]
        E["Nguồn"] --> F["Extract"]
        F --> G["Load vào raw/landing"]
        G --> H["Transform bằng SQL/engine tại đích"]
        H --> I["Curated / data marts"]
    end
~~~

Trong **ETL**, Java worker, engine tích hợp hoặc hệ thống xử lý phân tán thực hiện phép chuẩn hóa, lọc và tổng hợp trước khi ghi dữ liệu curated vào đích. ETL **vẫn có thể có một vùng staging hoặc bản sao raw riêng** để replay; không có quy định mọi dữ liệu thô đều phải bị xóa trước khi load.

Trong **ELT**, vùng raw/landing được nạp trước và được quản lý tại hệ đích, ví dụ warehouse hoặc lakehouse. Các phép biến đổi nghiệp vụ thực hiện tiếp trong hệ thống đích để tạo các bảng cleaned, fact, dimension, materialized view hoặc aggregate. ELT vẫn có thể kiểm tra transport/schema tối thiểu, mã hóa hoặc che dữ liệu nhạy cảm ngay khi ingest.

**Một bước Load thành công chưa đồng nghĩa dữ liệu sẵn sàng phục vụ.** Với ELT, raw đã nạp xong nhưng SQL transform có thể chưa chạy hoặc chưa đạt kiểm tra chất lượng. Với ETL, job transform có thể đã hoàn tất nhưng bước ghi và publish đích có thể chưa commit.

## 2. Vai trò của từng bước

| Bước | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| Extract | Đọc nguồn, lấy snapshot hoặc offset, ghi nhận metadata | File ngày D; log partition 0 từ offset 100 đến 199 |
| Transform | Chuẩn hóa, kiểm tra, lọc, đổi kiểu, xử lý trùng, join, group và tổng hợp | Chuẩn hóa SP1, chuyển 100.00 thành BigDecimal |
| Load | Ghi vào bảng/vùng đích theo append, replace, merge hoặc upsert | Ghi payments_clean hoặc raw_payments |
| Validate | Đối soát số dòng, lỗi, khóa trùng, tổng tiền | Số dòng raw, accepted, replay, filtered, invalid |
| Publish | Đánh dấu dữ liệu đủ điều kiện được sử dụng | Phiên bản batch D đã chốt, kết quả sẵn sàng |

Trong ETL, công đoạn Transform chính diễn ra **trước khi Load vào bảng dữ liệu sạch tại đích**. Trong ELT, Load đầu tiên nạp raw/landing, sau đó mới Transform tại đích. Dù chọn mô hình nào, cần định nghĩa **trạng thái dữ liệu ở mỗi tầng** và thời điểm xuất bản kết quả.

## 3. Bộ dữ liệu chung để so sánh công bằng

Giả sử một thông điệp biểu diễn một khoản thanh toán. Khóa **paymentId** định danh khoản thanh toán duy nhất; một bản phát lại dùng cùng paymentId. Trong ví dụ không có hoàn tiền, số tiền dương và tất cả cùng đơn vị tiền tệ.

| Dòng | paymentId | productId nguồn | amountText | status | Cách xử lý |
| ---: | --- | --- | --- | --- | --- |
| 1 | P01 | “ SP1 ” | “100.00” | PAID | Hợp lệ sau chuẩn hóa |
| 2 | P02 | “SP1” | “50.00” | PAID | Hợp lệ |
| 3 | P03 | “SP2” | “80.00” | PAID | Hợp lệ |
| 4 | P01 | “ SP1 ” | “100.00” | PAID | Gửi lại dòng 1 |
| 5 | P04 | “SP2” | “40.00” | PENDING | Lọc theo nghiệp vụ |
| 6 | P05 | “SP2” | “not-a-number” | PAID | Lỗi định dạng số tiền |

Sau khi áp dụng cùng một hợp đồng, kết quả kỳ vọng:

| productId | Số payment hợp lệ duy nhất | Tổng tiền |
| --- | ---: | ---: |
| SP1 | 2 | 150.00 |
| SP2 | 1 | 80.00 |
| **Tổng** | **3** | **230.00** |

Đối soát số dòng: **6 dòng đầu vào = 3 hợp lệ duy nhất + 1 gửi lại + 1 lọc hợp lệ + 1 lỗi dữ liệu**. Bản ghi bị lọc vì trạng thái PENDING phải được thống kê riêng với bản ghi sai định dạng.

Quy tắc này chỉ phù hợp khi mỗi paymentId biểu diễn một thanh toán được ghi nhận tối đa một lần và không có sự kiện điều chỉnh. Nếu mô hình thực tế có refund, chargeback, bản cập nhật hoặc nhiều loại tiền, hợp đồng phải giải thích cách cộng/trừ, version, currency và cutoff trước khi triển khai.

## 4. Thiết kế ETL với Java Collections và Stream API

Một pipeline ETL điển hình:

~~~mermaid
flowchart LR
    A["API / File / CDC"] --> B["Java ETL worker"]
    B --> C["Parse + validate"]
    C --> D["Filter + dedup"]
    D --> E["Join + group + reduce"]
    E --> F["Curated sink"]
    C --> G["Invalid/quarantine"]
    F --> H["Quality gate / publish"]
~~~

### 4.1. Ví dụ Java 17 thực hiện Transform trước Load

Chương trình sau minh họa luồng thành công với năm bản ghi đã có kiểu nguồn hợp lệ; dữ liệu lỗi P05 trong bảng phía trên cần được phát hiện và đưa vào vùng quarantine ở lớp đọc/kiểm tra của một pipeline production. Ví dụ tránh giả vờ rằng Stream API tự cung cấp dead-letter queue hoặc khả năng khôi phục.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class EtlPaymentDemo {
    record RawPayment(
        String paymentId, String productId, String amountText,
        String status) {}

    record Payment(
        String paymentId, String productId, BigDecimal amount) {}

    static Optional<Payment> normalize(RawPayment raw) {
        Objects.requireNonNull(raw);
        String id = Objects.requireNonNull(raw.paymentId()).trim();
        String product = Objects.requireNonNull(raw.productId()).trim();
        String status = Objects.requireNonNull(raw.status()).trim();

        if (id.isEmpty() || product.isEmpty()) {
            throw new IllegalArgumentException("Missing key");
        }
        if (!"PAID".equals(status)) {
            return Optional.empty();
        }

        BigDecimal amount = new BigDecimal(
            Objects.requireNonNull(raw.amountText()).trim()
        );
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Non-positive amount");
        }

        return Optional.of(new Payment(id, product, amount));
    }

    static List<Payment> transformBeforeLoad(List<RawPayment> source) {
        Map<String, Payment> unique = source.stream()
            .map(EtlPaymentDemo::normalize)
            .flatMap(Optional::stream)
            .collect(Collectors.toMap(
                Payment::paymentId,
                Function.identity(),
                (first, replay) -> {
                    if (!first.equals(replay)) {
                        throw new IllegalStateException(
                            "Conflicting paymentId: " + first.paymentId()
                        );
                    }
                    return first;
                },
                LinkedHashMap::new
            ));
        return List.copyOf(unique.values());
    }

    public static void main(String[] args) {
        List<RawPayment> raw = List.of(
            new RawPayment("P01", " SP1 ", "100.00", "PAID"),
            new RawPayment("P02", "SP1", "50.00", "PAID"),
            new RawPayment("P03", "SP2", "80.00", "PAID"),
            new RawPayment("P01", " SP1 ", "100.00", "PAID"),
            new RawPayment("P04", "SP2", "40.00", "PENDING")
        );

        // TRANSFORM: chạy tại Java worker trước bước Load.
        List<Payment> curated = transformBeforeLoad(raw);
        Map<String, BigDecimal> totals = curated.stream()
            .collect(Collectors.groupingBy(
                Payment::productId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, Payment::amount, BigDecimal::add
                )
            ));

        // LOAD giả lập; hệ thống thật phải ghi idempotent/transactional.
        System.out.println("Load payments: " + curated.size());
        System.out.println("Load totals: " + totals);
    }
}
~~~

Đầu ra:

~~~text
Load payments: 3
Load totals: {SP1=150.00, SP2=80.00}
~~~

**Điều gì khiến đây là ETL?** Java worker chuẩn hóa, lọc, khử trùng lặp và tổng hợp **trước khi ghi dữ liệu curated vào hệ đích**. Hàm Transform có thể viết bằng vòng lặp Collections, Stream API, thư viện hoặc hệ xử lý phân tán; vị trí thực hiện mới quyết định mô hình.

Các lưu ý quan trọng:

- **map và flatMap:** Biến RawPayment thành Payment, loại trường hợp PENDING theo nghiệp vụ. Phép lọc không tự ghi lý do; ứng dụng thực tế cần phân loại riêng.
- **toMap:** Khử trùng lặp theo paymentId; payload của bản gửi lại phải giống nhau sau chuẩn hóa. Nếu cùng khóa nhưng số tiền khác thì báo conflict, không chọn một bản tùy tiện.
- **groupingBy và reducing:** Cộng BigDecimal theo sản phẩm. Trong xử lý tiền thật phải thống nhất scale, rounding và currency.
- **Quarantine:** Nếu xuất hiện số tiền “not-a-number”, hàm ví dụ ném lỗi; ETL production cần cách ly dòng lỗi kèm nguồn, số dòng, payload an toàn và lý do để không âm thầm mất dữ liệu hợp lệ.
- **Load:** Dòng println chỉ mô phỏng ghi. Sink phải hỗ trợ commit/merge/replace phù hợp để chạy lại batch không nhân đôi kết quả.

Java Stream API xử lý một dòng các phần tử được cấp cho chương trình; **không tự mang lại watermark, checkpoint, backpressure hay exactly-once** như một streaming runtime.

### 4.2. Khi nào ETL đáng cân nhắc?

- **Chỉ cho dữ liệu đã kiểm tra tới hệ đích:** Phù hợp khi schema sink chặt hoặc dữ liệu nhạy cảm phải được ẩn trước khi đi vào kho phân tích.
- **Logic xử lý đặc thù:** Có thư viện Java nghiệp vụ, phép tính hoặc tích hợp API khó/không phù hợp để thực thi trong SQL của warehouse.
- **Đích có ít khả năng tính toán:** Hệ đích chỉ dành cho tra cứu/serving, cần ghi dữ liệu đã xử lý thay vì đẩy raw tới đó.
- **Tách tài nguyên:** Điều khiển tài nguyên tính toán của transform độc lập với truy vấn người dùng.

Các chi phí cần tính gồm CPU/RAM cho transform, việc truyền dữ liệu giữa engine và sink, trạng thái trung gian và khả năng replay khi quy tắc thay đổi. Nếu không giữ raw/snapshot ở đâu đó, ETL có thể phải gọi lại nguồn mỗi lần dựng lại dữ liệu.

## 5. Thiết kế ELT với vùng raw và SQL trong hệ đích

Trong ELT, ingestion đưa bản ghi vào tầng **raw/landing** của warehouse hoặc lakehouse. SQL hoặc một engine thực thi phía đích làm sạch và tính metric sau đó.

~~~mermaid
flowchart LR
    A["API / File / CDC"] --> B["Ingest + metadata"]
    B --> C["Raw/landing"]
    C --> D["Validate + normalize SQL"]
    D --> E["Dedup + join"]
    E --> F["Aggregate / marts"]
    D --> G["Quarantine"]
    F --> H["Quality gate / publish"]
~~~

### 5.1. Bảng raw giữ biểu diễn dữ liệu nguồn

~~~sql
CREATE TABLE raw_payment_events (
    ingestion_seq BIGINT,
    batch_id       VARCHAR(50),
    payment_id     VARCHAR(50),
    product_id     VARCHAR(50),
    amount_text    VARCHAR(50),
    status_text    VARCHAR(30)
);
~~~

Ingestion chèn cả sáu dòng ở phần 3 vào raw. Các trường amount vẫn là chuỗi; dữ liệu gốc được giữ lại có kiểm soát để có thể phân tích nguyên nhân lỗi và biến đổi lại khi đổi quy tắc.

**Ví dụ SQL transform minh họa**, sử dụng hàm TRY_CAST: tùy hệ quản trị, phải thay bằng hàm tương đương như SAFE_CAST hoặc TRY_TO_DECIMAL. Đây không phải SQL di động tuyệt đối giữa mọi engine.

~~~sql
WITH normalized AS (
    SELECT
        TRIM(payment_id)                 AS payment_id,
        TRIM(product_id)                 AS product_id,
        UPPER(TRIM(status_text))         AS status,
        TRY_CAST(TRIM(amount_text)
            AS DECIMAL(18,2))           AS amount,
        ingestion_seq
    FROM raw_payment_events
    WHERE batch_id = :batch_id
),
eligible AS (
    SELECT *
    FROM normalized
    WHERE payment_id IS NOT NULL AND payment_id <> ''
      AND product_id IS NOT NULL AND product_id <> ''
      AND status = 'PAID'
      AND amount > 0
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY payment_id
               ORDER BY ingestion_seq
           ) AS rn
    FROM eligible
)
SELECT
    product_id,
    COUNT(*) AS paid_count,
    SUM(amount) AS paid_total
FROM ranked
WHERE rn = 1
GROUP BY product_id
ORDER BY product_id;
~~~

Với bộ dữ liệu mẫu đã ingest đầy đủ, kết quả truy vấn là **SP1 = 150.00** và **SP2 = 80.00**. Kết quả nghiệp vụ tương đương ETL.

**Phạm vi của ví dụ SQL:** ROW_NUMBER chỉ minh họa cách chọn một lần cho mỗi paymentId. Trước khi publish, pipeline thực tế cần phát hiện xung đột khi hai dòng cùng paymentId nhưng khác productId/amount/status; không dùng tiêu chí “dòng đến trước” để che dữ liệu mâu thuẫn. Dòng lỗi P05 cũng phải được ghi vào **quarantine** với lý do chuyển kiểu thất bại thay vì chỉ bị loại khỏi truy vấn. Cần có bước materialize, kiểm chứng và publish độc lập sau SELECT.

Để chạy lại an toàn, dùng staging table rồi **MERGE/UPSERT theo khóa** hoặc **replace partition/batch nguyên tử**; không INSERT thêm một dòng tổng tiền sau mỗi lần chạy mà không định nghĩa cách xử lý kết quả cũ.

### 5.2. Khi nào ELT đáng cân nhắc?

- **Nhiều cách phân tích cùng một nguồn:** Có thể chạy các phép biến đổi khác nhau từ raw mà không nhất thiết gọi lại API/file nguồn.
- **Engine đích tính toán mạnh:** Warehouse/lakehouse tối ưu scan, filter, join, aggregation và phân tán theo partition.
- **Biến đổi thường thay đổi:** Có raw và version quy tắc để rebuild curated, miễn là retention đủ dài và dữ liệu lịch sử đầy đủ.
- **Nhóm phân tích dùng SQL:** Transform dễ kiểm tra bằng các truy vấn và bảng trung gian đã đặt tên rõ.

Cần chú ý quyền truy cập raw (vì raw chứa cả dữ liệu chưa kiểm tra hoặc nhạy cảm), chi phí lưu trữ, việc các query transform chiếm tài nguyên của người dùng và độ trễ từ **raw-loaded** đến **curated-published**.

## 6. So sánh theo những yếu tố thực sự thay đổi kiến trúc

| Tiêu chí | ETL | ELT |
| --- | --- | --- |
| Vị trí transform | Job/engine trước load curated | Engine tại/gần đích sau raw load |
| Nạp dữ liệu ban đầu | Đưa dữ liệu đã xử lý vào đích; có thể có staging | Đưa raw vào landing trước |
| Khả năng làm lại | Phụ thuộc raw/snapshot được giữ tại nguồn hoặc staging | Có thể rebuild từ raw giữ đủ trong đích |
| Hỗ trợ Java | Thuận lợi để chạy thư viện Java ở transform | Java thường giúp ingest/điều phối; transform có thể bằng SQL |
| Join và aggregation lớn | Cấp tài nguyên bên ngoài, có thể tốn mạng/shuffle | Tận dụng engine/optimizer và dữ liệu tại đích |
| Chặn dữ liệu nhạy cảm trước kho | Thuận lợi khi transform trước load | Cần bảo vệ landing hoặc redaction tiền ingest |
| Rủi ro chính | Worker transform nghẽn, load dở dang | Raw bị lạm dụng, transform chậm, tranh compute |
| Chi phí | Compute ngoài, mạng, staging và load | Raw storage, compute tại target, bảng trung gian |
| Khả năng batch/streaming | Cả hai | Cả hai nếu engine phù hợp |
| Tính đúng của kết quả | Hợp đồng, dedup, cutoff và sink quyết định | Cũng do các điều kiện này quyết định |

Không có quy tắc **ETL luôn nhanh hoặc ELT luôn rẻ**. Nếu nguồn có 100 triệu dòng nhưng chỉ cần 1% dữ liệu, lọc sớm có thể giảm tải mạng/warehouse. Nếu cần nhiều phân tích khác nhau từ 100% dữ liệu, lưu raw rồi dùng engine đích có thể hiệu quả hơn. Quyết định phải dựa trên số liệu đo tải thực.

## 7. Chọn vị trí cho từng phép toán, không nhất thiết cho toàn bộ pipeline

Một hệ thống có thể kết hợp xử lý trước và sau load:

| Phép toán | Thực hiện sớm, trước raw load, khi… | Thực hiện sau raw load, khi… |
| --- | --- | --- |
| Parse transport | Cần giải mã/kiểm soát schema và lỗi trước khi ingest | Muốn giữ payload nguồn để phân tích lỗi |
| Redaction | Dữ liệu nhạy cảm không được đi vào raw | Raw là vùng được bảo vệ và lưu giữ có phép |
| Lọc | Bản ghi không cần thiết hoặc không được phép chuyển | Muốn giữ lịch sử để chạy báo cáo khác |
| Dedup | Cần hạn chế lưu trùng hoặc sink không chấp nhận trùng | Engine đích có khóa/state để dedup và replay |
| Join | Cần API hoặc thư viện nghiệp vụ ngoài | Dimension đã có tại warehouse, hỗ trợ join tốt |
| Aggregate | Target chỉ muốn kết quả nhỏ gọn | Target tối ưu GROUP BY, shuffle và phục vụ nhiều metric |
| Event-time window | Có streaming processor phía trước | Target có stream query/materialized view tương thích |
| Kiểm tra chất lượng | Cần từ chối dữ liệu trước khi vào sink | Muốn tách raw và curated, lưu lỗi để sửa lại |

Ví dụ một kiến trúc lai:

~~~mermaid
flowchart LR
    A["Sự kiện nguồn"] --> B["Ingest: schema + redaction"]
    B --> C["Raw được bảo vệ"]
    C --> D["SQL normalize, dedup"]
    D --> E["Join + aggregate"]
    E --> F["Curated tables"]
    D --> G["Quarantine"]
    E --> H["Validate / publish"]
    H --> F
~~~

Phần redaction chạy trước raw, còn phần grouping/aggregate chạy trong engine đích. Cách gọi tên quan trọng ít hơn **việc chỉ rõ nơi xử lý từng công đoạn**, vì nơi ấy quyết định quyền truy cập, băng thông, CPU, trạng thái và khả năng phục hồi.

## 8. Hợp đồng dữ liệu chung của ETL và ELT

| Thành phần hợp đồng | Câu hỏi cần trả lời |
| --- | --- |
| Nguồn và snapshot | File, batchId, offset, transaction sequence nào thuộc lần xử lý? |
| Schema | Tên trường, kiểu, version, đơn vị và chính sách field thiếu ra sao? |
| Chuẩn hóa | Có trim/case-fold mã sản phẩm? Số tiền parse và làm tròn thế nào? |
| Khóa | paymentId hay orderId dùng khử trùng lặp? |
| Lọc | PENDING, FAILED, REFUNDED được xử lý theo quy tắc nào? |
| Join | Khi dimension thay đổi có dùng giá trị hiện tại hay tại event time? |
| Aggregation | Theo khóa/cửa sổ nào; số tiền một loại currency hay nhiều loại? |
| Thời gian | Event time, processing time, timezone, cutoff, allowed lateness? |
| Xuất bản | Khi nào kết quả provisional, final, có hỗ trợ correction? |
| Replay | Chạy lại có nhân đôi hiệu lực tại sink không? |
| Quan sát | Số lỗi/trùng/filtered, độ trễ, sai khác đối soát và trạng thái publish? |

**Ví dụ semantic drift:** Nguồn thêm trạng thái PARTIALLY_REFUNDED nhưng schema vẫn là chuỗi. Code cũ có thể chạy không lỗi, song báo cáo doanh thu không còn đúng. Cần version hóa quy tắc nghiệp vụ, không chỉ schema kỹ thuật.

**Ví dụ reference drift:** Sản phẩm chuyển danh mục lúc 10:00. Giao dịch 09:00 join với danh mục hiện tại lúc 11:00 có thể đổi nhóm báo cáo. Hợp đồng phải nói **join theo hiện tại** hay **temporal/as-of join theo thời điểm phát sinh**. Điều này đúng cho cả ETL và ELT.

## 9. Batch: chốt một tập dữ liệu hữu hạn

Với xử lý batch, thiết kế tối thiểu cần:

1. **Chốt input:** Ghi snapshot, checksum hoặc phạm vi offset, phiên bản dữ liệu tham chiếu và thời gian cutoff.
2. **Phân loại:** Tách accepted, filtered, duplicate, invalid, conflict theo quy tắc không chồng nhau.
3. **Transform:** Chạy chuẩn hóa → lọc → khử trùng lặp → join → grouping → tổng hợp.
4. **Validate:** Đối soát số dòng và tổng tiền, kiểm tra null, khóa lạ, số lượng nhóm.
5. **Load/Publish:** Ghi staging rồi commit/replace một batch theo khóa; không để người dùng đọc bản công bố dở dang.
6. **Replay:** Cùng input và ruleVersion phải cho cùng kết quả; không cộng thêm lần hai.

Trong **batch ETL**, các bước Transform và phần lớn kiểm tra nằm ở job bên ngoài trước load curated. Trong **batch ELT**, trước tiên load raw vào môi trường đích rồi dùng SQL/engine tại đích cho Transform và tạo bảng curated.

Nếu một job ghi được 90% đầu ra rồi lỗi, status của batch phải là chưa hoàn tất; lần chạy sau cần có cơ chế thay thế hoặc hoàn tất **idempotent**. Chạy lại một câu lệnh INSERT tổng tiền vô điều kiện có thể làm số tiền báo cáo tăng sai.

## 10. Streaming: ETL/ELT vẫn phải xử lý trạng thái, thời gian và lỗi

Một luồng liên tục có thể dùng ETL hay ELT:

- **Streaming ETL:** Event → streaming processor làm sạch, join, window, state → sink curated.
- **Streaming ELT:** Event → append raw → engine đích thực hiện stream transform/materialized view → curated.
- **Lai:** Kiểm tra/redaction trước raw, giữ raw rồi transform nhiều luồng metric khác nhau tại hoặc ngoài đích.

### 10.1. Event time và cửa sổ

Khoản thanh toán phát sinh **09:04:50** nhưng tới pipeline **09:06:10**. Nếu báo cáo theo **cửa sổ event time 5 phút**, khoản này thuộc **[09:00, 09:05)**, không thuộc cửa sổ của giờ ingest.

Các khái niệm cần thiết:

- **Event time:** Thời điểm nghiệp vụ phát sinh, dùng gắn nhãn cửa sổ theo hợp đồng.
- **Processing time:** Lúc worker thực tế xử lý; chịu ảnh hưởng của mạng, queue và tải.
- **Watermark:** Tín hiệu tiến độ event time của luồng, dùng kích hoạt/chốt cửa sổ theo chính sách; không chứng minh nguồn đã gửi đủ mọi event.
- **Allowed lateness:** Độ trễ sự kiện còn được chấp nhận; quyết định có cập nhật kết quả tạm, phát correction hay loại khỏi cửa sổ đã chốt.
- **State TTL:** Thời gian giữ trạng thái để dedup, join và cập nhật window; đặt quá ngắn có thể gây sai khi replay/late event.

Với ETL, streaming processor trước sink quản lý state/window. Với ELT, hệ đích cần engine hỗ trợ semantics tương đương. Cả hai phải công bố rõ **kết quả tạm** và **kết quả chốt**.

### 10.2. Phân tán và khử trùng lặp

- **Dedup theo paymentId:** Các bản cùng khóa phải được so sánh nhất quán, có thể qua partition theo paymentId hoặc state store phù hợp.
- **Aggregate theo productId:** Sau dedup có thể cần bước repartition/shuffle theo khóa sản phẩm.
- **Join thời gian:** Sử dụng phiên bản dimension tại event time nếu nghiệp vụ yêu cầu, tránh join nhầm bảng hiện tại.
- **Partial aggregation:** Gộp tổng/đếm từ các partition khi phép toán và chính sách precision cho phép; không mặc định mọi phép biến đổi đều giao hoán/kết hợp.
- **Rebalance/restart:** State, vị trí đọc và đầu ra cần khôi phục nhất quán để không mất/nhân đôi dữ liệu.

### 10.3. Backpressure và lag

Nếu đầu vào đạt 20.000 sự kiện/giây nhưng sink xử lý được 5.000, lượng chờ sẽ tăng nếu không điều tiết. **Backpressure** giúp khâu trước giảm nhịp hoặc tạm dừng khi khâu sau quá tải. Nó bảo vệ bộ nhớ, nhưng có thể tăng độ trễ đầu ra.

| Cách bố trí | Điểm nghẽn điển hình | Chỉ số cần theo dõi |
| --- | --- | --- |
| ETL streaming | CPU Java transform, API enrichment, sink | Queue depth, transform latency, sink throughput |
| ELT streaming | Raw ingest, query/materialization trong đích | Raw-to-curated lag, compute contention, checkpoint |
| ETL batch | Parse/join lớn, RAM, mạng load | Peak memory, throughput, batch runtime |
| ELT batch | Scan, shuffle, warehouse compute | Query latency, bytes scanned, spill, storage cost |

Đo **ingest lag** và **transform/publish lag** riêng. Raw load hoàn tất không chứng minh dashboard có dữ liệu mới.

## 11. Thiết kế phục hồi tại đúng ranh giới commit

| Sự cố | Ứng xử ETL | Ứng xử ELT |
| --- | --- | --- |
| Bản ghi sai định dạng | Quarantine trước load curated | Raw có thể được giữ; quarantine khi transform |
| Nguồn tạm thời lỗi | Retry với offset/cursor an toàn | Retry ingest có idempotent key |
| Worker/query lỗi giữa batch | Rebuild từ snapshot, không công bố bản dở | Rerun transform từ raw cùng snapshot |
| Sink dừng sau khi ghi một phần | Staging + atomic publish / upsert | Merge, transaction hoặc replace partition |
| Sự kiện được gửi lại | Dedup và idempotent write | Dedup khi dựng curated và idempotent write |
| Thay đổi quy tắc | Chạy lại từ nguồn hoặc staging retained | Rebuild curated từ raw retained |
| Join thiếu tham chiếu | Xử lý lỗi hoặc chờ bổ sung dữ liệu | Lưu raw, xử lý lại khi dimension hợp lệ |

**Lưu ý về exactly-once:** Bật checkpoint ở một worker không tự bảo đảm đầu ra chỉ có hiệu lực một lần. Nếu hệ thống đã cộng tổng rồi crash trước khi xác nhận offset, khi replay có thể cộng lại. Cần phối hợp nguồn, state, sink và khóa idempotent/transaction để bảo đảm theo phạm vi đã tuyên bố.

Quy tắc triển khai hữu ích:

1. Ghi nhận tiến độ đọc và version transform.
2. Phân biệt lỗi dữ liệu không thể tự sửa với lỗi tạm thời có thể retry.
3. Ghi sink bằng upsert/merge theo khóa hoặc thay kết quả batch atomically.
4. Đối soát sau replay; không xem mã thoát 0 của job là bằng chứng đủ.
5. Có cách rebuild từ nguồn, raw/snapshot hoặc changelog phù hợp retention.

## 12. Khung lựa chọn kiến trúc

| Điều kiện nổi bật | Hướng đáng thử | Bằng chứng cần thu thập |
| --- | --- | --- |
| Cấm đưa dữ liệu nhạy cảm vào landing | Tiền xử lý/redaction trước raw load | Kiểm tra dữ liệu thực sự ghi vào raw |
| Nhiều nhóm cần biến đổi lại dữ liệu | ELT với raw retained | Retention, lineage, quyền truy cập và thời gian rebuild |
| Target có compute SQL mạnh | ELT cho join/aggregate | Benchmark query ở tải đại diện |
| Java có logic nghiệp vụ đặc thù | ETL hoặc kiến trúc lai | Tính đúng và khả năng chạy lại theo ruleVersion |
| Target chỉ hỗ trợ schema curated | ETL | Kiểm tra validate trước load |
| Event không ngừng đến | ETL streaming, ELT streaming hoặc lai | State, watermark, checkpoint, sink và backpressure |
| BI cạnh tranh tài nguyên với transform | ETL ngoài hoặc tách compute cho ELT | Latency và chi phí ở giờ cao điểm |
| Cần số liệu kế toán exact | Cả hai, nếu hợp đồng đáp ứng | Dedup, chính sách hoàn tiền, cutoff và đối soát |

**Tình huống A — Hệ đích phục vụ nghiệp vụ:** Đích nhận đúng schema sạch, ít compute. Java ETL làm normalize, validate, mask trước khi load là lựa chọn dễ hiểu.

**Tình huống B — Kho phân tích tập trung:** Nhiều bộ phận dùng một nguồn sự kiện cho nhiều phép join khác nhau. ELT với raw có phân quyền, cleaned và data marts giúp phát triển nhiều logic từ cùng dữ liệu.

**Tình huống C — Cảnh báo tức thời và báo cáo chốt:** Streaming ETL tính metric nhanh và xuất kết quả tạm. Dữ liệu raw đồng thời được nạp vào lakehouse để chạy đối soát ELT. Đây là thiết kế lai; cần công bố rõ khác biệt giữa provisional và final.

## 13. Bộ kiểm chứng độc lập với việc chọn ETL hay ELT

Cùng một tập đầu vào phải được dùng để so kết quả hai hướng xử lý:

| Phép thử | Input | Kết quả mong đợi |
| --- | --- | --- |
| Chuẩn hóa | Mã sản phẩm có khoảng trắng | Mã SP1 |
| Parse | Số tiền “100.00” | Decimal/BigDecimal có giá trị 100.00 |
| Lọc nghiệp vụ | P04 trạng thái PENDING | Được đếm vào filtered, không vào paid total |
| Dữ liệu hỏng | P05 có số tiền “not-a-number” | Có lỗi/cách ly, không vào aggregate |
| Khử trùng lặp | P01 xuất hiện hai lần giống nhau | Chỉ một khoản P01 |
| Xung đột | P01 xuất hiện với số tiền khác | Báo conflict, không chọn tùy ý |
| Tổng hợp | P01, P02, P03 | SP1=150.00, SP2=80.00 |
| Chạy lại batch | Cùng snapshot chạy hai lần | Không nhân đôi số tiền |
| Sự kiện đến muộn | 09:04 phát sinh, 09:06 nhận | Đúng window theo event time |
| Crash/retry | Ghi sink trước khi xác nhận offset | Kết quả cuối không lặp |
| Phân tán | Một worker và nhiều worker | Kết quả tương đương theo cùng hợp đồng |

Bất biến đếm dòng cần được định nghĩa với **các nhóm không chồng nhau**:

\[
N_{\mathrm{raw}} =
N_{\mathrm{accepted\ unique}} +
N_{\mathrm{replay}} +
N_{\mathrm{filtered}} +
N_{\mathrm{invalid}}
\]

Trong ví dụ: **6 = 3 + 1 + 1 + 1**. Nếu xuất hiện conflict, phải bổ sung nhóm conflict và xác định thứ tự ưu tiên phân loại để một dòng không bị đếm nhiều lần.

Đối soát số tiền theo cùng đơn vị:

\[
\sum_{\mathrm{product}} \mathrm{paidTotal(product)}
=
\sum_{\mathrm{unique\ valid\ PAID\ payment}} \mathrm{amount}
\]

Tổng theo nhóm chỉ có thể được so sánh trực tiếp khi dùng cùng currency, chính sách hoàn tiền, dữ liệu tham chiếu và cutoff. Nếu có nhiều currency, nhóm theo currency hoặc quy đổi bằng tỷ giá/thời điểm đã được hợp đồng hóa.

## 14. Bài thực hành từ đơn giản đến có phục hồi

### Bài 1 — Vẽ và giải thích vị trí Transform

Vẽ một luồng Java ETL tạo curated trước khi nạp vào database, và một luồng ELT nạp raw rồi tính bằng SQL. Chỉ rõ nơi dữ liệu lỗi được ghi, nơi kiểm tra chất lượng chạy và khi nào dữ liệu được publish.

**Đạt khi:** Có thể nhận diện ETL/ELT bằng vị trí phép biến đổi, không suy đoán từ công cụ.

### Bài 2 — Hoàn thiện Java ETL

Thêm P05 vào tập đầu vào và sửa code để một bản ghi invalid không làm mất các bản hợp lệ. Thiết kế kết quả có các nhóm accepted, filtered, invalid, duplicates và conflicts; lưu thông tin lỗi, sau đó tính totals.

**Đạt khi:** Đối soát đúng sáu dòng, SP1=150.00, SP2=80.00; bản xung đột không bị bỏ qua.

### Bài 3 — Hoàn thiện ELT SQL

Nạp đủ sáu dòng vào raw. Viết truy vấn hoặc job phân loại invalid/filtered và kiểm tra trùng xung đột trước khi tính totals. Materialize bằng MERGE hoặc replace batch và chạy lại hai lần.

**Đạt khi:** Kết quả hai lần chạy không tăng sai, bảng lỗi giữ P05 và hai cách tính ETL/ELT khớp nhau.

### Bài 4 — Join, event time và sửa kết quả

Thêm dimension sản phẩm có thời gian hiệu lực. Cho một payment eventTime 09:04 đến sau 09:06 và đổi dimension sau 09:05. Yêu cầu tổng theo cửa sổ event time năm phút và danh mục có hiệu lực tại lúc thanh toán.

**Đạt khi:** Trả lời được cần temporal join nào, cửa sổ nào, allowed lateness bao lâu và cơ chế correction nào khi dữ liệu đến muộn.

### Bài 5 — Tải cao và lỗi

Mô phỏng sink chậm, input tăng mạnh, worker dừng sau khi ghi một phần. Thiết kế backpressure, checkpoint/replay và idempotent sink; so kết quả cuối với batch chuẩn.

**Đạt khi:** Không mất hoặc đếm lặp sự kiện hợp lệ sau retry, có đo lag, state size, lỗi và kết quả đối soát.

## 15. Checklist trước khi vận hành

- [ ] Đã xác định rõ đâu là nguồn, staging/raw, cleaned, curated và serving.
- [ ] Đã chỉ rõ mỗi phép Transform chạy **trước hay sau raw/curated load**, do engine nào chịu trách nhiệm.
- [ ] Có khóa, schema, ruleVersion, đơn vị, chính sách lỗi, lọc và trùng.
- [ ] Có chính sách join theo thời gian, window, watermark/allowed lateness nếu xử lý luồng sự kiện.
- [ ] Có cơ chế giữ hoặc xóa raw theo phân quyền, retention và yêu cầu dữ liệu nhạy cảm.
- [ ] Có đầu ra quarantine và báo cáo phân loại bản ghi lỗi.
- [ ] Có commit/publish rõ ràng, retry/replay không nhân đôi kết quả.
- [ ] Đo riêng ingest lag, transform lag, publish lag, CPU, RAM, shuffle và chi phí lưu trữ.
- [ ] Có bộ fixture expected output và đối soát được trên cả ETL lẫn ELT.
- [ ] Có phép thử lỗi sink, sự kiện đến muộn, dữ liệu trùng và thay đổi tải.
- [ ] Các bảng công bố có metadata batch/cutoff và trạng thái provisional/final theo hợp đồng.

**Kết luận:** ETL và ELT khác nhau chủ yếu ở **nơi và thời điểm thực hiện biến đổi so với bước nạp dữ liệu**. Khi thiết kế DATA_PROCESSING, đặt chuẩn hóa, lọc, biến đổi, join, grouping và aggregation ở nơi phù hợp với quyền dữ liệu, tài nguyên và yêu cầu truy vấn. Dù dùng Java Collections/Stream API, batch, streaming hay xử lý phân tán, chất lượng kết quả vẫn phụ thuộc vào hợp đồng dữ liệu, dedup, state, window, backpressure, phục hồi và kiểm chứng.
