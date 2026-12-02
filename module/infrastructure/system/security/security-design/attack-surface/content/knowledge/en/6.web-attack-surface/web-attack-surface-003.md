# Authenticated page: trang đã xác thực trong bề mặt tấn công web

**Authenticated page** là trang hoặc chức năng web chỉ có thể truy cập sau khi người dùng được xác thực. Trang có thể hiển thị thông tin cá nhân, hồ sơ, đơn hàng, báo cáo, cấu hình, dữ liệu nghiệp vụ hoặc công cụ quản trị. Trong quản lý bề mặt tấn công, các trang này cần được kiểm kê như những điểm vào có ngữ cảnh danh tính và quyền truy cập riêng.

Một trang yêu cầu đăng nhập không tự động an toàn. Xác thực chỉ xác định người dùng hoặc principal là ai; ứng dụng vẫn phải kiểm tra người đó được phép xem hoặc thực hiện hành động nào trên từng tài nguyên. Nếu trang chỉ ẩn nút quản trị ở giao diện nhưng backend không kiểm tra quyền, người dùng có thể gọi trực tiếp route hoặc API. Nếu một phiên đăng nhập bị đánh cắp, các chức năng mà phiên đó được phép sử dụng có thể trở thành đường truy cập đến dữ liệu và hệ thống phía sau.

Vì vậy, kiểm kê authenticated page cần nhìn toàn bộ luồng: trang được mở bằng route nào, xác thực qua cơ chế nào, phiên được duy trì ra sao, trang gọi API nào, dữ liệu nào được trả về, thao tác nào có thể thực hiện và quyền được kiểm tra ở đâu. Mục tiêu là xác định rõ điểm vào, ranh giới tin cậy và tài sản có thể bị tác động khi danh tính hoặc phiên bị lạm dụng.

## Authenticated page gồm những gì?

Một trang đã xác thực thường là một phần của chức năng lớn hơn, bao gồm giao diện, route, API, thao tác và dữ liệu. Chỉ ghi URL trên thanh địa chỉ có thể bỏ sót các điểm vào phía sau.

| Thành phần | Ví dụ | Câu hỏi cần kiểm kê |
|---|---|---|
| Trang hoặc route | Hồ sơ cá nhân, lịch sử giao dịch, trang quản trị | Ai được truy cập? Trang có chứa dữ liệu nhạy cảm không? |
| API được trang gọi | API đọc hồ sơ, API cập nhật địa chỉ, API tải báo cáo | Endpoint nào được gọi? Quyền được kiểm tra ở backend ra sao? |
| Hành động nghiệp vụ | Xem, tạo, sửa, xóa, phê duyệt, xuất dữ liệu | Hành động nào làm thay đổi trạng thái hoặc tạo tác động lớn? |
| Tài nguyên dữ liệu | Hồ sơ, đơn hàng, hóa đơn, tệp, báo cáo | Người dùng có chỉ truy cập tài nguyên thuộc phạm vi của mình không? |
| Danh tính và vai trò | Khách hàng, nhân viên, quản lý, quản trị viên | Vai trò được cấp từ đâu và có thể thay đổi như thế nào? |
| Phiên đăng nhập | Cookie phiên, access token, refresh token | Phiên hết hạn, bị thu hồi và được bảo vệ như thế nào? |
| Thành phần phía sau | Database, object storage, dịch vụ nghiệp vụ | Trang có thể tác động đến hệ thống hoặc dữ liệu nào? |
| Luồng điều hướng | Redirect, callback đăng nhập, deep link | Có thể chuyển người dùng đến đích ngoài dự kiến không? |

Một trang có thể không có URL riêng cho từng thao tác. Ví dụ, nút “Xuất báo cáo” có thể gọi một API POST, tạo tác vụ nền rồi trả về đường dẫn tải tệp. Cả endpoint tạo tác vụ và endpoint tải tệp đều thuộc bề mặt cần xem xét.

## Xác thực và phân quyền là hai lớp khác nhau

**Xác thực (authentication)** xác minh danh tính. **Phân quyền (authorization)** quyết định danh tính đó được phép làm gì trên tài nguyên cụ thể. Một người dùng đăng nhập thành công vẫn có thể không được phép truy cập trang quản trị, xem hồ sơ của người khác hoặc phê duyệt giao dịch.

