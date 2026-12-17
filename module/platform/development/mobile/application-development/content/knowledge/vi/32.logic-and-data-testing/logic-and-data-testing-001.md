# Unit test cho validation, state transition và logic nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **unit test** với integration test, UI test và end-to-end test trong ứng dụng Android/iOS.
2. Biến quy tắc nghiệp vụ được viết bằng lời thành **input, output, invariant, ví dụ biên và điều kiện thất bại** có thể kiểm tra.
3. Thiết kế hàm validation thuần, trả về lỗi có cấu trúc thay vì phụ thuộc UI, Toast hoặc thứ tự callback.
4. Viết test Kotlin/JUnit cho kiểm tra trường nhập, tập lỗi, giới hạn, dữ liệu Unicode, ngày giờ, tiền và ownership.
5. Viết test Swift/XCTest cho chính sách tương đương; phân biệt độ dài Unicode scalar, ký tự hiển thị và bytes.
6. Dùng **transition table** và reducer/state machine để kiểm tra mọi chuyển trạng thái hợp lệ, không hợp lệ và idempotent.
7. Kiểm tra business invariants: một draft thuộc đúng account/tenant, PENDING không thành SYNCED, retry không tạo hiệu ứng trùng.
8. Tách dependency clock, UUID, network, repository, permission/protocol, scheduler và logger bằng các seam rõ ràng.
9. Kiểm thử Kotlin coroutine bằng runTest, StandardTestDispatcher, virtual time và cancellation; Swift async/await bằng XCTest và điều phối giả có thể kiểm soát.
10. Phát hiện test yếu: kiểm tra implementation details, quá nhiều mock, dữ liệu fixture mơ hồ, assertion không quan sát kết quả nghiệp vụ.
11. Thiết kế property-based, metamorphic, parameterized, mutation và model-based testing có kiểm soát.
12. Xây ma trận ca kiểm thử, bài thực hành, checklist kiểm soát chất lượng và hướng tích hợp vào CI.

**Ngữ cảnh:** Bài thuộc chương **Kiểm thử logic và dữ liệu** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, hiểu vòng đời, quyền, lưu ngoại tuyến và tác vụ nền; cân nhắc khi nào nên dùng giải pháp đa nền tảng. Không có SPECIAL_NOTE bổ sung.

**Tình huống xuyên suốt — FieldReports:** An đăng nhập tài khoản **A**, tenant **X**, soạn báo cáo hiện trường **R-104**. Báo cáo có mô tả, ảnh đính kèm và vị trí; sau khi lưu cục bộ có thể đồng bộ qua operation **P-104**. Bình dùng tài khoản **B**, tenant **Y**, trên cùng điện thoại sau đó. Mọi mã/số liệu minh họa dưới đây là **quy tắc giả định của bài tập**, không khẳng định cấu hình thực của sản phẩm.

**Thông điệp chính:** Unit test tốt không đếm số dòng được thực thi; nó chứng minh **đầu vào nào tạo kết quả nào**, **trạng thái nào tuyệt đối không thể xảy ra**, và **luật nghiệp vụ vẫn đúng khi UI, hệ điều hành, mạng hoặc thời gian thay đổi**.

## 1. Vì sao cần test logic trước khi test giao diện?

Một form kiểm thử UI có thể điền mô tả, nhấn Lưu, thấy thông báo xanh và kết luận “hoạt động”. Nhưng các tình huống sau vẫn có thể sai:

- Mô tả đúng 500 Unicode code points bị cắt còn 499 vì code trên Android dùng UTF-16 length.
- Có 6 ảnh nhưng validator chỉ kiểm tra từng ảnh, quên giới hạn tổng số.
- Vĩ độ 95° được lưu như một tọa độ hợp lệ.
- Tọa độ người dùng tự chọn được ghi nhãn “GPS đã xác thực”.
- Local database vừa lưu xong nhưng UI ghi “Đã đồng bộ máy chủ”.
- Timeout sau server commit tạo operation ID mới và báo cáo nhân đôi.
- Callback đồng bộ của account A ghi dữ liệu vào account B vì app đã đổi user.
- Đơn giá được cộng bằng số thực nhị phân, gây lệch tổng ở một số trường hợp.

Đây là **lỗi logic miền nghiệp vụ**. Chúng nên bị phát hiện trong unit test nhanh, không đợi một robot UI thao tác hàng trăm trường hợp trên thiết bị thật.

### 1.1. Unit test không thay mọi loại test

| Loại test | Đối tượng | Điều chứng minh | Điều không chứng minh |
| --- | --- | --- | --- |
| Unit | Hàm/policy/reducer/domain service cô lập | Logic với bộ input xác định | SQLite, OS, mạng thật |
| Component | ViewModel/use case với fake dependencies | Orchestration tại ranh giới component | Quá trình OS phân phối job |
| Integration | Repository + database/HTTP adapter/serializer | Các thành phần trao đổi đúng contract | Toàn bộ hành trình thiết bị |
| UI | SwiftUI/UIKit/Compose/Views | Màn hình hiển thị và tương tác đúng | Chữ ký server/transaction backend |
| End-to-end | App + môi trường triển khai | Hành trình hợp nhất trong điều kiện test | Mọi race và mọi trạng thái biên |

**Chủ đề chính của bài:** Unit test cho validation, state transition, business decisions. Các phần database/OS sẽ được nhắc tới như **ranh giới cần integration test**, không cố chứng minh bằng mock.

## 2. Trước khi viết test: đặc tả một quy tắc quan sát được

Quy tắc mơ hồ: “Báo cáo hợp lệ khi mô tả đủ dài, có tối đa vài ảnh và vị trí hợp lệ”.

Quy tắc đo được (giả định bài học):

| ID | Điều kiện | Kết quả cần kiểm tra |
| --- | --- | --- |
| VAL-DESC-01 | Trim mô tả; từ 10 đến 500 Unicode scalar values | Hợp lệ |
| VAL-DESC-02 | Mô tả còn dưới 10 scalars | Lỗi DESCRIPTION_TOO_SHORT |
| VAL-DESC-03 | Mô tả trên 500 scalars | Lỗi DESCRIPTION_TOO_LONG |
| VAL-ATT-01 | Tối đa 5 ảnh, mỗi ảnh không quá 10 MiB | Hợp lệ nếu các điều kiện khác đúng |
| VAL-ATT-02 | Tổng bytes của ảnh không quá 25 MiB | Hợp lệ |
| VAL-ATT-03 | Một ảnh có kích thước 0 hoặc âm | Lỗi ATTACHMENT_SIZE_INVALID |
| VAL-GEO-01 | Vĩ độ trong [-90, 90], kinh độ trong [-180, 180] | Hợp lệ |
| VAL-GEO-02 | NaN, Infinity hoặc tọa độ ngoài miền | Lỗi LOCATION_OUT_OF_RANGE |
| VAL-GEO-03 | Khi policy yêu cầu xác minh thiết bị, manual pin không đủ | Lỗi DEVICE_LOCATION_REQUIRED |
| VAL-OWNER-01 | Report thuộc authenticated account/tenant đang hành động | Cho phép tiếp tục |
| VAL-OWNER-02 | Owner khác hoặc phiên đã chuyển | Reject, không tự đổi chủ sở hữu |

**MiB** ở đây là 1.048.576 bytes, không phải “MB” tính thập phân. Mỗi thông số do sản phẩm giả định; ở dự án thật cần lấy từ yêu cầu đã duyệt. Ngưỡng inclusive/exclusive phải được chỉ định rõ trước test.

### 2.1. Given–When–Then

~~~text
Given: mô tả có đúng 10 Unicode scalar values, không có ảnh, vị trí trống
When: validate với policy không yêu cầu GPS hoặc ảnh
Then: không có lỗi mô tả

Given: mô tả còn 9 Unicode scalar values sau trim
When: validate cùng policy
Then: có DESCRIPTION_TOO_SHORT

Given: report thuộc A/X, actor thuộc B/Y
When: kiểm tra policy sửa báo cáo
Then: OWNER_MISMATCH, không ghi dữ liệu
~~~

**Gợi ý:** Không viết test tên “testValidation()” với mười assertion không liên quan. Mỗi test nên nói hành vi đang chứng minh hoặc dùng parameterized case có tên rõ.

## 3. Mô hình dữ liệu nhỏ, đủ để kiểm thử

Trong bài này, dùng domain models không phụ thuộc Android Context, UIViewController, database entity hay JSON framework.

~~~text
ReportDraft:
  reportId
  accountId
  tenantId
  description
  attachments: [{id, byteCount, mimeTypeHint}]
  location?: {latitude, longitude, source}

ValidationPolicy:
  minDescriptionScalars = 10
  maxDescriptionScalars = 500
  maxAttachmentCount = 5
  maxAttachmentBytes = 10 * 1024 * 1024
  maxTotalAttachmentBytes = 25 * 1024 * 1024
  requireDeviceLocation = false

ValidationOutcome:
  Valid
  Invalid(Set<DomainErrorCode>)
~~~

**Không trộn UI validation với server authorization:** Validation giúp thông báo form và từ chối input sai; backend vẫn phải xác minh user được sửa R-104 và source của ảnh/vị trí không bị giả. Client báo source=DEVICE không tự chứng minh tọa độ do phần cứng cung cấp.

### 3.1. Hai kiểu lỗi khác nhau

- **Syntactic/structural:** thiếu mô tả, số bytes âm, giá trị tọa độ không hữu hạn.
- **Business/authorization:** owner mismatch, report locked, policy yêu cầu GPS chứng thực, quota tenant đã hết.

Không cho client dùng validation success để bypass backend AuthZ. Unit test client và backend có thể chia sẻ ví dụ contract, nhưng trust boundary vẫn nằm trên server.

## 4. Quy tắc thiết kế hàm validation thuần

Một hàm gần-pure có cấu trúc:

~~~text
validate(draft, policy) -> Set<ErrorCode>
~~~

Trong hàm này:

- Không đọc đồng hồ hệ thống.
- Không gọi mạng, location service, database hoặc Settings.
- Không hiển thị Toast/Alert trực tiếp.
- Không mutate draft input.
- Không sinh UUID mới.
- Không thay đổi current user singleton.
- Không chọn ngôn ngữ thông báo.
- Mỗi lần gọi với cùng input/policy trả cùng kết quả.

**Lợi ích:** Deterministic tests, không đợi thiết bị hoặc permission, dễ kiểm tra biên và tập lỗi. UI sẽ map ErrorCode thành thông điệp đã bản địa hóa ở lớp khác.

### 4.1. Trả tất cả lỗi hay chỉ lỗi đầu tiên?

Cả hai có thể đúng tùy UX; bài chọn **tập lỗi** để form hiển thị nhiều trường cần sửa cùng lúc. Unit test không phụ thuộc thứ tự duyệt lỗi. Nếu sản phẩm yêu cầu thứ tự ưu tiên, định nghĩa riêng một ordered error list và test thứ tự đó.

### 4.2. Lỗi validation không phải exception cho input bình thường

Không throw chỉ vì user nhập ít ký tự. Trả Invalid(errors). Exception dành cho vi phạm contract lập trình, lỗi hệ thống hoặc những tình huống được thiết kế riêng. Điều này giúp ViewModel hiển thị trạng thái dễ kiểm thử.

## 5. Kotlin: triển khai validation có lỗi rõ ràng

~~~kotlin
data class AttachmentDraft(
    val id: String,
    val byteCount: Long
)

enum class LocationOrigin {
    DEVICE, USER_PIN
}

data class ReportLocation(
    val latitude: Double,
    val longitude: Double,
    val origin: LocationOrigin
)

data class ReportDraft(
    val reportId: String,
    val accountId: String,
    val tenantId: String,
    val description: String,
    val attachments: List<AttachmentDraft>,
    val location: ReportLocation?
)

data class ReportPolicy(
    val minDescriptionScalars: Int = 10,
    val maxDescriptionScalars: Int = 500,
    val maxAttachmentCount: Int = 5,
    val maxAttachmentBytes: Long = 10L * 1024 * 1024,
    val maxTotalBytes: Long = 25L * 1024 * 1024,
    val requireDeviceLocation: Boolean = false
)

enum class ReportError {
    DESCRIPTION_TOO_SHORT,
    DESCRIPTION_TOO_LONG,
    TOO_MANY_ATTACHMENTS,
    ATTACHMENT_SIZE_INVALID,
    ATTACHMENT_TOO_LARGE,
    TOTAL_BYTES_EXCEEDED,
    DUPLICATE_ATTACHMENT_ID,
    LOCATION_OUT_OF_RANGE,
    DEVICE_LOCATION_REQUIRED
}

sealed interface ValidationResult {
    data object Valid : ValidationResult
    data class Invalid(
        val errors: Set<ReportError>
    ) : ValidationResult
}

fun validateReport(
    report: ReportDraft,
    policy: ReportPolicy = ReportPolicy()
): ValidationResult {
    val errors = mutableSetOf<ReportError>()
    val trimmed = report.description.trim()
    val scalars = trimmed.codePointCount(0, trimmed.length)

    if (scalars < policy.minDescriptionScalars) {
        errors += ReportError.DESCRIPTION_TOO_SHORT
    }
    if (scalars > policy.maxDescriptionScalars) {
        errors += ReportError.DESCRIPTION_TOO_LONG
    }
    if (report.attachments.size > policy.maxAttachmentCount) {
        errors += ReportError.TOO_MANY_ATTACHMENTS
    }
    if (report.attachments.map { it.id }.toSet().size
        != report.attachments.size) {
        errors += ReportError.DUPLICATE_ATTACHMENT_ID
    }

    var total = 0L
    for (a in report.attachments) {
        if (a.byteCount <= 0L) {
            errors += ReportError.ATTACHMENT_SIZE_INVALID
        }
        if (a.byteCount > policy.maxAttachmentBytes) {
            errors += ReportError.ATTACHMENT_TOO_LARGE
        }
        // Policy maxTotalBytes is small enough in this model,
        // but production may need checked addition for Long overflow.
        if (a.byteCount > 0 &&
            total <= Long.MAX_VALUE - a.byteCount) {
            total += a.byteCount
        } else if (a.byteCount > 0) {
            errors += ReportError.TOTAL_BYTES_EXCEEDED
        }
    }
    if (total > policy.maxTotalBytes) {
        errors += ReportError.TOTAL_BYTES_EXCEEDED
    }

    val loc = report.location
    if (loc != null) {
        val latOk = loc.latitude.isFinite() &&
            loc.latitude in -90.0..90.0
        val lonOk = loc.longitude.isFinite() &&
            loc.longitude in -180.0..180.0
        if (!latOk || !lonOk) {
            errors += ReportError.LOCATION_OUT_OF_RANGE
        }
    }
    if (policy.requireDeviceLocation &&
        loc?.origin != LocationOrigin.DEVICE) {
        errors += ReportError.DEVICE_LOCATION_REQUIRED
    }

    return if (errors.isEmpty()) {
        ValidationResult.Valid
    } else {
        ValidationResult.Invalid(errors)
    }
}
~~~

