# Xây dựng API hồ sơ người dùng

Một ứng dụng thương mại điện tử cần API để người dùng xem và cập nhật hồ sơ, quản lý địa chỉ giao hàng, tải bản sao dữ liệu và yêu cầu xóa tài khoản. Phiên bản đầu chỉ có endpoint GET /users/{id} trả toàn bộ bản ghi trong cơ sở dữ liệu. Ứng dụng gửi userId trong request body, nhân viên hỗ trợ có thể truyền ID bất kỳ và một số trường nội bộ như ghi chú chống gian lận vô tình xuất hiện trong response. API hoạt động, nhưng thiết kế đó có thể làm lộ dữ liệu của người khác và xử lý vượt quá mục đích cần thiết.

Bài thực hành hướng dẫn xây dựng API hồ sơ người dùng theo **Privacy by Design**. Trọng tâm là biến yêu cầu quyền riêng tư thành hợp đồng API, kiểm tra quyền ở cấp đối tượng và trường dữ liệu, minh bạch về mục đích, quản lý lựa chọn, hỗ trợ quyền của chủ thể dữ liệu, giới hạn lưu giữ và tạo bằng chứng vận hành. API chỉ là một phần của hệ thống xử lý; giao diện, backend, log, cache, queue và bên xử lý đều phải tuân theo cùng chính sách.

Trong chương **Thực hành theo tình huống** của học phần **Bảo vệ dữ liệu và quyền riêng tư**, tình huống sử dụng hồ sơ người dùng để luyện tập các nguyên tắc bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động. Các endpoint, schema và mã trạng thái trong bài là **thiết kế minh họa**, cần điều chỉnh theo kiến trúc và quy định áp dụng của tổ chức.

Sau khi hoàn thành, người học có thể:

1. Chuyển yêu cầu nghiệp vụ và quyền riêng tư thành yêu cầu chức năng, dữ liệu và bảo mật.
2. Thiết kế endpoint, request/response schema và luồng xác thực/phân quyền.
3. Giới hạn trường dữ liệu theo mục đích, vai trò và quyền trên từng đối tượng.
4. Thiết kế API cho truy cập, cập nhật, xuất dữ liệu và yêu cầu xóa theo workflow có kiểm soát.
5. Kiểm thử các trường hợp lộ dữ liệu, truy cập chéo, dùng sai mục đích, log dư thừa và xóa không đầy đủ.

## 1. Xác định yêu cầu trước khi thiết kế endpoint

Không bắt đầu bằng câu hỏi “cần bao nhiêu API?”. Hãy xác định **ai sử dụng dữ liệu nào, để làm gì, trong hoàn cảnh nào và bằng chứng gì chứng minh quyền truy cập**.

### Yêu cầu nghiệp vụ

- Người dùng đã xác thực có thể xem thông tin hồ sơ cơ bản của chính mình.
- Người dùng có thể sửa trường được phép, ví dụ tên hiển thị, ngôn ngữ và múi giờ.
- Người dùng có thể quản lý địa chỉ giao hàng qua chức năng riêng.
- Người dùng có thể xem và thay đổi lựa chọn liên lạc/tiếp thị khi áp dụng.
- Người dùng có thể gửi yêu cầu truy cập hoặc xóa dữ liệu và theo dõi trạng thái.
- Nhân viên hỗ trợ được truy cập phạm vi cần thiết khi có nhiệm vụ hợp lệ, với kiểm soát và ghi nhận.
- Dịch vụ nội bộ chỉ nhận các trường cần cho tác vụ; không lấy toàn bộ hồ sơ vì thuận tiện.

### Yêu cầu quyền riêng tư

| Chủ đề | Yêu cầu cần thiết kế |
|---|---|
| Mục đích | Mỗi hoạt động đọc, sửa, chia sẻ hoặc xuất dữ liệu có mục đích cụ thể và owner. |
| Giảm thiểu | Chỉ trả trường cần thiết; không đưa dữ liệu nội bộ vào response người dùng. |
| Điều kiện xử lý | Xác định căn cứ/điều kiện theo luật áp dụng; không mặc định mọi thao tác dựa vào consent. |
| Minh bạch | Người dùng được giải thích dữ liệu, mục đích và lựa chọn ở đúng thời điểm. |
| Quyền chủ thể | Có quy trình tiếp nhận, xác minh, xử lý và phản hồi yêu cầu theo quy định. |
| Chia sẻ | Kiểm soát consumer, nhà cung cấp, trường dữ liệu và mục đích nhận. |
| Lưu giữ/xóa | Có thời hạn và ngoại lệ hợp lệ; truy vết bản sao downstream. |
| Trách nhiệm giải trình | Có phiên bản policy, người phê duyệt, bằng chứng truy cập và lịch sử thay đổi. |

