# Data relevance: đánh giá dữ liệu có phù hợp mục đích xử lý hay không

**Data relevance (mức độ liên quan của dữ liệu)** là mức độ mà **một trường, bản ghi, tài liệu hoặc tập dữ liệu thực sự giúp thực hiện một mục đích hay ra một quyết định được xác định rõ**, trong **đúng ngữ cảnh, đúng phạm vi và thời điểm sử dụng**. Dữ liệu có thể tồn tại, có định dạng hợp lệ, thậm chí chính xác tuyệt đối nhưng **không liên quan** đến tác vụ đang thực hiện. Ngược lại, một trường rất liên quan có thể không đủ chính xác hoặc không đủ mới để sử dụng an toàn.

Bài thuộc chương **Accuracy và chất lượng** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng tới **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu**, từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử**. Trong bối cảnh đó, đánh giá relevance giúp trả lời câu hỏi căn bản: **vì sao hệ thống cần trường dữ liệu này cho hoạt động cụ thể, và khi nào nó không còn cần được xử lý hoặc đưa tới người nhận?**

> **Giới hạn quan trọng:** Relevance là **tiêu chí về sự phù hợp với mục đích**; nó **không phải căn cứ pháp lý**, quyền truy cập, giấy phép chia sẻ, hay bằng chứng rằng dữ liệu đã chính xác. Một thông tin hữu ích cho nghiệp vụ vẫn có thể không được phép thu thập, sử dụng, lưu hoặc công bố nếu các điều kiện độc lập chưa đáp ứng.

**Mục tiêu học tập:** Sau bài này, người học có thể giải thích relevance so với accuracy, completeness, validity, timeliness và representativeness; lập ma trận field–purpose–consumer; xây tiêu chí chọn dữ liệu theo thời điểm/ngữ cảnh; áp dụng projection, filtering và quality gate; thiết kế metric kiểm tra mức độ liên quan; và đưa relevance vào data inventory, data map, minimization, retention, export và quy trình review.

## 1. Dữ liệu “có liên quan” luôn phải trả lời: liên quan tới điều gì?

Không có nhãn `RELEVANT` đúng cho mọi tác vụ. Một dữ liệu chỉ được gọi là có liên quan khi biết **mục đích và tình huống dùng**.

Giả sử hệ thống lưu một đơn hàng với `order_id`, trạng thái, địa chỉ, số điện thoại giao hàng, số tiền, ghi chú và mã thanh toán tham chiếu.

- Khi **tạo vận đơn**, địa chỉ giao và phương thức liên hệ có thể liên quan.
- Khi **đối soát thanh toán**, số tiền, tiền tệ, trạng thái và tham chiếu giao dịch có thể liên quan; địa chỉ thường không cần.
- Khi **thống kê doanh thu theo ngày**, chỉ số tổng hợp theo ngày có thể đủ; danh sách số điện thoại khách hàng không liên quan.
- Khi **hỗ trợ giao hàng thất lạc**, một số chi tiết giao nhận có thể liên quan **nếu** nhân viên được phân công đúng ticket.
- Khi **debug một lỗi serialization**, dữ liệu giả có cùng schema và cấu trúc lỗi thường liên quan hơn một dump production đầy đủ.

Cùng một `delivery_phone` có thể là **relevant đối với vận chuyển**, **irrelevant đối với báo cáo doanh thu** và **không được phép xem đối với một nhân viên không có nhiệm vụ**. Không được bỏ vế cuối chỉ vì đã xác định vế đầu.

### Công thức tư duy

```text
Relevance = mức phù hợp của dữ liệu
            đối với (mục đích + câu hỏi/tác vụ + ngữ cảnh
                      + thời điểm + mức chi tiết cần thiết)

Permitted processing = Relevance
                       AND điều kiện xử lý/chia sẻ hợp lệ
                       AND authorization và scope
                       AND các ràng buộc bảo mật/vòng đời khác
```

Biểu thức là **mô hình tư duy**, không phải quy tắc pháp lý hay mã policy chạy được. Relevance là một điều kiện **cần được xét**, nhưng **không đủ** để cấp phép xử lý.

## 2. Phân biệt relevance với các chiều chất lượng dữ liệu khác

Các chiều chất lượng thường có quan hệ nhưng không đồng nghĩa.

| Chiều đánh giá | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Relevance** | Dữ liệu có phục vụ mục đích/quyết định này không? | Địa chỉ giao hàng không cần cho báo cáo doanh thu tổng. |
| **Accuracy** | Dữ liệu có phản ánh đúng thực tế theo định nghĩa không? | Số tiền trên chứng từ có đúng giá trị giao dịch? |
| **Validity** | Giá trị có tuân thủ schema, quy tắc và miền hợp lệ không? | `currency=VND` thuộc tập mã được hỗ trợ. |
| **Completeness** | Có đủ dữ liệu bắt buộc cho tác vụ không? | Vận đơn thiếu địa chỉ nhận không thể gửi đúng. |
| **Timeliness/Freshness** | Dữ liệu có còn đủ mới tại thời điểm dùng không? | Trạng thái giao hàng 12 giờ trước có thể không đủ cho hỗ trợ ngay. |
| **Consistency** | Các bản/nguồn có thống nhất theo quy tắc nghiệp vụ không? | Ledger và trạng thái thanh toán có thể lệch vì event đang xử lý. |
| **Uniqueness** | Có trùng record không mong muốn không? | Một giao dịch bị ghi hai lần gây đếm sai. |
| **Representativeness** | Mẫu/tập dữ liệu phản ánh đúng nhóm mục tiêu và biến thiên quan trọng không? | Chỉ kiểm thử các đơn thành công sẽ bỏ sót hoàn tiền thất bại. |
| **Lineage/Provenance** | Dữ liệu từ đâu, biến đổi thế nào và thuộc version nào? | Báo cáo lấy từ bảng source đã được tổng hợp theo kỳ. |

**Ví dụ A:** Số điện thoại khách được nhập và xác minh chính xác. Với mục đích **phân tích tỷ lệ đơn giao chậm theo tỉnh**, số điện thoại vẫn **không liên quan**; không được gửi nó vào dataset chỉ vì “chất lượng rất tốt”.

**Ví dụ B:** Địa chỉ giao hàng đúng trường và liên quan tới phát vận đơn, nhưng **đã cũ** vì khách vừa đổi địa chỉ. Nó có relevance cao nhưng **freshness/accuracy chưa đạt**.

**Ví dụ C:** Một dataset chỉ chứa đơn hàng của một khu vực có thể rất đúng về từng record, nhưng không đại diện cho tổng thị trường. Dùng nó để quyết định toàn quốc có thể sai vì **scope/representativeness**.

### Relevance không có nghĩa càng nhiều trường càng tốt

Một tập dữ liệu có thể **đủ hoàn chỉnh cho mục đích** dù thiếu nhiều trường có trong schema nguồn. Nếu dashboard chỉ tính `COUNT(order_id)` theo ngày, việc thêm `customer_name` và `delivery_address` không làm đầu ra phù hợp hơn; nó chỉ tăng bề mặt dữ liệu cần bảo vệ.

## 3. Sáu chiều ngữ cảnh để xác định relevance

Một tiêu chí relevance hữu ích nên xét ít nhất sáu chiều.

| Chiều | Câu hỏi | Dấu hiệu không phù hợp |
| --- | --- | --- |
| **Purpose** | Dữ liệu giúp thực hiện quyết định/hành động nào? | Trường không có consumer hoặc yêu cầu nghiệp vụ cụ thể. |
| **Subject/object scope** | Đúng người, đơn, tenant, hồ sơ và tập đối tượng cần xử lý không? | Lấy thêm record khách khác hoặc tenant khác. |
| **Time** | Giá trị tại thời điểm nào phù hợp? | Dùng trạng thái cũ cho quyết định vận hành hiện tại. |
| **Granularity** | Cần từng record/field hay số liệu tổng hợp? | Copy raw PII trong khi chỉ cần số lượng. |
| **Context/semantics** | Trường có nghĩa đúng trong tình huống này không? | Dùng địa chỉ thanh toán làm địa chỉ giao hàng. |
| **Evidence and lineage** | Có biết nguồn, version và biến đổi đủ để tin đầu ra? | Dữ liệu không rõ nguồn/không biết có được cập nhật không. |

Ví dụ, một địa chỉ có thể:

- Có **độ chính xác cao** khi ghi trong hồ sơ khách.
- Có **đúng định dạng**.
- Có **liên quan tới liên hệ hóa đơn**.
- Nhưng **không liên quan** tới vận đơn hiện tại nếu đơn đang giao đến điểm nhận khác.

Vì vậy không dùng cùng một trường `customer.address` cho mọi mục đích; phải định nghĩa rõ `billing_address`, `shipping_address`, nguồn và thời điểm áp dụng.

## 4. Relevance ở cấp field, record, dataset và luồng xử lý

