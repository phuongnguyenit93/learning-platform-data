# Default value review

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **default value review (rà soát giá trị mặc định)** trong hoạt động **tối thiểu hóa dữ liệu khi thu thập**; nhận diện những giá trị, tùy chọn và hành vi thu thập tự xảy ra ngay cả khi người dùng chưa chủ động cung cấp hoặc lựa chọn.
- Phân biệt **giá trị mặc định ở giao diện**, **giá trị được suy diễn ở backend**, **default ở database**, **thiết lập SDK**, **default của integration** và **giá trị khởi tạo từ hồ sơ đã có**.
- Phân tích tác động của default đối với **mục đích xử lý, tính cần thiết, chất lượng dữ liệu, khả năng chứng minh lựa chọn và quyền riêng tư**, đặc biệt khi liên quan dữ liệu cá nhân hoặc dữ liệu có mức phân loại cao.
- Phân biệt rõ **không gửi trường**, **gửi `null`**, **chuỗi rỗng**, **`false`**, **`0`**, **giá trị hệ thống suy ra** và **lựa chọn được người dùng xác nhận**.
- Xây dựng ma trận rà soát theo trường, nguồn mặc định, đường lưu và truyền, người nhận, retention, phương án thay thế, owner và bằng chứng kiểm thử.
- Áp dụng biện pháp **thu thập đúng mức cần**, không tự bật tracking/chia sẻ ngoài nhu cầu, không ghi dữ liệu thừa vào log, không nhân bản production data sang test, kiểm soát masking, retention và xóa.
- Thiết kế bài kiểm thử chứng minh rằng **khi người dùng không làm gì**, hệ thống không âm thầm tạo hoặc gửi thêm dữ liệu cá nhân vượt mục đích đã xác định.

## 1. Default value review là gì?

**Default value review** là việc rà soát có chủ đích những **giá trị, lựa chọn, cấu hình hoặc hành vi mà hệ thống tự áp dụng khi không nhận được chỉ dẫn rõ ràng**, để xác minh chúng cần thiết, phù hợp mục đích và không làm gia tăng thu thập, sử dụng, lưu giữ hay chia sẻ dữ liệu ngoài phạm vi.

Ví dụ một biểu mẫu giao hàng có trường “Ghi chú cho người giao” được tự điền `Gọi trước khi giao; để hàng ở cửa`. Khi người mua chỉ nhấn “Đặt hàng”, backend có thể coi đó là lời dặn do họ cung cấp, lưu lâu dài và chuyển sang đối tác vận chuyển. Nhưng người mua **chưa chắc đã đọc hoặc đồng ý với nội dung ấy**. Một default tưởng như vô hại có thể biến thành dữ liệu nghiệp vụ sai và bản sao không cần thiết ở nhiều hệ thống.

Tương tự, một thư viện analytics được cài với chế độ tự ghi mọi lần mở trang có thể phát sinh mã thiết bị, địa chỉ IP, URL và chuỗi hành vi **ngay khi ứng dụng khởi chạy**, dù biểu mẫu không có bất kỳ trường nào về tracking.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, default value review là một phần của **data minimization tại thời điểm thu thập**. Đích đến không phải “cấm tất cả giá trị mặc định”, mà là **chỉ giữ những default phục vụ mục đích đã được xác định và xử lý đúng ngữ nghĩa**, có kiểm soát từ UI đến database, API, log, bản sao, retention và xóa.

> **Câu hỏi cốt lõi:** Nếu người dùng không nhập hoặc không chọn gì, hệ thống tự tạo, thu, suy ra, truyền và giữ lại những thông tin nào? Từng hành vi đó có thực sự cần cho mục đích được phép hay không?

### 1.1. Default value là gì, xét dưới góc độ quản trị dữ liệu?

Một default có thể là:

- **Giá trị nhìn thấy trước:** quốc gia giao hàng đã chọn, ô ghi chú đã có nội dung, checkbox đã đánh dấu.
- **Giá trị không hiện trên UI:** tham số `marketing_opt_in=true` được frontend gửi hoặc backend tự gán khi trường vắng mặt.
- **Giá trị do hệ thống suy ra:** khu vực ước tính từ địa chỉ IP, thiết bị, vị trí, ngôn ngữ hoặc hồ sơ hiện có.
- **Default từ schema/DB:** `DEFAULT 'UNKNOWN'`, `DEFAULT false`, thời gian tự ghi hay trạng thái mặc định.
- **Hành vi của SDK:** tự thu URL, screen name, IP, user agent, device identifier hoặc nội dung form.
- **Mặc định của quy trình:** tạo file export toàn bộ trường, bật logging request body, giữ event vô thời hạn hoặc đồng bộ mọi bản ghi sang kho phân tích.
- **Mặc định chia sẻ:** mọi đối tác đăng ký một event, mọi nhân viên có quyền export, hoặc copy toàn bộ object giữa service.

Từ “default” vì thế phải được đánh giá rộng hơn một thuộc tính `defaultValue` trong mã giao diện.

### 1.2. Một giá trị hợp lệ về cú pháp vẫn có thể không cần thiết

Trường `birth_date` có thể đúng định dạng ISO, nhưng nếu mục đích duy nhất là giao hàng thông thường, việc tự tạo hoặc yêu cầu ngày sinh cần được xem xét độc lập. Tương tự, việc ghi `phone=""` hoặc `location=0,0` để “đủ schema” có thể làm mất khả năng phân biệt dữ liệu thực và dữ liệu hệ thống tự gán.

**Data validation hỏi giá trị có hợp lệ hay không. Data minimization hỏi có cần thu và giữ giá trị đó không. Default value review phải trả lời cả hai.**

## 2. Vì sao default có thể làm tăng rủi ro dữ liệu?

Một default không phù hợp có thể tạo ba loại hậu quả cùng lúc:

1. **Thu thập thừa:** hệ thống lưu trường không cần để hoàn thành chức năng đã mô tả.
2. **Làm sai ý nghĩa dữ liệu:** hệ thống biểu diễn một lựa chọn chưa xảy ra như thể người dùng đã khẳng định hoặc từ chối.
3. **Nhân rộng ngoài ý muốn:** giá trị giả định trở thành thuộc tính trong database, API, event, log, BI, backup và bản gửi cho đối tác.

Ví dụ, `newsletter=true` ở backend có thể làm một tài khoản mới bị ghi nhận “đã chọn nhận tin”, trong khi giao diện không hỏi. Vấn đề không chỉ là một boolean: quy trình tiếp thị, event analytics, danh sách nhà cung cấp gửi thư và bản sao export có thể dựa vào giá trị này.

Ngược lại, một default như `retry_count=0` là trạng thái kỹ thuật thường cần thiết để chạy job; mặc định này **không nhất thiết là thu thập dữ liệu cá nhân**. Cần đánh giá theo **loại trường, mục đích, ngữ nghĩa và hệ quả**, chứ không áp một quy tắc cứng cho mọi default.

### 2.1. Lựa chọn “không hành động” không giống lựa chọn khẳng định

Một checkbox chưa được người dùng tương tác có thể ở trạng thái **chưa lựa chọn**, dù UI biểu diễn nó là `false`. Nếu hệ thống cần chứng minh một hành động khẳng định có giá trị theo quy định áp dụng, một cờ được backend tự điền không phải bằng chứng của hành động đó.

Không thể kết luận chung rằng mọi hoạt động xử lý dữ liệu đều cần sự đồng ý, hoặc chỉ cần checkbox là đủ: **điều kiện xử lý phụ thuộc mục đích, khung pháp lý và hoàn cảnh cụ thể**. Về mặt kỹ thuật, phải tách **hành động có thể chứng minh** khỏi **giá trị do hệ thống tạo ra**.

### 2.2. Chi phí và tác động của default không phù hợp

| Hệ quả | Ví dụ | Điều cần làm rõ |
|---|---|---|
| **Riêng tư và quyền lợi cá nhân** | Tracking hoặc chia sẻ thêm dữ liệu khi chưa xác định điều kiện | Mục đích, mức độ nhận diện, nơi nhận và căn cứ xử lý phù hợp |
| **Chất lượng dữ liệu** | Địa chỉ mặc định bị coi là địa chỉ thật | Giá trị có được xác nhận không, cơ chế sửa và kiểm tra? |
| **Độ tin cậy quyết định** | `marketing_opt_in=false` bị coi là người dùng đã chủ động từ chối | Nguồn lựa chọn có được ghi tách biệt không? |
| **Bề mặt tấn công** | Auto-capture cả URL chứa token | SDK, collector, log và vendor có nhận dữ liệu thừa không? |
| **Chi phí vận hành** | Các bản sao lưu và export chứa trường không cần | Retention, khối lượng phải rà soát/xóa và chi phí sự cố |
| **Khả năng giải trình** | Không biết ai đặt default, từ phiên bản nào | Owner, policy, change history và test chứng minh |

