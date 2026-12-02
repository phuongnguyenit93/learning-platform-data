# Limited data: giới hạn dữ liệu theo mục đích sử dụng

## 1. “Limited data” nghĩa là gì?

Trong bài học **Khái niệm tối giản**, **limited data** được hiểu là cách tiếp cận **giới hạn dữ liệu ở mức cần thiết cho một mục đích xác định**: thu thập đúng trường, xử lý đúng đối tượng, dùng đúng độ chi tiết, cấp cho đúng người, chia sẻ đúng phạm vi và chỉ lưu trong thời gian phù hợp. Đây là cách hiện thực hóa nguyên tắc **data minimization (tối thiểu hóa dữ liệu)** xuyên suốt vòng đời, không chỉ giới hạn số lượng trường trên một biểu mẫu.

Ví dụ, chức năng giao hàng cần địa chỉ người nhận, nhưng nhân viên xem báo cáo doanh thu theo tỉnh có thể chỉ cần **tỉnh và số tiền tổng hợp**, không cần họ tên, số điện thoại và địa chỉ cụ thể. Cùng một nguồn dữ liệu, **mục đích khác nhau dẫn đến phạm vi được phép xử lý khác nhau**.

Thuật ngữ “limited data” có thể được sử dụng theo nghĩa chuyên biệt trong một số ngành hoặc quy định. Trong phạm vi bài học thuộc module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, thuật ngữ này chỉ **thực hành giới hạn dữ liệu dựa trên nhu cầu xử lý đã xác định**; không mặc nhiên đồng nghĩa với một loại tập dữ liệu được định nghĩa riêng trong văn bản pháp luật.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định **nhu cầu dữ liệu tối thiểu có thể giải thích được** cho một chức năng hoặc quy trình.
- Phân biệt giới hạn dữ liệu với chỉ che hiển thị, mã hóa hoặc phân quyền.
- Thiết kế các ranh giới ở lúc thu thập, truy vấn, truyền, ghi log, sao lưu, kiểm thử và xóa.
- Đặt tiêu chí kiểm tra để biết hệ thống có thực sự giảm phạm vi dữ liệu hay không.

## 2. Vì sao cần giới hạn dữ liệu?

Một hệ thống càng giữ và nhân bản nhiều dữ liệu, số vị trí phải bảo vệ, kiểm kê và xóa càng tăng. Dữ liệu thừa có thể xuất hiện ở biểu mẫu, API, hàng đợi, báo cáo, file xuất và các hệ thống của đối tác. Dù quyền truy cập hiện tại đang đúng, bản sao và tính năng mới vẫn có thể tạo rủi ro mới.

**Giới hạn dữ liệu** giúp:

1. **Giảm hậu quả khi bị lộ hoặc sử dụng sai:** nếu log chỉ lưu trạng thái giao dịch, một sự cố lộ log ít có khả năng tiết lộ thông tin nhận dạng hơn so với log chứa toàn bộ request.
2. **Giảm diện tích phải bảo vệ:** ít bản sao chứa dữ liệu nhạy cảm đồng nghĩa ít quyền truy cập, nơi lưu và kênh chia sẻ cần kiểm soát.
3. **Giữ mục đích xử lý rõ ràng:** trường dữ liệu nào không gắn với yêu cầu cụ thể trở thành ứng viên để bỏ hoặc thay bằng dữ liệu ít chi tiết hơn.
4. **Hỗ trợ vòng đời dữ liệu:** biết dữ liệu phục vụ việc gì giúp xác định lúc không còn cần và điều kiện xóa phù hợp với nghĩa vụ lưu giữ.
5. **Giảm chi phí vận hành:** ít dữ liệu không cần thiết hơn có thể giảm lưu trữ, truyền tải, kiểm thử, rà soát quyền và xử lý yêu cầu liên quan đến dữ liệu.

Giảm dữ liệu không có nghĩa phải xóa mù quáng. Có dữ liệu cần giữ vì giao dịch chưa hoàn tất, xử lý sự cố, an toàn hệ thống hoặc nghĩa vụ lưu trữ. Quyết định đúng cần cân bằng nhu cầu có thể chứng minh, yêu cầu bảo vệ, tính chính xác và quy định áp dụng.