Các kiểm tra phân quyền thường có nhiều lớp:

- **Quyền truy cập chức năng (function-level authorization):** người dùng có được phép sử dụng chức năng này không, chẳng hạn mở trang quản trị hoặc gọi API hoàn tiền.
- **Quyền trên đối tượng (object-level authorization):** người dùng có được phép thao tác trên đúng bản ghi này không, chẳng hạn chỉ xem đơn hàng thuộc tài khoản của mình.
- **Quyền trên thuộc tính (property-level authorization):** người dùng có được đọc hoặc sửa đúng trường dữ liệu không, chẳng hạn không được tự thay đổi trạng thái phê duyệt hoặc vai trò.
- **Quyền theo ngữ cảnh:** thao tác có được phép trong trạng thái, thời điểm hoặc điều kiện nghiệp vụ hiện tại không, chẳng hạn chỉ người có thẩm quyền mới được phê duyệt giao dịch đang chờ.

Việc ẩn liên kết hoặc nút trên giao diện chỉ cải thiện trải nghiệm. Quyết định bảo mật phải được thực hiện ở phía máy chủ trên mọi request có tác động. Kiểm tra quyền cần áp dụng cả khi người dùng truy cập trực tiếp URL, gửi request thủ công hoặc sử dụng API mà giao diện không hiển thị.

## Bản đồ luồng truy cập của một trang đã xác thực

Sơ đồ sau minh họa luồng từ người dùng đến dữ liệu. Mỗi bước có thể tạo một điểm vào hoặc một ranh giới tin cậy cần được kiểm kê.

~~~mermaid
flowchart TD
    USER[Người dùng] --> LOGIN[Trang đăng nhập]
    LOGIN --> IDP[Identity Provider]
    IDP --> SESSION[Cookie / token phiên]
    SESSION --> PAGE[Authenticated page]
    PAGE --> ROUTE[Route / controller]
    ROUTE --> AUTHZ[Kiểm tra vai trò và quyền đối tượng]
    AUTHZ --> API[API nghiệp vụ]
    API --> SERVICE[Dịch vụ nghiệp vụ]
    SERVICE --> DATA[(Database / object storage)]
    PAGE --> STATIC[Tệp và tài nguyên giao diện]
    API --> AUDIT[Audit log / security event]
~~~

Khi lập bản đồ, cần ghi rõ:

1. Người dùng bắt đầu từ đâu và được chuyển đến trang bằng cơ chế nào?
2. IdP hoặc hệ thống xác thực nào phát hành danh tính và thông tin phiên?
3. Ứng dụng xác minh phiên ở lớp nào và xử lý phiên hết hạn ra sao?
4. Route và API nào được gọi khi trang tải dữ liệu hoặc thực hiện hành động?
5. Quyền được kiểm tra theo vai trò, đối tượng, thuộc tính và trạng thái nghiệp vụ như thế nào?
6. Dữ liệu được đọc hoặc thay đổi ở hệ thống nào, và sự kiện được ghi log ở đâu?

## Vì sao authenticated page vẫn là bề mặt tấn công?

Đăng nhập tạo ra một ranh giới truy cập, nhưng không loại bỏ các rủi ro sau:

- **Kiểm tra quyền không đầy đủ:** backend chỉ kiểm tra người dùng đã đăng nhập mà không xác minh quyền trên từng chức năng hoặc đối tượng.
- **Truy cập trực tiếp route:** trang quản trị hoặc trang nội bộ bị ẩn khỏi menu nhưng route vẫn có thể được truy cập.
- **IDOR / BOLA:** API dùng ID do client gửi nhưng không kiểm tra người dùng có quyền truy cập bản ghi tương ứng hay không.
- **Phiên bị đánh cắp hoặc tái sử dụng:** cookie hoặc token bị lộ qua thiết bị, trình duyệt, log, mã độc hoặc cấu hình sai.
- **CSRF:** trình duyệt tự gửi cookie phiên đến ứng dụng khi người dùng bị dụ mở một trang khác, nếu thao tác thay đổi trạng thái không có kiểm soát phù hợp.
- **XSS trong ngữ cảnh đã đăng nhập:** script không tin cậy chạy trong origin của ứng dụng có thể thực hiện hành động bằng quyền của người dùng hoặc đọc dữ liệu mà trang được phép truy cập.
- **Rò rỉ qua cache hoặc trình duyệt:** nội dung cá nhân hoặc quản trị được lưu trong cache dùng chung hoặc vẫn hiển thị sau khi đăng xuất.
- **Redirect và callback không an toàn:** luồng đăng nhập hoặc điều hướng có thể chuyển token, mã xác thực hoặc người dùng đến đích không mong muốn.
- **Chức năng xuất và tải tệp:** endpoint tải tệp có thể không áp dụng cùng kiểm tra quyền như trang hiển thị danh sách.
- **Lạm dụng nghiệp vụ:** người dùng hợp lệ có thể thực hiện quá nhiều thao tác, thay đổi thứ tự quy trình hoặc lạm dụng chức năng được cấp quyền.

Những tình huống này có thể xuất hiện ở giao diện, API, middleware, dịch vụ nền hoặc cấu hình hạ tầng. Cần theo dõi cả route và hành động phía sau thay vì chỉ kiểm tra nội dung HTML.

## Các nhóm trang đã xác thực cần kiểm kê

| Nhóm trang | Ví dụ | Điểm cần chú ý |
|---|---|---|
| Hồ sơ người dùng | Thông tin cá nhân, đổi mật khẩu, thiết bị tin cậy | Quyền đọc/sửa hồ sơ, xác minh khi thay đổi thông tin nhạy cảm |
| Trang giao dịch | Đơn hàng, thanh toán, hóa đơn, lịch sử giao dịch | Quyền theo từng đối tượng, trạng thái nghiệp vụ, dữ liệu tài chính |
| Trang quản lý nội dung | Tạo và sửa bài viết, tài liệu, tệp đính kèm | Quyền xuất bản, phân loại nội dung, kiểm soát upload |
| Trang hỗ trợ | Ticket, trao đổi với khách hàng, dữ liệu hỗ trợ | Phân tách khách hàng, quyền nhân viên hỗ trợ, dữ liệu cá nhân |
| Trang báo cáo | Dashboard, truy vấn, xuất CSV/PDF | Phạm vi dữ liệu, quyền xuất, dữ liệu tổng hợp và cache |
| Trang quản trị | Người dùng, vai trò, cấu hình, audit log | Quyền đặc quyền, phê duyệt, xác thực mạnh và giám sát |
| Trang vận hành | Job, queue, cấu hình tích hợp, tác vụ nền | Khả năng tác động hệ thống, quyền service account và log |
| Trang đối tác | Portal nhà cung cấp, API key, trạng thái tích hợp | Ranh giới tổ chức, quyền theo hợp đồng và tenant isolation |

Một trang có thể thuộc nhiều nhóm. Ví dụ, cổng hỗ trợ cho phép nhân viên xem hóa đơn vừa là trang hỗ trợ vừa xử lý dữ liệu tài chính. Khi phân loại, nên dựa vào chức năng, dữ liệu và quyền thực tế.

## Thiết kế bản ghi cho authenticated page

Để có thể đối chiếu giữa trang, API, quyền và dữ liệu, mỗi bản ghi nên có các trường sau:

| Trường | Nội dung |
|---|---|
| Page ID | Định danh ổn định trong inventory |
| Tên trang và route | Tên chức năng, path hoặc route pattern |
| Ứng dụng và môi trường | Ứng dụng, tenant, development/staging/production |
| Mức tiếp cận | Internet, nội bộ, đối tác hoặc quản trị |
| Điều kiện xác thực | IdP, loại phiên, MFA hoặc phương thức bổ sung |
| Vai trò được phép | Nhóm, role hoặc policy có thể truy cập |
| Quyền theo đối tượng | Quy tắc xác định chủ sở hữu và phạm vi bản ghi |
| Hành động | Đọc, tạo, cập nhật, xóa, phê duyệt, xuất hoặc tải tệp |
| API liên quan | Endpoint, phương thức HTTP và dịch vụ đích |
| Dữ liệu | Loại dữ liệu, mức nhạy cảm và hệ thống lưu trữ |
| Kiểm soát phiên | Cookie, token, thời hạn, thu hồi và logout |
| Kiểm soát yêu cầu | CSRF, validation, rate limit và chống replay khi phù hợp |
| Nhật ký | Sự kiện truy cập, thay đổi, xuất dữ liệu và lỗi phân quyền |
| Chủ sở hữu | Nhóm nghiệp vụ và nhóm kỹ thuật |
| Bằng chứng | Cấu hình, route, API spec, test case hoặc xác nhận chủ sở hữu |
| Ngày xác minh | Thời điểm kiểm tra gần nhất và trạng thái xác minh |

