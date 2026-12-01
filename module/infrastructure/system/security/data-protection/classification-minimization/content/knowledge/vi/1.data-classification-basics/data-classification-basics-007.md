# Phân loại theo tác động

Trong bảo vệ dữ liệu, cùng một trường thông tin có thể gây hậu quả rất khác nhau tùy mục đích sử dụng, số lượng bản ghi, người được tiếp cận và khả năng liên kết với dữ liệu khác. Một địa chỉ email công khai trên trang liên hệ khác với hàng trăm nghìn email khách hàng nằm trong cơ sở dữ liệu đơn hàng. Vì vậy, phân loại theo tác động (*impact-based data classification*) bắt đầu từ câu hỏi: **Nếu dữ liệu bị lộ, bị sửa sai, bị mất hoặc không thể sử dụng đúng lúc, ai sẽ chịu ảnh hưởng và ảnh hưởng nghiêm trọng đến mức nào?**

Bài học thuộc chương **Khái niệm phân loại** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, với phạm vi từ kiểm kê và gắn nhãn dữ liệu đến giới hạn thu thập, chia sẻ, masking, lưu giữ, xóa dữ liệu và bảo vệ những bản sao phát sinh trong suốt vòng đời.

Sau bài này, người học có thể:

- Nhận diện các loại tác động của sự cố dữ liệu đối với cá nhân, tổ chức và dịch vụ.
- Đánh giá riêng hậu quả về **bí mật (C)**, **toàn vẹn (I)** và **sẵn sàng (A)** trước khi quyết định nhãn phân loại.
- Thiết lập quy tắc gắn nhãn có lý do, có người chịu trách nhiệm, có thể kiểm tra lại.
- Chuyển kết quả phân loại thành yêu cầu về thu thập tối thiểu, quyền truy cập, chia sẻ, masking, retention, log, backup và dữ liệu kiểm thử.
- Nhận biết khi nào nhãn phải được đánh giá lại do thay đổi quy mô, mục đích hoặc ngữ cảnh xử lý.

## 1. Bản chất của phân loại theo tác động

Phân loại theo tác động là quá trình xác định **mức độ hậu quả tiềm tàng** nếu một tài sản dữ liệu gặp sự cố. Kết quả giúp tổ chức ưu tiên biện pháp bảo vệ tương xứng và đưa ra quyết định xử lý nhất quán.

Ví dụ, một bảng tổng hợp số lượng đơn hàng theo tháng có thể công bố sau khi kiểm tra rủi ro suy ra danh tính; nhưng bảng chi tiết chứa tên, số điện thoại, địa chỉ giao hàng và lịch sử mua sắm cần được giới hạn hơn vì việc tiết lộ có thể xâm phạm quyền riêng tư của nhiều người.

Ba câu hỏi nền tảng:

1. **Lộ dữ liệu:** Điều gì xảy ra nếu người không có quyền đọc hoặc sao chép dữ liệu?
2. **Sai lệch dữ liệu:** Điều gì xảy ra nếu dữ liệu bị sửa trái phép, sửa nhầm hoặc mất tính chính xác?
3. **Không sử dụng được dữ liệu:** Điều gì xảy ra nếu dữ liệu bị xóa, hỏng hoặc không truy cập được vào thời điểm cần thiết?

Đối tượng chịu tác động có thể là khách hàng, nhân viên, đối tác, người không trực tiếp dùng hệ thống, tổ chức vận hành hoặc cộng đồng. Đánh giá cần xét cả thiệt hại trực tiếp lẫn ảnh hưởng dây chuyền, ví dụ thông tin giao hàng bị thay đổi khiến đơn gửi sai người.

**Phân biệt ba khái niệm dễ nhầm:**

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Phân loại theo nội dung/độ nhạy cảm** | Dữ liệu này thuộc loại gì? | Thông tin định danh, tài chính, bí mật xác thực, nội dung công khai |
| **Phân loại theo tác động** | Sự cố với dữ liệu này gây hậu quả gì, nghiêm trọng đến đâu? | Lộ hàng loạt địa chỉ giao hàng có thể gây thiệt hại lớn cho khách hàng |
| **Đánh giá rủi ro** | Sự cố có khả năng xảy ra thế nào, với biện pháp hiện tại? | Tài khoản có quyền xuất toàn bộ dữ liệu bị tấn công qua phishing |

Mức tác động là **độ nghiêm trọng của hậu quả**, không phải xác suất xảy ra sự cố. Một kho dữ liệu được mã hóa tốt vẫn có thể có mức tác động tiềm tàng cao nếu khóa giải mã bị lộ. Không được hạ nhãn chỉ vì hệ thống hiện có biện pháp bảo vệ mạnh.

## 2. Xác định đúng đối tượng và bối cảnh đánh giá

Không thể gắn nhãn đáng tin cậy chỉ từ tên cột như *email*, *id*, *address* hay *amount*. Trước khi đánh giá, cần mô tả tối thiểu:

- **Tài sản dữ liệu:** trường, bảng, tập dữ liệu, báo cáo, tệp xuất, hàng đợi sự kiện, log hoặc bản sao lưu.
- **Chủ thể và phạm vi:** dữ liệu của ai; một người hay hàng triệu người; có bao gồm nhóm dễ bị tổn thương không.
- **Mục đích xử lý:** phục vụ giao hàng, hỗ trợ khách hàng, đối soát, phân tích tổng hợp hay mục đích khác.
- **Nơi tồn tại và luồng đi:** cơ sở dữ liệu vận hành, cache, máy người dùng, bên thứ ba, môi trường thử nghiệm, log, backup.
- **Khả năng liên kết:** có thể ghép với bảng khác, tra cứu định danh hoặc tái nhận diện cá nhân hay không.
- **Vòng đời:** dữ liệu còn cần để thực hiện mục đích không; khi nào hết hạn; phải giữ lại vì nghĩa vụ nào.

Hai lưu ý quan trọng:

1. **Khả năng nhận diện phụ thuộc vào ngữ cảnh.** Một mã khách hàng nhìn riêng có vẻ vô nghĩa nhưng trở thành dữ liệu định danh khi có bảng ánh xạ. Mã hóa, băm hoặc thay tên bằng mã giả không tự động biến dữ liệu thành vô danh.
2. **Bản sao giữ nguyên rủi ro gốc cho đến khi chứng minh được điều ngược lại.** CSV xuất từ dữ liệu sản xuất, bản sao lưu, snapshot, log ghi giá trị nhạy cảm và tập dữ liệu dùng để debug cần được xem xét như những tài sản dữ liệu độc lập.

Khi phân loại ở mức trường, bảng hoặc hệ thống, phải nêu rõ đơn vị đang xét. Nhãn của một trường không thể tự động mô tả đầy đủ yêu cầu sẵn sàng của cả dịch vụ; ngược lại, bảng chứa một trường rất nhạy cảm cần kiểm soát sao cho không để trường đó bị truy xuất thông qua kênh có nhãn thấp hơn.

## 3. Các chiều tác động cần xem xét

Có thể dùng ba chiều **Confidentiality – Integrity – Availability (CIA)** làm khung khởi đầu.

| Chiều | Sự cố cần giả định | Hệ quả cần phân tích |
|---|---|---|
| **C — Bí mật** | Người không có quyền xem, sao chép, chia sẻ hoặc suy ra dữ liệu | Xâm phạm riêng tư; lộ bí mật kinh doanh; gian lận; bị lợi dụng để nhắm mục tiêu |
| **I — Toàn vẹn** | Dữ liệu bị sửa, thêm, xóa hoặc tính toán sai | Giao hàng nhầm; quyết định sai; sai số tiền; mất bằng chứng; gây hại cho người dùng |
| **A — Sẵn sàng** | Dữ liệu bị mất, không đọc được hoặc truy cập chậm hơn mức chấp nhận | Dừng nghiệp vụ; không thể khôi phục giao dịch; gián đoạn chăm sóc khách hàng |

Bên trong mỗi chiều, cần phân tích nhiều dạng hậu quả:

- **Đối với cá nhân:** mất quyền kiểm soát thông tin, bị quấy rối, lừa đảo, thiệt hại tài chính hoặc an toàn.
- **Đối với nghiệp vụ:** sai quyết định, gián đoạn hoạt động, mất doanh thu hoặc tốn chi phí khắc phục.
- **Đối với pháp lý và hợp đồng:** vi phạm nghĩa vụ bảo mật, nghĩa vụ đối với dữ liệu cá nhân hoặc thỏa thuận với đối tác.
- **Đối với uy tín và niềm tin:** khách hàng, đối tác không còn tin tưởng vào cách dữ liệu được xử lý.
- **Đối với khả năng khôi phục:** không có bản gốc đáng tin cậy, không thể hoàn nguyên hoặc chứng minh chính xác điều đã xảy ra.

Các hậu quả trên không cần cộng thành một con số giả chính xác. Chúng là **tiêu chí giải thích** tại sao một chiều C, I hoặc A được đánh giá thấp, vừa hay cao. Khi nghĩa vụ pháp lý, hợp đồng hoặc quy định nội bộ đặt mức kiểm soát tối thiểu, người đánh giá phải đáp ứng yêu cầu đó ngay cả khi ước lượng tác động vận hành thấp.

### Ví dụ: cùng là dữ liệu công khai nhưng tác động khác nhau

Danh sách giá được chủ cửa hàng công bố có tác động **bí mật thấp** vì mọi người được phép xem. Tuy nhiên, nếu kẻ tấn công sửa giá từ 2.000.000 đồng thành 20.000 đồng, tác động **toàn vẹn có thể cao**. Nhãn công khai đối với khả năng đọc **không có nghĩa** là cho phép bất kỳ ai chỉnh sửa.

