# Untrusted client

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Data flow và trust**. Nội dung tập trung vào cách thiết kế ứng dụng khi trình duyệt, ứng dụng di động, thiết bị IoT hoặc hệ thống đối tác gửi dữ liệu đến API. Đây là một phần của việc xác định và giảm bề mặt tấn công: nhận diện điểm vào, luồng dữ liệu và ranh giới tin cậy để bảo vệ tài sản, danh tính và thao tác quan trọng.

## 1. Vì sao phải xem client là không đáng tin cậy?

Client là thành phần chạy trên thiết bị hoặc môi trường nằm ngoài quyền kiểm soát trực tiếp của máy chủ. Người dùng có thể mở developer tools, sửa JavaScript, thay đổi dữ liệu trong bộ nhớ, gọi API bằng một chương trình khác, phát lại request hoặc dùng một client đã bị chỉnh sửa. Ứng dụng di động cũng có thể bị phân tích, hook hoặc chạy trên thiết bị đã bị chiếm quyền. Một tích hợp đối tác có thể gửi request sai định dạng, lỗi thời hoặc cố ý vượt quá quyền được cấp.

Vì vậy, mọi dữ liệu và khẳng định xuất phát từ client đều phải được kiểm tra ở phía máy chủ. Điều này bao gồm:

- Danh tính mà request tự khai báo, chẳng hạn `userId`, `accountId` hoặc tên vai trò.
- Quyền sở hữu tài nguyên, tenant, nhóm và phạm vi truy cập.
- Giá tiền, số dư, chiết khấu, hạn mức, trạng thái thanh toán và các giá trị nghiệp vụ.
- Trạng thái giao diện như nút bị vô hiệu hóa, trường bị ẩn hoặc bước quy trình đã hoàn thành.
- Dữ liệu đầu vào, tệp tải lên, header, query parameter và nội dung request.

Ẩn một nút trên giao diện chỉ cải thiện trải nghiệm. Nó không ngăn người dùng gọi endpoint tương ứng. Kiểm tra dữ liệu bằng JavaScript có thể giúp phản hồi sớm, nhưng không thay thế kiểm tra ở API. HTTPS bảo vệ dữ liệu trên đường truyền; nó không chứng minh rằng thiết bị gửi request là an toàn hoặc nội dung request là đúng.

## 2. Xác định ranh giới tin cậy trong luồng dữ liệu

Hãy đánh dấu ranh giới nơi dữ liệu rời khỏi client và đi vào hệ thống do tổ chức kiểm soát. API gateway, WAF hoặc reverse proxy có thể lọc một số request, nhưng mỗi dịch vụ vẫn phải xác thực danh tính, kiểm tra quyền và xác minh dữ liệu trước khi thực hiện nghiệp vụ.

```mermaid
flowchart LR
    subgraph U[Miền không đáng tin cậy]
        C[Browser / Mobile / IoT / Partner]
    end
    subgraph S[Miền hệ thống được quản lý]
        G[Gateway / WAF]
        A[API: xác thực và kiểm tra đầu vào]
        Z[Kiểm tra quyền trên tài nguyên]
        B[Business service]
        D[(Database)]
        G --> A --> Z --> B --> D
    end
    C -->|HTTPS request: dữ liệu chưa được tin cậy| G
    D -->|Kết quả đã được kiểm soát| B
```

Khi lập sơ đồ, ghi lại ít nhất nguồn dữ liệu, đích nhận, giao thức, loại dữ liệu, danh tính sử dụng, quyền cần có và bước kiểm tra tại mỗi ranh giới. Đừng đánh dấu toàn bộ request là an toàn chỉ vì nó đi qua gateway hoặc đến từ ứng dụng chính thức. Một kẻ tấn công có thể gọi cùng API mà không chạy giao diện chính thức.

## 3. Những kiểu tấn công thường gặp

| Kiểu tấn công | Cách khai thác | Kiểm soát cần có ở phía máy chủ |
|---|---|---|
| Giả mạo hoặc sửa danh tính | Thay `userId`, `role` hoặc `tenantId` trong body/header | Lấy principal từ thông tin xác thực đã xác minh; bỏ qua danh tính tự khai báo |
| Truy cập trực tiếp tài nguyên | Đổi ID trong URL để đọc hoặc sửa dữ liệu của người khác | Kiểm tra quyền trên từng đối tượng và từng thao tác |
| Sửa giá trị nghiệp vụ | Gửi giá bằng 0, tăng chiết khấu hoặc đặt số dư tùy ý | Tính giá, hạn mức và trạng thái từ dữ liệu có thẩm quyền phía server |
| Mass assignment | Gửi thêm trường như `isAdmin`, `ownerId` hoặc `approved` | Dùng schema/DTO cho phép rõ từng trường được cập nhật |
| Replay request | Gửi lại request thanh toán, chuyển tiền hoặc tạo đơn | Idempotency key, nonce hoặc cơ chế chống phát lại phù hợp với nghiệp vụ |
| Injection và dữ liệu sai cấu trúc | Đưa payload vào bộ lọc, truy vấn, tên tệp hoặc trường văn bản | Kiểm tra schema, chuẩn hóa dữ liệu, truy vấn tham số hóa và mã hóa đầu ra theo ngữ cảnh |
| Lạm dụng tài nguyên | Gửi request dày đặc, payload lớn hoặc thao tác tốn kém | Rate limit, giới hạn kích thước, timeout, quota và kiểm soát chi phí |
| Đánh cắp phiên hoặc token | Lấy token từ thiết bị, log, bộ nhớ hoặc kênh lưu trữ yếu | Token ngắn hạn, thu hồi/luân chuyển phù hợp và lưu trữ bí mật an toàn |

