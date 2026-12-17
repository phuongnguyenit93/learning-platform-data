# Validation tại chỗ, khi gửi và đối chiếu quy tắc phía máy chủ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **validation tại chỗ** (khi nhập/blur), **validation tại thời điểm gửi** và **validation có thẩm quyền ở phía máy chủ**, kể cả khi các quy tắc trông giống nhau.
2. Xây dựng hợp đồng kiểm tra biểu mẫu rõ ràng: nguồn dữ liệu, bước chuẩn hóa, điều kiện hợp lệ, mã lỗi theo trường, quy tắc phụ thuộc nhiều trường và thời điểm thông báo.
3. Tổ chức nhập liệu và phản hồi lỗi trên **Android Jetpack Compose** và **iOS SwiftUI**, quan tâm đến focus, bàn phím, accessibility và vòng đời màn hình.
4. Phòng tránh lỗi do kiểm tra bất đồng bộ: phản hồi cũ ghi đè giá trị mới, kiểm tra trùng lặp, nhấn Gửi hai lần, mất mạng, hết phiên đăng nhập hoặc dữ liệu đổi giữa lúc kiểm tra và ghi.
5. Thiết kế luồng biểu mẫu **offline-first**: lưu nháp cục bộ khi phù hợp, xếp hàng gửi an toàn, đối chiếu kết quả server và xử lý từ chối mà không làm mất dữ liệu đã nhập.
6. Lập ma trận kiểm thử cho lỗi input, lỗi nghiệp vụ, bản địa hóa, quyền truy cập, mạng, cạnh tranh đồng thời và bản Release trên thiết bị thật.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android và iOS phải kết hợp SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền. Một biểu mẫu kiểm kê không thể chỉ “hiện chữ đỏ khi người dùng nhập sai”. Nó cần tránh gửi dữ liệu vô nghĩa, không làm mất phiếu khi mất mạng và vẫn **chấp nhận máy chủ là nơi ra quyết định cuối cùng** đối với quyền truy cập, giới hạn tồn kho, trạng thái đơn hàng và các quy tắc thay đổi theo thời gian.

**Nguyên tắc cốt lõi:** *kiểm tra sớm để giúp người dùng sửa lỗi, kiểm tra trước khi gửi để bảo vệ luồng giao diện, và kiểm tra lại trên máy chủ để bảo vệ dữ liệu nghiệp vụ*. Không lớp nào thay thế được lớp còn lại.

## 1. Bài toán xuyên suốt: tạo phiếu kiểm kê

Giả sử nhân viên tạo phiếu với các trường:

| Trường | Kiểu nhập | Quy tắc minh họa | Ai quyết định cuối cùng? |
| --- | --- | --- | --- |
| Mã sản phẩm | Văn bản | Sau chuẩn hóa: 3–16 ký tự chữ A–Z, số 0–9 hoặc dấu gạch ngang. | Máy chủ còn phải kiểm tra mã **có tồn tại**, người dùng có quyền thao tác. |
| Số lượng | Chuỗi nhập số nguyên | Số nguyên ASCII trong khoảng **1–500**. | Máy chủ xác minh giới hạn nghiệp vụ hiện hành, phiên bản phiếu và tình trạng tồn kho. |
| Ghi chú | Văn bản tự do | Tối đa **500 byte UTF-8** sau quy tắc chuẩn hóa đã thống nhất. | Máy chủ áp dụng lại giới hạn, chính sách nội dung và lưu trữ. |
| Ảnh xác nhận | File ảnh tùy chọn | Định dạng và dung lượng trong giới hạn cấu hình. | Server kiểm tra lại loại file thực, kích thước, quyền và rủi ro tệp. |
| Kho | ID chọn từ danh sách | Không để trống. | Server xác nhận kho đang hoạt động và người dùng có quyền truy cập. |

**Các số 3–16, 1–500 và 500 byte chỉ là giả định của bài tập**, không phải giới hạn chung của Android, iOS hay API công khai. Trong sản phẩm thật, hãy lấy hợp đồng chính thức của nghiệp vụ, phiên bản quy tắc và yêu cầu bảo mật làm nguồn để thiết kế validation.

Người dùng có thể đang offline. Ứng dụng cho phép **lưu phiếu trên thiết bị**, sau đó đồng bộ khi điều kiện cho phép. Nếu máy chủ từ chối vì kho không còn hợp lệ hoặc giới hạn số lượng thay đổi, phiếu cần còn dữ liệu để sửa — không thể đơn giản xóa bản local vì “submit failed”.

## 2. Ba lớp validation khác nhau ở đâu?

### 2.1. Validation tại chỗ (inline / on-change / on-blur)

Đây là kiểm tra có phản hồi **trong quá trình nhập**, trước khi người dùng hoàn tất biểu mẫu.

- **On-change:** kiểm tra sau khi giá trị thay đổi, thường dùng cho định dạng đơn giản, ký tự không hợp lệ, giới hạn độ dài.
- **On-blur:** kiểm tra khi người dùng rời trường hoặc hoàn tất một bước, thường phù hợp với yêu cầu bắt buộc hay thông báo không nên hiện quá sớm.
- **Debounced validation:** sau một khoảng ngừng nhập mới kiểm tra nếu thao tác nặng hoặc yêu cầu mạng; phải có hủy/loại kết quả cũ.

Mục tiêu là **hỗ trợ sửa lỗi**. Ví dụ, khi người dùng nhập mã `AB?`, giao diện có thể nêu: “Mã chỉ gồm A–Z, 0–9 và dấu -”. Nhưng khi người dùng mới focus trường mã và chưa nhập, đừng lập tức chặn bằng hàng loạt lỗi “Bắt buộc” nếu trải nghiệm nhập chưa yêu cầu.

### 2.2. Validation khi nhấn Gửi (submit-time)

Khi người dùng bấm **Lưu/Gửi**, kiểm tra **toàn bộ dữ liệu ở cùng một snapshot**:

- Các trường bắt buộc đã có giá trị hay chưa?
- Mỗi trường có đúng kiểu và phạm vi cho phép không?
- Các điều kiện phụ thuộc nhiều trường có nhất quán không?
- Có trạng thái ảnh đang xử lý dở, chưa được ghi xuống thiết bị hay không?
- Có quyền truy cập/phiên đăng nhập phù hợp để thử gửi không?
- Nếu lỗi, hiển thị thông báo tổng hợp, cuộn/focus đến trường cần sửa.
- Nếu hợp lệ, chuyển đến use case thích hợp và quản lý trạng thái đang gửi để tránh nhấn đôi.

Điểm khác inline validation: **submit-time không được tin rằng tất cả trường đã từng được focus hoặc đã từng chạy on-change**. Người dùng có thể dán dữ liệu, khôi phục nháp, mở phiếu từ deep link hoặc bấm gửi bằng keyboard accessibility; mọi đường đi vẫn phải qua bước kiểm tra.

### 2.3. Validation phía máy chủ (authoritative)

Máy chủ cần kiểm tra lại dù client đã cho qua:

- **Authentication/authorization:** người dùng có quyền tạo/sửa phiếu tại kho này hay không.
- **Tính toàn vẹn:** các trường, kiểu dữ liệu, giới hạn và quan hệ có hợp lệ không.
- **Tính hiện hành:** mã hàng, kho, hạn mức, số lượng tồn, thời điểm nhận hàng có còn phù hợp không.
- **Cạnh tranh đồng thời:** phiên bản phiếu có thay đổi sau khi client đọc không; có giao dịch khác đã tiêu thụ tồn kho không.
- **Giới hạn tài nguyên:** file được gửi có đúng loại, kích thước, nội dung được phép không.
- **Chống gửi trùng:** idempotency key/unique constraints và quy tắc nghiệp vụ có bảo vệ được nhấn Gửi lại hoặc timeout không.

**Client validation không phải biện pháp bảo mật.** Người dùng có thể sửa request, dùng phiên bản ứng dụng cũ, gọi API trực tiếp hoặc chuyển app qua trạng thái không được dự kiến. Server phải coi mọi dữ liệu đầu vào là **không đáng tin cho tới khi được kiểm tra**.

### 2.4. So sánh theo một bảng

| Tiêu chí | Tại chỗ | Khi gửi | Máy chủ |
| --- | --- | --- | --- |
| Thời điểm | Trong lúc nhập hoặc rời field. | Khi người dùng hoàn tất và gửi. | Khi nhận thao tác từ mạng/hàng đợi. |
| Mục tiêu | Giúp sửa lỗi sớm, giảm khó chịu. | Không phát thao tác rõ ràng sai từ UI. | Bảo vệ quy tắc, dữ liệu và quyền thực tế. |
| Có thể chạy offline? | Có cho quy tắc local. | Có cho quy tắc local. | Không thể có xác nhận server khi hoàn toàn offline. |
| Kiểm tra trùng mã trên server? | Chỉ **gợi ý** qua API nếu có mạng. | Có thể thử lại; không bảo đảm giữ kết quả tới lúc ghi. | Phải kiểm tra/đảm bảo trong transaction hoặc cơ chế nhất quán. |
| Có thẩm quyền bảo mật? | Không. | Không. | Có; thực thi tại backend. |
| Khi lỗi | Inline hint/error; tránh báo quá sớm. | Dừng gửi, tổng hợp lỗi và focus hợp lý. | Trả lỗi có cấu trúc; UI ánh xạ để sửa hoặc retry. |
| Có thể bị lỗi thời? | Có khi giá trị thay đổi. | Có khi dữ liệu server/quyền thay đổi ngay sau kiểm tra. | Vẫn cần kiểm soát transaction/concurrency lúc ghi. |

## 3. Phân loại quy tắc: client kiểm được tới đâu?

Không phải mọi validation đều phù hợp chạy mỗi lần người dùng gõ.

