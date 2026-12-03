# Thông báo lỗi không tiết lộ dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao **thông báo lỗi là một bề mặt tấn công** và nhận diện dữ liệu có thể bị tiết lộ qua giao diện, HTTP response, CLI, email, log hoặc dịch vụ hỗ trợ.
- Thiết kế thông báo đủ rõ để người dùng biết bước tiếp theo, đồng thời không làm lộ sự tồn tại của tài khoản, tài nguyên, dữ liệu nhạy cảm hoặc cấu trúc hệ thống.
- Phân biệt **thông điệp an toàn trả cho bên ngoài** với **bằng chứng kỹ thuật được bảo vệ bên trong**; quy định chính sách phân quyền và lưu trữ cho từng kênh.
- Xây dựng quy tắc ánh xạ lỗi theo nhóm, thống nhất mã trạng thái và nội dung phản hồi tại các ranh giới tin cậy.
- Kiểm thử khả năng lộ thông tin qua nội dung, mã trạng thái, thời gian, kích thước phản hồi và sự khác biệt giữa các luồng xử lý.

**Bối cảnh module — Secure Design Principles:** Bài học thuộc nhóm *Human factors*, vận dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công** và **xử lý lỗi theo hướng bảo vệ hệ thống**. Thông báo lỗi nằm đúng nơi người dùng tương tác với cơ chế bảo mật. Thông điệp quá chi tiết có thể giúp kẻ tấn công suy ra dữ liệu; thông điệp quá mơ hồ có thể khiến người dùng thử những thao tác thiếu an toàn hoặc không biết cách khắc phục. Thiết kế tốt cần giải quyết đồng thời hai vấn đề này.

## 1. Vì sao thông báo lỗi là một phần của thiết kế an toàn?

Xét một ứng dụng quản lý hồ sơ khách hàng. Khi người dùng nhập một mã hồ sơ, hệ thống trả về:

> `Khách hàng 9876 tồn tại nhưng bạn không thuộc nhóm tài chính nên không được xem`.

Thông báo này làm lộ **sự tồn tại của khách hàng**, cách hệ thống phân quyền và có thể cả quan hệ nghiệp vụ. Người gửi yêu cầu không cần đọc hồ sơ để thu được thông tin. Một ví dụ khác là endpoint đăng nhập trả `Email không tồn tại` khi nhập địa chỉ chưa đăng ký, nhưng `Mật khẩu sai` khi nhập địa chỉ đã đăng ký. So sánh hai phản hồi giúp đoán tài khoản nào có thật.

Với lỗi kỹ thuật, phản hồi như `SQLSTATE 23505: duplicate key value violates unique constraint users_email_key` có thể làm lộ tên bảng, cột, ràng buộc dữ liệu; stack trace có thể làm lộ tên thư viện, đường dẫn máy chủ và địa chỉ dịch vụ. Đôi khi response còn vô tình chứa token, số tài khoản hoặc payload của bên thứ ba.

**Mục tiêu không phải che mọi thông tin về lỗi.** Người dùng vẫn cần biết điều gì có thể sửa được, thao tác có được thực hiện hay không, có nên thử lại, và cách nhờ hỗ trợ. Quy tắc là: **chỉ tiết lộ thông tin mà người nhận đã có quyền biết và cần biết để hành động an toàn**.

Một thông báo lỗi hiệu quả có bốn đặc điểm:

1. **Đúng sự thật:** mô tả kết quả đã xác định, không hứa “đã gửi email” khi hệ thống không biết đã gửi hay chưa.
2. **Đủ hành động:** hướng dẫn sửa đầu vào, đăng nhập lại, thử sau hoặc liên hệ hỗ trợ khi phù hợp.
3. **Không lộ dữ liệu:** tránh xác nhận danh tính, tài nguyên, chính sách nội bộ, bí mật, topology hoặc chi tiết lỗi từ tầng dưới.
4. **Nhất quán:** các trường hợp cần giữ bí mật không thể bị phân biệt bằng một trường phản hồi dễ quan sát khác.

## 2. Phân loại dữ liệu có nguy cơ lộ qua lỗi

| Loại thông tin | Ví dụ trong thông báo không an toàn | Rủi ro |
| --- | --- | --- |
| **Sự tồn tại của danh tính** | “Tài khoản `alice@example.com` không có trong hệ thống” | Dò danh sách người dùng, chuẩn bị lừa đảo hoặc thử mật khẩu |
| **Sự tồn tại của tài nguyên** | “Hồ sơ `doc-713` thuộc tenant B” | Dò dữ liệu tenant khác, suy luận quan hệ nghiệp vụ |
| **Chi tiết quyền hạn** | “Bạn cần vai trò `super_finance_admin`” | Lộ cấu trúc vai trò và quy trình kiểm soát |
| **Dữ liệu cá nhân, nghiệp vụ** | “Số thẻ ... bị từ chối do...” kèm đủ thông tin | Rò rỉ PII và nội dung giao dịch |
| **Bí mật và thông tin xác thực** | URL có API key, header Authorization, cookie | Chiếm phiên hoặc gọi dịch vụ trái phép |
| **Cấu trúc nội bộ** | Tên DB, SQL, bảng, cột, thư mục, container, stack trace | Hỗ trợ khai thác lỗ hổng hoặc xác định mục tiêu |
| **Thông tin nhà cung cấp** | Raw error của cổng thanh toán, endpoint nội bộ | Lộ bên liên quan, hợp đồng hoặc mã vận hành |
| **Trạng thái vận hành nhạy cảm** | “Bản sao lưu an toàn đang tắt” gửi công khai | Tiết lộ khoảng thời gian dễ bị tấn công |

