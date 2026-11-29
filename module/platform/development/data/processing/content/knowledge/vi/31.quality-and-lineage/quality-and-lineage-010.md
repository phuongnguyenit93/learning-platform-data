# Giới hạn lưu dấu vết để tránh lộ dữ liệu hoặc tăng chi phí quá mức

Một pipeline xử lý dữ liệu cần trả lời được: dữ liệu đầu ra đến từ nguồn nào, đi qua bước biến đổi nào, phiên bản quy tắc nào đã chạy và chất lượng đầu ra ra sao. Tuy nhiên, nếu lưu toàn bộ bản ghi đầu vào, đầu ra, tham số truy vấn hoặc nội dung lỗi ở mỗi bước, chính hệ thống truy vết có thể trở thành nơi rò rỉ dữ liệu và phát sinh chi phí lưu trữ lớn hơn cả pipeline.

Trong module **DATA_PROCESSING**, việc chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections hoặc Stream API có thể diễn ra theo batch, streaming hoặc trên nhiều tiến trình phân tán. Các bước này cần **đủ bằng chứng để kiểm chứng kết quả**, đồng thời phải giới hạn **độ chi tiết, số lượng, thời gian lưu và người có quyền xem** dấu vết.

## 1. Xác định đúng loại dấu vết cần lưu

Các loại thông tin dưới đây phục vụ mục đích khác nhau. Trộn chúng thành một nhật ký chứa mọi thứ sẽ làm mất khả năng kiểm soát dữ liệu.

| Loại thông tin | Câu hỏi cần trả lời | Ví dụ nên giữ | Điều không cần giữ mặc định |
|---|---|---|---|
| **Data lineage** (nguồn gốc và đường đi dữ liệu) | Tập dữ liệu nào được tạo từ tập nào, bởi bước và phiên bản nào? | `orders_raw → validate:v3 → orders_valid`, mã lần chạy, thời điểm | Toàn bộ dòng đơn hàng trước/sau biến đổi |
| **Chỉ số chất lượng** | Bao nhiêu dòng được nhận, loại, trùng hoặc thiếu trường bắt buộc? | `read=10_000`, `rejected=130`, số lỗi theo mã quy tắc | Giá trị email hoặc mã khách hàng bị từ chối |
| **Log vận hành** | Bước chạy thành công hay lỗi? | `stage=validate`, `status=FAILED`, `error_code=SCHEMA_MISMATCH` | `exception.getMessage()` chưa kiểm duyệt, stack trace chứa tham số nhạy cảm |
| **Trace hiệu năng** | Độ trễ nằm ở bước nào? | Thời lượng stage, mã trace ngẫu nhiên, loại thao tác | Request/response body, query có giá trị đầu vào |
| **Audit bảo mật** | Ai đã thay đổi chính sách hoặc truy cập dữ liệu hạn chế? | Chủ thể được xác thực, hành động, kết quả, thời điểm | Mật khẩu, token, nội dung dữ liệu được đọc |

**Data lineage là quan hệ giữa các tập dữ liệu và phép biến đổi**, không đồng nghĩa với việc chụp lại từng bản ghi. Với đa số pipeline, ghi nhận ở cấp **dataset, job, batch hoặc cửa sổ thời gian** đã đủ để lần ra nơi phát sinh lỗi.

Ví dụ, sau một bước `join` giữa đơn hàng và bảng danh mục sản phẩm, ta có thể ghi nguồn, đích, phiên bản phép join, số dòng đầu vào/đầu ra, số dòng không ghép được và mã lần chạy. Từ đó phát hiện sai lệch số lượng mà không lưu từng đơn hàng hay mã khách hàng trong log.

## 2. Vì sao lưu dấu vết quá mức tạo rủi ro?

### 2.1. Rủi ro lộ dữ liệu

Đầu vào của pipeline có thể chứa thông tin định danh cá nhân, dữ liệu tài chính, khóa API, bí mật nghiệp vụ hoặc dữ liệu theo từng khách thuê (tenant). Những trường này dễ lọt vào dấu vết qua các đường tưởng như vô hại:

