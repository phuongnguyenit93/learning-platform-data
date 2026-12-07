# Kiểm thử động thông qua giao diện của ứng dụng đang chạy

## Mục tiêu bài học

**DAST (Dynamic Application Security Testing)** đánh giá an toàn của ứng dụng **khi ứng dụng đã được triển khai và đang xử lý tương tác thực tế**. Thay vì chỉ đọc mã nguồn, công cụ gửi yêu cầu tới các giao diện mà ứng dụng cung cấp, quan sát phản hồi và tìm dấu hiệu của hành vi không an toàn. Giao diện ở đây có thể là trang web trong trình duyệt, biểu mẫu, API HTTP, luồng đăng nhập, chức năng upload hay endpoint phục vụ ứng dụng di động; không chỉ là những nút nhìn thấy trên màn hình.

Bài này thuộc chương **Cơ chế DAST** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt **SAST** (phân tích mã nguồn với Semgrep, CodeQL) và **DAST** (kiểm tra ứng dụng đang chạy, tiêu biểu là OWASP ZAP), xác minh cảnh báo, xử lý false positive và tích hợp các phép kiểm tra vào CI/CD.

Sau khi học, bạn có thể:

- Giải thích DAST kiểm thử qua **request, response, phiên đăng nhập và trạng thái ứng dụng** như thế nào.
- Phân biệt khám phá bề mặt ứng dụng, **passive scanning** và **active scanning**.
- Xây dựng luồng kiểm thử cho web UI và API, kể cả khi có JavaScript hoặc yêu cầu xác thực.
- Đọc bằng chứng DAST và đánh giá khi nào kết quả là phát hiện thật, nghi vấn hoặc do cấu hình môi trường.
- Đặt giới hạn phạm vi, dữ liệu và tải để kiểm thử an toàn.
- Phối hợp ZAP với SAST và CI/CD mà không hiểu nhầm một lượt quét thành bảo đảm an toàn tuyệt đối.

## 1. DAST nhìn ứng dụng từ bên ngoài

Hãy hình dung một ứng dụng thương mại điện tử đã chạy trên staging. Khách hàng truy cập trang tìm kiếm, gửi yêu cầu đăng nhập, xem giỏ hàng rồi tạo đơn. DAST tiếp cận những **điểm vào đang hoạt động** đó và quan sát cách hệ thống xử lý dữ liệu.

| Góc nhìn | SAST | DAST |
| --- | --- | --- |
| Đối tượng trực tiếp | Mã nguồn, cấu hình và mô hình chương trình | Ứng dụng đang chạy cùng giao diện được phép |
| Đầu vào | Repository, commit, rule, quá trình build/trích xuất | URL/API, tài khoản thử, tham số, request, phiên và dữ liệu test |
| Phân tích chính | Mẫu mã nguy hiểm và đường dữ liệu trong code | Phản hồi HTTP, cookie, header, chuyển hướng, hành vi có thể quan sát |
| Điều kiện cần | Truy cập phần mã thuộc phạm vi; một số công cụ cần build | Ứng dụng truy cập được từ scanner; target và quyền kiểm thử rõ ràng |
| Điểm mạnh | Tìm nguyên nhân trong mã, kể cả đường chưa được gọi | Phát hiện vấn đề biểu hiện trong cấu hình và hành vi runtime |
| Giới hạn | Có thể thiếu ngữ cảnh triển khai hoặc môi trường | Không tự biết toàn bộ code, database hay đường xử lý bên trong |
| Công cụ ví dụ | Semgrep, CodeQL | OWASP ZAP |

DAST thường được gọi là phương pháp **black-box** vì không đòi hỏi quyền đọc mã nguồn. Khi người kiểm thử có thêm thông tin về API, tài khoản hoặc kiến trúc, nó cũng có thể được triển khai theo hướng **gray-box**. Điều quan trọng không nằm ở nhãn black-box, mà ở việc **kết quả dựa trên hành vi quan sát qua giao diện của bản ứng dụng đã triển khai**.

**Không có finding** không chứng minh ứng dụng an toàn: có thể scanner chưa tìm được đường dẫn, chưa đăng nhập đúng vai trò, chưa tiếp cận chức năng hoặc chưa chạy kiểm tra phù hợp.

## 2. “Giao diện của ứng dụng” bao gồm những gì?

DAST tương tác với những nơi ứng dụng nhận hoặc trả dữ liệu:

| Giao diện | Ví dụ | Điều cần quan sát |
| --- | --- | --- |
| Trang HTML | Trang tìm kiếm, chi tiết sản phẩm | Nội dung trả về, việc mã hóa dữ liệu, header bảo mật |
| Biểu mẫu | Đăng nhập, cập nhật hồ sơ, tìm kiếm | Tham số, cookie, CSRF, validation, redirect |
| REST API | GET /api/items, POST /api/cart | JSON, status, xác thực, phân quyền, xử lý input |
| API khác | GraphQL, SOAP hoặc API đặc thù | Schema, operation, dữ liệu lồng nhau, cơ chế auth |
| Ứng dụng SPA | React, Vue, Angular với route phía client | API gọi qua JavaScript, trạng thái UI, hành vi động |
| WebSocket / giao thức được công cụ hỗ trợ | Sự kiện thời gian thực | Phiên, dữ liệu gửi/nhận và khả năng quan sát thực tế |
| File upload/download | Ảnh đại diện, báo cáo | Kiểu tệp, quyền truy cập, cách ứng dụng xử lý và trả nội dung |
| Luồng đa bước | Giỏ hàng, xác thực đa yếu tố, thanh toán sandbox | State, token, quyền và tác động nghiệp vụ |