Không chỉ xét chuỗi hiển thị trên UI. Những kênh sau cũng có thể lộ:

- HTTP status, header, JSON field, URL chuyển hướng, cookie, nội dung HTML và trang lỗi do CDN/proxy tạo.
- Nội dung thông báo trong email, push notification, webhook và bản ghi của hệ thống hỗ trợ.
- Log trên trình duyệt, analytics, báo cáo sự cố phía client, screenshot tự động và đường dẫn chứa dữ liệu đầu vào.
- Kết quả truy vấn GraphQL, gRPC status details, lỗi batch, command-line output và response của API công khai.
- Sự khác biệt có thể đo được qua thời gian xử lý, kích thước response, cache hoặc giới hạn request.

Một trường `error_code` cũng có thể làm lộ thông tin nếu mã lỗi được đặt quá cụ thể, ví dụ `USER_EXISTS_BUT_PASSWORD_WRONG`. **Đổi câu chữ nhưng giữ nguyên mã lỗi nhạy cảm không giải quyết được vấn đề.**

## 3. Bắt đầu từ threat model và trust boundary

Thiết kế thông báo lỗi nên bắt đầu ở **ranh giới tin cậy**, không bắt đầu bằng việc viết lại câu chữ. Với một API đa tenant, mô hình luồng điển hình là:

```mermaid
flowchart LR
    U["Người dùng / Client"] --> G["Gateway / BFF"]
    G --> A["Ứng dụng + xác thực / phân quyền"]
    A --> D[("Database / Dịch vụ nội bộ")]
    A --> X["Đối tác bên ngoài"]
    A --> T["Security log / Collector"]
    G --> U
    T --> R["Người được phân quyền điều tra"]
```

Ở mỗi đoạn, cần đặt câu hỏi:

1. **Ai điều khiển đầu vào?** Người ngoài có thể tự chọn email, ID hồ sơ, header, địa chỉ URL và số lần thử.
2. **Ai có quyền đọc đầu ra?** Client chưa xác thực, người dùng có quyền hạn chế, quản trị viên, khách hàng khác tenant hay hệ thống tích hợp?
3. **Thông tin nào chỉ được biết bên trong?** SQL, kết quả kiểm tra tồn tại, danh tính và tenant thực, policy rule, lỗi SDK hoặc chi tiết nhà cung cấp.
4. **Cái gì có thể quan sát gián tiếp?** Status khác nhau, độ trễ khác nhau, redirect, phản hồi dài hơn, retry behavior hoặc email nhận được.
5. **Bằng chứng nào cần cho điều tra?** Mã lỗi nội bộ, request ID, trace ID, nhóm nguyên nhân, thành phần lỗi và thời điểm; không nhất thiết là toàn bộ dữ liệu nhạy cảm.

### 3.1. Nhìn từ bốn vai trò

| Vai trò | Thông tin nên thấy | Thông tin không nên tự động thấy |
| --- | --- | --- |
| **Người dùng chưa xác thực** | Thông báo đăng nhập/khôi phục tài khoản chung; hướng dẫn nhập lại hoặc thử sau | Tài khoản nào tồn tại, phương thức MFA của tài khoản khác, chính sách nội bộ |
| **Người dùng đã xác thực** | Lỗi đối với tài nguyên mình được phép biết, trường đầu vào cần sửa | Tài nguyên của tenant khác, bí mật của service hoặc kỹ thuật backend |
| **Người hỗ trợ** | Mã tham chiếu, thời gian, trạng thái xử lý phù hợp phạm vi được giao | Dữ liệu khách hàng vượt quyền, token, stack trace nguyên bản |
| **Kỹ sư ứng trực được phân quyền** | Sự kiện đã làm sạch, trace/log tương quan và nguyên nhân kỹ thuật có kiểm soát | Bí mật không cần thiết, dữ liệu cá nhân ngoài phạm vi điều tra |

Người dùng đã đăng nhập **không đồng nghĩa được biết tất cả nội dung lỗi**. Quyền cần xét theo tenant, tài nguyên, thao tác và mục đích. “Đăng nhập rồi” không phải là căn cứ cho việc hiển thị thông tin kỹ thuật hoặc tiết lộ tài nguyên bị từ chối.

## 4. Hai kênh: phản hồi công khai và chẩn đoán nội bộ

Lỗi có thể mang nhiều thông tin, nhưng chỉ **một phần đã được duyệt** được đi qua ranh giới đến client:

```mermaid
flowchart TD
    E["Exception hoặc kết quả lỗi"] --> C["Bộ phân loại lỗi đáng tin cậy"]
    C --> P["Ánh xạ mã lỗi + thông điệp công khai"]
    C --> L["Ghi sự kiện nội bộ có cấu trúc"]
    P --> O["HTTP / UI / email / API"]
    L --> S[("Kho log có phân quyền")]
    S --> I["Điều tra theo request ID"]
```

Đây không phải hai bản sao có độ chi tiết khác nhau của cùng chuỗi `exception.message`. **Kênh bên ngoài** dùng danh mục mã và thông điệp được kiểm soát. **Kênh nội bộ** ghi thông tin cần điều tra sau khi lọc và gắn nhãn mức độ nhạy cảm; không mặc định log toàn bộ request hay stack trace.

### 4.1. Ví dụ phản hồi an toàn