Tương tự, tài liệu hướng dẫn công khai có thể chịu hậu quả lớn nếu bị sửa để đưa ra chỉ dẫn nguy hiểm. Vì vậy, luôn giữ riêng đánh giá C, I và A trong hồ sơ, kể cả khi hệ thống dùng thêm một nhãn tổng hợp.

## 4. Thang mức tác động và quy tắc gắn nhãn

Một mô hình thực hành dễ áp dụng có bốn mức. **Tên mức và ví dụ dưới đây là chính sách minh họa**, cần được tổ chức hiệu chỉnh theo pháp luật, hợp đồng, quy mô hoạt động và mức chịu đựng tác động của mình.

| Mức minh họa | Tiêu chí hậu quả khi gặp sự cố | Ví dụ thường gặp |
|---|---|---|
| **T0 — Thấp / Công khai** | Hậu quả không đáng kể đối với chiều đang xét, hoặc dữ liệu đã được cho phép công bố | Nội dung quảng bá đã duyệt; số liệu tổng hợp đã kiểm tra điều kiện công bố |
| **T1 — Nhẹ / Nội bộ** | Bất tiện hoặc gián đoạn nhỏ, xử lý được trong quy trình thường ngày; ít ảnh hưởng đến cá nhân | Tài liệu vận hành không chứa bí mật; kế hoạch họp nội bộ thông thường |
| **T2 — Đáng kể / Mật** | Có thể gây tổn hại đáng kể tới quyền riêng tư, quyết định nghiệp vụ, tài chính hoặc nghĩa vụ hợp đồng | Hồ sơ liên hệ khách hàng; báo cáo doanh thu chi tiết chưa công bố |
| **T3 — Nghiêm trọng / Hạn chế nghiêm ngặt** | Có thể gây thiệt hại lớn, lan rộng, khó khôi phục hoặc ảnh hưởng đặc biệt nghiêm trọng đến cá nhân/tổ chức | Kho dữ liệu định danh lớn; khóa xác thực có đặc quyền; dữ liệu mà sửa sai có thể gây hậu quả nghiêm trọng |

**Không bắt buộc mọi tổ chức phải có đúng bốn nhãn.** Một tổ chức có thể chọn ba mức thấp–vừa–cao, hoặc dùng các nhãn pháp lý riêng. Điều quan trọng là mỗi mức phải có mô tả hậu quả, ví dụ kiểm chứng và yêu cầu xử lý rõ ràng.

Với mỗi tài sản dữ liệu, ghi riêng **C, I, A**, rồi xác định mức kiểm soát tổng hợp. Cách thận trọng thường dùng là lấy mức cao nhất trong các chiều và trong các nghĩa vụ tối thiểu liên quan:

> Mức tổng hợp = mức cao nhất của C, I, A và yêu cầu tối thiểu bắt buộc.

Quy tắc này giúp không bỏ sót chiều ảnh hưởng nghiêm trọng. Tuy nhiên, **không thay thế các kiểm soát riêng theo chiều**: dữ liệu được phép xem công khai vẫn có thể yêu cầu kiểm soát sửa đổi rất chặt; dịch vụ ít bí mật có thể cần tính sẵn sàng cao.

### Khi nào nâng mức?

Cần xem xét nâng mức nếu xuất hiện một hoặc nhiều điều kiện sau:

- Số người, số bản ghi, mức độ chi tiết hoặc thời gian bao phủ tăng mạnh.
- Nhiều trường kết hợp có thể tiết lộ hành vi, định danh hoặc thông tin mới nhạy cảm.
- Quyền truy cập mở rộng đến đối tác hoặc khu vực không nằm trong mục đích ban đầu.
- Dữ liệu được dùng để ra quyết định có ảnh hưởng lớn hơn.
- Khả năng phục hồi giảm; dữ liệu không có nguồn đối chiếu đáng tin cậy.
- Có nghĩa vụ pháp lý, hợp đồng hoặc chính sách nội bộ yêu cầu bảo vệ cao hơn.

Nếu thiếu bằng chứng để đánh giá, ghi **chưa xác định**, áp dụng biện pháp bảo vệ tạm thời phù hợp và chuyển người chịu trách nhiệm xem xét. Không tự hạ nhãn thành “nội bộ” chỉ vì chưa thấy hậu quả.

## 5. Quy trình phân loại theo tác động

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản và nơi lưu dữ liệu"] --> B["Ghi mục đích, chủ thể, luồng chia sẻ"]
    B --> C["Dựng kịch bản lộ / sai lệch / không sẵn sàng"]
    C --> D["Đánh giá tác động C, I, A"]
    D --> E["Áp nghĩa vụ và ngưỡng tối thiểu"]
    E --> F["Gắn nhãn, nêu lý do, xác định người duyệt"]
    F --> G["Triển khai kiểm soát và ghi vào danh mục"]
    G --> H["Rà soát khi có thay đổi và theo chu kỳ"]
    H --> B