**Giới hạn của ví dụ:** Đây là domain code Kotlin/JVM/Android; cú pháp `data object` cần Kotlin 1.9 trở lên (với phiên bản cũ, đổi sang `object` theo quy tắc equality phù hợp). codePointCount đếm Unicode code points, **không** phải grapheme clusters mà người dùng nhìn thấy. Chuẩn trim() giữa Kotlin và Swift có thể khác với một số Unicode whitespace; cần đặc tả canonical normalization nếu hợp đồng yêu cầu parity tuyệt đối. MIME type hint từ provider chưa được verify. Vì có mục tiêu học validation logic, code chưa kiểm tra policy configuration bất hợp lệ (min > max, quota âm), chưa kiểm tra bằng chứng vị trí hoặc quota trên server. Thêm invariant cho policy constructor hoặc chỉ dùng catalog backend-validated.

### 5.1. Không âm thầm “sửa” dữ liệu sai khi validate

Một lỗi khác là tự cắt mọi mô tả dài 501 ký tự còn 500, tạo mất thông tin người dùng và làm unit test không nhìn thấy lỗi. Nếu UX muốn cắt khi nhập, đó là **normalization policy riêng** và phải thông báo, không là side effect bất ngờ trong validateReport.

## 6. Kotlin/JUnit: tạo fixture có ý nghĩa

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ReportValidationTest {

    private fun validDraft(
        description: String = "abcdefghij",
        attachments: List<AttachmentDraft> = emptyList(),
        location: ReportLocation? = null
    ) = ReportDraft(
        reportId = "R-104",
        accountId = "A",
        tenantId = "X",
        description = description,
        attachments = attachments,
        location = location
    )

    @Test
    fun exactlyMinimumDescriptionIsValid() {
        val result = validateReport(
            validDraft(description = "a".repeat(10))
        )
        assertEquals(ValidationResult.Valid, result)
    }

    @Test
    fun oneBelowMinimumReturnsShortError() {
        val result = validateReport(
            validDraft(description = "a".repeat(9))
        )
        assertEquals(
            ValidationResult.Invalid(
                setOf(ReportError.DESCRIPTION_TOO_SHORT)
            ),
            result
        )
    }

    @Test
    fun maximumDescriptionAccepted() {
        val result = validateReport(
            validDraft(description = "a".repeat(500))
        )
        assertEquals(ValidationResult.Valid, result)
    }

    @Test
    fun oneAboveMaximumRejected() {
        val result = validateReport(
            validDraft(description = "a".repeat(501))
        )
        assertEquals(
            ValidationResult.Invalid(
                setOf(ReportError.DESCRIPTION_TOO_LONG)
            ),
            result
        )
    }

    @Test
    fun twoIndependentErrorsAreReturned() {
        val result = validateReport(
            validDraft(
                description = "short",
                attachments = listOf(
                    AttachmentDraft("image-1", 0L)
                )
            )
        )

        assertTrue(result is ValidationResult.Invalid)
        assertEquals(
            setOf(
                ReportError.DESCRIPTION_TOO_SHORT,
                ReportError.ATTACHMENT_SIZE_INVALID
            ),
            (result as ValidationResult.Invalid).errors
        )
    }
}
~~~

Bản ví dụ giả định ReportDraft, ValidationResult và ReportPolicy ở mục 5 nằm trong cùng module/package và thư viện JUnit 4 có trong test dependencies. Chạy trong **local JVM unit tests** khi lớp domain không phụ thuộc Android framework.

### 6.1. Test name và assertion cho thấy hợp đồng

Tên `exactlyMinimumDescriptionIsValid()` có thông tin hơn `testDescription1()`. Assertion so **giá trị ValidationResult** thay vì xác nhận mock function validate được gọi một lần. Tập lỗi là một phần contract, không phụ thuộc thứ tự được sinh.

## 7. Test biên: dưới, đúng, trên; không chỉ “nhập hợp lệ”

Một boundary matrix:

| Thuộc tính | Dưới ngưỡng | Tại ngưỡng | Trên ngưỡng |
| --- | --- | --- | --- |
| Độ dài mô tả tối thiểu 10 scalars | 9 → reject | 10 → accept | 11 → accept |
| Độ dài tối đa 500 scalars | 499 → accept | 500 → accept | 501 → reject |
| Số ảnh tối đa 5 | 4 → accept | 5 → accept | 6 → reject |
| Từng ảnh tối đa 10 MiB | 10 MiB − 1 → accept | 10 MiB → accept | 10 MiB + 1 → reject |
| Tổng ảnh tối đa 25 MiB | 25 MiB − 1 → accept | 25 MiB → accept | 25 MiB + 1 → reject |
| Vĩ độ tối đa 90 | 89.999 → accept | 90 → accept | 90.001 → reject |
| Kinh độ tối thiểu −180 | −180.001 → reject | −180 → accept | −179.999 → accept |

**Chú ý:** Những dòng thử dung lượng giả định các trường còn lại hợp lệ; không đưa 3 ảnh cùng 10 MiB (tổng 30 MiB) vào ca kiểm tra “mỗi ảnh 10 MiB hợp lệ”, vì total-bytes rule sẽ đúng khi từ chối. Test nên cô lập một điều kiện mỗi lần hoặc khẳng định chính xác tập lỗi tổng hợp.

### 7.1. Nullable, blank và whitespace

Thử `""`, `"   "`, `"\n\t"`, chuỗi có khoảng trắng đầu/cuối, chuỗi chỉ có combining mark, emoji, surrogate pair và Unicode normalization. Một UI nhập 10 “ký tự nhìn thấy” không nhất thiết có 10 Unicode code points; hợp đồng cần ghi rõ đo theo gì. Tránh viết test trông đợi kết quả khác nhau giữa hai nền tảng mà không có lý do.

### 7.2. NaN/Infinity và −0.0

Mọi phép so sánh lớn/nhỏ với NaN có thể cho false khiến validator sơ sài bỏ qua. Kiểm tra `isFinite()`. Giá trị `−0.0` là finite và nằm trong giới hạn; đừng tự cho là vị trí không hợp lệ nếu chưa có quy tắc sản phẩm.

## 8. Kiểm thử Unicode và chuẩn hóa chéo Android–iOS

Kotlin/JVM String.length đếm UTF-16 code units; Swift String.count đếm extended grapheme clusters; UTF-8 size đếm bytes. Mỗi cách khác nhau với emoji, combining accents và một số ký tự khác.

Ví dụ khái niệm:

~~~text
Text: "👍"
  Unicode scalar values: 1
  UTF-16 code units: 2
  UTF-8 bytes: 4
  Swift Character count: 1

Text: "e" + combining acute accent
  Unicode scalar values: 2
  UTF-16 code units: 2
  UTF-8 bytes: 3
  Swift Character count: 1
~~~

**Trước khi test parity**, hai nền tảng và backend phải thống nhất: đếm Unicode scalars (như bài minh họa), normalized NFC rồi đếm, hay số grapheme clusters. Một hệ thống với policy "tối đa 500 ký tự hiển thị" không nên kiểm tra bằng codePointCount mà không xem lại đặc tả.

### 8.1. Golden fixtures cho nhiều nền tảng

Tạo một bộ test vectors được nhúng hoặc chia sẻ qua mã nguồn theo quy trình dự án, gồm `input`, `normalizedInput`, `expectedScalarCount`, `expectedErrors`. Tránh sao chép thủ công bảng trong hai test suites rồi để chính sách Android lệch iOS. Trong bài học này không tạo thêm tệp fixture; chỉ mô tả hợp đồng.

## 9. Swift: validation thuần có cùng định nghĩa kiểm thử

~~~swift
import Foundation

enum LocationOrigin: Equatable {
    case device
    case userPin
}

struct ReportLocation {
    let latitude: Double
    let longitude: Double
    let origin: LocationOrigin
}

struct AttachmentDraft {
    let id: String
    let byteCount: Int64
}

struct ReportDraft {
    let reportId: String
    let accountId: String
    let tenantId: String
    let description: String
    let attachments: [AttachmentDraft]
    let location: ReportLocation?
}

struct ReportPolicy {
    var minDescriptionScalars = 10
    var maxDescriptionScalars = 500
    var maxAttachmentCount = 5
    var maxAttachmentBytes: Int64 = 10 * 1024 * 1024
    var maxTotalBytes: Int64 = 25 * 1024 * 1024
    var requireDeviceLocation = false
}

enum ReportError: Hashable {
    case descriptionTooShort
    case descriptionTooLong
    case tooManyAttachments
    case attachmentSizeInvalid
    case attachmentTooLarge
    case totalBytesExceeded
    case duplicateAttachmentId
    case locationOutOfRange
    case deviceLocationRequired
}

func validateReport(
    _ report: ReportDraft,
    policy: ReportPolicy = ReportPolicy()
) -> Set<ReportError> {
    var errors = Set<ReportError>()
    let text = report.description.trimmingCharacters(
        in: .whitespacesAndNewlines
    )
    let count = text.unicodeScalars.count
    if count < policy.minDescriptionScalars {
        errors.insert(.descriptionTooShort)
    }
    if count > policy.maxDescriptionScalars {
        errors.insert(.descriptionTooLong)
    }
    if report.attachments.count > policy.maxAttachmentCount {
        errors.insert(.tooManyAttachments)
    }
    let ids = report.attachments.map(\.id)
    if Set(ids).count != ids.count {
        errors.insert(.duplicateAttachmentId)
    }

    var total: Int64 = 0
    for attachment in report.attachments {
        if attachment.byteCount <= 0 {
            errors.insert(.attachmentSizeInvalid)
        }
        if attachment.byteCount > policy.maxAttachmentBytes {
            errors.insert(.attachmentTooLarge)
        }
        if attachment.byteCount > 0 {
            let (sum, overflow) = total.addingReportingOverflow(
                attachment.byteCount
            )
            if overflow {
                errors.insert(.totalBytesExceeded)
            } else {
                total = sum
            }
        }
    }
    if total > policy.maxTotalBytes {
        errors.insert(.totalBytesExceeded)
    }

    if let location = report.location {
        let latOK = location.latitude.isFinite &&
            (-90.0...90.0).contains(location.latitude)
        let lonOK = location.longitude.isFinite &&
            (-180.0...180.0).contains(location.longitude)
        if !latOK || !lonOK {
            errors.insert(.locationOutOfRange)
        }
    }
    if policy.requireDeviceLocation &&
        report.location?.origin != .device {
        errors.insert(.deviceLocationRequired)
    }
    return errors
}
~~~

**Đối chiếu:** Với ASCII và ví dụ Unicode scalar trong bài, hai nền tảng theo cùng ý tưởng. Tuy nhiên `.trim()` Kotlin và `.whitespacesAndNewlines` Swift có thể không xử lý mọi Unicode whitespace y hệt. Nếu policy đòi một bộ chuẩn duy nhất, định nghĩa normalization algorithm chính xác và dùng golden vectors; không tuyên bố parity tuyệt đối chỉ vì các test ASCII đều xanh.

**Bảo mật:** `.origin == .device` là input domain, không phải attestation; backend vẫn xác minh quyền và provenance khi nghiệp vụ bắt buộc.

## 10. Swift/XCTest: test validation không phụ thuộc UI

~~~swift
import XCTest

final class ReportValidationTests: XCTestCase {

    private func validDraft(
        description: String = "abcdefghij",
        attachments: [AttachmentDraft] = [],
        location: ReportLocation? = nil
    ) -> ReportDraft {
        ReportDraft(
            reportId: "R-104",
            accountId: "A",
            tenantId: "X",
            description: description,
            attachments: attachments,
            location: location
        )
    }

    func testMinimumAndMaximumDescription() {
        XCTAssertTrue(
            validateReport(
                validDraft(description: String(repeating: "a", count: 10))
            ).isEmpty
        )
        XCTAssertTrue(
            validateReport(
                validDraft(description: String(repeating: "a", count: 500))
            ).isEmpty
        )
    }

    func testTooShortAndTooLong() {
        XCTAssertEqual(
            validateReport(
                validDraft(description: String(repeating: "a", count: 9))
            ),
            [.descriptionTooShort]
        )
        XCTAssertEqual(
            validateReport(
                validDraft(description: String(repeating: "a", count: 501))
            ),
            [.descriptionTooLong]
        )
    }

    func testInvalidLocationAndDuplicateAttachmentId() {
        let result = validateReport(
            validDraft(
                attachments: [
                    AttachmentDraft(id: "a1", byteCount: 100),
                    AttachmentDraft(id: "a1", byteCount: 200)
                ],
                location: ReportLocation(
                    latitude: .nan,
                    longitude: 106.0,
                    origin: .userPin
                )
            )
        )
        XCTAssertEqual(
            result,
            [.duplicateAttachmentId, .locationOutOfRange]
        )
    }
}
~~~

XCTest là framework kiểm thử của Apple; Swift Testing cũng có các macros `@Test`, `#expect` và hỗ trợ async, nhưng không cần đổi cả dự án sang một framework để viết bài học này. **Hãy giữ tên test phản ánh yêu cầu**, không gắn mọi test với một UIViewController.

### 10.1. Lỗi Swift thường gặp

- Dùng `String.count` trong Swift nhưng `.length` trong Kotlin rồi khẳng định cả hai cùng “500 ký tự”.
- Dùng `Double.nan`/`.infinity` mà không test.
- Dùng `XCTAssertNotNil(result)` cho một kết quả Invalid có lỗi sai.
- Tạo `Date()` bên trong validator khiến test phụ thuộc thời gian hiện tại.
- Chụp và so snapshot của một Alert thay vì so error code rồi thêm UI test riêng.

## 11. Tách normalization, validation và authorization

Một pipeline tốt:

~~~mermaid
flowchart TD
    INPUT["Raw UI input"] --> NORMALIZE["Normalize by explicit policy"]
    NORMALIZE --> VALIDATE["Pure syntactic/domain validation"]
    VALIDATE --> USER{"Invalid?"}
    USER -- "Yes" --> ERR["Return typed errors to UI"]
    USER -- "No" --> AUTH["Authenticated owner and tenant policy"]
    AUTH --> STORAGE["Persist local draft transaction"]
    STORAGE --> SYNC["Optional outbox and server validation"]
    SYNC --> RESULT["Canonical server authorization/result"]
~~~

