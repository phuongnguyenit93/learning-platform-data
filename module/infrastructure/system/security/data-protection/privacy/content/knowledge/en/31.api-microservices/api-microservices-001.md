# Privacy contract của API

Một API có thể đúng cấu trúc JSON, trả mã HTTP chính xác và đạt tất cả kiểm thử chức năng nhưng vẫn làm lộ dữ liệu cá nhân quá mức cần thiết. Ví dụ, dịch vụ đặt hàng chỉ cần biết người dùng muốn nhận thông báo bằng email hay ứng dụng, song API lại trả cả địa chỉ email, số điện thoại, ngày sinh và địa chỉ nhà. Hành vi đó có thể “đúng schema” nhưng trái nguyên tắc **giảm thiểu dữ liệu** và **giới hạn mục đích xử lý**.

Trong chương **API và microservices** của học phần **Bảo vệ dữ liệu và quyền riêng tư**, *privacy contract của API* là tập hợp cam kết **có thể kiểm tra** về loại dữ liệu cá nhân được phép đi qua giao diện, mục đích sử dụng, chủ thể được phép truy cập, bên nhận, cách bảo vệ, thời hạn xử lý/lưu giữ và trách nhiệm khi quyền của chủ thể dữ liệu thay đổi. Khái niệm này hỗ trợ triển khai **Privacy by Design** ở ranh giới giữa các dịch vụ, nơi dữ liệu dễ bị sao chép hoặc sử dụng lại ngoài dự định.

Sau bài này, người học có thể:

1. Phân biệt **API contract kỹ thuật**, **privacy contract** và nghĩa vụ pháp lý/tổ chức liên quan.
2. Mô tả nội dung riêng tư trong tài liệu API và lưu đồ dữ liệu giữa microservices.
3. Thiết kế endpoint, payload, quyền truy cập và vòng đời dữ liệu theo mục đích cụ thể.
4. Kiểm thử việc thực thi privacy contract khi phát triển, triển khai và thay đổi phiên bản API.

## 1. Privacy contract là gì?

**API contract kỹ thuật** thường quy định đường dẫn, phương thức, schema request/response, mã lỗi, xác thực và hành vi API. **Privacy contract** bổ sung các ràng buộc quan trọng: *để làm gì, dữ liệu của ai, trường nào thật sự cần, ai được sử dụng, được chuyển cho ai, trong bao lâu và điều gì phải xảy ra khi quyền hoặc mục đích thay đổi?*

Privacy contract có thể được thể hiện bằng nhiều lớp phối hợp:

- **Tài liệu có thể đọc:** đặc tả mục đích, căn cứ xử lý phù hợp, nhóm dữ liệu, chủ thể, bên nhận, thời hạn, yêu cầu thông báo minh bạch và cách thực hiện quyền.
- **Metadata máy có thể đọc:** các trường mở rộng trong OpenAPI/AsyncAPI, định nghĩa schema, tham chiếu đến danh mục dữ liệu và chính sách đã được phê duyệt.
- **Chính sách thực thi:** kiểm tra quyền theo vai trò, đối tượng, mục đích và ngữ cảnh; lọc trường dữ liệu; hạn chế truy xuất; bảo vệ truyền dẫn và nhật ký.
- **Bằng chứng kiểm soát:** kiểm thử hợp đồng, kiểm toán, nhật ký quyết định cấp quyền, lịch sử thay đổi và chủ sở hữu chịu trách nhiệm.

Đây là **hợp đồng kỹ thuật và vận hành giữa các thành phần xử lý dữ liệu**, không tự nó thay thế hợp đồng pháp lý với bên xử lý dữ liệu, thông báo quyền riêng tư, sự đồng ý hợp lệ khi cần, hoặc đánh giá tác động theo quy định áp dụng. Một đặc tả được viết rõ ràng nhưng không có cơ chế thực thi và giám sát vẫn chưa đủ.

