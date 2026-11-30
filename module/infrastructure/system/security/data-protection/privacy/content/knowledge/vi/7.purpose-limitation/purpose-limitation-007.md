# Liên kết mục đích với trường dữ liệu

> **Chương:** Giới hạn mục đích  
> **Phạm vi:** Xác định và duy trì mối liên hệ giữa từng trường dữ liệu cá nhân với mục đích xử lý cụ thể trong toàn bộ vòng đời dữ liệu. Kết hợp nguyên tắc tối thiểu hóa, Privacy by Design, thông báo minh bạch, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **mục đích xử lý**, **trường dữ liệu**, **hoạt động xử lý**, **cơ sở xử lý phù hợp** và **nơi lưu trữ**.
2. Xây dựng bảng ánh xạ **trường dữ liệu ↔ mục đích** có lý do cần thiết, nguồn, người chịu trách nhiệm, bên nhận, hạn lưu và biện pháp kiểm soát.
3. Đánh giá một trường dùng cho nhiều mục đích mà không suy diễn rằng việc thu thập hợp lệ cho mục đích A cho phép dùng cho mọi mục đích khác.
4. Thiết kế API và pipeline Java chỉ nhận, truyền, ghi log và xuất dữ liệu cần thiết cho từng thao tác.
5. Kết nối mapping mục đích–trường với thông báo, lựa chọn của người dùng, quyền của chủ thể, cơ chế lưu giữ/xóa và quản trị thay đổi.
6. Nhận diện trường hợp thiếu mục đích, mục đích quá mơ hồ, mục đích thay đổi và các dữ liệu suy luận chưa được ghi nhận.

## 1. Một trường có thể hợp lý trong luồng này nhưng không hợp lý trong luồng khác

Giả sử người dùng đăng ký nhận vé tham dự hội thảo. Hệ thống cần **email** để gửi vé và **mã sự kiện** để xác định buổi tham dự. Một nhóm khác muốn thu thêm ngày sinh, số điện thoại, địa chỉ nhà và vị trí GPS “để có dữ liệu phân tích sau này”.

Nếu chỉ hỏi “trường này có phải dữ liệu cá nhân không?”, nhóm đã bỏ qua câu hỏi quan trọng hơn: **“Mục đích cụ thể nào đòi hỏi trường này, và vì sao không thể hoàn thành mục đích bằng ít thông tin hơn?”**

Cùng một trường `email` còn có thể phục vụ nhiều hoạt động:

- Gửi vé điện tử và thông tin thay đổi lịch.
- Xác minh một yêu cầu hỗ trợ liên quan đến đăng ký.
- Gửi bản tin tiếp thị do người dùng lựa chọn riêng.
- Liên kết với hồ sơ hành vi quảng cáo của bên thứ ba.

Bốn hoạt động có mục đích, căn cứ, kỳ vọng của người dùng, thời hạn và bên nhận khác nhau. **Có email để gửi vé không đồng nghĩa được phép dùng email để theo dõi quảng cáo.**

Liên kết mục đích với trường dữ liệu (purpose-to-field mapping) là phương pháp ghi rõ **trường nào được xử lý để phục vụ mục đích nào, trong phạm vi nào, bằng cơ chế và điều kiện gì**, để tránh thu thập thừa hoặc dùng dữ liệu vượt mục đích đã xác định.

## 2. Các khái niệm nền tảng

| Khái niệm | Ý nghĩa thực hành | Ví dụ |
| --- | --- | --- |
| **Mục đích xử lý (purpose)** | Kết quả nghiệp vụ cụ thể cần hoạt động xử lý dữ liệu | Gửi vé sự kiện đến địa chỉ đăng ký |
| **Trường dữ liệu (field/attribute)** | Thuộc tính được thu thập, sinh ra hoặc suy luận về một người | `email`, `dateOfBirth`, `customerId`, `riskScore` |
| **Hoạt động xử lý (processing activity)** | Cách dữ liệu được thu, ghi, sử dụng, chia sẻ, liên kết, lưu và xóa | Thu email ở API rồi gửi tới nhà cung cấp thư |
| **Cơ sở xử lý phù hợp (lawful basis hoặc căn cứ tương ứng)** | Lý do hoặc điều kiện pháp lý cho phép hoạt động xử lý theo quy định áp dụng | Xử lý cần cho giao dịch, nghĩa vụ pháp lý, sự đồng ý khi áp dụng |
| **Tính cần thiết (necessity)** | Mức độ không thể hoặc không hợp lý để đạt mục đích bằng ít dữ liệu hơn | Chỉ cần email để gửi vé, không cần ngày sinh |
| **Giới hạn mục đích (purpose limitation)** | Chỉ xử lý theo mục đích xác định và quản lý chặt việc dùng cho mục đích khác | Dữ liệu giao dịch không tự động chuyển thành danh sách quảng cáo |
| **Data lineage** | Đường đi và các biến đổi dữ liệu qua hệ thống | `registration.email` → queue → nhà cung cấp gửi thư |
| **Retention/disposition** | Quy tắc thời hạn và xử lý dữ liệu khi hết cần thiết | Xóa bản ghi sau hạn đã phê duyệt nếu không còn nghĩa vụ khác |

**Mục đích** và **cơ sở xử lý** phải được ghi nhận riêng. “Có consent” không trả lời đầy đủ “dữ liệu được dùng làm gì”; “phục vụ khách hàng” không tự tạo ra một cơ sở hợp lệ. Tùy loại hoạt động và quy định áp dụng, cơ sở xử lý có thể khác; không mặc định mọi hoạt động đều bắt buộc hoặc đều có thể dựa vào đồng ý.

Một mục đích rõ ràng phải đủ cụ thể để quyết định **dữ liệu nào cần, ai được xử lý, hành động nào được phép, thời hạn và tiêu chí kiểm chứng**. Các nhãn như “cải thiện trải nghiệm”, “vận hành doanh nghiệp”, “AI”, “phân tích tổng thể” thường cần phân rã thêm.

## 3. Ánh xạ mục đích–trường là một quan hệ nhiều–nhiều có điều kiện

Một mục đích thường cần nhiều trường; một trường cũng có thể cần cho nhiều mục đích. Tuy nhiên, mỗi liên kết phải có **lý do và phạm vi riêng**.

```mermaid
flowchart LR
    P1[Mục đích A: Gửi vé] --> E[Email]
    P1 --> ID[Mã sự kiện]
    P2[Mục đích B: Gửi bản tin] --> E
    P3[Mục đích C: Thống kê số vé] --> ID
    P3 --> COUNT[Số lượng tổng hợp]
    P4[Mục đích D: Gửi SMS theo lựa chọn] --> PHONE[Số điện thoại]
    SRC[Người đăng ký] --> FORM[Biểu mẫu]
    FORM --> E
    FORM --> ID
    FORM -.->|Chỉ khi chọn SMS| PHONE
```

Sơ đồ trên cho thấy:

- `email` xuất hiện ở hai mục đích nhưng quyền sử dụng **không tự động đồng nhất**.
- `phone` chỉ có lý do khi người dùng chọn thông báo SMS (và đáp ứng những điều kiện xử lý liên quan).
- Thống kê có thể dùng **số lượng tổng hợp**, không cần kéo toàn bộ email sang kho phân tích.
- Mỗi đường nối nên đi kèm thông tin về **cơ sở xử lý, bên nhận, hạn lưu và người chịu trách nhiệm**, thay vì chỉ đánh dấu “có/không”.

### 3.1. Đừng nhầm khả năng dùng dữ liệu với nhu cầu cần dữ liệu

Một trường có thể *hữu ích* cho bộ phận kinh doanh nhưng không *cần thiết* cho mục đích đã công bố.

Ví dụ: số điện thoại có thể giúp liên hệ người đăng ký nhanh hơn, nhưng nếu sản phẩm cam kết gửi vé qua email và có kênh email hỗ trợ, số điện thoại có thể chỉ là thông tin tùy chọn hoặc hoàn toàn không cần thiết. Phải đánh giá phương án ít xâm lấn hơn trước khi đánh dấu “required”.

### 3.2. Xem xét cả dữ liệu do hệ thống tự sinh

Nhiều nhóm chỉ ánh xạ các trường trong biểu mẫu, bỏ quên:

- `userId`, `deviceId`, cookie ID, địa chỉ IP và mã session.
- Nhật ký truy cập và dấu thời gian gắn với người dùng.
- Điểm số rủi ro, phân khúc người dùng, mức thu nhập dự đoán, vị trí suy luận.
- Kết quả ghép dữ liệu từ nhiều dịch vụ hoặc bên thứ ba.
- Metadata của hồ sơ hỗ trợ và dữ liệu chứa trong thông điệp queue.

Dữ liệu không có họ tên vẫn có thể là dữ liệu cá nhân nếu liên kết được với chủ thể. **Băm email** hoặc thay tên bằng UUID không tự động tạo dữ liệu ẩn danh.

## 4. Thiết kế bảng mapping đủ để ra quyết định

Để mapping có giá trị vận hành, không chỉ lập bảng hai cột `field` và `purpose`. Mỗi hàng nên đại diện một quan hệ **trường–mục đích–hoạt động xử lý**, hoặc một nhóm trường có đặc tính và kiểm soát giống nhau.

### 4.1. Các thuộc tính cần xem xét

| Nhóm thông tin | Trường metadata gợi ý | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Định danh | `field_id`, `dataset_id`, `source` | Trường chính xác nằm ở đâu và có tên/biến thể nào? |
| Mục đích | `purpose_id`, `purpose_description` | Vì sao xử lý trường này? |
| Vai trò trong mục đích | `necessity`, `justification`, `alternative` | Bắt buộc, tùy chọn hay chỉ là tiện ích? Có cách ít dữ liệu hơn không? |
| Căn cứ và thông báo | `processing_basis`, `notice_reference` | Điều kiện xử lý và thông báo nào liên quan? |
| Hành động | `permitted_operations` | Có thể thu, đọc, liên kết, xuất, chuyển giao, lưu hay xóa? |
| Người/bên nhận | `authorized_roles`, `recipients` | Ai thực sự cần trường này trong từng hoạt động? |
| Vòng đời | `retention_trigger`, `retention_rule`, `deletion_path` | Khi nào bắt đầu tính hạn? Xóa/giảm dữ liệu ở đâu? |
| Trách nhiệm | `accountable_owner`, `custodian` | Ai phê duyệt mục đích và ai triển khai kiểm soát? |
| Rủi ro | `sensitivity`, `pia_reference`, `review_status` | Trường có thể gây hại hoặc liên kết nhạy cảm không? |
| Thay đổi | `version`, `reviewed_at`, `change_ticket` | Mapping còn đúng với code và hệ thống thực tế không? |

Cần có các giá trị trạng thái như `DRAFT`, `UNDER_REVIEW`, `APPROVED`, `RETIRED`. Một bản ghi mapping chưa xác định được mục đích hoặc chưa có người chịu trách nhiệm **không nên được xem là phê duyệt chỉ vì đã có hàng trong catalog**.

### 4.2. Ma trận áp dụng cho dịch vụ đăng ký sự kiện

| Trường | Gửi vé | SMS tùy chọn | Bản tin tùy chọn | Thống kê đăng ký | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| `eventId` | Cần | Cần khi thông báo về sự kiện | Không nhất thiết | Có thể dùng để đếm | Trường nghiệp vụ, có thể liên kết cá nhân với mã đăng ký |
| `email` | Cần | Không cần nếu kênh chỉ SMS | Cần nếu gửi bản tin qua email | Không cần cho số đếm | Mỗi mục đích có điều kiện sử dụng riêng |
| `phone` | Không cần | Chỉ khi chọn SMS và hợp lệ theo cơ sở áp dụng | Không cần cho bản tin email | Không cần | Không hỏi bắt buộc với người chỉ nhận vé email |
| `registrationId` | Cần để đối chiếu | Có thể cần cho nội bộ | Không cần | Không cần nếu chỉ đếm | Mã có thể liên kết về người đăng ký |
| `dateOfBirth` | Không có lý do trong ví dụ | Không cần | Không cần | Không cần | Loại khỏi schema đăng ký |
| `gpsLocation` | Không cần | Không cần | Không cần | Không cần | Không thu thập hoặc gửi vào analytics |
| `newsletterChoice` | Không cần cho vé | Không cần | Có thể cần để quản lý lựa chọn | Không cần | Tách luồng preference, thông báo và bằng chứng |
| `ticketCount` tổng hợp | Không cần cho từng vé | Không cần | Không cần | Đủ để tính báo cáo | Ưu tiên dữ liệu tổng hợp khi có thể |

Các kết luận “cần” ở bảng chỉ đúng với **phạm vi tính năng giả định**; trong hệ thống thực tế, nhóm phải xác định thêm quy định áp dụng, nhu cầu nghiệp vụ thật và ngoại lệ.

### 4.3. Ví dụ một hàng mapping đầy đủ

```yaml
mapping_id: event-email-to-ticket-delivery-v1
field_id: event_registration.email
purpose_id: deliver_event_ticket
purpose_description: Gửi vé điện tử và cập nhật thay đổi liên quan đăng ký
necessity: required_for_selected_service
justification: Người đăng ký lựa chọn nhận vé qua email
alternative_reviewed: Không lưu số điện thoại để gửi vé email
processing_basis: basis_assessed_by_privacy_and_legal
notice_reference: event-registration-notice-v1
permitted_operations:
  - collect
  - store_for_ticket_delivery
  - transmit_to_approved_email_provider
authorized_roles:
  - ticket-delivery-service
recipients:
  - approved-email-provider
retention_trigger: event_completed_at
retention_rule: policy_event_registration_current
deletion_path: event-registration-disposition
accountable_owner: event-operations
technical_custodian: backend-platform
review_status: APPROVED
policy_version: 1
```

Tất cả mã và tên chính sách chỉ là ví dụ. **`processing_basis` là placeholder** phải được thay bằng kết luận thực tế từ bộ phận có thẩm quyền; không thể coi bản ghi này đã xác nhận sự phù hợp pháp lý.