Không nên suy ra rằng công cụ có thể tự động kiểm thử đầy đủ mọi loại giao diện ở trên. **Mức hỗ trợ phụ thuộc phiên bản, addon, cấu hình và cách ứng dụng được triển khai**. Nếu scanner chủ yếu làm việc qua HTTP nhưng một chức năng chỉ hoạt động qua kênh đặc thù, cần bổ sung công cụ hoặc kiểm thử phù hợp.

### Giao diện không đồng nghĩa với bề mặt trực quan

Một trang web có thể chỉ có một nút “Tra cứu”, nhưng khi bấm, trình duyệt gửi yêu cầu tới nhiều endpoint API. Ngược lại, một endpoint API nội bộ có thể không có nút bấm trong UI nhưng vẫn được gọi từ ứng dụng mobile. **Phạm vi DAST phải tính cả endpoint đang phục vụ ứng dụng**, không chỉ các URL tìm được bằng cách bấm menu.

## 3. Cơ chế hoạt động của một lượt DAST

Một lượt quét được kiểm soát thường có các bước:

~~~mermaid
flowchart TD
    A["Xác nhận quyền, URL, môi trường và giới hạn"] --> B["Khởi chạy ứng dụng staging và kiểm tra health"]
    B --> C["Tạo phiên và dữ liệu thử"]
    C --> D["Khám phá giao diện: crawl, API spec, luồng đã biết"]
    D --> E["Quan sát request/response và passive scan"]
    E --> F{"Có cho phép active scan?"}
    F -->|Không| H["Tổng hợp bằng chứng và độ phủ"]
    F -->|Có, trong phạm vi| G["Gửi phép thử chủ động với giới hạn"]
    G --> H
    H --> I["Xác minh phát hiện, false positive và rủi ro"]
    I --> J["Sửa, kiểm thử hồi quy và báo cáo CI/CD"]
~~~

Các giai đoạn này **khác nhau về mức độ tương tác**:

1. **Chuẩn bị:** định nghĩa phạm vi được phép, dữ liệu giả, tài khoản thử, tốc độ và điều kiện dừng.
2. **Khám phá:** thu thập đường dẫn và tham số bằng các liên kết, biểu mẫu, tài liệu API hoặc luồng sử dụng hợp lệ.
3. **Quan sát thụ động:** phân tích HTTP message đã được thu thập để nhận biết cấu hình hoặc phản hồi đáng chú ý.
4. **Kiểm tra chủ động:** gửi thêm request thử nghiệm để quan sát phản ứng khi đầu vào hoặc trạng thái thay đổi; chỉ thực hiện khi đã được phê duyệt.
5. **Xác minh và xử lý:** xem bằng chứng, khả năng tái hiện, tác động, mức chắc chắn và nguyên nhân kỹ thuật.

**Passive scan không đồng nghĩa với không phát sinh lưu lượng cho toàn bộ job.** Bản thân bước phân tích thụ động không cần gửi payload chủ động, nhưng **spider/crawler dùng để thu thập request vẫn tạo lưu lượng HTTP**; nếu sử dụng trình duyệt tự động thì còn có thể kích hoạt các hành vi do JavaScript thực hiện.

## 4. Đơn vị quan sát của DAST: HTTP request và response

Khi một người dùng gửi truy vấn tìm kiếm, scanner có thể quan sát một request:

~~~http
GET /search?q=training HTTP/1.1
Host: staging-shop.example.test
Accept: text/html
Cookie: session=REDACTED_TEST_SESSION
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html>
  <body>
    <p>Kết quả cho: training</p>
  </body>
</html>
~~~

Đây là ví dụ giả định; hostname dùng miền **.test** dành cho minh họa và không phải target cần quét. Từ cặp request/response, người đọc có thể rút ra:

- **Đường dẫn** /search và **tham số** q là điểm vào mà scanner có thể kiểm thử.
- **Cookie phiên** quyết định máy chủ nhận diện user nào; không được ghi token thật vào tài liệu hoặc log chia sẻ rộng rãi.
- **Status 200** cho biết request đã được xử lý ở mức giao thức, **không** chứng minh chức năng an toàn.
- **Content-Type** giúp xác định cách trình duyệt xử lý dữ liệu trả về.
- **HTML phản hồi** có thể chứa lại dữ liệu đầu vào; việc phản chiếu chuỗi không tự nó chứng minh XSS.

Một request khác có thể gửi JSON:

~~~http
POST /api/cart/items HTTP/1.1
Host: staging-shop.example.test
Content-Type: application/json
Authorization: Bearer REDACTED_TEST_TOKEN

{"productId":"test-product-01","quantity":1}
~~~

Trường hợp này có **thay đổi trạng thái** giỏ hàng. Scanner hoặc crawler không được mặc định coi mọi POST là vô hại. Nếu gửi lại nhiều lần, số lượng hàng hoặc số bản ghi có thể thay đổi. Vì thế, với chức năng thay đổi dữ liệu, phải dùng tài khoản riêng, fixture có thể dọn dẹp và giới hạn tổng request.

### Cần đọc gì trong phản hồi?