### Bốn câu hỏi ở mọi ranh giới dịch vụ

| Câu hỏi | Ví dụ trả lời đúng trọng tâm | Rủi ro nếu bỏ qua |
|---|---|---|
| **Dữ liệu nào?** | Chỉ `preferredChannel` và `locale`; không cần email/số điện thoại gốc. | Lộ trường dư thừa qua response, log hoặc cache. |
| **Cho mục đích gì?** | Hiển thị và cập nhật lựa chọn kênh thông báo của chính chủ tài khoản. | Dịch vụ khác sử dụng lại cho quảng cáo dù chưa được phép. |
| **Ai được làm gì?** | Chủ tài khoản được đọc lựa chọn của mình; dịch vụ nội bộ chỉ dùng phần được cấp quyền theo nghiệp vụ. | Truy cập nhầm tài khoản, vượt quyền của token hoặc tài khoản dịch vụ. |
| **Sau xử lý phải làm gì?** | Chỉ giữ thông tin theo lịch lưu giữ phù hợp; ngừng dùng khi lựa chọn/quyền thay đổi; thực hiện yêu cầu xóa theo quy trình. | Bản sao tồn tại trong queue, cache, bản xuất hoặc dịch vụ downstream. |

## 2. Những thành phần bắt buộc phải xác định

Privacy contract nên có các mục dưới đây; không phải API nào cũng cần tất cả trường dữ liệu, nhưng mọi mục phải được **đánh giá và ghi nhận**, kể cả khi kết luận “không áp dụng”.

| Thành phần | Cần xác định trong contract | Ví dụ |
|---|---|---|
| **Chủ sở hữu và phiên bản** | Đội sở hữu API, chủ sở hữu dữ liệu, người duyệt chính sách, phiên bản đặc tả. | `profile-service`, `privacy-policy-v3`. |
| **Mục đích xử lý** | Mã mục đích cụ thể, nghiệp vụ hỗ trợ, trường hợp sử dụng không được chấp nhận. | `manage_notification_preferences`, không mở rộng sang `marketing_profiling`. |
| **Chủ thể và đối tượng** | Dữ liệu về ai, quan hệ giữa người gọi và chủ thể, phạm vi tổ chức/tenant. | Người dùng chỉ được đọc lựa chọn của chính mình. |
| **Danh mục và trường dữ liệu** | Từng trường request, response, event, header, path/query; mức nhạy cảm, tính bắt buộc. | `preferredChannel`, `locale`; không thu thập ngày sinh. |
| **Căn cứ và điều kiện xử lý** | Căn cứ phù hợp với mục đích theo chính sách/pháp luật áp dụng; khi nào phải kiểm tra lựa chọn hoặc sự đồng ý. | Chỉ gửi thông báo tiếp thị nếu điều kiện áp dụng được đáp ứng. |
| **Quyền truy cập** | Xác thực, phạm vi quyền, kiểm tra cấp đối tượng, ngữ cảnh và chính sách cho tài khoản dịch vụ. | `preferences.read` kết hợp xác minh chủ tài khoản. |
| **Bên nhận và chuyển tiếp** | Hệ thống/bên thứ ba được nhận, mục đích của bên nhận, điều kiện chia sẻ và chuyển dữ liệu. | Dịch vụ thông báo chỉ nhận thông tin cần để gửi. |
| **Lưu giữ và xóa** | Mục đích lưu, thời hạn/điều kiện kết thúc, cache, log, backup, hàng đợi, ngoại lệ có cơ sở. | Tham chiếu `RETENTION-PREF-01` do tổ chức quản lý. |
| **Bảo mật và quan sát** | Mã hóa, che giấu, kiểm soát export, nguyên tắc ghi log, cảnh báo bất thường và truy vết. | Chỉ ghi mã tương quan, không ghi payload cá nhân. |
| **Quyền chủ thể dữ liệu** | Cách thực hiện truy cập, sửa, xóa, phản đối/rút đồng ý khi áp dụng và truyền yêu cầu tới bên nhận. | Đồng bộ yêu cầu điều chỉnh sang dịch vụ có bản sao. |
| **Xử lý lỗi và sự cố** | Khi thiếu quyền/ngữ cảnh, vi phạm mục đích, lỗi cung cấp dữ liệu, phát hiện truy cập bất thường. | Từ chối yêu cầu; không trả dữ liệu để “khôi phục tạm”. |

