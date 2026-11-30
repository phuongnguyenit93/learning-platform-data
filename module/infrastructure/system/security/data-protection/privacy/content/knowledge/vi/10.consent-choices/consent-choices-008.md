# Quản lý trạng thái đồng ý

> **Chương:** Đồng ý và lựa chọn  
> **Phạm vi:** Quản lý đồng ý của chủ thể dữ liệu như một quá trình xuyên suốt vòng đời xử lý: yêu cầu lựa chọn minh bạch, ghi nhận và chứng minh trạng thái, cập nhật/rút lại, đồng bộ tới bên nhận, giới hạn mục đích, lưu giữ và xóa, xử lý các quyền liên quan và đánh giá tác động quyền riêng tư (PIA/DPIA).

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **sự đồng ý hợp lệ**, **trạng thái đồng ý hiện hành**, **sự kiện lịch sử** và **bằng chứng ghi nhận lựa chọn**.
2. Thiết kế **state machine** để quản lý chưa lựa chọn, chờ xác nhận, đã đồng ý, từ chối, đã rút lại, hết hiệu lực và bị vô hiệu hóa mà không nhầm lẫn các trạng thái.
3. Mô hình hóa đồng ý theo **chủ thể + mục đích + ngữ cảnh xử lý**, gắn phiên bản thông báo, thời điểm, kênh và phạm vi sử dụng.
4. Phân biệt những hoạt động dựa trên **đồng ý** với các hoạt động có thể dựa trên **căn cứ xử lý khác** và tránh dùng đồng ý làm giấy phép xử lý chung.
5. Triển khai nguyên tắc **privacy by default**, cập nhật đồng thời an toàn, kiểm tra trạng thái trước khi gửi và đồng bộ thay đổi tới queue, SDK hoặc nhà cung cấp.
6. Thiết kế kiểm thử, audit trail, thời hạn lưu giữ bằng chứng và quy trình thực thi quyền của chủ thể phù hợp với pháp luật áp dụng.

## 1. Vì sao `consent = true` là chưa đủ?

Giả sử người dùng đăng ký một hội thảo và điền email để nhận vé. Trên biểu mẫu còn có tùy chọn nhận bản tin sự kiện. Hệ thống chỉ lưu:

```json
{
  "userId": "user-123",
  "email": "attendee@example.test",
  "consent": true
}
```

Bản ghi này không cho biết:

- Người dùng đồng ý **nhận bản tin**, **nhận tin nhắn SMS**, **theo dõi cookie quảng cáo** hay điều gì khác?
- Họ đã đọc **nội dung thông báo/phiên bản** nào?
- Lựa chọn được ghi nhận vào **thời điểm nào**, từ kênh nào và theo thao tác gì?
- Sự đồng ý có đang còn hiệu lực không; đã bị **rút lại** ở kênh khác chưa?
- Quyền lựa chọn có thực sự tự do không, hay ô đồng ý được bật sẵn?
- Có điều kiện riêng cho loại dữ liệu, nhóm tuổi, bên nhận hoặc quốc gia áp dụng không?
- Hệ thống nào đã nhận dữ liệu và cần ngừng xử lý khi trạng thái thay đổi?

Một boolean không thể trả lời các câu hỏi trên. Nếu cùng giá trị này được dùng để mở toàn bộ hoạt động tiếp thị, phân tích hành vi và quảng cáo, tổ chức rất dễ xử lý ngoài phạm vi người dùng đã lựa chọn.

**Quản lý trạng thái đồng ý (consent state management)** là thiết kế và vận hành cơ chế xác định liệu một hoạt động xử lý **dựa vào sự đồng ý** có được thực hiện **tại thời điểm hiện tại và trong phạm vi cụ thể** hay không, đồng thời lưu được bằng chứng và truyền thay đổi đến các nơi liên quan.

Điểm then chốt: **trạng thái hiện hành trả lời có được xử lý bây giờ không; lịch sử sự kiện trả lời vì sao hệ thống tin trạng thái đó là đúng.**

## 2. Đồng ý, lựa chọn và căn cứ xử lý không phải một khái niệm

Trong nhiều khung pháp luật về bảo vệ dữ liệu, đồng ý chỉ là **một** cơ sở xử lý có thể áp dụng. Các cơ sở khác, nếu được pháp luật áp dụng cho phép trong ngữ cảnh tương ứng, có thể liên quan việc thực hiện hợp đồng, nghĩa vụ pháp lý, nhiệm vụ công hoặc những điều kiện khác.

| Khái niệm | Nội dung | Ví dụ |
| --- | --- | --- |
| **Mục đích xử lý** | Vì sao dữ liệu được dùng | Gửi vé hội thảo; gửi bản tin; đo lượt truy cập |
| **Căn cứ xử lý** | Điều kiện/cơ sở pháp lý cho hoạt động xử lý | Đồng ý trong hoạt động bản tin nếu phù hợp |
| **Sự đồng ý** | Lựa chọn có ý nghĩa của chủ thể cho một hoạt động và phạm vi xác định khi cơ sở này được dùng | Chọn nhận bản tin qua email |
| **Preference** | Sở thích/cấu hình dịch vụ; có thể trùng hoặc không trùng với đồng ý pháp lý | Chọn ngôn ngữ giao diện, tần suất nhận thư |
| **Trạng thái đồng ý** | Kết luận hiện hành về lựa chọn đối với mục đích/hoạt động | `GRANTED`, `WITHDRAWN`, `DENIED` |
| **Bằng chứng đồng ý** | Dữ liệu chứng minh cách một lựa chọn được thu và quản lý | Phiên bản thông báo, timestamp, phương thức, sự kiện xác nhận |

**Ví dụ:** Email dùng để gửi vé cho người đã đăng ký không mặc nhiên phải dựa vào đồng ý tiếp thị; cần xác định căn cứ phù hợp cho chức năng giao dịch theo luật và hợp đồng áp dụng. Khi người dùng rút đồng ý bản tin, hệ thống phải ngừng **hoạt động dựa vào đồng ý đã rút**, nhưng không tự động ngừng gửi những thông tin giao dịch còn có căn cứ độc lập.

Ngược lại, không được lấy sự tồn tại của một căn cứ giao dịch làm lý do đưa email vào chiến dịch tiếp thị mới khi chưa đánh giá mục đích, căn cứ, thông báo và quyền.

### 2.1. Điều kiện của sự đồng ý cần được xem xét

Trong các khuôn khổ yêu cầu đồng ý tự nguyện, cụ thể, được thông tin và thể hiện bằng hành động xác nhận rõ ràng, cần đánh giá:

- **Tự nguyện:** có lựa chọn thực tế, không bị ép trong một dịch vụ mà mục đích phụ không cần thiết.
- **Cụ thể:** lựa chọn phân biệt được các mục đích độc lập, tránh gộp mọi xử lý vào một nút.
- **Được thông tin:** chủ thể được giải thích phù hợp về mục đích, bên xử lý, phạm vi và các thông tin cần thiết.
- **Rõ ràng:** thao tác cho thấy chủ thể thực sự lựa chọn; không mặc định ô đánh dấu sẵn là đồng ý hợp lệ.
- **Có thể rút lại khi áp dụng:** cơ chế rút lại đủ dễ tiếp cận và được thực thi hiệu quả; không gây khó khăn phi lý.
- **Có thể chứng minh:** lưu bằng chứng phù hợp để giải trình, không chỉ dựa vào suy đoán.

Điều kiện cụ thể, hình thức, yêu cầu với dữ liệu nhạy cảm và trường hợp trẻ em phụ thuộc **quy định đang áp dụng**. Không suy ra rằng một mẫu checkbox thỏa mãn tự động mọi quốc gia hoặc ngành.

## 3. Mô hình quản lý đồng ý theo mục đích

Một tổ chức có thể dùng email cho gửi vé, bản tin, khảo sát và tiếp thị qua đối tác. Không nên có một khóa `globalConsent` bao phủ tất cả.

### 3.1. Khóa định danh hoạt động xử lý

Một khóa quản trị phù hợp có thể gồm:

```text
(subject_id, purpose_id, processing_context)
```

Trong đó:

- `subject_id`: mã tham chiếu chủ thể; bản thân mã có thể là dữ liệu cá nhân vì hệ thống có thể liên kết về người.
- `purpose_id`: mục đích cụ thể, ổn định và được phê duyệt, ví dụ `event_newsletter_email`.
- `processing_context`: ngữ cảnh cần tách nếu có, như thương hiệu, tài khoản, đối tác, kênh hoặc phạm vi sản phẩm. Không phải mọi ứng dụng đều cần trường này.

**Phiên bản thông báo (`notice_version`)** nên gắn với **lần lựa chọn/bằng chứng**, không tự động trở thành một người dùng mới mỗi khi văn bản được cập nhật. Nếu phạm vi xử lý thay đổi đáng kể, phải đánh giá xem cần lựa chọn mới, thông báo bổ sung hay biện pháp khác theo quy định.

