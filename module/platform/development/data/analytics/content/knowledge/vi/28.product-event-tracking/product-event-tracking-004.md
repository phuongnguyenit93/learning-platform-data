# Phân biệt mã thiết bị, mã ẩn danh, mã người dùng và mã tài khoản

## Mục tiêu học tập

Trong chương **Theo dõi sự kiện sản phẩm** của module **DATA_ANALYTICS**, một lỗi tưởng nhỏ ở lớp định danh có thể khiến báo cáo sai hàng loạt: số người dùng hoạt động bị đếm trùng, funnel chuyển đổi bị đứt trước đăng nhập, doanh thu bị ghi nhận nhầm tài khoản hoặc hiệu quả A/B test bị tính theo thiết bị thay vì người đã được phân nhóm.

Ví dụ: một máy tính bảng dùng chung có thể ghi nhận hai người dùng đăng nhập khác nhau; một người lại dùng cả máy tính bảng lẫn điện thoại; và người đó có thể chuyển giữa hai tài khoản tổ chức khi đặt dịch vụ. **Thiết bị, danh tính ẩn danh, người dùng đã xác thực và tài khoản** không phải bốn tên gọi của cùng một thực thể.

Sau bài này, bạn có thể:

1. Phân biệt chính xác **device_id, anonymous_id, user_id, account_id** theo phạm vi, vòng đời, độ ổn định và ý nghĩa phân tích.
2. Thiết kế **event schema** cho cả trước và sau đăng nhập, giữ đúng ngữ cảnh tài khoản đang hoạt động.
3. Giải thích các quan hệ **một-nhiều và nhiều-nhiều**: một thiết bị có nhiều người, một người có nhiều thiết bị, một người thuộc nhiều tài khoản, một tài khoản có nhiều người.
4. Đặt quy tắc **identity resolution/stitching** có điều kiện, theo **session và thời gian**, không tự gộp tất cả event từ một thiết bị thành một người.
5. Chọn mẫu số đúng cho **active devices, anonymous visitors, authenticated users, active accounts, bookings, conversion funnels và A/B testing**.
6. Xử lý các tình huống **đăng nhập, đăng xuất, chuyển tài khoản, cài lại ứng dụng, đổi trình duyệt, cookie hết hạn, log đến muộn và sự kiện trùng**.
7. Phân tích bộ dữ liệu giả lập bằng **Python/pandas, SQL minh họa và R**, đối soát số lượng ở các cấp định danh.
8. Đề xuất kiểm tra chất lượng dữ liệu, ranh giới quyền riêng tư và cách viết kết luận kinh doanh có căn cứ.

> **Phạm vi:** Tất cả ID, người dùng, sự kiện và kết quả trong bài là **dữ liệu giả lập**. Chúng không mô tả người thật hoặc dữ liệu của một doanh nghiệp. Các quy tắc kết nối định danh là quyết định thiết kế cần được phê duyệt theo cơ chế đăng nhập, mục đích phân tích, đồng ý/quyền lựa chọn của người dùng và chính sách dữ liệu áp dụng; không có quy tắc nào được tự động áp dụng cho mọi sản phẩm.

## 1. Một câu hỏi kinh doanh có thể có nhiều câu trả lời vì khác đơn vị

Giả sử đội sản phẩm của một nền tảng cho thuê hỏi:

> “Trong buổi sáng quan sát, có bao nhiêu người sử dụng sản phẩm, bao nhiêu tài khoản có booking và bao nhiêu booking hoàn tất?”

Nghe như một câu hỏi đếm đơn giản, nhưng ít nhất có năm đại lượng:

| Câu hỏi | Đơn vị cần đếm | Khóa hoặc thực thể phù hợp |
| --- | --- | --- |
| Có bao nhiêu **thiết bị** phát sự kiện? | Thiết bị/installation/browser context theo định nghĩa | **device_id** |
| Có bao nhiêu **ngữ cảnh ẩn danh** được ghi? | Visitor identity chưa xác thực theo vòng đời | **anonymous_id** |
| Có bao nhiêu **người dùng xác thực** đã hoạt động? | Principal người dùng đã đăng nhập | **user_id** |
| Có bao nhiêu **tài khoản/đơn vị quản lý** có hoạt động? | Account/workspace/organization | **account_id** |
| Có bao nhiêu **booking được hoàn tất**? | Booking nghiệp vụ | **booking_id** được đối soát |