~~~>

**Bước 1 — Kiểm kê.** Ghi tên tài sản, hệ thống chứa, nguồn tạo, người sở hữu nghiệp vụ, bên xử lý, trường dữ liệu chính, bản sao và nơi xuất dữ liệu. Không bỏ qua API response, file download, log, cache, công cụ phân tích, môi trường phát triển và bản backup.

**Bước 2 — Xác định mục đích.** Nêu nghiệp vụ thực sự cần dữ liệu và ai được dùng vào mục đích ấy. Kiểm tra liệu có trường đang thu thập chỉ vì “sau này có thể cần”. Dữ liệu không có mục đích rõ ràng cần được đề xuất bỏ hoặc tạm ngừng thu thập trong khi chờ quyết định.

**Bước 3 — Mô tả kịch bản sự cố.** Với từng chiều C/I/A, giả định sự cố có thể xảy ra và truy vết hậu quả hợp lý. Ví dụ: một nhân viên hỗ trợ có quyền xuất tất cả số điện thoại; hệ thống gửi sai địa chỉ; không thể tra cứu trạng thái đơn hàng trong thời gian cao điểm.

**Bước 4 — Xếp mức tác động.** Chỉ rõ đối tượng, quy mô, mức độ tổn hại, khả năng phát hiện và khắc phục. Các mốc định lượng, nếu có, phải được chính sách nội bộ định nghĩa trước; không dùng ngưỡng bịa ra như một chuẩn pháp lý chung.

**Bước 5 — Áp yêu cầu tối thiểu.** Kiểm tra nghĩa vụ liên quan đến dữ liệu cá nhân, bí mật hợp đồng, dữ liệu tài chính, hồ sơ phải bảo tồn và yêu cầu ngành. Nghĩa vụ giữ lại và nghĩa vụ xóa có thể cùng tồn tại đối với các tập dữ liệu hoặc mục đích khác nhau; cần xử lý theo căn cứ và phạm vi cụ thể.

**Bước 6 — Gắn nhãn và phê duyệt.** Ghi rõ căn cứ xếp mức, người đề xuất, người duyệt, thời điểm, chu kỳ rà soát và các yêu cầu kiểm soát. Chủ sở hữu nghiệp vụ chịu trách nhiệm xác định giá trị và tác động; nhóm bảo mật/riêng tư giúp kiểm tra tiêu chí và biện pháp bảo vệ.

**Bước 7 — Thực thi và rà soát.** Áp nhãn lên danh mục dữ liệu và luồng xử lý thực tế; kiểm tra quyền đọc, xuất, chia sẻ, lưu giữ và xóa. Khi thay đổi mục đích, tích hợp mới hoặc phát hiện rủi ro liên kết, đánh giá lại thay vì giữ nhãn cũ vô thời hạn.

### Mẫu biên bản quyết định ngắn

| Trường | Cần ghi |
|---|---|
| Tài sản / phiên bản | Tên bảng, báo cáo hoặc luồng dữ liệu và ngày đánh giá |
| Mục đích được phép | Chức năng nghiệp vụ và người dùng hợp lệ |
| Chủ thể / quy mô | Ai bị ảnh hưởng, số lượng và độ chi tiết |
| C / I / A | Mức tác động từng chiều kèm tình huống minh họa |
| Nghĩa vụ / ngoại lệ | Chính sách, hợp đồng, yêu cầu pháp lý cần áp dụng |
| Nhãn tổng hợp | Mức bảo vệ đã chọn và lý do |
| Chủ sở hữu / người duyệt | Người chịu trách nhiệm và ngày xem xét lại |
| Kiểm soát | Truy cập, thu thập tối thiểu, masking, chia sẻ, lưu giữ, log, backup, test |

## 6. Ví dụ thực tế: hệ thống đặt hàng

Giả sử một nền tảng bán hàng quản lý người mua, đơn hàng và giao hàng. Bảng sau dùng bốn nhãn minh họa ở phần 4. Điểm C/I/A là **đánh giá cho từng tình huống nêu rõ**, không phải mức mặc định của mọi sản phẩm bán hàng.

