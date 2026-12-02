# Ghi nhận thời điểm và phiên bản đồng ý

> **Chương:** Đồng ý và lựa chọn  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ mục đích, tối thiểu hóa, minh bạch và quyền của chủ thể dữ liệu đến chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Phạm vi bài học:** Thiết kế và vận hành bằng chứng đồng ý (consent evidence), đặc biệt là **thời điểm người dùng lựa chọn** và **phiên bản nội dung, mục đích mà lựa chọn đó áp dụng**. Tích hợp các yếu tố này vào giao diện, API, cơ sở dữ liệu, sự kiện, nhà cung cấp và luồng rút lại đồng ý.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **vì sao một cờ `consent=true` không đủ** để chứng minh một sự đồng ý có ý nghĩa và còn hiệu lực cho một mục đích xử lý cụ thể.
2. Phân biệt **thời điểm hiển thị thông báo**, **thời điểm người dùng hành động**, **thời điểm server ghi nhận** và **thời điểm lựa chọn có hiệu lực**.
3. Thiết kế **mã phiên bản và bản chụp nội dung** cho thông báo, danh sách mục đích, ngôn ngữ, biểu mẫu và các thay đổi ảnh hưởng đến phạm vi đồng ý.
4. Mô tả **nhật ký sự kiện đồng ý/rút lại đồng ý** có thể kiểm chứng, đồng bộ đa thiết bị và ngăn dùng dữ liệu cho mục đích chưa được chấp thuận.
5. Giải thích cách quản lý **lịch sử, trạng thái hiện tại, thay đổi mục đích, quyền của chủ thể dữ liệu, thời hạn lưu bằng chứng và yêu cầu xóa**.
6. Áp dụng **Privacy by Design** để giảm dữ liệu chứng minh không cần thiết, phân quyền, kiểm soát bên xử lý và đánh giá tác động trước khi thêm hoạt động theo dõi hoặc chia sẻ.
7. Kiểm thử các tình huống khó: nhấp đồng ý hai lần, chạy offline, đồng ý trên thiết bị khác, thay đổi phiên bản thông báo, race condition và sự kiện rút lại đến chậm.

## 1. Vì sao phải ghi cả thời điểm và phiên bản đồng ý?

Một nền tảng học trực tuyến có tùy chọn “Cho phép dùng tiến độ học để cá nhân hóa gợi ý khóa học”. Trong database, đội phát triển lưu:

~~~json
{
  "learner_id": "L-204",
  "consent": true
}
~~~

Dòng dữ liệu này **không trả lời được**:

- Người học đồng ý **vào lúc nào** và trên màn hình/kênh nào?
- Họ thấy **nội dung thông báo nào**, viết bằng ngôn ngữ gì?
- `consent=true` áp dụng cho **gợi ý trong ứng dụng**, **email tiếp thị**, **SDK phân tích** hay mọi mục đích?
- Người học đã chủ động chọn, hay checkbox được đánh dấu sẵn?
- Sau khi người học chọn, nội dung xử lý có được thay đổi không?
- Người học đã **rút lại** sự đồng ý sau đó chưa?
- Hệ thống gửi dữ liệu sang dịch vụ khác **trước hay sau** thời điểm có sự đồng ý hợp lệ?
- Nếu có yêu cầu giải trình, tổ chức có tái tạo được **bối cảnh quyết định ở thời điểm đó** không?

Tức là dữ liệu `true` thiếu **bối cảnh, lịch sử và bằng chứng**. Một hệ thống chỉ có trạng thái hiện tại có thể phục vụ hiển thị giao diện, nhưng không đủ để trả lời các câu hỏi kiểm toán hoặc xử lý tranh chấp về việc cá nhân đã chọn gì trước một thời điểm cụ thể.

> **Nguyên tắc thiết kế:** Đối với hoạt động xử lý dựa trên sự đồng ý, cần biết **ai**, **đồng ý cho mục đích gì**, **bằng hành động nào**, **đối với nội dung/phiên bản nào**, **khi nào**, **trong điều kiện gì**, và **đã có rút lại hay thay đổi lựa chọn sau đó chưa**.

Việc lưu những thuộc tính này phải **tương xứng với mục đích chứng minh**, tránh tạo ra một kho theo dõi hành vi mới chỉ để lưu bằng chứng.

## 2. Hiểu đúng sự đồng ý và các loại lựa chọn

**Sự đồng ý (consent)** là một căn cứ hoặc cơ chế xử lý được pháp luật áp dụng quy định điều kiện cụ thể. Trong các khuôn khổ như GDPR, sự đồng ý có thể phải **tự nguyện, cụ thể, được thông tin đầy đủ và thể hiện qua hành động xác nhận rõ ràng**. Bên kiểm soát phải có khả năng chứng minh khi dựa vào sự đồng ý; việc rút lại cần được hỗ trợ theo điều kiện của luật.

Không phải mọi xử lý dữ liệu đều dựa trên consent. Chẳng hạn, một hoạt động cung cấp dịch vụ, thực hiện nghĩa vụ pháp lý hoặc bảo vệ an ninh có thể được đánh giá theo căn cứ khác nếu luật áp dụng cho phép. Vì vậy:

- **Đồng ý**: xác nhận riêng cho mục đích xử lý cần dựa vào consent.
- **Từ chối**: lựa chọn không cho phép một hoạt động tùy chọn, khi điều kiện áp dụng cho phép từ chối.
- **Rút lại**: chấm dứt hiệu lực cho việc xử lý tương lai trên cơ sở đồng ý đã đưa ra, trong phạm vi luật áp dụng.
- **Phản đối xử lý**: quyền có thể áp dụng cho những hoạt động dựa trên căn cứ khác; không nên ghi thành sự kiện “rút lại consent”.
- **Cài đặt sản phẩm**: một lựa chọn giao diện có thể ảnh hưởng đến cách hoạt động của tính năng mà không nhất thiết là một căn cứ pháp lý.

**Cần phân loại đúng theo mục đích và luật áp dụng.** Không tạo một cờ chung `agreed_to_everything` bao gồm điều khoản dịch vụ, email dịch vụ, quảng cáo, cookie, phân tích hành vi và chia sẻ dữ liệu.

### Phân biệt ví dụ trong nền tảng học trực tuyến

| Hoạt động | Câu hỏi cần giải quyết | Có thể lưu loại trạng thái nào? |
| --- | --- | --- |
| Gửi email xác minh tài khoản | Căn cứ và mục đích phục vụ đăng ký là gì? | Trạng thái email và căn cứ xử lý đã được đánh giá; không tự thêm vào marketing consent. |
| Dùng lịch sử học để gợi ý tùy chọn | Có dựa vào đồng ý hay căn cứ khác được phép? | Lựa chọn theo mục đích gợi ý và bằng chứng tương ứng nếu dựa trên đồng ý. |
| Nhận email tiếp thị | Yêu cầu consent/opt-out theo luật dữ liệu và truyền thông điện tử là gì? | Lựa chọn riêng, thời điểm, phạm vi và đồng bộ với nhà cung cấp gửi. |
| Theo dõi hành vi bằng SDK tùy chọn | Điều kiện kích hoạt SDK và thông báo lựa chọn là gì? | Quyết định trước khi khởi tạo theo dõi khi consent là điều kiện áp dụng. |
| Chống đăng nhập trái phép | Căn cứ xử lý an ninh phù hợp là gì? | Hồ sơ xử lý bảo mật; không giả tạo một consent nếu không dựa vào consent. |

Một ứng dụng hoạt động đa quốc gia phải xác định quy định liên quan theo quốc gia, loại dữ liệu, nhóm người dùng và bối cảnh. **Quy định chi tiết ở Việt Nam, EU và các thị trường khác không nên được mặc định là giống nhau.**

## 3. Mô hình bằng chứng: năm câu hỏi phải trả lời được

Một hệ thống ghi nhận sự đồng ý nên có khả năng trả lời năm nhóm câu hỏi sau:

| Câu hỏi | Thông tin cần lưu/tra cứu | Rủi ro khi thiếu |
| --- | --- | --- |
| **Ai đã lựa chọn?** | Mã chủ thể/tài khoản hoặc tham chiếu được xác minh phù hợp | Không biết sự kiện thuộc ai; hoặc gán nhầm consent giữa tài khoản. |
| **Lựa chọn điều gì?** | ID mục đích, hành động grant/deny/withdraw, phạm vi và kênh áp dụng | Một lựa chọn bị suy diễn thành đồng ý cho mục đích khác. |
| **Với nội dung nào?** | Phiên bản thông báo và phiên bản định nghĩa mục đích; bản lưu nội dung đã hiển thị | Không chứng minh người dùng được thông tin về hoạt động xử lý cụ thể. |
| **Khi nào, bằng cách nào?** | Thời điểm tin cậy, kênh, loại hành động, bằng chứng UI/hệ thống cần thiết | Không xác định dữ liệu đã được xử lý trước khi có lựa chọn hay chưa. |
| **Có còn hiệu lực không?** | Nhật ký sự kiện sau đó, chính sách thay đổi phiên bản, trạng thái quyết định hiện tại | Tiếp tục xử lý sau rút lại hoặc dựa vào lựa chọn đã hết phạm vi. |

**Bằng chứng tồn tại** không chứng minh giao diện đã tạo lựa chọn hợp lệ. Nhóm thiết kế vẫn phải kiểm tra các điều kiện về sự đồng ý: không ép buộc, thông tin rõ ràng, mục đích cụ thể, hành động xác nhận phù hợp và khả năng rút lại theo luật áp dụng.

## 4. Bốn mốc thời gian khác nhau trong một lần đồng ý

Giả sử người học mở màn hình tùy chọn lúc 09:00, bấm “Đồng ý” lúc 09:02, thiết bị mất mạng đến 09:04 và server nhận sự kiện lúc 09:05.

Đó không phải một thời điểm duy nhất. Có thể phân biệt:

| Mốc | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `notice_rendered_at` | 09:00 | Lúc client hiển thị thông báo; là tín hiệu hỗ trợ, không tự chứng minh người dùng đã đọc. |
| `action_at_client` | 09:02 | Lúc client ghi nhận tương tác; đồng hồ thiết bị có thể sai hoặc bị thay đổi. |
| `recorded_at_server` | 09:05 | Lúc server đáng tin cậy nhận, kiểm tra và ghi bền sự kiện; thường là mốc chứng cứ vận hành chính. |
| `effective_at` | 09:05 hoặc một mốc được hệ thống kiểm soát xác định | Từ lúc nào hệ thống coi quyết định có hiệu lực để cho phép/chặn luồng xử lý tương ứng. |

**Không nên** sử dụng timestamp do client gửi làm bằng chứng thời gian duy nhất. Người dùng có thể đổi giờ máy, thiết bị offline, gửi lại request hoặc có độ trễ mạng. Server phải kiểm tra request, gắn thời gian theo nguồn tin cậy và ghi nhận sự kiện một cách có thể kiểm chứng.

### 4.1. Dùng UTC khi lưu và hiển thị theo ngữ cảnh

Lưu timestamp dưới dạng có thông tin múi giờ, ưu tiên chuẩn hóa UTC, ví dụ:

~~~text
recorded_at_server = 2026-11-30T02:05:21.104Z
display_timezone   = Asia/Ho_Chi_Minh
display_time       = 2026-11-30 09:05:21 (+07:00)
~~~

Mốc UTC giúp so sánh sự kiện giữa service đặt ở những vùng khác nhau. Múi giờ hiển thị có thể được suy ra khi cần; không phải lúc nào cũng cần lưu thông tin vị trí của người dùng chỉ để trình bày thời gian.

**Điểm quan trọng:** `recorded_at_server` là lúc hệ thống nhận sự kiện, không chắc là lúc người dùng thực sự bấm. Khi cần đánh giá sự kiện đến trễ, lưu `action_at_client` như dữ liệu hỗ trợ với độ tin cậy thấp hơn.

### 4.2. Sự kiện đến chậm và xử lý dữ liệu trước khi nhận consent

Nếu một SDK phân tích chỉ được phép chạy sau khi người dùng đồng ý, không thể khởi chạy SDK lúc 09:02 chỉ vì client nói đã bấm nhưng server chưa ghi nhận quyết định có hiệu lực trong thiết kế cần xác nhận từ server.

Có thể thiết kế giao diện phản hồi trạng thái “Đang lưu lựa chọn” rồi kích hoạt sau khi nhận xác nhận; hoặc dùng mô hình xử lý tại client đáp ứng quy tắc được duyệt. Khi chưa xác định chắc quyền xử lý, **không mặc định trạng thái chưa rõ thành đồng ý**.

### 4.3. Thời gian sự kiện và thứ tự sự kiện

Hai sự kiện khác nhau có thể có timestamp sát nhau. Trong hệ thống phân tán, không nên chỉ sắp xếp theo timestamp để quyết định sự kiện nào thắng. Cần thiết kế thêm:

- Số thứ tự phiên bản trạng thái tại server (`revision`).
- ID sự kiện không trùng và khóa idempotency.
- Quy tắc kiểm soát đồng thời khi grant và withdraw xảy ra gần nhau.
- Thời điểm ghi bền và cơ chế xác nhận cho consumer.

Nếu sự kiện rút lại đã được ghi sau sự kiện đồng ý ở **trình tự authoritative**, một grant cũ đến chậm không được làm trạng thái quay lại “đã đồng ý”.

## 5. Vì sao phải quản lý phiên bản nội dung đồng ý?

Không thể đánh giá một lựa chọn ở quá khứ chỉ bằng **nội dung chính sách đang hiển thị hôm nay**. Có thể khi người dùng đồng ý, tổ chức mới chỉ xử lý tiến độ để gợi ý khóa trong ứng dụng; sáu tháng sau nội dung cập nhật thành chia sẻ hồ sơ với đối tác để tiếp thị.

Nếu database chỉ lưu `consent=true` và trỏ tới trang chính sách hiện tại, lịch sử bị sai lệch: không có bằng chứng rằng người dùng từng được thông tin về mục đích mới.

### 5.1. Phân biệt các loại phiên bản

| Phiên bản | Phạm vi | Lý do cần tách |
| --- | --- | --- |
| **Phiên bản văn bản thông báo** (`notice_version`) | Văn bản chi tiết về dữ liệu, bên nhận, mục đích, quyền và các thông tin liên quan | Chứng minh chính xác nội dung được hiển thị. |
| **Phiên bản mục đích** (`purpose_version`) | Định nghĩa và phạm vi hoạt động xử lý mà lựa chọn áp dụng | Tránh coi đồng ý cho gợi ý cơ bản là đồng ý cho tiếp thị đối tác. |
| **Phiên bản biểu mẫu/UI** (`form_version`) | Cấu trúc tùy chọn, thứ tự nút, cách phân tách mục đích và tương tác | Hỗ trợ chứng minh hành động được thực hiện trên trải nghiệm nào. |
| **Phiên bản chính sách riêng tư tổng thể** (`privacy_policy_version`) | Trang chính sách bao quát nhiều hoạt động xử lý | Không nhất thiết trùng với phiên bản của từng mục đích hoặc lựa chọn. |
| **Phiên bản hợp đồng dữ liệu** (`data_contract_version`) | Các trường và bên nhận thực tế trong API, event và tích hợp | Đối chiếu phạm vi đã duyệt với hành vi hệ thống. |

Một thay đổi chính tả của trang chính sách không tự động khiến mọi đồng ý cũ vô hiệu. Ngược lại, **thay đổi có ý nghĩa đối với mục đích, loại dữ liệu, bên nhận hoặc tác động** có thể yêu cầu đánh giá lại căn cứ xử lý, thông báo và việc cần xin lựa chọn mới theo luật áp dụng. Quyết định phải dựa trên nội dung thay đổi, **không chỉ dựa vào số phiên bản**.

### 5.2. Bản lưu nội dung không nên bị sửa ngược lịch sử

Ví dụ một registry có các bản phát hành bất biến:

~~~yaml
notice_id: learning_recommendations_notice
notice_version: "3.0"
locale: vi-VN
effective_from: "2026-11-01T00:00:00Z"
purpose_id: learning_recommendations
purpose_version: "2.0"
content_sha256: "<digest_tinh_tu_noi_dung_thuc>"
archived_content_ref: "privacy-notices/learning-recommendations/3.0/vi-VN"
publication_status: published
review_owner: privacy_product_team
~~~