**Normalization** có thể thay biểu diễn (ví dụ NFC, trim theo danh sách ký tự được chuẩn hóa, chuẩn hóa số điện thoại). **Validation** quyết định hợp lệ. **Authorization** quyết định actor có quyền thao tác hay không. Không gộp thành một hàm `isValidAndAllowed()` tham chiếu global session, vì sẽ khó xác định lý do và khó test ranh giới bảo mật.

### 11.1. Server phải kiểm tra lại

Nếu backend nhận bản nháp từ client đã chỉnh sửa, nó vẫn phải xác minh validation/canonical normalization theo contract và kiểm tra user/tenant. Mobile unit test không phải lớp bảo vệ khỏi client bị sửa.

## 12. Bảng chuyển trạng thái trước khi viết reducer

Mô hình `SyncAggregate` cho P-104:

~~~text
SyncAggregate:
    reportId = R-104
    operationId = P-104
    accountId = A
    tenantId = X
    phase: LOCAL_SAVED | QUEUED | RUNNING |
           RETRYABLE | REMOTE_UNKNOWN |
           WAITING_AUTH | REJECTED | SYNCED
    serverRevision?
~~~

Transition table minh họa:

| Phase hiện tại | Event | Kết quả |
| --- | --- | --- |
| LOCAL_SAVED | REQUEST_SYNC | QUEUED |
| QUEUED | WORKER_STARTED | RUNNING |
| RUNNING | TIMEOUT_UNKNOWN | REMOTE_UNKNOWN |
| RUNNING | TEMPORARY_FAILURE | RETRYABLE |
| RUNNING | AUTH_EXPIRED | WAITING_AUTH |
| RUNNING | SERVER_REJECTED | REJECTED |
| RUNNING | SERVER_CONFIRMED đúng owner/op | SYNCED |
| REMOTE_UNKNOWN | SERVER_CONFIRMED đúng owner/op | SYNCED |
| RETRYABLE | RETRY_REQUESTED | QUEUED |
| WAITING_AUTH | OWNER_REAUTHENTICATED | QUEUED |
| SYNCED | DUPLICATE_CONFIRMED cùng revision | SYNCED (idempotent) |
| REJECTED | RETRY_REQUESTED tự động | InvalidTransition |
| QUEUED | SERVER_CONFIRMED giả, không có worker đã ghi | InvalidTransition theo contract bài |
| Bất kỳ | SERVER_CONFIRMED owner/op khác | RejectedWrongOwner, không mutate |

**Một reducer quyết định trạng thái**, không tự gửi network request hoặc đọc database. Hành động ngoài hệ thống diễn ra ở use case/command handler sau khi reducer cho phép.

## 13. Kotlin: reducer thuần cho state transition và identity fencing

~~~kotlin
enum class SyncPhase {
    LOCAL_SAVED,
    QUEUED,
    RUNNING,
    RETRYABLE,
    REMOTE_UNKNOWN,
    WAITING_AUTH,
    REJECTED,
    SYNCED
}

data class SyncAggregate(
    val reportId: String,
    val operationId: String,
    val accountId: String,
    val tenantId: String,
    val phase: SyncPhase,
    val serverRevision: Long? = null
)

sealed interface SyncEvent {
    data object RequestSync : SyncEvent
    data object WorkerStarted : SyncEvent
    data object TimeoutUnknown : SyncEvent
    data object TemporaryFailure : SyncEvent
    data object AuthExpired : SyncEvent
    data object ServerRejected : SyncEvent
    data object RetryRequested : SyncEvent
    data object OwnerReauthenticated : SyncEvent
    data class ServerConfirmed(
        val operationId: String,
        val accountId: String,
        val tenantId: String,
        val revision: Long
    ) : SyncEvent
}

sealed interface Transition {
    data class Accepted(val next: SyncAggregate) : Transition
    data object InvalidTransition : Transition
    data object WrongOwnerOrOperation : Transition
}

fun transition(
    previous: SyncAggregate,
    event: SyncEvent
): Transition {
    if (event is SyncEvent.ServerConfirmed) {
        if (event.operationId != previous.operationId ||
            event.accountId != previous.accountId ||
            event.tenantId != previous.tenantId) {
            return Transition.WrongOwnerOrOperation
        }
        if (previous.phase == SyncPhase.SYNCED &&
            previous.serverRevision == event.revision) {
            return Transition.Accepted(previous)
        }
        if (previous.phase !in setOf(
                SyncPhase.RUNNING,
                SyncPhase.REMOTE_UNKNOWN
            )) {
            return Transition.InvalidTransition
        }
        return Transition.Accepted(
            previous.copy(
                phase = SyncPhase.SYNCED,
                serverRevision = event.revision
            )
        )
    }

    val target = when (previous.phase to event) {
        SyncPhase.LOCAL_SAVED to SyncEvent.RequestSync ->
            SyncPhase.QUEUED
        SyncPhase.QUEUED to SyncEvent.WorkerStarted ->
            SyncPhase.RUNNING
        SyncPhase.RUNNING to SyncEvent.TimeoutUnknown ->
            SyncPhase.REMOTE_UNKNOWN
        SyncPhase.RUNNING to SyncEvent.TemporaryFailure ->
            SyncPhase.RETRYABLE
        SyncPhase.RUNNING to SyncEvent.AuthExpired ->
            SyncPhase.WAITING_AUTH
        SyncPhase.RUNNING to SyncEvent.ServerRejected ->
            SyncPhase.REJECTED
        SyncPhase.RETRYABLE to SyncEvent.RetryRequested ->
            SyncPhase.QUEUED
        SyncPhase.WAITING_AUTH to SyncEvent.OwnerReauthenticated ->
            SyncPhase.QUEUED
        else -> return Transition.InvalidTransition
    }
    return Transition.Accepted(previous.copy(phase = target))
}
~~~

**Ví dụ này cố ý chặt**: chỉ cho xác nhận từ RUNNING/REMOTE_UNKNOWN và duplicate SYNCED cùng revision; trong hệ thống thực, webhook/server reconciliation có thể tạo confirmation hợp lệ khi phase là QUEUED hoặc RETRYABLE. Khi đó **mở rộng transition table và test cùng với hợp đồng mới**, không thêm một nhánh “mọi trạng thái đều được SYNCED”. `OwnerReauthenticated` cũng chỉ là event đã được authentication adapter chứng thực đúng owner, không tin một Boolean client tự gửi.

### 13.1. Vì sao owner fencing nằm cả reducer và storage?

Reducer chống apply một event nhận sai account/op, nhưng nếu caller đã lấy aggregate sai từ repository hoặc `currentUser` toàn cục, vẫn có lỗ hổng. Local DB phải partition owner và backend kiểm tra AuthZ; unit test reducer là **một lớp**, không thay integration/security test.

## 14. Kotlin/JUnit: kiểm thử state transition và transition bị từ chối

Một test tốt kiểm tra **phase mới** và **mọi trường phải giữ nguyên**: reportId, operationId, accountId, tenantId. Nếu test chỉ `assertTrue(result is Transition.Accepted)`, reducer có thể đổi nhầm owner mà vẫn xanh.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SyncReducerTest {

    private val base = SyncAggregate(
        reportId = "R-104",
        operationId = "P-104",
        accountId = "A",
        tenantId = "X",
        phase = SyncPhase.LOCAL_SAVED
    )

    private fun accepted(
        previous: SyncAggregate,
        event: SyncEvent
    ): SyncAggregate {
        val result = transition(previous, event)
        assertTrue(result is Transition.Accepted)
        return (result as Transition.Accepted).next
    }

    @Test
    fun validEventsReachRunningWithoutChangingIdentity() {
        val queued = accepted(base, SyncEvent.RequestSync)
        assertEquals(SyncPhase.QUEUED, queued.phase)

        val running = accepted(
            queued, SyncEvent.WorkerStarted
        )
        assertEquals(SyncPhase.RUNNING, running.phase)
        assertEquals(base.reportId, running.reportId)
        assertEquals(base.operationId, running.operationId)
        assertEquals(base.accountId, running.accountId)
        assertEquals(base.tenantId, running.tenantId)
    }

    @Test
    fun timeoutUnknownDoesNotBecomeSynced() {
        val running = base.copy(phase = SyncPhase.RUNNING)
        val next = accepted(
            running, SyncEvent.TimeoutUnknown
        )
        assertEquals(SyncPhase.REMOTE_UNKNOWN, next.phase)
        assertEquals(null, next.serverRevision)
    }

    @Test
    fun confirmationOfAnotherAccountIsRejected() {
        val running = base.copy(phase = SyncPhase.RUNNING)
        val result = transition(
            running,
            SyncEvent.ServerConfirmed(
                operationId = "P-104",
                accountId = "B",
                tenantId = "Y",
                revision = 18
            )
        )
        assertEquals(
            Transition.WrongOwnerOrOperation,
            result
        )
        assertEquals(SyncPhase.RUNNING, running.phase)
    }

    @Test
    fun confirmedSameRevisionIsIdempotent() {
        val synced = base.copy(
            phase = SyncPhase.SYNCED,
            serverRevision = 18
        )
        val event = SyncEvent.ServerConfirmed(
            operationId = "P-104",
            accountId = "A",
            tenantId = "X",
            revision = 18
        )
        assertEquals(
            Transition.Accepted(synced),
            transition(synced, event)
        )
    }

    @Test
    fun directLocalSavedToSyncedIsNotAllowed() {
        val result = transition(
            base,
            SyncEvent.ServerConfirmed(
                operationId = "P-104",
                accountId = "A",
                tenantId = "X",
                revision = 18
            )
        )
        assertEquals(
            Transition.InvalidTransition, result
        )
    }
}
~~~

### 14.1. Kiểm tra đủ bảng bằng tests sinh từ dữ liệu

Ngoài ví dụ trên, cho mỗi dòng transition table một test case. Đối với mọi cặp phase/event **không được liệt kê**, kiểm tra reducer trả InvalidTransition hoặc error đúng policy. Đừng vô tình thêm `else -> ACCEPTED` chỉ để tránh viết test.

### 14.2. Phân biệt invalid và idempotent

Một event `ServerConfirmed` trùng **cùng revision** trên state SYNCED có thể là idempotent, trong khi `ServerConfirmed` mới khác revision trên state SYNCED cần reconciliation policy riêng. Một request từ account B phải bị chặn dù phase hiện tại là RUNNING hay SYNCED.

## 15. Swift: triển khai reducer độc lập với SwiftUI

~~~swift
import Foundation

enum SyncPhase: Equatable {
    case localSaved
    case queued
    case running
    case retryable
    case remoteUnknown
    case waitingAuth
    case rejected
    case synced
}

struct SyncSnapshot: Equatable {
    let reportId: String
    let operationId: String
    let accountId: String
    let tenantId: String
    var phase: SyncPhase
    var serverRevision: Int?
}

enum SyncEvent {
    case requestSync
    case workerStarted
    case timeoutUnknown
    case temporaryFailure
    case authExpired
    case serverRejected
    case retryRequested
    case ownerReauthenticated
    case serverConfirmed(
        operationId: String,
        accountId: String,
        tenantId: String,
        revision: Int
    )
}

enum SyncDecision: Equatable {
    case accepted(SyncSnapshot)
    case invalidTransition
    case wrongOwnerOrOperation
}

func reduce(
    _ previous: SyncSnapshot,
    _ event: SyncEvent
) -> SyncDecision {
    if case let .serverConfirmed(op, account, tenant, revision) = event {
        guard op == previous.operationId,
              account == previous.accountId,
              tenant == previous.tenantId else {
            return .wrongOwnerOrOperation
        }
        if previous.phase == .synced &&
            previous.serverRevision == revision {
            return .accepted(previous)
        }
        guard previous.phase == .running ||
              previous.phase == .remoteUnknown else {
            return .invalidTransition
        }
        var next = previous
        next.phase = .synced
        next.serverRevision = revision
        return .accepted(next)
    }

    let target: SyncPhase
    switch (previous.phase, event) {
    case (.localSaved, .requestSync):
        target = .queued
    case (.queued, .workerStarted):
        target = .running
    case (.running, .timeoutUnknown):
        target = .remoteUnknown
    case (.running, .temporaryFailure):
        target = .retryable
    case (.running, .authExpired):
        target = .waitingAuth
    case (.running, .serverRejected):
        target = .rejected
    case (.retryable, .retryRequested):
        target = .queued
    case (.waitingAuth, .ownerReauthenticated):
        target = .queued
    default:
        return .invalidTransition
    }
    var next = previous
    next.phase = target
    return .accepted(next)
}
~~~

**Cùng semantic với Kotlin:** Bản Swift cũng không tự gọi URLSession, Core Data/SwiftData, BGTaskScheduler hoặc SessionManager. Nếu production cần chuyển từ state khác sang SYNCED sau webhook, hãy cập nhật cả bảng và các tests chứ không mở vô điều kiện.

## 16. Swift/XCTest: test reducer và chống callback account cũ

~~~swift
import XCTest

final class SyncReducerTests: XCTestCase {

    private var base: SyncSnapshot {
        SyncSnapshot(
            reportId: "R-104",
            operationId: "P-104",
            accountId: "A",
            tenantId: "X",
            phase: .localSaved,
            serverRevision: nil
        )
    }

    func testLocalSavedCanBeQueued() {
        var queued = base
        queued.phase = .queued
        XCTAssertEqual(
            reduce(base, .requestSync),
            .accepted(queued)
        )
    }

    func testWrongOwnerConfirmationIsRejected() {
        var running = base
        running.phase = .running

        let decision = reduce(
            running,
            .serverConfirmed(
                operationId: "P-104",
                accountId: "B",
                tenantId: "Y",
                revision: 18
            )
        )
        XCTAssertEqual(
            decision, .wrongOwnerOrOperation
        )
        XCTAssertEqual(running.phase, .running)
    }

    func testNoPrematureSynced() {
        XCTAssertEqual(
            reduce(
                base,
                .serverConfirmed(
                    operationId: "P-104",
                    accountId: "A",
                    tenantId: "X",
                    revision: 18
                )
            ),
            .invalidTransition
        )
    }

    func testDuplicateConfirmationDoesNotMutateRevision() {
        var synced = base
        synced.phase = .synced
        synced.serverRevision = 18

        XCTAssertEqual(
            reduce(
                synced,
                .serverConfirmed(
                    operationId: "P-104",
                    accountId: "A",
                    tenantId: "X",
                    revision: 18
                )
            ),
            .accepted(synced)
        )
    }
}
~~~

### 16.1. Hai tầng xác nhận cùng một hành vi

Một golden test trên Android và một golden test trên iOS có thể khẳng định **cùng transition decision cho cùng input**. Với cross-platform app, có thể chia sẻ domain reducer, nhưng test adapter riêng vẫn cần để đảm bảo native callbacks được ánh xạ đúng event. Một callback OS bị gửi hai lần phải có test mapping sang event idempotent.

## 17. Unit test một use case: test result, không chỉ tương tác mock