## 3. Giới hạn theo những chiều nào?

Nhiều thiết kế chỉ hỏi “cần những cột nào?”. Một chính sách hiệu quả phải đặt giới hạn cho cả **sáu chiều** sau:

| Chiều giới hạn | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Loại trường (attributes)** | Chức năng cần chính xác trường nào? | Gửi email xác nhận chỉ cần địa chỉ email; không mặc định yêu cầu ngày sinh. |
| **Phạm vi bản ghi (subjects/rows)** | Cần dữ liệu của ai hoặc những giao dịch nào? | Nhân viên giao hàng chỉ truy cập các đơn được phân công, không toàn bộ khách hàng. |
| **Mức độ chi tiết (granularity)** | Có thể dùng giá trị tổng hợp, vùng hoặc trạng thái thay cho dữ liệu gốc không? | Báo cáo khu vực dùng số đơn theo tỉnh, không dùng địa chỉ nhà. |
| **Thời gian (time)** | Cần dữ liệu của giai đoạn nào và giữ đến khi nào? | Màn hình theo dõi dùng sự kiện gần đây thay vì đọc toàn bộ lịch sử nếu không cần. |
| **Mục đích và người nhận (purpose/recipient)** | Ai hoặc hệ thống nào cần dùng cho tác vụ nào? | Đối tác giao vận nhận thông tin giao hàng cần thiết, không nhận lịch sử mua sắm. |
| **Số bản sao và kênh (copies/channels)** | Có cần gửi, ghi lại hoặc nhân bản dữ liệu không? | Event gửi mã đơn và trạng thái, không đính kèm toàn bộ hồ sơ khách hàng. |

**Lưu ý:** bản ghi nhiều trường nhưng được phân quyền có thể vẫn chứa dữ liệu thừa; ngược lại, trường ít nhưng được gửi tới mọi hệ thống cũng có thể vượt phạm vi cần thiết. Các chiều phải được xem xét cùng nhau.

### Quy tắc thiết kế

> Với mỗi trường, bản ghi, bản sao hoặc người nhận, hãy yêu cầu một lý do phục vụ mục đích đã nêu. Nếu không có lý do được xác nhận, ưu tiên loại bỏ, giới hạn hoặc thay bằng dữ liệu ít chi tiết hơn.

## 4. Biến nhu cầu nghiệp vụ thành “hợp đồng dữ liệu tối thiểu”

Trước khi tạo biểu mẫu, API hay job đồng bộ, đội phát triển nên viết ra **hợp đồng dữ liệu tối thiểu** cho từng mục đích. Đây có thể là tài liệu thiết kế hoặc metadata gắn với schema; điều cần thiết là quyết định được ghi lại và kiểm chứng được.

### Ví dụ: quy trình đặt hàng

Giả sử cửa hàng trực tuyến có ba chức năng: thanh toán, giao hàng và báo cáo kinh doanh.

| Chức năng | Dữ liệu thực sự phục vụ mục đích | Dữ liệu cần tránh hoặc giới hạn |
| --- | --- | --- |
| **Tạo đơn** | Mã hàng, số lượng, giá tại thời điểm đặt, thông tin liên hệ/giao nhận phù hợp hình thức nhận hàng. | Không tự thu số giấy tờ, ngày sinh hoặc danh bạ nếu chức năng không cần. |
| **Giao hàng** | Mã đơn, tên và cách liên lạc của người nhận, địa chỉ giao hàng, ghi chú giao hàng cần thiết. | Không chuyển lịch sử mua hàng, phương thức thanh toán hay dữ liệu tài khoản khác cho bên giao vận. |
| **Báo cáo doanh thu theo tỉnh** | Tỉnh, khoảng thời gian, tổng đơn và tổng tiền. | Không đưa email, số điện thoại hoặc địa chỉ đầy đủ vào bảng tổng hợp. |