Không nhất thiết mỗi URL phải có một bản ghi riêng nếu nhiều route có cùng mô hình quyền và dữ liệu. Tuy nhiên, các chức năng có quyền khác nhau, dữ liệu khác nhau hoặc tác động khác nhau cần được tách để không che lấp rủi ro.

## Quy trình khám phá và kiểm kê authenticated page

### 1. Xác định phạm vi và vai trò thử nghiệm

Ghi rõ ứng dụng, hostname, môi trường, nhóm trang, vai trò người dùng và tài khoản kiểm thử được phép sử dụng. Xác nhận những dữ liệu và hành động nào được phép quan sát, thao tác hoặc thay đổi. Với production, ưu tiên tài khoản và dữ liệu thử nghiệm đã được phê duyệt; không sử dụng tài khoản thật của người khác hoặc truy cập dữ liệu không thuộc phạm vi.

### 2. Thu thập danh sách route và chức năng

Kết hợp các nguồn:

- Route definition, router và controller trong mã nguồn.
- Sitemap nội bộ, menu và điều hướng sau đăng nhập.
- API specification, OpenAPI document và API gateway.
- Log truy cập đã được phê duyệt và dữ liệu quan sát từ browser.
- Tài liệu nghiệp vụ, service catalog và xác nhận của chủ sở hữu.
- Các trang được phát hiện trong quá trình kiểm thử chức năng theo vai trò.

Menu chỉ cho biết các đường dẫn được hiển thị cho một vai trò. Nó không đảm bảo bao gồm route ẩn, route cũ, API chỉ được gọi từ JavaScript hoặc endpoint được dùng bởi tác vụ nền. Cần đối chiếu giao diện với route và API phía máy chủ.

### 3. Lập ma trận vai trò và quyền

Với mỗi trang hoặc hành động, xác định các vai trò được phép và quyền cần thiết. Có thể lập ma trận đơn giản:

| Chức năng | Khách hàng | Nhân viên hỗ trợ | Quản lý | Quản trị viên |
|---|---:|---:|---:|---:|
| Xem hồ sơ của mình | Có | Theo nhiệm vụ | Theo nhiệm vụ | Theo chính sách |
| Xem hồ sơ khách hàng khác | Không | Có điều kiện | Có điều kiện | Theo chính sách |
| Sửa thông tin thanh toán | Chỉ thông tin của mình | Không | Có điều kiện | Theo chính sách |
| Phê duyệt hoàn tiền | Không | Không | Có | Theo quy trình |
| Quản lý vai trò | Không | Không | Không | Có |

Đây là ma trận minh họa. Tổ chức cần định nghĩa quyền chính xác theo nghiệp vụ và nguyên tắc phân tách nhiệm vụ. Không nên gộp tất cả nhân viên vào một vai trò nếu họ có trách nhiệm khác nhau.

### 4. Lần theo API và tài nguyên phía sau

Với từng trang, ghi lại API được gọi, phương thức, tham số đối tượng, dữ liệu trả về và thao tác thay đổi trạng thái. Liên kết API với dịch vụ, database, object storage hoặc nhà cung cấp bên ngoài. Một trang có thể gọi nhiều API và một API có thể được dùng từ nhiều trang.

Đặc biệt xem xét endpoint đọc, cập nhật, xóa, xuất dữ liệu, tải tệp, thao tác hàng loạt và chức năng quản trị. Kiểm tra quyền phải nằm trên backend và áp dụng nhất quán cho cả giao diện lẫn API.

