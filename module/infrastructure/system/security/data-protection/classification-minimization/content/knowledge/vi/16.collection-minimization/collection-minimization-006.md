# Purpose-to-field mapping: ánh xạ mục đích xử lý tới từng trường dữ liệu cần thu thập

## 1. Purpose-to-field mapping là gì?

Trong chương **Data minimization thu thập**, **purpose-to-field mapping** là phương pháp lập quan hệ có thể kiểm chứng giữa **một mục đích xử lý đã xác định** và **các trường dữ liệu thực sự cần** để thực hiện mục đích đó. Mỗi trường không chỉ được liệt kê theo tên, mà còn cần trả lời: **để làm gì, có bắt buộc không, ở điều kiện nào, thu từ đâu, có phương án ít dữ liệu hơn không, ai được sử dụng và khi nào không còn cần nữa?**

Ví dụ, một cửa hàng trực tuyến cần địa chỉ giao nhận để giao **hàng vật lý**. Điều đó không có nghĩa địa chỉ đầy đủ cũng cần cho báo cáo tổng số đơn theo tỉnh. Cùng một trường có thể được sử dụng trong một mục đích cụ thể nhưng **không được tự động đưa vào tất cả luồng phân tích, tiếp thị, hỗ trợ hoặc lưu log**.

Purpose-to-field mapping tạo ra **bằng chứng thiết kế** cho một quyết định thu thập. Nó là cầu nối giữa câu hỏi nghiệp vụ và các kiểm soát có thể triển khai ở biểu mẫu, API, database, message, pipeline, dashboard, bản xuất, môi trường thử nghiệm và lịch lưu giữ.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, bài học đặt việc ánh xạ này vào toàn bộ vòng đời: **kiểm kê và phân loại dữ liệu, xác định mục đích, giới hạn thu thập/chia sẻ, masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử**.

> **Nguyên tắc trọng tâm:** “Trường này có ích” không đủ để chứng minh “trường này cần thu thập”. Cần nêu mục đích cụ thể, mức chi tiết tối thiểu và lý do tại sao một phương án ít dữ liệu hơn chưa đáp ứng được nhu cầu.

### Kết quả học tập

Người học có thể:

1. Phân biệt mục đích, use case, hoạt động xử lý, loại dữ liệu, trường dữ liệu và căn cứ/điều kiện xử lý.
2. Xây ma trận purpose-to-field có quyết định **required, conditional, optional, derived hoặc not-collected**.
3. Đánh giá tính cần thiết của trường, tìm phương án thay thế, tránh thu thập “để dùng sau”.
4. Chuyển ma trận thành validation ở form/API, projection ở event/export, giới hạn log và kiểm tra schema.
5. Theo dõi mục đích, nguồn, nhãn phân loại, người nhận và retention qua data map.
6. Kiểm thử việc thu thập thừa và đặt quy trình review khi mục đích hoặc schema thay đổi.

## 2. Những khái niệm dễ bị nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Business objective** | Kết quả kinh doanh mong muốn, thường còn rộng. | Nâng chất lượng giao hàng. |
| **Processing purpose** | Lý do cụ thể, được xác định trước, để xử lý dữ liệu. | Xác định địa điểm và người liên hệ để giao đơn vật lý. |
| **Use case** | Tình huống người/hệ thống thực hiện để đạt mục đích. | Nhân viên giao nhận xem chi tiết điểm giao của đơn được phân công. |
| **Processing activity** | Hành động trên dữ liệu: thu thập, lưu, đọc, đối chiếu, chia sẻ, xóa. | API nhận địa chỉ rồi chuyển trường cần thiết tới đối tác giao vận. |
| **Data category** | Nhóm nội dung mang ý nghĩa bảo vệ/quản trị. | Dữ liệu liên hệ, địa chỉ, đơn hàng, thông tin thanh toán. |
| **Data field** | Thuộc tính cụ thể trong schema hoặc biểu mẫu. | delivery_phone, delivery_province, order_ref. |
| **Legal basis / processing condition** | Căn cứ hoặc điều kiện cho phép xử lý trong bối cảnh pháp luật áp dụng. | Phải được xác định với người phụ trách pháp lý/quyền riêng tư; không mặc định mọi mục đích đều dựa trên consent. |
| **Classification label** | Mức bảo vệ thông tin theo chính sách nội bộ. | Internal, Confidential, Restricted trong thang minh họa. |
| **Retention** | Thời hạn và quy tắc xử lý dữ liệu khi hết nhu cầu/nghĩa vụ. | Xóa bản xuất tạm theo lịch được duyệt. |

**Mục đích không phải tên của một bộ phận.** “Marketing”, “Analytics” hay “Operations” quá rộng để giải thích vì sao cần một trường nhạy cảm. “Gửi thông tin ưu đãi tới người đã lựa chọn nhận qua email”, “tính tỷ lệ giao đúng hạn theo tỉnh và tháng” hoặc “xử lý yêu cầu đổi địa chỉ giao của đơn đang mở” là mô tả dễ đối chiếu hơn.

Một trường cũng có thể phục vụ **nhiều mục đích khác nhau**, nhưng từng mối quan hệ phải có căn cứ và giới hạn riêng. Việc đã thu thập địa chỉ để giao hàng không tự chứng minh được quyền dùng địa chỉ đó cho một chương trình tiếp thị mới.

## 3. Cần ánh xạ không chỉ trường, mà cả mức chi tiết và điều kiện

Đánh giá “có cần trường địa chỉ không?” chưa đủ. Cần xét **địa chỉ tới độ chi tiết nào**:

- Giao hàng tới nhà: có thể cần điểm giao đủ để hoàn thành giao nhận.
- Báo cáo giao đúng hạn theo tỉnh: thường chỉ cần mã tỉnh hoặc khu vực được chuẩn hóa.
- Điều phối tuyến đường: dữ liệu vị trí có thể cần mức chi tiết khác, tùy mô hình và phạm vi công việc.
- Khảo sát mức hài lòng không định danh: có thể không cần địa chỉ hay người liên hệ.

Các chiều tối thiểu hóa cần thể hiện trong mapping:

| Chiều | Câu hỏi thiết kế | Quyết định mẫu |
| --- | --- | --- |
| **Loại trường** | Trường có phục vụ trực tiếp mục đích không? | Không yêu cầu ngày sinh cho việc giao đơn thông thường nếu không có lý do phù hợp. |
| **Độ chi tiết** | Có cần dữ liệu chính xác hay chỉ danh mục/tổng hợp? | Tỉnh thay vì địa chỉ đầy đủ cho báo cáo tổng hợp. |
| **Tính bắt buộc** | Luôn cần hay chỉ trong điều kiện cụ thể? | Địa chỉ vật lý chỉ bắt buộc khi chọn giao hàng tới địa điểm. |
| **Nguồn thu thập** | Thu từ người dùng, hệ thống sẵn có hay tính toán từ dữ liệu đã có? | Tính tháng báo cáo từ thời điểm giao, không hỏi người dùng nhập tháng. |
| **Tập bản ghi** | Cần mọi người hay chỉ đơn/tài khoản trong phạm vi? | Chỉ lấy đơn thuộc đối tác giao vận được phân công. |
| **Người nhận** | Bên nào thực sự cần trường này? | Đội phân tích nhận số tổng hợp, không nhận liên hệ của người giao. |
| **Thời điểm và thời gian giữ** | Khi nào cần và giữ trong bao lâu? | Không lấy địa chỉ trước khi có yêu cầu giao; xóa bản tạm theo lịch. |

**Field minimization không đồng nghĩa data minimization hoàn chỉnh.** Một API chỉ có năm trường nhưng trả toàn bộ khách hàng cho người không có nhu cầu vẫn có thể xử lý dữ liệu quá rộng. Cần xét cột, hàng, thời gian, người nhận và bản sao cùng nhau.

## 4. Bắt đầu từ purpose registry, không bắt đầu từ form

Trước khi mở trình thiết kế giao diện và thêm input, nhóm sản phẩm nên tạo một **purpose registry** (danh mục mục đích đã được xem xét) để người phát triển không phải tự đoán vì sao hệ thống cần dữ liệu.

### Một purpose record nên có gì?