## 5. Quy trình bảy bước để gắn mục đích với trường dữ liệu

### Bước 1 — Liệt kê các hoạt động xử lý và mục đích cụ thể

Hãy bắt đầu bằng các việc hệ thống thực hiện, ví dụ:

- `deliver_event_ticket`: gửi vé và các thay đổi liên quan tới đăng ký.
- `send_optional_sms`: gửi SMS khi người dùng chọn tính năng thông báo qua điện thoại.
- `send_newsletter`: gửi bản tin nếu có căn cứ/lựa chọn phù hợp.
- `count_event_registrations`: thống kê số lượt đăng ký theo sự kiện.

Đối với mỗi mục đích, mô tả **đầu ra**, nhóm người bị ảnh hưởng, căn cứ dự kiến, điều kiện và giới hạn. Không gộp ba mục đích khác nhau thành `improve_user_experience`.

### Bước 2 — Khám phá các trường đang tồn tại

Đối chiếu **thiết kế và vận hành thực tế**:

- API request và response, các biểu mẫu trên web/mobile.
- Entity và migration của database, cache, search index, analytics warehouse.
- Event schema, queue, retry, dead-letter queue và file xuất.
- Access log, tracing, exception reporting, monitoring/telemetry.
- Dữ liệu tại nhà cung cấp, đối tác và bản backup.
- Thuộc tính suy luận được sinh bởi job hoặc mô hình phân tích.

Lưu ý: `String userId` cũng có thể là dữ liệu cá nhân; loại trường không đủ để kết luận. Cần xem khả năng kết hợp và bối cảnh.

### Bước 3 — Đặt mỗi trường cạnh mục đích thực tế

Với từng liên kết, yêu cầu owner trả lời:

1. Không có trường này, mục đích còn thực hiện được không?
2. Có thể dùng thông tin ít chính xác, ít chi tiết hoặc tổng hợp không?
3. Có nên để người dùng chủ động cung cấp chỉ khi sử dụng chức năng tùy chọn?
4. Ai được phép nhận trường này và ở thời điểm nào?
5. Sử dụng cho mục đích nào đã được giải thích cho chủ thể?
6. Dữ liệu cần tồn tại bao lâu và trong những hệ thống nào?

Nếu không chứng minh được nhu cầu, đánh dấu **`UNJUSTIFIED` hoặc `REMOVE_CANDIDATE`** để loại bỏ hoặc xem xét, không tự điền mục đích “chung”.

### Bước 4 — Phân loại mối liên hệ và quyết định

Có thể dùng các loại sau:

| Phân loại | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Required** | Cần cho mục đích được xác định | Chỉ thu đủ trường, giới hạn người nhận và hạn lưu |
| **Conditionally required** | Chỉ cần nếu người dùng chọn một nhánh cụ thể | Thu theo thời điểm, không yêu cầu với mọi người |
| **Optional with reviewed purpose** | Mục đích phụ được xem xét, người dùng có lựa chọn phù hợp khi áp dụng | Tách thông báo/căn cứ và trạng thái lựa chọn |
| **Derived/aggregated alternative** | Có thể thay dữ liệu gốc bằng dữ liệu giảm chi tiết | Ưu tiên số liệu tổng hợp hoặc biến đổi phù hợp |
| **Not necessary** | Không cần để đạt mục đích | Không thu, không sao chép hoặc lên kế hoạch xóa |
| **Pending review** | Chưa có đủ căn cứ đánh giá | Chưa mở thêm thu thập/chia sẻ cho mục đích mới |

Tên nhãn có thể thay đổi theo tổ chức. Điều quan trọng là **quyết định cụ thể và người chịu trách nhiệm**, thay vì chỉ lưu checkbox.

### Bước 5 — Gắn điều kiện xử lý, thông báo và quyền

Mapping phải tham chiếu đúng **cơ sở xử lý, nội dung thông báo và cơ chế kiểm soát** theo từng mục đích. Ví dụ, khi việc gửi bản tin dựa vào đồng ý, phải quản lý sự đồng ý và rút lại theo phạm vi phù hợp; còn gửi vé giao dịch có thể có căn cứ khác tùy bối cảnh.

Không được:

- Dùng một checkbox “Tôi đồng ý tất cả” để hợp nhất các mục đích độc lập nếu không đáp ứng yêu cầu áp dụng.
- Coi người dùng nhập email trong một giao dịch là chấp thuận mọi hoạt động phân tích, tiếp thị hoặc chia sẻ tiếp.
- Suy diễn rằng việc một cơ sở dữ liệu đã có trường đó thì mọi dịch vụ nội bộ đều có quyền sử dụng.

### Bước 6 — Liên kết các luồng xuống và lịch xóa

Xác định `field` đi qua những **data flow** nào: API → database → queue → bên gửi thư → backup. Mỗi bên nhận chỉ được xử lý trong phạm vi cần thiết; các bản sao trong log, cache và analytics vẫn cần được kiểm kê.

Quy tắc lưu giữ nên được mô tả theo **mục đích và tập trường**. Nếu email cần giữ lâu hơn cho mục đích có nghĩa vụ độc lập, không vì thế giữ nguyên toàn bộ lịch sử GPS, token, thuộc tính quảng cáo và nội dung hỗ trợ cùng thời hạn.

### Bước 7 — Xác nhận owner, rà soát và cập nhật khi thay đổi

Owner nghiệp vụ xác nhận nhu cầu; Privacy/Legal tư vấn căn cứ và quyền; kỹ thuật xác minh API, kho và luồng dữ liệu; Security đánh giá kiểm soát liên quan. Mapping chỉ đáng tin khi phản ánh **code đang chạy và dữ liệu thực sự đang chuyển**, không chỉ sơ đồ lúc thiết kế.

Các sự kiện cần rà soát lại gồm: thêm field, đổi purpose, thêm consumer, thêm SDK, thay retention, thêm chức năng suy luận, thêm đối tác, thay địa điểm lưu hoặc mở rộng nhóm chủ thể.

## 6. Cùng một trường dùng cho nhiều mục đích: kiểm soát theo từng hoạt động

Một email có thể xuất hiện trong cả giao dịch và tiếp thị. Đây không nhất thiết là vấn đề nếu mỗi hoạt động được đánh giá và kiểm soát phù hợp; vấn đề xảy ra khi hệ thống **không biết ranh giới** giữa các mục đích.

| Khía cạnh | Gửi vé giao dịch | Bản tin tiếp thị tùy chọn |
| --- | --- | --- |
| Mục đích | Cung cấp vé đã đăng ký | Gửi nội dung tiếp thị theo phạm vi phù hợp |
| Trigger | Người dùng thực hiện đăng ký | Đáp ứng điều kiện xử lý bản tin riêng |
| Trường cần | Email + mã vé/sự kiện thích hợp | Email + metadata lựa chọn hoặc căn cứ cần thiết |
| Bên nhận | Nhà cung cấp gửi vé trong phạm vi hợp đồng | Đơn vị gửi bản tin được phê duyệt |
| Dữ liệu không cần | Ngày sinh, GPS | Lịch sử đơn hàng chi tiết nếu chỉ gửi bản tin chung |
| Lưu giữ | Theo mục đích giao dịch và nghĩa vụ áp dụng | Theo mục đích và trạng thái lựa chọn/căn cứ áp dụng |
| Ngừng xử lý | Hết mục đích và căn cứ lưu giữ | Rút đồng ý hoặc điều kiện chấm dứt khác khi áp dụng |