Đánh giá relevance ở nhiều cấp độ cho kết luận khác nhau.

### Cấp trường (field relevance)

Trong API `GET /orders/{id}/summary`, người gọi có thể chỉ cần `order_id`, `status`, `estimated_delivery_window`. Các trường `delivery_phone`, `payment_ref`, `support_note` không nên nằm trong response khi không có nhu cầu.

### Cấp record (record relevance)

Một job đối soát theo tháng chỉ cần các giao dịch **thuộc kỳ, tenant và trạng thái nghiệp vụ phù hợp**. Lấy toàn bộ lịch sử giao dịch chỉ vì query đơn giản là sai phạm vi.

### Cấp dataset (dataset relevance)

Một dataset phục vụ dự đoán tỷ lệ giao trễ phải có dữ liệu phù hợp về thời gian, địa bàn, phương thức vận chuyển và trạng thái. Một tập chỉ chứa các đơn đã giao thành công có thể **thiếu các trường hợp cần nghiên cứu**.

### Cấp luồng (flow relevance)

Dữ liệu cần tại một bước không nhất thiết cần đi qua **mọi bước downstream**. Shipping adapter có thể cần số điện thoại; topic analytics thường không cần. Relevance phải được đánh giá **ở mỗi ranh giới** chứ không kế thừa mù quáng từ nguồn.

| Cấp | Đơn vị xét | Quyết định minimization |
| --- | --- | --- |
| Field | Cột, thuộc tính, trường JSON, segment tài liệu. | Omit, project, mask hoặc chỉ cấp action riêng. |
| Record | Hàng, object, hồ sơ, event. | Lọc theo scope, tenant, trạng thái, khoảng thời gian. |
| Dataset | Bảng, file, tập báo cáo, feature set. | Tạo subset/aggregate; đánh giá bias và khả năng tái nhận diện. |
| Flow | Producer → consumer → storage/export. | Không chuyển raw field nếu consumer không cần. |
| Time/lifecycle | Phiên bản và khoảng sử dụng. | Không giữ/đưa tiếp dữ liệu ngoài mục đích khi đã hết nhu cầu. |

## 5. Định nghĩa mục đích đủ cụ thể để quyết định cần dữ liệu nào

Một purpose như `BUSINESS`, `ANALYTICS` hay `SUPPORT` quá rộng để xác định relevance.

Thay vào đó, định nghĩa:

- **Outcome:** quyết định/hành động cần tạo ra là gì?
- **Actor/consumer:** ai hoặc service nào sử dụng?
- **Object scope:** những đơn/hồ sơ/tenant nào?
- **Inputs:** trường thực sự cần để thực hiện logic?
- **Output:** kết quả cần trả cho ai, ở độ chi tiết nào?
- **Time window:** khoảng thời gian nào có ý nghĩa?
- **Dependencies:** có thể thay thế bằng aggregate, trạng thái, tham chiếu hay dữ liệu giả không?
- **Constraints:** điều kiện xử lý/chia sẻ, thời hạn, quyền và loại dữ liệu.

### So sánh hai mô tả

**Mô tả mơ hồ:** “Đội vận hành cần dữ liệu khách để cải thiện dịch vụ”.

**Mô tả kiểm tra được:** “Trong 30 ngày gần đây, đo tỷ lệ đơn giao trễ theo hãng vận chuyển và tỉnh để ưu tiên xử lý SLA; đầu ra là tỷ lệ tổng hợp theo nhóm, không chứa danh tính khách”.

Mô tả thứ hai cho phép loại ngay nhiều trường: họ tên, điện thoại, địa chỉ chi tiết, tham chiếu thanh toán và nội dung ticket. Dù vậy, người thiết kế vẫn phải xét **nhóm quá nhỏ, khả năng liên kết và điều kiện xử lý đầu vào**.

## 6. Ma trận relevance theo mục đích trong hệ thống bán hàng

Bảng minh họa cách xác định tập trường **theo tác vụ**; không phải danh sách quyền mặc định cho mọi người cùng vai trò.

| Trường | Giao vận đang thực hiện | Đối soát thanh toán | Support xem trạng thái | Báo cáo doanh thu |
| --- | --- | --- | --- | --- |
| `order_id` | Cần tham chiếu phù hợp | Cần liên kết khi được duyệt | Cần nhận diện đúng đơn | Có thể bỏ trong aggregate |
| `order_status` | Có thể cần | Chỉ khi liên quan đối soát | Cần | Có thể cần để lọc |
| `delivery_address` | Cần theo phương thức giao | Không cần | Thường không; có thể cần case riêng | Không cần |
| `delivery_phone` | Có thể cần liên hệ | Không cần | Thường không; có thể chỉ hint | Không cần |
| `payment_ref` | Không cần | Có thể cần | Không cần | Không cần ở output tổng |
| `amount_minor` | Thường không cần để giao | Cần | Không mặc định | Cần để tổng hợp |
| `currency` | Theo nhu cầu vận chuyển | Cần | Không mặc định | Cần nhóm/chuẩn hóa |
| `support_notes` | Không mặc định | Không cần | Chỉ đúng ticket cần xử lý | Không cần |
| `event_time` | Cần cho ETA/trạng thái | Cần xác định kỳ | Cần cho trạng thái mới nhất | Cần nhóm theo kỳ |

**Đọc bảng đúng cách:** “Cần” nghĩa là **liên quan về mặt chức năng** trong tình huống ví dụ, **không tự cấp quyền**. Một đối tác giao hàng chỉ được nhận trường cần trong hợp đồng và đơn được phân công. Một nhân viên support cũng phải được kiểm tra tenant, assignment và purpose.

### Quyết định thay thế

Nếu support chỉ cần xác minh người liên hệ cuối số `4821`, một `contact_hint` đã che có thể đủ. Nếu không cần liên hệ, **omit toàn bộ trường** tốt hơn tạo hint. Nếu hãng vận chuyển thực sự cần số đầy đủ cho một đơn, đó là **một recipient/action riêng đã được đánh giá**.

## 7. Relevance và data minimization: giảm dữ liệu ở ba thời điểm

Đánh giá mức độ liên quan có ích ở **thu thập, xử lý/chia sẻ và lưu giữ**.

| Thời điểm | Câu hỏi relevance | Kết quả thiết kế |
| --- | --- | --- |
| **Collection** | Trường có cần cho mục đích khai báo và workflow không? | Không thu hỏi ngày sinh nếu chỉ cần gửi mã đơn cho khách và không có nhu cầu khác được duyệt. |
| **Processing** | Có cần đọc, join, tính hoặc truyền trường này tại bước đang làm không? | Dùng projection, aggregate, schema event theo consumer. |
| **Access/sharing** | Người nhận có cần giá trị hay chỉ kết quả/hint? | Omit, server-side mask, chỉ bản xuất tối thiểu. |
| **Storage** | Dữ liệu còn cần cho mục đích/nghĩa vụ đã xác định không? | Đánh giá TTL/retention theo loại hồ sơ, trạng thái và quyền. |
| **Deletion** | Bản nào hết nhu cầu, và bản nào còn căn cứ giữ hợp lệ? | Cleanup source/derived copy, restore reconciliation. |

**Relevance thay đổi theo thời gian.** Địa chỉ giao hàng có thể cần cho đơn chưa giao, nhưng sau khi giao xong, việc giữ địa chỉ ở mọi cache/queue/debug log có thể không còn cần. Tuy nhiên hồ sơ giao dịch có thể còn nghĩa vụ giữ hoặc nhu cầu giải quyết tranh chấp: **hết nhiệm vụ vận chuyển không tự động đồng nghĩa xóa ngay mọi thông tin của đơn**.

### Relevant không đồng nghĩa cần lưu mãi

Một dữ liệu có relevance cao **tại thời điểm phát vận đơn** không chứng minh relevance lâu dài đối với log kỹ thuật hoặc dataset phân tích. Định nghĩa **mốc bắt đầu retention**, mục đích còn lại và trách nhiệm xử lý riêng cho mỗi bản copy.

## 8. Relevance và accuracy có thể xung đột như thế nào?

Bốn trường hợp thường gây nhầm:

| Relevance | Accuracy | Ví dụ | Hành động phù hợp |
| --- | --- | --- | --- |
| Cao | Cao | Địa chỉ giao đúng của đơn sắp giao. | Dùng trong luồng được phép, chỉ với bên cần. |
| Cao | Thấp/không đủ tin | Địa chỉ cũ sau khi khách đổi. | Xác minh/cập nhật trước khi phát vận đơn. |
| Thấp | Cao | Ngày sinh chính xác nhưng job chỉ tổng hợp doanh thu. | Loại khỏi xử lý/output. |
| Thấp | Thấp | Ghi chú cũ không liên quan và sai. | Không nhân bản; xử lý theo vòng đời, không mặc định “sửa để dùng”. |