Các giá trị và đường dẫn chỉ là **mẫu tài liệu minh họa**. Nội dung đã phát hành cần được bảo toàn để tra cứu; `content_sha256` phải được tính từ **bản nội dung thực tế** theo quy tắc chuẩn hóa đã xác định, không tự gõ một giá trị hash tượng trưng rồi coi đó là bằng chứng.

Băm giúp nhận diện việc nội dung thay đổi nhưng **không thay thế bản văn cần giải thích cho người dùng**, cũng không tự xác thực ai đã phát hành. Cần kiểm soát quyền xuất bản, sửa phiên bản và liên kết từ consent record đến đúng nội dung.

### 5.3. Một thông báo có nhiều ngôn ngữ và kênh

Khi cùng mục đích có bản tiếng Việt, tiếng Anh, web và mobile, cần ghi **phiên bản/locale thực tế được hiển thị**. Có thể dùng một `purpose_version` dùng chung nhưng lưu riêng `notice_version` và `locale` cho mỗi biến thể nội dung.

Ví dụ người dùng đồng ý trên ứng dụng tiếng Việt không được mặc định là đã nhìn thấy bản tiếng Anh có nội dung khác. Nếu bản dịch làm thay đổi đáng kể ý nghĩa, cần sửa và đánh giá ảnh hưởng của các lựa chọn đã ghi nhận.

## 6. Lựa chọn cần gắn với mục đích riêng

Không nên tạo một trường toàn cục `consent_status` không rõ nghĩa. Một người học có thể:

- Đồng ý nhận gợi ý khóa trong ứng dụng.
- Từ chối email quảng cáo.
- Chưa lựa chọn SDK phân tích tùy chọn.
- Đồng ý chia sẻ hồ sơ với một nhà cung cấp cụ thể trong trường hợp được thông báo phù hợp.
- Rút lại một trong những lựa chọn trên vào thời điểm khác nhau.

Dữ liệu nên được mô hình hóa tối thiểu theo **chủ thể × mục đích × phạm vi ngữ cảnh**, kèm lịch sử thay đổi.

| `purpose_id` | Ví dụ mô tả | Câu hỏi về phạm vi |
| --- | --- | --- |
| `in_app_recommendations` | Cá nhân hóa gợi ý trong ứng dụng | Chỉ dùng tiến độ hay cả tương tác chi tiết? |
| `marketing_email` | Gửi quảng cáo qua email | Nhãn hàng nào, bên gửi nào, phạm vi chia sẻ nào? |
| `optional_product_analytics` | SDK phân tích hành vi tùy chọn | Thu những sự kiện nào? Có gửi ra bên thứ ba không? |
| `partner_learning_profile_share` | Chia sẻ hồ sơ học với đối tác theo lựa chọn | Đối tác nào và nhận những trường gì? |

Mã mục đích cần **ổn định, có chủ sở hữu và không tái sử dụng cho nghĩa mới**. Nếu mục đích thay đổi đáng kể, quản lý phiên bản hoặc tạo mục đích mới, kiểm tra việc có cần lấy lại lựa chọn và cập nhật hệ thống.

**Cẩn trọng:** Có thể tồn tại các hoạt động không dựa trên đồng ý. Không ghi `denied` cho một mục đích rồi tự suy ra doanh nghiệp phải ngừng mọi hoạt động có thể hợp lệ theo một căn cứ độc lập khác. Mỗi luồng cần hồ sơ căn cứ và quyền riêng.

## 7. Mô hình dữ liệu: lịch sử sự kiện và trạng thái hiện tại

Có hai nhu cầu khác nhau:

1. **Biết người dùng đang cho phép điều gì ngay bây giờ** để quyết định runtime.
2. **Chứng minh đã xảy ra những gì** khi cần điều tra, đối soát hoặc giải trình.

Một mô hình có thể tách:

- **Consent event ledger:** các sự kiện bổ sung tuần tự, có ID, mục đích, hành động, phiên bản và thời gian được ghi bền. Tránh sửa ngược sự kiện lịch sử.
- **Current choice projection:** bảng/trạng thái suy ra từ ledger để API và service kiểm tra nhanh.
- **Notice/purpose registry:** lưu định nghĩa đã phát hành và bản văn mà người dùng được xem.
- **Processing policy registry:** xác định mục đích nào thực sự dựa trên sự đồng ý, dữ liệu được phép dùng và điều kiện hiệu lực.

~~~mermaid
flowchart LR
    U["Người học<br/>Web / Mobile"] --> UI["Consent UI<br/>mục đích và phiên bản"]
    UI --> API["Consent API<br/>kiểm tra và xác minh"]
    API --> REG[("Notice + Purpose Registry<br/>các phiên bản bất biến")]
    API --> LEDGER[("Consent Event Ledger<br/>append-only")]
    LEDGER --> PROJ[("Current Choice Projection")]
    PROJ --> POLICY["Purpose Policy Check"]
    POLICY --> ANALYTICS["Analytics / SDK tùy chọn"]
    POLICY --> MKT["Marketing Service"]
    LEDGER --> OUTBOX["Outbox sự kiện thay đổi"]
    OUTBOX --> VENDOR["Processor / Vendor<br/>nếu áp dụng"]
    RIGHTS["Data Subject Rights Workflow"] --> API
    RIGHTS --> LEDGER
~~~

Sơ đồ không áp đặt phải dùng các service riêng. Trong một ứng dụng monolith vẫn có thể tách **trách nhiệm dữ liệu** và giới hạn mục đích theo các lớp tương đương.

### 7.1. Ví dụ một sự kiện đồng ý

~~~json
{
  "event_id": "evt-example-0001",
  "subject_ref": "learner-example-204",
  "purpose_id": "in_app_recommendations",
  "purpose_version": "2.0",
  "action": "GRANT",
  "notice_id": "learning_recommendations_notice",
  "notice_version": "3.0",
  "notice_locale": "vi-VN",
  "form_version": "mobile-consent-v4",
  "interaction": "explicit_button_click",
  "channel": "mobile_app",
  "client_occurred_at": "2026-11-30T02:02:00Z",
  "server_recorded_at": "2026-11-30T02:02:02Z",
  "effective_at": "2026-11-30T02:02:02Z",
  "consent_revision": 12,
  "idempotency_key": "req-example-0001",
  "evidence_ref": "evidence/example-0001"
}
~~~

Đây là **dữ liệu giả** để minh họa schema. Không bắt buộc lưu đúng mọi trường trong mọi hệ thống. Chẳng hạn, `interaction` nên chứng minh hành động đủ rõ ở mức cần thiết; không phải lý do ghi lại video màn hình hoặc toàn bộ hành vi nhấp chuột. `subject_ref` cần có quy tắc ánh xạ và phân quyền phù hợp, không tùy tiện công khai ID tài khoản.

### 7.2. Phân biệt lịch sử và projection

| Dữ liệu | Mục đích | Ví dụ |
| --- | --- | --- |
| Ledger | Biết trình tự các lựa chọn | 09:00 GRANT → 11:00 WITHDRAW → ngày sau GRANT với thông báo mới. |
| Projection | Kiểm tra runtime nhanh | `status=GRANTED` cho đúng `purpose_id`, `purpose_version` và `revision=15`. |
| Registry | Tra bản văn đã thấy | `notice_version=3.0`, `locale=vi-VN`, nội dung đã lưu và được phê duyệt. |
| Policy | Kiểm tra điều kiện xử lý | Mục đích hiện tại có cần consent? Phiên bản nào được chấp nhận? Những trường và processor nào được dùng? |

**Không viết tay projection tách khỏi ledger** mà thiếu cơ chế nhất quán. Nếu projection hỏng, phải có khả năng dựng lại từ các sự kiện được ghi nhận đúng trình tự và kiểm soát hiệu lực phiên bản.

## 8. Cơ chế ghi nhận an toàn và có thể kiểm chứng