- `logger.debug("order={}", order)` gọi `toString()` của đối tượng có email, địa chỉ hoặc mã khách hàng.
- Ghi bản ghi bị loại để “tiện debug”, hoặc lưu cả payload vào dead-letter queue mà không có chính sách riêng.
- Gắn mã khách hàng, địa chỉ email hay nội dung SQL vào `trace_id`, `span_attribute` hoặc nhãn metric.
- Lưu `Throwable.getMessage()` trực tiếp; thông báo lỗi từ thư viện có thể chứa URL, chuỗi kết nối, câu truy vấn hoặc giá trị tham số.
- Chuyển log sang hệ thống giám sát bên ngoài, nơi chính sách truy cập và vị trí lưu trữ khác với kho dữ liệu gốc.

Mã băm không muối của email hoặc số điện thoại thường có thể bị dò bằng từ điển. Ngay cả định danh tạo bằng HMAC có khóa bí mật cũng vẫn có thể là **dữ liệu cá nhân đã được giả danh hóa** nếu còn khả năng liên kết ngược; chỉ dùng khi có nhu cầu rõ ràng, quản lý khóa và quyền truy cập tương ứng.

### 2.2. Rủi ro chi phí và hiệu năng

Chi phí dấu vết không chỉ là dung lượng file. Nó bao gồm ghi vào hàng đợi, truyền mạng, nén, đánh chỉ mục, bản sao dự phòng, truy vấn, xuất dữ liệu và vận hành. Trong streaming, một bản ghi tạo nhiều log tại các bước `filter`, `map`, `join` và `aggregate` còn có thể gây **backpressure** hoặc kéo dài thời gian xử lý.

Các trường tự do hoặc có **cardinality cao** (ví dụ một nhãn metric cho từng `customerId` hay `runId`) đặc biệt tốn kém khi hệ thống quan sát phải lưu chỉ mục cho từng tổ hợp nhãn.

## 3. Thiết kế dấu vết tối thiểu theo mục đích

Hãy bắt đầu từ câu hỏi nghiệp vụ cần kiểm chứng, rồi định nghĩa tập trường được phép ghi. Không nên bắt đầu từ việc serialize toàn bộ object và xóa bớt trường ở cuối.

Một sự kiện lineage cấp stage có thể có schema như sau:

```text
occurred_at        : 2026-11-29T03:00:00Z
run_id             : <UUID ngẫu nhiên, không chứa thông tin nghiệp vụ>
pipeline           : order_daily
stage              : validate_orders
source_dataset     : orders_raw
target_dataset     : orders_valid
transform_version  : v3
input_rows         : 10000
output_rows        : 9870
rejected_rows      : 130
outcome            : SUCCEEDED
```

Với một pipeline phân tán, `run_id` và mã stage ổn định giúp liên kết sự kiện từ nhiều tiến trình. Nếu cần xử lý gửi lặp, bổ sung `event_id` duy nhất và khóa khử trùng lặp ở bên nhận. Với streaming liên tục, thay `run_id` theo job bằng `window_start`, `window_end` và định danh checkpoint/window thích hợp.

| Trường/thông tin | Chính sách mặc định | Lý do |
|---|---|---|
| Tên pipeline, stage, phiên bản quy tắc | Cho phép theo danh mục cố định (allowlist) | Phục vụ giải thích biến đổi, kiểm soát cardinality |
| Mã dataset | Dùng bí danh hoặc mã nội bộ đã duyệt | Tên dataset tự do đôi khi chứa tên tenant hoặc dữ liệu nhạy cảm |
| `run_id`, `event_id` | UUID sinh độc lập với dữ liệu gốc | Cho phép nối các sự kiện và khử trùng lặp |
| Số dòng, số lỗi theo mã quy tắc, độ trễ tổng hợp | Cho phép với giới hạn chiều phân nhóm | Đo chất lượng và hiệu năng mà không lộ bản ghi |
| `customerId`, email, số điện thoại, địa chỉ, payload | Không ghi mặc định | Là dữ liệu cá nhân/nghiệp vụ ngoài mục đích truy vết |
| Giá trị trước/sau `map`, dòng trượt `join`, các bản ghi bị loại | Không ghi mặc định | Có thể tái tạo dữ liệu gốc và tăng khối lượng theo số dòng |
| Nội dung exception, SQL bind parameters, token | Chỉ ghi mã lỗi hoặc mẫu thông báo đã kiểm duyệt | Chuỗi tự do rất khó bảo đảm sạch dữ liệu |