| Tài sản và ngữ cảnh | C | I | A | Nhãn tổng hợp gợi ý và lý do |
|---|---|---|---|---|
| Nội dung khuyến mãi đã được duyệt để đăng công khai | T0 | T1 | T1 | **T1** nếu cần kiểm soát sửa nội dung và duy trì xuất bản; quyền đọc vẫn công khai |
| Lịch họp nhóm không chứa thông tin nhạy cảm | T1 | T1 | T1 | **T1 — Nội bộ**, chủ yếu giới hạn chia sẻ |
| Tên, email, số điện thoại của khách trong từng đơn | T2 | T2 | T1 | **T2 — Mật**, vì lộ thông tin hoặc giao nhầm người có thể gây hại |
| Toàn bộ hồ sơ giao hàng của nhiều khách hàng tại một nơi | T3 | T3 | T2 | **T3 — Hạn chế nghiêm ngặt**, do quy mô lộ lọt và khả năng gây sai lệch hàng loạt |
| Khóa API cho phép đọc/xuất dữ liệu khách hàng diện rộng | T3 | T3 | T2 | **T3**, vì bị lộ có thể mở đường tới dữ liệu và thao tác khác |
| Log chứa mã khách, IP, thông tin sự kiện đã lọc bí mật | T2 | T2 | T1 | **T2**, vì vẫn có thể liên kết đến cá nhân và cần giữ tính chính xác phục vụ điều tra |
| Bản backup của toàn bộ cơ sở dữ liệu khách hàng | T3 | T3 | T2 | **T3**, kể cả khi được mã hóa, do nội dung và quy mô vẫn như dữ liệu gốc |
| Số đơn theo tháng đã tổng hợp, kiểm tra khả năng suy ngược | T0 | T1 | T1 | **T1** đối với toàn vẹn/vận hành; **có thể công bố** dữ liệu tổng hợp theo quy trình duyệt |

Ở ví dụ cuối, **quyền công bố** và **mức cần bảo vệ tính toàn vẹn** là hai thuộc tính khác nhau. Có thể mở quyền đọc cho mọi người nhưng vẫn giới hạn người sửa báo cáo.

### Diễn giải một quyết định

Xét bảng *delivery_profiles* gồm 120.000 khách, mỗi dòng có tên, điện thoại, địa chỉ và các đơn từng giao.

- **C = T3:** nếu xuất toàn bộ bảng trái phép, nhiều người có thể mất quyền kiểm soát thông tin liên hệ và lịch sử giao hàng.
- **I = T3:** thay đổi hàng loạt địa chỉ hoặc ánh xạ khách–đơn có thể gây giao sai diện rộng, thiệt hại và khiếu nại.
- **A = T2:** ngừng truy cập có thể làm chậm giao hàng; nếu dịch vụ có phương án dự phòng hợp lệ, tác động có thể được khống chế ở mức đáng kể.
- **Mức tổng hợp = T3:** giới hạn quyền truy cập và trích xuất, theo dõi sử dụng bất thường, mã hóa thích hợp, không đưa dữ liệu thật vào test.
- **Tối thiểu hóa:** chỉ lưu những thuộc tính cần cho giao hàng và nghĩa vụ liên quan; xóa hoặc tách dữ liệu hết mục đích khi được phép.

Nếu chỉ trích một bản ghi để hỗ trợ đơn hiện tại, tác động về quy mô của **bản trích riêng** có thể thấp hơn tập gốc, nhưng vẫn phải kiểm tra những thuộc tính và đường liên kết còn tồn tại. Không được dùng nhãn của bản trích để hạ nhãn cơ sở dữ liệu nguồn.

## 7. Chuyển nhãn phân loại thành biện pháp xử lý

Nhãn chỉ có ích khi điều khiển được hành vi của hệ thống và con người. Bảng sau là **định hướng kiểm soát**, không phải danh sách đủ cho mọi nghĩa vụ hoặc thay thế thiết kế an ninh cụ thể.

| Hoạt động | T0/T1 — tác động thấp | T2 — tác động đáng kể | T3 — tác động nghiêm trọng |
|---|---|---|---|
| **Thu thập** | Chỉ lấy trường phục vụ mục đích | Rà soát từng trường định danh và phạm vi sử dụng | Có phê duyệt rõ, ưu tiên không thu thập hoặc tách khỏi luồng chung nếu không cần |
| **Truy cập** | Quyền phù hợp đối tượng; quyền sửa có kiểm soát | Theo vai trò, ít quyền nhất, rà soát quyền định kỳ | Cấp quyền rất giới hạn, có xác thực mạnh, giám sát thao tác và xuất dữ liệu |
| **Hiển thị / xuất** | Theo quyền công bố | Ẩn bớt trường, giới hạn tìm kiếm/xuất | Tránh xuất hàng loạt; phê duyệt theo mục đích, lọc trường và kiểm soát nơi nhận |
| **Lưu trữ / truyền** | Bảo vệ theo bối cảnh ứng dụng | Mã hóa phù hợp, quản lý khóa và phân quyền | Tách phạm vi truy cập, quản lý khóa chặt, bảo vệ bản sao và theo dõi hành vi |
| **Log / quan sát** | Không ghi bí mật ngoài nhu cầu | Ghi mã tham chiếu, lọc giá trị cá nhân | Chặn secrets và payload nhạy cảm từ nguồn; quản lý truy cập log chặt |
| **Test / phân tích** | Dùng dữ liệu công khai đã được phép | Ưu tiên tổng hợp, giả lập hoặc khử định danh được kiểm chứng | Dùng dữ liệu tổng hợp/giả lập; ngoại lệ sử dụng dữ liệu thật phải được đánh giá và phê duyệt |
| **Retention / xóa** | Thời hạn theo mục đích | Định nghĩa hạn giữ và quy trình xóa các bản sao | Kiểm soát hạn giữ, ngoại lệ pháp lý, hủy/khóa truy cập backup và ghi nhận thực thi |