### 8.1. Quy trình xử lý một lần đồng ý

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant UI as Consent UI
    participant API as Consent API
    participant REG as Notice Registry
    participant DB as Consent Ledger
    participant OUT as Event Outbox
    participant S as Service nhận trạng thái
    U->>UI: Xem thông báo và chọn một mục đích
    UI->>API: GRANT + purpose_id + notice_version + request_id
    API->>API: Xác thực, kiểm tra quyền và điều kiện
    API->>REG: Xác minh phiên bản được phát hành
    REG-->>API: Bản thông báo + định nghĩa mục đích
    API->>DB: Ghi sự kiện, server timestamp, revision
    API->>OUT: Ghi outbox cùng giao dịch
    DB-->>API: Đã ghi bền
    API-->>UI: Xác nhận, trạng thái và revision
    OUT-->>S: Thông báo thay đổi trạng thái
    S->>S: Kiểm tra điều kiện trước khi xử lý
~~~

Trong mô hình này, **ghi sự kiện và outbox trong một giao dịch** giúp tránh trường hợp database nói đã đồng ý nhưng service khác không nhận được thay đổi. Có thể dùng thiết kế khác tương đương nếu chứng minh được tính nhất quán và cơ chế thử lại.

### 8.2. Các bước bắt buộc ở backend

1. **Xác minh chủ thể:** ràng buộc `subject_ref` với phiên đăng nhập hoặc luồng xác minh hợp lệ; không tin một `user_id` tùy ý từ client.
2. **Xác định đúng mục đích:** kiểm tra `purpose_id` tồn tại và hoạt động xử lý này dùng cơ sở đồng ý theo đánh giá đã duyệt.
3. **Đối chiếu nội dung đã hiển thị:** `notice_version` và `purpose_version` phải thuộc tập có hiệu lực/được chấp nhận cho lựa chọn, không phải chuỗi tùy ý.
4. **Kiểm tra hành động:** chỉ ghi GRANT khi có tương tác rõ ràng và đáp ứng điều kiện về sự đồng ý; không suy từ việc đóng popup.
5. **Ghi bền tại server:** tạo ID, timestamp, revision đáng tin cậy và bảo vệ tính toàn vẹn.
6. **Cập nhật trạng thái:** projection phản ánh trạng thái mới cho đúng mục đích/phạm vi.
7. **Phát thay đổi:** thông báo đến service, SDK và nhà xử lý liên quan bằng cơ chế có retry, idempotency và đối soát.
8. **Trả kết quả:** giao diện chỉ hiện “đã lưu” khi backend xác nhận, có phương án phục hồi nếu lỗi.

### 8.3. Mã giả kiểm soát ghi sự kiện

~~~text
function recordChoice(actor, purposeId, action, noticeVersion, requestId):
    subject = verifyAuthenticatedSubject(actor)
    purpose = loadApprovedPurpose(purposeId)

    assert action in {GRANT, DENY, WITHDRAW}
    assert requestId is well_formed

    if requestId was processed:
        return same_previous_result

    if action == GRANT:
        assert purpose.usesConsentBasis
        assert noticeVersion is valid_for_this_purpose
        assert user_action_was_explicit_and_valid
    else:
        assert action_applies_to_subject_and_purpose

    within_transaction:
        current = lockCurrentChoice(subject, purposeId)
        nextRevision = current.revision + 1

        appendEvent(
            subject, purposeId, action,
            noticeVersion, serverNowUTC(),
            nextRevision, requestId
        )
        updateChoiceProjection(subject, purposeId, action, nextRevision)
        enqueueOutbox(subject, purposeId, action, nextRevision)

    return confirmed_state_and_revision
~~~

Đây là **mã giả minh họa**, không tự thay thế kiểm tra pháp lý hoặc bảo đảm hiệu lực. Với `WITHDRAW`, hệ thống cần xác định đúng phạm vi rút lại; không nên bắt người dùng cung cấp lại `noticeVersion` cũ nếu điều đó làm việc rút lại khó thực hiện hoặc không cần thiết.

### 8.4. Không dùng timestamp để thay thế khóa idempotency

Người dùng có thể nhấp hai lần trong cùng mili giây hoặc ứng dụng gửi lại request do timeout. Nếu mỗi request tạo một sự kiện độc lập, ledger có thể xuất hiện hai GRANT giống nhau, gây khó đối soát.

Dùng `idempotency_key` đủ phạm vi để cùng một yêu cầu có thể được xử lý lại mà không nhân đôi thao tác. Không dùng lại cùng khóa cho hai hành động thực sự khác nhau.

## 9. Quản lý rút lại đồng ý: lịch sử phải còn, xử lý phải dừng

Sự đồng ý không phải trạng thái bất biến. Người dùng có thể rút lại vào thời điểm khác; hệ thống cần **ghi sự kiện rút lại riêng** và ngừng hoạt động xử lý tương ứng trong phạm vi pháp luật áp dụng.

Ví dụ:

| Thời điểm UTC | Hành động | Mục đích | Phiên bản | Trạng thái tiếp theo |
| --- | --- | --- | --- | --- |
| 01/11/2026 02:00 | GRANT | `marketing_email` | `purpose v1` / `notice v2` | Được phép theo điều kiện đã xác định. |
| 15/11/2026 10:00 | WITHDRAW | `marketing_email` | Rút lại mục đích đã cho phép | Không tiếp tục xử lý cho mục đích tiếp thị dựa trên consent này. |
| 30/11/2026 02:00 | GRANT | `marketing_email` | `purpose v2` / `notice v3` | Chỉ cho phép theo quyết định mới và điều kiện áp dụng. |

**Sự kiện WITHDRAW không xóa lịch sử GRANT**. Lịch sử giúp phân biệt việc xử lý trong giai đoạn đã được cho phép với việc tiếp tục xử lý sau khi sự đồng ý có hiệu lực rút lại. Tuy nhiên, lưu bằng chứng lịch sử cũng phải có mục đích, căn cứ, thời hạn và quyền truy cập riêng; không giữ vô hạn một cách mặc định.

### 9.1. Rút lại cần tác động đến tất cả đường dữ liệu có liên quan

~~~mermaid
flowchart TD
    R["Người dùng rút lại đồng ý"] --> API["Consent API ghi WITHDRAW<br/>và tăng revision"]
    API --> P["Current Choice: DENIED / WITHDRAWN"]
    API --> E["Event + Outbox<br/>có retry và idempotency"]
    P --> G["Policy check chặn<br/>xử lý mới"]
    E --> A["Analytics / SDK"]
    E --> M["Marketing / Notification"]
    E --> V["Processor / Vendor"]
    E --> J["Job / Queue / Batch"]
    A --> C["Xác nhận / trạng thái"]
    M --> C
    V --> C
    J --> C
    C --> Z["Đối soát tác vụ chưa hoàn tất<br/>và ngoại lệ hợp lệ"]
~~~

Rút lại consent thường hướng đến **việc xử lý trong tương lai theo căn cứ consent đó**. Việc xóa những dữ liệu đã thu trước đó phụ thuộc quyền, căn cứ còn áp dụng, mục đích và ngoại lệ cụ thể; không được tự tuyên bố “rút lại luôn xóa mọi hồ sơ”. Ngược lại, không được xem ghi WITHDRAW trong một bảng là hoàn tất nếu các batch và bên xử lý vẫn tiếp tục dùng dữ liệu cho mục đích đã bị dừng.

### 9.2. Dừng sớm, đồng bộ sau

Nếu một hệ thống marketing lấy projection qua cache có TTL dài, có thể tiếp tục gửi sau khi đã rút lại. Cần cân nhắc cơ chế **từ chối ngay tại điểm quyết định xử lý**, giảm cache, nhận thay đổi có revision và kiểm tra lại trước các thao tác nhạy cảm như gửi chiến dịch.

Một hàng đợi email đã tạo trước thời điểm rút lại cần được kiểm tra lại điều kiện trước khi gửi khi hoạt động gửi phụ thuộc consent. Chính sách xử lý lỗi phải phân biệt “chưa có consent” với “không truy cập được dịch vụ consent”; không nên cho phép xử lý tùy chọn theo chế độ fail-open.

### 9.3. Trạng thái rút lại khác từ chối ban đầu

Một người chưa từng lựa chọn có thể ở `NOT_SET`; người chủ động từ chối là `DENIED`; người đã đồng ý rồi rút là `WITHDRAWN`. Dù cả ba đều có thể dẫn tới **không cho phép xử lý dựa trên consent**, lịch sử và trải nghiệm người dùng khác nhau.

## 10. Khi phiên bản thông báo hoặc mục đích thay đổi