Đối với biểu mẫu, yêu cầu **bắt buộc/không bắt buộc** cần được quyết định theo từng luồng. Chẳng hạn đơn nhận tại cửa hàng có thể không cần địa chỉ giao hàng. Trường “tiện sau này có thể dùng” không phải bằng chứng đủ để thu thập ngay.

### Mẫu hợp đồng xử lý

~~~yaml
# Tài liệu chính sách minh họa; không phải cấu hình tự chạy.
data_flow: delivery_assignment
purpose: deliver_assigned_order
owner: order_operations
source: order_service
recipient: contracted_delivery_provider
allowed_fields:
  - order_reference
  - recipient_name
  - delivery_contact
  - delivery_address
  - delivery_instructions
row_scope: only_orders_assigned_to_recipient
granularity: only_details_required_for_delivery
allowed_use: delivery_and_related_support
retention_rule: approved_delivery_data_schedule
logs: metadata_only_without_recipient_details
on_purpose_end: delete_or_deidentify_under_approved_policy
review_trigger: provider_or_purpose_change
~~~

Điểm cốt lõi của hợp đồng này là **phạm vi được phép**. Trường nào được nhận, bao nhiêu bản ghi, dùng để làm gì, sau bao lâu phải xóa và điều kiện nào buộc xem lại đều được mô tả. Nhãn phân loại, chẳng hạn “confidential” đối với địa chỉ giao hàng, là đầu vào để lựa chọn kiểm soát nhưng **không tự thay thế hợp đồng mục đích**.

## 5. Thực thi giới hạn từ lúc thiết kế hệ thống

### 5.1. Giới hạn ngay tại đầu vào

Tại biểu mẫu và API, chỉ yêu cầu trường thực sự phục vụ tác vụ. Phía máy chủ phải kiểm tra danh sách trường cho phép, vì việc ẩn một ô trên giao diện không ngăn client gửi thêm dữ liệu.

Ví dụ, API đăng ký nhận bản tin chỉ cho phép email và lựa chọn nhận thông tin:

~~~json
{
  "email": "customer@example.test",
  "newsletter_opt_in": true
}
~~~

Nếu client gửi kèm địa chỉ, ngày sinh hoặc ghi chú tự do, máy chủ cần có quy tắc xử lý rõ ràng (ví dụ từ chối thuộc tính không khai báo). Cách này tránh tích lũy dữ liệu thừa do schema mở rộng vô thức.

Trong biểu mẫu có trường văn bản tự do, người dùng có thể nhập thông tin nhạy cảm ngoài dự kiến. Vì vậy, thiết kế nên giảm nhu cầu nhập tự do, đưa hướng dẫn rõ và áp dụng kiểm soát phù hợp cho dữ liệu tiếp nhận.

### 5.2. Giới hạn ngay tại truy vấn

Truy vấn nên chọn **đúng cột, đúng bản ghi** phục vụ thao tác, thay vì chọn tất cả rồi lọc ở tầng giao diện.

~~~sql
-- Ví dụ minh họa: thông tin tối thiểu để xử lý đơn được phân công.
SELECT order_reference, recipient_name, delivery_address
FROM delivery_assignments
WHERE assigned_operator_id = :current_operator_id
  AND status = 'READY_FOR_DELIVERY';
~~~

Điều kiện lọc trong ví dụ chỉ minh họa ý tưởng. Triển khai thực tế phải bảo đảm danh tính người thao tác được xác thực và quyền đối với từng bản ghi được cưỡng chế ở tầng tin cậy; không tin tham số định danh mà client tự gửi. Tùy kiến trúc, có thể dùng phép chiếu trường (projection), quyền ở tầng dịch vụ, cơ chế kiểm soát hàng/cột và phân quyền truy vấn.

### 5.3. Giới hạn khi gửi qua API, message và đối tác

Thay vì chuyển toàn bộ đối tượng khách hàng giữa các dịch vụ, dùng DTO hoặc payload chuyên biệt theo mục đích. Trong một sự kiện “đơn đã giao”, bên nhận có thể chỉ cần mã đơn, thời điểm và trạng thái. Mỗi trường thêm vào payload làm tăng số bên có thể lưu giữ và tái sử dụng trường đó.