**Nguyên tắc quan trọng:** dữ liệu đi qua pipeline có thể chứa thông tin nhạy cảm, nhưng đối tượng sự kiện gửi tới hệ thống lưu dấu vết chỉ chứa trường đã được định nghĩa trước. Phải lọc và phân loại thông tin **trước khi serialize, log hoặc gửi qua mạng**.

### Chọn mức chi tiết theo tình huống

| Mức | Trường hợp sử dụng | Cách giới hạn |
|---|---|---|
| Cấp job/dataset | Lineage cốt lõi, đối soát batch, truy nguyên tác động | Ghi đầy đủ quan hệ nguồn → đích và kết quả theo lần chạy |
| Cấp stage/cửa sổ | Phân tích chất lượng, tỉ lệ reject, watermark/late event | Một sự kiện tổng hợp mỗi stage hoặc mỗi cửa sổ cố định |
| Cấp trace hiệu năng | Tìm điểm nghẽn, độ trễ bất thường | Lấy mẫu, trường cố định, TTL ngắn, giới hạn kích thước |
| Cấp bản ghi | Điều tra sự cố được phê duyệt | Tạm thời, phạm vi hẹp, che dữ liệu, phân quyền riêng và tự hết hạn |

Trong nhiều bài toán, cấp bản ghi không cần thiết. Nếu một cuộc điều tra thật sự yêu cầu biết **bản ghi nào** thất bại, có thể lưu một tham chiếu đến kho dữ liệu được bảo vệ riêng, với quyền truy cập và thời hạn rõ ràng. Không biến tham chiếu đó thành email, số giấy tờ hay dữ liệu gốc nằm công khai trong log.

## 4. Chiến lược giảm dấu vết mà vẫn đủ kiểm chứng

### 4.1. Ghi một bản tổng hợp thay vì một log trên từng dòng

Với batch `10_000` dòng, thay vì ghi `10_000` sự kiện kiểu “đã kiểm tra dòng X”, hãy xuất một sự kiện stage: tổng số đọc, số hợp lệ, số loại, phiên bản quy tắc. Với streaming, dùng bộ đếm theo **cửa sổ thời gian** hoặc checkpoint; giới hạn số nhóm theo bộ mã lỗi đã quy định trước.

Ví dụ, nếu có 130 dòng không đạt quy tắc, bản thống kê chỉ cần:

```json
{
  "stage": "validate_orders",
  "input_rows": 10000,
  "output_rows": 9870,
  "rejected_by_rule": {
    "MISSING_REQUIRED_FIELD": 80,
    "NEGATIVE_AMOUNT": 50
  }
}
```

Không thêm `rejected_examples` chứa dữ liệu thực. Nếu cần thông tin phục vụ làm sạch dữ liệu, tạo tập dữ liệu lỗi chuyên biệt có quy tắc bảo vệ, vòng đời và quyền truy cập tương xứng với dữ liệu nguồn.

### 4.2. Lấy mẫu đúng loại thông tin

Lấy mẫu thích hợp cho **trace hiệu năng chi tiết hoặc log chẩn đoán không bắt buộc**, chẳng hạn lấy 5% số lần chạy thành công để đo độ trễ từng stage. Nhưng **không** lấy mẫu ngẫu nhiên các quan hệ lineage cốt lõi nếu mục tiêu là khôi phục đầy đủ đường đi dữ liệu hoặc đối soát từng job.

