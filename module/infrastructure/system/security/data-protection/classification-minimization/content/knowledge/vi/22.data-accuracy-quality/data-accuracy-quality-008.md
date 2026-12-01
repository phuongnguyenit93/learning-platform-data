# Data quality rule: thiết kế, thực thi và quản trị quy tắc chất lượng dữ liệu

## 1. Data quality rule là gì và vì sao quan trọng?

**Data quality rule** (quy tắc chất lượng dữ liệu) là một điều kiện **có định nghĩa, phạm vi, cách kiểm tra và phản ứng rõ ràng** để xác định liệu một giá trị, bản ghi, tập dữ liệu hoặc dòng xử lý có đáp ứng một yêu cầu chất lượng đã được thống nhất hay không. Quy tắc giúp chuyển nhận xét mơ hồ như “dữ liệu phải đúng” thành tiêu chí có thể **thực thi, đo lường, điều tra và cải tiến**.

Ví dụ, trong hệ thống giao hàng, yêu cầu “mã tỉnh phải đúng” có thể được tách thành các kiểm tra:

- **Hợp lệ về mã:** mã tỉnh nằm trong danh mục được chấp nhận tại phiên bản và thời điểm áp dụng.
- **Đầy đủ theo điều kiện:** chỉ bắt buộc có địa điểm giao khi phương thức là giao tới địa chỉ vật lý.
- **Nhất quán:** trạng thái DELIVERED phải tương thích với chuỗi sự kiện nghiệp vụ được chấp nhận.
- **Kịp thời:** thông tin trạng thái dùng để điều phối không vượt ngưỡng độ trễ đã được owner phê duyệt.
- **Chính xác theo thực tế:** địa điểm được khách chọn và dữ liệu bên vận chuyển nhận có khớp với nguồn được xác nhận hay không; không thể chứng minh chỉ bằng regex.

Một quy tắc tốt không chỉ nêu phép kiểm tra mà còn làm rõ **vì sao cần kiểm tra, trường hợp nào không áp dụng, khi không đạt phải làm gì và ai chịu trách nhiệm**.

Trong chương **Accuracy và chất lượng**, bài tập trung vào thiết kế và quản trị các quy tắc này. Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chất lượng dữ liệu còn liên kết với **kiểm kê, phân loại, giới hạn thu thập/chia sẻ, masking, retention, xóa, log, bản sao và dữ liệu kiểm thử**. Dữ liệu sai có thể gây quyết định sai; nhưng cố “sửa” chất lượng bằng cách thu thập càng nhiều dữ liệu cá nhân càng tốt cũng là một sai lầm.

> **Nguyên tắc cốt lõi:** Data quality rule phải phục vụ một mục đích đã xác định, có tiêu chí đủ cụ thể để kiểm thử, dùng lượng dữ liệu tối thiểu cần thiết và có đường xử lý an toàn khi phát hiện vấn đề. Dữ liệu đạt kiểm tra định dạng **không đồng nghĩa** chắc chắn đúng với thế giới thực.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt accuracy với validity, completeness, consistency, uniqueness, timeliness, integrity và các chiều chất lượng khác.
2. Viết rule với **ID, mục đích, phạm vi, logic, ngoại lệ hợp lệ, mức độ ảnh hưởng, owner, hành động và phiên bản**.
3. Triển khai rule ở API, database, pipeline, event, báo cáo và điểm chia sẻ mà không gây overcollection.
4. Thiết kế phản ứng **accept, warn, reject, quarantine, reconcile, request correction hoặc escalate** phù hợp.
5. Theo dõi tỷ lệ lỗi, độ bao phủ, false positive và chất lượng theo nhóm mà không ghi raw dữ liệu nhạy cảm vào hệ giám sát.
6. Kết nối sửa dữ liệu với provenance, quyền, audit, retention, xóa và bản sao.
7. Xây test matrix và tình huống áp dụng cho dữ liệu giao nhận hoặc đặt lịch.

## 2. Phân biệt các chiều chất lượng dữ liệu

Không nên dùng từ “accuracy” để gọi mọi trường hợp vượt validation. Các chiều có mục đích và phương pháp xác minh khác nhau.

| Chiều chất lượng | Câu hỏi cốt lõi | Ví dụ và giới hạn |
| --- | --- | --- |
| **Accuracy – độ chính xác** | Giá trị có phản ánh đúng đối tượng/sự kiện thực tế theo nguồn tham chiếu phù hợp không? | Địa chỉ giao đang lưu có thực sự là địa điểm người nhận chọn? Một chuỗi đúng định dạng chưa đủ trả lời. |
| **Validity – tính hợp lệ** | Giá trị có tuân schema, miền giá trị, định dạng và quy tắc nghiệp vụ xác định không? | delivery_status thuộc tập trạng thái đã công bố. Trạng thái hợp lệ vẫn có thể sai với thực tế. |
| **Completeness – tính đầy đủ** | Các trường/bản ghi cần cho mục đích đã có ở phạm vi áp dụng chưa? | Điểm giao được cung cấp khi giao tại nhà; không ép thu địa chỉ nhà cho nhận tại quầy. |
| **Consistency – tính nhất quán** | Các giá trị/nguồn/phiên bản có mâu thuẫn theo quy tắc đã thống nhất không? | Tổng tiền tính từ chi tiết phù hợp định nghĩa nghiệp vụ; cần xét rounding và thời điểm. |
| **Uniqueness – tính duy nhất** | Có bản ghi trùng về thực thể/sự kiện theo khóa nghiệp vụ được duyệt không? | Một external_order_ref chỉ là duy nhất **trong một tenant/nguồn** nếu đó là hợp đồng thực tế. |
| **Timeliness – tính kịp thời** | Dữ liệu được cập nhật hoặc có mặt đúng lúc tác vụ cần không? | Trạng thái đơn không được cũ quá mức phục vụ điều phối, nếu rule có ngưỡng rõ. |
| **Freshness – độ mới** | Khoảng thời gian từ mốc thay đổi/quan sát tới lúc sử dụng là bao lâu? | updated_at có thể mới nhưng dữ liệu nguồn đã lỗi thời; cần chọn mốc đúng. |
| **Integrity – tính toàn vẹn/quan hệ** | Tham chiếu và chuyển trạng thái có hợp lệ, dữ liệu có bị mất/hỏng trái quy tắc? | shipment.order_ref trỏ tới đơn có quyền và cùng tenant; FK chỉ kiểm tra một phần. |
| **Conformity/standardization** | Dữ liệu có theo chuẩn biểu diễn đã chọn không? | Mã tỉnh theo bảng danh mục có phiên bản; chuẩn hóa Unicode/định dạng ngày nếu cần. |
| **Relevance/fitness for use** | Chất lượng có đủ cho một mục đích cụ thể, không đòi hỏi quá mức? | Báo cáo theo tỉnh không cần địa chỉ số nhà chính xác. |

**Không phải chiều nào cũng kiểm tra trên một trường riêng lẻ.** Một rule accuracy có thể cần xác minh với nguồn có thẩm quyền hoặc người chịu trách nhiệm; một rule uniqueness có thể cần nhìn theo tenant và khoảng thời gian; một rule timeliness cần quan sát sự kiện và thời điểm giao nhận.

### Tính hợp lệ không bảo đảm tính chính xác

Số điện thoại thử nghiệm “0000000000” có thể đáp ứng một biểu thức kiểm tra chữ số nhưng không phải số liên lạc thực tế. Một địa chỉ đúng cấu trúc vẫn có thể là địa chỉ cũ. Một mã đơn có prefix đúng vẫn có thể không tồn tại. Do vậy không được báo “dữ liệu chính xác 100%” chỉ vì tất cả các trường qua regex.

### Chất lượng luôn phụ thuộc use case

Một trường trống có thể là lỗi trong use case A và hoàn toàn đúng trong use case B. Ví dụ, **home_address** không cần cho cuộc hẹn trực tuyến; nếu viết rule “mọi appointment đều phải có home_address”, quy tắc không nâng cao chất lượng mà buộc hệ thống **thu thập thông tin không cần thiết**.

## 3. Một data quality rule tốt gồm những thành phần nào?

Rule không chỉ là mệnh đề điều kiện. Nó còn là **hợp đồng chất lượng** giữa owner nghiệp vụ, steward và hệ thống thực thi.

| Thành phần | Nội dung cần ghi | Ví dụ minh họa |
| --- | --- | --- |
| **rule_id** | Định danh ổn định không đổi theo tên hiển thị. | DQ-DELIVERY-ADDRESS-001 |
| **rule_version** | Phiên bản ngữ nghĩa/logic áp dụng. | 3 |
| **description** | Điều được kiểm soát bằng ngôn ngữ nghiệp vụ. | Đơn giao tại nhà phải có điểm giao đủ để thực hiện dịch vụ. |
| **purpose_ref** | Tác vụ hoặc mục đích liên quan. | order.physical_delivery |
| **asset/field scope** | Bảng, event, trường hoặc tập dữ liệu áp dụng. | delivery_request.delivery_location |
| **applicability** | Điều kiện áp dụng; khi nào không áp dụng. | delivery_method = HOME_DELIVERY |
| **expectation** | Điều kiện pass/fail được định nghĩa rõ. | Có địa điểm giao theo contract và reference thích hợp. |
| **source/reference** | Nguồn danh mục hoặc bằng chứng để kiểm tra. | Address contract và mã tỉnh được duyệt phiên bản 5. |
| **measurement** | Đơn vị đếm, mẫu số, mức độ tin cậy, cửa sổ. | Tỷ lệ bản ghi thuộc phạm vi thiếu vị trí giao. |
| **severity** | Mức ảnh hưởng khi fail, không chỉ kiểu dữ liệu. | High đối với yêu cầu giao vật lý mới. |
| **action** | Phản ứng tại từng điểm kiểm tra. | Reject request mới; review dữ liệu cũ. |
| **owner/reviewer** | Ai xác định quy tắc, xử lý ngoại lệ và thay đổi. | Delivery Operations + Data Steward. |
| **exceptions** | Tình huống hợp lệ khác thường, có hạn và chứng cứ. | Pickup flow không yêu cầu home_address. |
| **audit/privacy** | Dấu vết tối thiểu, quyền, cách lưu sự kiện. | rule_id, record_ref, result, không log địa chỉ. |
| **review triggers** | Thay schema, use case, danh mục, đối tác hay quy định. | Thêm phương thức giao mới. |

Nếu một rule chỉ nói **“field phải hợp lệ”** mà không xác định “hợp lệ” là gì và làm gì khi fail, hai team có thể triển khai hai kết quả khác nhau mà đều cho rằng mình đúng.

### Ví dụ phát biểu rõ

**Chưa đạt:** “Không để dữ liệu giao hàng sai”.

**Có thể kiểm tra:** “Với yêu cầu tạo đơn có delivery_method = HOME_DELIVERY, delivery_location phải tồn tại, đáp ứng contract điểm giao đã duyệt, mã tỉnh được hỗ trợ tại thời điểm tạo và không chứa giá trị quá kích thước cho phép. Nếu thiếu trường, từ chối tạo lệnh giao với mã lỗi cố định; không ghi địa chỉ đầy đủ vào log. Với đơn lịch sử, ghi anomaly để reviewer sửa theo nguồn phù hợp, không tự bịa địa chỉ”.

Phát biểu trên kiểm tra được **validity và completeness có điều kiện**, chưa thể tự chứng minh **accuracy địa chỉ ngoài thực tế** nếu không có nguồn xác minh.

## 4. Rule phải xuất phát từ mục đích và dữ liệu tối thiểu

Một hướng làm sai là đội kỹ thuật liệt kê mọi trường trong database, sau đó yêu cầu **100% non-null, 100% valid** để dashboard trông sạch. Chính sách tốt bắt đầu từ **purpose-to-field mapping**:

1. Mục đích xử lý nào cần kết quả chính xác đến mức nào?
2. Người nhận/tác vụ nào phụ thuộc vào kết quả?
3. Trường và bản ghi nào thật sự cần cho mục đích?
4. Thiếu/sai trường có tác động gì tới người dùng và vận hành?
5. Có thể loại bỏ field khỏi use case thay vì thu thêm để chữa “missing” không?
6. Nguồn nào có thẩm quyền xác minh nếu giá trị có thể thay đổi theo thực tế?
7. Kiểm tra ở điểm nào hạn chế việc dữ liệu sai lan rộng nhất?

### Ma trận mục đích – chất lượng

| Use case | Dữ liệu thật sự cần | Rule phù hợp | Rule không nên áp toàn cục |
| --- | --- | --- | --- |
| Giao đơn vật lý tới nhà. | Điểm giao, mã đơn, thông tin liên hệ trong điều kiện cần. | Địa điểm có đủ trường cho phương thức giao; mã tỉnh hợp lệ; assignment nhất quán. | Mọi đơn phải có địa chỉ nhà, kể cả đơn nhận tại điểm. |
| Thông báo giao dịch qua email. | Kênh email đã chọn, địa chỉ nhận nếu phù hợp, mã sự kiện. | Kiểm tra cấu trúc email; trạng thái kênh; không gửi nhầm người. | Mọi khách hàng phải cung cấp email cho mọi mục đích. |
| Báo cáo giao đúng hạn theo tỉnh/tháng. | Mã tỉnh, kỳ báo cáo, kết quả giao. | Đơn vị đếm ổn định; mã tỉnh trong danh mục; độ trễ dữ liệu phù hợp. | Phải xác minh tên, số điện thoại và địa chỉ số nhà của mọi khách. |
| Hỗ trợ khách hàng. | Ticket ref, loại yêu cầu, trạng thái, phần dữ liệu được phân công. | Không có mã trạng thái lạ; ticket thuộc đúng tenant; lịch sử theo thứ tự nghiệp vụ. | Bắt buộc người dùng gửi giấy tờ tùy thân cho mọi ticket thông thường. |

**Data quality phục vụ “đúng và đủ”, không phải “càng nhiều càng tốt”.** Quy tắc có thể khiến hệ thống **không cần thu** một trường ngay từ đầu, thay vì tăng tỷ lệ hoàn thành bằng cách yêu cầu người dùng nhập thêm dữ liệu nhạy cảm.

## 5. Quy tắc về schema, định dạng và miền giá trị

**Schema/format validation** thường là nơi dễ triển khai nhất, nhưng cũng là nơi dễ bị hiểu nhầm với accuracy.

### 5.1. Kiểu và giới hạn giá trị

Ví dụ với một yêu cầu giao:

| Trường | Rule khả thi | Lưu ý |
| --- | --- | --- |
| shipment_ref | Chuỗi theo contract, không rỗng, độ dài được giới hạn. | Đúng format chưa chứng minh shipment tồn tại hoặc thuộc quyền người gọi. |
| delivery_method | Một trong các giá trị chính thức của schema version. | Enum mới cần quản lý version, không chặn sai consumer cũ một cách đột ngột. |
| province_code | Có trong danh mục được duyệt tại thời điểm áp dụng. | Danh mục có thể đổi; cần giữ version hoặc hiệu lực thời gian. |
| delivery_window_start | Kiểu timestamp hợp lệ với timezone/ngữ nghĩa được định nghĩa. | Parse thành công chưa bảo đảm thời điểm đúng với yêu cầu người dùng. |
| customer_note | Có độ dài tối đa, encoding được xử lý an toàn. | Không biến trường free-text thành nơi thu dữ liệu nhạy cảm không cần. |
| amount | Kiểu decimal/range theo nghiệp vụ. | Không dùng floating point cho mọi bài toán tiền; quy tắc làm tròn/phụ phí phải rõ. |

### 5.2. Danh mục tham chiếu phải có version

Một mã thuộc bảng reference hôm nay có thể đã đổi tên hoặc hết hiệu lực từ năm trước. Rule nên xác định nó kiểm tra với **danh mục nào, tại thời điểm nào**. Không nên thay đổi reference table rồi tự gắn nhãn “sai” cho toàn bộ dữ liệu lịch sử vốn hợp lệ tại thời điểm ghi.

### 5.3. Regex là lớp kiểm tra yếu

Regex giúp tìm dạng chữ/số, không xác minh người nhận, chủ sở hữu hoặc dữ kiện thực. Với email, một chuỗi đúng cú pháp chưa chắc mailbox tồn tại hoặc thuộc người dùng. Với số điện thoại, prefix/độ dài thay đổi theo quốc gia và loại dịch vụ; không nên áp một regex đơn giản cho mọi vùng địa lý rồi coi thất bại là gian lận.

### 5.4. Unicode và canonicalization

Dữ liệu tên, địa chỉ, mã tham chiếu có thể có dấu tiếng Việt, khoảng trắng, ký tự kết hợp hoặc khác biệt chữ hoa/chữ thường. Cần xác định **loại trường nào được phép chuẩn hóa**, mức chuẩn hóa nào không làm thay đổi ý nghĩa, và giữ dấu vết sửa khi cần. Không tự loại dấu khỏi tên người như một bước “làm sạch” luôn đúng.

## 6. Completeness phải có điều kiện, không ép thu thập thừa

**Completeness** không phải “mọi cột đều khác NULL”. Quy tắc phải phân biệt **required**, **conditional**, **optional**, **derived** và **not-collected** theo mục đích.

### Ví dụ ba phương thức giao

| Phương thức | delivery_address | pickup_point_ref | contact_phone |
| --- | --- | --- | --- |
| **HOME_DELIVERY** | Có thể required theo contract. | Not applicable. | Conditional nếu kênh liên hệ qua số cần và được duyệt. |
| **PICKUP_POINT** | Không yêu cầu địa chỉ nhà. | Required theo điểm lấy hàng đã chọn. | Tùy kênh/flow, không mặc định. |
| **DIGITAL_DELIVERY** | Not collected trong flow giả định. | Not applicable. | Không cần cho giao kỹ thuật số theo flow giả định. |

Nếu người dùng chọn PICKUP_POINT mà hệ thống cảnh báo “missing delivery_address”, rule đã áp sai phạm vi.

### Phân biệt trạng thái dữ liệu thiếu

| Trạng thái | Ý nghĩa | Cách xử lý gợi ý |
| --- | --- | --- |
| **NULL vì không áp dụng** | Field không có nghĩa trong use case. | Không tính là lỗi completeness. |
| **NULL vì chưa được cung cấp** | Field có thể đang chờ người dùng/nguồn. | Pending hoặc yêu cầu khi thật sự cần. |
| **UNKNOWN** | Thực thể chưa biết giá trị thực tế. | Có mã trạng thái rõ; không điền giá trị giả vào field chính. |
| **WITHHELD/không được chia sẻ** | Giá trị có thể tồn tại nhưng bên nhận không có quyền. | Không coi là lỗi dữ liệu nguồn, không tìm cách vượt quyền. |
| **NOT_AVAILABLE vì hệ thống lỗi** | Nguồn hoặc kết nối tạm thời không sẵn sàng. | Retry/reconcile có giới hạn, ghi trạng thái kỹ thuật. |
| **EMPTY_STRING** | Có ký tự rỗng hoặc khoảng trắng. | Cần quy tắc chuẩn hóa rõ; không luôn tương đương NULL. |

Đặt một giá trị như **1900-01-01, N/A, 0000000000** vào trường thực thay cho dữ liệu chưa biết thường làm giảm tính chính xác, khiến báo cáo tưởng dữ liệu đã đủ. Nếu cần sentinel vì lý do kỹ thuật, phải có contract rõ, không coi nó là dữ liệu thật và có đường sửa phù hợp.

### Mẫu denominator cho completeness

~~~text
eligible_records = số bản ghi thuộc điều kiện áp dụng rule
complete_records = số bản ghi eligible có giá trị đáp ứng điều kiện
completeness_rate = complete_records / eligible_records
~~~

Khi **eligible_records = 0**, kết quả nên là **NOT_APPLICABLE / NO_DATA** theo quy tắc báo cáo, không tự ghi 100% hoặc 0% mà không giải thích. Không cộng những bản ghi mà trường không cần vào mẫu số.

## 7. Uniqueness và kiểm soát bản ghi trùng

**Uniqueness** yêu cầu xác định **khóa nghiệp vụ và phạm vi duy nhất**. Một order_ref có thể duy nhất trong tenant nhưng có thể trùng giữa các tenant hoặc giữa các hệ thống nguồn.

### Ba loại “trùng” khác nhau

1. **Trùng khóa kỹ thuật:** hai hàng có cùng primary key; database thường ngăn bằng constraint.
2. **Trùng khóa nghiệp vụ:** hai sự kiện cùng external_order_ref thuộc cùng nguồn, có thể là gửi lại do retry.
3. **Trùng thực thể theo tương đồng:** hai hồ sơ tên/địa chỉ giống nhau nhưng không chắc là cùng người. Đây là bài toán entity resolution với rủi ro kết luận sai.

### Rule cần rõ scope

~~~text
Rule DQ-ORDER-UNIQUE-002
Entity: order intake
Unique key: (tenant_ref, source_system_ref, external_order_ref)
Scope: mỗi nguồn tích hợp trong từng tenant
Treatment of retry: idempotent replay trả kết quả trước nếu payload phù hợp
Treatment of conflict: quarantine nếu cùng key nhưng dữ liệu khác
Exception: theo hợp đồng nguồn và điều kiện nghiệp vụ đã duyệt
~~~

**Không tự dùng số điện thoại hoặc tên người để deduplicate hồ sơ**: một số có thể dùng chung trong gia đình, tên trùng là bình thường; merge sai có thể làm một người nhìn thấy đơn hoặc lịch sử của người khác.

### Thiết kế idempotency

Với event/webhook, nhiều lần gửi cùng một business event có thể là **retry hợp lệ**, không nên luôn tạo bản ghi mới hoặc báo “khách bị trùng”. Cần dùng **event_id/idempotency key, nguồn, phiên bản và nội dung** phù hợp. Với hai payload khác nhau mang cùng một idempotency key, xử lý conflict/điều tra thay vì lấy bản ghi mới ghi đè không kiểm soát.

## 8. Consistency và các quy tắc liên trường/liên hệ thống

Một giá trị có thể hợp lệ riêng lẻ nhưng mâu thuẫn với dữ liệu khác.

### Những ví dụ kiểm tra có điều kiện

| Rule | Điều kiện kỳ vọng | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| **delivery_window** | Với lịch giao có cả start/end, end phải sau start theo ngữ nghĩa timezone đã định. | Dữ liệu xuyên múi giờ dễ bị so sánh bằng chuỗi. |
| **order status transition** | Chỉ cho chuyển trạng thái theo state machine đã phê duyệt. | Một event gửi trễ có thể không phản ánh trạng thái hiện tại. |
| **shipment → order** | Shipment phải tham chiếu tới đơn tồn tại trong đúng tenant/phạm vi. | FK đơn giản thiếu tenant có thể liên kết chéo. |
| **amount component** | Total khớp công thức nghiệp vụ sau thuế/khuyến mại/làm tròn đã định. | So sánh decimal trực tiếp mà bỏ rounding tạo false positive. |
| **carrier assignment** | Carrier chỉ nhận các đơn đang được phân công. | Assignment thay đổi theo thời gian; không dùng snapshot lỗi thời. |
| **event count** | Số event/bản ghi giữa các stage phù hợp sau khi tính retry, filter và late-arrival. | Không thể kỳ vọng mọi stage có cùng số hàng nếu có biến đổi hợp lệ. |

### Nguồn có thể khác nhau nhưng không nhất thiết sai

