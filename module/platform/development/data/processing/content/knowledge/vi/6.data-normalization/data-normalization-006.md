# Chuẩn hóa mã danh mục theo bảng đối chiếu

Trong một hệ thống xử lý dữ liệu, cùng một danh mục có thể được ghi bằng nhiều mã khác nhau tùy nguồn. Hệ thống bán hàng gửi `DT`, kho hàng gửi `PHONE`, ứng dụng chăm sóc khách hàng gửi `01`, còn dữ liệu nhập tay có thể chứa `điện thoại` hoặc ` dt `. Nếu gom nhóm hoặc join trực tiếp trên các giá trị thô, báo cáo doanh thu theo danh mục bị chia thành nhiều nhóm, các phép đối chiếu thất bại và kết quả tổng hợp khó kiểm chứng.

**Chuẩn hóa mã danh mục theo bảng đối chiếu** (reference mapping/lookup table) là quá trình đưa những giá trị nguồn về **mã danh mục chuẩn** đã được định nghĩa, bằng một bộ quy tắc rõ ràng và có khả năng truy vết. Bài học thuộc chương **Chuẩn hóa dữ liệu** của module **DATA_PROCESSING**. Nội dung liên hệ việc chuẩn hóa với pipeline lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời xem xét batch, streaming, xử lý phân tán, trạng thái, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị nguồn**, **khóa dùng để đối chiếu**, **mã danh mục chuẩn** và **tên hiển thị**.
2. Thiết kế bảng mapping với ràng buộc khóa, phạm vi nguồn, hiệu lực và phiên bản phù hợp.
3. Dùng Java Collections và Stream API để chuẩn hóa khóa, tạo index tra cứu, phát hiện mapping trùng và chuẩn hóa từng bản ghi.
4. Xây dựng chính sách cho mã không tìm thấy, mã không hợp lệ và mapping mơ hồ.
5. Chọn chiến lược join trong batch, streaming hoặc phân tán; đảm bảo khả năng tái lập kết quả.
6. Kiểm chứng tính đúng đắn của dữ liệu sau chuẩn hóa bằng bất biến, thống kê và ví dụ biên.

## 2. Vấn đề thực tế: nhiều mã nguồn cho một danh mục

Giả sử ba hệ thống gửi sự kiện bán hàng:

| Nguồn | Giá trị danh mục gốc | Mã danh mục chuẩn mong muốn |
|---|---|---|
| POS | `DT` | `PHONE` |
| POS | `điện thoại` | `PHONE` |
| POS | `MT` | `LAPTOP` |
| CRM | `01` | `PHONE` |
| CRM | `02` | `LAPTOP` |
| WMS | `PHONE` | `PHONE` |

Mã `01` **không có nghĩa cố định trên mọi hệ thống**: ở một nguồn khác, nó có thể đại diện cho danh mục khác. Vì vậy, tra cứu theo duy nhất `rawCode` có thể sai. Trong trường hợp này, **khóa tra cứu phải chứa cả nguồn**.

Một mô hình hợp lý gồm bốn lớp giá trị:

| Lớp | Ví dụ | Vai trò |
|---|---|---|
| Giá trị nguồn (`rawCode`) | `" dt "` | Giữ nguyên để đối soát, điều tra dữ liệu |
| Giá trị đã chuẩn hóa để tra cứu (`normalizedAlias`) | `"DT"` | Xóa khác biệt kỹ thuật được cho phép, như khoảng trắng đầu/cuối |
| Mã chuẩn (`canonicalCode`) | `"PHONE"` | Khóa nghiệp vụ dùng cho `groupBy`, `join`, báo cáo |
| Tên hiển thị (`displayName`) | `"Điện thoại"` | Thông tin giao diện; có thể đổi ngôn ngữ mà không đổi danh tính |

Đừng thay thế mã chuẩn bằng tên hiển thị. Tên như "Điện thoại" có thể được dịch, đổi cách viết hoặc đổi vì thương hiệu; một mã chuẩn ổn định giúp giữ quan hệ và lịch sử dễ quản lý hơn.

### Chuẩn hóa cú pháp khác với chuẩn hóa ngữ nghĩa

**Chuẩn hóa cú pháp** tạo khóa tra cứu thống nhất từ giá trị đầu vào, chẳng hạn bỏ khoảng trắng thừa ở đầu/cuối và thống nhất chữ hoa. **Chuẩn hóa ngữ nghĩa** dùng bảng đối chiếu để quyết định rằng `DT` và `điện thoại` cùng mang nghĩa `PHONE`.

Không thể chỉ dùng `toUpperCase()`, bỏ dấu hay thay ký tự để suy ra quan hệ danh mục: `MOBILE`, `PHONE`, `TABLET` có thể là những danh mục khác nhau theo quy tắc nghiệp vụ. Quan hệ tương đương phải được xác nhận trong bảng mapping.

