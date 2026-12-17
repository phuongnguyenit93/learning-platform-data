# Chuyển hành trình đăng ký, dùng thử và mua hàng thành kế hoạch đo lường

Một sản phẩm số có thể ghi nhận hàng triệu dòng sự kiện nhưng vẫn không trả lời được câu hỏi **“Từ người đăng ký mới đến người trả tiền, chúng ta mất khách ở bước nào?”**. Lý do thường không nằm ở thiếu biểu đồ mà ở việc chưa thống nhất **sự kiện nào xác nhận một bước đã hoàn thành, ai là đơn vị được đếm, sự kiện xảy ra khi nào, người dùng đi theo những nhánh nào, và khi nào dữ liệu đủ trưởng thành để đọc kết quả**.

Ví dụ, nút **“Bắt đầu dùng thử”** được nhấp không đồng nghĩa một gói dùng thử đã được cấp thành công. Tương tự, màn hình **“Thanh toán thành công”** hiển thị ở trình duyệt không bảo đảm hệ thống thu tiền đã xác nhận hóa đơn. Nếu đếm nhấp chuột như dùng thử thành công và xem mỗi lần webhook thanh toán chạy lại là một giao dịch mới, báo cáo có thể **tăng giả tỷ lệ chuyển đổi, tăng giả doanh thu và làm sai quyết định sản phẩm**.

Bài thuộc chương **Theo dõi sự kiện sản phẩm** của **DATA_ANALYTICS**. Mục tiêu là chuyển hành trình **đăng ký → dùng thử → tạo giá trị → mua hàng** thành một **kế hoạch đo lường (*measurement plan / tracking plan*)** có thể triển khai, kiểm thử và phân tích bằng Python. Nội dung liên kết mục tiêu kinh doanh, định nghĩa funnel/cohort, từ điển sự kiện, dữ liệu nhận dạng, hợp đồng schema, xử lý trùng và đến muộn, kiểm tra chất lượng, quyền riêng tư, cùng ví dụ số học có thể tự đối chiếu.

> **Dữ liệu học tập:** tất cả tên sản phẩm, tài khoản, số lượng, ngày tháng và kết quả trong bài đều là **giả định**, không phải dữ liệu sản xuất hoặc số liệu của Rental App. Các số liệu đăng ký/dùng thử/trả tiền được xem là một **cohort tài khoản cố định**, không được cộng lẫn với các ví dụ riêng về nhấp chuột, đăng nhập hoặc doanh thu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ hành trình đăng ký, xác minh, xét điều kiện dùng thử, bắt đầu dùng thử, đạt **activation** và thanh toán; chỉ ra nhánh **mua trực tiếp** không qua dùng thử.
2. Chọn **đơn vị phân tích** phù hợp: người xem, phiên, tài khoản, người dùng, tổ chức, gói đăng ký, hóa đơn hay lần thử thanh toán.
3. Phân biệt sự kiện **hành vi dự định** trên giao diện với sự kiện **trạng thái đã được xác nhận** ở backend/billing.
4. Thiết kế **event taxonomy**, mô tả trigger, emitter, khóa định danh, thuộc tính bắt buộc, kiểu dữ liệu, giá trị enum và phiên bản schema.
5. Định nghĩa funnel bằng **cohort, điều kiện đủ, tử số/mẫu số, thứ tự sự kiện và cửa sổ thời gian**.
6. Tính tỷ lệ chuyển đổi theo từng chặng, từ đăng ký đến thanh toán, và phân biệt **tỷ lệ có điều kiện** với **tỷ lệ toàn cohort**.
7. Theo dõi chính xác các đường đi khác nhau, sự kiện lặp, thanh toán retry, đổi thiết bị, tài khoản dùng chung và sự kiện đến muộn.
8. Lập kiểm thử tracking từ client tới backend, đưa ra **điều kiện nghiệm thu, đối soát nguồn chuẩn và cảnh báo chất lượng**.
9. Dùng **pandas** xây dựng cohort cấp tài khoản từ event log, tính chỉ số và kiểm tra bất biến dữ liệu.
10. Báo cáo kết quả với **giới hạn phân tích, quyền riêng tư, mức độ trưởng thành dữ liệu** và quyết định cần kiểm chứng tiếp theo.

## 2. Từ câu hỏi kinh doanh đến các mốc hành trình

Giả sử một dịch vụ SaaS tự phục vụ cho phép một tổ chức nhỏ tạo tài khoản, dùng thử công cụ quản lý dự án trong **14 ngày** rồi mua gói trả phí. Người đăng ký là **chủ tài khoản**; một tài khoản có thể mời nhiều thành viên, nhưng quy tắc trong bài là **một tài khoản chỉ được đếm một lần** khi đánh giá chuyển đổi trả phí đầu tiên.

Nhóm kinh doanh và sản phẩm muốn biết:

- Có bao nhiêu **tài khoản được tạo thành công** mỗi tuần?
- Bao nhiêu tài khoản xác minh email, đủ điều kiện dùng thử và thật sự **được cấp trial**?
- Bao nhiêu tài khoản nhận thấy giá trị qua **hành động cốt lõi** đầu tiên?
- Bao nhiêu tài khoản trả phí **sau dùng thử** và bao nhiêu tài khoản **mua trực tiếp**?
- Bao lâu từ đăng ký tới dùng thử hoặc thanh toán, và lỗi xảy ra ở bước nào?
- Bước nào đáng tối ưu trước, dựa trên số lượng mất đi, nguyên nhân đã được kiểm chứng, giá trị kinh doanh và rủi ro?

Một hành trình mô tả nghiệp vụ:

~~~text
Người truy cập → Mở form → Gửi đăng ký
                               │
                               ▼
                       Tài khoản tạo thành công
                               │
                               ▼
                         Xác minh email
                               │
                       Xét điều kiện trial
                               │
               ┌───────────────┴────────────────┐
               ▼                                ▼
        Đủ điều kiện trial                 Không dùng trial
               │                                │
               ▼                                ▼
         Trial được cấp                    Mua trực tiếp
               │                                │
               ▼                                │
       Tạo dự án đầu tiên                       │
               │                                │
               ▼                                │
       Có thể nâng cấp trả phí ──────────────────┘
                               │
                               ▼
                  Hóa đơn đầu tiên được thanh toán
                               │
                               ▼
                        Gia hạn / hủy / hoàn tiền
~~~

**Đây không phải một chuỗi bắt buộc cho mọi tài khoản.** Người mua trực tiếp có thể không đi qua trial; người dùng trial có thể trả tiền dù chưa hoàn tất hành động activation đã chọn; một tài khoản có thể gặp nhiều lần thất bại thanh toán trước một lần thành công. Vì vậy funnel nghiêm ngặt **đăng ký → trial → activation → trả phí** và KPI **trả phí của toàn cohort** là **hai cách nhìn khác nhau**.

### 2.1. Hành trình không phải schema dữ liệu

Sơ đồ nghiệp vụ giúp tìm các mốc đáng đo. Nó chưa trả lời:

- Một bước được xem **thành công** vào thời điểm nào?
- Một người bấm nút ba lần có được tính ba lần không?
- `user_id` đổi từ anonymous sang authenticated sẽ ghép ra sao?
- Tài khoản bị từ chối trial có thuộc mẫu số trial không?
- Người đăng ký hôm qua có đủ thời gian để hoàn tất trong 30 ngày chưa?

**Measurement plan** là hợp đồng nối sơ đồ với sự kiện, định nghĩa metric, quy tắc cohort và kiểm tra chất lượng.

## 3. Xác định thực thể và grain trước khi đặt tên event

Một sản phẩm có nhiều thực thể với grain khác nhau:

| Thực thể | Khóa ví dụ | Một hàng tương ứng | Dùng để trả lời |
| --- | --- | --- | --- |
| Người truy cập chưa đăng nhập | `anonymous_id` | Một định danh trình duyệt/thiết bị trong phạm vi đồng ý theo dõi | Hành vi trước khi xác thực; có thể thiếu/đổi. |
| Phiên truy cập | `session_id` | Một phiên theo quy tắc timeout | Bao nhiêu lần xem, thử đăng ký hoặc checkout. |
| Người dùng | `user_id` | Một thành viên đã có danh tính trong sản phẩm | Ai nhấp, ai tạo dự án, ai sử dụng tính năng. |
| **Tài khoản/tổ chức** | **`account_id`** | Một đơn vị có thể được cấp trial và trả phí | **Funnel đăng ký → trả tiền đầu tiên** của bài. |
| Lần thử đăng ký | `signup_attempt_id` | Một lần gửi form | Tỷ lệ lỗi kỹ thuật trên mỗi attempt. |
| Gói dùng thử | `trial_id` | Một đợt trial được cấp | Trial bắt đầu/kết thúc, gia hạn thử. |
| Subscription | `subscription_id` | Một hợp đồng gói trả phí | Trạng thái gói, nâng/hạ gói, hủy. |
| Hóa đơn | `invoice_id` | Một hóa đơn do billing phát hành | Tiền ghi nhận, trạng thái thanh toán, đối soát. |
| Lần thử thanh toán | `payment_attempt_id` | Một lần xử lý tại cổng thanh toán | Lỗi, retry, latency, phương thức thất bại. |

Một tài khoản có thể gồm **nhiều người dùng và nhiều phiên**, một hóa đơn có thể có **nhiều lần thử thanh toán**. Nếu lấy tổng số phiên hoặc số lần webhook làm số tài khoản trả phí, KPI sẽ sai grain.

### 3.1. Chốt đơn vị của từng chỉ số

Trong ví dụ xuyên suốt:

- **Đăng ký mới:** số `account_id` duy nhất có `account_created` thành công.
- **Bắt đầu dùng thử:** số `account_id` có trial được cấp trong cửa sổ quy định; có thể có nhiều `trial_id`, nhưng **chỉ lấy lần đầu đủ điều kiện** cho funnel cấp tài khoản.
- **Activation:** số `account_id` có **dự án đầu tiên được tạo thành công** trong 7 ngày sau khi bắt đầu trial.
- **Trả phí lần đầu:** số `account_id` có **hóa đơn trả phí đầu tiên được xác nhận** trong 30 ngày sau đăng ký.

Các metric về **tỷ lệ lỗi checkout** hoặc **số dự án tạo** có thể có grain **lần thử/hành động**, nhưng không được trộn vào mẫu số tài khoản mà không quy đổi.

### 3.2. Chỉ số theo người và theo tài khoản có thể khác nhau

Ví dụ một tổ chức có **1 tài khoản, 8 thành viên**. Nếu 3 thành viên tạo dự án và tổ chức mua gói:

- Tại grain tài khoản: **1 tài khoản activated**, **1 tài khoản trả phí**.
- Tại grain người dùng: có thể có **3 người dùng tạo dự án**.
- Tại grain dự án: có thể có **nhiều dự án**.

Không được báo **3 tài khoản activated** vì có 3 người dùng thực hiện hành động.

