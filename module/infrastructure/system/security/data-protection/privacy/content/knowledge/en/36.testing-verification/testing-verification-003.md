# Kiểm thử thông báo và lựa chọn trong bảo vệ quyền riêng tư

> **Chương:** Kiểm thử và xác minh  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thông báo quyền riêng tư (privacy notice)**, **đồng ý (consent)**, **lựa chọn tùy chọn (preference)** và **yêu cầu thực hiện quyền của chủ thể dữ liệu**.
2. Xây dựng tiêu chí kiểm thử để xác minh **nội dung thông báo, thời điểm hiển thị, khả năng hiểu, khả năng truy cập và tính nhất quán với xử lý thực tế**.
3. Kiểm tra vòng đời lựa chọn: **chưa quyết định, đồng ý, từ chối, đồng ý theo từng mục đích, thay đổi, rút lại và hết hiệu lực**.
4. Chứng minh rằng lựa chọn có hiệu lực trong **ứng dụng, API, hệ thống backend, job nền và dịch vụ bên thứ ba**, chứ không chỉ thay đổi một nút gạt trên giao diện.
5. Thiết kế kiểm thử cho các trường hợp khó: người dùng chưa đăng nhập, nhiều thiết bị, sai phiên bản, mất mạng, lỗi đồng bộ, trẻ em và thay đổi mục đích xử lý.
6. Thu thập bằng chứng QA có thể kiểm toán nhưng **không tự làm lộ thông tin cá nhân** qua log, screenshot hay file HAR.

## 2. Thông báo và lựa chọn là hai khía cạnh liên quan nhưng khác nhau

**Thông báo quyền riêng tư** giúp người dùng hiểu tổ chức xử lý dữ liệu gì, vì sao, trên cơ sở nào, chia sẻ cho ai, lưu bao lâu, thực hiện quyền ra sao và liên hệ ở đâu, theo nghĩa vụ áp dụng. **Lựa chọn** là khả năng người dùng quyết định hoặc thể hiện một mong muốn liên quan tới hoạt động xử lý được thiết kế cho họ, ví dụ cho phép một mục đích tùy chọn hoặc từ chối một hình thức sử dụng dữ liệu.

Không phải mọi hoạt động xử lý đều dựa trên **consent**. Trong các hệ thống và khu vực pháp lý khác nhau, có hoạt động dựa trên căn cứ khác. Vì vậy:

- Không mặc định mỗi thao tác xử lý cần một nút “Đồng ý”.
- Không coi việc người dùng đọc một thông báo là bằng chứng họ đã đồng ý.
- Không coi quyền truy cập camera/vị trí do hệ điều hành cấp là đồng ý cho mọi mục đích xử lý và chia sẻ sau đó.
- Không coi một tùy chọn giao diện là quyền phủ quyết đối với mọi nghĩa vụ xử lý bắt buộc; cần phân biệt quyền lựa chọn được cung cấp với quy định pháp lý áp dụng.
- Không thiết kế thông báo như cách **che giấu** một xử lý đã bắt đầu trước đó.

**Mục tiêu kiểm thử:** cả nội dung *người dùng được biết* và hành vi *hệ thống thực sự thực hiện* phải khớp nhau, trong đúng phiên bản, mục đích và điều kiện của người đó.

### 2.1. Ví dụ phân biệt

| Giao diện | Người dùng được hiểu điều gì? | Điều cần kiểm thử |
|---|---|---|
| Thông báo khi đăng ký tài khoản | Vì sao ứng dụng cần email, ai nhận dữ liệu và lưu bao lâu | Có hiển thị hoặc liên kết đúng phiên bản thông báo trước thời điểm phù hợp? Nội dung phản ánh luồng thực tế? |
| Lựa chọn nhận email marketing | Có thể cho phép hoặc không nhận nội dung quảng bá tùy chọn | Từ chối có được lưu và thực thi trên hệ thống gửi email không? |
| Quyền vị trí của điện thoại | Hệ điều hành cho ứng dụng dùng API định vị trong phạm vi nhất định | Dữ liệu vị trí được xử lý đúng mục đích đã giải thích hay bị đưa thêm vào analytics? |
| Trang cài đặt quyền riêng tư | Có thể xem và thay đổi những lựa chọn liên quan | Các lựa chọn còn hiệu lực có được phản ánh chính xác và thực thi khi thay đổi? |
| Yêu cầu xóa dữ liệu | Người dùng yêu cầu tổ chức xử lý dữ liệu theo quyền được áp dụng | Có quy trình xác thực và xử lý yêu cầu theo thời hạn và ngoại lệ hợp lệ, không chỉ tắt một toggle? |

## 3. Tạo danh mục “mục đích — dữ liệu — thông báo — lựa chọn — hệ thống”

Trước khi kiểm thử giao diện, cần biết **hành vi thực tế mà giao diện đại diện**. Một bảng ánh xạ là nền tảng của test plan.

| Mục đích | Dữ liệu | Thông báo ở đâu? | Lựa chọn/điều kiện | Nơi phải thực thi |
|---|---|---|---|---|
| Vận hành tài khoản | Email, mã tài khoản, lịch sử truy cập cần thiết | Khi đăng ký và chính sách riêng tư | Theo cơ sở xử lý được xác định; không tự giả định phụ thuộc vào marketing consent | Identity, profile, log bảo mật |
| Analytics tùy chọn | Event tương tác, ID phân tích | Banner/cài đặt hoặc thông báo theo ngữ cảnh | Theo lựa chọn phù hợp khi cơ chế yêu cầu đồng ý | SDK, web/mobile, collector, backend |
| Marketing tùy chọn | Email/điện thoại, nhóm tiếp thị | Biểu mẫu đăng ký/cài đặt | Cho phép, từ chối, rút lại theo quy định áp dụng | CRM, email/SMS provider, job campaign |
| Định vị để tìm cửa hàng | Vị trí gần đúng hoặc điểm người dùng chọn | Ngay trước khi dùng tính năng | Quyền hệ điều hành và điều kiện xử lý theo mục đích | Ứng dụng di động, API bản đồ, cache |
| Chia sẻ hồ sơ cho đối tác | Trường dữ liệu và bên nhận được mô tả | Thông báo theo ngữ cảnh và chính sách | Quyết định/phê duyệt theo cơ sở pháp lý và tính năng | API xuất, job nền, quyền bên nhận |
| Thông báo dịch vụ | Kênh liên lạc cần thiết | Quy trình tài khoản và thông báo | Phân biệt thông báo cần cho dịch vụ với quảng cáo | Notification service, provider |

Danh mục phải gắn **owner** cho từng mục đích. Nếu QA không thể xác định SDK hoặc job nào thuộc mục đích nào, không thể kết luận rằng lựa chọn đã được thực thi đầy đủ.

### 3.1. Đặt câu hỏi về tính tương xứng

Một thông báo có thể đầy đủ câu chữ nhưng vẫn mô tả hoạt động thu thập quá rộng. Kiểm thử quyền riêng tư không chỉ xác minh **“có câu này trong văn bản”**, mà còn ghi nhận vấn đề nếu mục đích, dữ liệu hoặc chia sẻ không nhất quán với nguyên tắc giảm thu thập và Privacy by Design.

## 4. Kiểm thử chất lượng nội dung thông báo

