# Giảm dữ liệu trong event tracking

## 1. Mục tiêu học tập và bối cảnh

Sau bài học, người học có thể:

- Giải thích **data minimization (tối thiểu hóa dữ liệu)** khi thiết kế sự kiện tracking và vì sao analytics có thể tạo rủi ro quyền riêng tư dù không thu thập trực tiếp tên hoặc email.
- Xác định rõ **mục đích, câu hỏi đo lường và trường dữ liệu tối thiểu** trước khi thêm một event hoặc property.
- Thiết kế taxonomy sự kiện, schema và cơ chế kiểm tra để hạn chế rò rỉ thông tin cá nhân từ SDK, URL, biểu mẫu, bộ nhớ trình duyệt và dịch vụ trung gian.
- Phân biệt dữ liệu tổng hợp, dữ liệu giả danh, dữ liệu ẩn danh và các biện pháp bảo vệ bổ sung như lấy mẫu, rút gọn, giới hạn thời gian lưu giữ.
- Gắn tracking với thông báo minh bạch, lựa chọn/quyền của người dùng, kiểm soát chia sẻ bên thứ ba, vòng đời dữ liệu và Privacy by Design.
- Kiểm thử, giám sát và xử lý sự cố gửi nhầm dữ liệu cá nhân trong luồng analytics.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, quyền riêng tư được bảo vệ xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý chia sẻ, lưu giữ, xóa và thực hiện quyền của chủ thể dữ liệu. Chương **Cookie, tracking và analytics** áp dụng trực tiếp các nguyên tắc đó vào những sự kiện mà website, ứng dụng di động và backend gửi để đo lường hoạt động.

Ví dụ, đội sản phẩm muốn biết người dùng có hoàn thành quá trình đăng ký hay không. Họ thường chỉ cần đếm sự kiện bắt đầu và hoàn tất theo phiên bản giao diện. Ghi lại email, họ tên, số điện thoại, nội dung biểu mẫu hoặc URL chứa mã xác thực sẽ làm tăng rủi ro mà không nhất thiết giúp trả lời câu hỏi đó.

> **Nguyên tắc:** Không gửi một trường vào hệ thống tracking chỉ vì SDK có thể đọc được trường đó. Mỗi event, property, identifier, người nhận và thời hạn lưu giữ phải có lý do gắn với một mục đích được phép.

## 2. Event tracking là gì và dữ liệu xuất hiện ở đâu?

**Event tracking** là ghi nhận hành động hoặc trạng thái có ý nghĩa đo lường, thường gồm:

- **Event name:** tên sự kiện, ví dụ page_viewed, signup_completed, filter_applied.
- **Properties:** thuộc tính ngữ cảnh, ví dụ page_type, ui_variant, result_count_bucket.
- **Identifiers:** định danh người dùng, thiết bị, phiên hoặc mã liên kết.
- **Metadata tự động:** thời gian, thiết bị, địa chỉ mạng, referrer, campaign, user agent hoặc thông số do SDK tự thêm.
- **Destinations:** các nền tảng analytics, đo lường quảng cáo, kho dữ liệu, công cụ A/B testing và hệ thống giám sát.

Một event có thể đi qua nhiều điểm:

~~~mermaid
flowchart LR
    A["Web / Mobile / Backend"] --> B["SDK / Tracking endpoint"]
    B --> C["Bộ kiểm tra schema và chính sách"]
    C --> D["Hàng đợi / Kho sự kiện"]
    D --> E["Báo cáo tổng hợp"]
    D --> F["Đối tác analytics được phê duyệt"]
    G["Quy định mục đích, quyền, retention"] --> C
    H["Giám sát dữ liệu nhạy cảm, chất lượng"] --> C
~~~

Rủi ro có thể phát sinh ở **từng điểm**: trình duyệt tự gắn URL chứa email; server thêm token vào payload; hàng đợi lưu dữ liệu quá lâu; người dùng nội bộ có quyền truy vấn raw events; hoặc đối tác nhận nhiều thuộc tính hơn mục đích đã thống nhất.

### 2.1. Tracking data vẫn có thể là dữ liệu cá nhân

Một tập sự kiện chỉ gồm thời gian, đường dẫn, thiết bị và ID ngẫu nhiên có thể vẫn cho phép nhận diện hoặc phân biệt một người khi kết hợp với nguồn khác. Do đó:

| Dữ liệu trong tracking | Khả năng rủi ro |
| --- | --- |
| Email, điện thoại, họ tên, mã khách hàng trực tiếp | Thường xác định hoặc liên kết được đến cá nhân. |
| Stable user ID, advertising ID, device ID, cookie ID | Có thể theo dõi một cá nhân qua nhiều hành động và phiên. |
| IP, vị trí chính xác, user agent đầy đủ, dấu vân tay thiết bị | Có thể hỗ trợ liên kết, định vị hoặc suy luận danh tính. |
| URL, referrer, page title, search query | Có thể chứa thông tin bệnh lý, hành vi riêng tư, tên, mã truy cập hoặc định danh. |
| Nội dung form, chat, lỗi ứng dụng hoặc dữ liệu sản phẩm | Có thể vô tình chứa thông tin cá nhân và bí mật nghiệp vụ. |
| Thống kê tổng hợp có nhóm quá nhỏ | Có thể tiết lộ thông tin cá nhân khi kết hợp với dữ liệu ngoài. |

**Giả danh (pseudonymization)** làm giảm mức độ nhận diện trực tiếp nhưng không mặc nhiên biến dữ liệu thành ẩn danh. Băm một email theo cách đơn giản, không có bí mật bảo vệ, vẫn có thể bị dò lại từ tập email phổ biến.

## 3. Bắt đầu từ câu hỏi đo lường, không bắt đầu từ danh sách thuộc tính

Mỗi event mới cần một bản mô tả ngắn về giá trị của nó:

1. **Câu hỏi:** cần biết điều gì? Ví dụ: “Tỉ lệ hoàn thành bước nhập địa chỉ có thay đổi sau lần cải tiến giao diện không?”
2. **Quyết định:** dữ liệu sẽ giúp đưa ra quyết định cụ thể nào? Ví dụ: giữ hoặc hoàn tác thay đổi.
3. **Phép đo:** cần đếm số lần, số phiên, số người dùng duy nhất hay tỉ lệ chuyển đổi?
4. **Độ chi tiết:** cần phân nhóm theo thiết bị, phiên bản giao diện hay chỉ tổng lượng? Có thực sự cần nhận diện người dùng?
5. **Mục đích và điều kiện xử lý:** mục đích analytics được mô tả trong thông báo và cơ chế lựa chọn/quyền phù hợp chưa?
6. **Vòng đời:** ai nhận sự kiện, lưu bao lâu, dữ liệu có đi sang bên thứ ba hay liên kết với hệ thống khác không?
7. **Phương án ít dữ liệu hơn:** chỉ số tổng hợp, tính toán trên server hoặc đếm theo thời gian có đáp ứng được không?

Ví dụ lập yêu cầu:

| Câu hỏi sản phẩm | Dữ liệu thường đủ dùng | Dữ liệu thường không cần |
| --- | --- | --- |
| Bao nhiêu lượt mở trang đăng ký? | event=signup_viewed, ngày, page_variant | Email, IP gốc, user_id ổn định. |
| Bước nào gây bỏ cuộc? | event=signup_step_completed, step_code, variant | Nội dung người dùng điền ở bước đó. |
| Tốc độ bộ lọc tìm kiếm có ảnh hưởng hành vi? | filter_used, latency_bucket, result_count_bucket | Văn bản tìm kiếm thô, danh sách kết quả chi tiết. |
| Hiệu quả luồng thanh toán? | checkout_step, outcome_code, tổng hợp theo kênh | Số thẻ, địa chỉ thanh toán, mã giao dịch đầy đủ. |
| Tính ổn định theo bản phát hành? | app_version, error_category, platform | Stack trace chứa payload nhạy cảm hay token. |

**Quy tắc thực hành:** nếu không ai giải thích được quyết định nào phụ thuộc vào một property, hãy loại property đó khỏi schema cho đến khi có lý do phù hợp.

## 4. Thiết kế taxonomy và schema event tối thiểu

### 4.1. Đặt tên sự kiện có ý nghĩa, ổn định

Tên event nên mô tả hành động nghiệp vụ cụ thể, tránh nhét giá trị người dùng vào tên.

| Nên dùng | Không nên dùng | Vì sao |
| --- | --- | --- |
| signup_started | signup_started_email_alice@example.com | Không chứa email/PII trong tên event. |
| signup_step_completed + step_code | form_submit + toàn bộ form_data | Chỉ giữ bước và kết quả cần đo. |
| search_performed + result_count_bucket | search_performed + query_text | Không cần ghi nội dung tìm kiếm nhạy cảm. |
| checkout_failed + failure_category | checkout_failed + full_error_message | Lỗi thô có thể chứa token, ID, URL và dữ liệu người dùng. |
| page_viewed + route_template | page_viewed + page_url | URL có thể chứa định danh, mã mời hoặc token. |

Một schema tốt thường có **event name hạn chế**, **property rõ kiểu dữ liệu**, **giá trị enum được phép** và chính sách chống thêm trường tùy ý.

### 4.2. Một ví dụ schema cho analytics không cần định danh

~~~json
{
  "event_name": "signup_step_completed",
  "event_version": 2,
  "occurred_at": "2026-11-30T03:30:00Z",
  "properties": {
    "step_code": "verify_contact",
    "ui_variant": "B",
    "platform": "web",
    "duration_bucket": "10_30s",
    "outcome": "success"
  }
}
~~~

Schema mẫu không có email, số điện thoại, địa chỉ IP, URL đầy đủ, cookie ID hay nội dung biểu mẫu. Điều đó không bảo đảm toàn bộ hệ thống ẩn danh: dịch vụ tiếp nhận vẫn có thể thấy địa chỉ mạng; SDK có thể tự gửi định danh; timestamp chính xác cùng các thuộc tính hiếm có thể hỗ trợ liên kết. Phải kiểm tra **payload trên đường truyền và metadata lưu trữ thực tế**, không chỉ ví dụ JSON do nhóm sản phẩm định nghĩa.

### 4.3. Phân loại property theo nhu cầu

| Loại property | Ví dụ phù hợp khi có mục đích | Lưu ý |
| --- | --- | --- |
| **Enum có danh sách cho phép** | step_code, flow_name, platform, variant | Ưu tiên tập giá trị cố định thay chuỗi tự do. |
| **Số lượng đã nhóm** | 0, 1-5, 6-20, trên 20 | Giảm độ chính xác không cần thiết. |
| **Thời lượng đã nhóm** | dưới 1 giây, 1-3 giây, trên 3 giây | Tránh tạo dữ liệu hành vi quá chi tiết nếu chỉ đo xu hướng. |
| **Mốc thời gian** | ngày hoặc giờ nếu đủ dùng | Không mặc định cần timestamp độ phân giải mili giây cho mọi báo cáo. |
| **Đường dẫn chuẩn hóa** | /products/:category, /account/settings | Loại bỏ ID người dùng và query parameter. |
| **ID phiên/đối tượng** | Chỉ khi phép đo yêu cầu và đã đánh giá | Nên có phạm vi, vòng đời, quyền, mục đích rõ ràng. |
| **Chuỗi tự do** | Chỉ với trường hợp đặc biệt được đánh giá | Có nguy cơ chứa PII; cần kiểm tra và hạn chế hơn. |

### 4.4. Giảm độ hạt là một quyết định đo lường

Với chỉ số số lượng kết quả tìm kiếm, thay vì gửi **137**, báo cáo chỉ cần nhóm **101-200** có thể đủ để đo mức độ hữu ích. Với thời gian hoàn thành, dùng khoảng **0-10 giây, 10-30 giây, trên 30 giây** thường phù hợp hơn ghi thời gian đến mili giây.

Không nên làm tròn tùy tiện nếu việc đó làm sai mục tiêu phân tích: hãy xác định trước ngưỡng đo, độ chính xác cần thiết và kiểm tra ảnh hưởng đến kết luận thống kê.

## 5. Giảm định danh và khả năng liên kết sự kiện

Dữ liệu tracking có thể nhận diện gián tiếp qua **chuỗi hành vi** ngay cả khi từng event không chứa tên.

### 5.1. Thang lựa chọn từ ít dữ liệu đến nhiều dữ liệu