Với lỗi server chưa dự kiến:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "code": "INTERNAL_ERROR",
  "message": "Không thể hoàn tất yêu cầu lúc này. Vui lòng thử lại sau.",
  "request_id": "req_7d2f"
}
```

**Không** trả `exception.message`, SQL, đường dẫn file, tên máy chủ hay thông tin xác thực trong phản hồi này. `request_id` do server tạo, đủ khó đoán, được gắn với log nội bộ theo chính sách. ID này giúp đội hỗ trợ tra cứu, **không** là chìa khóa tự động cấp quyền xem log hoặc trace. Nếu hệ thống dùng `trace_id`, cần xem xét mức độ lộ liên kết; thường chỉ đưa correlation ID công khai đã được duyệt.

Một sự kiện chẩn đoán tương ứng có thể là:

```json
{
  "event": "request.failed",
  "time": "2026-12-03T04:30:00Z",
  "request_id": "req_7d2f",
  "service": "profile-api",
  "route_template": "POST /profiles",
  "public_code": "INTERNAL_ERROR",
  "internal_reason": "DB_WRITE_UNAVAILABLE",
  "outcome": "failed",
  "incident_group": "storage-unavailable",
  "tenant_ref": "tenant_opaque_42"
}
```

Sự kiện trên dùng ID và nhóm nguyên nhân có kiểm soát. Khi cần lưu stack trace, phải dùng sink có bảo vệ tương ứng và cơ chế lọc dữ liệu nhạy cảm. Không đưa raw request body vào log chỉ để “dễ debug”.

### 4.2. Quy tắc của bộ ánh xạ lỗi

- Chỉ những lỗi **được ứng dụng chủ động phân loại và đánh dấu an toàn để công khai** mới có thông điệp riêng.
- Các exception bất ngờ, lỗi SDK hoặc service bên ngoài phải đi qua một ánh xạ chung; trường lạ bị bỏ, không serialize nguyên đối tượng.
- Mã công khai phải ổn định, có mô tả rõ và không tiết lộ chi tiết bị giấu bởi chính sách phân quyền.
- Lỗi nội bộ và lỗi trả cho client phải cùng `request_id` để điều tra mà không lộ chi tiết.
- Phản hồi được tạo bởi proxy, API gateway, web server, ứng dụng và worker phải tuân theo chính sách nhất quán; nếu tầng proxy trả trang debug chi tiết thì mọi xử lý trong app đều vô ích.

## 5. Chọn mức độ chi tiết phù hợp với loại lỗi

Không nên dùng `Đã xảy ra lỗi` cho tất cả trường hợp. Hãy phân loại theo quyền của người nhận và hành động có thể sửa.

| Tình huống | Phản hồi hướng người dùng | Phần chỉ nên có nội bộ |
| --- | --- | --- |
| Trường nhập sai định dạng công khai | “Ngày không hợp lệ. Hãy nhập theo định dạng YYYY-MM-DD.” | Tên validator, exception parsing |
| Đăng nhập sai tài khoản hoặc mật khẩu | “Thông tin đăng nhập không đúng.” | Tài khoản có tồn tại hay không, lý do xác thực chính xác |
| Yêu cầu đặt lại mật khẩu | “Nếu thông tin này khớp với tài khoản, bạn sẽ nhận được hướng dẫn.” | Tra cứu người dùng, quyết định gửi, giới hạn chống lạm dụng |
| API thiếu xác thực | “Phiên đăng nhập chưa hợp lệ. Vui lòng đăng nhập lại.” | Token hết hạn, chữ ký sai, audience không khớp |
| Từ chối truy cập tài nguyên ngoài phạm vi | “Không tìm thấy tài nguyên hoặc bạn không thể truy cập.” hoặc trả 404 theo chính sách | Tài nguyên có tồn tại trong tenant khác, rule phân quyền cụ thể |
| Người dùng đã biết tài nguyên nhưng thiếu quyền thao tác | “Bạn không có quyền thực hiện thao tác này.” | Nhóm quyền chi tiết, policy expression |
| Dữ liệu đã xác thực bị xung đột | “Dữ liệu đã thay đổi. Hãy tải lại rồi thử.” | Phiên bản bản ghi, lỗi lock hoặc khóa duy nhất |
| Dịch vụ phụ trợ tạm thời không khả dụng | “Chưa thể hoàn tất. Vui lòng thử lại sau.” | Endpoint, credential, tên nhà cung cấp, stack trace |
| Hệ thống phát hiện lỗi ngoài dự kiến | “Không thể xử lý yêu cầu lúc này.” kèm mã tra cứu | Exception và chi tiết backend đã được bảo vệ |

**Phạm vi quyết định thông điệp.** Một form tạo tên hiển thị có thể công khai “Tên phải dài từ 3 đến 30 ký tự”, nhưng form đăng ký hay khôi phục tài khoản có thể cần tránh xác nhận email đã tồn tại. Tương tự, một chủ sở hữu đã được phép xem đơn hàng có thể được biết “Đơn đã thanh toán”; người khác tenant không được biết đơn đó có tồn tại hay đã thanh toán.

### 5.1. Mã trạng thái HTTP và tính nhất quán

Mã HTTP vẫn cần phản ánh nhóm lỗi một cách có ý nghĩa. Đừng biến mọi lỗi thành 200 để che giấu, vì điều đó gây sai lệch cache, kiểm tra thành công và client handling.

| Mã thường dùng | Nhóm tình huống | Lưu ý bảo mật |
| --- | --- | --- |
| `400` | Yêu cầu sai định dạng / tham số hợp lệ công khai | Không phản chiếu raw input chứa bí mật |
| `401` | Chưa xác thực hoặc xác thực không thành công | Không phân biệt user tồn tại và mật khẩu sai qua subcode, nội dung, header |
| `403` | Đã xác thực nhưng không được phép | Chỉ dùng khi việc tiết lộ tồn tại/phạm vi tài nguyên được phép |
| `404` | Không tìm thấy hoặc muốn che sự tồn tại của tài nguyên | Duy trì kết quả giống nhau cho tài nguyên không tồn tại và không thuộc quyền khi cần |
| `409` | Xung đột trạng thái đã được phép biết | Tránh lộ unique constraint nhạy cảm, như email đã đăng ký |
| `429` | Vượt giới hạn yêu cầu | Không để response/quota tiết lộ danh tính người dùng khác |
| `500` | Lỗi không dự kiến | Trả chung, không kèm thông tin backend |
| `503` | Dịch vụ tạm không khả dụng | Chỉ dùng hướng dẫn thử lại và thời gian phù hợp chính sách; không lộ topology |

Việc trả 404 để che tài nguyên chỉ có tác dụng khi **mọi đường quan sát liên quan** cũng phù hợp, kể cả nội dung, metadata, thời gian, phân trang, các route phụ và cache. Lấy `404` rồi lại trả thông báo “Tài nguyên của tenant khác” vẫn là lộ dữ liệu.

### 5.2. Lỗi xác thực và dò tài khoản

Xét ba tình huống đăng nhập:

1. Email chưa đăng ký.
2. Email đã đăng ký nhưng sai mật khẩu.
3. Tài khoản tạm khóa hoặc cần bước xác minh bổ sung.

Nếu ứng dụng trả ba thông điệp công khai khác nhau trước khi xác minh danh tính đủ mạnh, kẻ tấn công có thể đoán trạng thái tài khoản. Chọn một response chung phù hợp luồng, ví dụ `Thông tin đăng nhập không đúng hoặc hiện không thể sử dụng. Hãy kiểm tra lại và thử sau.`. Thông báo hướng tới bước tiếp theo mà không xác nhận account state.

Đừng chỉ “ẩn câu chữ” rồi để khác nhau ở `status`, thời gian xử lý, body size, redirect hay chính sách rate limit. Có thể dùng đường xử lý xác thực tương đương ở các trường hợp nhạy cảm, giới hạn tốc độ và đo kiểm trên nhiều mẫu yêu cầu. **Không thể bảo đảm mọi phản hồi có thời gian tuyệt đối giống nhau** trên mạng thực; mục tiêu là tránh chênh lệch có hệ thống dễ khai thác.

Với email đặt lại mật khẩu, câu “Nếu tài khoản phù hợp, hướng dẫn sẽ được gửi” giúp tránh enumeration. Hệ thống phải ghi chính xác việc gửi hoặc không gửi ở kênh nội bộ, không tuyên bố đã gửi thành công nếu email service báo lỗi.

### 5.3. Lỗi quyền truy cập và dò tài nguyên giữa các tenant

Giả sử API có đường dẫn `GET /invoices/{invoice_id}`. Người dùng tenant A thử ID hóa đơn của tenant B. Một cách triển khai nguy hiểm là:

```text
record = database.findInvoiceById(invoice_id)
if record == null:
    return 404 "Hóa đơn không tồn tại"