Một thông báo cần được đánh giá cả **tính đúng, đủ và dễ hiểu**. Danh sách dưới đây là khung kiểm thử tham khảo; danh mục pháp lý bắt buộc phụ thuộc khu vực, vai trò tổ chức và hoạt động xử lý.

| Nội dung | Câu hỏi của người kiểm thử | Ví dụ phát hiện lỗi |
|---|---|---|
| **Danh tính/đầu mối liên hệ** | Người dùng biết tổ chức chịu trách nhiệm và cách liên hệ không? | Mẫu thông báo còn tên công ty cũ |
| **Mục đích** | Mỗi mục đích đủ cụ thể để phân biệt không? | Chỉ ghi “cải thiện trải nghiệm” nhưng thực tế lập hồ sơ quảng cáo |
| **Loại dữ liệu** | Thông báo có phản ánh trường đang thu thập và dữ liệu suy luận không? | Nêu email nhưng không nói đến lịch sử vị trí |
| **Căn cứ/điều kiện xử lý** | Có giải thích chính xác trong phạm vi yêu cầu pháp lý không? | Gắn nhãn mọi xử lý là “đã đồng ý” dù không hề có lựa chọn |
| **Bên nhận và chia sẻ** | Có nêu các nhóm bên nhận và việc chuyển dữ liệu tương ứng? | SDK đối tác mới nhận dữ liệu nhưng thông báo không cập nhật |
| **Thời hạn lưu** | Có giải thích thời hạn hoặc tiêu chí xác định thời hạn theo nghĩa vụ? | Ghi “chỉ lưu khi cần” trong khi job lưu vô hạn |
| **Quyền của cá nhân** | Có chỉ dẫn cách thực hiện quyền và các điều kiện/ngoại lệ không? | Trang hướng dẫn xóa đã bị bỏ nhưng thông báo còn liên kết tới |
| **Thông tin bổ sung theo bối cảnh** | Có yêu cầu về chuyển dữ liệu, quyết định tự động, nguồn thu thập gián tiếp hoặc quyền khiếu nại không? | Nguồn dữ liệu từ đối tác không được giải thích khi luật yêu cầu |

**Không đánh dấu PASS** chỉ vì tìm thấy từ khóa “privacy”, “chúng tôi coi trọng dữ liệu” hoặc một liên kết hoạt động. Cần so sánh nội dung với **data flow và cấu hình thực tế**.

### 4.1. Tránh diễn đạt gây hiểu lầm

Ví dụ hai cách viết:

~~~text
Mơ hồ:
"Chúng tôi có thể dùng thông tin để nâng cao dịch vụ."

Cụ thể hơn:
"Nếu bạn bật Phân tích sử dụng, chúng tôi thu thập các sự kiện
xem trang và tương tác sản phẩm để hiểu tính năng được sử dụng.
Bạn có thể tắt mục này trong Cài đặt quyền riêng tư."
~~~

Văn bản thứ hai **chỉ đúng nếu sản phẩm thực sự hoạt động như mô tả**. Nếu SDK vẫn phát sự kiện sau khi người dùng tắt mục, bài kiểm thử phải FAIL dù ngôn ngữ rất rõ.

### 4.2. Thử trên dữ liệu và nhóm người phù hợp

Thông báo phải dễ hiểu với đối tượng sử dụng, kể cả trẻ em khi dịch vụ hướng tới trẻ và luật áp dụng đòi hỏi cách trình bày phù hợp. Với thông tin sức khỏe hoặc tài chính nhạy cảm, thử xem người không có chuyên môn có hiểu được bên nhận, mục đích và hệ quả không.

## 5. Kiểm thử thời điểm và vị trí xuất hiện của thông báo

Một thông báo đúng nội dung nhưng xuất hiện **sau khi dữ liệu đã được xử lý** có thể không đạt yêu cầu minh bạch hoặc lựa chọn liên quan.

Cần xác định các thời điểm cụ thể:

1. **Lần đầu thu thập:** Người dùng được biết thông tin cần thiết trước hoặc tại thời điểm phù hợp theo nghĩa vụ áp dụng.
2. **Tính năng nhạy cảm theo ngữ cảnh:** Trước khi bật vị trí, tải danh bạ, ghi âm hoặc dùng dữ liệu cho mục đích mới.
3. **Thay đổi mục đích hoặc bên nhận:** Nội dung được cập nhật và cơ chế lựa chọn/đánh giá lại được thực hiện khi cần.
4. **Người dùng quay lại:** Có thể truy cập thông báo hiện hành và lịch sử hoặc bản tóm tắt thay đổi nếu thiết kế yêu cầu.
5. **Đường vào khác:** Đăng ký qua web, mobile, SSO, deep link, landing page, kiosk, nội dung nhúng, khách mời.
6. **Dữ liệu nhận gián tiếp:** Hệ thống có cơ chế thông báo đúng theo quy tắc và điều kiện áp dụng khi nhận dữ liệu từ nguồn khác.

### 5.1. Ví dụ lỗi race condition

~~~text
00:00.000 Người dùng mở trang đăng ký
00:00.100 SDK analytics gửi event kèm định danh
00:00.400 Banner thông báo/consent xuất hiện
00:04.000 Người dùng chọn "Từ chối"
~~~

Nếu hoạt động analytics thuộc loại phải chờ lựa chọn, việc banner xuất hiện ở 00:00.400 **không khắc phục được** event đã gửi ở 00:00.100. Cần ghi Network từ trước khi điều hướng và kiểm thử các script chạy sớm, bất đồng bộ và trong nền.

### 5.2. Dùng thông báo nhiều lớp

Một cách thiết kế thường hữu ích là **lớp tóm tắt dễ hiểu tại tác vụ** và **liên kết tới thông báo chi tiết**. Kiểm thử cả hai: lớp tóm tắt có nêu mục đích thực sự không, liên kết có hoạt động không, bản đầy đủ có tương ứng không và người dùng có thể quay lại lựa chọn không.

## 6. Kiểm thử lựa chọn: định nghĩa trạng thái trước khi viết test

Các trạng thái lựa chọn nên được mô hình hóa rõ thay vì một biến boolean tùy tiện.

| Trạng thái | Ý nghĩa minh họa | Hành vi cần kiểm thử |
|---|---|---|
| **Chưa quyết định** (`undecided`) | Chưa có lựa chọn hợp lệ/hiện hành cho mục đích được yêu cầu | Không tự coi là đồng ý; áp dụng trạng thái mặc định theo quy tắc và pháp luật |
| **Đồng ý** (`granted`) | Đã có hành động chấp thuận hợp lệ trong phạm vi xác định | Chỉ hoạt động tương ứng được kích hoạt; không mở rộng mục đích |
| **Từ chối** (`denied`) | Đã từ chối hoặc không cho phép mục đích tùy chọn | Không phát sinh hoạt động thuộc mục đích đó trái điều kiện áp dụng |
| **Rút lại** (`withdrawn`) | Đã cho phép trước đây và sau đó rút lại | Ngừng xử lý tương lai thuộc phạm vi; xử lý dữ liệu cũ theo nghĩa vụ riêng |
| **Hết hiệu lực/cần quyết định lại** (`expired`) | Bản ghi lựa chọn không còn hợp lệ theo quy tắc áp dụng | Không tự phục hồi `granted` từ trạng thái không rõ |
| **Không áp dụng** (`not_applicable`) | Mục đích hoặc lựa chọn không thuộc ngữ cảnh người dùng hiện tại | Tránh hiển thị toggle gây hiểu nhầm hoặc thực thi sai |

