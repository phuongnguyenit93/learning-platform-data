# Đặt tên sự kiện và quy định thuộc tính bắt buộc cho từng phiên bản

Một nhóm phân tích sản phẩm muốn trả lời: **“Bao nhiêu khách bắt đầu đặt thuê thiết bị rồi nhận được xác nhận đơn trong bảy ngày?”** Trong hệ thống sự kiện, cùng một hành động bắt đầu checkout lại có bốn tên: `checkout`, `start_order`, `booking_button_clicked` và `rental_checkout_started`. Có bản ghi mang `checkout_id`, có bản chỉ mang `user_id`; có bản `amount` nhưng không ghi đơn vị tiền. Sang phiên bản ứng dụng mới, trường `confirmed_total_vnd` bị thay bằng `confirmed_amount_minor` mà không đánh dấu phiên bản schema. Dashboard giảm đột ngột nhưng đội sản phẩm không biết do hành vi khách thay đổi hay do **hợp đồng tracking bị phá vỡ**.

Để phân tích đáng tin, mỗi sự kiện phải kể **một sự thật nghiệp vụ được định nghĩa rõ**. Tên sự kiện phải nhất quán; thuộc tính phải có **kiểu dữ liệu, ý nghĩa, đơn vị, phạm vi giá trị và điều kiện bắt buộc**; mọi thay đổi có nguy cơ phá tương thích phải được quản lý theo **phiên bản**. Một log có thể “gửi thành công” mà vẫn **không sử dụng được** cho phân tích vì thiếu khóa nối, thay đổi nghĩa hoặc không thể nhận biết bản schema.

Bài **“Đặt tên sự kiện và quy định thuộc tính bắt buộc cho từng phiên bản”** thuộc chương **Theo dõi sự kiện sản phẩm** trong học phần **DATA_ANALYTICS**. Phạm vi học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Ở đây, nhiệm vụ cụ thể là xây **event taxonomy, event contract và versioning policy** cho dữ liệu đủ chuẩn để phân tích sau này.

Bài dùng tình huống **giả định** về nền tảng cho thuê thiết bị, các payload JSON, mã Python/pandas và một bộ **11 lượt nhận log mô phỏng**. **Không có tên trường, sự kiện, số đếm, quy tắc triển khai hay dữ liệu nội bộ thực tế của Rental App được khẳng định trong bài.** Các quy định đặt tên và versioning là **đề xuất học tập**, phải được phê duyệt theo kiến trúc và chính sách dữ liệu của tổ chức nếu dùng thực tế.

**Thông điệp chính:** `event_name` nói **chuyện gì đã xảy ra**; `schema_version` nói **hợp đồng dữ liệu nào đang áp dụng**; `required properties` bảo đảm **những khóa cần để hiểu và phân tích sự kiện có mặt và hợp lệ**. Ba phần này phải được quản lý cùng nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **event**, **event name**, **event properties**, **common envelope**, **context**, **identity** và **schema version**.
2. Đặt tên sự kiện theo một ngữ pháp nhất quán như `<domain>_<object>_<past_tense_action>`, ưu tiên **sự thật nghiệp vụ** thay vì tên nút giao diện.
3. Viết định nghĩa **thời điểm phát sự kiện**, **nguồn sự thật**, **đơn vị quan sát** và điều kiện không được phát cho từng event.
4. Lập **event registry** có owner, mô tả, trigger, danh sách property, type, required, enum, đơn vị và ví dụ.
5. Phân biệt **bắt buộc toàn cục** với **bắt buộc riêng theo event và schema_version**.
6. Xác định sự khác nhau giữa **missing**, `null`, chuỗi rỗng, giá trị `0` và giá trị không hợp lệ.
7. Thiết kế **khóa định danh, timestamp, idempotency** và cách nối sự kiện client–server mà không tự đếm trùng.
8. Đề xuất quy tắc thay đổi schema **tương thích/ngắt tương thích**, ví dụ `1.0.0 → 1.1.0 → 2.0.0`.
9. Mô tả giai đoạn **dual-read, transform canonical, deprecation và giám sát adoption** khi có nhiều phiên bản song song.
10. Nhận biết rủi ro **PII, dữ liệu thanh toán nhạy cảm, cardinality, consent, nguồn timestamp và tracking drift**.
11. Kiểm JSON mẫu bằng **JSON Schema** và phân tích một bộ log nhỏ với pandas để kiểm **đủ trường, không trùng và chỉ số funnel**.
12. Viết một bản **đề nghị thay đổi event contract** và checklist nghiệm thu trước khi đưa sự kiện vào dashboard/kiểm định.

## 2. Tách sáu lớp thông tin của một event

Một thông điệp sự kiện hoàn chỉnh gồm các lớp khác nhau:

| Lớp | Ví dụ | Trả lời |
|---|---|---|
| **Event name** | `rental_checkout_started` | *Hành động nghiệp vụ nào xảy ra?* |
| **Schema version** | `1.0.0` | *Cấu trúc/ý nghĩa thuộc tính tuân theo hợp đồng nào?* |
| **Envelope** | `event_id`, `occurred_at`, `source` | *Sự kiện này được xác định, định thời, ghi nhận thế nào?* |
| **Identity** | `anonymous_id`, `user_id` | *Đơn vị khách/phiên liên quan là ai theo mã định danh được phép?* |
| **Context** | `session_id`, `platform` | *Hành động xảy ra trong ngữ cảnh nào?* |
| **Event-specific properties** | `checkout_id`, `listing_id`, `quoted_total_vnd` | *Chi tiết nào bắt buộc để hiểu đúng hành động?* |

Một `event_name` **không thay thế** được thuộc tính `checkout_id`; một `schema_version` **không tự sửa** được event sai thời điểm; một `user_id` **không đủ** để biết lần checkout nào đã được xác nhận khi người dùng có thể thử nhiều lần.

### 2.1. Mẫu payload JSON

~~~json
{
  "event_id": "00000000-0000-4000-8000-000000000001",
  "event_name": "rental_checkout_started",
  "schema_version": "1.0.0",
  "occurred_at": "2026-11-03T09:00:00Z",
  "received_at": "2026-11-03T09:00:02Z",
  "source": "client",
  "environment": "production",
  "identity": {
    "user_id": "user_001"
  },
  "context": {
    "platform": "web",
    "session_id": "session_001"
  },
  "properties": {
    "checkout_id": "checkout_001",
    "listing_id": "listing_07",
    "quoted_total_vnd": 150000
  }
}
~~~

Tất cả giá trị nhận diện ở đây là **mã tổng hợp giả định**, không phải thông tin cá nhân của khách. Trong thực tế, chỉ phát các ID được cấp phép theo chính sách dữ liệu; không phát họ tên, email, số điện thoại, mã thẻ, token thanh toán hoặc địa chỉ chi tiết chỉ vì “tiện cho phân tích”.

**Một message là một event occurrence.** Khi gửi lại cùng event vì lỗi mạng, phải giữ `event_id` ổn định để downstream khử trùng lặp. Không được cấp `event_id` mới mỗi lần retry rồi coi đó là một sự kiện nghiệp vụ mới.

### 2.2. Ba khái niệm dễ nhầm

- **Event schema version**: phiên bản hợp đồng của **tên sự kiện và tập thuộc tính**; ví dụ `rental_booking_confirmed@2.0.0`.
- **App version**: phiên bản ứng dụng gửi log; hai bản app khác nhau có thể **cùng** phát `schema_version=1.0.0`.
- **Event timestamp**: khi sự kiện thật sự xảy ra; không phải phiên bản hay ngày deploy.

**Không lấy `app_version` để suy đoán `schema_version`**. Ở cùng thời điểm có thể tồn tại web, Android, iOS hoặc nguồn server khác nhau; mỗi nguồn phải tự công bố contract nó phát.

## 3. Đặt tên sự kiện như một ngôn ngữ nghiệp vụ

### 3.1. Quy tắc tên được đề xuất

Một ngữ pháp học tập:

\[
\texttt{<domain>_<object>_<past\_tense\_action>}
\]

Ví dụ:

- `rental_search_submitted`
- `rental_listing_viewed`
- `rental_checkout_started`
- `rental_booking_confirmed`
- `rental_payment_attempt_failed`

Dùng **lowercase `snake_case`**, chữ cái ASCII và dấu gạch dưới để tránh lỗi giữa ngôn ngữ lập trình, SQL và các nền tảng tracking. Ví dụ `Booking Completed`, `bookingCompleted`, `complete-booking` chỉ nên tồn tại nếu hệ thống đã có quy ước khác và migration được quản trị; **không trộn nhiều kiểu trong cùng event taxonomy**.

Ngữ pháp này là **quy ước được chọn**, không phải định dạng duy nhất trên thế giới. Điều quan trọng là tính nhất quán, ý nghĩa nghiệp vụ rõ và khả năng quản trị.

### 3.2. Tên sự kiện phải nói về một sự thật đã xảy ra

| Tên không nên dùng | Vì sao gây khó | Tên đề xuất | Ý nghĩa cần chốt |
|---|---|---|---|
| `click` | Không biết click gì | `rental_checkout_started` | Quy trình checkout **đã thực sự khởi tạo** |
| `blue_button_clicked` | Phụ thuộc màu/vị trí UI | `rental_search_submitted` | Một yêu cầu tìm kiếm hợp lệ **đã gửi** |
| `user_did_something` | Không thể phân tích ổn định | `rental_listing_viewed` | Trang/chi tiết listing **được hiển thị** |
| `checkout_success` | “Success” có thể chỉ thanh toán hoặc xác nhận | `rental_booking_confirmed` | Backend **xác nhận đơn thành công** |
| `payment_error` | Không rõ có attempt không | `rental_payment_attempt_failed` | Một payment attempt có trạng thái lỗi cuối cùng |
| `rental_booking_confirmed_v2` | Đưa version vào tên gây phân mảnh | `rental_booking_confirmed` + `schema_version` | Một ý nghĩa nghiệp vụ, nhiều schema được công bố |
| `purchase` | “Purchase” không nói rõ thuê hay mua đứt | `rental_booking_confirmed` | Loại giao dịch theo nghiệp vụ thuê |

**Không biến mọi click thành conversion.** Khách nhấn nút “Đặt thuê” nhưng API từ chối thì `rental_checkout_started` phải tuân theo trigger đã chốt: chỉ phát khi **checkout state được tạo thành công**, không phải khi nút được nhấn, nếu đó là ý nghĩa tên đã đăng ký.

### 3.3. Tên event không nên nhồi property

Không tạo hàng chục event chỉ vì khác:

- `rental_checkout_started_ios`
- `rental_checkout_started_android`
- `rental_checkout_started_web`
- `rental_checkout_started_vip`
- `rental_checkout_started_hcm`

Những khác biệt ấy thuộc về **`context.platform`, segment đã kiểm soát, `region_code`** hoặc thuộc tính định danh khác nếu có cơ sở thu thập.

Ngược lại, **đừng gộp những sự thật nghiệp vụ khác nhau** thành một tên `rental_action` với một field `action_type` tùy ý. Nếu “bắt đầu checkout” và “đã xác nhận đơn” có nguồn sự thật, thời điểm, thuộc tính và nghĩa khác nhau, chúng cần **hai event khác nhau**.

### 3.4. Tên ổn định trước thay đổi giao diện

