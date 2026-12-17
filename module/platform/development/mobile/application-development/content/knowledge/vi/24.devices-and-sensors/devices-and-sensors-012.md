# Thiết kế luồng đồng bộ bước chân từ thiết bị đeo với Health Connect và HealthKit bằng dữ liệu thử

## 1. Bài toán: điện thoại và đồng hồ cùng đếm một quãng đi bộ

Ứng dụng minh họa **StepJournal** hiển thị tổng bước chân trong ngày cho một người dùng. Khi người dùng mang cả điện thoại lẫn đồng hồ, hai thiết bị có thể ghi nhận **cùng quãng thời gian**. Nếu ứng dụng cộng tất cả bản ghi trả về từ Android **Health Connect** hoặc iOS **HealthKit**, kết quả có thể cao hơn số bước mà sản phẩm muốn công bố. Nếu một ứng dụng đồng bộ gửi lại cùng một sample hai lần, tổng còn có thể tăng tiếp sau mỗi lần nạp.

Ngược lại, xóa hết dữ liệu điện thoại bất cứ khi nào ngày đó có bản ghi đồng hồ cũng sai: trong những khoảng chỉ điện thoại ghi, dữ liệu điện thoại vẫn cần được giữ. Vì vậy, phải làm rõ **sample identity, nguồn phát sinh, thời gian bao phủ, quyền đọc, quy tắc ưu tiên và khả năng chạy lại** trước khi nói đến tổng cuối.

Bài thuộc chương **Thiết bị và cảm biến** của học phần **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi học phần là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Bài tập ở đây tập trung **thiết kế luồng đọc, đối chiếu và đồng bộ bước chân từ điện thoại/thiết bị đeo bằng dữ liệu thử**; không phải hướng dẫn ứng dụng tự đo bước bằng raw accelerometer.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **một lần gửi trùng sample**, **hai nguồn đo cùng thời gian** và **hai khoảng chỉ chạm mép**.
2. Thiết kế khóa khử trùng theo **nguồn + mã mẫu**, giữ nguồn gốc và bảo vệ khỏi nhập lại.
3. Áp đúng chính sách **đồng hồ thắng khi hai nguồn cùng phủ trọn một khoảng**, nguồn duy nhất được giữ lại.
4. Tính chính xác **3.380 bước tổng thô duy nhất** và **2.480 bước sau ưu tiên** từ dữ kiện được giao.
5. Giải thích vì sao **chồng lấn một phần** không thể chia bước đều theo phút khi thiếu thời điểm thực của từng bước.
6. Thiết kế adapter đọc **Health Connect StepsRecord** trên Android và **HealthKit stepCount quantity sample** trên iOS.
7. Xử lý quyền đọc, nguồn được phép truy cập, giới hạn lịch sử, thay đổi/cắt quyền và trạng thái **không có dữ liệu ≠ 0 bước**.
8. Tạo luồng import idempotent, projection theo ngày, đồng bộ tăng dần, xử lý sample bị sửa/xóa và refresh khi app trở lại.
9. Viết unit test Kotlin/Swift bằng **cùng fixture** và kiểm thử thực tế trên thiết bị, không dựa vào dữ liệu sức khỏe cá nhân.

**Phạm vi dữ liệu:** Tất cả mẫu là **dữ liệu tổng hợp giả định** trong cùng một ngày và cùng múi giờ, theo **PRACTICE_CONTEXT id: doi-chieu-buoc-chan**. Khoảng thời gian **gồm đầu, loại cuối**: [start, end). Không suy đoán ngày, múi giờ, tên thiết bị thật, cảm biến cụ thể hay độ chính xác ngoài những gì đã cho. Các ca thử chồng lấn bổ sung là **tình huống độc lập**, không cộng vào bốn mẫu duy nhất của bài chính.

## 2. Dữ liệu thực hành gốc: giữ nguyên cả bản gửi trùng

Đây là tập input duy nhất được cung cấp cho bài chính; giữ **đúng** mã, thời điểm, nguồn và số bước:

~~~csv
source,sample_id,start,end,steps
phone,P1,07:00,07:10,900
watch,W1,07:00,07:10,960
watch,W1,07:00,07:10,960
phone,P2,07:10,07:20,700
watch,W2,07:20,07:30,820
~~~

| Dòng nhập | Nguồn | Mã mẫu | Khoảng [bắt đầu, kết thúc) | Bước | Diễn giải |
|---|---|---|---|---:|---|
| 1 | phone | P1 | [07:00, 07:10) | 900 | Điện thoại ghi 10 phút đầu. |
| 2 | watch | W1 | [07:00, 07:10) | 960 | Đồng hồ ghi đúng 10 phút đó. |
| 3 | watch | W1 | [07:00, 07:10) | 960 | **Bản gửi trùng cùng nguồn và mã mẫu** với dòng 2. |
| 4 | phone | P2 | [07:10, 07:20) | 700 | Điện thoại là nguồn duy nhất ở khoảng thứ hai. |
| 5 | watch | W2 | [07:20, 07:30) | 820 | Đồng hồ là nguồn duy nhất ở khoảng thứ ba. |

**Hai phép tính cần tách:**

- **Tổng năm dòng nhận về:** 900 + 960 + 960 + 700 + 820 = **4.340**, chỉ là tổng payload thô *có bản gửi trùng*, không phải chỉ số sức khỏe.
- **Tổng thô của bốn sample duy nhất:** 900 + 960 + 700 + 820 = **3.380**.
- **Tổng sau ưu tiên theo từng khoảng:** 960 + 700 + 820 = **2.480**.

Không được nhầm **4.340** với **3.380**; phép tính thứ nhất dùng năm dòng đầu vào, phép tính thứ hai đã khử gửi trùng. Và **3.380 chưa phải kết quả hiển thị**, vì phone/P1 và watch/W1 cùng bao phủ [07:00, 07:10).

## 3. Năm khái niệm phải tách biệt

| Khái niệm | Câu hỏi | Ví dụ với fixture |
|---|---|---|
| **Dòng nhập (delivery)** | Có bao nhiêu message được nhận? | 5 dòng, trong đó watch/W1 xuất hiện hai lần. |
| **Sample duy nhất** | Có bao nhiêu bản đo riêng theo khóa identity? | 4 mẫu: phone/P1, watch/W1, phone/P2, watch/W2. |
| **Khoảng bao phủ** | Mẫu nói về thời gian nào? | [07:00, 07:10), [07:10, 07:20), [07:20, 07:30). |
| **Ưu tiên nguồn** | Khi hai nguồn cùng phủ trọn một khoảng, dùng nguồn nào? | watch/W1 thắng phone/P1 cho khoảng đầu. |
| **Kết quả theo ngày** | Cộng những mẫu được chọn sau đối chiếu? | 2.480 bước nếu có đầy đủ dữ liệu được phép đọc. |

### 3.1. Trùng lần gửi khác trùng quãng vận động

**watch/W1** lặp lại **cùng source + sample_id**, vì thế đó là **cùng bản ghi được chuyển hai lần**. Trong khi đó, **phone/P1** và **watch/W1** có hai khóa khác nhau nhưng mô tả **cùng mười phút**; đây là **chồng dữ liệu giữa nguồn**, cần quy tắc ưu tiên thứ hai, không thể xử lý chỉ bằng unique key.

### 3.2. Số bước trong sample là số tích lũy cho khoảng

Sample **960 bước** cho [07:00, 07:10) không xác định chính xác phút nào có bao nhiêu bước, trừ khi source cung cấp thêm dữ liệu hạt mịn. Nếu chỉ biết tổng của cả khoảng, không thể tự chia 96 bước/phút để giải quyết mọi chồng lấn khác độ dài. **Không tạo dữ liệu có độ phân giải cao hơn dữ liệu gốc**.

### 3.3. Quy tắc sản phẩm không mặc nhiên là quy tắc nền tảng

**“Ưu tiên đồng hồ”** là **chính sách của bài thực hành**. Nó không mặc nhiên trùng với thuật toán Health Connect Aggregate API, thứ tự ưu tiên ứng dụng do người dùng cấu hình trong Health Connect, hay cách HealthKit thống kê bước từ nhiều nguồn. Nếu dùng tổng mà platform đã aggregate, không được ngầm tuyên bố sẽ cho đúng **2.480** theo fixture này. Cần chọn: **dùng kết quả tổng hợp platform** theo chính sách platform, hoặc **đọc sample có nguồn rồi tự đối soát** theo quy tắc đã nêu.

## 4. Khoảng thời gian dạng nửa mở [start, end)

Quy ước của bài: **bắt đầu được tính, kết thúc không được tính**.

~~~text
07:00         07:10         07:20         07:30
 |-------------|-------------|-------------|
 |  Interval 1 |  Interval 2 |  Interval 3 |
 [07:00,07:10) [07:10,07:20) [07:20,07:30)
~~~

- Mốc **07:10** thuộc khoảng [07:10, 07:20), **không** thuộc [07:00, 07:10).
- Hai khoảng **[07:00, 07:10)** và **[07:10, 07:20)** chỉ chạm mép, **không chồng lấn**.
- Hai khoảng **[07:05, 07:15)** và **[07:10, 07:20)** chồng lấn thật trên **[07:10, 07:15)**.
- So sánh thời gian sau khi đã chuẩn hóa vào cùng múi giờ/ngày; trong hệ thống thực cần lưu **Instant**, zone và phạm vi ngày người dùng chọn.

### 4.1. Công thức kiểm tra chồng lấn

Với hai khoảng [aStart, aEnd) và [bStart, bEnd), có chồng lấn khi:

~~~text
aStart < bEnd AND bStart < aEnd
~~~

Hai khoảng bằng nhau thỏa điều kiện trên; vì vậy nên **gộp cùng khoảng trước khi chọn ưu tiên**, sau đó phát hiện những khoảng **khác nhau mà vẫn giao nhau** để trả trạng thái cần đối soát.

### 4.2. Điều kiện dữ liệu đầu vào

Một sample hợp lệ theo bài phải có **source** nhận biết được, **sample_id** không rỗng, **start < end**, **steps** là số nguyên không âm và khoảng nằm trong phạm vi ngày đang xét theo quy ước fixture. Sample vượt ranh giới ngày cần chính sách riêng: **không phân bổ số bước theo tỷ lệ độ dài** chỉ vì thiếu timestamp của từng bước.

## 5. Khử gửi trùng: khóa là nguồn + mã mẫu

Theo PRACTICE_CONTEXT, hai lần nhận **watch/W1** cùng một dữ liệu phải được coi là **một sample**:

~~~text
dedupeKey(sample) = sample.source + "|" + sample.sample_id

phone|P1  -> giữ một dòng 900
watch|W1  -> giữ một dòng 960, bỏ delivery lặp
phone|P2  -> giữ một dòng 700
watch|W2  -> giữ một dòng 820
~~~

**Không dùng riêng sample_id** vì hai nguồn có thể vô tình có cùng ID. **Không dùng riêng start/end** vì phone/P1 và watch/W1 phải được giữ cả hai ở bước đầu để còn lựa chọn nguồn. **Không dùng số bước** làm identity; hai mẫu độc lập có thể cùng count.

### 5.1. Nếu cùng khóa nhưng nội dung khác thì sao?

Giả sử một lần nhập sau đó có **watch/W1** nhưng steps = 975. Đây **không phải** delivery lặp nguyên vẹn. Nền tảng có thể đã sửa/xóa/ghi lại sample hoặc upstream có lỗi. Phải có chính sách **update-by-version, reconciliation từ snapshot có thẩm quyền hoặc đánh dấu conflict**; không luôn âm thầm bỏ bản thứ hai hay cộng cả hai.

### 5.2. Phạm vi khóa trong database

Trong ứng dụng thật, khóa persistence có thể là **(profileID, provider, sourceID, sampleID)**, tránh trộn người dùng, store và namespace. Đối với fixture chỉ có hai nhãn **phone/watch**, yêu cầu khử trùng tính theo **source + sample_id** đúng nguyên văn. Định danh Health Connect/HealthKit thật cần được ánh xạ thành sampleID ổn định, không tự giả chúng có cùng dạng ID.

## 6. Phép đối chiếu chính xác ba khoảng của bài

Sau khi bỏ delivery lặp của W1, nhóm bốn sample theo cặp **[start, end)**:

| Khoảng | Mẫu điện thoại | Mẫu đồng hồ | Quyết định | Bước được chọn |
|---|---:|---:|---|---:|
| **[07:00, 07:10)** | P1 = 900 | W1 = 960 | **Ưu tiên đồng hồ** vì cùng phủ trọn khoảng. | **960** |
| **[07:10, 07:20)** | P2 = 700 | Không có | Chỉ có điện thoại. | **700** |
| **[07:20, 07:30)** | Không có | W2 = 820 | Chỉ có đồng hồ. | **820** |
| **Tổng** | | | **3 khoảng được giải quyết** | **2.480** |

**Kết quả chuẩn của fixture:** 960 + 700 + 820 = **2.480 bước**. Không thay bằng **900 + 700 + 820 = 2.420** (ưu tiên sai phone), cũng không dùng **3.380** (cộng trùng quãng) hoặc **4.340** (cộng cả delivery trùng).

### 6.1. Ưu tiên đồng hồ chỉ áp trên khoảng có đủ bằng chứng

Quy tắc đề cho áp dụng dễ dàng vì phone/P1 và watch/W1 có **cùng start/end chính xác**. Nó **không** cho phép suy diễn rằng chỉ cần ngày hôm đó có đồng hồ thì bỏ mọi bước điện thoại; do đó phone/P2 vẫn đóng góp **700**.

### 6.2. Nạp lại không được làm tăng tổng

Khi import lại cùng năm dòng, tập **khóa duy nhất** không đổi và projection ngày vẫn từ bốn sample đó, nên tổng **vẫn 2.480**. Kiểm thử nên assert cả **số hàng unique = 4** lẫn **daily total = 2.480** sau lần import thứ nhất, thứ hai và sau restart ứng dụng.

## 7. Minh họa pipeline đầy đủ

~~~mermaid
flowchart TD
    A["Health Connect adapter / Android"] --> N["Normalized StepSample"]
    I["HealthKit adapter / iOS"] --> N
    TEST["Fixture tổng hợp doi-chieu-buoc-chan"] --> N
    N --> VALID["Validate source, ID, time, steps, permission status"]
    VALID --> DEDUP["Khử trùng theo source + sample_id"]
    DEDUP --> GROUP["Nhóm theo [start,end)"]
    GROUP --> OVERLAP{"Khoảng khác nhau chồng lấn một phần?"}
    OVERLAP -- "Có" --> REVIEW["NeedsReconciliation, không chia đều bước"]
    OVERLAP -- "Không" --> PICK["Watch wins exact window; else only source"]
    PICK --> TOTAL["Tổng ngày có nguồn/provenance"]
    TOTAL --> STORE[("Local projection + import metadata")]
    STORE --> UI["Màn hình: bước, nguồn, trạng thái truy cập"]
    REVIEW --> UI
~~~

### 7.1. Phân ranh giới theo trách nhiệm

- **Adapter platform** đọc dữ liệu người dùng đã cho phép và chuẩn hóa sample, không tự gán ưu tiên sản phẩm.
- **Normalizer** lưu nguồn, id, start/end, số bước, metadata device/app, trạng thái quyền và nguồn dữ liệu.
- **Reconciler thuần** thực thi khử trùng và chính sách khoảng, trả ra tổng hoặc lý do chưa thể tính.
- **Repository** lưu raw/projection atomically, xử lý nạp lại, cập nhật/xóa sample và account scope.
- **ViewModel/UI** đọc kết quả đã cam kết và phân biệt **số bước hợp lệ, thiếu dữ liệu, thiếu quyền và lỗi đồng bộ**.

### 7.2. Một tổng ngày không chỉ là một số

Một **DaySummary** nên chứa ngày+zone, giá trị (nullable nếu chưa tính được), trạng thái tính toán, số sample nguồn, thời điểm đọc thành công, lý do chưa đầy đủ và phiên bản chính sách. Nếu không, UI có thể hiển thị **0 bước** khi thật ra quyền HealthKit chưa cấp hoặc quá trình Health Connect đọc bị lỗi.

## 8. Thuật toán tham chiếu: xác thực, khử trùng, gom khoảng, chọn nguồn

**Đối với bộ dữ liệu đã giao**, thuật toán an toàn và có thể kiểm thử là:

~~~text
INPUT: Các dòng sample đọc/nhập cho một ngày, một zone.
1. Xác thực từng dòng:
   - source là phone hoặc watch;
   - sample_id không rỗng;
   - start < end;
   - steps nguyên không âm;
   - tất cả cùng date/zone theo fixture.
2. Dedupe theo (source, sample_id):
   - cùng khóa + cùng payload: bỏ delivery lặp;
   - cùng khóa + payload khác: trả Conflict/NeedsReconciliation.
3. Group sample theo đúng (start, end).
4. Trong một group:
   - nếu có đúng 1 watch và <=1 phone: chọn watch;
   - nếu chỉ có đúng 1 phone: chọn phone;
   - nếu có nhiều sample độc lập cùng nguồn/cùng interval
     mà chưa có quy tắc: trả NeedsReconciliation.
5. Kiểm các interval khác group:
   - nếu giao nhau thật: trả NeedsReconciliation;
   - nếu chỉ chạm mép: cho phép cộng.
6. Cộng count đã chọn theo thứ tự interval.
7. Lưu projection và provenance atomically;
   lần nạp lại cùng dữ liệu phải cho cùng tập key và tổng.
~~~

### 8.1. Vì sao phải xử lý “nhiều sample cùng nguồn”?

Ví dụ có **hai sample watch khác ID** nhưng cùng [07:00, 07:10), và cả hai đều khác count. Quy tắc **“đồng hồ thắng điện thoại”** chưa nói nên chọn bản watch nào; không nên dùng **max()**, **bản ghi cuối** hoặc **cộng cả hai** một cách âm thầm. Với fixture, tình huống này không xảy ra; code sẽ báo cần quy tắc riêng.

### 8.2. Thứ tự tính không được quyết định kết quả

Nếu dữ liệu đến theo thứ tự **watch W2 → phone P2 → watch W1 → phone P1 → watch W1**, tổng vẫn là **2.480**. Thuật toán phải không phụ thuộc vào thứ tự network callbacks/DB rows; sort theo interval trước khi dựng projection để UI và audit ổn định.

### 8.3. Đừng làm tròn bước

Count là số nguyên. Không dùng Double để cộng count nguyên nếu chưa có lý do; cần kiểm giới hạn và overflow phù hợp khi tổng hợp dữ liệu lâu dài. Nếu platform cung cấp giá trị thống kê dạng số thực, validate ngữ nghĩa/đơn vị trước khi quy đổi chứ không cắt phần lẻ một cách mặc định.

## 9. Kotlin: mô hình dữ liệu thuần chạy được với cùng fixture

Ví dụ dùng **minuteOffset** chỉ để kiểm chính xác dữ kiện 07:00–07:30 trong **một ngày và một zone**. Tầng đọc Health Connect thật sẽ dùng **Instant + ZoneId**; không được dùng minuteOffset để merge dữ liệu qua nửa đêm, đổi múi giờ hoặc DST.

~~~kotlin
enum class StepSource { PHONE, WATCH }

data class StepSample(
    val source: StepSource,
    val sampleId: String,
    val startMinute: Int,
    val endMinute: Int,
    val steps: Long
) {
    val identity: Pair<StepSource, String>
        get() = source to sampleId

    val window: Pair<Int, Int>
        get() = startMinute to endMinute
}

val inputRows = listOf(
    StepSample(StepSource.PHONE, "P1", 420, 430, 900),
    StepSample(StepSource.WATCH, "W1", 420, 430, 960),
    StepSample(StepSource.WATCH, "W1", 420, 430, 960),
    StepSample(StepSource.PHONE, "P2", 430, 440, 700),
    StepSample(StepSource.WATCH, "W2", 440, 450, 820)
)
~~~

Trong ví dụ, **07:00 = 7 × 60 = 420 phút**, 07:10 = 430, 07:20 = 440 và 07:30 = 450. Đây là phép biểu diễn cho test fixture, không thay các timestamp có timezone khi lấy dữ liệu từ SDK.

### 9.1. Kiểu trả về biểu diễn cả trường hợp chưa tính được

~~~kotlin
data class SelectedInterval(
    val startMinute: Int,
    val endMinute: Int,
    val winningSource: StepSource,
    val winningSampleId: String,
    val steps: Long
)

sealed interface StepReconcileResult {
    data class Complete(
        val uniqueCount: Int,
        val rawUniqueTotal: Long,
        val selected: List<SelectedInterval>,
        val finalTotal: Long
    ) : StepReconcileResult

    data class NeedsRule(
        val reason: String
    ) : StepReconcileResult
}
~~~

**Complete** chỉ nói thuật toán đối soát đã xử lý được **tập sample đầu vào**. Nếu adapter không có quyền đọc hoặc chỉ nạp được một phần dữ liệu, caller **không được tạo Complete giả** từ list rỗng và nói kết quả sức khỏe của cả ngày là 0.

## 10. Kotlin: hàm reconcile không chia bước khi khoảng giao nhau

~~~kotlin
fun reconcileSteps(rows: List<StepSample>): StepReconcileResult {
    val unique = linkedMapOf<Pair<StepSource, String>, StepSample>()

    for (row in rows) {
        if (row.sampleId.isBlank() ||
            row.startMinute !in 0..1439 ||
            row.endMinute !in 1..1440 ||
            row.startMinute >= row.endMinute ||
            row.steps < 0
        ) {
            return StepReconcileResult.NeedsRule(
                "INVALID_INPUT"
            )
        }
        val previous = unique.putIfAbsent(row.identity, row)
        if (previous != null && previous != row) {
            return StepReconcileResult.NeedsRule(
                "DUPLICATE_ID_DIFFERENT_PAYLOAD"
            )
        }
    }

    val byWindow = unique.values.groupBy { it.window }
    val selected = mutableListOf<SelectedInterval>()

    for ((window, group) in byWindow) {
        // Bài này chưa định nghĩa xử lý nhiều sample độc lập
        // của cùng một nguồn trên cùng khoảng.
        if (group.count { it.source == StepSource.PHONE } > 1 ||
            group.count { it.source == StepSource.WATCH } > 1
        ) {
            return StepReconcileResult.NeedsRule(
                "MULTIPLE_SAMPLES_SAME_SOURCE_AND_WINDOW"
            )
        }

        val chosen = group.firstOrNull {
            it.source == StepSource.WATCH
        } ?: group.singleOrNull {
            it.source == StepSource.PHONE
        } ?: return StepReconcileResult.NeedsRule("EMPTY_WINDOW")

        selected += SelectedInterval(
            startMinute = window.first,
            endMinute = window.second,
            winningSource = chosen.source,
            winningSampleId = chosen.sampleId,
            steps = chosen.steps
        )
    }

    val ordered = selected.sortedWith(
        compareBy<SelectedInterval> { it.startMinute }
            .thenBy { it.endMinute }
    )
    var maxEnd = Int.MIN_VALUE
    for (interval in ordered) {
        if (interval.startMinute < maxEnd) {
            return StepReconcileResult.NeedsRule(
                "PARTIAL_OR_NESTED_OVERLAP"
            )
        }
        maxEnd = maxOf(maxEnd, interval.endMinute)
    }

    return try {
        val raw = unique.values.fold(0L) { sum, row ->
            Math.addExact(sum, row.steps)
        }
        val final = ordered.fold(0L) { sum, row ->
            Math.addExact(sum, row.steps)
        }
        StepReconcileResult.Complete(
            uniqueCount = unique.size,
            rawUniqueTotal = raw,
            selected = ordered,
            finalTotal = final
        )
    } catch (_: ArithmeticException) {
        StepReconcileResult.NeedsRule("COUNT_OVERFLOW")
    }
}
~~~

**Giới hạn và giải thích:**

- **Math.addExact** phù hợp với mẫu Kotlin/JVM; dự án Android cần kiểm API/desugaring tương ứng minSdk nếu dùng trực tiếp trong runtime. Có thể thay bằng kiểm overflow trong domain.
- Hàm cố ý **không hỗ trợ đoạn có interval chồng lấn một phần hoặc lồng nhau**. Nó trả mã chưa có quy tắc thay vì tưởng có thể tính chính xác bằng phép chia thời lượng.
- Sau khi group các khoảng giống hệt, **maxEnd** được dùng để kiểm chồng lấn các interval khác nhau, kể cả trường hợp một khoảng dài bao nhiều khoảng nhỏ.
- Phần trên là **mẫu sư phạm** cho một ngày và chỉ có hai nguồn. Trong dữ liệu thật, adapter cần bổ sung day/zone, provider IDs, sample revisions và quyền đọc.

### 10.1. Phát hiện khoảng lồng nhau bằng maxEnd

Khi các khoảng được sort theo start, một khoảng dài có thể phủ nhiều khoảng ngắn. Nếu chỉ kiểm **end của hàng ngay trước**, có thể bỏ sót: [07:00, 07:30), [07:05, 07:10), [07:15, 07:20). Vì vậy, **code ở trên đã dùng maxEnd**:

~~~kotlin
var maxEnd = Int.MIN_VALUE
for (interval in ordered) {
    if (interval.startMinute < maxEnd) {
        return StepReconcileResult.NeedsRule(
            "PARTIAL_OR_NESTED_OVERLAP"
        )
    }
    maxEnd = maxOf(maxEnd, interval.endMinute)
}
~~~

**Bắt buộc giữ maxEnd** khi mở rộng dữ liệu. Có thể dùng O(n²) pairwise cho fixture nhỏ; maxEnd O(n) sau sort đáp ứng cả interval lồng nhau.

### 10.2. Cách đọc hàm trên cho fixture

Sau khử trùng, unique.size = **4**. Group [420, 430) có PHONE/P1 và WATCH/W1 nên chọn **W1=960**. Group [430, 440) chỉ có **P2=700**. Group [440, 450) chỉ có **W2=820**. Các group không giao nhau vì cùng tuân nửa mở. raw = **3.380**, final = **2.480**.

## 11. Kotlin/JUnit: kiểm cả dedupe, priority và re-import

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class StepReconciliationTest {
    @Test
    fun fixtureYields2480AndIsOrderIndependent() {
        val first = reconcileSteps(inputRows)
            as StepReconcileResult.Complete

        assertEquals(4, first.uniqueCount)
        assertEquals(3380L, first.rawUniqueTotal)
        assertEquals(2480L, first.finalTotal)
        assertEquals(
            listOf(960L, 700L, 820L),
            first.selected.map { it.steps }
        )
        assertEquals(
            listOf("W1", "P2", "W2"),
            first.selected.map { it.winningSampleId }
        )

        val shuffled = reconcileSteps(inputRows.reversed())
            as StepReconcileResult.Complete
        assertEquals(first.finalTotal, shuffled.finalTotal)
        assertEquals(first.selected, shuffled.selected)
    }

    @Test
    fun sameDeliveryCanBeImportedAgainWithoutIncrease() {
        val once = reconcileSteps(inputRows)
            as StepReconcileResult.Complete
        val again = reconcileSteps(inputRows + inputRows)
            as StepReconcileResult.Complete

        assertEquals(4, again.uniqueCount)
        assertEquals(once.rawUniqueTotal, again.rawUniqueTotal)
        assertEquals(once.finalTotal, again.finalTotal)
    }

    @Test
    fun partialOverlapMustNotBeSplitByDuration() {
        val rows = listOf(
            StepSample(StepSource.PHONE, "P3", 420, 435, 1200),
            StepSample(StepSource.WATCH, "W3", 430, 440, 900)
        )
        val result = reconcileSteps(rows)
        assertTrue(result is StepReconcileResult.NeedsRule)
        assertEquals(
            "PARTIAL_OR_NESTED_OVERLAP",
            (result as StepReconcileResult.NeedsRule).reason
        )
    }

    @Test
    fun identicalIdentityButChangedPayloadIsNotIgnored() {
        val rows = listOf(
            StepSample(StepSource.WATCH, "W1", 420, 430, 960),
            StepSample(StepSource.WATCH, "W1", 420, 430, 975)
        )
        val result = reconcileSteps(rows)
        assertEquals(
            "DUPLICATE_ID_DIFFERENT_PAYLOAD",
            (result as StepReconcileResult.NeedsRule).reason
        )
    }
}
~~~

### 11.1. Test “nạp lại” ở hai cấp

**Test pure function** ở trên chứng minh thêm cùng dữ liệu vào input không tăng tổng. **Repository integration test** còn cần chứng minh import lại vào database thật giữ **bốn khóa unique**, không tạo hai lần record W1; projection được rebuild hoặc upsert đúng transaction. Hai test kiểm hai lỗi khác nhau.

### 11.2. Test source name và sampleId collision

Thêm một sample **phone/W1** có cùng mã W1 với watch/W1 nhưng ở khoảng độc lập. Dedupe key phải giữ cả hai vì khác source. Nếu interval của hai mẫu lại trùng nhau, **priority theo nguồn** mới quyết định chọn watch; không được loại phone/W1 chỉ vì hai mẫu cùng tên ID.

## 12. Phép đối chiếu độc lập bằng Swift thuần

Để tránh sai lệch giữa hai nền tảng, có thể port cùng thuật toán như một **pure Swift module**. Mẫu rút gọn dưới đây nhấn mạnh dữ liệu thử và kết quả, không gọi HealthKit:

~~~swift
import Foundation

enum SourceKind: String, Hashable {
    case phone, watch
}

struct StepRow: Equatable {
    let source: SourceKind
    let sampleID: String
    let startMinute: Int
    let endMinute: Int
    let steps: Int
}

struct StepResult: Equatable {
    let uniqueCount: Int
    let rawUniqueTotal: Int
    let finalTotal: Int
    let chosenIDs: [String]
}

enum ReconcileError: Error {
    case invalidInput
    case conflictingDuplicateID
    case ambiguousSameSource
    case overlappingIntervals
}

func reconcile(_ input: [StepRow]) throws -> StepResult {
    var unique: [String: StepRow] = [:]
    for row in input {
        guard !row.sampleID.isEmpty,
              (0..<1440).contains(row.startMinute),
              (1...1440).contains(row.endMinute),
              row.startMinute < row.endMinute,
              row.steps >= 0 else {
            throw ReconcileError.invalidInput
        }
        let key = row.source.rawValue + "|" + row.sampleID
        if let previous = unique[key] {
            guard previous == row else {
                throw ReconcileError.conflictingDuplicateID
            }
        } else {
            unique[key] = row
        }
    }

    let grouped = Dictionary(
        grouping: Array(unique.values),
        by: { [$0.startMinute, $0.endMinute] }
    )
    var chosen: [StepRow] = []
    for (_, group) in grouped {
        let phones = group.filter { $0.source == .phone }
        let watches = group.filter { $0.source == .watch }
        guard phones.count <= 1, watches.count <= 1 else {
            throw ReconcileError.ambiguousSameSource
        }
        if let watch = watches.first {
            chosen.append(watch)
        } else if let phone = phones.first {
            chosen.append(phone)
        }
    }
    chosen.sort {
        $0.startMinute == $1.startMinute
            ? $0.endMinute < $1.endMinute
            : $0.startMinute < $1.startMinute
    }

    var maxEnd = Int.min
    for row in chosen {
        if row.startMinute < maxEnd {
            throw ReconcileError.overlappingIntervals
        }
        maxEnd = max(maxEnd, row.endMinute)
    }

    return StepResult(
        uniqueCount: unique.count,
        rawUniqueTotal: unique.values.reduce(0) { $0 + $1.steps },
        finalTotal: chosen.reduce(0) { $0 + $1.steps },
        chosenIDs: chosen.map(\.sampleID)
    )
}

let fixture: [StepRow] = [
    .init(source: .phone, sampleID: "P1",
          startMinute: 420, endMinute: 430, steps: 900),
    .init(source: .watch, sampleID: "W1",
          startMinute: 420, endMinute: 430, steps: 960),
    .init(source: .watch, sampleID: "W1",
          startMinute: 420, endMinute: 430, steps: 960),
    .init(source: .phone, sampleID: "P2",
          startMinute: 430, endMinute: 440, steps: 700),
    .init(source: .watch, sampleID: "W2",
          startMinute: 440, endMinute: 450, steps: 820)
]

let result = try reconcile(fixture)
assert(result.uniqueCount == 4)
assert(result.rawUniqueTotal == 3380)
assert(result.finalTotal == 2480)
assert(result.chosenIDs == ["W1", "P2", "W2"])
~~~

**Cẩn trọng:** ví dụ Swift dùng Int và phép cộng trực tiếp để giữ code dễ học; sản phẩm phải kiểm **overflow**, mapping timestamp theo timezone và data-version. Kết quả cuối cần cùng semantics với Kotlin, bao gồm các nhánh chưa xác định chứ không chỉ test happy path.