| Tín hiệu | Cách diễn giải có ích |
| --- | --- |
| Status 200, 201, 204 | Thao tác có thể thành công, cần kiểm tra nội dung và trạng thái |
| Status 301, 302, 307, 308 | Có redirect; kiểm tra đích có nằm trong phạm vi hay không |
| Status 401 | Chưa xác thực hoặc xác thực không hợp lệ; có thể mất session |
| Status 403 | Không có quyền theo kiểm tra tại endpoint; cần thử đúng role và luồng |
| Status 429 | Có giới hạn tốc độ; giảm tốc và tuân thủ Retry-After khi có |
| Status 5xx | Có lỗi phía server hoặc tầng trung gian; cần xác minh tính lặp lại và tác động |
| Set-Cookie | Kiểm tra các thuộc tính như Secure, HttpOnly, SameSite theo chức năng |
| Header bảo mật | Kiểm tra cấu hình phù hợp như CSP, HSTS trong bối cảnh HTTPS |
| Body/JSON | Kiểm tra dữ liệu được phản hồi, cấu trúc lỗi và các thông tin nhạy cảm |

Không đưa ra kết luận bảo mật chỉ từ **một mã trạng thái**: một HTTP 403 không bảo đảm mọi endpoint đều kiểm soát quyền đúng; một HTTP 500 cũng có thể do ứng dụng bị lỗi thông thường, không nhất thiết là lỗ hổng.

## 5. Khám phá đường dẫn trước khi kiểm tra

DAST chỉ có thể kiểm tra những giao diện mà scanner **biết đến và có khả năng tiếp cận**. Do đó, bề mặt khám phá được quyết định đáng kể đến giá trị kết quả.

### 5.1. Crawl từ liên kết và biểu mẫu

Một crawler truyền thống thường bắt đầu từ URL được chỉ định, theo các liên kết và biểu mẫu phù hợp trong phạm vi. Nó có thể tìm các đường dẫn như:

~~~text
/
/products
/products/123
/search?q=training
/login
/account/profile
~~~

Những hạn chế dễ gặp:

- Đường dẫn không xuất hiện trong liên kết HTML không được phát hiện.
- Trang cần đăng nhập có thể trả về form login thay vì nội dung nghiệp vụ.
- Một ứng dụng SPA có thể tạo đường dẫn khi JavaScript chạy; crawler HTML đơn giản sẽ bỏ sót.
- Những luồng cần nhiều thao tác hoặc token chống CSRF không dễ tự khám phá.
- Endpoint quản trị, API nội bộ và phiên bản API cũ có thể không nằm trong điều hướng thông thường.

### 5.2. Khám phá bằng trình duyệt và JavaScript

Với SPA, cần mô phỏng hoặc ghi lại các hành động của trình duyệt trong môi trường có quyền kiểm thử. OWASP ZAP có các cơ chế/addon phục vụ khám phá ứng dụng động, trong đó có **AJAX Spider**; chức năng thực tế phụ thuộc cài đặt và phiên bản công cụ.

Trình duyệt tự động có thể kích hoạt:

- Fetch/XHR tới API sau khi trang tải xong.
- Đăng nhập, lấy token mới, cập nhật trạng thái phiên.
- Gửi biểu mẫu hoặc nhấn nút thay đổi dữ liệu.
- Điều hướng sang miền bên thứ ba.

Vì vậy, **không nên chạy crawler JavaScript không giới hạn trên production**. Chọn trước các luồng cho phép và đặt giới hạn thao tác, dữ liệu và thời gian.

### 5.3. Nhập đặc tả API và bổ sung URL đã biết

Với API, tài liệu như **OpenAPI** có thể cung cấp các route, method, tham số và schema mà crawler HTML không tìm thấy. Một số công cụ hỗ trợ import OpenAPI, GraphQL hoặc các đặc tả tương ứng.

Nhập một API spec không có nghĩa scanner đã truy cập thành công tất cả endpoint:

1. Kiểm tra base URL trỏ tới staging được phép, không phải production ngoài kế hoạch.
2. Cấp tài khoản/token thử cho các operation cần xác thực.
3. Chuẩn bị dữ liệu prerequisite: mã sản phẩm, đơn hàng thử, tenant phù hợp.
4. Kiểm tra request nào thực sự được gửi, request nào nhận 401/403 hoặc lỗi schema.
5. Loại chức năng phá hủy và giao dịch thật khỏi thử nghiệm chủ động.

### Kết quả khám phá nên được đo

| Thước đo | Ý nghĩa |
| --- | --- |
| Số URL/route trong phạm vi đã biết | Quy mô bề mặt dự kiến |
| Số URL/route được crawler tìm thấy | Độ phủ khám phá sơ bộ |
| Số request thành công theo vai trò | Có đi qua phiên và ranh giới quyền không? |
| Số operation trong OpenAPI được gọi hợp lệ | Phần API scanner thực sự chạm đến |
| Số URL trả 401/403/redirect ngoài phạm vi | Điểm cần cải thiện auth hoặc cấu hình |
| Số luồng nghiệp vụ đặc biệt được kiểm tra | Độ phủ chức năng quan trọng ngoài việc đếm URL |

Không phải đếm URL càng nhiều là càng tốt: một API có nhiều giá trị tham số sinh hàng nghìn URL khác nhau nhưng vẫn chỉ kiểm tra một loại hành vi.

## 6. Passive scanning và active scanning

Đây là hai cơ chế cần phân biệt rõ trước khi cấu hình ZAP:

| Khía cạnh | Passive scanning | Active scanning |
| --- | --- | --- |
| Nguyên tắc | Phân tích message đã quan sát | Gửi thêm request hoặc payload thử nghiệm |
| Cần tương tác thêm? | Bản thân passive analyzer không chủ động gửi test | Có |
| Ví dụ tín hiệu | Header thiếu, cookie attribute, lỗi cấu hình lộ ra qua response | Kiểm tra cách ứng dụng phản ứng với thay đổi đầu vào |
| Rủi ro vận hành | Thấp ở khâu phân tích; nhưng crawler/traffic nguồn vẫn có tác động | Có thể tạo tải, thay đổi dữ liệu, kích hoạt xử lý nền |
| Quyền thực hiện | Vẫn cần quyền quan sát và crawl target | Cần phạm vi và mức phép thử chủ động được phê duyệt rõ |
| Khả năng kết luận | Hạn chế bởi phản hồi sẵn có | Có thêm bằng chứng runtime nhưng vẫn có false positive/negative |

### 6.1. Ví dụ passive: thuộc tính cookie

Giả sử một API trả:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=REDACTED_TEST_SESSION; Path=/; HttpOnly
~~~

Cookie này không có thuộc tính **Secure** trong ví dụ. Scanner có thể đưa ra cảnh báo. Người triage cần kiểm tra:

- Cookie này có dùng cho **phiên nhạy cảm** không?
- URL được phục vụ qua HTTPS? Có reverse proxy hoặc gateway gắn/sửa thuộc tính cookie trước khi tới trình duyệt không?
- Dữ liệu phản hồi trong báo cáo là quan sát ở tầng nào của hệ thống?
- Có cùng vấn đề ở môi trường phát hành hay chỉ staging?

Nếu đây là cookie xác thực được gửi cho trình duyệt qua HTTPS và không có Secure ở đường phản hồi thực, việc bổ sung thuộc tính Secure thường là hướng khắc phục phù hợp. Nhưng **một cảnh báo cookie không chứng minh đã xảy ra đánh cắp phiên**.

### 6.2. Ví dụ active: kiểm tra xử lý dữ liệu đầu vào

Với endpoint tìm kiếm, scanner có thể thay đổi giá trị tham số thử nghiệm, quan sát phản hồi và so sánh cách ứng dụng xử lý dữ liệu bất thường. Những dấu hiệu như dữ liệu đầu vào xuất hiện ở vị trí không được mã hóa, lỗi máy chủ bất thường hoặc hành vi không đúng có thể dẫn tới cảnh báo cần xác minh.

Một thử nghiệm mang tính **thăm dò** chưa đủ kết luận khai thác. Ví dụ:

- Một giá trị được phản chiếu trong HTML có thể đã được mã hóa đúng và **không tạo XSS**.
- Một lỗi database có thể phản ánh lỗi xử lý đầu vào nhưng không tự chứng minh có **SQL injection**.
- Chỉ thấy hành vi khác nhau giữa hai request không tự chứng minh **bypass phân quyền**.

Cần đọc request, response, ngữ cảnh trang, loại dữ liệu, mức tin cậy và cách tái hiện phù hợp. Không sử dụng payload phá hủy hoặc dữ liệu khách hàng thật để “chứng minh” một cảnh báo.

## 7. Xác thực, phiên và phân quyền ảnh hưởng độ phủ

Một scanner không đăng nhập thường chỉ thấy trang công khai. Tuy nhiên, lỗ hổng có thể nằm trong giỏ hàng, quản lý tài khoản, báo cáo hoặc API dành riêng cho từng role. Để kiểm thử hợp lệ, cần chuẩn bị **danh tính thử nghiệm** và kiểm soát phiên.

### 7.1. Các trạng thái cần xét

| Trạng thái | Phạm vi chức năng thường thấy | Kiểm tra hữu ích |
| --- | --- | --- |
| Anonymous | Trang công khai, đăng nhập, đăng ký | Header, input công khai, redirect, thông tin lộ ra |
| User A | Hồ sơ, đơn hàng của tenant/user A | Phân quyền và chỉ truy cập dữ liệu A được phép |
| User B | Hồ sơ, đơn hàng khác A | Đối chiếu ranh giới sở hữu giữa A/B với dữ liệu giả |
| Staff / Admin thử | Chức năng quản trị được duyệt | Kiểm tra chính sách quyền, không thao tác dữ liệu thật |
| Phiên hết hạn | Endpoint yêu cầu đăng nhập | Xử lý 401/redirect, không được tiếp tục với quyền cũ |

Để xác minh quyền, thường cần ít nhất hai tài khoản thử có quan hệ khác nhau, không đơn giản chỉ đổi giá trị ID bằng một tài khoản có toàn quyền.

### 7.2. Giữ phiên cho scanner

Trong ứng dụng thực tế, xác thực có thể gồm cookie session, Bearer token, CSRF token, OAuth/OIDC hoặc MFA. ZAP và công cụ điều phối có thể cần cấu hình **context, user, phương thức xác thực, phát hiện trạng thái logged-in/logged-out**, cùng cách làm mới token khi cần.

Những lỗi cấu hình phổ biến:

- Token hết hạn, toàn bộ request về login nhưng job vẫn báo thành công.
- Scanner bỏ qua CSRF token, nhận nhiều HTTP 403 và không tới nghiệp vụ.
- Dùng tài khoản admin để quét mọi thứ, không thấy lỗi phân quyền của role thấp.
- Chia sẻ một tài khoản giữa nhiều job, tự khóa hoặc ghi đè trạng thái.
- Sau đăng nhập, ứng dụng redirect sang IdP của bên thứ ba ngoài phạm vi được duyệt.