1. **Đếm tổng hợp ở điểm phát sinh:** chỉ tăng bộ đếm đã phân nhóm, không lưu sự kiện cá thể nếu mục đích cho phép.
2. **Sự kiện không có ID người dùng hoặc phiên:** phù hợp để đo tổng sự kiện và xu hướng thời gian.
3. **ID phiên tạm thời:** dùng khi cần đo luồng nhiều bước; giới hạn thời hạn và không mặc nhiên theo dõi giữa các lần sử dụng.
4. **ID giả danh theo mục đích:** cân nhắc nếu cần phân tích sử dụng lặp lại, quyền riêng tư và nghĩa vụ liên quan.
5. **Định danh có thể liên kết đến hồ sơ:** chỉ khi thật sự cần, có cơ sở xử lý, phân quyền và thời hạn xác định.

Việc dùng ID phiên hay cookie còn phải xem xét thiết lập công nghệ lưu/truy cập thông tin trên thiết bị và lựa chọn của người dùng theo quy định áp dụng. **Không đặt cookie, localStorage ID hoặc fingerprinting chỉ để “lách” cách quản lý consent.**

### 5.2. Hạn chế liên kết chéo mục đích

Không mặc định dùng một ID chung cho analytics sản phẩm, quảng cáo, hỗ trợ khách hàng và CRM. Một ID dùng xuyên nhiều hệ thống làm tăng khả năng tạo hồ sơ hành vi.

Khi cần phân tích liên kết, hãy xác định trường hợp sử dụng, phạm vi, thời hạn, quyền truy vấn và biện pháp giảm rủi ro. Có thể tách định danh theo ứng dụng/tenant/mục đích, dùng bí mật ánh xạ được bảo vệ hoặc đẩy phép tính tổng hợp về môi trường kiểm soát chặt hơn.

Không băm email theo cách không có bí mật và gọi đó là “ẩn danh”; kẻ có danh sách email ứng viên có thể đối chiếu giá trị băm.

### 5.3. IP, vị trí, user agent, fingerprinting

- **IP:** hạn chế lưu địa chỉ gốc trong kho analytics khi không cần. Nếu hệ thống vận hành bắt buộc lưu IP ở lớp bảo mật, quản lý mục đích và thời hạn riêng.
- **Vị trí:** dùng vùng địa lý rộng nếu báo cáo chỉ cần khu vực; không thu GPS chính xác chỉ để biết quốc gia.
- **User agent:** ưu tiên platform/device category hơn chuỗi đầy đủ nếu không cần thông tin chi tiết.
- **Fingerprinting:** tạo định danh qua phối hợp đặc tính thiết bị có rủi ro theo dõi cao; cần đánh giá riêng về sự cần thiết, minh bạch và cơ sở xử lý. Tối thiểu hóa không chỉ là thay cookie bằng dấu vân tay.

## 6. Những nơi dễ rò rỉ dữ liệu nhạy cảm vào tracking

### 6.1. URL, query string và referrer

Ví dụ URL có thể mang định danh hoặc token:

~~~text
/account/reset-password?token=SECRET
/search?q=ket-qua-kham-benh
/invoice/INV-2026-00912?customer_email=user@example.com
~~~

Gửi toàn bộ page_url hoặc referrer vào analytics có thể lộ token, thông tin sức khỏe, email, ID hóa đơn hoặc chiến dịch chứa dữ liệu người dùng.

**Giải pháp:** chuyển URL thành **route template** ở mã ứng dụng, ví dụ /account/reset-password, /search, /invoice/:id; loại query string trừ allowlist thông số được đánh giá. Không cho rằng chỉ xóa query string là đủ: path hoặc fragment cũng có thể chứa ID/secret; referrer do trình duyệt gửi có thể mang dữ liệu tương tự và cần chính sách phù hợp.

### 6.2. Autocapture, replay và form tracking

Một số SDK tự động ghi click, nhập liệu, thay đổi DOM hoặc phát lại phiên. Nếu bật mà không cấu hình kỹ, payload có thể chứa:

- Giá trị input, textarea, password, số thẻ, địa chỉ, nội dung chat.
- Text hiển thị trên DOM, thông báo lỗi cá nhân hóa hoặc thông tin hồ sơ.
- Attribute HTML, CSS selector, element ID chứa định danh.
- Screenshot/frame của session replay chứa dữ liệu nhạy cảm.
- Nội dung thay đổi sau khi trang load, kể cả dữ liệu render từ API.

Với mục đích đo số lần nhấn nút, cách an toàn thường là **gọi event thủ công cho hành động đã chọn**, ví dụ button_clicked cùng button_code cố định. Nếu cần autocapture/replay, phải đánh giá toàn bộ vùng dữ liệu, masking mặc định, denylist vùng nhạy cảm, kiểm thử trên giao diện thực tế và giám sát thay đổi UI. **Che giao diện bằng CSS không đồng nghĩa đã loại dữ liệu khỏi payload SDK**.

### 6.3. Error tracking và request body

Thông báo exception, stack trace, request/response hoặc log debug dễ mang token, đường dẫn tài khoản và giá trị người dùng. Với event analytics, thường chỉ cần **error_category**, **service_name**, **release_version**, **outcome**. Tách hệ thống xử lý lỗi kỹ thuật có kiểm soát riêng nếu cần chi tiết hơn.

### 6.4. Data layer và tag manager

Data layer chứa nhiều trường để phục vụ trang hoặc marketing không có nghĩa mọi trường được phép chuyển sang mọi đích. Tag manager dễ vô tình map trường email, order detail hoặc user profile vào nền tảng quảng cáo. Cần duyệt mapping theo từng destination và ghi nhận thay đổi cấu hình. Thay đổi tag manager phải có kiểm thử payload và phê duyệt tương xứng, vì nó có thể thay đổi hành vi tracking dù không có đợt phát hành mã ứng dụng.

## 7. Consent, cookie và cơ chế lựa chọn trước khi gửi event

Tối thiểu hóa dữ liệu **không thay thế** việc xác định cơ sở xử lý hoặc yêu cầu về sự đồng ý nếu quy định áp dụng đòi hỏi. Tracking kỹ thuật thiết yếu và analytics/advertising có thể chịu yêu cầu khác nhau tùy mục đích, công nghệ và khu vực pháp lý.

Thiết kế nên đáp ứng các nguyên tắc sau:

- **Phân loại mục đích**: vận hành thiết yếu, đo lường sử dụng, cá nhân hóa, quảng cáo hoặc chia sẻ với đối tác.
- **Khởi tạo SDK theo quyền phù hợp**: nếu một mục đích chưa được phép, không kích hoạt hoạt động tracking thuộc mục đích đó hoặc đọc/đặt định danh không được phép.
- **Thu hồi hoặc thay đổi lựa chọn**: dừng sự kiện trong tương lai, điều chỉnh định danh/cookie theo chính sách và thực hiện những xử lý cần thiết đối với dữ liệu đã thu thập nếu được yêu cầu.
- **Có đường xử lý người dùng chưa lựa chọn**: hệ thống không nên tự giả định đồng ý khi thiếu trạng thái hợp lệ nếu luồng tracking yêu cầu đồng ý.
- **Lưu dấu phiên bản thông báo/lựa chọn khi cần**: chứng minh trạng thái xử lý mà không thu quá nhiều thông tin mới.
- **Tránh rò rỉ trước khi kiểm tra**: chặn gửi sự kiện từ phía client và ở server/collector, kiểm tra tag bên thứ ba tải trước khi consent, đồng thời tránh queue sự kiện bị chặn để gửi bù khi được phép nếu không có cơ sở phù hợp.

Ví dụ luồng quyết định:

~~~mermaid
flowchart TD
    A["Hành động trong ứng dụng"] --> B{"Event phục vụ mục đích nào?"}
    B -->|"Tác vụ thiết yếu"| C["Xác định metadata thực sự cần"]
    B -->|"Analytics / quảng cáo"| D{"Mục đích đã được cho phép hợp lệ?"}
    D -->|"Chưa / đã từ chối"| E["Không gửi event cho mục đích này"]
    D -->|"Có"| F["Chuẩn hóa và tối thiểu hóa"]
    C --> F
    F --> G{"Schema + chính sách dữ liệu đạt?"}
    G -->|"Có"| H["Gửi tới đúng destination và retention"]
    G -->|"Không"| I["Loại bỏ, ghi chỉ số kỹ thuật an toàn"]
~~~

Đây là khung kiến trúc để áp dụng chính sách. Nhóm pháp chế/quyền riêng tư và kỹ thuật phải xác định tiêu chí “cho phép hợp lệ” theo sản phẩm và quy định thực tế; không dùng sơ đồ như kết luận pháp lý chung.

## 8. Kiến trúc Privacy by Design cho event pipeline

Một hệ thống tracking có nhiều lớp kiểm soát sẽ bền vững hơn so với việc phụ thuộc duy nhất vào developer nhớ xóa PII.

~~~mermaid
flowchart LR
    A["Thiết kế mục đích + tracking plan"] --> B["Registry schema + allowlist"]
    C["Web / Mobile / Server"] --> D["Consent / purpose gate"]
    D --> E["Hàm track an toàn"]
    B --> E
    E --> F["Collector kiểm schema và field"]
    F --> G["Giám sát rò rỉ và chất lượng"]
    G --> H["Kho event hạn chế quyền + TTL"]
    H --> I["Dashboard tổng hợp / cohort đủ lớn"]
    H --> J["Destination được duyệt"]
    K["Quyền truy cập / yêu cầu xóa"] --> H
    K --> J
~~~

**Các tầng phòng vệ:**

1. **Tracking plan**: nêu event owner, mục đích, các thuộc tính và destination đã duyệt.
2. **SDK wrapper**: chỉ hỗ trợ API gửi event có schema, không nhận payload bất kỳ.
3. **Purpose gate**: kiểm tra trạng thái sử dụng theo mục đích trước khi tạo/gửi sự kiện.
4. **Collector**: xác thực nguồn, từ chối property lạ, kiểm kiểu và giới hạn kích thước.
5. **DLP/PII detection**: phát hiện khả năng lộ email, số điện thoại, token, dữ liệu biểu mẫu, URL lạ; phát hiện theo mẫu chỉ là lớp hỗ trợ.
6. **Kho dữ liệu**: phân quyền tối thiểu, mã hóa, retention, khả năng xóa và kiểm toán truy vấn.
7. **Destination routing**: chỉ chuyển sự kiện/trường cần thiết theo hợp đồng và mục đích của từng đích.
8. **Giám sát thay đổi**: đo schema violation, sự kiện bị từ chối, property mới, biến động dữ liệu bất thường.

Khi collector loại bỏ event vì vi phạm chính sách, không nên đưa **nguyên payload bị từ chối** vào dead-letter queue hoặc log chẩn đoán không được bảo vệ. Có thể chỉ ghi event name, tên trường vi phạm đã chuẩn hóa, nguồn phát sinh, mã lỗi và số đếm; nếu bắt buộc giữ mẫu phục vụ điều tra thì cần phạm vi, phê duyệt, bảo vệ và thời hạn riêng.

## 9. Ví dụ TypeScript: cho phép đúng trường được định nghĩa

Mã giả TypeScript sau mô tả một wrapper tracking theo allowlist. Ví dụ chủ động dùng dữ liệu không định danh và chỉ gửi event khi mục đích analytics đã được cho phép theo chính sách áp dụng.

~~~typescript
type AnalyticsEvent =
  | {
      name: "signup_step_completed";
      properties: {
        step_code: "basic_info" | "verify_contact" | "finish";
        ui_variant: "A" | "B";
        outcome: "success" | "failure";
      };
    }
  | {
      name: "search_performed";
      properties: {
        result_count_bucket: "0" | "1_10" | "11_50" | "51_plus";
        filter_used: boolean;
      };
    };

interface PurposePolicy {
  canSendAnalytics(): boolean;
}

interface Transport {
  send(body: unknown): void;
}

function sendAnalytics(
  event: AnalyticsEvent,
  policy: PurposePolicy,
  transport: Transport
): void {
  if (!policy.canSendAnalytics()) return;

  // Runtime allowlist matters even when TypeScript types pass.
  if (event.name === "signup_step_completed") {
    const { step_code, ui_variant, outcome } = event.properties;
    if (!["basic_info", "verify_contact", "finish"].includes(step_code)) return;
    if (!["A", "B"].includes(ui_variant)) return;
    if (!["success", "failure"].includes(outcome)) return;

    transport.send({
      event_name: "signup_step_completed",
      properties: { step_code, ui_variant, outcome }
    });
    return;
  }

  if (event.name === "search_performed") {
    const { result_count_bucket, filter_used } = event.properties;
    if (!["0", "1_10", "11_50", "51_plus"].includes(result_count_bucket)) return;
    if (typeof filter_used !== "boolean") return;

    transport.send({
      event_name: "search_performed",
      properties: { result_count_bucket, filter_used }
    });
  }
}