## 13. Health Connect và HealthKit là kho dữ liệu sức khỏe, không phải cảm biến trực tiếp

**Health Connect** trên Android là nền tảng lưu/chia sẻ dữ liệu sức khỏe/thể dục giữa các ứng dụng có sự cho phép của người dùng. **HealthKit** trên iOS cung cấp cơ chế lưu trữ và truy vấn dữ liệu sức khỏe của người dùng. Cả hai có thể chứa bước chân **được ghi từ nhiều ứng dụng hoặc thiết bị**; chúng **không** bảo đảm đồng hồ đang kết nối trực tiếp khi ứng dụng thực hiện query.

| Câu hỏi | Android Health Connect | Apple HealthKit |
|---|---|---|
| Loại dữ liệu cần đọc | **StepsRecord** và metadata | **HKQuantityTypeIdentifier.stepCount**; thường là HKQuantitySample. |
| Trường khoảng thời gian | startTime, endTime | startDate, endDate. |
| Số bước | StepsRecord.count | quantity.doubleValue(for: HKUnit.count()). |
| ID sample | metadata.id và có thể có clientRecordId | HKObject.uuid. |
| Nguồn ứng dụng | metadata.dataOrigin | sourceRevision.source. |
| Thông tin thiết bị | metadata.device nếu có | HKObject.device nếu có. |
| Truy vấn tổng | aggregate(COUNT_TOTAL) | HKStatisticsQuery/CollectionQuery. |
| Đọc mẫu chi tiết | readRecords + phân trang | HKSampleQuery hoặc anchored object query. |
| Đồng bộ thay đổi | Changes API với changes token khi được phép/hỗ trợ, hoặc refresh window | HKAnchoredObjectQuery nhận sample mới/xóa, observer query tùy điều kiện. |
| Quyền riêng tư | Permission đọc Steps kiểm được theo API Health Connect | HealthKit **không tiết lộ trực tiếp việc đọc bị từ chối**, xem mục 19. |

### 13.1. Vì sao không gọi SensorManager trực tiếp để đọc dữ liệu đồng hồ?

**SensorManager.TYPE_STEP_COUNTER** hoặc **TYPE_STEP_DETECTOR** cung cấp tín hiệu từ cảm biến mà nền tảng thiết bị hiện tại hỗ trợ, không tự đọc được toàn bộ lịch sử bước chân của đồng hồ Wear OS, Apple Watch hoặc mọi app fitness. Nếu bài yêu cầu hợp nhất lịch sử nhiều nguồn, phải dùng **Health Connect/HealthKit** hoặc hợp đồng của provider thích hợp, với permission và data provenance.

### 13.2. Đồng bộ từ đồng hồ có độ trễ

Một mẫu đồng hồ ghi lúc 07:00–07:10 có thể đến store điện thoại lúc 07:35 hoặc muộn hơn. Kết quả ngày có thể **thay đổi sau khi đã hiển thị**. UI có thể cho biết **lần đọc gần nhất** và khả năng đồng bộ chưa đầy đủ; không hứa kết quả trong store đã là toàn bộ dữ liệu của mọi thiết bị vào đúng giây hiện tại.

### 13.3. Xem xét các nguồn chưa được xác minh

Một record có metadata.device.type hoặc HKDevice không rõ vẫn có thể hợp lệ, nhưng không đủ bằng chứng để xếp **watch** hay **phone**. Chính sách ở bài dùng hai nhãn chắc chắn do fixture cung cấp; trong production, cần nguồn phân loại đáng tin hoặc đánh dấu **UNKNOWN_SOURCE** và không âm thầm coi unknown là phone để tính 2.480.

## 14. Android: kiểm Health Connect có khả dụng trước khi yêu cầu quyền

Trước khi đọc bước, phải xác minh Health Connect SDK/provider khả dụng trên thiết bị và cấu hình ứng dụng phù hợp.

~~~kotlin
import android.content.Context
import androidx.health.connect.client.HealthConnectClient

sealed interface HealthConnectAvailability {
    data object Ready : HealthConnectAvailability
    data object Unavailable : HealthConnectAvailability
    data object ProviderUpdateRequired : HealthConnectAvailability
}

fun inspectHealthConnect(
    context: Context
): HealthConnectAvailability {
    return when (HealthConnectClient.getSdkStatus(context)) {
        HealthConnectClient.SDK_AVAILABLE ->
            HealthConnectAvailability.Ready
        HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED ->
            HealthConnectAvailability.ProviderUpdateRequired
        else ->
            HealthConnectAvailability.Unavailable
    }
}
~~~

**Điều kiện triển khai:** cần dependency **androidx.health.connect:connect-client** tương thích, target SDK/manifest đúng và provider cài/khả dụng theo OS. Trên một số Android release Health Connect là thành phần hệ thống, trên các release khác có thể cần provider phù hợp. **SDK_AVAILABLE chỉ là điều kiện khởi tạo client**, không phải quyền READ_STEPS hoặc bằng chứng dữ liệu đã có.

### 14.1. Không tự nhận quyền chỉ vì Health Connect đã cài

Một ứng dụng có thể được cài trên thiết bị có Health Connect nhưng người dùng chưa cấp quyền đọc bước. Mở store hoặc khởi tạo client không phải bước xin quyền; không gọi readRecords rồi coi lỗi truy cập là **0**.

### 14.2. Phân loại trạng thái provider

Nếu unavailable hoặc cần cập nhật provider, UI hiển thị **Health Connect không khả dụng/cần cập nhật** và lộ trình mở tài liệu/cài đặt hợp lệ khi phù hợp. Nếu app có bản ghi trước đó đã được người dùng cho phép giữ offline, có thể hiển thị **cache với nhãn chưa làm mới**, không nói vừa đọc bước mới từ provider.

## 15. Android: khai báo và xin quyền đọc bước chân

Health Connect bảo vệ từng loại dữ liệu; để đọc Steps cần permission **READ_STEPS** trong manifest và xin phép người dùng theo API.

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.health.READ_STEPS" />

    <application>
        <!-- Activity/intent-filter/chính sách Health Connect
             cần cấu hình theo SDK và quy định phát hành. -->
    </application>
</manifest>
~~~

**Không thêm WRITE_STEPS** nếu ứng dụng chỉ đọc và tính tổng để hiển thị. Không đồng nhất permission Health Connect với **ACTIVITY_RECOGNITION** của cảm biến Android hoặc quyền sức khỏe iOS; chúng là các hệ quyền riêng.

### 15.1. Kiểm permission tại thời điểm đọc

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.StepsRecord

suspend fun hasReadStepsPermission(
    client: HealthConnectClient
): Boolean {
    val readSteps = HealthPermission.getReadPermission(
        StepsRecord::class
    )
    return readSteps in client.permissionController
        .getGrantedPermissions()
}
~~~

**Health Connect cho phép kiểm tập permission được cấp**, nhưng người dùng có thể thu hồi sau đó. Ngay trước lần đọc, kiểm lại; bắt **SecurityException hoặc lỗi permission phù hợp** nếu bị thu hồi giữa kiểm và read. Một số phiên bản hỗ trợ permission đọc lịch sử và đọc nền riêng; không mặc định READ_STEPS đủ cho mọi năm dữ liệu hay tác vụ nền.

### 15.2. Xin quyền bằng Activity Result contract

~~~kotlin
import androidx.activity.ComponentActivity
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.StepsRecord

class StepPermissionActivity : ComponentActivity() {
    private val readSteps = HealthPermission.getReadPermission(
        StepsRecord::class
    )

    private val requestPermissions =
        registerForActivityResult(
            PermissionController.createRequestPermissionResultContract()
        ) { granted ->
            if (readSteps in granted) {
                // Yêu cầu đọc thật sẽ được điều phối ở repository.
                onCanAttemptStepRead()
            } else {
                showPermissionRequiredState()
            }
        }

    private fun onStepReadSelected() {
        // Sau khi đã kiểm SDK/provider và giải thích mục đích.
        requestPermissions.launch(setOf(readSteps))
    }

    private fun onCanAttemptStepRead() {}
    private fun showPermissionRequiredState() {}
}
~~~

**Lưu ý:** đoạn này chỉ minh họa hợp đồng xin quyền, chưa có navigation/layout và không tự lấy dữ liệu. Trong production cần kiểm lại permission khi activity resume/sync, xử lý người dùng từ chối và chuyển sang trang quản lý quyền khi phù hợp. Lời gọi **granted** trong callback phản ánh kết quả lần yêu cầu đó, không phải quyền bất biến mãi về sau.

## 16. Android: đọc raw StepsRecord và giữ nguồn gốc

Để áp **chính sách ưu tiên đồng hồ của bài** cho từng sample, cần biết từng khoảng và nguồn tương ứng. **readRecords(StepsRecord)** cho dữ liệu chi tiết, còn **aggregate(COUNT_TOTAL)** trả tổng đã qua semantics của Health Connect. Hai đường không thay thế nhau nếu cần đối chiếu chính xác theo một policy tùy chỉnh.

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import java.time.Instant

data class RawAndroidSteps(
    val healthConnectID: String,
    val originPackage: String,
    val start: Instant,
    val end: Instant,
    val steps: Long,
    val deviceType: Int?
)

suspend fun readRawAndroidSteps(
    client: HealthConnectClient,
    start: Instant,
    end: Instant
): List<RawAndroidSteps> {
    val output = mutableListOf<RawAndroidSteps>()
    var nextPage: String? = null

    do {
        val response = client.readRecords(
            ReadRecordsRequest(
                recordType = StepsRecord::class,
                timeRangeFilter = TimeRangeFilter.between(start, end),
                pageToken = nextPage
            )
        )
        output += response.records.map { record ->
            RawAndroidSteps(
                healthConnectID = record.metadata.id,
                originPackage = record.metadata.dataOrigin.packageName,
                start = record.startTime,
                end = record.endTime,
                steps = record.count,
                deviceType = record.metadata.device?.type
            )
        }
        nextPage = response.pageToken
    } while (!nextPage.isNullOrEmpty())

    return output
}
~~~

**Phải đọc đủ trang trước khi đánh dấu một window là đã nạp thành công.** Ví dụ không tự kiểm READ_STEPS; caller đã thực hiện bước đó và vẫn phải bắt lỗi đọc/quota/permission/hủy tác vụ. Nếu một page lỗi, trả **Incomplete/Error** thay vì xuất danh sách phần đầu rồi tính một tổng “đã hoàn thành”.

### 16.1. Không tự gán source=watch dựa trên tên package

**DataOrigin.packageName** cho biết ứng dụng/nguồn dữ liệu theo semantics Health Connect; nó **không bảo đảm** từng record được ghi trên điện thoại hay đồng hồ. Thông tin **metadata.device?.type** có thể hỗ trợ nhận diện nhưng có thể thiếu hoặc không đáng tin cho mọi provider. Khi ánh xạ thành **StepSource.WATCH/PHONE**, cần quy tắc/độ tin cậy đã được product xác minh. Nếu không thể xác minh, giữ trạng thái **UnknownSource** thay vì gán bừa.

### 16.2. Những thay đổi đối với bước ghi ngay trên Android

Theo tài liệu Health Connect được kiểm tra trong bối cảnh **tháng 12/2026**, attribution của bước do Android ghi trên thiết bị có thể dùng **synthetic package name theo thiết bị** thay vì package **android** truyền thống. Do đó hardcode package android là phone là quy tắc dễ hỏng. Ưu tiên đọc metadata và dùng mapper theo contract phiên bản/nhà cung cấp, kiểm dữ liệu trên thiết bị thật.

### 16.3. Chỉ đọc lịch sử có quyền

Health Connect áp phạm vi thời gian đọc dữ liệu theo permission và phiên bản; truy cập dữ liệu cũ có thể cần **READ_HEALTH_DATA_HISTORY** hay khả năng tương đương được SDK hỗ trợ. Nếu phép đọc vượt phạm vi, không coi missing records là **0 bước** và không trộn số bước có được của 30 ngày gần đây với tổng một ngày xa hơn mà không đánh dấu thiếu dữ liệu.

## 17. Android: dùng Aggregate API khi muốn chính sách của nền tảng

Nếu yêu cầu sản phẩm là **“hiển thị số bước Health Connect đã tổng hợp”** thay vì **“watch thắng khi hai nguồn cùng phủ đúng khoảng”**, nên cân nhắc aggregate để tận dụng deduplication và priority của hệ thống.

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.time.TimeRangeFilter
import java.time.Instant

suspend fun readHealthConnectStepTotal(
    client: HealthConnectClient,
    start: Instant,
    end: Instant
): Long? {
    val response = client.aggregate(
        AggregateRequest(
            metrics = setOf(StepsRecord.COUNT_TOTAL),
            timeRangeFilter = TimeRangeFilter.between(start, end)
        )
    )
    return response[StepsRecord.COUNT_TOTAL]
}
~~~

**Không ép null thành 0 trong adapter nếu UI cần phân biệt dữ liệu không có/chưa xác minh với một tổng 0 đã được kiểm chứng.** Health Connect Aggregate API có thể xử lý dữ liệu chồng lấn theo **thứ tự ưu tiên ứng dụng do người dùng cấu hình**; không tự suy ra rằng chính sách đó luôn “watch thắng” hay kết quả sẽ bằng 2.480 của fixture.

### 17.1. Hai phép tính có thể khác nhau mà không phải bug

| Trường hợp | Cách tính | Có được tự nhận bằng 2.480? |
|---|---|---|
| Fixture theo **policy đề bài** | Raw normalized → dedupe source+ID → watch cho exact window | **Có, bắt buộc.** |
| Health Connect **aggregate** từ dữ liệu sức khỏe thật | Health Connect quyết định tổng theo API, priority và store | **Không.** |
| Chỉ raw StepsRecord rồi cộng hết | Cộng mọi bản gốc theo thời gian | **Không**, có nguy cơ trùng nguồn. |
| HealthKit StatisticsQuery tổng mặc định | Theo semantics HealthKit của những sample phù hợp | **Không**, không mặc định chính sách này. |

### 17.2. UI nên ghi rõ phương pháp

Nếu ứng dụng đưa ra hai số, dùng nhãn **“Tổng từ Health Connect”** và **“Tổng sau đối chiếu theo ưu tiên đồng hồ”** cùng chú giải, không đặt chúng cạnh nhau như hai số đều được OS xác minh theo cùng phương pháp.

## 18. iOS: bật HealthKit capability và kiểm môi trường

Trên iOS, ứng dụng cần **HealthKit capability/entitlement** phù hợp với ký ứng dụng, cung cấp **NSHealthShareUsageDescription** mô tả mục đích đọc dữ liệu và chỉ yêu cầu đúng loại cần sử dụng. Ứng dụng **chỉ đọc bước** không nên xin quyền ghi dữ liệu bước chân nếu không có nhu cầu thực.

~~~swift
import HealthKit

enum HealthKitAvailability {
    case available(HKHealthStore)
    case unsupportedDevice
}

func inspectHealthKit() -> HealthKitAvailability {
    guard HKHealthStore.isHealthDataAvailable() else {
        return .unsupportedDevice
    }
    return .available(HKHealthStore())
}
~~~

**isHealthDataAvailable() không có nghĩa quyền đọc đã được cấp.** HealthKit có thể không khả dụng trên một số loại thiết bị hoặc môi trường simulator, và khả năng sử dụng thật có thể chịu chính sách bảo mật/thiết bị. Nếu không khả dụng, không gửi query và không tạo ngày có 0 bước giả.

### 18.1. Xin đúng kiểu dữ liệu

~~~swift
import HealthKit

func requestStepReadAccess(
    store: HKHealthStore,
    completion: @escaping (Result<Void, Error>) -> Void
) {
    guard let stepType = HKObjectType.quantityType(
        forIdentifier: .stepCount
    ) else {
        completion(.failure(StepAccessError.unsupportedType))
        return
    }

    store.requestAuthorization(
        toShare: [],
        read: Set([stepType])
    ) { requestCompleted, error in
        if let error {
            completion(.failure(error))
        } else if requestCompleted {
            completion(.success(()))
        } else {
            completion(.failure(StepAccessError.requestFailed))
        }
    }
}

enum StepAccessError: Error {
    case unsupportedType
    case requestFailed
}
~~~