Đối với bên thứ ba, giới hạn cả **trường dữ liệu, phạm vi đối tượng, mục đích được phép, thời gian lưu và việc chia sẻ tiếp**. Cần có cơ chế kiểm soát, thỏa thuận và bằng chứng thích hợp; gửi ít dữ liệu mà không kiểm soát bên nhận vẫn chưa giải quyết đầy đủ rủi ro.

### 5.4. Giới hạn trong phân tích và hiển thị

Khi nhu cầu chỉ là xu hướng, cân nhắc dữ liệu tổng hợp thay cho dữ liệu theo cá nhân. Khi cần đối chiếu, có thể dùng định danh tham chiếu với quyền ánh xạ riêng. Màn hình hỗ trợ có thể chỉ hiển thị một phần số điện thoại, nhưng chức năng gọi giao hàng vẫn cần cách truy cập được kiểm soát đến số đầy đủ.

**Masking** giảm thông tin hiển thị; **bút danh hóa** giảm khả năng liên kết trực tiếp nhưng không bảo đảm ẩn danh; **ẩn danh hóa** phải được đánh giá dựa trên khả năng nhận diện lại trong bối cảnh thực tế. Đây là các kỹ thuật hỗ trợ giới hạn mức chi tiết hoặc mức phơi lộ; chúng không biện minh cho việc thu thập dữ liệu không cần thiết từ đầu.

Một báo cáo tổng hợp có nhóm quá nhỏ đôi khi vẫn cho phép suy ra thông tin của một cá nhân. Cần xem xét ngưỡng nhóm, quyền truy cập và khả năng kết hợp với nguồn dữ liệu khác trước khi mở rộng phạm vi chia sẻ.

### 5.5. Giới hạn log và dữ liệu quan sát

Log cần đủ thông tin phục vụ chẩn đoán và điều tra, nhưng tránh ghi toàn bộ nội dung request, response, header chứa token hoặc trường thông tin cá nhân.

~~~json
{
  "event": "delivery_assignment_failed",
  "order_reference": "ORD-EXAMPLE-104",
  "error_code": "PROVIDER_TIMEOUT",
  "trace_id": "trace-example-01"
}
~~~

Đây là ví dụ log có chủ đích hạn chế chi tiết người nhận. Tuy nhiên **mã đơn và trace ID cũng phải được đánh giá**, vì chúng có thể dùng để truy ngược đến cá nhân qua hệ thống khác. Cần xác định ai được đọc log, thời gian lưu log và quy tắc che dữ liệu trước khi ghi. Nếu cần thông tin sâu để điều tra sự cố, nên sử dụng cơ chế thu thập bổ sung được phê duyệt và có thời hạn, thay vì bật ghi toàn bộ dữ liệu nhạy cảm mặc định.

### 5.6. Giới hạn bản sao, sao lưu và dữ liệu kiểm thử

- **Bản sao và kho phân tích:** chỉ sao chép trường cần cho mục đích; rà soát bảng trung gian, hàng đợi, file CSV và cache. Không mặc định nhân toàn bộ bảng sản xuất.
- **Dữ liệu kiểm thử:** ưu tiên dữ liệu sinh tổng hợp; nếu dùng dữ liệu thật đã khử định danh, phải kiểm tra rủi ro liên kết và phạm vi cần dùng. Tránh đưa khóa thật, token thật hoặc bản sao nguyên trạng vào môi trường thử nghiệm.
- **Backup:** giới hạn quyền tạo/đọc/phục hồi, cấu hình chu kỳ giữ/xóa và kiểm soát khả năng dữ liệu đã xóa xuất hiện lại sau phục hồi. Có thể không xóa ngay từng bản ghi ở mọi bản sao lưu; cần cơ chế chính sách phù hợp để dữ liệu hết hạn được xử lý khi phục hồi và bản backup hết chu kỳ.

## 6. Limited data trong vòng đời dữ liệu