if record.tenant_id != verifiedTenant:
    return 403 "Hóa đơn thuộc một tenant khác"
```

Thay vào đó, truy vấn nên **giới hạn quyền ngay trong điều kiện truy xuất**, rồi tạo một kết quả công khai thống nhất:

```text
record = database.findInvoice(
    id = invoice_id,
    tenant = verifiedTenantFromAuthContext
)
if record == null:
    return 404 "Không tìm thấy hóa đơn"
return authorizedView(record)
```

Cách này đồng thời giảm rủi ro bỏ quên kiểm tra quyền và giảm khả năng lộ sự tồn tại của hóa đơn thuộc tenant khác. Với dữ liệu có quy tắc phân quyền phức tạp hơn, vẫn cần policy engine kiểm tra quyền tại điểm xử lý và đảm bảo kết quả không để lộ thông tin qua lỗi.

## 6. Thiết kế ngôn ngữ lỗi hữu ích và dễ tiếp cận

Bảo mật và trải nghiệm người dùng cùng quan trọng. Nếu thông điệp không rõ, người dùng có thể gửi liên tục cùng yêu cầu, chụp màn hình chứa dữ liệu nhạy cảm để tìm hỗ trợ, hoặc tin các lời mời “trợ giúp” giả mạo. Nội dung tốt cần hướng người dùng đến thao tác an toàn.

Một cấu trúc câu đơn giản gồm:

**Tình trạng có thể công khai → hành động người dùng có thể thực hiện → kênh hỗ trợ đáng tin cậy (khi cần).**

Ví dụ:

- `Không thể lưu thay đổi lúc này. Vui lòng thử lại sau hoặc liên hệ bộ phận hỗ trợ với mã yêu cầu req_7d2f.`
- `Phiên làm việc đã hết hiệu lực. Vui lòng đăng nhập lại từ trang chính thức.`
- `Tệp vượt quá giới hạn kích thước cho phép. Hãy chọn tệp nhỏ hơn.`
- `Bạn chưa thể truy cập nội dung này. Nếu cho rằng đây là nhầm lẫn, hãy liên hệ quản trị viên của tổ chức.`

Không được yêu cầu người dùng **gửi mật khẩu, OTP, mã khôi phục, API key hoặc ảnh chụp token** cho nhân viên hỗ trợ. Nếu cần hướng dẫn liên hệ hỗ trợ, cung cấp đúng kênh chính thức và mã tham chiếu.

### 6.1. Chi tiết lỗi theo mức quyền

Tính hữu ích phụ thuộc vào việc người nhận đã được phép xem và sửa trường gì:

- Với trường dữ liệu công khai trên form của chính người dùng, hiển thị lý do cụ thể như “Ngày kết thúc phải sau ngày bắt đầu”.
- Với thao tác truy xuất tài nguyên nhạy cảm chưa được cấp quyền, dùng thông điệp chung, không chèn tên chủ sở hữu hoặc phân nhóm bảo mật.
- Với công cụ quản trị nội bộ, chỉ cho thông tin chi tiết hơn khi quản trị viên có **quyền tương ứng trên chính tài nguyên**; role “admin” không mặc định cho phép xem mọi tenant.
- Với API dành cho đối tác, cung cấp danh mục lỗi được công bố trong hợp đồng API; lỗi từ backend không được tự động trở thành mã công khai mới.

### 6.2. Khả năng tiếp cận và bản địa hóa

Thông báo nên dùng từ quen thuộc, câu ngắn và ổn định. Với form, gắn lỗi với trường nhập phù hợp, tạo mô tả để công cụ đọc màn hình nhận biết, và giữ tiêu điểm hợp lý sau khi gửi. Không chỉ báo lỗi bằng màu sắc hoặc icon.

Khi dịch đa ngôn ngữ, **mã lỗi công khai** nên cố định còn thông điệp hiển thị được lấy từ bản dịch đã duyệt. Các locale không được vô tình tiết lộ thông tin khác nhau: ví dụ tiếng Việt dùng thông điệp chung, tiếng Anh lại ghi “user not found”.

Không chèn trực tiếp chuỗi từ client hoặc backend vào bản dịch dưới dạng HTML. Nếu cần lặp lại tên trường hoặc giá trị người dùng nhập, chỉ dùng phần đã cho phép, có escape đúng ngữ cảnh và giới hạn độ dài. Tránh tên span, mã lỗi kỹ thuật hoặc SQL xuất hiện ở UI khi chưa được làm sạch.

## 7. Xử lý lỗi theo hướng bảo vệ hệ thống

Thiết kế an toàn không chỉ kiểm soát nội dung thông điệp. Lỗi không được trở thành đường vòng qua xác thực, phân quyền hoặc giới hạn tài nguyên.

### 7.1. Quy tắc fail securely

- Nếu bước phân quyền bị lỗi hoặc service chính sách không trả kết quả đáng tin, **không chuyển thành allow**. Trả lỗi phù hợp, không tiết lộ chính sách hoặc trạng thái của hệ thống quyền.
- Nếu yêu cầu ghi dữ liệu thất bại sau một số bước, không báo “thành công” khi chưa có kết quả xác nhận; với thao tác có thể lặp lại, áp dụng idempotency phù hợp và trình bày trạng thái trung thực.
- Nếu hệ thống phụ trợ không khả dụng, không in raw URL/host/secret của service đó. Phản hồi có thể là “tạm thời không thể xử lý”.
- Nếu một phần của batch thất bại, chỉ hiển thị chi tiết của các item mà người nhận có quyền truy cập; không trả danh sách ID của tenant khác.
- Nếu phát hiện request có dấu hiệu lạm dụng, tiếp tục áp dụng rate limit và kiểm soát truy cập, không đổi sang thông báo chứa logic phát hiện nội bộ.

### 7.2. Lỗi do cơ sở dữ liệu và ràng buộc duy nhất

Các lỗi từ database không nên truyền nguyên văn:

```text
UNSAFE:
duplicate key value violates unique constraint "accounts_email_key"
DETAIL: Key (email)=(alice@example.com) already exists.