**Cực kỳ quan trọng:** callback **requestCompleted=true chỉ nói HealthKit đã xử lý yêu cầu authorization**, không chứng minh người dùng đã cho quyền **đọc** dữ liệu bước. Không dùng **HKHealthStore.authorizationStatus(for:)** để kết luận “đã được phép đọc” vì API đó báo **quyền chia sẻ/ghi**, không lộ kết quả đọc do chính sách riêng tư.

### 18.2. Quyền chỉ đọc và quyền chỉ ghi khác nhau

Nếu ứng dụng chỉ truy vấn bước, toShare là tập rỗng và read có stepCount. Nếu app vừa đọc vừa ghi sample riêng, phải lý giải riêng quyền ghi và kiểm trạng thái lưu đúng API. Không thêm các kiểu nhạy cảm khác như nhịp tim, giấc ngủ, vị trí hay clinical data vào permission request chỉ vì chúng có sẵn trong SDK.

## 19. HealthKit không tiết lộ trực tiếp khi người dùng từ chối quyền đọc

Một điểm khác biệt quan trọng giữa hai nền tảng:

- **Health Connect** cung cấp API lấy tập permission đã được cấp; app có thể biết khi **READ_STEPS chưa có** và đưa ra UI yêu cầu quyền.
- **HealthKit** cố ý **không thông báo trực tiếp việc người dùng từ chối quyền đọc một loại dữ liệu**. Khi không được đọc, truy vấn có thể trả một tập rỗng hoặc chỉ thấy dữ liệu do ứng dụng của chính bạn đã ghi, khiến app không thể khẳng định Health store thật sự trống.

Do đó, với HealthKit, **“query không trả mẫu” không có nghĩa “người dùng đi 0 bước”**, cũng không được tự đổi thành **“người dùng đã từ chối quyền”** vì có thể thật sự không có sample.

### 19.1. Trạng thái truy cập mang tính quan sát được

| Quan sát trên HealthKit | Điều app biết chắc | Điều app không được khẳng định |
|---|---|---|
| HealthKit không khả dụng | Nền tảng/store không hỗ trợ đường truy cập trong môi trường này | Người dùng đi 0 bước. |
| Authorization request callback thành công | Lời yêu cầu quyền đã được xử lý | Quyền đọc stepCount chắc chắn granted. |
| Query trả sample có nguồn | Có thể đọc các sample trả về | Đã đọc toàn bộ mọi nguồn ngoài phạm vi hạn chế. |
| Query trả rỗng | Không có **sample nhìn thấy được** khớp query | Không có bước trong thực tế hoặc quyền đọc chắc chắn bị từ chối. |
| Query error | Lỗi được báo theo API | Người dùng không hoạt động thể chất. |

### 19.2. Cách hiển thị hữu ích nhưng trung thực

Thay vì **“0 bước”** trên một ngày không có sample đọc được và quyền không kiểm chứng, hiển thị **“Chưa có dữ liệu bước chân có thể đọc”**, kèm đường hướng dẫn người dùng kiểm quyền Health trong Settings nếu họ muốn. Nếu sản phẩm cung cấp 0 theo quy ước thống kê nội bộ cho một ngày đã được xác minh không có sample quan sát được, phải **ghi rõ phạm vi/nguồn và hạn chế**, không diễn giải như số bước thực của người dùng.

### 19.3. Không suy luận từ những quyền ghi khác

Nếu authorizationStatus(for: .stepCount) nói app được **sharingAuthorized**, điều đó chỉ nói về **quyền ghi** của data type và không chứng minh **đọc**. Đây là một lỗi logic có khả năng làm UI tự đánh dấu “đã có quyền bước chân” dù HealthKit cố tình không cung cấp tín hiệu này.

## 20. iOS: đọc raw HKQuantitySample để áp quy tắc của fixture

HealthKit có thể trả sample kiểu **HKQuantitySample** với startDate, endDate, quantity và metadata nguồn. Adapter đọc raw nên **giữ thông tin nhận dạng và nguồn**, không cộng ngay thành một con số trong callback.

~~~swift
import HealthKit
import Foundation

struct RawIOSSteps {
    let healthKitUUID: UUID
    let sourceBundleID: String
    let deviceName: String?
    let start: Date
    let end: Date
    let numericCount: Double
}

func readRawIOSSteps(
    store: HKHealthStore,
    start: Date,
    end: Date,
    completion: @escaping (Result<[RawIOSSteps], Error>) -> Void
) {
    guard let stepType = HKObjectType.quantityType(
        forIdentifier: .stepCount
    ) else {
        completion(.failure(StepAccessError.unsupportedType))
        return
    }

    // Không dùng .strictStartDate/.strictEndDate ở đây:
    // cần thấy sample giao với cửa sổ để phát hiện partial overlap.
    let predicate = HKQuery.predicateForSamples(
        withStart: start,
        end: end,
        options: []
    )
    let query = HKSampleQuery(
        sampleType: stepType,
        predicate: predicate,
        limit: HKObjectQueryNoLimit,
        sortDescriptors: nil
    ) { _, samples, error in
        if let error {
            completion(.failure(error))
            return
        }
        let result = (samples ?? [])
            .compactMap { $0 as? HKQuantitySample }
            .map { sample in
                RawIOSSteps(
                    healthKitUUID: sample.uuid,
                    sourceBundleID: sample.sourceRevision
                        .source.bundleIdentifier,
                    deviceName: sample.device?.name,
                    start: sample.startDate,
                    end: sample.endDate,
                    numericCount: sample.quantity.doubleValue(
                        for: HKUnit.count()
                    )
                )
            }
        completion(.success(result))
    }
    store.execute(query)
}
~~~

**Adapter cố ý giữ numericCount dạng Double** để tầng validate kiểm là giá trị hữu hạn, không âm và số nguyên theo bước trước khi chuyển Long. Không ép Double thành Int bằng cách cắt phần lẻ mà không xét provider semantics. Callback có thể chạy ngoài Main; cập nhật ViewModel/SwiftUI phải chuyển về MainActor, kiểm session/owner nếu người dùng chuyển tài khoản.

### 20.1. Chọn source=phone/watch là công việc mapping riêng

**sourceRevision.source** biểu diễn nguồn ứng dụng; **HKDevice** có thể bổ sung thiết bị ghi mẫu nhưng không phải mọi sample đều có metadata thiết bị đầy đủ. HealthKit cũng có thể nhận dữ liệu từ app bên thứ ba. Không gán source=WATCH chỉ vì tên ứng dụng chứa “Watch”, hoặc từ giả định mọi HKQuantitySample trên iPhone đều do iPhone đếm.

### 20.2. Cần giữ sample UUID

Định danh **HKObject.uuid** giúp phát hiện một sample được đọc lại trong nhiều query hoặc qua lần đồng bộ. Với fixture, **watch/W1** có khóa của bài; với HealthKit thật, adapter ánh xạ **(HealthKit provider, source mapping, uuid)** thành identity của local store. Khi một sample bị xóa khỏi HealthKit, cần xử lý tombstone/anchored changes hoặc re-fetch được phép để projection không còn đếm mẫu đã bị xóa.

### 20.3. Một sample băng qua ranh giới ngày

Nếu sample có [23:58, 00:05), một query cho ngày có thể lấy record giao với hai ngày. Vì **không biết từng bước xảy ra lúc nào**, không được tự phân chia theo 2/7 và 5/7 khi policy đề bài yêu cầu tránh suy đoán. Phải **định nghĩa quy tắc ngày** được chấp nhận hoặc dùng thống kê platform theo contract, đồng thời đánh dấu bộ dữ liệu raw chưa thể giải theo chính sách custom.

## 21. iOS: StatisticsQuery thuận tiện, nhưng không mặc nhiên theo watch-first

Nếu yêu cầu chỉ là số bước mà **HealthKit tổng hợp** cho một khoảng, có thể dùng **HKStatisticsQuery** với tùy chọn **cumulativeSum**:

~~~swift
import HealthKit
import Foundation

func readHealthKitStatisticalTotal(
    store: HKHealthStore,
    start: Date,
    end: Date,
    completion: @escaping (Result<Double?, Error>) -> Void
) {
    guard let type = HKObjectType.quantityType(
        forIdentifier: .stepCount
    ) else {
        completion(.failure(StepAccessError.unsupportedType))
        return
    }
    let predicate = HKQuery.predicateForSamples(
        withStart: start,
        end: end,
        options: []
    )
    let query = HKStatisticsQuery(
        quantityType: type,
        quantitySamplePredicate: predicate,
        options: .cumulativeSum
    ) { _, statistics, error in
        if let error {
            completion(.failure(error))
            return
        }
        completion(.success(
            statistics?.sumQuantity()?.doubleValue(for: .count())
        ))
    }
    store.execute(query)
}
~~~

**Không khẳng định** đây là 2.480 cho bộ sample giả định. HealthKit có quy tắc truy vấn/thống kê; nếu muốn xem theo nguồn ứng dụng, **HKStatisticsOptions.separateBySource** cho phép thống kê riêng nguồn theo semantics HealthKit, nhưng **nguồn ứng dụng** không tự đồng nghĩa **thiết bị phone/watch**. Để thực thi **ưu tiên đồng hồ trong một khoảng chính xác**, cần raw sample, mapping nguồn và thuật toán ở các mục trước.

### 21.1. Dùng StatisticsCollectionQuery khi muốn vẽ biểu đồ

**HKStatisticsCollectionQuery** chia các sample thành những khung cố định để tính thống kê, hữu ích cho chart theo ngày/giờ. Nó không thay được quy tắc xử lý **sample identity**, delivery trùng hoặc interval chồng lấn một phần trong fixture khi muốn tự đưa ra chính sách. Chỉ dùng kết quả bucket nếu semantics bucket của HealthKit phù hợp yêu cầu sản phẩm.

### 21.2. Giá trị nil không phải 0

Một kết quả statistics thiếu sumQuantity hoặc query trả không có dữ liệu thấy được cần được hiển thị theo trạng thái **NoVisibleData/Unknown**, không bị chuyển thành “bạn bước 0” mà không kiểm quyền và phạm vi. Trên HealthKit, ngay cả khi requestAuthorization trả success, quyền đọc vẫn có thể không được cấp.

## 22. So sánh cụ thể quyền đọc Health Connect và HealthKit

| Tình huống | Health Connect | HealthKit | UI nên làm |
|---|---|---|---|
| Chưa có integration | SDK/provider có thể unavailable | isHealthDataAvailable có thể false | Chưa kết nối nguồn, không hiện 0 như tổng. |
| Chưa yêu cầu quyền đọc | Granted permissions thiếu READ_STEPS | Authorization request chưa được gọi | Giải thích lợi ích và xin đúng quyền khi cần. |
| Người dùng từ chối đọc | App kiểm lại không có READ_STEPS | **Không có read-denied signal tin cậy** | Health Connect: cần quyền; HealthKit: không có dữ liệu đọc được, hướng dẫn kiểm quyền. |
| Quyền bị rút sau khi đã từng có | Kiểm lại, bắt lỗi truy cập | Query có thể rỗng/giới hạn mà không báo read denial | Không giữ nhãn “đang đồng bộ đầy đủ”; cache theo policy. |
| Query thành công, không có sample | Có thể rỗng do phạm vi/nguồn/historical limits | Có thể trống dù thực tế có data không được phép đọc | Không giả người dùng không đi; ghi phạm vi. |
| Query trả 4 sample hợp lệ từ fixture test | Normalize + reconcile | Normalize + reconcile | Bốn unique, 2.480 theo chính sách bài. |
| Background read | Có permission và ràng buộc OS/SDK riêng | Observer/background delivery với entitlement/OS policy | Không bảo đảm sync ngay, xử lý delayed refresh. |

### 22.1. Health data là thông tin nhạy cảm

Tổng bước và lịch hoạt động có thể tiết lộ thói quen di chuyển, giờ giấc của người dùng. Giải thích mục đích theo bối cảnh, lấy **ít dữ liệu cần thiết**, không gửi raw health samples lên backend trừ khi thật sự cần/có căn cứ và permission/chính sách nền tảng phù hợp. Không ghi bộ dữ liệu người thật vào test fixture, crash log, analytics hoặc ảnh chụp màn hình công khai.

### 22.2. Không biến thiếu quyền thành dữ liệu rỗng lưu bền vững

Nếu lần đọc mới thất bại, đừng xóa bốn sample đã được nhập đúng trước đó rồi ghi tổng 0. Giữ **snapshot cuối được phép lưu** nếu privacy policy cho phép, kèm nhãn **“Dữ liệu cũ/chưa thể xác minh do quyền hoặc kết nối”**, hoặc ẩn/xóa theo chính sách khi user thu hồi quyền. Không tự coi permission bị rút là một lệnh để báo rằng người dùng không có bước chân.

## 23. Local source of truth: tách raw sample, kết quả đã chọn và trạng thái truy cập

Một kiến trúc offline-first không nên lưu duy nhất cột **dailySteps=2480** rồi quên dữ liệu nguồn. Khi nguồn đồng hồ đồng bộ muộn, sample bị sửa/xóa hoặc quyền thay đổi, phải biết **vì sao** số đó có giá trị như vậy và liệu còn được phép hiển thị hay không.

~~~mermaid
flowchart LR
    HC["Health Connect source reader"] --> ADAPTER["Platform mapper"]
    HK["HealthKit source reader"] --> ADAPTER
    FIX["Fixture test"] --> ADAPTER
    ADAPTER --> IMPORT["Import coordinator + permission snapshot"]
    IMPORT --> RAW[("Step samples: owner, source, ID, time, count")]
    RAW --> MERGE["Reconciliation policy version"]
    MERGE --> PROJECTION[("Day selection + summary + status")]
    PROJECTION --> VM["ViewModel/Presentation"]
    VM --> UI["Bảng khoảng và tổng bước"]
    IMPORT --> STATUS[("Import status / lastSuccessfulRead")]
    STATUS --> VM
~~~

### 23.1. Bảng dữ liệu gợi ý

| Tập dữ liệu | Trường | Mục đích |
|---|---|---|
| **raw_steps** | ownerID, provider, sourceID, sampleID, startInstant, endInstant, count, deviceMetadata | Dữ liệu gốc đã chuẩn hóa để đối soát. |
| **step_imports** | ownerID, provider, timeRange, importVersion, lastSuccessfulAt, completeness, errorCode | Phân biệt lần đọc thành công/toàn vẹn với thiếu quyền. |
| **step_selections** | ownerID, day, zone, intervalStart, intervalEnd, winningSampleKey, reason, policyVersion | Truy nguyên từng khoảng tới mẫu thắng. |
| **day_step_summary** | ownerID, day, zone, totalSteps?, state, lastCalculatedAt, policyVersion | Nội dung UI hiển thị. |
| **sync_cursor/anchor** | provider, ownerID, stepType, token/anchor, policyVersion | Incremental read và recovery. |

**Raw table là chứng cứ tính**, selection và summary là projection có thể dựng lại, UI chỉ quan sát projection đã commit. Nếu người dùng thu hồi quyền và chính sách yêu cầu xóa raw cache, phải tuân thủ retention; không lấy **dựng lại tổng** làm lý do giữ dữ liệu sức khỏe trái lựa chọn.

### 23.2. Khóa database phải có profile/provider

~~~sql
CREATE TABLE raw_steps (
    profile_id TEXT NOT NULL,
    provider TEXT NOT NULL,
    source_id TEXT NOT NULL,
    sample_id TEXT NOT NULL,
    start_epoch_ms INTEGER NOT NULL,
    end_epoch_ms INTEGER NOT NULL,
    step_count INTEGER NOT NULL,
    payload_version TEXT,
    PRIMARY KEY (profile_id, provider, source_id, sample_id),
    CHECK (start_epoch_ms < end_epoch_ms),
    CHECK (step_count >= 0)
);

CREATE INDEX idx_raw_steps_by_time
ON raw_steps(profile_id, start_epoch_ms, end_epoch_ms);
~~~

**Lưu ý SQL:** cấu trúc là ví dụ SQLite tối giản, chưa chứa tất cả foreign keys, quyền retention, source mapper và dữ liệu day projection. **payload_version** chỉ là ví dụ trường do provider xác thực nếu có, không tự chế server version cho HealthKit/Health Connect.

### 23.3. Bản gửi lặp không được gây thêm hàng

Với năm dòng fixture, sau import đầu tiên database cần có **4 row riêng**, không phải 5. Import lại năm dòng **không INSERT thêm**; bước đọc luôn theo khóa **profile/provider/source/sampleID**. Nếu cùng key nhưng payload thay đổi, cần một giao dịch update có căn cứ hoặc ghi trạng thái cần đối soát; không âm thầm bỏ qua thay đổi thật.