Nên tách hai luồng:

1. **Luồng bắt buộc:** lineage nguồn → đích, trạng thái job/checkpoint, số đếm cần đối soát và audit theo chính sách. Bảo đảm gửi đáng tin cậy, phát hiện mất sự kiện và khử trùng lặp.
2. **Luồng chẩn đoán:** trace, log chi tiết và phép đo hiệu năng. Có ngân sách dung lượng, tỉ lệ lấy mẫu, TTL ngắn và cơ chế giảm tải.

Có thể tăng tần suất thu thập khi stage lỗi hoặc độ trễ vượt ngưỡng, nhưng mọi nhánh đều phải tuân theo allowlist trường; **không bao giờ tự mở chế độ ghi payload** chỉ vì hệ thống báo lỗi. Thống kê tỉ lệ lỗi phải dựa trên bộ đếm đầy đủ, không suy từ một mẫu trace có thiên lệch.

### 4.3. Khống chế kích thước, số lượng và cardinality

Thiết lập đồng thời các giới hạn vận hành: số byte tối đa mỗi sự kiện, số sự kiện chẩn đoán mỗi giây, số stage hoặc mã lỗi hợp lệ, số nhóm metric và tổng lưu lượng mỗi ngày. Với lỗi bùng phát, gom thành `FAILED_VALIDATION: 15_240 occurrences / 5 min` thay vì xuất liên tục cùng một thông báo.

Nếu ngân sách chẩn đoán cạn, giảm trace hoặc ghi sự kiện tổng hợp có cờ `diagnostic_dropped`. **Sự kiện bắt buộc** phải theo đường ghi bền vững hoặc báo tình trạng thiếu bằng chứng rõ ràng; không âm thầm đánh dấu pipeline “đã được truy vết đầy đủ” khi lineage hoặc audit bị mất.

## 5. Ví dụ Java: giữ thống kê xử lý, không ghi đối tượng nghiệp vụ