**Phân loại dữ liệu phải theo ngữ cảnh.** Một `locale` hoặc lựa chọn nhận thông báo tưởng chừng ít nhạy cảm vẫn có thể liên kết với một người cụ thể. Dữ liệu được giả danh hoặc token hóa vẫn cần được bảo vệ nếu có khả năng liên kết để nhận dạng. Không đánh đồng việc thiếu tên/email trong payload với tính ẩn danh hoàn toàn.

## 3. Từ mục đích nghiệp vụ đến thiết kế endpoint tối thiểu

Giả sử ứng dụng cần hiển thị lựa chọn kênh nhận thông báo của người dùng.

**Thiết kế thiếu riêng tư:** `GET /v1/customers/{id}` trả hồ sơ tổng hợp gồm tên, email, số điện thoại, địa chỉ, ngày sinh và sở thích. Giao diện chỉ sử dụng hai trường, nhưng toàn bộ dữ liệu đã đi qua API gateway, bộ nhớ của client, công cụ theo dõi lỗi và có thể cả cache.

**Thiết kế có privacy contract:** `GET /v1/me/notification-preferences` chỉ trả `preferredChannel` và `locale`. Định danh chủ thể lấy từ phiên đã xác thực; không nhận `customerId` tùy ý để giảm nguy cơ truy cập chéo đối tượng. Nếu dịch vụ khác cần gửi thông báo, cân nhắc API theo hành động như “gửi thông báo cho đơn hàng này” để dịch vụ chuyên trách tự xác minh người nhận, thay vì phát tán địa chỉ liên hệ cho mọi consumer.

```http
GET /v1/me/notification-preferences HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "preferredChannel": "push",
  "locale": "vi-VN"
}
```

**Lưu ý:** token trong ví dụ chỉ là ký hiệu minh họa, không đưa token thật vào tài liệu hoặc nhật ký. Mã trả về, số trường và lựa chọn kênh là ví dụ; contract thực tế phải được thống nhất với chủ sở hữu dữ liệu và nhu cầu chức năng.

### Đính kèm metadata vào OpenAPI

OpenAPI mô tả giao diện HTTP; các thuộc tính bắt đầu bằng `x-` là **extension do tổ chức định nghĩa**, không phải từ khóa riêng tư chuẩn được OpenAPI tự động thực thi. Ví dụ rút gọn sau cho thấy cách gắn privacy contract vào endpoint:

```yaml
openapi: 3.1.0
info:
  title: Notification Preferences API
  version: 1.0.0
paths:
  /v1/me/notification-preferences:
    get:
      operationId: getMyNotificationPreferences
      summary: Read the authenticated user's preferences
      security:
        - oauth2: [preferences.read]
      x-privacy:
        purposeCode: manage_notification_preferences
        dataSubject: authenticated_account_holder
        subjectBinding: self
        fields:
          - name: preferredChannel
            category: notification_preference
            requiredForPurpose: true
          - name: locale
            category: language_preference
            requiredForPurpose: true
        recipientPolicyRef: RECIPIENT-NOTIFY-01
        retentionPolicyRef: RETENTION-PREF-01
        processingPolicyRef: PURPOSE-PREF-01
        auditMode: metadata_only
        owner: profile-service
      responses:
        '200':
          description: Minimal preference data for the account holder
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [preferredChannel, locale]
                properties:
                  preferredChannel:
                    type: string
                    enum: [email, push, none]
                  locale:
                    type: string
                    example: vi-VN
        '401':
          description: Authentication required
        '403':
          description: Access forbidden
components:
  securitySchemes:
    oauth2:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.test/authorize
          tokenUrl: https://auth.example.test/token
          scopes:
            preferences.read: Read own notification preferences
```