### 7.1. Masking không thay cho phân quyền

Ví dụ, giao diện hỗ trợ khách hàng chỉ cần xác nhận số cuối điện thoại để đối chiếu:

~~~text
Số điện thoại gốc (chỉ lưu khi có căn cứ): 0901234567
Hiển thị cho nhân viên hỗ trợ:        ******4567
Ghi log hoạt động:                    customer_ref=usr_83a...
~~~

Masking ở giao diện giảm lộ thông tin khi hiển thị, nhưng dữ liệu gốc vẫn cần phân quyền ở API, cơ sở dữ liệu và công cụ xuất. Nếu API trả nguyên số điện thoại rồi giao diện mới che, người xem có thể vẫn đọc được dữ liệu trong phản hồi mạng. Nên giảm dữ liệu ngay tại nguồn trả về nếu vai trò không cần giá trị đầy đủ.

Phân biệt:

- **Masking:** che một phần hoặc toàn bộ giá trị khi hiển thị.
- **Pseudonymization (giả danh):** thay định danh bằng mã có khả năng liên kết lại thông qua khóa hoặc bảng ánh xạ; vẫn có thể là dữ liệu liên quan đến cá nhân.
- **Anonymization (ẩn danh thực chất):** xử lý để không thể nhận diện lại theo các khả năng hợp lý trong ngữ cảnh xét; phải đánh giá rủi ro suy ngược và dữ liệu liên kết.
- **Mã hóa:** bảo vệ bí mật khi lưu/truyền với khóa thích hợp; dữ liệu sau giải mã vẫn cần chính sách truy cập và vòng đời.

### 7.2. Tối thiểu hóa theo mục đích

Trước khi thu thập, hỏi: trường này phục vụ hành động cụ thể nào; có thể tính từ dữ liệu ít nhạy cảm hơn không; có cần lưu lâu dài không; có cần gửi sang bên thứ ba không?

Ví dụ, báo cáo xu hướng đơn hàng chỉ cần số đơn theo ngày và nhóm sản phẩm. Không nên gửi tên, số điện thoại và địa chỉ cho hệ thống phân tích chỉ để tính tổng. Nếu nhóm người quá nhỏ khiến báo cáo bị suy ra cá nhân, cần gộp nhóm hoặc áp dụng biện pháp giảm rủi ro khác trước khi công bố.

**Nguyên tắc:** dữ liệu không cần cho mục đích hợp lệ thì việc mã hóa tốt cũng không tạo ra lý do để tiếp tục thu thập.

### 7.3. Retention, xóa và bản sao

Thời hạn giữ cần xuất phát từ mục đích và nghĩa vụ thực tế, không quyết định chỉ bởi mức T0–T3. Dữ liệu T3 không mặc nhiên có thời hạn giữ ngắn nhất; có hồ sơ cần giữ theo nghĩa vụ, nhưng phải hạn chế mục đích và quyền truy cập trong thời gian đó.

Khi hết hạn:

1. Ngừng sử dụng cho mục đích đã kết thúc.
2. Xóa hoặc xử lý theo quy tắc giữ lại hợp lệ tại kho chính, cache, file xuất, hệ thống phân tích và bên nhận dữ liệu thuộc phạm vi quản lý.
3. Với backup khó xóa từng bản ghi, xác định chu kỳ hết hạn/luân chuyển, hạn chế phục hồi và bảo đảm yêu cầu xóa được áp lại sau khi restore nếu cần.
4. Ghi lại kết quả hoặc lý do ngoại lệ, không để bản sao phục hồi vô tình mở lại dữ liệu đã đến hạn xóa.

**Không nên đưa dữ liệu T2/T3 từ production sang môi trường dev/test** bằng thao tác copy thông thường. Dùng dữ liệu giả lập, dữ liệu tổng hợp hoặc bộ dữ liệu đã xử lý và đánh giá tái nhận diện; nếu buộc dùng dữ liệu thật, phải áp kiểm soát tương xứng và có chấp thuận phù hợp.

## 8. Lưu chính sách dưới dạng có thể kiểm tra

Dưới đây là ví dụ cấu hình minh họa cho một tài sản dữ liệu. Đây **không phải** file YAML thông tin bài học; tên trường, nhãn và giá trị retention cần được tổ chức tự định nghĩa và phê duyệt.

~~~yaml
asset: orders.delivery_profiles
owner: delivery-operations
purpose:
  - fulfill_customer_delivery
data_subjects: customers
fields:
  - customer_reference
  - recipient_name
  - recipient_phone
  - shipping_address
impact:
  confidentiality: T3
  integrity: T3
  availability: T2
