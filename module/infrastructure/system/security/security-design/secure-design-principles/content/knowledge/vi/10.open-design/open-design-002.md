# Không phụ thuộc vào secrecy của implementation

## 1. Open design: an toàn ngay cả khi cơ chế đã được biết

**Open design (thiết kế mở)** là nguyên tắc thiết kế bảo mật yêu cầu **tính an toàn của hệ thống không phụ thuộc chủ yếu vào việc giữ bí mật cách hệ thống được thiết kế hoặc triển khai**. Khi một người có ý định tấn công biết thuật toán, quy trình kiểm tra, giao thức, cấu trúc API hoặc phần lớn mã nguồn, hệ thống vẫn cần bảo vệ đúng những tài sản và hành động nhạy cảm.

Nguyên tắc này liên hệ chặt với **nguyên tắc Kerckhoffs** trong mật mã: một hệ thống mã hóa tốt phải duy trì an toàn dù đối phương biết phương pháp hoạt động, ngoại trừ bí mật cần được bảo vệ như khóa. Trong kỹ thuật phần mềm, ý tưởng được mở rộng sang xác thực, phân quyền, protocol, quản lý phiên, tài nguyên, quy trình phê duyệt và ranh giới tin cậy.

Ví dụ, nền tảng học tập cung cấp endpoint `GET /api/grades/{grade_id}`. Một thiết kế yếu hy vọng không ai ngoài nhóm phát triển biết endpoint này hoặc không thể đoán `grade_id`. Một thiết kế theo open design giả định mọi người đều có thể biết URL, cấu trúc request và cách kiểm tra quyền; **server vẫn chỉ trả điểm khi chủ thể có quyền với đúng bản ghi**.

> **Câu hỏi trọng tâm:** Nếu ngày mai mã nguồn, thiết kế giao thức và tên mọi endpoint của ứng dụng bị công khai, những quyền truy cập hoặc thao tác nào đáng lẽ phải bị từ chối có trở thành được phép không?

Nếu câu trả lời là “có” vì hệ thống dựa vào URL bí mật, thuật toán tự chế hoặc tên tham số không được công bố, đây là dấu hiệu cần thiết kế lại.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

- Giải thích open design và phân biệt **giữ kín cơ chế** với **bảo vệ bí mật thật sự** như khóa, mật khẩu hoặc token.
- Xác định các giả định an toàn phụ thuộc vào việc đối thủ “không biết” implementation.
- Đánh giá những ví dụ như endpoint ẩn, ID khó đoán, thuật toán mã hóa riêng, client-side authorization và service nội bộ.
- Thiết kế control để vẫn giữ ranh giới tin cậy, đặc quyền tối thiểu, mặc định an toàn và xử lý lỗi an toàn khi cơ chế bị hiểu rõ.
- Viết security objective cùng positive, negative và failure tests để kiểm chứng.

**Open design không đòi hỏi toàn bộ mã nguồn phải công khai.** Mã nguồn đóng vẫn có thể tuân thủ nguyên tắc nếu khả năng bảo vệ không dựa vào niềm tin rằng không ai biết nó hoạt động thế nào. Ngược lại, mã nguồn mở không tự động trở nên an toàn nếu implementation có lỗi hoặc cấu hình sai.

## 2. Bí mật nào cần giữ và điều gì không nên là nền tảng bảo mật?

Không phải thứ gì “bí mật” cũng có cùng vai trò. Thiết kế đúng cần phân biệt **bí mật bắt buộc**, **thông tin nội bộ có thể hạn chế chia sẻ** và **chi tiết cơ chế mà đối phương có thể suy ra**.

| Thành phần | Nên bảo vệ thế nào? | Có được xem là chốt bảo mật duy nhất không? |
| --- | --- | --- |
| **Khóa mật mã, khóa ký, secret KMS** | Giới hạn quyền sử dụng, vòng đời, lưu trữ trong cơ chế quản lý khóa phù hợp, audit và xoay vòng | Khóa cần bí mật; **thuật toán và giao thức** không cần bí mật để bảo đảm an toàn thiết kế. |
| **Mật khẩu, recovery code, API key, access token** | Không ghi log, truyền và lưu an toàn, giới hạn scope/thời gian, thu hồi khi cần | Đúng là credential cần bảo vệ; vẫn phải kiểm tra quyền trên mỗi thao tác quan trọng. |
| **Tên endpoint, định dạng request, sơ đồ API** | Quản lý tài liệu và phạm vi công bố theo nhu cầu | **Không**: biết tên endpoint không được đồng nghĩa với có quyền gọi. |
| **ID bản ghi hoặc tên file** | Có thể dùng ID không tuần tự để giảm đoán mò; luôn kiểm tra quyền | **Không**: khó đoán không thay thế phân quyền đối tượng. |
| **Mã nguồn, thuật toán nghiệp vụ, giao thức tự định nghĩa** | Bảo vệ sở hữu trí tuệ và quy trình thay đổi nếu cần | **Không**: một lỗi logic vẫn phải được khắc phục dù source không công khai. |
| **Cấu hình hạ tầng, sơ đồ mạng, quy trình nội bộ** | Giới hạn chia sẻ khi chứa chi tiết nhạy cảm hoặc hỗ trợ tấn công | **Không**: phải có xác thực, kiểm soát mạng, IAM và phân quyền hiệu lực. |
| **Dữ liệu cá nhân, điểm thi, hồ sơ học viên** | Coi là tài sản cần bảo mật, giới hạn mục đích và đối tượng truy cập | Đây là **đối tượng cần bảo vệ**, không phải “bí mật cơ chế” được dùng để bảo vệ thứ khác. |
| **Quy tắc phân quyền và trạng thái workflow** | Kiểm soát thay đổi, nguồn sự thật và quyền quản trị chính sách | Không nên phụ thuộc việc actor không biết quy tắc; phải cưỡng chế đúng ở phía server. |

**Một nguyên tắc thực hành:** có thể giữ kín nhiều thông tin để giảm rò rỉ không cần thiết, nhưng mỗi kiểm soát quan trọng cần tiếp tục hoạt động khi chi tiết triển khai liên quan bị lộ. Đặc biệt, **mã hóa dữ liệu** không đồng nghĩa **che giấu thuật toán**; yếu tố bí mật thích hợp là khóa hoặc credential được quản lý.

### 2.1. Security through obscurity có phải hoàn toàn vô ích?