Đây là **mô hình kỹ thuật minh họa**, không phải bộ trạng thái pháp lý toàn cầu. Trường hợp xử lý dựa trên căn cứ khác consent cần được mô hình riêng, tránh bắt buộc lựa chọn “đồng ý” mà người dùng thực chất không có.

### 6.1. Không gộp mọi mục đích thành một lựa chọn

Nếu sản phẩm cung cấp lựa chọn riêng cho analytics và marketing, hệ thống phải lưu và thực thi **từng mục đích**. Chấp nhận analytics không thể mặc nhiên bật remarketing hoặc đồng ý nhận tin nhắn.

### 6.2. Hành động có thật, không phải giả định

Trong các ngữ cảnh yêu cầu consent hợp lệ, cần đánh giá hành động lựa chọn: có rõ ràng, tự nguyện, cụ thể, được thông tin đầy đủ và thể hiện hành vi chấp thuận theo luật áp dụng không. Một ô đã tích sẵn, nút “Tiếp tục” mơ hồ hoặc thao tác cuộn trang không tự động là bằng chứng đồng ý hợp lệ.

## 7. Kiểm thử công bằng trong thiết kế lựa chọn

Những yếu tố giao diện có thể làm một lựa chọn về hình thức tồn tại nhưng trên thực tế khó sử dụng.

| Tình huống | Lỗi cần phát hiện | Kiểm tra gợi ý |
|---|---|---|
| **Chấp nhận dễ, từ chối khó** | “Đồng ý tất cả” một click nhưng từ chối bị giấu qua nhiều tầng khó tìm | So sánh khả năng tìm thấy, số bước và tính rõ ràng của hai luồng theo quy tắc áp dụng |
| **Mặc định bật mục đích tùy chọn** | Checkbox/toggle đã chọn mà không có căn cứ | Thử phiên sạch; kiểm tra trạng thái mặc định và dữ liệu thực gửi |
| **Nút từ chối biến mất** | Chỉ hiện “Đồng ý” hoặc “Tiếp tục” | Kiểm tra đủ các lựa chọn mà thiết kế và luật áp dụng yêu cầu |
| **Thông báo gây áp lực** | “Bạn làm hại trải nghiệm của mình nếu từ chối” | Rà soát ngôn ngữ gây hiểu lầm, gây sợ hoặc tạo áp lực không hợp lý |
| **Đổi ý khó hơn đồng ý** | Không thể mở lại cài đặt hoặc quy trình rút lại quá phức tạp | Đo khả năng tìm thấy, thời gian và bước rút lại; xác minh hiệu lực kỹ thuật |
| **Toggle giả** | Giao diện thay đổi nhưng trạng thái backend/SDK không đổi | Kiểm tra request, job nền và phía vendor |
| **Mục đích bị gộp** | Đồng ý nhận bản tin kéo theo chia sẻ dữ liệu cho đối tác quảng cáo | Kiểm thử lựa chọn riêng và luồng dữ liệu tương ứng |
| **Ngôn ngữ không rõ** | “Tối ưu nâng cao” không nói đến lập hồ sơ hoặc marketing | Thử khả năng hiểu và đối chiếu nội dung với mục đích thực |

**Lưu ý:** Tiêu chí pháp lý về vị trí nút, cách thể hiện, điều kiện của consent và yêu cầu tương đương giữa các thao tác có thể khác nhau. QA cần dùng tiêu chí đã được privacy/pháp chế xác định cho thị trường, không tự tuyên bố một mẫu giao diện tuân thủ toàn cầu.

## 8. Luồng kỹ thuật từ lựa chọn đến hành vi xử lý

Một hệ thống có nhiều thành phần cần bảo đảm **ý định của người dùng được truyền, lưu và áp dụng nhất quán**.

~~~mermaid
flowchart TD
    A["Người dùng xem thông báo và chọn theo mục đích"] --> B["UI kiểm tra lựa chọn và phản hồi rõ ràng"]
    B --> C["API lưu bản ghi theo phạm vi, phiên bản và thời điểm"]
    C --> D["Nguồn trạng thái lựa chọn có thẩm quyền"]
    D --> E["Ứng dụng/web và SDK tùy chọn"]
    D --> F["Backend/API và job nền"]
    D --> G["Hệ thống thông báo, CRM và đối tác được phép"]
    E --> H["Thu thập/gửi dữ liệu đúng lựa chọn"]
    F --> H
    G --> H
    H --> I["Audit sự kiện tối thiểu, không ghi PII thừa"]
    D --> J["Người dùng sửa, rút lại hoặc hết hiệu lực"]
    J --> K["Lan truyền thay đổi, vô hiệu hóa tác vụ tương ứng"]
    K --> E
    K --> F
    K --> G
~~~

**Nguồn trạng thái có thẩm quyền** (source of truth) phải được xác định rõ trong thiết kế. Chỉ lưu một biến `localStorage` không đủ để quản lý các job phía máy chủ đã lên lịch hoặc nhà cung cấp email đã nhận danh sách. Ngược lại, chỉ kiểm tra bảng backend cũng không đủ để chứng minh SDK trên thiết bị đã ngừng gửi event.

### 8.1. Những điểm cần kiểm thử

1. **Giao diện:** Trạng thái hiển thị đúng trạng thái hiệu lực, không chỉ giá trị click gần nhất.
2. **API:** Quyền thay đổi thuộc đúng tài khoản/chủ thể, đúng mục đích và phiên bản.
3. **Lưu trữ:** Bản ghi có thể truy vết quyết định mà không ghi thông tin thừa.
4. **SDK/client:** Không khởi tạo hoặc dùng tính năng tùy chọn khi chưa có điều kiện hợp lệ.
5. **Backend/queue:** Kiểm tra lựa chọn ở thời điểm thực thi hoạt động, không chỉ tại lúc xếp hàng.
6. **Bên thứ ba:** Cập nhật tùy chọn và quy trình ngừng/chặn hoạt động tới nhà cung cấp phù hợp.
7. **Chuyển phiên và thiết bị:** Quy tắc đồng bộ rõ, không lộ lựa chọn hoặc dữ liệu của tài khoản khác.

### 8.2. Tối thiểu hóa bằng chứng consent

Có thể cần giữ bằng chứng để chứng minh một lựa chọn được đưa ra. Nhưng bản ghi **không cần** kèm địa chỉ IP chính xác, user-agent đầy đủ và nội dung form riêng tư nếu các trường đó không cần theo mục đích và nghĩa vụ.

Ví dụ cấu trúc minh họa:

~~~json
{
  "preference_record_id": "pref-demo-001",
  "purpose": "analytics",
  "state": "denied",
  "notice_version": "privacy-2026-11",
  "choice_ui_version": "settings-v3",
  "occurred_at_utc": "2026-11-30T09:30:00Z",
  "source": "web-settings",
  "actor_reference": "internal-restricted-ref"
}
~~~

Đây không phải mẫu dữ liệu pháp lý bắt buộc. `actor_reference` vẫn có thể liên kết đến người thật; cần kiểm soát quyền, thời hạn lưu và cơ chế thực hiện quyền khi áp dụng.