## 4. Chọn mốc thành công: intention khác với state transition

Sự kiện client thường cho biết **ý định hoặc tương tác giao diện**, còn sự kiện backend giúp xác nhận **trạng thái nghiệp vụ** đã thay đổi. Cả hai hữu ích nhưng không thay thế cho nhau.

| Mốc | Dấu hiệu hành vi/ý định | Sự kiện nghiệp vụ nên dùng cho metric chính |
| --- | --- | --- |
| Đăng ký | Mở form; nhấn “Tạo tài khoản” | **`account_created`** sau commit tạo tài khoản thành công. |
| Xác minh | Nhấn liên kết trong email | **`email_verified`** khi hệ thống xác thực token thành công. |
| Xét trial | Nhấn “Dùng thử” | **`trial_eligibility_evaluated`** ghi kết quả xét điều kiện. |
| Bắt đầu trial | Nhấn xác nhận bắt đầu | **`trial_started`** sau khi entitlement trial được cấp. |
| Activation | Nhấn “Tạo dự án” | **`project_created`** khi dự án được lưu thành công. |
| Bắt đầu mua | Mở màn hình thanh toán | **`checkout_started`** khi flow checkout được tạo. |
| Trả phí | Nhìn thấy màn hình “Thành công” | **`invoice_paid`** từ hệ thống billing sau xác nhận trả tiền. |
| Thanh toán lỗi | Nhìn thấy thông báo lỗi | **`payment_attempt_failed`** từ kết quả xử lý server/gateway. |

**Không suy ra:** `checkout_started` = đã mua, `payment_button_clicked` = thu được tiền, `trial_start_clicked` = đã cấp trial, hoặc `project_create_clicked` = dự án đã được tạo.

### 4.1. Một business event có thể có nhiều technical events

Một luồng mua:

~~~text
checkout_started
   → payment_attempt_created
   → payment_attempt_failed
   → payment_attempt_created
   → gateway webhook retried twice
   → invoice_paid confirmed once
~~~

Ở grain lần thử, có **2 payment attempts** và **1 thất bại**. Ở grain hóa đơn, có thể có **1 invoice đã được thanh toán**; ở grain tài khoản lần đầu, chỉ **1 tài khoản chuyển đổi trả phí**. Hai webhook lặp **không tạo thêm doanh thu**.

## 5. Event taxonomy: đặt tên bằng hành động đã xảy ra

Tên event nên ổn định, nhất quán và đủ cụ thể; có thể dùng **snake_case ở thì quá khứ** cho những mốc hoàn thành:

- `signup_form_viewed`
- `signup_submitted`
- `account_created`
- `email_verified`
- `trial_eligibility_evaluated`
- `trial_started`
- `project_created`
- `checkout_started`
- `payment_attempt_failed`
- `invoice_paid`
- `trial_ended`
- `subscription_canceled`
- `invoice_refunded`

Đây là **danh sách event trong cùng một tracking plan**, không có nghĩa tất cả đều là **nút funnel bắt buộc**. Một số event chỉ dùng để **phân tích lỗi, retention, guardrail hoặc đối soát**.

### 5.1. Quy tắc đặt tên khả dụng

1. Tên mô tả **sự kiện xảy ra**, không phải câu mơ hồ `button_click` hoặc `event1`.
2. Dùng nhất quán **thì quá khứ** cho trạng thái đã xảy ra, như `invoice_paid`.
3. **Không đưa tên chiến dịch, gói hay thiết bị vào tên event**: dùng property, ví dụ `plan_id="team_monthly"`.
4. Không dùng cùng tên cho hai trigger có ngữ nghĩa khác: `trial_started` không thể lúc thì là nhấp CTA, lúc thì entitlement đã cấp.
5. Sửa ngữ nghĩa phá vỡ tương thích cần **schema version / event version** hoặc event mới; tránh đổi nghĩa âm thầm.
6. Mỗi event phải có **owner kỹ thuật và owner metric**, có điều kiện test và nguồn phát rõ ràng.

### 5.2. Event, property và metric là ba lớp riêng

- **Event:** điều gì xảy ra? Ví dụ `trial_started`.
- **Property:** ngữ cảnh gì? Ví dụ `trial_id`, `plan_id`, `eligibility_rule_version`.
- **Metric:** tính như thế nào? Ví dụ **tài khoản bắt đầu trial trong 7 ngày từ đăng ký chia tài khoản đủ điều kiện**.

Một event đơn lẻ **không tự xác định mẫu số, cohort và khoảng thời gian**, nên chưa phải một KPI hoàn chỉnh.

## 6. Bảng tracking plan tối thiểu cho hành trình

Một bản tracking plan cần nêu **trigger**, **nguồn phát**, **grain**, **property** và **metric sử dụng**. Có thể viết:

| Event | Trigger chính xác | Emitter đề xuất | ID/grain và property bắt buộc bổ sung | Vai trò |
| --- | --- | --- | --- | --- |
| `signup_form_viewed` | Form thực sự render cho phiên hợp lệ | Client | `anonymous_id`/`session_id`, `surface`, `experiment_id` nếu có | Tìm điểm rơi trước gửi form. |
| `signup_submitted` | Frontend gửi yêu cầu tạo tài khoản | Client | `signup_attempt_id`, `anonymous_id`, `client_platform` | Đo lượt thử; **không phải signup thành công**. |
| **`account_created`** | Transaction tạo tài khoản được commit | **Auth/backend** | **`account_id`**, `creator_user_id`, `signup_method` | **Mẫu số cohort đăng ký**. |
| `email_verified` | Backend xác minh email thành công | Auth/backend | `account_id`, `user_id`, `verification_method` | Chặng xác minh. |
| `trial_eligibility_evaluated` | Quy tắc xét trial trả quyết định | Backend entitlement | `account_id`, `eligible` boolean, `rule_version`, `reason_code` khi cần | Xác định **denominator đủ điều kiện**. |
| **`trial_started`** | Entitlement trial được cấp thành công | **Billing/entitlement backend** | `account_id`, `trial_id`, `plan_id`, `trial_ends_at` | **Chặng dùng thử**. |
| **`project_created`** | Dự án được lưu thành công | **Product backend** | `account_id`, `actor_user_id`, `project_id` | Sự kiện để suy ra **activation**. |
| `checkout_started` | Checkout session được khởi tạo | Client/backend tùy hệ thống | `account_id`, `checkout_id`, `plan_id` | Phân tích rơi rụng checkout. |
| `payment_attempt_failed` | Gateway/billing xác nhận attempt thất bại | Billing/backend | `account_id`, `payment_attempt_id`, `invoice_id`, `failure_category` | Phân tích lỗi, không trừ trực tiếp khỏi số mua. |
| **`invoice_paid`** | **Billing xác nhận hóa đơn đã trả thành công** | **Billing webhook/backend** | **`account_id`, `invoice_id`**, `subscription_id`, `currency`, `amount_minor` | Dùng suy ra **first-paid** qua hóa đơn đầu tiên. |
| `invoice_refunded` | Billing xác nhận hoàn tiền | Billing/backend | `invoice_id`, `refund_id`, `amount_minor` | Guardrail và đối soát tiền. |
| `subscription_canceled` | Subscription chuyển trạng thái hủy | Billing/backend | `subscription_id`, `account_id`, `effective_at` | Churn/retention; **không dùng làm ngược first-paid**. |

**Chốt quy tắc duy nhất:** nếu một tài khoản có nhiều hóa đơn hoặc subscription, metric **first-paid account** dùng **hóa đơn trả phí đầu tiên đủ điều kiện theo thời điểm** và **đếm `account_id` một lần**. Mỗi event `invoice_paid` vẫn phải có `invoice_id` để đối soát với nguồn billing.

### 6.1. Cần phân biệt event “được ghi” và event “thành công”

Một lần tạo tài khoản lỗi không phát `account_created`. Có thể phát `signup_failed` với `failure_category` an toàn để phân tích, nhưng **không đặt nó vào mẫu số tài khoản đã đăng ký**. Tương tự, một `trial_started` phải được đối chiếu với **record trial thật** ở hệ thống entitlement, không chỉ là analytics SDK đã gửi payload.

### 6.2. Không phát event “thành công” từ hai nơi độc lập

Nếu frontend và backend đều phát `account_created`, có nguy cơ **hai event cho cùng một lần tạo tài khoản**. Nên có **một nguồn canonical** và cơ chế idempotency. Frontend vẫn có thể phát `signup_submitted`, nhưng **khác tên và ngữ nghĩa**.

## 7. Hợp đồng schema chung cho mọi sự kiện

Một event log đủ dùng để truy vết thường có:

| Trường | Kiểu gợi ý | Bắt buộc? | Ý nghĩa và quy tắc |
| --- | --- | --- | --- |
| `event_id` | string/UUID | **Có** | Khóa idempotency ổn định của **một sự kiện logic**; retry giữ nguyên ID. |
| `event_name` | enum/string | **Có** | Tên trong event taxonomy. |
| `event_time` | UTC timestamp | **Có** | Thời điểm nghiệp vụ thực sự xảy ra. |
| `received_at` | UTC timestamp | **Có** | Thời điểm pipeline nhận; dùng đo delay, không mặc định làm ngày sự kiện. |
| `schema_version` | integer/string | **Có** | Phiên bản hợp đồng cho event. |
| `source_system` | enum | **Có** | `auth_backend`, `entitlement`, `billing`, `client`, ... |
| `account_id` | string/null | Tùy event | Bắt buộc với các mốc **tài khoản** của funnel; nullable trước đăng ký. |
| `actor_user_id` | string/null | Tùy event | Người thực hiện; có thể null với event tự động của backend. |
| `anonymous_id` | string/null | Tùy consent | Ghép các hành vi trước/ sau đăng nhập theo chính sách được phép. |
| `session_id` | string/null | Tùy event | Truy ngược phiên của các event client. |
| `properties` | object theo schema event | **Có thể rỗng** | `trial_id`, `plan_id`, `invoice_id`, `status`, ... đúng kiểu đã quy định. |
| `environment` | enum | **Có** | `prod`, `staging`, `test`; dashboard sản xuất chỉ lấy dữ liệu được phép. |

Ví dụ payload sau khi billing xác nhận thanh toán, dùng ID giả định:

~~~json
{
  "event_id": "evt_invoice_00042_paid",
  "event_name": "invoice_paid",
  "event_time": "2026-10-19T12:35:00Z",
  "received_at": "2026-10-19T12:35:04Z",
  "schema_version": 1,
  "source_system": "billing",
  "environment": "prod",
  "account_id": "acct_demo_0042",
  "actor_user_id": null,
  "anonymous_id": null,
  "session_id": null,
  "properties": {
    "invoice_id": "inv_demo_0042",
    "subscription_id": "sub_demo_0042",
    "plan_id": "team_monthly",
    "currency": "VND",
    "amount_minor": 299000,
    "payment_status": "paid"
  }
}
~~~