Trong sản phẩm thực, cần công bố schema của `x-privacy`, danh sách mã mục đích và tham chiếu chính sách ở nơi quản lý tập trung. Các mã `PURPOSE-PREF-01` / `RETENTION-PREF-01` / `RECIPIENT-NOTIFY-01` là ví dụ; giá trị cuối cùng phải trỏ tới quyết định có hiệu lực. Đặc biệt, khai báo `subjectBinding: self` **chỉ là lời mô tả** cho đến khi mã xử lý xác minh rằng dữ liệu trả về thuộc chính người gọi.

### Vì sao chỉ khai báo OAuth scope chưa đủ?

Scope `preferences.read` nói rằng token có loại quyền đọc lựa chọn; scope **không tự chứng minh** mọi đối tượng mà token có thể yêu cầu đều thuộc người dùng đó. Với API dạng `/customers/{customerId}`, máy chủ vẫn phải kiểm tra chủ thể sở hữu hoặc quan hệ nghiệp vụ trên **từng đối tượng**. Tương tự, tài khoản dịch vụ cần được kiểm tra cả quyền kỹ thuật lẫn mục đích và phạm vi xử lý; không nên tin tuyệt đối vào tham số `purpose=...` do client tự gửi.

## 4. Thực thi privacy contract trong luồng xử lý

Một luồng xử lý nên đặt kiểm soát ở nơi dữ liệu được truy xuất và sử dụng, thay vì chỉ trông vào API gateway:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Profile Service
    participant P as Policy Service
    participant D as Data Store
    C->>G: GET /v1/me/notification-preferences
    G->>G: Kiểm tra token, giới hạn tốc độ
    G->>S: Identity context đã xác thực
    S->>P: Chủ thể, mục đích, hành động, ngữ cảnh
    P-->>S: Allow/Deny và giới hạn trường
    alt Được phép
        S->>D: Chỉ truy vấn các trường cần thiết
        D-->>S: Preference tối thiểu
        S-->>C: Response theo schema đã duyệt
    else Không được phép
        S-->>C: 403 + lỗi không tiết lộ dữ liệu
    end
    S->>S: Audit metadata quyết định
```

Trong triển khai microservices, cần phân biệt rõ các lớp trách nhiệm:

1. **Xác thực người gọi**: xác minh chứng thực, chữ ký, hạn sử dụng và đối tượng nhận token; đối với kết nối service-to-service có thể bổ sung xác thực dịch vụ phù hợp.
2. **Ràng buộc chủ thể**: xác định tài nguyên hoặc hồ sơ được yêu cầu thuộc về ai, có thuộc tenant/phạm vi xử lý của người gọi không. Tránh tin vào `userId` hoặc tenant do client tùy ý đặt.
3. **Xác minh mục đích và điều kiện xử lý**: đối chiếu tác vụ, vai trò, chính sách đang hiệu lực, điều kiện đồng ý/lựa chọn nếu áp dụng. Một mục đích khác phải có phê duyệt và kiểm soát phù hợp.
4. **Giảm dữ liệu ở nguồn**: truy vấn đúng trường, giới hạn kết quả và phân trang; dùng projection/DTO rõ ràng thay vì tuần tự hóa trực tiếp toàn bộ đối tượng cơ sở dữ liệu.
5. **Kiểm soát response và side effect**: chỉ trả thuộc tính được phê duyệt, xử lý cache phù hợp, kiểm soát export, webhook, retry và log. Một response hợp lệ không cho phép consumer sử dụng dữ liệu ngoài mục đích đã ký kết.
6. **Truy vết có bảo vệ**: ghi dấu quyết định cho phép/từ chối, mã mục đích, phiên bản chính sách, mã tương quan và danh tính đã giảm khả năng nhận dạng; không ghi request/response chứa dữ liệu cá nhân một cách mặc định.

Nếu không xác minh được điều kiện bắt buộc, hệ thống cần **từ chối thao tác dữ liệu nhạy cảm theo thiết kế an toàn** và đưa ra thông báo lỗi đủ dùng để sửa yêu cầu. Tránh trả về thông tin tồn tại hay không tồn tại của tài khoản trong thông báo lỗi nếu điều đó tạo ra nguy cơ dò tìm đối tượng; lựa chọn mã lỗi phải thống nhất với đặc tả và mô hình đe dọa.

## 5. Privacy contract giữa các microservices

Trong hệ thống phân tán, dữ liệu thường đi qua API đồng bộ, sự kiện bất đồng bộ, webhook, bộ đệm và pipeline phân tích. Privacy contract phải quy định cả **trách nhiệm của consumer sau khi đã nhận dữ liệu**.

```mermaid
flowchart LR
    A[Order Service] -->|orderId + notificationType| B[Notification Service]
    B -->|Tra cứu có thẩm quyền| C[Contact Store]
    B -->|Thông tin tối thiểu đã kiểm soát| D[Delivery Provider]
    E[Privacy / Consent Service] -->|Thay đổi quyền / lựa chọn| B
    F[Data Rights Workflow] -->|Sửa, xóa khi áp dụng| B