## 9. Ma trận kiểm thử cốt lõi cho thông báo và lựa chọn

| Test ID | Trạng thái và thao tác | Kỳ vọng quan trọng |
|---|---|---|
| **N-01** | Người dùng mới mở luồng thu thập lần đầu | Có thông báo đúng thời điểm và phiên bản, liên kết hoạt động, nội dung phù hợp nguồn dữ liệu |
| **N-02** | Người dùng vào bằng deep link/SSO/mobile | Không bỏ qua thông báo bắt buộc vì đường vào khác |
| **N-03** | Đổi ngôn ngữ, phóng to, dùng trình đọc màn hình | Nội dung và lựa chọn có thể hiểu, tìm thấy, thao tác bằng trợ năng |
| **N-04** | Thêm mục đích hoặc vendor mới | Thông báo và lựa chọn được đánh giá/cập nhật trước khi dùng dữ liệu theo cách mới |
| **C-01** | Phiên sạch, chưa quyết định | Hoạt động tùy chọn thuộc diện cần chờ lựa chọn không tự được phép |
| **C-02** | Từ chối tất cả mục đích tùy chọn | Giao diện, API, SDK và backend cùng thực thi từ chối |
| **C-03** | Chỉ đồng ý analytics, từ chối marketing | Có thể chạy analytics trong phạm vi cho phép; marketing không bị bật theo |
| **C-04** | Đồng ý rồi thay đổi lựa chọn | Trạng thái hiệu lực cập nhật nhất quán, không còn gửi dữ liệu cho mục đích đã tắt |
| **C-05** | Rút lại khi có job đang chờ | Không có event mới bị gửi trái trạng thái hiệu lực sau khi thu hồi; xử lý dữ liệu cũ riêng |
| **C-06** | Reload, mở tab mới hoặc chuyển tài khoản | Không hồi sinh lựa chọn cũ trái quy tắc hoặc dùng nhầm trạng thái của người khác |
| **C-07** | Dữ liệu lựa chọn lỗi/hết hạn | Không biến lỗi parser hoặc thiếu dữ liệu thành đồng ý |
| **C-08** | API lưu thất bại, mạng mất | Không báo “đã lưu thành công” giả; không kích hoạt xử lý tùy chọn trước khi trạng thái hiệu lực hợp lệ |
| **C-09** | Truy cập endpoint của tài khoản khác | Server từ chối thay đổi/đọc tùy chọn trái quyền |
| **C-10** | Có xử lý qua vendor và server-side forwarding | Điều kiện lựa chọn được áp dụng trong tất cả các điểm truyền dữ liệu |
| **R-01** | Người dùng tìm “Cài đặt quyền riêng tư” | Có thể tìm và sử dụng luồng đổi/rút lại phù hợp |
| **R-02** | Người dùng yêu cầu xóa dữ liệu | Chuyển vào quy trình quyền dữ liệu riêng, không coi “tắt consent” là đã xóa |

Ma trận là **khung bắt đầu**. Test thực tế cần thêm loại sản phẩm, khu vực, phiên bản, mục đích và nhóm người áp dụng.

## 10. Kịch bản 1 — Thông báo đúng lúc, đủ và không gây hiểu nhầm

**Tình huống:** Ứng dụng tuyển dụng thu CV, email, số điện thoại và cho phép bật đề xuất công việc cá nhân hóa.

**Các bước kiểm thử:**

1. Mở luồng đăng ký bằng browser context mới, chưa có dữ liệu hoặc lựa chọn cũ.
2. Theo dõi thời điểm ứng dụng ghi hồ sơ, gọi SDK và gửi request.
3. Kiểm tra bản thông báo và phần giải thích theo ngữ cảnh tại bước tải CV: mục đích chính, bên nhận liên quan, lưu giữ và cách thực hiện quyền trong phạm vi luật áp dụng.
4. Kiểm tra phần đề xuất cá nhân hóa có được mô tả **riêng** nếu đó là mục đích lựa chọn riêng.
5. Chọn không bật tính năng cá nhân hóa và hoàn tất tác vụ tạo hồ sơ theo điều kiện của chức năng.
6. Xác minh dữ liệu CV không bị đưa vào luồng cá nhân hóa tùy chọn trái lựa chọn đã xác định.
7. Đối chiếu nội dung thông báo với sơ đồ luồng dữ liệu, endpoint, job nền và nhà cung cấp xử lý CV.

**PASS** chỉ khi nội dung, thời điểm và hành vi thực tế khớp nhau. **FAIL** nếu một SDK đã gửi CV hoặc hồ sơ phân tích trước khi điều kiện xử lý tương ứng được đáp ứng, kể cả khi banner thông báo sau đó hiển thị đúng.

### 10.1. Cập nhật nội dung không đồng nghĩa buộc mọi người đồng ý lại

Nếu chỉ sửa lỗi chính tả, cách xử lý có thể khác với việc thêm mục đích mới hoặc thay đổi bên nhận. Quy tắc yêu cầu lựa chọn mới cần dựa vào **bản chất thay đổi và nghĩa vụ áp dụng**, không chỉ việc số phiên bản thông báo tăng.

## 11. Kịch bản 2 — Từ chối, chọn từng mục đích và rút lại

**Tình huống:** Một nền tảng nội dung có nhóm analytics và email marketing tùy chọn.

### 11.1. Trước khi lựa chọn

- Dùng phiên sạch; ghi Network từ trước điều hướng và kiểm tra local/session storage theo chức năng.
- Không bấm banner; tạo một số tương tác cơ bản.
- Kiểm tra hoạt động thuộc mục đích phải chờ lựa chọn không tự thực thi.
- Không nhầm request tài nguyên thiết yếu với request thu thập hành vi tùy chọn: đánh giá host, payload và mục đích.

### 11.2. Từ chối và xác minh

- Chọn **“Từ chối”** trên giao diện.
- Kiểm tra trạng thái đã lưu ở backend và bản ghi minh chứng theo chính sách.
- Reload, điều hướng và xem liệu các SDK hoặc job tùy chọn bị chặn có tiếp tục chạy không.
- Kiểm tra chức năng thiết yếu vẫn hoạt động; không giả định phải khóa dịch vụ vì người dùng không tham gia marketing.

### 11.3. Chọn một phần

- Chỉ đồng ý analytics, giữ marketing bị từ chối.
- Xác minh event thuộc analytics phù hợp được phép, còn đồng bộ danh sách tới CRM quảng cáo hoặc gửi email marketing không tự bật.
- Đảo ngược lựa chọn nếu giao diện cung cấp, kiểm tra đúng luồng cho từng mục đích.

### 11.4. Rút lại

- Bắt đầu với lựa chọn đã đồng ý, phát sinh vài sự kiện giả và xác nhận chúng được xử lý trong phạm vi.
- Mở cài đặt, **rút lại** mục đích đó.
- Tạo thêm tương tác; kiểm tra không phát sinh xử lý mới trái với trạng thái đã rút lại.
- Thử tình huống có hàng đợi event trước đó, retry, tab ngủ và offline/online.
- Xác minh việc xử lý **dữ liệu đã thu trước khi rút lại** theo quy trình riêng và nghĩa vụ áp dụng.