| Thuộc tính | Ví dụ minh họa | Vì sao cần |
| --- | --- | --- |
| **purpose_id** | order.physical_delivery | Liên kết nhất quán form, API, data map và bằng chứng. |
| **purpose_description** | Bàn giao đơn hàng vật lý tới người nhận được chỉ định. | Tránh mô tả mơ hồ “để tối ưu vận hành”. |
| **business_owner** | order_operations | Ai chịu trách nhiệm nhu cầu nghiệp vụ. |
| **data_subject_scope** | Người đặt/người nhận liên quan đến đơn. | Biết ai có thể bị ảnh hưởng. |
| **processing_activities** | Thu thập, xác minh, chuyển cho đơn vị vận chuyển, cập nhật trạng thái. | Biết dữ liệu xuất hiện ở đâu. |
| **field_requirements_ref** | mapping-delivery-v2 | Trỏ tới ma trận trường đã duyệt. |
| **recipient_categories** | Dịch vụ xử lý đơn; đối tác được phân công. | Kiểm soát bên nhận và việc chia sẻ tiếp. |
| **processing_conditions_ref** | reviewed-processing-conditions | Dùng tham chiếu tới đánh giá thích hợp, không suy ra từ nhãn. |
| **classification_policy_ref** | approved-data-classification-policy | Gắn mức bảo vệ với nội dung. |
| **retention_policy_ref** | approved-order-lifecycle-schedule | Quản lý lưu và xử lý hết hạn. |
| **review_triggers** | Thêm đối tác, thêm trường, thay mục đích, thay flow. | Nhận biết khi cần đánh giá lại. |

Một purpose record không tự xác nhận tính hợp lệ pháp lý. Tổ chức cần **phân biệt mục đích kinh doanh với căn cứ/điều kiện xử lý được thẩm định**; điều kiện cụ thể phụ thuộc loại dữ liệu, quy định và hoàn cảnh. Không mặc định checkbox đồng ý giải quyết mọi yêu cầu.

### Ví dụ mức độ cụ thể của mục đích

| Mô tả | Có đủ cụ thể để lập mapping? | Vì sao |
| --- | --- | --- |
| “Cải thiện trải nghiệm” | Thường chưa. | Không xác định hoạt động, dữ liệu hoặc người nhận. |
| “Phân tích kinh doanh” | Chưa. | Có thể bao gồm nhiều phép phân tích với dữ liệu khác nhau. |
| “Tính tỷ lệ đơn giao đúng hẹn theo tỉnh/tháng” | Có thể bắt đầu lập mapping. | Chỉ số, đơn vị nhóm và trường cần tương đối rõ. |
| “Gửi xác nhận đặt hàng đến kênh người dùng chọn” | Có thể bắt đầu lập mapping. | Biết hoạt động và kênh liên hệ cần đánh giá. |
| “Cung cấp địa điểm giao hàng cho đơn vị giao đơn được phân công” | Có thể bắt đầu lập mapping. | Biết mục đích, đối tượng nhận và phạm vi theo từng đơn. |

## 5. Cách chứng minh một trường là cần thiết

Không chỉ đánh dấu “required” theo ý kiến người thiết kế. Hãy dùng một chuỗi câu hỏi có thể truy vết.

### Bước A — Viết kết quả nghiệp vụ có thể kiểm tra

Ví dụ: “Giao đúng một đơn vật lý tới địa điểm người mua chọn”. Đây là kết quả có điều kiện và phạm vi cụ thể, khác với khẩu hiệu “cải thiện dịch vụ”.

### Bước B — Xác định thao tác bắt buộc để đạt kết quả

Đặt đơn, xác định mặt hàng, kiểm tra phương thức giao, chuẩn bị vận chuyển, bàn giao cho đơn vị giao và xác nhận trạng thái. Không nhất thiết tất cả các bước dùng cùng dữ liệu.

### Bước C — Kiểm tra từng trường bằng câu hỏi loại bỏ

**Nếu bỏ trường này, có thể hoàn thành mục đích mà không làm sai yêu cầu hay không?** Nếu có, trường có thể không bắt buộc hoặc không cần thu. Nếu chưa rõ, hãy nêu giả định và thử phương án thay thế.

### Bước D — Tìm phương án ít dữ liệu hơn

Thay địa chỉ đầy đủ bằng mã tỉnh nếu chỉ cần thống kê; dùng mã tham chiếu khách hàng để liên kết đơn trong nội bộ thay vì nhân bản tên/điện thoại ở mọi event; dùng trạng thái đơn thay cho ghi chú tự do nếu bài toán chỉ cần biết kết quả.

### Bước E — Xác định điều kiện bắt buộc

Địa chỉ vật lý có thể cần cho giao tại nhà nhưng không cần với sản phẩm kỹ thuật số. Số điện thoại có thể hỗ trợ liên hệ trong một quy trình cụ thể nhưng không nên mặc định là bắt buộc cho mọi đơn nếu kênh liên hệ thay thế đáp ứng được. Ghi rõ điều kiện và ngoại lệ được hỗ trợ.

### Bước F — Liên kết mục đích, quyền, retention và phê duyệt

Trường cần cho một bước không có nghĩa các đội khác đều được đọc hay giữ mãi mãi. Xác định người nhận, mục đích thứ cấp được phép, thời hạn và các nghĩa vụ liên quan. Owner cùng bộ phận phù hợp xem xét trước khi triển khai.

### Mẫu câu biện minh cho một trường

~~~text
Trường: delivery_address
Mục đích: giao hàng vật lý tới địa điểm do người nhận chọn
Điều kiện: delivery_method = HOME_DELIVERY
Vai trò: cung cấp thông tin điểm giao cho dịch vụ được phân công
Phương án ít dữ liệu hơn đã xem: chỉ tỉnh hoặc mã bưu chính
Kết luận: chưa đủ chi tiết cho việc giao tới địa chỉ cụ thể trong flow này
Quyền: chỉ bộ phận/dịch vụ xử lý đơn và đối tác giao đúng đơn
Thời hạn: theo lịch xử lý dữ liệu giao hàng được phê duyệt
Đánh giá lại khi: thay mô hình giao hoặc phạm vi đối tác
~~~

Đây là cách viết **giả định cho use case**, không phải lời khẳng định mọi dịch vụ giao hàng hoặc mọi quốc gia đều phải thu địa chỉ theo một định dạng cố định.

## 6. Ma trận purpose-to-field cho ví dụ thương mại điện tử

Giả sử nền tảng có bốn luồng tách biệt:

- **P1 – Hoàn tất đơn vật lý:** nhận và xử lý đơn giao tại nhà.
- **P2 – Gửi xác nhận giao dịch:** thông báo tình trạng đơn qua kênh được chọn.
- **P3 – Ưu đãi tùy chọn:** gửi thông tin tiếp thị qua một kênh cụ thể khi điều kiện xử lý áp dụng được đáp ứng.
- **P4 – Báo cáo giao đúng hạn:** tính tỷ lệ theo tỉnh và tháng, không cần thống kê từng khách.

**Ký hiệu minh họa:** R = Required cho mục đích/điều kiện đã chỉ rõ; C = Conditional; O = Optional thực sự; D = Derived/không hỏi lại; N = Not collected for that purpose.