## 24. Transaction nhập dữ liệu: không cập nhật tổng trước khi có đủ chứng cứ

Một lần đọc Health Connect có thể phân trang. Một truy vấn HealthKit có thể bị lỗi hoặc trở lại trong lúc người dùng đổi account. Nếu updater ghi từng trang và thay tổng ngày ngay, UI có thể chớp **960 → 1.660 → 2.480** rồi kết luận trước khi load hoàn tất. Một lỗi sau trang 1 cũng có thể để lại summary thiếu dữ liệu.

~~~text
refreshSteps(owner, day, zone):
    session = captureProfileAndGeneration()
    status = inspectPlatformAndPermissions()
    if unavailable/denied/error: publish status, do not reset total to zero

    fetched = read all relevant pages/samples into staging
    validate identity/interval/count/source evidence
    if any page fails:
        discard incomplete staging or mark incomplete;
        do not replace confirmed day projection

    reconcile = dedupe + exact-window priority + overlap analysis
    transaction (only if session and privacy policy still permit):
        upsert raw rows by stable sample key
        apply provider edits/deletions from authoritative change feed
        replace selection rows for day and policy version
        update day summary with Complete or NeedsRule
        advance cursor/anchor only after changes are applied
    local DB observer emits new summary to UI
~~~

### 24.1. Không giữ network/HealthKit callback trong DB transaction

Gọi HealthKit/Health Connect **ngoài transaction**; chỉ commit dữ liệu được xác minh sau khi đọc hoàn chỉnh. Nếu chờ OS API trong transaction, sẽ giữ lock lâu, ảnh hưởng UI và có thể deadlock/timeout.

### 24.2. Nếu session user đã đổi

Trường hợp user A bắt đầu đọc bước, sau đó logout A/login B, callback A trả muộn. Không được dùng biến global **currentProfileID=B** để ghi các sample A vào B. Giữ **requestOriginProfile/generation**, kiểm lại tại ranh giới commit, hoặc discard A theo privacy policy. Raw health data có tính nhạy cảm cao; không chỉ chặn UI, còn phải chặn **cross-account database contamination**.

### 24.3. Không xem số ngày trước là current nếu cache chưa cập nhật

Nếu user vừa xem **2.480** từ lần nhập thử nhưng sau đó mất READ_STEPS, có thể hiển thị “Kết quả đã lưu từ lần đọc trước” nếu hợp chính sách, hoặc ẩn. Không nói “Đã đồng bộ hôm nay” nếu lần sync gần nhất gặp lỗi.

## 25. Idempotency: nạp lại phải ra cùng một kết quả

Với tập mẫu không đổi, một lần và mười lần import phải có cùng **4 sample unique** và **2.480 bước**. Điều kiện cần:

1. **Khóa ổn định:** provider + source + sampleID trong owner profile.
2. **Upsert/skip bản lặp đúng semantics:** nếu payload giống hệt, không tạo row mới.
3. **Projection rebuild có tính xác định:** dựa trên unique samples, không dùng cộng dồn theo event delivery.
4. **Không double-add dailyTotal:** mỗi lần import không tự tăng tổng lên bởi count của message vừa nhận nếu cùng sample đã tồn tại.
5. **Policy version:** khi quy tắc ưu tiên đổi, rebuild projection theo policy mới; không giữ một phần kết quả tính theo policy cũ.
6. **Transaction:** dữ liệu gốc, lựa chọn và summary nhất quán sau crash.
7. **Không tự reset nguồn khi read fail:** lỗi permission không phải yêu cầu DELETE toàn bộ mẫu cũ trừ khi retention policy nói vậy.

### 25.1. Trường hợp dễ gây bug

~~~text
onReceive(sample):
    dailyTotal += sample.steps
~~~

Với năm message fixture, **dailyTotal** sẽ thành **4.340**, và nếu chạy lại sẽ tăng thêm **4.340**. Đây là thiết kế **event-sum không idempotent** khi provider có at-least-once delivery.

Mẫu đúng là **ghi sample theo khóa, tính lại hoặc áp delta được kiểm soát từ kho unique**. Nếu nhận update của cùng ID từ 960 lên 975, phải hiệu chỉnh projection theo bản mới, không cộng thêm 975 vào tổng cũ.

### 25.2. Một projection theo ngày có thể tính lại

Khi import batch đã được commit, lấy tập mẫu thuộc ngày/zone và chạy pure reconciler. Selection lưu **winningSampleKey** nên có thể giải thích vì sao bước của phone/P1 không cộng vào kết quả. Nếu sample W1 bị xóa, projection có thể trở về phone/P1=900 cho khoảng đầu theo chính sách, **nhưng chỉ khi dữ liệu còn hợp lệ và quyền cho phép**.

## 26. Đồng bộ tăng dần: thêm, sửa, xóa và chạy lại

Trong một ứng dụng có dữ liệu thật, sample không nhất thiết chỉ được append:

| Thay đổi | Ví dụ | Hành động cần có |
|---|---|---|
| **Thêm** | Đồng hồ chuyển W1 tới store muộn | Upsert W1, tính lại khoảng [07:00, 07:10). |
| **Gửi lặp** | Watch gửi lại W1 không thay | Giữ một identity, tổng không đổi. |
| **Sửa** | Provider thay count W1 theo cùng identity/version contract | Reconcile thay đổi hợp lệ, rebuild khoảng và tổng. |
| **Xóa** | Người dùng xóa sample W1 trong Health app | Xóa/tombstone local nếu được phép; chọn lại P1 khi hợp quy tắc. |
| **Nguồn đổi** | Provider metadata device được sửa hoặc cách attribution đổi | Re-evaluate source mapping, không âm thầm giữ nhãn sai. |
| **Quyền thu hồi** | App không còn đọc steps của provider | Đánh dấu AccessUnavailable; retention theo policy, không coi dữ liệu 0. |
| **Policy upgrade** | Từ watch-first sang quyết định theo provider preference | Tính lại toàn bộ affected windows theo version mới. |

### 26.1. Health Connect Changes API

Health Connect hỗ trợ cơ chế lấy những thay đổi kể từ một token khi API/permission tương ứng khả dụng. Thiết kế cần xử lý **insert/update/delete** và token có thể hết hiệu lực; khi không đủ thông tin, phải full refresh được phép. **Không advance changes token trước khi áp dụng thành công các thay đổi liên quan**.

### 26.2. HealthKit AnchoredObjectQuery

**HKAnchoredObjectQuery** trả sample mới và các **HKDeletedObject** theo cơ chế anchor. Lưu anchor sau khi xử lý changes thành công; khi có deletion, tìm sample UUID trong local DB để bỏ khỏi projection. Anchor/observer query vẫn chịu quyền và scheduling của OS; không giả định mọi thay đổi của đồng hồ đến ngay.

### 26.3. Incremental khác với chỉ tăng counter

Khi đồng hồ W1 đến muộn, không thể chỉ cộng 960 vào tổng vốn đã tính phone/P1=900 cho cùng khoảng. Phải **thay lựa chọn khoảng** từ P1 sang W1 (delta +60 trong trường hợp chính xác này), rồi rebuild hoặc cập nhật selection có transaction. Với ca chồng lấn một phần, **không tự tính delta theo tỷ lệ**.

## 27. Múi giờ, ranh giới ngày và tính đầy đủ dữ liệu

Fixture đã chỉ định **cùng ngày, cùng múi giờ**. Trong production, một sample có Instant UTC, một ngày người dùng nhìn trên màn lại là **LocalDate tại một ZoneId cụ thể**. Nếu ngày chuyển DST có 23/25 giờ, “ngày” không phải lúc nào cũng bằng đúng 24 giờ.

### 27.1. Dựng cửa sổ ngày từ zone

~~~kotlin
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

data class DayBounds(
    val start: Instant,
    val end: Instant
)

fun boundsForDay(day: LocalDate, zone: ZoneId): DayBounds {
    val start = day.atStartOfDay(zone).toInstant()
    val end = day.plusDays(1).atStartOfDay(zone).toInstant()
    return DayBounds(start = start, end = end)
}
~~~

Chọn **zone** theo yêu cầu sản phẩm (ví dụ zone của người dùng lúc xem hoặc zone gắn với hoạt động), ghi rõ lựa chọn đó. Không trộn **ngày UTC** với **ngày địa phương** rồi cho ra tổng ngày sai. Với fixture, các chuỗi 07:00–07:30 đã cùng zone nên so sánh trực tiếp theo phút là hợp lệ.

### 27.2. Không dùng ngày chạy job làm ngày của sample

Đồng hồ có thể tải dữ liệu hôm qua vào hôm nay. Ghi sample theo **thời gian đo gốc**, không theo giờ import. **lastImportedAt** là metadata sync; nó không thay start/end của một quãng vận động.

### 27.3. Khoảng băng qua nửa đêm

Nếu sample [23:55, 00:05) có 800 bước mà không có timestamp từng bước, không thể biết bao nhiêu bước thuộc mỗi ngày. Health Connect/HealthKit có API aggregate với semantics của chúng, nhưng chính sách raw watch-first cần **quy tắc phân chia được product phê duyệt** hoặc đánh dấu unresolved. Không chia 800 thành 400/400 chỉ vì hai nửa đều năm phút.

### 27.4. Khi dữ liệu chưa đồng bộ hết từ đồng hồ

Một ngày có ba khoảng nhìn thấy không chứng minh **mọi thiết bị đều đã sync hết**. UI có thể nói **“2.480 bước theo dữ liệu được đọc và quy tắc ưu tiên”**, kèm lần cập nhật. Không tuyên bố “tổng tuyệt đối cả ngày” khi một nguồn chưa kết nối hoặc quyền đọc chỉ cho phép một phần.

## 28. Mô hình trạng thái hiển thị khi thiếu nguồn hoặc quyền

Không nên biểu diễn màn ngày chỉ bằng:

~~~text
DailySteps = 0
~~~

Một mô hình UI giàu ngữ nghĩa hơn:

~~~text
DayStepScreenState:
  NotConnected(provider)
  PermissionRequired(provider)
  ReadScopeUnknown(provider)
  Loading(previousSnapshot?)
  NoVisibleSamples(lastReadAt?)
  Incomplete(reason, previousSnapshot?)
  NeedsReconciliation(reason, affectedWindows)
  Ready(totalSteps, selectedIntervals, policyVersion, fetchedAt)
  Error(reason, previousSnapshot?)
~~~

**HealthKit** thường cần **ReadScopeUnknown/NoVisibleSamples** vì không có read-denied signal đáng tin. **Health Connect** có thể trả PermissionRequired khi thiếu READ_STEPS. Một giá trị **Ready(0)** chỉ là kết quả của một phép tính **đã thành công và có phạm vi xác định** (ví dụ một tập quan sát đã được xác minh với quy ước tổng bằng 0), không phải catch-all cho permission error hoặc query chưa chạy.

### 28.1. Khi một nguồn mất quyền nhưng nguồn kia còn

Nếu không thể đọc đồng hồ mà vẫn có các sample điện thoại, ứng dụng có thể hiển thị **“700 bước được quan sát từ điện thoại; dữ liệu đồng hồ chưa khả dụng”** theo phạm vi được truy vấn, nhưng **không** nói “tổng ngày đã đối soát là 700” nếu có thể còn chồng lấn chưa thấy. Tùy sản phẩm, hiển thị **partial** với nhãn và mức tin cậy hoặc ẩn tổng đến khi đủ điều kiện.

### 28.2. Lỗi đọc mới không xóa kết quả cũ đã được phép giữ

Nếu hôm trước có Ready(2480) từ test fixture, sau đó provider lỗi hoặc user rút quyền, UI không được tự chuyển sang Ready(0). Cần tuân thủ retention và quyền riêng tư: có thể giữ snapshot cũ có nhãn, hoặc xóa/ẩn theo yêu cầu, nhưng không giả đó là dữ liệu mới được xác nhận.

## 29. Chồng lấn một phần: cố ý không tính ra một tổng giả

**PRACTICE_CONTEXT yêu cầu thử hai khoảng chồng lấn một phần và đánh dấu cần quy tắc riêng.** Đây là một ca thử **độc lập**, không thay thế hoặc cộng vào fixture chính.

~~~csv
source,sample_id,start,end,steps
phone,P3,07:05,07:15,1200
watch,W3,07:10,07:20,900
~~~

| Khoảng | Nguồn | Số bước | Thời gian chỉ nguồn này có | Thời gian cùng hiện diện |
|---|---|---:|---|---|
| [07:05, 07:15) | phone/P3 | 1.200 | [07:05, 07:10) | [07:10, 07:15) |
| [07:10, 07:20) | watch/W3 | 900 | [07:15, 07:20) | [07:10, 07:15) |

**Không thể tính chắc** số bước phone thực sự xảy ra trong [07:05, 07:10), vì chỉ có tổng 1.200 cho cả mười phút [07:05, 07:15). Tương tự, không biết bao nhiêu trong 900 bước watch thuộc [07:10, 07:15) hay [07:15, 07:20). Việc chia 1.200 thành hai nửa 600 và 600 hay 900 thành 450 và 450 chỉ là **giả định bước phân bố đều theo thời gian**, không được dữ liệu chứng minh.

### 29.1. Kết quả đúng cho ca chồng lấn

~~~text
StepReconcileResult.NeedsRule(
    reason = "PARTIAL_OR_NESTED_OVERLAP"
)
~~~

Ứng dụng có thể hiển thị **“Có 2 mẫu chồng thời gian; chưa có quy tắc hợp lệ để tính tổng”**, cho người dùng xem nguồn và khoảng, hoặc **chọn phương án aggregate của nền tảng** nếu yêu cầu sản phẩm cho phép và chấp nhận semantics khác. Không tự cộng **2.100** rồi coi đó là số bước duy nhất, cũng không tự trả bất kỳ con số đã phân bổ theo phút nào.

### 29.2. Một ví dụ nữa về nested overlap

~~~text
phone/P4 [07:00,07:30): 1800
watch/W4 [07:05,07:10): 500
watch/W5 [07:15,07:20): 450
~~~

Đây cũng là **ca độc lập**. Phần thời gian [07:00, 07:30) của điện thoại bao trùm hai mẫu watch; thiếu phân phối bước chi tiết nên không có cơ sở loại chính xác phần phone trùng. Dấu **maxEnd** trong thuật toán phát hiện một khoảng dài phủ những khoảng ngắn, không để thuật toán chỉ kiểm hai hàng liền kề bỏ lọt.

### 29.3. Khi nào có thể xử lý partial overlap?

Chỉ khi product/provider cung cấp quy tắc rõ và bằng chứng đủ, ví dụ **các sample chia nhỏ có timestamp đáng tin**, **bước theo từng event**, hoặc thuật toán aggregate của nền tảng được chấp thuận. Khi đó viết policy mới và unit test với edge cases; không tự áp quy tắc mới vào bài này vì dữ liệu đầu vào không có hạt thời gian.

## 30. Thiết kế UX khi tổng chưa hoàn chỉnh

Màn hình không nên chỉ có số lớn và một spinner. Một cách trình bày nội dung:

| State | Văn bản gợi ý | Hành động |
|---|---|---|
| **Ready 2.480** | “2.480 bước từ dữ liệu thử đã đối chiếu; ưu tiên đồng hồ khi trùng khoảng.” | Xem ba khoảng đã chọn. |
| **Missing READ_STEPS** | “Cần quyền đọc bước chân Health Connect để lấy dữ liệu mới.” | Mở luồng xin quyền hoặc hướng dẫn quản lý quyền. |
| **HealthKit no visible sample** | “Chưa có dữ liệu bước chân có thể đọc từ Health.” | Giải thích phạm vi truy cập, hướng dẫn kiểm quyền. |
| **Partial overlap** | “Hai khoảng chồng lấn; không thể chia số bước khi thiếu thời điểm bước.” | Xem chi tiết, chọn cách xử lý đã được phê duyệt. |
| **Source unknown** | “Chưa xác định được mẫu đến từ điện thoại hay đồng hồ.” | Hiển thị nguồn gốc có thể kiểm; không áp watch-first. |
| **Sync delayed** | “Đang dùng kết quả lần đọc trước; đồng hồ có thể chưa cập nhật xong.” | Làm mới khi có điều kiện. |
| **Read error** | “Không thể làm mới dữ liệu bước chân.” | Thử lại có giới hạn, giữ trạng thái cũ hợp chính sách. |