Mức tổn thất, chế tài hoặc nghĩa vụ pháp lý **không thể tự suy từ một default**; phải đánh giá tình huống và quy định áp dụng. Những giá trị ở trên mô tả đường rủi ro để nhóm phụ trách kiểm tra.

## 3. Các nguồn giá trị mặc định cần rà soát

| Lớp | Ví dụ default | Rủi ro cần hỏi |
|---|---|---|
| **Biểu mẫu UI** | Chọn sẵn “Lưu địa chỉ”, ghi chú tự điền | Người dùng có biết và có ý định cung cấp dữ liệu không? |
| **Autofill/profile** | Tự điền số điện thoại, địa chỉ lần trước | Dữ liệu cũ có còn phù hợp với người nhận và đơn hiện tại không? |
| **Ứng dụng mobile/web** | Tự lấy GPS, ID quảng cáo hoặc thông tin thiết bị | Có cần độ chính xác và mức theo dõi ấy cho tính năng không? |
| **API client** | Không nhập nhưng SDK gửi `include_full_profile=true` | Contract có vô tình mở rộng phạm vi gửi dữ liệu không? |
| **Backend DTO/model** | `newsletter=true`, `share_with_partner=true` | Người dùng có thực sự chọn, hay backend đã tự tạo trạng thái? |
| **Database/schema** | `DEFAULT 'UNKNOWN'` hoặc `DEFAULT CURRENT_TIMESTAMP` | Có làm mất nguồn gốc giá trị hoặc tạo bản ghi thừa không? |
| **Event/analytics** | Auto-track mọi screen, URL và property | Consumer có cần toàn bộ payload để trả lời mục đích không? |
| **Log/tracing** | Bật raw request/response trong debug | Có tạo bản sao personal data/secret ngoài mục đích không? |
| **ETL/BI** | `SELECT *` hoặc đồng bộ mọi cột | Báo cáo có cần nhận dữ liệu định danh không? |
| **Export/integration** | Mọi trường tự đưa vào CSV hoặc gửi đối tác | Phạm vi trường, bản ghi và người nhận đã được duyệt chưa? |
| **Retention/backup** | Giữ vô hạn, bật snapshot mặc định | Thời hạn, số bản và quyền phục hồi có phù hợp không? |
| **Staging/test** | Tự lấy database production để tạo fixture | Có thể dùng synthetic data hoặc tập được biến đổi có kiểm chứng không? |

### 3.1. Default nằm ngoài code nghiệp vụ cũng phải được kiểm tra

Có những default do hạ tầng hoặc nhà cung cấp đặt ra, chẳng hạn retention của log collector, chế độ capture của SDK, header được proxy ghi, vùng lưu tạm của batch job hoặc quyền mặc định của object storage.

Nhóm kỹ thuật cần kiểm tra **giá trị thực đang áp dụng** theo phiên bản và môi trường, không chỉ dựa vào tài liệu giới thiệu hoặc một dòng comment. Sau khi nâng cấp SDK, cấu hình mặc định có thể thay đổi; phải có trigger rà soát lại.

### 3.2. Không phải giá trị tự động nào cũng nên bị xóa

Các trường như `created_at`, `request_id`, `retry_count` hoặc trạng thái xử lý ban đầu có thể phục vụ tính toàn vẹn, hỗ trợ, điều phối và an ninh. Review cần xác định:

- Có **mục đích nghiệp vụ hoặc kỹ thuật** rõ ràng không?
- Giá trị có mô tả đúng một sự kiện hệ thống không?
- Có thể giữ ở phạm vi hệ thống thay vì gắn với cá nhân trong thời gian dài không?
- Có cần truyền tới mọi consumer hay chỉ một số thành phần?
- Retention và quyền đã phù hợp chưa?

Mục tiêu là **loại bỏ default không cần hoặc sai nghĩa**, không phải bỏ các giá trị kỹ thuật quan trọng cho hệ thống vận hành an toàn.

## 4. Phân biệt rõ missing, null, empty, false và giá trị mặc định

Đây là phần quan trọng nhất khi thiết kế API, schema và biên nhận lựa chọn.

| Trạng thái | Ví dụ JSON/DB | Có thể biểu thị | Lỗi diễn giải thường gặp |
|---|---|---|---|
| **Missing/absent** | Không có key `delivery_note` | Client không cung cấp trường đó | Backend tự tạo ghi chú rồi lưu như người dùng nhập |
| **Explicit null** | `"delivery_note": null` | Client chủ động gửi null; nghĩa cụ thể tùy contract | Coi null luôn giống missing hoặc luôn có nghĩa “xóa” |
| **Empty string** | `"delivery_note": ""` | Người dùng xóa nội dung hoặc client gửi rỗng | Lưu giá trị rỗng và phát event như có dữ liệu thật |
| **False** | `"save_address": false` | Giá trị boolean false, có thể do UI, client hay backend tạo | Coi false là bằng chứng người dùng chủ động từ chối |
| **Zero** | `"quantity": 0` | Giá trị số 0 có ý nghĩa riêng | Logic truthy/falsy làm mất 0 hoặc thay bằng default |
| **Sentinel** | `"address": "UNKNOWN"` | Giá trị giả để lấp khoảng trống | Đồng bộ sang hệ thống khác như địa chỉ thực |
| **Derived/inferred** | `region=...` từ IP | Giá trị do hệ thống ước lượng | Ghi như dữ liệu do người dùng xác nhận |
| **Confirmed** | Người dùng chọn và xác nhận | Lựa chọn hoặc dữ liệu có dấu vết tương ứng | Không phân biệt với giá trị được prefill |

**Không có quy tắc thống nhất rằng `null` luôn có nghĩa “không thu thập” hoặc “hãy xóa”.** Ý nghĩa phải được quy định trong API contract và khác nhau theo thao tác CREATE, PATCH, REPLACE hay quy trình nghiệp vụ.

### 4.1. Trạng thái ba chiều khi cần chứng minh lựa chọn

Đối với một tùy chọn như nhận tin tiếp thị, có thể cần phân biệt:

- `UNSET`: chưa có lựa chọn được ghi nhận.
- `OPTED_IN`: có hành động hoặc cơ sở xác nhận đáp ứng điều kiện áp dụng.
- `OPTED_OUT`: có lựa chọn từ chối/rút theo quy trình phù hợp.

Không tự biến `UNSET` thành `OPTED_IN` chỉ vì checkbox được chọn sẵn. `UNSET` cũng không đồng nghĩa đã có bằng chứng từ chối. Trong một số hệ thống, quyết định **không gửi thông tin tiếp thị** có thể dựa trên `UNSET` mà không cần tạo sự kiện `OPTED_OUT` giả.

Ví dụ enum mô tả trạng thái:

```text
MarketingPreference:
  UNSET        -- chưa ghi nhận lựa chọn có nguồn xác thực
  OPTED_IN     -- đã ghi nhận lựa chọn/căn cứ phù hợp
  OPTED_OUT    -- đã ghi nhận trạng thái không nhận hoặc rút
```

Đây là mô hình minh họa về **ngữ nghĩa dữ liệu**, không tự chứng minh đáp ứng mọi yêu cầu pháp luật. Các nghĩa vụ liên quan cần được đánh giá riêng.

### 4.2. PATCH khác CREATE

Đối với PATCH, thường nên phân biệt:

- **Trường không có trong request:** giữ nguyên dữ liệu hiện tại.
- **Trường có giá trị cụ thể:** cập nhật nếu hợp lệ và có quyền.
- **Trường `null`:** xử lý theo contract, có thể là yêu cầu xóa trường nếu được hỗ trợ, hoặc bị từ chối.

Nếu backend đọc một DTO có default `false` và chạy update mọi field, một PATCH chỉ đổi tên có thể vô tình xóa lựa chọn của người dùng ở trường khác. Ngược lại, nếu code dùng `if (value)` để xác định “đã gửi”, giá trị `false` và `0` có thể bị bỏ qua.