Nếu nút **“Tiếp tục”** đổi thành **“Xác nhận lựa chọn”**, nhưng vẫn tạo một checkout state theo quy tắc cũ, event `rental_checkout_started` **không cần đổi tên**.

Nếu thiết kế mới thay đổi **sự thật nghiệp vụ**, ví dụ chỉ mở một modal báo giá chưa tạo checkout, đó **không phải** `rental_checkout_started`. Có thể định nghĩa event riêng `rental_quote_viewed`, hoặc thay trigger theo một breaking-change plan có lý do rõ ràng.

**Tên event là một cam kết semantic, không phải bản sao của nhãn UI.**

## 4. Registry: mỗi event phải có một hồ sơ có owner

Một event registry/taxonomy tối thiểu cần lưu:

| Trường registry | Nội dung cần có |
|---|---|
| `event_name` | Tên chính tắc theo quy ước |
| `business_definition` | Một câu giải thích **sự thật nghiệp vụ** |
| `trigger` | Chính xác trạng thái/thao tác nào làm phát event |
| `do_not_emit_when` | Trường hợp **không** được phát event |
| `producer` | Service hoặc module phát, **owner chịu trách nhiệm** |
| `source_of_truth` | Client/server, trạng thái backend đáng tin nhất |
| `schema_version` | Phiên bản hợp đồng cụ thể |
| `required_properties` | Tên, type, ràng buộc, đơn vị, enum |
| `optional_properties` | Thuộc tính bổ trợ, default/missing semantics |
| `identifiers` | Khóa để dedupe, nối bước, nối đơn |
| `time_definition` | Event time, timezone, lúc chốt trạng thái |
| `privacy_classification` | Dữ liệu được phép/không được phép gửi |
| `consumer_dependencies` | Dashboard, metric, experiment, data model bị ảnh hưởng |
| `lifecycle` | Draft → approved → active → deprecated → retired |
| `owner_and_review_date` | Người quyết định và ngày xem lại |

### 4.1. Ví dụ định nghĩa trigger chính xác

**Event:** `rental_booking_confirmed`.

**Nghĩa:** một đơn thuê được backend chuyển sang trạng thái **confirmed** theo một quy tắc nghiệp vụ được thống nhất.

**Trigger:** phát **một logical event** khi transaction chuyển sang confirmed thành công và được lưu bền vững; hệ thống gửi lại thông điệp nếu cần, **giữ cùng event_id** cho cùng chuyển trạng thái.

**Không phát** khi:

- Người dùng chỉ mở trang xác nhận.
- Frontend hiển thị “Đang xử lý”.
- Payment attempt được chấp nhận nhưng booking vẫn pending.
- Một trang kết quả được reload sau khi đơn đã confirmed.
- Một retry gửi lại thông điệp cũ (retry không tạo logical event mới).

**Nguồn sự thật đề xuất:** server có thẩm quyền đối với trạng thái booking; không dựa vào client tự khai đã xác nhận. Đây là **thiết kế minh họa**, cần điều chỉnh nếu hệ thống thật có state machine khác.

### 4.2. Tên không đủ để giải thích “đã được xem”

**Event:** `rental_listing_viewed`.

Nếu chỉ ghi “khách xem listing”, cần quyết định:

- Trang chi tiết đã tải xong hay client mới gửi request?
- Có cần item nằm trong viewport đủ lâu không?
- Một lần mở lại trang tạo lần viewed mới hay không?
- Có log cho prefetch chạy nền không?
- Listing không còn tồn tại được ghi như thế nào?

Với bài này, định nghĩa giả định: **viewed khi trang chi tiết listing được render cho người dùng, không chỉ prefetch**. Một lần hiển thị có thể phát một event; mỗi `event_id` phải duy nhất. Nếu muốn đếm **unique listings viewed per user**, công thức phân tích dedupe theo `user_id + listing_id` và horizon, không sửa producer để biến mọi lần xem thành một event duy nhất toàn đời.

## 5. Common envelope: thuộc tính bắt buộc ở mọi event

Ta chọn định dạng JSON dạng **envelope + nested properties** để tách thông tin kỹ thuật khỏi dữ kiện riêng của sự kiện.

| Field | Type | Required? | Quy tắc |
|---|---|---|---|
| `event_id` | string UUID | **Có** | ID một logical occurrence; ổn định khi retry |
| `event_name` | string enum của registry | **Có** | Không tự động sinh từ tên page |
| `schema_version` | string | **Có** | Version hợp lệ cho `event_name`, ví dụ `1.0.0` |
| `occurred_at` | string timestamp ISO 8601 UTC | **Có** | Thời điểm sự kiện thực tế xảy ra, khác ingest time |
| `received_at` | string timestamp ISO 8601 UTC | **Có** | **Collector gắn** khi nhận, không tin client tự gắn |
| `source` | `client` hoặc `server` | **Có** | Nguồn phát event |
| `environment` | `production` hoặc `staging` | **Có** | Không trộn log test vào production |
| `identity` | object | **Có** | Chứa **ít nhất một ID hợp lệ** được cấp phép |
| `context` | object | **Có** | `platform` bắt buộc; `session_id` bắt buộc cho client |
| `properties` | object | **Có** | Validate theo **event_name + schema_version** |

**Chú ý:** “required” phải rõ **kiểu và tính hợp lệ**, không chỉ “có tên key”. Với `event_id`, `""` không phải UUID. Với `occurred_at`, chuỗi `"yesterday"` không phải timestamp hợp lệ. Với `properties.checkout_id`, chuỗi rỗng không được xem là khóa checkout hợp lệ.

### 5.1. Identity: điều kiện kết hợp chứ không ép một field luôn có

Với event client chưa đăng nhập, có thể chỉ có `anonymous_id`. Với event của người đã đăng nhập, có thể có `user_id` và/hoặc `anonymous_id` theo chính sách identity stitching.

Quy tắc bài học:

\[
\texttt{len(user\_id)>0 OR len(anonymous\_id)>0}.
\]

Trong JSON, hai field nằm trong object `identity`. Không bắt `user_id` luôn có vì sẽ **mất toàn bộ hành vi trước đăng nhập**. Không bắt cả hai ID có mặt vì nhiều nguồn không có đủ cả hai. Nếu có cả hai, cần quy tắc **link identity được phê duyệt**; không tự nối tài khoản bằng email hay fingerprint xâm phạm quyền riêng tư.

Nếu `identity.user_id` có key nhưng là `null`, nó **không thỏa** điều kiện “có user_id hợp lệ”. Một `anonymous_id` khác phải hợp lệ hoặc event sẽ bị từ chối.

### 5.2. Context theo nguồn

- `source=client`: yêu cầu `context.platform` thuộc `web|ios|android` và `context.session_id` **không rỗng**, để kiểm phiên truy cập.
- `source=server`: `context.platform=backend`; `session_id` có thể **không tồn tại** nếu backend không có khái niệm session đáng tin.
- `app_version`: thuộc tính tùy chọn có thể hữu ích cho tracking drift; **không thay `schema_version`**.
- `experiment_id`/`variant`: chỉ thêm nếu được phê duyệt, lấy từ **assignment service**, không suy từ UI rendering không chắc chắn.

Nếu hệ thống có nhiều nguồn khác hơn, cần mở rộng enum/validation trong phiên bản hợp lệ. Không tùy tiện gửi `platform="whatever"` để né hợp đồng.

### 5.3. Event time khác received time

\[
\mathrm{ingest\_lag}
=\mathrm{received\_at}-\mathrm{occurred\_at}.
\]

Đối với event client, điện thoại có thể offline, đồng hồ sai hoặc gửi trễ. Cần giám sát:

- Lag âm bất hợp lý.
- Lag lớn vượt ngưỡng kỳ vọng.
- Event time nằm tương lai so với server.
- Timezone thiếu hoặc timestamp không rõ offset.
- Đợt retry gây nhiều bản nhận cùng `event_id`.

**Không sửa thầm `occurred_at` thành `received_at`** rồi gọi cả hai là thời điểm hành vi. Nếu cần chuẩn hóa timestamp, phải mô tả `normalized_event_time`, cách xử lý và lưu raw để audit.

## 6. Thuộc tính bắt buộc riêng cho từng loại sự kiện

Đây là **hợp đồng giả định phiên bản `1.0.0`**. Mỗi event có một set required khác nhau; **không được ép tất cả event mang cùng `checkout_id`** khi sự kiện tìm kiếm chưa có checkout.

| Event và nguồn đề xuất | Trigger/ý nghĩa | Required trong `properties` | Optional đáng cân nhắc |
|---|---|---|---|
| `rental_search_submitted` – client | Khách gửi một yêu cầu tìm kiếm hợp lệ | `search_id`, `pickup_date`, `return_date`, `region_code` | `sort_order`, `filter_count` |
| `rental_listing_viewed` – client | Trang chi tiết listing đã render cho người dùng | `listing_id`, `entry_surface` | `search_id` nếu đến từ search |
| `rental_checkout_started` – client | Checkout state đã được tạo | `checkout_id`, `listing_id`, `quoted_total_vnd` | `coupon_applied` nếu biết tại lúc bắt đầu |
| `rental_booking_confirmed` – server | Booking chuyển sang trạng thái confirmed, một logical transition | `booking_id`, `checkout_id`, `listing_id`, `confirmed_total_vnd`, `confirmation_method` | `inventory_source` nếu được phép |
| `rental_payment_attempt_failed` – server | Một payment attempt được xác định là failed | `payment_attempt_id`, `checkout_id`, `failure_code` | `payment_provider_code` đã allowlist, không chứa dữ liệu nhạy cảm |

**Một event “bắt buộc” không có nghĩa mọi khách bắt buộc tạo event đó.** Ví dụ một khách có thể không tìm kiếm mà mở thẳng listing qua liên kết; `rental_listing_viewed` khi đó có `search_id` **vắng mặt hợp lệ**. Mọi field required là điều kiện **cho từng thông điệp đã được phát**, không phải điều kiện buộc mỗi user đi qua toàn phễu.

### 6.1. Data dictionary: kiểu, miền giá trị, đơn vị

| Property | Type | Ràng buộc và ý nghĩa |
|---|---|---|
| `search_id` | string non-empty | Một lần tìm kiếm hợp lệ; không phải search text nguyên văn |
| `pickup_date` | string ISO date | Ngày bắt đầu thuê theo timezone/quy tắc nghiệp vụ |
| `return_date` | string ISO date | Ngày kết thúc thuê; **phải sau `pickup_date`** nếu hợp đồng thuê yêu cầu |
| `region_code` | string enum | Mã khu vực được duyệt; không tự gửi địa chỉ chi tiết |
| `listing_id` | string non-empty | ID của listing; phù hợp phạm vi sản phẩm |
| `entry_surface` | enum | `search_results`, `recommendation` hoặc `deep_link` |
| `checkout_id` | string non-empty | Khóa ổn định **một lượt checkout**, dùng để nối start và confirm |
| `quoted_total_vnd` | integer ≥0 | Tổng báo giá theo **VND nguyên**, chỉ dùng cho hợp đồng VND |
| `booking_id` | string non-empty | Khóa booking chính tắc sau khi được tạo |
| `confirmed_total_vnd` | integer ≥0 | Tổng giá trị xác nhận theo **VND nguyên**, không tự đồng nhất với GMV hoặc margin |
| `confirmation_method` | enum | `instant` hoặc `host_approved` theo ví dụ |
| `payment_attempt_id` | string non-empty | Khóa một attempt, khác booking/checkout |
| `failure_code` | enum allowlist | `insufficient_funds`, `timeout`, `provider_rejected`, `unknown` |
| `sort_order` | enum optional | `relevance`, `price_asc`, `price_desc`; cần quy tắc khi missing |
| `coupon_applied` | boolean optional | `true`, `false`; missing nghĩa là **không biết/chưa thu**, không mặc định false |