Số phiên bản tăng không tự động quyết định cần xin lại đồng ý. Nhóm phụ trách phải đánh giá **bản chất thay đổi**.

### 10.1. Ví dụ ba mức thay đổi

| Loại thay đổi | Ví dụ | Hướng đánh giá |
| --- | --- | --- |
| Biên tập không đổi ý nghĩa | Sửa lỗi chính tả, trình bày | Ghi phiên bản và quyết định; xem lại yêu cầu thông báo khi áp dụng. |
| Làm rõ mà không mở rộng mục đích | Thêm ví dụ giải thích dữ liệu được dùng cho gợi ý hiện tại | Kiểm tra nội dung cũ có đủ minh bạch không; xác định cần thông báo/bổ sung gì. |
| Mở rộng hoạt động đáng kể | Từ gợi ý nội bộ sang gửi hồ sơ cho đối tác tiếp thị | Đánh giá mục đích, căn cứ, phạm vi consent và khả năng cần lựa chọn mới trước khi xử lý. |

Không coi `notice_version=3` tự động tương thích với `notice_version=4`. Nên có **quyết định tương thích phiên bản** được phê duyệt cho từng mục đích. Nếu mục đích thực sự đổi, nên tạo `purpose_version` mới và xác định rõ các consent cũ có còn đủ phạm vi hay không.

### 10.2. Trường hợp người dùng vẫn để màn hình cũ mở

Người dùng mở modal phiên bản 2 lúc 09:00. Đến 09:01, đội product phát hành phiên bản 3 có phạm vi xử lý khác. Người dùng bấm đồng ý trên modal cũ lúc 09:02.

Backend phải biết **người dùng thực tế thấy phiên bản 2**. Nếu phiên bản 2 không còn được chấp nhận cho hành động mới, API nên trả lỗi có ý nghĩa và yêu cầu hiển thị nội dung mới; **không tự chuyển bản ghi sang phiên bản 3**.

Nếu thay đổi không làm ảnh hưởng phạm vi consent và vẫn được phép sử dụng phiên bản cũ trong giai đoạn chuyển tiếp, phải có quy tắc rõ, được ghi nhận và có thể kiểm tra.

### 10.3. Không viết đè bản văn cũ

Registry cần quản lý bản phát hành theo phiên bản bất biến. Có thể thêm:

~~~yaml
purpose_id: optional_product_analytics
purpose_version: "2.1"
notice_version: "5.0"
decision:
  prior_version_scope: "2.0"
  compatibility: requires_review
  previously_recorded_grants: do_not_assume_expanded_scope
  re_prompt_policy: set_after_legal_and_privacy_review
record:
  reviewer: privacy_owner
  approval_reference: "<approved_change_record>"
~~~

Đây là **mẫu quản trị**; giá trị `requires_review` cần được giải quyết bằng quyết định thực tế, không phải trạng thái mặc định cho phép xử lý.

## 11. Ghi nhận consent khi có nhiều thiết bị, phiên và ứng dụng

Một người học có thể dùng web trên laptop và mobile trên điện thoại. Cả hai cùng cho phép thay đổi lựa chọn. Thêm các tình huống đăng nhập nhiều tài khoản, offline và đồng hồ thiết bị sai, quy trình trở nên phức tạp hơn một checkbox.

### 11.1. Trạng thái có nguồn sự thật duy nhất

Thiết kế cần một nguồn authoritative về lựa chọn theo người dùng/mục đích. Web và mobile chỉ hiển thị **projection đã xác nhận**. Khi một thiết bị rút lại, thiết bị còn lại phải nhận cập nhật hoặc tải lại trạng thái trước khi cho phép xử lý tùy chọn.

Nếu sử dụng cache client, cần quy tắc vô hiệu hóa, TTL, revision và xử lý khi không xác định được trạng thái. Với hoạt động phải có consent hợp lệ, **không coi cache cũ là đủ bằng chứng** khi đã biết trạng thái có thể thay đổi.

### 11.2. Đồng ý khi chưa đăng nhập

Cookie/SDK tùy chọn có thể được hỏi khi người dùng chưa đăng nhập. Cần xác định phạm vi lựa chọn theo thiết bị, trình duyệt, cookie hoặc định danh phiên phù hợp, và cách liên kết sau đăng nhập.

Không tự gộp đồng ý của **một thiết bị** thành đồng ý cho **mọi thiết bị** hoặc **mọi tài khoản** nếu phạm vi đó chưa được thiết kế và đánh giá. Đồng thời, cần giảm khả năng theo dõi thiết bị: bằng chứng consent không phải lý do tự tạo một định danh lâu dài để theo dõi người dùng xuyên website.

### 11.3. Tình huống cập nhật đồng thời

Ví dụ hai thiết bị:

~~~text
T1  Web đọc revision 21: GRANTED
T2  Mobile gửi WITHDRAW -> server ghi revision 22
T3  Web gửi GRANT dựa trên revision 21
T4  Server phát hiện revision không khớp
T5  Server yêu cầu Web tải trạng thái mới và xác nhận lại nếu cần
~~~

Dùng kiểm soát đồng thời như `expected_revision` hoặc serialize theo chủ thể × mục đích; cách này tránh một grant đến chậm vô tình phủ quyết withdrawal đã được xác nhận.

Không nhất thiết phải chặn mọi thay đổi sau withdrawal: nếu người dùng **thực sự chủ động đồng ý lại sau đó** trên giao diện hợp lệ thì đó là sự kiện mới. Điều phải tránh là **request cũ, retry hoặc projection lỗi** biến thành lựa chọn mới mà cá nhân không chủ động thực hiện.

## 12. Bằng chứng cần đủ, nhưng không được thu thập quá mức

Để giải trình, một số hệ thống lưu raw IP, user-agent đầy đủ, vị trí GPS, dấu vân tay thiết bị, screenshot và video click. Những dữ liệu đó có thể gây rủi ro cao hơn lợi ích chứng minh trong nhiều tình huống.

### 12.1. Tách bằng chứng thiết yếu và bằng chứng bổ sung

| Nhóm dữ liệu | Thường hữu ích cho việc chứng minh | Câu hỏi tối thiểu hóa |
| --- | --- | --- |
| Mã chủ thể và mục đích | Gắn lựa chọn với đúng người, hoạt động và phạm vi | Có thể dùng tham chiếu nội bộ hạn quyền thay vì email trong mọi bản ghi? |
| Action + server timestamp | Biết sự kiện nào xảy ra và khi nào | Có cần timestamp client bổ sung không; độ chính xác tới đâu? |
| Phiên bản thông báo và bản lưu | Chứng minh nội dung được trình bày | Có thể lưu một bản notice chung cho hàng nghìn consent thay vì copy nội dung mỗi lần? |
| Kênh và loại hành động | Biết diễn ra trên web, mobile, điểm tương tác nào | Có cần toàn bộ lịch sử click/di chuột không? |
| ID giao dịch, revision, idempotency | Chống trùng, sai thứ tự và giải trình | Có thể dùng ID ngẫu nhiên không lộ dữ liệu nhạy cảm? |
| IP và device metadata | Chỉ cân nhắc nếu có nhu cầu chống gian lận/chứng cứ cụ thể | Có thực sự cần IP đầy đủ, tần suất, phạm vi truy cập và thời hạn giữ? |

**Nguyên tắc:** Lưu đủ để xác minh sự kiện và phạm vi lựa chọn, nhưng không biến công cụ consent thành hệ thống lập hồ sơ hành vi. Việc bổ sung trường chứng cứ cần có mục đích, căn cứ, chủ sở hữu, thời hạn và đánh giá tác động.

### 12.2. Tính toàn vẹn không đồng nghĩa lưu mọi thông tin

Để phát hiện sửa lịch sử, có thể cân nhắc kiểm soát truy cập, audit thay đổi, cấu trúc append-only, chữ ký/hàm băm cho bản phát hành hoặc cơ chế log bất biến có thời hạn phù hợp.

Các kỹ thuật này **không chứng minh người dùng thực sự hiểu nội dung**; chúng chỉ hỗ trợ chứng minh sự kiện và tài liệu đã được hệ thống lưu/hiển thị theo thiết kế. Tránh quảng bá “bằng chứng tuyệt đối” khi không thể tái tạo trải nghiệm thực tế.