Giả định `SubmitReportUseCase` đọc một operation từ outbox, kiểm tra owner rồi gọi `UploadGateway`; phản hồi có thể `Confirmed`, `TimeoutUnknown` hoặc `Rejected`. Một thiết kế tốt cần adapter interfaces nhỏ:

~~~kotlin
data class UploadOperation(
    val operationId: String,
    val reportId: String,
    val accountId: String,
    val tenantId: String
)

sealed interface GatewayResult {
    data class Confirmed(
        val operationId: String,
        val revision: Long
    ) : GatewayResult
    data object TimeoutUnknown : GatewayResult
    data object Unauthorized : GatewayResult
}

interface OperationStore {
    suspend fun get(operationId: String): UploadOperation?
    suspend fun recordTransition(
        operationId: String,
        result: GatewayResult
    )
}

interface UploadGateway {
    suspend fun submit(
        operation: UploadOperation,
        bearerAccountId: String
    ): GatewayResult
}

sealed interface SubmitResult {
    data object MissingOperation : SubmitResult
    data object WrongOwner : SubmitResult
    data object DeferredForVerification : SubmitResult
    data object NeedAuth : SubmitResult
    data class Success(val revision: Long) : SubmitResult
}

class SubmitReportUseCase(
    private val store: OperationStore,
    private val gateway: UploadGateway
) {
    suspend fun submit(
        operationId: String,
        authenticatedAccountId: String,
        authenticatedTenantId: String
    ): SubmitResult {
        val op = store.get(operationId)
            ?: return SubmitResult.MissingOperation

        if (op.accountId != authenticatedAccountId ||
            op.tenantId != authenticatedTenantId) {
            return SubmitResult.WrongOwner
        }

        val response = gateway.submit(
            operation = op,
            bearerAccountId = authenticatedAccountId
        )
        store.recordTransition(operationId, response)

        return when (response) {
            is GatewayResult.Confirmed -> {
                if (response.operationId != op.operationId) {
                    // Mismatched canonical response must not grant.
                    SubmitResult.DeferredForVerification
                } else {
                    SubmitResult.Success(response.revision)
                }
            }
            GatewayResult.TimeoutUnknown ->
                SubmitResult.DeferredForVerification
            GatewayResult.Unauthorized ->
                SubmitResult.NeedAuth
        }
    }
}
~~~

**Điểm để cải tiến trong production:** Phải validate response `operationId` **trước** khi ghi durable transition, nếu `recordTransition` hiểu Confirmed là SYNCED. Đây là một **ví dụ để kiểm tra review code**: unit test nên phát hiện lỗ hổng này. Ở mục tiếp theo, ta sẽ sửa cách ghi state để không cho canonical response sai nhận diện tạo chuyển trạng thái thành công.

### 17.1. Một test có thể lộ bug kiến trúc

Trong test, fake gateway trả `Confirmed("P-OTHER", revision=18)` cho P-104. Nếu fake OperationStore ghi SYNCED ngay khi nhận Confirmed, `submit` trả DeferredForVerification nhưng storage đã bị làm sai. Assertion chỉ trên return value sẽ báo PASS giả; cần assert **cả state/effects của fake store**.

## 18. Sửa use case: validate trước durable effect

Một cách sửa:

~~~kotlin
class SafeSubmitReportUseCase(
    private val store: OperationStore,
    private val gateway: UploadGateway
) {
    suspend fun submit(
        operationId: String,
        authenticatedAccountId: String,
        authenticatedTenantId: String
    ): SubmitResult {
        val op = store.get(operationId)
            ?: return SubmitResult.MissingOperation

        if (op.accountId != authenticatedAccountId ||
            op.tenantId != authenticatedTenantId) {
            return SubmitResult.WrongOwner
        }

        val raw = gateway.submit(
            operation = op,
            bearerAccountId = authenticatedAccountId
        )
        val validated = when (raw) {
            is GatewayResult.Confirmed ->
                if (raw.operationId == op.operationId) raw
                else GatewayResult.TimeoutUnknown
            else -> raw
        }

        store.recordTransition(operationId, validated)

        return when (validated) {
            is GatewayResult.Confirmed ->
                SubmitResult.Success(validated.revision)
            GatewayResult.TimeoutUnknown ->
                SubmitResult.DeferredForVerification
            GatewayResult.Unauthorized ->
                SubmitResult.NeedAuth
        }
    }
}
~~~

**Chỉ sửa bước mapping là chưa đủ để đạt production:** Store cần transaction/ownership compare-and-set; backend kiểm tra operation idempotency và account/tenant. `TimeoutUnknown` ở đây nghĩa “chưa đủ bằng chứng”, không nhất thiết socket thực sự timeout. Để chẩn đoán, có thể dùng reason code cụ thể như RESPONSE_ID_MISMATCH và đưa vào reconcile queue.

### 18.1. Test fake ghi nhận effects

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlinx.coroutines.test.runTest

class SafeSubmitReportUseCaseTest {

    private val operation = UploadOperation(
        operationId = "P-104",
        reportId = "R-104",
        accountId = "A",
        tenantId = "X"
    )

    private class FakeStore(
        private val operation: UploadOperation
    ) : OperationStore {
        val recorded = mutableListOf<GatewayResult>()

        override suspend fun get(
            operationId: String
        ): UploadOperation? =
            operation.takeIf { it.operationId == operationId }

        override suspend fun recordTransition(
            operationId: String,
            result: GatewayResult
        ) {
            recorded += result
        }
    }

    @Test
    fun invalidResponseOperationNeverRecordedAsConfirmed() = runTest {
        val store = FakeStore(operation)
        val gateway = object : UploadGateway {
            override suspend fun submit(
                operation: UploadOperation,
                bearerAccountId: String
            ) = GatewayResult.Confirmed(
                operationId = "P-OTHER",
                revision = 18L
            )
        }
        val useCase = SafeSubmitReportUseCase(
            store, gateway
        )

        val result = useCase.submit(
            operationId = "P-104",
            authenticatedAccountId = "A",
            authenticatedTenantId = "X"
        )

        assertEquals(
            SubmitResult.DeferredForVerification,
            result
        )
        assertEquals(1, store.recorded.size)
        assertTrue(
            store.recorded.single() is GatewayResult.TimeoutUnknown
        )
    }

    @Test
    fun accountMismatchNeverCallsGateway() = runTest {
        val store = FakeStore(operation)
        var callCount = 0
        val gateway = object : UploadGateway {
            override suspend fun submit(
                operation: UploadOperation,
                bearerAccountId: String
            ): GatewayResult {
                callCount++
                return GatewayResult.Confirmed("P-104", 18L)
            }
        }

        val result = SafeSubmitReportUseCase(
            store, gateway
        ).submit("P-104", "B", "Y")

        assertEquals(SubmitResult.WrongOwner, result)
        assertEquals(0, callCount)
        assertTrue(store.recorded.isEmpty())
    }
}
~~~

**Ranh giới unit:** FakeStore không kiểm tra atomic transaction/locking, nên test này **chưa chứng minh** việc hai workers đồng thời không ghi hai lần vào SQLite/backend. Cần integration test cho schema uniqueness và server idempotency riêng. Tuy nhiên unit test đã chứng minh flow không gọi gateway khi chủ thể không hợp lệ và không ghi Confirmed khi response sai ID.

## 19. Test doubles: fake, stub, mock, spy và contract fake

| Loại | Ví dụ | Khi có ích | Cạm bẫy |
| --- | --- | --- | --- |
| Dummy | Opaque logger no-op | Dependency bắt buộc nhưng không dùng | Có thể che call sai nếu function thật cần effect |
| Stub | Clock trả mốc cố định, catalog trả policy | Test một điều kiện | Không nhận ra ghi sai side effect |
| Fake | In-memory outbox có state | Test use case đọc/ghi | Fake quá đơn giản, không đúng DB semantics |
| Spy | Ghi số lần gọi gateway | Kiểm tra không gọi khi sai owner | Bị lạm dụng để test thứ tự nội bộ |
| Mock | Kỳ vọng chính xác một contract call | Khi interaction chính là contract | Fragile trước refactor |
| Contract fake | Backend giả hỗ trợ idempotency key | Test retry/result cao hơn | Không thay server database thật |

**Ưu tiên:** Assert public result, emitted state và durable-intent effects trước. Chỉ assert số lần gọi khi đó là yêu cầu thực sự, ví dụ **không gọi gateway cho account B**. Tránh xây test phụ thuộc thứ tự `getX()`, `mapY()`, `logZ()` khi kết quả nghiệp vụ không đổi.

### 19.1. Fake tốt cần biểu diễn lỗi thật

Nếu repository fake luôn thành công trong một lần ghi, nó không thể phát hiện retry/rollback. Một fake có thể hỗ trợ `failOnSave`, `failAfterInsert`, `readsReturnStaleRevision`, `blockUntilReleased`, nhưng phải có hợp đồng rõ và test các tùy chọn. Khi cần chứng minh transaction/crash safety, nâng lên integration test DB/filesystem thật.

## 20. Kotlin coroutines-test: runTest và virtual time

Thư viện **kotlinx-coroutines-test** cung cấp `runTest`, `TestCoroutineScheduler`, `StandardTestDispatcher`, `advanceTimeBy`, `runCurrent` và `advanceUntilIdle`. Theo tài liệu Kotlin, StandardTestDispatcher **không tự chạy ngay** các tasks mới scheduled; test phải nhường quyền hoặc điều khiển scheduler. Đừng dùng `Thread.sleep` để kiểm tra debounce/retry policy.

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Test

class VirtualTimeTest {

    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun delayPolicyUsesVirtualTime() = runTest {
        val events = mutableListOf<String>()

        launch {
            events += "started"
            delay(1_000)
            events += "ready"
        }

        runCurrent()
        assertEquals(listOf("started"), events)

        advanceTimeBy(999)
        runCurrent()
        assertEquals(listOf("started"), events)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(
            listOf("started", "ready"), events
        )
    }
}
~~~

**Ý nghĩa:** 1.000 ms là virtual time do scheduler điều khiển, không cần chờ một giây thật. Một unit test có thể chạy nhanh và xác định đúng mốc. Với `advanceTimeBy`, cần `runCurrent()` tại boundary theo scheduler contract; không assume task tại điểm kết thúc tự thực thi trước assertion trong mọi thư viện version.

### 20.1. Inject dispatcher thay vì hard-code Dispatchers.IO

Nếu use case gọi `withContext(Dispatchers.IO)` trực tiếp, test scheduler có thể không kiểm soát tác vụ đó, gây test chậm/flaky. Inject `CoroutineDispatcher` hoặc một abstraction thực thi; trong test dùng `StandardTestDispatcher(testScheduler)`.

### 20.2. Không nhầm virtual time với thời gian hệ thống và mạng

runTest không tự làm HTTP thật, Room I/O hay OS WorkManager scheduling deterministic. Khi dùng real dispatcher, real network hoặc blocking I/O, virtual clock không “nhảy qua” các tác vụ này. Kiểm thử WorkManager/URLSession thực bằng integration/device tests riêng.

## 21. Kotlin: test debounce và không gửi request quá sớm

Một use case nhỏ:

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class DraftDebouncer(
    private val scope: CoroutineScope,
    private val delayMs: Long = 300L,
    private val save: suspend (String) -> Unit
) {
    private var job: Job? = null

    fun changed(text: String) {
        job?.cancel()
        job = scope.launch {
            delay(delayMs)
            save(text)
        }
    }

    fun cancel() {
        job?.cancel()
    }
}
~~~

Test:

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class DraftDebouncerTest {

    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun onlyLastInputIsSavedAfterQuietPeriod() = runTest {
        val saved = mutableListOf<String>()
        val debouncer = DraftDebouncer(
            scope = this,
            delayMs = 300L
        ) { text -> saved += text }

        debouncer.changed("A")
        runCurrent()
        advanceTimeBy(100)
        debouncer.changed("AB")
        runCurrent()
        advanceTimeBy(299)
        runCurrent()
        assertEquals(emptyList<String>(), saved)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("AB"), saved)
    }
}
~~~

**Giới hạn sản phẩm:** Debounce cho hiệu năng không có nghĩa draft được lưu nếu app bị kill trước 300ms. UX autosave phải định nghĩa “đang lưu” và “đã lưu”; local commit chỉ khi repository xác nhận. Unit test debounce không thay process-death durability test. Trong production cần guard concurrency: một `save("A")` đã bắt đầu không tự rollback khi job bị cancel nếu DB transaction đã commit.

## 22. Cancellation và timeout: logic không được biến thành success

Một coroutine có thể bị hủy khi ViewModel cleared, người dùng logout, Worker bị stop hoặc Task có parent canceled. Unit test nên kiểm tra:

- Không emit SYNCED chỉ vì coroutine kết thúc hoặc bị canceled.
- Không ghi callback A vào B sau chuyển session.
- Resource cleanup hooks được gọi trong trường hợp có thể chạy.
- Không nuốt CancellationException bằng `catch (Exception) { return Success }`.
- HTTP timeout sau request có thể thuộc REMOTE_UNKNOWN, không tự “server rollback”.
- Dữ liệu đã local commit không bị xóa chỉ vì job nền cancel.

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun guardedSync(
    operationId: String,
    execute: suspend (String) -> GatewayResult
): GatewayResult {
    return try {
        execute(operationId)
    } catch (cancel: CancellationException) {
        // Preserve cooperative cancellation.
        throw cancel
    } catch (error: Exception) {
        // For a request possibly sent, do not conclude
        // the server did not commit.
        GatewayResult.TimeoutUnknown
    }
}
~~~

**Cảnh báo:** Mapping mọi exception thành TimeoutUnknown chỉ là policy bảo thủ ví dụ cho network operation; lỗi cấu hình/validation có thể là definitive failure. Production cần phân loại timeout vs HTTP 4xx/5xx, parse, auth, TLS, disk; không coi `Exception` tổng quát là lỗi mạng có thể retry vô hạn.

### 22.1. Test cancellation phải có điểm đồng bộ

Đừng viết `launch { sync() }; job.cancel()` rồi tin test đã chạy qua đoạn gửi request. Dùng fake suspend barrier/CompletableDeferred và assert khi coroutine đã thật sự vào vùng cần hủy. Với Kotlin `runTest`, `runCurrent()` và `CompletableDeferred` cho phép điều phối; cancellation có thể đến trước/sau commit, nên test riêng hai trường hợp.

## 23. Swift async/await: XCTest thay sleep bằng điểm đồng bộ

XCTest hỗ trợ test method `async` hoặc `async throws`. Với Swift concurrency, có thể await trực tiếp. Với delegate/callback truyền thống, dùng XCTestExpectation khi phù hợp. Đừng tạo test gọi Task rồi chờ `sleep(1)` không có điều kiện quan sát.