| Nhóm quy tắc | Ví dụ | Nơi kiểm tra phù hợp |
| --- | --- | --- |
| **Hình thức/định dạng** | Trường bắt buộc, mã chỉ gồm ký tự cho phép, số nguyên. | Tại chỗ và trước gửi; server kiểm lại. |
| **Giới hạn tĩnh** | Số lượng 1–500, ghi chú tối đa 500 byte theo hợp đồng hiện tại. | Tại chỗ/submit; server kiểm lại. |
| **Quan hệ giữa trường** | Ngày kết thúc không trước ngày bắt đầu, loại phiếu yêu cầu có ảnh. | Khi field liên quan thay đổi và trước gửi; server kiểm lại. |
| **Phụ thuộc dữ liệu tham chiếu** | Kho còn hoạt động, mã sản phẩm tồn tại. | Có thể gợi ý từ cache/API; server quyết định. |
| **Phụ thuộc người dùng/quyền** | Nhân viên được sửa phiếu thuộc kho X. | UI có thể ẩn thao tác khi chưa có quyền; server phải kiểm tra. |
| **Phụ thuộc thời gian/đồng thời** | Tồn kho đủ, phiếu chưa khóa, mã chưa bị người khác dùng. | Server kiểm tại thời điểm ghi có kiểm soát race. |
| **Kiểm tra tệp** | Kiểu MIME, kích thước, file có đọc được. | Client xem trước/cảnh báo; server kiểm tra lại header/nội dung/chính sách. |
| **Quy tắc nhạy cảm thay đổi** | Hạn mức/điều kiện do backend cấu hình. | Client có thể cache chính sách để gợi ý; server là nguồn hiện hành. |

### 3.1. Quy tắc “cùng ý nghĩa, không nhất thiết cùng mã”

Android Kotlin, iOS Swift và backend có thể dùng chung **hợp đồng ngữ nghĩa** như:

```text
productCode:
  required: true
  normalize: trim + Unicode NFC + uppercase theo Locale.ROOT
  pattern: ASCII [A-Z0-9-], length 3..16 ký tự sau chuẩn hóa

quantity:
  required: true
  input: số nguyên dương ASCII, không cho dấu phân cách hàng nghìn
  range: 1..500

note:
  optional: true
  limit: 500 byte UTF-8

server:
  authoritative: quyền kho, mã hiện hữu, revision, tồn kho
```

Đây là một **đặc tả minh họa**, không phải file config của một thư viện có thể nạp trực tiếp. Các nền tảng có thể hiện thực khác nhau nhưng phải tạo **cùng kết quả** cho các mẫu thử chuẩn hóa, số lượng và độ dài.

### 3.2. Quy tắc phải có phiên bản khi thay đổi

Giả sử app đã phát hành với số lượng tối đa 500 nhưng backend đổi thành 200. Nếu phiên bản mobile cũ vẫn kiểm tra 500, client có thể báo hợp lệ nhưng server từ chối. Đó là khả năng phải thiết kế trước:

- Server thực thi quy tắc hiện hành, không tin app version.
- Có mã lỗi ổn định để UI thông báo và hướng dẫn sửa.
- Nếu cần, server cung cấp capability/config có phiên bản và thời gian hiệu lực.
- Client xử lý quy tắc chưa biết bằng thông báo chung có đường sửa/refresh, thay vì crash.
- Những thay đổi breaking cần chiến lược rollout/tương thích, không mặc định mọi người cập nhật ứng dụng ngay.

## 4. Chuẩn hóa dữ liệu: làm rõ trước khi so sánh

Một phần lớn “validation lệch Android/iOS/server” là do **đầu vào được chuẩn hóa khác nhau**.

### 4.1. Trim, Unicode và chữ hoa

Ví dụ hai người nhập `" ab-42 "` và `"AB-42"`. Nếu nghiệp vụ quy định mã không phân biệt chữ thường và bỏ khoảng trắng đầu/cuối, có thể chuyển thành cùng giá trị `"AB-42"` trước khi kiểm tra.

Nhưng **không tự động trim mọi dữ liệu**: mật khẩu, chữ ký số hoặc văn bản có khoảng trắng mang nghĩa không được lặng lẽ thay đổi. Mọi thao tác chuẩn hóa cần nằm trong **hợp đồng theo từng field**.

- **Unicode NFC:** giúp một số chuỗi có cách biểu diễn dấu khác nhau được đưa về dạng chuẩn. Chuẩn hóa không tự bảo đảm Unicode giống nhau theo mọi tiêu chí ngôn ngữ.
- **Chuyển chữ hoa:** xác định locale và chính sách; mã sản phẩm ASCII có thể dùng uppercase không phụ thuộc locale, còn tên người không nên tự upper-case.
- **Whitespace:** chỉ trim đầu/cuối hay gộp khoảng trắng giữa từ? Đừng tự gộp nếu người dùng đang nhập tên hoặc ghi chú.
- **Ký tự đặc biệt:** trong mã định danh ASCII có thể cấm emoji; trong ghi chú tiếng Việt phải hỗ trợ ký tự Unicode hợp lệ.

### 4.2. Độ dài: ký tự, UTF-16, Unicode scalar hay byte?

Một chuỗi tiếng Việt có dấu và emoji có thể đếm khác nhau tùy cách đo:

| Hệ đo | Ví dụ dùng | Nguy cơ |
| --- | --- | --- |
| Kotlin `String.length` | Số **UTF-16 code units**. | Một emoji có thể chiếm hơn một đơn vị. |
| Swift `String.count` | Số **extended grapheme clusters**. | Khác với Kotlin `String.length` và giới hạn byte. |
| UTF-8 byte count | Ràng buộc kích thước payload hoặc cột có giới hạn byte. | Ký tự có dấu/emoji thường nhiều byte hơn ASCII. |
| Unicode code point count | Một số API/DB đặc thù. | Không đồng nghĩa số ký tự người dùng cảm nhận. |

Trong bài này chọn **ghi chú tối đa 500 byte UTF-8** để hai client và server có thể kiểm chứng cùng quy tắc. Kotlin dùng `toByteArray(Charsets.UTF_8).size`; Swift dùng `text.utf8.count`. Chỉ đo độ dài **sau đúng bước chuẩn hóa mà server cũng dùng**.

### 4.3. Số, ngày giờ và locale

Không dùng `Float`/`Double` cho các khoản tiền cần chính xác theo đơn vị thập phân; cân nhắc `BigDecimal` trên JVM hoặc `Decimal`/`NSDecimalNumber` trên iOS theo mô hình dữ liệu. Bộ phân tích số cần biết quy tắc dấu phẩy/dấu chấm của locale, tránh âm thầm hiểu `"1,234"` thành **1,234** hoặc **1234** sai ý định.

Với số lượng sản phẩm trong ví dụ, ta **quy định số nguyên ASCII không có dấu phân cách**, nên các chuỗi `"12.0"`, `"1,000"` và `"10,5"` không hợp lệ. Nếu sản phẩm cần nhập số thập phân theo locale, phải thay hợp đồng và bộ phân tích nhất quán trên cả hai hệ.

Ngày/giờ cần phân biệt **local date**, **thời điểm tuyệt đối**, **timezone** và quy tắc cutoff của kho. Không dùng ngày hiển thị trên thiết bị làm nguồn quyết định một hạn chót server khi hệ thống yêu cầu kiểm tra thời gian máy chủ.

## 5. Lúc nào nên hiện lỗi? Thiết kế UX có chủ đích

**Hiện lỗi quá sớm** khiến người dùng bị cảnh báo khi chưa kịp nhập; **hiện quá muộn** khiến họ làm lại cả form.

| Thời điểm | Ví dụ | Cách phản hồi đề xuất |
| --- | --- | --- |
| Trước khi focus | Trường mã còn trống khi mở form. | Hiện placeholder/hướng dẫn, chưa nhất thiết hiện đỏ. |
| Đang gõ | Nhập ký tự `?` vào mã ASCII. | Có thể hiện hint ngay hoặc cảnh báo nhẹ sau khi người dùng đã tương tác. |
| Rời field (blur) | Mã chỉ có 2 ký tự. | Hiện lỗi cạnh trường và hướng dẫn “ít nhất 3 ký tự”. |
| Bấm Gửi | Thiếu kho và số lượng ngoài phạm vi. | Kiểm tra **mọi trường**; thông báo chung và đưa focus tới lỗi đầu tiên. |
| Đợi kiểm tra server | Mã có tồn tại hay không. | Hiện “Đang kiểm tra” nếu cần, không coi pending là hợp lệ chắc chắn. |
| Server từ chối | Phiếu đã khóa hoặc tài khoản mất quyền. | Giữ dữ liệu nhập, hiển thị mã lỗi/đường sửa tương ứng. |

### 5.1. Trạng thái touched, dirty, submitted

Nên phân biệt:

- `dirty`: giá trị hiện tại khác giá trị ban đầu.
- `touched`: người dùng đã tương tác hoặc rời một trường theo quy tắc sản phẩm.
- `submitted`: người dùng đã thử gửi toàn form.
- `validating`: đang có hoạt động kiểm tra bất đồng bộ.
- `serverIssues`: lỗi từ server cần đối chiếu với snapshot đã gửi.

Ví dụ lỗi required có thể chỉ hiển thị khi `touched || submitted`. Nếu server trả lỗi tại field `warehouseId`, UI phải hiện lỗi ngay dù người dùng chưa focus field này.

**Không cần lưu tất cả cờ vào database**. Chúng thường là **presentation state**. Ngược lại, nội dung nháp cần giữ sau process death phải có chiến lược lưu bền vững riêng.

### 5.2. Error text phải giúp sửa, không chỉ nói “Sai dữ liệu”

| Thông báo kém | Thông báo hữu ích |
| --- | --- |
| “Invalid code” | “Mã gồm 3–16 ký tự A–Z, 0–9 hoặc dấu -.” |
| “Quantity failed” | “Nhập số nguyên từ 1 đến 500.” |
| “Error 409” | “Phiếu đã được thay đổi trên máy chủ. Tải bản mới để đối chiếu trước khi lưu.” |
| “Forbidden” | “Bạn không có quyền sửa phiếu tại kho này.” |
| “Unknown error” | “Chưa gửi được phiếu. Dữ liệu vẫn được lưu trên thiết bị; bạn có thể thử lại.” — **chỉ dùng khi dữ liệu thật sự đã lưu**. |

Không nên in nguyên nội dung lỗi kỹ thuật của server vào UI nếu nó có stack trace, ID nội bộ hoặc dữ liệu nhạy cảm. Dùng mã lỗi ổn định và chuỗi bản địa hóa phía client.

## 6. Validation thuần hàm để dùng chung trong client

Trước khi kết nối framework UI, hãy viết một hàm **không phụ thuộc Compose/SwiftUI** nhận snapshot của form và trả lỗi có cấu trúc. Điều này giúp unit test đơn giản, không bị render lại gây side effect.