## 13. Quy tắc lưu giữ, sửa và xóa chứng cứ đồng ý

Bằng chứng đồng ý có thể cần tồn tại để chứng minh việc xử lý trong khoảng thời gian nhất định, ngay cả sau khi người dùng đã rút lại. Nhưng **lưu bằng chứng không có nghĩa được giữ vĩnh viễn** hoặc tái sử dụng cho tiếp thị.

Cần xác định:

1. **Mục đích giữ bằng chứng:** giải trình việc đã dựa trên consent, xử lý yêu cầu/tranh chấp hoặc nghĩa vụ phù hợp.
2. **Căn cứ giữ sau withdrawal:** đánh giá riêng theo luật áp dụng; không suy rằng rút lại consent cho marketing làm mất mọi căn cứ giữ bằng chứng cần thiết.
3. **Thời hạn hoặc tiêu chí hết hạn:** gắn với hoạt động, nghĩa vụ và thời hạn được duyệt; không tự đặt một con số cho mọi khu vực pháp lý.
4. **Đối tượng được truy cập:** đội privacy/kiểm toán/người có trách nhiệm, hạn quyền và ghi truy cập phù hợp.
5. **Các bản sao:** database, warehouse, log, backup, hệ thống hỗ trợ và nhà xử lý có lưu bằng chứng không?
6. **Quy trình xóa/ẩn danh:** khi không còn căn cứ, xử lý các nơi giữ, đối soát và quy tắc sau restore.

### 13.1. Append-only không được hiểu là “không bao giờ xóa”

Một ledger có thể là **không sửa ngược sự kiện trong thời gian giữ hợp lệ**, nhưng vẫn có cơ chế hết hạn, hạn truy cập, ẩn danh hoặc xóa theo nghĩa vụ và kiến trúc được đánh giá. Nếu dùng hạ tầng WORM/bất biến, phải chọn kỳ bất biến phù hợp; không tạo hệ thống giữ dữ liệu quá lâu mà không thể thực hiện quyền hợp lệ.

### 13.2. Phân biệt xóa tài khoản và xóa dấu vết xử lý

Khi người dùng đóng tài khoản hoặc yêu cầu xóa, nhóm phụ trách cần kiểm tra dữ liệu nào phải xóa, dữ liệu nào có căn cứ giữ hợp lệ và thời hạn cho phần giữ lại. Không đưa ra một kết quả “đã xóa hoàn toàn” nếu các bản ghi có thể liên kết với cá nhân vẫn tồn tại.

Cần đặc biệt lưu ý **bản sao lưu**: một bản backup cũ có thể khôi phục projection `GRANTED` từ trước lúc withdrawal. Sau restore, hệ thống phải áp lại các sự kiện hợp lệ sau mốc backup hoặc cơ chế đối soát tương đương, trước khi cho phép các luồng tùy chọn hoạt động.

## 14. Giao diện thu thập consent quyết định giá trị bằng chứng

Dữ liệu `GRANT` chỉ phản ánh điều hệ thống ghi nhận. Nếu giao diện làm người dùng hiểu nhầm hoặc bị ép chọn, một record có timestamp chính xác vẫn có thể không đủ để chứng minh sự đồng ý hợp lệ.

### 14.1. Ví dụ cách trình bày

**Chưa tốt:**

> “Bằng cách tiếp tục sử dụng, bạn đồng ý để chúng tôi và đối tác xử lý mọi dữ liệu nhằm nâng cao trải nghiệm.”

Nhược điểm: mục đích quá rộng, không tách loại xử lý và có thể suy đồng ý từ việc tiếp tục dùng dịch vụ.

**Rõ hơn:**

> “Bạn có muốn cho phép dùng tiến độ hoàn thành khóa học để gợi ý bài học trong ứng dụng không? Bạn có thể đổi lựa chọn tại Cài đặt quyền riêng tư.”

Hai nút hiển thị rõ: **“Cho phép gợi ý cá nhân hóa”** và **“Không cho phép”**. Nếu có mục đích email tiếp thị, đó là lựa chọn riêng. Thông báo đầy đủ về loại dữ liệu, bên nhận, thời hạn, quyền và điều kiện theo luật áp dụng phải dễ truy cập đúng thời điểm.

Đây là **ví dụ UX**, không phải mẫu đủ điều kiện pháp lý cho mọi trường hợp; phải đánh giá đối tượng sử dụng, luật áp dụng và toàn bộ thông tin cần cung cấp.

### 14.2. Những lỗi UX làm bằng chứng kém giá trị

- Checkbox được tick trước cho mục đích tùy chọn khi luật yêu cầu hành động xác nhận.
- Một nút “Đồng ý tất cả” nhưng không phân biệt mục đích hoặc che lựa chọn từ chối.
- Nút từ chối khó tìm, đường rút lại sâu hơn nhiều bước so với đường đồng ý.
- Popup cho đồng ý khi nội dung chính sách chưa tải hoặc đang hiển thị phiên bản sai.
- Trộn “Đồng ý điều khoản sử dụng” với “Đồng ý tiếp thị”, rồi ghi một cờ chung.
- Màn hình nói “chưa đồng ý” nhưng SDK đã khởi tạo và gửi dữ liệu.
- Thay đổi nội dung bằng A/B test nhưng không ghi biến thể được hiển thị.
- Giao diện dùng bản dịch không tương đương với nội dung đã được duyệt.

**Bằng chứng cần liên hệ với trải nghiệm thật**, chẳng hạn `form_version`, `notice_version` và trạng thái mục đích đã phê duyệt. Không cần ghi toàn bộ thao tác của người dùng, nhưng phải có cách biết họ thấy lựa chọn nào.

## 15. Chia sẻ dữ liệu và đồng bộ trạng thái với bên thứ ba

Khi người dùng đồng ý chia sẻ dữ liệu cho một mục đích cụ thể, hệ thống phải biết **ai là bên nhận** và dữ liệu nào được phép gửi. Đồng ý cho ứng dụng cá nhân hóa nội bộ không tự động cho phép gửi lịch sử học sang nền tảng quảng cáo.

Ví dụ một tích hợp gửi email tiếp thị:

| Thành phần | Kiểm soát cần có |
| --- | --- |
| Consent Service | Ghi nhận mục đích `marketing_email`, phiên bản thông báo, trạng thái và thời điểm có hiệu lực. |
| Campaign Service | Kiểm tra trạng thái hiện tại ngay trước khi đưa người nhận vào chiến dịch. |
| Email Provider | Chỉ nhận địa chỉ, thông tin thông báo và dữ liệu cần thiết; thực hiện yêu cầu ngừng gửi khi áp dụng. |
| Event Outbox | Gửi thay đổi lựa chọn có revision, retry và idempotency. |
| Reconciliation Job | So sánh người đã rút lại với danh sách đang hoạt động ở các hệ thống liên quan. |
| Data Map | Ghi bên nhận, các trường, mục đích, nơi lưu, thời hạn và quyền. |

Nếu thay nhà cung cấp hoặc thêm mục đích chia sẻ, cần đánh giá điều kiện xử lý và nội dung consent đã ghi. Không thể chỉ thêm một API key rồi chuyển nguyên danh sách người dùng.

### Sự kiện gửi cho consumer

~~~json
{
  "event_type": "consent.choice.changed",
  "subject_ref": "learner-example-204",
  "purpose_id": "marketing_email",
  "choice": "WITHDRAWN",
  "revision": 18,
  "effective_at": "2026-11-30T02:10:00Z",
  "event_id": "evt-example-0018"
}
~~~

Consumer phải xử lý revision tăng và event trùng lặp an toàn. Khi nhận một sự kiện cũ có revision thấp, không được để nó ghi đè trạng thái mới. Với luồng nhạy cảm, cần kiểm tra trạng thái authoritative ở thời điểm hành động thay vì dựa hoàn toàn vào các event đã nhận.

## 16. Kiểm thử những trường hợp dễ lỗi