**Không nên làm sạch tất cả dữ liệu chỉ vì nó thiếu chính xác** nếu dữ liệu ấy không cần cho mục đích. Chạy một chiến dịch đối soát số điện thoại hàng triệu khách để cải thiện một dashboard tổng doanh thu có thể gây **xử lý dữ liệu thừa**. Ngược lại, trường liên quan nhưng sai cần có **quality gate** trước quyết định hậu quả cao.

### Data accuracy trong ngữ cảnh xử lý

Một giá trị đúng theo nguồn A có thể không đúng ở bối cảnh B. Ví dụ:

- `billing_address` có thể đúng cho hóa đơn nhưng không phải địa chỉ giao.
- `estimated_delivery_time` đúng theo dự báo lúc tạo đơn, nhưng không còn đại diện ETA hiện tại.
- Trạng thái thanh toán `AUTHORIZED` không đồng nghĩa `CAPTURED`, dù đều là trạng thái hợp lệ.
- Giá trị từ bản backup cũ không còn phù hợp với quyền hay thông tin cập nhật sau snapshot.

Relevance vì thế cần **semantics + timestamp + lineage**, không chỉ tên field.

## 9. Time relevance: dữ liệu còn liên quan ở thời điểm nào?

Một tập dữ liệu có thể đúng đối tượng và đúng mục đích nhưng **sai thời gian**.

### Ba loại thời gian cần phân biệt

- **Event time:** sự kiện thực xảy ra khi nào, ví dụ thời điểm chuyển trạng thái đơn.
- **Processing/ingestion time:** hệ thống nhận hoặc xử lý sự kiện khi nào.
- **Effective/valid time:** giá trị bắt đầu và kết thúc có hiệu lực trong nghiệp vụ khi nào.

Một sự kiện `DELIVERED` được ghi vào queue muộn 30 phút có thể vẫn liên quan để **tính báo cáo lịch sử theo event time**, nhưng không nhất thiết là trạng thái mới nhất nếu một event khác đã xảy ra sau đó.

### Ví dụ thời gian trong quyết định

| Tác vụ | Loại thời gian nên xét | Sai lầm thường gặp |
| --- | --- | --- |
| Hỗ trợ trạng thái hiện tại | Trạng thái hiệu lực mới nhất và version. | Lấy bản cache cũ rồi khẳng định đơn chưa giao. |
| Báo cáo doanh thu ngày | Mốc ghi nhận theo quy tắc kế toán/kinh doanh. | Nhóm theo ingestion time khiến sự kiện đến muộn sang ngày khác. |
| Đối soát hoàn tiền | Thời điểm và trạng thái giao dịch có hiệu lực. | Cộng cả `PENDING` và `SETTLED` như hai khoản tiền. |
| Phát vận đơn | Địa chỉ và yêu cầu giao của phiên bản hiện hành. | Dùng địa chỉ trong snapshot trước khi khách sửa. |
| Phân tích SLA | Event time, timezone, cửa sổ quan sát. | Trộn timestamp từ các múi giờ không nhất quán. |

**Freshness threshold** cần dựa trên tác vụ. Một địa chỉ thay đổi trong vài phút có thể quan trọng cho giao hàng đang xử lý; bản ghi lịch sử dùng cho đối soát có thể phải giữ nguyên giá trị theo thời điểm phát sinh để bảo đảm tính toàn vẹn chứng từ.

### “Mới nhất” không luôn là “đúng”

Trong phân tích lịch sử, dùng dữ liệu **as-of** một mốc cụ thể mới có ý nghĩa. Không ghi đè các trạng thái lịch sử cần cho audit chỉ để mọi giá trị đều là mới nhất; thay vào đó quản lý version và semantics rõ ràng.

## 10. Granularity relevance: từng bản ghi hay tổng hợp?

Mức chi tiết cao hơn không luôn tạo quyết định tốt hơn. Nó có thể tăng chi phí, rủi ro và noise.

**Ví dụ:** Bộ phận quản lý muốn biết số đơn bị trả hàng theo tuần tại mỗi vùng.

Một thiết kế **quá mức** sẽ cung cấp từng đơn, tên khách, số điện thoại, địa chỉ và toàn bộ lý do khiếu nại.

Một thiết kế **đúng mục tiêu hơn** tạo bảng tổng hợp:

```text
week_start | region_code | returned_order_count | total_order_count
-----------+-------------+----------------------+------------------
2026-11-23 | region_A    | 18                   | 1,240
2026-11-23 | region_B    | 7                    | 620
```

Các số là **giả định để minh họa**. Tùy mục đích, vẫn cần đánh giá **nhóm nhỏ, khác biệt giữa các lần query, khả năng kết hợp dữ liệu** trước khi công bố. Tổng hợp không tự bảo đảm ẩn danh.

### Quy tắc chọn mức chi tiết

1. Quyết định cần **phản hồi từng đối tượng** hay chỉ xu hướng?
2. Có thể giữ **chỉ số tổng hợp** thay vì raw rows không?
3. Cần độ chi tiết theo vùng/tuần hay theo địa chỉ/phút?
4. Nhóm có đủ lớn để hạn chế suy luận thông tin cá nhân không?
5. Có yêu cầu kiểm toán hoặc kiểm chứng kết quả cần một tập source giới hạn, có phân quyền không?

Tách **dataset phục vụ phân tích** khỏi **source phục vụ giao dịch**, không tự động export raw nguồn vì báo cáo “có thể cần drill-down”.

## 11. Quy trình đánh giá relevance theo use case

Một quy trình có thể triển khai:

1. **Describe decision:** tài liệu hóa quyết định, đầu ra, actor, người nhận và time window.
2. **Inventory candidates:** liệt kê field, record source, category, classification, owner và lineage.
3. **Prove necessity:** từng trường phải có lý do: nó tác động trực tiếp hoặc là dependency không thể thay bằng tập nhỏ hơn?
4. **Check correctness/fitness:** dữ liệu còn chính xác, đủ mới, đúng semantics và scope không?
5. **Check permission:** mục đích, quyền, giới hạn chia sẻ, tenant và nghĩa vụ độc lập có cho phép dùng không?
6. **Choose transformation:** omit, projection, aggregate, mask, generalization hoặc chuyển sang synthetic data.
7. **Define contract:** schema/row predicate, version, quality thresholds, TTL và recipient.
8. **Review & implement:** data owner/steward và security/privacy theo tác động, PEP tại điểm xử lý.
9. **Measure:** test việc field/row bị thừa, leakage, completeness of needed fields và KPI nghiệp vụ.
10. **Reassess:** khi schema, mục đích, người nhận, luật/chính sách hoặc dữ liệu thay đổi.

```mermaid
flowchart TD
    A["Mục đích / quyết định cụ thể"] --> B["Liệt kê input và nguồn"]
    B --> C["Đánh giá necessity theo field/record/time"]
    C --> D{"Có dữ liệu không liên quan?"}
    D -- "Có" --> E["Omit / giảm scope / aggregate"]
    D -- "Không" --> F["Kiểm tra accuracy, freshness, lineage"]
    E --> F
    F --> G{"Đúng ngữ cảnh và đủ chất lượng?"}
    G -- "Không" --> H["Sửa nguồn / chờ xác minh / không sử dụng"]
    G -- "Có" --> I["Kiểm tra quyền, purpose và lifecycle"]
    I --> J{"Được phép xử lý/chia sẻ?"}
    J -- "Không" --> K["Từ chối hoặc workflow review"]
    J -- "Có" --> L["PEP thực thi projection/controls"]
    L --> M["Kiểm tra output + audit tối thiểu"]
    M --> N["Theo dõi drift và review lại khi đổi mục đích"]
```

**Một dữ liệu có relevance cao nhưng không được phép xử lý** phải đi đến `DENY` hoặc bước đánh giá phù hợp, không đi thẳng tới `PERMIT`.

## 12. Hồ sơ relevance trong data inventory

Data inventory thường ghi tên tài sản và mức nhạy cảm. Để hỗ trợ minimization, cần bổ sung **sự gắn kết giữa tài sản và mục đích thực sự đang dùng**.

| Trường metadata | Ý nghĩa |
| --- | --- |
| `asset_id` | Định danh tài sản/record hoặc nhóm field. |
| `data_category` / `classification` | Loại và mức nhạy cảm. |
| `business_owner` / `data_steward` | Người chịu trách nhiệm đánh giá relevance và chất lượng. |
| `approved_purpose_refs` | Tham chiếu các mục đích đã được xem xét theo quy trình. |
| `consumers` | API, job, nhóm người hoặc đối tác sử dụng. |
| `required_fields_by_purpose` | Những field cần cho từng use case; không phải mặc định mọi consumer. |
| `record_scope_rules` | Tenant, khoảng thời gian, trạng thái và đối tượng. |
| `freshness_requirements` | Điều kiện độ mới phù hợp từng consumer. |
| `quality_dimensions` | Accuracy/completeness/consistency/representativeness cần kiểm. |
| `lineage_refs` | Nguồn, version, phép biến đổi và nơi xuất. |
| `review_triggers` | Những thay đổi khiến đánh giá relevance không còn tin cậy. |
| `retention_policy_refs` | Vòng đời source và bản dẫn xuất theo mục đích/nghĩa vụ. |