**Trạng thái có hiện diện trong payload hay không là một thuộc tính riêng với giá trị của trường.**

## 5. Bài kiểm tra default theo mục đích, dữ liệu và nguồn gốc

Mỗi default nên được đánh giá bằng một chuỗi câu hỏi nhất quán.

### 5.1. Xác định mục đích trước giá trị

Không bắt đầu từ câu “nên đặt checkbox là true hay false?”. Trước tiên hỏi:

1. **Mục đích xử lý:** tính năng này cần giải quyết vấn đề nào?
2. **Trường dữ liệu:** dữ liệu nào tối thiểu để thực hiện mục đích?
3. **Nguồn hợp lý:** dữ liệu nên do người dùng cung cấp, hệ thống sinh, nguồn đã có hay bên thứ ba?
4. **Default:** nếu không nhập, có cần gán giá trị không? Nếu có, giá trị có thể hiểu nhầm là lựa chọn thực không?
5. **Quyền/điều kiện xử lý:** việc tự thu, sử dụng hoặc chia sẻ cần được đánh giá theo chính sách và quy định nào?
6. **Luồng downstream:** default đó được gửi tới database, event, log, BI, vendor và backup nào?
7. **Vòng đời:** khi nào hết mục đích, sửa/xóa ở đâu, xử lý bản sao ra sao?

### 5.2. Ma trận rà soát thực tế

| Field/hành vi | Default hiện tại | Mục đích hợp lệ cần xác minh | Khuyến nghị để review |
|---|---|---|---|
| `delivery_note` | “Gọi trước khi giao” | Chỉ khi người mua cần thêm chỉ dẫn | Để trống, gợi ý qua placeholder; chỉ gửi khi có nội dung thực |
| `save_address` | `true` | Lưu địa chỉ cho những lần mua sau | Không tự bật nếu không cần; phân biệt dùng cho đơn hiện tại với lưu vào hồ sơ |
| `marketing_updates` | `true` | Gửi nội dung tiếp thị khi có điều kiện xử lý phù hợp | Không coi preset là lựa chọn khẳng định; ghi nguồn/trạng thái |
| `country_code` | Chọn trước theo vùng giao hàng | Tính phí hoặc định tuyến | Có thể preselect có điều kiện; hiển thị rõ, xác minh địa chỉ trước khi giao |
| `geo_location` | GPS chính xác tự thu khi vào checkout | Có thể chỉ cần địa chỉ giao hàng | Không tự thu vị trí chính xác; đánh giá nhu cầu và quyền truy cập |
| `analytics_auto_capture` | Bật toàn bộ screen/form | Đo lỗi checkout | Chỉ capture event và field cần thiết, xem điều kiện xử lý |
| `log_request_body` | `true` | Debug lỗi ứng dụng | Tắt raw-body logging mặc định; dùng request reference/error code |
| `partner_export_fields` | Mọi field của customer object | Điều phối giao hàng | Xây DTO tối thiểu theo mục đích và bên nhận |
| `raw_event_retention` | Không có hạn | Phân tích funnel | Xác định khoảng cần giữ theo mục đích, xử lý cả bản sao |
| `test_dataset` | Copy production | Kiểm thử hành vi phần mềm | Dùng synthetic data hoặc ngoại lệ được kiểm soát |

Bảng là **các tình huống minh họa**. Một trường có thể cần trong nghiệp vụ đặc thù, nhưng cần ghi nhận lý do thực tế và điều kiện áp dụng; không mặc định được giữ vì “đã có từ trước”.

### 5.3. Phân loại rủi ro của default

Một phương pháp đơn giản là ưu tiên review khi default:

- Tạo **dữ liệu cá nhân có thể nhận diện**, bí mật, vị trí chính xác hoặc suy luận nhạy cảm.
- Bật **chia sẻ hoặc theo dõi liên tục** khi người dùng chưa có hành động rõ.
- **Tồn tại lâu** hoặc đi qua nhiều bản sao/bên nhận.
- Có thể gây **sai nghĩa hoặc quyết định bất lợi** khi được hiểu như dữ liệu thật.
- Khó xóa/sửa hoặc thiếu khả năng truy vết nguồn.
- Được áp ở nhiều ứng dụng hay phiên bản, tạo tác động lan rộng.

Có thể dùng thang thấp/trung bình/cao do tổ chức định nghĩa, nhưng không biến các yếu tố trên thành “điểm pháp lý” hay thuật toán tự quyết định sự phù hợp.

## 6. Thiết kế UI: không để preset biến thành quyết định giả

### 6.1. Checkbox và switch

Một lựa chọn về lưu địa chỉ cho lần mua sau, gửi thêm dữ liệu hoặc dùng thông tin cho mục đích tùy chọn nên được thiết kế sao cho **trạng thái và hệ quả dễ hiểu**. Đối với hoạt động mà luật/quy trình đòi hỏi hành động khẳng định, không dựa vào ô được đánh dấu sẵn để suy ra sự xác nhận.

Việc đặt switch ở trạng thái off **không tự xác định căn cứ xử lý**, nhưng giúp tránh tạo tín hiệu “đã bật” không có hành động. Cần xem nghĩa vụ minh bạch, thông tin được cung cấp, khả năng thay đổi lựa chọn và điều kiện theo quy định áp dụng.

Ví dụ UI hợp lý về mặt kỹ thuật:

```text
[ ] Lưu địa chỉ này để dùng cho các đơn hàng sau
[ ] Nhận thông báo giới thiệu sản phẩm (tùy chọn)

Ghi chú giao hàng (tùy chọn)
[ Nhập chỉ dẫn nếu cần... ]
```

**Placeholder** nên là gợi ý giao diện, không phải giá trị của trường. Nếu người dùng không nhập ghi chú, backend không nên gửi chuỗi `"Nhập chỉ dẫn nếu cần..."` như dữ liệu nghiệp vụ.

### 6.2. Prefill từ hồ sơ cũ

Prefill có thể giúp giảm thời gian nhập, chẳng hạn chọn lại địa chỉ giao hàng đã lưu. Nhưng cần kiểm tra:

- Người dùng hiện tại có quyền sử dụng thông tin đó không?
- Địa chỉ cũ có còn đúng và phù hợp với người nhận lần này không?
- Trường hiển thị rõ để người dùng kiểm tra/sửa không?
- Hệ thống có vô tình ghi “người dùng xác nhận địa chỉ” chỉ vì họ không đụng vào form không?
- Dữ liệu đã lưu cho mục đích trước có được dùng lại cho mục đích mới phù hợp không?
- Khi người dùng muốn chọn địa chỉ khác, có bị tự khôi phục default ở backend hoặc sau refresh không?

**Prefill khác với auto-save.** Có thể dùng giá trị đã lưu để hiển thị, nhưng việc **lưu một bản sao mới** phải được xem xét riêng.

### 6.3. Dropdown và giá trị tự chọn

Một trường quốc gia/khu vực có thể được chọn trước theo quốc gia bán hàng hoặc cấu hình shop. Điều đó có thể là default **hợp lý** để tính phí hoặc hướng dẫn người dùng, nếu hiển thị minh bạch và được xác nhận khi cần.

Nhưng không nên dùng giá trị mặc định `Vietnam` làm bằng chứng người nhận đang ở Việt Nam, nếu người dùng chưa kiểm tra. Những giá trị sai có thể gây phí vận chuyển, thuế hoặc điều phối sai.

### 6.4. Location, camera và dữ liệu thiết bị

Nếu chỉ cần địa chỉ giao hàng, không tự bật thu GPS độ chính xác cao và lưu lịch sử di chuyển. Nếu tính năng cần một tọa độ tại thời điểm người dùng yêu cầu, xác định **độ chính xác, thời điểm, số lần, quyền truy cập, cách thoát và thời gian giữ**.

Tương tự, truy cập camera, danh bạ, microphone, clipboard hoặc nhận dạng thiết bị phải có mục đích và tương tác phù hợp; không mặc định thu toàn bộ vì SDK cung cấp API thuận tiện.

## 7. Backend và API: chỉ lưu những gì thực sự được gửi hoặc được phép suy ra

### 7.1. Tránh default “thuận tay” trong DTO

Ví dụ một DTO được khởi tạo mặc định:

```text
marketingUpdates = true
saveAddress = true
deliveryNote = "Call before delivery"
```