**Không gửi `failure_message` thô từ ngân hàng** nếu có thể chứa dữ liệu thẻ, email, địa chỉ hoặc thông điệp không kiểm soát. Dùng **mã lỗi allowlist**. `region_code` nên có danh mục rõ và cơ chế quản trị, không đổi từ mã tỉnh sang tên tự do mà không version.

### 6.2. Không lấy kết quả tương lai làm field bắt buộc tại sự kiện trước

Ở `rental_search_submitted`, khách **vừa gửi truy vấn** nên `result_count` thường **chưa biết**. Không thể bắt client phát `result_count` non-null ngay tại lúc submit nếu danh sách chưa trả về.

Nếu thực sự cần số kết quả, tạo thêm `rental_search_results_loaded` với required `search_id` và `result_count` tại thời điểm trả kết quả, hoặc sử dụng một contract hiện có có nghĩa tương đương. **Không trì hoãn event submitted rồi đổi timestamp sang lúc kết quả xuất hiện** mà không nêu rõ semantics.

Tương tự, `rental_checkout_started` không bắt `booking_id` khi đơn chưa được xác nhận hoặc chưa được tạo; `checkout_id` là khóa đúng ở giai đoạn đó.

### 6.3. Required, optional và conditionally required

Ba loại ràng buộc:

- **Required**: phải có và hợp lệ ở mọi message của **đúng event/version**.
- **Optional**: được phép vắng mặt; nếu có, phải **đúng type/enum**, không phải chuỗi tự do.
- **Conditionally required**: chỉ phải có khi điều kiện được nêu rõ, ví dụ `context.session_id` với `source=client`.

Một số hệ thống có thể cần `payment_provider_code` **bắt buộc khi `failure_code=provider_rejected`**. Khi đó điều kiện phải được ghi vào registry/schema và có kiểm thử; không chỉ ghi “sometimes required” trong một tài liệu không có rule.

### 6.4. `missing` không tự bằng `null`, `0` hoặc `""`

| Tình huống | Diễn giải |
|---|---|
| Không có key `quoted_total_vnd` | **Thiếu** required property |
| `"quoted_total_vnd": null` | Có key nhưng giá trị **không hợp lệ** khi yêu cầu integer |
| `"quoted_total_vnd": 0` | **Giá trị hợp lệ theo schema ≥0**, có thể cần rule nghiệp vụ thêm |
| `"quoted_total_vnd": "150000"` | **Sai type**: string, không phải integer |
| `"checkout_id": ""` | **Không hợp lệ** nếu yêu cầu ID non-empty |
| `"coupon_applied": false` | Thực sự không áp coupon theo nguồn sự thật |
| Không có `coupon_applied` | Không có thông tin; **không được tự suy false** |

Có thể cần thêm **quy tắc nghiệp vụ**: với một booking confirmed trả tiền, giá trị phải dương; nhưng nếu có voucher 100% hoặc booking miễn phí hợp lệ, cấm 0 có thể làm mất dữ liệu thật. Phân biệt **validation schema** với **business validation** và ghi quyết định rõ.

## 7. Khóa nối và lý do `user_id` chưa đủ

Câu hỏi “bao nhiêu lượt checkout được xác nhận?” yêu cầu ghép **một checkout start** với **booking confirm liên quan**.

### 7.1. Chuỗi khóa nghiệp vụ

~~~mermaid
flowchart LR
    A["rental_search_submitted\nsearch_id"] --> B["rental_listing_viewed\nlisting_id, search_id?"]
    B --> C["rental_checkout_started\ncheckout_id, listing_id"]
    C --> D["rental_booking_confirmed\ncheckout_id, booking_id"]
    C --> E["rental_payment_attempt_failed\ncheckout_id, payment_attempt_id"]
~~~

- `search_id`: nối hành vi tìm kiếm và trang kết quả khi có liên hệ.
- `listing_id`: nhận diện đối tượng được xem hoặc thuê.
- `checkout_id`: **khóa chính** nối một lượt checkout với kết quả booking.
- `booking_id`: nhận diện đơn đã tạo và trạng thái về sau.
- `payment_attempt_id`: nhận diện một lần thử thanh toán, có thể có nhiều attempt trên một checkout.
- `event_id`: nhận diện một **logical event**, không phải checkout hay đơn.

**Không được join chỉ bằng `user_id`** nếu một khách mở hai checkout song song hoặc đổi tài khoản giữa client/server. Ghép bằng user có thể gán confirmation của checkout A sang checkout B và làm sai funnel.

### 7.2. Anonymous rồi đăng nhập

Một người bắt đầu checkout khi chưa đăng nhập: `anonymous_id="anon_003"`, chưa có `user_id`. Khi xác nhận, backend biết `user_id="user_003"`. Nếu phân tích đòi hai event phải có cùng `user_id`, sẽ bỏ mất conversion này.

Khi `checkout_id` được truyền đúng từ client tới backend, có thể nối hai bước **bằng khóa nghiệp vụ** mà không cần đoán người dùng qua địa chỉ email hoặc device fingerprint. Quy trình identity stitching nếu thật sự cần phân tích cấp người là **bài toán riêng**, phải tuân theo consent và quy định dữ liệu.

### 7.3. Contract ID cần uniqueness theo phạm vi

Ghi rõ:

- `event_id` duy nhất cho một logical event trên phạm vi hệ thống/collector.
- `checkout_id` xác định **một checkout** trong namespace được công bố; không reuse cho checkout khác.
- `booking_id` xác định **một booking**.
- `payment_attempt_id` xác định **một attempt**.
- ID phải **ổn định** qua retry và qua giao tiếp client–server khi cùng đối tượng.
- Phạm vi uniqueness có thể cần `tenant_id` nếu nhiều tenant sinh ID trùng; điều này phải nằm trong contract trước khi join.

Không dùng tên hiển thị sản phẩm, số thứ tự hàng hoặc timestamp làm khóa thay thế nếu có thể trùng.

## 8. Event versioning: phiên bản của hợp đồng, không phải tên UI

### 8.1. Vì sao cần version?

Hệ thống dần thay đổi:

- Một field được thêm.
- Giá trị enum có trường hợp mới.
- Đơn vị tiền chuyển từ VND nguyên sang minor unit đa tiền tệ.
- Một field đổi tên hoặc kiểu.
- Một event đổi trigger.
- Nhiều phiên bản app cùng còn hoạt động.
- Backend và mobile được triển khai không cùng lúc.

Nếu consumer không biết **message nào dùng quy tắc nào**, một cột `amount` có thể lẫn VND, USD hoặc đơn vị nhỏ nhất của tiền tệ mà không phát hiện.

**Khóa tra schema:** `(event_name, schema_version)`. Một consumer không được chỉ kiểm `event_name` rồi mặc định payload của mọi thời kỳ giống nhau.

### 8.2. Chính sách semantic versioning minh họa

Ta dùng format `MAJOR.MINOR.PATCH` cho **schema contract**, theo quy ước nội bộ mô phỏng:

| Loại thay đổi | Ví dụ | Hướng version |
|---|---|---|
| **PATCH** – sửa metadata/tài liệu không đổi validation hoặc semantics | Sửa typo trong description | `1.0.0 → 1.0.1` nếu chính sách lưu revision docs dưới version |
| **MINOR** – thêm **optional field** tương thích với consumer cũ | Thêm `coupon_applied` optional, không đổi event nghĩa cũ | `1.0.0 → 1.1.0` |
| **MAJOR** – thêm required field, bỏ/đổi tên, đổi type/đơn vị hoặc ràng buộc phá producer/consumer | `confirmed_total_vnd` thành `confirmed_amount_minor + currency_code` | `1.x.x → 2.0.0` |
| **Semantic meaning change** | “confirmed” từ server state thành nút bấm | **Có thể cần event name mới**, không chỉ increment version |

Đây là **chính sách được định nghĩa cho bài học**, không phải áp đặt rằng mọi hệ thống event tracking trên thế giới dùng SemVer giống hệt. Trên hệ thống thật, cần xác định **tương thích producer và consumer theo định dạng message**: thêm một enum value mới có thể phá consumer dùng exhaustive switch, dù property schema vẫn là string. Vì thế **mở rộng enum phải được đánh giá tương thích theo consumer**, không tự động xem là minor.

### 8.3. Một optional field không có nghĩa downstream được assume default

Giả sử `rental_checkout_started@1.1.0` thêm `coupon_applied` optional.

- Bản `1.0.0` không có field: **missing**.
- Bản `1.1.0` có `true`: đã áp coupon.
- Bản `1.1.0` có `false`: không áp coupon.
- Bản `1.1.0` không có: producer chưa thu/không biết theo contract.

Một báo cáo coupon adoption **không được** tính mọi event missing (kể cả phiên bản cũ) thành `false` rồi coi như dữ liệu lịch sử đã chứng minh không dùng coupon. Cần phân biệt **availability theo version** và diễn giải denominator.

### 8.4. Không nên đặt `event_name_v2` chỉ vì đổi payload

Nếu sự kiện vẫn có **cùng sự thật nghiệp vụ** — một booking chuyển sang trạng thái confirmed — giữ tên `rental_booking_confirmed` và nâng `schema_version` để consumer nhận đúng hợp đồng.

Nếu định nghĩa sự kiện đổi bản chất, ví dụ `booking_confirmed` trước đây là *chỉ được khách nhấn nút*, về sau là *backend xác nhận booking*, hai ý nghĩa **không thực sự giống nhau**. Khi ấy event name mới, migration dữ liệu và metric definition mới có thể cần thiết; không giấu đổi nghĩa dưới cùng một chuỗi tên mà không thông báo.

## 9. Ví dụ hai phiên bản của cùng một event xác nhận

### 9.1. `rental_booking_confirmed@1.0.0`

**Nguồn:** server. **Trigger:** booking chuyển sang `confirmed`.

Required trong `properties`:

| Field | Type | Ví dụ | Ý nghĩa |
|---|---|---|---|
| `booking_id` | non-empty string | `booking_001` | Booking được xác nhận |
| `checkout_id` | non-empty string | `checkout_001` | Checkout dẫn tới booking |
| `listing_id` | non-empty string | `listing_07` | Thiết bị/listing |
| `confirmed_total_vnd` | integer ≥0 | `150000` | Tổng xác nhận **VND nguyên**, chính sách v1 chỉ VND |
| `confirmation_method` | enum | `instant` | `instant` hoặc `host_approved` |

Ví dụ phần `properties`:

~~~json
{
  "booking_id": "booking_001",
  "checkout_id": "checkout_001",
  "listing_id": "listing_07",
  "confirmed_total_vnd": 150000,
  "confirmation_method": "instant"
}
~~~

### 9.2. `rental_booking_confirmed@2.0.0`

Khi mở rộng hỗ trợ nhiều đơn vị tiền, ta cần explicit `currency_code` và amount theo **minor unit ISO 4217**. Đề xuất **breaking change**:

