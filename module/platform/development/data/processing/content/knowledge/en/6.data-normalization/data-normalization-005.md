# Quy đổi đơn vị đo trước khi tính toán

> **Chương:** Chuẩn hóa dữ liệu  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Hiểu vì sao phải thống nhất đại lượng, đơn vị và quy tắc làm tròn trước khi lọc, join, gom nhóm, tổng hợp; xây dựng bước chuyển đổi có kiểm chứng bằng Java Collections và Stream API; vận dụng trong batch, streaming và hệ xử lý phân tán có khả năng phục hồi.

Một pipeline nhận số liệu khối lượng từ các hệ thống vận chuyển: đối tác A gửi 500 **g**, đối tác B gửi 1,25 **kg**, đối tác C gửi 0,00075 **tấn**. Nếu cộng trực tiếp 500 + 1,25 + 0,00075, kết quả 501,25075 **không có đơn vị nhất quán** và không mang ý nghĩa khối lượng. Khi đưa tất cả về kilogram trước phép cộng, ta có 0,500 + 1,250 + 0,750 = **2,500 kg**.

Quy đổi đơn vị không chỉ là nhân một hệ số. Pipeline phải biết số đo thuộc **đại lượng nào**, đơn vị nguồn được định nghĩa ra sao, hệ số có chính xác hay phụ thuộc ngữ cảnh, thời điểm nào áp dụng hệ số, làm tròn ở đâu và phải ứng xử thế nào khi dữ liệu thiếu hoặc sai đơn vị.

## 1. Sai đơn vị tạo lỗi nghiệp vụ ngay cả khi code chạy thành công

Hãy xét ba vấn đề:

1. **Cộng khác đơn vị:** 500 g + 1,25 kg, nếu cộng giá trị thô sẽ sai.
2. **Cộng khác đại lượng:** 2 m + 3 kg là phép cộng **không hợp lệ về thứ nguyên**, dù cả hai đều lưu trong cột số.
3. **Cộng đúng đơn vị nhưng sai ý nghĩa:** Một cảm biến báo nhiệt độ 20 °C rồi 22 °C. Tổng 42 °C thường không phải metric hữu ích; nếu cần nhiệt độ trung bình của hai lần đo có trọng số bằng nhau thì kết quả là 21 °C. Quy tắc tổng hợp phụ thuộc ngữ nghĩa dữ liệu.

Trong module DATA_PROCESSING, bước chuẩn hóa đứng trước các phép **lọc, biến đổi, join, grouping, reducing và aggregate** khi những phép đó cần so sánh hoặc tính toán trên một hệ đơn vị chung.

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu + metadata đơn vị"] --> B["Parse và kiểm tra schema"]
    B --> C["Xác định đại lượng/thứ nguyên"]
    C --> D["Quy đổi sang đơn vị chuẩn"]
    D --> E["Validate giá trị chuẩn"]
    E --> F["Lọc / Join / Group / Aggregate"]
    F --> G["Kết quả có đơn vị và lineage"]
    B --> H["Quarantine: lỗi parse"]
    C --> H
    D --> H
    E --> H
~~~

**Nguyên tắc:** Đừng âm thầm gán một đơn vị mặc định cho giá trị thiếu metadata, trừ khi hợp đồng nguồn nêu rõ đơn vị mặc định ấy và có phiên bản để kiểm toán.

## 2. Từ con số thành một đại lượng có nghĩa

Một giá trị đo nên được mô tả ít nhất bằng:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Giá trị số | Độ lớn quan sát được | 500 |
| Đơn vị | Đơn vị đi kèm giá trị | g |
| Đại lượng/thứ nguyên | Loại vật lý đang đo | Khối lượng |
| Đơn vị chuẩn (*canonical unit*) | Đơn vị được dùng bên trong pipeline | kg |
| Nguồn và thời gian | Dữ liệu do ai gửi, lúc nào | carrier_A, 09:05 UTC |
| Độ chính xác/độ phân giải | Ý nghĩa chữ số, giới hạn đo | Cân hiển thị tới 1 g |
| Phiên bản quy tắc | Bộ chuyển đổi đã áp dụng | unit-rules-v1 |

Một đối tượng dữ liệu có thể được biểu diễn về mặt logic như:

~~~json
{
  "eventId": "E-101",
  "shipmentId": "S-A",
  "quantity": "500",
  "unit": "g",
  "quantityType": "MASS",
  "eventTime": "2026-11-29T09:05:00Z",
  "source": "carrier_A"
}
~~~

Trường quantity để ở dạng chuỗi trong ví dụ nhằm bảo toàn biểu diễn gốc trước khi parse decimal; sau đó đổi sang kiểu số phù hợp. Hệ thống thực tế có thể nhận số dưới định dạng JSON, Avro, Protobuf hoặc từ bảng SQL, nhưng vẫn phải biết **unit** và **quantityType**.

Các ký hiệu đơn vị **có phân biệt chữ hoa, chữ thường**: m là mét, M có thể là tiền tố mega trong ngữ cảnh khác, còn ms là mili giây chứ không phải mét/giây. Không chuyển mọi mã đơn vị thành chữ thường một cách tùy tiện; cần định nghĩa tập mã hợp lệ và các alias được chấp nhận. Ví dụ “KG” chỉ được quy về kg nếu hợp đồng nguồn xác nhận đó là alias của kilogram.

## 3. Chọn đơn vị chuẩn theo đại lượng

Một pipeline thường giữ một đơn vị chuẩn nội bộ cho từng đại lượng, rồi chỉ quy đổi sang đơn vị hiển thị ở biên hệ thống.