CRM ghi “khách đã đổi địa chỉ” lúc 10:01, hệ thống giao vận vẫn giữ địa chỉ của đơn đang giao vì **đơn đó phải giao theo điểm đã xác nhận lúc tạo**. Đây có thể là khác biệt **ngữ nghĩa và thời điểm**, không phải inconsistency cần ghi đè. Rule phải phân biệt **địa chỉ hồ sơ hiện tại** với **địa chỉ snapshot của đơn**.

### State machine

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONFIRMED
    CREATED --> CANCELLED
    CONFIRMED --> ASSIGNED
    CONFIRMED --> CANCELLED
    ASSIGNED --> IN_TRANSIT
    ASSIGNED --> CANCELLED
    IN_TRANSIT --> DELIVERED
    IN_TRANSIT --> FAILED_ATTEMPT
    FAILED_ATTEMPT --> IN_TRANSIT: reattempt_approved
    DELIVERED --> [*]
    CANCELLED --> [*]
~~~

Sơ đồ **minh họa cho một workflow giả định**. Không áp máy móc trong mọi doanh nghiệp; nghiệp vụ hoàn/đổi/trả có thể thêm trạng thái hoặc nhánh riêng. Rule phải có version khi workflow thay đổi, và sự kiện đến không theo thứ tự cần được xử lý có chủ đích.

## 9. Timeliness, freshness và dữ liệu đến muộn

**Timeliness** nói về khả năng có dữ liệu đúng lúc cần ra quyết định. **Freshness** thường đo tuổi của dữ liệu dựa trên một mốc; hai khái niệm liên quan nhưng khác nhau.

### Ít nhất ba mốc thời gian cần phân biệt

- **event_occurred_at:** thời điểm sự kiện được ghi nhận là đã xảy ra.
- **ingested_at:** thời điểm hệ thống nhận sự kiện.
- **last_verified_at:** thời điểm giá trị được kiểm tra/xác nhận theo phương pháp đã xác định.

Một event mới ingest hôm nay có thể mô tả việc đã xảy ra tuần trước. Nếu dùng ingested_at làm độ mới của địa chỉ khách, báo cáo có thể đánh giá sai.

### Quy tắc độ trễ minh họa

~~~text
Rule DQ-STATUS-FRESH-003
Purpose: giao diện điều phối gần thời gian thực
Eligible: đơn đang trong giai đoạn giao
Reference time: event_occurred_at với clock đã kiểm soát
Measure: server_observed_at - event_occurred_at
Target: không vượt ngưỡng do owner quyết định theo SLO
Unknown clock/skew: đánh dấu UNKNOWN và điều tra, không tự sửa timestamp
Action: warn hoặc hạn chế quyết định tự động nếu dữ liệu quá cũ
~~~

Không có một ngưỡng **5 phút, 1 giờ hoặc 1 ngày** đúng cho mọi hệ thống. Báo cáo kế toán cuối tháng và điều phối xe theo thời gian thực cần mức timeliness khác nhau. Ngưỡng phải tính tới **độ trễ mạng, thiết bị offline, retry, backfill, kỳ báo cáo và chi phí kinh doanh**.

### Không xóa dữ liệu đến muộn

Khi event đến trễ, rule không nên mặc định hủy nó như “dữ liệu kém chất lượng”. Có thể phải **đưa vào backfill, reconciliation, correction hoặc một kỳ báo cáo được điều chỉnh**, theo chính sách. Cần lưu hai mốc thời gian khác nhau để phân biệt sự kiện thật và thời điểm xử lý.

## 10. Accuracy: xác minh điều đúng ngoài thế giới thực

Accuracy khó hơn validity vì **nguồn tham chiếu cũng có thể sai hoặc lỗi thời**. Một số trường cần xác minh trực tiếp từ người cung cấp, nguồn có thẩm quyền hoặc quy trình nghiệp vụ.

### Phương pháp đánh giá theo loại dữ liệu

| Loại dữ liệu | Nguồn đối chiếu có thể phù hợp | Điều cần tránh |
| --- | --- | --- |
| Địa điểm giao đơn | Lựa chọn được xác nhận cho chính đơn hoặc quy trình đối chiếu được phép. | Tự đổi địa chỉ đơn đang giao theo địa chỉ hồ sơ mới mà không kiểm tra. |
| Trạng thái giao hàng | Sự kiện xác nhận từ hệ thống giao vận được duyệt, có provenance. | Xem timestamp mới nhất luôn là sự thật nếu nguồn không đáng tin. |
| Thông tin liên hệ | Kênh/xác nhận theo quy trình hợp lệ khi thật sự cần. | Gửi thử hàng loạt tin nhắn chỉ để xác minh số điện thoại không có mục đích. |
| Mã hàng/cấu hình | Danh mục hoặc nguồn chủ được version hóa. | Tin tên hiển thị người dùng nhập hơn mã chuẩn mà không có quy tắc. |
| Dữ liệu thống kê | Đơn vị đếm, điều kiện loại trừ và nguồn sự kiện được thống nhất. | Diễn giải khác nhau giữa các đội rồi gọi kết quả là “sai”. |

### Source of truth không phải “một bảng tốt nhất” cho mọi câu hỏi

Nguồn chuẩn phụ thuộc **thuộc tính, mục đích, thời điểm và trách nhiệm**. Địa chỉ khách dùng để cập nhật hồ sơ và địa chỉ giao đã chốt của một đơn có thể hợp lệ khác nhau. Một rule hợp lý cần chỉ rõ **thẩm quyền cho field, bản ghi, thời điểm** và cách giải quyết khi nguồn xung đột.

### Không tự sửa dữ liệu từ phỏng đoán

Nếu hai địa chỉ khác nhau, hệ thống không nên chọn địa chỉ mới hơn chỉ vì có timestamp lớn hơn. Nếu rule phát hiện xung đột quan trọng, phản ứng có thể là **hold, yêu cầu xác minh, ghi provenance, hạn chế chia sẻ hoặc chuyển tới người phụ trách**. Tự động điền sai có thể làm giao nhầm hàng, sửa sai danh tính hoặc tiết lộ dữ liệu cho người khác.

## 11. Phân cấp mức độ ảnh hưởng và chọn phản ứng

**Rule fail** là kết quả kiểm tra chất lượng; không mặc định đó là dấu hiệu tấn công, gian lận hoặc vi phạm pháp luật. Cần xét **mục đích, khả năng sửa, ảnh hưởng đến người dùng và nguy cơ dữ liệu lan rộng** để chọn hành động.

| Phản ứng | Ý nghĩa | Tình huống minh họa |
| --- | --- | --- |
| **ACCEPT** | Tiếp tục khi rule đạt hoặc ngoại lệ hợp lệ. | Mã tỉnh đúng danh mục và đáp ứng điều kiện giao. |
| **WARN / annotate** | Vẫn xử lý nhưng gắn cảnh báo/quality flag có kiểm soát. | Báo cáo bị trễ nhẹ và người dùng cần biết độ tươi. |
| **REJECT** | Không chấp nhận input mới không đáp ứng điều kiện bắt buộc. | Ngày kết thúc trước ngày bắt đầu trong một booking mới. |
| **QUARANTINE** | Giữ event/record ở vùng hạn chế để review/reprocess. | Partner gửi event không khớp contract; không đủ tin cậy để cập nhật trạng thái. |
| **REQUEST CORRECTION** | Yêu cầu người có quyền/nguồn phù hợp xác minh hoặc sửa. | Địa điểm giao không đủ để hoàn thành phương thức giao đã chọn. |
| **RECONCILE** | Đối soát giữa nguồn/phiên bản, tính tới dữ liệu đến muộn. | Hai pipeline có số lượng event khác nhau do retry. |
| **ESCALATE** | Chuyển incident hoặc data steward xem xét. | Dữ liệu sai dẫn đến giao nhầm, lộ thông tin hoặc ảnh hưởng diện rộng. |
| **BLOCK SHARING** | Không xuất/chia sẻ tập chưa đạt điều kiện được duyệt. | Dataset Confidential có nhãn/field contract không chắc chắn trước khi gửi đối tác. |

### Severity không phải hành động

Một rule có **severity high** có thể dẫn tới reject input mới, nhưng với dữ liệu lịch sử đang dùng cho điều tra có thể cần **quarantine hoặc gắn cờ** để không mất chứng cứ. Hành động phải được xác định theo **enforcement point và giai đoạn vòng đời**, không chỉ một enum toàn cục.

### Tránh fail-open và fail-closed máy móc

Khi reference service không sẵn sàng, hệ thống nên có **trạng thái UNKNOWN/RETRY/HOLD** được định nghĩa, thay vì coi mọi bản ghi pass. Tuy nhiên, từ chối toàn bộ giao dịch khi một dịch vụ phụ không hoạt động cũng có thể gây tác hại. Cần phân loại **kiểm tra an toàn bắt buộc, kiểm tra chất lượng có thể trì hoãn và kiểm tra chỉ để quan sát** theo chính sách.

## 12. Quy tắc ở từng bước của vòng đời dữ liệu

Không nên dựa vào một lớp kiểm tra duy nhất. Một input hợp lệ lúc thu thập có thể trở nên lỗi thời, bị ghi đè sai hoặc được chia sẻ ngoài mục đích về sau.

~~~mermaid
flowchart TD
    A["Purpose + data inventory + field mapping"] --> B["Rule registry có owner/version"]
    B --> C["Form / API: validation tại điểm thu"]
    C --> D["DB: constraint và quyền"]
    D --> E["Event / ETL / transformation"]
    E --> F["Quality gate: pass, warn, quarantine"]
    F --> G["Dataset / report có quality metadata"]
    G --> H["Sharing policy + field/row minimization"]
    H --> I["Bên nhận / ứng dụng"]
    F -. "Rule outcome tối thiểu" .-> J[("DQ events / monitoring")]
    D -. "Provenance và correction" .-> K[("Audit tối thiểu")]
    I --> L["Retention / update / delete / downstream handling"]
    L --> M["Review rule khi purpose/schema/nguồn đổi"]
    M --> B
~~~

### Điểm kiểm tra và mục tiêu

| Điểm | Kiểm tra thường phù hợp | Không nên làm |
| --- | --- | --- |
| **Form/UI** | Giải thích field có điều kiện, định dạng rõ ràng, phản hồi hữu ích. | Bắt người dùng nhập thêm dữ liệu không cần chỉ để qua completeness. |
| **Backend API** | Kiểm tra schema, quyền, purpose, điều kiện nghiệp vụ trước khi persist. | Chỉ dựa vào frontend hoặc dữ liệu client khai là đã được xác thực. |
| **Database** | CHECK, NOT NULL có điều kiện hợp lý, UNIQUE, FK, transaction/constraint. | Coi constraint chứng minh mọi giá trị đúng ngoài thực tế. |
| **Message broker** | Schema version, event_id, ordering và dedup theo contract. | Publish full entity chỉ để consumer tự loại trường sai. |
| **ETL/ELT** | Rà sự nhất quán, null semantics, dữ liệu đến muộn, reconciliation. | Ghi đè raw source bằng phỏng đoán không có provenance. |
| **BI/report** | Đơn vị đếm, dữ liệu thiếu, freshness và scope nhóm nhỏ. | Công bố KPI 100% quality dù chưa có nguồn xác minh accuracy. |
| **External sharing** | Chặn dataset không đạt điều kiện chia sẻ, giới hạn field/row. | Gửi raw file rồi yêu cầu đối tác tự lọc dữ liệu xấu. |
| **Retention/delete/restore** | Đối soát dữ liệu, quality flags và nguồn đã hết hạn. | Khôi phục bản cũ đã sai hoặc đã bị xóa rồi coi là hiện hành. |

**Quality gate phải biết khả năng thực thi thực tế.** Một pipeline ở chế độ monitor có thể ghi nhận dữ liệu lỗi nhưng không chặn transfer; không được báo “đã chặn toàn bộ dữ liệu sai” nếu chưa kiểm tra tại PEP.