### 6.1. Định nghĩa lỗi theo field

```text
FormDraft
  productCode: String
  quantityText: String
  note: String
  warehouseId: String?

validateDraft(snapshot):
  productCode -> [REQUIRED | FORMAT_INVALID]
  quantityText -> [REQUIRED | NOT_INTEGER | OUT_OF_RANGE]
  note -> [TOO_LARGE]
  warehouseId -> [REQUIRED]

Nếu không có lỗi local -> cho phép tiếp tục bước submit
Nếu có lỗi -> giữ giá trị, focus lỗi phù hợp, không gọi save API
```

**Mã lỗi** được dùng để ánh xạ thông báo. Tránh dùng chuỗi tiếng Việt như định danh logic: khi đổi ngôn ngữ hoặc câu chữ, logic vẫn phải hoạt động.

### 6.2. Ví dụ Kotlin: quy tắc client có thể kiểm offline

```kotlin
import java.text.Normalizer
import java.util.Locale

data class InspectionDraft(
    val productCode: String,
    val quantityText: String,
    val note: String,
    val warehouseId: String?
)

enum class FieldId { PRODUCT_CODE, QUANTITY, NOTE, WAREHOUSE }

data class FieldIssue(
    val field: FieldId,
    val code: String
)

private val CODE_PATTERN = Regex("^[A-Z0-9-]{3,16}$")
private val INTEGER_PATTERN = Regex("^[0-9]+$")

fun normalizeProductCode(raw: String): String =
    Normalizer.normalize(raw.trim(), Normalizer.Form.NFC)
        .uppercase(Locale.ROOT)

fun validateInspection(draft: InspectionDraft): List<FieldIssue> {
    val issues = mutableListOf<FieldIssue>()

    val code = normalizeProductCode(draft.productCode)
    if (code.isEmpty()) {
        issues += FieldIssue(FieldId.PRODUCT_CODE, "REQUIRED")
    } else if (!CODE_PATTERN.matches(code)) {
        issues += FieldIssue(FieldId.PRODUCT_CODE, "FORMAT_INVALID")
    }

    val quantityText = draft.quantityText.trim()
    if (quantityText.isEmpty()) {
        issues += FieldIssue(FieldId.QUANTITY, "REQUIRED")
    } else if (!INTEGER_PATTERN.matches(quantityText)) {
        issues += FieldIssue(FieldId.QUANTITY, "NOT_INTEGER")
    } else {
        val quantity = quantityText.toIntOrNull()
        if (quantity == null || quantity !in 1..500) {
            issues += FieldIssue(FieldId.QUANTITY, "OUT_OF_RANGE")
        }
    }

    // Hợp đồng ví dụ: note giữ nguyên văn bản, tính UTF-8 bytes.
    if (draft.note.toByteArray(Charsets.UTF_8).size > 500) {
        issues += FieldIssue(FieldId.NOTE, "TOO_LARGE")
    }

    if (draft.warehouseId.isNullOrBlank()) {
        issues += FieldIssue(FieldId.WAREHOUSE, "REQUIRED")
    }
    return issues
}
```

Hàm này không cần network, dễ test với chuỗi rỗng, ký tự sai, số cực lớn, số có dấu phẩy và ghi chú tiếng Việt. Việc `toIntOrNull()` không nhận được số quá lớn cũng được phản hồi bằng lỗi phạm vi, không làm app crash. **Các giới hạn thật vẫn phải được áp dụng ở server**.

Lưu ý thống nhất normalization: `normalizeProductCode` trả **giá trị chuẩn hóa**, nên khi thực sự gửi/lưu mã phải dùng **cùng giá trị chuẩn hóa đã validate**. Nếu validate `" ab-42 "` nhưng gửi raw khác, server có thể xử lý không nhất quán.

### 6.3. Ví dụ Swift: cùng hợp đồng với Kotlin

```swift
import Foundation

struct InspectionDraft {
    let productCode: String
    let quantityText: String
    let note: String
    let warehouseId: String?
}

enum FieldId: Hashable {
    case productCode, quantity, note, warehouse
}

struct FieldIssue {
    let field: FieldId
    let code: String
}

func normalizeProductCode(_ value: String) -> String {
    value.trimmingCharacters(in: .whitespacesAndNewlines)
        .precomposedStringWithCanonicalMapping
        .uppercased(with: Locale(identifier: "en_US_POSIX"))
}

func validateInspection(_ draft: InspectionDraft) -> [FieldIssue] {
    var issues: [FieldIssue] = []

    let code = normalizeProductCode(draft.productCode)
    if code.isEmpty {
        issues.append(.init(field: .productCode, code: "REQUIRED"))
    } else if code.range(
        of: #"^[A-Z0-9-]{3,16}$"#,
        options: .regularExpression
    ) == nil {
        issues.append(.init(field: .productCode, code: "FORMAT_INVALID"))
    }

    let numberText = draft.quantityText
        .trimmingCharacters(in: .whitespacesAndNewlines)
    if numberText.isEmpty {
        issues.append(.init(field: .quantity, code: "REQUIRED"))
    } else if numberText.range(
        of: #"^[0-9]+$"#,
        options: .regularExpression
    ) == nil {
        issues.append(.init(field: .quantity, code: "NOT_INTEGER"))
    } else if let quantity = Int(numberText), (1...500).contains(quantity) {
        // Hợp lệ ở mức client; server vẫn xác minh nghiệp vụ.
    } else {
        issues.append(.init(field: .quantity, code: "OUT_OF_RANGE"))
    }

    if draft.note.utf8.count > 500 {
        issues.append(.init(field: .note, code: "TOO_LARGE"))
    }
    if draft.warehouseId?
        .trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        ?? true {
        issues.append(.init(field: .warehouse, code: "REQUIRED"))
    }
    return issues
}
```

Hai ví dụ **chủ ý không thực hiện server validation** và không tự lưu dữ liệu. Chúng là lớp pure validation dùng trong ViewModel/service. Khi đối chiếu Kotlin `Locale.ROOT` và Swift `en_US_POSIX`, cần viết **test vectors chuẩn** để chắc chắn kết quả mã ASCII mong muốn khớp, đặc biệt với dữ liệu quốc tế/Unicode ngoài alphabet được cho phép.

## 7. Android Jetpack Compose: hiện lỗi cạnh trường

### 7.1. State hoisting cho biểu mẫu

Compose khuyến khích truyền giá trị và callback, tránh để mỗi TextField tự giữ một bản state không đồng bộ với ViewModel:

```kotlin
data class InspectionFormUiState(
    val draft: InspectionDraft,
    val touched: Set<FieldId> = emptySet(),
    val submitted: Boolean = false,
    val issues: List<FieldIssue> = emptyList(),
    val isSubmitting: Boolean = false,
    val feedback: String? = null
)

fun InspectionFormUiState.issueFor(field: FieldId): FieldIssue? {
    val shouldShow = submitted || field in touched
    return if (shouldShow) issues.firstOrNull { it.field == field } else null
}
```

ViewModel có thể quản lý state này bằng `StateFlow`. Khi người dùng nhập, cập nhật `draft`, tính lại lỗi **local**; với các field không touched và chưa submit, có thể giữ lỗi ở state nhưng chưa hiển thị. Khi blur, thêm field vào `touched`. Khi submit, bật `submitted` và cho hiện mọi lỗi.

**Không lưu toàn bộ `InspectionFormUiState` vào SavedStateHandle** nếu form chứa file lớn hoặc dữ liệu nhạy cảm. Chỉ restore những tham số UI nhỏ; bản nháp phải tồn tại sau process death thì dùng repository.

### 7.2. Ví dụ component Compose có hỗ trợ lỗi

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged

@Composable
fun ValidatedProductCode(
    value: String,
    errorText: String?,
    onChange: (String) -> Unit,
    onBlur: () -> Unit
) {
    val hadFocus = remember { mutableStateOf(false) }
    Column {
        OutlinedTextField(
            value = value,
            onValueChange = onChange,
            label = { Text("Mã sản phẩm") },
            singleLine = true,
            isError = errorText != null,
            supportingText = {
                if (errorText != null) Text(errorText)
                else Text("3–16 ký tự A–Z, 0–9 hoặc dấu -")
            },
            modifier = Modifier
                .fillMaxWidth()
                .onFocusChanged { focusState ->
                    if (focusState.isFocused) {
                        hadFocus.value = true
                    } else if (hadFocus.value) {
                        hadFocus.value = false
                        onBlur()
                    }
                }
        )
    }
}
```

Đây là **component minh họa cơ chế hiện lỗi**. `Modifier.onFocusChanged` theo dõi việc field từng focus rồi chuyển sang không focus để gọi `onBlur()`; nhờ `hadFocus`, lần nhận trạng thái focus=false ban đầu không bị hiểu nhầm là người dùng đã rời trường. Với form phức tạp, logic touched có thể nằm trong ViewModel và cần kiểm tra vòng đời khi field bị gỡ khỏi composition.

Giao diện sử dụng `errorText` từ **mã lỗi được ánh xạ localization**, không nên đưa nguyên chuỗi do backend trả về. Trường đang lỗi phải vẫn có giá trị người dùng đã nhập; tránh auto-clear khi lỗi xuất hiện.

### 7.3. Lifecycle và submit trong Android

Một route Compose có thể:

- `collectAsStateWithLifecycle()` để quan sát state từ ViewModel.
- Gọi `viewModel.onFieldChanged(...)` khi nhập.
- Gọi `viewModel.onFieldBlur(...)` khi rời trường.
- Gọi `viewModel.submit()` khi người dùng bấm Gửi.
- Đọc `isSubmitting` để vô hiệu nút trong lúc xử lý **tại UI**, nhưng server vẫn phải chống request trùng.
- Khi `issues` có lỗi, focus/scroll tới trường đầu tiên theo thứ tự biểu mẫu, không chỉ thông báo bằng màu.

**Đừng gọi `submit()` trong thân composable.** Compose có thể recomposition khi theme, keyboard, loading hoặc lỗi thay đổi; body UI không phải callback “người dùng đã bấm Gửi”.

### 7.4. Nút bị bàn phím che cũng là lỗi validation UX

Khi hiện lỗi dưới một trường, chiều cao form có thể tăng. Cần dùng vùng cuộn và xử lý `WindowInsets.ime` hoặc `imePadding()` theo container, tránh nút Gửi hoặc thông báo lỗi bị bàn phím che. Kiểm thử với bộ gõ tiếng Việt, TalkBack, bàn phím phần cứng và font scale lớn.

## 8. iOS SwiftUI: Binding, FocusState và lỗi có thể sửa

### 8.1. Ví dụ giao diện nhập đơn giản

```swift
import SwiftUI