classification: T3
rationale:
  - large_scale_personal_contact_data
  - incorrect_address_can_cause_misdelivery
handling:
  approved_roles:
    - delivery_service
    - authorized_support
  export: approval_required
  display: minimum_fields_for_task
  logs: reference_ids_only
  test_data: synthetic
  encryption: required
  sharing: approved_delivery_partners_only
retention:
  rule: "Theo thời hạn nghiệp vụ và nghĩa vụ được phê duyệt"
  deletion_scope:
    - primary_store
    - exports
    - caches
    - downstream_processors
    - backups_on_defined_rotation
review:
  on_change:
    - purpose
    - record_volume
    - sharing_scope
    - fields
  owner_approval: required
~~~

Một hệ thống thực tế có thể ánh xạ cấu hình này vào data catalog, chính sách quyền truy cập, kiểm soát xuất, bộ lọc log và công việc xóa dữ liệu. Định nghĩa chính sách phải có phiên bản, ngày hiệu lực và đầu mối chịu trách nhiệm; **khai báo YAML một mình không bảo đảm kiểm soát đã được thực thi**.

Đối với hệ thống có nhiều nhãn, tránh chỉ gắn nhãn ở mức cơ sở dữ liệu nếu các trường có độ nhạy cảm rất khác nhau. Có thể kết hợp nhãn cấp trường, cấp bảng và cấp bản xuất để phục vụ các quyền sử dụng cụ thể.

## 9. Tình huống luyện tập đánh giá

### Tình huống A — Dữ liệu tổng hợp có thật sự công khai?

Đội marketing muốn chia sẻ số đơn theo quận và khoảng tuổi. Một quận có duy nhất một người mua thuộc khoảng tuổi được chọn. Dù không có tên hoặc email trong bảng, người ngoài có thể kết hợp thông tin công khai để suy ra người mua.

**Cách phân tích:** đánh giá C dựa trên khả năng tái nhận diện; kiểm tra số lượng trong từng nhóm, dữ liệu phụ và người nhận; gộp nhóm hoặc không công bố ô có rủi ro. Sau khi biến đổi, đánh giá lại **tập dữ liệu đầu ra** trước khi cho phép công khai.

### Tình huống B — Một thay đổi nhỏ gây tác động lớn

Bảng tỷ giá dùng để tính số tiền thanh toán không chứa thông tin cá nhân. Nếu ai đó chỉnh sửa tỷ giá, hàng nghìn giao dịch có thể được tính sai.

**Cách phân tích:** C có thể thấp, I rất cao, A tùy yêu cầu liên tục. Dù dữ liệu có thể được đọc công khai, quyền ghi phải được kiểm soát, có phê duyệt, đối chiếu nguồn và khả năng hoàn nguyên.

### Tình huống C — Bản backup có nhãn thấp hơn không?

Bản backup của kho hồ sơ khách hàng được mã hóa và nằm tại nhà cung cấp lưu trữ khác.

**Cách phân tích:** biện pháp mã hóa làm giảm khả năng khai thác nếu xảy ra một sự cố nhất định, nhưng bản backup vẫn chứa nội dung và quy mô như nguồn. Giữ mức tác động tương ứng, bảo vệ khóa, quyền tải xuống, vị trí lưu, lịch xóa và quy trình phục hồi. Nếu restore sang test, phải áp lại yêu cầu tương xứng.

### Tình huống D — Log lỗi có vô hại không?

Lập trình viên thêm ghi log toàn bộ request khi API trả lỗi. Request đôi khi mang địa chỉ, số điện thoại hoặc token phiên.

**Cách phân tích:** log mới có thể trở thành kho dữ liệu T2/T3 hoặc tạo đường truy cập vào hệ thống. Sửa nguồn log để lọc hoặc loại bỏ trường, hạn chế truy cập các log đã tồn tại, xác định phạm vi dữ liệu ghi nhầm và xử lý theo quy trình sự cố.

## 10. Sai lầm phổ biến và cách tránh

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Gắn mức chỉ theo tên trường dữ liệu | Không xét quy mô, khả năng liên kết và mục đích | Đánh giá tài sản trong ngữ cảnh sử dụng thực tế |
| Đồng nhất “công khai” với “không cần bảo vệ” | Bỏ qua tác động toàn vẹn/sẵn sàng | Ghi riêng C, I và A; tách quyền đọc với quyền sửa |
| Dùng xác suất rủi ro để hạ mức tác động | Che khuất hậu quả khi biện pháp bảo vệ thất bại | Phân loại hậu quả trước, đánh giá xác suất và hiệu quả kiểm soát sau |
| Cho rằng mã hóa hoặc masking biến dữ liệu thành vô hại | Bản gốc, khóa và luồng truy cập vẫn tồn tại | Kiểm soát cả lưu trữ, giải mã, hiển thị, API và xuất dữ liệu |
| Không phân loại log, file xuất và backup | Rò rỉ qua bản sao ít được giám sát | Đưa mọi bản sao và luồng phát sinh vào kiểm kê |
| Giữ dữ liệu vô hạn vì “đang lưu an toàn” | Tăng quy mô và thời gian phơi nhiễm | Đặt thời hạn dựa trên mục đích và nghĩa vụ, kiểm soát xóa |
| Sao chép dữ liệu thật sang test | Mở rộng quyền truy cập không cần thiết | Dùng dữ liệu giả lập; kiểm soát ngoại lệ dùng dữ liệu thật |
| Gắn nhãn một lần rồi bỏ đó | Nhãn không phản ánh cách sử dụng mới | Rà soát theo sự kiện thay đổi và định kỳ |
| Mọi thứ đều mang mức cao nhất mà không giải thích | Khó ưu tiên bảo vệ và hạn chế sử dụng không cần thiết | Định nghĩa tiêu chí hậu quả, ghi lý do và xử lý theo chiều tác động |