**Không bỏ qua 401/403 như nhiễu thông thường.** Cần xác minh liệu request bị chặn đúng theo kỳ vọng hay vì scanner mất phiên. Không nên đưa username/password hoặc token thật vào file cấu hình được commit; sử dụng secret store và dữ liệu test riêng.

### 7.3. Luồng nghiệp vụ có trạng thái

Thử một API thêm sản phẩm vào giỏ có thể cần một session hợp lệ, một product ID tồn tại và số lượng hợp lệ. Nếu scanner gửi request ngẫu nhiên không có trạng thái, kết quả chỉ phản ánh **đường lỗi nhập liệu**, không bao phủ chức năng mua hàng thật.

Một kế hoạch hợp lý là:

1. Tạo tenant và tài khoản thử.
2. Đăng nhập qua luồng được phê duyệt.
3. Tạo hoặc chọn dữ liệu fixture phù hợp.
4. Thực hiện request hợp lệ để khẳng định chức năng hoạt động.
5. Chạy phép kiểm tra đã duyệt và theo dõi tác động.
6. Xóa dữ liệu thử hoặc reset môi trường theo runbook.

Đừng tự động thực hiện bước thanh toán thật, gửi SMS/email tới người dùng hoặc xóa tài khoản production.

## 8. Bối cảnh triển khai tạo ra những phát hiện DAST khác SAST

DAST kiểm tra tổ hợp **mã ứng dụng + cấu hình deploy + middleware + dữ liệu và trạng thái runtime**.

| Thành phần | Ví dụ nguy cơ chỉ rõ khi chạy | Vì sao SAST có thể chưa đủ |
| --- | --- | --- |
| API gateway / reverse proxy | Header bảo mật thiếu hoặc cấu hình sai | Cấu hình production có thể nằm ngoài repository ứng dụng |
| Session và cookie | Cookie phát hành thiếu thuộc tính phù hợp | Có thể được thiết lập hoặc ghi đè tại gateway |
| TLS và redirect | Chuyển hướng HTTP sang HTTPS sai, endpoint khác scheme | Phụ thuộc ingress, CDN, certificate và routing |
| Cấu hình debug / lỗi | Response làm lộ stack trace hoặc thông tin không cần thiết | Chỉ xuất hiện với profile, dữ liệu hoặc trạng thái runtime |
| Phân quyền | Một role thực tế truy cập sai tài nguyên | Phụ thuộc tài khoản, tenant, data state và service |
| Tương tác dịch vụ | Xử lý input qua nhiều backend gây lỗi | Có thể phụ thuộc phiên bản đang triển khai hoặc dữ liệu thật |

Điều đó **không có nghĩa DAST luôn thấy toàn bộ nguyên nhân**. Ví dụ nếu phát hiện header bảo mật thiếu, cần xác định cấu hình nằm ở Spring, nginx, API gateway hay CDN trước khi sửa. Nếu phát hiện dấu hiệu SQL injection, cần đọc mã và query hoặc chạy kiểm thử phù hợp để xác nhận nguyên nhân.

## 9. Giới hạn, quyền và môi trường kiểm thử an toàn

DAST gửi request đến dịch vụ đang hoạt động, nên phải tuân thủ **quyền kiểm thử**. Việc nhìn thấy hostname trong source, DNS hoặc trang HTML không đồng nghĩa có quyền quét hostname đó.

### 9.1. Phạm vi cần ghi cụ thể

- **Scheme/host/port**: ví dụ HTTPS trên một hostname staging xác định.
- **Đường dẫn và phương thức**: GET/POST được phép ở chức năng nào.
- **Môi trường và thời gian**: staging/test cô lập; cửa sổ đã thống nhất.
- **Danh tính**: tài khoản và role thử nghiệm, tenant riêng.
- **Loại phép thử**: crawl, passive, active và các rule bị loại trừ.
- **Ngân sách**: RPS, concurrency, số request tối đa, timeout, retry.
- **Dữ liệu và hành động bị cấm**: thanh toán thật, gửi thông báo, xóa dữ liệu hoặc API của đối tác không được phép.
- **Người phê duyệt và đầu mối dừng quét**.

### 9.2. Redirect và tài nguyên bên ngoài

Một luồng login có thể chuyển hướng tới miền IdP; trang thanh toán có thể trỏ tới API của nhà cung cấp; CDN có thể dùng hạ tầng đa tenant. Scanner phải **dừng khám phá hoặc gửi thử nghiệm tại ranh giới chưa được phê duyệt**, kể cả khi URL đó được ứng dụng tham chiếu.

Nên tách phần:

1. Giao diện tổ chức sở hữu và được phép kiểm thử.
2. Dịch vụ bên thứ ba chỉ quan sát tích hợp từ ứng dụng.
3. Sandbox của nhà cung cấp được phê duyệt riêng, nếu có.

Không tự mở rộng phạm vi từ một URL redirect hoặc wildcard sang IP, subdomain và hạ tầng khác.

### 9.3. Các điều kiện dừng