| Đại lượng | Đơn vị nguồn ví dụ | Đơn vị chuẩn gợi ý | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Khối lượng | g, kg, t | kg | 1 g = 0,001 kg; 1 t = 1.000 kg |
| Chiều dài | mm, cm, m, km | m | 1 cm = 0,01 m; 1 km = 1.000 m |
| Diện tích | cm², m² | m² | 1 cm² = 0,0001 m² |
| Thể tích | mL, L, m³ | L hoặc m³ | 1 mL = 0,001 L; 1 m³ = 1.000 L |
| Thời lượng | ms, s, min, h | s hoặc ms | 1 min = 60 s; 1 h = 3.600 s |
| Tốc độ | km/h, m/s | m/s | 1 km/h = 5/18 m/s, thường cần chính sách làm tròn |
| Nhiệt độ tuyệt đối | °C, °F, K | K (hoặc °C theo nghiệp vụ) | Có **offset**, không chỉ nhân hệ số |
| Tiền tệ | VND, USD, EUR | Theo hợp đồng báo cáo | Tỷ giá phụ thuộc thời điểm/nguồn, không phải hằng số vật lý |

**Canonical unit không nhất thiết phải là đơn vị SI trong mọi ứng dụng.** Ví dụ một hệ thống viễn thông có thể lưu thời lượng bằng microsecond để giữ độ phân giải; một ứng dụng logistic có thể dùng gram nguyên. Quan trọng là chọn nhất quán, đủ miền giá trị và phù hợp yêu cầu tính toán.

Dùng số nguyên cho đơn vị nhỏ nhất là lựa chọn hữu ích nếu dữ liệu có độ phân giải xác định; ví dụ lưu khối lượng bằng **gram nguyên** khi mọi phép đo chỉ có độ phân giải 1 g. Không ép dữ liệu cần mili-gram sang gram nguyên mà bỏ chữ số.

## 4. Phân biệt ba loại phép quy đổi

### 4.1. Quy đổi tuyến tính bằng hệ số

Với những đơn vị cùng đại lượng và không có offset:

\[
v_{\text{chuẩn}} = v_{\text{nguồn}} \times f_{\text{nguồn}\to\text{chuẩn}}
\]

Ví dụ:

\[
500\ \mathrm{g} \times 0{,}001\ \frac{\mathrm{kg}}{\mathrm{g}}
= 0{,}500\ \mathrm{kg}
\]

\[
2{,}5\ \mathrm{km} \times 1000\ \frac{\mathrm{m}}{\mathrm{km}}
= 2500\ \mathrm{m}
\]

Khi cần đảo chiều quy đổi, lưu ý phép **chia** có thể tạo số thập phân vô hạn. Ví dụ 1 km/h = 5/18 m/s; không chọn một hệ số thập phân ngắn rồi âm thầm coi là chính xác tuyệt đối.

### 4.2. Quy đổi affine: nhân hệ số và cộng offset

Với nhiệt độ tuyệt đối:

\[
T_{\mathrm{K}} = T_{^\circ\mathrm{C}} + 273{,}15
\]

\[
T_{^\circ\mathrm{C}} = (T_{^\circ\mathrm{F}}-32)\times\frac{5}{9}
\]

\[
T_{\mathrm{K}} = (T_{^\circ\mathrm{F}}-32)\times\frac{5}{9}+273{,}15
\]

Chẳng hạn **32 °F = 0 °C = 273,15 K**. Nhân 32 với 5/9 trực tiếp sẽ sai vì bỏ offset 32.

Phải phân biệt **nhiệt độ tuyệt đối** với **độ chênh nhiệt độ**. Chênh lệch 10 °C tương ứng chênh lệch 10 K, không phải 283,15 K. Chênh lệch 18 °F tương ứng chênh lệch 10 °C; không trừ offset 32 cho một độ chênh.

Vì hệ số 5/9 có thể tạo số thập phân vô hạn, phép tính bằng BigDecimal cần **MathContext hoặc scale/RoundingMode đã được quy định** tại chỗ chia, sau đó kiểm soát sai số phù hợp độ chính xác phép đo.

### 4.3. Quy đổi theo ngữ cảnh hoặc dữ liệu tham chiếu

Một số quy đổi không thể áp dụng hệ số cố định:

- **Tiền tệ:** USD → VND phụ thuộc tỷ giá, nguồn tỷ giá, chiều mua/bán và thời điểm giao dịch. Cần version hóa bảng tỷ giá và chính sách làm tròn.
- **Đơn vị thể tích ↔ khối lượng:** Lít xăng → kilogram cần mật độ ở điều kiện đã định. Đây là phép tính qua **đại lượng bổ sung**, không phải đổi tên đơn vị.
- **Năng lượng/khí thải:** Quy đổi lượng nhiên liệu sang CO₂e cần hệ số phát thải tương ứng loại nhiên liệu, phương pháp, thời kỳ và vùng áp dụng.
- **Lịch:** “Một tháng” không có số giây cố định; phải dùng quy tắc lịch và mốc thời gian cụ thể. Một timestamp và một duration cũng không phải cùng loại dữ liệu.

Nếu nguồn không đủ metadata để xác định hệ số đúng, pipeline phải ghi trạng thái **chưa thể quy đổi** hoặc cách ly, thay vì áp dụng một hệ số chung không có căn cứ.

## 5. Vì sao thứ tự các phép xử lý quan trọng?

Trong pipeline chuẩn hóa dữ liệu, không phải thao tác nào cũng được hoán đổi tùy ý.

| Thao tác | Nếu làm trước quy đổi | Nếu làm sau quy đổi |
| --- | --- | --- |
| Lọc theo ngưỡng | “Giữ giá trị > 1” có thể hiểu khác nhau giữa g và kg | So sánh theo cùng đơn vị, ví dụ > 1 kg |
| Gom nhóm | Nhóm theo raw unit có thể tách cùng một đại lượng thành nhiều nhóm | Nhóm theo khóa nghiệp vụ và canonical dimension |
| Tổng hợp | Cộng số thô khác đơn vị cho kết quả vô nghĩa | Tổng số đo cùng thứ nguyên và đơn vị có ý nghĩa nếu metric cho phép cộng |
| Join theo khoảng | Có thể join sai khi một nguồn lưu cm, một nguồn lưu m | Chuẩn hóa khóa số đo và định nghĩa tolerance trước join |
| Khử trùng lặp | “1000 g” và “1 kg” khác chuỗi nhưng cùng giá trị | Có thể so giá trị chuẩn **nếu** hợp đồng dedup quy định như vậy |
| Sắp xếp, top-k | “800 g” có thể bị xếp cao hơn “2 kg” nếu so số thô | So theo giá trị cùng đơn vị |
| Làm tròn | Làm tròn từng số trước đổi đơn vị làm mất độ chính xác | Giữ độ chính xác nội bộ; làm tròn tại bước công bố theo hợp đồng |