struct InspectionForm: View {
    @State private var productCode = ""
    @State private var quantityText = ""
    @State private var note = ""
    @State private var warehouseId: String?
    @State private var touched: Set<FieldId> = []
    @State private var submitted = false
    @State private var lastFocusedField: FieldId? = nil

    @FocusState private var focusedField: FieldId?

    private var draft: InspectionDraft {
        InspectionDraft(
            productCode: productCode,
            quantityText: quantityText,
            note: note,
            warehouseId: warehouseId
        )
    }

    private var issues: [FieldIssue] {
        validateInspection(draft)
    }

    private func visibleError(_ field: FieldId) -> String? {
        guard submitted || touched.contains(field) else {
            return nil
        }
        guard let issue = issues.first(where: { $0.field == field }) else {
            return nil
        }
        switch issue.code {
        case "REQUIRED": return "Trường này là bắt buộc."
        case "FORMAT_INVALID": return "Mã không đúng định dạng."
        case "NOT_INTEGER": return "Nhập số nguyên."
        case "OUT_OF_RANGE": return "Số lượng phải từ 1 đến 500."
        case "TOO_LARGE": return "Ghi chú quá giới hạn byte."
        default: return "Giá trị chưa hợp lệ."
        }
    }

    var body: some View {
        Form {
            Section("Thông tin kiểm kê") {
                TextField("Mã sản phẩm", text: $productCode)
                    .textInputAutocapitalization(.characters)
                    .autocorrectionDisabled()
                    .focused($focusedField, equals: .productCode)
                if let error = visibleError(.productCode) {
                    Text(error).foregroundStyle(.red)
                }

                TextField("Số lượng", text: $quantityText)
                    .keyboardType(.numberPad)
                    .focused($focusedField, equals: .quantity)
                if let error = visibleError(.quantity) {
                    Text(error).foregroundStyle(.red)
                }

                TextField("Ghi chú", text: $note, axis: .vertical)
                    .focused($focusedField, equals: .note)
                if let error = visibleError(.note) {
                    Text(error).foregroundStyle(.red)
                }
            }

            Button("Kiểm tra biểu mẫu") {
                submitted = true
                if let first = issues.first {
                    focusedField = first.field
                } else {
                    // Ví dụ chỉ kiểm tra. Thực tế gọi ViewModel/use case submit.
                }
            }
        }
        .onChange(of: focusedField) { newField in
            if let oldField = lastFocusedField, oldField != newField {
                touched.insert(oldField)
            }
            lastFocusedField = newField
        }
    }
}
```

Đoạn mã giả định các kiểu `FieldId`, `InspectionDraft`, `FieldIssue` và `validateInspection` từ mục 6.3. `Form` trên đây là **mẫu trình bày và submit validation**, chưa có chức năng chọn kho hoặc lưu thật; vì `warehouseId` chưa được nhập, mẫu sẽ luôn báo thiếu kho cho tới khi tích hợp picker. Trong production, phần chọn kho cần được triển khai và có thông báo lỗi tương ứng.

**Quan trọng:** `.onChange(of:focusedField)` trong mẫu lưu `lastFocusedField` để đánh dấu touched khi **rời một field đã focus**; đây là cách tương thích cho trường hợp sử dụng overload một tham số. Trên iOS 17+ có thể dùng overload nhận old/new values theo deployment target. Không tự đánh dấu mọi trường touched khi view được dựng; cần bổ sung picker kho, submit model và kiểm thử focus thực trước khi dùng trong production.

### 8.2. Khi nào dùng @State, @StateObject hoặc model?

- `@State`: field nhỏ và sheet/focus trong ví dụ.
- `@Binding`: component con chỉnh giá trị do parent giữ.
- `@StateObject`/`@ObservedObject`: model observable theo **owner** với dự án dùng `ObservableObject`.
- Observation (`@Observable`) có thể dùng khi deployment target và kiến trúc cho phép.
- Repository/database: bản nháp, phiếu và outbox đã cam kết phải tồn tại qua process death.

Khi form có nhiều trường, server-side issues, validation bất đồng bộ và tác vụ lưu, nên chuyển logic khỏi `View` sang presentation model. Giao diện chỉ render field, lỗi và phát event; model kiểm tra snapshot rồi gọi use case. Cần quản lý Task, cancellation và main actor phù hợp.

### 8.3. Accessibility của lỗi

Đừng chỉ đặt `foregroundStyle(.red)`. Khi trường lỗi, người dùng VoiceOver cần nhận biết **trường nào sai, vì sao và sửa thế nào**. Có thể dùng text lỗi ngay cạnh trường, accessibility hint/value nếu phù hợp, thông báo khi submit thất bại và focus có chủ đích đến lỗi đầu tiên.

Trên Android, TalkBack cũng phải đọc được tên trường, trạng thái lỗi và hướng dẫn; với `TextField` Compose có thể kết hợp semantics/error thích hợp. Không phát live announcement sau **mỗi ký tự nhập** khiến trình đọc màn hình liên tục bị ngắt.

## 9. Validation liên trường và điều kiện theo ngữ cảnh

Một field có thể hợp lệ riêng lẻ nhưng **tổng thể biểu mẫu** vẫn sai.

### 9.1. Ví dụ nhiều trường

- Chọn “Giao hàng tận nơi” thì phải có địa chỉ nhận; chọn “Nhận tại kho” thì không cần.
- Chọn “Hoàn hàng” thì cần lý do và ảnh chứng minh theo chính sách.
- Ngày kết thúc không được trước ngày bắt đầu.
- Khi loại sản phẩm là “Hàng nguy hiểm”, cần chọn chứng nhận phù hợp.
- Nếu ghi chú có yêu cầu đặc biệt, server có thể bắt buộc người phê duyệt.

Nơi kiểm tra:

1. Khi field điều kiện thay đổi, kiểm tra lại **các field phụ thuộc**.
2. Khi submit, validate **snapshot đầy đủ**, kể cả field người dùng chưa chạm.
3. Trên server, đối chiếu dữ liệu thật và quyền thực hiện hành động.

Không giữ lỗi “Thiếu địa chỉ” sau khi người dùng chuyển từ “Giao hàng” sang “Nhận tại kho” nếu quy tắc mới không cần địa chỉ. Khi điều kiện ẩn một field, thiết kế phải quyết định **giữ giá trị nháp, xóa khi chuyển chế độ, hay bỏ qua khi serialize**; không âm thầm gửi dữ liệu cũ vốn không còn hợp lệ.

### 9.2. Quy tắc thời gian và phụ thuộc API

Một phiếu có thể hợp lệ lúc 09:00 nhưng bị khóa lúc 09:01. Client có thể hiển thị trạng thái kho mới nhất để giảm lỗi, nhưng server vẫn phải kiểm tra trong **cùng giao dịch hoặc cơ chế đồng bộ thích hợp với lúc ghi**. Không tách “check còn hàng” và “ghi xuất hàng” thành hai bước tin cậy tuyệt đối mà không bảo vệ cạnh tranh đồng thời.

## 10. Kiểm tra bất đồng bộ: tính duy nhất, dữ liệu tham chiếu và quyền

Khi người dùng nhập một mã phiếu, app có thể gọi API hỏi “mã đã được dùng chưa?” để gợi ý sớm. Tuy nhiên:

- Request A cho mã `INV-41` có thể trả sau request B cho `INV-42`.
- Người dùng có thể đổi field khi request đang chạy.
- Có thể mất mạng, timeout, token hết hạn hoặc server thay đổi.
- Hai người cùng được báo “chưa tồn tại” rồi đồng thời tạo mã; server phải có unique constraint/transaction.

### 10.1. Một state machine tối thiểu

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> LocalInvalid: Không đúng định dạng
    Idle --> Checking: Đúng local, cần kiểm tra server
    LocalInvalid --> Checking: Người dùng sửa lại
    Checking --> SuggestedAvailable: Server trả khả dụng tạm thời
    Checking --> SuggestedTaken: Server báo đã có
    Checking --> Unknown: Timeout/offline/lỗi
    SuggestedAvailable --> Checking: Giá trị thay đổi
    SuggestedTaken --> Checking: Giá trị thay đổi
    Unknown --> Checking: Thử lại
```

**Tên “SuggestedAvailable” là có chủ đích:** API kiểm tra độc lập không thể cam kết tên sẽ còn trống tại thời điểm submit. Đây là **gợi ý**, không phải quyết định cuối cùng hoặc đặt chỗ.

### 10.2. Debounce + cancellation + generation

Quy trình được khuyến nghị:

1. Chỉ gọi API khi giá trị đã qua local format validation.
2. Debounce để không gửi một request trên mỗi phím bấm.
3. Khi giá trị thay đổi, hủy công việc cũ nếu transport hỗ trợ và **tăng request generation**.
4. Khi kết quả đến, chỉ áp dụng nếu **generation và giá trị hiện tại còn khớp**.
5. Khi offline/timeout, thể hiện **“Chưa thể kiểm tra”**, không coi là “Khả dụng”.
6. Lúc submit, server lại kiểm tra và bảo vệ bằng transaction/unique constraint.

### 10.3. Ví dụ Kotlin với Flow trong ViewModel

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope

interface ProductCodeAvailability {
    suspend fun isAvailable(normalizedCode: String): Boolean
}