SAFE (trong luồng đăng ký cần tránh dò tài khoản):
"Nếu thông tin phù hợp, hãy kiểm tra email để tiếp tục."
```

Thông điệp cụ thể phụ thuộc thiết kế nghiệp vụ. Nếu hệ thống cho phép công khai tên người dùng (ví dụ diễn đàn) thì quy tắc có thể khác; cần ghi rõ chính sách tiết lộ và xem toàn bộ luồng. Mấu chốt là không để lỗi kỹ thuật bất ngờ phá chính sách đã chọn.

### 7.3. Lỗi từ đối tác, queue và API gateway

Ví dụ cổng thanh toán có thể trả nội dung `merchant_secret_invalid`, `card_ending_1234` hoặc endpoint xử lý. Adapter nội bộ phải ánh xạ chúng sang nhóm lỗi công khai đã duyệt như `PAYMENT_UNAVAILABLE` hoặc `PAYMENT_NOT_COMPLETED` khi phù hợp, rồi ghi lý do đã làm sạch ở kênh nội bộ.

Với hàng đợi, message lỗi có thể chứa dữ liệu từ producer không tin cậy. Dead-letter queue, dashboard và thông báo gửi người trực cũng cần chính sách truy cập, kích thước và xử lý dữ liệu tương tự. Với API gateway, cần tắt trang debug ngoài production, thống nhất response cho lỗi timeout/backend và không để reverse proxy hiển thị tên upstream hoặc path nội bộ.

## 8. Ví dụ triển khai bộ ánh xạ lỗi

Đoạn dưới là **pseudocode TypeScript** minh họa ranh giới giữa lỗi nghiệp vụ đã phân loại và exception bất ngờ. Nó không phụ thuộc framework cụ thể; phần xác thực, phân quyền và logging phải có triển khai riêng:

```typescript
type SafeCode =
  | "INVALID_INPUT"
  | "AUTHENTICATION_FAILED"
  | "RESOURCE_NOT_FOUND"
  | "ACCESS_DENIED"
  | "RATE_LIMITED"
  | "SERVICE_UNAVAILABLE"
  | "INTERNAL_ERROR";

type PublicFault = {
  status: number;
  code: SafeCode;
  message: string;
};