## 3. Mô hình dữ liệu và hợp đồng bảng đối chiếu

Một bảng mapping tối thiểu nên có:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `sourceSystem` | Phạm vi mã nguồn | `POS` |
| `rawAlias` | Mã hoặc tên nguồn được chấp nhận | `dt` |
| `normalizedAlias` | Alias qua quy tắc chuẩn hóa đã thống nhất | `DT` |
| `canonicalCode` | Mã danh mục chuẩn | `PHONE` |
| `displayName` | Nhãn để hiển thị; không dùng làm khóa | `Điện thoại` |

Trong triển khai có lịch sử thay đổi, bổ sung `validFrom`, `validTo`, `mappingVersion`, trạng thái phê duyệt, người hoặc quy trình thay đổi, và thông tin nguồn gốc. Một bảng mã danh mục chuẩn riêng còn có thể lưu `canonicalCode`, tên, cấp cha và trạng thái còn hiệu lực.

**Các quy tắc dữ liệu cốt lõi:**

1. `sourceSystem`, `normalizedAlias` và `canonicalCode` không được rỗng với dòng mapping có hiệu lực.
2. Trong cùng một phiên bản hoặc một thời điểm, khóa `(sourceSystem, normalizedAlias)` chỉ có **một** ánh xạ hợp lệ. Hai dòng có cùng khóa nhưng trỏ tới hai mã chuẩn khác nhau là **mâu thuẫn**; không được chọn ngẫu nhiên.
3. Mọi `canonicalCode` trong mapping phải tồn tại trong danh mục chuẩn hợp lệ, trừ khi quy trình cho phép tạo mã mới có kiểm soát.
4. Các khoảng hiệu lực của cùng khóa không được chồng lấn nếu hệ thống chỉ cho phép một kết quả tại mỗi thời điểm.
5. Quy tắc chuẩn hóa alias phải được áp dụng **giống nhau cho dữ liệu nguồn và bảng mapping**; nếu chỉ chuẩn hóa một bên, join có thể bị trượt.
6. Mapping một-nhiều cần một khóa nghiệp vụ bổ sung hoặc quy tắc phân loại khác. Không ép một alias mơ hồ thành một mã chuẩn chỉ dựa vào thứ tự dòng.

Trong thực tế, khóa đủ có thể là `(tenantId, sourceSystem, fieldName, normalizedAlias)` thay vì chỉ `(sourceSystem, normalizedAlias)`, nếu cùng một hệ thống sử dụng các danh sách mã cho nhiều trường hoặc nhiều khách hàng.

### Khóa đối chiếu và ranh giới nghiệp vụ

Giả sử `A` có nghĩa là "Đồ điện tử" trong trường `department` nhưng là "Đang hoạt động" trong trường `status`. Nếu bảng đối chiếu chứa mã của cả hai trường, chỉ dùng `sourceSystem + A` sẽ tạo xung đột. Hãy định nghĩa rõ **loại mã/danh sách mã** ngay trong hợp đồng mapping, hoặc tách bảng theo miền nghiệp vụ.

## 4. Luồng xử lý khuyến nghị

```mermaid
flowchart TD
    A[Bản ghi nguồn kèm source và rawCode] --> B[Kiểm tra trường bắt buộc]
    B --> C[Chuẩn hóa khóa đối chiếu]
    C --> D[Tra bảng mapping theo nguồn và khóa]
    D --> E{Kết quả tra cứu}
    E -->|Đúng một mapping| F[Gắn canonicalCode và mappingVersion]
    E -->|Không tìm thấy| G[UNMAPPED: lưu lỗi hoặc chờ bổ sung]
    E -->|Mâu thuẫn| H[CONFLICT: từ chối mapping hoặc chặn batch]
    B -->|Thiếu khóa| I[INVALID_KEY: xử lý theo hợp đồng]
    F --> J[Gom nhóm, join, tổng hợp theo mã chuẩn]
    G --> K[Quan sát và đối soát]
    H --> K
    I --> K
    J --> K
```

Thứ tự các bước rất quan trọng. Ví dụ, nếu `filter` loại bản ghi không hợp lệ trước khi tính tỷ lệ mapping, **mẫu số** của chỉ số độ bao phủ phải phản ánh tập bản ghi đã lọc. Nếu phép `groupBy` chạy trước bước mapping, các alias cùng nghĩa đã bị chia thành những nhóm riêng; có thể gộp lại bằng bước bổ sung, nhưng công việc tăng và dễ sai khi các nhóm có ngữ nghĩa khác nhau.

**Nên giữ dấu vết:** `rawCode`, `normalizedAlias`, `canonicalCode`, `sourceSystem`, `mappingVersion` và `mappingStatus` (hoặc mã lỗi). Không nhất thiết giữ tất cả trong bảng báo cáo cuối, nhưng nên có dữ liệu đối soát và khả năng truy ngược nguồn đã được phê duyệt.