### 6.1. Không dùng `consent=true` như giấy phép chung

Ví dụ cấu trúc dữ liệu chỉ lưu:

```json
{
  "email": "attendee@example.test",
  "consent": true
}
```

Giá trị này không cho biết người dùng đã đồng ý **mục đích nào, phiên bản thông báo nào, thời điểm và phạm vi nào**. Nếu hoạt động dựa vào đồng ý, cần quản lý các thuộc tính phù hợp và có cơ chế thay đổi/rút lại.

Một mô hình rõ mục đích hơn:

```json
{
  "email": "attendee@example.test",
  "preferences": [
    {
      "purposeId": "send_newsletter",
      "choice": "OPT_IN",
      "noticeVersion": "newsletter-notice-v2",
      "recordedAt": "2026-11-30T02:00:00Z"
    }
  ]
}
```

Ví dụ chỉ mô tả dữ liệu cần cân nhắc, **chưa phải triển khai đầy đủ bằng chứng đồng ý**, và không khẳng định mọi cơ sở xử lý đều cần mẫu này. `recordedAt` có định dạng thời gian UTC; giá trị ngày giờ mang tính minh họa.

### 6.2. Dữ liệu dùng lại cho mục đích mới

Giả sử dữ liệu email gửi vé được đưa vào công cụ “tìm khách hàng tương tự” của nền tảng quảng cáo. Ngay cả khi nền tảng chỉ nhận email đã băm, hoạt động này có thể vẫn xử lý dữ liệu cá nhân, vì email băm có thể được đối chiếu/liên kết.

Trước khi triển khai, cần:

1. Xác định **mục đích mới** và hiệu quả mong đợi.
2. Xem căn cứ xử lý, tính phù hợp của việc dùng tiếp, thông báo và quyền có liên quan.
3. Kiểm tra khả năng dùng thống kê tổng hợp thay cho định danh cá nhân.
4. Đánh giá nhà cung cấp, dòng dữ liệu, nguy cơ ghép hồ sơ và tác động đến chủ thể.
5. Cập nhật mapping trường–mục đích, hợp đồng, hạn lưu, danh sách bên nhận và PIA/DPIA khi cần.
6. Chỉ cho phép pipeline chuyển dữ liệu khi đã hoàn tất phê duyệt cần thiết.

**Thay đổi mục đích cần đánh giá trước khi dữ liệu bắt đầu được dùng theo cách mới.** Chỉnh một dòng notice sau khi job đã chạy không thay thế được các điều kiện xử lý phải đáp ứng từ trước.

## 7. Minh họa bằng Spring Boot/Java: chỉ nhận và dùng trường đúng mục đích

**Bối cảnh:** API đăng ký hội thảo nhận `eventId` và `email` để gửi vé. Người dùng có thể chọn SMS, khi đó cần `phone`; bản tin tiếp thị là một luồng riêng.

### 7.1. DTO gắn với hoạt động đăng ký

Ví dụ Java 17, Spring Boot và Jakarta Bean Validation:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record TicketRegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    boolean smsRequested,
    String phone
) {}
```

DTO không có trường `dateOfBirth`, `homeAddress` hay `gpsLocation`. Tuy nhiên, `phone` chỉ hợp lý **khi SMS được lựa chọn**, nên cần validation theo điều kiện và cấu hình xử lý trường JSON không khai báo.

Ví dụ validator mức service, giản lược để minh họa logic:

```java
public final class RegistrationFieldsValidator {

    public static void validate(TicketRegistrationRequest input) {
        boolean hasPhone = input.phone() != null
                && !input.phone().isBlank();

        if (input.smsRequested() && !hasPhone) {
            throw new IllegalArgumentException(
                    "Số điện thoại cần thiết khi chọn SMS");
        }

        if (!input.smsRequested() && hasPhone) {
            throw new IllegalArgumentException(
                    "Không gửi số điện thoại khi không chọn SMS");
        }
    }
}
```

Ở môi trường thật, phải bổ sung chuẩn hóa và kiểm tra định dạng số, giới hạn độ dài, cơ chế bảo vệ lỗi đầu ra và kiểm thử; tránh ghi `input` nguyên vẹn vào log. Trường không khai báo trong JSON có được từ chối hay bị bỏ qua còn tùy cấu hình Jackson: nếu cần hợp đồng chặt, bật `FAIL_ON_UNKNOWN_PROPERTIES` ở ngữ cảnh phù hợp.

### 7.2. Service gọi đúng consumer của từng mục đích

```java
import java.util.UUID;

public final class TicketRegistrationService {

    private final TicketRepository tickets;
    private final TicketEmailSender emailSender;
    private final OptionalSmsSender smsSender;

    // Constructor/transaction coordination được lược bớt.
    public UUID register(TicketRegistrationRequest input) {
        RegistrationFieldsValidator.validate(input);

        UUID registrationId = tickets.create(
                input.eventId(), input.email());

        emailSender.sendTicket(
                input.email(), registrationId);

        if (input.smsRequested()) {
            smsSender.sendTicketNotice(input.phone(), registrationId);
        }

        return registrationId;
    }
}
```

`TicketRepository`, `TicketEmailSender` và `OptionalSmsSender` là các giao diện nghiệp vụ minh họa, không phải API có sẵn của Spring.

Các nguyên tắc thể hiện trong ví dụ:

- **Mapping theo đường đi:** `email` chỉ đi tới kho vé và sender email; `phone` chỉ tới sender SMS nếu người dùng chọn.
- **Không phát tán nguyên request:** không truyền `TicketRegistrationRequest` cho nhà cung cấp hoặc hệ thống phân tích.
- **Không gộp bản tin tiếp thị:** chức năng tiếp thị cần mục đích, điều kiện xử lý, thông báo và dịch vụ preference riêng.
- **Giới hạn lưu dữ liệu phụ:** nếu SMS chỉ cần gửi một lần và không cần lưu phone lâu dài, cần thiết kế xóa/giảm thông tin theo nhu cầu và nghĩa vụ thực tế.
- **Bảo vệ kỹ thuật:** kiểm soát quyền, xác thực khi cần, chống lạm dụng, quản lý retry/outbox, mã hóa thích hợp và tránh log PII là các yêu cầu bổ sung cho triển khai sản xuất.

### 7.3. Tạo event phân tích bằng allowlist

Sai lầm:

```java
// Phản ví dụ: đẩy toàn bộ hồ sơ sang analytics.
analytics.send("registration_completed", registrationEntity);
```

Khi mục đích chỉ là đếm số đăng ký theo sự kiện, dùng dữ liệu phù hợp:

```java
import java.time.LocalDate;

public record RegistrationMetric(
    String eventId,
    LocalDate registrationDate
) {}