@OptIn(kotlinx.coroutines.FlowPreview::class)
class CodeCheckViewModel(
    private val service: ProductCodeAvailability
) : ViewModel() {
    private val rawCode = MutableStateFlow("")
    val status = MutableStateFlow("CHƯA_KIỂM_TRA")

    init {
        viewModelScope.launch {
            rawCode
                .map(::normalizeProductCode)
                .distinctUntilChanged()
                .debounce(350L)
                .collectLatest { code ->
                    if (!Regex("^[A-Z0-9-]{3,16}$").matches(code)) {
                        status.value = "SAI_ĐỊNH_DẠNG"
                        return@collectLatest
                    }
                    status.value = "ĐANG_KIỂM_TRA"
                    try {
                        val available = service.isAvailable(code)
                        status.value = if (available) "CÓ_THỂ_DÙNG"
                                       else "ĐÃ_TỒN_TẠI"
                    } catch (cancelled: kotlinx.coroutines.CancellationException) {
                        throw cancelled
                    } catch (error: Exception) {
                        status.value = "CHƯA_XÁC_MINH_ĐƯỢC"
                    }
                }
        }
    }

    fun onCodeChanged(text: String) {
        rawCode.value = text
    }
}
```

`collectLatest` hủy khối xử lý trước nếu có giá trị mới; hoạt động mạng phải hỗ trợ cancellation đúng cách. Trong sản phẩm thật cần phân biệt `AVAILABLE/TKEN/UNKNOWN` bằng sealed state/enum, chỉ cập nhật state trên luồng/actor phù hợp và tránh để callback từ thư viện không hỗ trợ cancellation ghi đè dữ liệu sau khi code đã đổi. Với API callback độc lập, bổ sung **generation hoặc kiểm tra lại mã hiện tại** ngay trước khi nhận kết quả.

**Giới hạn quan trọng:** ví dụ này chỉ kiểm tra tính khả dụng để gợi ý, **không được dùng kết quả AVAILABLE làm điều kiện duy nhất tạo phiếu**. Server mới là nơi quyết định có thể tạo mã hay không. Không log mã sản phẩm nhạy cảm hoặc response thô nếu vi phạm chính sách dữ liệu.

## 11. Submit-time validation và luồng xử lý có trạng thái

Một luồng gửi an toàn nên chạy:

```mermaid
flowchart TD
    A["Người dùng bấm Gửi"] --> B["Chụp snapshot form"]
    B --> C["Chuẩn hóa theo hợp đồng"]
    C --> D["Local validate đầy đủ"]
    D -->|Sai| E["Ánh xạ lỗi + focus/scroll; giữ dữ liệu"]
    D -->|Đúng| F{"Hình thức thao tác?"}
    F -->|Chỉ lưu bản nháp| G["Commit DB local / draft policy"]
    F -->|Gửi server online| H["Submit API với auth/version/idempotency"]
    F -->|Cho phép gửi offline| I["Commit DB + outbox pending"]
    H --> J{"Kết quả server"}
    J -->|Chấp nhận| K["Update repository + UI thành công"]
    J -->|Field/business errors| L["Giữ draft, map errors, cho sửa"]
    J -->|Mạng/timeout| M["Trạng thái chưa rõ; reconcile/retry an toàn"]
    I --> N["Sync worker thử khi điều kiện cho phép"]
    N --> J
```

**Hai thao tác Lưu nháp và Gửi server có thể có quy tắc khác nhau.** Một sản phẩm có thể cho phép lưu nháp thiếu trường bắt buộc nhưng **không** cho gửi chính thức. Điều này phải được định nghĩa rõ trong domain và UI; không dùng cùng một hàm `validateForSubmit` để cấm cả việc lưu nháp nếu yêu cầu nghiệp vụ nói ngược lại.

### 11.1. Đừng đọc từng field ở các thời điểm khác nhau

Khi người dùng nhấn Gửi, tạo một snapshot bất biến của biểu mẫu. Nếu validation đọc mã ở thời điểm T1, số lượng ở T2 và kho ở T3 trong lúc UI đang cập nhật, có thể tạo tổ hợp chưa từng tồn tại. Sau chuẩn hóa và kiểm tra, gửi **chính snapshot đã kiểm tra**, hoặc thay đổi cần tạo lượt submit mới.

Ví dụ Kotlin:

```kotlin
// Pseudocode nằm trong ViewModel; repository được inject.
fun submit() {
    if (uiState.value.isSubmitting) return
    val snapshot = uiState.value.draft
    val issues = validateInspection(snapshot)
    if (issues.isNotEmpty()) {
        showAllIssues(issues)
        return
    }

    // Chuyển các trường đã normalize sang SubmitCommand.
    // Gửi snapshot đó qua use case; không đọc lại form từng field.
    submitValidatedSnapshot(snapshot)
}
```

Trong production, việc `isSubmitting` cần được cập nhật **atomically** theo state owner trên main thread/actor phù hợp; đồng thời use case/server phải có cơ chế chống gửi trùng vì UI không thể bảo vệ mọi đường gọi API.

### 11.2. Trạng thái gửi cần phân biệt

| Trạng thái UI/command | Ý nghĩa | Hành động |
| --- | --- | --- |
| `Editing` | Người dùng đang nhập/chỉnh. | Cho nhập và validate tại chỗ. |
| `InvalidLocal` | Snapshot submit không hợp lệ. | Hiện lỗi, focus trường, không gọi API. |
| `Submitting` | Đang thực hiện request/commit theo một operation. | Vô hiệu nút trùng hợp lý, có progress. |
| `SavedLocalPending` | Đã commit DB/outbox; chưa có xác nhận backend. | Hiện chờ đồng bộ, không báo “Đã gửi thành công”. |
| `AcceptedByServer` | Server đã xác nhận operation và phiên bản hợp lệ. | Update repository, thông báo thành công. |
| `RejectedEditable` | Server có lỗi có thể sửa. | Giữ draft, map từng field, cho submit lại. |
| `AuthRequired/Forbidden` | Không đủ phiên/quyền. | Hướng dẫn đăng nhập/xin quyền theo chính sách, không tự retry vô hạn. |
| `UnknownResult` | Timeout khi chưa biết server đã xử lý chưa. | Reconcile bằng operation ID; retry idempotent. |

Đừng tự đặt `UnknownResult` bằng `Rejected`: nếu server đã tạo phiếu nhưng response bị mất, bấm thử lại với operation ID khác có thể tạo **hai phiếu**.

## 12. Hợp đồng lỗi giữa client và server

Client nên nhận **mã lỗi có cấu trúc**, không phân tích câu văn tự do từ backend.

### 12.1. Ví dụ response validation (minh họa)

```json
{
  "type": "VALIDATION_FAILED",
  "requestId": "req-example-17",
  "fieldErrors": [
    {
      "field": "quantity",
      "code": "QUANTITY_LIMIT_CHANGED",
      "params": { "max": 200 }
    },
    {
      "field": "warehouseId",
      "code": "WAREHOUSE_INACTIVE"
    }
  ],
  "formErrors": []
}
```

Đây là **schema ví dụ**, không phải một tiêu chuẩn JSON bắt buộc hay response thật của dịch vụ cụ thể. API phải thống nhất các thuộc tính, kiểu và quy tắc; `requestId` giúp đối chiếu log nhưng không chứa token hoặc dữ liệu cá nhân nhạy cảm.

### 12.2. Lỗi theo field và lỗi toàn biểu mẫu

- **Field-level:** `productCode`, `quantity`, `warehouseId`; hiển thị cạnh trường tương ứng và có tóm tắt khi cần.
- **Form-level:** “Phiếu đã bị khóa”, “Tài khoản không đủ quyền”, “Không thể lưu do xung đột phiên bản”; có thể không có field đơn lẻ để sửa.
- **Transient/network:** timeout, mất mạng, server tạm lỗi; giữ dữ liệu, hiển thị trạng thái retry phù hợp.
- **Unknown code/field:** client phiên bản cũ không biết; hiển thị thông báo an toàn ở mức form, giữ draft và cung cấp đường khắc phục/thử lại.

Nếu backend gửi đường dẫn lồng nhau như `items[2].quantity`, cần mapping về đúng phần tử giao diện. Danh sách có thể thêm/xóa/sắp xếp trong lúc request đang chạy; **index của mảng có thể thay đổi**. Dùng ID ổn định của item hoặc giữ snapshot phiên submit để ánh xạ chính xác.

### 12.3. HTTP status không thay toàn bộ quy tắc

| Phản hồi thường thấy | Ý nghĩa gợi ý | UI cần làm |
| --- | --- | --- |
| `400 Bad Request` | Request không đúng schema/cú pháp theo API. | Báo lỗi phù hợp; lưu log kỹ thuật an toàn, không cứ “kiểm tra mạng”. |
| `401 Unauthorized` | Chưa xác thực hoặc phiên không hợp lệ. | Phối hợp auth refresh/login theo chính sách. |
| `403 Forbidden` | Không có quyền thực hiện. | Giữ dữ liệu nhập nếu chính sách cho phép, thông báo không có quyền. |
| `409 Conflict` | Xung đột trạng thái/unique/version theo hợp đồng. | Hiện lựa chọn cập nhật/giải quyết; không âm thầm ghi đè. |
| `412 Precondition Failed` | Điều kiện như `If-Match` không còn đúng. | Tải phiên bản mới và đối chiếu. |
| `422 Unprocessable Content` | Một số API dùng cho lỗi semantic/field validation. | Map mã lỗi tới trường hoặc form; có thể sửa. |
| `429 Too Many Requests` | Bị giới hạn tần suất. | Tôn trọng retry policy/Retry-After khi phù hợp. |
| `5xx` hoặc timeout | Lỗi phía server/không xác nhận được kết quả. | Tránh xóa draft; retry an toàn, kiểm tra idempotency. |

**Không phải API nào cũng dùng đúng những mã trên cho cùng trường hợp.** Các status chỉ là tham chiếu phổ biến; hợp đồng thực tế của backend mới quyết định ánh xạ. Dù dùng 422 cho validation, server vẫn không được trả dữ liệu nhạy cảm hoặc stack trace trong payload cho client.

## 13. Đồng bộ quy tắc client–server và chống lệch phiên bản

### 13.1. Ma trận kiểm thử chung

Mỗi quy tắc cần những mẫu chuẩn (test vectors) chạy trên Android, iOS và backend:

| Đầu vào | Kết quả theo hợp đồng ví dụ | Lý do |
| --- | --- | --- |
| Mã `" ab-42 "` | Hợp lệ sau normalize → `"AB-42"`. | Trim + uppercase đúng với mã ASCII. |
| Mã `"A?"` | `FORMAT_INVALID`. | Có ký tự ngoài tập hợp. |
| Mã `"AB"` | `FORMAT_INVALID`. | Ít hơn 3 ký tự. |
| Mã `"AB_42"` | `FORMAT_INVALID`. | Không cho dấu gạch dưới. |
| Số lượng `"1"` | Hợp lệ ở client. | Chạm biên dưới. |
| Số lượng `"500"` | Hợp lệ ở client. | Chạm biên trên. |
| Số lượng `"0"` | `OUT_OF_RANGE`. | Ngoài phạm vi. |
| Số lượng `"501"` | `OUT_OF_RANGE`. | Ngoài phạm vi. |
| Số lượng `"1,000"` | `NOT_INTEGER`. | Hợp đồng cấm dấu phân cách. |
| Số lượng `"999999999999999999999999"` | `OUT_OF_RANGE`. | Có thể overflow khi parse, không crash. |
| Ghi chú đúng 500 byte UTF-8 | Hợp lệ ở client. | Chạm biên. |
| Ghi chú 501 byte UTF-8 | `TOO_LARGE`. | Vượt giới hạn. |
| Kho trống/null | `REQUIRED`. | Thiếu tham số. |
| Kho đã khóa trên server | Lỗi server `WAREHOUSE_INACTIVE`. | Client local không chứng minh kho vẫn hoạt động. |

**Lưu ý:** với ghi chú gồm ký tự đa byte, cần **tạo chuỗi mà số byte được tính chính xác** thay vì suy đoán từ số ký tự nhìn thấy. Khi viết unit test, tạo dữ liệu từ một hàm generator/UTF-8 encoder, tránh hard-code chuỗi emoji rồi ước lượng.

### 13.2. Cùng schema nhưng khác thời điểm

Máy chủ có thể phân phối version của giới hạn số lượng cho app:

```text
rulesVersion = 7
quantity.max = 200