**Quy tắc tiền tệ:** `amount_minor` phải theo định nghĩa đơn vị nhỏ nhất của currency/provider, không mặc định mọi đồng tiền đều có hai chữ số thập phân. Doanh thu thuần cần xử lý thuế, phí, hoàn tiền, hủy và đối soát khác; **không lấy mọi `invoice_paid` để cộng thành MRR**.

### 7.1. Schema version và nullability

Một schema có thể yêu cầu:

- `event_name=trial_started` ⇒ `trial_id`, `plan_id`, `trial_ends_at` **không null**.
- `event_name=invoice_paid` ⇒ `invoice_id`, `account_id`, `currency`, `amount_minor` đúng kiểu, `payment_status=paid`.
- `event_name=signup_form_viewed` ⇒ **không yêu cầu `account_id`**, vì người chưa có tài khoản.
- `schema_version` tăng khi ý nghĩa/kiểu property thay đổi không tương thích; data team phải hỗ trợ lịch sử theo phiên bản thay vì tự ép chuỗi và số vào một cột.

**Không đưa thông tin nhạy cảm thô** như mật khẩu, token xác thực, số thẻ, CVV, nội dung dự án hoặc email nguyên văn vào event analytics.

## 8. Nhận dạng hành trình trước và sau đăng nhập

Một người có thể:

1. Mở trang đăng ký trên điện thoại với `anonymous_id=A`.
2. Gửi form ba lần vì lỗi mạng.
3. Tạo thành công tài khoản `account_id=K`.
4. Xác minh email trên máy tính với `anonymous_id=B`.
5. Bắt đầu trial trên điện thoại và trả phí qua một tab mới.

Nếu dùng **anonymous ID** làm mẫu số cho trả phí, chuỗi có thể bị tách. Nếu chỉ dùng **user ID**, các bước trước đăng ký có thể bị bỏ sót. Kế hoạch cần chọn **một identity graph có quy tắc** và **mức ghép danh tính được phép**.

### 8.1. Cách ghép danh tính có kiểm soát

- Trước đăng nhập: event client mang `anonymous_id`, `session_id`, thông tin consent và bối cảnh đủ để đo **lượt xem/lần gửi form**.
- Khi backend tạo tài khoản: ghi `account_id` và người tạo `creator_user_id`; nếu chính sách cho phép, ghi quan hệ từ `signup_attempt_id` tới account.
- Sau đăng nhập: event nghiệp vụ mang `account_id` và `actor_user_id`.
- Khi một người thuộc **nhiều tài khoản**, không tự gom các tài khoản thành một chỉ vì cùng `user_id`.
- Khi nhiều thành viên cùng tài khoản, không đếm một lần `invoice_paid` cho từng thành viên.

**Không nên tự ghép dữ liệu vượt phạm vi đồng ý hoặc chính sách riêng tư**, ví dụ suy nhận danh tính bằng fingerprint thiết bị nhằm tái định danh người không đồng ý theo dõi.

### 8.2. Anonymous-to-known không phải lúc nào ghép được 100%

Trình duyệt chặn cookie, đổi thiết bị, xóa cookie, dùng chế độ riêng tư hoặc từ chối tracking làm các bước client có thể **không nối được** với tài khoản. Báo cáo phải phân biệt:

- Conversion từ **session/visitor đã đo được**.
- Conversion từ **tài khoản đã tạo thành công** theo nguồn backend.

Hai thước đo có quần thể và mức bao phủ khác nhau; không thể tự lấy **account_created / số anonymous_id** rồi gọi là funnel chính xác nếu quan hệ nhiều–nhiều hoặc thiếu nối danh tính.

## 9. Cửa sổ đo: “hoàn tất” phải có thời hạn

Chỉ số “đăng ký rồi trả phí” không hoàn chỉnh nếu không xác định **bao lâu**. Một tài khoản trả phí sau 3 giờ và một tài khoản trả phí sau 6 tháng có thể được xem khác nhau tùy câu hỏi.

Trong bài, quy tắc đã định:

| Chặng | Mốc bắt đầu | Sự kiện hoàn thành | Cửa sổ | Điều kiện |
| --- | --- | --- | --- | --- |
| Xác minh | `account_created` | `email_verified` | **7 ngày** sau đăng ký | Xác minh thành công; cùng tài khoản. |
| Xét đủ trial | `account_created` | `trial_eligibility_evaluated` | **7 ngày** sau đăng ký | Quy tắc xét trả `eligible=true`. |
| Bắt đầu trial | `account_created` | `trial_started` | **7 ngày** sau đăng ký | Trial được cấp, tài khoản đủ điều kiện. |
| **Activation** | `trial_started` | `project_created` | **7 ngày** sau lần đầu bắt đầu trial | Ít nhất một dự án được tạo **sau trial start**. |
| **First paid** | `account_created` | `invoice_paid` đầu tiên | **30 ngày** sau đăng ký | Có hóa đơn trả phí thành công, không phải chỉ attempt. |

Quy ước biên cửa sổ trong bài:

\[
t_0\le t_{\mathrm{event}}<t_0+7\ \text{ngày}
\]

hoặc:

\[
t_0\le t_{\mathrm{invoice\ paid}}<t_0+30\ \text{ngày}.
\]

Dùng **timestamp chính xác**, không lấy chênh **ngày lịch** rồi tự coi mọi mốc nằm trong 7 hoặc 30 ngày. Nếu doanh nghiệp muốn bao gồm đúng mốc cuối, có thể dùng `<=` nhưng phải **chốt một quy tắc nhất quán** và kiểm thử boundary.

### 9.1. Cửa sổ sau đăng ký khác cửa sổ sau trial

Trong ví dụ, **first paid within 30 days** tính từ **`account_created`**, kể cả nhánh dùng thử. Do đó tỷ lệ **150/700 sau trial** ở phần sau không có nghĩa “150 tài khoản trả phí **trong 30 ngày sau trial_started**”. Muốn chỉ số đó cần một cửa sổ bắt đầu **từ trial start**, số liệu và độ trưởng thành riêng.

Tương tự, activation được đo **trong 7 ngày sau trial_started**, không phải 7 ngày sau signup.

### 9.2. Event time và thời gian nhận event

Giả sử webhook từ gateway được xử lý trễ 2 giờ:

- `event_time`: thời điểm billing xác nhận thanh toán.
- `received_at`: thời điểm hệ thống phân tích nhận event.

Thời gian của funnel nên căn cứ **event_time canonical đáng tin**, còn `received_at-event_time` dùng kiểm tra **độ trễ/độ tươi dữ liệu**. Nếu client clock bị chỉnh sai hoặc event đến âm thời gian, cần quy tắc sửa/quarantine chứ không âm thầm đưa vào cohort khác.

### 9.3. Dữ liệu chưa trưởng thành là censored, không phải thất bại

Với KPI trả phí trong **30 ngày sau đăng ký**, một tài khoản đăng ký **mới 5 ngày** chưa trả phí không thể bị phân loại vĩnh viễn là **không trả phí trong 30 ngày**.

Để báo một conversion rate cố định 30 ngày, chỉ so các cohort đã qua **đủ 30 ngày + độ trễ xử lý**. Nếu cần báo sớm, dùng **chỉ số tạm thời có chú thích** hoặc phương pháp phân tích thời gian đến sự kiện phù hợp; không trộn cohort non-mature vào mẫu số như đã hoàn tất.

## 10. Bảng cohort minh họa cho 1.000 tài khoản

Giả sử có **1.000 tài khoản được tạo thành công** từ **01/10/2026 đến hết 07/10/2026 (UTC)**. Mỗi tài khoản có đúng một chủ đăng ký; cohort được khóa bằng **ngày `account_created`**.

Quy định sản phẩm:

- Gói trial kéo dài **14 ngày** kể từ khi được cấp.
- Một số tài khoản **không đủ điều kiện trial** (ví dụ từng dùng thử); vẫn có thể mua trực tiếp.
- Trial chỉ tính nếu bắt đầu **trong 7 ngày sau đăng ký**.
- Activation được xác định bằng **dự án đầu tiên tạo thành công trong 7 ngày sau trial start**.
- First paid được tính nếu hóa đơn trả phí đầu tiên được xác nhận **trong 30 ngày từ đăng ký**.
- Cohort đã được đọc sau **07/11/2026** và qua thời gian trễ ETL đã quy định, nên toàn bộ kỳ 30 ngày đã trưởng thành.

Số liệu giả định theo ngày đăng ký:

| Ngày đăng ký (UTC) | Tạo tài khoản | Xác minh ≤7 ngày | Đủ điều kiện trial | Trial bắt đầu ≤7 ngày | Activated ≤7 ngày sau trial | First paid sau trial ≤30 ngày đăng ký | First paid trực tiếp ≤30 ngày |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01/10 | 120 | 113 | 96 | 80 | 50 | 17 | 3 |
| 02/10 | 130 | 123 | 108 | 90 | 57 | 19 | 4 |
| 03/10 | 140 | 133 | 114 | 100 | 63 | 21 | 4 |
| 04/10 | 150 | 142 | 122 | 105 | 67 | 23 | 5 |
| 05/10 | 155 | 147 | 127 | 110 | 73 | 24 | 5 |
| 06/10 | 145 | 138 | 119 | 100 | 65 | 21 | 5 |
| 07/10 | 160 | 154 | 134 | 115 | 75 | 25 | 4 |
| **Tổng** | **1.000** | **950** | **820** | **700** | **450** | **150** | **30** |

Trong bộ số liệu **minh họa**, tài khoản **đủ điều kiện trial** là tập con của tài khoản đã xác minh; tài khoản đã bắt đầu trial là tập con đủ điều kiện. Nhóm **150 first-paid sau trial** và nhóm **30 first-paid trực tiếp** được định nghĩa **loại trừ nhau theo trình tự sự kiện**, nên tổng first-paid là:

\[
150+30=\boxed{180\text{ tài khoản}}.
\]

**Không suy ra** 150 người đã trả phí là một tập con *bắt buộc* của 450 activated từ định nghĩa kinh doanh. Trong dữ liệu thật, có thể có người trả tiền dù chưa tạo dự án, hoặc tạo dự án rồi chưa trả tiền; cần event-level join để biết chính xác giao nhau.

### 10.1. Đăng ký thất bại và ý định đăng ký không cùng grain

Trong một báo cáo kỹ thuật riêng, giả sử SDK có **1.200 sự kiện `signup_submitted`** từ **1.100 anonymous visitors**. Hai số này không cùng grain với **1.000 `account_created` cấp tài khoản**.

**Không lấy 1.000/1.200 = 83,33% rồi gọi ngay “conversion từ visitor sang account”**:

- Một visitor có thể gửi nhiều attempt.
- Một attempt có thể retry kỹ thuật.
- Một visitor có thể đổi thiết bị hoặc tạo nhiều account.
- Một account có thể không liên kết được với anonymous visitor do thiếu consent/identity.