| Field | Type | Required? | Quy tắc |
|---|---|---|---|
| `booking_id` | non-empty string | Có | Giữ nghĩa |
| `checkout_id` | non-empty string | Có | Giữ nghĩa |
| `listing_id` | non-empty string | Có | Giữ nghĩa |
| `confirmed_amount_minor` | integer ≥0 | Có | Số tiền tính theo minor unit của currency |
| `currency_code` | enum ISO 4217 hỗ trợ | Có | Ví dụ `VND`, `USD`; danh sách allowlist |
| `confirmation_method` | enum | Có | Giữ định nghĩa |

~~~json
{
  "booking_id": "booking_001",
  "checkout_id": "checkout_001",
  "listing_id": "listing_07",
  "confirmed_amount_minor": 150000,
  "currency_code": "VND",
  "confirmation_method": "instant"
}
~~~

**Lưu ý về tiền:** trong ví dụ `VND` có **0 chữ số thập phân theo minor unit** được sử dụng trong mô hình, nên `150000` minor unit VND tương ứng 150.000 VND. Với `USD`, 12.500 minor units là **125,00 USD**, không phải 12.500 USD. Để cộng giá trị **giữa các loại tiền**, cần quy tắc chuyển đổi tỷ giá và thời điểm rõ ràng; không `SUM(confirmed_amount_minor)` xuyên mọi currency rồi gọi là VND.

### 9.3. Tác động lên consumer

**Một metric đếm booking** có thể dựa trên `booking_id` và `checkout_id` (giữ nghĩa), nhưng vẫn phải đọc đúng phiên bản để lấy field.

**Một metric doanh thu** cần:

- Với v1: hiểu `confirmed_total_vnd` là số VND nguyên.
- Với v2: hiểu `confirmed_amount_minor` theo `currency_code`, rồi chuyển đổi/chuẩn hóa theo chính sách.
- Không tự rename cột raw rồi cộng số tiền khác currency.
- Không bỏ v1 khỏi historical analysis mà không báo khoảng dữ liệu thiếu.
- Không double count nếu cùng booking xuất hiện trong hai stream/migration.

Một consumer không biết v2 nên **quarantine/flag** record không hỗ trợ hoặc đọc qua compatibility layer được phê duyệt; **không coi tên field lạ là 0 VND**.

### 9.4. Ma trận required theo phiên bản

| Event | Version | Required event-specific | Breaking? |
|---|---|---|---|
| `rental_checkout_started` | `1.0.0` | `checkout_id`, `listing_id`, `quoted_total_vnd` | Baseline |
| `rental_checkout_started` | `1.1.0` | **Giữ 3 trường v1**; thêm `coupon_applied` **optional** | Không phá consumer cũ nếu đã cho phép optional |
| `rental_booking_confirmed` | `1.0.0` | `booking_id`, `checkout_id`, `listing_id`, `confirmed_total_vnd`, `confirmation_method` | Baseline |
| `rental_booking_confirmed` | `2.0.0` | `booking_id`, `checkout_id`, `listing_id`, `confirmed_amount_minor`, `currency_code`, `confirmation_method` | **Có**, rename + đổi nghĩa đơn vị |
| `rental_payment_attempt_failed` | `1.0.0` | `payment_attempt_id`, `checkout_id`, `failure_code` | Baseline |

**Cơ chế không được làm:** giữ `schema_version="1.0.0"` nhưng bắt đầu gửi `confirmed_amount_minor` thay `confirmed_total_vnd` — consumer cũ sẽ không phân biệt được. Nếu cần hỗ trợ cả hai trong giai đoạn chuyển tiếp, thiết kế **compatibility hoặc dual-read có thời hạn rõ**, không sửa nghĩa ngầm.

## 10. Quy trình đổi phiên bản an toàn

Một lần nâng schema không chỉ sửa producer. Ít nhất có sáu bước:

1. **Đề xuất:** nêu lý do kinh doanh, fields trước/sau, phân loại breaking, dữ liệu nhạy cảm và consumer bị ảnh hưởng.
2. **Đăng ký:** owner phê duyệt `event_name + schema_version`, schema validate, ví dụ **valid/invalid**, định nghĩa trigger và enum.
3. **Thử nghiệm:** kiểm unit/integration trên payload của mỗi nền tảng; giữ nguyên `event_id` qua retry, cùng khóa `checkout_id` qua client/server.
4. **Triển khai theo nguồn:** producer phát version đã phê duyệt; dashboard/pipeline có **dual-read** hoặc compatibility transformation; theo dõi cả v1 và v2.
5. **Giám sát:** theo `event_name × schema_version × source × platform × app_version`, xem invalid rate, null/missing, version adoption, metric drift.
6. **Ngừng version cũ:** chỉ sau khi biết producer cũ đã ngừng và consumer/historical backfill đã xử lý; công bố thời điểm **deprecated/retired**.

### 10.1. Timeline minh họa, không phải lịch thực

| Giai đoạn | Producer | Consumer | Điều kiện thoát |
|---|---|---|---|
| T0 — Hiện tại | Chỉ v1 | Chỉ v1 | Baseline contract có QA |
| T1 — Chuẩn bị | v1 vẫn chạy | Dual-read v1/v2 được kiểm | SQL/model nhận diện cả hai |
| T2 — Rollout | Một phần client/server phát v2 | Cả v1/v2 vào canonical layer | Invalid/version mismatch thấp theo ngưỡng được duyệt |
| T3 — Ổn định | Tăng tỷ trọng v2 | So số booking, giá trị, missing theo version | Chênh lệch được giải thích và quy tắc dedupe đạt |
| T4 — Deprecate | Không producer mới dùng v1 | Vẫn đọc lịch sử v1 | Không còn producer v1 cần hỗ trợ |
| T5 — Retire | Chỉ version được hỗ trợ | Migration/backfill và tài liệu hoàn tất | Owner sign-off, không đứt dashboard |

Không tự đặt “v1 chết sau 7 ngày” nếu người dùng còn app offline hoặc bản mobile cũ phát log trễ. Thời điểm deprecation cần theo **đặc tính thực của producer và quyền giữ dữ liệu**.

### 10.2. Dual-read khác double-emit

**Dual-read:** consumer có thể đọc **hai schema** và chuẩn hóa về một output canonical. Đây thường là lựa chọn rõ ràng khi producer được cập nhật dần.

**Double-emit:** cùng một hành động nghiệp vụ phát **hai logical event** v1 và v2. Nếu làm không có cơ chế nhận diện chung, dashboard dễ đếm **hai booking**. Chỉ dùng khi có kế hoạch migration chặt chẽ: shared business transition ID, cách dedupe và giới hạn thời gian; không nên coi đó là mặc định.

### 10.3. Canonical transformation

Ví dụ tầng phân tích muốn chuẩn hóa giá trị tiền:

~~~python
def normalize_booking_money(event):
    """
    Ví dụ GIẢ ĐỊNH: chỉ hỗ trợ hợp đồng tiền VND.
    Không dùng để cộng các currency khác nhau mà không có FX.
    """
    name = event["event_name"]
    ver = event["schema_version"]
    props = event["properties"]

    if name != "rental_booking_confirmed":
        raise ValueError("Sai event_name")

    if ver == "1.0.0":
        return {
            "booking_id": props["booking_id"],
            "currency_code": "VND",
            "amount_vnd": props["confirmed_total_vnd"],
        }

    if ver == "2.0.0":
        if props["currency_code"] != "VND":
            raise ValueError("Cần quy tắc FX cho tiền khác VND")
        return {
            "booking_id": props["booking_id"],
            "currency_code": "VND",
            "amount_vnd": props["confirmed_amount_minor"],
        }

    raise ValueError("Schema version chưa hỗ trợ")
~~~

Hàm minh họa chỉ hợp lệ vì giả định **VND có minor exponent 0** và `amount` trong hợp đồng VND đã được xác định. Với currency khác, **không được** đổi tên `amount_minor` thành `amount_vnd` mà không chuẩn hóa. Cần thêm validation, lineage và quyền truy cập khi vận hành thật.

## 11. Validation bằng JSON Schema: kiểm cấu trúc tự động

**JSON Schema** giúp kiểm:

- Field required có mặt.
- Kiểu `integer/string/object` đúng.
- `event_name` và `schema_version` khớp schema đăng ký.
- Enum và giới hạn như `minimum`, `minLength`.
- Điều kiện của `source=client` yêu cầu `session_id`.
- Tên property ngoài contract có được phép không.

Nó **không tự biết** booking thật đã confirmed chưa, đồng hồ client có đúng chưa, `checkout_id` tồn tại trong backend hay việc gửi dữ liệu có consent hay không. Các kiểm này cần dữ liệu tham chiếu và policy riêng.

### 11.1. Envelope schema tối giản với điều kiện identity

Đoạn sau dùng Python và thư viện `jsonschema` cho **mã minh họa**; cần cài thư viện trong môi trường thực hành nếu chưa có. Không yêu cầu truy cập hệ thống sản phẩm.

~~~python
import copy
from jsonschema import Draft202012Validator, FormatChecker

ENVELOPE = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": [
        "event_id", "event_name", "schema_version",
        "occurred_at", "received_at", "source",
        "environment", "identity", "context",
        "properties",
    ],
    "properties": {
        "event_id": {
            "type": "string",
            "format": "uuid",
        },
        "event_name": {
            "type": "string",
            "minLength": 1,
        },
        "schema_version": {
            "type": "string",
            "pattern": r"^[0-9]+\.[0-9]+\.[0-9]+$",
        },
        "occurred_at": {
            "type": "string",
            "format": "date-time",
        },
        "received_at": {
            "type": "string",
            "format": "date-time",
        },
        "source": {
            "enum": ["client", "server"],
        },
        "environment": {
            "enum": ["production", "staging"],
        },
        "identity": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "string",
                    "minLength": 1,
                },
                "anonymous_id": {
                    "type": "string",
                    "minLength": 1,
                },
            },
            "additionalProperties": False,
            "anyOf": [
                {"required": ["user_id"]},
                {"required": ["anonymous_id"]},
            ],
        },
        "context": {
            "type": "object",
            "required": ["platform"],
            "properties": {
                "platform": {
                    "enum": ["web", "ios", "android", "backend"],
                },
                "session_id": {
                    "type": "string",
                    "minLength": 1,
                },
            },
            "additionalProperties": False,
        },
        "properties": {
            "type": "object",
        },
    },
    "additionalProperties": False,
    "allOf": [
        {
            "if": {
                "properties": {
                    "source": {"const": "client"},
                },
                "required": ["source"],
            },
            "then": {
                "properties": {
                    "context": {
                        "required": ["session_id"],
                        "properties": {
                            "platform": {
                                "enum": ["web", "ios", "android"],
                            },
                        },
                    },
                },
            },
        },
        {
            "if": {
                "properties": {
                    "source": {"const": "server"},
                },
                "required": ["source"],
            },
            "then": {
                "properties": {
                    "context": {
                        "properties": {
                            "platform": {"const": "backend"},
                        },
                    },
                },
            },
        },
    ],
}

Draft202012Validator.check_schema(ENVELOPE)
~~~

