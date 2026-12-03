# Khác biệt giữa principle, control và requirement trong secure design

## 1. Vì sao cần phân biệt ba khái niệm?

Khi thiết kế một hệ thống an toàn, nhóm phát triển thường nghe những phát biểu như “áp dụng đặc quyền tối thiểu”, “API phải kiểm tra quyền truy cập” và “triển khai bộ kiểm tra phân quyền tại máy chủ”. Cả ba đều liên quan đến bảo mật, nhưng chúng trả lời **ba câu hỏi khác nhau**:

- **Security principle (nguyên tắc bảo mật):** Nên tư duy và ra quyết định thiết kế theo hướng nào?
- **Security requirement (yêu cầu bảo mật):** Hệ thống **bắt buộc phải bảo đảm điều gì** trong một phạm vi và điều kiện xác định?
- **Security control (biện pháp kiểm soát bảo mật):** Dùng **cơ chế, quy trình hoặc cấu hình nào** để thực thi, phòng ngừa, phát hiện hay giảm tác động của rủi ro?

Trong học phần *Secure Design Principles*, phân biệt được ba tầng này giúp biến những định hướng như **least privilege** (đặc quyền tối thiểu), **secure by default** (mặc định an toàn), **defense in depth** (phòng vệ chiều sâu) và **fail secure** (lỗi theo hướng an toàn) thành quyết định kiến trúc có thể triển khai và kiểm chứng. Điều đó đặc biệt quan trọng tại **ranh giới tin cậy** giữa trình duyệt, API, dịch vụ nội bộ và cơ sở dữ liệu.

## 2. Định nghĩa và so sánh

| Tiêu chí | Principle — Nguyên tắc | Requirement — Yêu cầu | Control — Biện pháp kiểm soát |
|---|---|---|---|
| Câu hỏi chính | **Vì sao / theo hướng nào?** | **Điều gì phải đúng?** | **Bằng cách nào?** |
| Vai trò | Định hướng lựa chọn và đánh đổi về kiến trúc | Chuyển mục tiêu, rủi ro, chính sách thành điều kiện cụ thể | Hiện thực hóa hoặc hỗ trợ đáp ứng yêu cầu |
| Mức độ cụ thể | Khái quát, bền vững qua nhiều hệ thống | Cụ thể theo hệ thống, tài sản, tác nhân, tình huống | Cụ thể theo kỹ thuật, cấu hình, con người hoặc quy trình |
| Ví dụ | “Chỉ cấp quyền cần thiết.” | “Người dùng của tenant A không được đọc hóa đơn của tenant B.” | Kiểm tra quyền truy cập từng đối tượng và truy vấn có điều kiện `tenant_id` ở máy chủ |
| Cách đánh giá | Rà soát quyết định thiết kế có tuân theo định hướng không | Kiểm thử và đối chiếu tiêu chí chấp nhận | Kiểm tra cấu hình, mã nguồn, log, hiệu quả vận hành |
| Tần suất thay đổi | Tương đối ổn định | Thay đổi theo nghiệp vụ, dữ liệu và mô hình đe dọa | Có thể đổi theo công nghệ hoặc thiết kế triển khai |

**Principle không tự tạo ra sự bảo vệ.** Requirement làm rõ kết quả cần đạt; control cung cấp cơ chế để đạt kết quả đó. Một control cũng không mặc nhiên chứng minh hệ thống an toàn: nếu cấu hình sai, bỏ sót luồng xử lý hoặc không bao phủ đúng rủi ro, requirement vẫn có thể bị vi phạm.

### 2.1. Principle: kim chỉ nam cho quyết định kiến trúc

Principle diễn đạt một quy tắc tư duy nên được áp dụng xuyên suốt nhiều chức năng. Ví dụ:

| Principle | Ý nghĩa trong thiết kế | Câu hỏi khi review |
|---|---|---|
| **Least privilege** | Người dùng, dịch vụ và tiến trình chỉ có quyền cần cho nhiệm vụ | Tài khoản dịch vụ có đang sở hữu quyền ghi dù chỉ cần đọc? |
| **Secure by default / fail-safe defaults** | Trạng thái ban đầu từ chối các hành động chưa được cho phép | Nếu chưa cấu hình quyền, hệ thống mặc định cho hay từ chối truy cập? |
| **Defense in depth** | Không phụ thuộc vào một lớp bảo vệ duy nhất | Khi một lớp xác thực hoặc lọc đầu vào bị vượt qua, còn cơ chế hạn chế hậu quả nào? |
| **Complete mediation** | Mỗi lần sử dụng tài nguyên nhạy cảm đều phải được kiểm tra quyền theo ngữ cảnh hiện tại | Có endpoint nào bỏ qua kiểm tra quyền vì tin vào ID do client gửi? |
| **Minimize attack surface** | Giảm số giao diện, đặc quyền và thành phần bị lộ không cần thiết | Có cổng quản trị, endpoint debug hay quyền mạng không còn sử dụng? |
| **Fail securely** | Lỗi kiểm tra quyền hoặc lỗi thành phần bảo vệ không được tự động biến thành cấp phép | Khi dịch vụ chính sách không phản hồi, ứng dụng từ chối hay cho qua? |

Các nguyên tắc có thể tạo ra **đánh đổi**: kiểm tra quyền ở mọi yêu cầu tăng chi phí xử lý; nhiều lớp bảo vệ tăng độ phức tạp vận hành. Nhiệm vụ của người thiết kế là đánh giá tác động và chọn cách đáp ứng rủi ro thực tế, không chỉ nhắc lại tên nguyên tắc.

### 2.2. Requirement: điều kiện bắt buộc, có thể kiểm chứng

Requirement mô tả trạng thái hoặc hành vi mà hệ thống cần bảo đảm. Một yêu cầu tốt cho biết **đối tượng nào**, **trong điều kiện nào**, **kết quả phải ra sao** và **kiểm chứng bằng cách nào**. Ví dụ:

> “Đối với mọi yêu cầu xem hóa đơn, máy chủ phải xác thực người gọi và chỉ trả về hóa đơn thuộc tenant mà người đó được phép truy cập. Yêu cầu truy cập trái phép không được trả về nội dung hóa đơn.”

Đây là requirement vì có thể xây dựng thử nghiệm: tài khoản tenant A đọc hóa đơn của A thành công theo quyền; thử đọc hóa đơn của B phải bị từ chối mà không lộ dữ liệu. Nó vẫn **không bắt buộc** một công nghệ cụ thể như API gateway, RBAC hay một thư viện xác thực.

Yêu cầu thường đến từ nhiều nguồn: nhu cầu nghiệp vụ, phân tích mối đe dọa, chính sách nội bộ, hợp đồng, quy định và giới hạn kiến trúc. Chúng có thể gồm yêu cầu chức năng bảo mật (phân quyền, quản lý phiên), phi chức năng (bảo vệ dữ liệu khi truyền, khả năng lưu vết) và yêu cầu vận hành (thu hồi khóa, ứng phó sự cố).

So sánh hai cách viết:

| Cách viết mơ hồ | Cách viết có thể kiểm chứng |
|---|---|
| “Hệ thống phải bảo mật tốt.” | “Endpoint tải hóa đơn phải từ chối yêu cầu khi người gọi không có quyền trên hóa đơn đó, kể cả khi biết ID hợp lệ.” |
| “Dữ liệu phải được bảo vệ.” | “Dữ liệu truyền từ ứng dụng khách đến API công khai phải sử dụng TLS với cấu hình được phê duyệt; không chấp nhận kết nối HTTP truyền dữ liệu nhạy cảm.” |
| “Lỗi phải được xử lý an toàn.” | “Nếu việc xác minh quyền thất bại do lỗi hoặc timeout, thao tác nhạy cảm không được thực hiện và phản hồi không được chứa thông tin nội bộ.” |

Yêu cầu phải có **phạm vi rõ**. Ví dụ, yêu cầu TLS cho API công khai không tự chứng minh rằng dữ liệu giữa hai dịch vụ nội bộ, bản sao lưu hoặc dữ liệu lúc lưu trữ cũng đã được bảo vệ.

### 2.3. Control: biện pháp thực thi và giảm rủi ro

Control là một biện pháp cụ thể được thiết kế để **ngăn ngừa**, **phát hiện**, **ứng phó** hoặc **giảm tác động** của mối đe dọa. Control không nhất thiết chỉ là mã nguồn:

- **Kỹ thuật:** kiểm tra phân quyền phía máy chủ, mã hóa, quản lý khóa, giới hạn tốc độ, audit log, phân đoạn mạng.
- **Quy trình/quản trị:** quy trình xét duyệt quyền, rà soát tài khoản định kỳ, chuẩn cấu hình an toàn, quy trình ứng phó sự cố.
- **Vật lý:** kiểm soát ra vào phòng máy, khóa tủ thiết bị, giám sát khu vực có tài sản nhạy cảm.

Một control có thể phục vụ **nhiều** requirement; một requirement cũng thường cần **nhiều** control. Chẳng hạn, bảo vệ quyền truy cập hóa đơn có thể kết hợp kiểm tra quyền ở API, truy vấn lọc theo tenant, chính sách cơ sở dữ liệu và log cảnh báo. Log phát hiện lạm dụng nhưng **không thay thế** việc chặn truy cập trái phép.

## 3. Cách nối ba tầng từ rủi ro đến bằng chứng

Trong thực tế, không nên chọn control chỉ vì nó đang phổ biến. Hãy xác định tài sản, tác nhân, luồng dữ liệu và ranh giới tin cậy, sau đó mô tả mối đe dọa, dùng principle để định hướng, viết requirement và lựa chọn control tương xứng.

```mermaid
flowchart TD
    A["Tài sản, luồng dữ liệu, ranh giới tin cậy"] --> B["Mối đe dọa và mức rủi ro"]
    B --> C["Principle: định hướng thiết kế"]
    C --> D["Requirement: hành vi bắt buộc"]
    D --> E["Control: cơ chế thực thi"]
    E --> F["Bằng chứng: test, cấu hình, log, review"]
    F --> G{"Đáp ứng yêu cầu?"}
    G -- Chưa --> D
    G -- Có --> H["Theo dõi và đánh giá khi hệ thống thay đổi"]
```

Hãy tách hai loại câu hỏi khi đánh giá: **“Control có tồn tại và chạy không?”** và **“Requirement có thực sự được đáp ứng trong mọi luồng liên quan không?”**. Có middleware phân quyền không có nghĩa là tất cả các endpoint, worker nền và đường truy cập dữ liệu đều dùng nó.

## 4. Ví dụ xuyên suốt: API hóa đơn trong hệ thống nhiều tenant

Giả sử một nền tảng cung cấp API `GET /invoices/{invoiceId}` cho nhiều công ty. Mỗi công ty là một **tenant**. Client gửi `invoiceId` qua mạng; API lấy hóa đơn từ cơ sở dữ liệu. Kẻ tấn công có tài khoản hợp lệ ở tenant A có thể thử thay `invoiceId` để đọc hóa đơn của tenant B. Đây là nguy cơ **Broken Object Level Authorization (BOLA)**.

### 4.1. Nhận diện ranh giới tin cậy

```text
Trình duyệt/mobile (không đáng tin cậy)
           |
           | invoiceId, session/token, dữ liệu người dùng
           v
     API công khai
     [Xác thực người gọi]
     [Kiểm tra quyền trên từng hóa đơn]
           |
           | tenant_id lấy từ danh tính đã xác minh
           v
    Kho dữ liệu hóa đơn
```

Điểm quyết định nằm tại chỗ dữ liệu do client kiểm soát (`invoiceId`, thậm chí một tham số `tenantId` giả mạo) đi qua ranh giới tin cậy. **Không được tin** `tenantId` do client cung cấp để quyết định quyền. Máy chủ phải dựa trên danh tính và ngữ cảnh đã xác minh, sau đó kiểm tra quyền với tài nguyên thực tế.

### 4.2. Từ principle đến requirement và control