Nếu client không gửi các trường, backend vẫn có thể persist và phát event chứa những giá trị trên. Đây là **hành vi sản sinh dữ liệu ở server**, không phải dữ liệu do người dùng lựa chọn.

Đối với trường tùy chọn không cần thiết cho mục đích xử lý hiện tại, một thiết kế khác là **không nhận trường khi không được gửi**, hoặc lưu trạng thái không chọn trong phạm vi cần thiết. Nếu hệ thống cần default nghiệp vụ, phải ghi provenance phù hợp, ví dụ `source=SYSTEM_DEFAULT`, không đánh đồng với `source=USER_CONFIRMED`.

### 7.2. Ví dụ payload tối thiểu

Giả sử người dùng chỉ nhập thông tin cần cho giao hàng. Payload có thể là:

```json
{
  "order_ref": "TEST-ORDER-031",
  "recipient_name": "Nguoi Nhan Gia Lap",
  "recipient_phone": "0900000000",
  "delivery_address": "Dia chi gia lap"
}
```

Không cần tự thêm `birth_date`, `gps_coordinates`, `marketing_updates` hoặc `delivery_note` nếu chúng không phục vụ mục đích đã xác định. Tên, số điện thoại và địa chỉ trong ví dụ là **giá trị giả lập**, không phải dữ liệu thực.

Nếu hệ thống cần xử lý marketing preference, nên có contract **riêng hoặc trường rõ về ý nghĩa**, điều kiện xử lý và nguồn lựa chọn. Không để hàm tạo đơn hàng tự quyết định người dùng đã chọn nhận tin.

### 7.3. Kiểm tra sự hiện diện của field

Trong một API JSON, có thể minh họa như sau:

```java
// Mã minh họa nguyên tắc presence check; chưa phải controller đầy đủ.
boolean noteProvided = payload.has("delivery_note");
if (noteProvided && !payload.get("delivery_note").isNull()) {
    String note = payload.get("delivery_note").asText();
    if (!note.isBlank()) {
        // Validate độ dài/nội dung và chỉ dùng trong purpose được phép.
        shippingCommand.setDeliveryNote(note);
    }
}

// Không tự gán ghi chú khi request không cung cấp.
// Không log raw payload hoặc dữ liệu liên hệ chỉ để debug.
```

Ví dụ này không thay thế validation, authorization, kiểm tra kiểu dữ liệu và error handling. Việc chấp nhận `null` hay chuỗi rỗng phải được mô tả trong API contract; không biến sự thiếu trường thành một lựa chọn hoặc yêu cầu xóa có hậu quả lớn.

### 7.4. Không dùng truthy/falsy để phát hiện field

Một mẫu dễ sai:

```javascript
// Sai nếu cần phân biệt missing với 0, false và chuỗi rỗng:
const quantity = input.quantity || 1;

// Kiểm tra riêng field có xuất hiện hay không:
const quantityProvided =
  Object.prototype.hasOwnProperty.call(input, "quantity");

if (quantityProvided) {
  // Validate 0 có hợp lệ không theo nghiệp vụ, không âm thầm đổi thành 1.
}
```

`input.quantity || 1` sẽ biến `0` thành `1`. `input.preference || true` sẽ biến `false` thành `true`. Trong các nghiệp vụ liên quan lựa chọn và quyền riêng tư, lỗi kiểu này có thể trực tiếp làm sai trạng thái.

### 7.5. Allowlist thay vì sao chép nguyên object

Nếu frontend gửi một object `customer` có hàng chục field, backend không nên tự đưa toàn bộ sang Shipping API. Ưu tiên DTO rõ về **bộ trường được phép**:

```text
ShippingRequest:
    shipment_ref
    recipient_name
    recipient_phone
    delivery_address

Không đưa theo mặc định:
    date_of_birth
    marketing_preferences
    browsing_history
    raw_device_identifiers
    support_notes_unrelated_to_delivery
```

**Không nhận một field không đồng nghĩa không bảo vệ field đó ở hệ khác.** Database nguồn, cache, log và export vẫn cần phân loại/kiểm soát theo dữ liệu đang giữ.

## 8. Database default, schema migration và dữ liệu lịch sử

### 8.1. Default ở database có thể che mất nguồn dữ liệu

Ví dụ:

```sql
-- Mẫu dễ mất phân biệt: false có thể đến từ người dùng hoặc từ DB.
CREATE TABLE customer_preferences (
    customer_id VARCHAR(64) PRIMARY KEY,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);
```

Cấu trúc trên có thể hữu ích nếu chỉ cần boolean quyết định **có được xử lý hay không** theo một chính sách cụ thể, nhưng không đủ nếu hệ thống cần phân biệt **chưa có lựa chọn**, **đã chủ động từ chối** và **đã lựa chọn nhận tin**.

Một cách khác có thể là dùng trạng thái `UNSET`, `OPTED_IN`, `OPTED_OUT` cùng metadata nguồn/thời điểm được quản trị phù hợp. Không phải mọi hệ thống cần lưu toàn bộ click history để làm bằng chứng; chỉ thu thông tin cần thiết theo nghĩa vụ và mục đích.

### 8.2. Sentinel như “UNKNOWN” có vấn đề gì?

Các chuỗi `"UNKNOWN"`, `"N/A"`, `"0000000000"` hoặc địa chỉ `"Default Address"` dễ đi vào báo cáo và hệ thống downstream như giá trị thật. Chúng cũng làm khó việc phân biệt **dữ liệu thiếu** với **dữ liệu giả để kiểm thử**.

Nếu một trường chưa được cung cấp, nên dùng cách mô hình hóa thiếu dữ liệu **có ngữ nghĩa rõ** trong schema/API. Không sử dụng một giá trị giả giống dữ liệu thật khi điều đó có thể kích hoạt vận chuyển, liên hệ, gửi thông báo hoặc chia sẻ ngoài ý muốn.

### 8.3. Migration có thể tạo lượng lớn dữ liệu mặc định

Thêm cột mới với `DEFAULT 'YES'` hoặc backfill một giá trị trên toàn bộ user cũ có thể **tạo ra hàng triệu trạng thái mới** mà không có lựa chọn tương ứng. Cần phân biệt:

- Default cho **bản ghi mới**.
- Backfill cho **bản ghi lịch sử**.
- Cách diễn giải giá trị thiếu trước khi migration.
- Cách giữ hoặc khôi phục trạng thái khi rollback.
- Các consumer đang hiểu default theo ngữ nghĩa nào.

Ví dụ một migration chuyển mọi `NULL` thành `false` có thể phù hợp với logic “không thực hiện hoạt động khi không có điều kiện”, nhưng **không tự biến trạng thái ấy thành bằng chứng người dùng đã từ chối**. Quy trình cần kiểm tra tác động vào analytics, consent/preference record và đối tác.

### 8.4. Không dùng `NOT NULL` để ép thu dữ liệu không cần

Một trường `birth_date NOT NULL` sẽ buộc client cung cấp ngày sinh hoặc tự tạo dữ liệu giả, kể cả khi chức năng không cần. Schema không nên áp ràng buộc “bắt buộc” chỉ vì nhóm kỹ thuật muốn đơn giản hóa validation.

Ràng buộc database phải phản ánh **quy tắc nghiệp vụ đã được phê duyệt**. Đối với một bước xử lý thật sự cần thông tin, có thể yêu cầu tại **thời điểm sử dụng**, thay vì thu sớm trong luồng không liên quan.

## 9. Tracking SDK, logs và default capture

### 9.1. Analytics có thể thu dữ liệu trước khi gửi form

Một SDK tự động capture thường có thể nhận đường dẫn, thiết bị, thời điểm, ID phiên, thông tin mạng và hành vi. Những dấu vết này có thể là dữ liệu cá nhân khi có khả năng liên kết tới người cụ thể, dù không chứa họ tên trong payload.

Khi review:

- Xác định **event nào thực sự cần** để trả lời câu hỏi đo lường.
- Kiểm tra cấu hình auto-capture, page URL/query, form values, screen recording, device identifier và các trường mặc định.
- Kiểm tra SDK phát event **khi tải ứng dụng** hay chỉ khi điều kiện xử lý đã được xác định và được phép.
- Review cả SDK bên thứ ba, plugin quan sát và server-side collector.
- Kiểm tra retention của raw event và nơi đã truyền, không chỉ dashboard tổng hợp.