**Không thể lấy** một kết quả \`COUNT(DISTINCT device_id)\` và đổi nhãn thành “người dùng duy nhất”; cũng không thể dùng \`account_id\` làm proxy cho số người.

Một người có thể có nhiều thiết bị; một thiết bị có thể được dùng luân phiên bởi nhiều người. Một tài khoản tổ chức có thể có nhiều thành viên; một thành viên có thể quản lý nhiều tài khoản.

### 1.1. Mẫu số quan trọng với mọi chỉ số

Giả sử một báo cáo ghi “5 conversion trên 4 thiết bị = 125% conversion”. Điều này cho thấy **đã nhầm hạt dữ liệu**: một thiết bị có thể hoàn tất nhiều booking, nên booking/device là **số booking trên thiết bị**, không phải tỷ lệ người dùng chuyển đổi.

Muốn tính **conversion rate của người dùng** cần:

\[
\text{User conversion rate}
=
\frac{
\text{số user thuộc cohort đủ điều kiện có }\ge1\text{ booking}
}{
\text{số user thuộc cohort đủ điều kiện}
}.
\]

Cả tử số, mẫu số, **cohort** và cửa sổ theo dõi phải cùng cấp người dùng. Không được dùng số người đăng nhập làm mẫu số nếu câu hỏi thực sự nhắm tới tất cả khách truy cập, bao gồm cả ẩn danh.

## 2. Bốn loại ID: định nghĩa, vòng đời và điều không được suy diễn

### 2.1. Device ID — mã của một ngữ cảnh thiết bị hoặc cài đặt

**device_id** trong một tracking plan thường là mã ứng dụng sinh cho **một installation hoặc một môi trường thiết bị/trình duyệt**. Nó **không nhất thiết** là mã phần cứng vật lý bất biến.

Ví dụ giả lập: \`D-A\` là một máy tính bảng cài ứng dụng; \`D-B\` là điện thoại; \`D-C\` và \`D-D\` là hai môi trường client khác.

Đặc trưng:

- Có thể có **trước đăng nhập**.
- Có thể đổi khi **cài lại app, xóa dữ liệu, đổi trình duyệt/profile hoặc hết hạn định danh**.
- Một máy vật lý có thể sinh **nhiều device_id** qua thời gian.
- Một device_id có thể ghi nhận **nhiều user_id** nếu thiết bị dùng chung.
- Không tự dùng định danh phần cứng nhạy cảm hoặc fingerprinting để “khôi phục” device ID khi chưa có cơ sở và quyền hợp lệ.

**Device ID trả lời “ngữ cảnh client nào phát event?”**, không trực tiếp trả lời “con người nào đã thực hiện event?”.

### 2.2. Anonymous ID — mã của một visitor context chưa xác thực

**anonymous_id** là định danh tracking theo **ngữ cảnh trình duyệt, app hoặc phiên ẩn danh**, thường dùng cho event trước khi sản phẩm biết user đăng nhập.

Ví dụ: \`N01\` đại diện cho một chuỗi sự kiện ẩn danh trên máy tính bảng trước khi \`U1\` đăng nhập.

Đặc trưng:

- Có thể được sinh ở lần mở đầu tiên hoặc theo **vòng đời consent/session**.
- Có thể giữ qua nhiều lần mở app nếu tracking plan cho phép, nhưng cũng có thể **reset** khi logout, xóa cookie, hết hạn hoặc thay đổi quyền riêng tư.
- **Anonymous ≠ vô danh tuyệt đối**: một mã ẩn danh ổn định vẫn có thể là định danh giả danh, cho phép liên kết hành vi; phải được bảo vệ theo chính sách dữ liệu phù hợp.
- Không tự chứng minh **một anonymous_id là một người thật**.
- Một người có thể có **nhiều anonymous_id** trên nhiều thiết bị hoặc khi reset.
- Một anonymous_id bị dùng lại sau logout hoặc trên máy chung có thể chứa hành vi **của nhiều người**, làm stitching nguy hiểm.

**Anonymous ID trả lời “chuỗi hoạt động của ngữ cảnh tracking nào trước khi biết user?”**.

### 2.3. User ID — mã principal người dùng đã xác thực

**user_id** là ID nội bộ, ổn định theo **principal người dùng** trong hệ thống xác thực/đăng ký, ví dụ \`U1\`.

Đặc trưng:

- Thường chỉ gán cho event sau khi **xác thực thành công** hoặc đã có bằng chứng danh tính hợp lệ.
- Có thể cùng một user_id trên **nhiều thiết bị**.
- Không nên dùng email, số điện thoại hoặc tên thật ở trường sự kiện phân tích nếu không cần; ưu tiên **opaque internal ID**, kiểm soát quyền truy cập và khả năng xóa theo chính sách.
- Cần một **nguồn chuẩn** xác định user_id, tránh mỗi microservice tạo một định nghĩa khác.
- Nếu tài khoản đăng nhập được dùng chung giữa nhiều người ngoài đời, user_id là **principal đăng nhập**, không tự tương ứng 1:1 với cá nhân thật.
- Merge/split user hoặc account recovery phải có **lịch sử và quy tắc quản trị**, không chỉ \`UPDATE\` mọi event quá khứ.

**User ID trả lời “principal đã xác thực nào thực hiện event?”** theo điều kiện tracking, không tự nói người đó đang hành động cho tài khoản tổ chức nào.

### 2.4. Account ID — mã của tài khoản, workspace hoặc thực thể sở hữu

**account_id** thường biểu diễn **đơn vị nghiệp vụ**: tài khoản thuê, cửa hàng, tổ chức, workspace, gia đình hoặc đối tác, tùy sản phẩm.

Ví dụ: \`K1\` có hai thành viên \`U1\` và \`U3\`; \`U1\` còn có quyền thao tác cho \`K3\`.

Đặc trưng:

- Có thể **nhiều user_id thuộc cùng một account_id**.
- Một user_id có thể thuộc **nhiều account_id** theo vai trò, thời gian.
- Cần phân biệt **account sở hữu booking** với **account đang được chọn trong UI** hoặc **account thanh toán**, nếu chúng khác nhau.
- Account có thể được tạo trước khi có người dùng hoặc đổi thành viên; quan hệ membership phải có **thời gian hiệu lực**.
- Account merge, chuyển quyền sở hữu và xóa account có thể thay đổi báo cáo nếu không giữ ngữ nghĩa **as-of event time**.

**Account ID trả lời “đơn vị nghiệp vụ nào là bối cảnh hoặc chủ thể của event?”**, không phải số người dùng.

### 2.5. Bảng so sánh ngắn

| Thuộc tính | device_id | anonymous_id | user_id | account_id |
| --- | --- | --- | --- | --- |
| **Gắn với** | Client/installation/browser context | Ngữ cảnh visitor chưa xác thực | Principal người dùng xác thực | Tài khoản/workspace/tổ chức |
| **Có trước login?** | Thường có | Thường có | Thường chưa có | Có thể có về mặt hệ thống, nhưng không tự gán vào mọi event |
| **Đổi khi logout?** | Không nhất thiết | **Tùy chính sách**, có thể rotate | Thường **clear khỏi event kế tiếp**, bản ghi user không bị xóa | Clear **active account context** khi không còn quyền |
| **Có thể lặp trên thiết bị khác?** | Theo thiết kế thường không, nhưng có rủi ro clone/collision | Có thể do client cloning; không nên mặc định | **Có**, một user trên nhiều thiết bị | **Có**, nhiều user/thiết bị trong account |
| **Một người có thể có nhiều mã?** | Có | Có | Có thể có nhiều principal nếu hệ thống cho phép | Có thể tham gia nhiều account |
| **Một mã có thể phục vụ nhiều người?** | **Có** (thiết bị dùng chung) | Có nếu ngữ cảnh không reset phù hợp | Có thể nếu chia sẻ credential; không phải mô hình mong muốn | **Có** (nhiều thành viên) |
| **Dùng để đếm** | Active client contexts | Anonymous visitor contexts | Active authenticated principals | Active business accounts |
| **Lỗi phổ biến** | Gọi là user | Gọi là “người thật duy nhất” | Không giữ as-of/auth state | Gọi là một user |

**Tên cột không bảo đảm ngữ nghĩa.** Một vendor có thể dùng \`distinct_id\`, \`client_id\`, \`installation_id\` hoặc \`visitor_id\` với vòng đời khác. Luôn đọc **tracking plan và contract thực tế**, không suy định nghĩa chỉ từ tên.

## 3. Quan hệ giữa bốn lớp định danh không phải cây một-cha-một-con

Một mô hình đúng phải chấp nhận các quan hệ phức tạp:

~~~mermaid
flowchart LR
    D["device_id: ngữ cảnh client"] --> A["anonymous_id: visitor context"]
    A --> U["user_id: principal xác thực khi có bằng chứng"]
    U --> M["membership có thời gian và vai trò"]
    M --> K["account_id: thực thể nghiệp vụ"]
    D -. "một device có thể ghi nhiều user" .-> U
    U -. "một user dùng nhiều device" .-> D
~~~

Sơ đồ thể hiện **những quan hệ có thể xảy ra theo thời gian**, không phải các khóa ngoại luôn 1:1.

### 3.1. Các tình huống nhất định phải hỗ trợ

- **Một device → nhiều user:** máy tính bảng của cửa hàng được \`U1\` dùng sáng sớm, \`U2\` dùng sau logout.
- **Một user → nhiều device:** \`U1\` đăng nhập máy tính bảng rồi đăng nhập điện thoại.
- **Một user → nhiều account:** \`U1\` đặt booking lần đầu cho \`K1\`, sau đó chuyển sang \`K3\`.
- **Một account → nhiều user:** \`K1\` được cả \`U1\` và \`U3\` dùng.
- **Nhiều anonymous_id → một user:** người dùng có thể có mã ẩn danh trên nhiều thiết bị trước login.
- **Một anonymous_id → nhiều user:** có thể xảy ra nếu ngữ cảnh bị dùng lại; đây là **tín hiệu cần phân đoạn/kiểm tra**, không tự nối mọi người thành một người.

### 3.2. Mối quan hệ phải có thời gian hiệu lực

Với sản phẩm nhiều tài khoản, một bảng membership đơn giản chỉ gồm \`user_id, account_id\` có thể chưa đủ.

Nên có mô hình:

| user_id | account_id | valid_from | valid_to | role |
| --- | --- | --- | --- | --- |
| U1 | K1 | 2026-10-01T00:00Z | null | member |
| U1 | K3 | 2026-11-01T00:00Z | null | admin |
| U3 | K1 | 2026-10-15T00:00Z | null | member |

Đây cũng là **dữ liệu giả lập**. Việc có membership ở cả K1 và K3 **không quyết định** booking cụ thể thuộc account nào: event cần giữ **active_account_id tại thời điểm diễn ra**, và booking ledger có thể có **owner_account_id** độc lập để đối soát.

Nếu chỉ join \`user_id\` với bảng membership hiện tại, một booking của \`U1\` có thể bị nhân đôi sang K1 và K3, làm doanh thu/tổng booking sai.

## 4. Hợp đồng event: phải lưu điều gì tại thời điểm phát sinh?

Dữ liệu sự kiện cần có một **event envelope** và các khóa ngữ cảnh rõ ràng.

| Trường | Vai trò | Quy tắc ví dụ |
| --- | --- | --- |
| **event_id** | ID duy nhất cho từng sự kiện logic | Dùng để deduplicate retry |
| **event_name** | Loại sự kiện | \`screen_view\`, \`login_success\`, \`account_switch\`, \`booking_completed\`, \`logout\` |
| **event_ts** | Thời điểm hành vi tại nguồn (UTC) | Giữ độ chính xác và timezone |
| **received_at** | Thời điểm pipeline nhận event | Để đo lateness; **không tự thay event_ts** |
| **session_id** | Một phiên hành vi theo định nghĩa | Rotate khi logout/đổi ngữ cảnh nếu policy yêu cầu |
| **device_id** | Client/installation context | Có thể thiếu khi policy không cho thu |
| **anonymous_id** | Visitor context | Có thể rotate; không đồng nhất device_id |
| **auth_user_id** | Principal đã xác thực **ở event_ts** | Có thể NULL trước login |
| **active_account_id** | Bối cảnh tài khoản đang thao tác | NULL khi chưa có context; không lấy “account mới nhất” thay cho quá khứ |
| **booking_id** | Khóa nghiệp vụ của booking | Chỉ có ở event liên quan booking |
| **schema_version** | Phiên bản định nghĩa sự kiện | Giúp xử lý thay đổi schema |
| **analytics_allowed** | Trạng thái xử lý theo policy tại event time | Không tự mặc định đồng ý trong hệ thống thật |

**Nguyên tắc:** Trường không có chứng cứ phải là **NULL/Unknown có ngữ nghĩa**, không tự điền bằng một ID thuộc lớp khác.

Không có \`user_id\` khi chưa login **không phải lỗi dữ liệu mặc định**. Nhưng \`booking_completed\` đòi bắt buộc account sở hữu booking trong sản phẩm này có thể có quy tắc riêng. Data contract phải chỉ rõ **field nào bắt buộc theo event_name**.

### 4.1. Phân biệt thời gian xảy ra và thời gian nhận

Ví dụ:

- \`event_ts = 09:07:00Z\` — booking hoàn tất tại client/server nghiệp vụ.
- \`received_at = 09:09:30Z\` — pipeline mới nhận do mạng chậm.

Nếu join theo thời gian nhận, booking có thể bị gán sang **một session/account sau đó** dù nó thực sự phát sinh trước khi chuyển tài khoản. Khi attribution hoặc membership có thời gian hiệu lực, cần thống nhất **event time** và cách giải quyết event đến muộn.

### 4.2. ID dùng trong phân tích không thay thế kiểm tra quyền truy cập

\`active_account_id\` là **dữ liệu phân tích**, không phải bằng chứng người truy cập hiện tại **được phép** xem tài khoản. Quyền của người dùng, tenant isolation và membership phải được kiểm tra ở hệ thống cấp quyền theo thời gian phù hợp. Không dùng identity graph phân tích để tự mở rộng quyền truy cập chéo tài khoản.

## 5. Bộ dữ liệu giả lập: 21 event, sáu phiên, bốn thiết bị

Xem một chuỗi sự kiện trong sáng **03/11/2026**, dùng giờ UTC để tránh nhầm timezone.

Chú giải:

- \`D-A ... D-D\`: bốn device/client contexts.
- \`N01 ... N06\`: sáu anonymous contexts.
- \`U1, U2, U3\`: ba principal đã xác thực.
- \`K1, K2, K3\`: ba tài khoản nghiệp vụ.
- \`S01 ... S06\`: sáu phiên theo policy của bài.
- \`B1 ... B5\`: năm booking đã hoàn tất.
- Dấu “—” nghĩa **không có giá trị ở event đó**, không nghĩa giá trị bằng chuỗi \`"—"\`.

| Event | UTC | Session | Device | Anonymous | User | Active account | event_name | Booking |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E01 | 09:00 | S01 | D-A | N01 | — | — | screen_view | — |
| E02 | 09:02 | S01 | D-A | N01 | — | — | view_item | — |
| E03 | 09:05 | S01 | D-A | N01 | U1 | K1 | login_success | — |
| E04 | 09:07 | S01 | D-A | N01 | U1 | K1 | booking_completed | B1 |
| E05 | 09:10 | S01 | D-A | N01 | U1 | K1 | logout | — |
| E06 | 09:11 | S02 | D-A | N02 | — | — | screen_view | — |
| E07 | 09:15 | S02 | D-A | N02 | U2 | K2 | login_success | — |
| E08 | 09:16 | S02 | D-A | N02 | U2 | K2 | booking_completed | B2 |
| E09 | 09:20 | S03 | D-B | N03 | — | — | screen_view | — |
| E10 | 09:23 | S03 | D-B | N03 | U1 | K1 | login_success | — |
| E11 | 09:30 | S03 | D-B | N03 | U1 | K1 | booking_completed | B3 |
| E12 | 09:35 | S03 | D-B | N03 | U1 | K3 | account_switch | — |
| E13 | 09:40 | S03 | D-B | N03 | U1 | K3 | booking_completed | B4 |
| E14 | 09:45 | S03 | D-B | N03 | U1 | K3 | logout | — |
| E15 | 09:48 | S04 | D-B | N04 | — | — | screen_view | — |
| E16 | 10:00 | S05 | D-C | N05 | — | — | screen_view | — |
| E17 | 10:05 | S05 | D-C | N05 | U3 | K1 | login_success | — |
| E18 | 10:08 | S05 | D-C | N05 | U3 | K1 | booking_completed | B5 |
| E19 | 10:15 | S06 | D-D | N06 | — | — | screen_view | — |
| E20 | 10:16 | S06 | D-D | N06 | — | — | view_item | — |
| E21 | 10:18 | S06 | D-D | N06 | — | — | search | — |

**Giả định vòng đời trong ví dụ:**

- \`logout\` được ghi nhận **ngay trước khi xóa auth context**, nên E05/E14 vẫn có user và active account tương ứng. **Từ event kế tiếp** sau logout, các field này phải trống.
- Sau E05, ngữ cảnh \`D-A\` chuyển từ \`N01/S01\` sang \`N02/S02\`; đây là **người thứ hai \`U2\`**.
- Sau E14, \`D-B\` chuyển từ \`N03/S03\` sang \`N04/S04\`; E15 **chưa xác thực**, không tự gán cho U1.
- \`U1\` dùng **D-A và D-B**.
- \`U1\` chuyển **account K1 → K3** ở E12; booking B3 thuộc K1, B4 thuộc K3.
- \`U3\` cũng có quyền dùng K1; **K1 chứa ít nhất hai principal**.
- Trong dữ liệu thật, cần thêm kiểm tra consent và bằng chứng session/login trước khi nối chuỗi event ẩn danh vào user; bài chỉ xây dựng ngữ cảnh mô phỏng có quy tắc rõ.

### 5.1. Kết quả đếm ở các lớp identity

| Thước đo | Phép đếm trên bảng | Kết quả |
| --- | --- | ---: |
| **Event rows** | \`COUNT(*)\` | **21** |
| **Unique event_id** | \`COUNT(DISTINCT event_id)\` | **21** |
| **Device contexts** | \`COUNT(DISTINCT device_id)\` | **4** |
| **Anonymous contexts** | \`COUNT(DISTINCT anonymous_id)\` | **6** |
| **Authenticated principals** | \`COUNT(DISTINCT auth_user_id)\`, bỏ NULL | **3** |
| **Active account IDs** | \`COUNT(DISTINCT active_account_id)\`, bỏ NULL | **3** |
| **Session IDs** | \`COUNT(DISTINCT session_id)\` | **6** |
| **Booking IDs hoàn tất** | \`COUNT(DISTINCT booking_id)\` cho booking_completed | **5** |
| **User xác thực có booking** | Distinct auth_user_id trong booking_completed | **3** |
| **Account có booking** | Distinct active_account_id trong booking_completed | **3** |

**Không diễn giải** các số 4, 6, 3, 3 là bốn ước lượng khác nhau cho **số người thật chính xác**. Chúng đo **những lớp thực thể khác nhau**.

### 5.2. Một ID có thể nằm trong nhiều quan hệ

| Kiểm tra | Dữ kiện |
| --- | --- |
| **Thiết bị dùng chung** | D-A có cả **U1 và U2** |
| **Một user nhiều thiết bị** | U1 xuất hiện trên **D-A và D-B** |
| **Một user nhiều account** | U1 thao tác trong **K1 và K3** |
| **Một account nhiều user** | K1 có booking từ **U1 và U3** |
| **Booking theo user** | U1: **3** (B1, B3, B4); U2: **1**; U3: **1** |
| **Booking theo account** | K1: **3** (B1, B3, B5); K2: **1**; K3: **1** |
| **Ngữ cảnh chưa xác thực cuối cùng** | N04 và N06 **chưa có link login** |

Năm booking có thể được đếm **đúng cả ở cấp user và account** nếu mỗi booking có một user thực hiện và một account sở hữu hợp lệ, nhưng **cách phân bố booking** giữa hai cấp không giống nhau.

## 6. Điều gì diễn ra với ID trong vòng đời đăng nhập?

Một cách nhìn đơn giản theo thời gian:

~~~mermaid
sequenceDiagram
    participant A as Thiết bị D-A
    participant I as Identity service
    participant E as Event pipeline
    A->>E: E01–E02: N01, chưa có U
    A->>I: Login U1
    I-->>A: Xác thực thành công
    A->>E: E03–E04: N01, U1, K1
    A->>E: E05: logout (context trước khi clear)
    Note over A: Clear U/K; rotate N01 → N02
    A->>E: E06: N02, chưa có U
    A->>I: Login U2
    I-->>A: Xác thực thành công
    A->>E: E07–E08: N02, U2, K2
~~~

### 6.1. Trước login

Có thể lưu \`device_id\`, \`anonymous_id\`, \`session_id\`, \`event_ts\` theo tracking plan. \`auth_user_id\` nên **NULL** nếu chưa có bằng chứng xác thực.

**Không** lấy user_id của người đã login lần trước trên máy để gán mọi event vô danh ở tương lai. Trên máy chung, việc làm đó có thể ghép nhầm hoạt động của người khác.

### 6.2. Khi login thành công

Chỉ khi nhận xác nhận hợp lệ từ hệ thống xác thực, event \`login_success\` mới chứa \`auth_user_id\`. Có thể tạo bản ghi **liên hệ có bằng chứng** giữa anonymous context trước login và user, nhưng:

- Link phải có **phạm vi session và thời gian hiệu lực**.
- Có thể yêu cầu **cùng session, cùng client context, cùng consent state**.
- Nếu anonymous ID đã từng gắn **nhiều user** hoặc có logout/switch đáng nghi, cần chia đoạn hoặc từ chối link.
- Không gộp toàn bộ lịch sử một device_id vào user vừa login.

### 6.3. Khi logout

Hành vi kỳ vọng theo ví dụ:

1. Ghi sự kiện \`logout\` tại thời điểm có đủ context để audit.
2. Xóa context \`auth_user_id\` khỏi client tracking các event tiếp theo.
3. Xóa \`active_account_id\`.
4. Rotate hoặc kết thúc \`anonymous_id/session_id\` theo tracking plan đã phê duyệt.
5. Không tự gán event ẩn danh sau logout cho user vừa rời đi.

**Không được “duy trì danh tính để báo cáo đẹp” nếu policy yêu cầu tách ngữ cảnh sau logout.**

### 6.4. Khi chuyển account

Ở E12, principal vẫn **U1** nhưng \`active_account_id\` chuyển **K1 → K3**. Tất cả event sau đó dùng K3 cho tới khi chọn account khác hoặc logout.

Nếu dữ liệu lưu \`account_id\` chỉ trong profile hiện tại mà không snapshot ở event, phân tích lịch sử có thể **đổi account của booking cũ theo trạng thái mới**. Trong sản phẩm nhiều tenant, lỗi này vừa gây sai doanh thu vừa có thể gây vi phạm cô lập dữ liệu.

### 6.5. Khi xóa cookie hoặc cài lại ứng dụng

Một người có thể:

- Có thêm device_id mới.
- Có thêm anonymous_id mới.
- Đăng nhập lại cùng user_id sau đó.
- Có các event cũ **không thể liên kết chắc chắn** với user_id.

Tăng \`COUNT(DISTINCT anonymous_id)\` có thể do **chính sách cookie/reset**, không nhất thiết là tăng khách truy cập thật. Cần ghi thay đổi instrumentation, release và consent để giải thích chuỗi thời gian.

## 7. Không có một “unique user” dùng cho mọi KPI

Trong analytics, **unique** phải đi kèm đối tượng và phạm vi.

### 7.1. Những metric hợp lệ nhưng trả lời khác nhau

| Metric | Định nghĩa gợi ý | Hạn chế |
| --- | --- | --- |
| **Active devices** | Distinct device_id có event hợp lệ trong kỳ | Một thiết bị có thể nhiều user, reinstall tăng ID |
| **Anonymous visitor contexts** | Distinct anonymous_id trong kỳ | Một người có thể nhiều anon ID, anon ID có thể reset |
| **Active authenticated users** | Distinct auth_user_id trên event đã xác thực | Bỏ khách ẩn danh; một credential có thể được chia sẻ |
| **Active accounts** | Distinct account_id có event nghiệp vụ được ủy quyền | Account nhiều người; không thay cho users |
| **Completed bookings** | Distinct booking_id có trạng thái hoàn tất từ nguồn chuẩn | Một user có thể nhiều booking |
| **Unique converted users** | Distinct user_id trong booking hoàn tất, cùng cohort | Cần denominator user-level |
| **Account adoption** | Số account có hành vi / số account đủ điều kiện | Cần membership, eligibility và target account rõ |
| **Session count** | Distinct session_id trong phạm vi được quản lý | Session reset/timeout và cross-device khác user |

**Một tên dashboard như “MAU” là chưa đủ.** Hãy viết: “Monthly **authenticated** active user_id” hoặc “Monthly **account** active”, kèm hành vi đủ tiêu chuẩn, múi giờ, nguồn và cửa sổ.

### 7.2. Ví dụ tỷ lệ không thể tính hợp lệ chỉ từ 21 event

Vì tập ví dụ có cả người ẩn danh và người đã login, **không thể** suy ra:

> “Tỷ lệ chuyển đổi của tất cả người dùng trong sáng = 3/4 hay 5/6.”

Số 4 là **device contexts**, 6 là **anonymous contexts**, 3 là **authenticated users**. Chúng **không xác định** một cohort người thật duy nhất. Cần chốt:

- Một người đủ điều kiện vào funnel ở event nào?
- Có tính người chưa login không?
- Khách ẩn danh trở thành user sau login có được nối hợp lệ không?
- Cửa sổ chuyển đổi bắt đầu lúc nào, kéo dài bao lâu?
- Nếu một user có nhiều session, họ được tính một hay nhiều lần?

Một tỷ lệ thiếu các câu trả lời này có thể nhìn hợp lý nhưng **sai estimand**.

## 8. Python: tạo bảng sự kiện giả lập độc lập

Đoạn Python sau tạo chính xác **21 event** ở mục 5, không cần CSV hay nguồn bên ngoài. Nó cho phép thực hành với cả bốn lớp ID mà không dùng dữ liệu cá nhân thật.

~~~python
import pandas as pd
import numpy as np

# Mỗi tuple: event_id, HH:MM UTC, session_id, device_id,
# anonymous_id, event_name, auth_user_id,
# active_account_id, booking_id.
records = [
    ("E01", "09:00", "S01", "D-A", "N01", "screen_view", None, None, None),
    ("E02", "09:02", "S01", "D-A", "N01", "view_item", None, None, None),
    ("E03", "09:05", "S01", "D-A", "N01", "login_success", "U1", "K1", None),
    ("E04", "09:07", "S01", "D-A", "N01", "booking_completed", "U1", "K1", "B1"),
    ("E05", "09:10", "S01", "D-A", "N01", "logout", "U1", "K1", None),
    ("E06", "09:11", "S02", "D-A", "N02", "screen_view", None, None, None),
    ("E07", "09:15", "S02", "D-A", "N02", "login_success", "U2", "K2", None),
    ("E08", "09:16", "S02", "D-A", "N02", "booking_completed", "U2", "K2", "B2"),
    ("E09", "09:20", "S03", "D-B", "N03", "screen_view", None, None, None),
    ("E10", "09:23", "S03", "D-B", "N03", "login_success", "U1", "K1", None),
    ("E11", "09:30", "S03", "D-B", "N03", "booking_completed", "U1", "K1", "B3"),
    ("E12", "09:35", "S03", "D-B", "N03", "account_switch", "U1", "K3", None),
    ("E13", "09:40", "S03", "D-B", "N03", "booking_completed", "U1", "K3", "B4"),
    ("E14", "09:45", "S03", "D-B", "N03", "logout", "U1", "K3", None),
    ("E15", "09:48", "S04", "D-B", "N04", "screen_view", None, None, None),
    ("E16", "10:00", "S05", "D-C", "N05", "screen_view", None, None, None),
    ("E17", "10:05", "S05", "D-C", "N05", "login_success", "U3", "K1", None),
    ("E18", "10:08", "S05", "D-C", "N05", "booking_completed", "U3", "K1", "B5"),
    ("E19", "10:15", "S06", "D-D", "N06", "screen_view", None, None, None),
    ("E20", "10:16", "S06", "D-D", "N06", "view_item", None, None, None),
    ("E21", "10:18", "S06", "D-D", "N06", "search", None, None, None),
]

fields = [
    "event_id", "clock_utc", "session_id", "device_id",
    "anonymous_id", "event_name", "auth_user_id",
    "active_account_id", "booking_id",
]
events = pd.DataFrame(records, columns=fields)

events["event_ts"] = pd.to_datetime(
    "2026-11-03T" + events["clock_utc"] + ":00Z",
    utc=True,
)
events = (
    events.drop(columns=["clock_utc"])
    .sort_values(["event_ts", "event_id"])
    .reset_index(drop=True)
)

# CHỈ TRONG DỮ LIỆU GIẢ LẬP: trạng thái này được giả định
# hợp lệ; pipeline thật phải lấy consent/permission từ nguồn chuẩn.
events["analytics_allowed"] = True

assert len(events) == 21
assert events["event_id"].is_unique
assert events["event_ts"].notna().all()
assert events["device_id"].nunique() == 4
assert events["anonymous_id"].nunique() == 6
assert events["auth_user_id"].nunique() == 3
assert events["active_account_id"].nunique() == 3
assert events["session_id"].nunique() == 6

bookings = events.loc[
    events["event_name"].eq("booking_completed")
].copy()

assert len(bookings) == 5
assert bookings["booking_id"].notna().all()
assert bookings["booking_id"].is_unique
assert bookings["auth_user_id"].notna().all()
assert bookings["active_account_id"].notna().all()

print(events.head(8).to_string(index=False))
~~~

### 8.1. Đối soát các thước đo khác grain

~~~python
counts = {
    "events": len(events),
    "devices": events["device_id"].nunique(),
    "anonymous_contexts": events["anonymous_id"].nunique(),
    "authenticated_users": events["auth_user_id"].nunique(),
    "accounts": events["active_account_id"].nunique(),
    "sessions": events["session_id"].nunique(),
    "completed_bookings": bookings["booking_id"].nunique(),
}

print(counts)

assert counts == {
    "events": 21,
    "devices": 4,
    "anonymous_contexts": 6,
    "authenticated_users": 3,
    "accounts": 3,
    "sessions": 6,
    "completed_bookings": 5,
}

# Một thiết bị có thể chứa nhiều principal đăng nhập.
users_per_device = (
    events.groupby("device_id")["auth_user_id"]
    .nunique()
    .sort_index()
)
print(users_per_device)
assert users_per_device.loc["D-A"] == 2

# Một principal có thể dùng nhiều thiết bị.
devices_per_user = (
    events.dropna(subset=["auth_user_id"])
    .groupby("auth_user_id")["device_id"]
    .nunique()
)
assert devices_per_user.loc["U1"] == 2

# Một principal có thể dùng nhiều account.
accounts_per_user = (
    events.dropna(subset=["auth_user_id", "active_account_id"])
    .groupby("auth_user_id")["active_account_id"]
    .nunique()
)
assert accounts_per_user.loc["U1"] == 2

# Một account có thể có nhiều principal.
users_per_account = (
    events.dropna(subset=["active_account_id", "auth_user_id"])
    .groupby("active_account_id")["auth_user_id"]
    .nunique()
)
assert users_per_account.loc["K1"] == 2

print("Users/device:", users_per_device.to_dict())
print("Devices/user:", devices_per_user.to_dict())
print("Accounts/user:", accounts_per_user.to_dict())
print("Users/account:", users_per_account.to_dict())
~~~

### 8.2. Booking theo user khác booking theo account

~~~python
by_user = (
    bookings.groupby("auth_user_id")["booking_id"]
    .nunique()
    .sort_index()
)
by_account = (
    bookings.groupby("active_account_id")["booking_id"]
    .nunique()
    .sort_index()
)

print("Bookings by user:")
print(by_user)
print("Bookings by account:")
print(by_account)

assert by_user.to_dict() == {"U1": 3, "U2": 1, "U3": 1}
assert by_account.to_dict() == {"K1": 3, "K2": 1, "K3": 1}
assert int(by_user.sum()) == int(by_account.sum()) == 5

# Phân biệt booking_id khỏi event_id.
assert bookings["event_id"].nunique() == 5
assert bookings["booking_id"].nunique() == 5
~~~

Trong dữ liệu thật, một booking có thể phát nhiều event cập nhật, nên **số dòng \`booking_completed\` không mặc định bằng số booking duy nhất**. Cần deduplicate theo event_id để tránh retry và theo booking_id/transaction ledger để tính KPI nghiệp vụ.

## 9. Tại sao một phép COALESCE không giải quyết identity?

Một công thức thường gặp:

~~~sql
COALESCE(auth_user_id, anonymous_id, device_id) AS unique_user
~~~

Nó tạo ra **một nhãn kỹ thuật** ở mỗi event, nhưng không tạo ra một danh tính người hợp lệ.

Trong dữ liệu giả lập:

- Event trước login có \`anonymous_id=N01\`.
- Event sau login có \`auth_user_id=U1\`.
- Nếu dùng \`COALESCE\`, hành vi cùng một ngữ cảnh có thể bị đếm thành **N01 và U1**.
- Trên thiết bị D-A, \`U2\` cũng xuất hiện; gộp theo device sẽ **làm U1 và U2 thành một**, ngược lại với lỗi đếm trùng.

### 9.1. Phải namespace mọi loại khóa

Nếu vẫn cần một khóa dự phòng cho **ngữ cảnh actor quan sát được**, tối thiểu:

~~~text
user:U1
user:U2
anon:N01
anon:N02
device:D-A
~~~

Thêm tiền tố **\`user:\`, \`anon:\`, \`device:\`** giúp tránh hai hệ ID tình cờ dùng cùng chuỗi như \`123\`. Nhưng việc namespace **chỉ giải quyết collision của chuỗi**, không giải quyết identity thật.

### 9.2. Python: naïve actor key tạo ra bao nhiêu nhóm?

~~~python
events["actor_key_no_stitch"] = "anon:" + events["anonymous_id"]

has_auth = events["auth_user_id"].notna()
events.loc[has_auth, "actor_key_no_stitch"] = (
    "user:" + events.loc[has_auth, "auth_user_id"]
)

print(
    events[[
        "event_id", "event_name",
        "anonymous_id", "auth_user_id",
        "actor_key_no_stitch",
    ]].head(10)
)

distinct_actor_keys = events["actor_key_no_stitch"].nunique()

# 3 user IDs sau login + 6 anonymous IDs có event trước
# login hoặc chỉ ẩn danh = 9 nhãn kỹ thuật.
assert distinct_actor_keys == 9
print("Distinct technical actor keys without stitching:", distinct_actor_keys)
~~~

**9 không phải chín người thật**. Nó là số **nhãn kỹ thuật** theo công thức đã chọn. Một số anonymous context có thể thuộc user đã login, còn những context không được liên kết cũng có thể là người cũ trên thiết bị khác.

## 10. Identity stitching: nối có bằng chứng, không nối theo suy đoán

**Identity stitching** là tạo hoặc sử dụng liên hệ giữa các sự kiện/ID để phục vụ một mục tiêu phân tích cụ thể. Nên tách:

- **Observed identifiers:** những ID đúng như event phát sinh.
- **Verified link evidence:** bằng chứng login/account membership, timestamp, consent và phạm vi.
- **Resolved identity:** khóa người dùng hay ngữ cảnh dùng cho một metric cụ thể.
- **Identity graph version:** phiên bản của quy tắc resolver, để có thể tái lập báo cáo cũ.

Một mối liên hệ chỉ nên được coi là **deterministic** khi có bằng chứng phù hợp như **login thành công**, chứ không phải vì IP/device/browser giống nhau.

### 10.1. Liên hệ có thể chấp nhận trong bài giả lập

| Session | Anonymous | Login được xác thực | Quyết định minh họa |
| --- | --- | --- | --- |
| **S01** | N01 | U1 tại 09:05 | Có thể nối E01–E02 → U1 **chỉ trong S01**, nếu policy cho phép backfill |
| **S02** | N02 | U2 tại 09:15 | Có thể nối E06 → U2 **chỉ trong S02** |
| **S03** | N03 | U1 tại 09:23 | Có thể nối E09 → U1 **chỉ trong S03** |
| **S05** | N05 | U3 tại 10:05 | Có thể nối E16 → U3 **chỉ trong S05** |
| **S04** | N04 | **Không có login** | Giữ \`anon:N04\`, không gán U1 dù cùng D-B |
| **S06** | N06 | **Không có login** | Giữ \`anon:N06\`, không suy ra người dùng |

**Giả định bắt buộc của bài:** một \`(session_id, anonymous_id)\` có tối đa một principal xác thực và ngữ cảnh trong cùng phiên không bị chia sẻ trước login; mọi event được phép xử lý theo chính sách analytics của mô phỏng. Trong vận hành thật, nếu giả định không được chứng minh thì **không backfill trước login**.

### 10.2. Forward identity khác retroactive identity

- **Forward assignment:** Sau E03, event mới có \`auth_user_id=U1\`. Đây là hành vi có ngữ cảnh xác thực tại thời điểm xảy ra.
- **Retroactive stitching:** E01–E02 được gán thêm liên hệ \`U1\` vì phiên đó sau này login U1. Đây là một quyết định **diễn giải lại event quá khứ**.

**Không retroactively ghi đè event gốc.** Tốt hơn tạo **derived identity view** có version và lý do nối; event gốc vẫn giữ NULL user_id.

Sản phẩm có thể **không cho phép** backfill vì privacy/consent hoặc vì máy dùng chung. Khi đó, phân tích cần dùng nhãn ẩn danh cho phần trước login và nêu hạn chế.

### 10.3. Python: nối pre-login theo session có điều kiện

Khối sau dùng \`events\` ở mục 8. Nó **không dùng device_id** làm bằng chứng nối danh tính. Trong tình huống thật, chỉ chạy khi data contract, quyền xử lý và điều kiện ngữ cảnh đã được xác minh.

~~~python
# Điều kiện được GIẢ ĐỊNH đúng trong dữ liệu mô phỏng:
# - login_success là sự kiện xác thực đáng tin.
# - session_id và anonymous_id ổn định trong từng chuỗi.
# - Không có chia sẻ session trước login.
# - Consent/permission hợp lệ và được giữ theo thời gian.

logins = events.loc[
    events["event_name"].eq("login_success")
    & events["auth_user_id"].notna()
    & events["analytics_allowed"].eq(True)
].copy()

login_bridge = (
    logins.groupby(["session_id", "anonymous_id"], as_index=False)
    .agg(
        linked_user_id=("auth_user_id", "first"),
        n_users=("auth_user_id", "nunique"),
        first_login_ts=("event_ts", "min"),
    )
)

# Nếu cùng (session, anonymous) liên quan >1 principal,
# KHÔNG dùng bridge ấy để backfill.
safe_bridge = login_bridge.loc[
    login_bridge["n_users"].eq(1),
    ["session_id", "anonymous_id", "linked_user_id", "first_login_ts"],
]

resolved = events.merge(
    safe_bridge,
    on=["session_id", "anonymous_id"],
    how="left",
    validate="many_to_one",
)

resolved["actor_key_stitched"] = "anon:" + resolved["anonymous_id"]

has_auth = resolved["auth_user_id"].notna()
resolved.loc[has_auth, "actor_key_stitched"] = (
    "user:" + resolved.loc[has_auth, "auth_user_id"]
)

# Chỉ link event thật sự xảy ra TRƯỚC login,
# trong đúng session+anonymous context và có quyền xử lý.
can_backfill = (
    resolved["auth_user_id"].isna()
    & resolved["linked_user_id"].notna()
    & resolved["analytics_allowed"].eq(True)
    & (resolved["event_ts"] < resolved["first_login_ts"])
)

resolved.loc[can_backfill, "actor_key_stitched"] = (
    "user:" + resolved.loc[can_backfill, "linked_user_id"]
)

print(
    resolved[[
        "event_id", "session_id", "anonymous_id",
        "auth_user_id", "linked_user_id",
        "actor_key_stitched",
    ]].to_string(index=False)
)

assert len(safe_bridge) == 4
assert resolved["actor_key_stitched"].nunique() == 5

# E15 sau logout vẫn vô danh dù cùng device D-B.
assert (
    resolved.loc[
        resolved["event_id"].eq("E15"), "actor_key_stitched"
    ].iloc[0] == "anon:N04"
)

# E19–E21 không tự nối sang principal nào.
assert (
    resolved.loc[
        resolved["event_id"].eq("E19"), "actor_key_stitched"
    ].iloc[0] == "anon:N06"
)

# E01 có thể nối về U1 trong đúng S01 theo quy tắc của ví dụ.
assert (
    resolved.loc[
        resolved["event_id"].eq("E01"), "actor_key_stitched"
    ].iloc[0] == "user:U1"
)
~~~

### 10.4. Vì sao từ 9 nhãn xuống 5 không đồng nghĩa tìm được “5 người”?

Trong ví dụ:

- Ba principal đã xác thực: \`U1\`, \`U2\`, \`U3\`.
- Hai anonymous context chưa liên kết: \`N04\`, \`N06\`.

Tổng nhãn sau stitching có điều kiện:

\[
3+2=\boxed{5\text{ actor keys được giải theo quy tắc}}.
\]

**Không tuyên bố “có chính xác năm người thật”.** Có thể một anonymous context là principal đã từng xuất hiện, hoặc là một người hoàn toàn mới. Dữ liệu không quyết định điều đó nếu không có bằng chứng hợp lệ.

Số lượng khác nhau giữa các phương pháp identity resolution phải được báo kèm **phiên bản resolver và phạm vi áp dụng**, không trình bày như số người dùng tuyệt đối không điều kiện.

## 11. Những quy tắc stitching nguy hiểm cần tránh

### 11.1. Nối toàn bộ event cùng device_id

Nếu tạo \`device_id → user_id cuối cùng từng login\`, toàn bộ \`D-A\` có thể bị gán cho **U2**, làm E01–E05 của U1 chuyển thành U2. Đây là lỗi **cross-user contamination**.

### 11.2. Nối theo IP address và user agent

Hai người dùng chung Wi-Fi văn phòng có thể có cùng IP; nhiều client dùng cùng browser version/user agent. Nối chỉ vì các dấu hiệu này giống nhau là **xác suất/suy đoán**, không phải xác thực.

Nếu dùng xác suất trong trường hợp được phép, phải có:

- Cơ sở pháp lý/chính sách và kiểm soát riêng tư.
- Định lượng false merge/false split.
- Tài liệu phạm vi use case, error bars và phương án không liên kết khi thiếu chắc chắn.
- Cấm dùng suy đoán làm chứng thực hoặc phân quyền tài khoản.

Trong bài về **tracking sản phẩm cơ bản**, nên ưu tiên **liên kết có bằng chứng xác thực**, không fingerprint.

### 11.3. Gán user_id mới nhất cho event quá khứ

Ở \`D-B\`, U1 dùng tài khoản K1 rồi K3. Nếu tạo \`account_id = account gần nhất của user U1\`, booking B3 (đúng K1) có thể thành K3. **As-of event time** là điều kiện bắt buộc để giữ lịch sử.

### 11.4. Dùng account_id như user_id

K1 có cả U1 và U3. Nếu phân tích retention của “người dùng” bằng K1, hai người khác nhau bị gộp một. Ngược lại, đếm số tài khoản doanh nghiệp bằng user_id có thể đếm K1 hai lần.

### 11.5. Gộp mọi anonymous_id từng login cùng một user

Việc U1 đăng nhập từ N01 và N03 có thể tạo **hai liên hệ hợp lệ**, nhưng **không có nghĩa** mọi event của D-A hay D-B ở các phiên ẩn danh sau logout cũng thuộc U1.

**Identity graph cần có ranh giới thời gian**, không chỉ một cặp khóa tồn tại mãi mãi.

### 11.6. Dùng liên kết sau này cho phân tích “như đã biết tại t0”

Trong một bài toán dự báo hay A/B analysis, cần phân biệt:

- **Identity known at t0:** thông tin đã có tại thời điểm ra quyết định.
- **Identity resolved later:** liên hệ tạo ra sau login.

Nếu đưa identity resolved later vào feature của mô hình được cho là dự báo **trước login**, đây có thể là **data leakage**. Dữ liệu đã backfill cũng có thể làm thay đổi cohort qua các lần chạy nếu không version hóa.

## 12. SQL minh họa: chọn đúng thực thể để đếm

Giả định một bảng logic \`analytics.events\` có các trường từ mục 4. SQL dưới dùng **cú pháp kiểu PostgreSQL** với \`FILTER\` và \`COUNT(DISTINCT ...)\`. Nó là ví dụ để đưa vào hệ dữ liệu có schema tương thích, **không yêu cầu bạn tạo hay đọc bảng thực tế trong lượt này**.

### 12.1. Đếm các loại thực thể khác nhau

~~~sql
SELECT
    COUNT(*) AS event_rows,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    COUNT(DISTINCT device_id) AS device_contexts,
    COUNT(DISTINCT anonymous_id) AS anonymous_contexts,
    COUNT(DISTINCT auth_user_id) AS authenticated_users,
    COUNT(DISTINCT active_account_id) AS active_accounts,
    COUNT(DISTINCT session_id) AS sessions,
    COUNT(DISTINCT booking_id)
        FILTER (WHERE event_name = 'booking_completed')
        AS completed_bookings
FROM analytics.events
WHERE event_ts >= TIMESTAMPTZ '2026-11-03 00:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-11-04 00:00:00+00';
~~~

Kỳ lọc là **UTC trong ngày**, còn dữ liệu thực tế ở ví dụ chỉ có 21 event trong buổi sáng. Đầu ra kỳ vọng trên bộ giả lập: **21, 21, 4, 6, 3, 3, 6, 5**.

**COUNT(DISTINCT ...)** bỏ qua NULL ở nhiều hệ SQL phổ biến, nhưng cần kiểm tra cú pháp và semantics của warehouse bạn dùng. **Không thay NULL bằng chuỗi \`"unknown"\` rồi đếm nó như một user thật**.

### 12.2. Booking theo user và theo account

~~~sql
-- User-level: mỗi người bao nhiêu booking đã hoàn tất?
SELECT
    auth_user_id,
    COUNT(DISTINCT booking_id) AS completed_bookings
FROM analytics.events
WHERE event_name = 'booking_completed'
  AND auth_user_id IS NOT NULL
GROUP BY auth_user_id
ORDER BY auth_user_id;

-- Account-level: mỗi tài khoản bao nhiêu booking?
SELECT
    active_account_id,
    COUNT(DISTINCT booking_id) AS completed_bookings
FROM analytics.events
WHERE event_name = 'booking_completed'
  AND active_account_id IS NOT NULL
GROUP BY active_account_id
ORDER BY active_account_id;
~~~

Dữ liệu mẫu cho:

- **Theo user:** U1=3; U2=1; U3=1.
- **Theo account:** K1=3; K2=1; K3=1.

Các phép đếm đúng khi mỗi booking đã hoàn tất **có account đúng tại thời điểm event**, event không bị ghi trạng thái hoàn tất sai và khóa booking_id là duy nhất cho nghiệp vụ. Nếu có nhiều \`booking_completed\` do retry hoặc cập nhật, cần đối soát **booking ledger**, không chỉ event stream.

### 12.3. Không nhân bản booking khi join membership

**Cách sai:**

~~~sql
-- SAI nếu một user có nhiều account membership.
SELECT
    m.account_id,
    COUNT(*) AS bookings
FROM analytics.events AS e
JOIN analytics.user_account_memberships AS m
  ON e.auth_user_id = m.user_id
WHERE e.event_name = 'booking_completed'
GROUP BY m.account_id;
~~~

Với U1 thuộc K1 và K3, query sai có thể ghi **mỗi booking của U1 cho cả hai account**.

**Cách phù hợp hơn cho mục tiêu account sở hữu booking:**

~~~sql
-- Ưu tiên owner_account_id từ nguồn booking chuẩn nếu có.
SELECT
    b.owner_account_id,
    COUNT(DISTINCT b.booking_id) AS completed_bookings
FROM core.bookings AS b
WHERE b.completed_at >= TIMESTAMPTZ '2026-11-03 00:00:00+00'
  AND b.completed_at <  TIMESTAMPTZ '2026-11-04 00:00:00+00'
  AND b.status = 'completed'
GROUP BY b.owner_account_id;
~~~

Nếu cần kiểm tra **vai trò và quyền** của U1 trong K1 tại thời điểm E11, join membership theo cả user, account **và khoảng hiệu lực**; không dùng membership hiện tại làm bằng chứng cho hành vi lịch sử.

### 12.4. Kiểm tra nhiều user trên một device

~~~sql
SELECT
    device_id,
    COUNT(DISTINCT auth_user_id) AS authenticated_principals
FROM analytics.events
WHERE auth_user_id IS NOT NULL
GROUP BY device_id
HAVING COUNT(DISTINCT auth_user_id) > 1;
~~~

Đầu ra giả lập là \`D-A = 2\`. Đây là **tình huống hợp lệ cần mô hình hóa**, không mặc nhiên là gian lận hay lỗi.

## 13. Identity graph và lịch sử liên kết: lưu như thế nào?

Trong hệ thống lớn, thường nên tách **sự kiện gốc** khỏi **bằng chứng identity link**.

Một bảng liên kết minh họa:

| anonymous_id | session_id | auth_user_id | evidence | first_login_ts | valid_scope | rule_version |
| --- | --- | --- | --- | --- | --- | --- |
| N01 | S01 | U1 | login_success | 09:05 | S01 pre-login | v1 |
| N02 | S02 | U2 | login_success | 09:15 | S02 pre-login | v1 |
| N03 | S03 | U1 | login_success | 09:23 | S03 pre-login | v1 |
| N05 | S05 | U3 | login_success | 10:05 | S05 pre-login | v1 |

Để triển khai thật cần thêm:

- **evidence_event_id**, nguồn xác thực, thời điểm ghi nhận/được phép sử dụng.
- **valid_from/valid_to** hoặc logic interval cụ thể, tránh backfill quá phạm vi.
- **policy/consent state** tại event cần xử lý.
- **resolver_version** và lineage (quy tắc nối, bản phát hành, người phê duyệt).
- **retraction/revocation** khi phát hiện link sai hoặc cần xóa theo quyền dữ liệu.
- Phòng tránh **nối xuyên tenant** và kiểm tra tính duy nhất theo khóa.
- Giới hạn retention, mục đích phân tích và quyền truy cập.

**Không cập nhật hàng loạt \`auth_user_id\` trong raw events** để phản ánh một suy đoán identity mới. Dùng derived view hoặc bảng mapping có kiểm soát để có thể truy lại nguồn và lý do.

### 13.1. Nối nhiều-một không nghĩa nối bắc cầu vô hạn

Ví dụ:

\[
N01\rightarrow U1,\quad N03\rightarrow U1.
\]

Điều này chỉ cho thấy **hai anonymous contexts đã có bằng chứng login thành U1** trong những phiên được xác định. Không được suy thêm:

\[
D\text{-}A \rightarrow U1 \rightarrow D\text{-}B
\Rightarrow \text{mọi event trên D-A/D-B là U1}.
\]

Hệ thống cần phân biệt **link giữa context và principal ở thời điểm cụ thể** với suy diễn “đã từng chung một cạnh trong graph nên luôn là một người”.

### 13.2. Sửa link sai

Nếu phát hiện một session trên máy chung đã được nối nhầm:

1. Giữ event gốc bất biến.
2. Đánh dấu link sai là **revoked** hoặc kết thúc hiệu lực.
3. Tạo phiên bản resolver mới.
4. Xác định KPI nào bị ảnh hưởng và có cần tính lại.
5. Ghi thay đổi và quyền phê duyệt.
6. Nếu liên quan quyền riêng tư, thực hiện quy trình xử lý/xóa theo chính sách áp dụng.

Không tiếp tục dùng bảng \`canonical_user_id\` cũ mà không version hóa khi định nghĩa link đã thay đổi.

## 14. R: tái lập phép đếm và hành vi chuyển định danh

Đoạn **base R** dưới đây độc lập với Python. Nó tạo đúng 21 event cùng quan hệ ID và cho thấy kết quả \`unique()\` khác nhau theo grain.

~~~r
event_id <- sprintf("E%02d", 1:21)

clock <- c(
  "09:00","09:02","09:05","09:07","09:10",
  "09:11","09:15","09:16",
  "09:20","09:23","09:30","09:35","09:40","09:45","09:48",
  "10:00","10:05","10:08",
  "10:15","10:16","10:18"
)

events <- data.frame(
  event_id = event_id,
  event_ts = as.POSIXct(
    paste("2026-11-03", clock),
    format = "%Y-%m-%d %H:%M",
    tz = "UTC"
  ),
  session_id = c(
    rep("S01", 5), rep("S02", 3), rep("S03", 6),
    "S04", rep("S05", 3), rep("S06", 3)
  ),
  device_id = c(
    rep("D-A", 8), rep("D-B", 7),
    rep("D-C", 3), rep("D-D", 3)
  ),
  anonymous_id = c(
    rep("N01", 5), rep("N02", 3),
    rep("N03", 6), "N04",
    rep("N05", 3), rep("N06", 3)
  ),
  event_name = c(
    "screen_view", "view_item", "login_success",
    "booking_completed", "logout",
    "screen_view", "login_success", "booking_completed",
    "screen_view", "login_success", "booking_completed",
    "account_switch", "booking_completed", "logout",
    "screen_view",
    "screen_view", "login_success", "booking_completed",
    "screen_view", "view_item", "search"
  ),
  auth_user_id = c(
    NA, NA, rep("U1",3), NA, rep("U2",2),
    NA, rep("U1",5), NA,
    NA, rep("U3",2), NA, NA, NA
  ),
  active_account_id = c(
    NA, NA, rep("K1",3), NA, rep("K2",2),
    NA, rep("K1",2), rep("K3",3), NA,
    NA, rep("K1",2), NA, NA, NA
  ),
  stringsAsFactors = FALSE
)

events$booking_id <- NA_character_
events$booking_id[c(4,8,11,13,18)] <- paste0("B", 1:5)

count_nonmissing_unique <- function(x) {
  length(unique(x[!is.na(x)]))
}

stopifnot(
  nrow(events) == 21,
  anyDuplicated(events$event_id) == 0,
  count_nonmissing_unique(events$device_id) == 4,
  count_nonmissing_unique(events$anonymous_id) == 6,
  count_nonmissing_unique(events$auth_user_id) == 3,
  count_nonmissing_unique(events$active_account_id) == 3,
  count_nonmissing_unique(events$session_id) == 6,
  count_nonmissing_unique(events$booking_id) == 5
)

bookings <- subset(events, event_name == "booking_completed")

cat("Event rows:", nrow(events), "\n")
cat("Devices:", count_nonmissing_unique(events$device_id), "\n")
cat("Anonymous contexts:",
    count_nonmissing_unique(events$anonymous_id), "\n")
cat("Authenticated users:",
    count_nonmissing_unique(events$auth_user_id), "\n")
cat("Accounts:",
    count_nonmissing_unique(events$active_account_id), "\n")
cat("Sessions:",
    count_nonmissing_unique(events$session_id), "\n")
cat("Completed bookings:",
    count_nonmissing_unique(bookings$booking_id), "\n")

print(table(bookings$auth_user_id))
print(table(bookings$active_account_id))
~~~

### 14.1. R: minh họa actor key trước và sau stitching theo phiên

Đoạn này tiếp nối \`events\` ở trên và sử dụng **chỉ bốn login_success của bộ giả lập**. Nó đơn giản hóa bridge vì ví dụ đã khẳng định không có nhiều user trong cùng \`(session_id, anonymous_id)\`. **Không sao chép nguyên xi vào môi trường thật khi điều kiện đó chưa được kiểm tra.**

~~~r
events$actor_no_stitch <- ifelse(
  is.na(events$auth_user_id),
  paste0("anon:", events$anonymous_id),
  paste0("user:", events$auth_user_id)
)

stopifnot(
  count_nonmissing_unique(events$actor_no_stitch) == 9
)

events$actor_stitched <- events$actor_no_stitch

logins <- subset(events, event_name == "login_success")
stopifnot(
  nrow(logins) == 4,
  anyDuplicated(logins[c("session_id", "anonymous_id")]) == 0
)

for (j in seq_len(nrow(logins))) {
  same_context <- (
    events$session_id == logins$session_id[j] &
    events$anonymous_id == logins$anonymous_id[j]
  )
  before_login <- events$event_ts < logins$event_ts[j]

  # Chỉ những event trước login thuộc cùng session+anonymous.
  to_backfill <- (
    same_context & before_login & is.na(events$auth_user_id)
  )

  events$actor_stitched[to_backfill] <- paste0(
    "user:", logins$auth_user_id[j]
  )
}

stopifnot(
  count_nonmissing_unique(events$actor_stitched) == 5,
  events$actor_stitched[events$event_id=="E15"] == "anon:N04",
  events$actor_stitched[events$event_id=="E19"] == "anon:N06",
  events$actor_stitched[events$event_id=="E01"] == "user:U1"
)

print(events[, c(
  "event_id", "session_id", "anonymous_id",
  "auth_user_id", "actor_no_stitch", "actor_stitched"
)])
~~~

**Điều kiện privacy và tính hợp lệ vẫn bắt buộc:** ví dụ giả định mọi event có quyền xử lý, session không bị chia sẻ trước login và login_success là bằng chứng tin cậy. Nếu không, giữ raw actor/anonymous context, không nối.

## 15. ID trong funnel, retention và cohort analysis

Mỗi loại phân tích cần xác định **đơn vị và thời điểm identity đã được biết**.

### 15.1. Funnel trước–sau login

Funnel ví dụ:

\[
screen\_view
\rightarrow login\_success
\rightarrow booking\_completed.
\]

Nếu đếm **anonymous_id** ở bước đầu và **user_id** ở bước cuối mà không có bridge hợp lệ, hệ thống có thể coi:

- E01 là \`anon:N01\`.
- E03/E04 là \`user:U1\`.

Một người có thể xuất hiện ở hai nhãn, khiến funnel không nối liền. Nhưng **gộp toàn bộ D-A thành U1** lại sai vì E06–E08 thuộc U2.

Cần:

1. Xác định **entry event và cohort grain**.
2. Chọn quy tắc nhận diện actor/phiên đã được phê duyệt.
3. Xác định cửa sổ funnel và thứ tự theo **event_ts**.
4. Dùng bằng chứng session/login khi được phép, không gộp theo device.
5. Tách **funnel của anonymous contexts** khỏi **funnel authenticated users** nếu không thể nối đáng tin.
6. Báo **tỷ lệ linked/unlinked** để người xem biết giới hạn.

**Không tính rate funnel thực từ bộ 21 event** chỉ bằng \`5 bookings / 6 sessions\` rồi gọi đó là tỷ lệ người dùng chuyển đổi. Đơn vị của tử và mẫu khác nhau, và một session có thể chứa nhiều booking.

### 15.2. Retention của người dùng

User retention cần xác định user_id theo cohort:

\[
Retention_{d7}
=
\frac{
\#\{\text{user thuộc cohort ban đầu có hoạt động đủ điều kiện ở d7}\}
}{
\#\{\text{user thuộc cohort ban đầu}\}
}.
\]

Nếu dùng anonymous_id thay user_id, người dùng xóa cookie có thể trông như churn và visitor mới. Nếu chuyển từ device_id sang user_id giữa kỳ nhưng không version metric, đường retention có thể thay đổi vì **thước đo khác**, không phải hành vi thật.

### 15.3. Retention của tài khoản

Với sản phẩm nhiều người dùng trên một workspace, account retention có thể là chỉ số chính:

\[
Account\ Retention
=
\frac{
\text{số account cohort còn hoạt động}
}{
\text{số account trong cohort ban đầu}
}.
\]

Một account K1 có thể còn hoạt động nhờ U3 dù U1 không hoạt động; vì thế **account retention không bằng user retention**. Phải xác định activity nào tính cho account, account nào đủ điều kiện và trạng thái ownership/membership theo thời gian.

### 15.4. Attribution trước login

Một click marketing trước login có thể được nối đến booking sau login nếu:

- Có chuỗi event được gắn \`anonymous_id\`/session hợp lệ.
- Có bằng chứng login và chính sách cho phép.
- Không vượt cửa sổ attribution đã định.
- Không xuyên qua ranh giới logout, account switch không được phép, hoặc ngữ cảnh chia sẻ.
- Không xung đột với các kênh khác theo attribution rule.

**Identity stitching** và **marketing attribution** là hai bài toán khác nhau. Stitching chỉ xác định liên hệ có bằng chứng; attribution còn cần **quy tắc phân bổ credit** và mục tiêu đo lường.

## 16. Randomization trong A/B test: chọn khóa nào?

Trong **A/B test**, một ID sai có thể tạo **contamination**, một người nhìn thấy cả control lẫn treatment, hoặc inference giả độc lập.

| Đơn vị randomization | Khi có thể phù hợp | Rủi ro |
| --- | --- | --- |
| **device_id** | Hiệu ứng gắn với installation/kỹ thuật thiết bị | Một người nhiều thiết bị thấy hai arm; thiết bị dùng chung nhiều người |
| **anonymous_id** | Trải nghiệm trước login theo visitor context | Cookie reset, cross-device, thay đổi identity sau login |
| **user_id** | Sản phẩm muốn tác động người dùng xác thực | Khách ẩn danh chưa có user ID, account chung nhiều người |
| **account_id** | Can thiệp ở cấp workspace/tài khoản, có spillover giữa thành viên | Một user thuộc nhiều account có thể thấy hai trạng thái; cần policy cross-account |
| **store_id/cluster_id** | Cần hạn chế spillover theo cửa hàng/nhóm | Số cụm ít, inference phải theo cụm |

### 16.1. Ví dụ contamination từ U1

Nếu randomize theo device:

- D-A được treatment.
- D-B được control.
- **U1 xuất hiện trên cả hai**, nên có thể nhìn hai phiên bản.

Nếu estimand đòi người dùng luôn thấy một trải nghiệm, **device_id không phải khóa phân bổ phù hợp** cho user đã xác thực. Có thể gán theo **user_id** và giữ assignment ổn định qua thiết bị.

### 16.2. Nhưng account-level randomization cũng có vấn đề riêng

K1 có cả U1 và U3; U1 còn có K3. Nếu K1 treatment và K3 control, U1 có thể tiếp xúc cả hai trạng thái qua hai tài khoản.

Không có một loại ID hoàn hảo cho mọi can thiệp. Cần xác định:

- **Đơn vị mà can thiệp tác động trực tiếp**.
- **Đơn vị ra quyết định/estimand**.
- **Đường lan tỏa/interference**.
- **Cách xử lý user thuộc nhiều account**.
- **Đơn vị độc lập để tính uncertainty**.

**Không sửa contamination bằng cách lọc những người thấy cả hai arm sau khi dữ liệu đã phát sinh rồi gọi kết quả còn lại là ITT**. Đó là lựa chọn hậu randomization.

### 16.3. Khi người dùng ẩn danh đăng nhập giữa thử nghiệm

Nếu gán anonymous_id trước login, rồi chuyển sang user_id sau login, cần chính sách:

- Giữ assignment đã cấp trước login hay ưu tiên assignment theo user?
- Nếu hai ngữ cảnh anonymous của cùng user được gán khác nhau, xử lý thế nào?
- Có cần **holdout ở cấp account hoặc server-side assignment**?
- Có log collision và contamination không?

Quy tắc phải được chốt **trước khi xem outcome** và kiểm tra kỹ thuật. Một giải pháp “nối identity càng nhiều càng tốt” **không tự sửa randomization**.

## 17. Data quality: ID hợp lệ trên giấy vẫn có thể hỏng trong pipeline

### 17.1. Những kiểm tra nên giám sát

| Check | Cách phát hiện | Ý nghĩa |
| --- | --- | --- |
| **Event uniqueness** | Trùng event_id trong raw/curated | Retry làm phình số event |
| **Booking uniqueness** | Trùng booking_id ở source of truth | Không nhầm event retries thành booking mới |
| **Anonymous ID coverage** | Tỷ lệ event được phép có anonymous_id | Mất tracking, cookie restriction |
| **Auth state consistency** | \`login_success\` thiếu user_id; sau logout còn user_id | Lỗi vòng đời identity |
| **Active account context** | Booking thiếu owner account hoặc account không hợp quyền | Sai attribution hoặc security |
| **Multiple users per session+anon** | Cặp khóa liên quan nhiều user_id | Không đủ điều kiện stitching an toàn |
| **Multiple users per device** | Một device có nhiều user | Có thể bình thường; cảnh báo nếu resolver gộp theo device |
| **Cross-account booking mismatch** | Event account khác ledger owner | Sai doanh thu hoặc event context |
| **Late arrival** | received_at−event_ts tăng bất thường | Sai cửa sổ/timeline nếu join không cẩn thận |
| **ID reset trend** | Anonymous/device IDs tăng đột ngột sau release | MAU/funnel thay đổi do tracking |
| **Consent/permission state** | Event tồn tại nhưng không được phép analytics | Phải tuân chính sách xử lý |
| **Schema version drift** | Trường đổi tên/nullable thay đổi | KPI gãy theo thời gian |
| **Hash collision or reuse** | Một ID được gán lại cho thực thể khác | Identity graph có liên hệ giả |
| **Completeness by platform** | Mất ID chỉ trên một OS/app version | Chênh lệch nhóm giả |

Một cảnh báo như “1% login_success thiếu auth_user_id” cần ghi rõ **mẫu số là số login_success**, không phải tổng event. Nếu đội vận hành chọn ngưỡng alert, phải dựa trên mức lỗi có thể chấp nhận của hệ thống, không tự dùng ngưỡng phổ quát.

### 17.2. Python: kiểm tra các bất biến cốt lõi

~~~python
# Tiếp nối DataFrame events ở mục 8.
assert events["event_id"].is_unique
assert events["event_ts"].notna().all()

login_events = events.loc[
    events["event_name"].eq("login_success")
]
assert login_events["auth_user_id"].notna().all()

booking_events = events.loc[
    events["event_name"].eq("booking_completed")
]
assert booking_events["booking_id"].notna().all()
assert booking_events["active_account_id"].notna().all()

# Trong bộ giả lập này, booking_id chỉ xuất hiện một lần.
assert booking_events["booking_id"].is_unique

# Nếu một session + anonymous context có nhiều user,
# nó là tín hiệu cần nghiên cứu trước khi backfill.
context_users = (
    login_events.groupby(["session_id", "anonymous_id"])
    ["auth_user_id"].nunique()
)
assert context_users.le(1).all()

# Logout của bộ giả lập xảy ra trước khi auth context được clear.
logout_events = events.loc[
    events["event_name"].eq("logout")
]
assert logout_events["auth_user_id"].notna().all()

print("CORE_IDENTITY_QA=PASS (synthetic example)")
~~~

**Chưa đủ cho môi trường thật:** code chỉ kiểm tra một số bất biến trên 21 event, không chứng minh rằng user_id chính xác, consent hợp lệ, session thật sự không được chia sẻ hay membership được cấp quyền. Các kiểm tra đó cần **nguồn xác thực, authorization logs và data contracts** đáng tin.

### 17.3. Tránh lỗi join nhân bản dòng

Ví dụ:

~~~sql
-- Tìm các event_id bị nhân bản trong bảng event hiện tại.
SELECT
    event_id,
    COUNT(*) AS n_rows
FROM analytics.events
GROUP BY event_id
HAVING COUNT(*) > 1;

-- Kiểm tra link mâu thuẫn trên cùng session+anonymous context.
SELECT
    session_id,
    anonymous_id,
    COUNT(DISTINCT auth_user_id) AS distinct_users
FROM analytics.events
WHERE event_name = 'login_success'
  AND auth_user_id IS NOT NULL
GROUP BY session_id, anonymous_id
HAVING COUNT(DISTINCT auth_user_id) > 1;
~~~

Nếu một user có nhiều account membership, **JOIN trước rồi COUNT(*)** có thể làm event rows tăng. Khi tính event-level metric cần bảo toàn 1 dòng/event_id hoặc nắm rõ một-nhiều trước khi tổng hợp.

## 18. Quyền riêng tư và bảo mật: identity stitching không phải “càng nhiều càng tốt”

Các ID giả danh vẫn có thể cho phép theo dõi lâu dài. Vì vậy, giải pháp kỹ thuật phải được **ràng buộc bởi mục đích và quyền hợp lệ**, không chỉ tối ưu một bảng dashboard.

### 18.1. Các nguyên tắc thực hành

1. **Data minimization:** chỉ thu ID và sự kiện cần cho mục đích đã xác định.
2. **Purpose limitation:** ID dùng cho analytics không tự được dùng để phân quyền hoặc tiếp thị mục tiêu khác.
3. **Consent/permission-aware ingestion:** có cơ chế phản ánh lựa chọn của người dùng và yêu cầu pháp lý/chính sách áp dụng.
4. **Pseudonymous IDs:** ưu tiên mã nội bộ khó đoán, không nhúng số điện thoại/email plaintext.
5. **Access control:** hạn chế quyền truy cập identity graph và mapping chứa thông tin nhạy cảm.
6. **Tenant isolation:** một người dùng nhiều account không được khiến dữ liệu K1 hiển thị trong báo cáo của K3 trái quyền.
7. **Retention:** định nghĩa thời gian lưu, xóa, xoay định danh và trách nhiệm downstream.
8. **Erasure/correction:** có quy trình xóa/đính chính phù hợp với yêu cầu hợp lệ và cập nhật derived mappings.
9. **Auditability:** lưu nguồn bằng chứng login, thời điểm, phiên bản resolver, các lần sửa.
10. **No covert fingerprinting:** không biến IP/device signals thành tracking bền vững để vượt lựa chọn riêng tư mà không có cơ sở hợp lệ.

**Hash email không tự biến dữ liệu thành “anonymous”**. Hash không salt hoặc hash định danh có không gian nhỏ có thể bị thử lại; ngay cả hash có bảo vệ vẫn có thể là một mã liên kết hành vi cần quản trị.

### 18.2. Tách identity graph phân tích khỏi hệ thống xác thực

Trong analytics, bạn có thể muốn biết \`anon:N01\` có thể liên quan \`user:U1\` trong S01. Nhưng:

- **Không** dùng liên hệ này để cho phép truy cập account K1.
- **Không** tự đổi quyền sở hữu booking.
- **Không** cho phép một phép probabilistic link trở thành bằng chứng xác thực.
- **Không** đưa account membership khác tenant vào báo cáo không có quyền.

Nguồn chuẩn cho **authorization và ownership** vẫn phải là hệ nghiệp vụ tương ứng; analytics chỉ sử dụng thông tin đã được phép để trả lời câu hỏi đo lường.

## 19. Lộ trình triển khai tracking có thể tái lập

### 19.1. Bước 1 — Chốt câu hỏi và grain

Ví dụ:

> “Bao nhiêu **authenticated users** tạo booking trong tháng?”

Khi đó primary entity là **auth_user_id**, không phải device_id hoặc account_id. Nếu là:

> “Bao nhiêu **business accounts** có booking?”

primary entity chuyển thành **account_id gắn với booking hợp lệ**.

Không đặt tên metric \`users\` chung chung ở mọi pipeline.

### 19.2. Bước 2 — Viết tracking plan và event contract

Với mỗi event:

- Tên, điều kiện phát sinh, nguồn server/client.
- Các khóa identity bắt buộc/tùy chọn.
- \`event_ts\`, timezone, \`received_at\`.
- Quy tắc sau login/logout/account switch.
- \`booking_id\`, account owner và trạng thái giao dịch.
- Consent/retention/purpose và schema version.
- Chủ sở hữu dữ liệu và cách xử lý trùng/late event.

### 19.3. Bước 3 — Xây resolver theo phiên bản

Thay vì một \`COALESCE\` chung:

- Chọn metric có cần stitching hay không.
- Xác định bằng chứng kết nối được chấp nhận.
- Giới hạn session/time/consent.
- Đánh dấu link nghi vấn, không tự giải bằng nearest device.
- Có \`identity_rule_version\` và lineage.
- Không sửa event gốc.

### 19.4. Bước 4 — Đối soát với nguồn nghiệp vụ

Ví dụ booking_completed:

- Một booking_id từ transaction ledger có bao nhiêu event?
- Account owner trên ledger có trùng active_account_id của event không?
- User nào đã thực hiện booking? Có delegate/proxy role không?
- Cửa sổ hoàn tất và điều kiện huỷ có được áp đúng?
- Lỗi event tracking có thay đổi theo device/app version không?

### 19.5. Bước 5 — Công bố metric có phạm vi

Một định nghĩa tốt:

> “Số **principal xác thực duy nhất có ít nhất một booking hoàn tất**, theo event_ts UTC trong tháng, deduplicate booking_id từ ledger, bỏ trạng thái huỷ; các anonymous contexts không được tính vào metric này.”

Định nghĩa như vậy cho người đọc biết **người dùng nào được tính, không được tính và nguồn xác nhận**.

### 19.6. Bước 6 — Theo dõi sự thay đổi resolver qua thời gian

Nếu phiên bản v2 nối thêm một số pre-login events với login, MAU/funnel có thể thay đổi **do định nghĩa identity**, không do sản phẩm.

Hãy ghi version hoặc tạo so sánh v1/v2 trên cùng snapshot:

\[
\Delta metric = metric_{v2}-metric_{v1}.
\]

Đừng viết “người dùng tăng 12%” nếu một phần tăng do **thay đổi cách giải identity** mà chưa phân tích ảnh hưởng.

## 20. Những lỗi phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi device_id là một người | Thiết bị chung gộp người; nhiều thiết bị đếm trùng | Đếm đúng active device, dùng user ID cho principal |
| Gọi anonymous_id là người thật duy nhất | Cookie reset/cross-device làm tăng “users” | Ghi rõ anonymous contexts |
| Gọi account_id là user_id | Account có nhiều thành viên | Phân tách user adoption và account adoption |
| Dùng IP/browser fingerprint để tự merge | False merge và rủi ro quyền riêng tư | Chỉ link có bằng chứng và quyền hợp lệ |
| \`COALESCE\` không namespace | Collision giữa ID từ hệ khác nhau | Tiền tố user:/anon:/device: |
| \`COALESCE\` rồi gọi canonical user | Pre-login và post-login tạo hai nhãn | Resolver có điều kiện và metadata về link |
| Gán mọi event trên D-A cho người login cuối | U1/U2 trên máy chung bị gộp | Ranh giới session, logout, login |
| Sau logout vẫn giữ user_id ở event mới | Lộ/nhầm hoạt động người kế tiếp | Clear auth/account context, rotate theo policy |
| Dùng account hiện tại để gán booking quá khứ | B3 của K1 thành K3 | Snapshot account tại event_ts hoặc ledger owner |
| Join membership theo user_id duy nhất | Nhân đôi booking của user nhiều account | Join đúng user/account/time hoặc ledger |
| Đếm số event là số booking | Retry và status events làm tăng count | Dedup event_id và booking_id |
| Đếm users bằng booking rows | Một user nhiều booking | COUNT DISTINCT user_id theo cohort |
| Đếm accounts theo số thành viên | Một account nhiều user | COUNT DISTINCT account_id |
| Không ghi event_ts và received_at riêng | Attribution/membership sai do log trễ | Giữ cả hai, xử lý event time |
| Không version identity resolver | KPI lịch sử trôi sau thay đổi link | Version rule và snapshot |
| Hậu kiểm link theo outcome | Selection/leakage vào funnel/A-B | Rule độc lập outcome, pre-specify |
| Đưa resolved identity tương lai làm feature ở t0 | Look-ahead/data leakage | Feature theo trạng thái known at t0 |
| Một user thấy hai arm trên hai device | Contamination A/B test | Chọn unit randomization đúng estimand |
| Randomize theo account không xét user đa account | User có thể thấy hai trạng thái | Đánh giá overlap/interference trước |
| Bỏ anonymous khỏi denominator nhưng vẫn gọi all visitors | Conversion rate không đúng population | Ghi rõ authenticated-only hoặc thiết kế visitor identity |
| Hash email rồi gọi dữ liệu vô danh | Liên kết được hành vi, có thể bị nhận dạng | Quản trị như dữ liệu có thể định danh |
| Tự khôi phục tracking sau opt-out | Vi phạm mục đích/quyền riêng tư | Respect consent và policy |
| Không có ID ở một số platform | Chênh lệch KPI giả giữa kênh | Monitoring completeness, QA theo version |
| Dùng COUNT DISTINCT để chữa mọi JOIN sai | Có thể che multiplier và lỗi attribution | Chẩn đoán cardinality, đối soát ledger |
| Khẳng định 5 actor keys là 5 con người | Ẩn danh chưa được nhận dạng | Nêu số nhãn theo resolver và giới hạn |

## 21. Bài tập thực hành

Các bài tập dưới đây sử dụng **bảng 21 event giả lập ở mục 5**, trừ khi bài ghi rõ một tình huống mới. Không tự suy ra thông tin không có trong bảng như email, IP, nhân khẩu học hoặc danh tính thật của \`N04\` và \`N06\`.

### Bài 1 — Định nghĩa bốn loại khóa

Giải thích \`device_id\`, \`anonymous_id\`, \`auth_user_id\`, \`active_account_id\`. Với từng loại, nêu **đơn vị**, **thời điểm có thể xuất hiện** và **một nguy cơ khi dùng nó làm unique person**.

### Bài 2 — Đếm đúng đơn vị

Từ bảng 21 event, đếm:

1. Event rows.
2. Device contexts.
3. Anonymous contexts.
4. Authenticated principals.
5. Active accounts.
6. Session IDs.
7. Completed bookings.

Vì sao không được nói bốn count identity đều là “số người”?

### Bài 3 — Thiết bị dùng chung

D-A có những user_id nào? Nếu gán toàn bộ event D-A cho user login cuối cùng, event nào có nguy cơ bị ghi nhầm và tại sao?

### Bài 4 — Một user nhiều thiết bị

U1 có event trên những device_id nào? Nếu dùng device_id để đo active users, U1 bị tính bao nhiêu lần?

### Bài 5 — Chuyển account

E11 và E13 đều do U1 thực hiện. Booking B3 và B4 thuộc account nào? Vì sao không được dùng account hiện tại của U1 để gán lại hai booking quá khứ?

### Bài 6 — Tài khoản có nhiều người

K1 có booking từ những user nào? Tổng booking hoàn tất của K1 là bao nhiêu? Số lượng user có booking trong K1 có bằng số booking không?

### Bài 7 — Trước và sau login

E01–E04 thuộc cùng session S01 và anonymous N01.

1. Event nào có user_id?
2. Nếu không stitching, raw actor key tạo bao nhiêu nhãn cho chuỗi này?
3. Trong điều kiện nào có thể nối E01–E02 về U1?
4. Vì sao không nối toàn bộ D-A về U1?

### Bài 8 — Sau logout

E14 logout trên D-B, E15 là anonymous N04.

Có được gán E15 cho U1 vì cùng device_id không? Nếu muốn tính funnel sau logout, nên giữ ngữ nghĩa gì?

### Bài 9 — Hai phép đếm actor key

Trên toàn bảng, actor key bằng \`COALESCE(auth_user_id,anonymous_id)\` sau namespace có bao nhiêu nhãn? Sau stitching có điều kiện đúng bốn login trong từng session, còn bao nhiêu? Hai con số có nói chính xác số người thật không?

### Bài 10 — Một event có thể dùng nhiều metric

B4 được tạo bởi U1 trong account K3 trên D-B, anonymous N03. Hãy cho biết event B4 sẽ đóng góp thế nào vào: booking count, converted authenticated users, active accounts và active devices. Khi nào đếm B4 nhiều lần là lỗi?

### Bài 11 — SQL aggregate

Viết hai SQL query đếm booking theo \`auth_user_id\` và theo \`active_account_id\` từ event \`booking_completed\`. Dự đoán kết quả. Nêu lý do dùng \`COUNT(DISTINCT booking_id)\`.

### Bài 12 — Membership join nguy hiểm

U1 có membership K1 và K3. Một analyst JOIN mọi event U1 với cả hai membership rồi \`COUNT(*)\` theo account. Sai ở đâu? Hãy đề xuất nguồn và điều kiện join phù hợp.

### Bài 13 — Event trùng và nhận muộn

Giả sử E13 bị gửi retry hai lần với **cùng event_id**, còn một event khác tạo ra hai bản ghi \`booking_completed\` cho **cùng booking_id**.

1. Dedup event với khóa nào?
2. Dedup booking với khóa nào?
3. Nếu E13 đến pipeline sau E14 logout, phải ưu tiên event_ts hay received_at khi xác định account bối cảnh?

### Bài 14 — Khác nhau giữa stitching và attribution

Một click campaign trước login được ghi \`N03\`, sau login U1 có booking trong S03.

Một bằng chứng login có thể giúp gì? Việc nối identity có đủ để khẳng định campaign **gây ra** booking không? Cần thêm quy tắc nào?

### Bài 15 — A/B test qua nhiều thiết bị và account

U1 dùng D-A và D-B; U1 còn thao tác cho K1 và K3.

1. Nếu randomize theo device_id, rủi ro nào xuất hiện?
2. Nếu randomize theo account_id, rủi ro nào khác?
3. Muốn đo tác động tới user đã xác thực, khóa assignment nào có thể phù hợp hơn?
4. Vì sao vẫn cần kiểm tra interference?

### Bài 16 — Data quality

Đề xuất ít nhất sáu kiểm tra tự động để tránh báo cáo sai identity. Phân biệt kiểm tra **trùng sự kiện**, **vòng đời auth**, **account ownership**, **consent**, **schema/version** và **late arrival**.

### Bài 17 — Python end-to-end

Chạy các khối Python mục 8–10:

1. Xác nhận 21 dòng, 4 devices, 6 anonymous contexts, 3 users, 3 accounts.
2. Kiểm tra D-A có hai user và U1 có hai devices.
3. Kiểm tra U1 có ba booking, K1 có ba booking.
4. Đếm actor keys trước và sau stitching có điều kiện.
5. Xác nhận N04/N06 không bị tự nối vào U1.

### Bài 18 — R end-to-end

Chạy hai khối base R mục 14. Đối soát số event, identity counts, booking counts và actor key trước/sau. Vì sao không cần random seed trong ví dụ này?

### Bài 19 — Viết metric contract

Hãy viết một định nghĩa chính thức cho:

> “Monthly active authenticated users có booking”.

Phải nêu unit, action, kỳ thời gian, timezone, cách dedup, anonymous users có tính không, source và điều kiện trạng thái booking.

### Bài 20 — Khuyến nghị kinh doanh

Một dashboard báo “6 users, 5 bookings trong buổi sáng” vì dùng \`anonymous_id\` làm khóa user. Hãy viết 5–7 câu giải thích tại sao cách gọi có thể sai, số nào đã biết chắc trong dữ liệu mẫu, số nào không thể biết, cần chỉnh tracking plan ra sao trước khi dùng cho retention và A/B testing.

### Gợi ý tự đối chiếu

1. **Bài 1:** device_id là client/installation context; anonymous_id là visitor context có vòng đời riêng; auth_user_id là principal đã xác thực; account_id là tài khoản nghiệp vụ. Một người có thể có nhiều device/anonymous IDs, một device có nhiều user và một account có nhiều thành viên.
2. **Bài 2:** **21 event, 4 device, 6 anonymous, 3 authenticated user, 3 account, 6 session, 5 booking**. Các count không cùng đơn vị, không được tự gọi là số người thật.
3. **Bài 3:** D-A có **U1 và U2**. Gán theo user cuối U2 sẽ làm E03–E05 của U1 bị ghi nhầm; E01–E02 cũng không được tự xem là U2.
4. **Bài 4:** U1 trên **D-A và D-B**. Nếu đếm device như user, U1 đóng góp hai device contexts, không phải hai người.
5. **Bài 5:** B3 thuộc **K1** (E11), B4 thuộc **K3** (E13). Phải dùng account tại event time hoặc owner_account_id của booking ledger, không dùng trạng thái hiện tại.
6. **Bài 6:** K1 có **U1 và U3**, với **ba booking B1, B3, B5**. Hai user có booking không bằng ba booking.
7. **Bài 7:** E03/E04 có U1; E01/E02 không. Actor key chưa stitch có **anon:N01 và user:U1**. Chỉ nối trước login nếu cùng session, bằng chứng login, quyền xử lý và không chia sẻ session; không nối mọi event D-A vì U2 cũng dùng thiết bị.
8. **Bài 8:** **Không** gán E15 cho U1. Sau logout đã clear auth và rotate N04/S04; giữ event dưới ngữ cảnh ẩn danh, không tự nhập vào hành vi U1.
9. **Bài 9:** Trước stitch **9 nhãn kỹ thuật** (3 user+6 anon); sau quy tắc minh họa **5 actor keys** (3 user+N04+N06). **Không** phải bằng chứng có chính xác 5 người thật.
10. **Bài 10:** B4 đóng góp **một** booking ID, có thể là hành vi của user **U1**, thuộc account **K3**, thiết bị **D-B**. Không cộng event này thành hai booking chỉ vì user có hai account; các count distinct khác nhau phải theo đúng grain.
11. **Bài 11:** Theo user **U1=3,U2=1,U3=1**; theo account **K1=3,K2=1,K3=1**. Distinct booking_id chống retry/dòng lặp của cùng booking.
12. **Bài 12:** JOIN user→mọi membership tạo fan-out và sai account ownership. Ưu tiên **ledger booking.owner_account_id**; nếu kiểm tra membership, join đúng user, account và khoảng hiệu lực theo event_ts.
13. **Bài 13:** Dedup retry bằng **event_id**; dedup nghiệp vụ bằng **booking_id** và nguồn trạng thái chuẩn. Dùng **event_ts/ledger timestamp** cho bối cảnh, đồng thời quản lý lateness bằng received_at, không lấy account sau logout.
14. **Bài 14:** Login có thể tạo bằng chứng liên hệ N03→U1 trong S03, nếu policy cho phép. Nó **không chứng minh campaign gây booking**; attribution cần cửa sổ, rule credit và thiết kế causal nếu muốn nói tác động.
15. **Bài 15:** Randomize theo device có thể cho U1 thấy hai arm; theo account có thể có cross-account exposure. Với user-level estimand có thể gán ổn định theo **user_id**, nhưng vẫn phải xét tài nguyên chung và interference.
16. **Bài 16:** Ví dụ kiểm tra duplicate event_id, \`booking_completed\` thiếu booking/account, login_success thiếu user_id, session+anon liên hệ nhiều principal, auth còn sau logout, account owner khác ledger, consent thiếu/không được phép, tăng ID reset theo version, received_at lag, schema drift.
17. **Bài 17:** Kết quả chính **21/4/6/3/3/6/5**, D-A hai user, U1 hai devices và ba booking, K1 ba booking; actor keys **9 → 5**; E15 giữ \`anon:N04\`, E19 giữ \`anon:N06\`.
18. **Bài 18:** R tái tạo cùng bảng xác định; **không sinh ngẫu nhiên**, nên seed không ảnh hưởng. Các count và nhãn trước/sau bằng Python khi cùng quy tắc.
19. **Bài 19:** Ví dụ: “Trong tháng UTC, đếm **distinct auth_user_id** đã xác thực, có ít nhất một \`booking_id\` trạng thái **completed** từ ledger trong kỳ, dedup booking_id; không tính anonymous-only, dùng quyền/ownership và mốc thời gian đã định, có schema/source version.”
20. **Bài 20:** “Con số 6 là **anonymous contexts**, không chứng minh có sáu người. Bộ dữ liệu có 4 device contexts, 3 principal xác thực, 3 account và 5 booking đã hoàn tất. Một máy dùng chung có hai user, một user có hai thiết bị và hai account, nên các mẫu số không thay thế nhau. Liên kết pre-login chỉ thực hiện khi có bằng chứng trong đúng phiên và quyền xử lý; N04/N06 vẫn chưa xác thực. Cần tracking plan quy định t0, session/logout, account context, nguồn booking, dedup và version resolver. Trước khi dùng KPI cho retention/A-B, cần kiểm tra identity cross-device, consent và đơn vị randomization.”

## Kết luận

**Mã thiết bị, mã ẩn danh, mã người dùng và mã tài khoản phản ánh bốn lớp thực thể khác nhau, không thể đổi tên cho nhau chỉ vì chúng cùng xuất hiện trong event log.** Trong ví dụ giả lập, có **4 thiết bị, 6 ngữ cảnh ẩn danh, 3 principal đã xác thực, 3 tài khoản và 5 booking**. Những con số này đều đúng theo định nghĩa của chúng; không con số nào tự trả lời chính xác “có bao nhiêu người thật”.

Đối với DATA_ANALYTICS, hãy bắt đầu từ **câu hỏi kinh doanh và grain**, dùng raw event với ID/timestamp đúng, tách \`assignment/exposure\` nếu đo thử nghiệm, gắn **active account tại event time**, deduplicate event và booking, và chỉ thực hiện stitching khi có **bằng chứng, phạm vi thời gian, quyền xử lý và phiên bản resolver** rõ ràng. Dùng Python, R hoặc SQL để đối soát số lượng theo từng lớp ID và kiểm tra các trường hợp chia sẻ thiết bị, nhiều thiết bị, nhiều account. Một tracking plan quản trị tốt giúp funnel, retention, phân khúc và A/B test trở thành **khuyến nghị kinh doanh có căn cứ**, thay vì những biểu đồ “unique users” đúng cú pháp nhưng sai đơn vị.