## 5. Định nghĩa quy tắc chuẩn hóa khóa trước khi lookup

Các thao tác thường dùng:

- Xác thực kiểu dữ liệu; mã số như `01` phải được giữ dưới dạng chuỗi để không biến thành `1`.
- Bỏ khoảng trắng đầu/cuối khi hợp đồng nguồn cho phép.
- Thống nhất cách viết hoa/thường bằng `Locale.ROOT` cho những mã không phân biệt hoa thường.
- Chuẩn hóa Unicode theo NFC nếu cần thống nhất cách biểu diễn ký tự tổ hợp; xem xét thử nghiệm trên dữ liệu thực trước khi đổi.
- Chỉ xử lý dấu gạch nối, dấu chấm, khoảng trắng bên trong, số 0 ở đầu hoặc dấu tiếng Việt nếu **có quy tắc nghiệp vụ xác nhận**.

Ví dụ, `" dt "` và `"DT"` có thể được coi là cùng alias. Nhưng `"A-B"` và `"AB"` không nên bị gộp chỉ vì một thuật toán xóa dấu gạch nối. Tương tự, tự động bỏ dấu từ `"má"` thành `"ma"` có thể tạo va chạm không mong muốn.

**Cần quan sát va chạm chuẩn hóa.** Nếu hai alias thô khác nhau biến thành cùng `normalizedAlias` nhưng trỏ đến hai danh mục, đó là vấn đề dữ liệu hoặc quy tắc; không thể sửa bằng `Map.put()` ghi đè âm thầm.

## 6. Ví dụ Java 17+: tra bảng đối chiếu bằng Collections và Stream API

Ví dụ dưới đây dùng một **snapshot mapping tĩnh** trong bộ nhớ, đủ để minh họa phép chuẩn hóa một-một theo `(sourceSystem, alias)`. Khi xây dựng index, chương trình chặn mapping trùng hoặc không hợp lệ. Với đầu vào thiếu mã và mã chưa được ánh xạ, chương trình trả trạng thái riêng để downstream xử lý; không tự gán thành `OTHER`.

```java
import java.text.Normalizer;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class CategoryMappingDemo {

    record Mapping(
            String sourceSystem,
            String rawAlias,
            String canonicalCode,
            String displayName
    ) {}

    record LookupKey(String sourceSystem, String normalizedAlias) {}

    record Event(
            long eventId,
            String sourceSystem,
            String rawCategoryCode,
            long amountCents
    ) {}

    enum MappingStatus { MAPPED, UNMAPPED, INVALID_KEY }

    record NormalizedEvent(
            long eventId,
            String sourceSystem,
            String rawCategoryCode,
            String normalizedAlias,
            String canonicalCode,
            long amountCents,
            MappingStatus mappingStatus
    ) {}

    // Hợp đồng demo: trim, NFC, không phân biệt hoa/thường.
    // Không tự xóa dấu tiếng Việt, dấu nối hoặc số 0 ở đầu.
    static String normalizeAlias(String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        String normalized = Normalizer.normalize(
                raw.strip(), Normalizer.Form.NFC);
        return normalized.toUpperCase(Locale.ROOT);
    }

    static Map<LookupKey, Mapping> buildIndex(
            List<Mapping> mappingRows
    ) {
        Map<LookupKey, Mapping> index = new HashMap<>();
        for (Mapping row : mappingRows) {
            String source = normalizeAlias(row.sourceSystem());
            String alias = normalizeAlias(row.rawAlias());

            if (source == null || alias == null
                    || row.canonicalCode() == null
                    || row.canonicalCode().isBlank()) {
                throw new IllegalArgumentException(
                        "Dòng mapping thiếu trường bắt buộc: " + row);
            }

            LookupKey key = new LookupKey(source, alias);
            Mapping previous = index.putIfAbsent(key, row);
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Mapping trùng hoặc mâu thuẫn tại " + key
                        + ": " + previous + " / " + row);
            }
        }
        return Map.copyOf(index); // Snapshot không cho phép thay đổi qua Map.
    }

    static NormalizedEvent normalizeEvent(
            Event event,
            Map<LookupKey, Mapping> mappingIndex
    ) {
        String source = normalizeAlias(event.sourceSystem());
        String alias = normalizeAlias(event.rawCategoryCode());
        if (source == null || alias == null) {
            return new NormalizedEvent(
                    event.eventId(), event.sourceSystem(),
                    event.rawCategoryCode(), alias, null,
                    event.amountCents(), MappingStatus.INVALID_KEY);
        }

        Mapping matched = mappingIndex.get(new LookupKey(source, alias));
        if (matched == null) {
            return new NormalizedEvent(
                    event.eventId(), event.sourceSystem(),
                    event.rawCategoryCode(), alias, null,
                    event.amountCents(), MappingStatus.UNMAPPED);
        }

        return new NormalizedEvent(
                event.eventId(), event.sourceSystem(),
                event.rawCategoryCode(), alias, matched.canonicalCode(),
                event.amountCents(), MappingStatus.MAPPED);
    }

    public static void main(String[] args) {
        List<Mapping> reference = List.of(
                new Mapping("POS", "dt", "PHONE", "Điện thoại"),
                new Mapping("POS", "điện thoại", "PHONE", "Điện thoại"),
                new Mapping("POS", "mt", "LAPTOP", "Máy tính xách tay"),
                new Mapping("CRM", "01", "PHONE", "Điện thoại"),
                new Mapping("CRM", "02", "LAPTOP", "Máy tính xách tay")
        );

        Map<LookupKey, Mapping> index = buildIndex(reference);
        List<Event> events = Arrays.asList(
                new Event(1, "POS", " dt ", 1_200),
                new Event(2, "POS", "Điện thoại", 500),
                new Event(3, "CRM", "01", 300),
                new Event(4, "POS", "XX", 400),
                new Event(5, "POS", null, 200)
        );

        List<NormalizedEvent> output = events.stream()
                .map(event -> normalizeEvent(event, index))
                .toList();

        // Chỉ tổng hợp các bản ghi đã ánh xạ thành công.
        Map<String, Long> totalsByCategory = new HashMap<>();
        for (NormalizedEvent event : output) {
            if (event.mappingStatus() == MappingStatus.MAPPED) {
                totalsByCategory.merge(
                        event.canonicalCode(), event.amountCents(),
                        Math::addExact);
            }
        }

        long mapped = output.stream().filter(e ->
                e.mappingStatus() == MappingStatus.MAPPED).count();
        long unmapped = output.stream().filter(e ->
                e.mappingStatus() == MappingStatus.UNMAPPED).count();
        long invalid = output.stream().filter(e ->
                e.mappingStatus() == MappingStatus.INVALID_KEY).count();

        output.forEach(System.out::println);
        System.out.println("Tổng theo mã chuẩn: " + totalsByCategory);
        System.out.printf(Locale.ROOT,
                "input=%d mapped=%d unmapped=%d invalid=%d%n",
                events.size(), mapped, unmapped, invalid);
    }
}
```