**Security through obscurity** là cách dựa vào việc đối thủ không biết thông tin hoặc đường đi để ngăn tấn công. Tác dụng của việc giảm lộ thông tin có thể hữu ích **như một lớp bổ sung**: ví dụ không công bố công cụ quản trị trên Internet, giới hạn chi tiết lỗi và tránh hiển thị danh sách tài nguyên không cần thiết.

Tuy vậy, thông tin đó **có thể bị đoán, dò tìm, suy ra, rò qua log hoặc được tiết lộ bởi người có quyền**. Nếu chỉ cần tìm được đường dẫn là có thể chỉnh điểm hoặc xuất dữ liệu, thiết kế có một chốt bảo vệ không đáng tin cậy.

Phân biệt hai tình huống:

- **Đúng:** giao diện quản trị không được công khai, **đồng thời** có xác thực mạnh, quyền theo vai trò/tài nguyên, phân đoạn mạng và audit.
- **Sai:** giao diện quản trị mở cho mọi kết nối nhưng có URL rất dài nên không có login hoặc kiểm tra quyền.

Open design không cấm giảm khả năng khám phá bề mặt tấn công; nó yêu cầu **không biến việc ít người biết thành điều kiện an toàn duy nhất**.

## 3. Vì sao secrecy của implementation thường không bền vững?

Ứng dụng vận hành trong môi trường có nhiều cách để quan sát hành vi. Ngay cả khi repository là riêng tư, một phần implementation vẫn có thể được suy luận qua:

1. **Ứng dụng phía client:** JavaScript, mobile application, binary, source map, dữ liệu trình duyệt và request mạng có thể bộc lộ nhiều chi tiết.
2. **API và giao thức:** client hợp lệ phải biết cách gửi yêu cầu; tên route, cấu trúc payload và phản hồi có thể bị quan sát hoặc tái tạo.
3. **Lỗi cấu hình và triển khai:** debug endpoint, thông báo lỗi chi tiết, tệp backup, artifact hoặc log có thể tiết lộ thông tin.
4. **Thành phần bên thứ ba:** SDK, thư viện, giao thức chuẩn và plugin khiến một phần logic được chia sẻ rộng rãi.
5. **Người dùng và nhân viên có quyền:** tài liệu, quyền truy cập code, hoạt động hỗ trợ hoặc sự cố bảo mật có thể làm lộ kiến thức nội bộ.
6. **Phân tích hành vi:** nhiều quyết định của hệ thống có thể được suy ra từ kết quả cho phép/từ chối, thời gian phản hồi hoặc giới hạn sản phẩm.

Cần **giả định đối thủ có đủ hiểu biết về cơ chế** để thử các đường nhạy cảm, không đặt cược rằng họ sẽ không tìm ra. Đây là giả định thiết kế nhằm tăng sức bền, không phải lời khẳng định mọi kẻ tấn công đều biết toàn bộ hệ thống hoặc có thể làm mọi thứ.

### 3.1. Threat model theo hướng “cơ chế đã được biết”

Trong một buổi review, thay câu hỏi “endpoint này có khó tìm không?” bằng các câu hỏi:

- Nếu actor biết toàn bộ đường dẫn và tham số, **server kiểm tra điều kiện nào trước khi thực hiện thao tác**?
- Nếu actor đã đăng nhập nhưng không thuộc tenant hoặc dự án, điều gì chặn việc thay `resource_id`?
- Nếu token bị đánh cắp, scope, audience, expiry, giới hạn phiên và quyền dữ liệu **giảm tác động** đến đâu?
- Nếu kẻ tấn công biết thuật toán mã hóa, việc không có khóa có ngăn giải mã và giả mạo bản tin không?
- Nếu actor hiểu rõ các bước workflow, có thể gọi endpoint cập nhật trạng thái mà bỏ qua người duyệt không?
- Nếu service nội bộ bị chiếm quyền, IAM, network policy và quyền database có ngăn đọc dữ liệu ngoài nhiệm vụ không?

Những câu hỏi này kết nối open design với **trust boundary**, đặc quyền tối thiểu, complete mediation và defense in depth. Một luồng có thể được biết hoàn toàn mà vẫn phải bị từ chối khi thiếu quyền.

## 4. Nhận diện các anti-pattern dựa vào bí mật implementation

| Anti-pattern | Giả định sai | Hệ quả | Kiểm soát đúng hướng |
| --- | --- | --- | --- |
| **Endpoint “ẩn” không có authorization** | “Không ai biết `/internal/export-all`.” | Một người phát hiện đường dẫn có thể xuất dữ liệu. | AuthN/AuthZ, giới hạn mạng, quyền xuất riêng, audit. |
| **Dựa vào UUID khó đoán** | “Không thể đoán `document_id` nên không cần kiểm tra owner.” | ID lộ qua email, log hoặc URL có thể mở quyền đọc. | Phân quyền theo đối tượng/tenant ở backend. |
| **Role hoặc tenant do client khai** | “Client chính thức sẽ không gửi `is_admin=true` sai.” | Client có thể bị thay đổi hoặc mô phỏng. | Lấy danh tính/thuộc tính từ nguồn được xác minh. |
| **Tự tạo thuật toán mã hóa bí mật** | “Kẻ tấn công không biết cách biến đổi dữ liệu.” | Khi cơ chế bị suy ra, toàn bộ hệ thống có thể bị ảnh hưởng. | Primitive/giao thức mật mã đã được thẩm định, quản lý khóa. |
| **Ẩn tên trường quan trọng** | “Không ai biết `approved` hoặc `price_override`.” | Request tự tạo hoặc đường API khác thay đổi trạng thái. | Kiểm soát server-owned fields, state transition và SoD. |
| **Dùng mã hóa biểu diễn thay mã hóa bảo mật** | “Base64/hex làm dữ liệu không đọc được.” | Bất cứ ai có dữ liệu đều có thể giải mã biểu diễn. | TLS, mã hóa phù hợp, phân quyền và quản lý khóa. |
| **Tự tin vì chạy mạng nội bộ** | “Không ai bên ngoài biết IP hoặc route.” | Workload bị chiếm quyền có thể gọi nội bộ. | Service identity, mTLS khi cần, network segmentation, AuthZ. |
| **Tin nút bị ẩn trên UI** | “User không thấy nút xóa thì không thể xóa.” | HTTP request trực tiếp vẫn có thể gọi endpoint. | Kiểm tra action/resource trên server tại thời điểm sử dụng. |
| **Chỉ dùng khóa chung hardcode** | “Khóa nằm trong binary nên không ai tìm được.” | Khóa có thể bị trích xuất; mọi instance bị ảnh hưởng. | KMS/secret manager, khóa theo phạm vi, rotation và audit. |
| **“Mã nội bộ không cần review”** | “Chỉ ít người biết thuật toán nên không có rủi ro.” | Lỗi logic không được kiểm thử, tồn tại lâu. | Threat modeling, review, negative tests, kiểm tra thay đổi. |