## 13. Rule catalog và metadata có thể quản trị

Khi rule chỉ nằm rải rác trong Java, SQL, notebook và cronjob, các nhóm khó biết **quy tắc nào là nguồn chuẩn, phiên bản nào đang chạy và khi lỗi ai sửa**. Nên có một **rule catalog** với phiên bản, owner và liên kết tới các điểm thực thi.

### YAML minh họa cho rule registry

~~~yaml
catalog_id: delivery_data_quality_rules
catalog_version: 4
business_owner: delivery_operations
data_steward: order_data_steward
scope:
  assets:
    - delivery_requests
    - shipment_events
    - delivery_reporting_source
  default_rule_state: review_required_for_new_rules
  unknown_reference_action: hold_for_reconciliation
rules:
  - rule_id: DQ-DELIVERY-ADDRESS-001
    version: 3
    dimension: conditional_completeness
    purpose_ref: order.physical_delivery
    asset: delivery_requests
    fields:
      - delivery_method
      - delivery_location
    applies_when: delivery_method_is_home_delivery
    expectation: approved_delivery_location_contract_satisfied
    non_applicable_when:
      - pickup_point_delivery
      - digital_delivery
    severity: high
    actions:
      new_api_request: reject_without_persisting
      historical_record: quarantine_for_review
    rationale: location_is_required_to_complete_this_delivery_method
    record_raw_value_in_audit: false
    owner: delivery_operations
  - rule_id: DQ-PROVINCE-REF-002
    version: 2
    dimension: validity
    purpose_ref: delivery_route_assignment
    asset: delivery_requests
    fields:
      - province_code
    applies_when: province_code_is_required_for_method
    reference_dataset_ref: approved_province_catalog
    reference_version_ref: catalog_effective_at_business_event_time
    expectation: province_code_exists_in_applicable_catalog
    severity: medium
    actions:
      new_api_request: reject
      batch: quarantine_for_reference_review
    owner: location_data_steward
  - rule_id: DQ-ORDER-UNIQUE-003
    version: 1
    dimension: uniqueness
    purpose_ref: order_intake_idempotency
    asset: partner_order_intake
    fields:
      - tenant_ref
      - source_system_ref
      - external_order_ref
    expectation: unique_business_key_or_idempotent_replay
    severity: high
    action_on_conflicting_payload: quarantine_and_escalate
    owner: integrations_owner
  - rule_id: DQ-SHIPMENT-TRANSITION-004
    version: 2
    dimension: consistency
    purpose_ref: shipment_status_tracking
    asset: shipment_events
    fields:
      - shipment_ref
      - status
      - event_occurred_at
    expectation: allowed_transition_for_workflow_version
    late_event_handling: reconcile_not_blind_overwrite
    severity: high
    actions:
      event_pipeline: quarantine_if_unresolved
    owner: shipment_service_owner
  - rule_id: DQ-KPI-COUNTS-005
    version: 1
    dimension: reconciliation
    purpose_ref: delivery_performance_reporting
    asset: delivery_reporting_source
    expectation: distinct_deliveries_match_approved_count_definition
    source_event_rule: deduplicate_by_business_event_identity
    measurement:
      window: completed_reporting_period
      denominator: eligible_delivery_records
      no_eligible_result: not_applicable
    severity: medium
    actions:
      reporting: warn_and_request_reconciliation
    owner: reporting_owner
evidence:
  allowed_metadata:
    - rule_id
    - rule_version
    - asset_ref
    - pseudonymous_record_ref
    - outcome
    - reason_code
    - evaluated_at
    - source_version
  prohibited:
    - raw_access_token
    - full_delivery_address
    - full_request_body
    - full_customer_profile
retention_policy_ref: approved_data_quality_evidence_schedule
review_triggers:
  - new_delivery_method
  - reference_catalog_updated
  - new_partner
  - schema_change
  - status_workflow_change
  - recipient_or_processing_purpose_change
  - retention_policy_change
~~~

Đây là **định dạng tài liệu quản trị minh họa**, không phải cấu hình chạy trực tiếp của framework hay hệ thống DQ cụ thể. Các điều kiện như **approved_delivery_location_contract_satisfied** phải được định nghĩa thành logic kiểm tra rõ ràng trong thực thi, có test và người phê duyệt.

### Không chỉ lưu pass/fail

Rule catalog và event nên phân biệt **PASS, FAIL, UNKNOWN, NOT_APPLICABLE, NOT_EVALUATED**; đặc biệt khi scan không hỗ trợ định dạng, reference source lỗi hoặc không có record thuộc phạm vi. Nếu không, tỷ lệ đạt có thể bị làm đẹp bằng cách tính UNKNOWN thành PASS.

## 14. SQL: constraints phòng ngừa lỗi và truy vấn đo chất lượng

**Database constraints** hữu ích để bảo đảm một số bất biến ở gần dữ liệu, nhưng không bao phủ toàn bộ accuracy hoặc điều kiện xử lý.

### 14.1. CHECK có điều kiện

Ví dụ bảng được tạo mới cho một use case:

~~~sql
-- SQL minh họa theo cú pháp gần chuẩn; cần điều chỉnh theo DB thực tế.
CREATE TABLE delivery_requests (
    tenant_ref VARCHAR(64) NOT NULL,
    request_ref VARCHAR(64) NOT NULL,
    delivery_method VARCHAR(24) NOT NULL,
    delivery_location VARCHAR(512),
    pickup_point_ref VARCHAR(64),
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_ref, request_ref),
    CONSTRAINT chk_delivery_method
      CHECK (delivery_method IN ('HOME_DELIVERY', 'PICKUP_POINT')),
    CONSTRAINT chk_delivery_required_fields
      CHECK (
        (delivery_method = 'HOME_DELIVERY'
            AND delivery_location IS NOT NULL
            AND CHAR_LENGTH(TRIM(delivery_location)) > 0)
        OR
        (delivery_method = 'PICKUP_POINT'
            AND pickup_point_ref IS NOT NULL
            AND CHAR_LENGTH(TRIM(pickup_point_ref)) > 0)
      )
);
~~~

Đây là **mô hình giả định chỉ có hai phương thức**. Nếu có phương thức mới hoặc cho phép các loại tọa độ/địa chỉ cấu trúc khác, rule cần được thay đổi có kiểm soát. CHECK không xác minh địa chỉ ngoài thực tế; schema còn phải kiểm tra quyền, purpose và giới hạn bản ghi.

### 14.2. UNIQUE theo scope thật

~~~sql
CREATE TABLE partner_order_intake (
    tenant_ref VARCHAR(64) NOT NULL,
    source_system_ref VARCHAR(64) NOT NULL,
    external_order_ref VARCHAR(128) NOT NULL,
    internal_order_ref VARCHAR(64) NOT NULL,
    CONSTRAINT uq_partner_order_source_key
      UNIQUE (tenant_ref, source_system_ref, external_order_ref)
);
~~~

Nếu một nguồn hợp lệ **tái sử dụng external_order_ref theo năm hoặc theo cửa hàng**, khóa trên có thể không đúng. Phải hiểu hợp đồng dữ liệu nguồn trước khi thêm constraint để tránh chặn nghiệp vụ hợp lệ.

### 14.3. Tìm trường không đạt completeness theo điều kiện

~~~sql
-- Dùng để phát hiện dữ liệu lịch sử hoặc giám sát sau ingestion.
SELECT
    COUNT(*) AS eligible_count,
    SUM(
      CASE
        WHEN delivery_location IS NULL
          OR TRIM(delivery_location) = ''
        THEN 1 ELSE 0
      END
    ) AS failed_count
FROM delivery_requests
WHERE delivery_method = 'HOME_DELIVERY'
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

Query chỉ trả **số lượng tổng hợp**, không đưa địa chỉ thô vào hệ giám sát. Nếu cần điều tra cụ thể, dùng luồng phân quyền riêng với **ID tham chiếu và trường tối thiểu**, không xuất toàn bộ bảng như một báo cáo DQ.

### 14.4. Tìm khóa nghiệp vụ trùng trong dữ liệu đã ingest

~~~sql
SELECT
    tenant_ref,
    source_system_ref,
    external_order_ref,
    COUNT(*) AS row_count
FROM partner_order_staging
WHERE ingested_at >= :from_time
  AND ingested_at < :to_time
GROUP BY
    tenant_ref,
    source_system_ref,
    external_order_ref
HAVING COUNT(*) > 1;
~~~

**Bảng staging trong ví dụ không áp UNIQUE ngay từ đầu** để phục vụ quan sát/reconciliation. Kết quả có thể chứa mã tham chiếu liên kết với đối tượng, nên phải hạn chế quyền. Một số bản ghi trùng là **retry hợp lệ**; không tự xóa một bản chỉ từ COUNT > 1.

### 14.5. Kiểm tra toàn vẹn tham chiếu theo tenant

~~~sql
SELECT COUNT(*) AS invalid_assignment_count
FROM shipment_assignments AS a
LEFT JOIN shipments AS s
  ON s.tenant_ref = a.tenant_ref
 AND s.shipment_ref = a.shipment_ref
WHERE a.created_at >= :from_time
  AND a.created_at < :to_time
  AND s.shipment_ref IS NULL;
~~~

LEFT JOIN giúp phát hiện assignment chưa có shipment tương ứng; cần biết liệu việc **shipment được tạo trễ** có được chấp nhận trong workflow hay không. Không gắn nhãn “giao sai” ngay khi đang có giao dịch bất đồng bộ chưa hoàn tất.

## 15. Java/Spring Boot: validation sát API và domain

Trong một ứng dụng Java/Spring Boot, các annotation Bean Validation hỗ trợ rule **kiểu, phạm vi và tính bắt buộc đơn giản**. Rule liên trường và điều kiện nghiệp vụ cần logic tin cậy ở backend/domain.

### 15.1. DTO minh họa có giới hạn

~~~java
package com.example.delivery;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record DeliveryRequestDto(
    @NotBlank @Size(max = 64) String requestRef,
    @NotBlank String deliveryMethod,
    @Size(max = 512) String deliveryLocation,
    @Size(max = 64) String pickupPointRef
) {}
~~~

Lưu ý: **deliveryLocation** không được đánh dấu @NotBlank toàn cục, vì chỉ bắt buộc trong HOME_DELIVERY. Ví dụ bỏ qua token, thông tin cá nhân, tenant do client tự khai và các trường ngoài use case. Nếu nghiệp vụ có dữ liệu khác, cần cập nhật mapping được duyệt.

### 15.2. Validation theo điều kiện

~~~java
package com.example.delivery;

import java.util.Set;
import org.springframework.stereotype.Component;

@Component
public class DeliveryQualityRules {

    private static final Set<String> METHODS =
        Set.of("HOME_DELIVERY", "PICKUP_POINT");

    public void validateForNewRequest(DeliveryRequestDto request) {
        if (!METHODS.contains(request.deliveryMethod())) {
            throw new InvalidDeliveryDataException(
                "unsupported_delivery_method"
            );
        }

        if ("HOME_DELIVERY".equals(request.deliveryMethod())) {
            if (request.deliveryLocation() == null
                || request.deliveryLocation().isBlank()) {
                throw new InvalidDeliveryDataException(
                    "missing_home_delivery_location"
                );
            }
        }

        if ("PICKUP_POINT".equals(request.deliveryMethod())) {
            if (request.pickupPointRef() == null
                || request.pickupPointRef().isBlank()) {
                throw new InvalidDeliveryDataException(
                    "missing_pickup_reference"
                );
            }
        }
    }
}
~~~