Điểm cần kiểm tra trong ví dụ:

- Hai alias `" dt "` và `"Điện thoại"` của POS đều thành `PHONE`, còn `"01"` của CRM thành `PHONE` nhờ phạm vi nguồn. Đầu ra hợp lệ được tổng hợp thành `PHONE = 2000` (đơn vị cent).
- Sự kiện có mã `XX` nhận `UNMAPPED`; sự kiện thiếu mã nhận `INVALID_KEY`. Hai sự kiện này vẫn xuất hiện ở danh sách kết quả để đối soát nhưng không được tính vào tổng theo danh mục chuẩn.
- Số lượng bản ghi là `input = 5`, `mapped = 3`, `unmapped = 1`, `invalid = 1`. Bất biến `5 = 3 + 1 + 1` được bảo toàn.
- `Map.copyOf(index)` tạo map không sửa được bằng thao tác thông thường; các `record Mapping` trong ví dụ cũng bất biến. Trong hệ thống thật, cần quản lý phiên bản snapshot bên ngoài.
- Một mapping trùng sau chuẩn hóa sẽ làm `buildIndex()` thất bại ngay. Đây là lựa chọn **fail-fast ở cấp cấu hình**, tránh lựa chọn kết quả dựa vào thứ tự của danh sách.

Độ phức tạp khi index có `M` dòng và dữ liệu có `N` sự kiện: trung bình `O(M)` để tạo bảng băm và `O(N)` để tra từng sự kiện, chưa kể chi phí xử lý chuỗi và kiểm tra đầu vào. Bộ nhớ cho index xấp xỉ `O(M)`; ví dụ lưu toàn bộ đầu ra thành `List` nên dùng thêm `O(N)`. Với dữ liệu lớn, nên xử lý và ghi kết quả **từng batch** hoặc theo record để tránh giữ toàn bộ đầu vào và đầu ra.

### Stream API và thay đổi mapping giữa chừng

`Stream.map()` hoạt động tốt khi dùng một bảng mapping không thay đổi trong suốt lượt xử lý. Nếu một thread cập nhật trực tiếp `HashMap` trong lúc các thread khác tra cứu, có thể xảy ra sai lệch và lỗi concurrency. Cách dễ kiểm chứng là xây dựng **snapshot hoàn chỉnh**, xác thực rồi công bố snapshot mới bằng một cơ chế thay thế nguyên tử và ghi rõ phiên bản được sử dụng. Không nên hiểu `Map.copyOf()` là công cụ đồng bộ cập nhật giữa nhiều thread; nó chỉ trả một map không cho phép sửa qua API.