| Mức | Mã | Nội dung |
|---|---|---|
| Principle | P1 | Least privilege: người gọi chỉ truy cập hóa đơn có quyền xem |
| Principle | P2 | Complete mediation: kiểm tra quyền cho mỗi lần đọc đối tượng |
| Principle | P3 | Fail securely: lỗi hệ thống kiểm tra quyền phải dẫn đến từ chối |
| Principle | P4 | Defense in depth: kiểm soát ở nhiều điểm có giá trị độc lập |
| Requirement | R1 | Yêu cầu xem hóa đơn chỉ thành công khi phiên hợp lệ và người gọi được phép xem hóa đơn đó |
| Requirement | R2 | Không được trả về nội dung hóa đơn thuộc tenant khác, kể cả khi `invoiceId` tồn tại |
| Requirement | R3 | Khi kiểm tra quyền lỗi hoặc thiếu thông tin, yêu cầu phải bị từ chối và không thực hiện thao tác nhạy cảm |
| Requirement | R4 | Truy cập bị từ chối phải có sự kiện audit phù hợp, không ghi token hoặc dữ liệu nhạy cảm vào log |
| Control | C1 | Xác thực token/phiên phía máy chủ, kiểm tra các thuộc tính cần thiết trước khi tin danh tính |
| Control | C2 | Kiểm tra quyền theo đối tượng ở API; truy vấn ràng buộc `invoice_id` **và** `tenant_id` |
| Control | C3 | Chính sách truy cập ở tầng dữ liệu như row-level security, nếu phù hợp và cấu hình đúng |
| Control | C4 | Cơ chế từ chối khi bộ quyết định phân quyền lỗi; audit log có cấu trúc và giám sát |

R1–R4 mô tả **điều cần đúng**. C1–C4 mô tả **cách thực hiện**. Nếu chuyển từ RBAC sang ABAC, requirement “không đọc được hóa đơn của tenant khác” vẫn giữ nguyên dù cách kiểm tra quyền thay đổi.

### 4.3. Mã giả minh họa

```python
def get_invoice(request, invoice_id):
    # authenticate() đã kiểm tra chữ ký/phiên và điều kiện hợp lệ.
    principal = authenticate(request)
    if principal is None:
        return response(401)

    # tenant_id phải lấy từ principal đã xác minh, không lấy từ query.
    invoice = repository.find_one(
        invoice_id=invoice_id,
        tenant_id=principal.tenant_id,
    )
    if invoice is None:
        return response(404)

    # deny by default, kể cả khi dịch vụ chính sách không sẵn sàng.
    try:
        permitted = policy.can(principal, "invoice:read", invoice)
    except PolicyServiceError:
        permitted = False

    if not permitted:
        audit.record_denied(principal.id, "invoice:read", invoice_id)
        return response(404)  # Ví dụ chính sách tránh tiết lộ sự tồn tại.

    return response(200, serialize_allowed_fields(invoice))
```

Đây là **mã giả để minh họa control**, không phải thư viện bảo mật hoàn chỉnh. Trong triển khai thật, cần xử lý cả lỗi truy cập dữ liệu, xác thực đầu vào, quyền ở các đường xử lý khác, nguyên tắc không lộ thông tin nhạy cảm trong lỗi và log, cũng như bảo vệ luồng audit. Có thể dùng `403` thay `404` theo chính sách tiết lộ thông tin của hệ thống; yếu tố cốt lõi của R2 là **không trả về dữ liệu trái phép**.

### 4.4. Kiểm thử theo requirement, không chỉ theo control

| Test | Kịch bản | Kết quả mong đợi | Yêu cầu |
|---|---|---|---|
| T1 | Người dùng có phiên hợp lệ và quyền xem hóa đơn của mình | Trả về đúng các trường được phép | R1 |
| T2 | Người dùng tenant A yêu cầu ID hóa đơn tenant B | Bị từ chối, không tiết lộ nội dung | R2 |
| T3 | Thiếu phiên hoặc phiên không hợp lệ | Không trả về dữ liệu hóa đơn | R1 |
| T4 | Dịch vụ kiểm tra quyền timeout hoặc sinh lỗi | Không tự động cho phép truy cập | R3 |
| T5 | Một yêu cầu bị từ chối | Có sự kiện audit theo quy định; không chứa token, bí mật hoặc nội dung hóa đơn | R4 |
| T6 | Đường xử lý API khác, job nền hoặc xuất dữ liệu hàng loạt đọc hóa đơn | Vẫn áp dụng ràng buộc tenant và kiểm tra quyền tương đương | R1, R2 |

T2 và T6 thường phát hiện lỗ hổng mà bài kiểm thử “middleware đã bật” không phát hiện được. Tương tự, **có log** chưa đủ để kết luận R4 đạt: phải xem log chứa gì, được tạo trong trường hợp nào và có thể truy xuất khi cần hay không.

## 5. Một ví dụ khác: mặc định an toàn khi triển khai dịch vụ