Không để client tự tạo `purpose_id` hoặc `notice_version` bất kỳ rồi coi đó là bản ghi hợp lệ; danh mục mục đích và phiên bản được xác nhận phải do hệ thống quản trị phía server xác định.

### 3.2. Bảng mục đích minh họa

| `purpose_id` | Dữ liệu có thể dùng | Người/bên nhận | Phạm vi lựa chọn |
| --- | --- | --- | --- |
| `event_ticket_delivery` | Email, mã sự kiện, mã đăng ký | Dịch vụ gửi vé được phê duyệt | Luồng giao dịch; cơ sở xử lý phải đánh giá riêng, không phụ thuộc checkbox bản tin |
| `event_newsletter_email` | Email và metadata lựa chọn cần thiết | Đơn vị gửi bản tin | Lựa chọn nhận email sự kiện trong phạm vi thông báo |
| `event_sms_reminder` | Số điện thoại, mã sự kiện | Nhà cung cấp SMS được duyệt | Lựa chọn nhận SMS nếu chức năng có sẵn |
| `analytics_optional` | Các định danh/sự kiện được duyệt cho mục đích phân tích tùy chọn | Hệ thống phân tích được phép | Chỉ sau khi điều kiện xử lý phù hợp được đáp ứng |
| `advertising_tracking` | Cookie/ID thiết bị theo phạm vi được đánh giá | SDK/bên quảng cáo được duyệt | Mục đích quảng cáo riêng, không gộp với phân tích cần thiết |

Tên mục đích trong bảng chỉ minh họa. Không có quy tắc chung rằng mọi loại phân tích đều dựa vào đồng ý; tổ chức phải đánh giá căn cứ và nghĩa vụ theo hoạt động, bối cảnh và pháp luật áp dụng.

## 4. Thiết kế state machine thay vì một ô boolean

Trạng thái phải đủ rõ để tránh nhầm lẫn giữa **chưa hề lựa chọn**, **đã chủ động từ chối**, **đã đồng ý rồi rút lại** và **không còn đủ điều kiện hiệu lực**.

### 4.1. Bộ trạng thái tham khảo

| Trạng thái | Ý nghĩa | Có cho phép xử lý dựa vào đồng ý? |
| --- | --- | --- |
| `NOT_ASKED` | Chưa có bản ghi lựa chọn, không có bằng chứng đồng ý | **Không** |
| `PENDING_CONFIRMATION` | Đã bắt đầu quy trình nhưng chưa hoàn tất bước xác minh được thiết kế | **Không** |
| `GRANTED` | Có sự đồng ý được ghi nhận hợp lệ, còn trong phạm vi và hiệu lực | **Có**, nếu mọi điều kiện khác đều đáp ứng |
| `DENIED` | Chủ thể chủ động từ chối cho mục đích này | **Không** |
| `WITHDRAWN` | Trước đây đã đồng ý, sau đó rút lại | **Không** cho xử lý trong tương lai dựa vào đồng ý đó |
| `EXPIRED` | Đồng ý không còn hiệu lực theo một quy tắc/thời điểm được xác định hợp lệ | **Không** |
| `INVALIDATED` | Bằng chứng hoặc điều kiện không còn đủ, ví dụ phát hiện thu đồng ý không hợp lệ | **Không** |

`NOT_ASKED` thường được biểu diễn bằng **không có current state record**, không nhất thiết tạo hàng cho mọi người–mọi mục đích. `PENDING_CONFIRMATION` là một trạng thái công nghệ cho quy trình có xác nhận bổ sung, **không phải quy tắc rằng pháp luật luôn bắt buộc double opt-in**.

`EXPIRED` chỉ nên có khi có quy tắc hết hiệu lực được xác định phù hợp (ví dụ giới hạn thời gian hoặc thay đổi phạm vi xử lý); **không tự áp một ngày hết hạn cho mọi sự đồng ý**. `INVALIDATED` dùng khi bằng chứng/điều kiện bị đánh giá không hợp lệ, không phải cách xóa lịch sử để che lỗi.

### 4.2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> NOT_ASKED
    NOT_ASKED --> PENDING_CONFIRMATION: Bắt đầu xác minh nếu cần
    NOT_ASKED --> GRANTED: Chọn đồng ý hợp lệ
    NOT_ASKED --> DENIED: Chủ động từ chối
    PENDING_CONFIRMATION --> GRANTED: Hoàn tất xác minh
    PENDING_CONFIRMATION --> DENIED: Từ chối / không tiếp tục
    GRANTED --> WITHDRAWN: Rút lại đồng ý
    GRANTED --> EXPIRED: Quy tắc hiệu lực áp dụng
    GRANTED --> INVALIDATED: Bằng chứng không hợp lệ
    DENIED --> GRANTED: Đồng ý mới hợp lệ
    WITHDRAWN --> GRANTED: Đồng ý lại với bằng chứng mới
    EXPIRED --> GRANTED: Được thu đồng ý mới
    INVALIDATED --> GRANTED: Thu lại hợp lệ sau đánh giá
```

Sơ đồ là mô hình tham khảo, **không khẳng định mọi chuyển trạng thái đều hợp lệ theo tất cả quy định**. Với quy trình có yêu cầu xác minh, trạng thái `GRANTED` chỉ được đặt sau khi đủ điều kiện. Việc từ chối hay rút lại có thể được biểu diễn như một sự kiện ghi đè trạng thái hiện hành.

### 4.3. Những nguyên tắc chuyển trạng thái quan trọng

1. **Mặc định không cho xử lý dựa vào đồng ý khi trạng thái chưa biết.** Mất kết nối tới preference service không được hiểu là `GRANTED`.
2. **Rút lại không phải “chưa từng đồng ý”.** Cần giữ dấu vết tối thiểu về thay đổi để giải trình trong phạm vi phù hợp.
3. **Đồng ý lại là một sự kiện mới.** Không sửa sự kiện rút lại cũ thành `true`.
4. **Đổi mục đích hoặc phạm vi không tự động chuyển lựa chọn.** Cần đánh giá mức thay đổi và điều kiện lựa chọn/thông báo mới.
5. **Không suy ra đồng ý từ im lặng hoặc hành vi không thể xác minh**, trừ khi một cơ chế cụ thể thực sự đáp ứng yêu cầu pháp lý áp dụng.
6. **Từ chối và rút lại không được tiếp tục mở các SDK/pipeline dùng đồng ý cũ.**
7. **Thời điểm sự kiện khác thời điểm đồng bộ.** Consumer nhận thông điệp muộn không được làm sống lại trạng thái cũ.

## 5. Luồng quản lý trạng thái từ lựa chọn đến thực thi

```mermaid
flowchart LR
    PERSON[Chủ thể dữ liệu] --> UI[Form / Preference Center]
    UI --> API[Consent API]
    API --> POLICY[Kiểm tra purpose, notice và điều kiện]
    POLICY --> STATE[(Current Consent State)]
    POLICY --> HISTORY[(Consent Event History)]
    POLICY --> OUTBOX[(Transactional Outbox)]
    OUTBOX --> BUS[Event Bus]
    BUS --> EMAIL[Email/SMS Sender]
    BUS --> SDK[Analytics / Tag Manager]
    BUS --> PARTNER[Đối tác xử lý đã phê duyệt]
    EMAIL --> CHECK[Kiểm tra lại quyền xử lý tại thời điểm dùng]
    CHECK --> SEND[Chỉ gửi nếu đủ điều kiện]
    HISTORY --> AUDIT[Giải trình, xử lý yêu cầu quyền]
