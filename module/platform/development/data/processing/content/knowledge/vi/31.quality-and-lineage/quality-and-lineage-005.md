# Bảo toàn đơn vị đo và ý nghĩa thuộc tính khi chuyển đổi

## 1. Vì sao chuyển đổi đúng kiểu dữ liệu vẫn có thể tạo ra dữ liệu sai?

Trong pipeline **DATA_PROCESSING**, dữ liệu đi qua các bước chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc công cụ batch/streaming. Ở mỗi bước, việc đổi kiểu `String` sang `BigDecimal`, đổi tên cột hoặc quy đổi một giá trị thành đơn vị chung chưa đảm bảo rằng kết quả còn **đúng ý nghĩa**.

Xét dữ liệu quãng đường từ hai nguồn:

| Sự kiện | Thuộc tính nguồn | Giá trị | Đơn vị nguồn | Ý nghĩa |
|---|---|---:|---|---|
| A | `distance` | 1.5 | `mi` (mile) | Quãng đường chuyến đi thực tế |
| B | `distance` | 500 | `m` (mét) | Quãng đường chuyến đi thực tế |
| C | `distance` | 2 | `km` | Quãng đường tuyến đường dự kiến |

Nếu cộng trực tiếp ba số ta được `503.5`, một kết quả vô nghĩa vì khác đơn vị. Nếu quy đổi cả ba sang mét rồi cộng, ta được `4,914.016 m`, nhưng con số này **vẫn sai về nghiệp vụ**: sự kiện C mô tả khoảng cách dự kiến, khác với khoảng cách thực tế của A và B. Tổng đúng cho riêng quãng đường thực tế là `2,914.016 m`.

Hai dạng bảo toàn phải được thực hiện đồng thời:

1. **Bảo toàn đại lượng và đơn vị đo:** mỗi giá trị phải được diễn giải bằng đúng đơn vị, hệ đo, hệ số và quy tắc làm tròn.
2. **Bảo toàn ngữ nghĩa thuộc tính:** giá trị phải giữ đúng ý nghĩa nghiệp vụ, đối tượng đo, phạm vi, thời điểm, trạng thái và điều kiện tính.

Đây là một phần của **chất lượng dữ liệu (data quality)** và **truy vết nguồn gốc (data lineage)**: người sử dụng phải biết số liệu có nghĩa gì, bắt nguồn từ đâu và đã được biến đổi thế nào.

### Sau bài học, người học có thể

- Phân biệt kiểu dữ liệu, chiều đo, đơn vị biểu diễn và ý nghĩa nghiệp vụ của thuộc tính.
- Thiết lập hợp đồng dữ liệu cho các phép chuyển đổi, join và aggregate.
- Chuẩn hóa đơn vị bằng Java mà vẫn giữ metadata và dấu vết biến đổi.
- Phát hiện sai lệch do ngầm định đơn vị, trộn thuộc tính, múi giờ, làm tròn hoặc thay đổi định nghĩa.
- Viết kiểm thử và chỉ số giám sát để bảo vệ các bất biến của pipeline batch/streaming.

## 2. Phân biệt kiểu, chiều đo, đơn vị và ngữ nghĩa

Một thuộc tính nên được mô tả bằng nhiều lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Kiểu biểu diễn | Dữ liệu được lưu dưới dạng gì? | `decimal(18, 6)`, `long`, `Instant` |
| Chiều đo (dimension) | Đang đo loại đại lượng nào? | Chiều dài, thời gian, khối lượng, tiền tệ |
| Đơn vị (unit) | Một đơn vị của số tương ứng với bao nhiêu đại lượng? | `m`, `km`, `mi`; `s`, `ms` |
| Ngữ nghĩa (semantic meaning) | Đại lượng mô tả sự kiện/đối tượng và quy tắc nào? | Quãng đường thực tế so với quãng đường dự kiến |
| Ngữ cảnh | Giá trị có hiệu lực khi nào, ở đâu, trong phạm vi nào? | Thời điểm đo, múi giờ, loại giao dịch, phiên bản quy tắc |
| Chất lượng và lineage | Đo/nhập ở đâu, đã xử lý thế nào, có đáng tin không? | Hệ thống nguồn, phiên bản phép đổi, trạng thái kiểm tra |

