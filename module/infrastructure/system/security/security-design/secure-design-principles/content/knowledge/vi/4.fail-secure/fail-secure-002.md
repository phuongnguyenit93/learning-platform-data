# Trạng thái an toàn khi có lỗi

> **Chương:** Fail secure  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Phạm vi:** Thiết kế để hệ thống giữ được các thuộc tính bảo mật khi thành phần, kết nối hoặc bước kiểm tra gặp lỗi. Bài học vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xác định ranh giới tin cậy và đánh giá quyết định kiến trúc **trước khi triển khai**.

## 1. “Trạng thái an toàn” là gì?

Khi một hệ thống gặp lỗi, không chỉ có hai kết quả “chạy được” và “không chạy được”. Hệ thống còn có thể tiếp tục hoạt động theo một cách **trái với chính sách bảo mật**: cấp quyền cho người chưa được xác minh, công bố dữ liệu chưa kiểm tra, ghi nhận giao dịch chưa hoàn tất hoặc sử dụng quyền đã bị thu hồi. Những lỗi này đặc biệt nguy hiểm vì chúng có thể xuất hiện khi dịch vụ đang chịu tải cao, phụ thuộc bị gián đoạn hoặc dữ liệu chuyển qua nhiều thành phần.

Nguyên tắc **fail securely** (xử lý lỗi theo hướng an toàn) đòi hỏi: khi không thể hoàn thành một thao tác đúng cách, hệ thống phải chuyển sang hoặc duy trì **trạng thái có thể xác định và vẫn giữ các bất biến bảo mật**. Nó không có nghĩa tất cả lỗi đều phải tắt toàn bộ hệ thống. Trạng thái an toàn phụ thuộc vào **tài sản cần bảo vệ, tác nhân, thao tác và hậu quả**.

Ví dụ:

- Không xác định được người gọi có quyền xem hồ sơ hay không → **không trả nội dung hồ sơ**; cung cấp lỗi phù hợp và cho phép thử lại khi phụ thuộc phục hồi.
- Một tệp tải lên chưa hoàn tất kiểm tra an toàn → **tiếp tục cách ly tệp**, chưa phát hành cho người dùng khác.
- Giao dịch thay đổi quyền bị lỗi sau khi một vài bước đã chạy → **không báo thành công**; cần cơ chế bảo đảm trạng thái nhất quán hoặc chuyển sang trạng thái chờ đối soát.
- Hệ thống gợi ý nội dung gặp lỗi → có thể bỏ phần gợi ý và vẫn hiển thị chức năng cốt lõi nếu hành động đó không làm lộ dữ liệu.

Điều cốt lõi là **không để lỗi làm xuất hiện quyền hoặc khả năng truy cập mới mà bình thường không được phép**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa trạng thái an toàn cho một chức năng dựa trên tài sản, quy tắc và ranh giới tin cậy.
2. Phân biệt `allow`, `deny`, `unknown` và `error` trong quyết định ủy quyền.
3. Thiết kế chuyển trạng thái khi timeout, cấu hình thiếu, dữ liệu không hợp lệ, lỗi phụ thuộc và thao tác dở dang.
4. Áp dụng các cơ chế như mặc định từ chối, cách ly, timeout, giới hạn retry, giao dịch nguyên tử, idempotency và quan sát lỗi đúng vị trí.
5. Đưa ra tiêu chí kiểm chứng để phát hiện các đường đi “lỗi nhưng vẫn cho phép” trước khi triển khai.

## 2. Trạng thái an toàn phải gắn với bất biến bảo mật

Một **bất biến bảo mật** là điều hệ thống luôn phải giữ đúng trên mọi đường đi hợp lệ, kể cả khi gặp lỗi. Không có danh sách bất biến áp dụng giống nhau cho mọi hệ thống: cần xác định từ nghiệp vụ, chính sách và mô hình đe dọa.

| Tài sản hoặc chức năng | Bất biến phải giữ | Trạng thái phù hợp khi không thể kiểm chứng |
|---|---|---|
| Hồ sơ người dùng riêng tư | Chỉ người có quyền trên **hồ sơ cụ thể** được đọc | Từ chối đọc; không trả nội dung, kể cả bản cache không đủ điều kiện |
| Tệp đang chờ kiểm tra | Tệp chưa đạt điều kiện không được công khai | Giữ ở vùng cách ly và trạng thái chưa phát hành |
| Thay đổi quyền quản trị | Chỉ thao tác được cấp phép và ghi nhận nhất quán mới có hiệu lực | Chặn hoặc treo yêu cầu để xử lý, không âm thầm coi là thành công |
| Xử lý thanh toán | Không ghi nhận “đã thu tiền” khi không có kết quả đáng tin cậy | Trạng thái `PENDING/UNKNOWN`, đối soát trước khi quyết định |
| Khóa giải mã dữ liệu nhạy cảm | Không cấp quyền giải mã nếu thiếu bằng chứng truy cập hợp lệ | Từ chối thao tác giải mã, ghi nhận sự cố và phục hồi phụ thuộc |
| Nội dung công khai | Nội dung được thiết kế công khai vẫn có thể phục vụ từ bản lưu hợp lệ | Có thể dùng bản lưu đã được chấp thuận nếu không mang dữ liệu riêng tư |