Muốn đo **attempt success rate**, phải ghép kết quả theo `signup_attempt_id` hợp lệ. Muốn đo **visitor-to-account conversion**, phải xây quy tắc identity và cửa sổ từ visitor; nếu không đủ dữ liệu, báo mức bao phủ và giới hạn.

## 11. Tính các tỷ lệ của cohort: mỗi mẫu số có ý nghĩa riêng

Từ bảng 1.000 tài khoản:

| Metric | Tử số / mẫu số | Kết quả | Cách đọc |
| --- | --- | ---: | --- |
| **Xác minh trong 7 ngày từ signup** | 950 / 1.000 | **95,00%** | Trên tất cả tài khoản mới. |
| **Đủ điều kiện trial trong cohort** | 820 / 1.000 | **82,00%** | Đây là **eligibility coverage**, không phải uptake. |
| **Trial uptake trên tài khoản đủ điều kiện** | 700 / 820 | **85,37%** | Người **có khả năng nhận trial** và đã bắt đầu kịp hạn. |
| **Trial start trên mọi account** | 700 / 1.000 | **70,00%** | Tỷ lệ trial trong toàn cohort signup. |
| **Activation trên trial starts** | 450 / 700 | **64,29%** | Dự án đầu tiên được tạo kịp 7 ngày từ trial start. |
| **First paid sau trial / trial starts** | 150 / 700 | **21,43%** | Trả phí lần đầu trước 30 ngày sau signup, **đã thử**. |
| **First paid trực tiếp / non-trial accounts** | 30 / 300 | **10,00%** | Nhóm không bắt đầu trial trong 7 ngày, **khác cấu trúc**. |
| **First paid trực tiếp / toàn cohort** | 30 / 1.000 | **3,00%** | Phần đóng góp direct-purchase vào tổng signup. |
| **First paid mọi đường đi / signup** | (150 + 30) / 1.000 | **18,00%** | **KPI paid conversion toàn cohort** trong 30 ngày. |

### 11.1. Tại sao 700/820 khác 700/1.000?

\[
\mathrm{TrialUptake}_{\mathrm{eligible}}
=\frac{700}{820}
\approx\boxed{85{,}37\%}.
\]

\[
\mathrm{TrialPenetration}_{\mathrm{all}}
=\frac{700}{1000}
=\boxed{70{,}00\%}.
\]

Cả hai đúng số học nhưng khác câu hỏi:

- **85,37%** cho biết tỷ lệ bắt đầu trial **trong những account đủ điều kiện**.
- **70,00%** cho biết độ bao phủ trial **trong toàn cohort signup**.

Đổi mẫu số từ 820 sang 1.000 mà không đổi tên KPI sẽ khiến nhóm sản phẩm chẩn đoán nhầm “CTA trial có vấn đề” trong khi một phần người dùng **không được phép trial**.

### 11.2. Activation rate không có nghĩa 450/1.000 là một tỷ lệ trial

\[
\mathrm{Activation}_{\mathrm{trial}}
=\frac{450}{700}
\approx\boxed{64{,}29\%}.
\]

Nếu một dashboard báo **450/1.000 = 45%**, con số đó biểu thị **tỷ lệ account trong cohort signup đã activated sau trial**, không phải activation rate **trên trial starters**. Trong báo cáo cần ghi cả tử/mẫu, không chỉ tên `activation_rate` mơ hồ.

### 11.3. 150/700 và 180/1.000 không thể cộng tỷ lệ

\[
\mathrm{TrialToPaid}=\frac{150}{700}
\approx\boxed{21{,}43\%},
\]

\[
\mathrm{SignupToPaid}=\frac{180}{1000}
=\boxed{18{,}00\%}.
\]

**Không cộng** 21,43% và 3,00% để ra tỷ lệ trả phí. Hai số có **mẫu số khác nhau**. Chỉ khi chia **cùng 1.000 account** và hai nhóm thanh toán không trùng, ta mới có:

\[
\frac{150}{1000}+\frac{30}{1000}
=15\%+3\%
=\boxed{18\%}.
\]

### 11.4. 30/300 là tỷ lệ quan sát trong nhóm không dùng trial

Số tài khoản không bắt đầu trial trong cửa sổ:

\[
1000-700=\boxed{300}.
\]

Tỷ lệ direct-paid trong nhóm này:

\[
30/300=\boxed{10{,}00\%}.
\]

**Không kết luận** rằng trial gây tăng paid conversion từ 10% lên 21,43%. Nhóm nhận trial và không nhận trial **không được randomize**; eligibility, ý định mua, loại khách và thời điểm tiếp xúc có thể khác. Hai tỷ lệ này chỉ là **mô tả các đường đi**, không phải ước lượng causal effect của trial.

## 12. Định nghĩa funnel tuyến tính và các nhánh thay thế

Một funnel tuần tự điển hình:

~~~text
1. account_created
2. email_verified trong 7 ngày sau signup
3. eligible=true trong 7 ngày sau signup
4. trial_started trong 7 ngày sau signup
5. project_created trong 7 ngày sau trial
6. invoice_paid lần đầu trong 30 ngày sau signup
~~~

Funnel này đo **một con đường đã chọn**, không nhất thiết là tất cả hành trình.

### 12.1. Strict funnel khác với “ever did event”

Nếu một tài khoản có:

~~~text
01/10 account_created
02/10 project_created
03/10 trial_started
04/10 project_created
19/10 invoice_paid
~~~

Activation theo định nghĩa bài là **có `project_created` sau `trial_started` trong 7 ngày**, nên tài khoản này **đạt activation** nhờ event ngày **04/10**. Nếu chỉ lấy `MIN(project_created)` rồi thấy ngày 02/10 trước trial, sau đó loại toàn bộ tài khoản, sẽ **sai**. Cần kiểm tra **tồn tại ít nhất một event hợp lệ trong cửa sổ**, không chỉ min event toàn lịch sử.

Tương tự:

- Một tài khoản **trả phí trực tiếp trước trial** không nằm trong nhánh “paid sau trial”.
- Một tài khoản có **trial_started sau 7 ngày** không tính “trial uptake trong 7 ngày”, dù sau này có thử.
- Một tài khoản **trả phí sau ngày thứ 30** vẫn là khách đã trả tiền về mặt lifetime, nhưng **không thuộc KPI first-paid 30 ngày**.

### 12.2. Funnel có thứ tự không đồng nghĩa mọi sự kiện cách nhau đúng thời gian

Nếu cần thời gian **từ trial start đến first paid**, hãy tính:

\[
T_{\mathrm{trial\to paid}}
=t_{\mathrm{first\ paid}}-t_{\mathrm{trial\ start}},
\]

trên **những account có cả hai mốc đúng thứ tự**. Cần báo phân phối thời gian hoặc percentile theo đơn vị **giờ/ngày**, không chỉ trung bình nếu đuôi lệch dài.

Tránh lọc chỉ những account đã trả tiền rồi tính “thời gian trung bình đến mua” và suy ra đặc điểm của **mọi** account signup; những người chưa mua là **censored** và câu hỏi khác.

## 13. Cohort: số lượng theo ngày và cửa sổ trưởng thành

Cohort **đăng ký 01–07/10/2026** được cố định theo `account_created`. Một tài khoản đăng ký 07/10 nhưng trả phí 25/10 vẫn được gắn về **cohort ngày 07/10**, không chuyển sang cohort ngày thanh toán.

### 13.1. Hai bảng hợp lệ nhưng trả lời hai câu hỏi

| Loại báo cáo | Hàng được nhóm theo | Chỉ số |
| --- | --- | --- |
| **Cohort conversion** | Ngày **đăng ký account** | Trong số account đăng ký ngày đó, bao nhiêu first paid **trong 30 ngày**? |
| **Cash/transaction activity** | Ngày **hóa đơn được trả** | Có bao nhiêu invoice được trả trong ngày, giá trị bao nhiêu? |

Đếm 180 first-paid theo cohort signup **không có nghĩa** có 180 hóa đơn trả tiền trong tuần 01–07/10. Dòng tiền và conversion cohort có hai **trục thời gian** khác nhau.

### 13.2. Ngày chốt phải được suy từ cohort cuối

Cohort cuối tạo tài khoản ngày **07/10/2026**. Với KPI trả phí trong 30 ngày từ timestamp signup, cần theo dõi tới **sau mốc 30 ngày của tài khoản cuối cùng**, khoảng **06–07/11/2026 tùy giờ đăng ký**, rồi cộng **độ trễ ingestion đã quy định**.

Không được chạy một báo cáo ngày **15/10/2026** và gọi mọi account mới chưa trả phí là “không chuyển đổi trong 30 ngày”. Nếu muốn so conversion trong 7 ngày, 14 ngày, 30 ngày, mỗi cột phải có **cohort đã trưởng thành đủ cửa sổ riêng**.

### 13.3. Một người dùng quay lại sau nhiều tuần

Không tạo nhiều “đăng ký mới” vì account đã đăng nhập lại, đổi gói hoặc quay lại checkout. Các sự kiện lặp vẫn có ích cho **engagement** và **retry**, nhưng không làm tăng số `account_created` lần đầu.

## 14. Bảo đảm một event logic chỉ được tính một lần

Hệ thống sự kiện thường giao dữ liệu theo kiểu **at-least-once**: một webhook có thể được gửi lại khi timeout, SDK retry khi mất mạng, hoặc pipeline nạp lại bản ghi. Vì vậy cần phân biệt:

- **Một lần phát/nhận event:** một row trong luồng thô.
- **Một sự kiện logic:** một hành động/trạng thái duy nhất theo nguồn.
- **Một đơn vị chuyển đổi:** một account đạt điều kiện ít nhất một lần.

### 14.1. Các khóa chống trùng

| Tầng | Khóa khuyến nghị | Ghi chú |
| --- | --- | --- |
| Event pipeline | `event_id` ổn định qua retry | Chống bản sao cùng sự kiện logic. |
| Tạo tài khoản | `account_id` / transaction commit | Một account tạo thành công chỉ một lần. |
| Trial | `trial_id` / entitlement record | Một trial có thể bị webhook gửi lặp. |
| Hóa đơn | `invoice_id` | Không tăng doanh thu khi webhook invoice lặp. |
| Lần thử thanh toán | `payment_attempt_id` | Retry mới có thể là attempt mới, **khác invoice**. |
| KPI first paid | `account_id` + `MIN(event_time)` của invoice paid hợp lệ | Mỗi tài khoản chỉ tính một first-paid. |

**Không chỉ dùng `event_name` + `timestamp` để dedup**, bởi hai event khác nhau có thể cùng thời gian, còn retry có thể mang `received_at` khác.

### 14.2. Chính sách idempotency

Ở backend, nên phát event bằng cơ chế nhất quán với **transaction/outbox** hoặc nguồn trạng thái đáng tin; `event_id` nên là **khóa của một business event logic** và giữ nguyên qua retry. Ở warehouse có thể:

1. Lưu **raw append-only** để truy vết.
2. Dedupe theo `event_id` và nguồn có điều kiện rõ.
3. Kiểm tra uniqueness của `invoice_id` đối với event `invoice_paid`.
4. Chốt bản chuẩn (*canonical*) cho metric.

Nếu cùng `event_id` xuất hiện với **hai payload mâu thuẫn**, không âm thầm giữ một bản rồi bỏ qua; cần cảnh báo **data contract violation**.

## 15. Kiến trúc instrumentation: client, backend, billing và warehouse

Một luồng thu thập khả dụng:

~~~text
Web/Mobile SDK ─── signup_form_viewed, signup_submitted ──┐
                                                        │
Auth backend ───── account_created, email_verified ─────┤
                                                        ▼
Entitlement ────── eligibility, trial_started ─────── Event collector
                                                        │
Product backend ── project_created ──────────────────────┤
                                                        │
Billing ────────── invoice_paid, refunded, canceled ────┘
                                                        │
                                                        ▼
                                                 Raw event store
                                                        │
                                                Schema validation
                                                Dedup / quarantine
                                                        │
                                                        ▼
                                                 Canonical events
                                                        │
                                          Account journey / cohort mart
                                                        │
                                               Funnel / QA dashboard
~~~

**Nguồn phát có thẩm quyền** là nguyên tắc quan trọng:

- Frontend biết **người dùng đã nhìn hoặc nhấn gì**.
- Auth backend biết **account đã tạo/xác minh thật chưa**.
- Entitlement biết **trial đã được cấp hay hết hạn chưa**.
- Product backend biết **dự án đã lưu thành công chưa**.
- Billing biết **hóa đơn đã trả, bị từ chối hoặc được hoàn tiền chưa**.

Không thay business event đáng tin bằng một sự kiện client chỉ vì SDK frontend dễ tích hợp.

### 15.1. Event đến muộn và update trạng thái

Nếu một `invoice_paid` xảy ra ngày 20/10 nhưng được nạp ngày 22/10, phân tích conversion theo cohort cần xử lý **late arrival** và có cơ chế **backfill** bản tổng hợp. Dashboard cập nhật tuần trước có thể thay đổi do dữ liệu đến muộn; cần ghi **`as_of`/thời điểm chốt**.

Các nghiệp vụ hoàn tiền, chargeback, thay đổi trạng thái subscription **không được sửa lùi event `invoice_paid` cũ như thể chưa từng xảy ra**, trừ khi hợp đồng metric có chính sách kế toán khác. Ghi **event trạng thái mới**, đồng thời định nghĩa KPI **trả phí lần đầu** và **doanh thu thuần** riêng.

## 16. Kiểm thử tracking trước khi phát hành

Một tracking plan tốt phải có **test cases và điều kiện nghiệm thu**, không chỉ tên event.

| Test case | Hành động giả lập | Kỳ vọng |
| --- | --- | --- |
| Đăng ký thành công | Tạo một account mới | Backend phát **một `account_created` logic**, có `account_id`, đúng môi trường. |
| Đăng ký lỗi | Gửi form sai xác thực | Có thể có `signup_submitted`/`signup_failed`, **không** có `account_created`. |
| Nhấn trial rồi backend từ chối | Trial không được cấp | Có event eligibility/error; **không** có `trial_started`. |
| Cấp trial thành công | Backend tạo entitlement | Có `trial_started` với `trial_id`, `trial_ends_at` hợp lệ. |
| Tạo dự án thất bại | API trả lỗi | Không phát **`project_created` thành công**. |
| Tạo dự án thành công hai lần | Hai dự án thật được lưu | Có hai business events; **activation account vẫn tính một lần**. |
| Thanh toán lỗi rồi retry thành công | Một invoice, hai payment attempts | Có attempt lỗi và **một invoice paid hợp lệ**, first-paid account đếm một. |
| Webhook invoice lặp ba lần | Gửi lại cùng business event | Raw có thể có 3 bản; canonical **1**. |
| Đổi thiết bị sau đăng ký | Xác minh/trial trên thiết bị mới | `account_id` vẫn nối đúng hành trình; anonymous data ghép theo policy. |
| Account thuộc nhiều user | Hai thành viên tạo project | Activation ở cấp account không tăng thành hai account. |
| Event đến muộn | Nạp event sau `received_at` dự kiến | Gắn đúng `event_time`, đo delay và backfill đúng cohort. |
| Staging/test account | Giao dịch thử | Không lọt vào metrics sản xuất. |
| Biên cửa sổ | Event đúng +7 ngày hoặc +30 ngày | Được xử lý theo quy ước **[start, end)** đã chốt. |

### 16.1. Điều kiện nghiệm thu cho một release

Một phiên bản có thể được coi là **tracking-ready** khi:

- Mọi sự kiện chính có **owner, trigger và schema rõ**.
- Chạy đủ test **success, error, retry, duplicate, late arrival, cross-device, multi-user**.
- Có dashboard **schema invalid rate**, **missing ID**, **duplicate event**, **freshness** và **reconciliation** với nguồn backend.
- Kết quả cohort mẫu được phân tích đối chiếu thủ công từ **tử số/mẫu số**.
- Các ngưỡng cảnh báo và quy trình xử lý lỗi tracking được thỏa thuận trước.

**Không đặt giả định “SDK gửi thành công HTTP 200” bằng “metric đúng”**: còn lỗi ngữ nghĩa, thiếu event upstream, phân bổ danh tính và logic cohort.

## 17. Python: tạo cohort giả định và bảng event

Các khối mã dùng **pandas và NumPy**, tự tạo dữ liệu giả định để tái hiện chính xác bảng **1.000 tài khoản** ở mục 10. Chúng không truy cập nguồn ngoài và có thể chạy **tuần tự trong cùng phiên Python**.

### 17.1. Nhập tổng theo ngày và xác nhận invariant

~~~python
import pandas as pd
import numpy as np

daily = pd.DataFrame(
    [
        ("2026-10-01", 120, 113,  96,  80, 50, 17, 3),
        ("2026-10-02", 130, 123, 108,  90, 57, 19, 4),
        ("2026-10-03", 140, 133, 114, 100, 63, 21, 4),
        ("2026-10-04", 150, 142, 122, 105, 67, 23, 5),
        ("2026-10-05", 155, 147, 127, 110, 73, 24, 5),
        ("2026-10-06", 145, 138, 119, 100, 65, 21, 5),
        ("2026-10-07", 160, 154, 134, 115, 75, 25, 4),
    ],
    columns=[
        "signup_date", "registered", "verified", "eligible",
        "trial", "activated", "paid_after_trial", "paid_direct",
    ],
)
daily["signup_date"] = pd.to_datetime(
    daily["signup_date"], utc=True
)

totals = daily[
    ["registered", "verified", "eligible", "trial",
     "activated", "paid_after_trial", "paid_direct"]
].sum()

expected = {
    "registered": 1000,
    "verified": 950,
    "eligible": 820,
    "trial": 700,
    "activated": 450,
    "paid_after_trial": 150,
    "paid_direct": 30,
}
assert totals.to_dict() == expected
assert (
    (daily["registered"] >= daily["verified"])
    & (daily["verified"] >= daily["eligible"])
    & (daily["eligible"] >= daily["trial"])
    & (daily["trial"] >= daily["activated"])
).all()
assert (daily["trial"] >= daily["paid_after_trial"]).all()
assert (daily["registered"] - daily["trial"]
        >= daily["paid_direct"]).all()

print(totals)
~~~

**Lưu ý:** các bất biến trên đúng vì đây là một **dataset tổng hợp với các nhóm lồng nhau đã định nghĩa**. Chúng không chứng minh nhân quả và không thay thế kiểm tra từng account khi có nhiều đường đi.

### 17.2. Sinh một bảng account và event log giả định

Để minh họa idempotency và phân tích cohort, tạo một account cho mỗi lượt đăng ký trong bảng; dùng danh tính **giả hoàn toàn**, không chứa email hoặc thông tin cá nhân. Những thời điểm sau chỉ là quy ước cho dữ liệu học tập:

- `account_created`: ngày signup lúc 12:00 UTC.
- `email_verified`: sau đăng ký 1 giờ.
- `trial_eligibility_evaluated`: sau đăng ký 2 giờ.
- `trial_started`: sau đăng ký 2 ngày.
- `project_created`: sau đăng ký 3 ngày, tức 1 ngày sau trial.
- `invoice_paid` sau trial: sau đăng ký 18 ngày.
- `invoice_paid` trực tiếp: sau đăng ký 1 ngày, với account **không trial**.

~~~python
accounts_data = []
events_data = []

source_by_name = {
    "account_created": "auth_backend",
    "email_verified": "auth_backend",
    "trial_eligibility_evaluated": "entitlement",
    "trial_started": "entitlement",
    "project_created": "product_backend",
    "invoice_paid": "billing",
}

def add_event(account_id, name, when, suffix="first", **props):
    events_data.append({
        "event_id": f"{account_id}:{name}:{suffix}",
        "account_id": account_id,
        "event_name": name,
        "event_time": when,
        "received_at": when + pd.Timedelta(minutes=2),
        "schema_version": 1,
        "source_system": source_by_name[name],
        "environment": "prod",
        "actor_user_id": (
            f"user_{account_id}"
            if name in {"account_created", "email_verified",
                        "project_created"} else None
        ),
        "anonymous_id": None,
        "session_id": None,
        "properties": props,
    })

for day_index, d in daily.iterrows():
    start = d["signup_date"] + pd.Timedelta(hours=12)
    for i in range(int(d["registered"])):
        account_id = f"acct_{day_index + 1:02d}_{i + 1:04d}"
        is_verified = i < int(d["verified"])
        is_eligible = i < int(d["eligible"])
        has_trial = i < int(d["trial"])
        is_activated = i < int(d["activated"])
        paid_after_trial = i < int(d["paid_after_trial"])
        paid_direct = (
            int(d["trial"]) <= i
            < int(d["trial"] + d["paid_direct"])
        )

        accounts_data.append({
            "account_id": account_id,
            "signup_date": d["signup_date"],
        })
        add_event(
            account_id, "account_created", start,
            creator_user_id=f"user_{account_id}",
            signup_method="email",
        )

        if is_verified:
            add_event(
                account_id, "email_verified",
                start + pd.Timedelta(hours=1),
                verification_method="email_link",
            )
            add_event(
                account_id, "trial_eligibility_evaluated",
                start + pd.Timedelta(hours=2),
                eligible=is_eligible,
                rule_version="v1",
            )

        if has_trial:
            add_event(
                account_id, "trial_started",
                start + pd.Timedelta(days=2),
                trial_id=f"trial_{account_id}",
                plan_id="team_trial",
                trial_ends_at=start + pd.Timedelta(days=16),
            )
        if is_activated:
            add_event(
                account_id, "project_created",
                start + pd.Timedelta(days=3),
                project_id=f"project_{account_id}",
            )
        if paid_after_trial or paid_direct:
            paid_at = start + pd.Timedelta(
                days=18 if paid_after_trial else 1
            )
            add_event(
                account_id, "invoice_paid",
                paid_at,
                invoice_id=f"invoice_{account_id}",
                subscription_id=f"subscription_{account_id}",
                plan_id="team_monthly",
                amount_minor=299000,
                currency="VND",
                payment_status="paid",
            )