## 11. Tiêu chí hoàn thành một quyết định phân loại

Một quyết định phân loại có thể được xem là **đủ căn cứ để triển khai** khi người khác trả lời được các câu hỏi sau mà không phải đoán:

- Tài sản nào được phân loại, có bao gồm các bản sao và luồng dữ liệu liên quan không?
- Ai hoặc hoạt động nào sẽ chịu tác động khi dữ liệu bị lộ, sửa sai hoặc không sử dụng được?
- Vì sao C, I và A được gán các mức đã chọn; dữ kiện và giả định nào được dùng?
- Có yêu cầu bắt buộc nào đặt mức bảo vệ tối thiểu cao hơn không?
- Những trường nào thực sự cần thu thập, hiển thị, chia sẻ và lưu giữ theo mục đích?
- Biện pháp nào áp dụng ở API, kho lưu, quyền xuất, log, backup, test và quy trình xóa?
- Ai phê duyệt, khi nào phải rà soát lại, và làm sao kiểm tra chính sách đã được thực thi?

Có thể kiểm chứng bằng những trường hợp cụ thể: tài khoản hỗ trợ chỉ xem số điện thoại đã che; API không trả thêm trường ngoài nhu cầu; log không chứa token; file export giữ nhãn và phạm vi truy cập phù hợp; backup hết hạn theo lịch đã phê duyệt; dữ liệu đã đến hạn xóa không tái xuất hiện sau restore.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Một tài liệu hướng dẫn được công bố cho tất cả khách hàng nhưng nếu bị chỉnh sửa có thể khiến người dùng thực hiện thao tác gây mất dữ liệu. Có nên xếp toàn bộ tác động là thấp chỉ vì tài liệu công khai?

**Gợi ý:** Không. C có thể thấp, nhưng I có thể cao. Quyền đọc công khai không kéo theo quyền sửa công khai.

**Câu 2.** Tập dữ liệu chứa mã khách hàng thay cho tên có chắc chắn được coi là dữ liệu vô danh và được đưa vào môi trường test không?

**Gợi ý:** Chưa chắc. Cần xét bảng ánh xạ, thông tin phụ, khả năng liên kết và bối cảnh nhận diện; ưu tiên dữ liệu giả lập.

**Câu 3.** Một kho dữ liệu T3 đã được mã hóa khi lưu, vậy có được đổi nhãn thành T1 không?

**Gợi ý:** Không chỉ vì có mã hóa. Nhãn phản ánh hậu quả tiềm tàng; mã hóa là kiểm soát giúp giảm rủi ro, không xóa bỏ giá trị nhạy cảm của nội dung.

**Câu 4.** Nếu một bản báo cáo tổng hợp không còn khả năng nhận diện khách hàng và được phê duyệt công khai, có cần xem xét tính toàn vẹn không?

**Gợi ý:** Có. Báo cáo vẫn cần được bảo vệ khỏi sửa đổi gây hiểu sai, ngay cả khi mọi người được phép đọc.

**Câu 5.** Khi thêm tính năng chia sẻ dữ liệu cho đối tác giao hàng, đánh giá nào cần cập nhật?

**Gợi ý:** Mục đích và phạm vi chia sẻ, bên nhận, trường bắt buộc, khả năng liên kết, C/I/A, nghĩa vụ hợp đồng, quyền truy cập, retention và khả năng xóa tại phía nhận.

---

**Điểm cần ghi nhớ:** Phân loại theo tác động yêu cầu mô tả **hậu quả trong ngữ cảnh** và giữ riêng ba chiều bí mật, toàn vẹn, sẵn sàng. Nhãn được chọn phải dẫn tới những quyết định cụ thể về thu thập ít hơn, dùng đúng mục đích, giới hạn người nhận, bảo vệ các bản sao, lưu giữ có thời hạn và xóa đúng phạm vi. Một nhãn chỉ có giá trị khi có lý do, người chịu trách nhiệm và cơ chế kiểm tra lại.