### Yêu cầu an ninh hỗ trợ quyền riêng tư

- Xác thực bằng cơ chế phù hợp; không tin userId do client tự khai.
- Phân quyền ở cấp đối tượng và cấp trường; scope rộng không đủ để đọc mọi hồ sơ.
- Giới hạn tốc độ, chống dò ID và kiểm soát truy cập hàng loạt.
- Bảo vệ dữ liệu trong truyền tải, lưu trữ và bản sao.
- Không ghi toàn bộ request/response có dữ liệu cá nhân vào log mặc định.
- Phản hồi lỗi không tiết lộ hồ sơ hoặc xác nhận sự tồn tại của tài khoản cho người không có quyền.
- Thao tác nhạy cảm cần xác minh bổ sung hoặc workflow riêng.

## 2. Lập bản đồ dữ liệu và phân loại trường hồ sơ

Hồ sơ người dùng thường có nhiều loại thông tin với mục đích và mức độ nhạy cảm khác nhau. Không nên trả tất cả chúng trong một endpoint.

| Nhóm trường | Ví dụ | Mục đích điển hình | Hướng thiết kế |
|---|---|---|---|
| Định danh tài khoản | userId, trạng thái tài khoản | Liên kết hồ sơ với tài khoản | ID nội bộ; không dùng làm bí mật xác thực. |
| Thông tin hiển thị | Tên hiển thị, ảnh đại diện | Hiển thị trong ứng dụng | Chỉ trả khi màn hình cần; kiểm soát chia sẻ công khai. |
| Liên hệ | Email, số điện thoại | Liên lạc và bảo vệ tài khoản | Mask khi không cần hiển thị đầy đủ; có quy trình xác minh thay đổi. |
| Địa chỉ | Địa chỉ giao hàng | Thực hiện đơn hàng | API riêng; chỉ consumer cần giao hàng nhận. |
| Tùy chọn | Ngôn ngữ, múi giờ, kênh liên lạc | Cung cấp chức năng phù hợp | Tách tùy chọn dịch vụ với lựa chọn tiếp thị. |
| Giao dịch | Lịch sử đơn hàng, hóa đơn | Lịch sử và nghĩa vụ nghiệp vụ | Tách khỏi hồ sơ cơ bản; retention riêng. |
| Dữ liệu nội bộ | Ghi chú hỗ trợ, nhãn chống gian lận | Hỗ trợ và bảo vệ hệ thống | Không đưa vào API hồ sơ thông thường. |
| Dữ liệu kỹ thuật | IP, session ID, push token | Vận hành và bảo mật | Lưu ở hệ thống phù hợp, giới hạn truy cập/thời hạn. |

Một trường có thể phục vụ nhiều mục đích. Email có thể dùng để đăng nhập, gửi biên nhận và tiếp thị. Những hoạt động này cần được quản lý riêng để kiểm tra điều kiện xử lý, lựa chọn, bên nhận và retention. Không gắn một nhãn chung như “customer management” cho tất cả.

### Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    U[Người dùng] --> A[Ứng dụng]
    A --> G[API Gateway]
    G --> P[Authentication / Policy]
    P --> S[Profile Service]
    S --> D[(Profile Store)]
    S --> R[Preference Service]
    S --> Q[Rights Request Service]
    S --> L[Audit Metadata]
    S --> V[Vendor / Downstream]
    Q --> X[Workflow xóa / xuất dữ liệu]
    X --> D
    X --> V