Giới hạn dữ liệu hiệu quả phải được áp dụng ở **mọi bước xử lý**. Một trường không thu thập thì không thể bị lộ trong hệ thống; một trường đã thu thập vẫn cần được hạn chế sử dụng, sao chép và lưu giữ.

~~~mermaid
flowchart TD
    A["Xác định mục đích và nhu cầu cần thiết"] --> B{"Có cần dữ liệu này không?"}
    B -- "Không" --> C["Không thu thập hoặc loại khỏi luồng"]
    B -- "Có" --> D["Giới hạn trường, bản ghi, độ chi tiết"]
    D --> E["Phân loại nhạy cảm và gắn quyền theo mục đích"]
    E --> F["Giới hạn truy vấn, chia sẻ, log, bản sao"]
    F --> G{"Còn mục đích hoặc nghĩa vụ lưu giữ?"}
    G -- "Có" --> H["Bảo vệ, kiểm tra và đánh giá lại"]
    H --> G
    G -- "Không" --> I["Xóa hoặc xử lý theo chính sách đã phê duyệt"]
~~~

**Thu thập:** mỗi trường có lý do rõ ràng; dữ liệu tùy chọn thực sự là tùy chọn. **Lưu và xử lý:** lựa chọn mức chi tiết, lượng bản ghi và quyền phù hợp. **Chia sẻ:** hạn chế bên nhận và mục đích, không gộp dữ liệu dư vào payload. **Duy trì:** kiểm tra các dữ liệu không còn dùng nhưng vẫn lưu trong cache, log, báo cáo, bản xuất. **Kết thúc:** xóa, ẩn danh hoặc xử lý theo retention đã được phê duyệt và yêu cầu hiện hành.

### Retention: giới hạn thời gian cũng là giới hạn dữ liệu

Một bảng chỉ có ba trường nhưng lưu mãi mọi bản ghi vẫn có thể vi phạm nguyên tắc tối thiểu hóa. Chính sách lưu giữ cần xác định:

1. **Điểm bắt đầu đếm thời gian:** lúc tạo, lúc kết thúc đơn, lúc đóng hồ sơ hoặc mốc phù hợp.
2. **Điều kiện tiếp tục giữ:** xử lý nghiệp vụ, nghĩa vụ hiện hành, sự cố đang điều tra hoặc yêu cầu lưu trữ đã được phê duyệt.
3. **Hành động khi hết hạn:** xóa, ẩn danh được đánh giá phù hợp hoặc chuyển trạng thái theo chính sách.
4. **Phạm vi thực thi:** dữ liệu chính, cache, search index, báo cáo, bản xuất, log và bản sao lưu theo cách có thể triển khai.
5. **Bằng chứng:** job đã chạy, số bản ghi xử lý, lỗi xóa, cách khắc phục và kiểm tra sau khôi phục.

Không gán cùng một thời hạn tùy ý cho mọi tập dữ liệu. Thời hạn phải xuất phát từ mục đích, nhu cầu vận hành, nghĩa vụ áp dụng và chính sách được chấp thuận. **Phân loại nhạy cảm và retention liên quan nhưng là hai quyết định khác nhau.**

## 7. Đo lường hệ thống có thực sự dùng “limited data”

Nếu chỉ có khẩu hiệu “thu thập ít dữ liệu”, rất khó đánh giá kết quả. Với từng luồng xử lý, nên xác định tiêu chí có thể quan sát:

| Câu hỏi kiểm tra | Bằng chứng có thể thu thập |
| --- | --- |
| Tại sao trường này tồn tại? | Trường gắn với yêu cầu nghiệp vụ, mục đích và chủ sở hữu. |
| Client có gửi thêm dữ liệu ngoài hợp đồng không? | Kiểm tra schema và kết quả từ chối/loại bỏ trường không được phép. |
| API có trả quá nhiều bản ghi hoặc trường không? | Bài kiểm tra quyền theo đối tượng, kiểm tra payload và DTO. |
| Dữ liệu nhạy cảm có đi vào log không? | Kiểm tra mẫu log được tạo từ ca kiểm thử với giá trị giả. |
| Đối tác có nhận đúng dữ liệu cần thiết không? | Hợp đồng dữ liệu, payload mẫu và danh sách bên nhận được phê duyệt. |
| Dữ liệu hết hạn có được xử lý không? | Tỷ lệ bản ghi quá hạn, kết quả job retention, lỗi và thời gian khắc phục. |
| Bản sao và môi trường kiểm thử có dữ liệu vượt phạm vi không? | Danh mục nguồn đích, kiểm tra dữ liệu mẫu, chu kỳ xóa bản sao. |