public RegistrationMetric toMetric(
        String eventId, LocalDate date) {
    return new RegistrationMetric(eventId, date);
}
```

Kết quả không chứa email, số điện thoại hay UUID người tham dự. Cần tiếp tục xem xét khả năng suy ra cá nhân qua nhóm sự kiện rất nhỏ, thời gian chính xác hoặc việc ghép với dữ liệu khác trước khi công bố/thống kê.

### 7.4. Đầu ra API cũng cần mapping mục đích–trường

Không nên trả toàn bộ JPA entity cho mọi màn hình. Ví dụ trang kết quả đăng ký chỉ cần một định danh giao dịch:

```java
import java.util.UUID;

public record RegistrationResponse(UUID registrationId) {}
```

Khi có API cho nhân viên hỗ trợ, mục đích và quyền khác có thể cho phép xem thêm email trong một số trường hợp. DTO cho hỗ trợ cần danh sách trường riêng và **kiểm tra quyền theo đối tượng/trường**. Không chỉ dựa vào `@JsonIgnore` vì trường vẫn có thể bị xuất qua log, query thủ công, event bus hoặc kênh khác.

## 8. Mô hình hóa mapping trong data catalog hoặc database

Một tổ chức có thể quản lý quan hệ này trong data catalog; với hệ thống nhỏ, có thể bắt đầu bằng bảng có kiểm soát phiên bản. Điều quan trọng là **mô tả hoạt động xử lý**, không chỉ định danh cột.

Ví dụ schema PostgreSQL minh họa:

```sql
CREATE TABLE data_field_catalog (
    field_id TEXT PRIMARY KEY,
    system_name TEXT NOT NULL,
    field_path TEXT NOT NULL,
    subject_group TEXT NOT NULL,
    data_classification TEXT NOT NULL
);

CREATE TABLE processing_purpose (
    purpose_id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    accountable_owner TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL
);

CREATE TABLE purpose_field_mapping (
    purpose_id TEXT NOT NULL REFERENCES processing_purpose(purpose_id),
    field_id TEXT NOT NULL REFERENCES data_field_catalog(field_id),
    necessity TEXT NOT NULL,
    justification TEXT NOT NULL,
    basis_reference TEXT NOT NULL,
    notice_reference TEXT NOT NULL,
    retention_reference TEXT NOT NULL,
    approved_at TIMESTAMPTZ,
    PRIMARY KEY (purpose_id, field_id)
);
```

Schema tối giản này giả định **một mapping cho mỗi cặp mục đích–trường**. Khi cùng cặp có nhiều hoạt động xử lý, bên nhận hoặc điều kiện khác nhau, cần thêm `processing_activity_id` và mô hình quan hệ rõ hơn. Trong sản xuất cũng cần bảng recipients/operations, phiên bản thay đổi, ràng buộc trạng thái, phân quyền cập nhật và audit metadata.

### 8.1. Phát hiện trường có dữ liệu nhưng không có mục đích được duyệt

```sql
SELECT f.field_id, f.system_name, f.field_path
FROM data_field_catalog AS f
LEFT JOIN purpose_field_mapping AS m
    ON m.field_id = f.field_id
   AND m.approved_at IS NOT NULL
WHERE m.field_id IS NULL;
```

Truy vấn chỉ cho biết **catalog không có quan hệ đã duyệt**; chưa đủ để khẳng định trường đang được xử lý sai. Cần đối chiếu với schema và luồng vận hành thực tế, kiểm tra metadata thiếu, mục đích ngừng hoạt động và dữ liệu không còn sử dụng.

### 8.2. Tìm trường được gắn nhiều mục đích để rà soát

```sql
SELECT
    m.field_id,
    COUNT(DISTINCT m.purpose_id) AS approved_purpose_count