Các kiểu ngoại lệ, danh mục thực tế, permission và source registry là thành phần cần bổ sung trong hệ thống thật. **Set của phương thức giao chỉ minh họa**; khi tích hợp đối tác hoặc đổi nghiệp vụ, nên dùng contract/version được quản trị. Đoạn code không xác minh địa chỉ đúng với thực tế hay người gọi có quyền tạo đơn.

### 15.3. Service kiểm tra cả quyền lẫn chất lượng

~~~java
package com.example.delivery;

import jakarta.validation.Valid;
import org.springframework.stereotype.Service;

@Service
public class CreateDeliveryService {

    private final DeliveryQualityRules qualityRules;
    private final DeliveryAuthorization authorization;
    private final DeliveryRepository repository;

    public CreateDeliveryService(
        DeliveryQualityRules qualityRules,
        DeliveryAuthorization authorization,
        DeliveryRepository repository
    ) {
        this.qualityRules = qualityRules;
        this.authorization = authorization;
        this.repository = repository;
    }

    public String create(
        AuthenticatedActor actor,
        @Valid DeliveryRequestDto request
    ) {
        authorization.requireCanCreate(actor);
        qualityRules.validateForNewRequest(request);

        // Chỉ lưu những field thuộc purpose đã duyệt.
        // Tenant được lấy từ actor đáng tin, không lấy từ request tùy ý.
        return repository.saveApprovedDelivery(
            actor.authorizedTenantRef(),
            request.requestRef(),
            request.deliveryMethod(),
            request.deliveryLocation(),
            request.pickupPointRef()
        );
    }
}
~~~

**DeliveryAuthorization, DeliveryRepository, AuthenticatedActor, InvalidDeliveryDataException** là các kiểu giả định. Đây là mã **minh họa mô hình**, không phải project chạy độc lập. Tùy thiết kế, có thể cần transaction, uniqueness/idempotency, chống race, xử lý reference data và validation ở controller với **@Valid** để Bean Validation thật sự được gọi.

### 15.4. Không đưa raw input vào lỗi

Phản hồi phù hợp có thể là:

~~~json
{
  "error_code": "missing_home_delivery_location",
  "field": "deliveryLocation",
  "rule_ref": "DQ-DELIVERY-ADDRESS-001:v3",
  "correlation_ref": "request-demo-093"
}
~~~

Không đưa nguyên địa chỉ, số điện thoại hoặc chuỗi không hợp lệ vào exception, log hoặc ticket nếu không cần. Thông báo có thể giải thích cách sửa mà không nhân bản giá trị cá nhân.

## 16. Rule tại pipeline: pass, quarantine, correction và replay

Trong một hệ thống có nhiều nguồn tích hợp, không phải dữ liệu lỗi nào cũng cần bị xóa hoặc trả lỗi ngay lập tức. Một pipeline cần phân tách **ingestion, kiểm tra, chuẩn hóa có kiểm soát, quarantine và publish**.

~~~mermaid
flowchart LR
    S["Nguồn API / partner / event"] --> I["Ingestion có source version"]
    I --> V["Evaluate DQ rules"]
    V --> D{"Kết quả"}
    D -- "PASS" --> P["Publish projection phù hợp"]
    D -- "WARN" --> W["Đánh dấu quality state và điều kiện dùng"]
    D -- "FAIL / UNKNOWN" --> Q[("Quarantine hạn chế quyền")]
    Q --> R["Owner review / nguồn xác minh"]
    R --> C["Correction / reprocess có provenance"]
    C --> V
    P --> O[("Dataset được quản trị")]
    W --> O
    V -. "Metadata tối thiểu" .-> A[("Rule outcome audit")]
    O --> T["Retention / deletion / downstream controls"]
~~~

### Quyết định xử lý cần rõ

- **Reject ngay:** dữ liệu mới thiếu một điều kiện thực sự bắt buộc để tạo một giao dịch an toàn.
- **Quarantine:** event tới từ đối tác chưa khớp schema, cần xác minh thay vì đưa thẳng vào bảng trạng thái hiện hành.
- **Warn:** báo cáo có độ trễ ngoài SLO nhưng vẫn sử dụng được khi ghi rõ kỳ và thời điểm.
- **Reprocess:** dữ liệu đến trễ hoặc sửa mapping; xử lý lại có idempotency và không nhân bản vô hạn.
- **Correction:** giá trị mới có nguồn được xác minh, giữ provenance và quyền; không ghi đè bằng đoán mò.

### Quarantine cũng là một kho dữ liệu cần bảo vệ

Một vùng cách ly có thể chứa **payload raw**, thậm chí dữ liệu nhạy cảm hơn dữ liệu sạch do lỗi định dạng. Nó cần **phân loại, quyền hẹp, giới hạn thời gian, theo dõi truy cập, xóa và xử lý bản sao**, không phải nơi lưu vô hạn để “debug sau”.

Nếu không cần giữ raw payload để xử lý lỗi, hãy lưu **record_ref, rule_id và metadata** đủ truy vết thay vì chép cả hồ sơ. Nếu buộc phải lưu nội dung, phải có căn cứ nghiệp vụ, kiểm soát và lịch phù hợp.

## 17. Version và schema evolution của data quality rule

Rule có thể thay đổi khi thêm phương thức giao, cập nhật danh mục, đổi contract đối tác hoặc thêm trường trong schema. Không nên âm thầm áp rule mới lên dữ liệu lịch sử rồi kết luận quá khứ “sai” mà không xét hiệu lực.

### Các phiên bản cần phân biệt

| Phiên bản | Mục đích |
| --- | --- |
| **Schema version** | Biết cấu trúc dữ liệu mà event/API phải tuân theo. |
| **Rule version** | Biết logic pass/fail và các ngoại lệ ở thời điểm kiểm tra. |
| **Reference dataset version** | Biết danh mục mã, mapping hoặc nguồn chuẩn đã dùng. |
| **Asset/content version** | Biết chính xác tài sản/phiên bản nào được kiểm tra. |
| **Processing/purpose policy version** | Biết quy tắc xử lý, phạm vi và trách nhiệm liên quan. |
| **Workflow version** | Biết state transition nào hợp lệ trong giai đoạn nghiệp vụ. |

### Kế hoạch thay đổi một rule

1. Owner đề nghị thay đổi và mô tả **lý do, use case và ảnh hưởng**.
2. Xác định dữ liệu quá khứ có cần re-evaluate/backfill hay giữ kết quả theo rule cũ.
3. Chuẩn bị **fixture và acceptance criteria** cho cả phiên bản cũ/mới.
4. Đánh giá **false positive, false negative và ảnh hưởng người dùng** ở chế độ mô phỏng nếu phù hợp.
5. Triển khai cùng version, ghi nhận điểm nào đang chạy phiên bản nào.
6. Theo dõi lỗi và có rollback không làm phát tán dữ liệu chưa hợp lệ.
7. Dừng hoặc hủy rule cũ khi các consumer và điều kiện phù hợp đã được cập nhật.

**Không dùng kết quả PASS của rule v1 như bằng chứng tự động cho v3** nếu logic hoặc dữ liệu nền thay đổi. Khi sử dụng kết quả cũ để chia sẻ ra ngoài, cần xem policy có chấp nhận tình trạng cũ hay đòi revalidation.

## 18. Event ordering, idempotency và chính xác của trạng thái

Một trạng thái được xử lý từ event không thể đánh giá chỉ bằng tính đúng định dạng.

### Tình huống out-of-order

~~~text
10:00 shipment IN_TRANSIT xảy ra ở hệ thống vận chuyển
10:02 shipment DELIVERED xảy ra
10:03 hệ thống trung tâm nhận DELIVERED
10:04 hệ thống trung tâm nhận IN_TRANSIT do retry/trễ mạng
~~~

Nếu cập nhật theo **thời điểm nhận cuối cùng**, trạng thái có thể bị quay ngược IN_TRANSIT dù đã DELIVERED. Cần quy tắc xét **event version, ordering, nguồn và state machine**, không đơn giản “timestamp lớn nhất luôn đúng”.

### Một rule có thể cần các trường

- **event_id** để nhận diện replay/idempotency.
- **shipment_ref + tenant_ref** để định danh đúng đối tượng.
- **source_system_ref** để biết bên phát.
- **event_occurred_at và ingested_at** để phân biệt thời điểm xảy ra và thời điểm tới.
- **sequence/version** khi nguồn có bảo đảm thứ tự.
- **status và workflow_version** để xác minh chuyển trạng thái.

**Mỗi trường cần được chứng minh là cần thiết.** Không thêm email, điện thoại, địa chỉ vào event status chỉ để tăng chất lượng ordering. Nếu thiếu thông tin cần để phân xử, quy tắc có thể để **UNKNOWN và reconcile**, thay vì suy đoán.

### At-least-once delivery không phải lỗi dữ liệu

Broker hoặc webhook có thể cung cấp ít nhất một lần, nên cùng event tới nhiều lần là bình thường. Rule dedup phải xét **event identity và ngữ nghĩa xử lý**. Xóa mọi bản ghi “giống nhau” mà không xem provenance có thể làm mất các sự kiện lặp lại hợp lệ.

## 19. Data quality và phân loại dữ liệu theo mức tác động

Dữ liệu chất lượng kém có thể ảnh hưởng **confidentiality, integrity, availability** và quyền riêng tư; nhưng mức nghiêm trọng phụ thuộc nội dung và tác vụ.

| Tình huống | Hậu quả có thể có | Control liên quan |
| --- | --- | --- |
| Địa chỉ giao sai và đơn được gửi nhầm. | Ảnh hưởng giao hàng, có thể tiết lộ thông tin người nhận. | Accuracy verification, assignment, giới hạn field chia sẻ, incident process. |
| Carrier assignment sai tenant. | Đối tác nhìn thấy đơn không thuộc phạm vi. | Referential consistency + authorization theo object/tenant, default deny sharing. |
| Trùng event giao thành công. | KPI đếm sai, job xử lý lặp. | Idempotency, uniqueness theo event ID, reconciliation. |
| Dữ liệu kiểm thử dùng địa chỉ thật. | Bản sao dữ liệu nhạy cảm ở môi trường yếu hơn. | Test fixtures giả, classification, hạn chế nhân bản. |
| Một user bị gắn sai customer_ref. | Liên kết nhầm hồ sơ, gây lộ hoặc sửa sai lịch sử. | Nguồn chuẩn, quyền, review thủ công khi ambiguity cao. |
| Quarantine không giới hạn quyền. | Payload sai có thể chứa secret/PII và bị truy cập ngoài nhiệm vụ. | Quyền hẹp, retention, masking metadata, audit. |
| Báo cáo bị thiếu một nguồn dữ liệu. | Chỉ số không đại diện đúng hoạt động. | Coverage/completeness theo nguồn và kỳ, gắn quality status. |

**Classification label không tự bảo đảm chất lượng**, cũng không chứng minh xử lý hợp lệ. Một bản ghi Restricted có thể sai; một record Public có thể không nên xuất vì chưa được kiểm tra đúng phiên bản phát hành. Cần cả **quality, authorization, purpose, DLP và minimization**.

### Aggregate impact

Một tỷ lệ lỗi 0,1% có thể là rất lớn nếu áp lên hàng triệu người; một lỗi duy nhất có thể nghiêm trọng nếu là mã tài khoản đặc quyền hoặc điểm giao nhầm. Không chọn ngưỡng chỉ theo tỷ lệ tổng. Hãy xem **khối lượng, nhóm bị ảnh hưởng, tính nhạy cảm, khả năng lan rộng và chi phí sửa**.

## 20. Không đánh đổi minimization để đạt chỉ số chất lượng đẹp

Một chương trình chất lượng dữ liệu có thể vô tình thúc đẩy **overcollection**:

- Ép tất cả người dùng nhập số điện thoại để tăng completeness, dù chỉ một số luồng cần liên hệ qua số.
- Thu ảnh giấy tờ hoặc địa chỉ đầy đủ để xác minh một báo cáo chỉ cần mã tỉnh.
- Copy nguyên payload vào bảng DQ exceptions để reviewer dễ xem.
- Gửi dữ liệu cá nhân sang bên thứ ba chỉ để kiểm tra định dạng/accuracy mà chưa xét mục đích và quyền.
- Giữ dữ liệu lỗi vô hạn để có thể “sửa sau”.
- Sao chép production snapshot sang staging để chạy rule.

### Thực hiện DQ theo data minimization

1. **Chọn quy tắc đúng mục đích**, không áp yêu cầu toàn cục ngoài nhu cầu.
2. **Kiểm tra tại nguồn nếu có thể**, trả kết quả pass/fail hoặc reason code thay vì truyền giá trị thô.
3. **Dùng metadata/aggregate** để đo lỗi; mở quyền xem record chi tiết theo case có kiểm soát.
4. **Không tạo thêm định danh mới** nếu một mã nội bộ có thể phục vụ việc đối soát.
5. **Tách giá trị nguồn với evidence DQ**: audit chỉ giữ tham chiếu và kết quả khi đủ.
6. **Chỉ kiểm tra thông tin cá nhân với nguồn hợp lệ**, tránh gọi dịch vụ ngoài không được phép.
7. **Có retention/xóa** cho quarantine, dataset đã sửa, báo cáo lỗi và bản sao.

### Masking không đồng nghĩa sửa dữ liệu

Masking có thể giảm thông tin hiển thị cho reviewer hoặc người dùng, nhưng không làm giá trị sai trở thành đúng. Ngược lại, việc chuyển một giá trị đầy đủ thành **mã vùng** có thể làm nó phù hợp hơn cho báo cáo tổng hợp; cần hiểu đây là **transformation theo purpose**, không phải xác minh accuracy địa chỉ gốc.

## 21. Correction: sửa đúng nguồn, giữ provenance và chống ghi đè mù

Quy trình sửa dữ liệu tốt cần phân biệt **phát hiện lỗi, quyết định sửa, cập nhật nguồn và đồng bộ bản sao**. Nếu nguồn chuẩn bị sửa nhưng cache/report/export vẫn dùng giá trị cũ, chất lượng thực tế chưa được cải thiện end-to-end.

### Correction workflow

~~~mermaid
sequenceDiagram
    participant DQ as Quality Engine
    participant S as Data Steward
    participant SRC as Authoritative Source
    participant APP as Business Service
    participant OUT as Downstream Consumers
    DQ->>S: Rule fail + asset_ref + reason_code
    S->>SRC: Kiểm tra với nguồn hợp lệ theo quyền
    SRC-->>S: Bằng chứng và giá trị được xác nhận
    S->>APP: Yêu cầu correction có owner/version
    APP->>APP: Check permission, invariant và optimistic version
    APP-->>S: Accepted hoặc conflict cần review
    APP->>OUT: Publish correction event tối thiểu
    OUT-->>APP: Ack / reconciliation outcome
    APP->>DQ: Re-evaluate rule + quality state
~~~

Mô hình là **ví dụ nghiệp vụ**, không giả định mọi hệ thống dùng cùng cách xác nhận. Những trường hợp không thể đối chiếu có thể cần trạng thái **unresolved**; không buộc hệ thống điền một giá trị giả để báo “100% accurate”.

### Evidence tối thiểu cho correction

~~~json
{
  "correction_ref": "dq-correction-0041",
  "asset_ref": "shipment-demo-021",
  "asset_version_before": 8,
  "asset_version_after": 9,
  "rule_ref": "DQ-PROVINCE-REF-002:v2",
  "outcome": "CORRECTED_AFTER_REVIEW",
  "source_ref": "approved-source-ref-03",
  "reviewer_ref": "steward-ref-07",
  "occurred_at": "2026-11-30T08:00:00Z",
  "downstream_reconciliation": "PENDING"
}
~~~

Đây là dữ liệu giả; không lưu địa chỉ cũ/mới trực tiếp trong audit nếu **record reference + quyền truy cập nguồn** đã đủ. Nếu nghĩa vụ hoặc nghiệp vụ đòi giữ một bản lịch sử giá trị, phải có phạm vi, lý do, quyền và lịch riêng; không coi log là nơi chứa bản gốc vô hạn.

### Race và lost update

Nếu hai người cùng sửa một hồ sơ, **đọc rồi ghi** mà không kiểm soát version có thể ghi đè bản vừa được xác minh. Dùng optimistic concurrency, transaction hoặc cơ chế phù hợp; nếu có conflict, không lấy “bản có timestamp mới nhất” làm chân lý cho mọi loại field.

## 22. Quality metrics, SLO và cách đo không gây hiểu nhầm

Không thể quản trị DQ bằng một con số “data quality score” tổng hợp mà không biết từng chiều, tập dữ liệu và mẫu số.

### 22.1. Công thức cơ bản

Với một rule có phạm vi rõ:

~~~text
eligible = số đối tượng thuộc phạm vi rule
evaluated = số đối tượng có thể đánh giá
passed = số đối tượng evaluated đạt
failed = số đối tượng evaluated không đạt
unknown = eligible - evaluated  (sau khi loại Not Applicable đúng cách)

pass_rate = passed / evaluated    (nếu evaluated > 0)
coverage  = evaluated / eligible  (nếu eligible > 0)
failure_rate_among_evaluated = failed / evaluated
~~~

Chỉ công bố pass_rate mà không có **coverage** có thể che việc phần lớn dữ liệu chưa được scan. Nếu **eligible = 0**, đánh dấu NOT_APPLICABLE hoặc NO_DATA theo quy ước, không chia cho 0. Nếu có một tập **not applicable**, nó phải được loại hợp lý khỏi eligible và theo dõi số lượng riêng khi cần.

### 22.2. Những chỉ số cần theo dõi

| Metric | Ý nghĩa | Không nên suy ra |
| --- | --- | --- |
| **Pass rate theo rule** | Phần dữ liệu đã đánh giá đáp ứng expectation. | Mọi giá trị đã chính xác ngoài thực tế. |
| **Evaluation coverage** | Bao nhiêu đối tượng thuộc scope thực sự được kiểm tra. | Coverage cao nghĩa là logic đúng. |
| **Unknown / unscannable** | Thiếu reference, lỗi nguồn, không đọc được định dạng. | Unknown là pass. |
| **False positive** | Rule flag sai đối tượng hợp lệ theo tập đánh giá tham chiếu. | Có thể giảm bằng cách bỏ kiểm tra quan trọng mà không có thẩm định. |
| **False negative** | Rule bỏ sót dữ liệu lỗi theo tập đánh giá tham chiếu. | Không đo được từ chỉ các record bị flag. |
| **Age of unresolved issues** | Lỗi chưa được xử lý tồn tại bao lâu. | Mọi lỗi quá hạn phải tự sửa bằng suy đoán. |
| **Correction recurrence** | Lỗi tương tự xuất hiện lại sau sửa. | Sửa record một lần đã khắc phục nguyên nhân nguồn. |
| **Reference/schema drift** | Rule hoặc data khác danh mục/contract hiện hành. | Drift luôn là lỗi; có thể là thay đổi nghiệp vụ hợp lệ. |
| **Downstream propagation** | Dữ liệu lỗi đã tới những hệ thống/người nhận nào. | Chỉ xử lý ở nguồn là đủ. |
| **Privacy leakage in DQ logs** | Metadata và payload DQ có vô tình ghi raw PII/secret? | Cần lưu giá trị thật vào metric để đo. |

### 22.3. Ngưỡng chỉ là kết quả quyết định nghiệp vụ

Đặt **99% completeness** là SLO có thể phù hợp một tập dữ liệu, nhưng một lỗi 1% còn lại có thể ảnh hưởng đối tượng nhạy cảm. Một rule cấm **cross-tenant assignment** có thể cần hành vi chặn ngay cho từng sự kiện thay vì chấp nhận tỷ lệ lỗi nhỏ. Các giá trị mục tiêu phải được **owner xác nhận theo mức tác động**, đo và điều chỉnh; không có một tỷ lệ chuẩn áp cho mọi data quality rule.

### 22.4. Tránh “metric gaming”

Nếu KPI tính số record non-null, đội phát triển có thể điền “N/A” vào mọi trường để đạt 100%. Nếu KPI tính số record không lỗi, có thể loại record khó khỏi mẫu số. Cần giám sát **eligible population, not applicable, unknown, input volume, change history và kết quả downstream** để tránh chỉ làm đẹp thống kê.

## 23. Data quality rule liên kết với sharing và DLP

Một dataset có thể đạt schema rule nhưng **không được phép chia sẻ** vì chưa có quyền, mục đích hoặc người nhận phù hợp. Ngược lại, một luồng chia sẻ được cho phép về quyền có thể cần **giữ lại** nếu dữ liệu không đủ chính xác cho hành động rủi ro cao.

### Ví dụ hai tầng quyết định

~~~text
Step 1: Data quality gate
    Does current dataset satisfy the quality requirement for this purpose?

Step 2: Sharing authorization and minimization
    Is recipient authorized to receive these fields and records?

Only if both required conditions are met:
    Generate approved projection and transfer with controls.
~~~

**Quality PASS không cấp quyền.** Một file chứa số điện thoại hợp lệ và địa chỉ đầy đủ vẫn không được gửi cho một bên nhận không có quyền. **DLP ALLOW không chứng minh accuracy**; một kênh bảo vệ tốt vẫn có thể chuyển địa chỉ sai.

### Tình huống chia sẻ dữ liệu giao vận

Một carrier được duyệt cho một tập đơn; payload yêu cầu:

- order_ref khớp assignment của carrier;
- delivery_method tương thích với field trong payload;
- delivery_location đủ cho phương thức giao;
- không chứa lịch sử mua, payment details hoặc ghi chú không cần;
- trạng thái đơn không bị lấy từ event trễ mà chưa được reconciliation.

Nếu một rule critical chưa đạt, hệ thống có thể **hold bản xuất của đơn liên quan**, không nhất thiết chặn tất cả đơn của mọi đối tác. Phải xử lý **đúng granularity**: chặn bản ghi lỗi nếu policy cho phép, thay vì mở toàn bộ hoặc đóng toàn bộ không cân nhắc.

### Đừng để quality gate làm rò dữ liệu

Thông báo “số điện thoại 091... của khách X bị sai” trong dashboard rộng hoặc email cảnh báo có thể tiết lộ thông tin. Dùng **rule_id, record_ref, nhóm lỗi và kênh review có quyền**; chỉ hiển thị giá trị thô cho người có nhu cầu được phê duyệt.

## 24. Audit, retention, xóa và khôi phục với dữ liệu chất lượng

**Data quality evidence** cũng là dữ liệu, đôi khi liên kết với cá nhân hoặc lộ nghiệp vụ. Nó cần kiểm kê, nhãn, quyền, owner và lịch lưu riêng.

### Những bản sao phát sinh

| Nơi tồn tại | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **DQ audit event** | Chứa record_ref, rule_id, thời gian có thể liên kết với cá nhân. | Metadata tối thiểu, quyền đọc, retention, bảo vệ tính toàn vẹn. |
| **Quarantine** | Có thể giữ raw payload lỗi/secret/PII. | Chỉ lưu khi cần, phân quyền hẹp, expiry, review và xóa. |
| **Repair worklist** | Ticket có thể sao chép giá trị và ảnh chụp. | Dùng tham chiếu; hạn chế attachment, phân quyền theo case. |
| **Reprocessed event** | Có thể phát tán lại dữ liệu đã lỗi thời hoặc đã bị thu hồi quyền. | Idempotency, version, purpose/recipient re-check. |
| **Analytics quality dashboard** | Nhóm nhỏ hoặc filter có thể suy ra thông tin. | Aggregation, giới hạn filter, quyền xem. |
| **Backup/restore** | Khôi phục bản dữ liệu đã sửa/xóa hoặc reference cũ. | Reconciliation, chính sách phục hồi và xử lý hậu khôi phục. |
| **Staging/test** | Bản copy dữ liệu sản xuất ngoài phạm vi. | Fixture nhân tạo, kiểm tra chuỗi đánh dấu giả. |