Đoạn mã dưới đây dùng **Java 17+**. Đầu vào chứa `customerId`, nhưng sự kiện được ghi chỉ gồm các enum định danh stage/dataset, mã lần chạy, thời điểm và số đếm. Các enum làm nhiệm vụ allowlist, hạn chế trường tự do.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class SafeLineageExample {
    private SafeLineageExample() {}

    enum Dataset { ORDERS_RAW, ORDERS_VALID }
    enum Stage { VALIDATE_ORDERS }
    enum RuleVersion { V3 }
    enum Outcome { SUCCEEDED }

    // customerId chỉ phục vụ xử lý nghiệp vụ; không đưa vào dấu vết.
    record Order(String customerId, BigDecimal amount) {}

    record StageSummary(
            Instant occurredAt,
            UUID runId,
            Dataset source,
            Dataset target,
            Stage stage,
            RuleVersion ruleVersion,
            long inputRows,
            long outputRows,
            long rejectedRows,
            Outcome outcome
    ) {
        StageSummary {
            Objects.requireNonNull(occurredAt);
            Objects.requireNonNull(runId);
            Objects.requireNonNull(source);
            Objects.requireNonNull(target);
            Objects.requireNonNull(stage);
            Objects.requireNonNull(ruleVersion);
            Objects.requireNonNull(outcome);
            if (inputRows < 0 || outputRows < 0
                    || outputRows > inputRows
                    || rejectedRows != inputRows - outputRows) {
                throw new IllegalArgumentException("Invalid aggregate counts");
            }
        }
    }

    interface LineageSink {
        void append(StageSummary event);
    }

    interface PerformanceTraceSink {
        void record(UUID runId, Stage stage, long elapsedMillis);
    }

    static List<Order> validate(
            List<Order> batch,
            UUID runId,
            LineageSink lineage,
            PerformanceTraceSink performance) {
        Objects.requireNonNull(batch);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(lineage);
        Objects.requireNonNull(performance);

        long started = System.nanoTime();
        List<Order> valid = batch.stream()
                .filter(order -> order != null
                        && order.amount() != null
                        && order.amount().signum() >= 0)
                .toList();

        // Lineage cấp batch: ghi đầy đủ, không đính kèm Order.
        lineage.append(new StageSummary(
                Instant.now(), runId,
                Dataset.ORDERS_RAW, Dataset.ORDERS_VALID,
                Stage.VALIDATE_ORDERS, RuleVersion.V3,
                batch.size(), valid.size(), batch.size() - valid.size(),
                Outcome.SUCCEEDED));

        // Chỉ trace hiệu năng được lấy mẫu ở cấp run (5%).
        // runId là UUID ngẫu nhiên, không được suy ra từ customerId.
        if (Math.floorMod(runId.hashCode(), 100) < 5) {
            long elapsedMs = (System.nanoTime() - started) / 1_000_000L;
            performance.record(runId, Stage.VALIDATE_ORDERS, elapsedMs);
        }
        return valid;
    }
}
```

`StageSummary` bảo vệ schema đầu ra ngay trong kiểu dữ liệu; nếu sau này cần bổ sung trường, phải xem xét lại quyền riêng tư và chi phí của trường đó. `LineageSink` thực tế cần truyền tới kho được phân quyền, có ghi bền vững, sự kiện định danh để chống ghi lặp và cơ chế xử lý lỗi rõ ràng. Ví dụ tập trung vào đường thành công; hệ thống triển khai cần thêm **sự kiện thất bại với mã lỗi cố định** và hành vi khi không ghi được lineage, theo mức quan trọng của pipeline.

Đoạn mã sử dụng `Stream.toList()` để minh họa batch nhỏ. Với batch lớn hoặc dữ liệu streaming, không gom toàn bộ vào bộ nhớ chỉ để truy vết. Thay bằng các bộ đếm cập nhật trong quá trình xử lý, tổng hợp theo checkpoint/cửa sổ, rồi xuất một sự kiện khi cửa sổ hoàn tất. Tránh dùng `peek(System.out::println)` hoặc log từng object trong các thao tác `map`, `filter`, `groupingBy`.

## 6. Quản lý thời gian lưu và chi phí

### 6.1. Tính ngân sách bằng số lượng sự kiện thực tế

Ước lượng thô dung lượng theo từng nhóm dấu vết:

```text
dung_lượng_logical =
    số_sự_kiện_mỗi_ngày
    × kích_thước_trung_bình_mỗi_sự_kiện
    × số_ngày_giữ

dung_lượng_vật_lý_xấp_xỉ =
    dung_lượng_logical × hệ_số_index_và_bản_sao