Với một thao tác bảo vệ bí mật, trạng thái an toàn thường là **không tiết lộ**. Với thao tác thay đổi dữ liệu, trạng thái an toàn thường còn yêu cầu **không tạo ra kết quả nửa vời hoặc không xác định**. Với hệ thống có tác động vật lý, thiết kế còn phải cân nhắc an toàn con người: cơ chế cửa thoát hiểm chẳng hạn có thể cần mở khi mất điện để bảo đảm sơ tán. Do đó, đừng biến “fail secure” thành quy tắc máy móc “mọi lỗi đều khóa hết”.

### 2.1. Phân biệt fail secure, fail closed, fail open và fail safe

| Thuật ngữ | Ý nghĩa trong quyết định kiến trúc | Lưu ý |
|---|---|---|
| **Fail secure** | Giữ các mục tiêu bảo mật đã định khi một phần hệ thống thất bại | Là mục tiêu tổng thể, phụ thuộc chức năng và rủi ro |
| **Fail closed** | Khi không xác minh được điều kiện cho phép, không cho thực hiện thao tác | Thường thích hợp cho truy cập dữ liệu và thao tác nhạy cảm |
| **Fail open** | Khi kiểm soát lỗi, cho thao tác tiếp tục | Có thể tạo lỗ hổng nếu áp dụng cho kiểm tra quyền hoặc xác thực |
| **Fail safe** | Khi lỗi, ưu tiên trạng thái giảm nguy cơ gây hại cho người hoặc tài sản vật lý | Trong một số ngữ cảnh, có thể dẫn đến hành vi khác với fail closed |

Một hệ thống có thể đồng thời cần **fail closed** đối với quyền đọc hồ sơ và **tiếp tục phục vụ** trang trạng thái công khai. Quyết định được đưa ra theo từng luồng, từng tài sản; tránh áp dụng chính sách chung “khi có lỗi thì trả `200 OK`” hoặc “khi có lỗi thì dừng toàn bộ”.

## 3. Phân loại lỗi để chọn trạng thái đích

Thiết kế cần xét lỗi ở mọi nơi một kết quả kiểm tra hoặc thay đổi trạng thái có thể không đáng tin. Bảng dưới là các tình huống tiêu biểu:

| Nhóm lỗi | Ví dụ | Nguy cơ khi xử lý sai | Phản ứng kiến trúc cần xem xét |
|---|---|---|---|
| **Không có thông tin** | Thiếu chính sách, tenant, chủ sở hữu hoặc cấu hình bắt buộc | Dùng giá trị mặc định quá rộng, lẫn dữ liệu | Từ chối thao tác nhạy cảm; báo lỗi cấu hình rõ ràng |
| **Kết quả không xác định** | Dịch vụ phân quyền timeout hoặc trả dữ liệu thiếu | Biến `unknown` thành `allow` | Chặn hành động cần được cấp quyền; có timeout và cảnh báo |
| **Dữ liệu không hợp lệ** | Token sai chữ ký, payload sai schema, tệp vượt giới hạn | Bỏ qua kiểm tra hoặc diễn giải dữ liệu không tin cậy | Từ chối sớm, không chuyển dữ liệu sang vùng tin cậy |
| **Lỗi phụ thuộc** | KMS, kho dữ liệu, hàng đợi hoặc dịch vụ kiểm tra nội dung không sẵn sàng | Truy cập khi chưa xác minh; mất bằng chứng; phát hành quá sớm | Trạng thái chờ/cách ly/từ chối tùy bất biến |
| **Thao tác chỉ hoàn tất một phần** | Đã ghi tệp nhưng chưa cập nhật metadata; đã gửi lệnh nhưng chưa biết kết quả | Báo thành công sai, dữ liệu rơi vào trạng thái công khai | Giao dịch nguyên tử hoặc trạng thái trung gian có thể đối soát |
| **Quá tải hoặc bị lạm dụng** | Hàng đợi đầy, nhiều yêu cầu sai, tài nguyên cạn | Bỏ kiểm tra để “giữ hiệu năng” | Giới hạn tài nguyên, trả lỗi có kiểm soát, giữ đường bảo vệ bắt buộc |
| **Lỗi triển khai hoặc vận hành** | Chính sách bị xóa, phiên bản schema lệch, đồng hồ sai lệch | Áp dụng điều kiện cũ hoặc chấp nhận bằng chứng hết hạn | Từ chối khi không đủ căn cứ; cảnh báo và phục hồi cấu hình |