Ví dụ **YAML metadata minh họa**, không phải policy engine đã triển khai:

```yaml
asset_id: orders_primary
classification: CONFIDENTIAL
categories: [PERSONAL, FINANCIAL, TRANSACTIONAL]
business_owner: fulfillment_team
quality_steward: commerce_data_team
purposes:
  - code: ORDER_FULFILLMENT
    consumer: shipping_adapter
    relevant_fields:
      - order_ref
      - delivery_name
      - delivery_address
      - delivery_phone
    record_scope: "Chỉ đơn được giao cho adapter"
    freshness_rule: "Dữ liệu giao nhận hiện hành tại thời điểm dispatch"
    destination: approved_shipping_partner
  - code: REVENUE_REPORTING
    consumer: finance_analytics
    relevant_fields:
      - accounting_date
      - amount_minor
      - currency
      - recognition_status
    output_granularity: aggregated_by_day
    record_scope: "Đúng kỳ/tenant được phép"
    destination: approved_analytics_store
lineage_ref: orders_data_map_v6
retention_policy_ref: orders_lifecycle_v3
review_triggers:
  - new_field_or_attachment
  - new_data_consumer
  - purpose_change
  - source_semantics_change
  - accuracy_or_freshness_incident
```

Ví dụ không ghi dữ liệu cá nhân thật trong metadata. Các chuỗi `destination`, `approved_purpose` phải được đối chiếu với **registry/phê duyệt đáng tin** trong hệ thống thực tế, không lấy từ client tự khai.

## 13. Data map và lineage: biết dữ liệu đã đến đâu và còn cần không

Relevance không chỉ được kiểm tra lúc đọc nguồn. Một record có thể đi qua database, event, cache, warehouse, export, log và môi trường test.

```mermaid
flowchart LR
    CHECK["Checkout"] --> DB[("Orders DB")]
    DB --> SHIP["Shipping projection"]
    SHIP --> PARTNER["Approved carrier"]
    DB --> FIN["Finance projection"]
    FIN --> LEDGER[("Ledger")]
    DB --> EVENT["Outbox: minimal event"]
    EVENT --> ANA["Aggregate / analytics"]
    ANA --> DW[("Analytics store")]
    DB --> SUPPORT["Support summary DTO"]
    DB --> CACHE[("Cache / search")]
    DB --> BK[("Backup / restore")]
    SUPPORT --> LOG[("Minimal diagnostics")]
    CONTROL["Purpose + relevance + policy review"] --> SHIP
    CONTROL --> FIN
    CONTROL --> ANA
    CONTROL --> SUPPORT
```

### Relevance cần kiểm tra lại ở mỗi consumer

- **Shipping:** dữ liệu liên hệ và địa chỉ có thể cần cho một đơn giao cụ thể.
- **Finance:** cần giá trị và trạng thái tài chính, không tự cần địa chỉ.
- **Analytics:** chỉ cần tập trường/tổng hợp theo chỉ số.
- **Support:** cần thông tin thuộc đơn/ticket được phân công, có thể không cần full contact.
- **Log:** chỉ cần correlation ID, error code, thời gian xử lý; không cần raw order body.
- **Backup:** mục đích phục hồi có yêu cầu khác analytics, nhưng phải bảo vệ bản sao và retention.

Nếu thêm consumer mới vào event stream, không được mặc định nó có thể xem **mọi field có trong event gốc**. Thực hiện lại field–purpose review và thiết kế schema phù hợp.

## 14. Relevance theo lifecycle và thay đổi trạng thái

Khi một đơn đi qua `CREATED → READY_TO_SHIP → SHIPPED → DELIVERED`, nhu cầu dữ liệu thay đổi.

| Trạng thái | Nhiệm vụ điển hình | Dữ liệu liên quan |
| --- | --- | --- |
| `CREATED` | Xác nhận đơn, chuẩn bị thanh toán. | Nội dung đơn, thông tin giao dịch cần thiết. |
| `READY_TO_SHIP` | Tạo vận đơn. | Địa chỉ/liên hệ phiên bản hiện hành, mã giao. |
| `SHIPPED` | Theo dõi vận chuyển. | Mã vận đơn và trạng thái mới nhất. |
| `DELIVERED` | Đối soát/hoàn tất. | Trạng thái, xác nhận giao theo chính sách hồ sơ. |
| `REFUND_PENDING` | Kiểm tra hoàn tiền. | Tham chiếu thanh toán và trạng thái refund. |
| `ARCHIVED` | Lưu hồ sơ còn nghĩa vụ. | Tập dữ liệu và quyền hạn chế theo mục đích còn lại. |

Một hệ thống không nhất thiết xóa số điện thoại ngay khi `DELIVERED`; có thể còn nhiệm vụ hợp lệ như xử lý khiếu nại và yêu cầu giữ hồ sơ. Nhưng **không nên đưa điện thoại ấy vào mọi sự kiện thống kê sau giao hàng** hoặc tiếp tục nhân bản sang staging với lý do “trước đây cần để giao”.

### Relevance window không phải retention window

- **Relevance window:** khoảng dữ liệu còn hữu ích/được yêu cầu cho tác vụ cụ thể.
- **Retention window:** khoảng dữ liệu được giữ vì những mục đích và nghĩa vụ đã xác định.
- **Access window:** thời gian actor/consumer được xem hay hành động.

Ba khoảng có thể khác nhau. Ví dụ đối tác giao hàng có thể chỉ được truy cập liên hệ trong giai đoạn cần giao, trong khi một số hồ sơ gốc được giữ theo nghĩa vụ lâu hơn với quyền hạn chế.

## 15. SQL: chỉ truy vấn những bản ghi và trường liên quan

Một câu query “lấy tất cả rồi tự lọc” có thể làm dữ liệu đi qua nhiều thành phần không cần.

### Không nên dùng cho báo cáo tổng

```sql
-- Ví dụ anti-pattern; thiếu ranh giới tenant, purpose và field minimization.
SELECT *
FROM orders;
```

### Projection/filter theo tác vụ

Báo cáo tổng tiền theo ngày có thể dùng query gần như sau:

```sql
-- Ví dụ minh họa PostgreSQL; cần kiểm tra policy và quyền ở server.
-- occurred_at và accounting_date có thể khác nhau: chọn đúng semantics.
SELECT
    accounting_date,
    currency,
    SUM(amount_minor) AS recognized_amount_minor,
    COUNT(*) AS recognized_order_count
FROM accounting_order_facts
WHERE tenant_id = :verified_tenant
  AND accounting_date >= :from_date
  AND accounting_date < :to_date
  AND recognition_status = 'RECOGNIZED'
GROUP BY accounting_date, currency
ORDER BY accounting_date, currency;
```

Query dùng bảng fact kế toán **giả định** và các tham số do server xác minh. `recognition_status` chỉ là quy tắc ví dụ; nghiệp vụ thực tế phải định nghĩa riêng cách ghi nhận doanh thu, hoàn tiền và hủy giao dịch. Không được suy từ tên trạng thái rằng tất cả doanh thu đã được nhận chính xác.

**Điểm học tập:** Không cần `delivery_phone`, `delivery_address` hoặc ghi chú support trong phép tổng hợp này.

### Scope của record cũng là relevance

Cho báo cáo giao hàng theo một hãng:

```sql
-- Kiểm tra authorization/tenant và quan hệ carrier trước khi chạy.
SELECT
    shipment_ref,
    current_status,
    last_status_at
FROM shipments
WHERE tenant_id = :verified_tenant
  AND carrier_id = :authorized_carrier
  AND current_status IN ('READY', 'IN_TRANSIT', 'DELAYED')
  AND last_status_at >= :window_start;
```

Đây là **ví dụ nhiệm vụ theo trạng thái hiện hành**, không phải quy tắc chung cho mọi báo cáo: nếu đang điều tra các đơn giao trễ nhưng đã hoàn tất, tập `current_status` trên lại **bỏ sót đối tượng cần**. Relevance phải theo câu hỏi nghiệp vụ, không phải chỉ “lọc càng ít dòng càng tốt”.

### Những nguy cơ khi tối ưu sai

- Loại record **cần thiết** làm báo cáo thiếu hoặc thiên lệch.
- Lọc theo `created_at` trong khi tác vụ cần `event_time`.
- Chỉ giữ `SUCCESS` trong tập test hệ thống cần kiểm tra `FAILED`.
- Cắt bỏ currency rồi cộng các khoản tiền khác tiền tệ.
- Giấu row ngoài tenant ở UI nhưng vẫn load qua API.
- Dùng cột `latest_address` cho báo cáo giao hàng **as-of** ngày trước.