### 30.1. Bảng giải thích 2.480

Một giao diện minh họa cho fixture có thể hiển thị ba dòng:

~~~text
07:00-07:10   Đồng hồ W1   960 bước  (ưu tiên W1 thay P1)
07:10-07:20   Điện thoại P2 700 bước  (chỉ có P2)
07:20-07:30   Đồng hồ W2   820 bước  (chỉ có W2)
                          ----------
Tổng theo policy             2480 bước
~~~

**Chỉ hiển thị khi dữ liệu từ các nguồn đã được nạp/chuẩn hóa thành công**. Không coi chuỗi nguồn test này là định danh thiết bị thực trong health store hoặc hiển thị dữ liệu giả như dữ liệu thật của người dùng.

### 30.2. Accessibility và riêng tư

Số bước và khoảng giờ cần có accessibility semantics cho TalkBack/VoiceOver; không dùng chỉ màu để phân biệt dữ liệu trùng/được chọn. Không gửi bảng source+time vào analytics mặc định vì giờ hoạt động thể chất có thể nhạy cảm. Nếu user tắt quyền, thông báo nên trung tính, không ép người dùng phải cấp quyền mới dùng được mọi tính năng khác của app.

## 31. Tác vụ nền, lifecycle và tính mới của dữ liệu

### 31.1. Android

Với Android, có thể dùng **WorkManager** để lên lịch những tác vụ đủ điều kiện được OS thực thi, nhưng quyền **Health Connect background read** có yêu cầu riêng, phụ thuộc SDK/OS/cấp quyền. **WorkManager không tự cấp quyền đọc dữ liệu sức khỏe**. Khi app vào foreground, revalidate permission, refresh nếu policy yêu cầu, và kiểm lỗi quota/backoff.

### 31.2. iOS

HealthKit có **HKObserverQuery**, **HKAnchoredObjectQuery** và khả năng background delivery theo cấu hình/entitlement/OS policy; không mặc định app được đánh thức ngay khi đồng hồ vừa sync. Task từ SwiftUI View không phải job nền có độ bền qua process death. Khi có observer notification, dùng query để đọc changes rồi commit local projection, không tự cộng tăng tổng từ thông báo chung.

### 31.3. Trạng thái đồng hồ và điện thoại

Ngay cả khi đồng hồ kết nối Bluetooth, chưa có bằng chứng mẫu mới đã tới HealthKit/Health Connect. Không dùng **Bluetooth connected** làm bằng chứng **step sync complete**. Ngược lại, một mẫu watch đã được đồng bộ vào Health store vẫn đọc được khi đồng hồ hiện không kết nối (nếu quyền và store cho phép).

### 31.4. Tránh vòng lặp refresh

Không khởi chạy Health Connect readRecords hay HealthKit sample query mỗi lần Compose recomposition/SwiftUI body cập nhật. Dùng **ViewModel/repository refresh coordinator**, TTL/pull-to-refresh/observer event, coalesce requests và backoff theo quota. Nếu user từ chối quyền, không tự mở permission prompt lặp lại ở mỗi lần render.

## 32. Phân quyền theo profile, xuất dữ liệu và quyền xóa

Dữ liệu bước chân có thể là dữ liệu sức khỏe nhạy cảm; thiết kế cần tối thiểu hóa:

- **Profile isolation:** người dùng A đọc Health data, logout A rồi B login không được thấy bản ghi/cache/tổng A nếu chưa được quyền. Session generation phải được kiểm khi callback trả về muộn.
- **Token/credential:** không log hoặc lưu token bên cạnh raw step samples. HealthKit/Health Connect thường dùng quyền OS/store thay vì một token API do app tự giữ.
- **Retention:** xác định raw samples/projection được lưu bao lâu và xử lý khi user rút quyền, logout hoặc yêu cầu xóa dữ liệu.
- **Export:** nếu có export dữ liệu, nêu rõ nguồn và khoảng, không xuất lộ mẫu của tài khoản khác.
- **Backup:** dữ liệu raw có thể nằm trong backup nếu không cấu hình hạn chế; đánh giá encryption/key migration và chính sách store.
- **Analytics:** tránh gửi source IDs, timestamps và payload bước chi tiết trừ khi có căn cứ, chính sách và sự đồng ý phù hợp.
- **Test data:** dùng đúng fixture giả; không sao chép dữ liệu sức khỏe của người dùng thật để debug.

### 32.1. Kết quả từ store không phải permission truy cập cloud

Được user cho quyền HealthKit/Health Connect ở thiết bị **không tự động** cho phép app upload raw samples lên backend, chia sẻ với bên thứ ba hoặc dùng cho mục đích khác. Phải tuân thủ chính sách riêng tư, entitlement, điều khoản nền tảng và yêu cầu pháp lý hiện hành.

### 32.2. Không chọn nguồn bằng suy đoán

Khi provenance không rõ, tốt hơn là hiển thị **UnknownSource/NeedsReview** hơn là âm thầm chuyển một mẫu từ third-party app thành watch để ưu tiên. Sai nguồn không chỉ sai tổng mà còn có thể khiến người dùng hiểu nhầm đồng hồ đã đồng bộ xong.

## 33. Chọn native hay đa nền tảng cho bài toán này?

Thuật toán **khử trùng/đối soát theo [start,end)** là logic thuần, có thể dùng ở **Kotlin Multiplatform**, Dart hoặc TypeScript với kiểm thử tương đương. Nhưng adapter platform cần giữ ngữ nghĩa của Health Connect/HealthKit:

| Thành phần | Có thể chia sẻ? | Những khác biệt vẫn phải kiểm thử native |
|---|---|---|
| Dữ liệu normalize source/id/time/steps | Có, nếu contract rõ | HKQuantitySample/StepsRecord và metadata. |
| Khóa dedupe và exact-window priority | Có | Provider/sample ID khác nhau, source classification. |
| Phát hiện partial overlap | Có | Truy vấn raw/bucket của platform có semantics khác. |
| Kết quả 2.480 từ fixture | Có, phải bằng nhau | Kotlin/Swift cùng test data và thứ tự bất kỳ. |
| Permission UI | Chỉ chia sẻ intent/UX | Health Connect permission biết được; HealthKit read denial không lộ trực tiếp. |
| Background sync | Policy chia sẻ một phần | WorkManager/Health Connect background permissions và HealthKit observer delivery. |
| Sample deletion/cursor | Contract trừu tượng có thể chia sẻ | Health Connect changes token và HealthKit anchor/tombstone. |
| Data access security | Domain policy chia sẻ | Storage, encryption, OS quyền và user health data policy. |

### 33.1. Không để abstraction che mất khác biệt quyền

Một interface đa nền tảng chỉ có **hasHealthPermission(): Boolean** dễ sai trên iOS, vì **không thể biết read denied đáng tin bằng HKAuthorizationStatus**. Thay bằng interface diễn đạt **what can be observed** và các trạng thái riêng như **ReadScopeUnknown**.

### 33.2. Plugin bên thứ ba không thay testing

Một plugin Flutter/React Native hứa **getDailySteps()** có thể đang gọi aggregate platform, không phải raw source-aware samples. Nếu yêu cầu bài là watch-first cho exact windows, phải kiểm plugin trả gì, có metadata đủ hay không, và mô phỏng W1 gửi hai lần. Nếu chỉ có daily total, **không thể tái dựng** kết quả 2.480 và chứng minh provenance chỉ từ một số tổng.

## 34. Ma trận 52 trường hợp kiểm thử đọc và đồng bộ bước chân

| Mã | Điều kiện | Kết quả mong đợi |
|---|---|---|
| **S01 — Input rows** | Đưa đúng năm dòng PRACTICE_CONTEXT vào pure reducer | Nhận đúng 5 delivery; không nhầm với sample duy nhất. |
| **S02 — Dedupe W1** | watch/W1 được gửi hai lần giống hệt | Còn 4 sample duy nhất. |
| **S03 — Raw total** | Cộng count của 4 sample sau dedupe | **3.380**, không phải 4.340. |
| **S04 — Exact match** | phone/P1 và watch/W1 cùng [07:00,07:10) | Chọn W1=960. |
| **S05 — Phone-only** | [07:10,07:20) chỉ có P2 | Chọn P2=700. |
| **S06 — Watch-only** | [07:20,07:30) chỉ có W2 | Chọn W2=820. |
| **S07 — Final total** | Ba khoảng sau ưu tiên | **2.480**. |
| **S08 — Import again** | Nạp lại y nguyên năm dòng | Vẫn 4 unique, 2.480. |
| **S09 — Triple import** | Nạp fixture 3 lần | Vẫn 4 unique, 2.480. |
| **S10 — Reordered input** | Đảo thứ tự năm dòng | Cùng selection W1/P2/W2 và 2.480. |
| **S11 — Same ID across sources** | phone/W1 và watch/W1 có cùng sampleID | Không loại nhầm vì source khác. |
| **S12 — Changed duplicate** | watch/W1 có count khác nhưng ID giữ nguyên | Conflict/update policy; không cộng cả hai. |
| **S13 — More than one watch** | Hai watch sample khác ID cùng một window | NeedsRule nếu chưa có quy tắc. |
| **S14 — Adjacent windows** | [07:00,07:10) và [07:10,07:20) | Không phát hiện overlap giả. |
| **S15 — Partial overlap** | phone [07:05,07:15), watch [07:10,07:20) | NeedsRule, không chia đều bước. |
| **S16 — Nested overlap** | phone [07:00,07:30), watch [07:05,07:10) | maxEnd phát hiện overlap. |
| **S17 — Full interval duplicate** | Hai nguồn trùng chính xác start/end | Áp ưu tiên watch một lần. |
| **S18 — Missing ID** | sample_id rỗng | InvalidInput, không sinh ID ngẫu nhiên để cộng. |
| **S19 — Invalid time** | start >= end | InvalidInput. |
| **S20 — Negative steps** | steps = -1 | InvalidInput, không lưu count âm. |
| **S21 — Large total** | Cộng Long vượt giới hạn | Overflow status, không wrap thành số âm. |
| **S22 — Midnight crossing** | Sample [23:55,00:05) không có event timestamps | Không chia đều qua hai ngày. |
| **S23 — Different zones** | Dữ liệu thay đổi zone hoặc DST | Normalize theo Instant+ZoneId trước đối chiếu. |
| **S24 — Unknown source** | Thiếu bằng chứng watch/phone | Không áp watch-first tùy tiện. |
| **S25 — Health Connect unavailable** | Không có provider/SDK khả dụng | Không gọi readRecords; không báo 0 bước. |
| **S26 — HC permission missing** | Không có READ_STEPS | PermissionRequired, không đọc trái quyền. |
| **S27 — HC permission revoked** | Rút READ_STEPS sau preflight | Bắt lỗi/kiểm lại, không ghi 0. |
| **S28 — HC read page failure** | Đọc trang 1 thành công, trang 2 lỗi | Không commit summary “hoàn chỉnh” từ trang 1. |
| **S29 — HC aggregate** | Platform aggregate theo thứ tự ưu tiên ứng dụng | Không mặc định kết quả bằng 2.480. |
| **S30 — HC synthetic origin** | Bước on-device không có package tên android | Không phân loại sai phone bằng hardcode. |
| **S31 — HC historical scope** | Query vượt quyền lịch sử được cấp | Ghi Incomplete/Permission, không coi không thấy là 0. |
| **S32 — HealthKit unavailable** | isHealthDataAvailable=false | Không query, trạng thái Unsupported. |
| **S33 — HK request completed** | requestAuthorization callback success | Không kết luận read permission granted. |
| **S34 — HK read denial** | Store không trả data ngoài phần user cho phép | NoVisibleSamples/ReadScopeUnknown, không gán 0. |
| **S35 — HK raw sample** | Trả HKQuantitySample stepCount | Giữ uuid/source/start/end/count. |
| **S36 — HK statistics** | Dùng cumulativeSum thay raw policy | Không khẳng định tổng là fixture watch-first. |
| **S37 — HK source grouping** | Nguồn ứng dụng không đủ nhận diện thiết bị | Không giả sourceRevision luôn là Watch. |
| **S38 — Count conversion** | HealthKit Double không hữu hạn/không nguyên | Validate, không cắt thành Int tùy tiện. |
| **S39 — Delayed watch sync** | W1 đến sau dữ liệu phone | Rebuild interval, không cộng dư 960. |
| **S40 — Sample delete** | W1 được provider xóa hợp lệ | Bỏ W1, chọn lại P1 theo policy. |
| **S41 — Changes token/anchor** | Crash trước DB commit | Không advance token/anchor trước dữ liệu. |
| **S42 — Process death** | App đóng sau import thành công | Reopen vẫn 4 unique, 2.480 nếu data được phép giữ. |
| **S43 — Account switch** | A query chờ, B login, A callback đến muộn | Không ghi dữ liệu A vào profile B. |
| **S44 — Unknown coverage** | Một nguồn chưa sync xong | Không báo “tổng ngày đầy đủ” từ partial data. |
| **S45 — Cache and revoke** | Mất quyền sau lần xem 2.480 | Giữ/ẩn theo retention, không tạo Ready(0). |
| **S46 — Android background** | Chưa có quyền đọc Health Connect nền | Worker không tự bỏ qua permission OS. |
| **S47 — iOS background** | HKObserverQuery được đánh thức muộn | Apply changes có kiểm, không giả realtime. |
| **S48 — Accessibility** | VoiceOver/TalkBack với tổng/nguồn | Đọc đúng bước và trạng thái không đủ dữ liệu. |
| **S49 — Privacy** | Log trạng thái sync | Không log raw health samples/user identity. |
| **S50 — Source provenance** | Hiển thị 07:00–07:10 | Ghi W1 thắng P1, không xóa nguồn P1 khỏi audit. |
| **S51 — Custom policy version** | Thay policy sau khi có cache | Rebuild projection, không trộn kết quả cũ/mới. |
| **S52 — Cross-platform parity** | Android/iOS cùng import fixture | Cùng 4 unique, 3.380 raw, 2.480 final. |

### 34.1. Nhóm test bắt buộc

Đối với đúng bài **doi-chieu-buoc-chan**, cần ít nhất **S01–S10, S14–S17, S25–S29, S32–S36, S43–S45, S52**. Các test khác mở rộng dữ liệu sản xuất: thay source, đổi timezone, import incremental, quyền và privacy.

### 34.2. Không kiểm chỉ một số cuối

Nếu test chỉ assert **2.480**, một lỗi vẫn có thể tồn tại: hai bản W1 đã được lưu hai lần nhưng hàm tính ngẫu nhiên loại đúng; hoặc database có dữ liệu của tài khoản A dưới profile B. Assert thêm:

- **Dữ liệu unique chính xác 4 sample**, mỗi khóa có count/start/end đúng.
- **Chọn W1/P2/W2** theo từng interval.
- **rawUniqueTotal=3380**, final=2480, source count đúng.
- **Lần import thứ hai không thêm hàng** và projection version không phát sinh double count.
- **Permission/error status** phân biệt với Ready(0), không leak source sang profile khác.

### 34.3. Chiến lược test theo tầng

| Tầng | Dữ liệu và công cụ | Điều chứng minh |
|---|---|---|
| **Pure domain** | Kotlin/JUnit, Swift/XCTest, fixture năm dòng | Dedup, khoảng, ưu tiên, idempotency, overlap. |
| **Repository integration** | Database test + fake source adapter | Atomic import, upsert, selection, account isolation. |
| **Android adapter** | Health Connect test utilities/thiết bị có dữ liệu test được phép | SDK status, permission, raw StepsRecord/paging. |
| **iOS adapter** | Fake HKStore abstraction + test ký HealthKit phù hợp | Authorization request semantics, raw query, callback. |
| **UI test** | Compose/Views/SwiftUI | Hiển thị 2.480, nguồn, trạng thái permission/unknown. |
| **Device test** | Điện thoại + đồng hồ với dữ liệu người thử nghiệm được phép | Sync latency, metadata device, quyền thay đổi, performance. |
| **Privacy audit** | Log/backup/retention review | Không rò health data và dữ liệu profile khác. |

**Test dữ liệu tổng hợp** đủ để chứng minh tính đúng thuật toán, **không đủ** chứng minh lịch sử bước trên một đồng hồ thật luôn có granularity 10 phút như fixture. Cần test adapter mapping trên từng platform và nhà cung cấp có liên quan.