Điểm chung: một **kết quả kiểm tra thành công** là bằng chứng để cho phép. Sự vắng mặt của kết quả không phải bằng chứng. Ví dụ, `null`, timeout, exception hoặc phản hồi không đúng định dạng của policy service không thể tự được diễn giải thành `allow`.

## 4. Thiết kế quyết định phân quyền: bốn trạng thái khác nhau

Xét một API đọc dữ liệu dự án. Người gọi phải được xác thực và được phép đọc đúng dự án yêu cầu. Policy service có thể trả về:

- `ALLOW`: Có đủ bằng chứng cấp quyền trong ngữ cảnh hiện tại.
- `DENY`: Chính sách đánh giá rõ ràng là không có quyền.
- `UNKNOWN`: Không đủ thông tin để ra quyết định (ví dụ thiếu thuộc tính chủ thể hoặc tài nguyên).
- `ERROR`: Không thể thực hiện kiểm tra (timeout, không kết nối được, dữ liệu phản hồi không hợp lệ).

Chỉ trạng thái **`ALLOW` hợp lệ** mới cho phép thực hiện thao tác; ba trạng thái còn lại đều **không cung cấp tài nguyên**. Tuy nhiên, API có thể cần phân biệt mã lỗi và tín hiệu vận hành để không khiến người dùng nhầm một lỗi hệ thống với việc bị từ chối quyền.

```mermaid
flowchart TD
    A["Yêu cầu đọc tài liệu"] --> B["Xác thực người gọi"]
    B -->|Thất bại| C["Từ chối / không trả tài liệu"]
    B -->|Thành công| D["Kiểm tra quyền theo người + tài liệu + hành động"]
    D -->|ALLOW hợp lệ| E["Đọc và trả tài liệu được phép"]
    D -->|DENY| F["Từ chối truy cập"]
    D -->|UNKNOWN| G["Không trả tài liệu; ghi nhận thiếu điều kiện"]
    D -->|ERROR / timeout| H["Không trả tài liệu; báo lỗi và phát cảnh báo"]
```

Ví dụ mã giả tại **ranh giới ủy quyền**:

```text
function readDocument(request):
    identity = verifyIdentity(request.credentials)
    if identity is not VERIFIED:
        return rejectWithoutData()

    document = lookupDocumentMetadata(request.documentId)
    if document is MISSING or UNKNOWN:
        return rejectWithoutData()

    decision = authorize(
        subject=identity,
        action="document.read",
        resource=document,
        context={ tenant: request.tenant }
    )

    if decision != ALLOW:
        recordDecisionOutcome(decision)  # không ghi bí mật/token
        return rejectWithoutData()

    return retrieveProtectedDocument(document)
```

Đây là mã giả thể hiện **quy tắc thiết kế**, không thay thế việc kiểm tra quyền ở tầng truy cập dữ liệu hoặc bảo vệ khỏi race condition. Nếu chủ thể, quyền hoặc tài nguyên có thể thay đổi giữa lúc kiểm tra và lúc sử dụng (TOCTOU), phải có cơ chế đảm bảo kết quả kiểm tra còn hiệu lực tại thời điểm thao tác: ví dụ giao dịch/điều kiện phiên bản thích hợp, kiểm tra quyền gắn với truy vấn, hoặc token quyền có phạm vi và hạn dùng phù hợp.

Không trả nội dung là bất biến; việc dùng `401`, `403`, `404` hay `503` phụ thuộc giao thức, chính sách tiết lộ thông tin và nguyên nhân lỗi. Đừng để thông báo lỗi tiết lộ dự án, tài khoản hoặc tài liệu tồn tại mà người gọi chưa có quyền biết.

## 5. Ví dụ xuyên suốt: trạng thái an toàn của tệp tải lên

Giả sử một ứng dụng cho phép tải tệp lên, quét/kiểm tra nội dung trước khi chia sẻ cho người khác. Tệp ban đầu không đáng tin. Việc ghi tệp vào kho không đồng nghĩa tệp đủ điều kiện được tải xuống.

### 5.1. Mô hình trạng thái