| Tín hiệu | Phản ứng an toàn |
| --- | --- |
| Scanner chạm host hoặc endpoint ngoài phạm vi | Dừng/giới hạn ngay, rà log và thông báo chủ sở hữu |
| Nhiều HTTP 429 hoặc Retry-After | Giảm tốc/tạm dừng; không tăng worker |
| 5xx hoặc p95 latency tăng bất thường | Giảm tải, kiểm tra metrics, dừng nếu kéo dài |
| CPU, database connection hoặc queue vượt giới hạn | Dừng theo runbook để bảo vệ dịch vụ |
| Có giao dịch thật, thay đổi dữ liệu ngoài dự kiến hoặc khóa tài khoản | Dừng ngay và xử lý theo quy trình sự cố |
| Hết tổng request, thời gian hoặc ngân sách | Kết thúc và ghi rõ mức độ quét chưa hoàn tất |

Giới hạn concurrency khác giới hạn RPS. Với nhiều scanner hoặc nhiều runner, mỗi job tự giới hạn 2 RPS vẫn có thể cộng dồn quá mức. Cần scheduler chung hoặc chạy tuần tự.

## 10. Thực hành định hướng với OWASP ZAP

**OWASP ZAP** là một proxy và nền tảng kiểm thử bảo mật web. Nó có thể quan sát lưu lượng khi trình duyệt hoặc ứng dụng gửi request qua proxy, khám phá URL, thực hiện passive scanning và những phép active scanning được cấu hình.

### 10.1. Quan sát bằng proxy trong môi trường thử nghiệm

Một luồng thao tác hợp lý:

1. Khởi chạy **ứng dụng staging** và kiểm tra health.
2. Mở ZAP hoặc môi trường runner có tích hợp ZAP; chỉ cấu hình proxy cho **trình duyệt/tài khoản thử**.
3. Đăng nhập bằng danh tính test; thực hiện các chức năng đã được phê duyệt.
4. Quan sát cây site, request, response, cookie và header.
5. Xem các cảnh báo passive và xác nhận URL/role tương ứng.
6. Nếu được phép, thực hiện crawl hoặc active scan **có giới hạn** lên đúng context.
7. Xuất báo cáo, lưu bằng chứng đã loại dữ liệu nhạy cảm và dọn môi trường.

Đối với lưu lượng HTTPS đi qua proxy, việc quan sát nội dung yêu cầu trình duyệt hoặc client thử nghiệm tin cậy CA của proxy theo quy trình phù hợp. **Không cài CA kiểm thử trên máy người dùng thật**, không vô hiệu hóa TLS verification rộng rãi và không sử dụng phiên người dùng production để quét.

### 10.2. Ví dụ khái niệm lệnh baseline

Một số bản phân phối ZAP cung cấp script **zap-baseline.py** để spider một target và phân tích passive findings, rồi xuất báo cáo. Ví dụ minh họa:

~~~bash
# CHỈ MINH HỌA: thay host bằng staging có quyền kiểm thử.
# Cần kiểm tra ZAP CLI/phiên bản, mạng và nơi lưu báo cáo trước khi chạy.
zap-baseline.py -t https://staging-shop.example.test -r zap-report.html
~~~

Lệnh trên chỉ có ý nghĩa trong môi trường đã cài script và có thể truy cập target. Host **example.test** là tên giả định. **Baseline không đồng nghĩa “không có lưu lượng”**: bước spider vẫn gửi request. Đồng thời, baseline scan không tương đương một lượt active scan đầy đủ. Tùy phiên bản và chính sách của tổ chức, có thể sử dụng **ZAP Automation Framework** để cấu hình context, crawling, xác thực, passive/active scanning và báo cáo.

### 10.3. Định nghĩa chính sách quét trước khi chạy

Manifest sau là **mẫu quản trị nội bộ**, không phải cấu hình mà ZAP tự hiểu. Pipeline hoặc người vận hành phải ánh xạ các giá trị này vào công cụ theo phiên bản hiện dùng.

~~~yaml
test_plan:
  application: demo-shop
  environment: isolated-staging
  owner: shop-platform
  approval: SEC-DAST-EXAMPLE
  target:
    scheme: https
    host: staging-shop.example.test
    allowed_paths: ["/", "/search", "/api/products", "/api/cart"]
    excluded_paths: ["/api/payment/live", "/admin/delete"]
    follow_redirects_outside_scope: false

  identity:
    role: test-customer
    account_source: ci-secret-store
    data_scope: synthetic-tenant

  discovery:
    sources: [browser-recorded-flow, approved-openapi]
    javascript_crawl: "only-approved-user-flows"

  scanning:
    passive: true
    active: "requires-separate-approval"
    max_requests_per_second: 2
    max_in_flight: 2
    max_total_requests: 500
    max_duration_minutes: 15

  stop_if:
    - out_of_scope_request
    - unexpected_real_transaction
    - service_health_regression

  reports:
    evidence: redact-secrets
    include_coverage: true
    retention: follow-organization-policy
~~~

Mẫu chỉ mô tả **ý định kiểm thử**. Không nên dùng một khóa YAML chưa được tool hỗ trợ rồi giả định nó bảo đảm giới hạn request. Phải xác minh bằng log/gateway rằng scanner đã thực sự tuân thủ phạm vi và hạn mức.

## 11. Đọc và kiểm chứng một cảnh báo DAST

Giả sử ZAP báo một cookie phiên thiếu thuộc tính Secure trên staging. Một ticket kiểm chứng nên chứa:

~~~text
Tool           : OWASP ZAP
Environment    : staging
Target         : https://staging-shop.example.test/account
Rule           : Cookie without Secure attribute (minh họa)
Request        : GET /account với test session
Response       : Set-Cookie: session=REDACTED; Path=/; HttpOnly
Observed role  : test-customer
Status         : Needs verification
Evidence       : request/response đã ẩn bí mật, thời gian, bản deploy
~~~