`1000` có thể là 1000 mili giây, 1000 giây, 1000 đồng hoặc mã đơn hàng có tên `1000`. Kiểu số không đủ để phân biệt. Cũng vậy, hai thuộc tính cùng là tiền VND không nhất thiết cộng được: `gross_amount` (trước điều chỉnh/khấu trừ theo định nghĩa cụ thể) và `net_amount` (sau điều chỉnh/khấu trừ) đại diện cho hai chỉ tiêu khác nhau.

**Bất biến cơ bản:** mỗi phép chuyển đổi chỉ được làm thay đổi **cách biểu diễn** được công bố, hoặc làm thay đổi **ý nghĩa** khi đã có quy tắc nghiệp vụ minh bạch và tạo ra thuộc tính mới có tên/định nghĩa tương ứng.

## 3. Quy đổi đơn vị đúng theo loại đại lượng

### 3.1. Quy đổi theo hệ số

Với những đơn vị cùng chiều đo có cùng gốc 0, ta có thể dùng:

\[
x_{\text{đích}} = x_{\text{nguồn}} \times k
\]

Ví dụ:

| Nguồn | Đích | Quy tắc | Ví dụ |
|---|---|---|---|
| Kilômét (`km`) | Mét (`m`) | Nhân `1000` | `3 km = 3000 m` |
| Mile quốc tế (`mi`) | Mét (`m`) | Nhân `1609.344` | `1.5 mi = 2414.016 m` |
| Mili giây (`ms`) | Giây (`s`) | Chia `1000` | `2500 ms = 2.5 s` |
| Kilômét/giờ (`km/h`) | Mét/giây (`m/s`) | Nhân `5/18` | `36 km/h = 10 m/s` |
| Phần trăm (`%`) | Tỷ lệ trong khoảng `[0, 1]` | Chia `100` | `20% = 0.20` |

Không được gộp nhầm `MB` và `MiB`: theo cách dùng SI, `1 MB = 1,000,000 byte`; theo đơn vị nhị phân, `1 MiB = 1,048,576 byte`. Hệ đo phải là một phần của hợp đồng, không suy đoán từ chữ “mega”.

### 3.2. Phép đổi có độ lệch gốc

Với **nhiệt độ tuyệt đối**, đổi Fahrenheit sang Celsius là:

\[
T_{^{\circ}C} = (T_{^{\circ}F} - 32)\times\frac{5}{9}
\]

`95 °F = 35 °C`. Tuy nhiên, **độ chênh lệch nhiệt độ** không trừ 32: chênh lệch `18 °F` tương ứng `10 °C`. Nếu áp dụng công thức nhiệt độ tuyệt đối cho độ chênh lệch, kết quả sai. Vì vậy ngoài `unit`, cần phân biệt `absolute_temperature` và `temperature_delta`.

Các phép đổi có độ lệch gốc không thể tự do di chuyển qua phép cộng: tổng hai nhiệt độ tuyệt đối thường không mang ý nghĩa nghiệp vụ như tổng hai quãng đường. Phải hiểu *đại lượng* trước khi chọn công thức.

### 3.3. Tiền tệ, tỷ lệ, thời điểm và thời lượng

- **Tiền tệ:** `100 USD` và `100 VND` không thể cộng trực tiếp. Nếu có quy đổi, cần lưu đồng tiền nguồn, đồng tiền đích, tỷ giá, nguồn tỷ giá, thời điểm áp dụng và quy tắc làm tròn. Tỷ giá không phải hằng số chuyển đổi cố định như `km → m`.
- **Tỷ lệ:** `0.15` có thể là “15%” nếu schema quy định dạng phân số, nhưng có thể là “0.15%” nếu schema quy định dạng phần trăm. Tên trường `discount_rate` không đủ để đoán cách biểu diễn.
- **Thời điểm (instant):** `2026-11-29T07:00:00+07:00` và `2026-11-29T00:00:00Z` biểu thị cùng một thời điểm. Có thể chuẩn hóa thành `Instant` UTC, nhưng cần giữ múi giờ nghiệp vụ khi xác định “ngày bán hàng” theo địa phương.
- **Thời lượng (duration):** `3000 ms = 3 s`; thời lượng không mang múi giờ. Thời điểm và thời lượng là hai ý nghĩa khác nhau dù đều có thể được lưu dưới dạng `long`.