// Không truyền queryText, email, route đầy đủ hoặc formValues.
~~~

**Điểm cần hiểu:**

- TypeScript giúp mô tả event được phép nhưng **không** bảo vệ đầy đủ dữ liệu runtime từ JavaScript, SDK, cấu hình tag manager hoặc mạng. Collector phải kiểm tra schema thêm lần nữa.
- Nhánh gửi tạo **object mới với những field được cho phép**. Tránh trải nguyên object đầu vào, ví dụ Object.assign hoặc spread toàn bộ dữ liệu, vì property lạ có thể đi theo.
- Nếu thư viện analytics tự gắn IP, cookie ID, device ID hoặc page URL, wrapper trên vẫn chưa hoàn tất nhiệm vụ. Cần cấu hình và kiểm tra actual network payload, endpoint và lưu trữ phía nhà cung cấp.
- Lấy consent/purpose từ nguồn trạng thái đáng tin và bảo đảm thay đổi trạng thái được áp dụng trước lần gửi tiếp theo; cần xử lý race condition khi khởi tạo SDK.
- Transport có thể bất đồng bộ, retry hoặc ghi local queue: phải kiểm tra chính sách trước **cả lúc đưa vào queue lẫn lúc gửi**, và thiết kế cách hủy sự kiện pending khi quyền thay đổi.

### 9.1. Chống PII trong route và dữ liệu tìm kiếm

Thay URL động bằng hằng số hoặc route template được code xác định:

~~~typescript
type RouteCode = "home" | "product_detail" | "checkout" | "account_settings";

function routeCodeFor(pathname: string): RouteCode | null {
  if (pathname === "/") return "home";
  if (/^\/products\/[^/]+$/.test(pathname)) return "product_detail";
  if (pathname === "/checkout") return "checkout";
  if (pathname === "/account/settings") return "account_settings";
  return null;
}

// Không gửi pathname hoặc query string gốc.
// Khi tìm kiếm, chỉ gửi result_count_bucket và filter_used.
~~~

Mã này chỉ mô tả rút gọn route cho bốn nhóm trang. Các route chứa thông tin nhạy cảm, các fragment và query parameter chưa được chuyển thành trường tracking nên không được đẩy thẳng sang SDK. Nếu cần tham số campaign, hãy lập **allowlist riêng**, kiểm giá trị, độ dài và mục đích; không copy toàn bộ URL.

## 10. Giảm dữ liệu ở server và trong kho analytics

### 10.1. Phân tách logging phục vụ an ninh với analytics

Server có thể cần IP hoặc thông tin tài khoản để chống gian lận, kiểm toán hoặc vận hành. Nhưng nhu cầu đó **không tự cho phép** sao chép các trường này vào dữ liệu analytics sản phẩm.

Một cách tổ chức là:
- Service bảo mật lưu metadata cần thiết theo mục đích an ninh và thời hạn riêng.
- Service analytics nhận payload tối thiểu theo schema và mục đích analytics.
- Quyền truy cập hai nguồn được tách theo nhiệm vụ; việc kết hợp cần kiểm soát và lý do rõ ràng.

### 10.2. Giữ tập dữ liệu thô chỉ khi cần

Với nhiều dashboard, sau khi tổng hợp số event theo ngày, platform và biến thể giao diện, không nhất thiết phải giữ raw events lâu như bản tổng hợp.

| Lớp dữ liệu | Mục đích | Chính sách cần cân nhắc |
| --- | --- | --- |
| Event ngay tại nguồn | Gửi hành động cần đo lường | Không phát sinh field không cần; tôn trọng lựa chọn theo mục đích. |
| Hàng đợi / collector | Kiểm schema, truyền đáng tin cậy | TTL ngắn, quyền tối thiểu, tránh log payload lỗi. |
| Kho raw events | Phân tích chất lượng/funnel trong thời gian cần thiết | Retention cụ thể, truy cập chặt, tránh liên kết tùy tiện. |
| Kho tổng hợp | Báo cáo chuyển đổi và xu hướng | Giới hạn độ hạt nhóm, suppression nhóm nhỏ nếu cần. |
| Bản xuất sang đối tác | Mục đích riêng được phê duyệt | Chỉ field cần, hạn chế sử dụng tiếp, thời hạn và đường xóa rõ. |

Bản tổng hợp có độ hạt quá nhỏ vẫn có thể tiết lộ một người. Ví dụ “một người dùng duy nhất trong một chi nhánh” hoặc “một phiên đặc biệt tại phút chính xác” có thể trở thành dữ liệu có khả năng nhận diện khi đối chiếu nguồn khác.

### 10.3. Tổng hợp, suppression, lấy mẫu và differential privacy

Các kỹ thuật giúp giảm rủi ro tùy mục tiêu:

- **Tổng hợp (aggregation):** đếm hoặc tính tỉ lệ theo nhóm; có thể không cần lưu sự kiện từng cá nhân nếu tính toán tại điểm phát sinh.
- **Suppression nhóm nhỏ:** ẩn hoặc gộp nhóm có rất ít phần tử để giảm rủi ro suy luận.
- **Lấy mẫu (sampling):** giảm số sự kiện thu thập nhưng các sự kiện còn lại vẫn có thể là dữ liệu cá nhân; không tự trở thành ẩn danh.
- **Giảm độ chính xác:** nhóm giá trị số, làm thô thời gian, dùng danh mục địa lý rộng.
- **Differential privacy:** có thể cung cấp bảo đảm toán học cho một cơ chế công bố/thống kê nếu thiết kế, ngân sách riêng tư và giả định được xác định đúng; không chỉ đơn giản thêm nhiễu tùy ý rồi gọi là ẩn danh.

Phải đánh giá ảnh hưởng đến sai số, phân tích theo nhóm hiếm và khả năng tái nhận dạng trong bối cảnh khai thác thực tế.

## 11. Chia sẻ với bên thứ ba và giới hạn mục đích