Một bài kiểm thử tốt không chỉ kiểm tra “bấm nút thì lưu true”. Cần xác minh dữ liệu **đúng mục đích, đúng thời gian, đúng phiên bản và được dừng kịp thời**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Chưa lựa chọn hoặc consent không xác định | Không khởi động xử lý tùy chọn đòi hỏi consent; giao diện thể hiện trạng thái chưa quyết định. |
| GRANT một mục đích | Chỉ mục đích đó chuyển sang cho phép khi đáp ứng điều kiện; mục đích khác giữ nguyên. |
| Nhấp GRANT hai lần với cùng request ID | Một sự kiện có hiệu lực, hai request nhận cùng kết quả. |
| Client gửi timestamp sai 10 năm | Hệ thống dựa vào server timestamp và ghi sai lệch nếu thật sự cần. |
| Client mất mạng khi bấm đồng ý | Không báo đã lưu nếu chưa có xác nhận; không xử lý tùy chọn khi chưa có trạng thái hợp lệ. |
| Thông báo bị thay đổi khi modal đang mở | Xác minh phiên bản đã hiển thị; yêu cầu xem lại nếu phiên bản cũ không còn hợp lệ. |
| GRANT và WITHDRAW trên hai thiết bị | Revision bảo đảm thứ tự; request cũ không phủ quyết withdrawal. |
| Rút lại consent | Projection, job, queue, SDK và processor liên quan ngừng xử lý trong phạm vi áp dụng. |
| Event thay đổi gửi trùng hoặc đảo thứ tự | Consumer áp dụng idempotency/revision; trạng thái không quay ngược. |
| Consent cũ cho mục đích gợi ý, thêm marketing mới | Không tự dùng consent cũ cho mục đích khác; kích hoạt review và lựa chọn phù hợp. |
| Thay đổi ngôn ngữ và phiên bản thông báo | Sự kiện ghi đúng `notice_locale`/`notice_version` người dùng đã thấy. |
| Phục hồi từ backup cũ | Rút lại có hiệu lực sau mốc backup không bị mất hoặc bị đảo ngược. |
| Export dữ liệu/đáp ứng yêu cầu quyền | Cung cấp thông tin phù hợp và hạn quyền; không để lộ lựa chọn của tài khoản khác. |
| Xóa tài khoản | Xử lý ledger, projection và bản sao theo căn cứ/thời hạn hợp lệ; thông báo kết quả chính xác. |
| Nhà cung cấp tiếp thị ngừng nhận event | Có cơ chế phát hiện, retry, đối soát và chặn gửi không còn đủ điều kiện. |

### 16.1. Chỉ số vận hành hữu ích

- Tỷ lệ yêu cầu consent được ghi bền thành công và trả xác nhận.
- Số sự kiện bị từ chối do phiên bản thông báo không hợp lệ.
- Số chênh lệch revision giữa ledger và projection.
- Số consumer chưa xử lý xong sự kiện withdrawal.
- Độ trễ từ withdrawal có hiệu lực đến khi dừng các hoạt động tương ứng.
- Số phiên bản notice đang được phép nhận lựa chọn; số trường hợp quá hạn review.
- Số chiến dịch/job bị chặn do trạng thái consent không hợp lệ.
- Số bản ghi bằng chứng quá thời hạn lưu theo chính sách đã duyệt.

Các chỉ số nên được tổng hợp ở mức cần thiết; không tạo thêm dashboard hiển thị toàn bộ lịch sử lựa chọn của từng cá nhân cho mọi nhóm vận hành.

## 17. Privacy Impact Assessment cho hệ thống consent

Hệ thống consent cũng là một hệ thống **xử lý dữ liệu cá nhân**. Nó có thể liên kết tài khoản, thiết bị, thời điểm và hành vi, nên cần được thiết kế bảo vệ quyền riêng tư thay vì coi là kho dữ liệu miễn kiểm soát.

Cân nhắc đánh giá tác động khi:

- Hệ thống ghi IP, vị trí, device fingerprint hoặc dữ liệu thiết bị chi tiết để chứng minh consent.
- Chia sẻ lịch sử lựa chọn với nhiều vendor hoặc ứng dụng không cùng mục đích.
- Tạo một định danh consent xuyên nhiều sản phẩm hoặc website.
- Gộp lịch sử consent với dữ liệu hành vi nhằm chấm điểm/ngắm mục tiêu người dùng.
- Áp dụng cho trẻ em hoặc nhóm người dùng có nhu cầu bảo vệ đặc biệt.
- Dùng nhận dạng sinh trắc hoặc quyết định tự động liên quan đến quyền dữ liệu.
- Kéo dài thời hạn lưu ledger hoặc đổi cơ chế bất biến khiến dữ liệu khó xóa.
- Mở rộng mục đích xử lý mà không có đường xác định phiên bản và lựa chọn hợp lệ.

Một PIA/DPIA phù hợp cần mô tả mục đích, dữ liệu, luồng và bên nhận; kiểm tra tính cần thiết/tương xứng; nhận diện hậu quả với cá nhân; thiết kế biện pháp giảm thiểu, ghi rủi ro còn lại và điều kiện triển khai. Việc DPIA có bắt buộc hay không phụ thuộc luật và hoạt động xử lý cụ thể.

### Bảng rủi ro minh họa

| Nguy cơ | Hệ quả | Hướng giảm thiểu |
| --- | --- | --- |
| Dùng consent theo “gói” cho nhiều mục đích | Người dùng không chọn riêng hoặc không biết phạm vi xử lý | Tách purpose, mô tả cụ thể và giao diện phù hợp. |
| Không lưu phiên bản thông báo đã thấy | Không chứng minh nội dung lựa chọn ở thời điểm đó | Registry bất biến, `notice_version`, `locale` và bản lưu. |
| Tin thời gian client tuyệt đối | Sai mốc khi cần đối chiếu dữ liệu đã được xử lý | Server timestamp, nguồn tin cậy và chính sách xử lý offline. |
| Sự kiện cũ đến trễ | Withdrawal bị ghi đè bởi grant đã cũ | Revision, kiểm soát đồng thời, idempotency, xác nhận authoritative. |
| Vendor không nhận withdrawal | Tiếp tục gửi/khai thác dữ liệu sau rút lại | Outbox, retry, reconciliation và kiểm tra trước khi xử lý. |
| Ledger lưu IP, vị trí vô hạn | Kho bằng chứng trở thành công cụ theo dõi | Giảm metadata, phân quyền, thời hạn và chính sách xóa. |
| Restore làm sống lại trạng thái GRANTED | Xử lý tùy chọn không còn căn cứ | Đối soát sự kiện sau mốc backup trước khi mở job. |
| Sửa ngược bản notice cũ | Lịch sử không còn tái tạo được | Phiên bản phát hành bất biến, băm, quyền xuất bản kiểm soát. |

## 18. Tình huống xuyên suốt: đổi nội dung đồng ý sau khi đã có người dùng

**Bối cảnh:** hệ thống học trực tuyến từng hỏi: “Cho phép dùng tiến độ hoàn thành bài học để gợi ý khóa học trong ứng dụng?”. Người dùng A đồng ý ngày 01/10/2026 với `purpose_version=1.0` và `notice_version=2.0`. Đến ngày 30/11/2026, Product muốn thêm tính năng chia sẻ hồ sơ học cho đối tác quảng cáo và coi `consent=true` cũ là đủ.

### 18.1. Thiết kế chưa phù hợp

- Chỉ có `consent=true` trong bảng `users`.
- Đổi trực tiếp nội dung trang thông báo hiện tại; không có bản lưu phiên bản cũ.
- Không phân biệt gợi ý trong ứng dụng với marketing của đối tác.
- Không biết thời điểm thực sự có hiệu lực.
- Export toàn bộ dữ liệu người dùng cho vendor sau khi triển khai.
- Khi rút lại, chỉ đổi giao diện, còn job marketing chạy theo danh sách cache.

Không có cách chắc chắn để chứng minh người dùng A từng được thông báo về việc chia sẻ đối tác, và hệ thống có thể xử lý dữ liệu ngoài mục đích đã chọn.

### 18.2. Phương án điều chỉnh