const PUBLIC_FAULTS: Record<SafeCode, PublicFault> = {
  INVALID_INPUT: {
    status: 400,
    code: "INVALID_INPUT",
    message: "Dữ liệu nhập chưa hợp lệ. Vui lòng kiểm tra lại."
  },
  AUTHENTICATION_FAILED: {
    status: 401,
    code: "AUTHENTICATION_FAILED",
    message: "Thông tin đăng nhập không đúng hoặc không thể sử dụng."
  },
  RESOURCE_NOT_FOUND: {
    status: 404,
    code: "RESOURCE_NOT_FOUND",
    message: "Không tìm thấy tài nguyên."
  },
  ACCESS_DENIED: {
    status: 403,
    code: "ACCESS_DENIED",
    message: "Bạn không có quyền thực hiện thao tác này."
  },
  RATE_LIMITED: {
    status: 429,
    code: "RATE_LIMITED",
    message: "Có quá nhiều yêu cầu. Vui lòng thử lại sau."
  },
  SERVICE_UNAVAILABLE: {
    status: 503,
    code: "SERVICE_UNAVAILABLE",
    message: "Dịch vụ đang tạm gián đoạn. Vui lòng thử lại sau."
  },
  INTERNAL_ERROR: {
    status: 500,
    code: "INTERNAL_ERROR",
    message: "Không thể hoàn tất yêu cầu lúc này."
  }
};

// Class lỗi nội bộ: chỉ được phép chọn mã public đã duyệt.
class PublicFaultCode extends Error {
  constructor(readonly safeCode: SafeCode) {
    super("Classified public fault");
  }
}

function classifyForClient(error: unknown): PublicFault {
  if (error instanceof PublicFaultCode) {
    return PUBLIC_FAULTS[error.safeCode];
  }
  return PUBLIC_FAULTS.INTERNAL_ERROR;
}