## 35. Kịch bản Gherkin nghiệm thu

~~~gherkin
Feature: Đối chiếu bước chân giữa điện thoại và đồng hồ

  Scenario: Khử bản gửi trùng cùng source và sample ID
    Given input có watch W1 [07:00,07:10) 960 hai lần
    And phone P1 [07:00,07:10) 900
    And phone P2 [07:10,07:20) 700
    And watch W2 [07:20,07:30) 820
    When ứng dụng import và khử trùng theo source + sample_id
    Then còn chính xác 4 sample duy nhất
    And tổng thô duy nhất là 3380 bước

  Scenario: Ưu tiên đồng hồ khi hai nguồn phủ đúng cùng khoảng
    Given phone P1 có 900 bước trong [07:00,07:10)
    And watch W1 có 960 bước trong [07:00,07:10)
    When reconciler chọn dữ liệu cho khoảng
    Then watch W1 được chọn với 960 bước
    And phone P1 không được cộng thêm trong cùng khoảng

  Scenario: Không làm mất khoảng chỉ có điện thoại
    Given [07:10,07:20) chỉ có phone P2 700 bước
    When reconciler tính các khoảng
    Then khoảng này đóng góp 700 bước
    And việc có watch ở khoảng khác không loại P2

  Scenario: Không làm mất khoảng chỉ có đồng hồ
    Given [07:20,07:30) chỉ có watch W2 820 bước
    When reconciler tính các khoảng
    Then khoảng này đóng góp 820 bước

  Scenario: Tổng cuối chính xác theo dữ liệu đã giao
    Given cả năm dòng fixture hợp lệ đã được import
    When ứng dụng khử gửi trùng rồi ưu tiên nguồn theo khoảng
    Then các mẫu được chọn là W1, P2, W2
    And tổng ngày theo chính sách bài là 2480 bước

  Scenario: Import lại cùng dữ liệu không tăng tổng
    Given repository đã lưu 4 sample unique từ fixture
    And day summary đang là 2480
    When adapter gửi lại nguyên năm dòng fixture
    Then raw store vẫn có 4 unique keys
    And day summary vẫn là 2480

  Scenario: Hai khoảng chỉ chạm mép không phải overlap
    Given một sample kết thúc đúng 07:10
    And sample kế tiếp bắt đầu đúng 07:10
    When thuật toán dùng khoảng nửa mở
    Then không đánh dấu chồng lấn do mốc 07:10

  Scenario: Chồng lấn một phần không chia đều bước
    Given phone P3 [07:05,07:15) có 1200 bước
    And watch W3 [07:10,07:20) có 900 bước
    When reconciler xử lý hai sample
    Then kết quả là NeedsReconciliation
    And không tự phân bố số bước theo từng phút
    And không công bố tổng bước duy nhất của hai sample

  Scenario: Cùng sample ID nhưng payload bị sửa
    Given watch W1 được đọc trước với 960 bước
    When provider trả cùng W1 nhưng payload có 975 bước
    Then repository không cộng cả hai
    And cần quy tắc update hoặc conflict có kiểm soát

  Scenario: Health Connect chưa cấp quyền đọc
    Given Health Connect có SDK/provider khả dụng
    And ứng dụng chưa có READ_STEPS
    When người dùng chọn Làm mới
    Then ứng dụng hiển thị yêu cầu quyền
    And không thay dữ liệu hiện có thành 0 bước

  Scenario: HealthKit requestAuthorization thành công nhưng dữ liệu rỗng
    Given HealthKit đã xử lý requestAuthorization
    And query stepCount không trả sample nhìn thấy được
    When ứng dụng cập nhật màn bước chân
    Then không tự khẳng định quyền đọc đã được cấp
    And không khẳng định người dùng đi 0 bước

  Scenario: Health Connect aggregate không tự thay custom policy
    Given sản phẩm yêu cầu watch-first theo interval
    When ứng dụng đọc Health Connect aggregate COUNT_TOTAL
    Then không tự khẳng định kết quả aggregate luôn là 2480
    And muốn áp policy bài phải dùng dữ liệu/nguồn đầy đủ

  Scenario: Đồng hồ đồng bộ muộn
    Given trước đó khoảng 07:00 đến 07:10 chỉ thấy P1
    When watch W1 đến trễ với cùng exact window
    Then ứng dụng chọn lại W1 thay P1
    And không cộng cả P1 và W1

  Scenario: Provider xóa sample thắng
    Given W1 đã được chọn thay P1 trong cùng khoảng
    When deletion hợp lệ của W1 được xử lý
    Then thuật toán có thể chọn lại P1 nếu còn dữ liệu được phép
    And projection được rebuild theo transaction

  Scenario: Tài khoản chuyển trước khi query trả về
    Given profile A đang chờ HealthKit hoặc Health Connect response
    When người dùng chuyển sang profile B
    And callback dữ liệu A trả muộn
    Then raw sample A không được ghi vào profile B
    And màn B không được hiển thị tổng của A

  Scenario: Trang dữ liệu cuối đọc lỗi
    Given trang 1 của Health Connect trả sample thành công
    And trang 2 gặp lỗi đọc
    When repository xử lý batch
    Then không commit một daily summary được gắn nhãn Complete
    And có trạng thái lỗi hoặc dữ liệu chưa đầy đủ

  Scenario: Chưa có dữ liệu không tự đồng nghĩa 0
    Given người dùng chưa cấp quyền hoặc nguồn chưa được đọc xong
    When màn hình mở ngày hiện tại
    Then trạng thái là PermissionRequired hoặc NoVisibleSamples/Incomplete
    And không hiển thị 0 như số bước đã được xác minh
~~~

### 35.1. Gherkin phải được thực thi bằng fake/dữ liệu nhất quán

Mỗi Given fixture cần dùng đúng **source, sample_id, start, end, steps** của PRACTICE_CONTEXT. Trường hợp partial overlap và W1 sửa thành 975 là **ca riêng**; không thay dữ kiện P1/W1/P2/W2 của case 2.480.

### 35.2. Với HealthKit không nên kiểm denied bằng cách đọc HKAuthorizationStatus

Trong test adapter iOS, giả lập **requestAuthorization callback success nhưng read query rỗng** để khẳng định UI không tự đánh dấu “permission granted” hoặc “0 bước”. Trong test Health Connect, giả lập permission set thiếu READ_STEPS để đánh giá nhánh cần quyền. Hai cách phải khác nhau vì OS semantics khác nhau.

## 36. Bài thực hành tổng hợp: doi-chieu-buoc-chan

### 36.1. Đề bài và điều kiện đã cho

**Mã tình huống:** **doi-chieu-buoc-chan** — *Đối chiếu mẫu bước chân giữa điện thoại và đồng hồ*.

Người học xây mô-đun **StepReconciler** dùng chung về ngữ nghĩa cho hai ứng dụng **Android/Health Connect** và **iOS/HealthKit**. Mô-đun nhận dữ liệu **tổng hợp trong cùng ngày và cùng múi giờ**, với khoảng **[start, end)**, khử trùng theo **source + sample_id**, ưu tiên **watch khi hai nguồn cùng phủ trọn một khoảng**; nếu một khoảng chỉ có một nguồn, giữ nguồn ấy.

**Dùng nguyên năm dòng đã cho ở mục 2** — phone/P1 07:00–07:10 900, watch/W1 07:00–07:10 960 xuất hiện hai lần, phone/P2 07:10–07:20 700, watch/W2 07:20–07:30 820. Không tự đổi source, mã sample, giờ hoặc count. Dữ liệu của các ca mở rộng bên dưới đều **độc lập**, không cộng vào fixture chính.

### 36.2. P1 — Tách delivery, sample và khoảng

Yêu cầu:

1. Có bao nhiêu **dòng nhận được**?
2. Có bao nhiêu **sample duy nhất** khi khóa khử trùng là **source + sample_id**?
3. Mẫu nào được gửi lại?
4. Có bao nhiêu **khoảng thời gian phân biệt** trong fixture?
5. Hai khoảng [07:00, 07:10) và [07:10, 07:20) có giao nhau không?

**Nộp:** bảng identity với bốn unique keys, ba interval keys và lý giải vì sao không được chỉ dùng start/end để dedupe.

### 36.3. P2 — Tính cả ba giá trị tổng không được nhầm

Yêu cầu tính:

1. Tổng nếu **cộng cả năm delivery**.
2. Tổng nếu **chỉ cộng bốn sample unique**.
3. Tổng sau **ưu tiên watch ở khoảng đầu** và giữ nguồn duy nhất ở hai khoảng sau.
4. Liệt kê **sample được chọn và lý do** cho từng interval.
5. Vì sao ba con số không thể dùng thay cho nhau trong UI?

**Nộp:** bảng interval có selected source, count, reason và phép cộng cuối.

### 36.4. P3 — Import hai lần và đảo thứ tự

Tiếp tục **trong riêng ca P3**, dùng cùng năm dòng fixture:

1. Chạy **import lần 1** vào local repository.
2. Chạy **import lần 2** với cùng năm dòng không đổi.
3. Đảo thứ tự dòng ở lần import thứ 3.
4. Ghi số unique samples và total sau mỗi lần.
5. Đề xuất unique key của DB khi ngoài source còn có profile và provider.
6. Nếu một row cùng key W1 nhưng payload count thay thành 975 trong **một case khác**, xử lý thế nào?

**Nộp:** test chứng minh nhập lại không tăng số sample hoặc summary; case sửa payload phải có kết quả riêng, không trộn 975 vào fixture chuẩn.

### 36.5. P4 — Hai khoảng chồng lấn một phần

**Ca độc lập, không cộng vào 2.480.** Input:

~~~csv
source,sample_id,start,end,steps
phone,P3,07:05,07:15,1200
watch,W3,07:10,07:20,900
~~~

Yêu cầu:

1. Xác định đoạn **giao nhau** của hai khoảng.
2. Khoảng chỉ phone có mặt và khoảng chỉ watch có mặt là gì?
3. Có thể khẳng định phone đóng đúng 600 bước ở 07:05–07:10 không?
4. Có thể cộng 1.200 + 900 thành **tổng bước không trùng** không?
5. Thiết kế state và thông điệp khi chưa có quy tắc phân bổ được duyệt.

**Nộp:** một unit test trả **NeedsRule(PARTIAL_OR_NESTED_OVERLAP)** và không có finalTotal, không tự chia bước đều theo thời lượng.

### 36.6. P5 — So sánh Health Connect và HealthKit

Với cùng **fixture thử nghiệm**, xây hai adapter hoặc fake:

| Nội dung | Android | iOS |
|---|---|---|
| Loại dữ liệu đọc | Health Connect StepsRecord | HealthKit HKQuantitySample stepCount |
| ID từ store | Metadata ID/client ID theo contract | HKObject.uuid |
| Thời gian | startTime/endTime | startDate/endDate |
| Nguồn | DataOrigin/device metadata | sourceRevision/device metadata |
| Quyền | READ_STEPS | HealthKit read request stepCount |
| Tổng nền tảng | COUNT_TOTAL aggregate | cumulativeSum statistics |

Yêu cầu:

1. Nêu chỗ nào **adapter phải map** platform metadata thành phone/watch và khi nào phải báo unknown.
2. Vì sao **Health Connect aggregate** không đủ để chứng minh watch-first policy?
3. Vì sao **HKStatisticsQuery** không tự thay thế việc khử sample W1 được gửi hai lần theo fixture?
4. Cùng chạy pure reconciler Kotlin/Swift với dữ liệu đã chuẩn hóa, đối chiếu **bốn unique và 2.480**.

### 36.7. P6 — Mất quyền đọc khác với giá trị 0

**Hai tình huống độc lập**:

- **P6-A:** Health Connect có SDK nhưng **không có READ_STEPS**; app từng lưu một snapshot từ lần đọc hợp lệ, policy cho phép giữ nhưng chưa thể refresh.
- **P6-B:** HealthKit đã xử lý yêu cầu authorization, sample query trả rỗng; app **không thể kết luận chắc** đã được cấp quyền đọc.

Yêu cầu:

1. UI của mỗi ca được phép nói điều gì?
2. Có được ghi summary=0 không?
3. Cần kiểm nguồn/policy/retention thế nào trước khi hiển thị cache cũ?
4. Nếu user sau đó cấp quyền và query trả bốn sample hợp lệ từ fake fixture, khi nào được trở lại Ready(2480)?

**Nộp:** UI state enum và hai unit tests giả lập permission/read scope, không dùng một Boolean chung **hasReadPermission** để diễn giải sai HealthKit.

### 36.8. P7 — W1 đến muộn, rồi bị xóa trong các lần sync tiếp nối

Đây là **một chuỗi biến động trong riêng ca P7**, khác với dữ liệu fixture chuẩn bất biến:

1. Ban đầu local store có **P1=900, P2=700, W2=820**; W1 chưa được đồng hồ chuyển tới.
2. Sau đó W1=960 từ watch được đồng bộ và bao phủ đúng [07:00,07:10).
3. Tiếp đó một deletion event **hợp lệ** của W1 được provider phát ra; P1 vẫn tồn tại và còn được phép dùng.

Yêu cầu:

- Tính tổng chọn **trước khi W1 đến**, **sau khi W1 đến**, **sau khi W1 bị xóa**.
- Giải thích vì sao không được chỉ cộng 960 vào số tổng cũ.
- Mô tả transaction cập nhật raw, selection, summary và cursor/anchor.
- Giải thích khi nào không được áp deletion (ví dụ không có bằng chứng đầy đủ, chỉ một query phân trang thiếu W1).

### 36.9. P8 — Health data và thay đổi tài khoản

**Ca độc lập:** A đang đọc StepsRecord/HKQuantitySample, request chưa hoàn tất. A logout, B login; callback A đến muộn.

Yêu cầu:

1. Nêu các thông tin **profileID/sessionGeneration/provider/queryID** cần giữ trong request.
2. Bằng cách nào repository chứng minh A không bị ghi vào raw_samples B?
3. Nếu user B chưa cấp quyền, UI B được hiển thị trạng thái nào?
4. Vì sao **cancellation** một mình chưa đủ nếu callback cũ đã xếp hàng?
5. Viết test với fake Gate-A/Gate-B để tạo thứ tự sự kiện chắc chắn, không dùng sleep.

### 36.10. P9 — Test thiết bị và trách nhiệm dữ liệu

Thiết kế kế hoạch test thực tế có hai nhánh:

- **Nhánh giả lập:** dùng fixture năm dòng để kiểm exact data và cả trạng thái denied/empty/partial overlap.
- **Nhánh native:** dùng Health Connect/HealthKit trên thiết bị kiểm thử có quyền thích hợp, nêu rõ metadata source có thể không đủ, sample thực có granularity khác và đồng bộ từ đồng hồ có độ trễ.

Yêu cầu:

1. Chọn ít nhất **12 mã S01–S52**, bắt buộc có S02, S04, S07, S08, S15, S26, S34 và S52.
2. Phân biệt test **thuần thuật toán** với test **quyền/API/thực thiết bị**.
3. Kiểm tuân thủ quyền riêng tư: không log raw health samples, người dùng kiểm soát quyền và xóa theo policy.
4. Đề xuất thông điệp fallback khi Health Connect unavailable, HealthKit không có sample quan sát được và partial overlap chưa xử lý.

### 36.11. Đáp án tự đối chiếu cho P1–P9

| Ca | Đáp án bắt buộc |
|---|---|
| **P1** | **5 deliveries, 4 unique samples, W1 là bản gửi trùng, 3 interval keys**. Hai khoảng chạm tại 07:10 không giao nhau vì end exclusive. |
| **P2** | **4.340** nếu cộng cả năm; **3.380** sau khử gửi trùng; **2.480** sau chọn **W1 960 + P2 700 + W2 820**. |
| **P3** | Sau import 1/2/3 đều **4 unique, 2.480**; key sản xuất có thể gồm profile/provider/source/sampleID. Payload W1 đổi count cần update/version/conflict policy riêng, không cộng thành sample mới. |
| **P4** | Giao **[07:10,07:15)**, chỉ phone **[07:05,07:10)**, chỉ watch **[07:15,07:20)**. Không biết số bước phân bố thế nào; **NeedsRule**, không có tổng duy nhất hợp lệ. |
| **P5** | Raw adapter giữ ID/time/count/source metadata; source mapping có thể Unknown. Aggregate/Statistics theo platform khác watch-first; pure reducer trên fixture cho **4, 3.380, 2.480** ở cả Android/iOS. |
| **P6** | Health Connect thiếu READ_STEPS → PermissionRequired; HealthKit query rỗng sau request → NoVisibleSamples/ReadScopeUnknown. **Không tự đặt Ready(0)**. Chỉ Ready(2480) khi dữ liệu test đầy đủ, được phép sử dụng và transaction/reconcile thành công. |
| **P7** | Trước W1: **900 + 700 + 820 = 2.420**; sau W1: **960 + 700 + 820 = 2.480**; sau deletion hợp lệ: **900 + 700 + 820 = 2.420**. Đây là **tình huống incremental riêng**, không thay kết quả bài chính. |
| **P8** | Callback A mang owner/generation cũ bị discard hoặc chỉ được xử lý trong A theo policy. B không nhận raw A/total A; không dùng cancel thay commit-time guard. |
| **P9** | Có 12+ case với expected state, kết hợp unit/domain, repository, Android/iOS adapter và device tests; không lấy dữ liệu người dùng thật để test hoặc mặc định quyền nền. |