~~~swift
import Foundation
import XCTest

protocol ReportStatusProvider: Sendable {
    func status(
        for operationId: String
    ) async throws -> String
}

struct FakeStatusProvider: ReportStatusProvider {
    let value: String

    func status(
        for operationId: String
    ) async throws -> String {
        value
    }
}

struct ReportStatusUseCase {
    let provider: any ReportStatusProvider

    func isSynced(
        operationId: String
    ) async throws -> Bool {
        let status = try await provider.status(
            for: operationId
        )
        return status == "SERVER_CONFIRMED"
    }
}

final class AsyncReportTests: XCTestCase {

    func testOnlyConfirmedMeansSynced() async throws {
        let pending = ReportStatusUseCase(
            provider: FakeStatusProvider(
                value: "REMOTE_UNKNOWN"
            )
        )
        let confirmed = ReportStatusUseCase(
            provider: FakeStatusProvider(
                value: "SERVER_CONFIRMED"
            )
        )

        let pendingValue = try await pending.isSynced(
            operationId: "P-104"
        )
        let confirmedValue = try await confirmed.isSynced(
            operationId: "P-104"
        )

        XCTAssertFalse(pendingValue)
        XCTAssertTrue(confirmedValue)
    }
}
~~~

**Bài học:** Không cần chạy URLSession thật để kiểm tra một quyết định “chỉ SERVER_CONFIRMED mới tính là synced”. API nên trả enum trạng thái thay String trong sản phẩm thực; đoạn code dùng String để minh họa một seam async nhỏ.

## 24. Swift concurrency: kiểm thử actor và owner switch

Một `actor` giúp serialize truy cập state nội bộ, nhưng mỗi actor method có `await`/reentrancy concerns; một use case có thể quan sát owner A trước await rồi owner B sau await. Luôn kiểm tra owner/generation ở **điểm commit**.

~~~swift
import Foundation

struct OwnerKey: Equatable, Sendable {
    let accountId: String
    let tenantId: String
    let generation: Int
}

actor OwnerFence {
    private var current: OwnerKey?

    func changeOwner(_ next: OwnerKey?) {
        current = next
    }

    func stillAllowed(
        original: OwnerKey
    ) -> Bool {
        current == original
    }
}
~~~

Test:

~~~swift
import XCTest

final class OwnerFenceTests: XCTestCase {

    func testLateResultOfAIsNotAcceptedByB() async {
        let fence = OwnerFence()
        let ownerA = OwnerKey(
            accountId: "A",
            tenantId: "X",
            generation: 42
        )
        let ownerB = OwnerKey(
            accountId: "B",
            tenantId: "Y",
            generation: 43
        )

        await fence.changeOwner(ownerA)
        await fence.changeOwner(ownerB)

        let accepted = await fence.stillAllowed(
            original: ownerA
        )
        XCTAssertFalse(accepted)
    }
}
~~~

**Không đủ để chứng minh toàn hệ thống an toàn:** Fake actor test này chỉ kiểm tra guard. Local DB cần bảo vệ owner tại write transaction, backend cần authz theo principal. Test riêng callback trả sai account và ensure effect không ghi vào B.

## 25. Thời gian, timezone và ngày hết hạn phải inject clock

Những lỗi khó phát hiện:

- Hàm lấy `Instant.now()`/`Date()` bên trong rồi test sát mốc thời gian thất bại ngẫu nhiên.
- So ngày theo timezone máy thay vì UTC hoặc timezone nghiệp vụ.
- Cộng “1 tháng” như 30 ngày cố định khi chính sách là calendar month.
- Xác định quyền “còn hạn” tại thời điểm bằng chính xác expiry mà thiếu quy tắc inclusive/exclusive.
- DST làm ngày có 23 hoặc 25 giờ; code cộng milliseconds giả định 24 giờ trong rule theo local day.
- Client clock bị user thay đổi nhưng backend vẫn tin expiresAt tự khai.
- Ngày hẹn trong report là local date, nhưng bị serialize sang instant có timezone khiến dịch ngày.

Một contract rõ:

~~~text
Premium valid interval: [startInstant, expiryInstant)
At time t:
    valid iff start <= t and t < expiry
Clock source for server access: backend trusted clock
Client display clock: for UX, not authority
~~~

### 25.1. Kotlin java.time.Clock

~~~kotlin
import java.time.Clock
import java.time.Instant

data class Validity(
    val startsAt: Instant,
    val expiresAt: Instant
)

fun isWithinValidity(
    validity: Validity,
    clock: Clock
): Boolean {
    val now = Instant.now(clock)
    return !now.isBefore(validity.startsAt) &&
        now.isBefore(validity.expiresAt)
}
~~~

Test dùng `Clock.fixed` ở **một nano giây trước**, **đúng** và **một nano giây sau** expiry nếu representation/precision của hệ thống hỗ trợ. Không gọi clock hệ thống trong test. Khi giao thức server có timestamp precision thấp hơn, phải đặc tả rounding.

### 25.2. Swift inject thời điểm

~~~swift
import Foundation

struct Validity {
    let startsAt: Date
    let expiresAt: Date
}

func isWithinValidity(
    _ validity: Validity,
    now: Date
) -> Bool {
    now >= validity.startsAt &&
        now < validity.expiresAt
}
~~~

Để test, truyền Date cố định thay Date() nội bộ; `Date` biểu diễn absolute time, không lưu “giờ địa phương” trần rồi suy rằng giống nhau ở mọi timezone. Cần test DateComponents/Calendar/TimeZone riêng nếu nghiệp vụ dựa theo ngày địa phương.

## 26. Logic tiền/quota: dùng số nguyên hoặc decimal, không Float/Double

Một báo cáo có số lượng vật tư hoặc phí xuất PDF. Nếu nghiệp vụ tính tiền, đừng viết:

~~~text
amount = 0.1 + 0.2
expect exactly 0.3 in binary floating point
~~~

**Kotlin/JVM:** dùng BigDecimal từ string/decimal input đúng policy hoặc `Long minorUnits` khi tiền tệ có đơn vị nhỏ xác định. Không khởi tạo BigDecimal từ Double nếu có thể tránh binary rounding.

~~~kotlin
import java.math.BigDecimal
import java.math.RoundingMode

fun totalPrice(
    unitPrice: BigDecimal,
    quantity: Int
): BigDecimal {
    require(quantity >= 0)
    return unitPrice
        .multiply(BigDecimal.valueOf(quantity.toLong()))
        .setScale(2, RoundingMode.HALF_EVEN)
}
~~~

**Ví dụ giả định:** Currency có 2 decimal places; thực tế JPY không có 2 fractional digits theo cách thông thường, một số đồng tiền khác có 3, taxes/discounts cũng có rounding policy riêng. Test cả currency metadata, rounding mode, overflow, negative quantity và tax order.

**Swift:** Foundation Decimal/NSDecimalNumber có thể dùng cho decimal money calculations, nhưng cần kiểm soát rounding, locale và serialization. Không parse “1,23” với locale cố định sai rồi âm thầm coi là 123. Nếu backend authoritative pricing, client calculation chỉ là preview.

### 26.1. Test các bất biến số lượng

- `quantity < 0` bị reject theo policy.
- `quantity == 0` có hợp lệ không? Phải định nghĩa.
- Tính tổng bằng đúng thuật toán làm tròn đã công bố.
- Không có overflow khi cộng byte totals hay credits.
- Dedupe cùng purchase effect key không cộng credits hai lần.
- Quota dùng `used + requested <= limit` cần phép cộng được kiểm soát tràn số.

## 27. Kiểm thử mapping dữ liệu: raw DTO không phải domain model

Ứng dụng nhận JSON, Intent extras, NSItemProvider hoặc database rows. Lỗi mapping có thể làm validation sai dù bản thân validator đã được test kỹ:

- Backend trả null nhưng converter biến thành số 0 và coi là tọa độ hợp lệ.
- `sizeBytes` là số âm hoặc vượt Long, bị wrap thành số dương.
- Enum mới `ON_HOLD` không được hỗ trợ, bị map sang ACTIVE.
- Giá trị `expiryTime` có offset, parser chuyển thành local date sai.
- `reportId` có dấu cách/Unicode khác được chuẩn hóa tùy tiện.
- Cùng một object bị deserialize thành hai identities khác nhau.
- Một field chưa có trong dữ liệu cũ bị thay bằng default không đúng policy.
- Unknown fields bị reject hoặc ignore trái contract versioning.
- Product quantity bị gán `1` khi API thực trả nhiều units.
- URL từ content provider bị chuyển thành filesystem path không hợp lệ.

### 27.1. Tách decoder và validator

~~~text
Raw payload bytes
    → Decoder(schema/version/encoding)
    → DTO (nullable, enum unknown, raw number)
    → Mapper (typed domain, explicit defaults)
    → Validator (domain invariants)
    → Authorization policy
    → Repository commit
~~~

Unit test decoder/mapper với fixture bytes và expected structured outcome. Khi decoder dùng JSON serialization framework thật, đó có thể được xếp **component/integration test nhỏ**, vẫn chạy local nhanh nhưng không gọi mạng thật. Validation unit test không được mock mapper rồi kết luận toàn pipeline đúng.

### 27.2. “Không có” khác “bằng không”

Trong FieldReports, `location = null` là chưa khai báo vị trí; `(latitude=0, longitude=0)` là một tọa độ hợp lệ gần Vịnh Guinea, **không** là sentinel cho “không có GPS”. Test bắt lỗi nếu mapper tự gán 0. `bytes = 0` nghĩa tệp rỗng và bị policy từ chối; `bytes = null` có thể nghĩa provider chưa biết size, cần đọc bytes thật.

### 27.3. Unknown enum là thử thách backward compatibility

Khi backend có trạng thái đồng bộ mới, app phiên bản cũ không được map nó sang SYNCED. Phương án là `Unknown(rawValue)` và UI trung tính/chờ đối soát, hoặc reject theo hợp đồng; test so đúng policy. Không dùng `else -> ACTIVE` để app “tiếp tục hoạt động”.

## 28. Logic nghiệp vụ: kiểm thử ranh giới cấp quyền và tenant

Validation input đúng không có nghĩa user được sửa báo cáo. Một policy thuần có thể nhận context đã được **auth adapter chứng thực**:

~~~kotlin
data class AuthorizedActor(
    val accountId: String,
    val tenantId: String,
    val permissions: Set<String>
)

data class ReportOwnership(
    val accountId: String,
    val tenantId: String,
    val locked: Boolean
)

enum class EditDecision {
    ALLOWED,
    WRONG_OWNER,
    WRONG_TENANT,
    REPORT_LOCKED,
    MISSING_PERMISSION
}

fun mayEditReport(
    actor: AuthorizedActor,
    report: ReportOwnership
): EditDecision = when {
    actor.accountId != report.accountId ->
        EditDecision.WRONG_OWNER
    actor.tenantId != report.tenantId ->
        EditDecision.WRONG_TENANT
    report.locked ->
        EditDecision.REPORT_LOCKED
    "report:edit" !in actor.permissions ->
        EditDecision.MISSING_PERMISSION
    else ->
        EditDecision.ALLOWED
}
~~~

**Đây là policy ví dụ, không phải security model phổ quát:** Trong production, người dùng có thể được cấp quyền cộng tác trên report của account khác; lúc đó phải xét ACL/roles/membership chứ không bắt mọi report chỉ có một owner. Điều quan trọng là policy **được định nghĩa và test**, không tin account ID trong client body. Backend vẫn phải kiểm tra một actor authenticated thật, vì một client sửa mã có thể tự tạo AuthorizedActor tùy ý.

### 28.1. Negative tests quan trọng

| Actor / Report | Expected decision |
| --- | --- |
| A/X, report A/X, có permission, unlocked | ALLOWED |
| B/Y, report A/X | WRONG_OWNER |
| A/Y, report A/X | WRONG_TENANT |
| A/X, report locked | REPORT_LOCKED |
| A/X, thiếu report:edit | MISSING_PERMISSION |
| A/X, permission có nhưng server đã revoke | Backend phải từ chối dù local policy stale |
| Account session logout giữa async operation | Guard generation và backend AuthZ từ chối cross-owner |

### 28.2. Test thứ tự lỗi theo hợp đồng bảo mật

Nếu actor B thử report locked của A, trả WRONG_OWNER có thể phù hợp hơn REPORT_LOCKED để không lộ trạng thái tài nguyên của A. Trong code ở trên, thứ tự `when` là **chính sách bảo mật có chủ ý**. Unit test thứ tự này có ích vì kết quả trả về là public decision; không nên tiết lộ report existence/lock flag cho unauthorized users trong API response.

## 29. Logic idempotency và chống cộng trùng hiệu ứng nghiệp vụ

Trong offline-first mobile, retry cùng logical operation P-104 có thể làm nhiều HTTP requests. Kết quả đúng là **một server effect**, không phải đúng một request.

Một function nhỏ xác định effect key:

~~~kotlin
data class BusinessOperation(
    val operationId: String,
    val accountId: String,
    val tenantId: String,
    val reportId: String,
    val revision: Long
)

fun effectKey(op: BusinessOperation): String {
    return listOf(
        op.tenantId,
        op.accountId,
        op.reportId,
        op.operationId
    ).joinToString(separator = ":")
}
~~~

**Chú ý:** Đoạn code ghép chuỗi chỉ phù hợp khi các identifiers có alphabet không thể chứa ký tự phân tách `:`. Production nên dùng canonical structured encoding với length prefixes/hash, hoặc composite unique columns, tránh collision. **Một operation ID ổn định** phải không tự sinh lại mỗi khi retry sau timeout.

### 29.1. Unit invariants cho idempotency

- Với cùng operation, effectKey không đổi qua retry hoặc đổi trạng thái UI.
- Một operation mới hợp lệ phải có ID mới, không bị hợp nhất chỉ vì reportId giống.
- Đổi account/tenant không được trùng key khi hai bên có cùng reportId/op suffix.
- Server reducer không cộng một GrantEffect đã commit lần nữa.
- Nếu server response lost, phase REMOTE_UNKNOWN, không tạo new operation identity.
- Một report revision mới không tự dùng key cũ để thay một transaction đã confirmed nếu contract yêu cầu command mới.

### 29.2. Unique constraint cần integration test

Unit test effectKey chứng minh thuật toán sinh khóa, **không chứng minh** hai PostgreSQL/SQLite transactions đồng thời không insert trùng. Kiểm thử transaction locking, unique indexes, rollback sau conflict và server replay ở integration/staging. Đừng tuyên bố exactly-once delivery; mục tiêu thực tế thường là **at-least-once execution + idempotent business effect**.

## 30. Model-based testing: sinh chuỗi event, không chỉ từng event

Test table đơn lẻ chưa chắc phát hiện lỗi ở chuỗi:

~~~text
LOCAL_SAVED
  → REQUEST_SYNC
  → QUEUED
  → WORKER_STARTED
  → RUNNING
  → TIMEOUT_UNKNOWN
  → REMOTE_UNKNOWN
  → SERVER_CONFIRMED
  → SYNCED
  → duplicate SERVER_CONFIRMED
  → still SYNCED, same revision
~~~

Các invariant cần đúng **sau mỗi bước**:

1. `accountId`, `tenantId`, `reportId`, `operationId` không đổi.
2. `SYNCED` phải có serverRevision được verified.
3. Event sai owner không đổi state.
4. InvalidTransition không đổi state.
5. Khi phase REJECTED, event RetryRequested tự động không tái kích hoạt.
6. Duplicate confirmation không đổi revision/không tạo additional effect.
7. Không có đường từ LOCAL_SAVED thẳng sang SYNCED trong bài học, trừ khi policy được sửa rõ.

### 30.1. Sinh đường đi hợp lệ

Trong unit tests, có thể tạo một **reference model** đơn giản dạng transition table, rồi phát sinh hàng trăm chuỗi event có seed cố định. So cả reducer thực và reference model tại mỗi bước. Tránh sao chép cùng một code `when` trong reference model; nếu giống hệt implementation, cả hai có thể mắc cùng bug.

### 30.2. Đường đi sai quan trọng như đường đi đúng

Thử `ServerConfirmed` từ mọi phase, với 3 loại identity: đúng account/op, sai account, sai op. Một reducer có nhánh “if confirmation then SYNCED” sẽ bị bắt ngay. Khi test concurrency bất định, dùng fake barrier/controlled interleaving ở tầng use case; một reducer pure function không tự chứng minh thread-safety của shared state mutable.

## 31. Property-based testing: kiểm tra quy luật cho nhiều đầu vào

Test từng ví dụ cụ thể chỉ chọn vài điểm. **Property-based testing** sinh nhiều input và kiểm tra invariant có tính tổng quát, ví dụ:

- Với mọi mô tả ASCII có độ dài 10–500, không có lỗi DESCRIPTION_TOO_SHORT/LONG.
- Với mọi lat/lon finite trong biên, không có LOCATION_OUT_OF_RANGE.
- Thêm một ảnh valid khi chưa vượt quota không làm lỗi mô tả biến mất hoặc xuất hiện vô cớ.
- Đổi owner của ServerConfirmed sang account khác luôn trả WrongOwnerOrOperation.
- Trộn hai events sai không làm thay owner/operation của aggregate.
- Repeating an idempotent confirm không đổi aggregate.
- Hai requests dùng cùng idempotency key không nhân đôi business effect trong reference model.

### 31.1. Kotlin: test sinh dữ liệu có seed cố định

~~~kotlin
import kotlin.random.Random
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class DomainPropertyTests {

    @Test
    fun asciiLengthsWithinRangeNeverFailDescriptionRule() {
        val rng = Random(104)
        repeat(500) {
            val n = rng.nextInt(10, 501)
            val text = "x".repeat(n)
            val draft = ReportDraft(
                reportId = "R-104",
                accountId = "A",
                tenantId = "X",
                description = text,
                attachments = emptyList(),
                location = null
            )
            val result = validateReport(draft)
            assertEquals(
                "failure at iteration=$it length=$n",
                ValidationResult.Valid,
                result
            )
        }
    }

    @Test
    fun wrongOwnerConfirmationNeverAccepted() {
        val rng = Random(204)
        repeat(500) {
            val revision = rng.nextLong(1, 1_000_000)
            val aggregate = SyncAggregate(
                reportId = "R-104",
                operationId = "P-104",
                accountId = "A",
                tenantId = "X",
                phase = SyncPhase.RUNNING
            )
            val result = transition(
                aggregate,
                SyncEvent.ServerConfirmed(
                    operationId = "P-104",
                    accountId = "B",
                    tenantId = "Y",
                    revision = revision
                )
            )
            assertEquals(
                Transition.WrongOwnerOrOperation,
                result
            )
        }
    }
}
~~~

**Không tự khẳng định 500 cases đủ cho mọi lỗi.** Giá trị của property test tăng khi generator đa dạng (empty, boundaries, unicode, overflow) và khi failure có thể thu nhỏ về counterexample đơn giản. Ở ví dụ trên `Random(seed)` giúp tái hiện; thư viện property-based chuyên dụng như Kotest Property/SwiftCheck có generators và shrinking linh hoạt hơn khi phù hợp dự án.

### 31.2. Dễ mắc lỗi property chỉ “chứng minh điều hiển nhiên”

Test sinh mô tả từ 10–500 rồi gọi một validator đã bị mock trả Valid mọi lúc sẽ luôn xanh nhưng không chứng minh logic. Property phải quan sát **code thật** và có negative properties riêng. Không chỉ sinh những input đã hợp lệ.

## 32. Metamorphic testing, fuzz và mutation testing

**Metamorphic testing** dùng quan hệ giữa các input khi expected output cụ thể khó xác định:

- Nếu đổi thứ tự danh sách ảnh mà quota không phụ thuộc thứ tự, tập lỗi vẫn giống nhau.
- Thêm whitespace đầu/cuối theo quy tắc trim không đổi lỗi của một mô tả đã hợp lệ.
- Đổi server reply từ P-104 sang P-OTHER phải đổi decision từ Accepted sang WrongOwner.
- Trong một báo cáo đã hợp lệ, sửa mô tả từ 500 thành 501 scalars phải xuất hiện lỗi TOO_LONG.
- Đổi owner A sang B trong event không thể tăng quyền truy cập.
- Một operation trùng không thể có hiệu ứng cộng credits lớn hơn một lần.

**Fuzz testing** có thể bơm bytes lạ, độ dài cực lớn, Unicode, JSON thiếu trường, enum mới, số quá lớn. Với parser/decoder, một mục tiêu cơ bản là không crash và trả lỗi được phân loại; **không** coi “không crash” đồng nghĩa domain result hợp lệ.

### 32.1. Mutation testing trả lời “test suite có phát hiện bug không?”

Giả sử ai đó sửa:

~~~text
descriptionLength >= min
thành
descriptionLength > min
~~~

Test đúng mốc 10 sẽ FAIL nếu suite đủ mạnh. Các mutations khác:

| Mutation | Test phải giết mutation |
| --- | --- |
| `<= maxCount` thành `< maxCount` | Exactly 5 attachments accepted |
| `isFinite` bị xóa | NaN/Infinity rejected |
| `accountId == expected` thành luôn true | Wrong-owner confirmation tests |
| `REMOTE_UNKNOWN` thành `SYNCED` | Timeout result test |
| `totalBytes > limit` thành `>= limit` | Exactly 25 MiB accepted |
| Bỏ dedupe effect key | Repeated event/credit effect tests |
| Đổi expiry exclusive thành inclusive | Exact expiry boundary test |
| Bỏ cancel guard | Cancelled task must not mark success |

Mutation score phản ánh một phần hiệu lực assertion, không phải bảo đảm an toàn đầy đủ. Dùng kết hợp risk coverage, integration tests và code review; đừng chỉ tối ưu một con số.

## 33. Data-driven tests và chẩn đoán trường hợp lỗi

Khi có hàng chục trường hợp cùng cấu trúc, data-driven tests hữu ích. Nhưng test failure phải chỉ ra **case ID**; một loop với assertion không ghi case index rất khó debug.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class DescriptionTableTest {
    data class Case(
        val id: String,
        val length: Int,
        val expected: ValidationResult
    )

    @Test
    fun descriptionBoundaries() {
        val cases = listOf(
            Case(
                "LEN-09", 9,
                ValidationResult.Invalid(
                    setOf(ReportError.DESCRIPTION_TOO_SHORT)
                )
            ),
            Case("LEN-10", 10, ValidationResult.Valid),
            Case("LEN-500", 500, ValidationResult.Valid),
            Case(
                "LEN-501", 501,
                ValidationResult.Invalid(
                    setOf(ReportError.DESCRIPTION_TOO_LONG)
                )
            )
        )
        cases.forEach { case ->
            val result = validateReport(
                ReportDraft(
                    reportId = "R-104",
                    accountId = "A",
                    tenantId = "X",
                    description = "x".repeat(case.length),
                    attachments = emptyList(),
                    location = null
                )
            )
            assertEquals(case.id, case.expected, result)
        }
    }
}
~~~

Với JUnit 4 còn có parameterized runner; JUnit 5 có `@ParameterizedTest`; Android Gradle project dùng bản nào cần khai báo runtime/test engine tương thích. Swift XCTest có thể loop fixtures với `XCTContext.runActivity` hoặc XCTest test methods, Swift Testing có `@Test(arguments:)` theo version. Không giả một thư viện có sẵn trong project nếu chưa cấu hình.

### 33.1. Golden test vectors và tính tương thích

Khi Android, iOS và backend đều áp cùng policy, dùng một tập dữ liệu chuẩn gồm Unicode, errors, states và decimal fixtures. Một failure ở Android phải hiện cùng case ID khi chạy iOS. **Không chia sẻ tests bằng cách gọi API mạng thật** ở tầng unit; test vectors và domain policy có thể dùng offline.

### 33.2. Avoid snapshot-only tests

Snapshot UI của màn hình báo lỗi không chứng minh nguyên nhân business đúng; validation lỗi vẫn có thể hiện một Alert màu đỏ. Assert typed errors ở unit và test rendering/localization ở UI riêng.

## 34. Race conditions và tính nguyên tử: unit test chứng minh đến đâu?

Unit test reducer với immutable aggregate là deterministic, nhưng hai callers có thể cùng làm:

~~~text
worker1: read outbox P-104 in QUEUED
worker2: read outbox P-104 in QUEUED
worker1: upload P-104
worker2: upload P-104
~~~

Để test logic claim, thiết kế repository contract:

~~~text
tryClaimOperation(operationId, expectedVersion, owner)
    -> CLAIMED | ALREADY_CLAIMED | STALE_VERSION | WRONG_OWNER
~~~

Unit test fake có thể cho hai calls theo thứ tự và assert chỉ một CLAIMED. Nhưng để chứng minh atomic behavior, cần integration tests với transaction/unique constraint, cùng server idempotency để bảo vệ khi process kill/network retries. Không nói “unit test pass nên exactly-once trong hệ thống phân tán”.

### 34.1. Hai request cùng thời điểm

Dùng barrier để điều phối thay vì `Thread.sleep(100)` rồi hy vọng race xuất hiện. Có thể dùng coroutine synchronization primitives hoặc actor test double; test interleavings:

1. Worker 1 đọc phase QUEUED.
2. Worker 2 đọc phase QUEUED.
3. Worker 1 claim thành công.
4. Worker 2 claim phải trả ALREADY_CLAIMED hoặc STALE_VERSION.
5. Worker 1 commit outcome.
6. Worker 2 retry/reconcile cùng P-104.
7. Backend effect count tối đa 1.

**Quan sát cả side effects**, không chỉ hai return values. Với DB thật, cần integration test xem transaction isolation/locking.

## 35. Chiến lược chọn unit tests, quản lý test debt và CI

Một test suite bền cần **đường phân tầng rõ**:

| Nhóm | Chạy khi nào | Mục tiêu |
| --- | --- | --- |
| Pure domain validation/reducer | Mỗi pull request | Hợp đồng business, biên, invalid transitions |
| Use-case tests với fake dependencies | Mỗi pull request | Owner checks, orchestration, error mapping |
| Property-based seeded | Mỗi pull request hoặc nightly theo thời gian | Invariants trên tập input lớn |
| Contract/golden parity Android–iOS | Khi đổi policy/API schema | Tránh lệch trên đa nền tảng |
| DB/file integration | PR hoặc nightly tùy chi phí | Migration, uniqueness, transactions |
| Device/UI/E2E | Pre-release/nightly | Lifecycle, OS permissions, networking, UX |
| Mutation/fuzz/security | Nightly/đợt kiểm toán | Độ mạnh test, parser/canonicalization |

### 35.1. Test speed và isolation

- Test không gọi Internet thật, không dùng credentials/hồ sơ thật.
- Fixture tạo mới cho từng test, tránh shared mutable state/static singleton.
- Fake clock và seeded generator giúp tái hiện, không dựa vào ngày hiện tại.
- Không dùng thứ tự chạy test để chuẩn bị dữ liệu cho test sau.
- Test không in token, ảnh, tọa độ thật hoặc thông tin nhạy cảm.
- Dùng teardown để dọn resources; nhưng không để data safety phụ thuộc teardown nếu process crash.
- Có giới hạn runtime rõ và phân tách unit/test integrations nặng.
- Tests failed phải cung cấp case ID, expected/actual và minimal input (được redact).

### 35.2. Đo coverage không đủ

Line coverage 100% có thể vẫn bỏ qua `<=` so với `<`, PENDING vs PURCHASED, account A vs B, hay remote unknown sau timeout. Dùng:

- Requirement/decision coverage cho từng policy rule;
- Boundary coverage quanh thresholds;
- Transition coverage (hợp lệ và invalid);
- Ownership/security negative coverage;
- Mutation resistance;
- Tỷ lệ flaky test và thời gian sửa;
- Coverage integrations cho constraints mà unit tests không chứng minh.

### 35.3. Khi sửa bug production

Viết **regression test tái hiện lỗi trước**, bảo đảm test fail với code cũ, rồi sửa và test pass. Ví dụ lỗi `location.latitude=NaN` lọt qua; thêm case NaN để chứng minh guard `isFinite` cần thiết. Đừng xóa test vì nó “quá chặt” nếu hợp đồng sản phẩm không thay đổi.

## 36. Ma trận 100 ca unit test cho validation, state transition và nghiệp vụ

Bộ ca này là **hợp đồng kiểm tra gợi ý**, không phải báo cáo đã chạy code. Dùng mã **LDT01–LDT100** để theo dõi coverage, review và regression. Mỗi test nên có fixture biệt lập, input rõ, expected typed output, lý do nếu phép thử bị loại khỏi tầng unit. **Không chạy trên dữ liệu khách hàng thật**.

### 36.1. Validation: mô tả, ảnh, vị trí và Unicode