```

Sơ đồ là mức tổng quan. Khi triển khai, cần lập data lineage cho cache, queue, search index, data warehouse, bản xuất và bên xử lý phụ. Nếu không biết dữ liệu đã đi đâu, API khó thực hiện đầy đủ yêu cầu quyền hoặc xóa.

## 3. Thiết kế API theo tài nguyên và mục đích

Nên tách tài nguyên theo chức năng và nhóm dữ liệu thay vì dùng một endpoint trả mọi thứ. Ví dụ:

| Method và path | Mục đích | Quyền kiểm tra |
|---|---|---|
| GET /v1/me/profile | Xem hồ sơ cơ bản của tài khoản hiện tại | Phiên hợp lệ; subject gắn với principal. |
| PATCH /v1/me/profile | Cập nhật trường hồ sơ được phép | Chủ tài khoản; field allowlist; validation. |
| GET /v1/me/contact | Xem thông tin liên hệ | Chủ tài khoản; có thể mask theo ngữ cảnh. |
| POST /v1/me/contact-change-requests | Đề nghị thay email/số điện thoại | Xác minh bổ sung; không thay trước khi quy trình hoàn tất. |
| GET /v1/me/preferences | Xem tùy chọn liên lạc | Chủ tài khoản; tách dịch vụ/marketing. |
| PATCH /v1/me/preferences | Cập nhật lựa chọn hợp lệ | Kiểm tra mục đích, trạng thái và hiệu lực. |
| GET /v1/me/addresses | Xem địa chỉ của mình | Chủ tài khoản; chỉ trường cần cho chức năng. |
| POST /v1/me/privacy-requests | Gửi yêu cầu quyền dữ liệu | Xác thực, loại yêu cầu, chống gửi trùng. |
| GET /v1/me/privacy-requests/{requestId} | Theo dõi yêu cầu của mình | Kiểm tra quyền trên đúng request. |
| GET /v1/me/data-export-jobs/{jobId} | Theo dõi tác vụ xuất dữ liệu | Chủ yêu cầu; link tải có hạn và kiểm soát. |

### Vì sao dùng /me?

Backend diễn giải /me từ identity đã xác thực, ví dụ claim sub trong access token, rồi ánh xạ tới tài khoản hiện hành. Client không được chọn người khác bằng cách truyền userId tùy ý. Cách này giảm lỗi dùng ID sai, nhưng **không thay thế phân quyền** ở tài nguyên con hay dịch vụ downstream.

Với API quản trị/hỗ trợ dùng đường dẫn /users/{userId}, phải kiểm tra vai trò, mục đích hỗ trợ, quan hệ được phép với đối tượng, phạm vi trường và điều kiện truy cập. Đăng nhập thành công không có nghĩa nhân viên được xem mọi hồ sơ.

## 4. Xác thực, phân quyền và kiểm tra cấp đối tượng

Ba khái niệm cần phân biệt:

- **Authentication:** xác định người hoặc dịch vụ đang gọi là ai.
- **Authorization:** quyết định principal được thực hiện hành động nào.
- **Object-level authorization:** kiểm tra principal có quyền trên đúng bản ghi/tài nguyên được yêu cầu hay không.

Access token có scope profile.read không có nghĩa người gọi đọc được hồ sơ của bất kỳ userId nào. Backend lấy chủ thể từ token đã xác thực rồi kiểm tra quan hệ với đối tượng.

### Policy minh họa

```yaml
policy_id: profile.read.self
action: read
resource: user_profile
subject_binding: authenticated_principal.sub
object_binding: profile.account_id
condition:
  - subject_binding == object_binding
field_allowlist:
  - display_name
  - preferred_language
  - timezone
  - masked_contact_status
purpose: provide_account_profile_view
decision: allow_or_deny
```

Đối với nhân viên hỗ trợ, policy có thể yêu cầu đồng thời:

1. Nhân viên đã xác thực bằng tài khoản công việc phù hợp.
2. Có ticket hoặc tác vụ hợp lệ gắn với khách hàng.
3. Quyền chỉ có hiệu lực trong khoảng thời gian và nhóm trường cần thiết.
4. Trường nhạy cảm bị che hoặc yêu cầu xác minh/phê duyệt riêng.
5. Truy cập được ghi nhận metadata và có thể rà soát.

Không dùng một cờ isAdmin duy nhất để bỏ qua mọi kiểm tra. Quyền quản trị cần phân tách, có phê duyệt, thời hạn và giám sát.

```mermaid
flowchart TD
    A[Request] --> B[Xác thực token/session]
    B --> C{Principal hợp lệ?}
    C -- Không --> X[401 Unauthorized]
    C -- Có --> D[Lấy subject từ identity đáng tin]
    D --> E[Kiểm tra action + object + purpose]
    E --> F{Được phép?}
    F -- Không --> Y[403 hoặc phản hồi không tiết lộ]
    F -- Có --> G[Chọn field theo allowlist]
    G --> H[Trả dữ liệu tối thiểu]
    H --> I[Audit metadata]