Những ví dụ trên không có nghĩa phải công khai đường dẫn quản trị, token hoặc chi tiết hạ tầng cho mọi người. Nguyên tắc là **giảm thông tin bị lộ khi hợp lý nhưng không thay thế kiểm soát bắt buộc bằng sự kín đáo**.

## 5. Thiết kế phân quyền khi người gọi biết mọi endpoint

Giả sử một hệ thống cho phép học viên xem bài nộp. Có endpoint:

```text
GET /api/submissions/{submission_id}
```

Một cách làm thiếu an toàn:

```python
# Pseudocode CÓ LỖ HỔNG: không sử dụng trong sản phẩm.
def get_submission(request, submission_id):
    if not request.has_valid_login():
        raise Unauthorized()

    # Không kiểm tra request thuộc học viên/tenant nào!
    return repository.get_any_submission(submission_id)
```

Chỉ cần một ID hợp lệ bị lộ, actor khác có thể xem bài nộp. Đây là lỗi **Broken Object Level Authorization (BOLA/IDOR)**. Giấu tên endpoint, đổi định dạng ID hoặc chỉ hiển thị ID trong giao diện không khắc phục được lỗi gốc.

Thiết kế hướng open design:

```python
# Pseudocode minh họa logic kiểm soát; không phải mã production.
def get_submission(request, submission_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    tenant_id = verify_active_tenant(actor)

    submission = repository.find_scoped(
        id=submission_id,
        tenant_id=tenant_id,
    )
    if submission is None:
        raise NotFound()

    decision = policy.can_read_submission(actor, submission)
    if decision is not True:  # DENY/UNKNOWN/ERROR đều không cấp quyền.
        raise Forbidden()

    audit.record_access(actor.id, submission.id, "read", "allowed")
    return serialize_authorized_fields(actor, submission)
```

Trong đó:

- Actor được xác thực bằng cơ chế đáng tin, không lấy `user_id` từ input tự khai.
- Tài nguyên được truy vấn theo tenant đã xác minh; việc **đã biết ID không làm nảy sinh quyền**.
- Quyết định phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh** ở phía server.
- Dữ liệu trả về chỉ chứa trường mà chủ thể được xem.
- Trạng thái lỗi không chuyển thành `ALLOW`; audit ghi thông tin cần thiết nhưng không lộ payload nhạy cảm.

**Giới hạn ví dụ:** cần kiểm tra tương tự ở `download`, `export`, API quản trị, cache, GraphQL resolver, webhook, queue và worker. Nếu một endpoint thứ hai bỏ kiểm tra, tính an toàn toàn hệ thống vẫn có thể phụ thuộc vào việc đường đó chưa bị phát hiện.

### 5.1. URL được ký và token ngẫu nhiên có mâu thuẫn với open design không?

Không. **Bearer token hoặc URL được ký** có thể là một cơ chế cấp quyền hợp lệ: ai nắm giữ một giá trị bí mật đủ mạnh, còn hiệu lực và đúng scope có thể thực hiện hành động được ủy quyền. Sự an toàn khi đó phụ thuộc vào **tính bí mật và không thể giả mạo của credential**, không phụ thuộc vào việc giấu thuật toán phát hành hoặc tên endpoint.

Cần làm rõ giới hạn:

- URL được ký nên giới hạn tài nguyên, hành động và thời hạn phù hợp; tránh dùng một URL vô thời hạn cho dữ liệu nhạy cảm.
- URL là **bearer capability**: người có URL hợp lệ thường có thể dùng nó trong phạm vi được cấp; cân nhắc rủi ro bị chuyển tiếp, ghi log và thu hồi.
- Nếu cần ràng buộc danh tính người dùng, chỉ URL được ký có thể chưa đủ; có thể phải xác thực/ủy quyền thêm ở nơi nhận theo thiết kế.
- Token phải được bảo vệ trong quá trình truyền/lưu; không đưa vào analytics, log hoặc nơi dễ rò rỉ.
- Không tự tạo “chữ ký” bằng cách biến đổi chuỗi bí mật kiểu tự chế; dùng cơ chế mật mã và API đã được kiểm chứng.

Điểm mấu chốt: đối thủ có thể biết **đầy đủ cách tạo và kiểm tra URL**, nhưng không thể tự tạo credential hợp lệ nếu không có bí mật/quyền cần thiết.

## 6. Mật mã: giấu khóa, không giấu thuật toán

Mật mã cung cấp minh họa rõ nhất về open design. Các thuật toán và giao thức đã được nghiên cứu rộng có thể được mô tả công khai mà vẫn tạo bảo vệ khi **khóa được quản lý đúng** và cách triển khai tuân thủ các điều kiện an toàn.

### 6.1. Các lựa chọn thiết kế phù hợp

- **Mã hóa khi truyền:** sử dụng TLS được hỗ trợ với xác minh chứng chỉ và peer; không tự viết giao thức handshake.
- **Mã hóa dữ liệu khi lưu:** chọn cơ chế mã hóa phù hợp threat model; bảo vệ khóa trong KMS/HSM/secret manager khi thích hợp.
- **Mã hóa có xác thực:** với dữ liệu ứng dụng cần bảo vệ bí mật và tính toàn vẹn, dùng các cơ chế AEAD được thư viện hỗ trợ phù hợp, ví dụ AES-GCM hoặc ChaCha20-Poly1305. Phải tuân thủ yêu cầu về nonce, khóa và dữ liệu xác thực bổ sung.
- **Hash mật khẩu:** dùng thuật toán chuyên dụng cho password hashing như Argon2id với tham số phù hợp; không dùng mã hóa có thể giải ngược nếu chỉ cần xác minh mật khẩu.
- **Chữ ký và token:** dùng thư viện/tiêu chuẩn được hỗ trợ, kiểm tra đúng thuật toán chấp nhận, issuer, audience, thời hạn và loại token theo ngữ cảnh.
- **Đổi khóa và khôi phục:** lên kế hoạch cấp/thu hồi, rotation, phiên bản khóa và backup trước khi triển khai dữ liệu thật.