FROM purpose_field_mapping AS m
WHERE m.approved_at IS NOT NULL
GROUP BY m.field_id
HAVING COUNT(DISTINCT m.purpose_id) > 1;
```

**Nhiều mục đích không tự động là sai.** Danh sách giúp tập trung rà soát cách phân tách quyền, lựa chọn, lưu giữ, bên nhận và việc thay đổi mục đích. Nếu hai mục đích có retention khác nhau, cần hiểu **cùng trường đang tồn tại ở những bản sao nào** thay vì chỉ chọn thời hạn dài nhất cho tất cả dữ liệu.

## 9. Gắn thời hạn lưu với mục đích, tránh lưu quá mức

Khi một trường xuất hiện trong nhiều luồng, không thể suy ra “email phải được giữ đến ngày xa nhất cho mọi nơi”. Cần xem dữ liệu **tại từng nơi và từng mục đích**.

Ví dụ:

| Nơi lưu | Mục đích | Điều kiện kết thúc dự kiến |
| --- | --- | --- |
| Database đăng ký | Gửi vé, hỗ trợ đăng ký | Hết mục đích và thời hạn chính sách đã xác định |
| Dịch vụ bản tin | Quản lý nhận bản tin theo cơ sở áp dụng | Khi lựa chọn/căn cứ không còn và không có nghĩa vụ giữ phù hợp |
| Queue gửi thư | Chuyển thông điệp và retry | Khi gửi hoàn tất hoặc quá thời hạn retry được phê duyệt |
| Log ứng dụng | Giám sát và điều tra theo mục đích cụ thể | Theo hạn lưu log riêng; tránh ghi email nếu không cần |
| Archive chứng từ | Nghĩa vụ lưu hồ sơ được xác định | Khi nghĩa vụ và ngoại lệ hợp lệ hết hiệu lực |
| Backup | Khôi phục sự cố | Hết vòng đời backup; xử lý dữ liệu đã xóa khi phục hồi |

**Không ấn định số ngày lưu theo ví dụ nếu chưa có căn cứ thực tế.** Thời hạn cần gắn với loại dữ liệu, sự kiện mốc, mục đích và nghĩa vụ cụ thể theo quy định áp dụng.

Một lệnh xóa trong DB chính chưa hoàn thành vòng đời dữ liệu nếu cache, queue, kho phân tích, bản sao lưu và bên nhận còn dữ liệu ngoài phạm vi cần thiết. Mapping mục đích–trường hỗ trợ xác định **nơi nào phải xóa, nơi nào cần giữ một phần vì căn cứ độc lập**.

### 9.1. Ngoại lệ legal retention hoặc legal hold

Nếu một tập chứng từ phải được giữ theo nghĩa vụ áp dụng hoặc thuộc phạm vi legal hold hợp lệ, cần xác định **trường nào thực sự phải bảo toàn**, mục đích và quyền truy cập trong thời gian giữ. Không dùng lý do “pháp lý” để giữ toàn bộ dữ liệu hành vi, GPS, log hoặc danh sách tiếp thị.

Sau khi nghĩa vụ/hold kết thúc, hệ thống phải đánh giá lại trạng thái dữ liệu và thực hiện quy trình disposition nếu không còn mục đích/căn cứ độc lập. Quyết định pháp lý cần do người có thẩm quyền xác nhận, không tự suy từ một cờ boolean.

## 10. Liên kết mapping với thông báo và quyền của chủ thể

Một thông báo minh bạch phải cho chủ thể hiểu **những dữ liệu nào được xử lý cho những mục đích nào**, cùng các thông tin liên quan đến bên nhận, hạn lưu, quyền và liên hệ theo quy định áp dụng.

Mapping kỹ thuật không nhất thiết được công khai nguyên dạng. Nó là nguồn để tạo ra **mô tả dễ hiểu** tại điểm thu thập và trong chính sách chi tiết.

Ví dụ ở form đăng ký:

> Chúng tôi sử dụng email để gửi vé và thông tin cập nhật về sự kiện bạn đăng ký. Nếu bạn chọn nhận bản tin, chúng tôi cũng sử dụng email cho mục đích đó theo thông tin và lựa chọn được cung cấp riêng. Chúng tôi không yêu cầu số điện thoại khi bạn chỉ chọn nhận vé qua email.

Nội dung trên chỉ minh họa cách viết; một thông báo hoàn chỉnh có thể cần thông tin khác tùy khung pháp lý và bối cảnh.

### 10.1. Khi nhận yêu cầu xóa

Giả sử người dùng yêu cầu xóa tài khoản và ngừng nhận tiếp thị. Mapping giúp phân loại:

1. `email` trong hệ thống tiếp thị: kiểm tra trạng thái lựa chọn/căn cứ; dừng xử lý hoặc xóa theo phạm vi áp dụng.
2. `email` trong hồ sơ vé đã hoàn tất: xác định mục đích, hạn lưu và nghĩa vụ còn hiệu lực trước khi xóa.
3. `email` tại nhà cung cấp gửi thư: gửi yêu cầu thích hợp theo hợp đồng và trách nhiệm.
4. `email` trong log, cache, queue: đối soát bản sao và hạn lưu.
5. Mã đăng ký hoặc dữ liệu suy luận vẫn liên kết tới người: xem xét phạm vi thay vì chỉ tìm trường có tên `email`.

Không trả trạng thái “hoàn tất” chỉ vì một service xóa một bản ghi. **Bằng chứng thực thi** nên ghi trạng thái theo từng kho, ngoại lệ hợp lệ và thời điểm xác minh.

### 10.2. Khi chủ thể sửa hoặc rút lựa chọn

Nếu email được chỉnh sửa, cần biết những bản sao liên quan đến cùng mục đích phải đồng bộ hoặc xóa giá trị cũ. Nếu người dùng rút lại sự đồng ý bản tin, phải cập nhật các luồng tiếp thị tương ứng; điều đó không tự động làm vô hiệu hóa hoạt động giao dịch còn căn cứ xử lý độc lập.

Quy trình phải phản ánh đúng quyền và ngoại lệ theo luật áp dụng; không phải mọi yêu cầu đều có cùng kết quả ở mọi mục đích.

## 11. Gắn trách nhiệm: ai sở hữu liên kết trường–mục đích?

Không có một kỹ sư đơn lẻ có thể tự bảo đảm toàn bộ mapping. Thông thường:

| Vai trò | Trách nhiệm trong mapping |
| --- | --- |
| **Accountable owner của mục đích** | Xác nhận vì sao cần dữ liệu, phạm vi sử dụng, kết quả mong đợi và quyết định nghiệp vụ |
| **Data steward/data governance** | Duy trì danh mục, định nghĩa, phiên bản, trạng thái và đối soát metadata |
| **Kỹ thuật/custodian** | Xác định field trong schema/API, data flow, các consumer, enforce allowlist, TTL và xóa |
| **Privacy/DPO hoặc đầu mối tương ứng** | Rà soát tính tương xứng, thông báo, quyền chủ thể và rủi ro |
| **Legal/Compliance** | Xác minh căn cứ, nghĩa vụ xử lý và lưu giữ khi cần theo khung áp dụng |
| **Security** | Đánh giá truy cập, mã hóa, log, dữ liệu chia sẻ và đường rò rỉ |
| **Vendor management** | Xác định và kiểm chứng phạm vi xử lý với nhà cung cấp |
| **Kiểm toán/đánh giá độc lập khi phù hợp** | Kiểm tra mapping có phản ánh hệ thống thực tế và có bằng chứng thực thi không |

**Owner của một field không mặc nhiên sở hữu mọi mục đích sử dụng field đó.** Cùng `email`, hệ thống đơn hàng và bản tin có thể có owner mục đích riêng, phối hợp qua steward hoặc domain owner để tránh xung đột.

## 12. Kiểm soát thay đổi để không sinh “purpose creep”

**Purpose creep** là tình trạng dữ liệu dần được dùng cho nhiều mục đích hơn phạm vi ban đầu mà thiếu đánh giá/phê duyệt phù hợp. Nó thường xuất hiện qua các thay đổi tưởng chừng nhỏ:

- Thêm một trường vào event Kafka vì “downstream sẽ cần”.
- Sao chép nguyên entity sang data warehouse cho “phân tích linh hoạt”.
- Bật SDK quảng cáo tự thu ID thiết bị và hành vi sử dụng.
- Giữ thêm một bản copy hồ sơ để tiện debug.
- Mở quyền truy cập cùng dataset cho một team không tham gia mục đích ban đầu.

### 12.1. Quy trình thay đổi mẫu

```mermaid
flowchart TD
    A[Đề xuất thêm trường / consumer / mục đích] --> B[Tra cứu mapping đã phê duyệt]
    B --> C{Khớp mục đích, nhu cầu và bên nhận?}
    C -->|Có| D[Xác minh trường tối thiểu và quyền]
    C -->|Không / chưa rõ| E[Owner mô tả mục đích mới]
    E --> F[Privacy/Legal đánh giá điều kiện, thông báo, tác động]
    F --> G{Được phê duyệt?}
    G -->|Không| X[Không mở luồng mới]
    G -->|Có| H[Cập nhật mapping, contract, hạn lưu, kiểm soát]
    H --> D
    D --> I[Triển khai + kiểm thử luồng thực tế]
    I --> J[Theo dõi và rà soát sau thay đổi]