### Xóa dữ liệu không phải “lỗi chất lượng”

Nếu một trường được xóa theo retention hoặc yêu cầu xử lý hợp lệ, không nên để batch DQ coi nó là **missing cần phục hồi từ backup**. Rule phải biết **tình trạng vòng đời** và lý do hợp lệ của việc không tồn tại. Khôi phục dữ liệu đã được xử lý hết hạn chỉ để nâng completeness có thể đi ngược mục đích ban đầu.

### Chất lượng dữ liệu sau restore

Backup có thể mang dữ liệu, mapping hoặc quyền cũ. Sau khi restore, phải đánh giá **rule version, source version, quyền hiện hành, correction đã xảy ra, dữ liệu hết hạn và trạng thái event**. Không tự coi snapshot có timestamp mới nhất là dữ liệu đúng nhất; cần kiểm tra lineage và yêu cầu nghiệp vụ.

### Retention không có số ngày chung

Thời hạn giữ evidence, quarantine, dữ liệu nghiệp vụ và backup có thể khác nhau vì mục đích/nghĩa vụ. Quyết định cần do owner và bộ phận phù hợp phê duyệt. **Không lấy lý do “có thể cần để cải thiện DQ” làm căn cứ giữ dữ liệu vô hạn**.

## 25. Bộ kiểm thử cho data quality rule

### Ma trận kiểm thử

| Nhóm | Fixture/kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Validity** | delivery_method là enum không hỗ trợ. | Trả mã lỗi được kiểm soát; không lưu dữ liệu trái contract. |
| **Conditional completeness** | HOME_DELIVERY thiếu location. | Fail rule thích hợp trước persist; không log raw body. |
| **Not applicable** | PICKUP_POINT không có home_address nhưng có pickup_point_ref hợp lệ. | Pass điều kiện tương ứng; không ép thu home_address. |
| **Unknown** | Reference catalog tạm không khả dụng. | UNKNOWN/HOLD/RETRY theo rule; không báo PASS giả. |
| **Reference version** | Mã từng hợp lệ ở thời điểm cũ. | Đánh giá với catalog hiệu lực phù hợp; không kết luận sai hàng loạt. |
| **Uniqueness** | Hai tenant cùng external_order_ref. | Không gộp hai đơn thuộc tenant khác nhau. |
| **Idempotency** | Cùng event_id gửi lại y hệt. | Không nhân đôi nghiệp vụ; xử lý retry hợp lệ. |
| **Conflicting duplicate** | Cùng idempotency key nhưng payload khác. | Quarantine/điều tra, không ghi đè mù. |
| **Accuracy source conflict** | Địa chỉ hồ sơ mới khác địa chỉ đã chốt của đơn. | Không tự thay địa chỉ đơn; có quy trình xác minh. |
| **State transition** | DELIVERED rồi nhận IN_TRANSIT cũ. | Không rollback trạng thái sai; xử lý event trễ. |
| **Clock skew** | event time ở tương lai bất thường. | Flag/UNKNOWN theo policy, không âm thầm sửa timestamp. |
| **Cross-field consistency** | End trước start. | Fail theo contract thời gian; không tạo booking sai. |
| **Aggregates** | Một đơn có nhiều event giao. | KPI không double count; định nghĩa đơn vị đếm rõ. |
| **Authorization** | Caller thử sửa bản ghi ngoài tenant. | Không sửa dù dữ liệu mới qua validation. |
| **Schema change** | Thêm trường mới vào DTO hoặc event. | Rule registry/contract test phát hiện thiếu mapping/review. |
| **Overcollection** | Flow PICKUP gửi thêm birth_date hoặc home_address không cần. | Backend không lưu/chuyển trường thừa theo contract. |
| **Log/trace** | Đầu vào chứa chuỗi đánh dấu giả. | Không xuất raw value vào log/ticket/dashboard. |
| **Quarantine retention** | Record giả quá hạn quarantine. | Có xử lý theo lịch và ghi audit tối thiểu. |
| **Correction race** | Hai reviewer sửa cùng phiên bản. | Có optimistic conflict/review, không lost update. |
| **Backup restore** | Restore dữ liệu giả đã sửa/xóa. | Reconcile với policy hiện hành trước khi phục vụ. |
| **Sharing quality gate** | Carrier có quyền nhưng một đơn có field critical UNKNOWN. | Không gửi đơn không đáp ứng rule bắt buộc; không lộ dữ liệu vào lỗi. |
| **Evaluation coverage** | 100 record eligible, scanner chỉ xử lý 60. | Báo coverage 60%, không hiển thị “100% accurate”. |

### Gherkin minh họa

~~~gherkin
Feature: Data quality rules for purpose-specific processing

  Scenario: Conditional completeness does not force excessive collection
    Given the buyer chooses pickup point delivery
    And the approved contract requires a pickup point reference
    When the buyer submits a valid pickup point without home address
    Then the request passes the applicable completeness rule
    And the system does not require or persist an unrelated home address

  Scenario: Invalid home delivery input is rejected without leaking content
    Given the buyer chooses home delivery
    And the request has no valid delivery location
    When the server validates the delivery request
    Then the server rejects it with a stable rule identifier
    And no invalid address payload is copied into ordinary logs

  Scenario: A repeated event is handled idempotently
    Given a shipment event has already been processed
    When the same event identifier is received again with the same contents
    Then the shipment state is not duplicated or rolled backward
    And the retry is recorded using metadata only

  Scenario: Missing reference data is not silently accepted
    Given the province reference service is unavailable
    When an external export requires verified province codes
    Then the evaluation result is unknown or held under approved fallback
    And the system does not claim the export passed the rule

  Scenario: Data quality approval cannot override sharing authorization
    Given a dataset passes all applicable quality checks
    And an external recipient lacks an approved sharing grant
    When the recipient requests a dataset export
    Then no protected fields or records are transferred
    And the denial is recorded without raw customer values
~~~

Đây là **tiêu chí nghiệm thu dự kiến**, không phải kết quả đã chạy trên một hệ thống thật. Kiểm tra nên sử dụng dữ liệu hoàn toàn giả, có thể cần xem **SQL thực thi, payload vào cache/event, log và trạng thái PEP**, không chỉ HTTP status hoặc một cờ pass trong response.

## 26. Tình huống xuyên suốt: sửa chất lượng dữ liệu giao hàng

### 26.1. Bối cảnh

Một doanh nghiệp có các thành phần:

- **Order Service** lưu thông tin đặt hàng và phương thức giao.
- **Shipment Service** ghi nhận trạng thái, carrier assignment và thời điểm giao.
- **Partner API** chuyển tập trường tối thiểu tới đối tác giao.
- **Analytics** tính tỷ lệ giao đúng hạn theo tỉnh/tháng.
- **Support** tiếp nhận yêu cầu sửa thông tin khi người dùng phát hiện sai.

Vấn đề xuất hiện:

1. Một số đơn giao tại nhà thiếu location.
2. Một số event tới hai lần do retry, số đơn DELIVERED trong báo cáo bị đếm trùng.
3. Carrier A thấy assignment có shipment_ref thuộc tenant khác.
4. Một số mã tỉnh cũ không còn trong bảng danh mục mới.
5. Support nhận yêu cầu đổi địa chỉ hồ sơ sau khi đơn đã giao.
6. Đối tác xin thêm lịch sử mua để “tăng chất lượng giao”.

### 26.2. Phân loại từng vấn đề

| Vấn đề | Chiều rule | Cách tiếp cận |
| --- | --- | --- |
| Thiếu điểm giao cho HOME_DELIVERY. | Conditional completeness. | Reject input mới; dữ liệu cũ review/quarantine tùy trạng thái đơn. |
| Retry gây đếm trùng. | Idempotency, uniqueness, metric consistency. | Định nghĩa event identity và đơn vị đếm, reprocess có kiểm soát. |
| Assignment chéo tenant. | Referential integrity, security-critical consistency. | Chặn chia sẻ, điều tra quy tắc liên kết và quyền. |
| Mã tỉnh cũ không khớp danh mục mới. | Validity theo effective version. | Đối chiếu mã với danh mục hiệu lực tại thời điểm liên quan; không sửa lịch sử mù. |
| Đổi địa chỉ hồ sơ sau khi đơn đã giao. | Accuracy theo object/time, provenance. | Tách profile address và order delivery snapshot; có đường sửa đúng phạm vi. |
| Đối tác muốn lịch sử mua. | **Không phải nhu cầu DQ tự động hợp lệ.** | Xem xét purpose/recipient/field mapping; mặc định không mở rộng chia sẻ. |

### 26.3. Một quality rule cho báo cáo

Giả định mỗi shipment có nhiều event. KPI cần **mỗi đơn giao được tính một lần theo định nghĩa đã duyệt**, không phải đếm mỗi event DELIVERED.

~~~sql
-- Ví dụ giả định: shipment_facts có một hàng đã reconciliation
-- cho mỗi shipment theo đơn vị đếm của báo cáo.
SELECT
    province_code,
    report_month,
    COUNT(*) AS completed_shipments,
    SUM(CASE WHEN delivered_on_time = TRUE THEN 1 ELSE 0 END)
        AS on_time_shipments
FROM shipment_facts
WHERE tenant_ref = :authorized_tenant
  AND report_month >= :from_month
  AND report_month < :to_month_exclusive
  AND completion_status = 'COMPLETED'
GROUP BY province_code, report_month;
~~~

Nếu nguồn thực tế chứa nhiều hàng trên mỗi shipment, **không được dùng trực tiếp COUNT(*)** trước khi xác định cách chọn một kết quả cuối theo event identity và trạng thái. Cần nêu rõ “COMPLETED” có nghĩa gì trong mô hình, các đơn chưa hoàn tất có nằm ở mẫu số không và có áp dụng quy tắc hủy/hoàn riêng không.

### 26.4. Quyết định chia sẻ

Đối tác đã được phê duyệt có thể nhận **đơn đang được phân công + địa điểm giao cần thiết + trạng thái liên quan**. Nếu một đơn chưa qua rule dữ liệu bắt buộc, service có thể giữ đúng đơn đó và gửi hướng xử lý, thay vì gửi giá trị giả để “đạt SLA”. Tuy nhiên, không tự dừng toàn hệ thống vì một chỉ số báo cáo phụ bị trễ; mức ảnh hưởng và hành động phải phân biệt.

### 26.5. Bằng chứng cuối cùng

Đầu ra của một chu trình xử lý nên gồm **rule outcome, tập record bị ảnh hưởng theo mã tham chiếu, owner, trạng thái sửa, version và kết quả kiểm tra lại**, cùng thông tin cần thiết để đối soát downstream. Không cần phát hành bảng full customer profile để chứng minh đã sửa lỗi.