```mermaid
stateDiagram-v2
    [*] --> PENDING: Người dùng tạo yêu cầu tải lên
    PENDING --> QUARANTINED: Ghi nhận tệp thành công
    PENDING --> FAILED: Tải lên thiếu / không hợp lệ
    QUARANTINED --> SCANNING: Worker được phép nhận tác vụ
    SCANNING --> APPROVED: Kiểm tra đạt + ghi nhận quyết định hợp lệ
    SCANNING --> REJECTED: Kiểm tra không đạt
    SCANNING --> QUARANTINED: Timeout / cần thử lại
    SCANNING --> FAILED: Lỗi không thể tự phục hồi
    FAILED --> QUARANTINED: Khắc phục + tái kiểm tra được phê duyệt
    APPROVED --> REVOKED: Thu hồi quyền phát hành
    APPROVED --> [*]: Hủy đúng thẩm quyền
    REJECTED --> [*]: Xóa theo chính sách
    REVOKED --> [*]: Xóa theo chính sách
```

Điều kiện bắt buộc:

```text
canDownload(file, principal) =
    file.status == APPROVED
    AND verifyCurrentAccess(principal, file) == ALLOW
    AND file.storageLocation is a permitted release location
```

Hệ thống phải giữ tệp ở khu vực không thể tải qua đường công khai khi trạng thái là `PENDING`, `QUARANTINED`, `SCANNING`, `FAILED`, `REJECTED` hoặc `REVOKED`. Nếu quá trình quét lỗi, việc để nguyên `SCANNING` không thời hạn cũng không tốt: cần timeout, kiểm soát số lần thử lại và cơ chế phát hiện tác vụ mắc kẹt, nhưng **không tự động nâng trạng thái sang `APPROVED`**.

Lưu ý: sơ đồ mô tả một chính sách ví dụ, không định nghĩa rằng mọi loại tệp cần cùng một bước quét hay mọi kết quả quét đều bảo đảm vô hại tuyệt đối. Hệ thống thực tế phải cân nhắc loại tệp, công dụng, xử lý nội dung sau tải và các biện pháp bổ sung.

### 5.2. Ranh giới tin cậy và quyền của các thành phần

| Thành phần / ranh giới | Quyền tối thiểu | Điều phải giữ khi lỗi |
|---|---|---|
| Trình duyệt → Upload API | Yêu cầu tạo tệp trong phạm vi tài khoản được phép | Payload lỗi không được tạo tài nguyên công khai hoặc quyền mới |
| Upload API → kho cách ly | Chỉ ghi dữ liệu vào khu vực chờ xử lý và metadata tương ứng | Tệp ghi dở không xuất hiện trong kho phát hành |
| Worker → kho cách ly | Đọc tệp cần quét, dùng tài nguyên giới hạn | Lỗi phân tích không được phát hành tệp hoặc mở rộng quyền worker |
| Worker → trạng thái phê duyệt | Chỉ thành phần tin cậy được đánh dấu trạng thái sau điều kiện kiểm tra | Kết quả `ERROR/UNKNOWN` không thể chuyển `APPROVED` |
| Download API → kho phát hành | Đọc khi có quyền trên đúng tệp và trạng thái hợp lệ | Timeout khi kiểm tra quyền không trả nội dung |

Phòng vệ chiều sâu thể hiện ở việc **trạng thái phê duyệt**, **quyền tải của người dùng**, **quyền truy cập kho** và **đường dẫn phát hành** cùng được kiểm soát. Dù một điểm logic kiểm tra sai, một tài khoản worker vẫn không nên có quyền thay đổi tất cả tài nguyên hoặc mở quyền truy cập công khai cho toàn bộ kho.

### 5.3. Xử lý thao tác không hoàn tất nguyên tử

Một lỗi khó phát hiện: worker cập nhật `status=APPROVED`, rồi lỗi trước khi chuyển tệp từ kho cách ly sang vị trí phát hành; hoặc chuyển tệp trước rồi không cập nhật trạng thái. Khi dữ liệu và metadata ở các kho khác nhau, không nên giả định hai thao tác là một giao dịch nguyên tử.

Có thể thiết kế theo hướng:

1. **Xác định một nguồn trạng thái có thẩm quyền**; cổng tải chỉ tin điều kiện phát hành đã được cam kết, không suy đoán qua việc tệp “có tồn tại”.
2. **Giữ đường lưu trữ cách ly không thể truy cập trực tiếp**; việc copy/move tệp không tự cấp quyền tải.
3. **Dùng trạng thái trung gian `READY_TO_PUBLISH` khi cần**, xác minh tệp đã sẵn sàng rồi mới cam kết `APPROVED` theo cơ chế nhất quán phù hợp.
4. **Thiết kế thao tác có thể thử lại an toàn (idempotent)**, dùng mã tác vụ và điều kiện chuyển trạng thái; không để một tác vụ cũ ghi đè kết quả mới.
5. **Đối soát khi có kết quả không chắc chắn**, phục hồi hoặc dọn trạng thái dang dở. Không tự diễn giải “đã gửi lệnh” là “đã hoàn tất”.