## 7. Chiến lược xử lý giá trị không tìm thấy hoặc mâu thuẫn

Một pipeline cần xác định kết quả **trước khi đi vào tổng hợp**:

| Trạng thái | Ý nghĩa | Xử lý khả dụng |
|---|---|---|
| `MAPPED` | Tìm đúng một mapping hợp lệ | Gắn `canonicalCode`, tiếp tục pipeline |
| `UNMAPPED` | Khóa hợp lệ nhưng chưa có trong bảng đối chiếu | Ghi log/quarantine, yêu cầu bổ sung mapping, xử lý theo SLA |
| `INVALID_KEY` | Mã thiếu, rỗng hoặc sai định dạng | Chặn, loại có đếm, hoặc chuyển sang luồng dữ liệu lỗi |
| `CONFLICT` | Có nhiều mapping cùng khóa/phạm vi/hiệu lực | Từ chối publish bảng mapping, hoặc chặn job tùy chính sách |
| `EXPIRED` (nếu có hiệu lực thời gian) | Có alias trong bảng nhưng không hợp lệ tại thời điểm sự kiện | Chờ bổ sung lịch sử hoặc chuyển luồng đối soát |

**Không tự mặc định mọi mã lạ thành `OTHER`** nếu nghiệp vụ chưa quy định. Làm như vậy có thể biến lỗi dữ liệu thành một nhóm danh mục lớn, ảnh hưởng báo cáo và che mất tỷ lệ mapping lỗi. Nếu hợp đồng yêu cầu danh mục "Khác", hãy tách rõ `OTHER` có ý nghĩa nghiệp vụ với `UNMAPPED` có nghĩa là chưa biết quy tắc.

Ví dụ chính sách cho batch báo cáo doanh thu:

1. Đọc dữ liệu và mapping snapshot đã phê duyệt.
2. Kiểm tra xung đột mapping trước khi xử lý.
3. Chuẩn hóa từng sự kiện và ghi kết quả có trạng thái.
4. Chỉ tổng hợp `MAPPED`; thống kê số lượng/số tiền của `UNMAPPED` và `INVALID_KEY` trong báo cáo chất lượng.
5. Nếu tỷ lệ không ánh xạ vượt ngưỡng đã được nghiệp vụ phê duyệt, dừng publish báo cáo hoặc đánh dấu kết quả chưa đạt điều kiện.

Không dùng một ngưỡng chung cho mọi hệ thống: 0,1% mã lỗi có thể quá cao với đối soát tài chính nhưng chấp nhận được ở nguồn log thử nghiệm. Ngưỡng phải gắn với hậu quả nghiệp vụ và chất lượng nguồn.

## 8. Phiên bản và thời gian hiệu lực của bảng đối chiếu

Danh mục không bất biến. Doanh nghiệp có thể đổi mã, hợp nhất hoặc tách danh mục và cập nhật cách phân loại. Ví dụ:

| Nguồn | Alias | Mã chuẩn | Hiệu lực từ | Hiệu lực đến |
|---|---|---|---|---|
| POS | `ACC` | `ACCESSORY` | 2025-01-01 | 2026-01-01 |
| POS | `ACC` | `MOBILE_ACCESSORY` | 2026-01-01 | Không giới hạn |

Với khoảng hiệu lực **nửa mở**, điều kiện join là:

```text
mapping.validFrom <= event.eventTime
AND event.eventTime < mapping.validTo
```

Khi `validTo` không giới hạn, cần biểu diễn nhất quán bằng `null` được xử lý rõ hoặc giá trị sentinel đã định nghĩa. Một sự kiện tại đúng `2026-01-01T00:00:00` nằm trong mapping thứ hai, không nằm trong mapping thứ nhất. Ví dụ ngày tháng là minh họa; hệ thống thực phải quyết định múi giờ, độ chính xác và loại timestamp.

**Câu hỏi then chốt:** chuẩn hóa dựa trên **mã đúng tại thời điểm sự kiện** hay **danh mục hiện tại**? Đó là hai báo cáo có thể cho kết quả khác nhau. Không tự lấy mapping mới nhất cho dữ liệu quá khứ nếu yêu cầu tái lập kết quả lịch sử.

### Batch: khóa snapshot để có thể chạy lại

Khi xử lý lô, cố định `mappingVersion` hoặc snapshot đã phê duyệt cho toàn job. Log hoặc metadata kết quả phải chứa phiên bản cùng quy tắc chuẩn hóa, thời gian chạy và phạm vi dữ liệu. Nếu chạy lại cùng dữ liệu với cùng mapping version thì đầu ra chuẩn hóa phải có thể tái lập theo hợp đồng.