### Ví dụ bộ lọc sai thứ tự

Quy tắc nghiệp vụ: **chỉ giữ kiện có khối lượng lớn hơn 1 kg**.

- Kiện A: 900 g — sau chuẩn hóa 0,900 kg, phải loại.
- Kiện B: 1,2 kg — giữ.
- Kiện C: 1.500 g — sau chuẩn hóa 1,500 kg, giữ.

Nếu chỉ xét rawNumber > 1, kiện A với giá trị 900 cũng được giữ. Hãy chuẩn hóa trước khi so sánh ngưỡng hoặc quy đổi chính xác ngưỡng sang đơn vị nguồn bằng một hàm đã kiểm chứng.

### Khi nào có thể tối ưu bằng cách đẩy phép lọc lên trước?

Một số bộ lọc không phụ thuộc đơn vị, ví dụ **source hợp lệ, shipmentId khác rỗng hoặc eventType = PARCEL_ACCEPTED**, có thể chạy sớm để giảm tải. Với bộ lọc ngưỡng, có thể đẩy trước nếu engine chứng minh phép chuyển đổi tương đương và vẫn xử lý chính xác mọi mã đơn vị, offset, dấu và giá trị không hợp lệ.

Đẩy lọc lên trước để tăng hiệu năng không được làm thay đổi **tập dữ liệu được chấp nhận**.

## 6. Hợp đồng quy đổi có thể thực thi và kiểm chứng

Một hợp đồng tối thiểu cho khối lượng kiện hàng:

| Quy tắc | Nội dung |
| --- | --- |
| Đại lượng | MASS |
| Đơn vị đầu vào | g, kg, t; phân biệt chữ hoa/thường |
| Đơn vị chuẩn | kg |
| Hệ số | g → kg = 0,001; kg → kg = 1; t → kg = 1.000 |
| Kiểu số | BigDecimal từ chuỗi decimal hợp lệ |
| Miền giá trị | Khối lượng kiện > 0 và ≤ 500 kg (quy tắc ví dụ) |
| Khóa phát lại | eventId duy nhất cho sự kiện ghi nhận một kiện |
| Khóa nhóm | shipmentId |
| Bản ghi sai | Vào quarantine, kèm lý do và dữ liệu nguồn |
| Trùng lặp | Cùng eventId và payload giống nhau: bỏ lần lặp; khác payload: conflict |
| Kết quả | Tổng khối lượng của những kiện hợp lệ duy nhất, theo shipmentId |
| Làm tròn | Giữ precision nội bộ, ví dụ trình bày ba chữ số sau dấu phẩy ở đầu ra |
| Version | unit-rules-v1, dùng nhất quán cho lần chạy và khi replay |

**Giả định quan trọng:** Một eventId đại diện cho một kiện được ghi nhận đúng một lần. Nếu cảm biến gửi **nhiều lần đo cùng một kiện** (chẳng hạn lần đầu sai rồi đo lại), không thể cộng các sự kiện như những kiện khác nhau. Khi đó cần dựng **trạng thái đo hiện hành theo parcelId/version** rồi mới tổng hợp và rút lại tác động của phép đo cũ khi có điều chỉnh.

### Chọn độ chính xác khi chuyển đổi

BigDecimal tránh được sai lệch từ việc biểu diễn số thập phân dưới dạng nhị phân như double, nhưng **không tự cho phép chia vô hạn hoặc tự biết cách làm tròn nghiệp vụ**.

- Dùng constructor từ chuỗi, ví dụ new BigDecimal("0.001"), khi hệ số có giá trị thập phân chính xác.
- Với chuyển đổi chỉ dùng nhân các hệ số thập phân hữu hạn, giữ nguyên phép nhân chưa làm tròn trong bước normalize.
- Với chia không kết thúc, chọn scale/RoundingMode hoặc MathContext theo hợp đồng và ghi nhận chính sách.
- Làm tròn kết quả **sau khi tổng hợp** khi nghiệp vụ cho phép; làm tròn từng dòng có thể khiến tổng bị lệch đáng kể.
- Nếu giá trị đo có sai số thiết bị, phép tính số học chính xác không loại bỏ sai số đo. Có thể cần lưu độ không đảm bảo, độ phân giải và giới hạn sai số riêng.

## 7. Ví dụ Java 17: chuẩn hóa rồi mới tính tổng

Bài thực hành dùng Java Collections để kiểm tra, phân loại đầu vào và Java Stream API để gom nhóm/tổng hợp. Không đọc hoặc ghi nguồn ngoài; phần **Load** được mô phỏng bằng cách in kết quả. Mẫu này có thể mở rộng thành batch ETL.

Dữ liệu gồm tám dòng:

| Dòng | eventId | shipmentId | value | unit | Phân loại |
| ---: | --- | --- | ---: | --- | --- |
| 1 | E1 | A | 500 | g | 0,500 kg |
| 2 | E2 | A | 1.25 | kg | 1,250 kg |
| 3 | E3 | B | 750 | g | 0,750 kg |
| 4 | E4 | B | 0.25 | kg | 0,250 kg |
| 5 | E2 | A | 1.25 | kg | Bản gửi lại E2 |
| 6 | E5 | A | 10 | m | Đơn vị sai thứ nguyên |
| 7 | E6 | B | abc | g | Giá trị không parse được |
| 8 | E7 | B | -5 | g | Không hợp lệ theo miền giá trị |

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class MassNormalizationDemo {
    record RawItem(
        String eventId,
        String shipmentId,
        String quantityText,
        String unit
    ) {}

    record Item(
        String eventId,
        String shipmentId,
        BigDecimal kilograms
    ) {}

    record Issue(String eventId, String reason) {}

    // Quy tắc chính xác theo đơn vị chuẩn kilogram.
    private static final Map<String, BigDecimal> KG_PER_UNIT =
        Map.of(
            "g", new BigDecimal("0.001"),
            "kg", BigDecimal.ONE,
            "t", new BigDecimal("1000")
        );

    static Item normalize(RawItem raw) {
        if (raw == null || raw.eventId() == null
                || raw.shipmentId() == null
                || raw.quantityText() == null
                || raw.unit() == null) {
            throw new IllegalArgumentException("Missing field");
        }

        String eventId = raw.eventId().trim();
        String shipmentId = raw.shipmentId().trim();
        String unit = raw.unit().trim();

        if (eventId.isEmpty() || shipmentId.isEmpty()) {
            throw new IllegalArgumentException("Blank key");
        }

        BigDecimal factor = KG_PER_UNIT.get(unit);
        if (factor == null) {
            throw new IllegalArgumentException(
                "Unsupported mass unit: " + unit
            );
        }

        final BigDecimal value;
        try {
            value = new BigDecimal(raw.quantityText().trim());
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Invalid decimal");
        }

        BigDecimal kilograms = value.multiply(factor);
        if (kilograms.signum() <= 0 ||
                kilograms.compareTo(new BigDecimal("500")) > 0) {
            throw new IllegalArgumentException(
                "Mass outside (0, 500] kg"
            );
        }

        return new Item(eventId, shipmentId, kilograms);
    }

    public static void main(String[] args) {
        List<RawItem> input = List.of(
            new RawItem("E1", "A", "500", "g"),
            new RawItem("E2", "A", "1.25", "kg"),
            new RawItem("E3", "B", "750", "g"),
            new RawItem("E4", "B", "0.25", "kg"),
            new RawItem("E2", "A", "1.25", "kg"),
            new RawItem("E5", "A", "10", "m"),
            new RawItem("E6", "B", "abc", "g"),
            new RawItem("E7", "B", "-5", "g")
        );

        Map<String, RawItem> seen = new LinkedHashMap<>();
        List<Item> accepted = new ArrayList<>();
        List<Issue> issues = new ArrayList<>();
        int duplicates = 0;
        int invalid = 0;
        int conflicts = 0;

        for (RawItem raw : input) {
            try {
                Item item = normalize(raw);
                RawItem first = seen.putIfAbsent(item.eventId(), raw);
                if (first == null) {
                    accepted.add(item);
                } else if (first.equals(raw)) {
                    duplicates++;
                } else {
                    conflicts++;
                    issues.add(new Issue(
                        item.eventId(),
                        "Conflicting payload for eventId"
                    ));
                }
            } catch (IllegalArgumentException e) {
                invalid++;
                issues.add(new Issue(
                    raw == null ? "(null)" : raw.eventId(),
                    e.getMessage()
                ));
            }
        }

        // Chỉ cộng giá trị đã quy đổi và đã khử trùng lặp.
        Map<String, BigDecimal> totals = accepted.stream()
            .collect(Collectors.groupingBy(
                Item::shipmentId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Item::kilograms,
                    BigDecimal::add
                )
            ));

        System.out.println(
            "raw=" + input.size()
            + ", accepted=" + accepted.size()
            + ", replay=" + duplicates
            + ", invalid=" + invalid
            + ", conflict=" + conflicts
        );

        totals.forEach((shipment, totalKg) -> {
            // Quy tắc hiển thị của fixture: 3 chữ số thập phân.
            // Chỉ làm tròn tại đầu ra, không làm tròn từng kiện.
            String formatted = totalKg.setScale(
                3, RoundingMode.HALF_UP
            ).toPlainString();

            System.out.println(shipment + "=" + formatted + " kg");
        });

        issues.forEach(issue ->
            System.out.println(
                "Issue " + issue.eventId() + ": " + issue.reason()
            )
        );
    }
}
~~~

Đầu ra trọng tâm (danh sách Issue phía sau có ba dòng cho E5, E6 và E7):

~~~text
raw=8, accepted=4, replay=1, invalid=3, conflict=0
A=1.750 kg
B=1.000 kg
~~~

**Giải thích:**

1. Bản ghi E1 từ **500 g** được đổi thành **0,500 kg** trước khi cộng với E2 **1,25 kg**.
2. Bản ghi E3 **750 g** tương đương **0,750 kg**; cùng E4 **0,25 kg** tạo tổng B = **1,000 kg**.
3. Bản phát lại E2 bị loại theo eventId và payload, không làm tổng A tăng thêm 1,25 kg.
4. Dữ liệu có đơn vị **m** bị loại vì m là chiều dài, không thuộc đại lượng khối lượng đã khai báo.
5. Giá trị “abc” không parse thành BigDecimal; giá trị âm vi phạm hợp đồng **khối lượng kiện > 0** của bài thực hành.
6. Chỉ sau khi phân loại, chương trình mới dùng Stream API với **groupingBy** và **reducing** để tính tổng.

Ví dụ chỉ giữ Map phát lại trong bộ nhớ của một batch. Với luồng sự kiện dài, cần **state có lưu trữ bền vững, TTL và cơ chế replay**. Cơ chế nhận diện xung đột ở đây dựa trên raw payload; hệ thống thực tế có thể quy định so sánh **payload canonical** hoặc checksum theo hợp đồng, nhưng phải nhất quán và không che mất thay đổi nghiệp vụ.

### Thử tự kiểm tra