### 5. Kiểm tra phiên và điều kiện truy cập

Ghi nhận cách ứng dụng tạo, gia hạn, hết hạn và thu hồi phiên. Với cookie, xem xét thuộc tính Secure, HttpOnly và SameSite phù hợp; với token, xem xét thời hạn, audience, scope, lưu trữ và cơ chế thu hồi. Xác minh đăng xuất có vô hiệu hóa phiên phía máy chủ hoặc token theo thiết kế không, và người dùng có bị yêu cầu xác thực lại cho hành động nhạy cảm không.

### 6. Xác minh phân quyền bằng vai trò được cấp

Thử các trường hợp được phép và bị từ chối bằng tài khoản kiểm thử thuộc từng vai trò. Xác minh:

- Người dùng không đăng nhập không truy cập được trang hoặc API yêu cầu xác thực.
- Người dùng đã đăng nhập nhưng không có quyền không thể gọi trực tiếp route hoặc API đặc quyền.
- Người dùng không thể truy cập đối tượng của người khác bằng cách thay ID hoặc tham số.
- Trường dữ liệu nhạy cảm và hành động nhạy cảm được kiểm soát ở backend.
- Quyền được áp dụng nhất quán khi gọi API trực tiếp, không chỉ qua giao diện.
- Thay đổi vai trò hoặc thu hồi quyền có hiệu lực theo thời gian và cơ chế được thiết kế.

Không thử truy cập dữ liệu thật ngoài phạm vi. Có thể dùng hai tài khoản thử nghiệm và bản ghi giả lập do tổ chức cung cấp để xác minh cách ly đối tượng.

### 7. Xác minh bảo vệ dữ liệu và hành động

Kiểm tra dữ liệu cá nhân có bị trả về quá mức cần thiết không, response có chứa trường nội bộ không, trang có được cache dùng chung không, file tải xuống có kiểm tra quyền riêng không và thao tác thay đổi trạng thái có bảo vệ CSRF hoặc cơ chế tương đương không. Với chức năng xuất dữ liệu, kiểm tra giới hạn phạm vi và ghi nhận sự kiện.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Mỗi phát hiện cần có trang/route, API liên quan, vai trò thử nghiệm, điều kiện, kết quả mong đợi, kết quả thực tế, bằng chứng tối thiểu, mức tác động, chủ sở hữu và thời hạn xử lý. Phân biệt rõ phát hiện đã xác minh, giả thuyết và giới hạn kiểm tra.

## Kiểm soát bảo mật quan trọng

### Kiểm tra quyền ở phía máy chủ

Mọi request đến route hoặc API cần được xác minh danh tính và quyền phù hợp. Không dựa vào nút bị ẩn, menu không hiển thị hoặc kiểm tra JavaScript ở client. Áp dụng deny-by-default cho chức năng nhạy cảm và kiểm tra quyền trên đúng đối tượng, tenant và thuộc tính.

### Quản lý phiên

Cookie phiên nên có thuộc tính bảo vệ phù hợp, thời hạn hợp lý và cơ chế thu hồi. Tránh để session ID trong URL hoặc log. Thay đổi mật khẩu, thay đổi quyền, đăng xuất hoặc sự kiện rủi ro cao cần có chính sách xử lý phiên tương ứng. Với hành động nhạy cảm, cân nhắc xác thực lại hoặc xác nhận bổ sung.

### Chống CSRF và kiểm soát nguồn yêu cầu

Với ứng dụng dùng cookie tự động gửi theo request, áp dụng CSRF token hoặc cơ chế bảo vệ phù hợp, kiểm tra Origin/Referer khi thích hợp và đặt SameSite theo mô hình ứng dụng. Không coi CORS là biện pháp chống CSRF. Request thay đổi trạng thái không nên dùng GET.

### Phòng chống XSS và bảo vệ dữ liệu phiên

Mã hóa đầu ra theo ngữ cảnh, tránh đưa dữ liệu không tin cậy vào DOM theo cách nguy hiểm, dùng Content Security Policy như một lớp bổ sung và giảm khả năng truy cập cookie qua script bằng HttpOnly. XSS có thể tác động đến người dùng đã đăng nhập, vì vậy các trang quản trị và trang xử lý dữ liệu nhạy cảm cần được bảo vệ kỹ.