Một cách biểu diễn điều kiện chuyển trạng thái:

```text
Approve(fileId, scanResult, expectedVersion):
    require(scanResult == VERIFIED_CLEAN)
    require(file.status == SCANNING)
    require(file.version == expectedVersion)
    require(file.storageReady == true)
    commitStatusTransition(APPROVED, expectedVersion)

If any requirement cannot be confirmed:
    do not publish
    record retry/reconciliation task
```

Đoạn này mang tính khái niệm: `VERIFIED_CLEAN` có nghĩa “đã đạt chính sách kiểm tra áp dụng”, không phải cam kết không tồn tại mã độc. Cơ chế cơ sở dữ liệu, hàng đợi hoặc object storage cần được chọn ở bước triển khai để bảo đảm chuyển trạng thái chỉ diễn ra theo đúng điều kiện.

## 6. Bảng quyết định khi phụ thuộc gặp lỗi

Một thiết kế tốt ghi rõ hành vi trước khi sự cố xảy ra. Tránh để từng nhóm viết mã tự quyết định có “bỏ qua lỗi” hay không.

| Lỗi quan sát được | Không được làm | Hành vi được thiết kế | Khôi phục và quan sát |
|---|---|---|---|
| Policy service không phản hồi | Xem timeout là `ALLOW` | Từ chối thao tác cần quyết định quyền; trả lỗi phù hợp | Giới hạn timeout/retry, cảnh báo, kiểm tra tính sẵn sàng phụ thuộc |
| Token không kiểm chứng được chữ ký hoặc hạn dùng | Bỏ qua xác minh | Không nhận danh tính; từ chối yêu cầu | Ghi lỗi tối thiểu, theo dõi bất thường, kiểm tra đồng bộ cấu hình khóa |
| KMS không cấp khóa giải mã | Dùng khóa mặc định hoặc lưu dữ liệu rõ | Dừng thao tác cần giải mã; giữ dữ liệu được bảo vệ | Giám sát KMS, dự phòng theo chính sách, quy trình phục hồi |
| Service quét tệp timeout | Công khai tệp “cho kịp tiến độ” | Giữ cách ly; thử lại có giới hạn hoặc chuyển xử lý thủ công | Phát hiện job kẹt, ghi trạng thái, đo độ dài hàng đợi |
| Cache quyền hết hạn hoặc không đọc được | Dùng `allow` cũ vô hạn | Kiểm tra nguồn quyền có thẩm quyền; nếu không được thì từ chối thao tác nhạy cảm | Giám sát độ tươi, hỗ trợ vô hiệu hóa cache và thu hồi quyền |
| Hàng đợi thao tác quan trọng đầy | Âm thầm bỏ sự kiện rồi báo thành công | Áp dụng backpressure, giới hạn nhận mới; báo trạng thái chờ hoặc lỗi | Cảnh báo dung lượng, theo dõi nhiệm vụ và idempotency |
| Lưu log kiểm toán bắt buộc thất bại | Trả thành công dù không có bằng chứng bắt buộc | Chặn hoặc dùng cơ chế ghi bền vững theo chính sách đã định | Theo dõi mất log, xác minh tính toàn vẹn, điều tra sự cố |
| Nghiệp vụ hoàn tất một phần | Báo “thành công” dựa trên lệnh đầu tiên | Ghi `PENDING/UNKNOWN` hoặc rollback nếu khả thi; đối soát | Dùng mã giao dịch, phát hiện lỗi liên dịch vụ, đảm bảo thử lại |
| Dịch vụ gợi ý công khai bị lỗi | Tắt luôn tất cả chức năng cốt lõi | Có thể bỏ nội dung gợi ý và phục vụ chức năng chính đã bảo vệ | Theo dõi lỗi, phục hồi thành phần phụ |

**Phân biệt dữ liệu cũ và dữ liệu không đáng tin:** cache chỉ có thể dùng như một phương án dự phòng khi hệ thống có chính sách về phạm vi, phiên bản và thời gian hiệu lực rõ ràng. Một quyết định quyền `ALLOW` bị thu hồi không tự nhiên trở nên hợp lệ chỉ vì service hiện tại đang lỗi. Bất kỳ chế độ dự phòng cho hoạt động nhạy cảm nào cũng phải được review riêng.

## 7. Từ lỗi đơn lẻ đến lỗi lan truyền: timeout, retry và circuit breaker

Một hệ thống có thể vi phạm mục tiêu bảo mật dù không có lệnh “allow khi lỗi”: khi một phụ thuộc treo, các worker chờ vô hạn, tài nguyên cạn, nhật ký thất bại và các thành phần khác bị quá tải. Vì vậy, fail secure cũng phải xem xét **khả năng cô lập sự cố** và **điều kiện hồi phục**.