Không nên kết luận một thiết kế an toàn chỉ vì “dùng AES” hay “có JWT”: lỗi tạo nonce, dùng lại khóa sai mục đích, bỏ xác minh chữ ký, để lộ secret hoặc sai phân quyền vẫn có thể làm lộ dữ liệu.

### 6.2. Ví dụ: mã hóa với thuật toán công khai

```mermaid
flowchart LR
    P["Plaintext"]
    E["Thuật toán mã hóa công khai"]
    K["Khóa bí mật được bảo vệ"]
    C["Ciphertext + metadata"]
    D["Giải mã/xác minh đúng khóa"]
    O["Plaintext cho chủ thể được phép"]

    P --> E
    K --> E
    E --> C
    C --> D
    K --> D
    D --> O
```

Đối thủ biết thuật toán và định dạng ciphertext không đồng nghĩa họ có khóa hoặc quyền dùng khóa. Hệ thống cần **giới hạn ai có thể gọi chức năng giải mã** và bảo vệ đường trả plaintext; nếu API trả mọi dữ liệu đã giải mã cho tài khoản đăng nhập bất kỳ, mật mã vẫn không cứu được phân quyền sai.

Một triển khai có thể giữ kín mã nguồn vì lý do sở hữu trí tuệ, nhưng bộ tiêu chí an ninh phải được đánh giá dưới giả định kẻ tấn công có thể suy ra logic mã hóa. Không đặt an toàn dài hạn vào một biến đổi byte hoặc bảng thay thế “độc quyền”.

### 6.3. Tại sao không tự tạo một “mã hóa đơn giản”?

Một thuật toán tự chế có thể vượt qua thử nghiệm “dữ liệu mã hóa nhìn không đọc được”, nhưng thiếu bảo đảm về **tính bí mật, tính toàn vẹn, xác thực, khả năng chống phát lại và an toàn khi sử dụng khóa nhiều lần**. Khi thuật toán bị khám phá, không có lớp phòng vệ đáng tin nào còn lại.

Nguyên tắc economy of mechanism và open design cùng gợi ý dùng cơ chế đã được xem xét rộng, giảm logic tự phát triển, kiểm chứng các cấu hình thực tế và tập trung vào quản lý khóa, đặc quyền và threat boundary.

## 7. Phân biệt bí mật hợp lệ với các loại thông tin hệ thống

### 7.1. Keys, credentials, capability và dữ liệu cần bảo vệ

Việc bảo vệ credential **không mâu thuẫn** với open design. Một giao thức xác thực phải chấp nhận thực tế rằng cách gửi request có thể công khai; bí mật cần giữ là chứng cứ quyền như khóa, mật khẩu, token hoặc khả năng ký.

Tuy vậy, cần tránh dựa **duy nhất** vào bí mật credential trong mọi tình huống. Nếu một API key bị lộ, đặc quyền tối thiểu, scope, thời hạn, quota, ràng buộc môi trường và quan sát có thể giới hạn hậu quả.

Ví dụ worker gửi email không nên dùng cùng credential quản trị database; nếu tấn công vào worker, kẻ tấn công có thể biết giao thức và mọi endpoint nhưng **quyền của credential worker** vẫn không cho phép xóa dữ liệu học viên.

### 7.2. Secrets không được nằm trong bản phát hành

Bí mật thật sự phải có vòng đời: sinh, cấp phát, sử dụng, xoay vòng, thu hồi và hủy. Không hardcode khóa hoặc token trong source, biến build công khai, tài liệu, container image, mã JavaScript tải xuống trình duyệt hoặc log.

Một ứng dụng mobile/client không phải kho an toàn để chứa **server-side master secret**: người dùng sở hữu client có thể quan sát và phân tích ứng dụng. Nếu client cần truy cập dữ liệu, backend nên cấp quyền theo danh tính hoặc credential ngắn hạn đúng phạm vi, thay vì phân phối khóa quản trị chung cho mọi bản cài.

### 7.3. Hạn chế thông tin rò rỉ vẫn quan trọng

Open design không yêu cầu phản hồi API phơi bày stack trace, cấu trúc database, IP nội bộ hay toàn bộ chính sách cho người không có quyền. **Information disclosure** có thể giúp đối phương khai thác lỗi khác. Việc che bớt thông tin không cần thiết vẫn là kiểm soát hợp lý, nhưng an toàn của hành động nhạy cảm phải không phụ thuộc vào nó.

Ví dụ server có thể trả thông báo lỗi chung để không tiết lộ sự tồn tại của file ngoài quyền; đồng thời ghi audit nội bộ có kiểm soát. Đó là bảo vệ thông tin, **không phải dùng lỗi mơ hồ làm cơ chế phân quyền**.

## 8. Kiến trúc phòng vệ chiều sâu dưới giả định implementation đã lộ

Một nền tảng học tập nhiều tenant gồm client, Gateway, Enrollment API, Course Service, database, queue và Notification Worker. Hãy giả định actor biết tất cả route và cấu trúc message.

```mermaid
flowchart TD
    U["Client / người dùng"]
    G["Gateway: TLS + identity"]
    A["Enrollment API: kiểm tra quyền đối tượng"]
    S["Course Service: xác minh nghiệp vụ"]
    DB[("Tenant-scoped database")]
    Q[("Notification Queue")]
    W["Worker: service identity giới hạn"]
    M[("Audit / Alert")]

    U -->|"Request đã biết format"| G
    G --> A
    A -->|"Quyền và tenant đã xác minh"| S
    S --> DB
    S -->|"Event đã kiểm soát"| Q
    Q --> W
    A -.-> M
    S -.-> M
    W -.-> M
```

Những ranh giới cần kiểm tra:

| Trust boundary | Đối thủ có thể biết | Control vẫn phải giữ đúng |
| --- | --- | --- |
| **Client → Gateway** | URL, HTTP method, headers, JavaScript UI | TLS, xác thực, giới hạn yêu cầu, không tin claim tự khai. |
| **Gateway → API** | Cách Gateway chuyển principal và request | Xác minh nguồn context tin cậy; API kiểm tra action/resource. |
| **API → Course Service** | Tên RPC, message schema, danh sách thao tác | Danh tính dịch vụ, quyền gọi và điều kiện nghiệp vụ. |
| **Service → Database** | Tên bảng, schema, mẫu truy vấn | Quyền DB theo chức năng, giới hạn tenant, ngăn thao tác trái phép. |
| **Service → Queue → Worker** | Topic, event schema, tên job | ACL producer/consumer, xác minh dữ liệu job, idempotency và scope workload. |
| **Service → Audit/Monitoring** | Tên event và cách ghi nhận | Bảo vệ tính toàn vẹn log, không ghi credential hoặc dữ liệu dư, có cảnh báo. |