accounts = pd.DataFrame(accounts_data)
events = pd.DataFrame(events_data)

assert len(accounts) == 1000
assert accounts["account_id"].is_unique
assert events["event_id"].is_unique
assert events["event_time"].dt.tz is not None
assert events["source_system"].notna().all()
assert events["account_id"].isin(accounts["account_id"]).all()
assert (events["received_at"] >= events["event_time"]).all()
assert (
    events["event_name"].eq("invoice_paid").sum() == 180
)
print(events.groupby("event_name").size())
~~~

Trong **fixture này**, các tài khoản mua sau trial đều tạo dự án trước khi mua do cách sinh dữ liệu; đây **không phải điều kiện nghiệp vụ bắt buộc của production**. Tracking plan vẫn phải cho phép **mua sau trial dù chưa activation** nếu sản phẩm thực tế có đường đi đó.

## 18. Python: dedupe, dựng journey cấp account và tính KPI

### 18.1. Mô phỏng một webhook invoice bị gửi lại

~~~python
# Mô phỏng retry cùng event_id nhưng được nhận muộn hơn.
replayed = (
    events.loc[events["event_name"] == "invoice_paid"]
          .head(1)
          .copy()
)
replayed["received_at"] = (
    replayed["received_at"] + pd.Timedelta(minutes=5)
)
raw_events = pd.concat(
    [events, replayed], ignore_index=True
)

assert raw_events["event_name"].eq("invoice_paid").sum() == 181
assert raw_events["event_id"].duplicated().sum() == 1

# Cùng business event logic -> chỉ giữ một canonical event.
canonical = (
    raw_events.sort_values(["received_at", "event_id"])
              .drop_duplicates(subset=["event_id"], keep="first")
              .reset_index(drop=True)
)
assert canonical["event_id"].is_unique
assert canonical["event_name"].eq("invoice_paid").sum() == 180
~~~

Trong warehouse thật, trước khi dedup phải xác nhận hai bản có cùng `event_id` **thực sự giống ngữ nghĩa**; nếu một bản ghi có `invoice_id`/`amount` khác, đưa vào **quarantine**. Không chọn bản đầu để che lỗi.

### 18.2. Lấy mốc sự kiện và kiểm tra đúng cửa sổ

Chỉ vì một account **từng có** `project_created` không có nghĩa nó đạt activation trong 7 ngày **sau trial**. Phải tìm **ít nhất một `project_created` nằm đúng cửa sổ**.

~~~python
first_times = canonical.pivot_table(
    index="account_id",
    columns="event_name",
    values="event_time",
    aggfunc="min",
)
journey = accounts.set_index("account_id").join(first_times)

def within_days(event_time, anchor_time, days):
    return (
        event_time.notna()
        & anchor_time.notna()
        & (event_time >= anchor_time)
        & (event_time < anchor_time + pd.Timedelta(days=days))
    )

signup_time = journey["account_created"]
verified_7d = within_days(
    journey["email_verified"], signup_time, 7
)
trial_7d = within_days(
    journey["trial_started"], signup_time, 7
)
paid_30d = within_days(
    journey["invoice_paid"], signup_time, 30
)

# Eligibility là sự kiện đánh giá riêng, với property boolean.
eligibility_events = canonical.loc[
    canonical["event_name"] == "trial_eligibility_evaluated",
    ["account_id", "event_time", "properties"]
].merge(
    journey[["account_created"]].reset_index(),
    on="account_id", how="left"
)
eligibility_events["eligible"] = eligibility_events[
    "properties"
].map(lambda p: p.get("eligible") is True)
eligibility_in_window = within_days(
    eligibility_events["event_time"],
    eligibility_events["account_created"], 7
)
eligible_ids = set(
    eligibility_events.loc[
        eligibility_events["eligible"] & eligibility_in_window,
        "account_id"
    ]
)
journey["verified_7d"] = verified_7d
journey["eligible_7d"] = (
    journey.index.isin(eligible_ids)
    & verified_7d
)
journey["trial_7d"] = trial_7d & journey["eligible_7d"]

# Activation: lọc từng project_created SAU trial,
# không dùng first project từ toàn lịch sử account.
trial_start_times = journey[["trial_started"]].reset_index()
project_events = (
    canonical.loc[
        canonical["event_name"] == "project_created",
        ["account_id", "event_time"]
    ].merge(trial_start_times, on="account_id", how="left")
)
is_active_event = within_days(
    project_events["event_time"],
    project_events["trial_started"], 7
)
activated_ids = set(
    project_events.loc[is_active_event, "account_id"]
)
journey["activated_7d_after_trial"] = (
    journey.index.isin(activated_ids)
    & journey["trial_7d"]
)

journey["paid_30d"] = paid_30d
journey["paid_after_trial_30d"] = (
    journey["paid_30d"]
    & journey["trial_7d"]
    & (journey["invoice_paid"] >= journey["trial_started"])
)
journey["paid_direct_30d"] = (
    journey["paid_30d"]
    & ~journey["paid_after_trial_30d"]
)

assert len(journey) == 1000
assert int(journey["verified_7d"].sum()) == 950
assert int(journey["eligible_7d"].sum()) == 820
assert int(journey["trial_7d"].sum()) == 700
assert int(journey["activated_7d_after_trial"].sum()) == 450
assert int(journey["paid_after_trial_30d"].sum()) == 150
assert int(journey["paid_direct_30d"].sum()) == 30
assert int(journey["paid_30d"].sum()) == 180
~~~

**Giới hạn và điều kiện của ví dụ:** `first_times` dùng thời điểm **đầu tiên** của mỗi event ở mỗi account, phù hợp với fixture có một trial và một invoice paid/account. Trong sản xuất, account có thể có nhiều trial, hóa đơn hoặc key action; cần tính **first qualifying event sau mốc tham chiếu**, xử lý replay, hoàn tiền, hóa đơn không đủ điều kiện và thay đổi trạng thái. Đặc biệt, một account có invoice trả phí **sau** trial nhưng có invoice trả phí trước đó phải được phân loại theo **first-paid thật**, không dùng invoice bất kỳ làm “đầu tiên”.

### 18.3. Tổng hợp tỉ lệ và bảo vệ denominator

~~~python
n_signup = len(journey)
n_verified = int(journey["verified_7d"].sum())
n_eligible = int(journey["eligible_7d"].sum())
n_trial = int(journey["trial_7d"].sum())
n_activated = int(
    journey["activated_7d_after_trial"].sum()
)
n_paid_trial = int(
    journey["paid_after_trial_30d"].sum()
)
n_paid_direct = int(
    journey["paid_direct_30d"].sum()
)
n_paid = int(journey["paid_30d"].sum())

def safe_rate(numerator, denominator):
    return (
        numerator / denominator
        if denominator > 0 else float("nan")
    )

metrics = {
    "email_verified_over_signup": safe_rate(n_verified, n_signup),
    "trial_eligible_over_signup": safe_rate(n_eligible, n_signup),
    "trial_uptake_over_eligible": safe_rate(n_trial, n_eligible),
    "trial_over_signup": safe_rate(n_trial, n_signup),
    "activation_over_trial": safe_rate(n_activated, n_trial),
    "paid_after_trial_over_trial": safe_rate(n_paid_trial, n_trial),
    "paid_direct_over_nontrial": safe_rate(
        n_paid_direct, n_signup - n_trial
    ),
    "signup_to_first_paid_30d": safe_rate(n_paid, n_signup),
}

assert n_paid_trial + n_paid_direct == n_paid == 180
assert n_trial <= n_eligible <= n_verified <= n_signup
assert n_activated <= n_trial
assert np.isclose(metrics["trial_uptake_over_eligible"], 700 / 820)
assert np.isclose(metrics["activation_over_trial"], 450 / 700)
assert np.isclose(metrics["signup_to_first_paid_30d"], 0.18)

print(pd.Series(metrics).map(lambda v: f"{v:.2%}"))
~~~

Đây là ví dụ về cách chuyển **event log thành bảng một dòng/account** rồi mới tính tỷ lệ. Nếu trực tiếp JOIN event đăng ký, dự án và hóa đơn mà không dedup, một account có 3 dự án × 2 hóa đơn có thể tạo **6 dòng** và làm funnel tăng giả.

## 19. SQL minh họa: giữ một event logic và một ngày signup/account

Đối với hệ quản trị SQL, thứ tự tư duy tương tự: dedup trước, xác định account mới, sau đó tính cohort. Ví dụ SQL chuẩn gần PostgreSQL, cần điều chỉnh theo dialect và kiểu timestamp của kho dữ liệu:

~~~sql
-- PSEUDOCODE: chỉ giữ event production đã qua schema QA.
WITH events_ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY e.event_id
            ORDER BY e.received_at ASC
        ) AS dedup_rank
    FROM raw_product_events e
    WHERE e.environment = 'prod'
),
canonical AS (
    SELECT *
    FROM events_ranked
    WHERE dedup_rank = 1
),
first_signup AS (
    SELECT
        account_id,
        MIN(event_time) AS signup_at
    FROM canonical
    WHERE event_name = 'account_created'
      AND account_id IS NOT NULL
    GROUP BY account_id
),
oct_signup_cohort AS (
    SELECT account_id, signup_at
    FROM first_signup
    WHERE signup_at >= TIMESTAMP '2026-10-01 00:00:00'
      AND signup_at <  TIMESTAMP '2026-10-08 00:00:00'
)
SELECT
    CAST(signup_at AS DATE) AS signup_date,
    COUNT(*) AS accounts_created
FROM oct_signup_cohort
GROUP BY CAST(signup_at AS DATE)
ORDER BY signup_date;
~~~

Đây chỉ là **khung cohort**; muốn tính đầy đủ trial, activation và first-paid phải JOIN theo `account_id` với **đúng điều kiện thời gian và thứ tự event**, xét `trial_id`/`invoice_id` và chọn event đủ điều kiện. **Không thay** bằng một JOIN ba bảng event thô rồi `COUNT(*)`, vì one-to-many sẽ nhân bản.

Một hệ thống thật còn cần bảng **snapshot eligibility**, phân biệt các event schema version và xác nhận giao dịch đủ điều kiện (ví dụ hóa đơn 0 đồng, dùng coupon, test mode hay hủy/hoàn tiền) theo **metric contract**.

## 20. Dashboard funnel: chỉ số chính, ngữ cảnh và guardrail

Một dashboard có thể chia làm **ba tầng**:

### 20.1. Tầng kết quả kinh doanh

- **1.000** tài khoản mới trong cohort.
- **180** tài khoản first-paid trong 30 ngày.
- **18,00%** signup-to-first-paid 30 ngày.
- Phân tách **150** sau trial và **30** mua trực tiếp.