```

Ví dụ trên chủ ý không chuyển email/số điện thoại từ `Order Service` đến tất cả dịch vụ. `Notification Service` kiểm tra mục đích, quyền nhận thông báo và điều kiện liên quan trước khi sử dụng địa chỉ từ kho có kiểm soát. Nếu có nhà cung cấp chuyển phát bên ngoài, contract và thỏa thuận liên quan phải nêu rõ dữ liệu nào được chuyển, lý do, biện pháp bảo vệ và trách nhiệm của bên nhận.

### Hợp đồng sự kiện cũng cần ràng buộc riêng tư

Thay vì phát một sự kiện `CustomerUpdated` chứa toàn bộ hồ sơ, nên phát **sự kiện tối thiểu theo nhu cầu** với schema và consumer được xác định:

```json
{
  "eventType": "notification.preference.changed",
  "eventVersion": 2,
  "subjectRef": "subj_pseudonymous_81d2",
  "changedFields": ["preferredChannel"],
  "occurredAt": "2026-11-30T02:00:00Z",
  "policyVersion": "PREF-2026-11"
}
```

Đây là sự kiện *thông báo có thay đổi*, chưa chắc đã cần gửi giá trị mới. Consumer được phép có thể truy vấn trạng thái hiện tại qua API đã phân quyền. Nếu nghiệp vụ bắt buộc phải đưa giá trị vào sự kiện, cần mô tả và duyệt từng trường. `subjectRef` vẫn có thể là dữ liệu cá nhân giả danh vì có thể liên kết với cá nhân qua hệ thống khác.

Contract sự kiện nên nêu:

- **Producer và consumer được phép**; mục đích nhận sự kiện và chủ sở hữu schema.
- **Các trường và mức nhạy cảm**, liệu có chứa toàn bộ giá trị hay chỉ thông báo thay đổi.
- **Chính sách trên broker, topic, DLQ và retry**: phân quyền, mã hóa, giới hạn thời gian lưu, kiểm soát bản sao và quyền xem dữ liệu.
- **Idempotency, thứ tự và phiên bản** để ngăn sự kiện cũ khôi phục giá trị đã bị sửa/xóa hoặc ghi đè lựa chọn mới hơn.
- **Cách thu hồi hoặc ngừng xử lý** khi điều kiện sử dụng dữ liệu thay đổi; truyền thông tin cần thiết đến các consumer và kiểm tra xác nhận thực thi.

**Lưu ý về xóa dữ liệu:** việc xóa trong cơ sở dữ liệu chính chưa bảo đảm xóa khỏi cache, chỉ mục tìm kiếm, bản xuất, bộ nhớ consumer, queue hoặc hệ thống đối tác. Privacy contract phải nêu *ai chịu trách nhiệm*, *điều kiện cần xóa*, *cách xác nhận* và *ngoại lệ lưu giữ hợp lệ*. Bản sao lưu cần chính sách vòng đời và cơ chế ngăn dữ liệu đã xóa bị tái kích hoạt sau khôi phục, theo quy định và khả năng kỹ thuật áp dụng.

## 6. Rủi ro thường gặp và cách chuyển thành ràng buộc

| Rủi ro tại ranh giới API | Biểu hiện | Điều khoản/biện pháp trong privacy contract |
|---|---|---|
| **Excessive data exposure** | Endpoint trả toàn bộ hồ sơ dù UI chỉ cần một thuộc tính. | Danh sách trường cho phép, schema cấm trường dư (`additionalProperties: false` ở response), kiểm thử payload. |
| **BOLA/IDOR** | Đổi `customerId` trong URL để đọc hồ sơ người khác. | Kiểm tra quyền trên từng đối tượng và quan hệ tenant ở dịch vụ giữ dữ liệu. |
| **Mass assignment** | API cập nhật nhận thêm `consentStatus` hoặc `isVerified` ngoài các trường được phép. | Allowlist trường được phép ghi; tách endpoint và quyền cho thao tác nhạy cảm. |
| **Lệch mục đích** | Dịch vụ analytics tận dụng email từ API hỗ trợ để phân nhóm quảng cáo. | Mã mục đích, điều kiện xử lý, danh sách consumer được duyệt và giám sát sử dụng. |
| **Lộ qua log/URL/cache** | Dữ liệu nhạy cảm xuất hiện trong query string, trace, exception, cache chia sẻ. | Không đưa dữ liệu nhạy cảm vào URL; che trường; cấu hình cache và telemetry theo loại dữ liệu. |
| **Lưu quá hạn** | Event, DLQ, bản xuất, bản sao thử nghiệm tồn tại không kiểm soát. | Thời hạn và trách nhiệm cho từng nơi lưu; kiểm soát xóa, sao chép và môi trường test. |
| **Sai quyền sau thay đổi lựa chọn** | Người dùng rút đồng ý áp dụng nhưng tác vụ đang chờ vẫn tiếp tục gửi. | Xác minh điều kiện tại thời điểm hành động; lan truyền thay đổi; xử lý hàng đợi cũ. |
| **Lệch schema không được duyệt** | Bản phát hành mới thêm `phoneNumber` vào response. | Kiểm tra diff schema và metadata; yêu cầu review trước khi phát hành. |

**Đặc biệt với dữ liệu cá nhân:** không đặt email, số điện thoại, địa chỉ, mã giấy tờ hay access token trong path/query nếu có thể sử dụng một tham chiếu khó đoán hoặc payload được bảo vệ phù hợp. URL rất dễ xuất hiện trong access log, lịch sử trình duyệt, proxy và hệ thống đo lường. HTTPS bảo vệ dữ liệu khi truyền nhưng không ngăn việc thu thập dư thừa hoặc ghi log sai.

## 7. Versioning và quản trị thay đổi

Một thay đổi API **không làm hỏng schema của consumer** vẫn có thể là thay đổi *breaking về quyền riêng tư*. Ví dụ, bổ sung `dateOfBirth` vào response JSON có thể được nhiều client bỏ qua, nhưng làm tăng loại dữ liệu bị chia sẻ và thay đổi rủi ro xử lý.

Mỗi đề xuất thay đổi nên trả lời:

1. Có thêm trường dữ liệu cá nhân, mục đích, bên nhận, điểm lưu giữ hay luồng dữ liệu mới không?
2. Có thay đổi ai được truy cập, phạm vi chủ thể, điều kiện đồng ý hoặc căn cứ xử lý không?
3. Có cần cập nhật thông báo minh bạch, đánh giá tác động quyền riêng tư hoặc thỏa thuận với nhà cung cấp không?
4. Consumer cũ có thể tiếp tục sử dụng contract hiện hành đến bao giờ và phải xóa dữ liệu cũ thế nào?
5. Nếu triển khai thất bại hoặc rollback, dữ liệu đã gửi ra bên nhận và thay đổi quyền sẽ được xử lý ra sao?

Nên quản lý mã mục đích, dữ liệu, chính sách và extension `x-privacy` trong cùng hệ thống version control với đặc tả API; giữ lịch sử phê duyệt và người chịu trách nhiệm. Các phiên bản không còn hỗ trợ phải có kế hoạch ngừng sử dụng, thông báo consumer và xử lý bản sao dữ liệu theo vòng đời đã định.

## 8. Kiểm thử tự động và bằng chứng thực thi

Privacy contract nên trở thành tiêu chí kiểm tra trong CI/CD và quá trình vận hành:

| Lớp kiểm tra | Trường hợp cần thử | Tiêu chí đạt |
|---|---|---|
| **Contract lint** | Endpoint xử lý dữ liệu cá nhân thiếu mã mục đích, owner, phân loại trường hoặc tham chiếu lưu giữ. | Báo lỗi/cần duyệt; metadata đáp ứng quy ước. |
| **Schema/response test** | Response xuất hiện thuộc tính `email` dù schema chỉ cho `preferredChannel` và `locale`. | Phát hiện và chặn phát hành sai contract. |
| **Authorization negative test** | Người A yêu cầu tài nguyên của người B; token có scope nhưng sai đối tượng. | Từ chối và không tiết lộ dữ liệu của B. |
| **Purpose/condition test** | Consumer gọi API bằng mục đích không được cấp; người dùng đổi lựa chọn trước thời điểm xử lý. | Từ chối hoặc dừng tác vụ theo chính sách đang hiệu lực. |
| **Log/telemetry test** | Tạo lỗi có payload chứa thông tin cá nhân giả lập. | Log/trace/thông báo lỗi không chứa giá trị bị cấm. |
| **Retention/right-to-delete test** | Thực hiện yêu cầu xóa hợp lệ với dữ liệu ở cache, sự kiện và consumer. | Có xác nhận thực thi tại các nơi chịu trách nhiệm; ngoại lệ được ghi rõ. |
| **Schema-diff review** | Thêm trường cá nhân hoặc đối tác nhận dữ liệu trong phiên bản mới. | Có đánh giá riêng tư, quyết định phê duyệt và cập nhật contract. |
| **Runtime drift monitor** | Dịch vụ thực tế phát payload hoặc truy cập consumer không được mô tả. | Phát hiện sai lệch, tạo cảnh báo và có quy trình xử lý. |

Chú ý: kiểm thử máy có thể xác minh **schema, các điều kiện kiểm soát và một phần dòng dữ liệu**, nhưng không tự xác định đầy đủ tính phù hợp của căn cứ xử lý, tính cần thiết hay yêu cầu pháp lý. Những nội dung đó cần người phụ trách dữ liệu/quyền riêng tư đánh giá theo bối cảnh.

### Ví dụ kiểm thử hành vi

```text
Given:
  Tài khoản A đăng nhập với scope preferences.read
  Chính sách yêu cầu subjectBinding=self

