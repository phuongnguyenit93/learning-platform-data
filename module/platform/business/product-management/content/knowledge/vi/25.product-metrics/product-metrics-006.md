# Thiết kế tracking plan cho event, thuộc tính và định danh

> **Trọng tâm bài học:** Thiết kế tracking plan từ câu hỏi sản phẩm đến điều kiện phát event, thuộc tính và định danh để tính lại được chỉ số một cách nhất quán. **Nguyên tắc cốt lõi:** Ghi nhận sự thật nghiệp vụ tại nguồn có thể xác nhận nó, giữ nguyên nghĩa khi gửi lại hoặc đổi phiên bản và chỉ thu dữ liệu trong phạm vi được phép.

## Mục tiêu học tập

- Phân biệt ý định gửi yêu cầu, kết quả nghiệp vụ và trạng thái hiển thị để chọn đúng điểm phát event.
- Thiết kế bảng tracking plan có điều kiện phát, nguồn chuẩn, kiểu thuộc tính và quy tắc bắt buộc cho từng sự kiện.
- Áp dụng quy tắc định danh, chuyển tài khoản và chống trùng mà không gán nhầm hành vi giữa người dùng.
- Tính chỉ số kích hoạt từ các event có liên kết đúng đối tượng, actor và cửa sổ thời gian.
- Xây dựng tiêu chí nghiệm thu bao phủ dữ liệu đến muộn, bản sao, thay đổi schema và quyền thu thập.

Một nhóm sản phẩm thấy tỷ lệ kích hoạt tăng sau khi đổi màn hình tạo công việc. Nhưng phiên bản mới gửi sự kiện “tạo thành công” ngay lúc người dùng nhấn Lưu, còn phiên bản cũ chỉ gửi sau khi máy chủ lưu dữ liệu. Biểu đồ tăng chưa chứng minh sản phẩm tốt hơn: nhóm đã thay đổi cả cách đo.

Trong quản lý sản phẩm, dữ liệu phải giúp kiểm chứng vấn đề, đánh giá giải pháp và quyết định ưu tiên. Tracking plan là bản đặc tả để người làm sản phẩm, kỹ sư và người phân tích thống nhất **hành vi nào được ghi nhận, khi nào ghi nhận, kèm dữ kiện gì và thuộc về ai**. Nó cần được thiết kế trước khi dùng số liệu để điều chỉnh lộ trình hoặc đánh giá một đợt ra mắt.

## 1. Tracking plan là hợp đồng về ý nghĩa dữ liệu

Một danh sách như `screen_view`, `click`, `success` chưa đủ để triển khai. Hai kỹ sư có thể hiểu `success` theo hai cách khác nhau; người phân tích không thể biết nên đếm người, lượt thử hay giao dịch.