function handleFailure(
  error: unknown,
  request: AuthenticatedRequest,
  response: ServerResponse
) {
  // ID do phía server sinh, không tin request_id do client tự đặt.
  const requestId = request.serverGeneratedRequestId;
  const fault = classifyForClient(error);

  // Dữ liệu log được tạo từ các trường đã kiểm soát;
  // không log raw body, secret hay error.message của thư viện.
  securityLogger.record({
    request_id: requestId,
    route_template: request.routeTemplate,
    actor_ref: request.verifiedActorReference ?? null,
    tenant_ref: request.verifiedTenantReference ?? null,
    public_code: fault.code,
    internal_error_class: approvedInternalClass(error)
  });

  response.setHeader("Cache-Control", "no-store");
  response.status(fault.status).json({
    code: fault.code,
    message: fault.message,
    request_id: requestId
  });
}
```

Một vài giới hạn quan trọng của ví dụ:

- **Phân loại phải diễn ra từ logic đáng tin cậy.** Client không được gửi một `safeCode` rồi buộc server trả thông điệp tương ứng. Bộ xử lý xác thực nên chuẩn hóa các nguyên nhân nhạy cảm trước khi đến `handleFailure`.
- `ACCESS_DENIED` chỉ phù hợp khi được phép tiết lộ việc tài nguyên tồn tại. Nếu chính sách yêu cầu che tài nguyên, logic phân quyền phải chọn `RESOURCE_NOT_FOUND` và đảm bảo không khác biệt ở các kênh quan sát khác.
- `approvedInternalClass` chỉ trả một giá trị từ allowlist đã duyệt; bản thân nó không được lấy trực tiếp `error.message`, SQL hoặc path. Stack trace, nếu cần, đi qua kênh kiểm soát riêng.
- Đảm bảo xử lý lỗi không tự phát sinh lỗi thứ hai gây lộ chi tiết; ví dụ, logger bị lỗi phải có cơ chế báo tình trạng thích hợp và giữ nguyên quyết định xác thực/phân quyền.
- Các mã thành công và thất bại phải được xác định tại thời điểm biết chắc kết quả nghiệp vụ; không đánh đồng lỗi truyền thông với “giao dịch chưa xảy ra”.

### 8.1. Anti-pattern: trả nguyên exception ra client

```typescript
// KHÔNG LÀM trong API production:
catch (error) {
  response.status(500).json({
    error: String(error),
    stack: error.stack,
    input: request.body
  });
}
```

Đoạn trên có thể lộ stack, token, dữ liệu khách hàng và cả chuỗi do attacker cài vào request. Việc ẩn field `stack` trong UI không đủ nếu Network tab hoặc client API vẫn nhận đầy đủ JSON.

### 8.2. Không lấy raw input làm thông điệp

Ví dụ một câu `Không tìm thấy hóa đơn <giá trị đầu vào>` có thể bị lợi dụng để chèn HTML hoặc phá log nếu không escape. Nếu việc nhắc lại dữ liệu thực sự giúp ích, chỉ hiển thị dữ liệu không nhạy cảm, kiểm tra định dạng, giới hạn độ dài và escape đúng ngữ cảnh; ưu tiên dùng tên trường thay vì giá trị khi không cần.

## 9. Cảnh giác với các kênh rò rỉ gián tiếp

### 9.1. Timing, status, response size và redirect

Hai response có cùng câu thông báo chưa chắc tương đương:

- Username chưa đăng ký có thể trả trong 5 ms; username có đăng ký mất 100 ms vì kiểm tra mật khẩu.
- API trả `404` cho ID không tồn tại nhưng `403` cho ID thuộc tenant khác.
- Trang đăng nhập gửi client đến URL khác chỉ khi username tồn tại.
- Lỗi trong một nhánh có thêm cookie, header `Retry-After`, nội dung JSON dài hơn hoặc mã lỗi nội bộ.
- Response được cache khác nhau khiến việc lặp truy vấn làm lộ trạng thái tài nguyên.

Trong threat model, phải lập danh sách những khác biệt mà đối thủ có thể đo lặp lại. Dùng giới hạn tốc độ, quy trình xử lý tương đồng ở điểm nhạy cảm, cache policy phù hợp và kiểm thử bằng nhiều mẫu. Đừng hứa “timing constant” ở toàn bộ ứng dụng web; mạng, cache và tải máy biến thiên. Khi có thao tác mật mã nhạy cảm, dùng primitive và thư viện có biện pháp chống kênh kề phù hợp.

### 9.2. Lỗi hiển thị trong log, analytics và hỗ trợ

Hệ thống có thể đã lọc HTTP response nhưng vẫn gửi raw exception vào JavaScript error tracker hoặc công cụ hỗ trợ khách hàng. Khi tích hợp bên thứ ba:

- Chỉ thu những trường đã được cho phép; tắt việc tự thu password, form body, token, URL có query nhạy cảm.
- Áp dụng masking/sanitization **trước khi** dữ liệu rời ranh giới tin cậy; đồng thời áp dụng quyền đọc và retention tại đích.
- Với lỗi cần hỗ trợ, cung cấp `request_id` và hướng dẫn liên hệ, không yêu cầu người dùng sao chép response chứa bí mật.
- Đảm bảo bản địa hóa và email template không tự lấy `error.message` từ server như nội dung hiển thị.

### 9.3. Thông điệp lỗi có thể trở thành oracle

Một **oracle** là cơ chế trả lời giúp suy ra điều đang bị bảo vệ. Ví dụ:

```text
GET /accounts/1001 -> 404 "Không tồn tại"
GET /accounts/1002 -> 403 "Không có quyền"
GET /accounts/1003 -> 404 "Không tồn tại"
```

Người thử có thể suy ra account 1002 tồn tại. Dù không thấy dữ liệu tài khoản, đó vẫn là lộ thông tin. Cách khắc phục bao gồm phân quyền ngay trong truy vấn, trả kết quả công khai thống nhất và ngăn dò tự động. Nếu endpoint có danh sách/phân trang, cũng cần bảo đảm tổng số kết quả, offset hoặc metadata không làm lộ số lượng tài nguyên ngoài quyền.

## 10. Kiểm thử thông báo lỗi theo hành vi có thể quan sát

Đừng chỉ viết unit test rằng `message` không chứa từ `SQL`. Cần kiểm thử toàn bộ response từ góc nhìn actor thực sự có thể gửi request, kể cả header, status, body, thời gian và kết quả khi gọi lại.

| Kịch bản | Cách kiểm tra | Tiêu chí chấp nhận |
| --- | --- | --- |
| Đăng nhập với user có thật/sai password và user không có thật | So sánh status, code, thông điệp, header, redirect, độ dài; thu nhiều mẫu độ trễ | Không có khác biệt ổn định tiết lộ danh tính; rate limit phù hợp |
| Yêu cầu khôi phục tài khoản tồn tại/không tồn tại | Đo response và nội dung thông báo ở cả locale | Không xác nhận sự tồn tại; mô tả trung thực kết quả được đảm bảo |
| Đọc tài nguyên của tenant khác | Dùng actor A thử ID của tenant B và ID hoàn toàn không có | Không phân biệt theo thông tin bị cấm tiết lộ; không lộ data B |
| Quyền bị thu hồi giữa hai request | Thử lại và quan sát status/message/cache | Từ chối nhất quán theo quyền hiện tại; không lộ rule nội bộ |
| Database hoặc service bên ngoài lỗi | Mô phỏng timeout, lỗi kết nối, ràng buộc dữ liệu | Không trả SQL, hostname, secret, exception/stack; có mã tham chiếu |
| Payload chèn HTML, control character | Gửi input đặc biệt vào trường có validation | UI hiển thị an toàn, log có cấu trúc, không thực thi chuỗi |
| Lỗi proxy/gateway | Buộc timeout hoặc payload quá lớn ở tầng trước ứng dụng | Không trả trang debug, path server hoặc thông tin upstream |
| Client thay đổi ngôn ngữ | Chạy cùng request với các locale | Cùng chính sách tiết lộ và code; chỉ bản dịch khác |
| Nhiều lần gọi/rate limit | Thử các nhánh lỗi với cùng chính sách | Không tạo kênh dò mới qua 429, Retry-After hoặc quota |
| Telemetry và hỗ trợ | Tìm request ID trong công cụ support dưới role hạn chế | Thấy thông tin được quyền; không thể suy ra token/PII hoặc tenant khác |

Đối với chênh lệch thời gian, nên thử nhiều mẫu, có warm-up, phân biệt cache với service và dùng thống kê phù hợp. Kết luận “an toàn” từ một lần gọi là không có cơ sở. Với dữ liệu log, kiểm tra cả đầu ra collector và exporter, không chỉ console của ứng dụng.

### 10.1. Một bài kiểm thử cốt lõi cho API nhiều tenant

**Giả lập:**

- Tenant A có `user_A` và một tài liệu `doc_A`.
- Tenant B có `doc_B`, người dùng A không được biết sự tồn tại.
- ID `doc_X` không tồn tại.
- Client có thể tự đặt `x-request-id`, thêm header không tin cậy và đổi locale.

**Thực hiện:**

1. Gửi `GET /documents/doc_B` với phiên của A.
2. Gửi `GET /documents/doc_X` với cùng phiên.
3. So sánh response gồm status, code, thông điệp, body fields, header, redirect, cache và timing theo nhiều mẫu.
4. Lặp với ID/locale khác; kiểm tra URL và nội dung response không chứa tenant B, owner, tên tài liệu hay policy ID.
5. Dùng quyền hỗ trợ của tenant A thử tìm chi tiết qua `request_id`; kết quả phải tuân thủ phân quyền, dù ID đã biết.

**Kết quả mong đợi:** người dùng A không thu được bằng chứng về sự tồn tại của tài liệu B từ các kênh bị cấm tiết lộ. Đội vận hành được phân quyền vẫn có đủ correlation để điều tra lý do từ chối.

## 11. Tình huống thiết kế: “Thông báo càng cụ thể càng tốt?”

Một nền tảng quản lý nhân sự có hai API:

- `POST /password-reset` nhận email, gửi hướng dẫn khôi phục.
- `GET /employees/{id}` trả hồ sơ nhân viên, chỉ cho người có quyền trong đơn vị.

Nhóm sản phẩm đề xuất:

- Với reset password, hiện `Không tìm thấy email trong hệ thống` để giảm số lần người dùng nhập lại.
- Với hồ sơ nhân viên, trả `Bạn không thuộc phòng nhân sự, hãy liên hệ quản trị viên cấp vai trò HR_MANAGER`.
- Với lỗi server, trả nguyên `exception.message` để giảm thời gian debug cho bộ phận hỗ trợ.

**Hãy đánh giá đề xuất theo các câu hỏi:**

1. Một người ngoài có thể suy ra thông tin gì bằng cách lặp lời gọi reset password?
2. Vì sao thông báo hồ sơ có thể lộ thông tin ngay khi API trả 403?
3. Nhân viên hỗ trợ cần bằng chứng gì để tìm lỗi, và có cần xem stack trace trên client không?
4. Nên thiết kế phản hồi thế nào để người dùng vẫn biết cách tiếp tục?

**Gợi ý phân tích:**

- Luồng khôi phục nên cho phản hồi chung khi cần bảo vệ sự tồn tại tài khoản. Có thể hiển thị `Nếu email tương ứng với tài khoản, chúng tôi sẽ gửi hướng dẫn.` Tránh khác biệt trong status, redirect và thời gian có hệ thống. Giới hạn yêu cầu để chống lạm dụng.
- Truy cập hồ sơ cần được giới hạn theo tenant/quyền ngay từ truy vấn và policy; có thể trả `Không tìm thấy nội dung` với cùng phản hồi cho tài nguyên không có và tài nguyên không thuộc quyền. Nếu người dùng đã có quyền biết hồ sơ tồn tại nhưng không được sửa, thông điệp “Bạn không có quyền chỉnh sửa” có thể chấp nhận.
- Hỗ trợ cần `request_id`, thời điểm, service, loại thao tác và mã lỗi nội bộ đã được làm sạch. Truy cập log/trace chi tiết chỉ dành cho người có quyền điều tra; không mở qua URL hoặc mã tra cứu đơn thuần.
- Lỗi server dùng mã công khai chung và chỉ dẫn thử lại/liên hệ hỗ trợ. Kênh nội bộ ghi mã nguyên nhân và giữ bằng chứng theo chính sách. Việc hiện lỗi không bao giờ được thay thế phân quyền thực tế.

## 12. Checklist review trước khi triển khai

- [ ] Đã xác định dữ liệu nào không được tiết lộ theo từng loại người nhận và ranh giới tin cậy.
- [ ] Có danh mục `public error code`/thông điệp được duyệt; không truyền trực tiếp `exception.message`, stack hoặc dữ liệu backend.
- [ ] Đã rà soát khả năng dò sự tồn tại của tài khoản, tenant, tài nguyên và trạng thái nghiệp vụ.
- [ ] Đã thống nhất các kênh quan sát: nội dung, mã trạng thái, header, redirect, cache, thời gian và độ dài phản hồi.
- [ ] Các mã 401/403/404/409/429/5xx được sử dụng theo chính sách tiết lộ cụ thể, không tạo lỗ hổng dò thông tin.
- [ ] Thông điệp lỗi cung cấp hành động an toàn tiếp theo; không yêu cầu người dùng chia sẻ bí mật với hỗ trợ.
- [ ] UI đa ngôn ngữ, hỗ trợ công cụ đọc màn hình và escape dữ liệu đầu vào đúng ngữ cảnh.
- [ ] Phản hồi công khai và log nội bộ tách riêng; `request_id` do server tạo, không dùng làm credential.
- [ ] Log, error tracker, collector, email và hệ thống hỗ trợ đều có lọc dữ liệu, phân quyền và thời gian lưu.
- [ ] Đã kiểm thử lỗi từ DB, gateway, proxy, queue, service đối tác và các thao tác thất bại một phần.
- [ ] Khi bước xác thực/phân quyền lỗi, hệ thống không vô tình cấp quyền; có xử lý lỗi dự phòng an toàn.
- [ ] Đã kiểm thử các trường hợp người dùng thực, kẻ tấn công giả lập, tenant khác, locale khác và tình huống lặp request.

## 13. Kết luận

Thông báo lỗi là **quyết định tiết lộ thông tin** ở một ranh giới tin cậy. Một câu chữ tưởng như giúp chẩn đoán nhanh có thể xác nhận sự tồn tại của tài khoản, tài nguyên, quyền nội bộ hoặc dữ liệu nhạy cảm. Thiết kế an toàn phải tính đến cả các kênh gián tiếp như status, thời gian, header, cache và log.

Hãy xây dựng danh mục lỗi công khai có kiểm soát, phân quyền dữ liệu chẩn đoán, kiểm tra khả năng dò thông tin và luôn giữ **một hành động tiếp theo rõ ràng cho người dùng**. Khi thông báo lỗi đi cùng kiểm soát truy cập, đặc quyền tối thiểu, phòng vệ chiều sâu và cơ chế xử lý lỗi an toàn, hệ thống vừa dễ sử dụng hơn vừa giảm bề mặt tấn công.