Đây là kết quả bao quát của cohort cấp tài khoản. Nếu business hỏi “conversion của khách đăng ký mới”, không được chỉ đưa con số 21,43% của nhóm trial.

### 20.2. Tầng cơ chế funnel

- Email verify: **950/1.000 = 95%**.
- Trial eligible: **820/1.000 = 82%**.
- Trial uptake trên eligible: **700/820 = 85,37%**.
- Activation trong 7 ngày của trial: **450/700 = 64,29%**.
- First paid sau trial: **150/700 = 21,43%**.
- First paid trực tiếp trong nhóm non-trial: **30/300 = 10%**.

Mỗi ô nên có **tên metric, tử số, mẫu số, cửa sổ và đơn vị**; có thể có bảng tỷ lệ, biểu đồ funnel dạng nhánh và đồ thị thời gian.

### 20.3. Tầng chất lượng và trải nghiệm

- **Tỷ lệ error** của form đăng ký, cấp trial và thanh toán trên **số attempt phù hợp**.
- **Latency** từ nhấn CTA đến backend xác nhận, từ `event_time` tới `received_at`.
- **Missing ID**, invalid schema, duplicate logical event, unmatched billing record.
- Tỷ lệ thiếu **mẫu số eligible**, phân phối `trial_id` lặp.
- **Hoàn tiền/churn** sau first paid, để không tối ưu conversion bằng cách thu tiền rồi gây phản ứng xấu.

**Không đưa mọi tỷ lệ lên một biểu đồ đường** nếu các mẫu số và đơn vị khác nhau. Ví dụ payment failure rate theo **payment attempts** và first paid theo **accounts** có thể cùng tăng mà không mâu thuẫn.

## 21. Đọc drop-off mà không nhầm thành nguyên nhân

Trong cohort:

- Có **820** tài khoản đủ điều kiện trial nhưng **700** bắt đầu, tức **120 eligible accounts không bắt đầu trial trong 7 ngày**.
- Có **700** trial starters nhưng **450** activated, tức **250 trial accounts không đạt activation trong 7 ngày**.
- Có **700** trial starters nhưng **150** first-paid trong 30 ngày đăng ký, tức **550 trial starters chưa first-paid theo cửa sổ KPI**.

**Những nhóm chưa hoàn thành không nhất thiết bị “rơi vì lỗi”**:

- Người dùng có thể không cần trial, không có thời gian, chưa thấy giá trị, hoặc gặp lỗi kỹ thuật.
- Một số account sẽ mua sau 30 ngày.
- Có thể có tài khoản mua ngay mà không dùng trial.
- Người dùng activated vẫn có thể chưa mua vì lý do giá, quy trình mua hoặc chỉ muốn đánh giá.

Một hướng điều tra hợp lý là **phân nhóm theo nguồn khách, thiết bị, gói, mức sử dụng, và error events**; sau đó dùng **kiểm định hoặc thí nghiệm có đối chứng** nếu muốn xác nhận thay đổi sản phẩm làm tăng conversion.

### 21.1. Vì sao không vội tối ưu bước có số rơi lớn nhất?

**250 tài khoản chưa activated** không tự có nghĩa “activation là nguyên nhân làm mất 250 khách trả tiền”. Drop-off giữa hai mốc cho biết **nơi có thể điều tra**, không phải tác động kỳ vọng nếu sửa UI. Để ưu tiên cần xét:

1. Giá trị kinh doanh của việc cải thiện từng bước.
2. Tỷ lệ lỗi có thể khắc phục.
3. Các ràng buộc eligibility và hành vi tự chọn.
4. Chi phí, rủi ro guardrail và năng lực triển khai.
5. Kết quả A/B hoặc thiết kế nhân quả sau khi can thiệp.

## 22. Đo acquisition và attribution mà không phá funnel

Nguồn khách thường có:

- `utm_source`, `utm_medium`, `utm_campaign`.
- Landing page, thiết bị, kênh bán, thị trường.
- Nguồn **first touch**, **last non-direct touch**, hoặc nguồn được quy định trong hợp đồng attribution.

Những trường này cần được ghi theo **quy tắc nhất quán tại thời điểm liên quan**. Nếu một người đến từ quảng cáo ngày 01/10, quay lại từ email ngày 03/10 rồi đăng ký, các phương pháp attribution có thể gán nguồn khác nhau.

**Một funnel không nên đổi cách attribution giữa các bước** mà không nói rõ. Nếu phân khúc người đăng ký theo **signup source**, nên dùng thuộc tính source đã được chốt ở thời điểm account creation để theo dõi các kết quả sau đó, không lấy nguồn của lần thanh toán để gắn ngược cho signup.

### 22.1. Đừng so kênh quan sát như hiệu ứng nhân quả

Nếu kênh A có signup-to-paid cao hơn kênh B, hai kênh có thể thu hút **nhóm khách khác nhau** về nhu cầu, giá, thị trường và quy mô tổ chức. Khác biệt ở tỷ lệ **không chứng minh** chuyển ngân sách từ B sang A sẽ tăng số người trả tiền tương ứng. Muốn đánh giá incrementality cần thiết kế phù hợp.

## 23. Experiment exposure và phân tích A/B trên hành trình

Nếu sản phẩm A/B thử nút bắt đầu trial hoặc onboarding mới, tracking plan cần phân biệt:

- `experiment_assigned`: người/tài khoản được phân bổ A hay B theo **đơn vị randomization**.
- `experiment_exposed`: thực sự thấy biến thể khi điều kiện hiển thị xảy ra.
- Các event kết quả **backend** như `trial_started`, `project_created`, `invoice_paid`.

Khi mục tiêu là **tác động của phân bổ**, KPI chính nên theo **intention-to-treat (ITT)**: account được phân bổ được giữ trong nhóm gốc nếu đủ điều kiện theo kế hoạch, không lọc chỉ người đã nhấn CTA sau khi thấy kết quả.

### 23.1. Các câu hỏi cần khóa trước khi randomize

1. Randomize theo **user hay account**? Nếu nhiều thành viên trong một account ảnh hưởng lẫn nhau, gán theo account có thể phù hợp hơn.
2. Mẫu số gồm tất cả account được gán hay chỉ account **đủ trial** theo định nghĩa trước can thiệp?
3. Window 7 ngày/30 ngày bắt đầu từ **khi gán** hay từ **khi đăng ký**?
4. Có nguy cơ một account bị gán nhiều biến thể do đổi thiết bị?
5. Có cần kiểm tra **sample ratio mismatch (SRM)** và cross-variant contamination?
6. Guardrail như lỗi thanh toán, hoàn tiền, latency sẽ được xét thế nào?

**Không thay event thành công từ backend bằng event click** trong phân tích chỉ vì click có số lượng lớn hoặc xuất hiện sớm hơn.

## 24. Privacy, security và data governance của product analytics

Tracking không phải thu thập càng nhiều càng tốt. Một kế hoạch an toàn phải theo nguyên tắc **thu thập tối thiểu đúng mục đích**:

- Dùng **ID định danh giả** phù hợp mục đích, không đưa email, tên người dùng hoặc số điện thoại thô vào analytics log nếu không cần.
- Không thu **mật khẩu, access token, nội dung tin nhắn/dự án, thông tin thẻ, CVV, địa chỉ thanh toán đầy đủ** vào event tracking.
- Thuộc tính `failure_category` dùng **mã nguyên nhân phân loại**, không truyền nguyên văn lỗi chứa dữ liệu cá nhân.
- Xác định **consent**, nơi được phép đo, mục đích sử dụng, quyền truy cập và chính sách retention/xóa theo yêu cầu pháp lý áp dụng.
- Tách **prod/staging/test**, tránh dữ liệu sandbox xuất hiện trong dashboard kinh doanh.
- Áp dụng **data access control**, bảo vệ khóa đối soát account/billing, kiểm toán việc dùng dữ liệu.
- Chỉ cho phép nối anonymous-to-known theo **chính sách quyền riêng tư đã công bố và thực thi**.

### 24.1. Báo cáo nhóm nhỏ

Nếu phân tích funnel theo **tổ chức, chiến dịch hoặc khu vực** có nhóm quá ít tài khoản, việc công bố số chính xác có thể làm lộ hành vi mua. Cần tuân thủ ngưỡng công bố/ẩn nhóm, kiểm soát truy cập và cả nguy cơ suy ngược từ **tổng chung trừ nhóm lớn**. Không có một ngưỡng cố định áp dụng cho mọi tổ chức; phải theo **chính sách bảo vệ dữ liệu** thực tế.

## 25. Vận hành schema qua vòng đời sản phẩm

Sau khi tracking được phát hành, sản phẩm liên tục thay đổi: onboarding mới, gói trial rút ngắn, người mua trực tiếp không cần email verified, nhiều subscription/account, hoặc billing provider mới. Vì vậy event contract cần được duy trì:

1. **Đề xuất thay đổi:** sản phẩm và analytics mô tả câu hỏi, event và metric chịu ảnh hưởng.
2. **Schema review:** kiểm tra tên, trigger, field type, enum, source canonical, quyền riêng tư.
3. **Tương thích ngược:** không xóa property đang dùng mà không có migration, version và thời gian chuyển tiếp.
4. **Test tự động:** tính hợp lệ schema, uniqueness, liên kết ID, metric invariant, cảnh báo lỗi.
5. **Release canary:** theo dõi freshness, event volume, backend reconciliation trước khi bật toàn bộ.
6. **Data contract monitoring:** phát hiện sự kiện rơi, field null tăng, thay đổi kiểu hoặc enum chưa khai báo.
7. **Dashboard QA:** đối soát tài khoản/trial/hóa đơn với nguồn hệ thống, giữ phiên bản metric.
8. **Tài liệu hóa:** owner, thời điểm thay đổi, cách so sánh dữ liệu cũ mới và caveat trong báo cáo.

### 25.1. Metrics phải có version khi định nghĩa thay đổi

Giả sử trước đây activation là “tạo dự án”, sau đó nhóm sản phẩm đổi thành “tạo dự án **và** mời thành viên”. Hai cách đo có thể dùng cùng event log nhưng **khác metric contract**. Không thay dashboard từ tuần cũ sang tuần mới và gọi sự giảm tăng là thay đổi hành vi nếu định nghĩa đã thay.

Có thể duy trì `activation_v1`, `activation_v2`, ghi rõ **ngày áp dụng** và phương pháp backfill/cầu nối, thay vì tái diễn giải lịch sử không có thông báo.

## 26. Những sai lầm thường gặp