### Cache và lưu trữ phía client

Đối với trang chứa dữ liệu riêng tư, cấu hình cache phù hợp, thường là không cho shared cache lưu nội dung cá nhân. Đánh giá cache ở CDN, reverse proxy, service worker và trình duyệt. Đăng xuất nên xóa trạng thái giao diện và chấm dứt phiên theo thiết kế; việc nút Back còn hiển thị nội dung cũ cần được đánh giá theo loại dữ liệu và chính sách cache.

### Rate limit và chống lạm dụng

Giới hạn tần suất cho đăng nhập, tìm kiếm, xuất dữ liệu, gửi mã xác minh và các hành động tốn tài nguyên. Giới hạn cần tính theo danh tính, IP, thiết bị hoặc tài nguyên tùy trường hợp. Với tác vụ nhạy cảm, ghi nhận bất thường và có cơ chế xử lý phù hợp.

### Nhật ký và khả năng truy vết

Ghi nhận đăng nhập, thất bại phân quyền, thay đổi vai trò, truy cập dữ liệu nhạy cảm, xuất dữ liệu và hành động quản trị. Log nên có principal, hành động, đối tượng, kết quả, thời điểm và request correlation ID; tránh ghi token, mật khẩu hoặc nội dung dữ liệu nhạy cảm không cần thiết.

## Ví dụ: trang lịch sử đơn hàng

Một ứng dụng thương mại điện tử có trang lịch sử đơn hàng sau đăng nhập. Người dùng mở route /account/orders và giao diện gọi API lấy danh sách đơn. Khi chọn một đơn, trình duyệt gọi API chi tiết theo mã đơn hàng.

Inventory của chức năng này có thể ghi:

| Thành phần | Nội dung |
|---|---|
| Page | Lịch sử đơn hàng |
| Route | /account/orders |
| API danh sách | GET /api/orders |
| API chi tiết | GET /api/orders/{orderId} |
| Danh tính | Customer principal từ IdP |
| Quyền | Chỉ đọc đơn thuộc customer ID của phiên |
| Dữ liệu | Mã đơn, sản phẩm, địa chỉ giao hàng, trạng thái và hóa đơn |
| Hệ thống đích | Order service và database đơn hàng |
| Log | Truy cập đơn hàng, lỗi phân quyền và tải hóa đơn |

Một kiểm tra có phạm vi có thể dùng hai tài khoản thử nghiệm A và B, mỗi tài khoản có một đơn hàng giả lập riêng. Tài khoản A được phép xem đơn của A; khi A yêu cầu mã đơn của B, backend phải từ chối hoặc trả kết quả không tiết lộ sự tồn tại của bản ghi theo chính sách ứng dụng. Kiểm tra tương tự cần áp dụng cho endpoint tải hóa đơn, vì endpoint tải tệp có thể có kiểm soát riêng.

Ví dụ này cho thấy việc người dùng đã đăng nhập không đủ để cho phép mọi request. Backend cần ràng buộc đối tượng với principal hiện tại và áp dụng cùng quy tắc ở mọi API liên quan.

## Ưu tiên rủi ro của authenticated page

Khi có nhiều trang và chức năng, ưu tiên dựa trên tác động và khả năng bị lạm dụng:

- Trang quản trị, quản lý vai trò và cấu hình hệ thống.
- Trang đọc hoặc xuất dữ liệu cá nhân, tài chính, hồ sơ hoặc bí mật nghiệp vụ.
- Chức năng phê duyệt, hoàn tiền, chuyển tiền, thay đổi quyền hoặc thao tác không dễ hoàn tác.
- Endpoint tải tệp, xuất báo cáo hoặc truy vấn hàng loạt.
- Trang được truy cập bởi nhiều nhóm hoặc đối tác với quyền khác nhau.
- Chức năng dùng session dài hạn hoặc token có phạm vi rộng.
- Route cũ, trang ẩn, endpoint không có chủ sở hữu hoặc chức năng ít được giám sát.