| Mã | Đầu vào / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| **LDT01** | Mô tả rỗng | DESCRIPTION_TOO_SHORT |
| **LDT02** | Chỉ có spaces/newlines sau trim | DESCRIPTION_TOO_SHORT |
| **LDT03** | Đúng 9 Unicode scalars | DESCRIPTION_TOO_SHORT |
| **LDT04** | Đúng 10 Unicode scalars | Không có lỗi độ dài |
| **LDT05** | Đúng 11 Unicode scalars | Không có lỗi độ dài |
| **LDT06** | Đúng 499 Unicode scalars | Không có lỗi độ dài |
| **LDT07** | Đúng 500 Unicode scalars | Không có lỗi độ dài |
| **LDT08** | Đúng 501 Unicode scalars | DESCRIPTION_TOO_LONG |
| **LDT09** | Một emoji ngoài BMP, đếm scalar | Android và iOS cùng kết quả theo đặc tả |
| **LDT10** | Combining mark nối ký tự | Không nhầm codepoint với grapheme |
| **LDT11** | Whitespace unicode đặc biệt | Normalization theo policy; parity có test |
| **LDT12** | NFC/NFD của cùng text | Quy tắc normalization được áp nhất quán |
| **LDT13** | Không có attachment | Hợp lệ khi policy không bắt buộc ảnh |
| **LDT14** | Đúng 5 ảnh hợp lệ | Không TOO_MANY_ATTACHMENTS |
| **LDT15** | Sáu ảnh hợp lệ | TOO_MANY_ATTACHMENTS |
| **LDT16** | Ảnh byteCount = 0 | ATTACHMENT_SIZE_INVALID |
| **LDT17** | Ảnh byteCount âm | ATTACHMENT_SIZE_INVALID |
| **LDT18** | Ảnh đúng 10 MiB | Không ATTACHMENT_TOO_LARGE nếu total hợp lệ |
| **LDT19** | Ảnh 10 MiB + 1 byte | ATTACHMENT_TOO_LARGE |
| **LDT20** | Tổng ảnh đúng 25 MiB với từng ảnh hợp lệ | Không TOTAL_BYTES_EXCEEDED |
| **LDT21** | Tổng ảnh 25 MiB + 1 byte | TOTAL_BYTES_EXCEEDED |
| **LDT22** | Hai attachment IDs giống nhau | DUPLICATE_ATTACHMENT_ID |
| **LDT23** | Tổng byte count gần Long.MAX_VALUE | Không overflow âm dẫn tới false valid |
| **LDT24** | Vĩ độ -90 và +90 | Hợp lệ |
| **LDT25** | Vĩ độ 90.001 | LOCATION_OUT_OF_RANGE |
| **LDT26** | Kinh độ -180 và +180 | Hợp lệ |
| **LDT27** | Kinh độ -180.001 hoặc 180.001 | LOCATION_OUT_OF_RANGE |
| **LDT28** | NaN/Infinity ở một tọa độ | LOCATION_OUT_OF_RANGE |
| **LDT29** | Không location, policy không yêu cầu | Không DEVICE_LOCATION_REQUIRED |
| **LDT30** | Không location, policy yêu cầu device | DEVICE_LOCATION_REQUIRED |
| **LDT31** | USER_PIN với requireDeviceLocation=true | DEVICE_LOCATION_REQUIRED |
| **LDT32** | Hai trường độc lập sai | Trả tập lỗi đầy đủ, không che lỗi còn lại |

### 36.2. Transition/state machine và identity

| Mã | Đầu vào / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| **LDT33** | LOCAL_SAVED + REQUEST_SYNC | QUEUED |
| **LDT34** | QUEUED + WORKER_STARTED | RUNNING |
| **LDT35** | RUNNING + TIMEOUT_UNKNOWN | REMOTE_UNKNOWN |
| **LDT36** | RUNNING + TEMPORARY_FAILURE | RETRYABLE |
| **LDT37** | RUNNING + AUTH_EXPIRED | WAITING_AUTH |
| **LDT38** | RUNNING + SERVER_REJECTED | REJECTED |
| **LDT39** | RUNNING + SERVER_CONFIRMED đúng owner/op | SYNCED với revision |
| **LDT40** | REMOTE_UNKNOWN + confirmed đúng owner/op | SYNCED |
| **LDT41** | RETRYABLE + RETRY_REQUESTED | QUEUED |
| **LDT42** | WAITING_AUTH + OWNER_REAUTHENTICATED | QUEUED |
| **LDT43** | SYNCED + duplicate confirmed cùng revision | No-op idempotent |
| **LDT44** | LOCAL_SAVED + confirmed theo contract bài | InvalidTransition |
| **LDT45** | QUEUED + confirmed theo contract bài | InvalidTransition |
| **LDT46** | REJECTED + RETRY_REQUESTED tự động | InvalidTransition |
| **LDT47** | SYNCED + duplicate confirmed khác revision | Invalid/reconciliation required |
| **LDT48** | RUNNING + confirmed account B thay A | WrongOwnerOrOperation |
| **LDT49** | RUNNING + confirmed tenant Y thay X | WrongOwnerOrOperation |
| **LDT50** | RUNNING + confirmed P-OTHER thay P-104 | WrongOwnerOrOperation |
| **LDT51** | Invalid event không có acceptance | Original aggregate giữ nguyên |
| **LDT52** | Một valid transition | Report ID không đổi |
| **LDT53** | Một valid transition | Operation ID không đổi |
| **LDT54** | Một valid transition | Account và tenant không đổi |
| **LDT55** | REMOTE_UNKNOWN + unrelated retry command | Không giả SYNCED |
| **LDT56** | Chuỗi LOCAL_SAVED → QUEUED → RUNNING → REMOTE_UNKNOWN → SYNCED | Đúng từng phase |
| **LDT57** | Event confirm replay 100 lần cùng revision | Một trạng thái SYNCED |
| **LDT58** | Toàn bộ phase/event không trong bảng | InvalidTransition đúng hợp đồng |

### 36.3. Logic nghiệp vụ, phân quyền, quota và idempotency

| Mã | Đầu vào / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| **LDT59** | Actor A/X sửa report A/X, có quyền | ALLOWED |
| **LDT60** | Actor B/Y sửa report A/X | WRONG_OWNER |
| **LDT61** | Actor A/Y sửa report A/X | WRONG_TENANT |
| **LDT62** | Report bị khóa | REPORT_LOCKED |
| **LDT63** | Actor thiếu report:edit | MISSING_PERMISSION |
| **LDT64** | B/Y hỏi report khóa của A | Không lộ trạng thái report A trước owner check |
| **LDT65** | Client body.accountId=B nhưng session A | Server policy không grant B |
| **LDT66** | Event confirm response op khác request | Không ghi durable Confirmed |
| **LDT67** | Operation A submit dưới bearer B | Gateway không được gọi |
| **LDT68** | Retry cùng P-104 | Business effect key giữ nguyên |
| **LDT69** | Logical operation mới P-105 | Effect identity khác P-104 |
| **LDT70** | Tenant khác có trùng reportId | Composite key vẫn khác |
| **LDT71** | Tăng quota used + requested bằng số lớn | Không tràn thành số âm |
| **LDT72** | Decimal quantity hợp lệ | Total exact theo rounding policy |
| **LDT73** | Quantity âm | Bị từ chối |
| **LDT74** | Ở đúng expiresAt (exclusive end) | Không còn valid |
| **LDT75** | Trước expiresAt một đơn vị precision | Vẫn valid |
| **LDT76** | Client đổi timezone máy | Server instant-based policy không đổi |
| **LDT77** | Một grant effect xử lý lặp | Không cộng credit hai lần trong ledger model |
| **LDT78** | Account A logout, callback A tới khi B login | Không đổi owner hoặc render A trong B |

### 36.4. Bất đồng bộ, lỗi mạng và tính kiểm thử được

| Mã | Đầu vào / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| **LDT79** | Coroutine delay 1.000 ms virtual | Chỉ chạy sau advance đúng hạn |
| **LDT80** | Debounce A, sau 100ms đổi AB | Chỉ lưu AB sau quiet period |
| **LDT81** | Coroutine cancel trước khi save bắt đầu | Không fake saved |
| **LDT82** | Cancel sau server commit nhưng response lost | REMOTE_UNKNOWN/reconcile |
| **LDT83** | Fake gateway trả 401 | NeedAuth, không sử dụng account khác |
| **LDT84** | Fake gateway trả confirmed P-OTHER | Deferred; không record success |
| **LDT85** | Fake repository lỗi ghi state | Không trả Success như durable commit |
| **LDT86** | runTest child coroutine chưa hoàn tất | Test quản lý pending jobs/cancellation đúng |
| **LDT87** | Swift actor owner đổi A → B trước callback | Old A result bị từ chối |
| **LDT88** | XCTest async provider trả REMOTE_UNKNOWN | isSynced=false |
| **LDT89** | XCTest async provider trả SERVER_CONFIRMED | isSynced=true |
| **LDT90** | Fake clock cố định gần expiry | Không flaky do wall clock |
| **LDT91** | Unknown enum trong JSON mapping | Không map sang SYNCED |
| **LDT92** | Raw DTO location null | Không tự biến thành (0,0) |
| **LDT93** | Mock HTTP response body malformed | Mapped error; không crash hoặc false grant |
| **LDT94** | Hai clients cùng claim operation qua fake CAS | Chỉ một CLAIMED theo model |

### 36.5. Test strength, cross-platform contract và regression

| Mã | Đầu vào / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| **LDT95** | Test Android/iOS cùng Unicode golden vector | Expected normalized count/errors nhất quán |
| **LDT96** | Mutation max inclusive đổi thành exclusive | Boundary test bắt lỗi |
| **LDT97** | Mutation bỏ owner check | WrongOwner test bắt lỗi |
| **LDT98** | Fuzz input có control chars/size lớn | Parser trả lỗi phân loại, không silent valid |
| **LDT99** | Property test 500 samples seed cố định | Reproducible failure với case/seed |
| **LDT100** | Refactor thuật toán nhưng giữ hợp đồng | Tests dựa outcome vẫn PASS, không bị brittle mock order |

### 36.6. Điều kiện PASS và phân loại thất bại

**PASS:** Expected typed result/state đúng; side effects không vi phạm owner/tenant, không phát sinh SYNCED giả, các ca biên inclusive/exclusive đúng, test có thể tái hiện. **FAIL:** Một proof/callback A làm B được truy cập, một byte count bị overflow thành “hợp lệ”, timeout biến thành success, replay tạo nhiều hiệu ứng, các nền tảng mâu thuẫn về cùng contract đã công bố.

**INCONCLUSIVE:** Unit test bị chặn vì test fixture/config không hợp lệ, thiếu dependency, toolchain lỗi hoặc không xác định được input đã kích hoạt đúng code path. Không đổi unit bug thành INCONCLUSIVE chỉ vì test đỏ; xác định nguyên nhân và sửa.

### 36.7. Test report template

~~~text
Case ID: LDTxx
Platform/language: Kotlin JVM | Swift XCTest
Policy version: report-validation-v1
Input fixture: minimal, no PII
Expected: typed error/result/aggregate
Actual: typed error/result/aggregate
State before/after:
Side effects recorded:
Seed or fake clock: when relevant
Verdict: PASS | FAIL | INCONCLUSIVE
Reason or linked defect:
~~~

## 37. Bài tập thực hành: test FieldReports trước khi UI được xây dựng

### 37.1. Đề bài

Bạn là kỹ sư mobile xây domain rules cho FieldReports trên Android và iOS. Dự án có form báo cáo **R-104**, thuộc An (account **A**, tenant **X**), với operation đồng bộ **P-104**. Bình (account **B**, tenant **Y**) có thể đăng nhập cùng thiết bị sau đó. Quy tắc validation giả định:

- Mô tả sau trim có từ **10 đến 500 Unicode scalar values**, inclusive.
- Có tối đa **5 ảnh**; mỗi ảnh có dung lượng dương và không quá **10 MiB**; tổng dung lượng không quá **25 MiB**.
- Ảnh phải có attachment ID duy nhất.
- Vĩ độ/kinh độ hữu hạn và ở đúng các khoảng **[-90,90]**, **[-180,180]**.
- Khi policy requireDeviceLocation=true, tọa độ người dùng tự chọn không đủ.
- Một report chỉ được sửa khi actor có quyền hợp lệ theo account/tenant và report không bị khóa.
- Lưu nháp trong DB là **LOCAL_SAVED**, không phải **SYNCED**.
- Một request timeout sau server commit chuyển **REMOTE_UNKNOWN**; retry giữ nguyên P-104.
- Một callback thuộc A không được ghi vào tài khoản B.

Code hiện tại bị lỗi:

~~~text
validateReport:
    if description.length < 10:
        return true
    if attachments.size < 5:
        pass
    if lat >= -90 || lat <= 90:
        pass
    return true

onSave:
    state = "SYNCED"
    network.upload(report, randomUUID())

onNetworkTimeout:
    network.upload(report, randomUUID())

onServerConfirmed(response):
    currentAccount.report = response.report

onUserSwitch:
    currentAccount = B
    keepOldCallbacks()
~~~

### 37.2. Nhiệm vụ cho người học

1. Nêu ít nhất **12 lỗi** của code giả, phân biệt lỗi validation, transition, ownership và idempotency.
2. Viết bảng **Given–When–Then** cho tất cả biên mô tả 9/10/500/501.
3. Viết validator Kotlin thuần trả error codes, không thao tác UI hoặc network.
4. Viết validator Swift cùng domain policy, tránh nhầm Swift String.count và Kotlin String.length.
5. Thử Unicode emoji, combining accents, text rỗng, whitespace, NFC/NFD.
6. Kiểm tra ảnh đúng 5, ảnh thứ 6, 10 MiB, 10 MiB+1 và tổng 25 MiB+1.
7. Kiểm tra NaN, Infinity, vĩ độ 90.001 và kinh độ -180.001.
8. Xây table cho LOCAL_SAVED, QUEUED, RUNNING, REMOTE_UNKNOWN, RETRYABLE, WAITING_AUTH, REJECTED, SYNCED.
9. Viết reducer Kotlin và Swift trả typed decisions; event sai owner không làm đổi state.
10. Viết unit test chặn nhảy LOCAL_SAVED → SYNCED trực tiếp.
11. Viết unit test duplicate SERVER_CONFIRMED cùng operation/revision là idempotent.
12. Viết fake UploadGateway trả canonical response khác P-104, chứng minh use case không ghi Confirmed.
13. Viết fake SessionStore cho A logout/B login, test callback A không thành event của B.
14. Dùng `runTest` và virtual time kiểm tra debounce 300ms; không dùng Thread.sleep.
15. Viết Swift async XCTest cho status provider chờ confirmation theo fake.
16. Inject Clock/Date và test đúng expiry boundary exclusive.
17. Thiết kế integer/decimal money rule với hai trường hợp rounding/overflow.
18. Viết property test với seed cố định; in minimal counterexample khi failure.
19. Chọn ít nhất **40 ca LDT01–LDT100**, phủ validation, transition, business, async và cross-platform.
20. Thực hiện một thử nghiệm mutation thay `<=` thành `<` hoặc bỏ owner check, nêu test nào phát hiện.
21. Tách các assertion có thể unit-test với các yêu cầu cần DB uniqueness/back-end authorization integration tests.
22. Thiết kế cổng CI chặn lỗi ownership, false SYNCED, double credits và mất parity Android/iOS.