Giả sử có trang quản trị chỉ dành cho nhân viên vận hành. Nhóm đề xuất ba câu:

1. **Principle:** “Giao diện nhạy cảm phải bị giới hạn truy cập theo mặc định.”
2. **Requirement:** “Trong mọi môi trường triển khai, đường dẫn quản trị chỉ cho phép nhóm vận hành được xác thực truy cập; không có vai trò phù hợp phải bị từ chối, kể cả ngay sau khi cài đặt.”
3. **Control:** “Áp dụng kiểm tra vai trò tại ứng dụng, cấu hình chính sách truy cập mạng cho giao diện quản trị và kiểm tra cấu hình trong pipeline triển khai.”

Nếu chỉ đặt một WAF trước trang quản trị nhưng endpoint quản trị vẫn có thể bị gọi trực tiếp từ mạng khác, control đó **chưa đủ bao phủ requirement**. Defense in depth khuyến khích nhiều lớp bảo vệ, còn minimize attack surface đặt câu hỏi liệu giao diện này có cần lộ công khai hay không.

Tương tự với quản lý bí mật:

| Tầng | Ví dụ |
|---|---|
| Principle | Giảm đặc quyền và thời gian tồn tại của thông tin xác thực |
| Requirement | Ứng dụng sản xuất không được chứa mật khẩu cơ sở dữ liệu ở mã nguồn hoặc artifact build; quyền của danh tính dịch vụ chỉ giới hạn ở dữ liệu cần dùng |
| Control | Secret manager, danh tính workload, cơ chế cấp quyền có phạm vi, quét secret trong CI và quy trình xoay vòng khóa |

Một công cụ quét secret là **control phát hiện**; nó không đủ để thay thế cơ chế lưu trữ và cấp phát bí mật an toàn.

## 6. Những nhầm lẫn hay gặp

### “Dùng MFA” thuộc loại nào?

Tùy cách phát biểu và cấp tài liệu:

- “Xác thực đủ mạnh theo rủi ro” là một định hướng/principle.
- “Người quản trị phải hoàn tất yếu tố xác thực thứ hai trước thao tác thay đổi quyền” là requirement có thể kiểm thử.
- “Kích hoạt chính sách MFA trong identity provider và xác minh claim tại ứng dụng” là control kỹ thuật.

Chữ **MFA**, **TLS**, **WAF** hay **RBAC** tự nó chỉ nêu tên giải pháp. Muốn phân loại cần xem câu đang quy định **kết quả bắt buộc** hay mô tả **cơ chế triển khai**.

### “Bật HTTPS” có phải requirement?

Trong tài liệu yêu cầu, câu “mọi kết nối từ client tới API phải dùng HTTPS” có thể là **requirement về cách thực hiện** (design constraint). Khi triển khai, cấu hình TLS trên ingress và từ chối HTTP là **control**. Phân loại theo **vai trò của phát biểu trong tài liệu**, không cứng nhắc theo từ khóa. Yêu cầu nêu công nghệ nên có lý do rõ ràng vì nó giảm lựa chọn thiết kế.

### Principle có thay thế policy hoặc standard được không?

Không. **Policy** quy định ý chí quản trị và trách nhiệm bắt buộc của tổ chức; **standard** mô tả chuẩn hoặc mức cấu hình phải tuân theo; từ đó dự án có thể rút ra requirement. Principle hướng dẫn ra quyết định và thường giải thích **lý do** phía sau chính sách hoặc yêu cầu. Chẳng hạn:

- Principle: giảm đặc quyền và giảm bề mặt tấn công.
- Policy: chỉ nhân sự được phê duyệt mới được quản trị hệ thống sản xuất.
- Requirement của dịch vụ A: chỉ nhóm `ops-prod` được gọi endpoint thay đổi cấu hình sản xuất.
- Control: xác thực danh tính, kiểm tra vai trò, lưu audit trail và rà soát thành viên nhóm.

### Có control nghĩa là đã đáp ứng requirement?

Chưa chắc. WAF không bảo đảm sửa được lỗi phân quyền đối tượng; mã hóa dữ liệu lúc truyền không bảo vệ khỏi tài khoản có quyền quá rộng; log và cảnh báo không tự chặn lệnh truy cập trái phép. Cần kiểm thử **hành vi bảo mật đầu-cuối**, bao gồm trường hợp thất bại và luồng thay thế.