Có thể theo dõi các chỉ số như **tỷ lệ trường có mục đích được ghi nhận**, **số trường nhạy cảm trong payload**, **số bản xuất không còn sử dụng**, **số bản ghi đã quá hạn mà chưa xử lý**, và **tần suất phát hiện dữ liệu nhạy cảm trong log**. Chỉ số là công cụ phát hiện vấn đề; không nên tự coi số trường ít hơn đồng nghĩa hệ thống đã an toàn hoặc tuân thủ.

## 8. Các nhầm lẫn cần tránh

| Nhầm lẫn | Vấn đề | Cách xử lý |
| --- | --- | --- |
| “Đã mã hóa nên có thể thu thập thêm.” | Mã hóa bảo vệ một số trạng thái dữ liệu nhưng không tạo ra mục đích sử dụng cần thiết. | Xác định nhu cầu trước, rồi bảo vệ dữ liệu được phép xử lý. |
| “Chỉ cần ẩn trường trên UI.” | API, dữ liệu nền và log có thể vẫn chứa giá trị đầy đủ. | Giới hạn dữ liệu tại nguồn, truy vấn, payload và quyền ở phía máy chủ. |
| “Chỉ dùng vài cột tức là đã tối thiểu.” | Vẫn có thể truy cập quá nhiều khách hàng hoặc giữ quá lâu. | Đánh giá đồng thời trường, bản ghi, độ chi tiết, thời gian, bên nhận và bản sao. |
| “Dữ liệu đã băm chắc chắn vô danh.” | Giá trị băm có thể bị dò hoặc liên kết với nguồn khác. | Đánh giá khả năng tái nhận diện; áp dụng quyền và mục đích phù hợp. |
| “Chỉ cần xóa ở database chính.” | Dữ liệu có thể còn trong cache, search index, file xuất, log hoặc backup. | Lập bản đồ bản sao và kế hoạch xử lý theo vòng đời. |
| “Càng ít dữ liệu càng tốt trong mọi trường hợp.” | Bỏ dữ liệu bắt buộc có thể gây sai nghiệp vụ, khó kiểm toán hoặc vi phạm nghĩa vụ lưu giữ. | Giữ đúng mức cần thiết và có bằng chứng cho quyết định. |
| “Đã được chia sẻ một lần thì đối tác dùng tùy ý.” | Việc dùng lại có thể vượt mục đích ban đầu. | Ràng buộc phạm vi sử dụng, chia sẻ tiếp, thời gian lưu và kiểm tra định kỳ. |

## 9. Tình huống áp dụng: chuẩn hóa một luồng hỗ trợ khách hàng

Một đội chăm sóc khách hàng đang gặp khó vì hệ thống hỗ trợ lưu toàn bộ thông tin giao hàng, lịch sử mua sắm, số điện thoại, email và ghi chú tự do trong mỗi yêu cầu. Nhân viên cần giải quyết câu hỏi “đơn đã giao chưa?” nhưng trang hỗ trợ lại tải toàn bộ hồ sơ khách hàng.

**Cách phân tích theo limited data:**