1. **Xác định mục đích mới:** tách `partner_marketing` khỏi `in_app_recommendations`.
2. **Đánh giá căn cứ và tính cần thiết:** có thật cần hồ sơ học chi tiết không; liệu một cách ít dữ liệu hơn có đạt mục tiêu? Xác định luật áp dụng và điều kiện consent nếu cần.
3. **Phát hành nội dung mới:** lưu notice/purpose version phù hợp, bản văn theo ngôn ngữ và bản mô tả bên nhận.
4. **Ghi lựa chọn mới khi cần:** không tự sao chép grant cũ sang mục đích mới. Chỉ ghi GRANT khi có hành động phù hợp và server xác nhận.
5. **Kiểm soát trước khi chia sẻ:** vendor pipeline chỉ nhận dữ liệu của người có trạng thái hợp lệ cho đúng mục đích, với trường tối thiểu và điều kiện đã được đánh giá.
6. **Rút lại và đồng bộ:** thay đổi được ghi thành sự kiện mới, làm dừng các job và bên nhận liên quan theo quy trình.
7. **Lưu chứng cứ hợp lý:** giữ bản notice cũ và lịch sử có thời hạn theo mục đích giải trình; hạn quyền truy cập và thực hiện xóa khi hết căn cứ.

### 18.3. Dòng thời gian mẫu

~~~text
2026-10-01 09:00 (+07)   A mở thông báo in_app_recommendations v1
2026-10-01 09:02 (+07)   Server ghi GRANT, notice v2, revision 3
2026-11-30 08:00 (+07)   Product phát hành mục đích partner_marketing v1
2026-11-30 08:05 (+07)   A chưa đưa ra lựa chọn cho partner_marketing
2026-11-30 08:10 (+07)   Export marketing bị chặn đối với A
2026-11-30 09:15 (+07)   A xem thông báo partner_marketing v1
2026-11-30 09:16 (+07)   A chọn DENY, server ghi revision riêng
2026-11-30 10:00 (+07)   Hệ thống tiếp tục gợi ý nội bộ nếu điều kiện cũ còn phù hợp;
                          không chia sẻ cho mục đích partner_marketing
~~~

Các thời điểm là giả định. Điểm cần hiểu là **consent có phạm vi và phiên bản cụ thể**. Một lựa chọn cho gợi ý nội bộ không tự động bao phủ quảng cáo cho đối tác; một lựa chọn từ chối đối tác không mặc nhiên xóa toàn bộ tiến độ học của người dùng.

### 18.4. Câu hỏi tự luyện

1. Vì sao việc chỉ lưu `consent=true` không cho biết A đã đồng ý cho mục đích nào?
2. Lựa chọn cũ có tự vô hiệu khi chỉ sửa lỗi chính tả trong notice không?
3. Nếu đổi từ gợi ý nội bộ sang chia sẻ hồ sơ cho đối tác, nhóm cần đánh giá và ghi gì?
4. Sự khác nhau giữa `client_occurred_at`, `server_recorded_at` và `effective_at` là gì?
5. Làm sao phát hiện và chặn một request GRANT cũ đến sau WITHDRAW?
6. Khi A rút lại sự đồng ý tiếp thị, hệ thống cần xử lý những service, queue, cache và vendor nào?
7. Vì sao không nên ghi toàn bộ IP/vị trí của mọi lần bấm để “tăng tính chứng minh” nếu không cần?
8. Khi xóa tài khoản, có được tự động xóa toàn bộ consent ledger không, hay phải đánh giá căn cứ giữ và thời hạn thực tế?

**Gợi ý:** cần tách từng mục đích, lưu đúng phiên bản bản văn và hành động; kiểm soát thời gian/độ tin cậy ở server; dùng revision/ledger để bảo toàn thứ tự; đồng bộ rút lại; quản lý thời hạn và quyền truy cập bản ghi chứng cứ.

## 19. Checklist thiết kế và review tính năng consent

### Nội dung và trải nghiệm

- [ ] Mỗi mục đích xử lý dựa trên consent được mô tả cụ thể, có căn cứ và phạm vi đã được xem xét.
- [ ] Giao diện có thông tin phù hợp, lựa chọn rõ ràng và cơ chế rút lại theo luật áp dụng.
- [ ] Không gộp các mục đích độc lập vào một cờ thiếu ngữ cảnh.
- [ ] Có ID và phiên bản cho mục đích, notice, locale và biểu mẫu khi cần.
- [ ] Bản nội dung đã phát hành được lưu để tra cứu lịch sử; không viết đè phiên bản cũ.

### Ghi nhận bằng chứng

- [ ] Mỗi sự kiện gắn với đúng chủ thể, mục đích, hành động, phiên bản, kênh và thời điểm phù hợp.
- [ ] Timestamp có nguồn tin cậy; lưu UTC và làm rõ khác biệt giữa client/server/effective time.
- [ ] Có ID, idempotency và revision để xử lý retry và cập nhật đồng thời.
- [ ] Ledger và projection có cơ chế nhất quán, dựng lại và đối soát.
- [ ] Bằng chứng được bảo vệ và tối thiểu hóa; không thu metadata thiết bị/vị trí quá mức.

### Hiệu lực và đồng bộ

- [ ] Dữ liệu chỉ được xử lý theo consent khi trạng thái cho đúng mục đích đáp ứng điều kiện.
- [ ] Thay đổi quan trọng về mục đích, bên nhận hoặc loại dữ liệu kích hoạt đánh giá lại.
- [ ] Hệ thống không tự suy đồng ý cho notice mới khi người dùng chỉ thấy notice cũ.
- [ ] WITHDRAW làm dừng xử lý tương ứng; các service, batch, SDK và vendor đồng bộ trạng thái.
- [ ] Có kiểm soát khi mất mạng, cache lỗi, event trùng/đảo thứ tự, client đổi giờ và restore backup.

### Vòng đời và trách nhiệm

- [ ] Lịch sử consent có mục đích giữ, chủ sở hữu, thời hạn, quyền xem và quy trình xóa phù hợp.
- [ ] Data map thể hiện consent ledger, notice registry, projection, các bản sao và bên nhận.
- [ ] Có quy trình thực hiện quyền dữ liệu, ghi nhận ngoại lệ và phản hồi kết quả chính xác.
- [ ] Có kiểm thử giao diện và luồng backend theo tình huống thực tế, không chỉ kiểm tra cờ boolean.
- [ ] Đã xem xét rủi ro PIA/DPIA và yêu cầu pháp luật theo thị trường triển khai.

## Tài liệu tham khảo định hướng

- **GDPR, Quy định (EU) 2016/679:** [Điều 4(11), Điều 6, Điều 7, Điều 12–14 và các điều liên quan](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Điều 7(1) đặt yêu cầu bên kiểm soát có thể chứng minh sự đồng ý khi căn cứ là consent; Điều 7(3) liên quan quyền rút lại.
- **EDPB:** [Guidelines 05/2020 on consent under Regulation 2016/679](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-052020-consent-under-regulation-2016679_en). Hướng dẫn về đặc tính và điều kiện của sự đồng ý trong phạm vi GDPR.
- **Việt Nam:** [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 — Công báo Chính phủ](https://congbao.chinhphu.vn/). Điều kiện đồng ý, xử lý không cần sự đồng ý và việc thực hiện quyền cần được đối chiếu với văn bản, quy định chi tiết và pháp luật liên quan đang có hiệu lực vào thời điểm triển khai.
- **OWASP:** [Privacy Risks](https://owasp.org/www-project-top-10-privacy-risks/) — tài liệu tham khảo về rủi ro riêng tư trong thiết kế và vận hành ứng dụng.

Các nguồn hỗ trợ tra cứu và đối chiếu; **không có một schema consent hay thời hạn lưu bằng chứng cố định áp dụng chung cho mọi quốc gia, mục đích và loại dữ liệu**. Cần xác nhận điều kiện pháp lý cùng bộ phận có trách nhiệm trước khi triển khai.

## Ghi nhớ

**Ghi nhận đồng ý là lưu được một quyết định có thể giải trình theo thời gian và phạm vi.** Hệ thống cần biết người dùng đã chọn **mục đích nào**, trên **phiên bản thông báo nào**, **vào thời điểm nào** với hành động phù hợp; đồng thời theo dõi các lần **từ chối, rút lại hoặc đồng ý lại**. Một thiết kế Privacy by Design tốt kết hợp **ledger sự kiện**, **trạng thái hiện tại**, **registry phiên bản**, kiểm tra trước khi xử lý, đồng bộ xuyên service, giới hạn dữ liệu chứng minh và chính sách lưu giữ/xóa. Không có một cờ `consent=true` đơn lẻ nào thay thế được toàn bộ yêu cầu đó.