Nếu mục đích chỉ là “tỷ lệ lỗi checkout theo phiên bản app”, không nhất thiết cần raw search query, tên, email hay lịch sử hành vi xuyên nhiều tháng.

### 9.2. Debug logging là một default cần kiểm tra

Ví dụ cấu hình tự ghi raw request trên mọi lỗi:

```text
DEBUG_HTTP_REQUEST_BODY=true
TRACE_INCLUDE_AUTH_HEADERS=true
LOG_CUSTOMER_OBJECT_ON_FAILURE=true
```

Đây là cấu hình **không phù hợp để mặc định chạy rộng** nếu có nguy cơ đưa dữ liệu cá nhân hoặc bí mật vào log. Ưu tiên request ID, error code chuẩn hóa, trạng thái và metadata tối thiểu; test cả normal, error, timeout và retry path.

Mã hóa log tại nơi lưu là lớp bảo vệ bổ sung, không khiến việc ghi thêm dữ liệu thừa trở nên cần thiết. Khi phát hiện dữ liệu đã bị ghi, sửa default của logger **không tự xóa bản sao lịch sử** ở collector, index, export, archive, backup hay vendor.

### 9.3. Event schema không được tự “nhặt thêm” field

Một trường `metadata: {...customer}` hoặc `properties: request.body` có thể kéo theo hàng chục thuộc tính ngoài hợp đồng. Cần contract rõ và **field allowlist** ở producer/collector, kiểm tra thay đổi schema trước release.

Nếu một field mới `health_note` hoặc `device_fingerprint` xuất hiện từ bản nâng SDK, inventory và classification phải được review. Không mặc định mọi thuộc tính SDK cung cấp đều thuộc mục đích analytics hiện có.

## 10. Default chia sẻ và sao chép dữ liệu

Một nguy cơ lớn là **default của pipeline**, không phải default của từng trường.

| Hành vi mặc định | Vì sao cần review? | Hướng thiết kế |
|---|---|---|
| Gửi toàn bộ `customer` tới service vận chuyển | Chuyển cả dữ liệu ngoài nhu cầu giao hàng | DTO chỉ gồm thông tin phục vụ đơn |
| Fan-out event tới mọi consumer | Nhiều bên nhận và bản sao không cần | Danh sách consumer được phê duyệt, subscription theo mục đích |
| `SELECT *` vào warehouse | Tập định danh có thể đến BI dù chỉ cần số đếm | Projection/aggregation theo câu hỏi phân tích |
| Xuất CSV tất cả đơn theo mặc định | Tăng số người và phạm vi bị ảnh hưởng nếu lộ | Giới hạn bản ghi, trường, người nhận, thời gian tải |
| Log nguyên message trong DLQ | Tạo bản sao payload nhạy cảm giữ lâu | Giới hạn payload và retention, bảo vệ truy cập |
| Lưu mọi snapshot/backup vô hạn | Vòng đời bản sao vượt nhu cầu | Chính sách backup/restore có owner và thời hạn |
| Tạo staging từ production dump | Sao chép dữ liệu thật sang môi trường khác | Synthetic data, biến đổi có đánh giá và ngoại lệ có kiểm soát |
| Bật đồng bộ vendor ngay khi thêm field | Chia sẻ dữ liệu mới ngoài phạm vi được duyệt | Field mapping, review hợp đồng/điều kiện và test |

**Data minimization không đồng nghĩa xóa mọi bản backup**: backup có thể cần cho khôi phục hoặc nghĩa vụ hợp lệ. Cần điều chỉnh **số bản, quyền, thời hạn và cách restore** theo nhu cầu đã xác định.

### 10.1. Data flow mẫu

```mermaid
flowchart TD
    U[Người dùng] -->|Chỉ trường cần và được cung cấp| F[Checkout Form]
    F --> A[API validation + presence check]
    A --> D[(Order DB)]
    A --> E[Event contract allowlist]
    E --> Q[(Queue / Retry)]
    Q --> S[Shipping Worker]
    S -->|Chỉ field cần cho giao| P[Đối tác vận chuyển]
    A -->|Log schema tối thiểu| L[(Log Collector)]
    D --> G[Aggregation / BI]
    D --> B[(Backup / Snapshot)]
    D --> T[Staging/Test theo chính sách]
```

Trong thực tế, không phải tất cả nhánh đều được phép nhận cùng payload. Bản đồ luồng cần ghi rõ **trường nào đi qua đâu**, không chỉ nối các hệ thống bằng mũi tên.

### 10.2. Một default thay đổi có thể tạo dữ liệu mới

Ví dụ trước đây `marketingUpdates` không có trong event `OrderCreated`. Sau một lần nâng cấp, event serializer tự thêm giá trị từ model, kể cả khi người dùng chưa chọn. Consumer tiếp thị có thể nhận dữ liệu mới mà không qua review.

Vì vậy, mỗi thay đổi default cần kiểm tra **event contract, version, consumer, bản sao và ý nghĩa dữ liệu lịch sử**, không chỉ ảnh hưởng tới giao diện.

## 11. Phân loại dữ liệu để ưu tiên default review

Label giúp xác định nơi cần review kỹ hơn nhưng **không quyết định toàn bộ lựa chọn mặc định**.

| Nhóm dữ liệu | Vấn đề default thường gặp | Ưu tiên |
|---|---|---|
| **Personal data** | Tự điền hoặc thu định danh, địa chỉ, điện thoại khi chưa cần | Kiểm tra purpose, trường cần, thời điểm và nguồn |
| **Sensitive personal data theo bối cảnh áp dụng** | Thu vị trí chính xác, nội dung riêng tư, trường tự do | Rà soát bổ sung loại dữ liệu, tác động và điều kiện xử lý |
| **Behavioral data** | Auto-track clickstream hoặc device ID lâu dài | Giảm event/định danh và thời gian lưu |
| **Financial/transaction data** | Export lịch sử giao dịch đầy đủ cho consumer chỉ cần trạng thái | Giới hạn field và quyền theo vai trò |
| **Credentials/secrets** | Debug log/telemetry tự ghi token | Không log, quản trị secret và kiểm tra sự cố khi có phơi lộ |
| **Business confidential data** | Mặc định chia sẻ báo cáo nội bộ rộng | Review quyền, người nhận và bản xuất |
| **Synthetic test data** | Placeholder giống dữ liệu thật hoặc copy từ production | Xác minh provenance, ngăn nhầm data test với production |

Đừng suy rằng default thấp rủi ro chỉ vì nhãn hiện tại là `INTERNAL`. Một chuỗi sự kiện hoặc tập kết hợp có thể làm thay đổi khả năng nhận diện và mức tác động; cần đánh giá cả **dataset, pipeline và người nhận**.

## 12. Quy trình Default value review theo vòng đời phát triển

### Bước 1 — Tạo inventory default

Liệt kê những nơi giá trị hoặc hành vi mặc định xuất hiện: form, component, API contract, DTO, database schema, SDK, ETL, log, export, backup và vendor. Ghi `asset_id`, `flow_id`, owner và môi trường.

### Bước 2 — Xác định trường và mục đích

Với mỗi default, ghi **field/hành vi**, loại dữ liệu, mức phân loại, purpose ID, nhu cầu nghiệp vụ và ranh giới bên nhận. Nếu chưa có purpose được xác định, đặt trạng thái `NEEDS_REVIEW` thay vì tự hợp thức hóa default.

### Bước 3 — Xem ngữ nghĩa của “không có tương tác”

Thiết kế test với trường hợp người dùng **không nhập, không click, không bật tracking, không chọn tùy chọn**. Xem backend vẫn sinh dữ liệu gì, event nào được gửi, DB lưu giá trị nào và liệu lịch sử có bị coi là lựa chọn khẳng định.

### Bước 4 — Quyết định giữ, đổi, loại hoặc hoãn

| Quyết định | Khi nào phù hợp? | Ví dụ |
|---|---|---|
| **REMOVE_DEFAULT** | Không cần thu hoặc tự tạo dữ liệu | Bỏ lời dặn giao hàng tự điền |
| **NO_COLLECTION_UNTIL_NEEDED** | Chưa cần ở bước hiện tại | Chỉ hỏi thông tin bổ sung khi xuất hiện chức năng thực sự cần |
| **KEEP_TECHNICAL_DEFAULT** | Cần cho tính đúng đắn/vận hành, không gây sai nghĩa | `retry_count=0` |
| **PREFILL_WITH_CONFIRMATION** | Giá trị có sẵn hợp lệ nhưng phải được kiểm tra | Địa chỉ giao hàng đã lưu, hiển thị rõ |
| **UNSET_STATE** | Cần phân biệt chưa chọn với lựa chọn rõ | Marketing preference ở trạng thái `UNSET` |
| **SCOPE_AND_RESTRICT** | Default cần thiết nhưng phạm vi đang quá rộng | Chỉ gửi trường đã duyệt tới một consumer |
| **NEEDS_REVIEW** | Chưa đủ căn cứ để quyết định | Auto-capture từ SDK chưa rõ cấu hình |