**Giải thích kỹ:** `anyOf` trên identity chấp nhận **ít nhất một** trong hai field. Vì nếu field có mặt, schema con yêu cầu `string` và `minLength=1`, `null` hoặc chuỗi rỗng không được xem là ID hợp lệ. **Trường `received_at` phải do collector ghi**, không mặc định tin payload client gửi lên; schema ở đây mô tả **bản record đã qua collector**, không phải request nguyên thủy từ thiết bị.

### 11.2. Schema riêng cho `rental_checkout_started@1.0.0`

~~~python
def checkout_started_v1_schema():
    schema = copy.deepcopy(ENVELOPE)

    schema["properties"]["event_name"] = {
        "const": "rental_checkout_started",
    }
    schema["properties"]["schema_version"] = {
        "const": "1.0.0",
    }

    schema["properties"]["properties"] = {
        "type": "object",
        "required": [
            "checkout_id", "listing_id",
            "quoted_total_vnd",
        ],
        "properties": {
            "checkout_id": {
                "type": "string",
                "minLength": 1,
            },
            "listing_id": {
                "type": "string",
                "minLength": 1,
            },
            "quoted_total_vnd": {
                "type": "integer",
                "minimum": 0,
            },
        },
        "additionalProperties": False,
    }

    return schema


CHECKOUT_V1 = checkout_started_v1_schema()
Draft202012Validator.check_schema(CHECKOUT_V1)

validator_checkout_v1 = Draft202012Validator(
    CHECKOUT_V1,
    format_checker=FormatChecker(),
)
~~~

**Chú ý:** trong bài học này ta dùng `additionalProperties=False` với một event version để tránh field lạ bị gửi tự do. Nếu muốn thêm optional field `coupon_applied` ở `1.1.0`, cần **schema mới** cho đúng version; không âm thầm cho phép field ấy ở v1 khi registry đã đóng schema.

### 11.3. Hai payload valid và invalid

~~~python
good_checkout = {
    "event_id": "00000000-0000-4000-8000-000000000001",
    "event_name": "rental_checkout_started",
    "schema_version": "1.0.0",
    "occurred_at": "2026-11-03T09:00:00Z",
    "received_at": "2026-11-03T09:00:02Z",
    "source": "client",
    "environment": "production",
    "identity": {"user_id": "user_001"},
    "context": {
        "platform": "web",
        "session_id": "session_001",
    },
    "properties": {
        "checkout_id": "checkout_001",
        "listing_id": "listing_07",
        "quoted_total_vnd": 150000,
    },
}

bad_checkout = copy.deepcopy(good_checkout)
bad_checkout["properties"].pop("checkout_id")
bad_checkout["properties"]["quoted_total_vnd"] = "150000"

valid_errors = list(
    validator_checkout_v1.iter_errors(good_checkout)
)
invalid_errors = list(
    validator_checkout_v1.iter_errors(bad_checkout)
)

assert len(valid_errors) == 0
assert len(invalid_errors) >= 2

for err in invalid_errors:
    print("/".join(map(str, err.absolute_path)), err.message)
~~~

**Không tự sửa** `"150000"` thành `150000` ở collector rồi coi producer đã đúng contract, trừ khi có một **coercion policy** được phê duyệt, lưu cả dữ liệu gốc và có giám sát. Sự ép kiểu “tạm thời” không minh bạch thường làm lỗi producer tồn tại mãi.

### 11.4. Schema cho booking v1 và v2

~~~python
def booking_confirmed_schema(version: str):
    schema = copy.deepcopy(ENVELOPE)

    schema["properties"]["event_name"] = {
        "const": "rental_booking_confirmed",
    }
    schema["properties"]["schema_version"] = {
        "const": version,
    }

    common = {
        "booking_id": {
            "type": "string", "minLength": 1,
        },
        "checkout_id": {
            "type": "string", "minLength": 1,
        },
        "listing_id": {
            "type": "string", "minLength": 1,
        },
        "confirmation_method": {
            "enum": ["instant", "host_approved"],
        },
    }

    if version == "1.0.0":
        amount_fields = {
            "confirmed_total_vnd": {
                "type": "integer", "minimum": 0,
            },
        }
    elif version == "2.0.0":
        amount_fields = {
            "confirmed_amount_minor": {
                "type": "integer", "minimum": 0,
            },
            "currency_code": {
                "enum": ["VND", "USD"],
            },
        }
    else:
        raise ValueError("Unsupported version")

    all_fields = {**common, **amount_fields}

    schema["properties"]["properties"] = {
        "type": "object",
        "properties": all_fields,
        "required": list(all_fields),
        "additionalProperties": False,
    }

    return schema


BOOKING_V1 = booking_confirmed_schema("1.0.0")
BOOKING_V2 = booking_confirmed_schema("2.0.0")

Draft202012Validator.check_schema(BOOKING_V1)
Draft202012Validator.check_schema(BOOKING_V2)

REGISTRY = {
    ("rental_checkout_started", "1.0.0"): CHECKOUT_V1,
    ("rental_booking_confirmed", "1.0.0"): BOOKING_V1,
    ("rental_booking_confirmed", "2.0.0"): BOOKING_V2,
}


def validate_registered_event(event):
    key = (
        event.get("event_name"),
        event.get("schema_version"),
    )
    if key not in REGISTRY:
        raise ValueError(f"Unregistered event schema: {key}")

    validator = Draft202012Validator(
        REGISTRY[key],
        format_checker=FormatChecker(),
    )

    errors = sorted(
        validator.iter_errors(event),
        key=lambda e: str(e.absolute_path),
    )
    return errors
~~~

**Phạm vi của registry code:** chỉ ba cặp event/version được đưa vào ví dụ kiểm tự động. Các event ở bảng mục 6 **chưa có schema triển khai trong đoạn code này**, dù đã được đặc tả bằng data dictionary. Một hệ thống thực phải đăng ký **tất cả** event được phát và không cho phép event/version lạ đi vào bảng sạch một cách im lặng.

## 12. Kiểm ràng buộc nghiệp vụ ngoài JSON Schema

Schema có thể chứng minh `checkout_id` là chuỗi không rỗng, nhưng chưa chứng minh:

- `checkout_id` thực sự tồn tại trong checkout service.
- `listing_id` của confirmation **khớp** listing ở checkout start.
- Booking được confirmed **sau** khi checkout bắt đầu (trừ quy tắc offline/clock skew được cho phép).
- `confirmed_total_vnd` là giá trị sau thuế/discount theo đúng hợp đồng.
- Một booking không phát `confirmed` hai lần với **hai event_id khác nhau**.
- `pickup_date < return_date` theo lịch thuê.
- Trường thuộc danh mục enum lấy từ nguồn đã được phê duyệt, không phải text tự gõ.

Do đó có ít nhất **ba tầng kiểm tra**:

1. **Schema validation** tại producer/collector: type, required, enum, nested structure.
2. **Semantic/cross-event validation** trong pipeline: join, state transition, thứ tự thời gian, uniqueness nghiệp vụ.
3. **Metric contract validation** trong data model/dashboard: mẫu số, dedupe, attribution window, tỷ lệ theo đúng đơn vị.

Một event có thể qua tầng 1 mà thất bại tầng 2 hoặc 3.

### 12.1. Ví dụ kiểm ngày thuê ở tầng nghiệp vụ

~~~python
import datetime as dt

def valid_rental_dates(pickup_date, return_date):
    try:
        start = dt.date.fromisoformat(pickup_date)
        end = dt.date.fromisoformat(return_date)
    except (TypeError, ValueError):
        return False
    return start < end

assert valid_rental_dates("2026-12-10", "2026-12-12")
assert not valid_rental_dates("2026-12-12", "2026-12-10")
assert not valid_rental_dates("bad", "2026-12-12")
~~~

Nếu chính sách có thuê trong ngày hoặc trả tại thời điểm thay vì ngày, rule sẽ khác. **Không sao chép rule giả định thành validation nghiệp vụ thật** khi sản phẩm thực không có cùng chính sách.

## 13. Một bộ log mô phỏng để kiểm trùng và tính funnel

Để kiểm sự khác nhau giữa **lượt nhận log** và **logical event**, tạo:

- **6** checkout starts: `checkout_001` đến `checkout_006`.
- **4** booking confirmations hợp lệ về mặt schema.
- **1** lần nhận lại cùng một booking confirmation do retry; `event_id` **giữ nguyên**.
- Trong 4 confirmations, **3** xảy ra trong vòng **7 ngày** sau checkout; `checkout_006` xác nhận **sau 8 ngày**, nên ngoài cửa sổ của metric bảy ngày.
- `checkout_003` bắt đầu với `anonymous_id` rồi được confirmed dưới `user_id`, để minh họa nối qua `checkout_id`.

Tổng raw records:

\[
6+4+1=\boxed{11\text{ lượt nhận log}}.
\]

Sau dedupe theo `event_id`, còn:

\[
\boxed{10\text{ logical events}}.
\]

Mức xác nhận trong 7 ngày trên **checkout starts**:

\[
\frac{3}{6}=\boxed{50\%}.
\]

**Đây là dữ liệu mô phỏng để kiểm contract**, không phải conversion rate của người dùng thật. Mẫu số là **checkout starts**, không phải unique users, không phải sessions và không phải một A/B test.

### 13.1. Tạo event mô phỏng đúng format

Đoạn code sau **độc lập về dữ liệu**, nhưng dùng `validate_registered_event` đã định nghĩa ở mục 11 để kiểm schema khi cần.

~~~python
import copy
import pandas as pd

def make_event(
    event_number,
    name,
    when_utc,
    source,
    checkout_id,
    user_id=None,
    anonymous_id=None,
    booking_id=None,
):
    occurred = pd.Timestamp(when_utc)
    received = occurred + pd.Timedelta(minutes=2)

    identity = (
        {"user_id": user_id}
        if user_id is not None
        else {"anonymous_id": anonymous_id}
    )

    if name == "rental_checkout_started":
        props = {
            "checkout_id": checkout_id,
            "listing_id": "listing_07",
            "quoted_total_vnd": 150000,
        }
    elif name == "rental_booking_confirmed":
        props = {
            "booking_id": booking_id,
            "checkout_id": checkout_id,
            "listing_id": "listing_07",
            "confirmed_total_vnd": 150000,
            "confirmation_method": "instant",
        }
    else:
        raise ValueError("Event not defined for this example")

    context = {
        "platform": "web" if source == "client" else "backend",
    }

    if source == "client":
        context["session_id"] = "session_" + checkout_id

    return {
        "event_id": (
            f"00000000-0000-4000-8000-{event_number:012d}"
        ),
        "event_name": name,
        "schema_version": "1.0.0",
        "occurred_at": occurred.isoformat().replace(
            "+00:00", "Z"
        ),
        "received_at": received.isoformat().replace(
            "+00:00", "Z"
        ),
        "source": source,
        "environment": "production",
        "identity": identity,
        "context": context,
        "properties": props,
    }


logs = []

# Sáu lượt checkout bắt đầu cùng ngày, giờ cách nhau.
for i, hour in enumerate(range(9, 15), start=1):
    logs.append(make_event(
        event_number=i,
        name="rental_checkout_started",
        when_utc=f"2026-11-03T{hour:02d}:00:00Z",
        source="client",
        checkout_id=f"checkout_{i:03d}",
        user_id=None if i == 3 else f"user_{i:03d}",
        anonymous_id="anon_003" if i == 3 else None,
    ))