Một property hợp lệ trong dashboard nội bộ chưa chắc phù hợp để gửi sang một nhà cung cấp khác. Mỗi destination nên có một bảng mapping riêng:

| Kiểm soát | Câu hỏi cần trả lời |
| --- | --- |
| Mục đích | Đích này dùng event để làm gì? Có phù hợp với mục đích đã thông báo/xác định không? |
| Cơ sở và lựa chọn | Đã đáp ứng điều kiện xử lý và yêu cầu về đồng ý/lựa chọn nếu áp dụng chưa? |
| Phạm vi trường | Destination có nhận đúng event/property tối thiểu đã được phê duyệt không? |
| Định danh | Có chia sẻ cookie ID, advertising ID, IP, email hash hoặc tín hiệu kết nối khác không? |
| Chuyển tiếp | Nhà cung cấp có tiếp tục chia sẻ, liên kết, dùng để huấn luyện hoặc phục vụ mục đích khác không? |
| Vị trí và chuyển dữ liệu | Dữ liệu có đi sang khu vực pháp lý khác hoặc hệ thống phụ cần đánh giá không? |
| Lưu giữ và xóa | Có khả năng yêu cầu xóa, tắt truyền, hủy liên kết hoặc áp dụng retention không? |
| Thay đổi cấu hình | Ai được bật tag, cập nhật mapping, thêm destination và kiểm tra kết quả? |

Cần làm rõ trách nhiệm giữa các bên, quyền truy cập, việc xử lý yêu cầu quyền riêng tư và quy trình ứng phó sự cố theo thỏa thuận, quy định và kiến trúc thực tế. Không dùng mặc định “send all properties” của SDK cho mọi nhà cung cấp.

## 12. Vòng đời dữ liệu và quyền của chủ thể dữ liệu

### 12.1. Theo dõi trạng thái đồng ý/lựa chọn và minh bạch

Thông báo cần giải thích có thể hiểu được: **mục đích đo lường**, loại dữ liệu được xử lý, công nghệ nhận diện/tracking liên quan, bên nhận dữ liệu, thời hạn và cách thực hiện quyền theo quy định áp dụng.

Hệ thống cần có đường thực thi các trạng thái như chưa lựa chọn, đã cho phép, đã từ chối, thay đổi lựa chọn hoặc thu hồi nếu các trạng thái đó có ý nghĩa theo chính sách. Chỉ hiển thị một banner nhưng SDK tiếp tục gửi dữ liệu không đáp ứng ý định thực tế của người dùng.

### 12.2. Xóa dữ liệu đã thu thập

Khi có yêu cầu xóa hợp lệ hoặc hết hạn lưu giữ, cần biết:

1. Raw event lưu ở đâu, có liên kết được với chủ thể cần xử lý không?
2. Có bản sao trong data warehouse, cache, queue, backup và hệ thống giám sát không?
3. Những destination bên thứ ba nào đã nhận cùng tập dữ liệu?
4. Các bản tổng hợp có còn mang tính cá nhân hoặc khả năng tái nhận dạng không?
5. Có nghĩa vụ pháp lý hoặc mục đích khác cho phép/đòi hỏi giữ một phần dữ liệu không?

Xóa cookie phía trình duyệt **không** xóa các raw events đã có tại server hoặc nhà cung cấp. Ngược lại, nếu từ đầu chỉ thu bộ đếm tổng hợp không có định danh và thực sự không liên kết được với cá nhân, việc xác định/xóa từng cá nhân có thể không thực hiện được; đây là lý do cần thiết kế mục đích và quyền ngay từ đầu, đồng thời giải thích rõ giới hạn khi phù hợp.

### 12.3. Thiết kế retention ngay từ tracking plan

Ví dụ một bản ghi trong tracking plan:

| Trường | Quyết định mẫu |
| --- | --- |
| Event | signup_step_completed |
| Owner | Nhóm sản phẩm đăng ký |
| Mục đích | Đo tỉ lệ hoàn thành từng bước theo phiên bản UI |
| Property được phép | step_code, ui_variant, outcome |
| Không được thu | Email, điện thoại, full URL, nội dung form |
| Identifier | Không cần ID người dùng cho phép đo tổng event; nếu tính funnel theo phiên, đánh giá riêng ID ngắn hạn |
| Destination | Kho analytics nội bộ đã duyệt |
| Retention raw | Theo chính sách đã phê duyệt, có lý do gắn với độ dài chu kỳ phân tích |
| Retention tổng hợp | Theo nhu cầu báo cáo và rủi ro tái nhận dạng |
| Kiểm soát quyền | Nhóm analytics xem tổng hợp; truy vấn raw theo phê duyệt |
| Trigger xem xét | Thay đổi SDK, schema, mục đích, bên nhận hoặc luật/quy định áp dụng |

Không có một thời hạn cố định phù hợp mọi sản phẩm. Cần dựa trên mục đích, nghĩa vụ áp dụng, chu kỳ phân tích và mức độ rủi ro; sau thời hạn phải xử lý cả bản sao liên quan.

## 13. Đo lường chất lượng analytics sau khi giảm dữ liệu

Giảm dữ liệu cần đi cùng kiểm tra rằng phép đo vẫn trả lời đúng câu hỏi đã đặt. Các chỉ số kiểm thử hữu ích:

| Chỉ số | Mục tiêu kiểm tra |
| --- | --- |
| **Event coverage** | Các điểm hành vi thiết yếu vẫn được ghi nhận khi được phép. |
| **Schema violation rate** | Phát hiện event/property sai kiểu hoặc chưa được duyệt. |
| **Unexpected property count** | Ngăn trường mới tự xuất hiện qua SDK hoặc tag manager. |
| **Sensitive-data detection rate** | Đo dấu hiệu rò rỉ, sau đó điều tra có kiểm soát, tránh lưu payload thô vào báo cáo. |
| **Consent-gating correctness** | Không phát event hoặc tạo định danh không hợp lệ khi bị từ chối/chưa đủ điều kiện. |
| **Destination parity** | Mỗi nơi nhận đúng trường được duyệt và không nhận trường dư. |
| **Retention compliance** | Raw events và bản sao được xử lý sau thời hạn theo chính sách. |
| **Metric stability** | Funnel, conversion, latency vẫn đáp ứng mục đích phân tích với sai số được hiểu rõ. |
| **Deletion propagation** | Yêu cầu xóa hoặc thu hồi có thể được xử lý phù hợp xuyên các hệ thống liên quan. |