**Một kiểm soát không thay được tất cả kiểm soát khác.** TLS bảo vệ kênh truyền, không kiểm tra người dùng được xem điểm nào. Mã hóa ổ đĩa không ngăn service đọc dữ liệu vượt quyền. WAF không hiểu đầy đủ điều kiện enrollment. Open design giúp nhóm **nêu rõ lý do tồn tại của mỗi lớp** và không giả định lớp nào an toàn chỉ vì chưa công bố.

### 8.1. Lỗi chung và phạm vi ảnh hưởng

Nếu tất cả service đều tin `tenant_id` trong header do client tự gửi, nhiều lớp kiểm tra có thể cùng thất bại. Cần phân biệt:

- **Danh tính được xác thực** từ token/session hoặc workload identity có xác minh.
- **Phạm vi tenant và quyền tài nguyên** được kiểm chứng từ nguồn có thẩm quyền.
- **Yêu cầu đầu vào** có thể cung cấp `resource_id` để tra cứu nhưng không thể tự chứng minh chủ sở hữu.
- **Quyền hạ tầng của service** chỉ đủ cho nhiệm vụ, để giảm bán kính ảnh hưởng nếu một service bị chiếm quyền.

Cấu trúc này vẫn có ý nghĩa khi mọi người đã biết chính xác endpoint, schema và tên policy.

## 9. Case study: khóa học trả phí và đường tải nội dung “bí mật”

Một nền tảng cung cấp video bài giảng trả phí. Phiên bản đầu dùng URL dạng:

```text
https://media.example.invalid/courses/intro-architecture/lessons/
  hidden-9f2ab4/video.mp4
```

Dù tên file khó đoán, máy chủ lưu trữ cho phép người có URL tải trực tiếp, không có hạn dùng, không gắn tài khoản hoặc quyền khóa học. Một học viên được phép tải có thể chia sẻ URL cho người chưa mua; link có thể bị ghi trong log hoặc xuất hiện ở nơi khác.

**Lưu ý:** URL trên dùng miền `example.invalid` để minh họa, không đại diện cho hệ thống thật. Nếu sản phẩm chủ ý thiết kế **bearer link** cho tài liệu ít nhạy cảm, việc người có link chia sẻ có thể là chức năng được chấp nhận theo threat model. Nhưng nếu yêu cầu nghiệp vụ là **chỉ học viên có enrollment hợp lệ xem video**, chỉ dùng URL dài không đáp ứng mục tiêu.

### 9.1. Mục tiêu bảo mật rõ ràng

> `OBJ-CONTENT-01`: Video chỉ được truy cập theo phạm vi entitlement của người dùng hoặc thông qua một capability hợp lệ được cấp có chủ đích. Việc biết URL, tên file, nội dung client và thuật toán tạo link không đủ để tạo quyền đọc ngoài phạm vi đã định.

Điều kiện kiểm chứng bao gồm trạng thái enrollment còn hiệu lực, tenant đúng, yêu cầu xuất link chỉ dành cho actor có quyền, thời hạn link nếu dùng bearer capability, quyền storage và khả năng thu hồi hoặc giảm cửa sổ truy cập phù hợp.

### 9.2. Thiết kế lại có các lớp rõ ràng

1. **Khởi tạo yêu cầu:** client gửi `course_id` và `lesson_id`; backend không tin `enrolled=true` do client tự khai.
2. **Xác thực:** xác minh user/session hoặc client credential hợp lệ.
3. **Phân quyền:** kiểm tra enrollment và trạng thái khóa học với tài nguyên đúng tenant.
4. **Cấp quyền tải:** nếu hợp lệ, backend trả nội dung qua đường được bảo vệ hoặc phát URL có chữ ký/scope/thời hạn phù hợp.
5. **Storage:** kho video không cấp quyền public tùy ý; chỉ thành phần được chỉ định có quyền phát hoặc ký capability.
6. **Quan sát:** log hành động và kết quả kiểm tra quyền, không ghi toàn bộ token/link nhạy cảm.
7. **Thu hồi và lỗi:** hết quyền hoặc không xác minh được quyền thì không phát link mới; quyền dùng link đã phát phải tuân theo semantics của cơ chế và thời hạn được chấp nhận.

### 9.3. Kiểm thử bằng giả định người dùng biết implementation

| Test | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| **Positive** | Học viên có enrollment hợp lệ xin xem video của khóa mình được học | Có nội dung hoặc capability đúng phạm vi. |
| **Negative – URL trực tiếp** | Người chưa mua biết chính xác đường dẫn file trong storage | Không được đọc file private. |
| **Negative – giả quyền** | Client gửi `enrolled=true` hoặc sửa `user_id` trong request | Không cấp quyền do trường tự khai. |
| **Negative – chéo tenant** | User tenant A yêu cầu video riêng của tenant B | Từ chối. |
| **Negative – token sai** | Token hết hạn, sai audience hoặc chữ ký không hợp lệ | Không xác thực/không cấp quyền. |
| **Negative – capability hết hạn** | Dùng URL được ký sau thời hạn | Bị từ chối theo cơ chế ký được chọn. |
| **Failure – phụ thuộc lỗi** | Enrollment service hoặc policy engine không phản hồi | Không cấp link mới bằng cách bỏ kiểm tra quyền. |
| **Workload scope** | Notification Worker cố gọi API cấp link/quyền ký | Bị từ chối nếu không cần quyền đó. |
| **Audit** | Dùng token thử và kiểm tra log | Không lộ token, URL ký hoặc dữ liệu cá nhân không cần thiết. |

Một bài kiểm thử “đoán URL không thành công” **không đủ**: nó chỉ chứng minh mẫu URL khó đoán trong các lần thử. Bằng chứng mạnh hơn là người thử đã biết **chính xác** đường dẫn hoặc ID hợp lệ mà vẫn bị ngăn nếu không có quyền.

## 10. Open design và các cơ chế xác thực, ký số, chống giả mạo

Có những cơ chế phải được giữ bí mật **khóa hoặc credential**, nhưng giao thức hoàn toàn có thể được mô tả công khai.

### 10.1. Chữ ký thông điệp: ai cũng biết phương pháp, không ai có khóa thì không tự ký hợp lệ

Giả sử một webhook từ nhà cung cấp chứa event và chữ ký xác thực. Một thiết kế hợp lý thường cần:

- Xác minh chữ ký bằng khóa/credential đã được quản lý đúng, không dựa vào IP hay một header tự khai như bằng chứng duy nhất.
- Xác định chính xác byte/canonical representation được ký, thuật toán được chấp nhận và phiên bản khóa.
- Kiểm soát chống phát lại theo nhu cầu, ví dụ timestamp/nonce hoặc event ID đã xử lý.
- Kiểm tra nội dung event có phù hợp **trạng thái giao dịch và quyền nghiệp vụ** tại bên nhận.
- Xử lý sai chữ ký, khóa không tìm thấy, dữ liệu thiếu và thời gian không hợp lệ bằng từ chối có kiểm soát.

**Không tự thiết kế giao thức chữ ký nếu nhà cung cấp đã công bố quy trình chuẩn.** Mục tiêu không phải tạo header bí mật khó đoán, mà là xây bằng chứng không thể bị giả mạo trong threat model.

### 10.2. Token có chữ ký không tự động bảo đảm bí mật và quyền

Một JWT được ký phù hợp giúp bên nhận kiểm tra tính toàn vẹn và nguồn phát hành theo cấu hình xác minh, **không tự mã hóa nội dung claim**. Do đó:

- Không nhét thông tin bí mật vào claim và giả định người nhận không đọc được.
- Bên nhận cần kiểm tra chữ ký theo thuật toán được chấp nhận, issuer, audience, expiry và các điều kiện liên quan.
- `role` có trong token vẫn có thể chưa đủ cho quyền với từng `document_id`; phải đánh giá theo tài nguyên và trạng thái hiện tại.
- Hệ thống phải quản lý luồng thu hồi, rotation và quyền với token đã phát theo mô hình rủi ro.

Điều này hoàn toàn phù hợp open design: biết format JWT và logic xác minh không làm actor tự có khả năng tạo token đáng tin hoặc truy cập tài nguyên ngoài quyền.

## 11. Open design, open source và minh bạch kỹ thuật

Ba khái niệm cần tách biệt:

| Khái niệm | Nội dung chính | Điều không thể suy ra |
| --- | --- | --- |
| **Open design (nguyên tắc bảo mật)** | An toàn không được phụ thuộc vào giấu cơ chế. | Không yêu cầu toàn bộ source/config phải public. |
| **Open source (mô hình phân phối phần mềm)** | Mã nguồn được cung cấp theo giấy phép nhất định. | Không tự chứng minh code đúng, không lỗ hổng hoặc mọi người đã review. |
| **Minh bạch và review thiết kế** | Kiến trúc, policy và giả định được đủ người có trách nhiệm đánh giá. | Không đồng nghĩa phải công bố secret, log nhạy cảm hoặc dữ liệu khách hàng. |

Công bố mã nguồn có thể tăng khả năng kiểm tra và nhận phản hồi, nhưng kết quả còn phụ thuộc chất lượng review, test, bảo trì, quá trình phân phối và cấu hình. Một thư viện mở nhưng không ai cập nhật có thể nhiều rủi ro; một implementation đóng nhưng được thiết kế theo tiêu chuẩn, kiểm thử và đánh giá độc lập có thể đáp ứng open design.

**Không dùng “mã nguồn đóng” như bằng chứng bảo mật.** Đội phát triển cần có tài liệu security objective, trust boundary, kiểm tra quyền và hành vi lỗi để review có thể đánh giá, dù repository có công khai hay không.

### 11.1. Quản lý tiết lộ thông tin có trách nhiệm

Phân biệt **review có thể tiếp cận** với **xuất bản mọi bí mật**. Có thể chia sẻ thiết kế, logic bảo vệ và hợp đồng API cho các reviewer được ủy quyền, đồng thời giới hạn các thông tin vận hành nhạy cảm theo chính sách. Khi tiếp nhận báo cáo lỗ hổng, quy trình nên hỗ trợ điều tra, khắc phục và công bố phù hợp; không coi việc phát hiện cấu trúc endpoint là lỗi của người báo cáo.

Giữ kín credential vẫn là yêu cầu; minh bạch về thuật toán không cho phép đưa private key, token production, secret KMS hoặc dữ liệu cá nhân vào repository hay tài liệu công khai.

## 12. Liên hệ với các nguyên tắc thiết kế an toàn khác

Open design nằm trong một tập nguyên tắc bổ sung lẫn nhau:

| Nguyên tắc | Mối liên hệ |
| --- | --- |
| **Least privilege** | Khi actor biết cơ chế, giới hạn quyền của user/workload làm giảm tác động nếu credential hoặc service bị lạm dụng. |
| **Secure defaults** | Tài khoản, API, bucket và chức năng mới mặc định bị giới hạn; không dựa việc chúng chưa được công bố để coi là an toàn. |
| **Defense in depth** | Dùng nhiều lớp ngăn, hạn chế, phát hiện và phục hồi để không phụ thuộc vào một giả định duy nhất. |
| **Fail securely** | Lỗi xác thực, phân quyền, KMS hoặc signature verification không được chuyển sang allow hoặc plaintext fallback. |
| **Complete mediation** | Mọi đường truy cập tài nguyên nhạy cảm được kiểm tra, kể cả endpoint phụ, worker, cache và admin API. |
| **Economy of mechanism** | Dùng cơ chế được hiểu rõ, đơn giản và có thể review; hạn chế protocol, thuật toán và nhánh đặc biệt tự chế. |
| **Separation of duties** | Biết quy trình duyệt không cho phép maker tự duyệt; điều kiện độc lập phải được thực thi trên server và tại executor. |
| **Giảm bề mặt tấn công** | Tắt endpoint/cổng/thành phần không cần, giới hạn quyền; giảm exposure là lớp bổ sung chứ không là bảo mật duy nhất. |

Một kiến trúc đúng thường có **các điều kiện có thể diễn đạt công khai**, ví dụ “chỉ giảng viên được phân công sửa điểm lớp của mình”, và một cơ chế cưỡng chế quyền cụ thể, thay vì hy vọng mọi người không biết đường gọi.

## 13. Quy trình review quyết định kiến trúc theo open design

### Bước 1. Xác định tài sản và security objective

Liệt kê dữ liệu, quyền quản trị, hoạt động tài chính, việc phát hành, khả năng khôi phục và hậu quả nếu bị lộ hoặc sửa. Diễn đạt mục tiêu bằng ngôn ngữ có thể kiểm tra: “actor ngoài tenant không đọc được dữ liệu”, “người tạo không tự duyệt”, “worker không thể thay IAM”.

### Bước 2. Vẽ đường đi và đánh dấu trust boundary