```

Ví dụ, một luồng trace không tối ưu phát ra **2 triệu sự kiện/ngày**, trung bình **2 KB/sự kiện**. Nếu lưu 30 ngày, dữ liệu gốc cần khoảng **120 GB** (theo đơn vị thập phân); với hệ số giả định **2,5 lần** cho chỉ mục và bản sao, cần khoảng **300 GB**.

Nếu giảm trace chẩn đoán xuống **5% số sự kiện** và chỉ giữ trường thiết yếu để mỗi sự kiện còn **0,5 KB**, 30 ngày cần khoảng **1,5 GB dữ liệu gốc**, tương đương **3,75 GB** với cùng hệ số giả định. Đây chỉ là ví dụ tính toán; chi phí thực tế phụ thuộc nén, cách đánh chỉ mục, giá ghi/truy vấn và cấu hình nhà cung cấp. Luồng lineage bắt buộc được tính **riêng** và không bị loại bỏ bởi phép lấy mẫu này.

### 6.2. Chính sách TTL theo loại dấu vết

| Nhóm | Ví dụ TTL để thiết kế thử nghiệm | Điều kiện trước khi áp dụng |
|---|---|---|
| Trace hiệu năng chi tiết | 3–7 ngày | Đủ cho khoảng thời gian điều tra sự cố thông thường |
| Log vận hành đã khử nhạy cảm | 14–30 ngày | Cân nhắc nhu cầu debug, chỉ mục và dung lượng |
| Lineage cấp dataset/job | 90 ngày hoặc theo vòng đời dữ liệu | Đủ cho đối soát, tái xử lý và phân tích ảnh hưởng |
| Audit có nghĩa vụ lưu giữ | Theo chính sách và yêu cầu pháp lý liên quan | Xác định thời hạn, bất biến, kiểm soát truy cập, legal hold |

**Các con số chỉ mang tính minh họa, không phải thời hạn tuân thủ mặc định.** Chọn TTL theo mục đích sử dụng, nghĩa vụ của tổ chức, phân loại dữ liệu và khả năng tái tạo bằng chứng. Nếu có yêu cầu giữ pháp lý (legal hold), cần quy trình ngoại lệ có phê duyệt và ngày rà soát; nếu hết hạn hoặc có yêu cầu xóa hợp lệ, phải xét cả chỉ mục tìm kiếm, bản sao, backup, bản xuất và hệ thống giám sát bên thứ ba.

Có thể chia tầng lưu trữ: trace chi tiết ở kho tra cứu nhanh có TTL ngắn; thống kê và lineage tổng hợp ở kho rẻ hơn có thời gian lưu dài hơn. Không đồng nhất chính sách lưu cho tất cả vì mỗi loại có giá trị và độ nhạy cảm khác nhau.

## 7. Bảo vệ dấu vết trong suốt vòng đời

1. **Thu thập:** chỉ cho phép các trường trong schema; gắn nhãn phân loại; chặn hoặc thay thế trường vi phạm ngay tại nguồn. Không ghi payload rồi mới che ở giao diện xem log.
2. **Truyền và lưu:** dùng kênh truyền mã hóa, mã hóa khi lưu, quyền ghi/đọc tối thiểu và tách quyền quản trị hệ thống quan sát khỏi quyền truy cập dữ liệu nghiệp vụ.
3. **Truy vấn và chia sẻ:** kiểm soát theo vai trò và tenant, ghi audit truy cập, giới hạn xuất số lượng lớn; không đưa ID cá nhân vào label metric hay bộ lọc công khai.
4. **Vận hành:** phát hiện event vượt kích thước, schema lạ, trường bị chặn, tăng bất thường số lượng/cardinality và việc mất sự kiện bắt buộc.
5. **Xóa và kiểm chứng:** áp TTL tự động, kiểm tra vòng đời chỉ mục/backup/bản sao, rà soát quyền định kỳ; thử nghiệm rằng một mẫu dữ liệu nhạy cảm không xuất hiện trong hệ thống log hoặc trace.

Trong kiến trúc nhiều tenant, tránh trộn sự kiện vào cùng chỉ mục không có ranh giới truy cập phù hợp. Ngay cả tên dataset, mã phiên xử lý hay mốc thời gian chi tiết cũng có thể tiết lộ hoạt động của khách hàng; cần đánh giá trên toàn bộ tập trường chứ không chỉ tìm email/số điện thoại.

### Xử lý lỗi, retry và backpressure

- **Không dùng thông báo exception tự do làm trường lineage.** Ánh xạ sang mã có kiểm soát như `SCHEMA_MISMATCH`, `SOURCE_TIMEOUT`, `VALIDATION_FAILED`; giới hạn số giá trị có thể xuất hiện.
- **Đường ghi lineage quan trọng cần có bảo đảm giao nhận phù hợp.** Trong hệ thống có retry, gắn `event_id` và khử trùng lặp; giám sát số sự kiện chưa gửi/mất. Mức bảo đảm `at-least-once` cần xử lý trùng khi tổng hợp.
- **Chặn tăng trưởng không giới hạn:** bộ đệm hữu hạn, điều tiết tốc độ và chính sách khi kho nhận chậm. Với dấu vết chẩn đoán, có thể lấy mẫu hoặc giảm cấp; với bằng chứng bắt buộc, dùng hàng đợi bền vững hoặc làm lộ rõ trạng thái không bảo đảm truy vết để có quyết định xử lý.
- **Giới hạn cửa sổ:** với event-time và late events, định nghĩa thời điểm khóa/cập nhật thống kê để không tạo vô hạn các bản ghi bổ sung cho cùng một cửa sổ.

Các lựa chọn trên cần kiểm tra cùng các yêu cầu về độ trễ, chất lượng, khả năng replay và chi phí của pipeline, thay vì điều chỉnh riêng logging sau khi vận hành.

## 8. Tình huống áp dụng: phát hiện sai lệch sau bước join

Giả sử pipeline batch hàng ngày đọc `orders_raw` và `product_catalog`, chuẩn hóa khóa, join rồi tổng hợp doanh thu theo danh mục. Một ngày, doanh thu giảm bất thường.

Không cần mở trace chi tiết cho toàn bộ đơn hàng. Truy vấn sự kiện theo `run_id` cho biết:

1. Bước chuẩn hóa đọc 1.000.000 dòng, loại 2.000 dòng không hợp lệ.
2. Bước join đọc 998.000 dòng, chỉ ghép được 910.000 dòng; mã `UNMATCHED_JOIN_KEY` có 88.000 lượt.
3. Bước tổng hợp vẫn hoàn tất nhưng giá trị kiểm chứng chất lượng vượt ngưỡng cảnh báo.
4. So sánh phiên bản phép join và phiên bản catalog giữa hai lần chạy giúp khoanh vùng nguyên nhân; nếu cần tìm dòng cụ thể, người có thẩm quyền truy vấn dữ liệu nguồn trong vùng bảo vệ, dựa trên run và rule version.

Hệ thống vẫn lần ra được **stage gây biến động**, có bằng chứng định lượng và khả năng kiểm tra lại mà không đưa bản ghi khách hàng ra kho log.

Với streaming, cách tương tự sử dụng chuỗi window/checkpoint, số sự kiện trễ, watermark và phiên bản quy tắc. Phải xác định rõ thống kê là số cuối cùng hay còn cập nhật sau khi nhận late events.

## 9. Tiêu chí nghiệm thu

Một thiết kế giới hạn dấu vết được coi là vận hành tốt khi có thể kiểm chứng đồng thời:

- **Khả năng truy nguyên:** từ một dataset đầu ra tìm được nguồn, phép biến đổi, phiên bản, run/window và số liệu đối soát cần thiết.
- **Giới hạn nội dung:** kiểm thử với object có email, token, địa chỉ và thông báo lỗi chứa tham số; xác nhận chúng không xuất hiện trong log, trace, metric hoặc event lineage.
- **Tính toàn vẹn:** retry không làm đếm hai lần; mất sự kiện bắt buộc được phát hiện; sample trace không được dùng để suy diễn toàn bộ lineage.
- **Giới hạn khối lượng:** đo byte/giây, event/giây, cardinality, kích thước sự kiện và dung lượng tồn trữ theo loại; có cảnh báo khi vượt ngân sách.
- **Vòng đời và quyền truy cập:** TTL tự xóa đúng hạn, các ngoại lệ lưu giữ được quản lý, quyền đọc/ xuất/ chia sẻ phù hợp phân loại dữ liệu.
- **Ảnh hưởng tới pipeline:** khi hệ thống nhận log chậm, các stage vẫn tuân theo chính sách backpressure và mức bảo đảm dữ liệu đã công bố.

**Bài tập tự kiểm tra:** thiết kế sự kiện lineage cho pipeline `CSV → normalize → filter → groupBy → report` chạy mỗi giờ. Hãy chỉ ra (a) sáu trường đủ để truy nguyên và đối soát, (b) ba trường không nên lưu vì nhạy cảm hoặc cardinality cao, (c) loại sự kiện nào được phép lấy mẫu, và (d) cách đo chi phí nếu lưu 30 ngày. Sau đó mô phỏng một batch lỗi để xác nhận có thể tìm stage gây lỗi mà không cần đọc bất kỳ payload nào từ kho dấu vết.