Cách kiểm thử thực tế:

1. **Unit test:** schema allowlist từ chối event name và property ngoài danh mục, enum bất hợp lệ, chuỗi quá dài.
2. **Integration test:** mô phỏng người dùng chưa lựa chọn/đã từ chối/đã cho phép rồi kiểm network request, cookie, localStorage, batch queue.
3. **End-to-end test:** kiểm payload từ trình duyệt tới collector, kho analytics và destination; nhất là page_url, referrer, device metadata.
4. **Synthetic PII test:** đưa dữ liệu kiểm thử có chuỗi email, điện thoại, token giả, URL chứa định danh vào các màn hình; xác minh không bị truyền.
5. **Đánh giá thay đổi UI/SDK:** kiểm lại khi có form mới, autocapture, replay, tag, SDK update, A/B testing hoặc chuyển routing.
6. **Giám sát production an toàn:** xem thống kê trường/tỉ lệ vi phạm và mẫu đã làm sạch dưới quyền hạn chế; không đưa PII phát hiện được vào bảng giám sát rộng.

PII scanning dựa trên regex **không đầy đủ**: các giá trị nhận dạng gián tiếp, mã nội bộ, dữ liệu sức khỏe tự do hoặc kết hợp thuộc tính vẫn có thể lọt qua. Bởi vậy, thiết kế allowlist và giảm dữ liệu từ nguồn vẫn là kiểm soát quan trọng nhất.

## 14. Ví dụ xuyên suốt: đo hiệu quả tìm kiếm sản phẩm

Đội sản phẩm muốn biết tính năng bộ lọc có làm tăng tỉ lệ tìm được kết quả phù hợp hay không.

### 14.1. Thiết kế ban đầu nhiều dữ liệu

~~~json
{
  "event_name": "search_performed",
  "user_email": "customer@example.com",
  "session_id": "sess_very_long_lived",
  "page_url": "/search?q=thuoc-dieu-tri-benh-X&campaign=abc",
  "query_text": "thuoc dieu tri benh X",
  "device_fingerprint": "fp_01a...",
  "results": [
    { "product_id": "123", "price": 100000 }
  ],
  "duration_ms": 1234
}
~~~

Rủi ro: email xác định trực tiếp; URL và query bộc lộ quan tâm sức khỏe; fingerprint tăng khả năng theo dõi; danh sách kết quả và timestamp chính xác có thể giúp lập hồ sơ hành vi; payload gửi sang nhiều bên làm mở rộng phạm vi.

### 14.2. Thiết kế tối thiểu cho câu hỏi sản phẩm

~~~json
{
  "event_name": "search_performed",
  "event_version": 2,
  "properties": {
    "filter_used": true,
    "result_count_bucket": "11_50",
    "duration_bucket": "1_3s",
    "platform": "web"
  }
}
~~~

Nếu muốn đo tỉ lệ chuyển đổi sau tìm kiếm, hãy kiểm tra liệu một **chỉ số funnel được tính trong server** hoặc một ID phiên ngắn hạn theo mục đích có đủ không; không mặc định cần email hay định danh thiết bị dài hạn.

### 14.3. Cần phối hợp giữa các nhóm

- **Product:** định nghĩa câu hỏi cần đo và phép đo đủ chính xác.
- **Engineering:** xây wrapper, registry schema, gating, route normalization, collector validation.
- **Data/Analytics:** kiểm tra metric, tổng hợp, giới hạn quyền query và độ hạt phân tích.
- **Security:** kiểm tra đường rò rỉ, giám sát destination, quy trình ứng phó và truy cập kho sự kiện.
- **Privacy/Legal:** xác định mục đích, thông báo, điều kiện xử lý, quyền chủ thể dữ liệu, chia sẻ và retention theo quy định áp dụng.

Cần đánh giá tác động quyền riêng tư khi hoạt động xử lý có nguy cơ đáng kể hoặc thuộc trường hợp phải đánh giá theo quy định áp dụng; việc dùng SDK analytics không tự loại trừ nghĩa vụ này.

## 15. Xử lý sự cố gửi nhầm dữ liệu cá nhân

Giả sử sau một đợt phát hành, thuộc tính page_url đã được đưa vào một destination analytics, làm lộ đường dẫn có mã xác thực.

Quy trình ứng phó nên gồm:

1. **Chặn dòng dữ liệu tiếp diễn:** tắt mapping/tag vi phạm, triển khai fix route normalization hoặc ngăn thu property ở collector; kiểm tra SDK có tự gắn URL.
2. **Bảo toàn thông tin điều tra an toàn:** ghi nhận khoảng thời gian, phiên bản ứng dụng, các event/destination liên quan; không sao chép token hoặc payload nhạy cảm vào ticket/chat.
3. **Khoanh vùng ảnh hưởng:** xác định loại dữ liệu, số lượng event, tài khoản/nhóm có thể bị ảnh hưởng, bên đã nhận và khả năng liên kết lại.
4. **Thực hiện biện pháp bảo vệ:** nếu token truy cập/mã xác thực bị lộ, đánh giá vô hiệu hóa/thu hồi, yêu cầu làm mới thông tin xác thực hoặc biện pháp kỹ thuật phù hợp.
5. **Xử lý dữ liệu đã phát tán:** yêu cầu xóa/giảm truy cập ở kho nội bộ và các destination, theo dõi kết quả, xử lý bản sao và ngoại lệ lưu giữ.
6. **Đánh giá quyền riêng tư:** phối hợp bên phụ trách để đánh giá tác động, nghĩa vụ thông báo hoặc các bước khắc phục theo luật, hợp đồng và quy trình áp dụng.
7. **Ngăn tái diễn:** thêm test có URL chứa token giả, kiểm tra tag manager, schema deny-by-default, cảnh báo trường mới và quy trình phê duyệt thay đổi.

**Lưu ý:** việc ngừng tracking hôm nay không tự xóa sự kiện đã truyền hôm qua. Đóng sự cố chỉ khi đã kiểm tra cả luồng truyền mới và dữ liệu đã có trong những hệ thống liên quan.

## 16. Những lỗi thường gặp