```

**Current state** giúp ra quyết định nhanh, **event history** giúp truy nguồn quyết định, **outbox/event bus** truyền thay đổi, và **consumer** phải có kiểm soát riêng. Chỉ cập nhật database mà không xử lý hàng đợi gửi bản tin hoặc SDK đã tải từ trước sẽ không thực hiện đầy đủ quyết định rút lại.

## 6. Thu đồng ý tại giao diện: thiết kế không đánh lừa

### 6.1. Tách dịch vụ chính và mục đích tùy chọn

Ví dụ form đăng ký hội thảo nên tách:

- **Email để gửi vé**: trình bày lý do và căn cứ xử lý phù hợp cho dịch vụ đăng ký.
- **Chọn nhận bản tin**: một lựa chọn riêng nếu xử lý dựa vào đồng ý và đáp ứng điều kiện tương ứng.
- **Chọn SMS**: chỉ yêu cầu số điện thoại nếu người dùng thực sự bật chức năng này.
- **Cookie phân tích/quảng cáo**: cơ chế lựa chọn theo yêu cầu của luật áp dụng và vai trò của các công nghệ.

Không coi việc điền email để gửi vé là lựa chọn nhận tiếp thị. Nếu người dùng không chọn bản tin, quy trình gửi vé vẫn nên hoạt động bình thường khi các điều kiện nghiệp vụ khác được đáp ứng.

### 6.2. Những dark patterns cần tránh

| Cách thiết kế | Vì sao có vấn đề? | Cách sửa |
| --- | --- | --- |
| Checkbox nhận tiếp thị bật sẵn | Người dùng không thật sự xác nhận lựa chọn | Mặc định tắt khi cần đồng ý chủ động |
| “Đồng ý tất cả” bắt buộc để hoàn tất giao dịch không liên quan | Có nguy cơ thiếu tự nguyện, gộp mục đích | Tách dịch vụ cần thiết khỏi xử lý tùy chọn |
| Nút chấp thuận lớn, từ chối bị giấu sâu | Gây lệch lựa chọn, cản trở từ chối | Giao diện cân bằng và dễ hiểu |
| Dùng hai phủ định trong nhãn | Khiến lựa chọn khó nhận biết | Câu chữ ngắn, khẳng định, rõ hậu quả |
| Gộp email, SMS, quảng cáo vào một ô | Không phân biệt các mục đích độc lập | Cho phép lựa chọn đủ chi tiết theo phạm vi |
| Không có đường rút lại | Không phản ánh quyền và kỳ vọng kiểm soát | Preference center/unsubscribe và workflow đồng bộ |
| Thay đổi nội dung thông báo nhưng giữ nguyên nhãn “đã đồng ý mọi thứ” | Lịch sử bằng chứng không còn khớp phạm vi | Đánh giá thay đổi, cập nhật thông báo/lựa chọn phù hợp |

**Không có quy tắc giao diện duy nhất cho mọi quốc gia.** Việc có bắt buộc nút “Từ chối tất cả” hoặc hình thức riêng cho từng cookie phụ thuộc yêu cầu pháp luật và bối cảnh. Nguyên tắc bền vững là người dùng có quyền kiểm soát thực chất đối với hoạt động dựa trên đồng ý.

### 6.3. Lựa chọn rút lại phải được thực thi

Một đường dẫn `Unsubscribe` thực chất phải làm thay đổi **trạng thái hiệu lực của mục đích bản tin**, không chỉ hiển thị “chúng tôi ghi nhận yêu cầu”. Nếu thao tác là bất đồng bộ, phải cung cấp trạng thái trung thực và thiết kế cơ chế **chặn xử lý tiếp theo** trong lúc truyền thông điệp.

Với khách hàng chưa có tài khoản, có thể dùng liên kết/token giới hạn phạm vi để truy cập chức năng rút lại. Token cần chống đoán, hết hạn phù hợp, không làm lộ email hoặc tài khoản của người khác; tránh dùng URL query chứa dữ liệu cá nhân hoặc secret có thể lọt vào log.

## 7. Bằng chứng đồng ý: lưu gì, tránh lưu gì?

Một thiết kế có thể cần chứng minh **ai hoặc chủ thể nào, lựa chọn gì, mục đích nào, nội dung nào được trình bày, lúc nào và qua cơ chế nào**.

| Trường bằng chứng | Ý nghĩa | Lưu ý tối thiểu hóa |
| --- | --- | --- |
| `subject_reference` | Liên kết quyết định tới đúng chủ thể | Dùng ID nội bộ có quyền tra cứu, không mặc định lưu email ở mọi event |
| `purpose_id` | Phạm vi hoạt động được phép/không được phép | Chỉ nhận từ catalog mục đích đã phê duyệt |
| `decision` | `GRANTED`, `DENIED`, `WITHDRAWN`... | Không gộp các trạng thái khác nhau |
| `notice_version` | Nội dung thông báo/choice wording đã hiển thị | Lưu tham chiếu tới bản nội dung có thể kiểm chứng |
| `notice_content_hash` nếu cần | Giúp kiểm tra bản nội dung không bị thay đổi ngoài dự kiến | Hash không tự chứng minh người dùng đã nhìn thấy và hiểu |
| `recorded_at` | Khi quyết định được hệ thống ghi nhận | Đồng bộ thời gian, thời điểm xử lý sự kiện |
| `source_channel` | Web, app, điểm giao dịch, API theo cơ chế hợp lệ | Không lưu toàn bộ request chỉ để chứng minh kênh |
| `collection_method` | Checkbox chủ động, xác nhận hai bước nếu có, rút lại | Cần phản ánh thao tác thật |
| `scope_or_context` | Thương hiệu, kênh, sản phẩm hoặc bên nhận nếu cần phân biệt | Không tạo nhãn quá rộng |
| `actor_reference` | Chủ thể hoặc người đại diện được xác minh hợp lệ khi áp dụng | Xem yêu cầu với trẻ em/người đại diện |
| `policy_reference` | Quy tắc đang áp dụng, người phê duyệt | Không thay căn cứ pháp lý bằng nhãn máy móc |

**Dữ liệu nhạy cảm cũng có thể nằm trong bằng chứng.** IP, user agent, GPS, ảnh chụp màn hình hoặc toàn bộ request body không mặc định cần thiết; chúng có thể tăng rủi ro tái nhận diện và tạo thêm nghĩa vụ lưu giữ. Nếu cần lưu một số metadata để chứng minh lựa chọn, phải giải trình nhu cầu, giới hạn quyền và hạn lưu.

### 7.1. Bản ghi đồng ý không chỉ là “chứng minh đã nhấn nút”

Một sự kiện click không chứng minh hợp lệ nếu UI đã bật sẵn checkbox, thông báo không đúng hoặc người dùng bị ép lựa chọn. **Bằng chứng kỹ thuật** cần kết hợp với quyết định về **nội dung, cách trình bày, điều kiện pháp lý và hành vi thực tế**.

Tương tự, ghi nhận `acceptedTerms=true` cho điều khoản dịch vụ không tự động chứng minh một sự đồng ý riêng cho tiếp thị.

## 8. Thiết kế dữ liệu: trạng thái hiện hành và lịch sử bất biến

Một kiến trúc thường dùng hai loại dữ liệu:

- **Bảng trạng thái hiện hành:** trả lời nhanh có được xử lý dựa trên đồng ý cho `subject + purpose + context` không.
- **Nhật ký sự kiện:** ghi những quyết định làm thay đổi trạng thái, theo thứ tự và phiên bản; dùng để tra cứu/xác minh khi cần.

Có thể dùng PostgreSQL như sau (SQL minh họa để học thiết kế; không phải toàn bộ schema production):

```sql
CREATE TABLE consent_purpose (
    purpose_id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    accountable_owner TEXT NOT NULL,
    current_notice_version TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE consent_current (
    subject_id UUID NOT NULL,
    purpose_id TEXT NOT NULL REFERENCES consent_purpose(purpose_id),
    context_key TEXT NOT NULL DEFAULT 'default',
    state TEXT NOT NULL CHECK (
        state IN ('PENDING_CONFIRMATION','GRANTED',
                  'DENIED','WITHDRAWN','EXPIRED','INVALIDATED')
    ),
    accepted_notice_version TEXT,
    changed_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL CHECK (version > 0),
    PRIMARY KEY (subject_id, purpose_id, context_key)
);

CREATE TABLE consent_event (
    event_id UUID PRIMARY KEY,
    subject_id UUID NOT NULL,
    purpose_id TEXT NOT NULL,
    context_key TEXT NOT NULL,
    previous_state TEXT,
    next_state TEXT NOT NULL,
    notice_version TEXT,
    action_method TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    aggregate_version BIGINT NOT NULL,
    UNIQUE (subject_id, purpose_id, context_key, aggregate_version)
);
```

**Giải thích những lựa chọn:**

- Không có hàng trong `consent_current` là trạng thái **chưa có bằng chứng cấp đồng ý**, không được suy ra `GRANTED`.
- `version` và ràng buộc phiên bản hỗ trợ kiểm soát cập nhật đồng thời, ngăn sự kiện cũ ghi đè trạng thái mới.
- `accepted_notice_version` phải tham chiếu nội dung đã thực sự được trình bày cho hành động tương ứng, không chỉ lấy phiên bản mới nhất mà server có.
- `consent_event` là lịch sử phục vụ giải trình. Quy tắc truy cập và hạn lưu của lịch sử phải được xác định, không coi “append-only” đồng nghĩa được giữ vô thời hạn.
- Lược đồ chưa mô tả đầy đủ thời hạn, xác minh đại diện, retention, deletion/legal hold, outbox, phân vùng dữ liệu, chính sách cập nhật và đối soát với hệ thống ngoài.

### 8.1. Tránh thao tác xóa lịch sử khi rút lại

Một triển khai dễ gây nhầm:

```sql
-- Phản ví dụ: xóa hàng rồi không còn biết đã từng đồng ý/rút lại.
DELETE FROM consent_current
WHERE subject_id = :subject_id
  AND purpose_id = 'event_newsletter_email';
```

Việc chỉ xóa bản ghi hiện hành khiến hệ thống không biết chủ thể **chưa từng được hỏi** hay **đã chủ động rút lại**. Tùy thiết kế có thể dùng một bảng `suppression` hoặc `WITHDRAWN` và event history đủ tối thiểu để ngăn gửi lại. Đừng biến các bản ghi này thành cơ chế giữ danh tính vô hạn; cần thời hạn, lý do và cách xử lý khi có yêu cầu xóa phù hợp.

### 8.2. Ghi lịch sử và cập nhật trạng thái cùng một giao dịch

Logic ghi nên đảm bảo:

1. Kiểm tra mục đích và thông báo có được duyệt và phù hợp.
2. Xác minh chủ thể hoặc cơ chế token đã được thiết kế cho thao tác đó.
3. Áp dụng luật chuyển trạng thái và hạn chế cập nhật đồng thời.
4. Ghi **sự kiện**, **trạng thái hiện hành** và **outbox** trong một giao dịch logic.
5. Chỉ xác nhận thành công sau khi thay đổi đã được lưu bền vững; phân biệt việc cập nhật nguồn với việc downstream đã ngừng xử lý.
6. Có cơ chế retry, đối soát và xử lý sự kiện quá thứ tự ở consumer.

Nếu không dùng cơ sở dữ liệu giao dịch, cần một cơ chế khác đảm bảo tương đương về tính nhất quán và xử lý lỗi; không phải cứ có message broker là trạng thái đồng ý tự đồng bộ đúng.

## 9. Ví dụ Java 17 và Spring Boot: thay đổi trạng thái đồng ý

Mã sau thể hiện các quy tắc nghiệp vụ cốt lõi, **chưa phải hệ thống production hoàn chỉnh**. Các repository, principal, catalog và outbox là thành phần ứng dụng tự triển khai.

### 9.1. Enum có ý nghĩa rõ ràng

```java
public enum ConsentState {
    PENDING_CONFIRMATION,
    GRANTED,
    DENIED,
    WITHDRAWN,
    EXPIRED,
    INVALIDATED
}

public enum ConsentAction {
    GRANT,
    DENY,
    WITHDRAW
}
```

Trạng thái `NOT_ASKED` có thể được biểu diễn bằng **`Optional.empty()` khi tra cứu**, không cần phải đặt trong enum có hàng dữ liệu. `EXPIRED` và `INVALIDATED` thường do một quy trình quản trị/hệ thống có phê duyệt tạo ra, không nên cho client tự gửi tùy ý.

### 9.2. Kiểm tra chuyển trạng thái và phạm vi

```java
public final class ConsentTransitions {

    public static ConsentState next(
            ConsentState current,
            ConsentAction action,
            boolean validGrantEvidence
    ) {
        return switch (action) {
            case GRANT -> {
                if (!validGrantEvidence) {
                    throw new IllegalArgumentException(
                            "Cannot grant without valid evidence");
                }
                yield ConsentState.GRANTED;
            }
            case DENY -> ConsentState.DENIED;
            case WITHDRAW -> {
                // Có thể cần hỗ trợ yêu cầu rút lại lặp (idempotent).
                if (current == ConsentState.GRANTED
                        || current == ConsentState.WITHDRAWN) {
                    yield ConsentState.WITHDRAWN;
                }
                throw new IllegalStateException(
                        "No active consent to withdraw");
            }
        };
    }

    private ConsentTransitions() {}
}
```

Đây là ví dụ đơn giản hóa: nếu mục đích có xác nhận hai bước thì `GRANT` ban đầu phải vào `PENDING_CONFIRMATION`, chứ không được `GRANTED` trước khi xác minh. Khi nhận yêu cầu “dừng gửi” mà không có bản ghi trước đó, **không nên gây thất bại khiến thông điệp tiếp thị tiếp tục được gửi**. Có thể xử lý từ chối/danh sách suppression một cách phù hợp để bảo đảm an toàn và đúng kỳ vọng. Quy tắc chuyển trạng thái cần được review theo nghĩa nghiệp vụ và pháp lý.

### 9.3. Service ghi trạng thái và event theo chủ thể xác thực

```java
import java.time.Clock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConsentService {
    private final ConsentRepository repository;
    private final ConsentEventRepository events;
    private final ConsentOutbox outbox;
    private final ConsentPolicyCatalog catalog;
    private final Clock clock;

    // Constructor được lược bớt.

    @Transactional
    public ConsentState changeChoice(
            UUID authenticatedSubjectId,
            String purposeId,
            ConsentAction action,
            String serverVerifiedNoticeVersion,
            String channel
    ) {
        var purpose = catalog.requireApproved(purposeId);
        var current = repository.lockForUpdate(
                authenticatedSubjectId, purposeId, "default");

        boolean hasValidGrantEvidence =
                action == ConsentAction.GRANT
                && purpose.accepts(serverVerifiedNoticeVersion);

        ConsentState before = current
                .map(ConsentRecord::state)
                .orElse(null);

        ConsentState after = ConsentTransitions.next(
                before, action, hasValidGrantEvidence);

        long newVersion = current
                .map(c -> c.version() + 1)
                .orElse(1L);
        var when = clock.instant();
        UUID eventId = UUID.randomUUID();

        repository.saveCurrent(authenticatedSubjectId, purposeId,
                "default", after, serverVerifiedNoticeVersion,
                when, newVersion);

        events.append(eventId, authenticatedSubjectId, purposeId,
                before, after, serverVerifiedNoticeVersion,
                channel, when, newVersion);

        outbox.enqueue(eventId, authenticatedSubjectId, purposeId,
                after, newVersion, when);
        return after;
    }
}
```

**Giới hạn và điều kiện triển khai:**

- `ConsentRepository`, `ConsentEventRepository`, `ConsentOutbox`, `ConsentPolicyCatalog`, `ConsentRecord` chỉ là **giao diện/kiểu minh họa**; không có sẵn trong Spring.
- `authenticatedSubjectId` phải lấy từ nguồn xác thực hoặc cơ chế token được xác minh, **không tin vào ID do client tùy ý nhập**.
- `serverVerifiedNoticeVersion` phải được ràng buộc với nội dung/lần hiển thị thực tế bằng một cơ chế tin cậy; **không để client tự khai một phiên bản tùy ý rồi coi là bằng chứng**.
- `validGrantEvidence` ở đây **chỉ kiểm tra một phần điều kiện kỹ thuật**; còn phải kiểm tra tính tự nguyện, rõ ràng, cách thu, quyền người đại diện và các điều kiện khác khi áp dụng.
- `lockForUpdate` phải dùng cơ chế khóa/atomic upsert và ràng buộc duy nhất thực tế, kể cả khi **hàng chưa tồn tại**; không thể chỉ dựa trên một lệnh `SELECT FOR UPDATE` của hàng rỗng. Có thể dùng optimistic concurrency, khóa theo khóa nghiệp vụ hoặc upsert có điều kiện phù hợp.
- Quy trình hiện chưa xử lý idempotency key, thay đổi `PENDING_CONFIRMATION`, sự kiện từ hệ thống khác, hạn lưu hay rollback khi outbox không ghi được. Chúng cần có trong thiết kế sản xuất.

### 9.4. Chặn sử dụng dữ liệu nếu không có đồng ý có hiệu lực

Ví dụ hàm gác cổng trước một hoạt động **đã được đánh giá phải dựa vào đồng ý**:

```java
import java.util.UUID;

public final class ConsentGate {
    private final ConsentQuery consentQuery;
    private final ConsentPolicyCatalog catalog;

    public ConsentGate(
            ConsentQuery consentQuery,
            ConsentPolicyCatalog catalog
    ) {
        this.consentQuery = consentQuery;
        this.catalog = catalog;
    }

    public boolean mayProcess(UUID subjectId, String purposeId) {
        var policy = catalog.requireApproved(purposeId);
        if (!policy.requiresConsent()) {
            throw new IllegalArgumentException(
                "This gate only applies to consent-based processing");
        }

        return consentQuery.findCurrent(subjectId, purposeId, "default")
                .filter(c -> c.state() == ConsentState.GRANTED)
                .filter(c -> policy.accepts(c.noticeVersion()))
                .filter(c -> !policy.isExpired(c.changedAt()))
                .isPresent();
    }
}
```

**Quan trọng:** `mayProcess` kiểm tra một lớp điều kiện đồng ý; ứng dụng vẫn cần **phân quyền, giới hạn mục đích, dữ liệu tối thiểu, chính sách bên nhận và các điều kiện xử lý khác**. Nếu hệ thống lưu lựa chọn rút lại ở một nơi nhưng sender đọc cache quá cũ, thao tác gửi có thể vẫn sai. Cần cơ chế nhất quán đủ mạnh và chặn tại thời điểm sử dụng.

### 9.5. Không được dùng consent gate cho hoạt động có căn cứ khác

Ví dụ gửi mã vé theo một giao dịch và gửi bản tin là hai hoạt động riêng. Nếu cổng giao dịch có căn cứ hợp lệ độc lập, hệ thống không nên gắn quy tắc “không nhận bản tin thì không gửi vé” hoặc cố thay căn cứ sau khi người dùng rút đồng ý.

Ngược lại, khi việc gửi bản tin **thực sự dựa vào đồng ý**, sender phải kiểm tra trạng thái tại lúc gửi; `hasEmailAddress=true` không thay thế `ConsentGate`.

## 10. Đồng bộ rút lại đồng ý tới queue, SDK và bên nhận

Nơi cập nhật lựa chọn không phải lúc nào cũng là nơi đang xử lý dữ liệu:

- Một chiến dịch email đã được lập lịch từ hôm trước.
- Dữ liệu tiếp thị đã đi qua event bus.
- Client trình duyệt đã tải SDK phân tích/quảng cáo.
- Nhà cung cấp gửi SMS đang giữ bản danh sách.
- Kho phân tích có bản sao ID đã liên kết.

Nếu chỉ cập nhật `consent_current` mà không xử lý các đường này, **trạng thái nghiệp vụ và hành vi thực tế lệch nhau**.

### 10.1. Sự kiện đồng ý nên tối thiểu hóa payload

```json
{
  "eventId": "44444444-4444-4444-8444-444444444444",
  "subjectReference": "opaque-subject-ref",
  "purposeId": "event_newsletter_email",
  "state": "WITHDRAWN",
  "aggregateVersion": 12,
  "occurredAt": "2026-11-30T03:00:00Z"
}
```

Payload trên **không có email, tên hoặc số điện thoại** nếu downstream có thể sử dụng mã tham chiếu được cấp quyền để tìm đúng người. Tuy vậy, mã tham chiếu vẫn có thể là dữ liệu cá nhân; phải kiểm soát quyền, luồng truyền, log và retention.

### 10.2. Transactional outbox và consumer idempotent

Một quy trình thường gồm:

1. Service ghi trạng thái `WITHDRAWN` và outbox trong **một giao dịch**.
2. Worker đọc outbox, gửi event tới broker.
3. Consumer nhận event, kiểm tra `eventId`/phiên bản và cập nhật trạng thái mục đích trong hệ thống của mình.
4. Nếu event bị gửi trùng, consumer xử lý **idempotent**.
5. Nếu event đến sai thứ tự, consumer không cho phiên bản cũ ghi đè phiên bản mới.
6. Khi thông điệp thất bại, có retry, DLQ, cảnh báo và đối soát cho đến khi phạm vi yêu cầu được xử lý.
7. Sender kiểm tra điều kiện tại **thời điểm sắp thực hiện thao tác**, không chỉ tại thời điểm lập lịch chiến dịch.

**Ví dụ đua trạng thái:**

```text
10:00  Chủ thể đồng ý bản tin, version=8
10:01  Hệ thống lập lịch gửi bản tin
10:03  Chủ thể rút đồng ý, version=9
10:04  Worker lấy chiến dịch đã lập lịch
10:04  Worker phải kiểm tra trạng thái hiệu lực mới nhất trước khi gửi
```

Không gửi chỉ vì chiến dịch có snapshot `GRANTED` từ 10:01. Đồng bộ bất đồng bộ không cho phép bên xử lý mặc nhiên tiếp tục sử dụng trạng thái cũ khi đã biết việc rút lại. Cần xác định yêu cầu nhất quán, cơ chế chặn phù hợp, SLA và cách xử lý thao tác đang diễn ra theo nghĩa vụ thực tế.

### 10.3. Tránh sự kiện đến trễ làm sống lại đồng ý

Giả sử consumer nhận `WITHDRAWN version=12` rồi mới nhận `GRANTED version=11`. Nếu chỉ áp dụng event theo thứ tự nhận, hệ thống sẽ gửi lại quảng cáo sai.

Một consumer đúng cần:

```text
if incoming.aggregateVersion <= stored.aggregateVersion:
    ignore_duplicate_or_stale_event()
else:
    apply_new_state_if_sequence_is_valid()
```

Trong production, phải xử lý **khoảng trống phiên bản**: nếu nhận `version=14` khi mới có `version=12`, có thể cần đồng bộ lại authoritative state trước khi tiếp tục; không tự coi event thiếu là không quan trọng.

### 10.4. Cookie banner, SDK và client-side consent

Nếu một script quảng cáo chỉ được phép tải sau khi người dùng đồng ý trong bối cảnh pháp luật áp dụng, không được:

- Tải script trước rồi chỉ ẩn giao diện sau khi người dùng từ chối.
- Dùng localStorage `consent=true` như nguồn quyền duy nhất không kiểm chứng.
- Tiếp tục gửi event sau khi người dùng rút lại.
- Tự chuyển đồng ý của mục đích phân tích sang quảng cáo hoặc ngược lại.

Các giải pháp tag manager và CMP (consent management platform) có thể hỗ trợ truyền lựa chọn, nhưng **cấu hình thực tế và kết quả kiểm thử mạng** mới chứng minh được SDK có thực hiện giới hạn mục đích.

## 11. Đồng ý nhiều thiết bị, nhiều kênh và người không đăng nhập

Người dùng có thể đăng ký bản tin qua web, rút lại qua email, cập nhật trong ứng dụng di động, hoặc sử dụng nhiều tài khoản. Các kênh cần tham chiếu **cùng chủ thể và phạm vi mục đích** khi có cơ sở liên kết đáng tin.

### 11.1. Thứ tự và nguồn tin cậy của sự kiện

| Tình huống | Vấn đề | Cách quản trị |
| --- | --- | --- |
| Từ chối ở web, đồng ý trong app sau đó | Cần biết thao tác sau có hợp lệ và đúng chủ thể không | Ghi sự kiện, thời điểm, nguồn, thứ tự và bằng chứng |
| Rút lại qua link email | Không có phiên đăng nhập | Token có phạm vi, xác thực nguồn và idempotency |
| Người dùng không có account | Không thể dùng `userId` | Định danh theo ngữ cảnh liên hệ được quản lý hợp lệ, chống trộn người |
| Nhiều nhãn hàng | Không biết một lựa chọn áp dụng cho tất cả hay một nhãn | `context_key` và thông báo rõ phạm vi |
| Thay địa chỉ email | Đồng ý gắn với người hay địa chỉ liên hệ? | Quy định mô hình danh tính, xác minh địa chỉ mới và vòng đời mapping |
| Thiết bị offline đồng bộ muộn | Sự kiện có thể đến sau rút lại | Phiên bản, thời gian nguồn tin cậy và đối soát khi xung đột |

**Không tự động hợp nhất lựa chọn của hai cá nhân chỉ vì dùng chung thiết bị, số điện thoại hoặc địa chỉ email nhóm.** Các quy trình nhận dạng, liên kết và thay đổi liên hệ cũng phải tôn trọng quyền riêng tư và yêu cầu bảo mật.

### 11.2. Re-consent khi phạm vi thay đổi

Nếu tổ chức thêm một đối tác quảng cáo mới hoặc dùng dữ liệu cho một mục đích mới khác đáng kể, cần xem xét **liệu lựa chọn trước có bao phủ hoạt động mới hay không**. Không tự gắn đồng ý cũ sang mục đích mới chỉ bằng cách sửa `purpose_description` trong database.

Đồng thời, không phải mọi sửa lỗi chính tả hoặc đổi bố cục thông báo đều đòi hỏi xin đồng ý lại. Cần quản lý phiên bản và **đánh giá thay đổi thực chất** theo luật, phạm vi mục đích và kỳ vọng của chủ thể.

## 12. Rút lại đồng ý, xóa dữ liệu và bằng chứng lưu giữ

Ba việc sau không nên bị gộp:

1. **Rút lại đồng ý:** chấm dứt hoặc điều chỉnh xử lý **trong tương lai** dựa trên sự đồng ý đó theo pháp luật áp dụng.
2. **Xóa dữ liệu:** một quy trình khác cần xét mục đích/căn cứ còn hiệu lực, nghĩa vụ lưu giữ và phạm vi dữ liệu tại các hệ thống.
3. **Lưu bằng chứng đồng ý:** có thể còn mục đích giải trình hoặc yêu cầu pháp lý phù hợp sau khi rút lại, nhưng phải giới hạn thông tin và thời hạn cần thiết.

Ví dụ, người dùng rút đồng ý nhận bản tin nhưng vẫn có vé đang hiệu lực. Hệ thống phải dừng **bản tin** trong phạm vi bị rút lại, còn dữ liệu để cung cấp vé được xem xét theo căn cứ riêng. Tập bằng chứng rút lại có thể cần đủ thông tin để ngăn gửi lại nhầm; không nên lưu toàn bộ hồ sơ tiếp thị mãi mãi vì lý do này.

### 12.1. Ma trận vòng đời

| Tập dữ liệu | Mục đích | Khi rút đồng ý bản tin | Khi có yêu cầu xóa |
| --- | --- | --- | --- |
| `consent_current` | Gác cổng hoạt động bản tin | Chuyển sang `WITHDRAWN` hoặc trạng thái tương ứng | Xác định cần giữ trạng thái chặn trong phạm vi/lý do phù hợp |
| `consent_event` | Giải trình các lựa chọn | Ghi event rút lại mới | Đánh giá hạn lưu bằng chứng, hạn chế truy cập và loại dữ liệu không cần |
| Danh sách người nhận bản tin | Thực hiện chiến dịch | Loại khỏi tập eligible, hủy job chờ khi phù hợp | Xóa hoặc ngừng xử lý theo kết quả quyền và nghĩa vụ |
| Dữ liệu phục vụ giao dịch | Cung cấp vé/dịch vụ khác | Không mặc nhiên thay đổi | Đánh giá theo mục đích và căn cứ riêng |
| Hàng đợi gửi email | Vận chuyển thông điệp | Chặn ở bước gửi hoặc cập nhật job | Xử lý payload, retry và DLQ theo phạm vi |
| Dữ liệu tại đối tác | Gửi/đo theo hợp đồng | Chuyển trạng thái dừng và xác minh | Yêu cầu thích hợp và đối soát |
| Backup | Phục hồi sự cố | Không dùng bản sao cũ để phát sinh gửi lại | Chính sách vòng đời, tái áp dụng yêu cầu sau restore |

Không thể hứa “rút đồng ý = mọi bản sao dữ liệu bị xóa tức thì” nếu còn căn cứ/ngoại lệ hợp lệ hoặc kiến trúc lưu trữ không cho phép thao tác đó. Nhưng tổ chức cũng **không được lợi dụng ngoại lệ để tiếp tục hoạt động đã dựa trên đồng ý bị rút**.

### 12.2. Quyền của chủ thể dữ liệu

Tùy luật áp dụng, người dùng có thể có quyền được thông tin, truy cập, sửa, xóa, phản đối, hạn chế xử lý, rút đồng ý hoặc các quyền khác. Khi đáp ứng yêu cầu, cần:

- Xác minh người yêu cầu theo phương pháp tương xứng.
- Tra cứu các mục đích và trạng thái liên quan, kể cả kênh ngoài tài khoản.
- Phân biệt xử lý dựa vào đồng ý và xử lý có căn cứ khác.
- Ngừng hoặc điều chỉnh các luồng và bên nhận theo quyết định thực tế.
- Phản hồi trung thực trạng thái tiếp nhận/đã thực hiện/ngoại lệ hợp lệ.
- Theo dõi việc xóa/giảm dữ liệu và bằng chứng cần giữ theo nghĩa vụ, với owner rõ ràng.

**Không thay thế xử lý quyền bằng nút “xóa tất cả consent record”**, vì có thể làm mất cơ chế chặn gửi và dấu vết cần thiết, dẫn đến tái xử lý ngoài ý muốn.

## 13. Retention của dữ liệu đồng ý: bao lâu là đủ?

Không có một thời hạn cố định áp dụng cho mọi tổ chức và mọi loại sự đồng ý. Thời hạn nên xác định theo **mục đích quản lý lựa chọn, nghĩa vụ chứng minh, thời hiệu hoặc nghĩa vụ liên quan, mức rủi ro và luật áp dụng**.

Nên phân biệt:

- **Current state:** cần trong thời gian hệ thống còn có thể xử lý cho mục đích liên quan hoặc cần chặn xử lý sau từ chối/rút lại.
- **Historical events:** chỉ giữ số lượng và mức chi tiết đủ để giải trình, có thời hạn/tiêu chí xóa riêng và quyền truy cập chặt.
- **Snapshot notice/wording:** bản nội dung đã công bố cần được bảo toàn có kiểm soát trong phạm vi cần chứng minh.
- **Log vận hành:** thường không cần chứa dữ liệu cá nhân trực tiếp và không nên giữ cùng thời hạn với chứng cứ consent.
- **Backup:** có vòng đời riêng và quy trình khôi phục không làm sống lại trạng thái đồng ý cũ.

Khi một chủ thể rút đồng ý và sau đó muốn xóa tài khoản, retention policy phải giải thích **điều gì còn phải giữ để ngăn xử lý sai và giải trình hợp lệ**, và thời điểm tiêu hủy. Không dùng tính “append-only” để giữ vĩnh viễn bản ghi có danh tính.

## 14. Bảo mật trạng thái đồng ý và chống lạm dụng

Preference center và consent API có thể trở thành mục tiêu tấn công:

- Người khác gửi request rút lại/đồng ý thay chủ thể.
- Kẻ tấn công dùng token email cũ để thay lựa chọn.
- Một service nội bộ sửa `consent_current` trực tiếp bỏ qua event history.
- Quản trị viên mở tất cả trạng thái `GRANTED` bằng script.
- Hệ thống đa tenant cho phép tài khoản A đọc lịch sử đồng ý của B.
- API lộ toàn bộ email/IP/UA trong log bằng chứng.

Các kiểm soát nên xem xét:

1. **Xác thực và ràng buộc chủ thể:** lấy subject từ principal tin cậy hoặc token chức năng có phạm vi, chống đoán/hết hạn hợp lý.
2. **Phân quyền:** chỉ người/chủ thể hoặc bên có nhiệm vụ được truy cập và thay đổi những mục đích tương ứng.
3. **Bảo vệ thao tác trên trình duyệt:** quản lý session, CSRF khi dùng cookie-based auth, chống replay theo bối cảnh.
4. **Idempotency và kiểm soát đồng thời:** tránh double-submit hoặc event cũ mở lại trạng thái.
5. **Giới hạn quyền ghi DB:** không để consumer tùy ý chỉnh current state; dùng API/flow được kiểm soát.
6. **Giám sát thay đổi bất thường:** nhiều thay đổi trạng thái hoặc bulk update đáng ngờ cần được điều tra.
7. **Bảo vệ bằng chứng:** audit log, quyền đọc, giới hạn xuất, mã hóa khi phù hợp và retention.
8. **Kiểm thử nhiều tenant:** một tổ chức/nhãn hàng không tự truy cập lựa chọn của tổ chức khác nếu không được phép.

Mã `subjectId`, `purposeId` hoặc event ID có thể giúp giảm truyền email, nhưng **không phải dữ liệu vô danh mặc định**.

## 15. Kiểm thử trạng thái đồng ý

Một hệ thống đúng cần kiểm tra cả **trạng thái nội bộ** và **hành vi downstream**. Chỉ unit test `consent=true` không phát hiện được những lỗi phân tán.

### 15.1. Bảng kịch bản kiểm thử

| Kịch bản | Kết quả cần xác nhận |
| --- | --- |
| Người dùng chưa từng được hỏi | Hoạt động dựa vào đồng ý không được chạy |
| Người dùng chủ động từ chối | State `DENIED`; không tạo dữ liệu hoặc job cho mục đích bị từ chối |
| Người dùng cấp đồng ý hợp lệ | State `GRANTED` kèm đúng purpose, nội dung và bằng chứng |
| Cần xác nhận hai bước | `PENDING_CONFIRMATION` chưa được phép xử lý; sau xác nhận hợp lệ mới `GRANTED` |
| Người dùng rút lại | State `WITHDRAWN`; những thao tác tương lai dựa vào đồng ý phải dừng |
| Người dùng rút lại nhiều lần | Kết quả an toàn/idempotent; không mở lại trạng thái |
| Sau rút lại người dùng đồng ý lại | Có sự kiện mới, bằng chứng mới và version cao hơn |
| Thông báo đổi mục đích đáng kể | Không tự chuyển `GRANTED` sang phạm vi xử lý mới |
| Sender có job cũ | Trước khi gửi kiểm tra nguồn trạng thái hiệu lực, không dùng snapshot cũ |
| Event đến sai thứ tự | Event cũ không ghi đè trạng thái mới |
| Event thất bại ở consumer | Retry/alert/đối soát, không tuyên bố đã đồng bộ khi chưa |
| API consent không đọc được | Với hoạt động bắt buộc có consent: fail closed hoặc cơ chế chặn được thiết kế |
| Khách A yêu cầu đổi trạng thái khách B | Không đổi được dữ liệu của B |
| Dịch vụ giao dịch không dựa trên consent bản tin | Vẫn thực hiện trong phạm vi và căn cứ xử lý độc lập |
| Xóa tài khoản và khôi phục backup | Không hồi sinh lựa chọn `GRANTED` đã rút trước khi restore |

### 15.2. Unit test Java cho quy tắc chuyển trạng thái

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ConsentTransitionsTest {

    @Test
    void validGrantMayActivate() {
        assertEquals(ConsentState.GRANTED,
            ConsentTransitions.next(
                null, ConsentAction.GRANT, true));
    }

    @Test
    void invalidGrantIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> ConsentTransitions.next(
                null, ConsentAction.GRANT, false));
    }

    @Test
    void withdrawalStopsPreviouslyGrantedConsent() {
        assertEquals(ConsentState.WITHDRAWN,
            ConsentTransitions.next(
                ConsentState.GRANTED,
                ConsentAction.WITHDRAW, false));
    }

    @Test
    void repeatWithdrawalDoesNotReactivate() {
        assertEquals(ConsentState.WITHDRAWN,
            ConsentTransitions.next(
                ConsentState.WITHDRAWN,
                ConsentAction.WITHDRAW, false));
    }
}
```

Unit test này kiểm tra riêng một hàm chuyển trạng thái. Chưa kiểm tra cơ chế chứng minh consent, phân quyền, giao dịch, đồng bộ queue, cache, SDK hoặc hạn lưu. Cần thêm integration/e2e test và kiểm thử giao diện/network theo công nghệ triển khai.

### 15.3. Kiểm thử quyền riêng tư ở trình duyệt và bên ngoài

Một thử nghiệm thực tế cần hỏi:

- Khi mặc định chưa lựa chọn, SDK quảng cáo hoặc script theo dõi không được phép có **tải hay truyền dữ liệu** không?
- Khi từ chối, có cookie/ID tiếp thị được tạo hoặc gửi tiếp không?
- Khi rút lại ở app, web và preference center có cùng trạng thái sau khi đồng bộ không?
- Khi rút lại ngay trước lúc chiến dịch gửi, sender có chặn đúng không?
- Nhà cung cấp có xác nhận xử lý lệnh dừng hoặc xóa trong phạm vi thích hợp không?
- Metadata về thao tác đồng ý có bị log/đưa sang analytics ngoài mục đích không?
- Người chưa đăng nhập có thể rút lại an toàn mà không làm lộ tài khoản người khác không?

## 16. Đo lường chất lượng và xử lý sự cố

Các chỉ số quản trị nên tập trung vào **độ chính xác và khả năng thực thi lựa chọn**, không chỉ tỷ lệ người dùng đồng ý.

| Chỉ số | Điều muốn biết | Cảnh báo |
| --- | --- | --- |
| Tỷ lệ hoạt động dựa vào consent có `purpose_id` rõ | Phạm vi lựa chọn có được quản trị không | Purpose quá rộng vẫn có thể sai |
| Tỷ lệ `GRANTED` có bằng chứng hợp lệ | Có thể giải trình nguồn trạng thái | Có timestamp không chứng minh UI hợp lệ |
| Độ trễ lan truyền rút lại | Bao lâu downstream nhận thay đổi | Giá trị trung bình có thể che lỗi nghiêm trọng |
| Số event mất/trùng/sai thứ tự chưa xử lý | Độ tin cậy của hệ thống sự kiện | Phải có retry/đối soát và không phát tán thêm |
| Số job gửi bị chặn vì consent không hợp lệ | Kiểm soát tại thời điểm dùng có hoạt động | Không xem chặn là lỗi cần bỏ qua |
| Số nguồn dữ liệu có quyền cập nhật trực tiếp | Có lối đi vòng consent service không | Quyền quá rộng tạo rủi ro |
| Số yêu cầu quyền chưa xử lý tại đối tác | Có thiếu liên kết hoặc workflow không | Không tuyên bố hoàn thành dựa vào nguồn nội bộ |
| Số mục đích/notice quá hạn rà soát | Catalog có còn đúng thực tế không | Rà soát theo thay đổi và rủi ro |

**Không dùng tỷ lệ consent cao làm mục tiêu để biện minh giao diện ép buộc.** Một hệ thống có nhiều người từ chối nhưng phản ánh đúng quyết định có thể bảo vệ quyền riêng tư tốt hơn hệ thống “tỷ lệ chấp thuận 99%” do dark patterns.

### 16.1. Khi phát hiện đã gửi sau khi người dùng rút lại

Một cách ứng phó gồm:

1. Dừng hoặc giới hạn ngay luồng bị ảnh hưởng khi có thể.
2. Xác định thời điểm lựa chọn thay đổi, các event đã nhận, job đã gửi và người bị ảnh hưởng.
3. Khôi phục trạng thái nguồn đúng, đối soát consumer và giảm rủi ro gửi tiếp.
4. Đánh giá tính chất sự cố và nghĩa vụ xử lý/thông báo theo quy định áp dụng cùng các bên có trách nhiệm.
5. Khắc phục nguyên nhân (cache cũ, không kiểm tra trước khi gửi, event sai thứ tự, mapping sai purpose).
6. Kiểm thử lại và duy trì bằng chứng tối thiểu, không sao chép toàn bộ danh sách người dùng không cần thiết vào báo cáo sự cố.

## 17. Privacy by Design và PIA/DPIA cho hệ thống consent

Consent management bản thân cũng xử lý dữ liệu về hành vi lựa chọn của người dùng, do đó cần Privacy by Design:

- **Mục đích riêng:** consent platform dùng dữ liệu chủ yếu để quản lý lựa chọn và giải trình, không tự dùng lịch sử consent để lập hồ sơ quảng cáo.
- **Tối thiểu hóa:** chỉ ghi bằng chứng đủ cần, giới hạn IP/UA và giảm chi tiết định danh trong event bus.
- **Tách quyền:** người vận hành marketing không được tự chỉnh trạng thái đã từ chối/rút lại.
- **Minh bạch:** giao diện giải thích trạng thái và khả năng thay đổi dễ hiểu.
- **Vòng đời:** có retention cho lựa chọn, bằng chứng, logs, backups và đối tác.
- **Rủi ro:** đánh giá việc thu đồng ý qua nhiều thiết bị, dùng công cụ tự động, profiling, theo dõi và liên kết định danh.

Một PIA/DPIA hoặc đánh giá tương ứng, khi được yêu cầu bởi pháp luật hoặc mức rủi ro, nên xem:

1. Loại mục đích, nhóm chủ thể, loại dữ liệu được mở/khóa bằng consent.
2. Cách thu lựa chọn và rủi ro thiếu tự nguyện/thiếu thông tin.
3. Data flow từ UI đến preference service, queue, tag manager, nhà cung cấp và backup.
4. Các tình huống rút lại muộn, cache cũ, race condition, định danh nhầm và event lỗi.
5. Cách xử lý dữ liệu trẻ em/nhóm dễ bị tổn thương hoặc dữ liệu đặc biệt nếu áp dụng.
6. Biện pháp kỹ thuật, chính sách, kiểm thử, chủ sở hữu và rủi ro còn lại.

**Có hệ thống consent không đồng nghĩa mọi hoạt động sử dụng dữ liệu là hợp lệ.** Việc thiết kế mục đích và chọn cơ sở xử lý phải được đánh giá trước; công nghệ chỉ giúp thực hiện và chứng minh các lựa chọn đó.

## 18. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Một `consent=true` cho mọi mục đích | Không biết phạm vi đã đồng ý | Quản lý theo purpose và context, có notice riêng |
| Không phân biệt chưa hỏi, từ chối và rút lại | Dễ diễn giải sai trạng thái | State machine và event history rõ |
| Mặc định true khi mất kết nối | Tiếp tục xử lý khi không đủ chứng cứ | Fail closed với hoạt động dựa vào đồng ý |
| Coi click là bằng chứng hợp lệ duy nhất | Bỏ qua UI ép buộc, thiếu thông báo | Kiểm tra cả nội dung và điều kiện thu lựa chọn |
| Dùng consent để hợp thức hóa mọi mục đích | Nhầm lẫn căn cứ, mục đích và điều kiện | Mapping từng processing activity và cơ sở |
| Chỉ cập nhật DB khi rút lại | Queue, SDK và nhà cung cấp vẫn xử lý | Outbox, đồng bộ consumer, kiểm tra lúc dùng |
| Chỉ kiểm tra consent lúc lập lịch | Job vẫn gửi sau khi rút lại | Kiểm tra trạng thái mới nhất trước thao tác |
| Event cũ ghi đè event mới | Rút lại bị “mở lại” | Version, idempotency và đối soát gap |
| Thay mục đích nhưng giữ nguyên consent cũ | Người dùng chưa chọn phạm vi mới | Đánh giá thay đổi, lựa chọn mới nếu cần |
| Xóa toàn bộ lịch sử ngay lúc rút lại | Mất bằng chứng và cơ chế chặn gửi | Retention tối thiểu, audit và suppression phù hợp |
| Giữ IP/UA và lịch sử mãi mãi | Tạo kho dữ liệu theo dõi ngoài mục đích | Giới hạn bằng chứng, thời hạn và quyền truy cập |
| Bắt đồng ý bản tin mới được mua vé | Có nguy cơ ép buộc mục đích phụ | Tách giao dịch và bản tin tùy chọn |
| Đồng ý một nhãn hàng tự động dùng cho tất cả | Phạm vi và người nhận không rõ | Context và giải thích phạm vi rõ ràng |
| Tin `noticeVersion` do client tự khai | Có thể giả mạo bằng chứng | Server xác minh phiên bản/nonce/lần hiển thị |
| Chỉ kiểm thử unit state | Không phát hiện gửi mail sai, SDK tải sớm | Integration, e2e và network tests |

## 19. Checklist triển khai quản lý đồng ý

- [ ] Mỗi hoạt động dựa vào đồng ý có mục đích rõ, owner và căn cứ xử lý được đánh giá.
- [ ] Tách consent khỏi preference đơn thuần và các hoạt động có căn cứ độc lập.
- [ ] Lựa chọn rõ ràng, không mặc định bật và không gộp các mục đích độc lập khi không phù hợp.
- [ ] Có trạng thái phân biệt chưa hỏi, chờ xác nhận, đồng ý, từ chối, rút lại và trường hợp hết/không còn hiệu lực.
- [ ] Chỉ `GRANTED` hợp lệ trong phạm vi mới cho phép hoạt động dựa vào consent.
- [ ] Bằng chứng lưu purpose, notice, thời điểm, cách thu, ngữ cảnh và chủ thể ở mức cần thiết.
- [ ] Notice/version gắn với nội dung thực sự được trình bày; không tin đầu vào client tùy ý.
- [ ] Preference center và kênh rút lại dễ tiếp cận, có xử lý trạng thái trung thực.
- [ ] Cập nhật current state, event history và outbox nhất quán; có version và idempotency.
- [ ] Consumer không cho event cũ ghi đè trạng thái rút lại mới; có đối soát và cảnh báo.
- [ ] Sender/SDK kiểm tra điều kiện ngay lúc xử lý và chặn khi trạng thái thiếu hoặc không hợp lệ.
- [ ] Đã kiểm kê queue, DLQ, cache, client SDK, bản sao analytics, nhà cung cấp và backup.
- [ ] Có quy trình xử lý quyền truy cập, sửa, xóa và rút lại theo pháp luật áp dụng.
- [ ] Có hạn lưu cho trạng thái, event evidence, log và backup; không giữ vô thời hạn chỉ vì giải trình.
- [ ] Quyền đọc/ghi được giới hạn, có kiểm tra identity và tenant, chống CSRF/replay khi thích hợp.
- [ ] Có kiểm thử trạng thái, phân quyền, race condition, mất kết nối, restore và rút lại nhiều kênh.
- [ ] Các thay đổi mục đích/notice/bên nhận hoặc xử lý rủi ro cao được rà soát và PIA/DPIA khi cần.

## 20. Bài tập thực hành

### Bài tập 1 — Tìm lỗi trong một bản ghi

Hệ thống lưu:

```json
{
  "customerId": "cust-001",
  "consent": true,
  "updatedAt": "2026-11-30"
}
```

**Yêu cầu:** Chỉ ra ít nhất sáu thông tin hoặc điều kiện còn thiếu nếu giá trị này được dùng để cho phép gửi bản tin và quảng cáo hành vi.

*Gợi ý:* thiếu purpose cụ thể, kênh/phạm vi, notice/wording, cách thu, bằng chứng hành động chủ động, trạng thái rút lại, thời điểm có vùng giờ, kiểm tra điều kiện pháp lý và bên nhận. Không thể suy ra đồng ý quảng cáo từ một boolean chung.

### Bài tập 2 — Viết bảng chuyển trạng thái

**Bối cảnh:** Người dùng chưa được hỏi, sau đó chọn nhận bản tin, rút lại, rồi đăng ký nhận lại qua web. Một request đồng ý cũ gửi từ điện thoại offline đến server sau khi người dùng rút lại.

**Yêu cầu:** Viết trình tự event có `purposeId`, `state`, `version`, `occurredAt`; mô tả cơ chế không cho sự kiện cũ ghi đè trạng thái mới.

*Gợi ý:* dùng server-authoritative version, xác minh source và bằng chứng mỗi lần grant, idempotency; nếu sự kiện đến từ nguồn offline không đảm bảo thứ tự và tính mới, xử lý xung đột theo quy tắc đã duyệt thay vì mặc định thời gian client là đáng tin.

### Bài tập 3 — Rút lại ngay trước khi gửi

**Bối cảnh:** 09:00 người dùng đồng ý nhận bản tin. 10:00 hệ thống lên lịch email. 10:01 người dùng rút lại. 10:02 worker bắt đầu gửi.

**Yêu cầu:** Xác định nơi phải kiểm tra trạng thái và các hành động cần thực hiện với queue, sender, nhà cung cấp và nhật ký.

*Gợi ý:* sender phải kiểm tra nguồn trạng thái đủ mới trước thao tác gửi, chặn job không hợp lệ; đồng bộ event thay đổi, xử lý retry/DLQ và báo cáo trạng thái. Không chỉ dựa trên snapshot khi job được tạo.

### Bài tập 4 — Giao diện đồng ý không tự nguyện

**Bối cảnh:** Form đăng ký nhận vé yêu cầu đánh dấu “Tôi đồng ý nhận mọi ưu đãi và chia sẻ dữ liệu với các đối tác” mới cho gửi vé.

**Yêu cầu:** Phân tách mục đích, nêu điểm có thể thiếu tự nguyện và đề xuất giao diện sửa.

*Gợi ý:* tách dữ liệu cần cho giao dịch và phần tiếp thị tùy chọn; cho phép hoàn tất nhận vé khi không chọn quảng cáo; thông báo rõ phạm vi, không đánh dấu sẵn, cung cấp cơ chế thay đổi/rút lại.

### Bài tập 5 — Quyền xóa và bằng chứng đồng ý

**Bối cảnh:** Một người đã rút đồng ý, yêu cầu xóa tài khoản. Công ty muốn xóa mọi bản ghi; nhóm pháp lý nói có thể cần giữ bằng chứng giới hạn để giải trình.

**Yêu cầu:** Đề xuất retention cho `consent_current`, `consent_event`, dữ liệu tiếp thị, queue và backup; giải thích vì sao không nên giữ vô thời hạn.

*Gợi ý:* phân biệt nhu cầu dừng xử lý với yêu cầu xóa, xem căn cứ và nghĩa vụ lưu hợp lệ; giữ bằng chứng tối thiểu trong thời hạn cần thiết, giảm danh tính trực tiếp, hạn chế truy cập, cập nhật đối tác và kiểm tra khi phục hồi backup.

### Bài tập 6 — Kiểm thử đa thiết bị và đối tác

**Bối cảnh:** Web, mobile và đối tác SMS đọc trạng thái từ các cache khác nhau; một thiết bị vừa rút đồng ý nhưng hệ thống mobile vẫn hiển thị đã đồng ý và đối tác SMS vẫn gửi thông báo tiếp thị.

**Yêu cầu:** Thiết kế tối thiểu năm ca kiểm thử tích hợp, nêu kết quả phải xác nhận.

*Gợi ý:* rút lại tại web và đối soát trạng thái mobile; event sai thứ tự; worker gửi khi cache không truy cập được; đối tác trả ACK muộn; restore cache cũ; kiểm thử quyền của hai tài khoản dùng chung thiết bị. Cần đo độ trễ lan truyền và bảo đảm các thao tác thực tế tuân thủ trạng thái hiệu lực.

## 21. Ghi nhớ

1. **Đồng ý có phạm vi cụ thể**: cần xác định chủ thể, mục đích, ngữ cảnh, thông báo và hành động lựa chọn; không dùng một boolean chung.
2. **Current state và event history có vai trò khác nhau**: hệ thống phải biết được phép xử lý bây giờ không, đồng thời giải trình vì sao và khi nào trạng thái thay đổi.
3. **Rút lại phải có hiệu lực trên các luồng thực tế**, không chỉ thay đổi một dòng database; sender, queue, SDK và bên nhận cần kiểm soát và đối soát.
4. **Không có consent hợp lệ thì không thực hiện hoạt động dựa vào consent**; cũng không lạm dụng consent để thay thế việc xác định căn cứ xử lý khác.
5. **Quyền riêng tư tiếp tục sau khi rút lại**: bảo vệ bằng chứng tối thiểu, thực thi yêu cầu quyền, quản lý lưu giữ, xóa, chia sẻ và đánh giá tác động.

> **Câu hỏi code review:** “Tại thời điểm một service sắp dùng dữ liệu cho mục đích này, hệ thống lấy đâu ra bằng chứng rằng sự đồng ý *đúng chủ thể, đúng mục đích, đúng phạm vi, còn hiệu lực và chưa bị rút lại*—và nếu trạng thái thay đổi giữa lúc lập lịch với lúc thực thi, service sẽ làm gì?”