# Bốn booking confirmations, một ca nằm ngoài 7 ngày.
confirmations = [
    (7, "checkout_001", "booking_001",
     "2026-11-03T09:08:00Z", "user_001"),
    (8, "checkout_003", "booking_003",
     "2026-11-03T11:30:00Z", "user_003"),
    (9, "checkout_004", "booking_004",
     "2026-11-03T12:15:00Z", "user_004"),
    (10, "checkout_006", "booking_006",
     "2026-11-11T14:00:00Z", "user_006"),
]

for eid, checkout_id, booking_id, when, user_id in confirmations:
    logs.append(make_event(
        event_number=eid,
        name="rental_booking_confirmed",
        when_utc=when,
        source="server",
        checkout_id=checkout_id,
        booking_id=booking_id,
        user_id=user_id,
    ))

# Message delivery retry, KHÔNG phải sự kiện mới.
duplicate_delivery = copy.deepcopy(logs[8])
duplicate_delivery["received_at"] = (
    "2026-11-03T12:22:00Z"
)
logs.append(duplicate_delivery)

assert len(logs) == 11
assert len({x["event_id"] for x in logs}) == 10
assert logs[8]["event_id"] == logs[10]["event_id"]

# Validation cả 11 lần nhận.
for item in logs:
    errors = validate_registered_event(item)
    assert not errors, [
        error.message for error in errors
    ]
~~~

**Chú ý quan trọng:** `event_id` trong ví dụ được sinh có cấu trúc dễ kiểm, **không phải chiến lược sinh UUID production**. Trong hệ thống thật nên dùng bộ sinh ID thích hợp bảo đảm uniqueness, không phải chuỗi số có thể đoán trước. `received_at` được giả lập trong Python, nhưng trong kiến trúc thật phải **do collector gắn**; client không được quyền tự quyết định thời gian nhận.

### 13.2. Tách raw records khỏi logical events

~~~python
raw = pd.DataFrame([{
    "event_id": item["event_id"],
    "event_name": item["event_name"],
    "schema_version": item["schema_version"],
    "occurred_at": item["occurred_at"],
    "received_at": item["received_at"],
    "checkout_id": item["properties"]["checkout_id"],
    "booking_id": item["properties"].get("booking_id"),
    "source": item["source"],
} for item in logs])

raw["occurred_at"] = pd.to_datetime(
    raw["occurred_at"], utc=True
)
raw["received_at"] = pd.to_datetime(
    raw["received_at"], utc=True
)

# Với mỗi event_id, giữ lượt nhận đầu tiên.
logical = (
    raw.sort_values("received_at")
       .drop_duplicates("event_id", keep="first")
       .copy()
)

assert len(raw) == 11
assert len(logical) == 10

starts = logical.loc[
    logical["event_name"].eq(
        "rental_checkout_started"
    )
].copy()

confirmed = logical.loc[
    logical["event_name"].eq(
        "rental_booking_confirmed"
    )
].copy()

assert len(starts) == 6
assert len(confirmed) == 4
assert starts["checkout_id"].is_unique
assert confirmed["booking_id"].is_unique
~~~

**Vận hành thật:** trước khi `drop_duplicates("event_id")`, cần phát hiện **same event_id nhưng payload business khác nhau**. Đó là lỗi integrity cần quarantine, không được tùy ý giữ một phiên bản rồi mất dấu mâu thuẫn. Bản raw nên giữ lịch sử nhận, còn bảng logical chọn một event hợp lệ có lineage.

### 13.3. Tính checkout-to-confirm trong bảy ngày

~~~python
start_table = starts[[
    "checkout_id", "occurred_at"
]].rename(columns={
    "occurred_at": "checkout_started_at",
})

confirm_table = confirmed[[
    "checkout_id", "booking_id", "occurred_at"
]].rename(columns={
    "occurred_at": "booking_confirmed_at",
})

# Trong ví dụ mỗi checkout có tối đa một confirmation.
joined = start_table.merge(
    confirm_table,
    on="checkout_id",
    how="left",
    validate="one_to_one",
)

horizon = pd.Timedelta(days=7)

joined["confirmed_within_7d"] = (
    joined["booking_confirmed_at"].notna()
    & (
        joined["booking_confirmed_at"]
        >= joined["checkout_started_at"]
    )
    & (
        joined["booking_confirmed_at"]
        <= joined["checkout_started_at"] + horizon
    )
)

n_started = len(joined)
n_confirmed_in_window = int(
    joined["confirmed_within_7d"].sum()
)
rate_7d = (
    n_confirmed_in_window / n_started
)

print(joined.to_string(index=False))
print("Checkout starts:", n_started)
print("Confirmed within 7d:", n_confirmed_in_window)
print("Checkout-to-confirm 7d:", rate_7d)

assert n_started == 6
assert n_confirmed_in_window == 3
assert rate_7d == 0.5
~~~

**Diễn giải:** có ba `checkout_id` được xác nhận trong bảy ngày trên sáu lượt bắt đầu, nên **50% theo checkout**. `checkout_006` xác nhận sau **8 ngày**, không được tính vào metric bảy ngày. Nếu câu hỏi là **có xác nhận vào bất kỳ thời điểm nào**, nó có thể được tính; **metric contract phải chốt horizon**.

### 13.4. Trưởng thành nhãn và dữ liệu đến trễ

Một lượt checkout chưa đủ bảy ngày quan sát không được mặc định **không chuyển đổi**. Trong ví dụ, để đủ nhãn cho checkout ngày 03/11 và log xác nhận đến 11/11, snapshot cần đến sau:

- Hết bảy ngày theo dõi đối với checkout cuối.
- Độ trễ event ingest/backfill được chính sách cho phép.
- Đối soát missing/dedupe/source.

Với dữ liệu thật, cửa sổ và ngày khóa snapshot phải được đặt trước khi phân tích. **Không lấy log đã có trong 24 giờ đầu rồi kết luận 7-day funnel**.

## 14. Kiểm soát version mix trong cùng một truy vấn

Giả sử client dần phát `rental_checkout_started@1.1.0` có `coupon_applied`, còn server booking dần sang `2.0.0`. Một bảng phân tích có thể chứa:

| Event | Version | Nguồn | Có thể tính gì? |
|---|---|---|---|
| `rental_checkout_started` | `1.0.0` | client | Đếm start/checkout_id, quoted VND |
| `rental_checkout_started` | `1.1.0` | client | Như v1; phân tích coupon **chỉ trong records thực sự có field phù hợp** |
| `rental_booking_confirmed` | `1.0.0` | server | Đếm confirmed, giá trị VND |
| `rental_booking_confirmed` | `2.0.0` | server | Đếm confirmed, tiền theo `currency_code`/minor unit |

**Đếm conversion** bằng `checkout_id` có thể dùng logic thống nhất trên cả phiên bản nếu trigger/khóa giữ nguyên. **Tính giá trị tiền** phải chuẩn hóa riêng; không trộn field `confirmed_total_vnd` và `confirmed_amount_minor` trong một cột thiếu metadata.

### 14.1. Một SQL minh họa, không gắn hệ quản trị cụ thể

~~~sql
-- SQL minh họa: bảng canonical đã được validate/dedupe,
-- các version đã được normalize, timestamp đã có UTC.
-- Không chạy SQL này trên raw events chưa chuẩn hóa.
WITH starts AS (
    SELECT
        checkout_id,
        MIN(occurred_at) AS started_at
    FROM analytics.checkout_started_canonical
    WHERE environment = 'production'
    GROUP BY checkout_id
),
confirms AS (
    SELECT
        checkout_id,
        MIN(occurred_at) AS confirmed_at
    FROM analytics.booking_confirmed_canonical
    WHERE environment = 'production'
    GROUP BY checkout_id
)
SELECT
    COUNT(*) AS n_checkout_starts,
    SUM(
        CASE
            WHEN c.confirmed_at >= s.started_at
             AND c.confirmed_at <= s.started_at
                + INTERVAL '7' DAY
            THEN 1 ELSE 0
        END
    ) AS n_confirmed_within_7d
FROM starts s
LEFT JOIN confirms c
  ON c.checkout_id = s.checkout_id;
~~~

**Cảnh báo:** cú pháp `INTERVAL '7' DAY` và cách ép timestamp khác nhau giữa các SQL engine. Bài dùng để minh họa logic, không khẳng định chạy nguyên văn trên mọi engine. Query còn cần chính sách **đủ thời gian theo dõi, sự kiện đến trễ, chất lượng join** và chia cohort trước khi dùng sản xuất.

### 14.2. Không mặc định một field optional mới đo được lịch sử

Nếu đến tháng 12 mới thêm `coupon_applied`:

- Không thể nói “tháng 11 có 0% dùng coupon” chỉ vì tháng 11 **không có field**.
- Có thể có `null`/missing do client cũ, không đồng nghĩa không áp coupon.
- Phải cho biết **tỷ lệ có dữ liệu coupon** theo version/platform.
- Có thể giới hạn phân tích trong phiên bản thu đủ field nhưng **estimand/quần thể thay đổi**; phải báo.
- Backfill nếu có nguồn sự thật cũ thì cần chính sách lineage; không bịa giá trị.

## 15. Event quality: kiểm số lượng không đủ

Một bộ kiểm tra chất lượng tối thiểu có thể gồm:

### 15.1. Validation tại ingestion

- `event_name + schema_version` có trong registry.
- Required envelope và event-specific fields có mặt/đúng kiểu.
- ID không rỗng; timestamp có timezone.
- Enum nằm trong allowlist.
- Client-only/source-only constraints đúng.
- Không chứa key nhạy cảm bị cấm.
- Mọi event **invalid** đi vào luồng theo dõi/quarantine, không bị thả vào bảng sạch.

### 15.2. Validation theo chuỗi hành vi

- Checkout start có `checkout_id` hợp lệ.
- Confirmation nối được tới checkout, nếu không thì đánh dấu **orphan** với quy tắc xử lý.
- Thứ tự thời gian hợp lý, xem xét clock skew/offline.
- `booking_id` unique theo state transition được định nghĩa.
- `event_id` retry không làm tăng logical event.
- Không có conversion bất hợp lý do một user tạo cùng checkout nhiều lần.
- Các trường tiền đúng đơn vị và currency.

### 15.3. Giám sát theo phiên bản

Theo ít nhất các chiều:

- `event_name`
- `schema_version`
- `source`
- `platform`
- `app_version` nếu có
- `environment`
- Khoảng thời gian theo `occurred_at` và `received_at`

Một dashboard chất lượng minh họa:

| Chỉ số QA | Mẫu số | Cần chú ý |
|---|---|---|
| **Schema-valid rate** | Tất cả messages của event/version | Đột ngột giảm sau deploy |
| **Required missing rate** | Messages cần field đó | Khác với missing hợp lệ của optional field |
| **Unknown-version rate** | Messages của event name | Client/server mới chưa đăng ký |
| **Duplicate delivery rate** | Raw messages | Retry tăng/ID bị tạo sai |
| **Orphan confirmation rate** | Confirmed logical events | Không join được checkout start |
| **Ingest lag distribution** | Event có timestamp hợp lệ | Offline/queue/backfill có vấn đề |
| **Version adoption** | Messages theo phiên bản | App cũ còn nhiều hoặc rollout kẹt |
| **Event volume drift** | Logical events theo thời gian/kênh | Gãy tracking, nhưng cũng có thể thay đổi traffic thật |
| **Unknown property rate** | Messages có field ngoài schema | Producer tự thêm không đăng ký |
| **PII policy violations** | Messages được kiểm theo policy | Phải có quy trình xử lý bảo mật |