### Bước 5 — Sửa contract và nơi thực thi

Đồng bộ UI, backend, database migration, event schema, collector và các consumer. Không chỉ bỏ `value="..."` khỏi UI nếu backend vẫn đặt default cũ.

### Bước 6 — Kiểm thử trước và sau release

Đặc biệt kiểm tra **absence/null/false/zero**, create vs patch, prefill, refresh, offline retry, client cũ, migration dữ liệu cũ, auto-capture, raw logging và những nơi có bản sao.

### Bước 7 — Xác minh tác động tới dữ liệu đã thu

Thay đổi default hôm nay không tự xóa dữ liệu được thu trước đó. Dùng inventory và data map để xác định những trường/bản sao không còn phù hợp, đánh giá yêu cầu retention, xóa, sửa và nghĩa vụ/ngoại lệ theo chính sách.

### Bước 8 — Duy trì khi thay đổi

Trigger review khi thêm field, nâng SDK, thay form, thay API contract, migration DB, thêm đối tác, mở export hoặc điều chỉnh logging/retention. Đưa vào code review, schema diff và checklist release.

```mermaid
flowchart TD
    A[Khám phá default ở UI / API / DB / SDK] --> B[Mapping mục đích, field, owner và luồng]
    B --> C{Có cần tạo hoặc thu khi người dùng không hành động?}
    C -->|Không| D[Loại hoặc trì hoãn]
    C -->|Có| E[Chứng minh lý do và thiết kế ngữ nghĩa]
    D --> F[Sửa UI, API, schema và pipeline]
    E --> F
    F --> G[Test missing/null/false/zero và event]
    G --> H[Kiểm tra nơi nhận, log, bản sao, retention]
    H --> I[Phê duyệt, ghi bằng chứng và triển khai]
    I --> J[Rà soát khi thay đổi]
    J --> A
```

Đây là **quy trình mẫu**; số lớp phê duyệt và chi tiết thực thi phụ thuộc tổ chức, nhưng phải có owner và bằng chứng kiểm chứng.

## 13. Metadata cho một quyết định review

Một hồ sơ quản trị nên mô tả **default và kết quả review**, không lưu dữ liệu cá nhân thật để minh họa.

```yaml
review_id: DEFAULT-CHECKOUT-005
asset_id: checkout.shipping_form
field_id: delivery_note
environment: production
data_category: free_text_potential_personal_data
classification_reference: data-classification-policy
purpose_id: P-FULFILL-DELIVERY

default_before:
  source: frontend_component
  type: prefilled_value
  description: non_empty_shipping_instruction
  exposed_to_user: true
  treated_as_user_input: true

review:
  decision: REMOVE_DEFAULT
  rationale: >-
    Ghi chu giao hang la tuy chon. Khong can tu tao noi dung
    khi nguoi dung khong nhap va xac nhan.
  business_owner: checkout-product
  technical_owner: order-platform
  reviewer_role: data-governance
  state: APPROVED
  reviewed_at: "2026-11-30"

contract_after:
  field_optional: true
  missing_means: not_provided
  explicit_null: follow_documented_contract
  forward_only_when_needed: true

downstream_checks:
  - checkout-api
  - order-db
  - shipping-event
  - carrier-export
  - application-logs
  - analytics-events

evidence:
  - ui-no-input-test
  - api-payload-test
  - log-redaction-test
  - event-schema-review

retention_reference: order-data-lifecycle-policy
deletion_reference: shipping-data-deletion-workflow
review_triggers:
  - checkout-form-change
  - sdk-or-library-upgrade
  - new-recipient
  - schema-migration
```

YAML trên chỉ là **metadata minh họa**, không tự cấu hình UI/API hoặc thực thi quyền. Trạng thái `APPROVED` phải dựa trên quy trình thực, còn việc kiểm thử production cần được xác minh riêng. Tên field/policy và timestamp chỉ phục vụ bài học.

### 13.1. Ai chịu trách nhiệm?

| Hoạt động | Đầu mối tham gia | Bằng chứng |
|---|---|---|
| Nhu cầu thực sự của field | Product/Business Owner | Purpose statement và yêu cầu nghiệp vụ |
| Default UI, API, DB | Engineering | Component review, DTO/schema diff, migration plan |
| SDK, log, collector, backup | Platform/SRE | Config, pipeline, lifecycle và test |
| Phân loại dữ liệu và nơi nhận | Data Governance/Security | Inventory, data map, classification |
| Điều kiện xử lý và nghĩa vụ | Privacy/Legal theo phân công | Đánh giá/ý kiến và quyết định có căn cứ |
| Chi phí/tác động kinh doanh | Business/Finance theo trường hợp | Phân tích ảnh hưởng và chất lượng dữ liệu |
| Phê duyệt và xác minh kết quả | Người có thẩm quyền theo policy | Review record, test report và ngoại lệ |

Không đồng nhất quyền quyết định default trong UI với quyền xác định điều kiện pháp lý. Một Product Owner có thể xác định nhu cầu tính năng, nhưng những điều kiện xử lý cá nhân cụ thể phải được đánh giá theo trách nhiệm và quy định áp dụng.

## 14. Kiểm thử default: điều gì phải được chứng minh?

### 14.1. Test matrix

| Test case | Hành động | Kết quả cần xác minh |
|---|---|---|
| **No interaction** | Mở form, không đụng vào tùy chọn rồi gửi | Không tự thu/truyền field tùy chọn ngoài mục đích |
| **Explicit false** | Người dùng tắt một tùy chọn | `false` không bị đổi thành `true` bởi default trong JS/DTO/DB |
| **Explicit zero** | Gửi `0` ở field có hỗ trợ giá trị 0 | Không bị thay bằng giá trị mặc định chỉ vì falsy |
| **Missing field** | Không gửi key `delivery_note` | Backend không sinh ghi chú do người dùng “đã nhập” |
| **Explicit null** | Gửi key với `null` | Xử lý theo contract đã phê duyệt, không đoán nghĩa |
| **Blank string** | Gửi chuỗi rỗng | Không lưu/forward ghi chú giả nếu không cần |
| **Prefilled profile** | Hiện địa chỉ cũ nhưng không xác nhận | Không ghi nhận sai provenance hoặc dùng dữ liệu ngoài phạm vi |
| **Create vs PATCH** | PATCH chỉ sửa trường A | Không reset B về default và không mất lựa chọn cũ |
| **Client version cũ** | Client cũ không gửi field mới | Hành vi mặc định an toàn và tương thích đã được quyết định |
| **Migration** | Backfill cột mới | Không đổi `UNSET` thành sự kiện xác nhận không có thực |
| **Analytics SDK** | Chỉ mở màn hình | Không phát raw URL/form/device data ngoài contract |
| **Error and retry** | API lỗi, timeout và retry | Log/event không dump payload chứa dữ liệu thừa |
| **Third-party export** | Tạo yêu cầu giao hàng | Chỉ gửi field và bản ghi cần, không gửi default không liên quan |
| **Staging data** | Tạo bộ test | Dùng synthetic fixture thay vì tự sao chép production |
| **Retention/restore** | Hết hạn hoặc restore backup | Vòng đời và yêu cầu xóa cần thiết được kiểm tra theo chính sách |

### 14.2. Các lớp kiểm tra

- **Unit test:** UI state, normalization, field presence và mapping.
- **Contract test:** JSON request/response và sự kiện có đúng field, đúng nghĩa không.
- **Integration test:** DB default, migration, event consumer, SDK và vendor mapping.
- **Security/privacy review:** dữ liệu nào có thể nhận diện hoặc tạo suy luận, bên nào nhận, đường log nào có thể phát sinh.
- **Lifecycle test:** cache, export, queue, backup, retention và xử lý xóa.
- **Production configuration verification:** xác nhận cấu hình đang chạy, không chỉ cấu hình ở staging hoặc file mẫu.