Không ép mọi trường ngày giờ vào `LocalDateTime` rồi mặc định UTC. `LocalDateTime` không có offset/múi giờ nên không đủ xác định một thời điểm toàn cầu nếu thiếu ngữ cảnh.

### 3.4. Độ chính xác số và làm tròn

Đối với dữ liệu cần kiểm soát độ chính xác thập phân (tiền, số đo tổng hợp), cân nhắc `BigDecimal` với hằng số được tạo từ chuỗi:

`new BigDecimal("1609.344")`

Tránh `new BigDecimal(0.1)` vì tham số `double` có thể đã mang sai số biểu diễn nhị phân. Cần quy định `scale` và `RoundingMode` **theo nghiệp vụ**, ưu tiên giữ độ chính xác trung gian và làm tròn một lần ở ranh giới xuất báo cáo/thanh toán phù hợp. Nếu làm tròn từng sự kiện trước khi tổng hợp, sai số có thể tích lũy.

## 4. Giữ đúng ý nghĩa thuộc tính khi transform, join và aggregate

### 4.1. Hợp đồng dữ liệu cho từng thuộc tính

Hợp đồng dữ liệu (data contract) nên mô tả rõ:

| Thuộc tính chuẩn | Kiểu và đơn vị | Ý nghĩa được phép | Quy tắc chuyển đổi / kiểm tra |
|---|---|---|---|
| `trip_distance_m` | Decimal, mét | Khoảng cách thực tế của một chuyến đi | Chỉ từ loại `trip_distance`; nhận `m/km/mi`; giá trị ≥ 0 |
| `planned_route_distance_m` | Decimal, mét | Khoảng cách kế hoạch | Chỉ từ loại `route_distance`; không gộp vào actual |
| `event_time` | `Instant`, UTC | Thời điểm sự kiện xảy ra | Parse offset hoặc timezone có xác nhận |
| `ingested_at` | `Instant`, UTC | Thời điểm hệ thống nhận dữ liệu | Không thay `event_time` khi tính cửa sổ sự kiện |
| `amount_vnd` | Decimal, VND | Số tiền theo quy tắc giá được định nghĩa | Chuyển đổi có tỷ giá và phiên bản; không trộn gross/net |
| `discount_fraction` | Decimal, [0, 1] | Phần giảm giá trên giá trị gốc | Quy đổi phần trăm đúng schema, kiểm tra khoảng hợp lệ |

Tên đơn vị trong tên thuộc tính như `_m` hoặc `_ms` giúp người đọc nhận biết, nhưng **schema và metadata vẫn là nguồn sự thật**. Không chỉ dựa vào hậu tố tên trường nếu có khả năng hệ thống nguồn từng thay đổi định nghĩa.

### 4.2. Bảo toàn semantics qua các phép xử lý

**Map/normalize.** Chuẩn hóa `distance` thành `distance_m` theo đơn vị nguồn; luôn giữ `distance_kind`, `source_unit` và phiên bản phép đổi. Nếu nguồn thiếu đơn vị và không có hợp đồng quy định mặc định, không thể tự đoán.

**Filter.** Lọc theo điều kiện phải dùng đại lượng đã được chuẩn hóa hoặc có ngữ cảnh đơn vị. Điều kiện `distance > 10` trên dữ liệu trộn `m` và `km` không có ý nghĩa thống nhất. Bộ lọc theo “ngày” phải xác định múi giờ nghiệp vụ.

**Join.** Khóa join cần thể hiện đúng thực thể và phạm vi: `order_id` có thể chỉ duy nhất trong một hệ thống hoặc một tenant; khi đó phải join bằng khóa ghép `(source_system, tenant_id, order_id)`. Trước khi join thuộc tính số, soát định nghĩa, đơn vị, grain và hiệu lực thời gian của hai phía. Join một-nhiều có thể nhân bản số tiền rồi làm tổng bị đội lên dù từng đơn vị đều đúng.