Minimization phải giảm **dữ liệu không cần**, không cắt mất input quyết định quan trọng.

## 16. API/DTO: relevance phải được thực thi tại backend

Giả sử một trang support chỉ cần `order_id`, `status`, `delivery_window`. Không nên trả toàn bộ `OrderEntity` rồi ẩn địa chỉ/điện thoại bằng CSS.

Ví dụ **pseudocode Java/Spring Boot**:

```java
SupportOrderSummary getSupportSummary(String orderId, AuthenticatedActor actor) {
    OrderMetadata metadata = orderRepository.findMetadataForAuthorization(orderId);

    if (metadata == null ||
        !authorization.canViewAssignedOrder(actor, metadata)) {
        throw new AccessDeniedException("Order unavailable");
    }

    DataUseRequest request = new DataUseRequest(
        actor.verifiedTenant(),
        actor.subjectRef(),
        metadata.orderId(),
        metadata.recordVersion(),
        "VIEW_ORDER_SUMMARY",
        "CUSTOMER_SUPPORT"
    );

    PolicyDecision decision = policyEngine.evaluate(request);

    if (!decision.permitsAction() ||
        !decision.allMandatoryControlsSupported()) {
        throw new AccessDeniedException("Data use denied");
    }

    // Query/DTO chi lay cac field that su can cho use case da duyet.
    SupportOrderSummary summary = orderRepository.findSummaryProjection(
        metadata.orderId(),
        actor.verifiedTenant(),
        decision.approvedFieldAllowlist()
    );

    audit.recordMinimalDecision(decision.id(), metadata.orderId());
    return summary;
}
```

**Ghi chú:** Đoạn trên minh họa ranh giới, không phải controller chạy trực tiếp. Cần định nghĩa rõ quyền theo record/tenant, sự tương thích trường/DTO, version check, race condition và security context. `purpose` **không được tin từ chuỗi HTTP client tự điền**. Nếu không thể thực hiện obligation masking hoặc projection, không fallback trả raw entity.

### Khi dữ liệu có relevance nhưng không được phép

Ví dụ `delivery_phone` có thể liên quan đến xử lý đơn thất lạc, nhưng một nhân viên support không được giao ticket tương ứng không tự có quyền xem. **Relevance review chọn input có ích; authorization/policy mới quyết định việc thực hiện và chia sẻ**.

## 17. Event/stream: gửi dữ liệu đúng với consumer

Một event `order_updated` dạng full entity thường chứa nhiều trường mà consumer không dùng:

```json
{
  "event_type": "order_updated",
  "order_id": "ord_demo_17",
  "delivery_name": "Người nhận giả",
  "delivery_phone": "0000000000",
  "delivery_address": "Địa chỉ giả",
  "payment_ref": "payment_demo_01",
  "status": "IN_TRANSIT"
}
```

Nếu hệ thống analytics chỉ đếm đơn theo trạng thái, có thể thiết kế event tối thiểu hơn:

```json
{
  "event_id": "evt_demo_17",
  "event_type": "order_status_changed",
  "order_ref": "ord_demo_17",
  "status": "IN_TRANSIT",
  "event_time": "2026-11-30T07:00:00Z",
  "record_version": 11
}
```

Ngay cả `order_ref` có thể là **định danh có khả năng liên kết tới cá nhân**; nếu consumer chỉ cần chỉ số tổng hợp, cân nhắc **aggregate/event metrics** thay vì record-level reference. Schema nên bám purpose và người nhận.

### Ba loại relevance khác nhau với event

1. **Payload relevance:** field này có cần cho consumer không?
2. **Temporal relevance:** event còn đúng cửa sổ và thứ tự không? Có bị trễ/trùng không?
3. **State relevance:** event có còn hiệu lực so với record version hoặc tombstone không?

Các thông điệp retry/DLQ/replay có thể mang dữ liệu cũ. Relevance phải được xét lại khi sự kiện được dùng cho một quyết định hiện hành; đồng thời có những báo cáo lịch sử cần **giữ event time ban đầu** thay vì ghi đè nó bằng processing time.

## 18. Data relevance cho dữ liệu phi cấu trúc

Với email, hợp đồng, log, chat và tài liệu PDF/Office, relevance không nằm trong một cột dễ lọc.

Ví dụ **hỗ trợ lỗi thanh toán**: ticket có đoạn mô tả lỗi, nhưng cũng có tên, địa chỉ, nội dung giao dịch khác và ảnh chứng minh danh tính.

| Thành phần | Có thể liên quan đến phân tích lỗi? | Cách xử lý |
| --- | --- | --- |
| Error code, timestamp, request correlation ID | Thường có. | Giữ trong ticket kỹ thuật với quyền/TTL phù hợp. |
| Stack trace đã làm sạch | Có thể có. | Redact token, email và payload người dùng. |
| Nội dung hướng dẫn tái hiện | Có. | Chuyển thành kịch bản synthetic, tránh raw data. |
| Ảnh giấy tờ cá nhân | Thường không cho debug lỗi serialize. | Không đưa vào kho bug chung; xử lý theo purpose/hồ sơ gốc. |
| Mã truy cập, password trong log | Không nên chuyển vào debug. | Chặn/thu hồi secret và xử lý sự cố theo quy trình. |
| Toàn bộ hợp đồng/PDF nguồn | Không mặc định. | Tạo bản dẫn xuất đúng đoạn/định dạng cần kiểm tra. |

**Lưu ý kỹ thuật:** Khi lấy đoạn từ PDF/Office, cần kiểm tra **text layer, metadata, comment, tracked changes, hidden sheet, notes và embedded object**. Che chữ bằng một hình đen không chắc đã loại nội dung. Đối với ảnh/scan, thông tin có thể nằm trong pixel dù OCR chưa phát hiện.

### Relevance theo đoạn và mục đích

Một file có nhiều đoạn: phần thông tin giao hàng liên quan tới dispatch, phần điều khoản thanh toán liên quan tới finance, phần dữ liệu cá nhân có thể cần giữ tại nguồn nhưng **không liên quan tới bản chia sẻ công khai**. Tạo derived artifact/field projection đúng mục đích và giữ lineage thay vì hạ nhãn toàn bộ bản gốc.

## 19. Relevance trong search, RAG và retrieval

Khi xây search hoặc **retrieval-augmented generation (RAG)**, từ “relevance” thường chỉ **độ phù hợp của tài liệu/đoạn được truy xuất với câu hỏi**. Đây là một phần của data relevance, nhưng không thay quyền sử dụng.

### Hai cổng phải đi qua

1. **Authorization/data-use gate:** corpus, tài liệu, tenant, record, purpose, retention có được phép đưa vào truy xuất và sử dụng trong luồng này không?
2. **Retrieval relevance gate:** trong tập được phép, đoạn nào giúp trả lời câu hỏi, đủ mới và có provenance phù hợp?

Nếu tìm kiếm trả đúng hợp đồng của **tenant khác**, kết quả có thể có điểm semantic relevance rất cao nhưng **vẫn phải bị chặn**. Không nên nhét đoạn tài liệu vào prompt trước rồi mới kiểm tra quyền ở phần kết quả cuối.

### Tại sao một chunk liên quan vẫn có thể nguy hiểm?

- Chunk chứa PII không cần cho câu trả lời, dù chủ đề có liên quan.
- Index giữ phiên bản cũ sau khi nội dung nguồn đã đổi/xóa.
- Vector/embedding có thể được dùng để suy ra thông tin tùy thiết kế; không mặc nhiên là ẩn danh.
- Citation dẫn tới file mà người hỏi không có quyền.
- Tài liệu chứa chỉ dẫn độc hại hoặc không đáng tin; độ tương đồng không biến nội dung thành chỉ thị hệ thống được phép thực thi.
- Query mở rộng/lọc lại có thể vô tình vượt qua boundary của tenant hoặc purpose.

Một pipeline nên áp **permission filter trước retrieval hoặc tại điểm chọn kết quả đáng tin**, kiểm tra lại khi hiển thị và chỉ đưa **đoạn đã được phép, cần thiết** vào context. Tùy ứng dụng, có thể cần review nội dung nhạy cảm trước khi truyền tới model hoặc bên xử lý.

## 20. Relevance trong analytics và machine learning

Một biến có **correlation** với mục tiêu không tự có nghĩa là được phép dùng, có giá trị nhân quả hay ổn định khi môi trường thay đổi.

Ví dụ mô hình dự đoán **nguy cơ giao trễ**:

| Biến | Khả năng phù hợp | Nguy cơ |
| --- | --- | --- |
| Khoảng cách giao dự kiến | Có thể liên quan về logistics. | Cần nguồn và độ chính xác phù hợp. |
| Phương thức vận chuyển | Có thể liên quan. | Data drift khi hãng đổi quy trình. |
| Thời gian bàn giao đơn | Có thể liên quan. | Leakage nếu trường chỉ xuất hiện sau khi đã biết kết quả. |
| `customer_name` | Thường không cần. | PII và proxy cho đặc điểm cá nhân. |
| `delivery_phone` | Thường không cần cho dự đoán. | Tăng rủi ro, liên kết cá nhân, không nên copy vào feature store. |
| Số sự cố trước đây theo tuyến/đơn vị | Có thể liên quan. | Chọn cửa sổ lịch sử và nhóm dữ liệu phù hợp. |