**Cần phân biệt:** Trong khung pháp lý sử dụng consent, rút lại consent thường ảnh hưởng tới việc xử lý dựa trên consent sau thời điểm rút lại, nhưng không tự động làm cho xử lý đã hợp lệ trước đó trở thành bất hợp pháp hay đồng nghĩa phải xóa mọi bản ghi lập tức. Quyền xóa, lưu giữ bắt buộc và nghĩa vụ khác cần được xem xét riêng.

## 12. Kịch bản 3 — Lỗi mạng, đồng bộ chậm và lựa chọn cũ

Một trong những lỗi khó phát hiện là **UI cho biết đã từ chối, nhưng backend hoặc vendor vẫn chạy theo giá trị trước đó**.

### 12.1. Các trường hợp phải thử

| Tình huống | Lỗi dễ xảy ra | Tiêu chí chấp nhận |
|---|---|---|
| Mất mạng khi nhấn “Lưu” | Toggle đổi rồi hiển thị “Thành công” dù server chưa nhận | Giao diện phân biệt đang lưu, lưu thành công hoặc lỗi; không cấp thêm quyền trái trạng thái hiệu lực |
| Hai tab đổi lựa chọn gần nhau | Tab cũ ghi đè lựa chọn mới | Có chính sách nhất quán phiên bản/thứ tự; không tự khôi phục đồng ý ngoài dự kiến |
| Hai thiết bị cùng tài khoản | Thiết bị A rút lại, B tiếp tục SDK | Quy tắc đồng bộ được xác định, thời điểm hiệu lực và giới hạn độ trễ được kiểm thử |
| Backend xếp hàng gửi tin | Lệnh gửi tạo lúc còn đồng ý nhưng chạy sau rút lại | Worker kiểm tra điều kiện xử lý khi thực thi theo chính sách, không dựa vào bản chụp cũ |
| Lưu lựa chọn lỗi định dạng | Lỗi parse trả về `true` hoặc chấp nhận hết | Áp dụng trạng thái an toàn và yêu cầu xử lý theo quy tắc sản phẩm |
| Bản thông báo đã đổi | Chấp nhận mục đích cũ được dùng cho mục đích mới | Rà soát cần quyết định mới; không tự mở rộng phạm vi |
| Người dùng đăng xuất | Preference trong cache chuyển sang tài khoản kế tiếp | Không lẫn dữ liệu và trạng thái giữa người dùng |
| Vendor không phản hồi cập nhật | UI tưởng đã tắt hoàn toàn | Có cơ chế theo dõi, retry, đối soát và hạn chế hoạt động trước khi xác nhận theo thiết kế |

### 12.2. Phải xác định rõ “trạng thái có hiệu lực”

Một cách thiết kế là lưu lựa chọn ở hệ thống có thẩm quyền rồi phân phối đến các thành phần; tuy nhiên trạng thái **“đã lưu”**, **“đã đồng bộ”** và **“đã có hiệu lực ở nhà cung cấp”** có thể khác nhau. Giao diện không nên tự hứa rằng mọi xử lý đã dừng ở mọi nơi ngay lập tức nếu hệ thống không hỗ trợ điều đó.

Tổ chức cần định nghĩa và kiểm thử thời điểm hiệu lực phù hợp nghĩa vụ pháp lý; không dùng độ trễ kỹ thuật vô hạn để hợp thức hóa việc xử lý sau rút lại.

## 13. Mô hình hóa quyền lựa chọn trong API

Mẫu sau minh họa quy tắc **không coi giá trị thiếu là được phép**. Nó chỉ dùng cho mục đích tùy chọn có yêu cầu trạng thái `granted`, không dùng thay logic cơ sở xử lý pháp lý.

~~~ts
type PreferenceState = "undecided" | "granted" | "denied" | "withdrawn";

type Purpose = "analytics" | "marketing";

type StoredChoice = {
  actorId: string;               // Chỉ tồn tại trong thành phần được phân quyền
  purpose: Purpose;
  state: PreferenceState;
  noticeVersion: string;
  revision: number;              // Dùng để kiểm soát ghi đè từ yêu cầu cũ
  updatedAt: string;
};

function canRunOptionalPurpose(
  purpose: Purpose,
  choices: Partial<Record<Purpose, StoredChoice>>,
  expectedNoticeVersion: string
): boolean {
  const choice = choices[purpose];
  if (!choice) return false;

  // Kiểm tra mục đích, trạng thái và phạm vi phiên bản đang áp dụng.
  return (
    choice.purpose === purpose &&
    choice.state === "granted" &&
    choice.noticeVersion === expectedNoticeVersion
  );
}

// Ví dụ: không có quyết định hiện hành thì không khởi tạo marketing.
const allowed = canRunOptionalPurpose("marketing", {}, "privacy-2026-11");
// allowed === false
~~~

**Giới hạn của ví dụ:**

- Version bằng nhau chỉ là một chính sách minh họa; không phải mọi thay đổi câu chữ đều làm consent cũ vô hiệu và không thể chỉ dựa vào string version để đánh giá phạm vi pháp lý.
- Cần xác thực người dùng, kiểm tra quyền sửa lựa chọn, phân tách tenant, validation runtime và giao dịch nhất quán.
- `revision` phải được xử lý tại backend, ví dụ bằng kiểm tra phiên bản hoặc điều kiện cập nhật nguyên tử, để ngăn request cũ ghi đè.
- Worker và vendor phải được kiểm tra theo quy tắc xử lý thực sự, không chỉ dựa vào dữ liệu browser.
- Không ghi `actorId`, token hoặc toàn bộ object lựa chọn vào log truy cập không cần thiết.

### 13.1. Cổng kiểm tra ở worker

Một job marketing tạo trước khi người dùng rút lại không nên được phép gửi chỉ vì message cũ ghi `marketingAllowed: true`. Worker cần lấy hoặc kiểm tra **trạng thái hiệu lực mới nhất phù hợp** ngay trước khi thực hiện hoạt động có rủi ro. Nếu kiểm tra lỗi, phải có chính sách xử lý an toàn và cơ chế retry hợp lý, tránh “thử lại bằng đồng ý cũ”.

## 14. Kiểm thử tự động với Playwright

Kiểm thử tự động giúp phát hiện hồi quy khi thay banner, đổi luồng đăng ký, thêm SDK hoặc sửa preference center. Đoạn dưới đây là **ví dụ TypeScript cho môi trường thử nghiệm hư cấu**; ứng dụng cần có các selector/endpoint và cơ chế tín hiệu hoàn tất tương ứng.

~~~ts
import { test, expect } from "@playwright/test";