Các biện pháp phải phù hợp với luồng dữ liệu cụ thể. Ví dụ, chống replay đặc biệt quan trọng với thao tác tạo giao dịch; giới hạn kích thước và kiểm tra nội dung quan trọng với endpoint nhận tệp.

## 4. Nguyên tắc thiết kế an toàn

### Máy chủ là nguồn quyết định có thẩm quyền

Máy chủ phải tự xác định người dùng từ access token hoặc session đã được xác minh. Không lấy `userId`, vai trò hay quyền hạn từ body request để quyết định người gọi là ai. Khi cần cập nhật tài nguyên, máy chủ tự tra cứu chủ sở hữu và trạng thái hiện tại trong nguồn dữ liệu đáng tin cậy.

Các giá trị có ảnh hưởng đến tiền, quyền hoặc trạng thái phải được tính hay kiểm tra ở server. Chẳng hạn, khi tạo đơn hàng, client chỉ gửi mã sản phẩm và số lượng; server tra giá hiện hành, áp dụng quy tắc khuyến mãi, kiểm tra tồn kho và tính tổng tiền. Giá tổng do client gửi có thể được dùng để hiển thị hoặc đối chiếu, nhưng không phải căn cứ thanh toán.

### Xác thực mọi request và giới hạn quyền

Với mỗi request cần bảo vệ, kiểm tra chữ ký hoặc tính hợp lệ của credential, issuer, audience, thời hạn và các điều kiện liên quan. Sau xác thực, áp dụng authorization theo nguyên tắc mặc định từ chối. Kiểm tra quyền trên đúng tài nguyên, tenant và hành động; việc người dùng đăng nhập thành công không có nghĩa họ được truy cập mọi đối tượng.

Ví dụ, quyền `order:read` không tự động cấp quyền `order:cancel`. Một người dùng thuộc tenant A cũng không được truy cập đơn hàng thuộc tenant B chỉ vì họ đoán được ID. Nên thực hiện kiểm tra quyền ở lớp dịch vụ hoặc truy vấn dữ liệu có điều kiện theo principal, tránh phụ thuộc vào kiểm tra giao diện.

### Kiểm tra đầu vào theo allowlist

Xác định schema cho từng endpoint: trường nào được phép, kiểu dữ liệu, độ dài, miền giá trị, định dạng và quan hệ giữa các trường. Từ chối trường không được hỗ trợ đối với các thao tác nhạy cảm. Chuẩn hóa dữ liệu trước khi so sánh hoặc xử lý, nhưng tránh chuẩn hóa làm thay đổi ý nghĩa nghiệp vụ. Dùng truy vấn tham số hóa và mã hóa đầu ra theo đúng ngữ cảnh để giảm nguy cơ injection và XSS.

### Bảo vệ phiên, token và thao tác nhạy cảm

Không nhúng khóa bí mật dùng chung hoặc credential có quyền cao trong mã client. Với web, cookie phiên nên có các thuộc tính phù hợp như `HttpOnly`, `Secure` và `SameSite`; nếu dùng cookie tự động gửi kèm request, đánh giá và triển khai biện pháp chống CSRF. Với ứng dụng di động, ưu tiên kho lưu trữ bảo mật của hệ điều hành và giới hạn thời gian sống của credential. Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào log.

Đối với thao tác có tác động tài chính hoặc khó đảo ngược, cân nhắc xác nhận lại, xác thực tăng cường, giới hạn tốc độ và cơ chế chống gửi trùng. Idempotency key cần được ràng buộc với principal và thao tác phù hợp; cùng một key không được làm phát sinh nhiều giao dịch ngoài ý muốn.

### Phân biệt CORS với kiểm soát truy cập

CORS là chính sách trình duyệt quyết định trang web nào được phép đọc phản hồi cross-origin. CORS không xác thực người dùng và không thay thế authorization tại API. Một chương trình ngoài trình duyệt vẫn có thể gọi endpoint. Vì vậy, API phải kiểm tra credential và quyền bất kể request đến từ origin nào. Chỉ cho phép các origin cần thiết; không kết hợp cấu hình cho phép mọi origin với credential một cách thiếu kiểm soát.

## 5. Ví dụ: hủy đơn hàng

Giả sử client gửi request hủy đơn hàng. Thiết kế yếu sẽ tin vào `userId` hoặc `role` trong body, hoặc chỉ ẩn nút hủy khi người dùng không phải chủ đơn. Kẻ tấn công có thể bỏ qua giao diện và gửi request trực tiếp.