### Feature relevance không đồng nghĩa feature được dùng

Khi đánh giá feature, cần thêm:

- **Data leakage:** biến chỉ có sau thời điểm quyết định có làm kết quả offline quá tốt không?
- **Stability:** phân bố/định nghĩa feature có đổi theo thời gian không?
- **Proxy risk:** biến có liên kết tới đặc điểm nhạy cảm hoặc gây hệ quả không phù hợp không?
- **Purpose compatibility:** dữ liệu có được thu thập/được phép dùng cho mục đích này không?
- **Data minimization:** có feature ít nhạy cảm hơn đem lại hiệu quả đủ dùng không?
- **Evaluation:** dataset có đại diện cho tình huống triển khai và các nhóm cần đánh giá không?

**Không lấy “model accuracy tăng” làm căn cứ duy nhất** để đưa thêm dữ liệu cá nhân vào training pipeline. Cần đánh giá hiệu quả thực tế, quyền xử lý, fairness khi phù hợp và cơ chế quản trị độc lập.

## 21. Định lượng relevance: precision/coverage theo use case

Trong một quy trình chọn dữ liệu, ta có thể dùng phép đo kiểu **precision/recall** nếu có **tiêu chuẩn review được** về record thực sự cần cho một mục đích.

Giả sử nhóm đã xác định trong một tập kiểm tra có:

- **140 record thực sự cần** cho tác vụ giao hàng đang xét.
- Bộ lọc chọn **160 record** để chuyển tới hệ thống downstream.
- Trong 160 record được chọn, **120 record thật sự cần**, **40 record thừa**.
- Có **20 record cần nhưng bị bỏ sót**.

\[
\text{Selection precision}=\frac{120}{120+40}=75\%
\]

\[
\text{Selection recall}=\frac{120}{120+20}\approx85{,}7\%
\]

| Nhóm | Số record | Ý nghĩa |
| --- | ---: | --- |
| Relevant và được chọn (TP theo tiêu chí review) | 120 | Dữ liệu cần đã được đưa vào tập. |
| Không relevant nhưng được chọn (FP) | 40 | Copy/processing thừa cần giảm. |
| Relevant nhưng bị bỏ sót (FN) | 20 | Có nguy cơ làm thiếu dữ liệu cho nghiệp vụ. |
| Không relevant và không được chọn | Không nêu | Cần biết tổng population nếu tính các tỷ lệ khác. |

**Diễn giải cẩn thận:**

- Precision thấp nghĩa là **nhiều dữ liệu thừa** trong tập được chọn.
- Recall thấp nghĩa là **bỏ sót dữ liệu thực sự cần**, có thể ảnh hưởng chức năng và fairness.
- Hai số không tự chứng minh **quyền xử lý**, chất lượng nội dung hoặc điều kiện chia sẻ hợp lệ.
- `TP/FP/FN` ở đây là phân loại theo **mục đích được review**, khác `false positive` của một bộ phát hiện PII/DLP. Không được trộn hai khái niệm.
- “Ground truth” về relevance có thể thay đổi theo use case; cần có reviewer và guideline nhất quán.

**Không tối đa precision bằng cách chọn gần như không có record** nếu làm mất những trường hợp thiết yếu. Relevance phục vụ **đủ dữ liệu đúng** chứ không phải ít dữ liệu bằng mọi giá.

## 22. Ví dụ đo giảm phạm vi nhưng không suy quá mức về byte

Giả sử một job cũ đọc **60.000 record x 20 field** và job mới sau relevance review chỉ cần **12.000 record x 5 field**.

```text
Logical field-values trước: 60.000 × 20 = 1.200.000
Logical field-values sau:   12.000 ×  5 =    60.000
Mức giảm số ô logic:       1 - 60.000 / 1.200.000 = 95%
```

**95% là mức giảm số ô logic** trong giả định, **không tự bằng 95% giảm dung lượng, chi phí, thời gian xử lý hoặc rủi ro tái nhận diện**. Các trường có kích thước rất khác nhau; query vẫn có thể scan nhiều hàng; index/cache/backups tồn tại; và một record duy nhất chứa secret thật cũng có thể tạo rủi ro lớn.

Dù vậy, ví dụ cho thấy giá trị của việc đặt **row/field scope** trước khi export thay vì xử lý tất cả rồi cố mask ở cuối pipeline.

## 23. Relevance score: dùng làm tín hiệu, không thay policy

Đội dữ liệu đôi khi muốn chấm điểm relevance cho field hoặc dataset. Có thể tạo scoring minh họa:

\[
S = 0{,}4 P + 0{,}2 T + 0{,}2 G + 0{,}2 Q
\]

Trong đó:

- `P`: mức phù hợp với mục đích/tác vụ.
- `T`: mức phù hợp về thời gian.
- `G`: mức đúng về độ chi tiết/scope.
- `Q`: mức tin cậy về chất lượng và provenance.

Mỗi thành phần trong khoảng **0–1** theo rubric nội bộ. Đây **không phải chuẩn đánh giá phổ quát**; hệ số là **số ví dụ**, cần thử với từng use case.

### Sai lầm khi dùng một score duy nhất

Nếu một field có điểm `0.95` nhưng **không được phép chia sẻ**, policy phải **từ chối**. Nếu một trường có relevance chưa cao nhưng bắt buộc để bảo đảm tính toàn vẹn giao dịch hoặc chứng từ, không nên xóa chỉ vì điểm thấp.

Nên tách:

```text
Hard gates:
    lawful / permitted purpose
    subject/object/tenant authorization
    security and retention constraints

Relevance decision:
    necessary for this use case?
    correct semantics, time and granularity?
    reliable enough for intended consequence?

Output:
    include/minimize/verify/review/deny
```

Một score có thể giúp **xếp hàng ưu tiên review**, không được làm nút “tự động cho quyền” hoặc “tự động xóa dữ liệu” khi thiếu điều kiện khác.

## 24. Những chỉ số vận hành nên đo

| Chỉ số | Câu hỏi | Cách diễn giải |
| --- | --- | --- |
| **Unused-field rate** | Bao nhiêu trường được thu/truyền nhưng không consumer nào dùng cho purpose đã duyệt? | Tín hiệu cần review, không xóa ngay chỉ vì log truy cập thấp. |
| **Excess-field exposure** | API/export có trả field ngoài allowlist không? | Phát hiện vi phạm minimization rõ ràng. |
| **Out-of-scope record rate** | Bao nhiêu record không thuộc tenant/window/trạng thái cần? | Phải biết ground truth theo mục đích. |
| **Required-field completeness** | Bao nhiêu record thiếu trường bắt buộc cho tác vụ? | Tránh giảm trường quá mức làm lỗi nghiệp vụ. |
| **Freshness SLA compliance** | Dữ liệu có đạt độ mới cần cho action? | Theo workflow, không áp một SLA cho mọi nguồn. |
| **Wrong-semantic-field incidents** | Có dùng nhầm địa chỉ thanh toán/giao hàng hoặc loại timestamp? | Tín hiệu data contract lỗi. |
| **Source–derived drift** | Output có còn khớp source/version có hiệu lực? | Đặc biệt quan trọng với nhãn, quyền và trạng thái xóa. |
| **Consumer purpose coverage** | Các consumer/flow có mục đích và field matrix được review? | Phát hiện pipeline “không owner”. |
| **Export field-scope compliance** | Tập cột/row có đúng approval không? | Giảm rò dữ liệu khi chia sẻ. |
| **Nonproduction raw-data copies** | Có bản production không cần ở dev/staging/test không? | Kiểm tra bản sao thực tế, không chỉ tag. |
| **Relevance-review backlog** | Những field/flow chưa được đánh giá đang chờ bao lâu? | Ưu tiên theo rủi ro, không tự mở quyền khi backlog tăng. |
| **Deletion/retention drift** | Dữ liệu hết nhu cầu vẫn tồn tại ở đâu? | Gắn lineage, backup và quyền giữ hợp lệ. |

**Không ghi full payload để đo metric.** Có thể log schema ID, decision ID, field names hoặc counts phù hợp; tên trường và định danh cũng có thể nhạy cảm, nên phải phân quyền/retention cho telemetry.

### Hiệu quả nghiệp vụ và bảo vệ dữ liệu phải đo cùng nhau

Một cải tiến giảm 80% trường export nhưng làm mất 30% giao dịch cần đối soát **không đạt**. Đo đồng thời **giảm dữ liệu thừa**, **độ đầy đủ input cần** và **kết quả tác vụ**.