**Ngưỡng cảnh báo** như 0,1% invalid hay 5 phút ingest lag **không thể mặc định** cho mọi sản phẩm. Owner và SLO cần dựa trên cơ chế sản xuất, hậu quả kinh doanh và độ trễ bình thường.

### 15.4. Test producer phải có positive và negative fixtures

Với từng `event_name@version`, có thể lưu các trường hợp:

- Payload **hợp lệ tối thiểu**.
- Payload hợp lệ có đầy đủ optional.
- Thiếu một required field.
- Property sai type/enum.
- ID rỗng hoặc `null`.
- Timestamp không hợp lệ.
- Client event không có session.
- Version chưa được đăng ký.
- Sự kiện có field nhạy cảm bị cấm.
- Hai deliveries cùng `event_id`.
- Hai payload khác nhau nhưng cùng `event_id` (quarantine).

Các fixture này nên dùng trong **CI/CD của producer và validator**. Trong bài học chỉ minh họa cách xây, **không thực thi pipeline thật**.

## 16. Quyền riêng tư và an toàn dữ liệu ngay từ thiết kế schema

### 16.1. Không đưa PII vào property chỉ vì phân tích cần “nhiều thông tin”

Ví dụ dữ liệu **không nên gửi** trong product event thường gặp:

- Email, số điện thoại, tên thật, địa chỉ giao nhận chi tiết.
- Số thẻ, CVV, token xác thực, mật khẩu, OTP.
- Chuỗi truy vấn tự do có thể chứa thông tin nhạy cảm.
- URL có token, tham số session hoặc dữ liệu cá nhân.
- Nội dung free-text từ ticket/phản hồi chưa được xử lý.
- IP hoặc mã thiết bị không được quản trị theo chính sách quyền riêng tư.

Thay bằng:

- ID giả danh được cho phép, có thời hạn lưu và kiểm soát truy cập.
- Mã `region_code` thay vì địa chỉ đầy đủ nếu chỉ cần phân tích khu vực.
- `failure_code` allowlist thay vì thông báo thô từ nhà cung cấp thanh toán.
- Nhóm giá/loại thiết bị đã được duyệt nếu không cần ghi thuộc tính nhạy cảm chi tiết.

**Không coi “hash email” tự động là dữ liệu vô danh**: hash có thể tái liên kết hoặc suy đoán trong một số điều kiện. Quy định về consent, lawful basis, retention, data minimization và quyền truy cập phải được kiểm theo bối cảnh thật.

### 16.2. Cardinality cũng là vấn đề

Một field `event_name` mang chuỗi chứa `booking_id` như `rental_booking_123_confirmed` tạo **cardinality gần như không giới hạn**, gây khó aggregation, tăng chi phí lưu trữ và làm mất ý nghĩa event taxonomy.

- **Event name** nên lấy từ bộ hữu hạn.
- **Identifiers** là properties có loại rõ, truy cập kiểm soát.
- **Dimension phân nhóm** nên có enum/độ phân giải phù hợp.
- Tránh gửi blob JSON vô hạn không có schema.

Khi mở enum, phải xét việc dashboard có `CASE WHEN` liệt kê cứng; một enum mới bị rơi vào “other” có thể làm dashboard sai mà không báo lỗi JSON Schema.

### 16.3. Quyền xóa và lịch sử event

Nếu có yêu cầu xóa dữ liệu theo đối tượng/consent, cần thiết kế pipeline để tuân thủ cả **raw events, canonical tables, caches và bản xuất** theo quy định áp dụng. Event immutability để audit **không có nghĩa** có quyền giữ PII vĩnh viễn.

Bài chỉ nhấn mạnh **data minimization từ lúc định nghĩa event**; các yêu cầu pháp lý cụ thể cần đội quyền riêng tư và bảo mật phê duyệt.

## 17. Phối hợp các bên để không phá downstream

### 17.1. Vai trò tối thiểu

| Vai trò | Trách nhiệm |
|---|---|
| **Product owner** | Định nghĩa ý nghĩa hành vi và mục tiêu phân tích |
| **Analytics owner** | Khóa event semantics, grain, sample metrics, chất lượng |
| **Producer engineer** | Phát đúng trigger, ID, type, version và retry |
| **Backend/domain owner** | Xác nhận trạng thái authoritative như booking confirmed |
| **Data engineer** | Validator/registry, canonical tables, lineage, drift |
| **Privacy/security owner** | Chấp thuận các field và quyền lưu/truy cập |
| **Consumer/dashboard owner** | Nâng logic đọc version và xác thực metric |
| **QA/release owner** | Test fixtures, phiên bản client/server, rollout/rollback |

Một event có thể phát từ nhiều SDK nhưng phải có **một owner chịu trách nhiệm semantic**. Nếu client và server đều phát `rental_booking_confirmed` khi cùng một booking thành công, cần xác định **một nguồn authoritative** hoặc cách tránh double-count đã chốt.

### 17.2. Definition of Done cho một event

Có thể coi event contract đủ điều kiện phát production khi:

- Tên event đã được phê duyệt.
- Trigger và “không phát khi nào” đã viết rõ.
- Required/optional/conditional properties theo version đã chốt.
- Example valid/invalid payload có sẵn.
- Schema validator chấp nhận/cự tuyệt đúng.
- Event ID/retry/clock/identity đã kiểm.
- Nguồn dữ liệu nhạy cảm và retention được duyệt.
- Consumer đã được thông báo nếu breaking.
- Có dashboard quality theo event/version.
- Có kịch bản rollback/deprecation.
- Có người chịu trách nhiệm khi bất thường.

**“Đã thấy event trong dashboard realtime” không phải Definition of Done**, vì có thể mới chứng minh event **đến được collector**, chưa chứng minh sự kiện đúng nghĩa và đủ thông tin.

## 18. Bảng lựa chọn: phiên bản, event mới hay thuộc tính mới?

| Nhu cầu thay đổi | Phương án thường hợp lý | Vì sao |
|---|---|---|
| Đổi text nút UI, hành vi checkout state không đổi | **Không đổi event** | Semantic không đổi |
| Thêm `coupon_applied` chỉ khi biết, optional | **MINOR version** theo policy minh họa | Mở rộng tương thích |
| Yêu cầu `coupon_applied` trên mọi checkout mới | **MAJOR version** nếu đổi từ optional thành required | Producer cũ thiếu field |
| Đổi `confirmed_total_vnd` thành minor unit + currency | **MAJOR version** | Đổi tên và đơn vị |
| Thêm enum `entry_surface="qr_code"` | **Đánh giá tương thích consumer**; có thể version | Enum mới có thể phá consumer switch |
| Từ “checkout created” thành “nút checkout clicked” | **Event mới hoặc migration semantic có kiểm soát** | Hai sự thật khác nhau |
| Một booking confirmed có nhiều retries | **Giữ event ID qua retry** | Không tạo logical event mới |
| Muốn thu `result_count` sau tìm kiếm | **Event kết quả riêng** hoặc field tại trigger thích hợp | Không biết tại submit |
| Muốn xem A/B theo version app | **`app_version` context** | Không tách event name |
| Khách chưa login | **`anonymous_id` hợp lệ** | Không loại toàn bộ tiền đăng nhập |
| Thêm thông tin thẻ để debug | **Từ chối raw sensitive data**; dùng mã lỗi allowlist | Tránh rủi ro bảo mật |
| Thay định nghĩa “confirmed” của source | **Review event semantics, owner và consumers** | Không sửa âm thầm |

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Hành động khắc phục |
|---|---|---|
| Một hành động có 4 event names | Dashboard đếm thiếu/trùng | Registry canonical, alias/migration minh bạch |
| Tên theo màu/nút UI | Đổi UI làm gãy tracking | Tên theo trạng thái nghiệp vụ |
| Tên chứa `user_id` hoặc booking ID | Cardinality bùng nổ | ID thành property, event name hữu hạn |
| Tên có hậu tố `_v2` cho đổi field | Phân mảnh event nghĩa | Cặp `event_name, schema_version` |
| Không có `schema_version` | Không phân biệt format | Required envelope, registry |
| Đổi type nhưng giữ version | Consumer cũ đọc sai | Breaking MAJOR + migration |
| Thêm property required ở MINOR | Producer cũ thất bại | Đánh giá breaking, MAJOR theo policy |
| Optional missing coi là `false` | Sai tỷ lệ adoption | Giữ missing state và version coverage |
| `0` được coi là missing | Mất giao dịch miễn phí hợp lệ | Ràng buộc type/business rõ |
| `null` được xem là có ID | Join sai hoặc mất dữ liệu | Non-empty/valid condition |
| Bắt `user_id` trước login | Mất pre-login funnel | Anonymous ID có policy |
| Join checkout qua user_id | Nối nhầm các checkout | Dùng checkout_id/business key |
| `result_count` bắt tại search submit | Field chưa biết tại trigger | Results-loaded event riêng |
| `booking_confirmed` phát ở frontend | Ghi false positive khi API lỗi | Server source authoritative |
| Retry cấp event_id mới | Đếm trùng | Idempotent logical ID |
| Dedupe mọi lần xem theo user | Mất hành vi lặp thực | Phân biệt event occurrence và metric grain |
| Hai payload khác nhau trùng ID nhưng vẫn giữ tùy tiện | Che integrity issue | Quarantine, audit nguyên nhân |
| Log sự kiện VND lẫn USD vào `amount` | Sai doanh thu | Currency + unit + normalization |
| Dùng received time như occurred time | Sai trình tự/attribution | Phân biệt event/ingest timestamps |
| Tự nối missing qua 0 | Bóp méo tỷ lệ | Quarantine/unknown, không mặc định 0 |
| Chỉ QA schema, không QA semantic | Event hợp lệ về kiểu nhưng sai nghiệp vụ | Cross-event/state-machine checks |
| Chỉ nhìn volume tổng | Không thấy một platform gãy | Monitor event×version×platform |
| Bỏ v1 ngay khi deploy v2 | Mất log app cũ/historical | Dual-read, deprecation theo adoption |
| Dual-emit hai version cùng logical booking | Double count | Shared transition ID, dedupe |
| Cho free-text chứa thông tin nhạy cảm | Rủi ro quyền riêng tư | Allowlist/data minimization |
| Mở rộng enum mà không hỏi consumer | Báo cáo `CASE` bỏ lọt | Consumer contract tests |
| Dùng số event làm số user | Đếm lặp nhiều session | Chốt grain và dedupe theo mục tiêu |

## 20. Bài tập thực hành

### Đề bài

Sử dụng **duy nhất các hợp đồng giả định và 11 lượt nhận log** trong bài. Không cần dữ liệu ngoài. Trả lời bằng lập luận hoặc chạy Python đã cung cấp; không quy các ví dụ thành dữ liệu hệ thống thật.