Client offline có rulesVersion = 6 (quantity.max = 500)
  → Local validate theo version 6 để hướng dẫn
  → Lưu local pending nếu policy cho phép
  → Khi gửi, server xác nhận rule version 7
  → Nếu bị từ chối, trả mã QUANTITY_LIMIT_CHANGED và max=200
  → Client giữ dữ liệu để nhân viên sửa hoặc yêu cầu phê duyệt
```

Không được giả vờ quy tắc đã đồng bộ chỉ vì client có file JSON cấu hình. Nếu cần làm việc offline, phải phân biệt **đủ điều kiện lưu tại thiết bị** và **được máy chủ chấp nhận**.

### 13.3. Client không tự làm nhẹ quy tắc bảo mật

Nếu backend giới hạn số lượng theo vai trò nhân viên, một app cũ có thể hiển thị ngưỡng không chính xác. Server vẫn phải áp quy tắc theo **định danh người dùng, role và trạng thái tại thời điểm ghi**. Client dùng rule cache chỉ để cải thiện UX, không để tự cấp quyền.

## 14. Gửi trùng, cạnh tranh đồng thời và kết quả chưa rõ

### 14.1. Double tap không chỉ là lỗi giao diện

Vô hiệu hóa nút gửi khi `isSubmitting` giúp UX, nhưng vẫn có thể có:

- Hai lần tap đến gần như cùng lúc trước khi state cập nhật.
- Người dùng quay lại màn hình, nhấn gửi lại vì không thấy phản hồi.
- App retry sau timeout.
- Sync engine và thao tác thủ công cùng gửi một outbox operation.
- Hai thiết bị/scene của cùng người dùng gửi cùng giao dịch.

Vì vậy cần **idempotency key** hoặc operation ID được tạo khi bắt đầu một thao tác nghiệp vụ, lưu bền vững nếu cần retry, và server có quy tắc ghi nhận kết quả của operation đó.

### 14.2. Idempotency và optimistic concurrency khác nhau

| Cơ chế | Bảo vệ khỏi | Ví dụ |
| --- | --- | --- |
| Idempotency key / operation ID | **Cùng thao tác được gửi lặp** vì retry/timeout. | Tạo phiếu #42 một lần dù POST bị gửi lại. |
| Version/ETag, `If-Match`, revision | **Hai thao tác khác nhau ghi lên dữ liệu đã đổi.** | Nhân viên A và B cùng sửa số lượng của phiếu. |
| Unique constraint/transaction | **Hai người cùng tạo mã bị trùng** dù check trước đó đều “còn trống”. | Chỉ một transaction được tạo mã `INV-42`. |
| Authorization check | Ghi dữ liệu không thuộc quyền | Kho đã chuyển người quản lý hoặc user logout. |

Không thay thế các cơ chế này bằng việc debounce hay khóa nút. Debounce chỉ giảm request thừa ở client; nó không giải quyết race tại database.

### 14.3. Response validation của snapshot cũ

Giả sử người dùng gửi số lượng **600**; server trả lỗi “Tối đa 500”. Trong lúc request chạy, họ đã sửa ô thành **200**. Nếu UI dán lỗi của snapshot 600 lên field 200 mà không kiểm tra, người dùng bị báo sai.

Giải pháp:

1. Khi submit, gắn `attemptId` và snapshot chuẩn hóa.
2. Khi server trả lỗi, so sánh attempt vẫn là attempt mới nhất.
3. Với field đã thay đổi sau khi gửi, cân nhắc **không gắn lỗi lỗi thời**; vẫn có thể giữ form-level notice “Giá trị đã thay đổi, vui lòng gửi lại”.
4. Không bỏ qua lỗi quyền/bảo mật quan trọng chỉ vì field đã đổi; áp dụng chính sách auth theo trạng thái hiện hành.
5. Khi người dùng submit lần nữa, request mới mang snapshot và operation ID tương ứng.

Nếu lỗi server chứa index phần tử danh sách, phải ánh xạ theo snapshot hoặc stable item ID như đã nêu, tránh gắn nhầm row sau khi người dùng thêm/xóa item.

## 15. Offline-first: validation nào vẫn chạy được?

Ứng dụng di động có thể không có mạng nhiều giờ. Sản phẩm cần xác định **ý nghĩa của nút**:

- **“Lưu nháp trên thiết bị”**: có thể lưu dữ liệu chưa hợp lệ để người dùng tiếp tục, tùy chính sách sản phẩm.
- **“Lưu phiếu trên thiết bị, chờ gửi”**: có thể yêu cầu local validation trước khi ghi vào DB/outbox.
- **“Gửi để được xác nhận”**: chỉ có thể báo kết quả cuối khi server đã chấp nhận.

### 15.1. Trạng thái nghiệp vụ đề xuất

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> LocalInvalid: Local submit validation lỗi
    LocalInvalid --> Editing: Người dùng sửa
    Editing --> SavingLocal: Lưu offline được phép
    SavingLocal --> SaveError: DB / file commit thất bại
    SaveError --> Editing: Thử lại
    SavingLocal --> LocalPending: DB + outbox đã commit
    LocalPending --> Sending: Có cơ hội gửi
    Sending --> ServerAccepted: Server xác nhận
    Sending --> ServerRejected: Server trả lỗi validation / quyền
    Sending --> LocalPending: Timeout / mất mạng, retry an toàn
    ServerRejected --> Editing: Người dùng sửa bản local
    ServerAccepted --> [*]
```

**Lưu ý:** `LocalPending` không có nghĩa server đã kiểm tra. Nếu sản phẩm có thao tác nguy hiểm (ví dụ xuất kho thực tế), phải quyết định liệu có cho phép hoàn tất offline hay chỉ lưu đề nghị pending; **đừng để UI mô tả pending như đã được phê duyệt**.

### 15.2. Ghi DB và outbox nhất quán

Khi offline, use case có thể:

1. Nhận snapshot chuẩn hóa đã qua local validation theo chính sách.
2. Tạo bản ghi với `localId`, `operationId`, `rulesVersion` và trạng thái `PENDING_SERVER_VALIDATION`.
3. Ghi phiếu và outbox operation **cùng transaction** hoặc cơ chế nhất quán tương đương.
4. Chỉ hiện “Đã lưu trên thiết bị · Chờ máy chủ kiểm tra” sau khi ghi thành công.
5. Khi có cơ hội chạy, sync service gửi operation đúng authentication/version.
6. Nếu backend chấp nhận, ghi kết quả và trạng thái acknowledged.
7. Nếu backend từ chối, giữ bản local, lỗi có cấu trúc và khả năng sửa/đối chiếu.

**Không xóa bản nháp khi server trả 422/409** trừ khi quy tắc retention/pháp lý yêu cầu và UX đã xử lý. Người dùng có thể đã nhập hàng chục field/ảnh khi không có mạng. Quyền truy cập vào dữ liệu local vẫn phải tuân thủ tài khoản và chính sách bảo mật.

### 15.3. Offline và thay đổi quyền

Ngay cả khi phiếu có thể lưu offline, không giả định người dùng vẫn có quyền trên server tại thời điểm đồng bộ. Một nhân viên có thể bị thu hồi quyền, kho bị khóa hoặc sản phẩm ngừng bán trong lúc app offline. Cách xử lý là **server reject rõ lý do**, client giữ trạng thái cần xử lý theo chính sách; không tiếp tục retry vô hạn cùng payload mà không cho người dùng sửa hoặc liên hệ quản trị.

### 15.4. Background execution không bảo đảm thời điểm

Android có thể dùng WorkManager để điều phối retry phù hợp; iOS có BGTaskScheduler, background URLSession hoặc cơ chế theo loại công việc. Chúng **không bảo đảm** server validation sẽ diễn ra ngay khi người dùng ra khỏi ứng dụng. Outbox phải bền vững và UI hiển thị pending trung thực.

## 16. Validation ảnh và tài nguyên từ SDK native

Biểu mẫu thường chứa dữ liệu không chỉ là text:

- Ảnh từ camera hoặc thư viện.
- File PDF từ document picker.
- Mã quét từ SDK barcode.
- Vị trí GPS, audio, chữ ký.
- Token xác thực hoặc dữ liệu liên quan tài khoản.

### 16.1. Client nên kiểm gì?

| Kiểm tra | Client làm được | Server phải làm tiếp |
| --- | --- | --- |
| Có file được chọn không | Có, nếu field bắt buộc. | Xác thực file thực sự được gửi. |
| Dung lượng file | Có, theo metadata/file bytes có thể truy cập. | Đo lại payload thực, giới hạn tài nguyên. |
| Loại file | Gợi ý theo extension/MIME/metadata. | Kiểm tra nội dung thực, chính sách an toàn và giải mã phù hợp. |
| Ảnh đọc được không | Có thể thử decode/cảnh báo. | Kiểm tra lại để bảo vệ pipeline xử lý ảnh. |
| Permission camera/Photos | Đọc API quyền OS khi sử dụng. | Backend không tin flag do client tự khai. |
| Chữ ký hoặc mã quét | Kiểm tra có kết quả và định dạng. | Xác minh quyền/quan hệ nghiệp vụ, tránh giả mạo. |