Nếu mapping đổi giữa hai lần chạy mà không lưu phiên bản, số liệu báo cáo có thể thay đổi dù dữ liệu nguồn không đổi, khiến việc đối soát trở nên khó khăn.

### Streaming: quản lý cập nhật khi job đang hoạt động

Với luồng liên tục, có thể cần cập nhật bảng đối chiếu mà không dừng job:

- Dùng **broadcast state** hoặc cache mapping cập nhật phiên bản theo cơ chế của framework để mọi worker nhìn thấy cùng một trạng thái logic theo quy tắc xác định.
- Đảm bảo bản cập nhật được áp dụng đầy đủ, không để worker đọc bảng mapping đang cập nhật dở.
- Quy định hành vi với sự kiện đến muộn: lookup theo `eventTime` và lịch sử mapping, hay theo mapping có hiệu lực tại `processingTime`? Phải nhất quán với yêu cầu nghiệp vụ.
- Khi có checkpoint/recovery, ghi và khôi phục phiên bản mapping hoặc trạng thái mapping tương ứng với tiến độ đã xử lý. Tránh khôi phục dữ liệu cũ rồi áp mapping mới một cách âm thầm.

Trong thực tế, **event-time lookup** cần giữ đủ lịch sử mapping theo khoảng hiệu lực; snapshot hiện tại không đủ cho mọi late event. Lượng state cần giới hạn theo chính sách lưu giữ, watermark và mức trễ được hỗ trợ.

## 9. Join dữ liệu sự kiện với bảng mapping

### 9.1. Join trong database hoặc hệ xử lý SQL

Khi dữ liệu và mapping đã có các cột khóa tra cứu chuẩn hóa, một phép `LEFT JOIN` thường thích hợp để giữ lại dòng không tìm thấy:

```sql
SELECT
    e.event_id,
    e.source_system,
    e.category_raw,
    m.canonical_code,
    CASE
        WHEN m.canonical_code IS NULL THEN 'UNMAPPED'
        ELSE 'MAPPED'
    END AS mapping_status
FROM events_normalized AS e
LEFT JOIN category_mapping AS m
    ON e.source_system = m.source_system
   AND e.category_alias_norm = m.alias_norm
   AND e.event_time >= m.valid_from
   AND (m.valid_to IS NULL OR e.event_time < m.valid_to);
```

Đây là **mẫu minh họa**: dữ liệu đầu vào đã được kiểm tra mã thiếu, và bảng mapping phải đảm bảo không có các khoảng hiệu lực chồng lấn. Nếu một event khớp **hai dòng mapping**, `LEFT JOIN` sẽ nhân đôi event và có thể nhân đôi doanh thu; việc kiểm tra khóa và khoảng thời gian trước join là bắt buộc. Các cú pháp timestamp, collation và index cần được điều chỉnh theo hệ quản trị cơ sở dữ liệu.

Khi có thể, tạo cột `alias_norm` từ cùng hợp đồng chuẩn hóa ở cả hai bảng và đánh index khóa join; liên tục gọi hàm chuyển đổi trên cột trong điều kiện join có thể làm kế hoạch truy vấn kém hiệu quả. Kiểm soát `NULL`, các khác biệt collation và kiểu dữ liệu đặc biệt ở từng DB.

### 9.2. Join phía ứng dụng bằng Map

Với bảng đối chiếu nhỏ và có thể vừa bộ nhớ, Java `HashMap<LookupKey, Mapping>` tạo phép lookup trung bình gần `O(1)` cho mỗi bản ghi. Điều này phù hợp dữ liệu tuần tự, batch nhỏ hoặc map được phát tán tới các worker.

Tuy nhiên, khi bảng mapping rất lớn, truyền toàn bộ tới từng worker có thể gây tốn RAM, thời gian khởi tạo hoặc network. Hãy cân nhắc join phân tán, keyed-state lookup, truy vấn reference store có cache và giới hạn số request. Không nên làm từng event gọi một truy vấn database từ xa nếu throughput lớn và độ trễ/connection pool có giới hạn.

### 9.3. Lưu ý về độ lệch khóa

Rất nhiều sự kiện có thể cùng mã nguồn `DT` hoặc cùng một mã không xác định. Nếu dùng `groupBy` hoặc shuffle theo khóa danh mục, một số partition có thể thành **hot partition**. Tách nhỏ khóa để tăng song song chỉ an toàn với phép xử lý có thể tổng hợp/gộp đúng. Với join mapping một-một, lựa chọn phát tán bảng nhỏ thường giúp tránh shuffle hàng triệu sự kiện theo khóa; với mapping lớn, vẫn cần đo phân bố và quyết định chiến lược cụ thể.

## 10. Chất lượng mapping và cách kiểm chứng