| Trường | P1: Giao hàng vật lý | P2: Xác nhận giao dịch | P3: Ưu đãi tùy chọn | P4: Báo cáo đúng hạn |
| --- | --- | --- | --- | --- |
| **order_ref** | R – định danh đơn. | R – liên kết sự kiện với đơn. | N – không cần trong luồng gửi ưu đãi thông thường giả định. | D – có thể dùng nội bộ để tránh đếm trùng, không xuất vào báo cáo. |
| **delivery_address** | C – cần khi giao tới địa chỉ. | N – không cần trong thông báo trạng thái thông thường. | N – không tự dùng cho tiếp thị. | N – chỉ cần cấp tỉnh nếu có trong dữ liệu vận chuyển. |
| **delivery_province** | C – thành phần của thông tin giao nếu flow yêu cầu. | N. | N. | R/D – đọc từ dữ liệu giao, không hỏi người dùng nhập lại cho báo cáo. |
| **recipient_name** | C – chỉ khi cần để bàn giao theo quy trình. | N hoặc một tên hiển thị tối thiểu nếu có nhu cầu đã chứng minh. | N. | N. |
| **delivery_phone** | C – tùy phương thức liên hệ/giao đã duyệt và phương án thay thế. | N nếu xác nhận qua email. | N nếu tiếp thị qua email. | N. |
| **contact_email** | N nếu giao không cần email trong flow giả định. | C – nếu người dùng chọn nhận qua email. | C – chỉ khi kênh email được lựa chọn và các điều kiện xử lý phù hợp. | N. |
| **marketing_preference** | N cho mục đích giao hàng. | N cho thông báo giao dịch không phụ thuộc sở thích tiếp thị. | C – cần kiểm tra trạng thái lựa chọn/quyền trước khi gửi khi áp dụng. | N. |
| **order_timestamp** | R/D – hệ thống ghi khi tạo đơn. | C – nếu thông báo có thông tin thời gian cần thiết. | N. | D – lấy mốc liên quan cho kỳ báo cáo. |
| **on_time_flag** | D – tính từ các sự kiện giao theo định nghĩa nghiệp vụ. | N. | N. | R/D – đầu vào tính chỉ số, không thu trực tiếp từ người mua. |
| **free_text_note** | O/C – chỉ nếu có nhu cầu thực và giới hạn nội dung. | N. | N. | N. |

**Lưu ý:** R/C/O/N ở trên chỉ minh họa **một thiết kế nghiệp vụ giả định**, không phải danh sách bắt buộc cho mọi cửa hàng. Trong một hệ thống cụ thể, việc xác nhận đơn có thể dùng tài khoản ứng dụng thay email; giao nhận có thể ở điểm lấy hàng không cần địa chỉ nhà; một nghĩa vụ riêng có thể yêu cầu thông tin khác. Phải ghi lý do, đánh giá chính sách và xác nhận với owner.

### Đọc ma trận theo hai chiều

**Theo hàng:** contact_email có thể phục vụ thông báo giao dịch và gửi ưu đãi, nhưng hai mục đích có điều kiện, người nhận, nội dung thông báo và quyền khác nhau. Không gộp hai mục đích vì “đã có email”.

**Theo cột:** P4 chỉ cần dữ liệu để tính chỉ số, nên đưa cả contact_email, tên và địa chỉ đầy đủ sang kho báo cáo sẽ tạo trường thừa. Khi báo cáo từ dữ liệu gốc, cần giảm trường trước khi truyền và kiểm tra nhóm nhỏ để không suy ra cá nhân.

## 7. Required, conditional, optional, derived và not-collected

Một lỗi phổ biến là hệ thống chỉ có **required=true/false**, trong khi thực tế còn nhiều quyết định khác.

| Quyết định | Khi nào sử dụng | Hệ quả triển khai |
| --- | --- | --- |
| **Required** | Không thể hoàn thành mục đích cụ thể trong mọi trường hợp thuộc phạm vi đã xác định nếu thiếu trường. | Validate ở backend và giải thích cho người dùng. |
| **Conditional** | Chỉ cần khi điều kiện nghiệp vụ xảy ra. | Hiển thị/validate theo điều kiện; không yêu cầu ở flow khác. |
| **Optional** | Người dùng có thể không cung cấp mà chức năng chính vẫn hoạt động; việc xử lý có mục đích riêng. | Không dùng thủ thuật ép nhập, cần giới hạn quyền và cách dùng. |
| **Derived** | Có thể tính từ dữ liệu đã có hoặc từ hệ thống; không cần người dùng nhập riêng. | Tránh thu lặp; kiểm soát dữ liệu trung gian và phép biến đổi. |
| **Not collected** | Không cần cho mục đích này, hoặc chưa có căn cứ để thu. | Không đưa vào form/API/event cho mục đích đó; từ chối trường không được phép. |
| **Pending review** | Chưa đủ chứng cứ về tính cần thiết hoặc điều kiện xử lý. | Không tự coi required; chuyển người có trách nhiệm đánh giá trước khi mở rộng thu thập. |

**Optional không đồng nghĩa “được dùng cho mọi mục đích”.** Nếu một ghi chú tự do là tùy chọn để mô tả vị trí nhận hàng, nó không mặc nhiên được dùng để xây hồ sơ hành vi. Điều kiện thực thi và retention vẫn phải được xác định.

### Cảnh giác với “required để cho tiện”

Đôi khi biểu mẫu yêu cầu số điện thoại cho mọi đơn vì “có thể cần gọi”, hoặc yêu cầu ngày sinh để “sau này phân nhóm khách hàng”. Nếu không chứng minh được tính cần thiết cho use case được mô tả, hãy xem khả năng dùng kênh khác, chỉ hỏi khi phát sinh tình huống, hoặc không thu trường đó.

Ngược lại, **không được bỏ trường bắt buộc cho an toàn/vận hành** nếu làm nhiệm vụ không thể thực hiện đúng. Minimization là **đúng và đủ**, không phải cắt dữ liệu bất chấp tác động tới người dùng.

## 8. Mô hình dữ liệu mapping có thể quản trị

Ma trận trong bảng rất hữu ích để thảo luận, nhưng khi triển khai cần metadata có ID và phiên bản để liên kết với code, chính sách và kiểm thử.

### 8.1. Cấu trúc đề xuất

~~~yaml
# Ví dụ quản trị. Các tên field và giá trị giả định, không phải policy chạy tự động.
mapping_id: delivery-checkout-purpose-fields
mapping_version: 2
business_owner: order_operations
purpose_id: order.physical_delivery
purpose_description: deliver_physical_order_to_selected_destination
processing_conditions_ref: reviewed_delivery_processing_conditions
asset_scope:
  - checkout_delivery_request
  - order_delivery_record
  - assigned_carrier_payload
context_conditions:
  - order_contains_physical_goods
  - delivery_method_is_home_delivery
fields:
  - field_id: order_ref
    decision: required
    source: generated_by_order_service
    rationale: associate_delivery_with_exact_order
    recipients:
      - order_service
      - assigned_carrier
  - field_id: delivery_address
    decision: conditional
    condition: delivery_method_is_home_delivery
    granularity: address_sufficient_for_selected_delivery_method
    source: provided_for_current_order_or_approved_existing_address
    rationale: identify_requested_delivery_location
    alternatives_considered:
      - pickup_point_identifier
      - province_only_insufficient_for_home_delivery
    recipients:
      - authorized_order_fulfillment
      - assigned_carrier
  - field_id: delivery_phone
    decision: conditional
    condition: carrier_contact_method_requires_phone
    source: user_provided_when_needed
    rationale: permitted_contact_for_delivery_coordination
    alternatives_considered:
      - in_app_contact_if_supported
    recipients:
      - assigned_carrier_when_approved
  - field_id: birth_date
    decision: not_collected
    rationale: not_needed_for_ordinary_delivery_use_case
  - field_id: free_text_note
    decision: optional
    condition: user_requests_special_delivery_instruction
    constraints:
      - limited_size
      - display_data_entry_guidance
      - no_use_for_analytics_without_separate_review
controls:
  enforce_field_allowlist_at_api: true
  check_conditional_requirements_server_side: true
  scope_carrier_rows_to_assigned_orders: true
  do_not_log_raw_delivery_fields: true
classification_policy_ref: approved_shipping_data_classification
retention_policy_ref: approved_order_delivery_schedule
review_triggers:
  - new_required_field
  - new_carrier
  - new_delivery_method
  - new_analytics_purpose
  - data_schema_change
evidence:
  - field_necessity_review
  - request_schema_tests
  - carrier_payload_projection_test
  - retention_and_log_tests
~~~

Trên đây là **policy-as-data minh họa**. Giá trị như “carrier_contact_method_requires_phone” cần được định nghĩa, xác thực trong nghiệp vụ thật, không phải quy tắc chung rằng mọi hãng vận chuyển đều yêu cầu số điện thoại.

### 8.2. Metadata của một mapping row

Mỗi cặp **purpose_id + field_id** nên trả lời:

- Tài sản/luồng nào thu hoặc tạo trường? Có phiên bản schema không?
- Bắt buộc, có điều kiện, tùy chọn hay không thu? Điều kiện nào?
- Mức chi tiết và nguồn nào là tối thiểu?
- Phương án thay thế nào đã được cân nhắc, vì sao không đủ?
- Loại dữ liệu và nhãn bảo vệ nào áp dụng cho tài sản/đầu ra?
- Ai có quyền, ai được nhận và theo mục đích nào?
- Retention của trường và các bản sao được giải quyết thế nào?
- Ai phê duyệt, khi nào, cần review lại lúc nào?

**Không thêm một trường chỉ để điền cho đủ metadata**. Bản thân inventory và mapping cũng cần tối thiểu hóa: thường dùng mã tài sản, mã chủ sở hữu, lý do và tham chiếu quyết định, không cần sao chép giá trị cá nhân thực vào ma trận.

## 9. Từ mapping đến giao diện thu thập

Ở UI, quyết định “required” phải có **lý do dễ hiểu** và điều kiện đúng với flow người dùng.

### 9.1. Form giao hàng

- Khi chọn **giao tại nhà**, có thể hiện phần thông tin điểm giao đủ để hoàn tất dịch vụ.
- Khi chọn **nhận tại điểm lấy hàng**, các trường địa chỉ nhà không cần hiển thị nếu quy trình không yêu cầu.
- Trường **ghi chú** chỉ xuất hiện khi có ích và không được buộc nhập một chuỗi vô nghĩa để qua validation.
- Nếu dùng thông tin đã lưu của người dùng, cần xác định quyền, trạng thái hiệu lực và mục đích sử dụng; không âm thầm tái sử dụng cho mục đích khác.
- Các kênh nhận thông báo và tiếp thị tùy chọn phải được **phân biệt rõ**, không gộp vào cùng điều kiện bắt buộc để đặt đơn.

Một yêu cầu thu thập có điều kiện không nên làm người dùng nhập dữ liệu rồi mới thông báo “chúng tôi không dùng trường này”. Tốt hơn là **không hỏi ngay từ đầu** nếu đã biết mục đích chưa cần.

### 9.2. Free-text là nguồn overcollection khó kiểm soát

Ghi chú tự do có thể vô tình chứa số điện thoại khác, mật khẩu, dữ liệu sức khỏe hoặc thông tin về bên thứ ba. Nếu use case chỉ cần phân loại tình huống, dùng **danh mục mã trạng thái** có thể giảm dữ liệu và cải thiện tính nhất quán.

Nếu vẫn cần free-text, nên có giới hạn độ dài, hướng dẫn không nhập thông tin ngoài nhu cầu, quyền truy cập và retention phù hợp. Không tin rằng một banner “không nhập dữ liệu nhạy cảm” có thể thay mọi biện pháp bảo vệ.

## 10. API validation theo purpose và field allowlist

**Chỉ ẩn input ở giao diện không ngăn thu thập thừa.** Client có thể gửi field bị ẩn, phiên bản ứng dụng cũ hoặc payload tự tạo. Backend phải kiểm tra trường hợp lệ theo use case và điều kiện trước khi lưu, chuyển hoặc ghi log.

### 10.1. Ví dụ request tối thiểu

~~~json
{
  "order_ref": "ORD-EXAMPLE-42",
  "delivery_method": "HOME_DELIVERY",
  "delivery_address": {
    "province_code": "PROV-A",
    "delivery_detail": "Dia diem giao gia lap"
  }
}
~~~

Đây là dữ liệu giả. Không có email marketing, ngày sinh hoặc lịch sử hành vi vì chúng không phục vụ mục đích giao hàng trong use case đã xác định.

### 10.2. Ví dụ request cần bị kiểm tra vì chứa trường thừa

~~~json
{
  "order_ref": "ORD-EXAMPLE-42",
  "delivery_method": "HOME_DELIVERY",
  "delivery_address": {
    "province_code": "PROV-A",
    "delivery_detail": "Dia diem giao gia lap"
  },
  "birth_date": "1990-01-01",
  "marketing_profile": "frequent_buyer"
}
~~~

Nếu endpoint chỉ phục vụ **đăng ký thông tin giao hàng**, hai trường cuối không nằm trong allowlist của purpose đó. Một thiết kế có thể **từ chối request với mã lỗi rõ ràng** thay vì âm thầm lưu. Nếu chọn cơ chế bỏ qua trường lạ vì tương thích, phải bảo đảm **không lưu/chuyển/log** chúng và phải kiểm thử hành vi thực tế; không báo request “đã kiểm soát” khi full body đã lọt vào trace.

### 10.3. Pseudocode đánh giá điều kiện trước khi lưu

~~~text
function acceptDeliveryRequest(request, actor, policyVersion):
    purpose = purposeRegistry.get("order.physical_delivery", policyVersion)
    if purpose is missing or not purpose.isApproved:
        return REJECT("purpose_not_approved")

    if not authorization.allows(actor, "update_delivery", request.orderRef):
        return REJECT("not_authorized")

    allowedFields = purpose.fieldMapping.allowedFor(
        request.deliveryMethod
    )

    if request.hasUnknownOrProhibitedFields(allowedFields):
        return REJECT("fields_not_permitted_for_purpose")

    requiredFields = purpose.fieldMapping.requiredFor(
        request.deliveryMethod
    )
    if not request.hasRequiredFields(requiredFields):
        return REJECT("missing_conditionally_required_field")

    if not processingConditions.permit(actor, request, purpose):
        return REJECT("processing_conditions_not_met")

    cleanPayload = projectToApprovedFields(request, allowedFields)
    saveOnlyApprovedPayload(cleanPayload)
    auditMetadataOnly(actor, purpose.id, request.orderRef, "ACCEPTED")
    return ACCEPTED
~~~

Pseudocode **không phải code triển khai hoàn chỉnh**. Hệ thống thật cần kiểm tra tính hợp lệ của đơn, phiên bản, race condition, điều kiện nghiệp vụ và dữ liệu hiện có. “projectToApprovedFields” không tự xóa các bản sao đã tồn tại trong logs hoặc reverse proxy trước khi request vào service; các điểm nhận dữ liệu cần được thiết kế đồng bộ.

### 10.4. Contract và schema

Ở tầng API, có thể thể hiện chính sách bằng:

- DTO riêng cho từng use case, không tái sử dụng entity database chứa mọi thuộc tính.
- Validation có điều kiện cho các phương thức xử lý khác nhau.
- Danh sách field được chấp nhận/không chấp nhận và giới hạn kích thước/độ dài.
- Kiểm thử schema contract để phát hiện việc thêm trường mà chưa update mapping.
- Kiểm soát authorization theo đối tượng, không chỉ theo vai trò chung.

Với API có version, cần tránh việc **client cũ tiếp tục gửi những trường đã bị loại**. Thay đổi contract có thể yêu cầu lộ trình chuyển đổi, giám sát và thông báo tới bên tích hợp thay vì âm thầm khiến hệ thống lỗi hàng loạt.

## 11. Một trường dùng cho nhiều purpose: không gộp điều kiện

Đôi khi cùng một email được dùng để **gửi xác nhận đơn** và **gửi ưu đãi tùy chọn**. Purpose-to-field mapping phải giữ hai quan hệ riêng, dù dữ liệu kỹ thuật nằm chung một bảng.

### Ví dụ hai mục đích tách biệt

~~~text
Purpose A: send_order_confirmation
  field: contact_email
  condition: user_selected_email_channel
  recipient: approved_transactional_messaging_provider
  content: order_confirmation_only

Purpose B: send_optional_promotions
  field: marketing_email
  condition: applicable_marketing_processing_conditions_are_met
  recipient: approved_marketing_delivery_provider
  content: approved_promotional_messages
~~~

Mục đích B **không tự phát sinh** chỉ vì mục đích A đã có địa chỉ email. Hệ thống cần kiểm tra điều kiện phù hợp với hoạt động tiếp thị và sự lựa chọn/ưu tiên của người dùng khi áp dụng. Không mặc định mọi hoạt động dùng dữ liệu đều cần consent, cũng không mặc định consent có thể thay cho việc đánh giá mọi điều kiện khác.