- Nếu đổi dòng E1 thành **0.5 kg** với cùng eventId nhưng trong một **snapshot khác**, tổng theo shipment A có đổi không? Không, giá trị vật lý giữ nguyên; nhưng payload raw có thay đổi. Phải quyết định đây là dữ liệu nguồn thay thế hay một event mới để lựa chọn chính sách dedup phù hợp.
- Nếu thêm kiện 1 tấn, hàm trên sẽ loại vì vượt ngưỡng **500 kg/kiện**, dù 1 t = 1000 kg là phép quy đổi đúng. **Quy đổi đúng** và **chấp nhận giá trị nghiệp vụ** là hai bước khác nhau.
- Nếu kết quả chỉ hiển thị một chữ số thập phân, tổng B có thể hiển thị 1,0 kg, nhưng dữ liệu nội bộ vẫn cần giữ độ chính xác tương ứng đầu vào.

## 8. Số học: vì sao cộng sau khi làm tròn có thể sai?

Giả sử ba khối lượng nhỏ là 0,004 kg mỗi kiện. Nếu làm tròn **từng kiện** xuống hai chữ số thập phân theo HALF_UP, mỗi giá trị thành 0,00 kg, tổng là **0,00 kg**. Nhưng tổng chính xác của ba kiện là 0,012 kg; nếu làm tròn **tổng sau cùng** tới hai chữ số thập phân thì thành **0,01 kg**.

\[
\operatorname{round}(a)+\operatorname{round}(b)
\neq \operatorname{round}(a+b)
\]

trong trường hợp tổng quát.

Khi designing hợp đồng:

- Xác định độ phân giải đo và precision/scale đủ cho cả **giá trị mỗi bản ghi** lẫn **tổng cộng nhiều bản ghi**.
- Chọn nơi làm tròn: lúc lưu bản ghi theo độ phân giải thiết bị, lúc áp phép toán nghiệp vụ, hay chỉ khi hiển thị. Không làm tròn chỉ vì một thao tác chuyển kiểu thuận tiện.
- Dùng đơn vị xuất bản đi kèm giá trị: giá trị “1,25” không có nhãn kg/g chưa đạt hợp đồng.
- Với các hệ số là phân số vô hạn khi biểu diễn decimal, chọn MathContext và kiểm thử mức sai số do quy đổi.
- Nếu quy đổi qua nhiều chặng A→B→C, nên kiểm tra sai khác so với A→C khi có rounding ở giữa.

### Tính trung bình và tỷ lệ

Nếu hai nguồn gửi khối lượng trung bình theo từng nhóm, **không nên lấy trung bình đơn giản của hai giá trị trung bình** khi kích thước nhóm khác nhau. Phải gộp tổng và số lượng:

\[
\bar{x}
=
\frac{\sum_i n_i\bar{x}_i}{\sum_i n_i}
\]

Sau đó quy đổi nếu phép quy đổi phù hợp với metric. Với một phép **affine** như đổi °C sang °F, trung bình của các nhiệt độ có cùng trọng số có thể được đổi sau khi tính trung bình nếu giữ đủ precision; nhưng **tổng nhiệt độ tuyệt đối** không nên được coi như một đại lượng có ý nghĩa. Nếu trọng số đo không đều, phải xác định trọng số hoặc khoảng thời gian áp dụng.

## 9. Join, grouping và các phép tính hợp thành

### 9.1. Join dữ liệu đo với bảng metadata

Trong hệ thống IoT, mỗi cảm biến có một mã nhưng không nhất thiết gửi mã đơn vị ở mọi bản ghi. Pipeline cần join với bảng cấu hình:

| sensorId | quantityType | unit | validFrom | validTo |
| --- | --- | --- | --- | --- |
| S1 | MASS | g | 2026-11-01T00:00Z | 2026-12-01T00:00Z |
| S2 | MASS | kg | 2026-11-01T00:00Z | 2026-12-01T00:00Z |
| S3 | TEMPERATURE | °C | 2026-11-01T00:00Z | 2026-12-01T00:00Z |

Nếu cảm biến S1 được thay từ cân gram sang cân kilogram giữa tháng, việc join mọi sự kiện lịch sử với **cấu hình hiện tại** có thể làm sai số đo cũ. Khi đó cần **temporal/as-of join** theo eventTime và khoảng hiệu lực của cấu hình.

**Không dùng một key chung chỉ vì cùng là số.** S1 và S3 có cùng numeric value không thể cộng với nhau; phải kiểm tra quantityType.

### 9.2. Diện tích, thể tích và tỷ lệ

Hệ số đổi đơn vị **phải lũy thừa theo bậc thứ nguyên**:

\[
1\ \mathrm{cm} = 0{,}01\ \mathrm{m}
\]

\[
1\ \mathrm{cm}^2 = (0{,}01)^2\ \mathrm{m}^2
= 0{,}0001\ \mathrm{m}^2
\]

\[
1\ \mathrm{cm}^3 = (0{,}01)^3\ \mathrm{m}^3
= 0{,}000001\ \mathrm{m}^3
\]

Dùng hệ số 0,01 của chiều dài trực tiếp cho diện tích cm² → m² sẽ sai gấp 100 lần. Với đơn vị hợp thành như km/h, g/L hoặc kg/m², phải xét tử số và mẫu số:

\[
1\ \mathrm{km/h}
=\frac{1000\ \mathrm{m}}{3600\ \mathrm{s}}
=\frac{5}{18}\ \mathrm{m/s}
\]

Một **rate** (tốc độ, đơn giá, tỷ suất) không nên được cộng như các giá trị độc lập nếu không biết trọng số và mẫu số. Ví dụ muốn gộp tốc độ xử lý trung bình giữa hai worker, tính **tổng số sự kiện chia tổng thời lượng thích hợp**, chứ không nhất thiết lấy trung bình đơn giản của throughput của hai worker.

## 10. Batch: chuẩn hóa theo snapshot có thể chạy lại

Một job batch xử lý file số đo ngày D nên có các pha:

1. **Chốt đầu vào:** File checksum hoặc offset range, thời gian cutoff, schema version, bảng unit conversion version.
2. **Parse và phân loại:** Chia thành accepted, filtered, replay, invalid, conflict theo các nhóm không chồng nhau đã quy định.
3. **Chuẩn hóa:** Parse BigDecimal, xác định quantityType, tra hệ số và đổi sang đơn vị chuẩn.
4. **Tính toán:** Lọc ngưỡng bằng canonical unit, join với dimension cùng mốc thời gian, group và aggregate.
5. **Đối soát:** So tổng sau quy đổi với bộ dữ liệu chuẩn; kiểm tra số dòng và các bất biến.
6. **Ghi kết quả:** Ghi staging, xác nhận chất lượng rồi publish/replace batch một cách nguyên tử hoặc bằng upsert phù hợp.
7. **Chạy lại:** Với cùng dữ liệu và quy tắc, kết quả không đổi, không phát sinh tổng trùng.

ETL có thể chuẩn hóa trong Java worker **trước khi load** bản ghi sạch. ELT có thể load raw gồm cả unit và quantityType vào kho dữ liệu, rồi dùng SQL/engine phía đích để chuẩn hóa trước khi tính aggregate. Dù biến đổi đặt ở đâu, các phép tính cuối cùng phải tuân theo **cùng hợp đồng đơn vị**.

### Ví dụ SQL minh họa cho ELT

Dữ liệu raw có event_id, shipment_id, quantity_text và unit_code. Cách viết TRY_CAST tùy hệ quản trị; ví dụ cần chỉnh theo engine thật và có thêm bước lưu quarantine.

~~~sql
WITH parsed AS (
    SELECT
        event_id,
        shipment_id,
        unit_code,
        TRY_CAST(quantity_text AS DECIMAL(24, 6)) AS quantity,
        CASE unit_code
            WHEN 'g'  THEN CAST(0.001 AS DECIMAL(12, 6))
            WHEN 'kg' THEN CAST(1     AS DECIMAL(12, 6))
            WHEN 't'  THEN CAST(1000  AS DECIMAL(12, 6))
            ELSE NULL
        END AS factor_kg
    FROM raw_items
    WHERE batch_id = :batch_id
),
normalized AS (
    SELECT
        event_id,
        shipment_id,
        quantity * factor_kg AS kilograms
    FROM parsed
    WHERE event_id IS NOT NULL
      AND shipment_id IS NOT NULL
      AND quantity > 0
      AND factor_kg IS NOT NULL
      AND quantity * factor_kg <= 500
),
deduplicated AS (
    -- Đây chỉ là ví dụ; trước khi chọn một dòng,
    -- cần kiểm tra event_id trùng có payload xung đột hay không.
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY event_id
               ORDER BY event_id
           ) AS rn
    FROM normalized
)
SELECT shipment_id, SUM(kilograms) AS total_kg
FROM deduplicated
WHERE rn = 1
GROUP BY shipment_id;
~~~

**Cảnh báo kỹ thuật đối với ví dụ SQL:** Việc dùng ORDER BY event_id cho nhiều dòng cùng event_id không tạo thứ tự ổn định giữa các bản ghi trùng, nên chỉ có ý nghĩa sau khi xác minh các dòng đó tương đương theo hợp đồng. Bước SQL cũng chưa hiện thực đầy đủ quarantine và kiểm tra conflict. Kiểu DECIMAL(24,6) chỉ là **giới hạn độ phân giải được chọn để minh họa**, có thể làm mất chi tiết nếu đầu vào chính xác hơn 6 chữ số thập phân; cần thiết kế precision/scale và kiểm tra overflow theo yêu cầu thực tế.

## 11. Streaming: đơn vị đo, cửa sổ và trạng thái

Trong streaming, số đo có thể đến liên tục từ các cảm biến hoặc nhà vận chuyển. Cần xử lý **event time**, thay đổi metadata, replay và trạng thái nhóm đang mở.

~~~mermaid
flowchart LR
    A["Events + eventTime"] --> B["Schema / unit metadata"]
    B --> C["Canonicalize quantity"]
    C --> D["Dedup / state theo eventId"]
    D --> E["Window theo event time"]
    E --> F["Aggregate bằng canonical unit"]
    F --> G["Upsert kết quả tạm / chốt"]
    B --> H["Invalid / quarantine"]
    D --> I["Checkpoint / restore"]
~~~

### 11.1. Window theo thời điểm nào?

Ví dụ ba khối lượng:

| Event | Event time | Arrival time | Khối lượng | Cửa sổ 5 phút theo event time |
| --- | --- | --- | --- | --- |
| E1 | 09:04:50 | 09:06:10 | 500 g = 0,500 kg | [09:00, 09:05) |
| E2 | 09:04:55 | 09:04:56 | 1 kg = 1,000 kg | [09:00, 09:05) |
| E3 | 09:05:00 | 09:05:01 | 250 g = 0,250 kg | [09:05, 09:10) |

Nếu nghiệp vụ tính theo **event time**, E1 thuộc cửa sổ đầu dù nhận sau E3. Ngay cả khi quy đổi khối lượng chính xác, tổng cửa sổ vẫn có thể thay đổi vì **dữ liệu đến muộn**.

- **Watermark** ước lượng tiến độ event time để quyết định kích hoạt/chốt cửa sổ theo chính sách, không bảo đảm mọi sự kiện đã tới.
- **Allowed lateness** quyết định E1 có được thêm vào kết quả đã công bố của cửa sổ đầu hay không.
- **State TTL** phải đủ để giữ dedup và state cửa sổ trong khoảng được phép replay/sửa; không giữ vô hạn nếu nguồn không giới hạn.
- **Provisional/final** phải có nghĩa rõ: kết quả lúc 09:05 có thể là tạm, kết quả đã chốt tuân theo cutoff và chính sách late event.

### 11.2. Nếu nguồn sửa một số đo đã gửi

Giả sử kiện P1 ban đầu được đo **1,2 kg** rồi được hiệu chỉnh thành **1,1 kg**. Nếu cả hai sự kiện đều được cộng, tổng bị tăng sai. Mô hình nghiệp vụ có thể cần:

1. Giữ state của **kiện P1** theo version.
2. Khi nhận version mới, xác định giá trị cũ **1,2 kg** và giá trị mới **1,1 kg** sau chuẩn hóa.
3. Rút ảnh hưởng cũ và thêm ảnh hưởng mới vào aggregate: delta = 1,1 − 1,2 = **−0,1 kg**.
4. Bỏ replay cùng version/payload, báo lỗi nếu cùng version có nội dung mâu thuẫn.
5. Xử lý số đo đến muộn hoặc event không đủ version theo hợp đồng nguồn.

Vì vậy, **dedup theo eventId** và **giữ trạng thái mới nhất theo parcelId** là hai trách nhiệm khác nhau. Quy đổi đơn vị phải diễn ra nhất quán trước khi so sánh và tính delta.

### 11.3. Backpressure và hệ thống phân tán

Nếu số đo đến nhanh hơn tốc độ transform hoặc ghi sink, queue có thể tăng. Dùng **backpressure**, giới hạn hàng đợi, điều chỉnh tốc độ đọc và quản lý số luồng xử lý để tránh tràn bộ nhớ. Đồng thời đo lag từ source → accepted → aggregated → published.

Khi chạy nhiều worker:

- Phải phân phối sự kiện theo khóa phù hợp nếu cần dedup hoặc state cho cùng parcelId.
- Partial aggregate từ các partition chỉ nên được cộng khi đã thống nhất **cùng quantityType, canonical unit, schema và ruleVersion**.
- Nếu một partition dùng factor version cũ còn partition khác dùng version mới, tổng chung có thể không nhất quán.
- Với phép cộng BigDecimal, cần bảo đảm miền giá trị/precision và xử lý kết quả ở ranh giới sink. Với phép chia hoặc xử lý floating point, thứ tự cộng/giảm độ chính xác có thể làm kết quả khác giữa các cách partition.
- Khi rebalance hoặc restart, khôi phục state, version của bảng đơn vị và tiến độ đọc **nhất quán** để không nhân đôi hoặc bỏ sót số đo.

## 12. Lỗi thường gặp và cách xử lý rõ ràng

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không có unit | Không biết giá trị thuộc g hay kg | Quarantine hoặc dùng default **đã được xác nhận trong hợp đồng nguồn** |
| Unit không thuộc quantityType | Ví dụ m trộn với kg | Từ chối, ghi “dimension mismatch” |
| Alias đơn vị không nhất quán | KG, Kg, kg có thể bị hiểu sai | Bảng alias có version; không chuyển chữ hoa/thường bừa bãi |
| Nhân sai hệ số | 1 cm² → 0,01 m² | Kiểm thử theo bậc thứ nguyên, ví dụ cm² → 0,0001 m² |
| Bỏ offset nhiệt độ | 32 °F bị coi là 17,78 °C | Phân biệt absolute temperature với temperature difference |
| Làm tròn sớm | Mất số lượng nhỏ khi cộng | Giữ precision khi normalize, làm tròn tại nơi hợp đồng yêu cầu |
| Dùng double cho số thập phân yêu cầu exact | Sai số biểu diễn tích lũy | Dùng BigDecimal/kiểu số nguyên có scale khi phù hợp |
| Hệ số phụ thuộc thời điểm bị xem như hằng | Báo cáo tỷ giá/CO₂e sai | Temporal join, nguồn/phiên bản hệ số |
| Replay cùng sự kiện | Tổng khối lượng tăng sai | Dedup, idempotent sink, checkpoint |
| Correction của cùng thực thể | Cộng cả cũ lẫn mới | State theo entityId/version, retract/add |
| Nguồn đổi đơn vị không báo | Hàng loạt giá trị lệch bậc | Theo dõi phân phối, cảnh báo drift và xác minh metadata |

Lỗi **dữ liệu** như unit không hợp lệ thường không thể tự sửa bằng retry liên tục. Lỗi **hạ tầng tạm thời** như kho hệ số không phản hồi có thể retry có giới hạn, backoff và cảnh báo. Đừng gộp hai nhóm lỗi này trong cùng cơ chế.

## 13. Kiểm chứng quy đổi bằng các bất biến

Một bộ kiểm chứng có ích phải độc lập với thứ tự triển khai:

| Kiểm thử | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Quy đổi khối lượng | 500 g | 0,500 kg |
| Tính đẳng trị | 1.000 g và 1 kg | Cùng giá trị canonical |
| Đơn vị thể tích | 1.000 mL | 1 L |
| Diện tích | 100 cm² | 0,01 m² |
| Nhiệt độ tuyệt đối | 32 °F | 0 °C |
| Độ chênh nhiệt độ | Chênh 18 °F | Chênh 10 °C |
| Sai đại lượng | 2 m trong pipeline MASS | Invalid, không vào sum |
| Số không hợp lệ | “abc” g | Invalid, có reason |
| Độ chính xác | 3 × 0,004 kg | Tổng 0,012 kg trước làm tròn |
| Replay | E2 xuất hiện hai lần y hệt | Chỉ tính một lần |
| Xung đột | Cùng eventId, payload khác | Phát hiện conflict |
| Correction | Kiện chuyển 1,2 → 1,1 kg | Aggregate giảm 0,1 kg |
| Late event | 09:04:50 đến sau 09:06 | Window theo event time và policy |
| Replay batch | Cùng input/snapshot/version | Cùng kết quả, không nhân đôi ở sink |

### Bất biến số lượng bản ghi

Khi mỗi dòng được phân loại vào đúng một nhóm:

\[
N_{\text{raw}}
=
N_{\text{accepted}} +
N_{\text{replay}} +
N_{\text{invalid}} +
N_{\text{conflict}} +
N_{\text{filtered}}
\]

Với fixture Java: **8 = 4 + 1 + 3 + 0 + 0**.

### Bất biến tổng đại lượng

Với số đo cộng được (như **khối lượng các kiện khác nhau**) và đơn vị chuẩn kg:

\[
\sum_{\text{shipment}} \mathrm{totalKg(shipment)}
=
\sum_{\text{accepted unique items}}\mathrm{massKg(item)}
\]

Với fixture Java: **1,750 + 1,000 = 2,750 kg**. Đừng áp dụng bất biến “cộng toàn bộ số đo” cho nhiệt độ tuyệt đối hoặc các dữ liệu chỉ biểu diễn nhiều lần đo của cùng một đối tượng.

### Kiểm tra round-trip

Với quy đổi không mất precision và hệ số không bằng 0, có thể thử:

\[
v_A \xrightarrow{\text{A→B}} v_B \xrightarrow{\text{B→A}} v'_A
\]

Giá trị cuối \(v'_A\) cần bằng \(v_A\) hoặc nằm trong **ngưỡng sai số được quy định** khi phép chia/làm tròn xảy ra. Kiểm tra round-trip riêng cho các giá trị biên, số rất lớn/nhỏ, âm (nếu đại lượng cho phép) và số có độ phân giải cao. Vòng chuyển đổi không chứng minh bảng hệ số đúng về vật lý nếu cả hai chiều cùng dùng một hệ số sai, nên cần thêm **điểm tham chiếu độc lập**.

### Kiểm tra vận hành

Theo dõi tỷ lệ unit không nhận diện, phần trăm bản ghi thiếu unit, giá trị canonical vượt ngưỡng, số lỗi theo nguồn, độ phân bố trước/sau quy đổi, độ trễ join hệ số, kết quả theo ruleVersion, thời gian xử lý và chênh lệch khi replay. Một thay đổi đột ngột như khối lượng trung vị tăng gấp 1.000 lần có thể cho thấy nguồn đổi từ kg sang g mà metadata chưa cập nhật.

## 14. Bài thực hành theo từng mức

### Bài 1 — Quy đổi và lọc

Tạo danh sách gồm 12 số đo khối lượng ở g/kg/t, cùng vài dòng sai đơn vị và giá trị. Dùng Java Collections để parse, kiểm tra miền và đổi sang kg. Chỉ giữ kiện **lớn hơn 1 kg** sau chuẩn hóa.

**Đạt khi:** Không so trực tiếp giá trị thô và mọi dòng bị loại đều có lý do.

### Bài 2 — Stream API và tổng hợp

Dùng Stream API để groupingBy shipmentId và reducing BigDecimal. Thêm một bản phát lại cùng eventId và một bản có cùng eventId nhưng payload khác.

**Đạt khi:** Total không đổi với replay hợp lệ; trường hợp conflict được báo rõ và có đối soát số lượng.

### Bài 3 — Chuyển đổi khác hệ số tuyến tính

Thêm dữ liệu nhiệt độ gồm °C, °F và K. Viết hàm phân biệt **nhiệt độ tuyệt đối** và **chênh nhiệt**, tính nhiệt độ trung bình theo quy tắc được công bố. Thử 32 °F, 0 °C và 273,15 K.

**Đạt khi:** Ba giá trị tuyệt đối cho cùng nhiệt độ chuẩn; không áp offset cho độ chênh nhiệt.

### Bài 4 — Join hệ số có hiệu lực theo thời gian

Thiết kế bảng metadata của cảm biến với unit và khoảng hiệu lực. Cho một sensor thay unit từ g sang kg. Dùng eventTime để chọn đúng phiên bản metadata; thử sự kiện đến muộn.

**Đạt khi:** Cùng một giá trị thô nhưng khác thời kỳ được giải thích đúng theo unit tại thời điểm sự kiện, không theo unit hiện tại.

### Bài 5 — Pipeline có phục hồi

Giả lập streaming với 2 partition, window 5 phút, một event đến muộn, một sự kiện sửa khối lượng cũ và một worker dừng trước khi xác nhận offset. Thiết kế state, dedup, retraction, checkpoint, idempotent sink và backpressure.

**Đạt khi:** Kết quả chốt khớp batch chuẩn trên cùng tập dữ liệu/cutoff; không tăng sai sau replay, có chứng cứ về metadata unit và ruleVersion.

## 15. Checklist trước khi xuất bản kết quả

- [ ] Mọi giá trị số đo có **đại lượng và đơn vị** xác định, hoặc chính sách xử lý thiếu rõ ràng.
- [ ] Canonical unit được chọn theo đại lượng, không trộn đại lượng khác nhau.
- [ ] Có bảng hệ số/alias được version hóa và kiểm tra trường hợp phụ thuộc thời gian.
- [ ] Phép chuyển đổi phân biệt tuyến tính, affine và chuyển đổi phụ thuộc ngữ cảnh.
- [ ] Độ phân giải nguồn, precision, scale, rounding, overflow được xác định.
- [ ] Lọc ngưỡng, sắp xếp, join và grouping dùng giá trị canonical khi cần so sánh số đo.
- [ ] Dedup theo eventId và correction theo entityId/version được phân biệt.
- [ ] Dữ liệu sai đơn vị, sai kiểu số, thiếu metadata được thống kê/quarantine.
- [ ] Batch có snapshot/version để chạy lại; streaming có event time, window, TTL và chính sách late event.
- [ ] Hệ phân tán bảo đảm mọi worker dùng cùng quy tắc và có checkpoint, retry, backpressure phù hợp.
- [ ] Có đối soát số lượng, tổng đại lượng và bộ tham chiếu độc lập để kiểm chứng quy đổi.
- [ ] Đầu ra cuối có nhãn đơn vị, timestamp/cutoff, ruleVersion và trạng thái provisional/final khi cần.

**Điểm cốt lõi:** Quy đổi đơn vị đo là **một phần của hợp đồng dữ liệu**, không phải phép nhân tùy tiện đặt trước câu lệnh SUM. Khi biết rõ thứ nguyên, hệ số, độ chính xác, metadata thời gian và chính sách lỗi, pipeline DATA_PROCESSING mới có thể chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp một cách nhất quán từ Java Collections/Stream API tới batch, streaming và hệ phân tán có khả năng phục hồi.