**Extension và MIME của client không đủ tin cậy để bảo mật.** Server cần giới hạn upload, kiểm tra signature/content khi phù hợp, quản lý lưu trữ và ngăn xử lý tệp độc hại theo chính sách.

### 16.2. Không làm mất ảnh đã chọn khi validation thất bại

Với file lớn:

1. Ghi tạm hoặc lưu theo chiến lược phù hợp trong sandbox với quyền riêng tư thích hợp.
2. Khi local commit hoàn tất, gắn metadata và ID file vào phiếu.
3. Nếu server từ chối một field khác, giữ attachment hợp lệ để người dùng sửa biểu mẫu, tránh bắt chụp lại khi không cần.
4. Có quy tắc dọn file orphan/giới hạn dung lượng/retention, đặc biệt sau hủy thao tác.
5. Khi trả về UI, truyền **ID/URL trong app** chứ không giữ bitmap khổng lồ duy nhất trong ViewModel hay SavedStateHandle.

### 16.3. Vòng đời và quyền không phải validation form

Khi iOS scene inactive hoặc Android Activity vào nền, camera SDK có thể bị ngắt; quyền có thể bị người dùng thay đổi trong Settings. Khi quay lại, phải kiểm tra session và authorization. Không đơn giản coi `hasPhoto=true` là bảo đảm file đã được lưu: cần kiểm tra commit thực tế ở storage.

## 17. Accessibility, localization và thông báo lỗi

### 17.1. Ba yêu cầu với mọi lỗi

Một thông báo validation tốt phải:

1. **Chỉ đúng vị trí:** trường nào, mục nào trong danh sách, hoặc lỗi thuộc toàn form.
2. **Giải thích lý do:** ví dụ “Số lượng phải từ 1 đến 500”, không chỉ dấu chấm than.
3. **Cho cách sửa:** focus/scroll tới trường, hành động thử lại, cập nhật dữ liệu hoặc đăng nhập lại khi cần.

Không thể chỉ đổi màu viền đỏ/green. Người dùng không phân biệt màu, bật high contrast hoặc dùng VoiceOver/TalkBack cần cùng thông tin.

### 17.2. Thông báo theo nhiều ngôn ngữ

**Đừng lưu câu thông báo đã dịch như mã lỗi nghiệp vụ**. Giữ `QUANTITY_OUT_OF_RANGE` và tham số `min=1, max=500`, sau đó chọn chuỗi theo locale:

```text
code: QUANTITY_OUT_OF_RANGE
params: { min: 1, max: 500 }

vi: "Nhập số lượng từ 1 đến 500."
en: "Enter a quantity from 1 to 500."
```

Tham số phải được validate/giới hạn để tránh đưa dữ liệu bất thường trực tiếp vào UI. Với pluralization, ngày giờ, số thập phân, tiền tệ và thứ tự từ, dùng các API bản địa hóa Android/iOS thay vì nối chuỗi thủ công.

### 17.3. Trợ năng và focus

**Android:** TextField/OutlinedTextField hỗ trợ nhãn và semantic; bổ sung chỉ dẫn lỗi trong supporting text, semantics khi cần. Sau submit lỗi, đưa focus tới trường đầu tiên có lỗi qua cơ chế focus/scroll phù hợp, không chặn người dùng sửa các trường khác.

**iOS:** SwiftUI `@FocusState`, `ScrollViewReader`, accessibility labels/hints/announcements có thể dùng có chủ đích. Không để VoiceOver đọc lỗi hàng chục lần trong khi nhập; tóm tắt sau submit hoặc khi trường thực sự cần chú ý.

Khi lỗi xuất hiện, layout có thể tăng chiều cao. Cần đảm bảo nút Gửi không bị bàn phím che: Compose xử lý `imePadding()/WindowInsets`, SwiftUI dùng layout cuộn và `safeAreaInset` khi phù hợp, UIKit dùng safe area/keyboard layout guide. Validation chỉ hữu ích nếu người dùng **nhìn thấy và thao tác được**.

### 17.4. Không ép sửa dữ liệu khi đang gõ tiếng Việt

Bộ gõ tiếng Việt và IME có **composing text**. Tự động upper-case/trim/format vào state sau từng ký tự có thể làm con trỏ nhảy hoặc mất đoạn đang composition. Tốt hơn:

- Giữ raw input khi người dùng đang nhập.
- Cho phép preview/hint của giá trị chuẩn hóa nếu cần.
- Chuẩn hóa khi blur/submit hoặc theo cơ chế input transformations tương thích IME.
- Không cấm ghi chú tiếng Việt vì regex dành cho mã ASCII.

## 18. Kiểm thử validation theo ba lớp

### 18.1. Unit test cho pure validation

Kiểm thử bộ rule Kotlin/Swift không cần UI hoặc mạng:

- Rỗng/null và chuỗi chỉ có whitespace.
- Ký tự sai, chữ thường, dấu gạch dưới, Unicode và emoji trong mã ASCII.
- Số lượng biên 1/500; 0/501; số âm, số thập phân, chuỗi tràn `Int`.
- Ghi chú tiếng Việt và emoji với byte length đúng 500/501.
- Các quy tắc liên trường: loại phiếu cần ảnh, kho bắt buộc, điều kiện ẩn/hiện.
- Normalize trước validate/gửi: bảo đảm cùng input cho cùng kết quả.

**Không chỉ kiểm thử “happy path”.** Tạo bảng test vectors giống nhau trên client Android, iOS và server; so kết quả bằng mã lỗi thay vì thông báo đã dịch.

### 18.2. Unit test cho presentation state

1. Mở form chưa focus: không hiển thị hàng loạt required error trước khi người dùng tương tác.
2. Rời một field có dữ liệu sai: hiện đúng lỗi của field.
3. Sửa field: lỗi cũ được tính lại/ẩn theo chính sách.
4. Submit khi nhiều field sai: không gọi repository; hiện lỗi và focus đúng.
5. Submit đúng local: tạo **một snapshot chuẩn hóa**, gọi use case đúng một lần tại UI.
6. Nhấn Gửi hai lần: UI không gọi trùng không cần thiết; backend vẫn có idempotency.
7. Server trả lỗi cho snapshot cũ sau khi người dùng sửa: không dán lỗi lỗi thời sai field.
8. Backend trả mã lỗi không nhận diện: có fallback an toàn, không crash.
9. Task bị hủy/timeout: loading kết thúc theo state owner, dữ liệu nhập không bị xóa.

### 18.3. API contract/integration test

| Tình huống | Kết quả cần chứng minh |
| --- | --- |
| Client sửa JSON trực tiếp, bỏ field required | Server từ chối theo schema/validation. |
| Hai request đồng thời cùng tạo mã | Unique constraint/transaction bảo vệ tính duy nhất. |
| User A sửa phiếu của user B | Server từ chối vì quyền, không chỉ dựa vào UI ẩn nút. |
| Phiếu bị sửa sau khi client đọc version | Server trả conflict/precondition phù hợp. |
| Submit bị timeout sau khi server đã xử lý | Retry cùng operation ID không tạo thêm bản ghi. |
| Backend đổi giới hạn quantity 500 → 200 | Client cũ nhận lỗi có mã/params, không mất draft. |
| API trả field name lạ | UI hiện fallback và giữ nội dung nhập. |
| File giả extension hợp lệ nhưng nội dung sai | Server không tin extension/MIME từ client. |
| Quá giới hạn request/file | Server kiểm soát resource và phản hồi an toàn. |

### 18.4. UI và thiết bị thật

| Kịch bản | Android | iOS | Tiêu chí đạt |
| --- | --- | --- | --- |
| Gõ từng ký tự rồi blur | Compose TextField + keyboard. | SwiftUI TextField + @FocusState. | Lỗi xuất hiện đúng thời điểm, không nhảy con trỏ. |
| Dán chuỗi dài, emoji/tiếng Việt | IME và clipboard. | Bàn phím/clipboard iOS. | Không crash, đếm byte đúng, không chặn ghi chú hợp lệ. |
| Chữ rất lớn | Font scale/TalkBack. | Dynamic Type/VoiceOver. | Lỗi, nhãn, CTA có thể đọc và thao tác. |
| Nút Gửi khi keyboard mở | Edge-to-edge/IME insets. | Safe area/keyboard avoidance. | Không bị che; focus lỗi đúng. |
| Quay lại từ Settings đổi quyền camera | Android permission APIs. | AVFoundation/Photos permission APIs. | Không tin cached flag. |
| Offline rồi mở lại app | DB/outbox/WorkManager. | DB/outbox/background policy. | Dữ liệu local còn, chưa báo server accepted. |
| Đổi tài khoản khi form còn nháp | Auth/repository scope. | Auth/scene scope. | Không gửi/lộ dữ liệu của tài khoản trước. |
| Debug và Release | Thiết bị thật, signing/target. | Thiết bị thật/TestFlight. | Rule, mã lỗi, native SDK và hành vi retry nhất quán. |

## 19. Tình huống thực hành: kiểm kê khi mạng chập chờn

### 19.1. Bối cảnh

Nhóm phát triển một ứng dụng kiểm kê Android (Compose) và iOS (SwiftUI), dùng camera native để chụp sản phẩm. Trong một phiên làm việc:

1. Nhân viên nhập mã `" ab-42 "`, số lượng `"450"`, ghi chú 100 byte UTF-8 và chọn kho K1.
2. Client normalize mã thành `"AB-42"`, kiểm local pass theo phiên bản quy tắc tối đa 500.
3. Thiết bị offline; nhân viên bấm “Lưu trên thiết bị”, DB ghi phiếu và outbox.
4. Trong lúc offline, backend đổi giới hạn của kho K1 xuống **200** và kho K1 bị khóa với vai trò người dùng hiện tại.
5. Khi mạng trở lại, sync engine gửi phiếu. Server từ chối vì **kho không còn được phép** và **số lượng vượt giới hạn mới**.
6. Người dùng mở lại phiếu từ thông báo “Cần xử lý” và chọn kho hợp lệ khác, giảm số lượng theo quy định mới.