Đánh giá cả khả năng tiếp cận, độ nhạy dữ liệu, quyền, mức độ phơi lộ, khả năng phát hiện và kiểm soát hiện tại. Một trang nội bộ vẫn có thể có rủi ro cao nếu nhiều nhân viên truy cập hoặc nếu nó cho phép quản trị hệ thống.

## Duy trì inventory khi ứng dụng thay đổi

Authenticated page và API thay đổi theo mỗi lần phát hành. Cần cập nhật inventory khi:

- Thêm route, màn hình, API hoặc hành động nghiệp vụ.
- Thay đổi vai trò, nhóm, policy hoặc cách xác thực.
- Thêm trường dữ liệu, chức năng xuất hoặc endpoint tải tệp.
- Thay đổi IdP, session, cookie, token hoặc callback.
- Chuyển backend, database, CDN hoặc dịch vụ xử lý dữ liệu.
- Ngừng trang, API hoặc vai trò nhưng vẫn còn route hoặc credential liên quan.

Có thể tích hợp kiểm kê vào review thiết kế, pull request, API specification và quy trình release. Với mỗi thay đổi, yêu cầu chủ sở hữu xác nhận route/API mới, vai trò được phép, dữ liệu xử lý và kiểm soát tương ứng. Định kỳ đối chiếu danh mục với router, API gateway, log truy cập và xác nhận của nhóm ứng dụng.

Các chỉ số hữu ích gồm số route đã xác minh, tỷ lệ route có chủ sở hữu, tỷ lệ chức năng có ma trận quyền, số endpoint không rõ mục đích, số trang quản trị công khai, số lỗi phân quyền đã xác minh và thời gian cập nhật inventory sau khi phát hành.

## Những nhầm lẫn thường gặp

- **Trang yêu cầu đăng nhập là an toàn.** Xác thực không thay thế kiểm tra quyền theo chức năng, đối tượng và thuộc tính.
- **Ẩn trang khỏi menu là đủ.** Route và API vẫn có thể được gọi trực tiếp.
- **Kiểm tra quyền ở frontend là đủ.** Backend phải xác minh mọi request có tác động.
- **Một lần kiểm tra vai trò là đủ cho mọi API.** API danh sách, chi tiết, cập nhật và tải tệp có thể cần kiểm tra quyền khác nhau.
- **Logout chỉ cần xóa giao diện.** Phiên hoặc token cần được xử lý theo thiết kế để tránh tiếp tục sử dụng.
- **CORS ngăn được CSRF.** CORS kiểm soát việc đọc phản hồi cross-origin trong trình duyệt, không thay thế CSRF protection.
- **Trang không hiển thị dữ liệu nhạy cảm thì không cần kiểm kê.** Trang vẫn có thể thay đổi quyền, kích hoạt tác vụ hoặc gọi API có tác động lớn.
- **Inventory chỉ cần lưu URL.** Cần liên kết route với API, hành động, vai trò, dữ liệu, phiên và hệ thống phía sau.

## Tự kiểm tra

1. Phân biệt authentication và authorization. Vì sao một người đã đăng nhập vẫn có thể bị từ chối truy cập một trang?
2. Function-level, object-level và property-level authorization kiểm soát những điều gì?
3. Vì sao cần kiểm kê API và endpoint tải tệp được gọi từ authenticated page?
4. Nêu các trường hợp mà session hoặc token bị lạm dụng có thể mở đường đến dữ liệu và hệ thống phía sau.
5. Vì sao CORS không thay thế được CSRF protection?
6. Những thay đổi nào trong route, vai trò, dữ liệu hoặc session cần kích hoạt cập nhật inventory?

## Kết luận

Authenticated page là điểm vào web gắn với danh tính, phiên, quyền và dữ liệu. Kiểm kê đầy đủ cần nối trang với route, API, hành động, đối tượng dữ liệu, vai trò, session và dịch vụ phía sau. Xác thực phải đi cùng phân quyền ở backend, bảo vệ phiên, chống CSRF/XSS, kiểm soát cache, giới hạn lạm dụng và ghi log. Khi inventory được cập nhật cùng thay đổi ứng dụng và được xác minh bằng các vai trò thử nghiệm có phạm vi, nhóm bảo mật có thể nhận diện các đường truy cập quan trọng và ưu tiên gia cố chính xác hơn.