test("từ chối marketing được lưu và có hiệu lực", async ({ browser }) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });
  const page = await context.newPage();

  // Thu dấu vết từ trước khi tải trang.
  const optionalRequests: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.hostname === "ads.vendor.example") {
      optionalRequests.push(url.pathname);
    }
  });

  await page.goto("http://localhost:3000/privacy-settings");
  await expect(page.getByRole("heading", { name: /quyền riêng tư/i }))
    .toBeVisible();

  // Giả định môi trường test có tài khoản thử và API theo contract.
  const save = page.waitForResponse(
    (response) =>
      response.url().includes("/api/preferences/marketing") &&
      response.request().method() === "PUT"
  );

  await page.getByTestId("marketing-deny").click();
  const result = await save;

  expect(result.ok()).toBeTruthy();
  expect(result.request().postDataJSON()).toMatchObject({
    state: "denied"
  });

  // Marker của ứng dụng thể hiện đã nhận trạng thái hiệu lực,
  // không chỉ toggle đổi màu.
  await expect(page.getByTestId("marketing-effective-state"))
    .toHaveText("denied");

  // Tương tác kích hoạt được mọi job thử nghiệm theo thiết kế
  // rồi đợi tín hiệu ổn định trước khi khẳng định không có request.
  await page.getByTestId("test-activity-trigger").click();
  await expect(page.getByTestId("test-activity-complete")).toBeVisible();

  expect(optionalRequests).toEqual([]);
  await context.close();
});
~~~

### 14.1. Vì sao không thể chỉ dùng kiểm thử này?

Mẫu minh họa chưa bao phủ:

- Request của service worker, iframe hoặc job backend không xuất hiện trong `page.on("request")` của chính trang.
- Marketing gửi qua endpoint first-party rồi forward tới vendor.
- Dữ liệu người dùng/ID thiết bị gửi vào một host chưa có trong inventory.
- Xử lý đang chạy trong ứng dụng di động khác hoặc thiết bị khác.
- Lịch gửi email/SMS đã xếp hàng hoặc danh sách đã xuất ra đối tác.
- Consent giả tạo qua tùy chọn mặc định hoặc nội dung thông báo chưa hợp lệ.

Do đó cần kết hợp kiểm thử giao diện, API, backend, danh sách bên nhận, bằng chứng lưu quyết định và kiểm tra dữ liệu thực gửi, trên tài khoản và dữ liệu thử nghiệm giả.

## 15. Kiểm thử trợ năng, ngôn ngữ và nhóm người dùng đặc biệt

Thông báo minh bạch chỉ hữu ích nếu người cần đọc **có thể đọc, hiểu và thao tác**.

### 15.1. Trợ năng

Kiểm tra:

- Điều hướng hoàn toàn bằng bàn phím; thứ tự focus hợp lý, không kẹt trong banner.
- Nút “Đồng ý”, “Từ chối”, “Tùy chỉnh” có tên truy cập rõ và không phụ thuộc màu sắc.
- Trình đọc màn hình đọc đúng nhãn, trạng thái checkbox/toggle và thông báo lưu thành công/thất bại.
- Khi phóng to, nội dung không bị cắt, nút không nằm ngoài vùng có thể truy cập.
- Độ tương phản, kích thước mục tiêu tương tác và thông báo lỗi được kiểm tra theo chuẩn tiếp cận mà sản phẩm áp dụng.
- Không sử dụng đồng hồ đếm ngược hoặc hoạt ảnh gây áp lực khiến người dùng không thể cân nhắc lựa chọn.

**WCAG** đưa ra tiêu chí truy cập cho nội dung web, nhưng tuân thủ WCAG không tự bảo đảm lựa chọn đáp ứng mọi điều kiện pháp luật về consent. Cần kiểm tra cả hai hướng.

### 15.2. Đa ngôn ngữ và vùng pháp lý

- Không để nút từ chối biến mất do bản dịch dài hơn.
- Không dùng máy dịch khiến hai mục đích phân biệt trở thành một.
- Thông báo liên kết từ email, mobile và web phải đúng ngôn ngữ/phiên bản tương ứng.
- Nếu có cấu hình vùng, thử các luồng khác nhau theo **quy định và sản phẩm thực tế**, không mặc định một giao diện dùng cho toàn thế giới.
- Ghi rõ thời điểm và khu vực kiểm thử; không suy ra luật dựa hoàn toàn vào IP của môi trường staging.

### 15.3. Trẻ em và người đại diện

Khi sản phẩm xử lý dữ liệu trẻ em, cần xác định ai có thể đưa ra lựa chọn theo quy định áp dụng, cách xác minh thẩm quyền, cách giải thích phù hợp độ tuổi và luồng thay đổi khi vai trò giám hộ thay đổi. **Không áp một ngưỡng tuổi toàn cầu** hoặc mặc định mọi người lớn trong nhóm gia đình đều có quyền quyết định thay trẻ.

## 16. Kiểm thử thông báo khi thay đổi mục đích, bên nhận và vòng đời dữ liệu

Lựa chọn ở thời điểm T chỉ có ý nghĩa trong **phạm vi mục đích và thông tin tại thời điểm đó**. Những thay đổi quan trọng cần được phát hiện bằng quy trình phát hành.

### 16.1. Những thay đổi kích hoạt kiểm tra lại

- Thêm mục đích quảng cáo từ dữ liệu từng chỉ dùng cho hỗ trợ khách hàng.
- Chuyển dữ liệu từ xử lý trên thiết bị sang dịch vụ nhận dạng hoặc AI trên đám mây.
- Tăng thời hạn lưu từ vài ngày lên nhiều tháng.
- Chia sẻ cho nhà cung cấp mới hoặc mở rộng danh mục dữ liệu đối tác nhận.
- Bổ sung xử lý dữ liệu trẻ em, sức khỏe, tài chính hoặc hành vi/vị trí chi tiết.
- Bổ sung quyết định tự động hoặc dữ liệu suy luận mới.
- Thay luồng thực hiện quyền xóa, truy cập, phản đối hoặc rút lại.

Khi phát hiện thay đổi, QA kiểm tra: **bản thông báo**, **bản đồ dữ liệu**, **căn cứ/lựa chọn liên quan**, **điều kiện xử lý backend**, **quy trình xóa/lưu giữ**, **DPIA/PIA** khi cần và **bằng chứng phát hành**.

### 16.2. Rút lại không thay thế quy trình xóa dữ liệu

Nếu một ứng dụng tắt marketing, dữ liệu giao dịch được giữ theo nghĩa vụ khác có thể vẫn cần tiếp tục được bảo vệ và lưu có giới hạn. Ngược lại, dữ liệu marketing đã tạo có thể cần xử lý theo quy trình phù hợp: ngừng dùng, xóa, hạn chế hoặc giữ một bản ghi tối thiểu nhằm tôn trọng lựa chọn từ chối và nghĩa vụ khác. Không hứa “tất cả dữ liệu đã xóa” chỉ vì toggle đã tắt.

## 17. Bằng chứng kiểm thử và khả năng kiểm toán

Bài kiểm thử nên tạo báo cáo đủ để nhóm khác **tái lập kết luận mà không phải xem PII gốc**.

Mẫu ghi nhận:

~~~yaml
test_id: PRIV-CHOICE-REVOCATION-07
build: "staging-2026.11-example"
platform: "web / browser-version-recorded"
region_profile: "test-market-X"
subject: "synthetic-test-account"
notice_version: "privacy-2026-11"
purpose: "marketing"
initial_state: "granted"
action: "withdraw"
expected:
  - "UI displays withdrawn"
  - "Backend stores effective state and revision"
  - "No later marketing jobs sent under withdrawn state"
  - "Vendor update path verified or exception documented"
observed:
  ui: "PASS"
  backend: "PASS"
  vendor: "NOT_VERIFIED"
result: "NEEDS_INVESTIGATION"
evidence_refs:
  - "restricted://qa/choice-07-ui-redacted"
  - "restricted://qa/choice-07-backend-synthetic"