Request tối giản có thể chỉ chứa định danh đơn hàng:

```http
POST /api/orders/ord-482/cancel
Authorization: Bearer <access-token>
Idempotency-Key: 2b6f2c8e-...
Content-Type: application/json

{
  "reason": "Đặt nhầm sản phẩm"
}
```

Luồng xử lý phía server cần xác minh credential, lấy principal từ credential, tìm đơn hàng trong phạm vi tenant mà principal được phép truy cập, kiểm tra quyền sở hữu hoặc quyền quản trị phù hợp, kiểm tra trạng thái đơn và thực hiện chuyển trạng thái một cách nguyên tử. Ví dụ logic rút gọn:

```text
principal = verify_access_token(request.authorization)
input = validate_cancel_request(request.body)

order = load_order_for_tenant(
    order_id = request.path.order_id,
    tenant_id = principal.tenant_id
)

if order does not exist:
    return 404

if not can_cancel(principal, order):
    return 403

if order.status != "PENDING":
    return 409

result = cancel_once(order, principal, request.idempotency_key, input.reason)
return result
```

Đây là pseudocode mô tả thứ tự kiểm soát, không phải thư viện có thể chạy trực tiếp. Trong triển khai thật, việc kiểm tra quyền và đổi trạng thái cần tránh race condition, chẳng hạn dùng transaction hoặc cập nhật có điều kiện theo trạng thái hiện tại. Không trả về thông tin nhạy cảm của đơn hàng khi người gọi không có quyền.

## 6. Cách kiểm chứng thiết kế

Kiểm thử API trực tiếp, kể cả khi không mở ứng dụng chính thức. Với mỗi endpoint quan trọng, thử các tình huống sau:

1. Gửi request không có credential, credential sai chữ ký, hết hạn hoặc sai audience; hệ thống phải từ chối.
2. Đăng nhập bằng người dùng A rồi thay ID tài nguyên bằng ID của người dùng B; không được đọc hoặc sửa dữ liệu của B.
3. Thay `userId`, `tenantId`, `role`, `ownerId`, `price` hoặc `isApproved` trong body; server phải bỏ qua hoặc từ chối các trường không được phép.
4. Gửi trường thừa, kiểu dữ liệu sai, chuỗi quá dài, số âm hoặc giá trị ngoài miền; endpoint phải xử lý theo schema đã định nghĩa.
5. Gửi lặp request tạo giao dịch hoặc hủy đơn; không được tạo tác động lặp ngoài chính sách idempotency.
6. Gửi request với tốc độ cao, payload lớn hoặc tác vụ tốn kém; giới hạn và phản hồi lỗi phải được áp dụng có kiểm soát.
7. Kiểm tra luồng web có cookie phiên để xác nhận biện pháp CSRF, cấu hình CORS và thuộc tính cookie hoạt động đúng.
8. Kiểm tra log và thông báo lỗi để chắc chắn không làm lộ token, dữ liệu cá nhân hoặc chi tiết nội bộ không cần thiết.

Ghi nhận kết quả theo endpoint, tài sản, principal, điều kiện kiểm thử, phản hồi mong đợi và bằng chứng. Khi một endpoint thất bại, xác định lớp kiểm soát còn thiếu trong luồng dữ liệu và cập nhật thiết kế cùng kiểm thử hồi quy.

## 7. Checklist khi thiết kế endpoint nhận dữ liệu từ client

- [ ] Đã xác định mọi nguồn client và dữ liệu chúng có thể gửi.
- [ ] Đã đánh dấu ranh giới tin cậy và điểm kiểm tra đầu vào.
- [ ] Danh tính được lấy từ credential đã xác minh, không từ trường client tự khai báo.
- [ ] Quyền được kiểm tra theo tài nguyên, tenant và hành động ở phía server.
- [ ] Các giá trị nghiệp vụ quan trọng được tính hoặc xác minh từ nguồn dữ liệu có thẩm quyền.
- [ ] Schema chỉ cho phép các trường cần thiết; dữ liệu được giới hạn kích thước và miền giá trị.
- [ ] Session/token được bảo vệ; thao tác nhạy cảm có kiểm soát replay và gửi trùng phù hợp.
- [ ] Rate limit, timeout, quota và logging an toàn được áp dụng theo mức độ rủi ro.
- [ ] CORS không bị nhầm với xác thực hoặc phân quyền.
- [ ] Các trường hợp gọi API trực tiếp, sửa ID và giả mạo dữ liệu đã được kiểm thử.

## Kết luận

Hãy thiết kế mọi API với giả định client có thể bị sửa đổi hoặc bị điều khiển. Ranh giới tin cậy nằm ở nơi dữ liệu từ bên ngoài đi vào hệ thống; tại đó, máy chủ cần xác thực nguồn credential, kiểm tra quyền trên từng tài nguyên, xác minh dữ liệu và bảo vệ các thao tác có tác động. Cách tiếp cận này giúp thu hẹp bề mặt tấn công và giữ các quyết định bảo mật ở thành phần có thể kiểm soát.