## 7. Áp dụng vào review thiết kế trước khi triển khai

Một bản thiết kế có thể dùng ma trận truy vết ngắn sau để không đánh rơi yêu cầu:

| Rủi ro / tài sản | Principle | Requirement | Control đề xuất | Bằng chứng chấp nhận |
|---|---|---|---|---|
| Đọc chéo hóa đơn giữa tenant | Least privilege, complete mediation | Chỉ đọc đối tượng được phép | Kiểm tra quyền từng đối tượng, truy vấn có `tenant_id` | Test tenant A/B, test mọi đường đọc |
| Dịch vụ kiểm tra quyền bị lỗi | Fail securely | Không cấp phép khi thiếu quyết định hợp lệ | Default deny, xử lý timeout an toàn | Test lỗi/timeout của policy service |
| Endpoint quản trị bị lộ | Minimize attack surface, defense in depth | Chỉ nhóm vận hành truy cập được | Hạn chế tuyến mạng, xác thực và phân quyền | Kiểm tra từ mạng không tin cậy và tài khoản thường |
| Lộ thông tin xác thực | Least privilege, secure by default | Không đặt bí mật trong artifact, quyền đúng phạm vi | Secret manager, workload identity, quét secret | Rà soát artifact, thử truy cập vượt quyền |

Trước khi thông qua quyết định kiến trúc, hãy trả lời theo thứ tự:

1. **Ranh giới tin cậy ở đâu?** Thành phần nào tiếp nhận dữ liệu hoặc lệnh từ nguồn ít tin cậy hơn?
2. **Tài sản và rủi ro là gì?** Nếu bị lạm dụng, ai hoặc dữ liệu nào chịu ảnh hưởng?
3. **Principle nào dẫn dắt?** Ví dụ: từ chối theo mặc định, giảm quyền, bảo vệ nhiều lớp.
4. **Requirement nào cần được kiểm thử?** Viết rõ điều kiện và hành vi có thể quan sát, cả trường hợp bị từ chối.
5. **Control nào bao phủ requirement?** Ghi điểm thực thi, nguồn thông tin đáng tin, phạm vi áp dụng và hành vi khi lỗi.
6. **Lấy bằng chứng ở đâu?** Test tích cực/tiêu cực, rà soát thiết kế, cấu hình triển khai, log và giám sát.
7. **Điều gì thay đổi khi mở rộng hệ thống?** Endpoint mới, job nền, tích hợp bên thứ ba hoặc thay đổi IAM có thể tạo đường bỏ qua control cũ.

## 8. Tự kiểm tra cách phân loại

Hãy phân loại từng phát biểu và giải thích lý do trước khi xem đáp án:

| Phát biểu | Phân loại | Lý do |
|---|---|---|
| “Chỉ cấp quyền tối thiểu cần thiết.” | Principle | Định hướng thiết kế tổng quát |
| “Tài khoản xem báo cáo không được sửa báo cáo.” | Requirement | Xác định hành vi được phép và bị cấm, có thể kiểm thử |
| “Middleware kiểm tra quyền `report:write` trước `PUT /reports/{id}`.” | Control | Nêu cơ chế và vị trí thực thi |
| “Nếu xác minh quyền thất bại thì thao tác cập nhật không được thực hiện.” | Requirement | Nêu kết quả bắt buộc ở tình huống lỗi; bắt nguồn từ fail securely |
| “Cấu hình policy engine trả về deny khi timeout.” | Control | Nêu cơ chế hỗ trợ yêu cầu trên |
| “Mọi hệ thống phải an toàn tuyệt đối.” | Chưa phải requirement hữu ích | Không có phạm vi, điều kiện hoặc tiêu chí kiểm chứng thực tế |

**Điểm cần nhớ:** principle xác lập **hướng thiết kế**, requirement xác lập **kết quả hệ thống phải đạt**, còn control là **biện pháp bảo vệ được lựa chọn và vận hành**. Secure design hiệu quả cần liên kết cả ba với **rủi ro, ranh giới tin cậy và bằng chứng kiểm thử**, để kiểm chứng được hệ thống an toàn ngay từ thiết kế thay vì chỉ ghi tên công nghệ vào tài liệu.