### 36.12. Sản phẩm bài tập cần nộp

Một bài đạt yêu cầu cần có:

1. Bảng năm dòng gốc, bốn khóa unique, ba khoảng được chọn, ba tổng **4.340/3.380/2.480** với chú giải.
2. Kotlin hoặc Swift pure reducer xử lý dedupe + exact-window priority + overlap, kèm cùng một test fixture cho cả hai nền tảng.
3. Test **nạp lại nguyên dữ liệu**, kiểm cả raw rows/projection sau import lại.
4. Một test **partial overlap** trả NeedsRule và không chia count theo thời gian.
5. Sơ đồ/adapter Health Connect StepsRecord, HealthKit HKQuantitySample và khác biệt Aggregate/Statistics.
6. Test **Health Connect missing READ_STEPS** và **HealthKit read scope không xác định**.
7. Mô hình DB/projection/cursor và chính sách xử lý update/delete/late sync.
8. Checklist privacy/permission/background/lifecycle và 12+ acceptance cases.

### 36.13. Rubric đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Dữ kiện chính xác** | Source/ID/window/count đúng, 4 unique và kết quả 2.480. |
| **Không cộng trùng** | Tách re-delivery với cross-source overlap; không cộng P1 cùng W1. |
| **Thời gian** | Nửa mở [start,end), chạm mép không giao, partial overlap không chia đều. |
| **Idempotency** | Nạp lại không tăng unique rows/tổng. |
| **Platform parity** | Android/iOS cùng kết quả fixture, không nhầm platform aggregate với custom. |
| **Quyền đọc** | Health Connect permission có thể kiểm, HealthKit không lộ read denial. |
| **Trạng thái UI** | Thiếu dữ liệu/quyền khác 0, incomplete khác Ready. |
| **Sync và storage** | Raw/projection transaction, cursor/anchor và deletion có recovery. |
| **Riêng tư** | Không leak health data vào logs, backend, profile khác. |

## 37. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cộng năm dòng raw | Ra **4.340**, chứa W1 gửi lại | Dedupe theo source + sample_id trước. |
| Cộng bốn sample unique | Ra **3.380**, vẫn trùng quãng phone/watch | Chọn nguồn theo từng khoảng sau dedupe. |
| Dùng phone/P1 thay watch/W1 | Ra **2.420**, sai policy | Watch thắng cho cùng exact window. |
| Có watch trong ngày thì bỏ toàn bộ phone | Mất P2=700 ở khoảng chỉ có phone | Áp priority theo **interval**, không theo cả ngày. |
| Dedupe chỉ theo sample_id | Bỏ nhầm sample khác nguồn cùng ID | Dùng source + ID và namespace profile/provider khi lưu DB. |
| Dedupe chỉ theo start/end | Loại P1 hoặc W1 sớm, mất chứng cứ đối chiếu | Phân biệt sample identity và interval identity. |
| Nhận cùng ID payload đổi thì cứ bỏ qua | Mất update hợp lệ hoặc che lỗi provider | Version/reconciliation/conflict policy. |
| Cộng lại theo message mỗi lần sync | Tổng tăng sau nạp lại | Upsert unique raw rows, rebuild projection. |
| Chia bước đều theo thời lượng khi partial overlap | Tạo dữ liệu phút không tồn tại | NeedsReconciliation hoặc dữ liệu hạt mịn được chứng minh. |
| Dùng khoảng đóng cả hai đầu | 07:10 bị xử lý như hai khoảng giao nhau | Chuẩn hóa [start,end) half-open. |
| Chỉ so end của interval liền trước | Bỏ qua interval lồng nhau dài | Sort và kiểm maxEnd hoặc pairwise. |
| Gán source dựa trên package “android” | Sai attribution theo SDK/provider mới | Dùng source mapper có bằng chứng và UnknownSource. |
| Coi HKDevice nil là phone | Gán sai nguồn | Không suy đoán device từ metadata thiếu. |
| Coi Health Connect aggregate luôn watch-first | Kết quả phụ thuộc platform priority của người dùng | Tách aggregate platform với custom raw policy. |
| Coi HealthKit cumulativeSum là watch-first | Không có bảo đảm theo fixture | Query raw samples/provenance và reconcile riêng. |
| Gọi SensorManager rồi nói đã đọc lịch sử đồng hồ | Dữ liệu có thể chỉ từ phone hiện tại | Dùng Health Connect/HealthKit/provider đúng. |
| READ_STEPS thiếu nhưng ghi 0 | Trộn permission với số bước | PermissionRequired và không công bố Ready(0). |
| HK requestAuthorization success là read granted | Vi phạm đặc tính privacy của HealthKit | ReadScopeUnknown, chỉ biết data đang quan sát được. |
| HK authorizationStatus(for:) dùng để kiểm read | API chủ yếu báo chia sẻ/ghi | Không suy diễn read permission từ share status. |
| Query HK rỗng nghĩa là user đi 0 bước | Có thể đã từ chối read, không có mẫu hoặc data hidden | NoVisibleSamples, giải thích phạm vi. |
| Chỉ đọc trang đầu của Health Connect | Tổng thiếu mà UI báo hoàn chỉnh | Đọc đủ pages hoặc Incomplete. |
| Không xử lý giới hạn lịch sử | Query xa hơn không đầy đủ | Permission/history policy và error state. |
| Ghi cursor trước rows | Crash làm bỏ qua thay đổi | Atomic apply + cursor update. |
| Không xử lý deletion sample | Vẫn đếm W1 đã bị xóa | HKDeletedObject/Health Connect changes/tombstone. |
| Dùng import time làm sample time | Dữ liệu hôm qua xuất hiện hôm nay | Giữ start/end theo nguồn. |
| Coi mọi ngày dài 24 giờ | Sai khi đổi zone/DST | LocalDate + ZoneId + Instant bounds. |
| Chia mẫu qua nửa đêm theo tỷ lệ | Không có timestamps của từng bước | Quy tắc được duyệt hoặc trạng thái chưa giải. |
| Lấy Bluetooth connected làm tín hiệu sync xong | Đồng hồ có thể chưa chuyển mẫu vào store | Dùng store import metadata/observer. |
| Background worker tự bỏ qua quyền Health | Truy cập bị chặn/lỗi privacy | Dùng permission OS riêng và scheduler đúng. |
| Response profile A ghi vào B | Rò health data giữa tài khoản | Request origin + generation và commit-time guard. |
| Đưa raw health data vào analytics | Rò giờ hoạt động/người dùng | Data minimization, log reason code an toàn. |
| Dùng dữ liệu sức khỏe thật để tạo fixture | Nguy cơ lộ thông tin | Dùng 5 dòng tổng hợp do bài cung cấp. |
| Chỉ test tổng cuối | Không phát hiện sai sample/store/provenance | Assert identity, intervals, selected IDs, DB rows. |
| Simulator cho kết quả thì coi watch đã sync thật | Khác dữ liệu/metadata trên thiết bị thực | Test native adapter và permission/device thực. |

## 38. Checklist trước khi phát hành

### 38.1. Hợp đồng dữ liệu và thuật toán

- [ ] Dùng **đúng năm dòng fixture** cho test: P1, W1, W1 lặp, P2, W2.
- [ ] Interval **nửa mở**, mọi so sánh start/end nhất quán cùng ngày/zone.
- [ ] Dedupe theo **source + sample_id** ở bài; storage thêm profile/provider.
- [ ] Payload cùng ID khác nhau được phát hiện, không mặc định cộng hoặc bỏ.
- [ ] Exact-window priority là **watch**, single-source window vẫn được tính.
- [ ] Partial/nested overlap trả **NeedsRule**, không tự chia bước theo phút.
- [ ] Unique count **4**, raw unique **3.380**, selected IDs **W1/P2/W2**, final **2.480**.
- [ ] Import lần hai, thứ tự đảo, restart đều giữ nguyên kết quả.
- [ ] Swift và Kotlin có **cùng expected state**, kể cả lỗi/quyền chứ không chỉ happy path.

### 38.2. Android Health Connect

- [ ] Kiểm **SDK/provider availability** trước khi dùng client.
- [ ] Manifest có đúng permission **android.permission.health.READ_STEPS** theo SDK, không thêm quyền không cần.
- [ ] Activity Result permission request chỉ khi người dùng cần và có giải thích.
- [ ] Kiểm lại granted permission và bắt lỗi nếu quyền bị rút giữa chừng.
- [ ] Đọc **StepsRecord** có metadata/source/ID và **đủ trang** trước khi commit.
- [ ] Phân biệt **raw read** và **COUNT_TOTAL aggregate** theo chính sách platform.
- [ ] Không hardcode source=phone từ package name cũ hoặc bỏ metadata.device có thể thiếu.
- [ ] Xử lý quota, historical access và quyền đọc nền nếu có tác vụ nền.

### 38.3. iOS HealthKit

- [ ] Bật đúng **HealthKit capability**, Info.plist usage description và code signing.
- [ ] Kiểm **isHealthDataAvailable()**; không query ở môi trường không hỗ trợ.
- [ ] Chỉ request **stepCount read** nếu không có use case ghi.
- [ ] Không coi requestAuthorization success là quyền read được xác nhận.
- [ ] Không dùng authorizationStatus(for:) để suy quyền read.
- [ ] Dùng **HKQuantitySample.uuid, sourceRevision, device, start/end, count** khi cần custom policy.
- [ ] Không coi **statistics cumulativeSum** là kết quả watch-first.
- [ ] Xử lý anchored queries/deletions/observer background theo OS policy và permission.
- [ ] Query trả rỗng dẫn đến **NoVisibleSamples**, không tự Ready(0).

### 38.4. Đồng bộ, UI và riêng tư

- [ ] Raw samples/projection được commit nhất quán với import status/cursor.
- [ ] Nạp dữ liệu chưa đầy đủ không thay projection thành giá trị “hoàn chỉnh”.
- [ ] Đồng hồ sync muộn có thể rebuild interval mà không cộng trùng.
- [ ] App profile change không trộn dữ liệu người dùng.
- [ ] Quyền thu hồi không tự biến total thành 0; retention/cleanup được kiểm.
- [ ] UI có thể xem **nguồn/khung thời gian/lý do chọn** để giải thích 2.480.
- [ ] Partial overlap và unknown source có trạng thái dễ hiểu và fallback.
- [ ] Có test UI trợ năng, không chỉ hiển thị khác nhau bằng màu.
- [ ] Không lưu/log raw health samples trong crash/analytics trái chính sách.
- [ ] Thời điểm đọc cuối cùng và tính mới được mô tả trung thực.

## 39. Tài liệu chính thức và điểm cần kiểm phiên bản

### 39.1. Android Health Connect

- [Android Developers — Track steps](https://developer.android.com/health-and-fitness/health-connect/features/steps): StepsRecord, permission, đọc và aggregate bước.
- [Android Developers — Get started with Health Connect](https://developer.android.com/health-and-fitness/health-connect/get-started): SDK/provider availability, permission và tích hợp.
- [Android Developers — Read raw data](https://developer.android.com/health-and-fitness/health-connect/read-data): ReadRecordsRequest, paging, source metadata và giới hạn lịch sử.
- [Android Developers — Read aggregated data](https://developer.android.com/health-and-fitness/health-connect/aggregate-data): COUNT_TOTAL, trùng dữ liệu và ưu tiên ứng dụng do người dùng cấu hình.
- [Android Developers — Health Connect](https://developer.android.com/health-and-fitness/health-connect): các hướng dẫn chính thức, API và cập nhật chính sách.
- [Android Developers — Health Connect permissions](https://developer.android.com/health-and-fitness/health-connect/manage-data): quản lý quyền/dữ liệu của Health Connect.

### 39.2. Apple HealthKit

- [Apple — About the HealthKit framework](https://developer.apple.com/documentation/healthkit/about-the-healthkit-framework): types, sources, devices và dữ liệu mẫu.
- [Apple — Authorizing access to health data](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data): quyền HealthKit và hạn chế suy luận quyền đọc.
- [Apple — HKAuthorizationStatus](https://developer.apple.com/documentation/healthkit/hkauthorizationstatus): trạng thái cho phép ghi/chia sẻ, không xác nhận read.
- [Apple — HKSampleQuery](https://developer.apple.com/documentation/healthkit/hksamplequery): truy vấn các sample có start/end/UUID.
- [Apple — HKStatisticsQuery](https://developer.apple.com/documentation/healthkit/hkstatisticsquery): thống kê sum bước theo semantics HealthKit.
- [Apple — HKStatisticsCollectionQuery](https://developer.apple.com/documentation/healthkit/hkstatisticscollectionquery): thống kê theo các khoảng cố định.
- [Apple — HKStatisticsOptions](https://developer.apple.com/documentation/healthkit/hkstatisticsoptions): cumulativeSum/separateBySource.
- [Apple — HKAnchoredObjectQuery](https://developer.apple.com/documentation/healthkit/hkanchoredobjectquery): changes, anchor và deletion.
- [Apple — HKDeletedObject](https://developer.apple.com/documentation/healthkit/hkdeletedobject): nhận diện sample đã bị xóa.

### 39.3. Bảo mật và kỹ thuật thời gian

- [OWASP MASVS](https://mas.owasp.org/MASVS/): privacy, storage và quản lý dữ liệu nhạy cảm trong mobile.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): repository/local data source và đồng bộ.
- [Java Time — ZoneId](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html): mapping date/zone sang mốc thời gian.

**Lưu ý cập nhật:** Tài liệu Health Connect/HealthKit, permission, background read, khả năng on-device step counting, metadata attribution và quy tắc tổng hợp có thể đổi theo OS/SDK hoặc cấu hình người dùng. Với mã sản xuất phải xác minh phiên bản thư viện, Android minSdk/targetSdk/SDK extensions, iOS deployment target/HealthKit entitlement và đặc tính provider thực. **Những đoạn code trong bài là ví dụ chuyên môn, chưa được build/chạy trên thiết bị trong STEP 4.**

## 40. Kết luận

**Đối chiếu bước chân giữa điện thoại và đồng hồ cần hai tầng chống trùng khác nhau.** Đầu tiên loại **bản gửi lại của cùng sample** theo **source + sample_id** để năm delivery trở thành **bốn sample duy nhất, tổng thô 3.380**. Sau đó đối chiếu **khoảng [start, end)**; ở **[07:00, 07:10)** đồng hồ **W1=960** thắng điện thoại **P1=900**, còn hai khoảng chỉ có một nguồn giữ **P2=700** và **W2=820**. Kết quả cuối cho fixture là **960 + 700 + 820 = 2.480 bước**, và **nạp lại không được làm tăng tổng**.

**Các khoảng chồng lấn một phần cần quy tắc riêng, không chia đều số bước khi thiếu timestamp của từng bước.** Health Connect và HealthKit giúp truy vấn dữ liệu sức khỏe nhưng có **quyền đọc, provenance, thuật toán aggregate và giới hạn đồng bộ khác nhau**. Khi sản phẩm yêu cầu watch-first theo từng khoảng, phải dùng raw samples có nguồn đáng tin và reconciler được kiểm thử trên cùng fixture; không tự nhận một tổng platform là đúng chính sách đó. Cuối cùng, **thiếu quyền, không có sample quan sát được và giá trị 0** phải được biểu diễn riêng, cùng với account isolation, local transaction, thay đổi/xóa sample, chính sách riêng tư và trải nghiệm có thể giải thích được. Đây là nền tảng để đồng bộ dữ liệu thiết bị đeo nhất quán trên Android và iOS.