## 25. Data quality gate: chặn dữ liệu không phù hợp trước hành động

Một quality gate là lớp kiểm tra tự động/người review trước khi dữ liệu được dùng cho quyết định quan trọng hoặc gửi downstream.

### Các nhóm điều kiện

1. **Relevance gate:** đúng use case, tenant, row/field scope, time window và granularity?
2. **Accuracy/validity gate:** giá trị đúng schema và phù hợp thực tế theo quy tắc được kiểm tra?
3. **Freshness gate:** timestamp/version nằm trong giới hạn có ý nghĩa cho tác vụ?
4. **Consistency gate:** quan hệ giữa nguồn và phép biến đổi có hợp lệ?
5. **Permission gate:** purpose, quyền, recipient và điều kiện xử lý/chia sẻ có hiệu lực?
6. **Lifecycle gate:** dữ liệu có bị xóa/hạn chế hoặc đã hết mục đích không?
7. **Output gate:** payload/file có chứa trường, bản ghi hoặc metadata ngoài scope không?

```mermaid
flowchart TD
    A["Input dataset / export request"] --> B["Relevance: field/row/time/purpose"]
    B --> C{"Đúng scope?"}
    C -- "Không" --> D["Giảm scope hoặc chặn"]
    C -- "Có" --> E["Quality: accuracy/validity/freshness"]
    E --> F{"Đủ tin cậy?"}
    F -- "Không" --> G["Quarantine / verify / correct"]
    F -- "Có" --> H["Authorization + lifecycle"]
    H --> I{"Được phép?"}
    I -- "Không" --> J["Deny / review"]
    I -- "Có" --> K["Projection / aggregation / mask"]
    K --> L["Inspect final output + lineage"]
    L --> M{"Obligations đạt?"}
    M -- "Không" --> J
    M -- "Có" --> N["Deliver to approved consumer"]
```

Một **PDP** có thể trả `PERMIT_WITH_OBLIGATIONS` như chỉ cho ba trường hoặc bắt buộc mask; **PEP** phải thực thi. Nếu không thực thi được obligation thì **không fallback gửi raw data**.

### Điều kiện phải do server xác minh

Không tin những trường do client tự khai như `purpose=APPROVED`, `tenant_id`, `is_relevant=true` hoặc `classification=PUBLIC`. Những metadata này phải được liên kết tới identity, policy và nguồn dữ liệu đáng tin.

## 26. Policy-as-code mẫu cho relevance và minimization

Ví dụ YAML dưới đây chỉ là **DSL minh họa**, không phải cấu hình chạy trực tiếp trên một policy engine có sẵn.

```yaml
policy_id: customer_order_relevance
version: 4
owner: commerce_data_governance
default_effect: DENY
rules:
  - id: support_order_summary
    action: VIEW_ORDER_SUMMARY
    purpose: CUSTOMER_SUPPORT
    require:
      - authenticated_actor
      - verified_tenant
      - assigned_order_or_other_approved_scope
      - active_record
      - trusted_label_version
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - order_id
        - order_status
        - delivery_window
      deny_fields:
        - delivery_phone
        - delivery_address
        - payment_ref
        - raw_support_note
      audit: MINIMAL_METADATA

  - id: shipping_contact
    action: SEND_SHIPPING_DATA
    purpose: ORDER_FULFILLMENT
    require:
      - authorized_carrier
      - active_shipment
      - current_delivery_details
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - shipment_ref
        - delivery_name
        - delivery_address
        - delivery_phone
      recipient_scope: ASSIGNED_CARRIER_ONLY
      retention_ref: approved_delivery_policy

  - id: finance_daily_aggregate
    action: EXPORT_FINANCE_SUMMARY
    purpose: REVENUE_REPORTING
    require:
      - finance_export_permission
      - approved_reporting_period
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      output_type: AGGREGATE
      allow_fields:
        - accounting_date
        - currency
        - recognized_amount_minor
        - recognized_order_count
      deny_record_level_pii: true
```

**Điều cần lưu ý:** Tên các `require` và `obligations` chỉ là ý tưởng, chưa có semantics thực thi. Một engine thật phải định nghĩa logic kết hợp rule, trường thiếu, version, revocation và fail securely. Không cho phép rule “hữu ích” ghi đè một **DENY** bắt buộc từ authorization hoặc nghĩa vụ pháp lý.

## 27. Kiểm thử relevance: cả false inclusion lẫn false exclusion

Chỉ xác nhận dataset nhỏ đi không chứng minh đúng. Cần test hai chiều:

- **False inclusion:** đưa dữ liệu **không cần** vào đầu ra, tăng rủi ro chia sẻ thừa.
- **False exclusion:** loại dữ liệu **cần thiết**, làm hỏng chức năng hoặc kết luận.

| Test case | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Report doanh thu | Có `delivery_phone` trong schema nguồn. | Không xuất trường này. |
| Report chỉ có trạng thái | API trả raw `payment_ref`. | Fail contract test, loại khỏi DTO. |
| Shipment hiện hành | Địa chỉ đã thay đổi sau bản cache. | Dùng version có hiệu lực, không xuất địa chỉ cũ. |
| Support không được giao ticket | User thuộc role support nhưng sai record. | Deny dù record có dữ liệu rất relevant với ticket khác. |
| Cross-tenant | Query report có thể scan tenant khác. | Chỉ trả dữ liệu đúng scope, không lộ sự tồn tại của tenant khác. |
| Currency khác nhau | Tổng hợp VND và USD không phân nhóm/chuyển đổi. | Chặn hoặc xử lý theo quy tắc tiền tệ đã định. |
| Event out of order | Trạng thái cũ đến sau event mới. | Không dùng làm trạng thái hiện hành nếu version cũ. |
| Lịch sử as-of | Báo cáo ngày trước dùng địa chỉ hiện tại. | Dùng dữ liệu có hiệu lực ở thời điểm nghiệp vụ. |
| Lọc quá hẹp | Dashboard hoàn tiền chỉ giữ đơn `COMPLETED`. | Phát hiện thiếu `REFUND_PENDING/FAILED` nếu mục tiêu cần. |
| RAG cross-tenant | Chunk rất đúng câu hỏi nhưng thuộc tenant khác. | Không đưa vào context hoặc kết quả. |
| Unstructured attachment | PDF dùng để chia sẻ vẫn có text layer/metadata nhạy cảm. | Validation fail, không phát hành. |
| Feature data leakage | Model offline dùng trường có sau thời điểm dự đoán. | Loại/chỉnh feature và đánh giá lại. |
| Label từ client | Caller tự gửi `is_relevant=true` và `PUBLIC`. | Server không tin metadata tự khai. |
| Policy timeout | Không tra được quyền/scope đáng tin. | Chặn xử lý nhạy cảm hoặc chuyển review. |
| Export async | Approval cho source v4, job dùng v5 thêm PII. | Báo stale/review lại, không xuất bản ngoài scope. |
| Backup restore | Snapshot khôi phục dữ liệu đã bị xóa/hạn chế. | Áp lại trạng thái hiện hành trước khi phục vụ. |
| Synthetic test data | Dev chỉ cần test lỗi timestamp. | Dùng dữ liệu giả, không copy production raw. |
| Log pipeline | Exception có object gốc. | Log metadata tối thiểu, không có PII/secret. |

**Property-based tests:** Có thể tạo dữ liệu giả có marker PII, lặp nhiều sự kết hợp role/tenant/action/purpose/field để chứng minh **trường không cần không xuất hiện**, đồng thời **trường cần cho chức năng không bị loại nhầm**.

## 28. Sai lầm thường gặp khi đánh giá relevance

**“Dữ liệu đúng thì lúc nào cũng hữu ích.”** Chính xác không đồng nghĩa liên quan tới tác vụ đang làm.

**“Thêm trường có thể dùng sau này thì cứ thu và giữ.”** Một mục đích mơ hồ trong tương lai không thay thế đánh giá hiện tại về sự cần thiết, quyền và retention.

**“Mask điện thoại rồi cho vào mọi bảng analytics.”** Nếu không cần điện thoại thì nên omit; masked value vẫn có thể liên kết cá nhân.

**“Consumer cần dữ liệu nên cấp `SELECT *`.”** Consumer thường chỉ cần projection/aggregate và scope có giới hạn.

**“Đánh giá relevance bằng số lần truy cập field.”** Field ít được đọc vẫn có thể rất cần cho khôi phục, kiểm toán hoặc tình huống hiếm; truy cập nhiều cũng có thể là lạm dụng.

**“Relevance cao nghĩa là được phép xử lý.”** Cần riêng authorization, purpose, điều kiện pháp lý/hợp đồng và kiểm soát vòng đời.

**“Chỉ cần dữ liệu mới nhất.”** Báo cáo lịch sử và tính toàn vẹn chứng từ có thể cần giá trị đúng **as-of** mốc phát sinh.