### 37.3. Mẫu bài nộp

~~~text
A. Requirements
    VAL-DESC-01 etc, thresholds, inclusive/exclusive
    source of policy and security invariants

B. Domain models
    ReportDraft, Policy, ErrorCode, SyncAggregate,
    SyncEvent, Transition, OperationOwner

C. Kotlin
    validateReport + JUnit tests
    transition reducer + table-driven tests
    use case with fake gateway and coroutine test

D. Swift
    validateReport + XCTest
    reduce + XCTest + async/actor tests

E. Test evidence
    LDTxx, input fixture, expected and actual
    fake clock/seed, state mutation and effects

F. Coverage and limitations
    unit contract verified
    integration DB/HTTP/OS tests still required
~~~

### 37.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ đọc sau khi đã tự viết test và chạy thử</summary>

**Validation:** Một mô tả dài đúng 10/500 scalars phải được nhận; 9/501 bị từ chối. Dùng `trim`, Unicode scalar counting và thống nhất normalization contract. So sánh `lat >= -90 || lat <= 90` luôn đúng với các số hữu hạn thông thường; phải dùng **AND** cùng kiểm tra finite.

**Attachments:** Khi yêu cầu tối đa 5, dùng `size <= 5` chứ không `< 5`; test tổng bytes và từng ảnh độc lập, tránh trường hợp một test chạm hai quota rồi mong Valid.

**State:** Nhấn Save không làm SYNCED; LOCAL_SAVED chỉ sau durable commit. Timeout sau server commit là REMOTE_UNKNOWN; cùng operationId P-104 được retry/reconcile.

**Identity:** Actor A/X và callback của A không được gán sang B/Y. Test wrong-owner events phải assert không có gateway call và không có durable effect.

**Bất đồng bộ:** Kotlin runTest dùng scheduler để nhảy 300 ms. XCTest async await fake provider; không dùng sleep để chờ callback không xác định. Đừng gộp cancellation với definitive server rollback.

**Test scope:** Reducer unit test không thay transaction unique constraint/SQL concurrency test; vẫn cần backend idempotency và resource AuthZ ở integration tests.

</details>

## 38. Checklist trước khi phát hành bài kiểm thử logic và dữ liệu

### 38.1. Yêu cầu và validation

- [ ] Mọi quy tắc có mã requirement hoặc acceptance criterion rõ.
- [ ] Ngưỡng min/max có inclusive/exclusive theo tài liệu.
- [ ] Unit tests có below/on/above boundary cho các thresholds quan trọng.
- [ ] Xử lý empty, null, whitespace và Unicode theo spec.
- [ ] Kotlin/Swift dùng cùng Unicode counting/normalization policy.
- [ ] Error codes có kiểu, UI localization tách khỏi validation.
- [ ] Không throw exception cho input validation bình thường nếu contract yêu cầu structured errors.
- [ ] Không mutate user input âm thầm trong validator.
- [ ] Không đọc clock, UI state, database hoặc mạng bên trong pure validator.
- [ ] Attachment count, per-file quota, total quota và duplicate IDs đều được test.
- [ ] Long/Int64 overflow, NaN/Infinity được test.
- [ ] Location origin khác location authenticity, backend còn kiểm tra.
- [ ] DTO mapper có test null/unknown enums/field defaults và timezone.
- [ ] Không dùng local validation để bypass backend AuthZ.

### 38.2. State transitions và bất biến

- [ ] Có transition table được review trước khi code reducer.
- [ ] Mỗi valid event có expected phase và preserved identity assertions.
- [ ] Invalid phase/event trả lỗi, không tự success.
- [ ] Wrong owner/op/tenant không mutate state.
- [ ] Duplicate confirmed event cùng revision idempotent.
- [ ] Timeout/remote unknown không tự thành SYNCED.
- [ ] REJECTED và WAITING_AUTH không tự retry trái policy.
- [ ] Transition order/state history được test với chuỗi events.
- [ ] Server reconciliation event được thiết kế theo nguồn chứng minh thực.
- [ ] Reducer thuần, side effects ở use case/repository.
- [ ] `serverRevision` không được tự bịa theo UI.
- [ ] Ownership checks có cả domain, local repository và backend.

### 38.3. Async, clock và dependencies

- [ ] Clock/Date/UUID/dispatcher có injectable seam khi tạo business decision.
- [ ] Test dùng fake clock/virtual scheduler, không sleep cố định.
- [ ] Kotlin runTest/StandardTestDispatcher có shared scheduler khi cần.
- [ ] Task đang pending được join/cancel theo structured concurrency.
- [ ] `CancellationException` không bị nuốt thành Success.
- [ ] Swift XCTest async/await dùng await trực tiếp; delegate dùng expectations nếu phù hợp.
- [ ] Swift actor và session-generation guard có race/owner-switch tests.
- [ ] Debounce test kiểm tra trước, đúng và sau quiet period.
- [ ] Không dựa vào thời gian OS dispatch Worker/BGTask trong unit tests.
- [ ] Backend response mismatch được validate **trước** khi ghi success effect.
- [ ] Không dùng token của account mới cho operation account cũ.
- [ ] Timeout sau remote commit có idempotency/reconcile policy.

### 38.4. Business rules và tiền/quota

- [ ] Product policy có validated config, không để max âm hoặc min > max.
- [ ] Quota `used + requested` không overflow.
- [ ] Giá/tiền dùng decimal hoặc minor units, không dựa vào binary floating point.
- [ ] Currency scale, rounding mode và timezone được test theo chính sách.
- [ ] Inclusive/exclusive expiry đã được công bố và test.
- [ ] Permission/tenant/report locked được kiểm tra với negative cases.
- [ ] Không leak report existence/details qua order-of-check sai.
- [ ] Stable operation/effect key không thay khi retry.
- [ ] Dedupe same effect không cộng credits hay tạo report hai lần.
- [ ] Những điều kiện cần database atomicity được đánh dấu integration tests.
- [ ] Có negative tests cho client body/accountId giả.

### 38.5. Chất lượng test suite và CI

- [ ] Tên tests diễn tả hành vi, không chỉ tên hàm.
- [ ] Fixture biệt lập theo case; không phụ thuộc thứ tự test.
- [ ] Assertion kiểm tra outcome và state/effect, không chỉ mock call count.
- [ ] Fake dependencies mô phỏng cả lỗi và side effects cần quan sát.
- [ ] Property tests có seed, counterexample và shrinking khi phù hợp.
- [ ] Mutation testing bắt được off-by-one, thiếu auth và false sync.
- [ ] Data-driven test báo case ID cụ thể khi fail.
- [ ] Golden vectors Android/iOS/backend không lệch domain policy.
- [ ] Tests chạy local/CI mà không cần mạng/camera/permissions thật.
- [ ] Integration test DB unique/transaction + server idempotency có lịch chạy riêng.
- [ ] Coverage đo requirements/decisions/transitions, không chỉ line count.
- [ ] Không có credential, token, PII, ảnh khách hàng hoặc GPS thật trong test logs.
- [ ] Regression test cho bug đã sửa fail trước fix, pass sau fix.
- [ ] Không bỏ qua flaky test bằng cách tăng sleep không giới hạn.
- [ ] Release gate chặn cross-account grant, duplicate business effects, false SYNCED.
- [ ] Phân biệt **đã viết Markdown** với **đã chạy test và QA chuyên môn**.

## 39. Tài liệu tham khảo

Ưu tiên tài liệu nền tảng và thư viện chính thức; cần kiểm tra phiên bản Android Gradle Plugin, AndroidX, Kotlin, kotlinx-coroutines, Xcode/Swift và XCTest/Swift Testing đang dùng. Ví dụ ở bài mang tính học tập, chưa được biên dịch/chạy trong quy trình viết Markdown này.

### 39.1. Android và Kotlin

1. [Android Developers — Test your app](https://developer.android.com/training/testing).
2. [Android Developers — Fundamentals of testing](https://developer.android.com/training/testing/fundamentals).
3. [Android Developers — Test apps on Android](https://developer.android.com/training/testing/local-tests).
4. [Android Developers — Testing ViewModels](https://developer.android.com/topic/libraries/architecture/viewmodel#testing).
5. [Android Developers — State management](https://developer.android.com/topic/architecture/ui-layer/stateholders).
6. [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer).
7. [Android Developers — Domain layer](https://developer.android.com/topic/architecture/domain-layer).
8. [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer).
9. [Android Developers — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
10. [Android Developers — Testing your Room database](https://developer.android.com/training/data-storage/room/testing-db).
11. [Android API — SavedStateHandle](https://developer.android.com/reference/androidx/lifecycle/SavedStateHandle).
12. [Kotlin — Testing code](https://kotlinlang.org/docs/jvm-test-using-junit.html).
13. [Kotlinx Coroutines Test — Overview](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/).
14. [Kotlinx Coroutines Test — runTest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html).
15. [Kotlinx Coroutines Test — StandardTestDispatcher](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-standard-test-dispatcher.html).
16. [Kotlinx Coroutines Test — TestCoroutineScheduler](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/-test-coroutine-scheduler/).
17. [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
18. [Kotlin — Coroutine context and dispatchers](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html).
19. [Kotlin — Null safety](https://kotlinlang.org/docs/null-safety.html).
20. [Kotlin — Equality](https://kotlinlang.org/docs/equality.html).
21. [Java — BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).
22. [Java — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html).
23. [JUnit 4](https://junit.org/junit4/).
24. [JUnit 5 user guide](https://junit.org/junit5/docs/current/user-guide/).

### 39.2. Apple, Swift và XCTest

25. [Apple — XCTest](https://developer.apple.com/documentation/xctest/).
26. [Apple — Unit Testing with Xcode](https://developer.apple.com/library/archive/documentation/DeveloperTools/Conceptual/testing_with_xcode/).
27. [Apple — Asynchronous Tests and Expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations).
28. [Apple — Test setup and teardown](https://developer.apple.com/documentation/xctest/set-up-and-tear-down-state-in-your-tests).
29. [Apple — Swift Testing](https://developer.apple.com/documentation/testing).
30. [Apple — Testing asynchronous code](https://developer.apple.com/documentation/testing/testing-asynchronous-code).
31. [Apple — Migrating tests from XCTest](https://developer.apple.com/documentation/testing/migratingfromxctest).
32. [Apple — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency).
33. [Apple — Date](https://developer.apple.com/documentation/foundation/date).
34. [Apple — Calendar](https://developer.apple.com/documentation/foundation/calendar).
35. [Apple — TimeZone](https://developer.apple.com/documentation/foundation/timezone).
36. [Apple — Decimal](https://developer.apple.com/documentation/foundation/decimal).
37. [Apple — NSDecimalNumber](https://developer.apple.com/documentation/foundation/nsdecimalnumber).
38. [Apple — String](https://developer.apple.com/documentation/swift/string).
39. [Apple — UnicodeScalar](https://developer.apple.com/documentation/swift/unicodescalar).
40. [Apple — Foundation](https://developer.apple.com/documentation/foundation).

### 39.3. Data validation, bảo mật và phương pháp

41. [OWASP ASVS — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/).
42. [OWASP MASVS — Authentication & Authorization](https://mas.owasp.org/MASVS/04-MASVS-AUTH/).
43. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
44. [OWASP MASVS — Network](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
45. [OWASP MASTG — Mobile App Security Testing Guide](https://mas.owasp.org/MASTG/).
46. [Unicode Standard — Text segmentation](https://unicode.org/reports/tr29/).
47. [Unicode Standard — Normalization](https://unicode.org/reports/tr15/).
48. [IETF RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259).
49. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
50. [Martin Fowler — Test Double](https://martinfowler.com/bliki/TestDouble.html).
51. [Martin Fowler — Unit Test](https://martinfowler.com/bliki/UnitTest.html).
52. [Google Testing Blog](https://testing.googleblog.com/).
53. [Microsoft — Property-based testing overview (FsCheck)](https://fscheck.github.io/FsCheck/).
54. [Kotest — Property Testing](https://kotest.io/docs/proptest/property-based-testing.html).

## 40. Mười hai bất biến và kết luận

**I01 — Requirements first:** Unit test bắt đầu từ quy tắc và expected outcome, không từ những dòng code hiện có.

**I02 — Pure validation:** Validation không tự gọi UI, database, network, đồng hồ hoặc mutable global session.

**I03 — Explicit normalization:** Trim/Unicode counting/decimal/date rules phải được quy định và test giống nhau trên Android/iOS/backend.

**I04 — Boundaries matter:** Dưới, đúng, trên ngưỡng được thử với các điều kiện khác không gây nhiễu; inclusive/exclusive rõ ràng.

**I05 — Typed errors:** Form nhận lỗi có cấu trúc; exception không thay kết quả validation thông thường.

**I06 — State correctness:** Transition hợp lệ giữ nguyên identity; invalid event không mutate; timeout không thành SYNCED.

**I07 — Server truth:** Backend canonical ACK/entitlement/AuthZ không thể thay bằng cờ local hoặc callback UI.

**I08 — Ownership:** Account A/X và tenant của R-104 không được đổi sang B/Y vì một callback hoặc worker đến muộn.

**I09 — Stable operation:** P-104 không tự đổi qua retry; server business effect idempotent ngay cả khi nhiều HTTP requests.

**I10 — Deterministic async:** Clock, scheduler, gateway, repository được thay bằng fake/test double theo contract; không dùng sleep để đo domain delay.

**I11 — Assertions over interactions:** Kiểm tra output/state/effects trước, chỉ kiểm tra mock calls khi call là một phần chính của hợp đồng.

**I12 — Honest test scope:** Unit tests không chứng minh database atomicity, OS background delivery hay backend authorization tích hợp; cần thêm integration/device tests.

**Kết luận:** Unit test validation trả lời *dữ liệu này có hợp lệ theo quy tắc không?*; unit test state transition trả lời *event này có được phép thay đổi trạng thái như vậy không?*; unit test logic nghiệp vụ trả lời *ai được làm gì, hiệu ứng nào được tạo và điều gì tuyệt đối không được xảy ra?* Khi chúng dựa trên những bất biến rõ ràng và được chạy lặp lại với đầu vào biên, nhiều lỗi tốn kém có thể bị bắt ngay trước khi ứng dụng được chạy trên thiết bị.

Đối với FieldReports, một bản nháp R-104 phải giữ đúng dữ liệu và owner A/X; một operation P-104 không được biến thành SYNCED chỉ vì timeout; và Bình B/Y không được nhận quyền hay nội dung của An. Đó là tiêu chí hữu ích hơn một tỷ lệ line coverage cao nhưng không kiểm soát được logic nghiệp vụ.