### Thu hồi lựa chọn và quyền sử dụng dữ liệu

Nếu một người rút lại lựa chọn nhận tiếp thị trong trường hợp sự đồng ý là điều kiện áp dụng, hệ thống phải xử lý **ngừng dùng dữ liệu cho mục đích đó** theo quy định và thiết kế phù hợp. Điều này **không tự động có nghĩa** xóa mọi dữ liệu liên hệ đang cần hợp lệ cho giao dịch còn hoạt động. Ngược lại, không được lấy nhu cầu giữ dữ liệu giao dịch làm lý do tiếp tục gửi tiếp thị trái điều kiện.

Vì vậy, mapping nên liên kết trường với **purpose và trạng thái hiệu lực**, không chỉ một boolean global như “is_customer_data”.

## 12. Data map: từ điểm thu thập tới người nhận

Purpose-to-field mapping cần được chuyển thành **đường đi thực tế của trường** để tránh tình trạng đã giảm input form nhưng những thành phần khác vẫn nhận dữ liệu thừa.

~~~mermaid
flowchart TD
    A["Mục đích được xác định + owner"] --> B["Purpose-to-field mapping được duyệt"]
    B --> C["Form / API thu đúng trường"]
    C --> D["Backend validate purpose và quyền"]
    D --> E[("Kho dữ liệu nghiệp vụ")]
    E --> F["Project đúng trường và hàng"]
    F --> G["Đối tác thực hiện đơn được phân công"]
    E --> H["Tính chỉ số tổng hợp"]
    H --> I[("Kho báo cáo tối thiểu")]
    D -. "Chỉ metadata cần chẩn đoán" .-> L[("Log / audit")]
    E -. "Lưu có kiểm soát" .-> K[("Backup")]
    E --> R["Retention / deletion theo mục đích"]
    B --> Q["Review khi thay schema/mục đích/bên nhận"]
    Q --> A
~~~

### Các điểm cần soát trong data map

1. **Form/SDK:** trường nào được thu trực tiếp, trường nào sinh từ thiết bị hoặc hệ điều hành? Có SDK thu thập nhiều hơn mục đích đang khai báo không?
2. **Edge/proxy:** request/query string/header có bị ghi đầy đủ vào access log trước khi vào backend không?
3. **API:** endpoint có nhận field ngoài allowlist hoặc gửi raw entity cho các service khác không?
4. **Database:** có cột dư được thêm “để dự phòng” hoặc dữ liệu từ use case khác bị trộn vào cùng bản ghi không?
5. **Queue/event:** có publish cả object khách hàng khi consumer chỉ cần order_ref và trạng thái không?
6. **Analytics:** có sao chép bảng nguồn chứa định danh trong khi chỉ cần con số tổng hợp không?
7. **Search/cache:** có index ghi chú nhạy cảm không cần cho mục đích tìm kiếm không?
8. **Third parties:** có thêm trường do SDK/đối tác mặc định thu nhưng owner chưa đánh giá không?
9. **Log/tracing:** có sao chép raw payload, body lỗi hoặc giá trị token/địa chỉ không?
10. **Backup/test/export:** dữ liệu dẫn xuất có lịch giữ, quyền và chính sách xóa riêng không?

**Đừng giả định chỉ cần sửa giao diện là hoàn tất minimization.** Những đường nhập dữ liệu khác như import CSV, batch job, API đối tác, webhook hoặc thao tác quản trị vẫn có thể đưa trường thừa vào hệ thống.

## 13. Ví dụ projection dữ liệu tới đối tác và analytics

### 13.1. Gửi dữ liệu đúng đơn được phân công

Khi đối tác giao vận cần dữ liệu để thực hiện các đơn được phân công, hệ thống nên tạo một **DTO xuất riêng** thay vì gửi toàn bộ hồ sơ khách hàng. Ví dụ:

~~~json
{
  "shipment_ref": "SHIP-EXAMPLE-087",
  "delivery_location": {
    "province_code": "PROV-A",
    "destination_detail": "Dia chi gia lap"
  },
  "delivery_window": "2026-12-02",
  "recipient_contact": {
    "contact_method": "IN_APP"
  }
}
~~~

Trong use case giả định này, kênh liên hệ qua ứng dụng là khả thi; nơi khác có thể cần trường khác đã được chứng minh. **Không có một payload giao vận tối thiểu bất biến**. Điều quan trọng là các trường được lập mapping, đối tác có quyền nhận đúng đơn, và không bị lẫn lịch sử mua hoặc thông tin hỗ trợ riêng tư.

### 13.2. Báo cáo theo tỉnh và tháng

Giả sử mỗi dòng của bảng **delivery_summary_source** đã đại diện cho **một lượt giao cần tính**, chứa mã tỉnh, tháng giao và kết quả đúng hạn. Có thể tính:

~~~sql
-- SQL minh họa; tên bảng và cột là giả định.
-- Cần xác minh mỗi dòng tương ứng đúng đơn vị đếm nghiệp vụ.
SELECT
    province_code,
    delivery_month,
    COUNT(*) AS total_deliveries,
    SUM(CASE WHEN delivered_on_time = 1 THEN 1 ELSE 0 END)
        AS on_time_deliveries
FROM delivery_summary_source
WHERE delivery_month >= :from_month
  AND delivery_month < :to_month_exclusive
GROUP BY province_code, delivery_month;
~~~

Không cần JOIN sang bảng tên, số điện thoại hay địa chỉ chi tiết nếu dữ liệu giao đã có province_code và trạng thái cần thiết. Nếu một đơn có nhiều sự kiện giao, phải **khử trùng lặp/chọn đơn vị đếm đúng** trước khi tính để tránh sai số.

**Báo cáo tổng hợp không tự động ẩn danh.** Nhóm chỉ có một vài trường hợp, khả năng lọc lặp hoặc kết hợp thông tin bên ngoài có thể làm lộ thông tin về cá nhân. Nhãn và quyền của đầu ra phải được đánh giá riêng trước khi công bố.

## 14. Liên hệ với phân loại dữ liệu và aggregate impact

Purpose-to-field mapping trả lời **“cần dữ liệu nào cho mục đích này?”**, còn classification trả lời **“dữ liệu cần được bảo vệ thế nào?”**. Hai công việc bổ trợ nhau:

| Tình huống | Minimization | Classification/control |
| --- | --- | --- |
| Số điện thoại được thu cho liên hệ giao hàng khi thật sự cần. | Giới hạn điều kiện, đơn hàng, đối tác và thời gian dùng. | Bảo vệ khỏi truy cập/chia sẻ không đúng quyền. |
| Token kỹ thuật bị thêm nhầm vào ghi chú. | Không thu vào trường ghi chú; xử lý secret ở kho chuyên dụng khi cần. | Đánh giá tác động, hạn chế truy cập, thu hồi/luân chuyển khi cần. |
| Báo cáo chỉ cần số liệu theo tỉnh/tháng. | Loại định danh và chi tiết không cần trước khi chuyển. | Đánh giá nhóm nhỏ và điều kiện công bố đầu ra. |
| Tập dữ liệu kết hợp nhiều nguồn. | Chỉ JOIN trường cần, hạn chế tập bản ghi. | Đánh giá khả năng nhận diện lại và tác động tích lũy. |
| Log hỗ trợ debug API. | Chỉ ghi mã lỗi, mã tương quan và metadata cần thiết. | Phân quyền đọc log, retention và bảo vệ giá trị liên kết được. |

**Nhãn cao không hợp thức hóa overcollection.** Một kho Restricted vẫn không nên chứa dữ liệu không phục vụ mục đích hợp lệ. Ngược lại, dataset chỉ có ít trường vẫn có thể nhạy cảm nếu mỗi trường cho phép nhận diện người hoặc kích hoạt quyền truy cập quan trọng.

### Phân loại ở cấp dẫn xuất

Nếu đầu ra có ít trường hơn, nhãn có thể khác nguồn sau khi được đánh giá. Nhưng không hạ nhãn máy móc vì “không có tên”. Mã tham chiếu có thể được JOIN lại; mốc thời gian, địa điểm và nhóm nhỏ có thể làm tăng khả năng suy luận. Quyết định cần xét **mức chi tiết, tập bản ghi, bên nhận và nguồn bổ trợ**.