Một test PASS cần ghi phiên bản, môi trường, phạm vi và điểm chưa bao phủ. Đặc biệt, **test UI không chứng minh backend đã ngừng thu dữ liệu**; phải kiểm tra request, dữ liệu lưu và downstream.

### 14.3. Chỉ số theo dõi review

Có thể đo:

- Tỷ lệ field tùy chọn có purpose và trạng thái default được review.
- Số default sinh dữ liệu ở server khi field vắng mặt.
- Số SDK hoặc pipeline được bật auto-capture mà chưa review.
- Số khác biệt giữa contract và payload thực tế gửi cho vendor.
- Số cột migration/backfill làm đổi ý nghĩa trường chưa có lựa chọn.
- Tỷ lệ test missing/null/false/zero và create/PATCH có kết quả rõ.
- Số finding về raw request logging, bản sao test và retention không xác định.

**Coverage cao không đồng nghĩa default phù hợp**. Cần xem chất lượng quyết định và bằng chứng, không chỉ số checkbox đã được đánh dấu “reviewed”.

## 15. Ví dụ xuyên suốt: checkout và giao hàng

Một cửa hàng trực tuyến có biểu mẫu checkout với tên, điện thoại, địa chỉ, ghi chú giao hàng và hai lựa chọn tùy chọn: lưu địa chỉ cho lần sau, nhận tin giới thiệu sản phẩm.

### 15.1. Trạng thái ban đầu có rủi ro

Giao diện:

- Đã chọn sẵn `saveAddress=true`.
- Đã chọn sẵn `marketingUpdates=true`.
- `deliveryNote="Gọi trước khi giao"`.
- Frontend gửi luôn `customer_profile` đầy đủ vào request.
- SDK analytics tự ghi URL và event cho mọi click.

Backend:

- Nếu `marketingUpdates` vắng mặt, DTO tự gán `true`.
- Database có `DEFAULT 'Gọi trước khi giao'` cho trường ghi chú.
- Event `OrderCreated` serialize toàn bộ customer entity.
- Log lỗi ghi request body; retry queue giữ nguyên payload.

**Đường rủi ro:** một người không chạm vào tùy chọn vẫn tạo ra preference không có bằng chứng phù hợp, ghi chú giả, bản copy hồ sơ cá nhân trong event, log, analytics, warehouse và vendor.

### 15.2. Thiết kế lại theo purpose

| Mục đích | Trường thực sự cần xem | Default được review |
|---|---|---|
| Tạo đơn và giao hàng | Mã đơn, tên/điện thoại/địa chỉ người nhận cần thiết | Không tự tạo ghi chú hoặc địa chỉ không được xác nhận |
| Lưu địa chỉ cho lần mua sau | Địa chỉ và trạng thái được phép lưu cho mục đích này | Không tự bật, tách khỏi việc dùng địa chỉ cho đơn hiện tại |
| Gửi nội dung tiếp thị | Thông tin liên hệ và điều kiện xử lý thích hợp | Không coi preset là sự lựa chọn khẳng định |
| Phân tích checkout | Mã bước, trạng thái, phiên bản app, metadata tối thiểu | Tắt auto-capture dư, không gửi form values |
| Điều tra lỗi | Request reference, mã lỗi, thời gian | Không log raw request và credential |
| Báo cáo doanh số | Số đơn/tổng hợp theo kỳ | Không mặc định truyền hồ sơ khách hàng vào BI |

Một mô hình checkout sau review có thể như sau:

```json
{
  "order_ref": "TEST-ORDER-031",
  "delivery": {
    "recipient_name": "Nguoi Nhan Gia Lap",
    "recipient_phone": "0900000000",
    "address": "Dia chi gia lap"
  }
}
```

Không có `delivery_note` khi chưa nhập; không có `marketingUpdates` trong DTO giao hàng vì đây là mục đích khác; trạng thái lưu địa chỉ được xử lý độc lập. Những ví dụ là dữ liệu giả lập.

### 15.3. Kiểm tra end-to-end

```mermaid
flowchart LR
    F[Checkout Form] -->|Chỉ field được cung cấp/cần thiết| A[Order API]
    A --> D[(Order DB)]
    A --> Q[(Shipping Event)]
    Q --> C[Carrier Adapter]
    C --> P[Đối tác vận chuyển]
    A --> L[(Log: metadata tối thiểu)]
    A --> E[Analytics: event allowlist]
    D --> B[(Backup)]
    D --> T[Synthetic Test Data nếu phù hợp]
```

Khi test “người dùng chỉ nhập thông tin giao hàng”:

1. Chụp request payload **ở môi trường kiểm thử có dữ liệu giả**, xác nhận không có ghi chú hay preference tự tạo.
2. Kiểm tra record trong DB: trường tùy chọn không mang giá trị giả hoặc nguồn lựa chọn sai.
3. Kiểm tra event queue và payload đối tác: chỉ những trường được phê duyệt cho giao hàng.
4. Kiểm tra log của cả luồng thành công và lỗi: không có raw body, token hoặc dữ liệu dư.
5. Kiểm tra analytics: không có URL/query hoặc thông tin liên hệ ngoài contract.
6. Kiểm tra bản sao/retention và quyền: không có copy mới ngoài inventory chưa được đánh giá.
7. Kiểm tra client cũ và migration: không phát sinh `true` mặc định khi thiếu trường.

### 15.4. Những thay đổi cần xem xét dữ liệu đã thu từ trước

Nếu trước đây hệ thống đã ghi `marketingUpdates=true` cho nhiều tài khoản mà không phân biệt nguồn, **không được tự khẳng định toàn bộ các tài khoản đã chủ động chọn**. Cần đưa hồ sơ tới người phụ trách để đánh giá dữ liệu lịch sử, độ tin cậy, tác động tới downstream, điều kiện xử lý và biện pháp phù hợp.

Tương tự, việc bỏ default của `deliveryNote` hôm nay không tự làm sạch event cũ, file CSV, log hoặc backup đã chứa ghi chú giả. Quy trình kiểm kê, sửa/xóa và retention vẫn cần được xem xét, không tùy tiện xóa các dữ liệu thuộc nghĩa vụ lưu giữ.

## 16. Trường hợp biên và lỗi phổ biến

| Cách làm sai | Vấn đề | Hướng xử lý |
|---|---|---|
| “Không ai nhập nên cứ tự điền giá trị cho đủ schema.” | Tạo dữ liệu giả/không cần | Mô hình hóa missing/null rõ và chỉ bắt buộc khi cần |
| “Đã chọn sẵn checkbox thì có bằng chứng người dùng đồng ý.” | Default không phải hành động khẳng định | Tách nguồn lựa chọn và đánh giá điều kiện xử lý |
| “False nghĩa là người dùng từ chối.” | Có thể là backend/DB default | Dùng trạng thái nguồn khi cần phân biệt |
| “Null luôn nghĩa là xóa trường.” | CREATE/PATCH có thể có nghĩa khác | Ghi rõ contract và kiểm tra presence |
| “Chỉ sửa UI là đủ.” | Backend/DB/SDK vẫn gán hoặc gửi default cũ | Kiểm thử xuyên UI → API → storage → consumer |
| “Default country là dữ liệu người dùng xác nhận.” | Có thể chỉ là gợi ý dựa trên locale | Hiển thị rõ, kiểm tra tại bước sử dụng |
| “Đã hash ID là không còn dữ liệu cá nhân.” | Có thể liên kết và theo dõi xuyên phiên | Đánh giá pseudonymization và khả năng nhận diện |
| “Có encryption nên có thể thu cả object.” | Mã hóa không làm dữ liệu thừa trở nên cần | Field minimization và giới hạn mục đích |
| “SDK chỉ gửi dữ liệu kỹ thuật.” | IP, URL, device ID và hành vi có thể nhận diện | Review auto-capture và người nhận |
| “`SELECT *` nhanh hơn nên gửi toàn bộ field.” | Tạo bản sao và phạm vi truy cập lớn | Projection/DTO theo mục đích |
| “Log raw request chỉ bật trong debug.” | Log có thể chảy tới collector/vendor | Tắt mặc định, redaction và test đường lỗi |
| “Staging dùng production dump nhưng có mật khẩu.” | Tạo copy nhạy cảm ở môi trường khác | Synthetic data, hạn quyền và ngoại lệ |
| “Giảm retention xuống 0 cho mọi thứ là minimization.” | Có thể mất dữ liệu cần cho vận hành/nghĩa vụ | Retention theo mục đích và chính sách được duyệt |
| “Bỏ default mới là đã xử lý dữ liệu cũ.” | Log, BI, queue và backup vẫn tồn tại | Inventory, lineage và kế hoạch remediation |
| “Một default được duyệt dùng mãi.” | Mục đích, SDK, consumer và chính sách thay đổi | Trigger review, version và test hồi quy |