### 7.1. Timeout và retry

- **Timeout có giới hạn:** Một lời gọi đến policy service phải có ngân sách thời gian hợp lý; quá hạn tạo kết quả `ERROR`, không phải `ALLOW`.
- **Retry có chọn lọc:** Chỉ thử lại lỗi có khả năng tạm thời. Giới hạn số lần, tổng thời gian, áp dụng backoff/jitter phù hợp để không khuếch đại quá tải.
- **Idempotency:** Với thao tác ghi, retry có thể tạo hiệu ứng trùng lặp nếu không có khóa idempotency, điều kiện phiên bản hoặc cơ chế xử lý kết quả chưa biết.
- **Giữ nguyên ràng buộc bảo mật:** Không được chuyển sang endpoint kém bảo vệ hơn hoặc bỏ kiểm tra điều kiện sau một số lần retry thất bại.

Ví dụ: gửi lệnh cấp quyền rồi mất kết nối, client không biết lệnh đã được áp dụng hay chưa. Nếu gửi lại mà không có idempotency hoặc kiểm tra trạng thái hiện hành, hệ thống có thể cấp quyền trùng hoặc mở rộng ngoài dự định. Thiết kế nên định danh thao tác, lưu kết quả nhất quán và có cách truy vấn trạng thái trước khi quyết định thử lại.

### 7.2. Circuit breaker và suy giảm có kiểm soát

**Circuit breaker** ngừng gọi tạm thời đến phụ thuộc đang lỗi để hạn chế tác động lan truyền. Nhưng **mở circuit** không được diễn giải là “bỏ qua kiểm soát”:

```text
if authorizationCircuit == OPEN:
    return ERROR_WITHOUT_PROTECTED_DATA

if scanCircuit == OPEN:
    acceptNewUploadsOnlyIfCanQuarantineSafely()
    neverMarkUnscannedFilesAsPublished()
```

Ứng dụng có thể tiếp tục phục vụ những tính năng không phụ thuộc vào kiểm soát đang lỗi, chẳng hạn trang trợ giúp công khai; còn thao tác đọc dữ liệu riêng tư vẫn cần bảo vệ như bình thường.

### 7.3. Phân tách lỗi bằng quyền và tài nguyên

Đặc quyền tối thiểu và giảm bề mặt tấn công hỗ trợ fail secure: một worker phân tích tệp không cần quyền thay đổi cấu hình phân quyền; một API chỉ đọc không cần quyền xóa dữ liệu; tài nguyên và hàng đợi riêng giúp một nguồn tải xấu không làm cạn toàn bộ dịch vụ. Giới hạn CPU, bộ nhớ, kết nối, số tác vụ đồng thời và kích thước đầu vào cũng giúp quá tải chuyển thành từ chối có kiểm soát thay vì hành vi bất định.

## 8. Bẫy thiết kế thường gặp

### 8.1. “Exception thì bỏ qua”

```text
try:
    checkAuthorization()
catch:
    log("policy unavailable")
    continueBusinessOperation()   # SAI: biến lỗi bảo vệ thành cho phép
```

Hướng đúng là bảo đảm **không thể đi vào thao tác được bảo vệ** khi chưa nhận kết quả cho phép hợp lệ. Chỉ báo lỗi mà vẫn tiếp tục không phải fail secure.

### 8.2. Dùng cấu hình mặc định quá rộng

Nếu file chính sách không tải được mà service tự chuyển thành `allow_all`, một lỗi triển khai vô tình cấp quyền hàng loạt. Thiết kế phải quy định cấu hình bắt buộc, hành vi khi cấu hình trống/không hợp lệ và cơ chế phát hiện drift. Khi cần chế độ phục hồi đặc biệt, quyền ngoại lệ phải giới hạn, có xác thực chặt, ghi dấu và được phê duyệt theo quy trình.

### 8.3. Báo thành công trước khi cam kết trạng thái

Một API trả `200 OK` ngay sau khi đẩy thông điệp vào hàng đợi không đồng nghĩa công việc nền đã hoàn tất. Với xử lý bất đồng bộ, phản hồi cần biểu thị đúng “đã tiếp nhận” hay “đã hoàn thành”; client cần cách xem trạng thái. Nếu hàng đợi chưa tiếp nhận bền vững thì không được báo là đã tiếp nhận đáng tin cậy.

### 8.4. Luồng dự phòng thiếu bảo vệ