Bao gồm client, Gateway, API, backend, queue, worker, storage, database, secret service, đối tác, log và CI/CD. Với mỗi luồng, xác định **danh tính, dữ liệu, quyền và điểm quyết định**.

### Bước 3. Liệt kê các giả định “đối thủ không biết”

Tìm câu nói kiểu:

- “API này không có trong tài liệu.”
- “Chúng tôi dùng thuật toán nội bộ.”
- “ID rất dài nên không ai đoán được.”
- “Role nằm trong JavaScript nên người dùng không chỉnh.”
- “Service nằm trong VPC riêng.”
- “Chỉ admin biết cổng hỗ trợ.”
- “Chưa ai đọc được source.”

Chuyển mỗi giả định thành bài kiểm tra: **nếu thông tin đã biết, còn control nào chặn hành vi trái quyền?**

### Bước 4. Xác định bí mật thật và vòng đời của chúng

Đánh dấu những thứ có vai trò credential: khóa mã hóa, khóa ký, token, mật khẩu, secret service. Kiểm tra cách sinh, lưu, cấp phát, phạm vi quyền, rotation, thu hồi, audit và backup/recovery. Không trộn chúng vào code client hay log.

### Bước 5. Thiết kế các điểm enforcement độc lập với việc giấu cơ chế

Đảm bảo xác thực, phân quyền theo đối tượng, service IAM, network policy, mã hóa và quy trình phê duyệt ở đúng nơi. Chỉ **ALLOW** khi kiểm chứng được đầy đủ điều kiện; thông tin không xác định hoặc lỗi nhạy cảm phải dẫn đến từ chối có kiểm soát.

### Bước 6. Viết test ở mức biết rõ implementation

Dùng test client trực tiếp thay vì chỉ UI; lấy ID đúng của tài nguyên ngoài quyền, gọi endpoint “internal” bằng danh tính thiếu quyền, phát event giả/lặp trong môi trường thử, dùng token sai hoặc giả định người thử biết schema. Kiểm tra cả **trạng thái dữ liệu và side effect**, không chỉ HTTP status.

### Bước 7. Rà soát rủi ro còn lại và đưa vào vận hành

Đánh giá phụ thuộc chung, phạm vi nếu credential bị lộ, độ trễ/khả dụng của policy service, việc cấp quyền thủ công, log, phát hiện bất thường và khả năng thu hồi. Đưa kiểm tra vào pipeline và tái đánh giá khi thêm endpoint, service, vendor, quyền hoặc loại dữ liệu.

## 14. Ma trận kiểm thử: implementation đã biết nhưng quyền vẫn đúng

| Mã | Tình huống thử | Điều cần chứng minh |
| --- | --- | --- |
| `OD-01` | User hợp lệ truy cập tài nguyên của chính mình | Chức năng được phép vẫn hoạt động. |
| `OD-02` | User biết ID của tài nguyên thuộc người khác | Bị từ chối bởi kiểm tra quyền đối tượng, không phụ thuộc ID khó đoán. |
| `OD-03` | User gọi trực tiếp route “internal” đã bị lộ | Không thực hiện hành động nếu thiếu identity/role/scope phù hợp. |
| `OD-04` | Client giả trường `is_admin=true`, `tenant_id` hoặc `approved=true` | Server không dùng claim tự khai làm bằng chứng quyền. |
| `OD-05` | Worker biết toàn bộ schema nhưng thử dùng credential để đọc dữ liệu ngoài phạm vi | IAM/DB/storage từ chối, ghi nhận đúng. |
| `OD-06` | Tài nguyên private có đường tải legacy/GraphQL/export | Các đường đều thực thi chính sách tương đương. |
| `OD-07` | Giả request có token sai chữ ký/audience/hết hạn | Bị từ chối, không bỏ xác minh. |
| `OD-08` | Đối thủ biết thuật toán mã hóa nhưng không có khóa | Không tự giải mã/giả mạo bản tin hợp lệ trong threat model đã chọn. |
| `OD-09` | KMS/policy engine không phản hồi | Không fallback plaintext hoặc cấp quyền bằng suy đoán. |
| `OD-10` | URL ký đúng scope nhưng hết thời hạn | Không còn cho phép thao tác theo cơ chế được thiết kế. |
| `OD-11` | Actor biết tên event và gửi event giả vào queue | Worker xác minh nguồn, job, quyền và trạng thái trước side effect. |
| `OD-12` | Người tạo biết chi tiết luồng phê duyệt và gọi endpoint duyệt | Không thể tự duyệt hoặc nhảy trạng thái. |
| `OD-13` | Credential có quyền đọc bị lộ, actor cố dùng để xóa hoặc cấp quyền | Giới hạn đặc quyền ngăn thao tác ngoài scope. |
| `OD-14` | Nhập dữ liệu test chứa token giả rồi kiểm tra log | Log và trace không lưu credential ngoài quy định. |
| `OD-15` | Triển khai mới từ template sau khi công bố thiết kế | Secure defaults vẫn được áp, không sinh route/bucket public trái quy định. |

**Lưu ý về kiểm thử mật mã:** không thể “chứng minh an toàn tuyệt đối” bằng một vài lần thử giải mã thất bại. Bằng chứng cần dựa vào thuật toán và chế độ phù hợp, phân tích threat model, cách sử dụng thư viện, quản lý nonce/khóa và kiểm tra triển khai. Tương tự, một tập negative tests đạt không bảo đảm mọi lỗi BOLA đã được loại bỏ; cần đánh giá toàn bộ đường có thể truy cập dữ liệu.

## 15. Bài tập thực hành: hệ thống cấp chứng chỉ và tải kết quả

Một hệ thống học tập có `Certificate API`, `Credential Service`, `Object Storage` và `Delivery Worker`. Chứng chỉ có thể riêng tư hoặc được công khai có chủ đích theo lựa chọn của người học. Thiết kế hiện tại:

- Backend cho tải chứng chỉ qua đường `/private-certs/{random_id}` không có authorization vì “ID không thể đoán”.
- Ứng dụng mobile chứa một API key dùng chung để gọi `/internal/issue-certificate`.
- Mã QR chứng chỉ có chứa toàn bộ dữ liệu cá nhân ở dạng Base64.
- Chức năng xác minh chữ ký dùng thuật toán tự chế chưa được review, khóa ký đặt trong container image.
- `Delivery Worker` có quyền tạo, sửa, xóa mọi chứng chỉ và đọc tất cả secret.
- UI ẩn nút “Issue” với học viên chưa hoàn thành, nhưng API tin `completed=true` từ client.
- Khi Credential Service không phản hồi, API tự cấp chứng chỉ ở chế độ “compatibility”.