When:
  A gọi GET /v1/me/notification-preferences

Then:
  API chỉ trả preferredChannel và locale của A
  Không trả email, phoneNumber hoặc thuộc tính không nằm trong schema
  Audit chỉ ghi metadata cần thiết

And when:
  Dịch vụ khác cố truy xuất preference của B qua đường dẫn/ID tùy ý

Then:
  Không thể nhận dữ liệu của B nếu không có ủy quyền phù hợp
  Sự kiện từ chối được ghi để giám sát
```

Thực hành thử nghiệm nên dùng dữ liệu tổng hợp hoặc giả lập có đặc điểm phù hợp; tránh đưa hồ sơ thật vào fixture, log CI, ảnh chụp màn hình hay báo cáo lỗi.

## 9. Bài tập tình huống: tái sử dụng API cho phân tích

**Bối cảnh:** `Customer Support Service` có API đọc số điện thoại khách hàng khi xử lý yêu cầu hỗ trợ đã được phê duyệt. `Analytics Service` muốn gọi lại API để trích xuất toàn bộ số điện thoại phục vụ phân tích chiến dịch.

**Đánh giá theo privacy contract:**

1. Mục đích ban đầu là hỗ trợ một yêu cầu cụ thể; phân tích chiến dịch là mục đích khác, cần được đánh giá riêng về tính cần thiết, điều kiện xử lý và quyền của chủ thể dữ liệu.
2. Có API và token gọi được không đồng nghĩa với việc consumer mới được phép sử dụng dữ liệu cho mục đích mới.
3. Dữ liệu phân tích có thực sự cần số điện thoại thô? Nhiều bài toán có thể dùng số lượng tổng hợp hoặc chỉ số đã được ẩn danh hóa phù hợp.
4. Nếu vẫn cần dữ liệu cá nhân, phải xác định phạm vi tối thiểu, quyền, bên nhận, lưu giữ, bảo vệ và cách phản ánh quyền của chủ thể trước khi cho phép tích hợp.
5. Tích hợp chỉ được phát hành sau khi chính sách, đặc tả API, kiểm thử và phần quản trị liên quan được cập nhật, phê duyệt theo quy trình.

**Quyết định thiết kế hợp lý:** không mở quyền hàng loạt trên endpoint hỗ trợ hiện hữu. Thiết kế luồng phân tích riêng với dữ liệu tổng hợp/tối thiểu nếu đáp ứng mục đích; chỉ mở xử lý dữ liệu cá nhân khi có cơ sở, phạm vi và biện pháp bảo vệ được chấp thuận.

## 10. Checklist trước khi công bố một API xử lý dữ liệu cá nhân

- [ ] Mục đích xử lý, chủ thể, owner, consumer và các bên nhận được ghi rõ.
- [ ] Đã lập danh sách trường dữ liệu ở request, response, header, URL, event và log; mỗi trường có lý do cần thiết.
- [ ] Đã xác định điều kiện xử lý thích hợp, gồm lựa chọn/sự đồng ý khi thực sự áp dụng.
- [ ] Đã kiểm tra **cấp đối tượng**, tenant, mục đích và phạm vi quyền; không chỉ kiểm tra token/scope.
- [ ] Đã mô tả vị trí lưu bản sao, cache, queue, retry, DLQ, backup và thời hạn xử lý/xóa.
- [ ] Đã có luồng thực hiện quyền chủ thể dữ liệu và truyền thay đổi đến consumer liên quan.
- [ ] Không có dữ liệu cá nhân thừa trong lỗi, URL, log, trace, dashboard hoặc thông báo cảnh báo.
- [ ] Có schema/metadata được quản lý phiên bản, chính sách thực thi, kiểm thử âm tính và kiểm tra thay đổi.
- [ ] Có chủ sở hữu chịu trách nhiệm, hồ sơ phê duyệt và cơ chế giám sát sau triển khai.

Một **privacy contract của API** tốt bắt đầu từ câu hỏi “trường dữ liệu này có thực sự cần cho mục đích này không?” và kết thúc bằng bằng chứng rằng mỗi consumer chỉ nhận, sử dụng, lưu giữ và xóa dữ liệu theo phạm vi đã xác định. Khi contract được gắn vào thiết kế, mã nguồn, kiểm thử và vận hành, Privacy by Design trở thành một phần của cách microservices trao đổi dữ liệu cá nhân hằng ngày.