### 19.2. Phân tích ba lớp

| Lớp | Tại thời điểm thao tác | Cách hành xử đúng |
| --- | --- | --- |
| Inline | Kiểm định dạng mã/số lượng 1–500 theo rule cache. | Gợi ý sớm, nhưng không hứa server chấp nhận. |
| Submit tại thiết bị | Validate toàn bộ snapshot và ghi DB/outbox. | Báo **“Đã lưu trên thiết bị · Chờ máy chủ kiểm tra”** sau local commit. |
| Server | Kiểm tra rule mới + quyền kho + phiên bản tại thời điểm ghi. | Trả lỗi có mã, không tạo phiếu chính thức khi không hợp lệ. |
| Client nhận từ chối | Outbox chuyển trạng thái cần sửa. | Giữ draft/ảnh, map lỗi kho và số lượng, không retry vô hạn. |
| Submit sau sửa | Snapshot/operation mới hoặc revision phù hợp. | Validate lại, gửi theo hợp đồng idempotency/version hiện hành. |

### 19.3. Hai lỗi dễ bị nhầm

**Lỗi A:** App hiển thị “Đã đồng bộ” ngay sau khi ghi local. Người dùng nghĩ server đã chấp thuận dù kho không còn quyền. Đây là lỗi **phân biệt trạng thái**, không phải chỉ lỗi thông báo.

**Lỗi B:** Backend trả về hai lỗi, nhưng UI xóa ảnh và ghi chú cùng toàn bộ phiếu. Người dùng mất công nhập/chụp lại. Đây là lỗi **thiết kế xử lý rejection**, không phải lý do bắt backend “bỏ qua validation”.

Hướng sửa phải bảo đảm:

- Repository giữ data và trạng thái `NEEDS_CORRECTION`.
- UI áp lỗi của **operation/revision phù hợp** lên field cần sửa.
- Khi người dùng đổi kho, kiểm tra lại những quy tắc phụ thuộc kho.
- Server vẫn thực thi quyền và giới hạn theo thời điểm nhận thao tác.
- Chỉ hiển thị server accepted khi có xác nhận thành công.

### 19.4. Tiêu chí nghiệm thu

| Mã | Điều kiện | Bằng chứng |
| --- | --- | --- |
| VA-01 | Normalize mã theo đặc tả chung. | Test `" ab-42 " → "AB-42"` khớp Android/iOS/backend. |
| VA-02 | Submit local không gửi form sai định dạng. | Unit test local validation và UI error. |
| VA-03 | DB/outbox được commit đồng thời. | Test lỗi ghi xen kẽ, process termination. |
| VA-04 | Offline pending không bị báo accepted. | UI test trên thiết bị không mạng. |
| VA-05 | Server kiểm quyền và giới hạn mới. | Contract test kho bị khóa, limit 200. |
| VA-06 | Rejection không làm mất nháp/ảnh. | Test sau sync rejection và app restart. |
| VA-07 | Không retry vô hạn lỗi cần sửa. | Đo số request và state NEEDS_CORRECTION. |
| VA-08 | Không tạo phiếu trùng khi mạng timeout. | Retry cùng operation ID, kiểm số bản ghi backend. |
| VA-09 | Error UX tiếp cận được. | Test VoiceOver/TalkBack, font lớn, focus lỗi đầu tiên. |
| VA-10 | Bản phát hành thực tế hoạt động. | Test Android/iOS Release trên thiết bị có camera. |

## 20. Bài tập tự thực hành

**Đề bài:** một ứng dụng ghi nhận đơn hàng trên Android/iOS có các trường: mã đơn, số lượng, ghi chú, kho và ảnh xác nhận. Nhân viên có thể lưu nháp khi offline; khi gửi, backend xác minh quyền kho, giới hạn số lượng và mã đơn duy nhất.

Quy tắc minh họa:

- Mã đơn sau trim và uppercase ASCII gồm **3–16 ký tự A–Z, 0–9 hoặc -**.
- Số lượng là số nguyên không có dấu phân cách trong khoảng **1–500**.
- Ghi chú có tối đa **500 byte UTF-8**.
- Kho là bắt buộc; ảnh chỉ bắt buộc khi loại phiếu là “Hoàn hàng”.
- Backend có thể giảm giới hạn theo kho, thay đổi quyền và từ chối mã trùng.

### 20.1. Yêu cầu

1. Phân loại tất cả quy tắc thành **local/inline, submit-time, server-only và rule có thể thay đổi**. Giải thích vì sao server vẫn kiểm lại những quy tắc client đã làm.
2. Viết pure validator Kotlin và Swift trả mã lỗi theo field; xây bảng test vectors bao gồm `" ab-42 "`, số lượng 0/1/500/501, số cực lớn, Unicode và ghi chú tiếng Việt.
3. Thiết kế state `dirty/touched/submitted/validating/serverIssues`; nêu lúc hiện mỗi lỗi và cách xóa lỗi cũ sau khi nhập lại.
4. Vẽ luồng Compose và SwiftUI: sửa field → validate → nhấn Gửi → focus lỗi → gửi snapshot → nhận server result.
5. Mô tả debounce/cancellation/generation cho API kiểm tra tính duy nhất của mã đơn; giải thích vì sao API này không thể giữ mã khỏi người dùng khác.
6. Đề xuất error contract JSON có field code, form code, params và operation ID. Nêu cách xử lý code lạ/field lạ trên app cũ.
7. Viết chiến lược offline cho thao tác **Lưu nháp** và **Gửi để server xác nhận**, gồm transaction DB/outbox, trạng thái pending, rejection có thể sửa và idempotency.
8. Đề xuất ít nhất mười ca kiểm thử gồm quyền bị thu hồi, thay đổi rule khi offline, hai thiết bị cùng submit, mất phản hồi backend, lỗi ảnh, VoiceOver/TalkBack và build Release.

### 20.2. Gợi ý tự đối chiếu

- **Inline:** định dạng/giới hạn local để hỗ trợ; đừng hiện tất cả lỗi required khi người dùng mới mở màn hình.
- **Submit:** validate toàn snapshot dù một số field chưa từng focus; khi lỗi, không gửi API và phải cho sửa.
- **Server:** kiểm quyền, unique constraint và rule mới tại thời điểm ghi; check trước trên client không loại bỏ race.
- **Normalization:** phải dùng cùng quy tắc trước validate/gửi/lưu; Kotlin/Swift/DB khác cách đếm Unicode nên chọn thước đo rõ ràng.
- **Async:** hủy kiểm tra cũ, không gắn kết quả của mã A lên mã B; UI không được đánh dấu “Đã có thể tạo” là kết luận cuối.
- **Offline:** ghi local thành công mới báo “Đã lưu trên thiết bị”; nếu server chưa xác nhận thì vẫn pending.
- **Lỗi server:** giữ form/ảnh và gắn lỗi đúng revision; lỗi quyền/phiếu khóa cần thông báo mức form hoặc quyền thay vì vòng retry vô hạn.
- **Idempotency:** chống gửi lặp, còn revision/version xử lý thay đổi đồng thời; chúng không thay nhau.

## 21. Checklist validation trước khi phát hành

- [ ] Đã có hợp đồng rõ giữa inline, submit-time và server-authoritative validation.
- [ ] Mỗi field có quy tắc định dạng, chuẩn hóa và mã lỗi ổn định, kiểm thử trên Android/iOS/backend.
- [ ] Không để client validation thay thế quyền truy cập, unique constraint hoặc kiểm tra nghiệp vụ tại server.
- [ ] Có định nghĩa chính xác về độ dài (UTF-8 byte, Unicode, ký tự hiển thị), số và timezone.
- [ ] Không tự ý thay đổi mật khẩu/chữ ký/ghi chú khi normalize; xử lý IME tiếng Việt an toàn.
- [ ] Trạng thái touched/dirty/submitted được dùng hợp lý; không cảnh báo dồn dập trước khi người dùng nhập.
- [ ] Khi submit, chụp snapshot chuẩn hóa và validate toàn bộ, kể cả field chưa được focus.
- [ ] Lỗi hiển thị cạnh trường hoặc cấp form, có nhãn và đường sửa; focus/scroll có thể sử dụng với keyboard và screen reader.
- [ ] Validation bất đồng bộ có debounce, cancellation và bảo vệ stale response.
- [ ] Nút Gửi hạn chế thao tác lặp, nhưng backend vẫn có idempotency/transaction/version check.
- [ ] API trả mã lỗi/params có cấu trúc; client có fallback cho code chưa biết và không phơi lộ thông tin nhạy cảm.
- [ ] Client cũ xử lý được việc server thay rule; không giả định cached policy luôn hiện hành.
- [ ] Lưu nháp, lưu local pending và accepted-by-server được phân biệt bằng trạng thái UX rõ ràng.
- [ ] DB/outbox/file được ghi nhất quán; rejection không tự xóa dữ liệu người dùng nếu không có chính sách.
- [ ] Tác vụ nền không được hứa chạy đúng giờ; retry lỗi cần sửa có lối xử lý thay vì vòng lặp.
- [ ] Ảnh/SDK native được kiểm tra quyền, kích thước, content type và dữ liệu thực ở cả client và server phù hợp.
- [ ] Có unit test, API contract test, UI test, thử offline/process death và test trên thiết bị thật.
- [ ] Bản Release có logging an toàn theo request/operation ID, không lưu token, PII hoặc payload nhạy cảm.

**Ghi nhớ:** validation **tại chỗ** giúp người dùng sửa sai càng sớm càng tốt; validation **khi gửi** bảo đảm một snapshot biểu mẫu đi qua mọi quy tắc local trước khi tạo tác động; validation **phía máy chủ** bảo vệ tính đúng, quyền hạn và dữ liệu tại thời điểm thực thi. Trong ứng dụng Android/iOS có thể mất mạng, hãy kết hợp ba lớp với thông báo lỗi tiếp cận được, mã lỗi ổn định, transaction/outbox và retry an toàn. Chỉ khi server xác nhận mới nên gọi một phiếu là **đã được chấp nhận**, còn dữ liệu mới lưu trên thiết bị cần được mô tả trung thực là **đang chờ đối chiếu**.