Khi dịch vụ chính lỗi, có thể xuất hiện endpoint cũ, bản sao dữ liệu, URL tạm, trang quản trị hoặc đường tải trực tiếp được bật để cứu hệ thống. Nếu các đường này bỏ xác thực, giới hạn quyền hoặc bảo vệ dữ liệu, chúng trở thành lối đi vòng qua kiểm soát chính. Cần mô tả **mọi đường thực sự có thể truy cập tài sản**, kể cả đường backup, khôi phục và tác vụ nội bộ.

### 8.5. Log lỗi làm lộ dữ liệu

Fail secure không chỉ là từ chối đúng. Khi lỗi xảy ra, phản hồi và nhật ký không được vô tình ghi đầy đủ token, mật khẩu, khóa API, chuỗi kết nối, dữ liệu hồ sơ hay stack trace có thông tin nhạy cảm tới nơi không được bảo vệ. Log cần cung cấp mã tương quan, loại lỗi và ngữ cảnh tối thiểu cho điều tra; quyền truy cập log cũng cần được giới hạn.

## 9. Quy trình đánh giá một quyết định fail secure trước triển khai

Với mỗi chức năng quan trọng, có thể tổ chức review theo sáu bước:

1. **Xác định tài sản và ranh giới tin cậy.** Ai đưa lệnh/dữ liệu vào, ai có quyền thay đổi trạng thái, thành phần nào chứa thông tin có thẩm quyền?
2. **Viết bất biến bảo mật.** Ví dụ “không trả dữ liệu hồ sơ nếu thiếu quyết định `ALLOW` hợp lệ cho chủ thể, hành động và đối tượng”.
3. **Liệt kê trạng thái và lỗi.** Phân biệt thành công, từ chối, chờ, không xác định, lỗi có thể phục hồi và lỗi cần can thiệp.
4. **Thiết kế đường chuyển trạng thái.** Đảm bảo không có bước lỗi nào chuyển từ trạng thái chưa được duyệt sang trạng thái công khai hoặc đã xác nhận; giới hạn quyền thay đổi trạng thái.
5. **Thiết kế hồi phục và quan sát.** Timeout, retry, giới hạn tài nguyên, idempotency, đối soát, cảnh báo và thao tác thủ công phải có điều kiện rõ.
6. **Đưa ra bằng chứng cần kiểm thử.** Nêu trường hợp phá phụ thuộc, timeout, ngắt kết nối, dữ liệu sai, race condition và quyền bị thu hồi để nhóm triển khai/kiểm thử xác minh.

### Mẫu quyết định kiến trúc (ADR) rút gọn

| Mục | Nội dung minh họa |
|---|---|
| **Bối cảnh** | Download API phụ thuộc vào dịch vụ phân quyền, có khả năng timeout khi tải cao. |
| **Tài sản** | Tài liệu riêng tư của từng nhóm dự án. |
| **Bất biến** | Chỉ cho tải khi `ALLOW` còn hợp lệ trên đúng người, hành động và tài liệu. |
| **Lựa chọn A** | Nếu policy service lỗi, dùng quyền lần trước không giới hạn. |
| **Lựa chọn B** | Từ chối tải khi không xác định quyền; giới hạn timeout và xây dựng dự phòng cho policy service. |
| **Quyết định** | Chọn B. |
| **Lý do** | A có thể tiếp tục cho phép quyền đã thu hồi hoặc quyền của sai ngữ cảnh; B giữ được bất biến bảo mật. |
| **Đánh đổi** | Người có quyền có thể tạm không tải được khi phụ thuộc lỗi; cần giám sát, SLA và phương án phục hồi. |
| **Bằng chứng** | Thử timeout, policy trả dữ liệu sai, mất kết nối, thu hồi quyền, tải lại, truy cập chéo tenant và sử dụng cache. |
| **Rủi ro còn lại** | Lỗi kéo dài làm giảm khả dụng; cần giới hạn phạm vi sự cố và quy trình ứng cứu. |

ADR giúp tránh tình huống một tối ưu hiệu năng sau này vô tình đổi hành vi “không rõ quyền → từ chối” thành “không rõ quyền → cho qua”. Đây cũng là đầu vào cho kiểm thử và giám sát sau triển khai.

## 10. Tự thực hành: chọn trạng thái an toàn

**Tình huống 1 – Phân quyền:** Người dùng đang xem tài liệu riêng tư. Policy service trả kết quả timeout, nhưng trước đó người dùng từng có quyền. Nhóm đề xuất cho tải từ cache vô thời hạn để “không làm gián đoạn dịch vụ”.

**Câu hỏi:** Bất biến là gì? Cần từ chối hay cho phép? Điều kiện nào có thể khiến một thiết kế cache được chấp nhận?

**Gợi ý:** Cần một `ALLOW` hợp lệ ở ngữ cảnh hiện tại. Không thể xem quyền cũ không giới hạn là bằng chứng; nếu có cache, phải định nghĩa phạm vi khóa theo người/tài nguyên/hành động/ngữ cảnh, TTL, thu hồi và mức rủi ro cho từng thao tác. Khi không bảo đảm các điều kiện đó, không trả nội dung.