## 17. Bài thực hành: rà soát default của ứng dụng đăng ký tài khoản

**Tình huống:** Một ứng dụng cung cấp tài khoản để theo dõi đơn hàng. Form tạo tài khoản gồm email, mật khẩu, tên, điện thoại, ngày sinh và địa chỉ; tùy chọn nhận tin đã được chọn sẵn. Backend mặc định lưu địa chỉ và số điện thoại cho các đơn sau; SDK phân tích tự thu toàn bộ URL, device ID và các event. Một số trường có `NOT NULL DEFAULT 'UNKNOWN'` trong database. Bản sao production định kỳ được tải sang staging để thử nghiệm.

### 17.1. Yêu cầu

1. Viết **purpose statement** cho chức năng **tạo tài khoản**; phân biệt với giao hàng, marketing và phân tích hành vi.
2. Liệt kê từng trường và trả lời: **cần ngay lúc đăng ký hay chỉ khi dùng tính năng sau?**
3. Tìm ít nhất **năm default** trong UI, backend, DB, SDK và quy trình chia sẻ/test.
4. Với mỗi default, nêu nguồn giá trị, kiểu dữ liệu, khả năng nhận diện, người nhận, thời gian lưu và rủi ro khi bị hiểu là người dùng đã xác nhận.
5. Thiết kế phương án cho `UNSET`, `OPTED_IN`, `OPTED_OUT` nếu hệ thống thực sự cần phân biệt các trạng thái ấy.
6. Viết hai payload JSON giả lập: **người dùng không chọn tùy chọn** và **người dùng thực sự đưa ra lựa chọn**; phân biệt nguồn quyết định.
7. Đề xuất bản sửa cho `NOT NULL DEFAULT 'UNKNOWN'` ở trường không bắt buộc và cách migration an toàn với dữ liệu lịch sử.
8. Sơ đồ hóa luồng form → API → DB → event → analytics → log → backup/test; xác định nơi nào không cần nhận dữ liệu thừa.
9. Lập ít nhất tám test case, bao gồm missing/null/false/zero, create/PATCH, auto-capture, log, retention và client cũ.
10. Nêu owner, bằng chứng và cách đánh giá dữ liệu lịch sử nếu đã thu nhầm default không phù hợp.

### 17.2. Gợi ý lời giải

**Purpose statement mẫu:** “Thu email và thông tin xác thực cần thiết để tạo, quản lý và bảo vệ tài khoản người dùng; chỉ thu thông tin giao hàng khi phát sinh đơn, còn tùy chọn tiếp thị và analytics có mục đích/điều kiện xử lý riêng.”

**Bảng ưu tiên review:**

| Trường/hành vi | Phân tích ban đầu | Đề xuất |
|---|---|---|
| Email và thông tin xác thực | Có thể cần cho tạo tài khoản theo thiết kế | Thu tối thiểu, bảo vệ secret, không ghi mật khẩu vào log |
| Tên thật | Chưa chắc cần cho đăng nhập/tạo tài khoản | Xác định mục đích; không bắt buộc chỉ vì form hiện có |
| Số điện thoại giao hàng | Chưa cần trước khi có đơn nếu workflow cho phép | Thu đúng thời điểm phát sinh nhu cầu |
| Ngày sinh | Chưa chứng minh cần cho mục đích tạo tài khoản | Không thu khi chưa có mục đích/điều kiện phù hợp |
| Địa chỉ | Có thể cần khi giao hàng, không phải lúc đăng ký | Không tự lưu cho tương lai; xét lựa chọn riêng |
| Nhận tin mặc định chọn | Không phải lựa chọn khẳng định của người dùng | Không gán bằng chứng giả; quản trị trạng thái/nguồn |
| `DEFAULT 'UNKNOWN'` | Làm sai ngữ nghĩa thiếu thông tin | Sửa schema/contract và lập kế hoạch migration |
| SDK auto-capture | Có thể nhận IP, device ID, URL ngoài nhu cầu | Chỉ giữ event tối thiểu theo mục đích |
| Log full request | Có thể sao chép email/password/token | Không log raw payload, kiểm thử đường lỗi |
| Production dump cho staging | Tạo bản sao dữ liệu thật không cần thiết | Dùng synthetic data và hạn chế ngoại lệ |

**Cần đặc biệt nhớ:** Nếu cơ chế tạo tài khoản có yêu cầu pháp lý hoặc kỹ thuật riêng về xác minh tuổi, gian lận hoặc xác thực, việc thu một trường có thể được xem xét theo **mục đích cụ thể đã xác định**. Không suy ra rằng ngày sinh hay điện thoại luôn phải loại trong mọi ứng dụng.

### 17.3. Tiêu chí tự đánh giá

Một bài làm đạt yêu cầu khi:

- Phân biệt rõ **thu từ người dùng**, **prefill**, **backend default**, **DB default** và **giá trị do SDK sinh**.
- Không nhầm “không hành động” với lựa chọn khẳng định; nêu nguồn và thời điểm khi phải lưu evidence.
- Xác định đúng những field có thể **không thu hoặc hoãn thu**.
- Có phương án cho cả **request, storage, event, log, export, backup, vendor và test**.
- Nêu được trách nhiệm, trigger review, kiểm thử thực tế và phạm vi dữ liệu lịch sử cần đánh giá.
- Không tự bịa nghĩa vụ pháp lý hay mốc retention cố định cho mọi loại dữ liệu.

## 18. Checklist Default value review

- [ ] Đã kiểm kê default ở UI, backend, database, SDK, analytics, event, log và pipeline.
- [ ] Mỗi default có mục đích, owner và lý do cần thiết rõ ràng.
- [ ] Đã phân biệt giá trị người dùng xác nhận với prefill, giá trị suy ra và system default.
- [ ] Đã xác định đúng ngữ nghĩa missing/null/empty/false/zero cho CREATE, PATCH và consumer.
- [ ] Không tự điền dữ liệu cá nhân hoặc thông tin riêng tư chỉ để đáp ứng schema.
- [ ] Tùy chọn liên quan tới chia sẻ/theo dõi không dựa trên preset như bằng chứng lựa chọn.
- [ ] Đã đánh giá điều kiện xử lý và yêu cầu minh bạch theo chính sách/pháp luật áp dụng.
- [ ] Đã kiểm tra dữ liệu cá nhân trực tiếp, gián tiếp và rủi ro suy luận từ mặc định SDK.
- [ ] API/DTO chỉ nhận và chuyển trường cần theo purpose, không serialize toàn bộ object.
- [ ] Database default/migration không tạo trạng thái giả hoặc làm mất provenance.
- [ ] Có kiểm thử khi người dùng không làm gì, client cũ và dữ liệu lịch sử.
- [ ] Log, trace, retry, queue, BI và export không nhận thêm field nhạy cảm mặc định.
- [ ] Mọi bản sao, nơi nhận, retention và deletion path được cập nhật trong inventory/data map.
- [ ] Backup phục hồi và staging/test có kiểm soát, ưu tiên synthetic fixtures.
- [ ] Đã rà soát ảnh hưởng tới masking, quyền truy cập, phân loại nhãn và việc chia sẻ.
- [ ] Review có quyết định giữ/đổi/bỏ/hoãn, owner, bằng chứng và trigger đánh giá lại.

**Ghi nhớ:** **Default value review không chỉ là xem ô nào được chọn sẵn**. Đó là cách kiểm tra toàn bộ hành vi mà hệ thống tự tạo ra **khi người dùng chưa cung cấp hoặc lựa chọn**. Hệ thống tôn trọng nguyên tắc tối thiểu hóa khi **không tự thu dữ liệu không cần, không tạo bằng chứng lựa chọn giả, không âm thầm gửi thêm bản sao**, và khi những dữ liệu cần giữ được phân loại, bảo vệ bằng quyền/masking, retention và quy trình xóa có kiểm chứng trong toàn bộ vòng đời.