Các phép kiểm tra nên chạy **trước** khi publish bảng mapping và **sau** khi chuẩn hóa sự kiện.

### 10.1. Kiểm tra bảng đối chiếu

| Kiểm tra | Điều kiện | Nếu vi phạm |
|---|---|---|
| Trường bắt buộc | Nguồn, alias, mã chuẩn không rỗng | Từ chối mapping |
| Duy nhất khóa | Một `(source, alias_norm)` trong cùng hiệu lực chỉ có một kết quả | Báo xung đột, không chọn đại |
| Khóa chuẩn hợp lệ | Mã chuẩn có trong danh mục chuẩn | Sửa mapping hoặc cập nhật danh mục |
| Khoảng hiệu lực | Không chồng lấn đối với cùng khóa | Chỉnh mốc thời gian/phiên bản |
| Va chạm chuẩn hóa | Các alias bị gộp đều có cùng ý nghĩa theo quy tắc | Xem lại hàm chuẩn hóa hoặc mở rộng khóa |
| Phê duyệt phiên bản | Version đã được chốt, có ngày hiệu lực | Không publish snapshot chưa xác nhận |

Ví dụ SQL đơn giản để phát hiện khóa trùng trong một snapshot (đã chuẩn hóa sẵn alias):

```sql
SELECT source_system, alias_norm, COUNT(*) AS row_count
FROM category_mapping_snapshot
GROUP BY source_system, alias_norm
HAVING COUNT(*) > 1;
```

Truy vấn này chỉ tìm trùng **trong một snapshot**; với mapping có lịch sử cần kiểm tra **chồng lấn khoảng hiệu lực**, không chỉ đếm số dòng cùng khóa.

### 10.2. Đối soát số lượng và số tiền

Với tập dữ liệu không lọc hoặc loại trùng trước khi phân loại:

```text
totalInput = mapped + unmapped + invalid

totalAmountInput
  = totalAmountMapped + totalAmountUnmapped + totalAmountInvalid
```

Nếu có phân loại `CONFLICT` ở cấp sự kiện, phải bổ sung trạng thái đó vào đẳng thức, tránh tính lặp trạng thái. Khi quy trình loại trùng hoặc lọc trước mapping, tính bất biến trên **tập bản ghi sau đúng những bước đó**. Dùng đơn vị số nguyên hoặc `BigDecimal` cho tiền và kiểm soát làm tròn.

**Tỷ lệ bao phủ mapping** thường được tính như sau:

```text
mappingCoverage = mapped / eligibleInput * 100%
```

Trong đó `eligibleInput` phải được định nghĩa rõ: ví dụ các bản ghi hợp lệ có mã cần ánh xạ. Không tự trộn bản ghi lỗi cấu trúc vào mẫu số mà không ghi chú; nên báo riêng `invalidRate` và `unmappedRate`.

Các metrics có ích:

- Số lượng và tỷ lệ `MAPPED`, `UNMAPPED`, `INVALID_KEY` theo từng nguồn, danh mục và thời gian.
- Top alias chưa map, số tiền chưa map, sự thay đổi mapping coverage theo ngày/batch/window.
- Số khóa trùng, số khoảng hiệu lực chồng lấn, mapping không còn được dùng.
- `mappingVersion` đã xử lý và tỉ lệ các worker đang sử dụng version mong muốn.
- Độ trễ lookup, cache hit/miss, số lần retry và backlog khi nguồn mapping bị chậm.

### 10.3. Bộ ca kiểm thử thiết yếu

| Đầu vào | Kỳ vọng |
|---|---|
| `" dt "`, `"DT"` ở POS | Cùng `PHONE` nếu chuẩn hóa trim/uppercase được phê duyệt |
| `"01"` ở CRM và POS | Tra theo **nguồn**; không suy ra cùng mã chuẩn |
| `null`, `""`, toàn khoảng trắng | `INVALID_KEY` |
| `"XX"` chưa có mapping | `UNMAPPED`, bảo toàn mã thô |
| Mapping `"a"` và `"A"` trỏ hai mã chuẩn khác nhau | Bị chặn vì trùng khóa sau chuẩn hóa |
| Hai khoảng hiệu lực liên tiếp [A, B), [B, C) | Tại B chỉ khớp khoảng thứ hai |
| Hai khoảng hiệu lực chồng lấn | Bị phát hiện trước join để tránh nhân đôi kết quả |
| Mapping thay đổi sau một batch | Chạy lại với cùng snapshot vẫn cho kết quả cũ |
| Sự kiện đến muộn thuộc phiên bản cũ | Phân loại đúng theo chính sách thời gian đã chọn |

## 11. Những sai lầm thường gặp