1. **Đếm nhấp “Dùng thử” làm trial start.** Trial chỉ thành công khi entitlement backend xác nhận.
2. **Đếm trang thanh toán thành công làm trả phí.** Cần nguồn billing và trạng thái invoice phù hợp.
3. **Dùng số session làm mẫu số của account-paid conversion.** Session và account khác grain.
4. **Dùng số invoice đã trả làm số tài khoản trả phí lần đầu.** Một account có thể có nhiều invoice/gia hạn.
5. **Không dedup webhook retry**, khiến một invoice thành nhiều giao dịch trên dashboard.
6. **Chỉ chọn event đầu tiên toàn lịch sử cho activation**, bỏ lỡ event hợp lệ **sau trial**.
7. **Bỏ qua nhánh mua trực tiếp**, làm funnel tuyến tính không đại diện toàn bộ doanh thu.
8. **Cộng phần trăm khác mẫu số**, ví dụ 150/700 cộng 30/1.000.
9. **Lấy 30/300 và 150/700 làm hiệu ứng nhân quả của trial** dù nhóm trial là tự chọn.
10. **Không khóa cửa sổ thời gian**, làm cohort mới luôn có conversion thấp giả.
11. **Lấy `received_at` làm ngày nghiệp vụ** khi event đến muộn.
12. **Lấy ngày thanh toán làm ngày cohort signup**, trộn activity report với conversion cohort.
13. **Đổi mô hình identity sau login** nhưng không kiểm soát account nhiều thành viên.
14. **Đếm event staging/test trong prod**, làm tăng đăng ký và giao dịch giả.
15. **Bỏ qua `invoice_refunded`/churn** khi đánh giá chất lượng khách trả tiền.
16. **Đổi ngữ nghĩa của `trial_started` âm thầm** mà không có schema version.
17. **Ghi PII hoặc token vào payload analytics**, tạo rủi ro bảo mật và tuân thủ.
18. **Không kiểm thử error/retry/boundary cases**, chỉ kiểm thử một happy path.
19. **Chọn metric vì dễ instrument** thay vì vì phù hợp câu hỏi kinh doanh.
20. **Thấy chặng drop-off lớn rồi tuyên bố đã biết nguyên nhân**, không điều tra hành vi hoặc làm thử nghiệm kiểm chứng.

## 27. Bài tập vận dụng

**Bài 1–15** dùng đúng **cohort 1.000 tài khoản ngày 01–07/10/2026**, trừ khi đề nêu ví dụ riêng. **Bài 16–20** là tình huống kỹ thuật hoặc diễn giải độc lập. Tự giải trước khi xem phần đáp án.

1. Giải thích vì sao funnel từ signup tới first paid nên dùng **account_id** chứ không dùng session hoặc payment_attempt làm grain.
2. Phân biệt `signup_submitted` với `account_created`; event nào dùng làm **mẫu số cohort đăng ký**?
3. Đặt event canonical cho **trial được cấp**, **dự án lưu thành công**, **hóa đơn thanh toán xác nhận**. Vì sao các nút click không tương đương?
4. Tính tỷ lệ xác minh trong 7 ngày trên toàn cohort.
5. Tính tỷ lệ tài khoản đủ điều kiện trial trên toàn cohort và trial uptake trên nhóm đủ điều kiện.
6. Tính trial start trên toàn cohort và activation trong 7 ngày trên trial starters; giải thích vì sao hai tỷ lệ có mẫu số khác.
7. Tính first-paid sau trial / trial starters, first-paid trực tiếp / non-trial và first-paid tổng / signup.
8. Vì sao **150/700 + 30/1.000** không phải tỷ lệ trả phí toàn cohort? Hãy đưa về cùng mẫu số.
9. Một account có `project_created` **trước trial**, rồi một event `project_created` khác **một ngày sau trial**. Account có activated không?
10. Một account bắt đầu trial ngày thứ 9 sau signup và trả phí ngày 20. Trong KPI bài, nó có tính trial start within 7 days và first paid within 30 days không?
11. Tài khoản đăng ký hôm qua chưa trả tiền có được xem là **không trả tiền trong 30 ngày** không? Giải thích cách chọn cohort trưởng thành.
12. Một hóa đơn phát `invoice_paid` 3 lần do webhook retry, `event_id` giống nhau. Raw event count và canonical paid invoice count là bao nhiêu?
13. Một account có 3 thành viên, 2 người tạo dự án, 1 hóa đơn được trả. Nếu đo theo account, activated và first-paid được đếm bao nhiêu?
14. Một người gửi form 3 lần, tạo thành công 1 account. Vì sao số `signup_submitted=3` không đồng nghĩa số account registered=3?
15. Nếu 1.200 `signup_submitted` từ 1.100 visitors và 1.000 account created, có thể tuyên bố ngay visitor-to-account conversion là **1.000/1.100** không? Thiếu điều kiện gì?
16. **Tình huống riêng:** một `invoice_paid` có `event_time` trước midnight nhưng `received_at` sau midnight hai giờ. Khi tính chuyển đổi theo ngày, ưu tiên mốc nào, và giám sát delay ra sao?
17. **Tình huống riêng:** lần thanh toán thất bại rồi retry thành công với cùng một invoice. Nêu số payment attempts, invoice paid và first-paid account cần đếm.
18. Nêu bốn test case bắt buộc để nghiệm thu tracking trước release và nguồn đối soát của mỗi trường hợp.
19. Phân biệt **chỉ số signup cohort first-paid 30 ngày** với **số hóa đơn được trả trong ngày**. Tại sao không so hai số như cùng mẫu số và cùng trục thời gian?
20. Viết một báo cáo ngắn cho quản lý gồm **số account, tỷ lệ trial uptake, activation, first-paid, nhánh direct, giới hạn và đề xuất điều tra tiếp theo**.

### Tự đối chiếu

1. **Tài khoản** là đơn vị được cấp trial/trả phí trong bài; một account có nhiều session, thành viên, payment attempts hoặc hóa đơn. Đếm các event đó như account tạo **nhân bản**.
2. `signup_submitted` là **ý định/lần gửi form**, có thể thất bại hoặc retry; `account_created` từ backend sau commit thành công xác định **1.000 account trong cohort**.
3. **`trial_started`**, **`project_created`**, **`invoice_paid`** từ hệ thống có thẩm quyền. Click chỉ biểu thị tương tác, có thể thất bại trước business state transition.
4. \(950/1000=\mathbf{95,00\%}\).
5. Đủ trial \(820/1000=\mathbf{82,00\%}\). Uptake \(700/820\approx\mathbf{85,37\%}\); không được thay mẫu số bằng 1.000 mà giữ tên KPI uptake-on-eligible.
6. Trial on signup \(700/1000=\mathbf{70,00\%}\). Activation on trial \(450/700\approx\mathbf{64,29\%}\); hai metric có quần thể khác nhau.
7. First-paid sau trial \(150/700\approx\mathbf{21,43\%}\); direct-paid trong 300 non-trial \(30/300=\mathbf{10,00\%}\); toàn cohort \((150+30)/1000=\mathbf{18,00\%}\).
8. Hai phân số có mẫu số khác nhau; dùng \(150/1000+30/1000=\mathbf{15\%+3\%=18\%}\) vì hai nhánh đã được định nghĩa loại trừ nhau.
9. **Có**, nhờ event **sau trial** trong 7 ngày; không chỉ dùng `MIN(project_created)` trên toàn lịch sử.
10. **Không** cho trial start 7 ngày; **có** cho first-paid trong 30 ngày từ signup nếu invoice đầu tiên đúng điều kiện. Khi phân loại đường đi theo chính sách KPI, phải ghi rõ cách xử lý trial đến muộn; quy tắc demo gắn trial path với trial **đúng cửa sổ 7 ngày**.
11. **Không**. Chưa đủ 30 ngày để kết luận; cần cohort đủ thời gian quan sát và cộng độ trễ nạp dữ liệu.
12. Raw có **3** bản nhận, canonical event có **1**, invoice paid đếm **1** nếu `invoice_id` giống nhau và sự kiện hợp lệ.
13. **1 activated account**, **1 first-paid account**; vẫn có thể có **2 thành viên** thực hiện project event.
14. Gửi form có **3 attempt**, nhưng chỉ có **1 account được commit**; không dùng attempts như số tài khoản mới.
15. **Chưa**. Cần quy tắc nối anonymous visitor tới account, cửa sổ quan sát, xử lý multi-device/multi-account, consent và mức bao phủ tracking trước khi gọi đó là tỷ lệ chuyển đổi visitor-to-account.
16. Sử dụng **`event_time` canonical** để gán ngày nghiệp vụ nếu timestamp đáng tin; dùng `received_at` đo độ trễ, kiểm tra late arrivals và backfill. Đồng thời phải thống nhất múi giờ/kỳ chốt.
17. **2 attempts** (một thất bại, một thành công), **1 invoice paid**; nếu đây là invoice trả phí đầu tiên hợp lệ của account thì **1 first-paid account**.
18. Ví dụ: (i) đăng ký success/error đối soát **auth backend**; (ii) cấp/từ chối trial đối soát **entitlement**; (iii) tạo dự án success/error đối soát **product database**; (iv) thanh toán retry/success/refund đối soát **billing**. Có thể bổ sung cross-device, late arrival và test environment.
19. Cohort metric nhóm theo **ngày signup**, đếm account trả phí **trong 30 ngày từ signup**; transaction activity nhóm theo **ngày invoice_paid**, đếm invoice và tiền theo ngày. Chúng khác grain, quần thể và thời gian.
20. Ví dụ: “Trong cohort giả định **1.000 tài khoản đăng ký 01–07/10/2026**, có **820 tài khoản đủ trial**, **700 bắt đầu trial trong 7 ngày** (uptake **85,37%** trên đủ điều kiện), **450 đạt activation trong 7 ngày sau trial** (**64,29%** trên trial starters). **150 trial accounts** và **30 non-trial accounts** trả phí lần đầu trong 30 ngày sau đăng ký, tổng **180/1.000 = 18,00%**. Đây là các tỷ lệ mô tả đã chốt theo cửa sổ, không chứng minh trial gây tăng paid conversion. Cần đối soát eligibility, tracking backend/billing, lỗi checkout, missingness và phân tích nhóm đủ điều kiện trước khi thiết kế thử nghiệm cải tiến.”

## Ghi nhớ

**Một kế hoạch đo lường hành trình sản phẩm không bắt đầu bằng “track mọi click”, mà bắt đầu bằng câu hỏi kinh doanh và hợp đồng cho từng bước thành công.** Chốt **grain tài khoản**, cohort đăng ký, cửa sổ **7 ngày/30 ngày**, nhánh **dùng thử/mua trực tiếp**, và sự kiện canonical do **auth, entitlement, product backend, billing** xác nhận. Phân biệt **event với metric**, **ý định với trạng thái thành công**, **tử số/mẫu số khác nhau**, **event_time với received_at**, **hóa đơn với tài khoản**, và **raw retries với business event duy nhất**. Tracking đáng tin cần **schema, owner, idempotency, identity/consent, kiểm thử, đối soát và giám sát chất lượng**. Chỉ sau những bước đó, funnel mới có thể hỗ trợ chẩn đoán điểm rơi và thiết kế thí nghiệm để đưa ra khuyến nghị có căn cứ.