owner_role: "Privacy QA"
~~~

Trong ví dụ, **không thể ghi PASS toàn diện** khi đường đồng bộ vendor chưa được xác minh. `NOT_VERIFIED` phải giữ nguyên thay vì chuyển thành `PASS` nhờ giả định.

### 17.1. Không tạo rò rỉ trong chính QA

- Dùng tài khoản, email và số điện thoại thử nghiệm không thuộc người thật.
- Khi lưu HAR, trace, video hoặc screenshot, loại token, cookie, email và dữ liệu cá nhân không cần thiết.
- Không đặt chuỗi chứa mật khẩu/OTP làm giá trị kiểm thử rồi đẩy ra ticket công khai.
- Giới hạn quyền xem kho bằng chứng, thời hạn lưu và xử lý bản xuất.
- Nếu hệ thống bắt buộc phải dùng dữ liệu thật trong điều kiện được phê duyệt, áp dụng quy trình chuyên biệt thay vì coi đó là dữ liệu thử nghiệm thông thường.

### 17.2. Phân biệt kết quả quan sát và kết luận

Ví dụ phát biểu đúng phạm vi:

> “Không quan sát thấy request quảng cáo trong 30 giây sau rút lại, qua ba trang được kiểm thử; chưa xác minh forwarding phía backend.”

Không nên viết:

> “Người dùng đã hoàn toàn không còn bị theo dõi ở bất kỳ hệ thống nào.”

Kết luận phải nói rõ **cửa sổ quan sát, trạng thái, công cụ, bên nhận và phần chưa được thử**.

## 18. Tiêu chí chấp nhận và chuyển cấp khi lỗi

Một số lỗi ảnh hưởng trực tiếp đến quyền kiểm soát dữ liệu và cần được ưu tiên xử lý trước phát hành.

| Mức đánh giá nội bộ minh họa | Ví dụ phát hiện | Phản ứng phù hợp |
|---|---|---|
| **Nghiêm trọng** | Dữ liệu nhạy cảm được chia sẻ theo mục đích tùy chọn dù người dùng từ chối; API cho đổi lựa chọn của tài khoản khác | Ngăn luồng xử lý liên quan, điều tra và sửa trước khi mở rộng; chuyển privacy/an ninh |
| **Cao** | Rút lại không có hiệu lực trên backend hoặc provider; mặc định đồng ý do lỗi parser | Chặn phát hành phần liên quan, sửa đồng bộ và chạy hồi quy |
| **Trung bình** | Thông báo thiếu mô tả bên nhận mới, bản dịch gây hiểu sai mục đích, link quyền dữ liệu bị hỏng | Đánh giá tác động với privacy/pháp chế, sửa trước mốc được xác định |
| **Thấp hơn** | Lỗi hình thức không làm mất thông tin hoặc ảnh hưởng khả năng chọn | Khắc phục theo quy trình, có bằng chứng kiểm tra lại |

Đây là **phân loại ưu tiên kỹ thuật minh họa**, không phải tiêu chuẩn pháp lý; mức độ thực tế phụ thuộc nhóm chủ thể, loại dữ liệu, quy mô, khu vực và hậu quả có thể xảy ra. Lỗi thực tế có thể cần xem xét cả quy trình ứng cứu sự cố hoặc thông báo theo pháp luật áp dụng.

### 18.1. Quy trình xử lý phát hiện

1. Ghi rõ trạng thái lựa chọn ban đầu và hành vi tái hiện.
2. Xác định thông báo/phiên bản, luồng dữ liệu, SDK, API hoặc worker gây lỗi.
3. Xác định dữ liệu nào đã được gửi, từ thời điểm nào, tới ai và quy mô có thể ảnh hưởng.
4. Sửa nguyên nhân tại nơi phát sinh và đường thực thi, không chỉ đổi màu nút.
5. Đối chiếu với nhóm quyền riêng tư, an ninh và pháp chế khi cần.
6. Bổ sung test hồi quy và kiểm tra các kênh tương tự (web/mobile/job/vender).
7. Lưu bằng chứng đã giảm dữ liệu và cập nhật bản đồ xử lý/DPIA nếu thay đổi trọng yếu.

## 19. Tình huống tổng hợp: cài đặt quyền riêng tư trong ứng dụng học tập

**Bối cảnh hư cấu:** Ứng dụng học tập có thể gửi thông báo nhắc lịch học, analytics cải thiện tính năng và quảng bá khóa học. Người dùng có thể là người lớn hoặc trẻ em theo cấu hình dịch vụ. Trang “Quyền riêng tư” có ba toggle, nhưng analytics SDK đã chạy trước khi cài đặt được tải; hệ thống email marketing giữ lựa chọn cũ trong hàng đợi.

### 19.1. Các lỗi cần chỉ ra

- Toggle **“Phân tích sử dụng”** mặc định hiển thị tắt nhưng SDK đã gửi sự kiện.
- Tắt marketing trên web không đồng bộ đến worker gửi email.
- Thông báo có thể gộp nhắc học cần thiết và quảng bá khóa học làm một mục đích.
- Nếu có trẻ em, hệ thống chưa xác định rõ cơ chế quyền và lựa chọn theo tuổi/người đại diện.
- Nhà cung cấp analytics có thể nhận mã tài khoản ổn định ngoài mục đích được công bố.
- Phần thông báo quyền riêng tư có thể không phản ánh dữ liệu và đối tác thực tế.

### 19.2. Thiết kế kiểm thử khắc phục

**Bước 1 — Kiểm kê:** Liệt kê mục đích, SDK, event, email provider, dữ liệu gửi và cơ sở xử lý, có owner cho từng nhánh.

**Bước 2 — Thông báo:** Xem nội dung theo nhóm người, lúc đăng ký và tại tính năng; kiểm tra mục đích nhắc học khác quảng bá và quyền của trẻ theo luật áp dụng.

**Bước 3 — Trạng thái ban đầu:** Dùng tài khoản giả mới; kiểm tra SDK không thu dữ liệu tùy chọn trước điều kiện cho phép.

**Bước 4 — Lựa chọn từng mục:** Chọn analytics nhưng không marketing; xác minh job email không nhận hoặc thực hiện việc gửi quảng bá trái trạng thái.

**Bước 5 — Rút lại:** Từ trạng thái đã bật marketing, tắt trên web khi có job chờ; kiểm tra worker dùng lựa chọn hiệu lực và xác minh backend/provider.

**Bước 6 — Trợ năng và đa thiết bị:** Kiểm thử browser/mobile, ngôn ngữ, nút bàn phím, trình đọc màn hình và chuyển tài khoản.

**Bước 7 — Dữ liệu cũ:** Xác minh quy trình ngừng sử dụng, lưu giữ/xóa thích hợp; không coi toggle tắt là đã xóa lịch sử.

**Bước 8 — Chốt kết quả:** Lưu bằng chứng ít PII, cập nhật DPIA/PIA nếu cần và ngăn phát hành phần còn lỗi nghiêm trọng.

### 19.3. Kết quả mong đợi

Người dùng biết **họ đang chọn điều gì**, có thể thay đổi dễ dàng và các lựa chọn có hiệu lực **tại mọi nơi xử lý liên quan**. QA báo PASS riêng cho thông báo, UI, API, client SDK, job nền, vendor và vòng đời dữ liệu; không dùng một kết quả nút bấm để đại diện cho tất cả.