| Lỗi | Tác động | Cách phòng ngừa |
| --- | --- | --- |
| “Thu trước, phân tích sau” | Mục đích mơ hồ, giữ nhiều dữ liệu không cần, tăng rủi ro. | Viết câu hỏi đo lường và schema trước khi phát triển. |
| Dùng SDK autocapture mặc định | Form, DOM, URL, thuộc tính có thể bị thu ngoài dự kiến. | Tắt tính năng không cần, allowlist và kiểm payload thực. |
| Dùng full URL/referrer | Lộ email, token, dữ liệu nhạy cảm trong path/query/fragment. | Route template, kiểm trường và cấu hình referrer phù hợp. |
| Hash email rồi gọi là “ẩn danh” | Vẫn có thể dò lại hoặc liên kết nhiều nguồn. | Đánh giá khả năng nhận diện, tránh identifier nếu không cần. |
| Chỉ loại PII ở dashboard | Raw events và destination vẫn chứa dữ liệu. | Giảm từ nguồn; kiểm collector, kho và mọi đích nhận. |
| Bật analytics trước khi kiểm purpose | Có thể thu/truyền dữ liệu khi chưa đủ điều kiện. | Purpose gate trước khởi tạo/gửi; test trạng thái thay đổi. |
| Dùng chung ID cho CRM và quảng cáo | Dễ tạo hồ sơ hành vi xuyên mục đích. | Cách ly mục đích, hạn chế linkage và thẩm định chia sẻ. |
| Lưu raw events vô hạn | Tăng chi phí, rủi ro truy cập, khó đáp ứng quyền xóa. | Retention có lý do và thực thi qua bản sao/destination. |
| Regex “xóa PII” là biện pháp duy nhất | Bỏ sót mã nội bộ, thuộc tính nhạy cảm và kết hợp dữ liệu. | Allowlist schema, giảm độ hạt, quét bổ sung và test. |
| Khi lỗi thì ghi cả payload bị từ chối | Log và dead-letter queue trở thành nơi rò rỉ thứ cấp. | Chỉ log mã lỗi, tên field, event type và số đếm an toàn. |
| Cho rằng tổng hợp luôn ẩn danh | Nhóm quá nhỏ dễ dẫn đến suy luận. | Kiểm group size, độ hạt và khả năng liên kết dữ liệu ngoài. |

## 17. Checklist trước khi phát hành event mới

- [ ] Mục đích, câu hỏi đo lường, người sở hữu và quyết định dùng metric đã được viết rõ.
- [ ] Đã đánh giá liệu chỉ số tổng hợp có đủ và cần identifier hay không.
- [ ] Tên event, property, kiểu dữ liệu, enum và giới hạn độ dài có trong tracking plan.
- [ ] Không có email, số điện thoại, token, nguyên văn form, tìm kiếm, URL/referrer hay bí mật trong payload.
- [ ] Đã kiểm metadata tự động của SDK, tag manager, autocapture, replay và các plugin đi kèm.
- [ ] Kiểm tra điều kiện xử lý, trạng thái lựa chọn của người dùng và cơ chế thay đổi/thu hồi khi áp dụng.
- [ ] Wrapper và collector cùng dùng nguyên tắc allowlist; property lạ bị từ chối an toàn.
- [ ] Các destination chỉ nhận event/property cần thiết và có kiểm soát quyền, mục đích, retention.
- [ ] Raw events, tổng hợp, cache, queue, backup, export có chính sách lưu giữ và xóa.
- [ ] Cơ chế quyền của chủ thể dữ liệu và thông báo minh bạch đã được xem xét.
- [ ] Unit, integration và end-to-end test kiểm payload thực, trường nhạy cảm và trạng thái consent.
- [ ] Có cảnh báo schema drift, rò rỉ dữ liệu, destination lạ và playbook xử lý sự cố.
- [ ] Các rủi ro đặc biệt hoặc thay đổi đáng kể đã được đánh giá tác động quyền riêng tư khi cần.

## 18. Câu hỏi tự kiểm tra và bài tập

**Câu hỏi 1:** Một nhóm muốn đo tỉ lệ nhấn nút “Hoàn tất thanh toán”. Họ đề xuất gửi event kèm email, giỏ hàng chi tiết, số điện thoại và loại thiết bị. Hãy xác định trường nào thực sự cần cho câu hỏi đo lường và đề xuất schema thay thế.

**Câu hỏi 2:** Vì sao băm email trước khi gửi sang analytics vẫn có thể là xử lý dữ liệu cá nhân? Trong trường hợp nào hoàn toàn không cần identifier?

**Câu hỏi 3:** Dù JSON event do ứng dụng tạo không có IP hay cookie ID, điều gì khác trong luồng SDK → collector → nhà cung cấp có thể khiến analytics nhận được những trường này?

**Câu hỏi 4:** Người dùng từ chối tracking analytics nhưng trình duyệt đã đưa ba event vào local queue. Khi mạng trở lại, ứng dụng phải xem xét gì trước khi gửi hàng đợi đó?

**Bài tập thực hành:** thiết kế tracking cho luồng đăng ký gồm ba bước: nhập thông tin, xác minh liên hệ, hoàn tất. Sản phẩm cần biết bước nào gây bỏ cuộc và so sánh hai biến thể giao diện. Hãy:

1. Đưa ra tối đa bốn loại event có mục đích rõ ràng.
2. Tạo bảng schema cho mỗi event và giải thích vì sao không cần thu nội dung form.
3. Mô tả cách đếm funnel nếu không cần user ID; nếu cần theo phiên, nêu phạm vi và vòng đời identifier.
4. Phác thảo kiểm tra SDK, consent, collector, destination và retention.
5. Định nghĩa ít nhất ba ca kiểm thử có dữ liệu giả (email, mã OTP, URL reset) để chứng minh payload không rò rỉ.
6. Nêu cách xử lý nếu tìm thấy số điện thoại trong sự kiện đã truyền đến bên thứ ba.

**Kết luận:** giảm dữ liệu trong event tracking là một quyết định thiết kế từ **mục đích đo lường** đến **schema, SDK, collector, lưu trữ, chia sẻ và xóa**. Thu đúng số liệu cần dùng, với mức nhận dạng và độ chi tiết thấp nhất đáp ứng được mục tiêu, giúp analytics hữu ích đồng thời giảm nguy cơ gây hại đến quyền riêng tư của người dùng.