**Group/aggregate.** Chỉ cộng số đo tương thích về chiều đo và nghiệp vụ, cùng phạm vi/đối tượng cần tính. Tỷ lệ thường không nên cộng trực tiếp; trung bình tỷ lệ phải xem xét mẫu số/trọng số. Ví dụ, tỷ lệ lỗi của hai nhóm với số yêu cầu khác nhau nên được tính:

\[
\text{errorRate}_{\text{total}} =
\frac{\sum \text{errorCount}}{\sum \text{requestCount}}
\]

thay vì lấy trung bình cộng không trọng số của hai tỷ lệ.

**Window/streaming.** Khi gom theo cửa sổ thời gian, phải nhất quán giữa `event_time`, `processing_time` và chính sách xử lý dữ liệu đến muộn. Chuyển UTC về ngày địa phương để báo cáo có thể thay đổi nhóm ngày, dù bản thân `Instant` không thay đổi. Giữ dữ liệu đến muộn và chính sách cập nhật/retraction nếu tổng cửa sổ có thể thay đổi.

## 5. Quy trình chuẩn hóa có thể truy vết

`Raw input → Xác định schema nguồn → Kiểm tra metadata → Kiểm tra ngữ nghĩa → Quy đổi → Gắn provenance → Validate output → Lưu/aggregate`

Một record chuẩn hóa nên chứa ít nhất:

- Giá trị và đơn vị chuẩn; tên và định nghĩa ngữ nghĩa thống nhất.
- Giá trị và đơn vị ban đầu, hoặc con trỏ bất biến tới record nguồn.
- `source_system`, `event_id`, thời điểm sự kiện, phiên bản schema.
- `transformation_version` và (nếu liên quan) hệ số, nguồn tỷ giá/quy tắc làm tròn.
- Trạng thái kiểm tra và mã lỗi khi đầu vào không đạt hợp đồng.

Không phải mọi bản ghi đích đều cần lặp toàn bộ raw payload. Có thể lưu raw trong kho dữ liệu bất biến và ghi `source_record_id`, `job_run_id`, `transformation_version` để truy lại. Điều quan trọng là đường truy vết phải tái dựng được quyết định chuyển đổi, kể cả sau khi code được nâng phiên bản.

Khi đổi định nghĩa (ví dụ khoảng cách chuyển từ dự kiến sang thực tế), cần tạo thuộc tính mới hoặc nâng phiên bản schema/contract và nêu rõ kế hoạch di trú. Đổi thầm định nghĩa một cột sẽ làm những báo cáo lịch sử trông hợp lệ nhưng không còn so sánh được.

## 6. Ví dụ Java: chuẩn hóa quãng đường và giữ lineage