## 20. Bài tập thực hành

### Bài tập A — Thông báo xuất hiện sau xử lý

Trang web gửi request phân tích với ID thiết bị ngay khi tải, nhưng banner yêu cầu consent xuất hiện sau hai giây.

**Câu hỏi:** Có thể đánh giá như thế nào, và bằng chứng nào cần thu?

**Gợi ý:** Xác định mục đích/cơ sở xử lý cụ thể, ghi Network từ thời điểm đầu, đối chiếu payload/SDK với yêu cầu chờ lựa chọn. Không kết luận chỉ vì banner có hiển thị hoặc vì nhìn thấy host của vendor.

### Bài tập B — Tắt toggle nhưng job vẫn gửi

Người dùng tắt marketing lúc 10:00; một chiến dịch được lập lịch trước đó gửi email lúc 10:05.

**Câu hỏi:** Kiểm thử gì ở backend, queue và bên nhận?

**Gợi ý:** Kiểm tra trạng thái tại thời điểm thực thi, thứ tự sự kiện, cơ chế đồng bộ, quyền của job, nhà cung cấp và các ngoại lệ hợp lệ; tạo test với email giả.

### Bài tập C — Thay đổi chính sách

Sản phẩm đã có thông báo về thống kê nội bộ, nhưng phiên bản mới gửi định danh ổn định cho nhà cung cấp quảng cáo.

**Câu hỏi:** Chỉ tăng số phiên bản thông báo có đủ chưa?

**Gợi ý:** Cần xem lại mục đích, căn cứ và lựa chọn liên quan, bên nhận, dữ liệu gửi, DPIA/PIA, kiểm thử luồng kỹ thuật và thay đổi dữ liệu đã lưu.

### Bài tập D — Tài khoản người giám hộ

Một người được thêm vào “nhóm gia đình” có thể bật theo dõi vị trí của trẻ; hệ thống không kiểm tra quyền giám hộ.

**Câu hỏi:** Vấn đề nằm ở nội dung thông báo, lựa chọn hay kiểm soát quyền?

**Gợi ý:** Có thể nằm ở cả ba: trẻ/người đại diện được thông báo thế nào; ai có thẩm quyền lựa chọn; backend có xác minh quan hệ và trường hợp cần bảo vệ trẻ không. Không mặc định một tài khoản nhóm gia đình đủ quyền.

## 21. Checklist trước khi xác nhận PASS

- [ ] Có inventory về **mục đích, dữ liệu, bên nhận, hệ thống** và cách thức lựa chọn áp dụng.
- [ ] Nội dung thông báo phản ánh xử lý thực tế, không dùng lời hứa chung thay thông tin cần thiết.
- [ ] Đã kiểm tra thời điểm hiển thị trước hoặc tại lúc phù hợp, bao gồm đường vào khác và xử lý nền.
- [ ] Đã thử trạng thái chưa quyết định, từ chối, đồng ý từng mục đích, thay đổi và rút lại.
- [ ] Không coi quyền hệ điều hành hoặc hành động đọc thông báo là đồng ý cho mọi mục đích.
- [ ] Có kiểm tra hành vi thực tế ở client, API, SDK, backend, queue và đối tác liên quan.
- [ ] Có kiểm thử mất mạng, ghi đè lựa chọn, reload, nhiều tab, nhiều thiết bị và chuyển tài khoản khi phù hợp.
- [ ] Không cho lỗi parse hoặc hết hạn tự biến thành đồng ý.
- [ ] Có quy trình và bằng chứng xử lý dữ liệu đã thu, tách khỏi việc ngừng xử lý trong tương lai.
- [ ] Có kiểm thử trợ năng, ngôn ngữ và nhóm người dùng cần bảo vệ đặc biệt khi áp dụng.
- [ ] Đã rà soát không có thao tác ép buộc, nút đánh lừa, mục đích bị gộp hoặc luồng rút lại khó tiếp cận không hợp lý.
- [ ] Đã có cơ chế cập nhật khi thay đổi mục đích, vendor, dữ liệu, thông báo và điều kiện lựa chọn.
- [ ] Có kiểm soát quyền sửa/xem lựa chọn; không chấp nhận thay đổi từ người không có thẩm quyền.
- [ ] Bằng chứng QA không chứa PII/token không cần thiết; có quyền truy cập và thời hạn lưu.
- [ ] Kết quả có ghi rõ phạm vi kiểm thử, những phần chưa xác minh và vấn đề cần chuyển cấp.
- [ ] Lỗi có test hồi quy và không bị “sửa” chỉ bằng cách thay đổi giao diện.
- [ ] Privacy/pháp chế đã xác nhận tiêu chí theo luật và khu vực áp dụng khi cần.
- [ ] Quyết định phát hành gắn với các kiểm soát đã kiểm chứng, không dựa trên những lời hứa sẽ làm sau.

## 22. Ghi nhớ

**Kiểm thử thông báo và lựa chọn là kiểm chứng mối liên hệ giữa lời giải thích, quyết định của người dùng và hành vi xử lý dữ liệu thực tế.** Thông báo phải chính xác, dễ hiểu, đúng thời điểm; lựa chọn phải rõ ràng, đúng mục đích, có thể đổi/rút lại khi áp dụng và được thực thi trong mọi hệ thống liên quan.

Một bài kiểm thử đáng tin cậy không dừng ở nút bấm. Nó kiểm tra **API, SDK, job nền, bên nhận, dữ liệu đã lưu, quyền người dùng và các giới hạn của bằng chứng**. Cách tiếp cận này nối trực tiếp kiểm thử với Privacy by Design, giảm thu thập, minh bạch, quyền chủ thể, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư trong học phần SECURITY_DATA_PROTECTION_PRIVACY.

### Tài liệu tham khảo định hướng

- **GDPR — Quy định (EU) 2016/679:** Điều 5 (nguyên tắc), Điều 7 (điều kiện consent, bao gồm việc rút lại), Điều 12–14 (thông tin và minh bạch), Điều 21 (quyền phản đối), Điều 25 (theo thiết kế và mặc định). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **EDPB — Guidelines 05/2020 on consent under Regulation 2016/679:** định hướng về điều kiện đồng ý và cách đánh giá thực tiễn. https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-052020-consent-under-regulation-2016679_en
- **W3C — Web Content Accessibility Guidelines (WCAG) 2.2:** tiêu chí tiếp cận áp dụng cho giao diện web. https://www.w3.org/TR/WCAG22/
- **Chrome DevTools — Network panel:** kiểm chứng request và nội dung thực gửi trong trình duyệt. https://developer.chrome.com/docs/devtools/network/
- **Playwright — Testing and network:** kiểm thử tự động giao diện và quan sát hành vi mạng. https://playwright.dev/docs/intro
- **NIST Privacy Framework:** quản trị rủi ro quyền riêng tư theo vòng đời dữ liệu. https://www.nist.gov/privacy-framework

Tài liệu này hướng dẫn phương pháp kiểm thử và không thay thế tư vấn pháp lý. Nghĩa vụ thông báo, điều kiện consent và quyền lựa chọn phải được xác định theo mục đích, loại hình xử lý, quốc gia và văn bản pháp luật hiện hành.