```

## 5. Thiết kế request/response với data minimization

### Response hồ sơ cơ bản

Không trả toàn bộ entity trong database. Xây response DTO riêng:

```json
{
  "id": "usr_7f31a9",
  "displayName": "Nguyen A",
  "preferredLanguage": "vi",
  "timeZone": "Asia/Ho_Chi_Minh",
  "contact": {
    "emailMasked": "n***@example.test",
    "emailVerified": true,
    "phoneMasked": "*** *** 4821",
    "phoneVerified": true
  },
  "updatedAt": "2026-11-30T02:00:00Z"
}
```

Dữ liệu là giả lập. Một màn hình có thể chỉ cần displayName và preferredLanguage; không nhất thiết luôn trả thông tin liên hệ. Backend chọn trường theo endpoint và quyền. Không để client yêu cầu các trường nhạy cảm tùy ý bằng include=all.

### Request cập nhật

```json
{
  "displayName": "Nguyen An",
  "preferredLanguage": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

API chỉ chấp nhận allowlist. Các trường userId, role, isAdmin, riskScore, supportNotes, createdAt, emailVerified và deletionStatus không được cập nhật qua endpoint hồ sơ thông thường. Dùng DTO tách biệt cho xác minh email/điện thoại và quy trình quản trị chuyên dụng.

### Quy tắc validation

- Giới hạn kích thước và định dạng; chuẩn hóa chuỗi theo chính sách.
- Không đưa dữ liệu tự do không cần thiết vào hồ sơ.
- Xử lý unicode và ký tự hiển thị an toàn; không cắt chuỗi gây sai nghĩa.
- Không suy diễn ngày sinh, giới tính, sức khỏe hoặc thuộc tính nhạy cảm từ trường khác.
- Kiểm tra trường có được phép thay đổi trong trạng thái tài khoản hiện tại không.
- Trả lỗi theo trường nhưng không echo giá trị nhạy cảm đã gửi trong body.

## 6. OpenAPI minh họa cho endpoint hồ sơ

Đặc tả rút gọn sau mô tả API dùng identity hiện tại. Đây là ví dụ thiết kế, cần bổ sung schema, versioning, security scheme, response chung và quy ước lỗi theo nền tảng tổ chức.

```yaml
openapi: 3.1.0
info:
  title: Privacy-aware User Profile API
  version: 1.0.0
paths:
  /v1/me/profile:
    get:
      operationId: getMyProfile
      summary: Read the authenticated user's basic profile
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Minimal profile for the current subject
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProfileView'
        '401':
          description: Authentication required
        '403':
          description: Access is not permitted
    patch:
      operationId: updateMyProfile
      summary: Update permitted profile fields
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProfileUpdate'
      responses:
        '200':
          description: Updated profile view
        '400':
          description: Invalid or disallowed field
        '401':
          description: Authentication required
        '403':
          description: Access is not permitted
        '409':
          description: State conflict
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    ProfileView:
      type: object
      additionalProperties: false
      required: [id, displayName, preferredLanguage]
      properties:
        id:
          type: string
        displayName:
          type: string
          maxLength: 80
        preferredLanguage:
          type: string
          maxLength: 12
        timeZone:
          type: string
          maxLength: 64
    ProfileUpdate:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 80
        preferredLanguage:
          type: string
          maxLength: 12
        timeZone:
          type: string
          maxLength: 64
```

additionalProperties: false giúp từ chối trường ngoài schema ở mức validation. Tuy nhiên, vẫn cần allowlist tại domain/service layer; không bind request thẳng vào entity hoặc object persistence.

## 7. Tách API hồ sơ khỏi lựa chọn và mục đích

Hồ sơ tài khoản và lựa chọn quyền riêng tư có liên quan nhưng không nên gộp tùy tiện. Email cần cho giao dịch có thể khác với việc dùng email cho tiếp thị. Quyền thông báo của hệ điều hành cũng khác với điều kiện xử lý dữ liệu theo luật.

### Response lựa chọn minh họa

```json
{
  "preferences": {
    "serviceNotifications": {
      "enabled": true,
      "purpose": "service_updates"
    },
    "marketingEmail": {
      "enabled": false,
      "purpose": "marketing_messages",
      "updatedAt": "2026-11-29T09:15:00Z"
    }
  },
  "noticeVersion": "privacy-notice-2026-04"
}
```

Trạng thái enabled chỉ là dữ liệu lựa chọn trong ứng dụng; backend vẫn phải xác định điều kiện xử lý cho từng mục đích, kiểm tra tính hợp lệ của trạng thái và thực thi tại các hệ thống liên quan.

Khi người dùng thay đổi lựa chọn:

1. Xác thực chủ thể và quyền thực hiện thao tác.
2. Ghi trạng thái mới, thời gian, nguồn và phiên bản nội dung đã trình bày khi cần.
3. Cập nhật policy có hiệu lực; vô hiệu hóa tác vụ gửi đang chờ nếu phù hợp.
4. Đồng bộ lựa chọn đến dịch vụ downstream và bên nhận theo phạm vi trách nhiệm.
5. Trả xác nhận có ý nghĩa, nêu rõ thời điểm hiệu lực hoặc phần còn xử lý.
6. Kiểm thử hành vi thực tế khớp lựa chọn mới.

Không lưu nội dung consent hoặc timestamp giả định nếu chưa có bằng chứng người dùng thực sự thực hiện hành động tương ứng.

## 8. API thực hiện quyền của chủ thể dữ liệu

API có thể tiếp nhận và theo dõi yêu cầu, nhưng truy cập/xóa thường cần workflow phía sau. Không thiết kế một endpoint xóa đồng bộ tất cả dữ liệu ngay lập tức nếu hệ thống có nhiều bản sao, nghĩa vụ lưu giữ hoặc cần xác minh danh tính.

### Endpoint tiếp nhận yêu cầu

```http
POST /v1/me/privacy-requests
{
  "requestType": "access",
  "scope": ["profile", "preferences"],
  "preferredResponseChannel": "secure_account"
}
```

Ví dụ yêu cầu xóa:

```http
POST /v1/me/privacy-requests
{
  "requestType": "erasure",
  "scope": ["account_profile"],
  "reason": "account_closure"
}
```

API trả mã yêu cầu không mang thông tin nhạy cảm:

```json
{
  "requestId": "prq_91d83c",
  "status": "received",
  "receivedAt": "2026-11-30T02:10:00Z",
  "nextStep": "verification_or_review"
}
```

### Trạng thái workflow

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> IdentityCheck: Yêu cầu xác minh
    IdentityCheck --> InReview: Xác minh đạt
    IdentityCheck --> MoreInfo: Cần bổ sung
    MoreInfo --> IdentityCheck
    InReview --> Approved: Đủ điều kiện
    InReview --> PartiallyApproved: Có ngoại lệ/phần không thể xử lý
    InReview --> Rejected: Có căn cứ từ chối hợp lệ
    Approved --> Processing
    PartiallyApproved --> Processing
    Processing --> Completed
    Processing --> Failed
    Failed --> Processing: Retry / xử lý thủ công
    Completed --> [*]
    Rejected --> [*]
```

Tên trạng thái là ví dụ. Cần bảo đảm trạng thái phản ánh công việc thực tế, owner, lý do và thời điểm; không để người dùng hiểu received là dữ liệu đã được xóa hoặc đã xuất xong.

### Quy trình truy cập/xuất dữ liệu

1. Xác minh người yêu cầu và phạm vi tài khoản.
2. Xác định loại dữ liệu, hệ thống, bên nhận và ngoại lệ/quyền liên quan.
3. Truy vấn các nguồn đã được lập bản đồ; loại dữ liệu của người khác và bí mật nội bộ không thuộc phạm vi phải cung cấp.
4. Tạo gói xuất dễ đọc, giới hạn trường, mã hóa và gắn thời hạn.
5. Cung cấp qua kênh đã xác thực; link tải có hạn và không thể đoán.
6. Ghi bằng chứng tạo/giao gói, thời gian, người phê duyệt và xử lý lỗi.

### Quy trình xóa dữ liệu

1. Xác minh yêu cầu, quyền và ngoại lệ lưu giữ áp dụng.
2. Xác định dữ liệu gốc, bản sao, cache, search index, queue, báo cáo, backup và nhà cung cấp.
3. Đưa yêu cầu vào workflow có owner, thời hạn và cơ chế chống xử lý trùng.
4. Xóa, ẩn danh hóa hoặc hạn chế xử lý theo quyết định hợp lệ ở từng hệ thống.
5. Xử lý bản sao/consumer; bảo đảm dữ liệu không tự xuất hiện lại từ pipeline cũ.
6. Kiểm tra kết quả, ghi nhận ngoại lệ và gửi phản hồi phù hợp.

**Không đồng nhất đóng tài khoản, ngừng đăng nhập và xóa mọi dữ liệu.** Một số dữ liệu có thể cần được giữ theo nghĩa vụ hoặc để giải quyết tranh chấp; ngoại lệ phải có căn cứ, phạm vi và thời hạn, đồng thời hạn chế sử dụng ngoài mục đích cần thiết. Chi tiết phụ thuộc luật áp dụng.

## 9. Thiết kế audit log có giới hạn

API hồ sơ cần bằng chứng để điều tra truy cập trái phép, thay đổi và xử lý yêu cầu. Nhưng ghi toàn bộ request/response vào log có thể tạo một kho dữ liệu cá nhân khác, thường có quyền rộng và thời hạn không rõ.

### Log nên ghi metadata

```json
{
  "eventId": "evt_72ac",
  "eventType": "profile.read",
  "actorType": "user",
  "actorRef": "pseudonymous_actor_ref",
  "subjectRef": "pseudonymous_subject_ref",
  "purposeCode": "provide_account_profile_view",
  "result": "allowed",
  "policyVersion": "profile-policy-12",
  "timestamp": "2026-11-30T02:20:00Z",
  "correlationId": "corr_5c31"
}
```

Tránh log mặc định:

- Access token, refresh token, mật khẩu, OTP hoặc khóa API.
- Nội dung đầy đủ hồ sơ, địa chỉ, số giấy tờ hoặc ghi chú nhạy cảm.
- Toàn bộ request body và response body.
- File tải lên hoặc nội dung hội thoại không cần cho điều tra.

Nếu điều tra cần dữ liệu chi tiết, dùng kho bằng chứng riêng, giới hạn người truy cập, ghi lý do và đặt retention phù hợp. Log cũng cần kiểm soát tính toàn vẹn, đồng bộ thời gian, truy cập, xuất dữ liệu và quy trình xóa.

## 10. Lỗi API và chống tiết lộ thông tin

Response lỗi cũng là một phần của thiết kế quyền riêng tư. Ví dụ 404 User not found và 403 User exists but forbidden có thể làm lộ việc tài khoản có tồn tại. Chọn phản hồi nhất quán theo threat model và trải nghiệm sản phẩm.

| Tình huống | Hướng phản hồi |
|---|---|
| Chưa xác thực/phiên hết hạn | 401; không trả dữ liệu hồ sơ. |
| Đã xác thực nhưng không có quyền | 403 hoặc phản hồi không tiết lộ theo chính sách endpoint. |
| Không tìm thấy tài nguyên trong phạm vi người gọi | 404 nếu không làm lộ thông tin người khác. |
| Request sai schema/trường bị cấm | 400 hoặc 422; nêu trường/quy tắc, không echo dữ liệu nhạy cảm. |
| Xung đột cập nhật/version | 409; yêu cầu tải lại hoặc xử lý conflict. |
| Rate limit | 429; không tiết lộ dữ liệu, có thể hướng dẫn retry phù hợp. |
| Lỗi server | 500 với mã tương quan; không trả stack trace, SQL hoặc cấu hình. |

Không trả thông điệp lỗi chứa PII đã gửi trong request. Nếu cần xác nhận thao tác, chỉ trả trường được phép hoặc trạng thái chung.

## 11. Kiểm thử quyền riêng tư và bảo mật cho API hồ sơ

Kiểm thử cần đi xa hơn việc xác minh status code. Mục tiêu là chứng minh người gọi chỉ có thể đọc/sửa đúng tài nguyên và trường cần thiết, đồng thời các thao tác quyền dữ liệu có thể hoàn thành trong thực tế.

| Test case | Thao tác | Kết quả mong đợi |
|---|---|---|
| Chủ tài khoản đọc hồ sơ mình | User A gọi /me/profile. | Chỉ trả DTO allowlist của A. |
| Giả mạo ID | A gửi userId=B trong query/body. | Bị bỏ qua hoặc từ chối; không trả dữ liệu B. |
| Truy cập chéo object | A gọi đường dẫn có ID của B. | Bị từ chối nếu không có quyền và quan hệ hợp lệ. |
| Mass assignment | A gửi role=admin, riskScore=0, emailVerified=true. | Từ chối trường ngoài allowlist; dữ liệu không thay đổi. |
| Field overexposure | Thử include=internalNotes. | Không trả trường nội bộ. |
| Quyền nhân viên hỗ trợ | Nhân viên không có ticket thử mở hồ sơ. | Bị từ chối; truy cập đúng scope mới được phép. |
| Thay đổi tiếp thị | Tắt marketing, kiểm tra job/queue/vendor. | Các lần gửi trong phạm vi bị dừng theo hiệu lực lựa chọn. |
| Xuất dữ liệu | A đoán requestId của B. | Không đọc trạng thái/gói dữ liệu B. |
| Xóa dữ liệu | Chạy workflow xóa ở môi trường thử. | Kiểm tra nguồn, bản sao, consumer và ngoại lệ. |
| Log | Request giả lập dữ liệu nhạy cảm gây lỗi. | Không có token/payload đầy đủ trong log tiêu chuẩn. |
| Cache | A đọc hồ sơ, sau đó B dùng cùng thiết bị. | Không nhận response cache của A. |
| Rate limit/enumeration | Lặp yêu cầu theo dải ID. | Không dò hàng loạt hồ sơ; có giới hạn/cảnh báo. |
| Token bị thu hồi | Dùng token hết hạn hoặc bị thu hồi. | Bị từ chối; quyền được kiểm tra lại. |

### Kiểm thử negative là bắt buộc

Test “A đọc được hồ sơ A” chỉ chứng minh happy path. Phải có test “A không đọc được hồ sơ B”, “A không cập nhật được role”, “nhân viên không có nhiệm vụ không đọc được thông tin” và “đối tác không lấy được trường ngoài hợp đồng”. Đây là cách phát hiện lỗi phân quyền đối tượng và trường dữ liệu.

## 12. Tình huống triển khai: ứng dụng thương mại điện tử

**Bối cảnh:** sản phẩm có hồ sơ, địa chỉ giao hàng, email xác nhận đơn, email tiếp thị, dữ liệu hỗ trợ và SDK phân tích. Nhóm cần ra mắt chức năng quản lý hồ sơ và yêu cầu xóa tài khoản.

### Bước 1 — Phân loại chức năng

- Hồ sơ cơ bản: tên hiển thị, ngôn ngữ và múi giờ.
- Liên hệ: email/số điện thoại; cập nhật qua quy trình xác minh riêng.
- Địa chỉ: phục vụ đơn hàng; tách endpoint và quyền.
- Preferences: giao tiếp dịch vụ và tiếp thị tách biệt.
- Rights request: nhận yêu cầu và theo dõi workflow.
- Nội dung nội bộ: support notes/risk flags không xuất qua endpoint hồ sơ thông thường.

### Bước 2 — Xác định quyền

Người dùng truy cập qua /me; backend lấy sub từ token đã xác minh. Nhân viên hỗ trợ dùng endpoint nội bộ riêng, phải có ticket hợp lệ, giới hạn trường, quyền có thời hạn và audit metadata. Dịch vụ giao hàng chỉ nhận địa chỉ của đơn tương ứng, không lấy toàn bộ hồ sơ.

### Bước 3 — Triển khai endpoint

Nhóm tạo DTO rõ ràng, schema additionalProperties: false, allowlist trường, policy version và response lỗi thống nhất. Mỗi request có purpose code nội bộ đáng tin cậy; client không thể tự tuyên bố mục đích để vượt quyền.

### Bước 4 — Thực hiện quyền và retention

Yêu cầu xóa được đưa vào workflow. Nhóm lập bản đồ CRM, order database, analytics, email provider, cache và backup; xác định dữ liệu phải giữ theo nghĩa vụ hợp lệ và giới hạn mục đích đối với ngoại lệ. Người dùng theo dõi trạng thái, nhận phản hồi sau khi quy trình hoàn thành hoặc có phần không thể xử lý.

### Bước 5 — Kiểm thử trước phát hành

Thử truy cập chéo, mass assignment, trường nội bộ, token hết hạn, lựa chọn tiếp thị, xuất dữ liệu, xóa downstream và log. Chạy kiểm thử bằng dữ liệu giả lập, ghi lại phiên bản build và bằng chứng.

### Bước 6 — Go/no-go

Chỉ phát hành khi kiểm soát trọng yếu đạt, phát hiện chưa xử lý có đánh giá và phê duyệt phù hợp, thông báo khớp hành vi thực tế, đội vận hành có người nhận cảnh báo và workflow quyền hoạt động. Nếu phát hiện endpoint có thể đọc chéo hồ sơ, xử lý theo quy trình ứng phó phù hợp, không để sang sprint sau chỉ vì lịch phát hành.

## 13. Ghi quyết định thiết kế và bằng chứng

Để API có thể duy trì và kiểm toán, lưu decision record cho những lựa chọn quan trọng:

| Quyết định | Nội dung cần ghi |
|---|---|
| Subject identity | Claim nào là nguồn identity; cách ánh xạ account ID; cách xử lý tài khoản hợp nhất/đóng. |
| Field allowlist | Trường được trả/sửa, endpoint, lý do và owner. |
| Purpose mapping | Mục đích từng use unit, điều kiện xử lý, bên nhận và phiên bản. |
| Authorization | Policy role/object/field, trường hợp nhân viên/đối tác và negative tests. |
| Notice & preferences | Nội dung, phiên bản, thời điểm, cách lưu và thực thi lựa chọn. |
| Retention | Hệ thống, bản sao, thời hạn, ngoại lệ và cách xác minh xóa. |
| Audit logging | Metadata được ghi, quyền đọc, tính toàn vẹn và thời hạn lưu. |
| Vendor integration | Dữ liệu gửi, mục đích, cấu hình, hợp đồng, subprocessors và bằng chứng kết thúc. |
| Risk acceptance | Rủi ro còn lại, lý do, người có thẩm quyền, hạn rà soát và guardrails. |

Quyết định nên có mã, ngày, phiên bản API/policy, người duyệt và liên kết tới bằng chứng. Không ghi dữ liệu cá nhân thật vào decision record nếu metadata là đủ.

## 14. Checklist trước khi phát hành API hồ sơ

- [ ] Đã xác định mục đích và owner cho từng hoạt động sử dụng dữ liệu.
- [ ] Đã lập data map gồm API, database, cache, queue, analytics, export và vendor.
- [ ] Endpoint được tách theo tài nguyên/mục đích; không trả toàn bộ entity.
- [ ] Identity lấy từ nguồn xác thực đáng tin; không tin userId do client tự khai.
- [ ] Có kiểm tra authorization cấp object và field; test truy cập chéo bị từ chối.
- [ ] Request chỉ nhận allowlist; chống mass assignment và ghi đè trường nội bộ.
- [ ] Response tối thiểu; trường nhạy cảm được mask hoặc chuyển sang endpoint/quy trình riêng.
- [ ] Điều kiện xử lý, notice, preferences và consent (nếu áp dụng) được phân biệt.
- [ ] Yêu cầu truy cập/xuất/xóa có workflow xác minh, trạng thái, owner và xử lý downstream.
- [ ] Retention và ngoại lệ lưu giữ được xác định; dữ liệu không bị phục hồi/lưu ngoài kiểm soát.
- [ ] Log chỉ chứa metadata cần thiết; không có token, mật khẩu hay payload nhạy cảm.
- [ ] Cache, rate limit, error message và API gateway đã được đánh giá theo threat model.
- [ ] Nhà cung cấp chỉ nhận dữ liệu cần; hợp đồng/cấu hình và quy trình xóa đã được rà soát.
- [ ] PIA/DPIA hoặc review rủi ro được xem xét khi dữ liệu, quy mô và tác động yêu cầu.
- [ ] Có test happy path, negative tests, test quyền và test xóa; bằng chứng có thể truy xuất.
- [ ] Thông báo và hành vi API được đối chiếu; có kênh hỗ trợ và giám sát sau phát hành.

### Câu hỏi tự kiểm tra

1. Vì sao endpoint /users/{userId} không đủ an toàn chỉ vì yêu cầu bearer token?
2. /me giảm loại rủi ro nào, và những kiểm tra authorization nào vẫn bắt buộc?
3. Vì sao email dùng cho biên nhận và email dùng cho tiếp thị cần được quản lý thành hoạt động khác nhau?
4. Những trường nào không nên cập nhật qua endpoint hồ sơ cơ bản?
5. Vì sao trạng thái received của yêu cầu xóa không có nghĩa dữ liệu đã được xóa?
6. Audit log nên giữ bằng chứng gì và tránh ghi loại dữ liệu nào?
7. Khi nào API cần kiểm tra quyền ở cấp đối tượng thay vì chỉ ở cấp vai trò?
8. Vì sao xóa bản ghi trong database chính chưa đủ để kết luận yêu cầu xóa đã hoàn tất?

**API hồ sơ người dùng là ranh giới quan trọng giữa cá nhân và hệ thống xử lý dữ liệu.** Thiết kế tốt bắt đầu bằng mục đích và đơn vị dữ liệu rõ ràng, lấy identity từ nguồn đáng tin, kiểm tra quyền theo đối tượng và trường, trả dữ liệu tối thiểu, cung cấp cơ chế thực hiện quyền và kiểm soát các bản sao. Khi thông báo, cấu hình, log, quy trình vận hành và hành vi API nhất quán, quyền riêng tư trở thành thuộc tính có thể kiểm thử và duy trì trong suốt vòng đời sản phẩm.