Ví dụ sau dùng Java 17, `record`, `BigDecimal` và Stream API. Quy tắc là: chỉ nhận hai loại đo quãng đường đã biết, quy đổi `m/km/mi` về `m`, không xóa bản gốc và chỉ cộng những giá trị có **cùng ý nghĩa**.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class DistancePipeline {
    private static final Set<String> VALID_KINDS =
            Set.of("trip_distance", "route_distance");
    private static final String TRANSFORM_VERSION = "distance-normalizer-v1";

    record RawDistance(
            String eventId,
            String kind,
            BigDecimal value,
            String unit,
            Instant eventTime
    ) {}

    record NormalizedDistance(
            String eventId,
            String kind,
            BigDecimal meters,
            String canonicalUnit,
            BigDecimal originalValue,
            String originalUnit,
            Instant eventTime,
            String transformationVersion
    ) {}

    static NormalizedDistance normalize(RawDistance raw) {
        if (raw == null || raw.eventId() == null || raw.eventId().isBlank()
                || raw.value() == null || raw.unit() == null
                || raw.kind() == null || raw.eventTime() == null) {
            throw new IllegalArgumentException("Missing required source metadata");
        }
        if (!VALID_KINDS.contains(raw.kind())) {
            throw new IllegalArgumentException("Unknown semantic kind: " + raw.kind());
        }
        if (raw.value().signum() < 0) {
            throw new IllegalArgumentException("Distance cannot be negative");
        }

        BigDecimal meters = switch (raw.unit()) {
            case "m"  -> raw.value();
            case "km" -> raw.value().multiply(new BigDecimal("1000"));
            case "mi" -> raw.value().multiply(new BigDecimal("1609.344"));
            default -> throw new IllegalArgumentException(
                    "Unsupported distance unit: " + raw.unit());
        };

        return new NormalizedDistance(
                raw.eventId(),
                raw.kind(),
                meters,
                "m",
                raw.value(),
                raw.unit(),
                raw.eventTime(),
                TRANSFORM_VERSION
        );
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-29T00:00:00Z");
        List<RawDistance> source = List.of(
                new RawDistance("A", "trip_distance", new BigDecimal("1.5"), "mi", time),
                new RawDistance("B", "trip_distance", new BigDecimal("500"), "m", time),
                new RawDistance("C", "route_distance", new BigDecimal("2"), "km", time)
        );

        List<NormalizedDistance> rows = source.stream()
                .map(DistancePipeline::normalize)
                .toList();

        Map<String, BigDecimal> totalsByMeaning = rows.stream()
                .collect(Collectors.groupingBy(
                        NormalizedDistance::kind,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                NormalizedDistance::meters,
                                BigDecimal::add)
                ));

        System.out.println(totalsByMeaning.get("trip_distance"));  // 2914.016
        System.out.println(totalsByMeaning.get("route_distance")); // 2000
        System.out.println(rows.get(0).originalUnit());            // mi
        System.out.println(rows.get(0).transformationVersion());   // distance-normalizer-v1
    }
}
```

**Vì sao ví dụ này an toàn hơn `map(value -> value * factor)` đơn thuần?**

1. Kiểm tra dữ liệu và metadata trước khi chuyển đổi. `unit` hay `kind` không rõ ràng phải bị từ chối.
2. Dùng hệ số đã khai báo rõ; số đo được giữ dưới `BigDecimal` để không mất độ chính xác sớm.
3. Giữ `originalValue` và `originalUnit` để điều tra kết quả bất thường.
4. Nhóm theo `kind` nên không cộng quãng đường dự kiến với quãng đường thực tế.
5. Lưu phiên bản phép biến đổi để chạy lại hoặc đối chiếu sau khi quy tắc thay đổi.

Trong hệ thống thực tế, nên đưa danh mục đơn vị, định nghĩa `kind`, nguồn và hiệu lực phiên bản vào contract có kiểm soát thay đổi, thay vì để rải rác tại nhiều nhánh `switch`. Ví dụ cũng giả định các số đo không âm; nếu miền dữ liệu hỗ trợ giá trị âm (như độ dịch chuyển có hướng), phải thiết kế semantic type và luật kiểm tra riêng.

## 7. Kiểm tra chất lượng: từ từng bản ghi tới toàn pipeline

### 7.1. Kiểm tra ở mức bản ghi

| Loại kiểm tra | Tình huống cần bắt | Cách xử lý gợi ý |
|---|---|---|
| Đủ thông tin | Có số `12.3` nhưng thiếu `unit` | Từ chối hoặc đưa vùng cách ly, tra lại hợp đồng |
| Đúng chiều đo | Đưa `s` vào trường khoảng cách | Báo lỗi `DIMENSION_MISMATCH` |
| Đúng ngữ nghĩa | Gắn `route_distance` vào `trip_distance_m` | Báo lỗi `SEMANTIC_MISMATCH` |
| Đúng miền giá trị | Quãng đường thực tế = `-3 m` | Báo lỗi theo contract; không tự sửa thành 0 |
| Đúng thời gian | Thiếu timezone nhưng cần so sánh instant | Yêu cầu timezone rõ ràng |
| Đúng precision | Quy đổi số tiền không có rounding rule | Từ chối đến khi rule được cấu hình |
| Đúng lineage | Record đích không có ID nguồn/version | Không cho xuất bản vào bảng tin cậy |

Hợp đồng cũng cần quy định **`null`, `0` và “không áp dụng”**. Chúng không đồng nghĩa: không biết khoảng cách (null) khác với chuyến đi có quãng đường thực tế 0 m; không có giảm giá có thể là 0%, còn không áp dụng giảm giá là trạng thái nghiệp vụ riêng.

### 7.2. Kiểm thử ví dụ, tính chất và bất biến

Không chỉ test một hệ số chuyển đổi. Nên test:

| Input và điều kiện | Kỳ vọng |
|---|---|
| `1.5 mi`, `trip_distance` | `2414.016 m`, giữ nguyên source |
| `3 km` + `500 m`, cùng `trip_distance` | `3500 m` |
| `2 km`, `route_distance` | Không bị cộng vào tổng `trip_distance` |
| `10` thiếu `unit` | Lỗi, không gán mặc định tùy tiện |
| `36 km/h` | `10 m/s` nếu contract là tốc độ |
| `95 °F` tuyệt đối | `35 °C` |
| `18 °F` chênh lệch | `10 °C`, không trừ 32 |
| `20%` theo schema dạng phần trăm | `0.20` dạng fraction |

Các tính chất nên kiểm tra với nhiều giá trị:

- **Bảo toàn tương đương:** sau khi chuyển đổi, giá trị nguồn và đích đo cùng đại lượng (xét precision cho phép).
- **Khứ hồi có kiểm soát:** `m → km → m` trả về số tương đương theo mức sai số quy định; không áp dụng so sánh tuyệt đối sau khi đã làm tròn mất thông tin.
- **Tính nhất quán tổng hợp:** với đại lượng cộng được và quy đổi tuyến tính không có độ lệch gốc, đổi đơn vị từng phần rồi cộng phải tương đương cộng trước rồi đổi (trong giới hạn precision).
- **Cách ly ngữ nghĩa:** thêm một record `route_distance` không được làm thay đổi tổng `trip_distance`.
- **Không đổi lặp:** không cho một record đã chuẩn hóa bị nhận nhầm là raw và nhân hệ số lần thứ hai; schema hoặc kiểu record phải phân biệt rõ các giai đoạn.
- **Tính tái lập:** cùng raw, cùng contract và phiên bản quy tắc phải tạo cùng normalized output trong batch và streaming.

Tính chất về tổng hợp không áp dụng vô điều kiện cho nhiệt độ tuyệt đối, tỷ lệ, thời điểm hay phép quy đổi tiền tệ bằng tỷ giá thay đổi theo thời điểm.

### 7.3. Chỉ số quan sát và phản ứng lỗi

Giám sát số lượng/lưu lượng record ở mỗi bước, tỷ lệ thiếu đơn vị, số lỗi parse, số lỗi ngữ nghĩa, số record bị cách ly và độ lệch thống kê sau chuyển đổi. Ví dụ có thể đếm `missing_unit_count`, `unsupported_unit_count`, `semantic_mismatch_count`, `quarantined_record_count` và phân tách theo hệ thống nguồn + schema version.

Với **batch**, tổng kết số dòng đầu vào/đầu ra, số dòng lỗi, phân bố đơn vị và bản báo cáo đối soát. Với **streaming**, báo động khi phân bố đơn vị thay đổi đột ngột, quản lý dữ liệu đến muộn và chỉ cập nhật số liệu tổng hợp theo đúng chính sách cửa sổ. Nếu một nguồn đang gửi `ms` đột ngột chuyển sang `s` mà vẫn dùng cùng tên trường, đây là tín hiệu cần kiểm tra contract ngay.

Không nên “sửa” mọi dữ liệu lỗi bằng giá trị mặc định: mặc định sai làm mất dấu vết và lan truyền số liệu sai. Có thể gửi bản ghi vào vùng cách ly kèm `error_code`, `source_record_id` và thông tin cần để xử lý lại.

## 8. Những lỗi thường gặp khi thiết kế pipeline

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Cộng hai giá trị cùng tên cột nhưng khác đơn vị | Tổng không có nghĩa | Chuẩn hóa đơn vị và kiểm tra chiều đo trước tổng hợp |
| Chuẩn hóa đơn vị nhưng trộn planned với actual | Chỉ tiêu nghiệp vụ bị sai | Giữ semantic type; phân nhóm/đổi tên thuộc tính |
| Dùng `double` và làm tròn sau từng bước | Sai số khó đối soát | Chọn precision, rounding rule; trì hoãn làm tròn |
| Đổi từ `ms` sang `s` nhưng giữ tên `latency_ms` | Người sử dụng áp dụng hệ số lần nữa | Đổi tên/schema theo đơn vị mới và giữ lineage |
| Ghi đè giá trị nguồn bằng giá trị chuẩn | Không thể truy vết/kiểm tra lại | Giữ raw bất biến hoặc source reference |
| Dùng `ingested_at` thay cho `event_time` | Sự kiện bị nhóm sai cửa sổ | Công bố đúng time semantics và timezone |
| Join khác grain dẫn đến trùng bản ghi | Tổng bị nhân nhiều lần | Kiểm tra khóa, cardinality và grain trước join |
| Tỷ giá/định nghĩa thay đổi nhưng không version | Báo cáo lịch sử khó tái lập | Gắn conversion/contract version và ngày hiệu lực |

## 9. Tình huống thực hành

Một hệ thống thương mại điện tử tiếp nhận:

```text
Nguồn A: shipping_distance = 2.5, unit = "km",
         distance_kind = "actual", event_time = "2026-11-29T07:00:00+07:00"