Tracking plan có thể tổ chức thành bảng hoặc tài liệu có quản lý phiên bản. Điểm cốt lõi là mỗi sự kiện có đặc tả và người chịu trách nhiệm. Cách xem đặc tả sự kiện như hợp đồng giữa bên tạo và bên sử dụng dữ liệu cũng được mô tả trong [tài liệu tracking plan của Snowplow](https://docs.snowplow.io/docs/event-studio/tracking-plans/).

Một bản dùng được cần trả lời:

- **Vì sao đo?** Câu hỏi và quyết định sản phẩm nào cần dữ liệu này?
- **Ghi nhận điều gì?** Một sự kiện biểu diễn một sự thật hay một ý định?
- **Điều kiện phát là gì?** Có ví dụ được phát và không được phát không?
- **Thuộc tính nào cần có?** Kiểu dữ liệu, tập giá trị và ý nghĩa khi thiếu là gì?
- **Ai và đối tượng nào liên quan?** Phân biệt người thao tác, tài khoản tổ chức, phiên và đối tượng nghiệp vụ.
- **Dữ liệu được kiểm soát thế nào?** Nguồn phát, chống trùng, quyền thu thập, người phụ trách và cách kiểm tra.

Ba tài liệu có liên quan nhưng không thay thế nhau:

| Tài liệu | Câu hỏi chính | Ví dụ |
|---|---|---|
| Định nghĩa chỉ số | Tử số, mẫu số, cửa sổ và tập đối tượng là gì? | Tỷ lệ tài khoản mới tự tạo và hoàn thành một công việc trong bảy ngày |
| Tracking plan | Cần thu dữ liệu nào, với ý nghĩa và cấu trúc gì? | `task_created`, `task_completed`, định danh người và công việc |
| Báo cáo phân tích | Từ dữ liệu thực tế, điều gì đã xảy ra? | Nhóm đăng ký tuần này kích hoạt thấp hơn tuần trước |

Đặc tả kỹ thuật đúng cấu trúc chưa bảo đảm đúng nghĩa kinh doanh. Một bản ghi có đầy đủ trường vẫn sai nếu `task_created` được phát trước khi công việc tồn tại.

## 2. Đi từ quyết định sản phẩm đến bộ sự kiện tối thiểu

### Tình huống xuyên suốt

**Nhịp là sản phẩm quản lý công việc giả định dùng riêng cho bài học.** Người dùng đăng ký, mở biểu mẫu, tạo công việc và đánh dấu hoàn thành. Mỗi công việc thuộc một workspace. Nhóm đang cân nhắc đơn giản hóa biểu mẫu để giúp người mới trải nghiệm giá trị nhanh hơn.

Câu hỏi chính: “Người mới có tự tạo và hoàn thành công việc không, và họ gặp trở ngại ở bước nào?”

Định nghĩa kích hoạt trong ca này:

> Một tài khoản người dùng mới được kích hoạt nếu chính người đó tạo thành công ít nhất một công việc bằng cách nhập thủ công, rồi chính người đó hoàn thành công việc ấy trong khoảng từ lúc đăng ký đến trước thời điểm đủ 7 × 24 giờ.

Các điều kiện đi kèm:

- Đơn vị đếm là `user_id`, không phải workspace, thiết bị hay số lượt sự kiện.
- `account_created` là lúc tài khoản được tạo thành công trên máy chủ, không phải lúc mở ứng dụng lần đầu hoặc đăng nhập.
- Tài khoản thử nghiệm, tài khoản tự động và môi trường ngoài production không thuộc tập phân tích. Nguồn phân loại các tài khoản này phải được quản lý, không suy từ hành vi ít hay nhiều.
- Chỉ so sánh các nhóm đã đi hết cửa sổ bảy ngày, đồng thời chờ khoảng trễ nhận dữ liệu đã thống nhất.
- Công việc từ mẫu không tính vào định nghĩa “tự nhập thủ công”. Hoàn thành công việc do người khác tạo cũng không tính.
- Các tài khoản trong dữ liệu giả định đều thuộc phạm vi thu thập được phê duyệt. Khi áp dụng thật, phải xác định phạm vi quan sát và cách xử lý việc rút quyền thu thập; không coi nhóm không được phép theo dõi là nhóm không kích hoạt.

Với từng người dùng có thời điểm đăng ký `t0`, điều kiện là tồn tại một công việc thỏa mãn:

```text
created.user_id = completed.user_id = account.user_id
created.task_id = completed.task_id
created.workspace_id = completed.workspace_id
created.creation_method = "manual"
t0 <= created.occurred_at <= completed.occurred_at < t0 + 7 ngày
```

Mỗi người chỉ được tính một lần, dù họ hoàn thành nhiều công việc. Công thức tỷ lệ là số người thỏa mãn điều kiện chia cho số người mới đủ điều kiện trong cùng nhóm đăng ký. Mẫu số bằng không thì tỷ lệ không xác định, không gán thành 0%.

### Ánh xạ câu hỏi sang dữ liệu

| Câu hỏi | Dữ liệu cần | Quyết định hỗ trợ |
|---|---|---|
| Có bao nhiêu tài khoản mới đủ điều kiện? | `account_created`, định danh và phân loại tài khoản | Xác định mẫu số và nhóm đăng ký |
| Người mới có tiếp cận biểu mẫu không? | `task_create_form_viewed`, vị trí mở | Cân nhắc thay đổi lối vào |
| Mở biểu mẫu rồi có gửi không? | `task_create_submitted`, định danh lần mở và lần thử | Cân nhắc giảm ma sát nhập liệu |
| Gửi rồi có được hệ thống chấp nhận không? | `task_created`, `task_create_rejected`, cùng mã lần thử | Phân biệt trở ngại giao diện và lỗi nghiệp vụ |
| Có đạt giá trị sau khi tạo không? | `task_completed` nối với công việc đã tạo | Cân nhắc hướng dẫn sau bước tạo |

Không phải mọi câu hỏi đều cần thêm event. Loại công việc có thể là thuộc tính của `task_created`; không cần tạo một tên event cho từng loại. Cũng không cần thu mọi phím bấm để trả lời câu hỏi về hoàn thành công việc.

## 3. Định nghĩa sự kiện trước khi đặt tên

### Ý định, kết quả và trạng thái không giống nhau

Trong luồng tạo công việc:

```mermaid
flowchart TD
    F["Biểu mẫu thực sự hiển thị"] --> S["Giao diện chấp nhận gửi yêu cầu hợp lệ"]
    S --> B{"Máy chủ xử lý nghiệp vụ"}
    B -->|"Lưu thành công"| C["task_created: công việc đã tồn tại"]
    B -->|"Xác nhận từ chối"| R["task_create_rejected: kết quả từ chối"]
    C --> D["Kiểm tra hợp đồng và khử trùng"]
    R --> D
    D --> J["Phân nhóm event và nối đúng khóa của từng loại"]
    J --> M["Tính phễu hoặc chỉ số kích hoạt trong cửa sổ"]
```

Các mốc tương ứng là `task_create_form_viewed`, `task_create_submitted`, `task_created` và `task_create_rejected`.

Một yêu cầu bị mất mạng hoặc hết thời gian chờ chưa chứng minh máy chủ đã từ chối. Máy chủ có thể đã lưu công việc nhưng phản hồi không đến thiết bị. Vì vậy:

- Không phát `task_created` chỉ vì người dùng nhấn Lưu.
- Không phát `task_create_rejected` chỉ vì thiết bị không nhận được phản hồi.
- Không coi mọi lần gửi chưa có kết quả là “người dùng bỏ cuộc”. Có thể kết quả chưa đến kho dữ liệu hoặc liên kết định danh bị thiếu.
- Lỗi xác thực ngay trên biểu mẫu là tình huống khác lỗi từ chối phía máy chủ. Chỉ thêm sự kiện cho lỗi tại biểu mẫu nếu có câu hỏi phân tích cần nó.

### Quy ước tên trong bài

Dùng tiếng Anh, chữ thường và dấu gạch dưới, theo cấu trúc đối tượng rồi hành động hoặc trạng thái đã xảy ra: `task_created`, `task_completed`. Đây là quy ước của ca học tập, không phải định dạng bắt buộc của mọi nền tảng.

| Nên dùng | Tránh dùng | Lý do |
|---|---|---|
| `task_created` | `success` | Nêu rõ kết quả nghiệp vụ |
| `task_create_submitted` | `save_button_clicked` cho chỉ số tạo thành công | Phân biệt gửi yêu cầu với kết quả |
| `task_created` và `creation_method=manual` | `manual_task_created_android_v3` | Không nhét chiều phân tích và phiên bản ứng dụng vào tên |
| `task_completed` và `task_id` | `task_742_completed` | Không sinh tên event theo từng đối tượng |

Từ điển cần giải thích các từ dễ nhầm: “created” là đã lưu bền vững; “submitted” là giao diện chấp nhận gửi; “viewed” là thành phần đã thực sự hiển thị, không phải chỉ tải dữ liệu nền.

## 4. Thiết kế các lớp thuộc tính

Một thuộc tính cần có lý do sử dụng. Mỗi trường mới làm tăng công triển khai, kiểm tra, lưu trữ và bảo vệ dữ liệu.

### 4.1. Phân biệt ngữ cảnh sự kiện và hồ sơ hiện tại

| Lớp dữ liệu | Ví dụ | Cách hiểu |
|---|---|---|
| Vỏ sự kiện dùng chung | `event_id`, `occurred_at`, `source` | Mô tả bản ghi và nguồn gốc |
| Thuộc tính riêng của hành vi | `task_id`, `creation_method`, `error_code` | Giải thích sự kiện cụ thể |
| Trạng thái tại thời điểm xảy ra | `plan_at_event` | Gói dịch vụ khi hành vi diễn ra |
| Hồ sơ người dùng hiện tại | Gói dịch vụ hiện tại của người dùng | Có thể thay đổi sau sự kiện |
| Ngữ cảnh tổ chức | `workspace_id`, vai trò tại thời điểm thao tác nếu cần | Gắn hành vi với đúng đơn vị sử dụng |

Nếu người dùng nâng cấp hôm nay, không được tự diễn giải mọi hành vi tuần trước là hành vi của người đã trả phí. Với câu hỏi lịch sử, chọn một trong hai cách và ghi rõ: lưu ảnh chụp thuộc tính tại thời điểm sự kiện, hoặc nối với bảng lịch sử có khoảng hiệu lực. Nối với hồ sơ hiện tại chỉ trả lời câu hỏi về phân nhóm theo trạng thái hiện tại.

### 4.2. Vỏ sự kiện dùng trong Nhịp

Các tên trường dưới đây là hợp đồng nội bộ minh họa. Khi dùng một công cụ cụ thể, cần ánh xạ sang schema và trường dành riêng của công cụ đó.

| Trường | Kiểu | Quy tắc trong ca này |
|---|---|---|
| `event_id` | string | Bắt buộc; duy nhất cho một lần xảy ra của sự kiện, giữ nguyên khi gửi lại cùng bản ghi |
| `event_name` | string | Bắt buộc; thuộc danh mục tên đã được duyệt |
| `schema_version` | integer | Bắt buộc; phiên bản đặc tả của loại event, không phải phiên bản ứng dụng |
| `occurred_at` | string thời gian | Bắt buộc; thời điểm xảy ra theo ISO 8601 có múi giờ, chuẩn hóa lưu theo UTC |
| `received_at` | string thời gian | Do tầng tiếp nhận gán khi nhận; không lấy trực tiếp từ một trường do thiết bị tự khai |
| `source` | enum string | `client` hoặc `backend`; nơi tạo sự kiện |
| `origin_platform` | enum string | `web`, `android`, `ios`, `unknown`; nền tảng khởi phát thao tác, không đồng nhất với nguồn phát |
| `environment` | enum string | `production`, `staging`, `development`; được tầng thu thập kiểm soát |
| `user_id` | string | Bắt buộc với các sự kiện trong luồng đã đăng nhập của ca này; định danh người thao tác |
| `anonymous_id` | string | Có điều kiện cho hành vi trước đăng nhập nếu được phép thu thập; không bắt buộc trong các event sau đăng nhập của ví dụ |
| `workspace_id` | string | Bắt buộc với sự kiện công việc; không bắt buộc với đăng ký khi workspace chưa tồn tại |
| `session_id` | string | Có điều kiện với event giao diện; không dùng thay `user_id` và không tự bịa cho event backend |

Nếu phân tích theo phiên, cần định nghĩa riêng thời điểm bắt đầu, kết thúc và thời gian không hoạt động để tách phiên. Không mặc định các SDK có cùng định nghĩa phiên.

### 4.3. Từ điển thuộc tính riêng

| Thuộc tính | Kiểu, giá trị | Ý nghĩa và ràng buộc |
|---|---|---|
| `task_id` | string không rỗng | ID công việc đã tồn tại, ổn định và duy nhất trong phạm vi được đặc tả |
| `attempt_id` | string không rỗng | Một ý định gửi tạo công việc; dùng nối gửi yêu cầu với kết quả |
| `form_instance_id` | string không rỗng | Một lần mở biểu mẫu; có thể chứa nhiều lần thử gửi |
| `creation_method` | enum: `manual`, `template` | Cách tạo trong phạm vi luồng giao diện của bài; chưa bao gồm nhập hàng loạt |
| `entry_point` | enum: `onboarding`, `task_list`, `unknown` | Lối vào luồng; backend nhận ngữ cảnh hợp lệ từ yêu cầu, không suy đoán từ màn hình hiện tại |
| `error_code` | enum có từ điển | Mã lỗi nghiệp vụ như `permission_denied`, `quota_exceeded`; không phải nội dung thông báo tự do |
| `plan_at_event` | enum: `free`, `paid`, `unknown` | Gói workspace tại thời điểm sự kiện; backend xác định từ trạng thái có hiệu lực |
| `signup_method` | enum: `email`, `sso` | Phương thức đăng ký; không chứa địa chỉ email hoặc thông tin đăng nhập |

Với mỗi trường, ghi rõ bắt buộc ở event nào. `task_id` bắt buộc khi công việc đã được tạo nhưng không có ở yêu cầu tạo bị từ chối. Dùng chung một danh sách thuộc tính không có nghĩa mọi trường phải xuất hiện trong mọi event.

### 4.4. Thiếu, rỗng và không biết

Cần phân biệt:

- **Không áp dụng:** `task_id` không có trên `account_created`.
- **Không biết nhưng được hợp đồng cho phép:** `origin_platform=unknown` khi máy chủ không xác định được nền tảng khởi phát.
- **Vi phạm hợp đồng:** `task_created` thiếu `task_id`.
- **Giá trị rỗng không hợp lệ:** `user_id=""` không phải một người dùng hợp lệ.

Không chuyển mọi giá trị thiếu thành `unknown` để vượt kiểm tra. Không gửi lẫn số `1`, chuỗi `"1"` và boolean `true` cho cùng một trường. Với trường tiền hoặc thời lượng, phải bổ sung đơn vị và cách làm tròn; `duration=5` là chưa đủ rõ.

ID thường có nhiều giá trị phân biệt nhưng cần cho nối dữ liệu và khử trùng. Ngược lại, không đưa nội dung tự do như tên công việc vào một chiều phân tích chỉ để “biết thêm”. Có thể dùng thuộc tính được giới hạn như `has_due_date` nếu thực sự cần trả lời câu hỏi về độ phức tạp của biểu mẫu.

## 5. Thiết kế định danh để không đếm sai người

### Các định danh có vai trò khác nhau

| Định danh | Đại diện cho | Không nên dùng để thay thế |
|---|---|---|
| `anonymous_id` | Một ngữ cảnh trình duyệt hoặc bản cài trước khi biết tài khoản | Một người duy nhất trên mọi thiết bị |
| `user_id` | Một tài khoản người dùng đã xác thực | Email, tên hiển thị hoặc workspace |
| `workspace_id` | Một không gian làm việc hoặc tổ chức | Người đang thao tác |
| `session_id` | Một phiên theo quy tắc đã định nghĩa | Toàn bộ vòng đời người dùng |
| `task_id` | Một đối tượng công việc | Một lượt hoàn thành hoặc một người |
| `event_id` | Một lần xảy ra của sự kiện | Đối tượng nghiệp vụ tồn tại lâu dài |
| `attempt_id` | Một lần thử gửi theo ý định nghiệp vụ | Mỗi lần thử truyền lại qua mạng |

Trong các hệ thống có cơ chế Identify, cần phân biệt ID ẩn danh và ID tài khoản. Segment mô tả sự phân biệt này và khuyến nghị dùng ID cơ sở dữ liệu ổn định thay email hoặc username cho User ID. Xem [đặc tả Identify của Segment](https://www.twilio.com/docs/segment/connections/spec/identify). Cơ chế nối và hợp nhất cụ thể vẫn phải kiểm tra theo công cụ, SDK và đích nhận dữ liệu đang dùng.

### Vòng đời minh họa

```text
Chưa đăng nhập trên thiết bị A: anonymous_id = a_1
Đăng ký thành công:             user_id = u_1
Sau đăng ký:                   sự kiện đã xác thực dùng user_id = u_1
Đăng nhập trên thiết bị B:     cùng user_id = u_1
Đăng xuất khỏi thiết bị A:     xóa ngữ cảnh tài khoản khỏi tracking phía client
Khách tiếp theo dùng A:        ngữ cảnh ẩn danh mới theo chính sách đã định
```

Việc liên kết hành vi trước đăng ký với `u_1` chỉ thực hiện khi được phép và có bằng chứng xác thực phù hợp. Không tự hợp nhất hai tài khoản vì cùng thiết bị, IP, tên hay hành vi giống nhau. Một thiết bị có thể dùng chung; một người cũng có thể có nhiều thiết bị.

Phải ghi rõ thêm:

- Máy chủ lấy `user_id` của người thao tác từ phiên xác thực, không tin tùy ý một ID do client gửi lên.
- Khi đăng xuất hoặc chuyển tài khoản, sự kiện mới không được mang ID của tài khoản trước. Kiểm tra cả ngữ cảnh lưu đệm trong SDK và các đích nhận dữ liệu.
- Bản ghi đã xếp hàng trước khi đăng xuất phải giữ đúng ngữ cảnh tại lúc xảy ra, nếu việc gửi còn được phép. Không gắn lại chúng sang người đăng nhập sau.
- Khi đổi workspace, cập nhật `workspace_id` cho các hành vi sau đó; không đổi `user_id` nếu vẫn cùng tài khoản.
- Nếu hai tài khoản được hợp nhất trong nghiệp vụ, cần quy tắc ánh xạ có kiểm soát và quyết định rõ cách xem lịch sử. Không âm thầm viết lại mọi định danh trong dữ liệu thô.

Một chỉ số theo workspace cần đếm workspace. Một chỉ số theo người cần đếm người. Không được đổi đơn vị chỉ vì công cụ mặc định hiển thị “unique users”.

## 6. Bảng tracking plan cho luồng tạo và hoàn thành công việc

Phạm vi phiên bản đầu: đăng ký và luồng tạo công việc từ giao diện đã đăng nhập; công việc tạo thủ công hoặc từ mẫu. Chưa bao gồm nhập hàng loạt, tác vụ hệ thống hay API tích hợp. Các hành vi ngoài phạm vi phải được đặc tả trước khi đưa vào cùng phép đo.

Vỏ sự kiện ở mục 4 áp dụng cho toàn bộ bảng. Các trường riêng liệt kê dưới đây là bắt buộc, trừ khi ghi rõ có điều kiện.

| Event | Điều kiện phát chính xác | Nguồn chuẩn | Thuộc tính riêng | Không phát khi |
|---|---|---|---|---|
| `account_created` | Máy chủ tạo tài khoản mới thành công | Backend | `signup_method` | Mở form đăng ký, đăng ký lỗi, đăng nhập tài khoản cũ |
| `task_create_form_viewed` | Biểu mẫu tạo đã hiển thị cho người dùng; một lần cho mỗi `form_instance_id` | Client | `form_instance_id`, `entry_point`, `creation_method` | Tải trước màn hình, vẽ lại cùng biểu mẫu |
| `task_create_submitted` | Một ý định gửi mới vượt kiểm tra phía giao diện và được đưa vào luồng gửi yêu cầu | Client | `form_instance_id`, `attempt_id`, `entry_point`, `creation_method` | Nhấn nút nhưng dữ liệu không hợp lệ; gửi lại cùng yêu cầu do lỗi mạng |
| `task_created` | Công việc mới được lưu bền vững, gắn với đúng yêu cầu tạo | Backend | `task_id`, `attempt_id`, `creation_method`, `entry_point`, `plan_at_event` | Nhấn Lưu, hiển thị tạm bằng giao diện lạc quan, chỉ đọc lại công việc cũ |
| `task_create_rejected` | Máy chủ có kết quả cuối cùng xác nhận từ chối yêu cầu tạo | Backend | `attempt_id`, `error_code` | Client hết thời gian chờ mà chưa biết kết quả; lỗi trước bước gửi |
| `task_completed` | Máy chủ lưu chuyển trạng thái công việc từ `open` sang `done` do người dùng thực hiện | Backend | `task_id` | Mở lại màn hình, đồng bộ lại cùng trạng thái, gửi lại yêu cầu đã xử lý |

Quy tắc bổ sung:

1. `user_id` là người thực hiện sự kiện. Người hoàn thành không nhất thiết là người tạo; truy vấn kích hoạt phải nối hai event và kiểm tra người thao tác trùng nhau.
2. `task_created` và `task_completed` có `workspace_id`. Trong ca này công việc không chuyển workspace; nếu sản phẩm bổ sung khả năng đó, cần cập nhật hợp đồng và quy tắc nối.
3. Khi mở lại một công việc đã hoàn thành, rồi hoàn thành nó lần nữa, đó là lần chuyển trạng thái mới với `event_id` mới. Chỉ số kích hoạt vẫn tính người đó tối đa một lần.
4. Backend là nguồn chuẩn cho kết quả nghiệp vụ. Nếu client cần ghi nhận đã nhận phản hồi để đo trải nghiệm, dùng event khác với ý nghĩa riêng, không gửi thêm một bản `task_created` như một kết quả độc lập.
5. Với mỗi `attempt_id`, thiết kế nghiệp vụ mong muốn một kết quả cuối cùng: tạo được một công việc hoặc bị từ chối. Mã lần thử chỉ giúp liên kết dữ liệu; chống tạo hai công việc còn cần cơ chế xử lý yêu cầu lặp của hệ thống sản phẩm.

### Đơn vị đếm của các phễu

Có thể dùng cùng bảng sự kiện để tạo nhiều phân tích, nhưng phải nêu đơn vị:

- **Tỷ lệ người đạt kích hoạt:** đếm `user_id` đủ điều kiện, nối theo cùng công việc.
- **Tỷ lệ biểu mẫu có gửi:** số `form_instance_id` có ít nhất một lần gửi chia cho số lần mở biểu mẫu. Đây không phải tỷ lệ người dùng.
- **Tỷ lệ lần thử tạo thành công:** số `attempt_id` có `task_created` chia cho số lần thử đã gửi trong cùng phạm vi và cửa sổ quan sát kết quả.

Không lấy tổng `task_created` chia tổng `task_create_form_viewed` rồi gọi là tỷ lệ chuyển đổi người dùng. Một người có thể mở nhiều biểu mẫu; một biểu mẫu có thể gửi nhiều lần sau khi sửa lỗi.

Khi nối các bước client và backend, kiểm tra mức độ khớp `attempt_id`. Backend có kết quả nhưng thiếu bước client có thể do thu thập bị chặn hoặc bị mất; không tự tạo event client giả để làm phễu đẹp hơn.

## 7. Sản phẩm mẫu: tracking plan từ đặc tả đến nghiệm thu

Bảng tổng hợp giúp nhìn toàn luồng. Kỹ sư vẫn cần mô tả đủ sâu cho từng sự kiện quan trọng. Với `task_created`, đặc tả có thể là:

| Mục | Nội dung thống nhất trong ca học tập |
|---|---|
| Mục đích | Xác định công việc đã được tạo và đo kích hoạt sau đăng ký |
| Phiên bản | `schema_version=1` |
| Điều kiện nghiệp vụ | Giao dịch tạo công việc đã thành công; đối tượng có ID ổn định |
| Điểm triển khai | Backend tại điểm có thể xác nhận việc lưu đã hoàn tất; cần cơ chế bảo đảm không bỏ sót giữa lưu nghiệp vụ và đưa sự kiện vào luồng gửi |
| Số lần ghi nhận mong muốn | Một sự kiện logic cho mỗi công việc mới trong phạm vi; có thể có nhiều lần truyền cùng bản ghi |
| Khóa khử trùng | `event_id`; thêm đối soát theo `task_id` để phát hiện cùng kết quả bị tạo nhiều ID event |
| Định danh | Người tạo từ xác thực backend; workspace thực sự sở hữu công việc |
| Tính đầy đủ | Tất cả trường bắt buộc ở bảng sự kiện và vỏ chung phải hợp lệ |
| Quyền riêng tư | Không chứa tiêu đề, nội dung công việc hoặc dữ liệu đăng nhập |
| Trách nhiệm | PM sở hữu ý nghĩa; kỹ sư backend sở hữu điểm phát; người phụ trách dữ liệu sở hữu kiểm tra đầu vào |
| Nghiệm thu | Tạo một công việc thật trong môi trường thử nghiệm; kiểm tra từ nguồn đến bảng đã khử trùng và truy vấn kích hoạt mẫu |

Ví dụ dưới đây là **bản ghi sau khi tầng tiếp nhận bổ sung `received_at`**, không phải lệnh gọi trực tiếp cho một SDK cụ thể. Toàn bộ ID và thời gian là dữ liệu giả định.

```json
{
  "event_id": "evt_01_task_742_created",
  "event_name": "task_created",
  "schema_version": 1,
  "occurred_at": "2026-07-01T10:00:00.000Z",
  "received_at": "2026-07-01T10:00:02.000Z",
  "source": "backend",
  "origin_platform": "android",
  "environment": "production",
  "user_id": "u_17",
  "workspace_id": "w_09",
  "properties": {
    "task_id": "t_742",
    "attempt_id": "attempt_308",
    "creation_method": "manual",
    "entry_point": "onboarding",
    "plan_at_event": "free"
  }
}
```

Ba cách đọc sai cần tránh:

- `origin_platform=android` không có nghĩa event được phát bởi ứng dụng Android. `source=backend` mới mô tả nơi phát.
- Thời gian nhận chậm hai giây không phải thời gian người dùng nhập biểu mẫu. Đo thời gian nhập cần các mốc phù hợp và cách nối rõ ràng.
- `plan_at_event=free` là trạng thái lúc tạo, không phải một khẳng định rằng tài khoản sẽ luôn dùng gói miễn phí.

### Hành trình đầu-cuối và đầu ra bàn giao

PM bàn giao bảng sáu event ở mục 6, từ điển ở mục 4 và đặc tả `task_created` ở trên cho kỹ sư và QA. Để kiểm chứng bộ đặc tả này thực sự dùng được, nhóm chạy một tài khoản thử có dữ liệu **giả định** dưới đây. Phép tính minh họa dùng môi trường production mô phỏng; khi kiểm thử thật ở staging phải giữ `environment=staging` và không đưa dữ liệu thử vào báo cáo production.

Đầu vào: `u_17` đăng ký qua email lúc 01/07/2026 09:00 UTC, đủ điều kiện phân tích và được phép thu thập trong ca giả định. Sau đó người này ở workspace `w_09`, gói `free`, tự nhập công việc trên Android qua onboarding. Mọi mốc trong bảng đều ngày 01/07/2026, múi giờ UTC; dữ liệu nhận trong vòng hai giây và được truy vấn sau khi hết cửa sổ cùng khoảng chờ đã định.

| Bước | `event_id` và event | `occurred_at` | Định danh, thuộc tính riêng cần kiểm chứng |
|---|---|---|---|
| Tài khoản được lưu | `evt_account_17` / `account_created` | 09:00:00 | `user_id=u_17`, `signup_method=email`; chưa yêu cầu workspace |
| Biểu mẫu hiển thị | `evt_form_308` / `task_create_form_viewed` | 09:59:10 | `u_17`, `w_09`, `form_instance_id=form_308`, `entry_point=onboarding`, `creation_method=manual` |
| Gửi ý định hợp lệ | `evt_submit_308` / `task_create_submitted` | 09:59:30 | Cùng actor, workspace và form; `attempt_id=attempt_308`, `entry_point=onboarding`, `creation_method=manual` |
| Lưu công việc | `evt_01_task_742_created` / `task_created` | 10:00:00 | Bản JSON ở trên: `u_17`, `w_09`, `t_742`, `attempt_308` |
| Tự hoàn thành | `evt_742_done_1` / `task_completed` | 10:05:00 | `user_id=u_17`, `workspace_id=w_09`, `task_id=t_742`; nguồn backend |

Các bản ghi đều dùng vỏ ở mục 4, `schema_version=1`, ID không rỗng và `received_at` do tầng nhận gán. Bảng hành trình là bộ dữ liệu nghiệm thu, không thay thế các trường bắt buộc của payload. Bảng đầu ra mong đợi sau chuẩn hóa và khử trùng:

| Người dùng | Công việc nối được | Tự tạo thủ công | Tự hoàn thành trong cửa sổ | `activated` |
|---|---|---|---|---|
| `u_17` | `w_09` / `t_742` | Có | Có, trước 08/07/2026 09:00 UTC | `true` |

Với đúng một tài khoản đủ điều kiện trong tập kiểm thử, kết quả là **1/1 = 100%**. Đây chỉ là kết quả nghiệm thu bộ dữ liệu mẫu, không phải bằng chứng một thay đổi giao diện làm tăng kích hoạt.

### Quy tắc nghiệm thu Given–When–Then

| Mã | Given: điều kiện đầu | When: thao tác hoặc tình huống | Then: kết quả bắt buộc |
|---|---|---|---|
| AC1 | `u_17` xác thực trong `w_09`, yêu cầu `attempt_308` hợp lệ | Backend lưu công việc `t_742` thành công | Một sự kiện logic `task_created` có actor lấy từ xác thực, cùng workspace và mã lần thử; không có `task_create_rejected` cho lần thử đó |
| AC2 | Bản ghi `evt_01_task_742_created` đã được tiếp nhận | Hệ thống truyền lại cùng bản ghi hai lần | Giữ `event_id`, thời gian xảy ra và thuộc tính ban đầu; bảng đã khử trùng vẫn chỉ có một sự kiện logic |
| AC3 | Máy chủ đã lưu `t_742` nhưng phản hồi về client bị mất | Client chưa biết kết quả và thử truyền lại cùng yêu cầu | Không suy ra bị từ chối; giữ `attempt_308`, đối chiếu kết quả xử lý lặp để không tạo thêm công việc; backend vẫn là nguồn kết quả chuẩn |
| AC4 | Tài khoản, event tạo và event hoàn thành đã hợp lệ | Chạy phép tính sau mốc chờ dữ liệu | Nối cùng actor, task, workspace và xét thời gian xảy ra; chỉ đếm `u_17` một lần vào tử số |

Ba lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Tách ý định và kết quả:** `task_create_submitted` chỉ cho biết đã gửi; `task_created` mới xác nhận dữ liệu được lưu. Nhờ đó không kết luận sai khi giao diện lạc quan hoặc mạng mất phản hồi.
2. **Tách ba loại khóa:** `form_instance_id` theo lần mở, `attempt_id` theo ý định gửi và `event_id` theo lần xảy ra. Nhờ đó retry kỹ thuật không làm tăng cả số lần thử lẫn số kết quả.
3. **Nối đúng người và đối tượng:** giữ `task_id` cùng `workspace_id` và actor trên cả hai event nghiệp vụ. Chỉ nối theo người sẽ cho phép ghép nhầm một công việc người đó tạo với công việc khác mà họ hoàn thành.

**Nhánh ngoại lệ:** nếu backend trả `quota_exceeded` thay vì lưu thành công, đầu ra là `task_create_rejected` có `attempt_308` và mã lỗi, không có `task_id` giả và không có event tạo cho lần thử đó. Khi người dùng sửa điều kiện rồi chủ động gửi lại, tạo `attempt_id` mới; không sửa lịch sử lần thử cũ. Nếu cùng `event_id` lại xuất hiện với hai `task_id` khác nhau, cách ly xung đột để điều tra thay vì coi đó là bản sao hợp lệ.

## 8. Quy tắc gửi lại, thứ tự và dữ liệu đến muộn

### Giữ ổn định ý nghĩa khi mạng không ổn định

Không giả định “gọi hàm tracking một lần” đồng nghĩa “kho dữ liệu nhận đúng một bản”. Tracking plan cần nêu cách xử lý bản sao và bản ghi thiếu.

- **Gửi lại cùng sự kiện:** giữ nguyên `event_id`, `occurred_at` và dữ kiện của lần xảy ra ban đầu. Không tạo một sự kiện mới chỉ vì đường truyền thất bại.
- **Sự kiện mới thật sự:** có `event_id` mới. Ví dụ hoàn thành lại sau khi mở lại công việc là một lần chuyển trạng thái khác.
- **Cùng ý định tạo, gửi lại yêu cầu:** giữ `attempt_id`; không tăng số lần thử phân tích chỉ vì hệ thống tự truyền lại.
- **Người dùng sửa sau kết quả từ chối rồi gửi lại:** tạo `attempt_id` mới, có thể vẫn cùng `form_instance_id`.
- **Khử trùng ở tầng dữ liệu:** thống nhất phạm vi duy nhất của khóa, thời gian giữ khóa và cách xử lý bản sao có nội dung mâu thuẫn. Không âm thầm chọn ngẫu nhiên một bản.

Trong ví dụ, `event_id` được yêu cầu duy nhất trên toàn luồng dữ liệu của Nhịp. Nếu một hệ thống chỉ bảo đảm ID duy nhất trong từng nguồn, khóa khử trùng phải bao gồm nguồn. Cửa sổ khử trùng cũng cần bao phủ khả năng gửi lại và nạp lại lịch sử đã được cho phép.

### Thời gian xảy ra khác thời gian nhận

`occurred_at` phục vụ thứ tự và cửa sổ hành vi; `received_at` giúp theo dõi độ trễ đường truyền. Một sự kiện hoàn thành trong ngày thứ bảy có thể đến kho ở ngày thứ tám.

Đặc tả nên ghi:

1. Thời gian do ai tạo, dùng múi giờ nào và giữ độ chính xác đến mức nào.
2. Cách xử lý đồng hồ thiết bị lệch; không chỉ sắp xếp theo thời điểm nhận rồi kết luận thứ tự hành vi.
3. Mốc đóng nhóm phân tích và khoảng chờ dữ liệu đến muộn.
4. Khi nào số liệu là tạm tính; cách cập nhật lại hoặc công bố bản điều chỉnh.

Trong ca này, kết quả nghiệp vụ dùng thời gian backend. Giả định báo cáo kích hoạt chờ thêm 24 giờ sau khi hết cửa sổ bảy ngày trước khi xem là đủ ổn định cho bài tập. Đây là lựa chọn minh họa, không phải mức trễ chuẩn cho mọi sản phẩm. Dữ liệu đến sau mốc đó không bị đổi thành hành vi ngoài cửa sổ; nhóm cần chính sách bổ sung số liệu và thông báo ảnh hưởng.

Không lấy mẫu ngẫu nhiên độc lập từng event trong chuỗi kích hoạt rồi tính tỷ lệ như dữ liệu đầy đủ. Việc mất một mắt xích có thể biến người đã kích hoạt thành người chưa kích hoạt. Nếu buộc phải lấy mẫu, cần thiết kế mẫu, phép ước lượng và công bố phạm vi riêng.

## 9. Thu thập vừa đủ và kiểm soát quyền truy cập

Tracking plan phải mô tả dữ liệu được phép thu, không chỉ dữ liệu kỹ thuật có thể gửi.

Với Nhịp, không cần đưa vào analytics: tên và nội dung công việc, mật khẩu, mã đăng nhập, access token, địa chỉ email hay toàn bộ URL có tham số tự do. Các trường này có thể làm lộ thông tin mà không giúp tính kích hoạt. Chọn ID giả danh và thuộc tính có phạm vi rõ thay vì sao chép đối tượng nghiệp vụ nguyên vẹn.

Một mục quản trị dữ liệu nên ghi:

| Nội dung | Câu hỏi cần chốt |
|---|---|
| Mục đích | Trường này phục vụ câu hỏi và quyết định nào? |
| Điều kiện thu thập | Sự kiện có được phép gửi trong trạng thái quyền hiện tại không? |
| Đích nhận | Kho nội bộ, công cụ phân tích hay bên thứ ba nào thực sự cần trường này? |
| Truy cập | Ai được xem dữ liệu chi tiết và ai chỉ cần số tổng hợp? |
| Lưu giữ | Dữ liệu thô và dữ liệu tổng hợp được giữ bao lâu, theo chính sách nào? |
| Xóa và rút quyền | Ai thực hiện, phạm vi ở nguồn và đích đến gồm những gì? |

Không coi `user_id` giả danh là dữ liệu chắc chắn không thể nhận diện. Bảng ánh xạ, workspace và lịch sử hành vi có thể làm tăng khả năng liên kết. Băm email cũng không tự biến email thành dữ liệu vô danh.

Gửi từ backend không phải cách lách lựa chọn quyền riêng tư của người dùng. Cờ trong payload cũng không thay thế việc thực thi chính sách ở hệ thống thu thập và các đích nhận. Phương án thực tế cần được người có trách nhiệm về dữ liệu và quyền riêng tư của tổ chức xem xét.

## 10. Duy trì hợp đồng khi sản phẩm thay đổi

### Ai quyết định điều gì?

- **PM:** chốt câu hỏi, ý nghĩa sự kiện, phạm vi chỉ số và mức ưu tiên triển khai. PM không cần tự viết SDK nhưng phải phân biệt ý định và kết quả nghiệp vụ.
- **Kỹ sư:** xác nhận điểm phát, nguồn dữ kiện, định danh xác thực, retry và giới hạn kỹ thuật.
- **Người phân tích hoặc kỹ sư dữ liệu:** kiểm tra khả năng tính chỉ số, nối dữ liệu, khử trùng và lịch sử phiên bản.
- **QA:** kiểm tra hành vi thật và các nhánh lỗi, không chỉ xem một payload mẫu.
- **Người phụ trách quyền riêng tư:** kiểm tra mục đích, phạm vi, đích nhận và chính sách liên quan.

Mỗi event cần một chủ sở hữu rõ để xử lý khi nghĩa dữ liệu thay đổi hoặc bị lỗi. Tên nhóm chung chung mà không có đầu mối xử lý thường làm sự cố bị bỏ ngỏ.

### Quản lý thay đổi

Một luồng quản lý nội bộ có thể là: đề xuất → duyệt ý nghĩa và cấu trúc → triển khai ở môi trường thử nghiệm → nghiệm thu → phát hành → theo dõi → ngừng dùng khi có thay thế.

| Thay đổi | Cách xử lý nên ghi trong hợp đồng |
|---|---|
| Thêm thuộc tính tùy chọn | Kiểm tra công cụ nhận có chấp nhận; quy định giá trị khi bản cũ chưa gửi |
| Thêm giá trị vào enum | Kiểm tra schema và báo cáo dùng danh sách đóng; cập nhật trước khi phát giá trị mới |
| Đổi một trường từ tùy chọn sang bắt buộc | Lập lộ trình tương thích với bản ứng dụng cũ; không mặc định dữ liệu lịch sử đã có trường |
| Đổi `task_created` từ “đã lưu” sang “đã nhấn Lưu” | Thay đổi ý nghĩa; không giữ nguyên hợp đồng và nối chuỗi số liệu như không có gì xảy ra |
| Đổi kiểu hoặc đơn vị của trường | Tạo phiên bản tương thích theo chính sách đã chọn, kèm phép chuyển đổi nếu có |
| Ngừng một event | Xác định báo cáo phụ thuộc, người dùng dữ liệu và ngày ngừng; giữ khả năng giải thích lịch sử |

Không phải mọi thay đổi đều giải quyết bằng cách thêm hậu tố `_v2` vào tên. Có thể quản lý phiên bản schema riêng, nhưng phải xác định cách công cụ và truy vấn phân biệt các phiên bản. Trong thời gian hai phiên bản cùng tồn tại, cần lớp chuẩn hóa hoặc quy tắc chọn rõ ràng để tránh đếm cả hai cho cùng hành vi.

## 11. Nghiệm thu và theo dõi sức khỏe dữ liệu

Đặc tả nên chứa những trường hợp có thể kiểm chứng. “Đã thấy event trên màn hình debug” mới chứng minh một phần đường đi.

| Kịch bản kiểm tra | Kết quả mong đợi |
|---|---|
| Mở cùng biểu mẫu, giao diện vẽ lại nhiều lần | Một `task_create_form_viewed` cho cùng `form_instance_id` |
| Nhấn Lưu khi dữ liệu chưa hợp lệ | Không có `task_created`; không có `task_create_submitted` theo quy ước của bài |
| Tạo thành công một công việc thủ công | Một kết quả nghiệp vụ chuẩn, có `task_id`, `attempt_id`, actor và workspace đúng |
| Máy chủ lưu thành công nhưng phản hồi về client bị mất | Không coi là từ chối; gửi lại cùng yêu cầu không làm tăng số công việc mới |
| Gửi lại cùng bản ghi analytics nhiều lần | Tầng đã khử trùng chỉ còn một sự kiện logic |
| Máy chủ từ chối do vượt hạn mức | Có `task_create_rejected` với `error_code=quota_exceeded`, không có `task_created` cho cùng lần thử |
| Người B hoàn thành công việc do A tạo | Actor của `task_completed` là B; không làm A hoặc B thỏa điều kiện tự tạo rồi tự hoàn thành công việc ấy |
| Đăng xuất A rồi đăng nhập B trên cùng thiết bị | Hành vi mới của B không mang ID hoặc workspace cũ của A |
| Một kết quả đến kho chậm | Dùng `occurred_at` để xét cửa sổ; báo cáo cập nhật theo chính sách dữ liệu muộn |
| Thu hồi quyền thu thập liên quan | Không tiếp tục gửi dữ liệu trái chính sách qua client hoặc backend |

Trước phát hành, thực hiện một hành trình có kiểm soát từ giao diện đến nơi dữ liệu được dùng: thao tác → bản ghi nguồn → tầng tiếp nhận → bảng đã chuẩn hóa và khử trùng → phép tính chỉ số mẫu. Kiểm tra bằng các ID giả định đã biết để không cần xem nội dung công việc.

Sau phát hành, theo dõi tối thiểu:

- Tỷ lệ thiếu trường bắt buộc, sai kiểu và sai enum theo event, nguồn, phiên bản.
- Tỷ lệ bản sao theo `event_id` và trường hợp một công việc có nhiều event tạo chuẩn khác nhau.
- Mức độ khớp giữa `attempt_id` gửi và kết quả, có xét độ trễ và khác biệt phạm vi quan sát.
- Số kết quả tạo so với dữ liệu nghiệp vụ cùng điều kiện lọc và cùng kỳ. Chênh lệch không luôn là lỗi tracking, nhưng cần giải thích được.
- Độ trễ nhận dữ liệu và những khoảng không có sự kiện bất thường.
- Thay đổi tỷ lệ sự kiện có định danh hợp lệ hoặc phạm vi được phép đo, vì chúng ảnh hưởng tính so sánh.

Ngưỡng cảnh báo cần dựa trên mức nền và mức chấp nhận của từng luồng. Không áp một tỷ lệ lỗi chung cho mọi event. Nếu phát hiện điểm phát sai nghĩa, khoanh vùng phiên bản và khoảng thời gian bị ảnh hưởng trước khi dùng biểu đồ đó để quyết định sản phẩm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Phát `task_created` ngay khi nhấn Lưu | Nhầm ý định với sự thật đã được lưu; lỗi máy chủ cũng bị tính thành thành công | Sai: click → created. Đúng: gửi hợp lệ → submitted; backend xác nhận lưu → created; nghiệm thu thêm ca timeout |
| Client và backend cùng phát hai kết quả tạo độc lập | Không chỉ định nguồn chuẩn; một công việc bị đếm hai lần dù hai payload đều hợp lệ | Chọn backend làm nguồn kết quả; nếu cần đo nhận phản hồi trên client thì dùng event có ý nghĩa khác; đối soát mỗi `task_id` với số kết quả tạo |
| Retry tạo `event_id` hoặc `attempt_id` mới cho cùng hành vi | Trộn lần truyền với lần xảy ra và ý định gửi; làm tăng số lần thử và số kết quả | Giữ khóa khi truyền lại; chỉ tạo `attempt_id` mới khi người dùng chủ động gửi ý định mới sau một kết quả đã biết |
| B đổi tài khoản nhưng event vẫn mang `user_id` của A | Ngữ cảnh SDK lưu đệm chưa được xóa; phễu, cohort và quyền truy cập bị gán nhầm | Xóa ngữ cảnh tài khoản lúc đăng xuất, đặt đúng B khi xác thực; giữ riêng ngữ cảnh gốc cho bản ghi A đã xếp hàng, không gắn lại theo tài khoản lúc gửi |
| Dùng `received_at` để loại hành vi khỏi cửa sổ bảy ngày | Nhầm thời điểm nhận với thời điểm xảy ra; loại nhầm người hoàn thành đúng hạn nhưng dữ liệu đến muộn | Dùng `occurred_at` cho cửa sổ, theo dõi độ trễ bằng `received_at`; áp khoảng chờ và cơ chế bổ sung số liệu đã công bố |
| Gửi toàn bộ đối tượng công việc để “sau này cần” | Không ràng buộc mục đích và danh sách trường; có thể đưa nội dung riêng tư vào analytics và tăng chi phí kiểm soát | Chỉ cho phép các trường đã duyệt như ID và enum; chặn tiêu đề, nội dung, token ở tầng phát lẫn tầng nhận; kiểm tra đích nhận bằng payload thử |
| Đổi kiểu hoặc nghĩa thuộc tính mà không cập nhật hợp đồng | Bản mới và cũ trộn trong báo cáo; đường biểu diễn thay đổi vì cách đo thay vì hành vi | Duyệt phiên bản schema, kiểm tra tương thích ứng dụng cũ và đánh dấu khoảng ảnh hưởng; không âm thầm coi hai nghĩa là cùng chuỗi |

## Bài thực hành

Bốn bài dưới đây độc lập; các ID, thời gian và dữ liệu đều giả định. Làm theo thứ tự từ điểm phát cơ bản, kiểm tra biên dữ liệu đến thiết kế định danh và tính chỉ số tổng hợp.

### Bài 1. Chọn đúng event và điểm phát

Đầu vào: người dùng đã xác thực `u_20` trong `w_02` mở biểu mẫu thủ công từ danh sách công việc lúc 09:00:00 UTC. Lúc 09:00:05 nhấn Lưu khi thiếu dữ liệu bắt buộc nên giao diện chặn. Lúc 09:00:20 dữ liệu hợp lệ được giao diện đưa vào luồng gửi yêu cầu. Backend lưu công việc `t_900` lúc 09:00:22; mọi thao tác thuộc một lần mở biểu mẫu, không có retry.

Đầu ra: lập bảng cho cả bốn mốc, ghi event được phát hoặc “không phát event theo plan”, nguồn client/backend và ID riêng bắt buộc để nối lần mở với kết quả. Giải thích vì sao không ghi tạo thành công ở mốc nhấn Lưu bị chặn.

### Bài 2. Kiểm tra schema và bản sao

Đầu vào: bốn bản nhận sau đều là `task_created`; các trường vỏ không liệt kê đều hợp lệ. Hợp đồng chỉ chấp nhận `creation_method` là `manual` hoặc `template`; `user_id` phải là chuỗi không rỗng. R1 và R2 có mọi dữ kiện sự kiện giống nhau, kể cả `occurred_at`; chỉ thời điểm nhận khác nhau.

| Bản nhận | `event_id` | `user_id` | `task_id` | `creation_method` | `received_at`, UTC |
|---|---|---|---|---|---|
| R1 | `evt_a` | `u_21` | `t_901` | `manual` | 01/07/2026 10:00:02 |
| R2 | `evt_a` | `u_21` | `t_901` | `manual` | 01/07/2026 10:00:04 |
| R3 | `evt_b` | `""` | `t_902` | `manual` | 01/07/2026 10:01:02 |
| R4 | `evt_c` | `u_22` | `t_903` | `import` | 01/07/2026 10:02:02 |

Đầu ra: phân loại từng bản là hợp lệ, bản sao hoặc vi phạm hợp đồng; nêu số sự kiện logic hợp lệ được đưa vào bảng phân tích. Đề xuất cách xử lý R3, R4 mà không tự điền ID hoặc tự đổi enum để “cứu” số liệu.

### Bài 3. Thiết kế quy tắc cho thiết bị dùng chung

Đầu vào: lúc 14:00, A đang xác thực trong `w_A` mở biểu mẫu `form_A`, event client `task_create_form_viewed` có ID `e_A` được xếp hàng nhưng chưa gửi. A đăng xuất lúc 14:01. B đăng nhập cùng thiết bị vào `w_B` lúc 14:02, rồi mở biểu mẫu `form_B` lúc 14:03 tạo event client cùng loại có ID `e_B`. Cả hai bản được truyền lúc 14:04. Các thuộc tính còn lại đều hợp lệ; phạm vi thu thập vẫn được cho phép trong toàn bộ tình huống và không có hợp nhất tài khoản trong nghiệp vụ.

Đầu ra: lập bảng actor/workspace/thời gian xảy ra cho `e_A`, `e_B`; viết ba quy tắc vòng đời định danh và hai tiêu chí nghiệm thu chống gán nhầm. Nêu rõ có hay không được hợp nhất A và B vì họ dùng chung thiết bị.

### Bài 4. Một tracking plan có thật sự tính được chỉ số không?

Dữ liệu hoàn toàn giả định. Có năm người dùng đủ điều kiện `u1` đến `u5`, mỗi người có một `account_created` lúc **2026-07-01 09:00 UTC**. Mọi công việc trong bảng được tạo thành công lúc **2026-07-01 10:00 UTC**, cùng một workspace. Các ID event khác nhau trừ bản sao được ghi rõ. Không có dữ liệu bị thiếu hoặc hành vi nào khác.

| Công việc | Người tạo | Cách tạo | Người hoàn thành | `occurred_at` hoàn thành, UTC | Nhận vào kho, UTC | Ghi chú |
|---|---|---|---|---|---|---|
| `t1` | `u1` | `manual` | `u1` | 02/07 10:00 | 02/07 10:01 | Hai bản nhận có cùng `event_id=e1` |
| `t2` | `u2` | `template` | `u2` | 02/07 11:00 | 02/07 11:01 | Một lần chuyển trạng thái |
| `t3` | `u3` | `manual` | `u3` | 08/07 08:59 | 08/07 12:00 | Dữ liệu đến muộn |
| `t4` | `u4` | `manual` | `u4` | 08/07 09:00 | 08/07 09:01 | Đúng mốc đủ bảy ngày |
| `t5` | `u5` | `manual` | `u2` | 03/07 10:00 | 03/07 10:01 | Người hoàn thành khác người tạo |

Báo cáo được xem lúc **2026-07-09 10:00 UTC**, sau khoảng chờ 24 giờ đã nêu. Hãy trả lời:

1. Những ai được kích hoạt theo đúng định nghĩa trong bài? Tỷ lệ là bao nhiêu?
2. Vì sao không thể chỉ đếm mọi `task_completed` rồi chia cho năm?
3. Nếu bỏ `task_id` khỏi tracking plan thì điều kiện nào không còn kiểm chứng trực tiếp được?
4. Nếu đổi từ tính theo thời gian xảy ra sang thời gian nhận, kết luận về ai sẽ sai?

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

| Mốc UTC | Event theo hợp đồng | Nguồn | Định danh riêng cần kiểm tra |
|---|---|---|---|
| 09:00:00 | `task_create_form_viewed` | Client | `form_instance_id`, cùng `u_20` và `w_02` |
| 09:00:05 | Không phát event trong danh mục hiện tại | Không áp dụng | Chưa có lần gửi hợp lệ nên chưa tạo sự kiện submitted |
| 09:00:20 | `task_create_submitted` | Client | `form_instance_id` của lần mở, `attempt_id` cho ý định gửi |
| 09:00:22 | `task_created` | Backend | `task_id=t_900`, cùng `attempt_id`, `u_20` và `w_02` |

Hai event giao diện có `entry_point=task_list`, `creation_method=manual`; event kết quả có thêm `plan_at_event` theo backend và vỏ đầy đủ. Không gán một giá trị gói cụ thể vì đề chưa cho dữ kiện. Mốc 09:00:05 chưa gửi yêu cầu nên không chứng minh lưu thành công; nếu cần đo lỗi biểu mẫu phải duyệt một event riêng, không dùng sai event hiện có.

### Đáp án bài 2

R1 hợp lệ; R2 là bản sao của R1, không phải lần tạo mới, vì cùng ID và dữ kiện lần xảy ra. R3 vi phạm ID không rỗng; R4 vi phạm enum đã duyệt. Bảng phân tích hiện có **một sự kiện logic hợp lệ** sau khử trùng, còn hai bản vi phạm được cách ly kèm lý do và giao chủ sở hữu xử lý.

Với R3, truy nguyên nguồn xác thực rồi sửa bộ phát; không đoán ID từ bản ghi bên cạnh. Với R4, xác minh tính năng nhập có thực sự nằm trong phạm vi sản phẩm hay là lỗi nguồn. Nếu cần hỗ trợ nhập, duyệt lại schema, ý nghĩa chỉ số và lộ trình tương thích trước khi đưa vào phân tích; không đổi `import` thành `manual`. Việc xử lý lại dữ liệu đã sửa phải có dấu vết và tiếp tục khử trùng.

### Đáp án bài 3

| Event | Actor | Workspace | Thời gian xảy ra |
|---|---|---|---|
| `e_A` | A | `w_A` | 14:00 |
| `e_B` | B | `w_B` | 14:03 |

Ba quy tắc: (1) chốt actor và workspace tại lúc xảy ra, không lấy tài khoản hiện tại khi truyền; (2) xóa ngữ cảnh A khi đăng xuất, thiết lập B từ xác thực trước event mới; (3) không hợp nhất tài khoản chỉ vì cùng thiết bị, đồng thời chỉ liên kết ngữ cảnh ẩn danh khi có bằng chứng và quyền phù hợp.

Hai kiểm tra: sau đăng nhập B, một event mới phải mang B/`w_B` chứ không mang A; khi xả hàng đợi, `e_A` vẫn mang A/`w_A` và giữ mốc 14:00 còn `e_B` giữ mốc 14:03. Điều kiện cho phép thu thập trong đề giúp giữ bản ghi lịch sử, nhưng không cho phép viết lại danh tính theo lúc gửi.

### Đáp án bài 4

Cửa sổ cho mỗi người là từ 01/07 09:00 đến **trước** 08/07 09:00 UTC.

- `u1` đạt: tự tạo thủ công và tự hoàn thành trong cửa sổ. Hai bản có cùng `event_id` chỉ là một sự kiện logic.
- `u2` không đạt: công việc tự tạo dùng mẫu; công việc `t5` hoàn thành là do người khác tạo.
- `u3` đạt: thời gian hoàn thành là 08/07 08:59, vẫn trong cửa sổ. Thời gian nhận muộn không thay đổi lúc hành vi xảy ra.
- `u4` không đạt: hoàn thành đúng đầu mốc bị loại của cửa sổ nửa mở, không phải trước mốc đó.
- `u5` không đạt: người hoàn thành công việc của họ là `u2`.

Có hai người đạt trên năm người đủ điều kiện, nên tỷ lệ kích hoạt là **2/5 = 40%**.

Đếm bản ghi hoàn thành thô sẽ lẫn bản sao, công việc từ mẫu, hành vi ngoài cửa sổ và người hoàn thành không phải người tạo. Bỏ `task_id` khiến việc chứng minh hai hành vi thuộc cùng một công việc không còn trực tiếp thực hiện được. Dùng thời gian nhận thay thời gian xảy ra sẽ loại nhầm `u3` khỏi nhóm đạt.

</details>

## Câu hỏi tự kiểm tra

1. Tracking plan và định nghĩa chỉ số khác nhau ở điểm nào, dù cả hai đều cần thống nhất ý nghĩa?
2. Vì sao `origin_platform=android` không đủ để kết luận ứng dụng là nơi phát event?
3. Khi nào `unknown` là giá trị hợp lệ, và khi nào nó chỉ che giấu một vi phạm hợp đồng?
4. Vì sao một công việc có thể có nhiều `task_completed` hợp lệ mà chỉ số kích hoạt vẫn chỉ tính một lần cho một người?
5. Điều gì sai khi phân nhóm lịch sử theo gói dịch vụ hiện tại mà gọi đó là “gói lúc hành vi xảy ra”?
6. Nếu chuyển tracking từ client sang backend, có tự động được phép bỏ qua lựa chọn quyền riêng tư không? Vì sao?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Định nghĩa chỉ số** chốt tập đối tượng, đơn vị đếm, tử số, mẫu số và cửa sổ; **tracking plan** chốt dữ liệu nào được phát, điều kiện phát, nguồn, schema và định danh. Có tracking plan chưa đủ để biết nên tính tỷ lệ theo người hay theo lượt thử.
2. `origin_platform` mô tả nền tảng khởi phát; `source` mới mô tả nơi tạo event trong hợp đồng này. Một thao tác Android có thể được backend ghi nhận sau khi lưu thành công.
3. `unknown` chỉ hợp lệ khi từ điển thuộc tính cho phép và có ý nghĩa đã chốt, chẳng hạn chưa xác định được nền tảng khởi phát. Với ID actor bắt buộc đã xác thực, thay ID thiếu bằng `unknown` vẫn không chứng minh được người nào thực hiện.
4. Công việc có thể được mở lại rồi hoàn thành lần nữa; đó là các chuyển trạng thái thật có ID event khác nhau. Chỉ số kích hoạt hỏi có tồn tại một chuỗi đủ điều kiện và đếm người duy nhất, không cộng mọi lần hoàn thành.
5. Gói hiện tại có thể đã thay đổi sau hành vi, nên phép nối đó viết lại cách phân nhóm quá khứ. Muốn trả lời về gói tại thời điểm xảy ra, dùng ảnh chụp `plan_at_event` hoặc lịch sử có khoảng hiệu lực.
6. Không. Nguồn phát không thay đổi mục đích, phạm vi và đích nhận được phép; hệ thống phải thực thi chính sách đã duyệt ở cả backend lẫn client, thay vì coi chuyển nguồn là cách tránh hạn chế thu thập.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi event phục vụ ít nhất một câu hỏi sản phẩm và có chủ sở hữu chịu trách nhiệm rõ ràng.
- [ ] Định nghĩa kích hoạt ghi đơn vị `user_id`, tập tài khoản đủ điều kiện và cửa sổ nửa mở bảy ngày.
- [ ] Bảng event ghi cả điều kiện được phát, không được phát và nguồn chuẩn; không dùng submitted thay created.
- [ ] Mỗi trường có kiểu, enum hoặc phạm vi, trạng thái bắt buộc/có điều kiện và cách xử lý thiếu/rỗng đã kiểm chứng.
- [ ] ID actor từ nguồn xác thực; ca đăng xuất/chuyển tài khoản và hàng đợi cũ không gán nhầm người hoặc workspace.
- [ ] Retry giữ đúng `event_id`, `attempt_id`, thời gian xảy ra; thử bản sao và bản sao xung đột có kết quả xử lý rõ.
- [ ] Phép nối kiểm tra cùng `task_id`, workspace và actor; không lấy tổng event thay số người duy nhất.
- [ ] Kiểm thử đủ đúng mốc bảy ngày, dữ liệu đến muộn, mẫu số bằng không và chính sách cập nhật báo cáo.
- [ ] Danh sách trường được phép gửi, đích nhận, truy cập và lưu giữ đã duyệt; payload thử không có nội dung công việc hay thông tin đăng nhập.
- [ ] Thay đổi schema có cách phân biệt phiên bản và tương thích bản cũ; không trộn các nghĩa dữ liệu khác nhau trong cùng chuỗi chỉ số.
- [ ] Đã đối soát một hành trình từ thao tác đến bảng khử trùng và chỉ số; dữ liệu staging/thử nghiệm không lọt vào báo cáo production.
- [ ] Đã chỉ định người xử lý và ngưỡng theo dõi cho thiếu trường, sai enum, bản sao, sai định danh và độ trễ sau phát hành.

## Tổng kết

Điểm chốt của bài: một tracking plan tốt cho phép tái hiện cách tính chỉ số từ các sự kiện có ý nghĩa ổn định. Hãy chốt quyết định cần hỗ trợ, định nghĩa từng hành vi, chọn thuộc tính vừa đủ, quản lý định danh và kiểm tra đường đi dữ liệu trước khi tin vào biểu đồ.

## Tài liệu tham khảo

- [Snowplow Documentation](https://docs.snowplow.io/) — Tra cứu phần tracking plans, event specifications và quản lý schema để tổ chức hợp đồng giữa bên phát và bên dùng dữ liệu.
- [Twilio Segment — Identify specification](https://www.twilio.com/docs/segment/connections/spec/identify) — Tra cứu vai trò của `userId`, `anonymousId` và user traits; đối chiếu với quy tắc định danh của nền tảng cụ thể trước triển khai.
- [JSON Schema](https://json-schema.org/) — Tra cứu các từ khóa `type`, `required` và `enum` để mô tả và kiểm tra cấu trúc thuộc tính; schema cấu trúc không thay thế điều kiện nghiệp vụ của event.