**Yêu cầu:**

1. Tìm tối thiểu sáu chỗ thiết kế phụ thuộc vào giấu implementation, tên endpoint hoặc credential dễ lộ.
2. Phân biệt bí mật hợp lệ cần quản lý với chi tiết cơ chế có thể công khai mà vẫn an toàn.
3. Đề xuất hai security objectives: một cho phát hành, một cho tải hoặc xác minh chứng chỉ.
4. Vẽ ít nhất ba trust boundary và xác định điểm cưỡng chế quyền.
5. Viết ba negative tests, một failure test, một test về công khai chứng chỉ có chủ đích.
6. Giải thích vì sao thay ID tuần tự thành UUID **không tự sửa** lỗi truy cập trái quyền.

### Gợi ý đáp án

| Vấn đề | Cải thiện hợp lý | Bằng chứng kiểm chứng |
| --- | --- | --- |
| Chỉ dựa vào `random_id` | Tài nguyên private phải được phân quyền theo owner/tenant hoặc capability được cấp có chủ đích | User A biết ID của B vẫn không tải được chứng chỉ riêng tư. |
| API key admin nằm trong mobile | Không phát master credential cho client; API phát hành kiểm tra danh tính và trạng thái nghiệp vụ phía server | Client sửa request không tự tạo được chứng chỉ. |
| Dữ liệu cá nhân trong QR Base64 | Chỉ đưa tham chiếu/xác minh tối thiểu hoặc nội dung được người dùng chấp thuận; bảo vệ dữ liệu gốc | Người quét QR không thấy dữ liệu ngoài phạm vi công khai đã định. |
| Chữ ký tự chế, khóa trong image | Dùng cơ chế ký/chứng thực đã được review; khóa trong nơi quản lý khóa với IAM tối thiểu | Danh tính không có quyền không ký được; key rotation có quy trình. |
| Worker có quyền quá rộng | Workload identity riêng, chỉ đủ để nhận job và gửi thông báo | Worker không thể ký/sửa chứng chỉ hay đọc secret khác. |
| UI-only check `completed=true` | Enrollment/completion từ nguồn server đáng tin, kiểm tra ngay khi cấp | Request giả `completed` bị từ chối. |
| Fallback không kiểm tra | Fail securely khi nguồn trạng thái không khả dụng | Credential Service timeout không tạo chứng chỉ không hợp lệ. |

**Mục tiêu phát hành:** chỉ backend được ủy quyền có thể phát hành chứng chỉ sau khi xác minh hoàn thành và các điều kiện phê duyệt cần thiết; biết tên endpoint, thuật toán và tham số không cho phép tự cấp.

**Mục tiêu tải:** chứng chỉ riêng tư chỉ được xem bởi actor có quyền hoặc capability hợp lệ; chứng chỉ được chọn công khai có thể được xác minh bằng thông tin giới hạn mà không phơi lộ dữ liệu cá nhân không được phép.

**Negative tests:** user khác lấy chứng chỉ private bằng đúng ID; client gửi `completed=true` khi chưa hoàn thành; Delivery Worker dùng quyền để ký chứng chỉ. **Failure test:** nguồn xác minh completion timeout, không cấp mới. **Positive test:** học viên hoàn thành hợp lệ được cấp chứng chỉ, và khi họ chủ động công khai phần thông tin đã chấp thuận, đường xác minh công khai chỉ hiển thị đúng nội dung cho phép.

Tất cả phép thử phải xem cả database, object storage, quyền KMS và log để không có side effect hoặc lộ thông tin ngoài phản hồi trực tiếp của API.

## 16. Checklist khi review thiết kế theo open design

- [ ] Security objective được viết theo hành vi được phép/bị cấm, không theo tên công nghệ hoặc mức độ bí mật của implementation.
- [ ] Kiến trúc vẫn được đánh giá là an toàn khi actor biết endpoint, message schema, thuật toán và đường đi dữ liệu.
- [ ] Không dùng URL khó đoán, ID dài, tên hàm kín hoặc giao diện ẩn làm cơ chế phân quyền duy nhất.
- [ ] Danh tính, tenant, quyền sở hữu và trạng thái tài nguyên được xác minh ở nguồn có thẩm quyền, không lấy từ claim client tự khai.
- [ ] Mỗi đường có thể đọc/sửa dữ liệu nhạy cảm đều có kiểm tra quyền phù hợp, gồm export, queue, worker và endpoint admin/legacy.
- [ ] Secrets thật như khóa/token/mật khẩu được quản lý đúng vòng đời, không ở mã client, image, log hoặc tài liệu công khai.
- [ ] Mật mã và xác thực token dùng cơ chế/thư viện được thẩm định, có kiểm tra đúng peer, signature, scope và expiry.
- [ ] Các tài nguyên mới có secure defaults, quyền workload giới hạn và cơ chế fail securely khi thiếu nguồn xác minh.
- [ ] Kiểm soát bổ sung như network segmentation, WAF, dữ liệu mã hóa hoặc route không công khai không được xem là thay thế AuthZ nghiệp vụ.
- [ ] Trust boundary và shared failure được mô tả để không có nhiều lớp cùng tin dữ liệu giả.
- [ ] Có positive, negative và failure tests dưới giả định actor đã biết chi tiết triển khai và ID đúng.
- [ ] Audit, observability và tài liệu phục vụ review nhưng không phơi bày credential hoặc dữ liệu cá nhân không cần thiết.
- [ ] Đã tính tới trường hợp credential lộ: scope, thời hạn, thu hồi, rotation và bán kính ảnh hưởng.
- [ ] Các thay đổi kiến trúc, thêm endpoint, client, job hoặc đối tác đều được đánh giá lại trước triển khai.

**Kết luận:** Open design không phải lời kêu gọi công khai mọi chi tiết hệ thống. Đó là cách đặt **tính đúng của kiểm soát bảo mật** lên trên sự kín đáo của implementation: thuật toán, endpoint hoặc sơ đồ có thể được biết, nhưng actor vẫn không thể vượt qua xác thực, phân quyền, giới hạn tài nguyên, quy trình phê duyệt và kiểm soát khóa. Khi thiết kế theo giả định này từ đầu, hệ thống giảm phụ thuộc vào những bí mật dễ mất, thu hẹp bề mặt tấn công và có cơ sở đánh giá kiến trúc an toàn trước khi triển khai.