1. **Dùng trực tiếp giá trị thô để `groupBy` hoặc join:** cùng một danh mục bị chia thành nhiều nhóm.
2. **Chỉ dùng `rawCode` làm khóa:** mã giống nhau nhưng ở nguồn hoặc trường khác nhau có thể mang nghĩa khác nhau.
3. **Tự suy mã chuẩn bằng cách bỏ dấu/xóa ký tự:** có thể gộp nhầm các danh mục khác nghĩa.
4. **Ghi đè khi `Map.put()` gặp khóa trùng:** chọn mapping theo thứ tự đọc mà không phát hiện mâu thuẫn.
5. **Dùng `INNER JOIN` mà không theo dõi mã lạ:** bản ghi không match bị rơi khỏi tập kết quả, làm sai tổng.
6. **Không chốt phiên bản mapping:** chạy lại cùng batch có thể sinh báo cáo khác.
7. **Dùng mapping hiện tại cho mọi sự kiện lịch sử:** bỏ qua ngày hiệu lực và chính sách event time.
8. **Gán tất cả mã lạ vào `OTHER`:** che lỗi chất lượng và tạo nhóm nóng không có ý nghĩa nghiệp vụ.
9. **Chỉ đếm số dòng hợp lệ mà không đối soát số tiền hoặc số bản ghi gốc:** lỗi join nhân đôi có thể bị bỏ qua.
10. **Cập nhật cache mapping trực tiếp khi nhiều worker đang đọc:** xuất hiện kết quả không nhất quán trong cùng batch/window.

## 12. Bài tập vận dụng

**Bài 1 — Thiết kế bảng mapping.** Nguồn POS có `"dt"` và `"điện thoại"`; CRM có `"01"`, trong khi nguồn ERP cũng có `"01"` nhưng chỉ "Dịch vụ". Hãy thiết kế các trường khóa đủ để ánh xạ đúng và giải thích vì sao chỉ dùng alias sẽ sai.

**Bài 2 — Kiểm tra xung đột.** Hai dòng mapping cùng nguồn POS có alias `"dt"` và `" DT "`, một dòng trỏ `PHONE`, dòng kia trỏ `TABLET`. Hãy mô tả điều gì xảy ra trong `buildIndex()` của ví dụ Java và cách nhóm dữ liệu cần xử lý trước khi publish.

**Bài 3 — SQL join.** Có 100.000 sự kiện và 1% không được ánh xạ. Hãy giải thích sự khác nhau giữa `INNER JOIN` và `LEFT JOIN` khi tổng hợp doanh thu. Đề xuất metrics để xác định số và giá trị tiền bị ảnh hưởng.

**Bài 4 — Lịch sử.** Mapping của `ACC` thay đổi từ ngày 2026-01-01. Một sự kiện phát sinh ngày 2025-12-31 nhưng được xử lý ngày 2026-01-02 nên dùng mapping nào nếu báo cáo theo danh mục tại ngày giao dịch? Hãy nêu điều kiện join và cách lưu phiên bản.

**Bài 5 — Streaming.** Hệ thống nhận 10.000 sự kiện/giây và bảng mapping thay đổi vài lần trong ngày. Hãy cân nhắc snapshot/broadcast state, quản lý sự kiện đến muộn, khả năng khôi phục từ checkpoint và cách tránh cập nhật nửa chừng.

**Bài 6 — Kiểm chứng.** Một batch có 1.000 dòng, trong đó 930 mapped, 50 unmapped và 20 invalid; tổng tiền đầu vào 4.000.000 cent. Viết các bất biến kiểm chứng số dòng và tổng tiền theo ba trạng thái. Giải thích tại sao phải theo dõi **số tiền unmapped**, không chỉ số dòng unmapped.

## 13. Ghi nhớ

Chuẩn hóa mã danh mục theo bảng đối chiếu là một phép **chuyển đổi ngữ nghĩa có hợp đồng rõ ràng**, không đơn thuần là sửa kiểu chữ. Một pipeline DATA_PROCESSING đáng tin cậy cần:

1. Chuẩn hóa alias nhất quán ở hai phía trước khi lookup.
2. Xác định khóa tra cứu đầy đủ và kiểm tra mapping duy nhất.
3. Giữ giá trị nguồn, mã chuẩn, trạng thái và phiên bản để truy vết.
4. Có chính sách minh bạch cho mã không hợp lệ, chưa map hoặc mâu thuẫn.
5. Cố định mapping theo lô hoặc quản lý lịch sử/phiên bản khi xử lý streaming.
6. Đối soát bản ghi, giá trị tổng hợp và chỉ số vận hành sau khi chuẩn hóa.

Khi những điều kiện này được đáp ứng, `groupBy`, `join` và các phép tổng hợp ở những bước sau có thể dùng mã chuẩn nhất quán, tránh mất bản ghi, gộp nhầm danh mục hoặc thay đổi kết quả không thể giải thích.