1. **Đặt mục đích:** xác nhận trạng thái giao hàng của một đơn cụ thể và hỗ trợ sự cố liên quan.
2. **Chọn đúng dữ liệu:** mã đơn, trạng thái giao, thời điểm cập nhật và dấu hiệu lỗi. Chỉ khi cần liên hệ mới truy cập kênh liên lạc phù hợp.
3. **Giới hạn theo bản ghi:** chỉ truy vấn đơn đang được khách hàng yêu cầu hỗ trợ; quyền của nhân viên phải gắn với phạm vi công việc.
4. **Giới hạn độ chi tiết:** mặc định che số liên lạc, không hiển thị địa chỉ đầy đủ nếu vấn đề chỉ liên quan đến trạng thái.
5. **Giới hạn kênh phụ:** log chỉ ghi mã tham chiếu và mã lỗi thích hợp, không lưu nội dung đầy đủ của hồ sơ.
6. **Giới hạn thời gian:** hồ sơ hỗ trợ, tệp đính kèm và bản xuất phải tuân lịch lưu giữ được chấp thuận; đóng yêu cầu không tự đồng nghĩa phải xóa ngay mọi chứng cứ.
7. **Kiểm chứng:** kiểm tra API, màn hình, log, bản xuất và dữ liệu kiểm thử bằng các tài khoản có quyền khác nhau.

Giả sử một lỗi cần chẩn đoán sâu. Đội vận hành có thể thiết kế cơ chế truy cập bổ sung có lý do, thời hạn và giám sát, thay vì đặt chế độ xem toàn bộ dữ liệu làm mặc định. Điều này vẫn đáp ứng nghiệp vụ nhưng giảm lượng dữ liệu nhạy cảm tiếp xúc hằng ngày.

## 10. Bài tập thực hành

**Đề bài.** Một nhóm phân tích muốn đánh giá tỷ lệ giao hàng đúng hạn theo tỉnh trong 90 ngày gần đây. Dữ liệu nguồn có các cột: mã đơn, họ tên, số điện thoại, địa chỉ đầy đủ, tỉnh, thời gian nhận đơn, thời gian giao, trạng thái, tổng tiền và mã nhân viên giao hàng. Nhóm đề xuất sao chép cả bảng sang kho phân tích và lưu vô thời hạn.

Hãy thiết kế phương án limited data, làm rõ:

- Những trường và bản ghi thực sự cần để tính tỷ lệ đúng hạn.
- Có cần giữ dữ liệu từng đơn trong kho phân tích hay có thể tổng hợp sớm hơn.
- Quyền truy cập, việc xuất báo cáo, log, retention và điều kiện xóa.
- Cách xác minh số liệu đúng mà không vô tình mở rộng phạm vi xử lý.

**Hướng xử lý tham khảo.** Xác định trước định nghĩa “đúng hạn” và mốc thời gian được duyệt. Chỉ đọc các bản ghi thuộc giai đoạn và trạng thái liên quan; tính chỉ số từ tỉnh, mốc thời gian và trạng thái/điều kiện giao phù hợp. Không mặc định đưa họ tên, số điện thoại, địa chỉ chi tiết hay tổng tiền vào kho nếu chỉ phân tích tỷ lệ đúng hạn. Có thể tổng hợp theo tỉnh và kỳ thời gian ngay ở nguồn hoặc tầng xử lý an toàn, sau đó chỉ chia sẻ các số đếm cần thiết; kiểm tra nhóm quá nhỏ và nguy cơ suy ra từng người. Quy định thời hạn riêng cho dữ liệu trung gian và báo cáo, kiểm tra số liệu bằng dữ liệu thử hoặc truy vấn có kiểm soát, rồi xử lý bản trung gian theo lịch được phê duyệt.

**Câu hỏi tự kiểm tra:** Nếu việc bỏ một trường khiến chỉ số không còn tính chính xác được, bạn sẽ giữ trường đó trong bao lâu, ở tầng nào và cấp cho ai? Nếu không giải thích được những giới hạn này, thiết kế vẫn chưa đủ cụ thể.

Một thiết kế đạt tinh thần **limited data** khi mỗi luồng xử lý có thể giải thích và thực thi ranh giới về **dữ liệu nào, của ai, chi tiết đến đâu, dùng cho mục đích gì, ai được nhận và giữ bao lâu**. Đặt các ranh giới này từ đầu giúp giảm nhu cầu che giấu, hạn chế bản sao và làm cho chính sách phân loại, masking, retention, xóa và bảo vệ dữ liệu trở thành những quyết định nhất quán trong suốt vòng đời.