## 15. Retention và xóa theo mục đích

Một trường có thể cần trong giai đoạn A nhưng hết nhu cầu ở giai đoạn B. Purpose-to-field mapping vì vậy nên liên kết tới **lịch sử dụng và lịch xử lý dữ liệu**, thay vì chỉ mô tả lúc nhập liệu.

### 15.1. Không đặt một thời hạn chung cho mọi trường

| Dữ liệu/use case | Câu hỏi về thời gian | Điểm xử lý |
| --- | --- | --- |
| Địa chỉ giao hàng. | Cần bao lâu cho hoàn tất giao, hỗ trợ và nghĩa vụ liên quan? | Hạn chế quyền sau khi đơn đóng; xử lý theo lịch được duyệt. |
| Bản xuất của đối tác. | Bên nhận cần giữ tới khi nào, có quyền dùng tiếp không? | Quy định mục đích, giới hạn thời gian và trách nhiệm xử lý bản sao. |
| Email dùng cho ưu đãi tùy chọn. | Khi nào điều kiện sử dụng mục đích này không còn? | Dừng xử lý cho mục đích đó theo trạng thái hiệu lực và quy định áp dụng. |
| Báo cáo tổng hợp. | Có thể giữ số liệu tổng hợp bao lâu và có suy ra cá nhân không? | Retention theo giá trị nghiệp vụ và rủi ro đầu ra. |
| Log/audit của yêu cầu. | Cần giữ gì để vận hành và giải trình? | Ghi metadata tối thiểu, lịch và quyền khác dữ liệu đơn hàng. |

Không có một thời hạn số ngày phổ quát. Nghĩa vụ lưu trữ, căn cứ xử lý và quyền của cá nhân phụ thuộc bối cảnh cụ thể; cần được bộ phận có thẩm quyền đánh giá. **Không lấy nhãn Confidential hoặc Restricted làm lý do giữ vô thời hạn.**

### 15.2. Khi một purpose kết thúc nhưng purpose khác vẫn còn

Giả sử địa chỉ email phục vụ thông báo giao dịch và hoạt động tiếp thị tùy chọn. Khi quyền gửi tiếp thị không còn, cần ngừng xử lý cho tiếp thị theo điều kiện áp dụng. Nếu vẫn có căn cứ và nhu cầu hợp lệ khác để giữ dữ liệu giao dịch, không thể suy rằng mọi bản sao email phải xóa ngay lập tức; phải xác định **mục đích nào còn hiệu lực, dữ liệu nào phục vụ mục đích đó và lịch nào áp dụng**.

Ngược lại, không được dùng lý do “cần giữ cho đơn hàng” để tiếp tục xây hồ sơ tiếp thị từ trường đó.

### 15.3. Bản sao, backup và restore

Khi xóa dữ liệu chính, có thể vẫn tồn tại cache, search index, file export, queue, log và backup. Phải có chính sách xử lý riêng cho các bản sao và thủ tục khi khôi phục. Không khẳng định “đã xóa hoàn toàn” nếu chỉ xóa một row trong database chính mà chưa kiểm chứng các đường lưu khác.

## 16. Review khi thêm field, đổi mục đích hoặc tích hợp dịch vụ

Một phần lớn overcollection xuất hiện **sau phiên bản đầu tiên**: nhóm phát triển thêm cột để debug, phân tích, chống gian lận hoặc tích hợp đối tác mà không cập nhật purpose-to-field mapping.

### Trigger bắt buộc xem lại

- Thêm trường vào form, API request, database, DTO hoặc event.
- Thay trường đang optional thành required.
- Thu dữ liệu với độ chi tiết cao hơn, ví dụ tỉnh → tọa độ/vị trí chính xác.
- Mở rộng từ một đơn được phân công sang toàn bộ tập khách hàng.
- Thêm mục đích thứ cấp hoặc sử dụng lại dữ liệu cho phân tích/tiếp thị.
- Thêm bên nhận, SDK, nhà cung cấp, khu vực xử lý hoặc môi trường test mới.
- Bắt đầu ghi request body, query string hoặc free-text vào log.
- Thay đổi retention hoặc cơ chế xóa/backup.
- Thay đổi nhãn hoặc xuất dữ liệu dẫn xuất có nguy cơ liên kết cao hơn.

### Quy trình change request ngắn gọn

1. Người đề nghị mô tả **mục đích cụ thể** và hành động dự kiến.
2. Owner xác định **field cần, điều kiện bắt buộc, phương án ít dữ liệu hơn** và những nguồn hiện có.
3. Security/privacy/legal xem xét nếu cần đối với loại dữ liệu, cách dùng hoặc nghĩa vụ áp dụng.
4. Cập nhật mapping version, schema/API contract, data map và control.
5. Viết test trước khi bật đường thu mới; đặc biệt kiểm tra trường ngoài allowlist và log.
6. Cập nhật tài liệu thông báo/minh bạch và điều kiện lựa chọn khi phù hợp.
7. Theo dõi dữ liệu đã thu, audit thay đổi, kiểm tra bản sao và đặt lịch review.

### Ví dụ thay đổi có vấn đề

Nhóm sản phẩm đề nghị “thêm ngày sinh vì có thể dùng phân khúc khách hàng sau này” vào màn hình giao hàng và đánh dấu required. Với mục đích giao hàng vật lý thông thường, **lý do “có thể dùng sau” chưa chứng minh sự cần thiết**. Đề nghị phải được tách thành mục đích xử lý riêng, thẩm định tính hợp lệ, dữ liệu tối thiểu và điều kiện tham gia trước khi thêm trường.

## 17. Vai trò và trách nhiệm trong purpose-to-field mapping

| Vai trò | Quyết định/chức năng | Không nên tự làm |
| --- | --- | --- |
| **Business/data owner** | Xác định mục đích, tính cần của trường, phạm vi người nhận và yêu cầu vòng đời. | Không tự miễn điều kiện bảo vệ/pháp lý vì “nghiệp vụ cần”. |
| **Product/UX** | Thiết kế flow hỏi đúng thời điểm, giải thích rõ required/optional và trường có điều kiện. | Không tự tăng dữ liệu bắt buộc để tăng tỷ lệ hoàn thành mục tiêu phụ. |
| **Engineering/API owner** | Thiết kế allowlist, DTO theo use case, validation, projection, các test kỹ thuật. | Không âm thầm ghi field thừa vào log hoặc dùng entity toàn bảng làm API. |
| **Data architect/steward** | Inventory, data lineage, tiêu chuẩn field ID, mapping version và chất lượng dữ liệu. | Không suy mục đích xử lý chỉ từ tên cột. |
| **Security/privacy/legal** | Đánh giá nhãn, rủi ro, điều kiện xử lý và nghĩa vụ theo thẩm quyền. | Không mặc định mọi mục đích cần consent hay mọi trường đều cấm. |
| **Platform/operations** | Quản lý đường thu, log, queue, backup, retention và thực thi policy. | Không sao chép dữ liệu sản xuất sang test chỉ để tiện vận hành. |
| **Internal audit/governance** | Kiểm tra bằng chứng và mức độ tuân thủ quy trình nội bộ. | Không cần quyền xem toàn bộ giá trị dữ liệu cá nhân để xác minh mapping. |

RACI chi tiết tùy cơ cấu tổ chức. Quan trọng là **có một người chịu trách nhiệm phê duyệt tính cần thiết của mỗi thay đổi**, đồng thời có đội vận hành chịu trách nhiệm làm cho quyết định đó có hiệu lực tại các điểm thu và chia sẻ.

## 18. Kiểm thử: mapping phải được cưỡng chế bằng hành vi thật

Đừng chỉ kiểm tra ma trận tồn tại trong tài liệu. Hãy thử xem phần mềm **có từ chối dữ liệu thừa và không tạo bản sao ngoài mục đích** không.