```

Mapping cần được duyệt **trước khi thêm luồng xử lý**, nhưng quy trình phải có đường đi rõ cho thay đổi cần thiết thay vì trở thành một danh sách biểu mẫu không được sử dụng.

### 12.2. Tiêu chí chấp nhận trong PR hoặc thiết kế tính năng

Một thay đổi đưa thêm `customerDateOfBirth` vào event nên trả lời:

- Mục đích nào, ID nào trong catalog, ai là owner?
- Có thật sự cần ngày sinh đầy đủ thay vì nhóm tuổi không?
- Consumer mới là ai, họ thực hiện hoạt động gì?
- Điều kiện xử lý, thông báo và quyền chủ thể đã được xem xét?
- Ngày hết hạn, vị trí lưu và đường xóa đã rõ?
- Có thay đổi đáng kể về rủi ro cần PIA/DPIA hoặc đánh giá lại?
- Kiểm thử nào xác nhận dữ liệu **không** đi vào luồng ngoài mapping?

Nếu chưa trả lời được, không nên xem việc “schema vẫn tương thích” là đủ để cho triển khai thu thập mới.

## 13. Phương pháp kiểm chứng bằng dữ liệu và kỹ thuật

### 13.1. Static checks

Các kiểm tra có thể tự động hóa:

- So sánh trường JSON request/response với danh sách trường được phê duyệt theo endpoint.
- Phát hiện cột mới hoặc event field mới trong schema chưa có `purpose_id`.
- Đảm bảo các producer chỉ gửi trường thuộc data contract được duyệt.
- Cảnh báo khi bản ghi thiếu accountable owner, thông báo, hạn lưu hoặc trạng thái phê duyệt.
- Phát hiện mục đích đã `RETIRED` nhưng pipeline vẫn xử lý.

Dù vậy, static checks không tự xác định được tính hợp pháp hoặc cần thiết. Ví dụ, một trường có `purpose_id = analytics` vẫn chưa chứng minh được vì sao cần dữ liệu cá nhân chi tiết.

### 13.2. Runtime checks

- Kiểm tra payload thực tế của HTTP request, queue, telemetry và call tới bên thứ ba; tránh tạo bản ghi kiểm thử chứa dữ liệu thật không cần thiết.
- Dùng test account/dữ liệu giả lập để xác nhận `phone` không bị thu/lưu khi SMS không được chọn.
- Kiểm tra log, tracing, exception và access log không ghi nguyên request hay dữ liệu ngoài mục đích.
- Kiểm tra phân quyền theo vai trò và theo đối tượng khi consumer muốn đọc thêm trường.
- Thử rút lựa chọn, xóa/chỉnh sửa và theo dõi dữ liệu ở queue/cache/đối tác.
- Thử restore từ backup xem có hồi sinh bản ghi đã được xử lý xóa hay không.

Một kiểm thử phù hợp cần đối chiếu **mapping đã duyệt với luồng thực tế**, không chỉ xác nhận endpoint trả HTTP 200.

### 13.3. Các chỉ số vận hành

| Chỉ số | Cách sử dụng | Cần tránh hiểu nhầm |
| --- | --- | --- |
| Tỷ lệ field có purpose được duyệt | Tìm trường chưa giải trình | Có nhãn không bảo đảm mục đích đủ cụ thể |
| Tỷ lệ liên kết có owner và hạn lưu | Đánh giá khả năng vận hành vòng đời | Hạn lưu trên giấy chưa chứng minh job xóa hoạt động |
| Số field bị từ chối vì không cần thiết | Theo dõi hiệu quả tối thiểu hóa | Không phải càng nhiều từ chối càng tốt; quan trọng là chất lượng quyết định |
| Số consumer mới chưa rà soát | Cảnh báo mục đích có thể thay đổi | Cần phân loại chính xác consumer và hoạt động |
| Số bản sao dữ liệu không có mapping | Đo độ đầy đủ của data lineage | Cần xét dữ liệu tại nhà cung cấp và backup |
| Số yêu cầu xóa/chỉnh sửa không thể truy vết | Chỉ ra lỗ hổng metadata | Tốc độ xử lý không thay thế tính đúng đắn |
| Tỷ lệ thay đổi schema có kiểm tra quyền riêng tư | Đánh giá vận hành Privacy by Design | Checklist ký xong chưa chắc đã kiểm thử |

## 14. Tác động quyền riêng tư và PIA/DPIA

Liên kết mục đích với trường là đầu vào quan trọng khi thực hiện **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** theo yêu cầu áp dụng. Các trường hợp như theo dõi vị trí liên tục, hồ sơ suy luận, xử lý dữ liệu nhạy cảm, nhóm người dễ bị tổn thương hoặc chia sẻ quy mô lớn thường cần đánh giá kỹ.

Một đánh giá nên xem xét:

1. **Bản đồ:** ai bị ảnh hưởng, dữ liệu nào, từ nguồn nào, vào hệ thống/bên nhận nào?
2. **Mục đích và căn cứ:** từng hoạt động có mục đích đủ cụ thể và điều kiện xử lý phù hợp không?
3. **Tính cần thiết và tương xứng:** trường nào có thể bỏ, giảm chi tiết, thu theo điều kiện hoặc thay bằng tổng hợp?
4. **Tác hại tiềm năng:** theo dõi ngoài kỳ vọng, suy luận nhạy cảm, phân biệt đối xử, mất quyền kiểm soát, tiết lộ và lạm dụng?
5. **Biện pháp:** purpose–field mapping, phân quyền, hạn lưu, thông báo, quyền, kiểm tra đối tác, hạn chế kết hợp dữ liệu.
6. **Rủi ro còn lại:** người chịu trách nhiệm, thời điểm rà soát, bằng chứng và các thủ tục cần thiết theo quy định.

Một mục đích nghe hợp lý vẫn có thể có rủi ro cao nếu yêu cầu **trường dữ liệu quá chi tiết**, giữ quá lâu hoặc được kết hợp để suy ra thông tin nhạy cảm. Ngược lại, giảm dữ liệu đầu vào có thể loại bỏ cả rủi ro bảo mật lẫn rủi ro quyền riêng tư trước khi hệ thống cần biện pháp bảo vệ phức tạp.

## 15. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| “Một bảng chỉ cần một mục đích chung” | Che giấu nhiều hoạt động độc lập và thời hạn khác nhau | Mapping theo trường + hoạt động/mục đích |
| “Email cần cho vé nên cũng được dùng quảng cáo” | Dùng lại ngoài phạm vi đã xác định | Rà soát mục đích mới, căn cứ, thông báo và các quyền |
| “Gắn nhãn `analytics` là đủ” | Không giải thích dữ liệu chi tiết được dùng để đo gì | Nêu đầu ra/chỉ số cụ thể và trường tối thiểu |
| “Có mã userId thì không còn dữ liệu cá nhân” | ID vẫn liên kết được với một người | Đánh giá khả năng liên kết/tái nhận diện |
| “Tất cả trường cần lưu theo hạn xa nhất” | Dữ liệu không cần bị kéo dài vòng đời | Tách mục đích, tập trường, kho và thời hạn |
| “Mã hóa đồng nghĩa không cần giới hạn mục đích” | Xử lý sai vẫn gây hại dù không có rò rỉ | Kết hợp bảo mật với kiểm soát thu/sử dụng |
| “Consent=true hợp lệ cho mọi purpose” | Không chứng minh phạm vi hoặc điều kiện đồng ý | Quản lý lựa chọn theo mục đích khi áp dụng |
| “Chỉ kiểm tra trường ở database chính” | Log, queue, SDK và đối tác vẫn có thể nhận bản sao | Data lineage và kiểm thử outbound |
| “Cập nhật mapping khi audit” | Pipeline đã thay đổi từ lâu mà metadata lỗi thời | Rà soát trong yêu cầu tính năng và PR |
| “Xóa một trường trong DB là xong” | Bản sao và mục đích độc lập chưa được đối soát | Workflow xóa theo mục đích, nơi lưu và điều kiện |

## 16. Bài tập vận dụng

### Bài tập 1 — Đánh giá form đăng ký

**Bối cảnh:** Màn hình đăng ký nhận vé có các trường `email`, `phone`, `birthDate`, `homeAddress`, `eventId`, `smsRequested`. Người dùng chỉ yêu cầu nhận vé qua email, không đăng ký SMS.

**Yêu cầu:** Lập bảng ánh xạ từng trường tới mục đích. Phân loại Required/Conditional/Not necessary. Giải thích trường nào nên loại khỏi request.

**Gợi ý:** `email` và `eventId` có lý do trong luồng gửi vé. `phone` chỉ có thể cần nếu người dùng chọn SMS. `birthDate` và `homeAddress` không cần cho tình huống đã cho. `smsRequested` là thông tin lựa chọn cho chức năng tùy chọn. Nếu không hỗ trợ SMS trong tính năng này, bỏ cả `phone` lẫn `smsRequested`.

### Bài tập 2 — Một email, ba mục đích

**Bối cảnh:** Email xuất hiện trong hệ thống thanh toán, bản tin và hồ sơ hỗ trợ. Chủ thể yêu cầu rút đồng ý bản tin và xóa dữ liệu không còn cần thiết.

**Yêu cầu:** Mô tả cách mapping giúp xác định phần phải ngừng xử lý, phần có thể cần lưu theo căn cứ độc lập, ai xác nhận, và cách kiểm tra bản sao.

**Gợi ý:** Không xóa hoặc giữ đồng loạt chỉ vì cùng giá trị email. Phân tích từng mục đích, hệ thống, hạn lưu và quyền áp dụng; cập nhật gửi bản tin theo lựa chọn; kiểm tra nghĩa vụ thanh toán/hồ sơ hỗ trợ riêng; đối soát đối tác, cache, queue, log.

### Bài tập 3 — Data pipeline mới

**Bối cảnh:** Team phân tích muốn lấy từ sự kiện `order_completed` các trường `orderId`, `email`, `fullDeliveryAddress`, `latitude`, `longitude`, `totalAmount`, `completedDay` để báo cáo **số đơn và tổng doanh thu theo ngày và thành phố**.

**Yêu cầu:** Đề xuất event schema tối thiểu và giải thích vì sao có thể bỏ một số trường.

**Gợi ý:** Cân nhắc xử lý/tổng hợp gần nguồn để chỉ chuyển `cityCode`, `completedDay`, `orderCount`, `totalAmountSum` hoặc các trường tối thiểu phù hợp. Không cần email, địa chỉ chi tiết hay GPS chính xác cho mục đích tổng hợp đã nêu. Cần tiếp tục xem nguy cơ nhận diện khi nhóm báo cáo quá nhỏ.

### Bài tập 4 — Mục đích thay đổi sau phát hành

**Bối cảnh:** Ban đầu ứng dụng thu `deviceId` để chống gian lận phiên đăng nhập. Sau đó nhóm tiếp thị muốn ghép `deviceId` với lịch sử mua để phân nhóm quảng cáo.

**Yêu cầu:** Liệt kê những điều phải đánh giá trước khi đưa dữ liệu sang hệ thống tiếp thị.

**Gợi ý:** Xác định mục đích mới và phương án ít xâm lấn hơn; xem căn cứ, thông báo và quyền; đánh giá tác hại do theo dõi/ghép hồ sơ; cập nhật mapping, đối tác, hạn lưu và kiểm soát; PIA/DPIA khi cần; kiểm thử rằng dữ liệu không được đẩy sang pipeline mới trước khi được phép.

### Bài tập 5 — Viết tiêu chí chấp nhận

**Bối cảnh:** Một PR thêm `customerDateOfBirth` vào DTO và schema để “sau này dùng”.

**Yêu cầu:** Viết ba đến năm điều kiện chấp nhận trước khi merge.

**Gợi ý:** Có `purpose_id` cụ thể, owner được chỉ định, giải trình vì sao không dùng nhóm tuổi, căn cứ xử lý và thông báo phù hợp, hạn lưu/xóa, các consumer được phép, kiểm thử không phát tán vào log/analytics và đánh giá tác động khi cần. Nếu không có mục đích cần thiết, loại bỏ trường khỏi PR.

## 17. Checklist trước khi triển khai

- [ ] Mỗi trường cá nhân được liên kết với **mục đích cụ thể**, không dùng nhãn chung mơ hồ.
- [ ] Mỗi liên kết ghi rõ **vì sao cần**, khả năng giảm dữ liệu và trạng thái bắt buộc/tùy chọn/có điều kiện.
- [ ] Có đầu mối owner, người triển khai và người phê duyệt theo cơ chế tổ chức.
- [ ] Cơ sở xử lý và thông báo được xem xét riêng, đúng cho từng mục đích.
- [ ] Các lựa chọn và việc rút đồng ý được gắn phạm vi rõ khi cơ sở xử lý dựa vào đồng ý.
- [ ] Các trường suy luận, định danh kỹ thuật và bản sao đều được kiểm kê, không chỉ field người dùng nhập.
- [ ] API request/response, event schema, log và outbound integration có allowlist trường theo mục đích.
- [ ] Mỗi bên nhận và consumer có mục đích, quyền truy cập và phạm vi dữ liệu phù hợp.
- [ ] Hạn lưu, sự kiện mốc và luồng xóa được xác định theo từng mục đích/tập trường.
- [ ] Yêu cầu truy cập, sửa, xóa hoặc rút lựa chọn có thể truy vết qua các hệ thống liên quan.
- [ ] Có quy trình đánh giá **mục đích mới hoặc thay đổi mục đích** trước khi dùng lại dữ liệu.
- [ ] Mapping được gắn version và đối chiếu với schema, code, SDK, nhà cung cấp và luồng thực tế.
- [ ] Các thay đổi rủi ro cao được xem xét PIA/DPIA và biện pháp giảm tác động với chủ thể.
- [ ] Các ngoại lệ lưu giữ pháp lý được xác minh đúng phạm vi, không trở thành lý do giữ vô hạn.

## 18. Ghi nhớ

1. **Liên kết mục đích với trường dữ liệu** là cách biến “chỉ xử lý cho mục đích xác định” thành yêu cầu có thể kiểm tra trong code, dữ liệu và vận hành.
2. **Một trường có thể phục vụ nhiều mục đích**, nhưng mỗi liên kết cần được đánh giá về mức cần thiết, căn cứ, thông báo, bên nhận và vòng đời.
3. **Mục đích phải đủ cụ thể** để trả lời được vì sao trường tồn tại; “có thể hữu ích sau này” không phải lý do để thu dữ liệu hàng loạt.
4. **Mapping phải bao gồm dữ liệu phát sinh và bản sao**: API, entity, log, queue, cache, analytics, đối tác, archive và backup.
5. **Privacy by Design bắt đầu trước khi thêm trường**, tiếp tục khi dùng lại dữ liệu và kết thúc khi mọi hệ thống hoàn tất xử lý cuối vòng đời.

> **Câu hỏi kiểm tra quan trọng nhất:** “Nếu xóa trường này khỏi luồng xử lý, chức năng cụ thể nào sẽ không thể thực hiện; nếu vẫn cần trường, ai được dùng, dùng đến khi nào và làm sao kiểm chứng rằng dữ liệu không đi sang mục đích khác?”