Quy trình kiểm chứng:

1. **Xác nhận vị trí:** hostname, path, môi trường và thời gian có đúng phạm vi không?
2. **Đọc bằng chứng:** response có thực sự phát hành cookie nhạy cảm thiếu Secure không, hay chỉ là cookie chức năng không liên quan?
3. **Xác minh đường phục vụ:** request có qua CDN, ingress, reverse proxy hoặc gateway đang thay đổi header không?
4. **Đánh giá rủi ro:** cookie dùng cho phiên gì, client có thể gửi qua kết nối không được bảo vệ trong cấu hình thực tế không?
5. **Chỉ định nơi sửa:** ứng dụng, middleware hay tầng gateway phải đặt thuộc tính đúng?
6. **Tái kiểm tra:** phát hành bản sửa trên staging, dùng phiên thử mới và đọc lại phản hồi thực.
7. **Ghi trạng thái:** true positive, false positive, needs information, duplicate hoặc accepted risk, có owner và bằng chứng.

### Hai cảnh báo DAST dễ gây nhầm lẫn

**Cảnh báo phản chiếu dữ liệu:** ứng dụng trả lại chuỗi người dùng trong HTML. Điều đó **không tự động là XSS** nếu dữ liệu được escape và trình duyệt không diễn giải như mã thực thi. Cần xem ngữ cảnh HTML/attribute/JavaScript và cách render.

**Cảnh báo response lỗi:** một request thử nghiệm trả HTTP 500. Đó là dấu hiệu cần điều tra nhưng chưa đủ chứng minh SQL injection hoặc thông tin nhạy cảm đã bị lộ. Nên xem log ứng dụng, điều kiện gây lỗi và khả năng tái hiện có kiểm soát.

### False positive và false negative

- **False positive:** cảnh báo mô tả một điều kiện nhưng chứng cứ cho thấy điều kiện đó không xảy ra ở đường phục vụ được kiểm tra.
- **True positive:** điều kiện được quan sát và xác minh đúng; mức ưu tiên còn tùy tác động/khả năng khai thác.
- **False negative:** tồn tại vấn đề nhưng scanner không phát hiện, chẳng hạn do thiếu đăng nhập, thiếu rule hoặc không tới được API.
- **Needs information:** chưa có đủ bằng chứng để kết luận.

Không dùng “scanner báo High” như một kết luận tự động. Hãy phân biệt **độ nghiêm trọng do rule gán** với **rủi ro sau khi xác minh** và chủ sở hữu chịu trách nhiệm xử lý.

## 12. Gắn DAST vào CI/CD mà không phá môi trường

Một pipeline DevSecOps có thể kết hợp phân tích tĩnh và động theo thứ tự:

~~~mermaid
flowchart LR
    PR["Commit/PR"] --> SAST["Semgrep / CodeQL"]
    SAST --> BUILD["Build và kiểm thử chức năng"]
    BUILD --> DEPLOY["Deploy vào staging cô lập"]
    DEPLOY --> HEALTH["Health check, fixture, test accounts"]
    HEALTH --> DAST["ZAP: khám phá + passive; active nếu duyệt"]
    DAST --> REVIEW["Báo cáo finding và độ phủ"]
    REVIEW --> GATE["Quyết định theo security policy"]
~~~

Mỗi bước cần kiểm soát đầu vào và lỗi:

| Giai đoạn | Kiểm tra quan trọng |
| --- | --- |
| Trước deploy | SAST chạy đúng commit, không thiếu module; build và test cơ bản hoàn thành |
| Triển khai | Dùng staging/preview được phê duyệt, không trỏ nhầm tới production |
| Chuẩn bị DAST | Health đạt, dữ liệu giả có sẵn, tài khoản thử hợp lệ và không bị khóa |
| Khám phá | URL và API thuộc phạm vi; có log để đo độ phủ |
| Passive scan | Thu nhận và phân tích response; ghi cả trạng thái crawler |
| Active scan | Chỉ bật trên phạm vi, profile, thời gian và ngân sách đã duyệt |
| Kết thúc | Lưu báo cáo đã ẩn dữ liệu nhạy cảm, tỷ lệ quét hoàn thành và lý do dừng |
| Gate | Không coi job timeout/không đăng nhập được là pass bảo mật |

### Các trạng thái cần phân biệt

- **Scan completed, findings found:** hoàn thành trong phạm vi và có cảnh báo cần triage.
- **Scan completed, no findings:** hoàn thành phạm vi và rule đã chạy nhưng không thấy vấn đề; không đồng nghĩa bảo đảm an toàn.
- **Scan incomplete:** thiếu URL, role, thời gian hoặc ngân sách; cần ghi độ phủ thực tế.
- **Scan failed:** lỗi mạng, cấu hình, token, ZAP hoặc môi trường; không được ghi thành pass.
- **Scan stopped for safety:** dừng do sức khỏe dịch vụ, vượt phạm vi hoặc tác động dữ liệu; cần xử lý trước khi thử lại.

Có thể ưu tiên một lượt khám phá/passive nhẹ sau deploy, kết hợp active scanning theo lịch hoặc ở staging được phê duyệt. Không có quy tắc chung rằng mọi pull request phải chạy active scan đầy đủ.

## 13. Bài tập tình huống