## 27. Những anti-pattern thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Accuracy = qua regex”. | Dữ liệu đúng định dạng nhưng sai với thực tế. | Tách validity với accuracy, có nguồn xác minh phù hợp. |
| Mọi field đều NOT NULL. | Overcollection, sai ở use case không áp dụng. | Completeness theo purpose và điều kiện. |
| Thêm sentinel N/A để nâng tỷ lệ. | Báo cáo chất lượng giả và dữ liệu không chính xác. | Phân biệt unknown/not applicable/withheld. |
| Dùng COUNT(*) làm KPI mà không định nghĩa đơn vị đếm. | Retry và nhiều event làm sai chỉ số. | Quy định business key, state và reconciliation. |
| Unique theo số điện thoại hoặc tên. | Gộp nhầm các cá nhân khác nhau. | Khóa phù hợp với nguồn/tenant, review entity resolution. |
| Áp danh mục mới vào toàn bộ dữ liệu cũ. | Flag sai dữ liệu hợp lệ theo thời điểm. | Reference version/effective date và migration có kiểm soát. |
| Lấy timestamp lớn nhất làm sự thật. | Event trễ hoặc clock skew ghi đè trạng thái đúng. | Workflow/version/provenance và xử lý out-of-order. |
| Khi reference service lỗi thì PASS. | Dữ liệu chưa kiểm tra lọt vào xử lý/chia sẻ. | UNKNOWN, retry/hold hoặc safe fallback được duyệt. |
| Rule fail là xóa record ngay. | Mất chứng cứ, hỏng nghiệp vụ và audit. | Reject/quarantine/correction theo vòng đời và severity. |
| Auto-correct địa chỉ theo nguồn mới nhất. | Có thể giao nhầm hoặc sai snapshot đơn. | Xác định nguồn chuẩn theo field/object/time, xác minh khi cần. |
| DQ dashboard ghi nguyên dữ liệu lỗi. | Tạo kho PII/secret không cần thiết. | Metadata, rule ID, reference và quyền review hẹp. |
| Quarantine vô thời hạn. | Tích tụ dữ liệu nhạy cảm và bản lỗi. | Retention, owner, trạng thái xử lý và xóa. |
| Copy production để kiểm tra DQ ở test. | Phát tán dữ liệu thật sang môi trường khác. | Tạo fixture dữ liệu giả, trường hợp biên có chủ đích. |
| Chỉ đo pass rate, không đo coverage. | Chỉ scan 10% vẫn báo đạt cao. | Theo dõi eligible/evaluated/unknown/not applicable. |
| Một global quality score cho mọi purpose. | Che rule critical và sự khác biệt tác động. | Rule-level metrics, severity và mục đích cụ thể. |
| Khi rule đổi không có version. | Không tái hiện kết quả hoặc điều tra lịch sử. | Registry/version, rollout, review/backfill theo quyết định. |
| Sửa nguồn nhưng quên cache/export/đối tác. | Dữ liệu sai tiếp tục được dùng downstream. | Data lineage, correction event, reconciliation và vòng đời. |
| Dữ liệu đã xóa bị hệ DQ tự khôi phục. | Có thể trái retention/điều kiện xử lý. | Nhận biết lifecycle state, backup policy và quyền xóa. |
| Quality PASS được coi là sharing ALLOW. | Dataset tốt vẫn có thể tới sai recipient. | DQ và authorization/DLP là hai cổng độc lập. |
| Chọn ngưỡng cố định không xét ảnh hưởng. | Lỗi nghiêm trọng bị coi nhỏ hoặc lỗi nhẹ gây tắc nghẽn. | Severity, exposure, use case và SLO được owner phê duyệt. |

## 28. Bài tập thực hành: rule catalog cho hệ thống đặt lịch đa tenant

### 28.1. Đề bài

Một nền tảng đặt lịch hỗ trợ nhiều tenant có các field:

~~~text
appointment_ref, tenant_ref, service_type, location_code,
appointment_start, appointment_end, status,
customer_ref, contact_email, contact_phone,
free_text_note, created_at, updated_at
~~~

Nền tảng có ba mục đích:

1. **P1 – Đặt lịch tại cơ sở:** chọn loại dịch vụ, điểm hẹn và khoảng giờ còn trống.
2. **P2 – Nhắc lịch theo kênh đã chọn:** gửi thông báo qua ứng dụng/email/SMS khi điều kiện xử lý áp dụng được đáp ứng.
3. **P3 – Báo cáo số lịch hoàn tất theo cơ sở/tuần:** chỉ cần dữ liệu tổng hợp để bố trí nhân lực.

Nhóm phát triển đề xuất “mọi lịch phải có cả email và phone, mọi field đều NOT NULL, ai không nhập địa chỉ thì coi chất lượng thấp; mỗi lần validation fail phải log toàn bộ body để debug; cứ có hai lịch cùng customer_ref thì xóa một; mọi dữ liệu cũ có status UNKNOWN phải sửa thành CONFIRMED”.

### 28.2. Yêu cầu

1. Chỉ ra **ít nhất tám** vấn đề về tính đúng đắn, privacy, minimization và khả năng điều tra trong đề xuất.
2. Viết **purpose-to-field mapping** cho P1/P2/P3, đánh dấu Required/Conditional/Optional/Derived/Not-collected.
3. Xây **ít nhất sáu data quality rules** về validity, conditional completeness, consistency, uniqueness, timeliness và accuracy hoặc reconciliation.
4. Với từng rule nêu **ID, scope, expectation, not-applicable, severity, action, owner và reference/version**.
5. Thiết kế SQL hoặc validation giả để đảm bảo **appointment_end sau appointment_start** khi cả hai được cung cấp theo contract, nhưng không yêu cầu home_address cho use case không cần.
6. Nêu cách phát hiện **duplicate booking** mà không gộp mọi lịch cùng customer_ref, và cách phân biệt retry/idempotency với hai lịch thật.
7. Với event **APPOINTMENT_CONFIRMED** đến trễ sau **APPOINTMENT_CANCELLED**, mô tả xử lý theo workflow/version thay vì last-write-wins mù.
8. Với báo cáo P3, nêu **đơn vị đếm**, bộ lọc tenant/cơ sở/tuần và cách không load contact_email/phone vào analytics.
9. Thiết kế quarantine/audit chỉ lưu **reference và rule outcome** khi đủ; nêu quyền và retention.
10. Viết ít nhất **tám ca kiểm thử** bao gồm NULL hợp lệ, invalid enum, cross-tenant, duplicate retry, event trễ, quality UNKNOWN, log leakage và schema change.
11. Mô tả quy trình correction có provenance, owner và kiểm tra lại đối với một lịch bị gán nhầm cơ sở.
12. Nêu khi nào dữ liệu quá hạn đã xóa **không được khôi phục chỉ để tăng completeness**.

### 28.3. Ma trận hướng giải rút gọn

| Trường | P1 đặt lịch | P2 nhắc lịch | P3 báo cáo |
| --- | --- | --- | --- |
| **appointment_ref** | Derived/required do hệ thống cấp. | Conditional để liên kết thông báo. | Có thể dùng nội bộ để tránh đếm trùng, không cần ở kết quả cuối. |
| **service_type, location_code, time** | Required/conditional tùy loại lịch. | Chỉ các phần cần trong nội dung nhắc. | location_code + tuần (derived) là chiều tổng hợp. |
| **contact_email** | Không bắt buộc nếu không cần cho việc đặt lịch. | Conditional khi chọn kênh email và điều kiện xử lý hợp lệ. | Not collected for this purpose. |
| **contact_phone** | Không bắt buộc cho mọi lịch. | Conditional khi chọn SMS hoặc quy trình có nhu cầu được duyệt. | Not collected for this purpose. |
| **free_text_note** | Optional/conditional nếu có nhu cầu mô tả cụ thể. | Không tự cần trong payload nhắc. | Không cần. |
| **status** | Required/derived theo workflow. | Conditional theo loại thông báo. | Cần để xác định lịch hoàn tất theo định nghĩa. |

**Ví dụ rule:** “Với appointment tại cơ sở đã chọn thời điểm bắt đầu và kết thúc, end phải sau start theo cùng ngữ nghĩa timezone; khi fail request mới, reject không persist và không log raw body”. “Với P2 qua email, contact_email chỉ cần nếu đã chọn email và điều kiện xử lý được phép; không áp rule này cho nhắc qua ứng dụng”. “Một appointment_ref duy nhất trong tenant; cùng customer_ref có thể có nhiều lịch hợp lệ”.

**Hướng giải đầy đủ** cần đi từ requirement → rule catalog → enforcement → metric → correction → lifecycle. Không đánh đồng dữ liệu chất lượng cao với hồ sơ chứa nhiều thông tin cá nhân. Ngược lại, không cắt những trường thực sự cần để đặt lịch chính xác hoặc giữ toàn vẹn trạng thái.

## 29. Checklist trước khi phê duyệt data quality rule

1. **Có mục đích cụ thể không?** Rule phục vụ kết quả/tác vụ nào và ở tầng nào?
2. **Đã phân biệt dimension chưa?** Accuracy, validity, completeness, uniqueness, consistency, timeliness hay integrity?
3. **Scope đã rõ chưa?** Dataset, field, hàng, tenant, nguồn, thời gian và điều kiện áp dụng?
4. **Có xác định not-applicable không?** Trường không cần cho use case không bị tính là lỗi?
5. **Expectation kiểm thử được chứ?** Có công thức/điều kiện/nguồn tham chiếu cụ thể?
6. **Reference có version và hiệu lực không?** Không đánh giá lịch sử bằng bảng danh mục không phù hợp?
7. **Có owner/reviewer và rule_version không?** Khi logic đổi, ai phê duyệt?
8. **Có phân biệt PASS/FAIL/UNKNOWN/NOT_APPLICABLE không?** Không “làm đẹp” pass rate vì thiếu coverage?
9. **Severity phản ánh hậu quả thật không?** Có xét nhóm bị ảnh hưởng, nhãn, quyền và nghiệp vụ?
10. **Action phù hợp từng điểm kiểm tra không?** Reject/quarantine/warn/correct/hold có làm mất dữ liệu hợp lệ không?
11. **Đã kiểm tra authorization riêng chưa?** Dữ liệu đúng không tự cho đọc/sửa/chia sẻ?
12. **Có tránh thu thập thừa không?** Không thêm trường nhạy cảm chỉ để đạt completeness?
13. **Có quản lý source of truth và provenance không?** Không tự sửa từ timestamp mới nhất?
14. **Có xử lý retry/out-of-order không?** Idempotency, dedup và workflow có version?
15. **Có SQL/API/pipeline enforcement thật không?** Không chỉ rule trên tài liệu hoặc dashboard monitor?
16. **Có kiểm thử SQL/schema/side effects không?** Dữ liệu lỗi không bị ghi vào cache/log/event ngoài mục đích?
17. **Có test cross-tenant và field-level scope không?** Rule không làm lộ hồ sơ ngoài quyền?
18. **Quarantine/audit có tối thiểu không?** Tránh raw payload; có quyền và thời hạn lưu?
19. **Có correction và downstream reconciliation không?** Sửa nguồn có được truyền đúng và không ghi đè sai?
20. **Retention/delete/backup được xét chưa?** Dữ liệu hết hạn không bị hệ thống DQ khôi phục tùy tiện?
21. **Quality metrics có mẫu số đúng không?** Theo dõi eligible, evaluated, unknown, no-data và false positive?
22. **Có rà khi thay schema, partner, reference hoặc mục đích không?** Test và policy theo version?
23. **Có đường xử lý ngoại lệ rõ không?** Reviewer, lý do, expiry, hard rule và dấu vết?
24. **Có kiểm chứng chất lượng cho mục đích sử dụng, không phải điểm số hình thức không?** Kết quả có giúp người dùng và hệ thống đúng hơn?

**Data quality rule biến yêu cầu “dữ liệu đủ chính xác và đáng tin để sử dụng” thành một điều kiện có phạm vi, đo lường, chủ sở hữu, hành động và lịch sử rõ ràng.** Đối với mô hình phân loại và tối thiểu hóa, rule tốt phải **đúng mục đích, không buộc thu thập trường thừa, hạn chế dữ liệu trong log/quarantine, giữ provenance khi sửa và tôn trọng quyền chia sẻ, retention và xóa**. Khi kết hợp validation ở nguồn, constraints, reconciliation, kiểm thử và giám sát trung thực về coverage/unknown, hệ thống vừa nâng chất lượng dữ liệu vừa tránh tạo thêm rủi ro riêng tư trong chính quá trình cải thiện chất lượng.