| Ca kiểm thử | Dữ liệu giả/điều kiện | Kỳ vọng |
| --- | --- | --- |
| **Required đúng mục đích** | Giao hàng tại nhà thiếu địa điểm giao cần thiết. | Backend báo thiếu field hợp lệ; hướng dẫn cách bổ sung. |
| **Conditional** | Người dùng chọn nhận tại điểm lấy hàng, không nhập địa chỉ nhà. | Flow hoạt động nếu không cần địa chỉ nhà theo use case đã duyệt. |
| **Optional thực sự** | Người dùng bỏ qua ghi chú tự do hoặc ưu đãi tùy chọn. | Vẫn hoàn thành chức năng chính khi điều kiện của flow cho phép. |
| **Unknown field** | Client gửi birth_date vào API chỉ nhận thông tin giao. | Bị từ chối hoặc chắc chắn không lưu/chuyển/log theo thiết kế. |
| **Reuse không đúng purpose** | Email giao dịch được đưa vào job quảng bá không có điều kiện xử lý cần thiết. | Job không dùng địa chỉ cho mục đích quảng bá. |
| **Field projection** | Đối tác giao chỉ được phân công một tập đơn. | Payload chứa đúng trường và đơn được phép, không có lịch sử mua. |
| **Row scope** | Dịch vụ đối tác hỏi dữ liệu đơn ngoài phạm vi. | Authorization theo đơn từ chối, không dựa chỉ vào nhãn dataset. |
| **Analytics** | Truy vấn báo cáo giao đúng hạn theo tỉnh/tháng. | Không truyền tên/địa chỉ/điện thoại tới kho đầu ra không cần. |
| **Free-text** | Ghi chú thử có chuỗi đánh dấu giống secret. | Không bị ghi sang log/telemetry ngoài quy tắc đã duyệt. |
| **Validation bypass** | Gọi API trực tiếp thay vì sử dụng form. | Cùng quy tắc allowlist/conditional requirement được áp tại backend. |
| **Event/queue** | Tạo đơn trong bộ dữ liệu giả. | Event chỉ có trường consumer cần; không xuất nguyên customer entity. |
| **Schema change** | Thêm trường mới vào DTO request. | Test contract hoặc cổng review phát hiện thiếu mapping/approval. |
| **Deletion** | Dữ liệu giả hết hạn và không có ngoại lệ lưu. | Job xử lý theo lịch, có dấu vết và quản lý lỗi. |
| **Backup restore** | Phục hồi bản sao giả chứa dữ liệu đã hết hạn. | Quy trình đối soát/xử lý sau khôi phục hoạt động theo chính sách. |
| **Log access** | Nhân viên không thuộc nhóm vận hành thử đọc log chứa metadata. | Bị giới hạn theo quyền; log không trở thành đường lộ dữ liệu. |

### Gherkin minh họa

~~~gherkin
Feature: Purpose-to-field collection minimization

  Scenario: Home delivery collects only approved fields
    Given purpose order.physical_delivery is approved
    And the buyer chooses home delivery
    When the client submits an approved delivery location
    And the client also submits an unrelated birth_date field
    Then the API must not persist birth_date
    And the response explains the invalid field contract
    And diagnostic logs do not contain the submitted birth_date value

  Scenario: Pickup flow does not require home address
    Given purpose order.physical_delivery is approved
    And the buyer chooses pickup at a selected location
    When the client submits pickup location reference without home address
    Then the API validates the request by the pickup field mapping
    And it does not create an unnecessary home address record

  Scenario: Carrier receives only assigned orders
    Given the carrier is approved for a subset of shipping orders
    When the carrier integration requests delivery payloads
    Then the service returns only assigned orders and approved fields
    And no unneeded marketing or purchase history fields are included
~~~

Đây là tiêu chí nghiệm thu **chưa chạy**, không phải tuyên bố hệ thống thật đã đáp ứng. Test cần kiểm tra cả dữ liệu lưu, message và log, không chỉ response của một endpoint.

## 19. Kiểm tra chất lượng mapping và các chỉ số vận hành

Một ma trận có nhiều dấu “R” chưa chắc tốt. Chất lượng được chứng minh bằng **nhu cầu cụ thể, quyền phù hợp, sự hiện diện thực tế của dữ liệu và khả năng giảm dữ liệu thừa**.

| Chỉ số | Mục đích |
| --- | --- |
| **Field coverage** | Tỷ lệ trường đang thu có mapping purpose-field hợp lệ và owner. |
| **Required-field justification** | Tỷ lệ trường bắt buộc có lý do và phương án thay thế đã xét. |
| **Purpose ambiguity** | Số mục đích còn quá rộng để quyết định trường cần. |
| **Unmapped field rate** | Trường mới xuất hiện trong API/event/schema mà chưa được review. |
| **Excess field leakage** | Trường thừa xuất hiện ở event, export, log hoặc kho phân tích. |
| **Optional-field pressure** | Trường ghi optional nhưng UI/flow khiến người dùng buộc nhập. |
| **Data duplication** | Số nơi dữ liệu được sao chép dù không có use case tương ứng. |
| **Retention coverage** | Tỷ lệ trường/tài sản/bản sao có lịch xử lý theo mục đích được duyệt. |
| **Review lag** | Thời gian từ schema change đến khi mapping và control được cập nhật. |
| **Purpose-specific access** | Việc người nhận chỉ thấy dữ liệu đúng mục đích/đơn vị công việc. |

Không nên chỉ tối ưu **giảm số lượng cột**. Một trường duy nhất như secret đặc quyền hoặc ghi chú chi tiết có thể tạo tác động lớn; nhiều trường kỹ thuật không mang dữ liệu nhạy cảm vẫn có thể cần cho tính toàn vẹn. Mục tiêu là **đúng dữ liệu cho đúng mục đích**, không phải số trường thấp nhất bằng mọi giá.

## 20. Những lỗi phổ biến khi thiết kế purpose-to-field mapping

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| “Mục đích: vận hành/analytics”. | Không thể đánh giá trường nào thật sự cần. | Viết mục đích có đầu ra, đối tượng, thao tác và phạm vi cụ thể. |
| Thu tất cả vì “có thể cần sau”. | Tăng bề mặt lộ dữ liệu, chi phí và rủi ro dùng ngoài mục đích. | Không thu khi chưa có use case được thẩm định. |
| Required/optional cố định cho mọi flow. | Bắt người dùng nhập trường không cần. | Định nghĩa điều kiện theo phương thức/hoàn cảnh. |
| Dùng một DTO chung cho mọi mục đích. | API/consumer nhận nhiều trường hơn nhu cầu. | DTO, projection và contract theo use case. |
| Chỉ giảm input form. | API, SDK, queue, log, backup vẫn có dữ liệu thừa. | Soát toàn bộ data map và đường nhập khác. |
| Dùng chung email giao dịch và tiếp thị không kiểm tra mục đích. | Mục đích thứ cấp có thể không được phép. | Tách purpose, điều kiện hiệu lực, người nhận và quyền sử dụng. |
| Field có nhãn Confidential nên thu bao nhiêu cũng được. | Classification không giải quyết overcollection. | Đánh giá necessity độc lập với mức bảo vệ. |
| Không phân biệt dữ liệu suy ra với dữ liệu cần hỏi. | Thu lặp, dễ lệch dữ liệu và tăng thời gian nhập. | Tính từ nguồn đã có khi phù hợp, quản lý lineage. |
| Xem masking UI là đã không thu thập. | Backend/log/export vẫn giữ trường đầy đủ. | Loại dữ liệu ở điểm không cần; kiểm tra payload thật. |
| Chỉ xét cột, không xét hàng/độ chi tiết. | Đối tác hợp lệ nhận toàn bộ khách hàng. | Row-scope, granularity và authorization theo đối tượng. |
| Giữ mọi trường vô thời hạn theo nhãn. | Dữ liệu hết mục đích vẫn tích lũy. | Retention/xóa theo mục đích, nghĩa vụ và bản sao. |
| Không review khi tích hợp thêm SDK. | SDK thu metadata không có trong ma trận cũ. | Inventory từng điểm thu, mapping và đánh giá thay đổi. |
| Dùng lý do “consent có rồi” để thu thêm. | Sự đồng ý có thể không bao phủ mục đích, dữ liệu hoặc bên nhận mới. | Đánh giá điều kiện xử lý riêng theo ngữ cảnh và quy định. |
| Không thử dữ liệu ở log và staging. | Bản sao phi sản xuất trở thành nguồn rò rỉ. | Fixture giả, lọc log, hạn chế quyền, retention của bản sao. |