1. Phân biệt `event_name`, `schema_version` và `app_version`; vì sao không được dùng thay nhau?
2. Viết tên `snake_case` theo nghiệp vụ cho hành động **khách đã gửi tìm kiếm**, **checkout state được tạo** và **booking confirmed ở backend**.
3. Tại sao `blue_button_clicked` không phù hợp làm tên canonical cho hành động bắt đầu checkout?
4. Một khách mở listing qua đường link trực tiếp, không có `search_id`. `rental_listing_viewed` có phải invalid theo contract v1 không?
5. Liệt kê ít nhất **sáu field envelope required** trong ví dụ và nêu công dụng của hai field.
6. `identity` chỉ có `anonymous_id="anon_003"`, chưa có `user_id`. Payload có thỏa điều kiện identity ở bài không?
7. Một event client không có `session_id` nhưng có `user_id`. Có hợp lệ theo quy tắc context ở đây không?
8. Tại sao `received_at` phải do collector gắn, và `occurred_at` có thể khác?
9. Với `rental_search_submitted@1.0.0`, những property nào là required? `result_count` có nên required tại trigger này không?
10. Với `rental_checkout_started@1.0.0`, nêu ba property required và type của `quoted_total_vnd`.
11. `quoted_total_vnd="150000"` và `checkout_id=""` có hợp lệ không? Vì sao?
12. `coupon_applied` chưa có ở v1 nhưng xuất hiện optional ở v1.1. Có được coi mọi event v1 là `coupon_applied=false` không?
13. Với `rental_booking_confirmed@1.0.0`, liệt kê năm property required.
14. So sánh contract booking v1 và v2. Trường nào đổi tên/đơn vị và trường nào mới bắt buộc?
15. Theo chính sách version minh họa, sửa lỗi đánh máy trong mô tả, thêm optional property, và đổi type required lần lượt thuộc loại version nào?
16. Khi nào đổi **event name mới** hợp lý hơn chỉ đổi schema version?
17. Vì sao `confirmed_amount_minor=12500` với `currency_code="USD"` không được cộng trực tiếp với 150.000 VND?
18. Trong bộ log, có bao nhiêu **raw deliveries**, **logical events**, checkout starts và booking confirmations?
19. Lần nhận lại cùng `event_id` có được tính là booking thứ năm không?
20. Tính số checkout xác nhận trong **7 ngày** và tỷ lệ trên sáu lượt bắt đầu. `checkout_006` xử lý thế nào?
21. Tại sao `checkout_003` cần join bằng `checkout_id` hơn là chỉ bằng `user_id`?
22. Nếu client phát `rental_booking_confirmed` ngay khi hiện màn hình “đang xử lý”, có đúng trigger trong registry không?
23. Nếu một record v2 mang `currency_code="VND"` nhưng thiếu `confirmed_amount_minor`, phải làm gì?
24. Kể ba kiểm tra **ngoài JSON Schema** cần có trước khi tin một metric funnel.
25. Mô tả cách migration v1→v2 tránh **double count** và bảo vệ consumer cũ.
26. Nêu ba property hoặc dạng dữ liệu **không nên gửi thẳng** trong event vì rủi ro privacy/security, cùng cách thay thế.
27. Viết một **event change request** ngắn: “Muốn thêm `entry_surface="qr_code"`”; nêu owner, version, consumer check và test cần làm.
28. Viết đoạn kết luận 5–7 câu cho stakeholder giải thích vì sao việc đặt tên nhất quán và required property theo version là điều kiện để tin dashboard.

### Gợi ý tự đối chiếu và đáp án

1. `event_name` mô tả **sự thật nghiệp vụ**; `schema_version` khóa contract của payload; `app_version` là bản phần mềm phát. Một app version có thể phát nhiều event versions.
2. `rental_search_submitted`, `rental_checkout_started`, `rental_booking_confirmed`.
3. Tên phụ thuộc UI, không bảo đảm checkout state được tạo, dễ gãy khi đổi nút; tên canonical cần mô tả nghiệp vụ.
4. **Không.** `search_id` optional khi khách vào bằng deep link; `listing_id` và `entry_surface` mới là required.
5. Ví dụ `event_id`, `event_name`, `schema_version`, `occurred_at`, `received_at`, `source`, `environment`, `identity`, `context`, `properties`. `event_id` để dedupe, `schema_version` để chọn validator.
6. **Có**, vì tối thiểu một ID non-empty hợp lệ, không bắt `user_id` với khách chưa login.
7. **Không**, client cần `session_id` non-empty theo điều kiện bài, dù `user_id` đã có.
8. `received_at` phản ánh lúc collector thật nhận, không được client thao túng; `occurred_at` phản ánh lúc hành vi xảy ra, có thể đến trễ do offline/retry.
9. `search_id`, `pickup_date`, `return_date`, `region_code`. `result_count` chưa biết tại submit, nên cần event kết quả hoặc trigger khác.
10. `checkout_id` string non-empty, `listing_id` string non-empty, `quoted_total_vnd` integer ≥0, đơn vị VND nguyên.
11. **Không**: money sai type; ID rỗng. Key có mặt chưa đủ để valid.
12. **Không.** Missing là chưa ghi nhận/không biết, không tự là false.
13. `booking_id`, `checkout_id`, `listing_id`, `confirmed_total_vnd`, `confirmation_method`.
14. V1 có `confirmed_total_vnd` integer VND; v2 dùng `confirmed_amount_minor` và `currency_code`, cả hai required, unit phụ thuộc ISO currency. Các khóa booking/checkout/listing, confirmation_method giữ nghĩa.
15. **PATCH** khi tài liệu không đổi contract; **MINOR** khi thêm optional tương thích; **MAJOR** khi đổi required/type/unit.
16. Khi **semantic trigger/bản chất sự thật nghiệp vụ đổi**, ví dụ click được gọi nhầm là confirmed; nếu chỉ đổi thuộc tính của cùng fact thì version.
17. USD minor unit 12.500 = **125,00 USD**; không thể cộng với VND nguyên nếu chưa có tỷ giá, thời điểm đổi và đơn vị chuẩn.
18. **11 raw**, **10 logical**, **6 checkout starts**, **4 confirmations**.
19. **Không.** Cùng logical `event_id`, chỉ là retry nhận log.
20. **3** trong 7 ngày, tỷ lệ **3/6=50%** theo checkout. `checkout_006` confirmed sau 8 ngày, ngoài horizon.
21. Checkout start có thể anonymous, confirmation có user_id; `checkout_id` nối cùng nghiệp vụ và tránh nhầm khi user có nhiều checkout.
22. **Không.** Registry yêu cầu backend confirmed state, không phải frontend loading.
23. **Invalid v2**; không tự gán 0 hay đọc bằng v1. Quarantine/giám sát và sửa producer, theo policy đã đăng ký.
24. Ví dụ xác minh `checkout_id` tồn tại, booking/checkout cùng listing, thứ tự thời gian, uniqueness transition, amount thực/currency, nhãn đã đủ 7 ngày.
25. **Dual-read** v1/v2, normalize canonical, giữ version raw, dedupe bằng `event_id`/business transition, theo dõi adoption, chỉ retire v1 khi producer/consumer đã sẵn sàng.
26. Email/số điện thoại/thẻ/OTP/raw error; thay bằng ID được phép, region code hoặc failure_code allowlist; có consent/retention/access theo chính sách.
27. Yêu cầu nêu owner của listing view, trigger giữ nguyên, thêm enum `qr_code`; kiểm consumer exhaustive switch, registry/schema version phù hợp (có thể breaking); thử valid/invalid payload, fallback của các dashboard và rollout monitor.
28. Ví dụ: “Event name là cách các đội thống nhất **hành động nào đã thật sự xảy ra**, không phụ thuộc tên nút giao diện. Mỗi event phải có trigger, ID và timestamp rõ để tránh thiếu/trùng. Các property bắt buộc theo **event_name + schema_version** giữ khóa checkout/booking và type tiền không mơ hồ. Khi đổi unit hay required field, cần một breaking-version plan cùng consumer migration. Trong bộ log giả định, 11 lần nhận chỉ có 10 logical events và 3/6 checkout được xác nhận trong bảy ngày. Nếu bỏ version hoặc dedupe, dashboard có thể báo sai dù dữ liệu vẫn được gửi. Cần validation, monitoring và privacy review trước khi dùng kết quả cho quyết định sản phẩm.”

## 21. Checklist nghiệm thu một event contract

- [ ] `event_name` mô tả một **sự thật nghiệp vụ rõ**, không bám tên nút/color/UI.
- [ ] Tên theo chuẩn được chọn, không trộn camelCase/snake_case tùy tiện.
- [ ] Có business owner và producer owner.
- [ ] Có mô tả **khi nào phát/khi nào không phát**.
- [ ] Có source of truth, client/server authoritative hợp lý.
- [ ] Có `event_id` ổn định qua retry và quy tắc dedupe.
- [ ] Có `event_name`, `schema_version` trong envelope.
- [ ] Có `occurred_at` và `received_at` với ngữ nghĩa/thời gian rõ.
- [ ] Có `environment` để tách staging và production.
- [ ] Identity rule rõ cho anonymous/logged-in, không đòi user ID không thể có.
- [ ] Context client/server có ràng buộc session/platform phù hợp.
- [ ] Danh sách **required, optional, conditionally required** theo **đúng version**.
- [ ] Mỗi property có type, đơn vị, enum, phạm vi và nguồn sự thật.
- [ ] Không bắt field chỉ biết **sau** trigger.
- [ ] Missing/null/0/empty string được định nghĩa tách biệt.
- [ ] ID join (checkout, booking, attempt, listing) có phạm vi uniqueness rõ.
- [ ] Tiền có loại currency và **minor units** khi cần; không trộn đơn vị.
- [ ] Thay đổi required/type/unit/semantics được đánh giá breaking.
- [ ] Thêm optional field không khiến lịch sử thiếu field bị hiểu thành false.
- [ ] Version change có thông báo consumer, dual-read/compatibility và deprecation plan.
- [ ] Không dual-emit cùng logical fact gây double count.
- [ ] JSON Schema hoặc validator tương đương có positive/negative fixtures.
- [ ] Có kiểm cross-event, state transition, event-time order và orphan rate.
- [ ] Invalid record được quarantine/giám sát, không âm thầm thành 0.
- [ ] Version adoption/unknown-version/missing rate được theo dõi theo platform.
- [ ] Raw/normalized layer có lineage rõ, không rewrite lịch sử không dấu vết.
- [ ] Không chứa raw PII, thẻ, token hoặc message không kiểm soát.
- [ ] Privacy/security/retention và consumer access được phê duyệt.
- [ ] Có metric contract sử dụng đúng grain, attribution window và nhãn trưởng thành.
- [ ] Đã kiểm một ví dụ event từ client tới server và dashboard cuối.
- [ ] Đã ghi hạn chế dữ liệu và những giả định chưa xác minh.
- [ ] Bài/đoạn code ví dụ không được trình bày như dữ liệu thực tế hoặc policy production.

**Ghi nhớ:** tên sự kiện phải ổn định vì nó đại diện cho **một sự thật của sản phẩm**. Một schema version phải xác định đầy đủ **những thuộc tính nào bắt buộc, kiểu/đơn vị của chúng và điều kiện hợp lệ**, đồng thời bảo vệ consumer khỏi thay đổi ngầm. Nếu tracking mất khóa nối, ghi sai timestamp, trộn tiền tệ hoặc coi retry là một hành động mới, dashboard có thể sai ngay cả khi lượng log lớn và truy vấn chạy nhanh. Hãy quản lý **event name + schema version + validation + identity + privacy + migration** như một hợp đồng dữ liệu được kiểm thử trước khi dùng số liệu để phân tích, kiểm định hay khuyến nghị kinh doanh.