Nguồn B: shipping_distance = 750, unit = "m",
         distance_kind = "actual", event_time = "2026-11-29T00:00:00Z"
Nguồn C: shipping_distance = 3, unit = "km",
         distance_kind = "estimated", event_time = "2026-11-29T00:00:00Z"
```

**Yêu cầu:** chuẩn hóa sang `shipping_distance_m`, tính tổng quãng đường giao hàng **thực tế** và xác định thời điểm sự kiện.

**Lời giải tham khảo:**

1. Nguồn A có `2500 m`; nguồn B có `750 m`; nguồn C có `3000 m` nhưng thuộc `estimated`.
2. Tổng quãng đường giao hàng thực tế là `2500 + 750 = 3250 m`. Không đưa nguồn C vào tổng này.
3. Hai cách ghi thời gian ở A và B biểu diễn cùng thời điểm `2026-11-29T00:00:00Z`. Cũng là thời điểm của C, nhưng C có ý nghĩa khác.
4. Mỗi record đầu ra cần giữ ID nguồn, đơn vị gốc, `distance_kind`, thời gian đã parse và phiên bản chuẩn hóa.
5. Nếu tổng theo “ngày vận hành” thì cần thêm múi giờ được hệ thống nghiệp vụ quy định; ngày theo UTC và ngày địa phương có thể không trùng nhau.

**Câu hỏi mở rộng:** nếu một job đổi `shipping_distance` từ quãng đường dự kiến sang quãng đường thực tế mà không đổi tên/schema, kết quả lịch sử còn so sánh được không? Câu trả lời là **không thể mặc định so sánh**: phải nhận diện ranh giới thay đổi định nghĩa, xác định lại phiên bản metric và cách xử lý dữ liệu quá khứ.

## 10. Checklist trước khi công bố dữ liệu chuẩn hóa

- [ ] Mỗi thuộc tính quan trọng có định nghĩa nghiệp vụ, chiều đo, đơn vị và phạm vi rõ ràng.
- [ ] Có quy tắc chuyển đổi nguồn → đích được version, kể cả precision, rounding và hiệu lực theo thời gian.
- [ ] Những trường mang nghĩa khác nhau không bị nhập chung chỉ vì có cùng tên/kiểu.
- [ ] Phép lọc, join, group và window đã kiểm tra grain, thời gian, đơn vị và semantics.
- [ ] Raw và thông tin lineage đủ để giải thích hoặc tái lập đầu ra.
- [ ] Trường thiếu đơn vị, sai chiều đo, sai ngữ nghĩa được phát hiện và xử lý có quan sát.
- [ ] Kiểm thử bao phủ cả giá trị cụ thể, trường hợp biên và bất biến khi tổng hợp.
- [ ] Dữ liệu đã đạt hợp đồng mới được đưa vào bảng/report phục vụ người dùng.

**Ghi nhớ:** Chuẩn hóa tạo ra một cách biểu diễn thống nhất; chất lượng dữ liệu chỉ được bảo toàn khi **đại lượng, đơn vị, định nghĩa nghiệp vụ và nguồn gốc** cùng được giữ chính xác qua mọi bước xử lý.