Một hệ thống demo-shop đã deploy trên staging:

- Trang công khai: /, /products và /search.
- Người mua đăng nhập: /account và /api/cart.
- Người quản trị thử: /admin/reports.
- Trang thanh toán chuyển hướng sang tên miền nhà cung cấp dịch vụ.
- Mã nguồn có phần backend Java/Spring và frontend TypeScript, được quét bởi Semgrep/CodeQL.

Người vận hành chạy ZAP spider từ trang chủ mà **không đăng nhập**. Báo cáo không có finding nghiêm trọng nhưng chỉ thấy 12 URL công khai.

**Câu hỏi 1:** Có thể kết luận DAST đã kiểm thử toàn ứng dụng không?

**Trả lời:** Không. Chưa có bằng chứng về độ phủ trang tài khoản, giỏ hàng, chức năng admin và luồng yêu cầu role khác nhau. Cần ghi **unauthenticated crawl** và phạm vi URL/role thực tế.

**Câu hỏi 2:** Làm thế nào mở rộng độ phủ an toàn?

**Trả lời:** Thêm account thử cho user và admin theo quyền được duyệt, cấu hình xác thực/session, import OpenAPI nếu phù hợp, ghi lại luồng browser cần thiết, chuẩn bị dữ liệu giả và chạy với giới hạn request.

**Câu hỏi 3:** Có nên cho ZAP tự động theo redirect tới miền nhà cung cấp thanh toán không?

**Trả lời:** Không, trừ khi đã có phê duyệt riêng từ nhà cung cấp và phạm vi rõ ràng. Dừng ở ranh giới, dùng sandbox thanh toán nếu hợp lệ và kiểm tra phần tích hợp do tổ chức quản lý.

**Câu hỏi 4:** ZAP báo thiếu Secure trên cookie phiên tại /account. Nên sửa ở đâu?

**Trả lời:** Trước tiên xác minh cookie/session và cặp request-response trên đúng staging. Xem nơi cookie được tạo hoặc sửa tại Spring, ingress, reverse proxy hoặc gateway. Sửa tầng chịu trách nhiệm và kiểm tra lại qua trình duyệt/proxy.

**Câu hỏi 5:** Semgrep/CodeQL báo một đoạn xử lý input nguy hiểm, nhưng ZAP không tìm thấy vấn đề ở /search. Kết luận?

**Trả lời:** Hai kết quả không loại trừ nhau. Có thể DAST chưa chạm đúng đường xử lý, môi trường đã cấu hình khác, hoặc SAST báo một đường dữ liệu chưa khả thi. Cần đối chiếu commit, version triển khai, luồng request, source/sink và thử nghiệm hợp lệ trước khi quyết định.

## 14. Checklist trước, trong và sau lượt DAST

**Trước khi chạy**

- [ ] Có quyền kiểm thử, chủ sở hữu, môi trường và phạm vi host/port/path/method rõ ràng.
- [ ] Ứng dụng đang chạy đúng phiên bản cần kiểm tra; health và chức năng nền hoạt động.
- [ ] Tài khoản, role, tenant và dữ liệu thử phù hợp; không dùng phiên người dùng thật.
- [ ] Đã liệt kê luồng có trạng thái, API ngoài menu và endpoint không được quét.
- [ ] Có giới hạn tốc độ, số request đồng thời, thời gian, số request tổng và cách dừng.

**Trong khi chạy**

- [ ] Đã phân biệt traffic crawler/browser với passive scanning và active scanning.
- [ ] Redirect và URL ngoài phạm vi không bị tự động thêm vào target.
- [ ] Theo dõi HTTP 401/403/429/5xx, p95 latency, tài nguyên và tác động dữ liệu.
- [ ] Kiểm tra session còn hợp lệ, đủ các role và request đúng dữ liệu fixture.
- [ ] Khi có dấu hiệu quá tải hoặc thay đổi dữ liệu trái phép, dừng theo runbook.

**Sau khi chạy**

- [ ] Lưu version ứng dụng/scanner, phạm vi, thời điểm, tài khoản role và mức hoàn thành.
- [ ] Ghi số route/operation/luồng thực tế đã kiểm tra; không chỉ số URL tìm thấy.
- [ ] Cảnh báo được kiểm chứng bằng request/response và ngữ cảnh triển khai.
- [ ] Kết quả giả, trùng hoặc chưa rõ có lý do và người chịu trách nhiệm.
- [ ] Sửa đúng nguyên nhân, chạy lại và so sánh kết quả trên bản phát hành mới.
- [ ] Báo cáo không chứa token, cookie thật hay dữ liệu nhạy cảm.

## Ghi nhớ

DAST kiểm thử **ứng dụng đã chạy thông qua giao diện có thể tương tác**: công cụ khám phá điểm vào, phát request, nhận response, phân tích thụ động và — khi được cho phép — gửi phép thử chủ động. Giá trị của kết quả phụ thuộc lớn vào **phạm vi, phiên đăng nhập, dữ liệu và độ phủ thực tế**, không chỉ tên scanner hay số lượng cảnh báo. OWASP ZAP giúp quan sát và kiểm thử hành vi web/API; Semgrep và CodeQL giúp truy về nguyên nhân trong mã. Kết hợp hai hướng với quyền kiểm thử rõ ràng, giới hạn an toàn và quy trình xác minh cảnh báo sẽ tạo thành một bước kiểm soát DevSecOps đáng tin cậy trong CI/CD.