## 21. Bài tập thực hành: cổng đặt lịch hỗ trợ tại cửa hàng

**Bối cảnh.** Doanh nghiệp có cổng đặt lịch hỗ trợ trực tiếp. Product team đề xuất biểu mẫu bắt buộc có **họ tên, email, số điện thoại, ngày sinh, địa chỉ nhà, ảnh giấy tờ tùy thân, mô tả tự do, loại dịch vụ, thời gian và địa điểm hẹn**. Lý do được ghi là “cá nhân hóa và hỗ trợ vận hành”. Sau khi tạo lịch, hệ thống gửi thông báo, tạo dashboard hiệu suất và chuyển toàn bộ payload vào log để debug.

Nhóm nghiệp vụ thực sự có ba mục đích:

- **P1 – Đặt và quản lý lịch:** tạo một lịch hẹn tại cơ sở, nhận diện lịch và hỗ trợ đến đúng thời gian.
- **P2 – Gửi lời nhắc tùy chọn:** liên hệ qua một kênh người dùng lựa chọn nếu điều kiện xử lý phù hợp.
- **P3 – Báo cáo số lượt hẹn theo cơ sở và tuần:** đo lưu lượng để bố trí nhân lực.

### Yêu cầu bài làm

1. Viết lại ba purpose thành các câu **có thể kiểm tra**, nêu owner, người dùng và đầu ra.
2. Lập ma trận từng trường đề xuất theo **P1/P2/P3**, đánh dấu R/C/O/D/N và giải thích tối thiểu.
3. Với ngày sinh, địa chỉ nhà và ảnh giấy tờ, đánh giá vì sao **không nên mặc định required** cho đặt lịch hỗ trợ thông thường; nêu khi nào một điều kiện nghiệp vụ riêng có thể phải được xem xét thêm.
4. Nếu có thể nhắc lịch qua ứng dụng, đánh giá nhu cầu buộc nhập số điện thoại/email.
5. Thiết kế API request/response tách mục đích, không dùng một entity chứa mọi trường.
6. Với dashboard P3, đề xuất **đầu ra tối thiểu** và rủi ro suy luận khi cơ sở/tuần có rất ít lượt hẹn.
7. Nêu cách xử lý **mô tả tự do** để hạn chế người dùng nhập dữ liệu nhạy cảm không cần thiết.
8. Vẽ data map từ form qua API, DB, notification provider, analytics, log, backup và test; đánh dấu trường nào được phép ở từng đường.
9. Đề xuất retention/xóa theo mục đích cho lịch hẹn, liên hệ nhắc lịch, dashboard, log và dữ liệu thử nghiệm.
10. Tạo tối thiểu **sáu test** về required có điều kiện, field ngoài allowlist, quyền truy cập, projection đối tác, log leakage, schema change và backup restore.

### Gợi ý giải tham khảo

| Trường | P1 – Quản lý lịch | P2 – Nhắc lịch | P3 – Thống kê |
| --- | --- | --- | --- |
| Mã lịch hẹn | D/R – do hệ thống tạo và dùng làm tham chiếu. | C – liên kết thông báo nếu cần. | N ở đầu ra; có thể dùng nội bộ để đếm không trùng. |
| Loại dịch vụ, cơ sở, thời điểm | R/C – tùy flow đặt lịch. | C – thông tin nhắc phù hợp. | D/R – cơ sở và tuần làm chiều tổng hợp. |
| Tên hiển thị | C – nếu cần đối chiếu người hẹn tại quầy. | N hoặc C theo cách cá nhân hóa tối thiểu. | N. |
| Email/số điện thoại | N/C – chỉ khi cần liên hệ theo kênh phù hợp. | C – tùy kênh người dùng chọn và điều kiện xử lý. | N. |
| Ngày sinh, địa chỉ nhà, ảnh giấy tờ | Thông thường N cho luồng đặt lịch đơn giản giả định. | N. | N. |
| Mô tả tự do | O/C – nếu thực sự cần mô tả vấn đề. | N. | N; cân nhắc mã loại yêu cầu thay cho text. |

Hệ thống có thể tạo **appointment_ref** để quản lý thay cho việc thu nhiều định danh cá nhân. Thống kê P3 chỉ cần số lượt theo cơ sở/tuần và định nghĩa đếm nhất quán; nếu nhóm nhỏ hoặc dữ liệu có thể liên kết với lịch công khai, phải đánh giá rủi ro công bố. Provider nhắc lịch chỉ cần dữ liệu phục vụ kênh đó; không cần ảnh giấy tờ hoặc địa chỉ nhà.

Đối với form, cho phép người dùng **không cung cấp trường optional** mà vẫn thực hiện chức năng chính; không ghi toàn bộ payload vào log. Data map cần ghi cả bản sao trong backup, môi trường test và file xuất, cùng cách xử lý hết hạn. Không khẳng định mọi trường đều vô ích trong mọi ngành: nếu một loại dịch vụ cụ thể có yêu cầu xác minh bắt buộc hợp lệ, phải **lập mục đích/điều kiện riêng và review** trước khi mở rộng thu thập.

## 22. Checklist triển khai purpose-to-field mapping

1. **Mục đích đủ cụ thể chưa?** Có đầu ra, hoạt động, đối tượng và người chịu trách nhiệm rõ không?
2. **Mỗi trường có lý do chưa?** Có câu trả lời cho việc bỏ trường sẽ ảnh hưởng gì đến use case không?
3. **Đã xem phương án ít dữ liệu hơn chưa?** Có dùng tổng hợp, mã tham chiếu, trạng thái hoặc dữ liệu đã có?
4. **Tính bắt buộc có điều kiện không?** Có tránh required toàn cục cho các flow khác nhau?
5. **Trường optional có thật sự optional không?** Người dùng từ chối/để trống có hoàn thành mục đích chính không?
6. **Độ chi tiết có hợp lý không?** Cần địa chỉ đầy đủ hay chỉ tỉnh; cần người thật hay số đếm?
7. **Có tách mục đích khi tái sử dụng trường không?** Điều kiện xử lý và quyền nhận có được xem riêng không?
8. **Có mapping version và owner không?** Khi đổi schema, ai xem xét và phê duyệt?
9. **Form và API nhất quán chưa?** Backend có chặn field thừa, kiểm tra điều kiện và quyền theo đối tượng không?
10. **Event và export có projection không?** Consumer/đối tác chỉ nhận trường và bản ghi cần thiết?
11. **Đã xem log, queue, cache, search và SDK chưa?** Có nơi thu hoặc sao chép dữ liệu mà form không hiển thị?
12. **Nhãn phân loại được đánh giá không?** Có xét tác động của từng trường và tập dữ liệu kết hợp?
13. **Có retention/xóa theo mục đích chưa?** Dữ liệu nguồn, dẫn xuất, log, export và backup có lịch, owner và kiểm chứng?
14. **Có test dữ liệu thừa không?** Đã thử field ngoài allowlist, bypass UI và payload vào log?
15. **Có giải pháp cho dữ liệu thử nghiệm không?** Có dùng fixture giả và tránh sao chép dữ liệu sản xuất không?
16. **Có đánh giá thay đổi không?** Purpose mới, bên nhận mới, SDK mới và trường mới có trigger review không?
17. **Có bằng chứng và đo lường không?** Có tỷ lệ trường unmapped, tình trạng review, dữ liệu thừa và hiệu lực control?

**Purpose-to-field mapping biến nguyên tắc tối thiểu hóa thành quyết định ở cấp trường có thể giải thích và kiểm thử.** Khi từng trường được gắn với **mục đích cụ thể, điều kiện cần thiết, nguồn, độ chi tiết, người nhận, quyền và lịch sử dụng**, tổ chức có thể giảm dữ liệu ngay từ điểm thu thập thay vì chỉ tìm cách bảo vệ lượng dữ liệu thừa đã tích lũy. Giá trị của mapping chỉ được chứng minh khi nó được thực thi xuyên suốt **form, API, event, database, đối tác, analytics, log, backup, test, retention và xóa**.