**Tình huống 2 – Quét tệp:** Một worker quét tệp bị lỗi sau khi tệp đã ghi vào kho, nhưng trước khi phát hành. Sản phẩm cần cho người dùng biết trạng thái.

**Câu hỏi:** Tệp được giữ ở đâu? Trạng thái nào phù hợp? Có thể tự thử lại không? Khi nào được phát hành?

**Gợi ý:** Giữ trong kho cách ly; ghi `QUARANTINED`, `PENDING_RETRY` hoặc trạng thái lỗi có nghĩa tương đương. Thử lại có giới hạn và idempotency. Chỉ phát hành sau khi kết quả đạt chính sách và thao tác chuyển trạng thái được cam kết; người dùng nhận trạng thái chờ/lỗi thay vì URL tải công khai.

**Tình huống 3 – Thanh toán:** Service thanh toán gửi lệnh đến bên thứ ba rồi mất kết nối, không biết giao dịch đã được ghi nhận hay chưa. API dự định gửi lại lệnh ngay và báo “đã thanh toán”.

**Câu hỏi:** Vì sao đây là vấn đề bảo mật/tính toàn vẹn? Nên thiết kế trạng thái nào?

**Gợi ý:** Không thể đồng nhất mất phản hồi với thất bại hay thành công. Cần mã giao dịch/idempotency, trạng thái `PENDING/UNKNOWN`, truy vấn đối soát và chỉ chốt trạng thái khi đủ bằng chứng. Ngăn thao tác trùng và ngăn quyền lợi được cấp chỉ từ một lệnh chưa xác nhận.

**Tình huống 4 – Hệ thống có ảnh hưởng an toàn con người:** Cửa thoát hiểm trong tòa nhà cần lựa chọn trạng thái khi mất điện.

**Câu hỏi:** Có thể áp dụng nguyên tắc “mất điện thì luôn khóa” không?

**Gợi ý:** Không. An toàn sơ tán và yêu cầu pháp lý có thể yêu cầu mở khi mất điện. Cần xác định mô hình nguy cơ, yêu cầu an toàn vật lý, kiểm soát ra/vào và quy định có liên quan; lựa chọn không thể suy ra chỉ từ nguyên tắc từ chối truy cập dữ liệu.

## 11. Checklist thiết kế và bàn giao kiểm chứng

- [ ] Đã xác định **tài sản, chủ thể, thao tác và ranh giới tin cậy**?
- [ ] Đã viết bất biến bảo mật và trạng thái được phép khi hệ thống lỗi?
- [ ] Quyết định `UNKNOWN`, `ERROR`, timeout và phản hồi không hợp lệ có thể bị hiểu nhầm thành `ALLOW` không?
- [ ] Trạng thái trung gian, tệp/giao dịch chờ và thao tác hoàn tất một phần có đường hồi phục rõ?
- [ ] Retry, timeout, circuit breaker, giới hạn hàng đợi và idempotency đã được xét?
- [ ] Lớp kiểm soát phụ và quyền tối thiểu có ngăn một lỗi đơn lẻ mở rộng phạm vi ảnh hưởng?
- [ ] Đường truy cập dự phòng, cache, URL trực tiếp, công cụ quản trị và luồng khôi phục có giữ chính sách tương ứng?
- [ ] Thông báo lỗi và log có tránh tiết lộ dữ liệu nhạy cảm, đồng thời đủ thông tin để xử lý sự cố?
- [ ] Đã xác định hành vi khi log bắt buộc, KMS, policy service, hàng đợi hoặc kho dữ liệu không sẵn sàng?
- [ ] Có tiêu chí kiểm thử cho lỗi từng phần, dữ liệu sai, quyền bị thu hồi, race condition và quá tải?
- [ ] Có người chịu trách nhiệm chấp nhận đánh đổi giữa bảo mật, khả dụng, hiệu năng và an toàn con người?

**Điểm cần nhớ:** Xử lý lỗi an toàn là một **quyết định thiết kế có thể kiểm chứng**. Hãy xác định trạng thái nào vẫn bảo vệ tài sản, mô tả mọi chuyển trạng thái khi lỗi, từ chối những thao tác chưa đủ bằng chứng cấp quyền, giới hạn tác động của phụ thuộc thất bại và thiết kế con đường phục hồi có kiểm soát. Nhờ đó, các nguyên tắc mặc định an toàn, đặc quyền tối thiểu và phòng vệ chiều sâu vẫn có hiệu lực ngay cả khi hệ thống không hoạt động như dự kiến.