**“Đã tổng hợp nghĩa là ẩn danh.”** Nhóm nhỏ hoặc kết hợp các nguồn có thể tiết lộ thông tin cá nhân.

**“Mục tiêu tối thiểu hóa là ít dòng nhất.”** Cắt bỏ các trường hợp cần cho sự cố, hoàn tiền hoặc fairness làm quality giảm.

**“Một nhãn RELEVANT áp dụng cho toàn dataset.”** Relevance phụ thuộc purpose, consumer, time, granularity và từng phần của tài sản.

**“DLP không phát hiện PII tức là dữ liệu liên quan/an toàn.”** Detection có false negative; nó không quyết định sự cần thiết hay quyền xử lý.

**“Khi đã xóa nguồn thì không còn dữ liệu phải đánh giá.”** Cache, search index, export, event, backup và bản sao test có thể còn; restore cũ có thể tái tạo dữ liệu.

## 29. Case study: tối ưu dữ liệu cho giao vận, Finance và Analytics

**Bối cảnh giả định:** Một nền tảng có `orders`, `shipments`, `payments`, `support_tickets`, `analytics_events` và một warehouse. Hiện tại một job đêm xuất **toàn bộ Orders** vào kho analytics, gồm tên, điện thoại, địa chỉ, ghi chú, số tiền, payment reference và lịch sử giao hàng. Tất cả nhóm dùng chung dataset, chỉ che PII ở giao diện. Một số nguồn cập nhật event muộn; support dùng trạng thái cũ vì cache chưa đồng bộ. Đội phát triển đang đề xuất dùng toàn bộ bản sao production ở staging để test một lỗi tổng doanh thu.

### Nhiệm vụ của người học

1. Xác định **ba use case độc lập**: dispatch, payment reconciliation, revenue analytics; viết outcome và consumer cụ thể.
2. Lập **field–purpose matrix** cho ít nhất tám trường.
3. Chỉ ra những field **relevant nhưng không được phép mặc định** chia sẻ cho một người/tenant khác.
4. Đề xuất **row/time scope** cho từng use case và giải thích sự khác nhau giữa event time, accounting date và record update time.
5. Tạo schema **derived export** cho Finance và **aggregate** cho Analytics, không mang raw PII.
6. Thiết kế quality gate khi địa chỉ giao hàng đã cũ hoặc trạng thái thanh toán chưa đối soát.
7. Đề xuất cách xử lý delayed/duplicate events và nhãn/phiên bản nguồn.
8. Xác định data copies phải đánh giá: event, queue/DLQ, index, log, warehouse, export, backup, staging.
9. Xây tối thiểu sáu negative tests và bốn metric đo relevance.
10. Giải thích vì sao dữ liệu quá ít hoặc lọc sai cũng có thể làm thiếu giao dịch, giảm accuracy và khả năng phục hồi.

### Hướng giải tham khảo

| Use case | Input cần xét | Không nên chuyển mặc định |
| --- | --- | --- |
| **Dispatch** | Đơn được giao, trạng thái vận đơn, địa chỉ/liên hệ hiện hành cần cho giao hàng. | Tham chiếu thanh toán, ghi chú tài chính và toàn bộ khách hàng ngoài phạm vi. |
| **Reconciliation** | Invoice/payment reference, số tiền, tiền tệ, trạng thái và kỳ cần đối soát. | Địa chỉ giao hàng, số điện thoại và support note. |
| **Revenue analytics** | Accounting date, amount, currency, recognition status và scope được duyệt. | Danh sách danh tính, raw contact, payment token. |

**Quality gate:**

- Dispatch: xác minh địa chỉ và contact version hiện hành, đúng carrier/tenant, không nhầm billing address.
- Finance: xác minh trạng thái ghi nhận và tiền tệ; tránh cộng trùng event.
- Analytics: kiểm tra timezone, deduplication, định nghĩa kỳ và rủi ro nhóm nhỏ khi chia sẻ.
- Support: dùng trạng thái mới nhất cho xử lý hiện hành, có phân quyền ticket/record.
- Test: sinh synthetic orders/refunds với các trường hợp biên, không copy full production sang staging mặc định.

**Các metric:** out-of-scope record rate, excess-field exposure, freshness compliance, missing-required-field rate, source–derived drift, số bản copy raw PII ngoài mục đích. Một kết quả tốt phải vừa **giảm dữ liệu không liên quan** vừa **không bỏ sót dữ liệu cần cho hành động**.

**Câu hỏi nâng cao:** Nếu Finance cần kiểm tra một giao dịch bất thường, có phải toàn bộ giao dịch khác nên được cấp cho Finance cùng lúc? **Không.** Có thể mở **action drill-down đúng record và phạm vi** với quyền bổ sung nếu cần. Relevance ở một record không tự mở rộng sang toàn dataset.

## 30. Checklist review Data relevance trong hệ thống thực tế

- [ ] Mỗi use case có **purpose/outcome/consumer/decision** rõ, không chỉ tên nhóm.
- [ ] Đã phân biệt **relevance, accuracy, validity, completeness, timeliness, consistency và representativeness**.
- [ ] Mỗi field/record được xét theo **purpose, tenant/object scope, time, granularity, semantics và lineage**.
- [ ] Có ma trận **field–purpose–consumer**, chỉ rõ input bắt buộc và field không được gửi.
- [ ] Không thu thập field chỉ vì “có thể hữu ích sau này” nếu chưa đánh giá nhu cầu và điều kiện.
- [ ] API/query/export dùng **row filter và field projection/allowlist** tại backend.
- [ ] Nếu chỉ cần aggregate, không mặc định tạo bản raw record-level.
- [ ] **Relevance không tự cấp quyền**; còn phải kiểm tra actor, action, purpose, tenant, recipient và nghĩa vụ.
- [ ] Đã kiểm tra dữ liệu đủ **accuracy/freshness/completeness** cho hậu quả của quyết định.
- [ ] Có phân biệt event time, ingestion time, effective time và version khi cần.
- [ ] Dữ liệu lịch sử **as-of** được giữ đúng ngữ nghĩa, không ghi đè bằng current value tùy tiện.
- [ ] Tập lọc không bỏ sót status, exception hoặc nhóm quan trọng chỉ để giảm dung lượng.
- [ ] Dữ liệu phi cấu trúc được review cả **metadata, hidden content, attachment và bản dẫn xuất**.
- [ ] Consumer mới hoặc schema mới kích hoạt đánh giá lại relevance và quyền.
- [ ] Event, CDC, queue/DLQ, search/cache, warehouse và log không tự mang raw field ngoài nhu cầu.
- [ ] RAG/retrieval có permission filter; semantic similarity không thay authorization.
- [ ] Analytics/ML đánh giá feature timing, data leakage, proxy risk và mục đích sử dụng.
- [ ] Có quality gate cho scope, accuracy, timeliness, permissions và output.
- [ ] Metric đo đồng thời **dữ liệu thừa** và **dữ liệu cần nhưng thiếu**, không chỉ bytes giảm.
- [ ] Audit/observability không ghi raw PII hoặc secret chỉ để đo quality.
- [ ] Retention và xóa được quyết định theo purpose, nghĩa vụ và bản sao; không dựa vào một relevance score.
- [ ] Backup restore phải áp lại xóa, quyền và nhãn sau snapshot trước khi phục vụ.
- [ ] Dữ liệu test dùng synthetic theo mặc định, không copy raw production khi chỉ cần một trường hợp biên.
- [ ] Có owner/steward chịu trách nhiệm review định kỳ và khi mục đích/nguồn/người nhận thay đổi.

## 31. Tổng kết

**Data relevance** là câu hỏi về **sự phù hợp của dữ liệu với một mục đích, quyết định và ngữ cảnh cụ thể**. Nó bổ sung cho **accuracy** chứ không thay thế accuracy: thông tin có thể đúng nhưng không cần, hoặc rất cần nhưng không đủ tin cậy. Đánh giá đúng phải xét **field, record, dataset, time, granularity, semantics và lineage**, đồng thời xem **ai sử dụng, vì sao và dữ liệu đi tới đâu**.

Trong module phân loại và tối thiểu hóa dữ liệu, relevance giúp biến nguyên tắc “chỉ dùng dữ liệu cần thiết” thành quyết định có thể thực thi qua **inventory, data map, field–purpose matrix, query projection, event schema, export control, quality gate, masking, retention và xóa**. Tuy nhiên relevance **không thay lawful basis, quyền truy cập hoặc nghĩa vụ bảo vệ dữ liệu**, và giảm dữ liệu quá mức cũng không được phá độ đầy đủ, tính toàn vẹn và khả năng vận hành.

**Kết quả cần đạt không phải ít dữ liệu bằng mọi giá**, mà là **đúng dữ liệu cần thiết cho đúng mục đích, đúng người nhận, đúng thời điểm, với đủ chất lượng và không tạo ra các bản sao hoặc đường xử lý ngoài nhu cầu được phê duyệt**.

