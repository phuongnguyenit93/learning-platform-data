# Purpose statement

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **purpose statement (phát biểu mục đích xử lý dữ liệu)** và vì sao một mục đích rõ ràng là đầu vào để phân loại, tối thiểu hóa, chia sẻ, retention và xóa dữ liệu.
- Phân biệt **mục đích xử lý** với **thao tác kỹ thuật**, **căn cứ xử lý theo pháp luật áp dụng**, **thông báo quyền riêng tư** và **sự đồng ý**.
- Viết purpose statement cụ thể, đủ để trả lời ai được xử lý dữ liệu nào, nhằm kết quả gì, trong phạm vi và thời gian nào.
- Liên kết một mục đích với các trường dữ liệu, luồng xử lý, hệ thống, bên nhận, nhãn nhạy cảm, điều kiện truy cập và chính sách vòng đời.
- Rà soát yêu cầu bổ sung tính năng hoặc tái sử dụng dữ liệu, phát hiện *purpose creep* và thiết kế quy trình quản trị thay đổi mục đích.
- Thực hành sửa các phát biểu mơ hồ thành mục đích có thể kiểm chứng qua ví dụ về đơn hàng, giao hàng, hỗ trợ khách hàng và phân tích.

## 1. Purpose statement là gì?

**Purpose statement** là mô tả rõ ràng, cụ thể về **lý do dữ liệu được thu thập, sử dụng, lưu trữ, chia sẻ hoặc xử lý** nhằm đạt một kết quả nghiệp vụ đã xác định. Trong quản trị bảo vệ dữ liệu, phát biểu mục đích phải đủ cụ thể để một người xem xét có thể quyết định **dữ liệu nào cần thiết, hành động nào phù hợp và hành động nào đi ra ngoài mục đích**.

Ví dụ, một cửa hàng trực tuyến yêu cầu địa chỉ người mua. Phát biểu:

> “Thu thập và sử dụng tên người nhận, số liên lạc và địa chỉ giao hàng để tổ chức vận chuyển và thông báo tiến độ cho những đơn hàng mà khách đã đặt.”

cho phép kiểm tra nhiều quyết định: có cần ngày sinh để giao hàng không; có được chuyển toàn bộ lịch sử mua hàng cho đối tác không; khi đơn kết thúc thì dữ liệu giao hàng cần giữ đến khi nào; có nên ghi địa chỉ vào log lỗi không. Ngược lại, “thu thập dữ liệu để phục vụ hoạt động kinh doanh” quá rộng để trả lời các câu hỏi ấy.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, purpose statement là điểm nối giữa **data inventory**, **data classification**, **data minimization**, **masking**, **giới hạn chia sẻ**, **retention**, **xóa dữ liệu** và bảo vệ bản sao, log, môi trường kiểm thử. Mục đích đúng giúp xác định dữ liệu *nên tồn tại và được sử dụng ở đâu* trước khi chọn biện pháp bảo vệ.

### 1.1. Purpose statement là một ràng buộc thiết kế

Một bản ghi inventory có thể nói: `customer.phone` nằm trong PostgreSQL và được đồng bộ sang Shipping Service. Purpose statement bổ sung lý do: “Liên hệ người nhận về lịch giao của đơn đang xử lý”. Từ đó nhóm phát triển có thể giới hạn điều kiện truy cập chỉ khi nhân viên hoặc hệ thống cần liên hệ giao hàng, thay vì cấp quyền đọc mọi số điện thoại cho tất cả nhân viên nội bộ.

Mục đích phải được chuyển thành **quy tắc vận hành**: trường nào được thu thập; service nào sử dụng; dữ liệu nào được chia sẻ; chức năng nào cần masking; lúc nào hết nhu cầu; và làm sao kiểm tra việc sử dụng thực tế có đúng phạm vi.

Mục đích **không tự động cấp quyền**. Dữ liệu vẫn cần biện pháp bảo vệ theo mức nhạy cảm, chính sách tổ chức, quy định áp dụng và quyền truy cập phù hợp.

### 1.2. Có thể có nhiều mục đích với cùng một dữ liệu

Địa chỉ email có thể phục vụ gửi biên nhận, xác minh tài khoản và gửi thông tin tiếp thị, nhưng đây là các **mục đích khác nhau**. Phải phân biệt chúng trong inventory và quy trình xử lý. Việc email đã được thu thập cho biên nhận không có nghĩa mặc nhiên được sử dụng để quảng bá sản phẩm.

Mỗi mục đích có thể có người phụ trách, dữ liệu cần thiết, người nhận, căn cứ xử lý, điều kiện kích hoạt, retention và quyền lựa chọn của người dùng khác nhau. Quản trị cần xem xét từng mục đích và mọi yêu cầu kết hợp dữ liệu.

## 2. Phân biệt các khái niệm thường bị nhầm

| Khái niệm | Trả lời câu hỏi nào? | Ví dụ |
|---|---|---|
| **Purpose statement** | Vì sao tổ chức xử lý dữ liệu, để đạt kết quả gì? | “Gửi biên nhận điện tử cho đơn hàng mà khách đã hoàn tất.” |
| **Processing operation** | Hệ thống thao tác gì với dữ liệu? | Thu thập email, tạo PDF, gửi qua nhà cung cấp email, lưu trạng thái gửi |
| **Data category** | Những nhóm dữ liệu nào tham gia? | Email liên hệ, chi tiết giao dịch, địa chỉ giao hàng |
| **Data inventory** | Dữ liệu hiện nằm ở đâu, ai giữ, truyền cho ai? | Order DB, Receipt Service, email provider, log, backup |
| **Lawful basis / căn cứ xử lý** | Điều kiện pháp lý nào cho phép hoặc điều chỉnh hoạt động xử lý theo quy định áp dụng? | Giá trị cụ thể cần được bộ phận phụ trách pháp lý/chính sách xác định |
| **Consent / sự đồng ý** | Chủ thể dữ liệu có thể hiện sự đồng ý trong trường hợp pháp luật và chính sách yêu cầu không? | Lựa chọn nhận bản tin quảng bá, nếu cần dựa trên cơ chế đồng ý |
| **Privacy notice / thông báo quyền riêng tư** | Tổ chức thông báo những nội dung gì cho người có dữ liệu? | Mục đích, loại dữ liệu, cách sử dụng/chia sẻ và thông tin theo luật áp dụng |
| **Retention rule** | Dữ liệu được giữ đến khi nào và xử lý lúc hết hạn ra sao? | Bản PDF được giữ theo chính sách đã phê duyệt, rồi hết hạn tại kho lưu |

**Mục đích không phải là căn cứ pháp lý.** Hai mục cùng có lý do nghiệp vụ vẫn có thể chịu điều kiện xử lý khác nhau. Cũng không nên đồng nhất “có mục đích hợp lý” với “đã có đủ căn cứ/điều kiện pháp lý”. Cách xác định sự đồng ý, căn cứ xử lý, thông báo hay quyền của chủ thể dữ liệu phụ thuộc luật và chính sách áp dụng; không thể suy ra chỉ từ câu purpose statement.

**Mục đích cũng không phải tên chức năng.** “Dùng Kafka để đồng bộ customer” là thao tác hoặc thiết kế kỹ thuật; “đồng bộ thông tin giao hàng tối thiểu tới worker để thực hiện đơn hàng đang mở” mới mô tả lý do và phạm vi nghiệp vụ.

### 2.1. Mục đích nội bộ và thông báo cho chủ thể dữ liệu

**Purpose statement nội bộ** cần đủ chi tiết để thiết kế và kiểm tra: `purpose_id`, nhóm dữ liệu, thao tác, owner, nơi nhận, các giới hạn và bản ghi bằng chứng.

**Nội dung công khai** trong thông báo quyền riêng tư cần dễ hiểu, phù hợp người đọc và đáp ứng nghĩa vụ minh bạch theo quy định áp dụng. Hai mô tả phải nhất quán về bản chất mục đích nhưng không nhất thiết dùng cùng một cấu trúc hay toàn bộ metadata kỹ thuật.

Ví dụ, thông báo cho khách hàng có thể diễn đạt: “Chúng tôi dùng thông tin liên hệ và địa chỉ để giao hàng bạn đặt”. Bản mô tả nội bộ sẽ bổ sung danh sách trường, API, đối tác, thời hạn, phương thức lưu và luồng xóa. Việc thay đổi bản mô tả nội bộ không được tạo ra thực tiễn sử dụng dữ liệu mâu thuẫn với thông báo đã cung cấp.

## 3. Một purpose statement tốt cần có gì?

Một câu phát biểu có thể ngắn, nhưng hệ thống quản trị nên có metadata đủ để kiểm tra tính cần thiết của dữ liệu.

| Thành phần | Câu hỏi kiểm tra | Ví dụ cho giao hàng |
|---|---|---|
| **Đối tượng hoặc ngữ cảnh** | Dữ liệu của ai hoặc của giao dịch nào? | Người nhận của đơn đặt hàng đang xử lý |
| **Động từ xử lý và kết quả** | Tổ chức cần làm gì và để đạt mục tiêu nào? | Tổ chức vận chuyển, xác nhận tình trạng giao |
| **Nhóm dữ liệu cần thiết** | Những trường nào phục vụ mục tiêu? | Tên nhận, địa chỉ, số liên hệ, mã đơn |
| **Giới hạn tình huống** | Khi nào hoặc trong điều kiện nào được dùng? | Chỉ với đơn cần giao, cho hoạt động hoàn tất giao |
| **Nơi nhận hoặc nhóm nhận** | Ai cần dữ liệu để thực hiện mục đích? | Shipping Service và đối tác vận chuyển được phê duyệt |
| **Thời gian / sự kiện kết thúc** | Bao giờ mục đích hết hiệu lực? | Sau khi hoàn tất giao và hết thời hạn giữ có căn cứ |
| **Owner và chính sách tham chiếu** | Ai phê duyệt, ai kiểm tra? | Logistics Operations và chính sách vòng đời |

Không nhất thiết nhồi mọi yếu tố vào một câu dài khó đọc. Cách tốt là viết **một câu mục đích rõ ràng**, rồi lưu phần ràng buộc trong bản ghi `purpose_id` và liên kết tới data inventory. Điều kiện pháp lý, yêu cầu thông báo và quyền của chủ thể dữ liệu cần được quản lý rõ ràng ở nơi thích hợp.

### 3.1. Khung viết câu

Có thể dùng mẫu:

> “Xử lý **[nhóm dữ liệu cụ thể]** của **[đối tượng/ngữ cảnh]** để **[hành động tạo ra kết quả nghiệp vụ rõ ràng]**, trong phạm vi **[tình huống hoặc điều kiện]**, và chỉ chia sẻ tới **[nhóm người nhận cần thiết]** khi việc đó phục vụ mục đích.”

Ví dụ:

> “Sử dụng email của người mua và thông tin giao dịch cần thiết để tạo và gửi biên nhận cho đơn hàng đã hoàn tất qua dịch vụ gửi email được phê duyệt.”

Phần metadata đi kèm xác định cụ thể trường dữ liệu, nhà cung cấp, thời gian giữ, đường xóa và các kiểm soát; nó có thể thay đổi khi kiến trúc triển khai thay đổi mà **mục đích nghiệp vụ vẫn giữ nguyên**.

### 3.2. Tiêu chí kiểm tra chất lượng

Một purpose statement nên có các đặc điểm:

1. **Cụ thể:** người xem hiểu được kết quả mong muốn, không chỉ thấy khẩu hiệu chung.
2. **Phù hợp và có thể giải thích:** mục đích liên quan đến quy trình thật, không biện minh cho thu thập dữ liệu “để sau này dùng”.
3. **Có giới hạn:** người xem có thể xác định một trường, nơi nhận hoặc hành động nằm **ngoài phạm vi**.
4. **Có thể chuyển thành quyết định kỹ thuật:** đủ để thiết kế DTO, quyền, masking, retention và kiểm soát xuất.
5. **Dễ hiểu với người liên quan:** sử dụng ngôn ngữ nghiệp vụ rõ, giải thích thuật ngữ nếu có.
6. **Có người chịu trách nhiệm và được duy trì:** có `purpose_id`, owner, phiên bản và quy trình rà soát.

Các câu như “cải thiện trải nghiệm”, “phục vụ kinh doanh”, “tối ưu sản phẩm” có thể nêu định hướng, nhưng thường **quá rộng để dùng độc lập làm purpose statement**. Cần nói rõ hoạt động nào, dữ liệu gì và kết quả nào, ví dụ “đếm số lần thanh toán lỗi theo phiên bản ứng dụng để ưu tiên sửa lỗi thanh toán”.

## 4. Ví dụ: từ câu mơ hồ đến mục đích có thể kiểm chứng

| Phát biểu chưa đủ cụ thể | Vấn đề | Mẫu phát biểu có thể dùng để rà soát |
|---|---|---|
| “Dùng thông tin khách hàng để phục vụ kinh doanh.” | Không biết hoạt động, giới hạn và người nhận | “Dùng tên, điện thoại và địa chỉ giao hàng để giao đúng đơn mà khách đã đặt.” |
| “Thu thập vị trí để cải thiện dịch vụ.” | Không rõ cần vị trí chính xác hay vùng, khi nào và để làm gì | “Dùng khu vực giao hàng người dùng chọn để tính phí và dự kiến thời gian giao cho đơn hiện tại.” |
| “Đồng bộ dữ liệu sang CRM.” | Mô tả thao tác kỹ thuật, thiếu kết quả | “Ghi nhận lịch sử tương tác hỗ trợ cần thiết để nhân viên phụ trách xử lý yêu cầu đang mở.” |
| “Lưu log để kiểm tra.” | Không rõ loại sự cố hoặc dữ liệu cần ghi | “Ghi request ID, mã lỗi và thời gian xử lý nhằm điều tra sự cố giao dịch và kiểm tra tính sẵn sàng.” |
| “Giữ dữ liệu để phân tích sau.” | Mục đích tương lai không xác định | “Tổng hợp số đơn thành công theo tuần và khu vực để dự báo nhu cầu vận chuyển.” |
| “Gửi email cho người dùng.” | Không phân biệt giao dịch và quảng cáo | “Gửi xác nhận tạo tài khoản và các thông báo cần cho việc quản lý tài khoản.” |
| “Sao lưu dữ liệu.” | Hoạt động kỹ thuật, chưa nói kết quả và phạm vi | “Duy trì bản sao lưu có kiểm soát để phục hồi dữ liệu giao dịch sau sự cố theo mục tiêu khôi phục đã phê duyệt.” |
| “Dùng dữ liệu cho phát triển sản phẩm.” | Có thể hợp thức hóa vô hạn mục đích mới | “Tổng hợp mã lỗi và thời gian phản hồi của API để xác định những bước đặt hàng cần tối ưu.” |

Các phát biểu ở cột cuối chỉ là **đề xuất học thuật**. Mỗi tổ chức vẫn phải kiểm tra dữ liệu và kết quả thực tế, quyền truy cập, thời gian lưu, điều kiện xử lý và thông báo phù hợp.

### 4.1. Thử nghiệm “Có nằm trong mục đích không?”

Với câu “sử dụng số điện thoại để liên hệ giao hàng”, hãy thử bốn yêu cầu:

- **Nhân viên giao hàng gọi khách để xác nhận khung giờ:** có thể phù hợp nếu thuộc đơn đang giao và theo quyền/điều kiện được cho phép.
- **Bộ phận phân tích xuất tất cả số điện thoại để dự báo đơn tuần tới:** chưa thấy cần thiết; thống kê đơn theo vùng có thể đủ.
- **Marketing gửi quảng cáo sau khi giao xong:** là mục đích khác, phải được đánh giá độc lập.
- **Đưa số điện thoại vào log HTTP vì tiện debug:** thường không cần để hoàn thành mục tiêu giao hàng; cần xem xét cách ghi log tối thiểu.

Nếu một câu phát biểu không giúp phân biệt bốn tình huống, câu đó có thể còn quá rộng.

## 5. Quy trình xác định và phê duyệt purpose statement

### Bước 1 — Xác định hoạt động nghiệp vụ cụ thể

Bắt đầu từ một chức năng hoặc quy trình: giao hàng, gửi biên nhận, chống gian lận, xử lý yêu cầu hỗ trợ, sao lưu khôi phục hoặc đo hiệu năng. Ghi **đầu ra có thể kiểm chứng**, ví dụ “biên nhận được gửi tới địa chỉ khách chỉ định” hoặc “sự cố API được truy vết bằng correlation ID”.

Không bắt đầu bằng cách lấy mọi cột đã có trong database rồi nghĩ một mục đích chung để giữ chúng.

### Bước 2 — Xác định đối tượng, dữ liệu và thao tác

Từ từng kết quả, lập bảng các nhóm dữ liệu thực sự cần, phạm vi bản ghi, thao tác thu thập–sử dụng–lưu–chia sẻ–xóa và đối tượng liên quan. Dùng data inventory và data map để xác định nguồn, các điểm xử lý và bản sao.

Ví dụ, để giao hàng có thể cần địa chỉ nhận trong đơn; không hiển nhiên cần ngày sinh, tùy chọn quảng cáo, lịch sử tìm kiếm hay toàn bộ danh sách đơn cũ.

### Bước 3 — Xác định giới hạn và phương án ít dữ liệu hơn

Đặt câu hỏi:

- Có thể chỉ thu thập trường bắt buộc ở thời điểm cần không?
- Có thể sử dụng dữ liệu người dùng đã cung cấp cho cùng mục đích, thay vì thu thập lại?
- Có thể truyền mã đơn hoặc tham chiếu thay cho toàn bộ hồ sơ không?
- Có thể tổng hợp hoặc giảm độ chi tiết cho nhu cầu phân tích không?
- Có cần bản sao trên cache, queue, log, export, backup và test không? Trong bao lâu?
- Có thể dùng dữ liệu tổng hợp cho môi trường kiểm thử thay vì sao chép production không?

Một mục đích cụ thể tạo ra **tiêu chí để từ chối dữ liệu thừa**. Nếu đội phát triển chưa thể giải thích tại sao một trường cần cho kết quả, ghi `needs_review` thay vì mặc định giữ lại.

### Bước 4 — Xác định quyền, nơi nhận và điều kiện xử lý

Liệt kê các vai trò và đối tác cần nhận dữ liệu để thực hiện mục đích. Phân biệt **truy cập để vận hành**, **truy cập hỗ trợ**, **chia sẻ cho bên xử lý ngoài tổ chức** và **xuất dữ liệu thủ công**.

Song song, bộ phận chịu trách nhiệm chính sách/pháp lý xác định điều kiện và căn cứ xử lý phù hợp quy định áp dụng, nghĩa vụ minh bạch, lựa chọn của chủ thể dữ liệu và các ngoại lệ. Một mục đích rõ ràng **không thay thế** các bước đánh giá này.

### Bước 5 — Viết câu, gắn metadata và phê duyệt

Viết một câu diễn đạt đơn giản rồi lưu `purpose_id`, owner, nhóm dữ liệu, tác vụ, nơi nhận, nguồn/chính sách liên quan, trạng thái xác minh, phiên bản và thời điểm rà soát. Quyền phê duyệt thuộc quy trình của tổ chức; không mặc định rằng người viết API có thể tự cho phép mục đích mới.

### Bước 6 — Chuyển thành kiểm soát thực thi

Liên kết purpose statement với:

- **Form/API contract:** chỉ trường cần thiết, validation và điều kiện bắt buộc/tùy chọn.
- **Authorization:** quyền và phạm vi truy vấn phù hợp mục đích đã phê duyệt.
- **DTO/event:** chỉ gửi đúng bộ trường cho consumer và đối tác.
- **Masking và log redaction:** ngăn lộ dữ liệu ở điểm hiển thị hoặc quan sát không cần giá trị gốc.
- **Retention:** thời hạn theo sự kiện kết thúc mục đích và nghĩa vụ liên quan; luồng xử lý xóa.
- **Inventory/lineage:** mọi điểm xử lý, bản sao, môi trường test, backup và bên nhận đã được ghi nhận.

### Bước 7 — Kiểm tra thực tế và rà soát khi thay đổi

Khi thêm trường mới, consumer mới, đối tác mới, thay đổi mẫu phân tích hay muốn dùng dữ liệu cho mục đích khác, phải xem lại purpose statement và đánh giá tính phù hợp trước khi triển khai. Giữ lịch sử phiên bản và bằng chứng quyết định, nhưng tránh lưu dữ liệu khách hàng thô trong tài liệu quản trị.

## 6. Ví dụ xuyên suốt: hệ thống bán hàng

Một hệ thống lưu hồ sơ khách hàng, đơn hàng, thông tin giao hàng, biên nhận và log lỗi. Đội sản phẩm đề xuất cùng lúc ba tính năng: gửi biên nhận, giao hàng và báo cáo số đơn theo vùng.

### 6.1. Tách ba mục đích độc lập

| Purpose ID | Purpose statement minh họa | Dữ liệu cần thiết | Những dữ liệu/hoạt động không tự thuộc phạm vi |
|---|---|---|---|
| `P-ORDER-DELIVERY` | “Sử dụng thông tin người nhận và đơn cần giao để điều phối vận chuyển, liên hệ khi giao và cập nhật trạng thái giao hàng.” | Mã đơn/vận đơn, tên nhận, địa chỉ, số liên hệ cần thiết | Ngày sinh, quảng cáo, lịch sử duyệt web, toàn bộ đơn cũ |
| `P-RECEIPT` | “Sử dụng email nhận biên nhận và thông tin giao dịch cần thiết để lập, gửi và hỗ trợ truy xuất biên nhận của đơn đã hoàn tất.” | Email, mã đơn, nội dung giao dịch cần thể hiện | Danh sách sản phẩm đã xem, tùy chọn marketing, token truy cập |
| `P-OPS-METRICS` | “Tổng hợp số lượng đơn hoàn tất và thời gian xử lý theo tuần/khu vực để dự báo tải vận hành giao hàng.” | Trạng thái, mốc thời gian, vùng ở mức phù hợp | Tên, điện thoại, địa chỉ chi tiết nếu chỉ cần thống kê tổng hợp |

Cùng một `order_id` có thể được dùng trong cả ba hoạt động, nhưng **quyền sử dụng, độ chi tiết và nơi nhận khác nhau**. Tránh ghép tất cả thành “xử lý dữ liệu đơn hàng cho mọi nhu cầu”.

### 6.2. Liên kết purpose statement với data map

```mermaid
flowchart LR
    C[Khách hàng] -->|Thông tin đặt hàng| A[Checkout API]
    A --> D[(Order DB)]
    D -->|Trường giao hàng cần thiết| S[Shipping Service]
    S -->|Thông tin phục vụ đơn| P[Đối tác vận chuyển]
    D -->|Trường biên nhận| R[Receipt Service]
    R -->|Biên nhận và email nhận| E[Email Provider]
    D -->|Trường đo lường tối thiểu| M[Aggregation Job]
    M --> B[(Báo cáo tổng hợp)]
    A -->|Request ID, mã lỗi| L[(Log an toàn)]
```

Mỗi mũi tên cần có `flow_id`, `purpose_id`, nhóm dữ liệu, owner, nơi nhận, retention và trạng thái kiểm chứng. Nếu một pipeline nạp toàn bộ bảng `customers` vào kho phân tích cho `P-OPS-METRICS`, bản đồ cho thấy phạm vi dữ liệu vượt nhu cầu hiện tại.

### 6.3. Căn cứ để giới hạn chia sẻ

Với `P-ORDER-DELIVERY`, đối tác vận chuyển có thể cần địa chỉ và số liên hệ của đơn được giao, nhưng không mặc nhiên được nhận toàn bộ hồ sơ khách hàng. Bộ phận marketing không có quyền sử dụng dữ liệu chỉ vì cùng tổ chức vận hành. Log và test không có lý do ghi toàn bộ thông tin giao hàng nếu mục đích kỹ thuật đạt được với metadata tối thiểu.

Một purpose statement nên tạo ra **đường biên rõ** giữa các hành vi được phê duyệt, hành vi cần đánh giá thêm và hành vi vượt phạm vi.

## 7. Metadata và quản trị purpose statement

Trong hệ thống nhỏ, có thể lưu purpose register bằng bảng tính có kiểm soát. Với nhiều service, có thể dùng catalog hoặc repository metadata, liên kết bằng định danh ổn định. Không có một chuẩn cấu trúc bắt buộc chung; điều quan trọng là rõ trách nhiệm và khả năng truy vết.

### 7.1. Ví dụ bản ghi YAML

Ví dụ sau minh họa một bản ghi quản trị nội bộ:

```yaml
purpose_id: P-ORDER-DELIVERY
title: Fulfill ordered shipments
statement: >-
  Su dung thong tin nguoi nhan va don can giao de dieu phoi van chuyen,
  lien he khi giao va cap nhat trang thai cua don dang xu ly.
owner: logistics-operations
data_subject_context: order_recipient
processing_operations:
  - read_order
  - prepare_shipping_request
  - share_with_approved_carrier
  - update_shipping_status
required_data_fields:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address
excluded_data_fields:
  - date_of_birth
  - marketing_preferences
approved_recipients:
  - shipping-service
  - approved-carrier
related_assets:
  - orders.shipping_details
  - shipping.dispatch_event
  - partner.shipping_request
classification_reference: data-classification-policy
access_policy_reference: fulfillment-access-policy
retention_reference: shipment-lifecycle-policy
deletion_reference: shipment-data-deletion-workflow
legal_review_reference: legal-review-required
verification_state: owner_reviewed
version: 1
last_reviewed_at: "2026-11-30"
review_triggers:
  - new_data_field
  - new_recipient
  - new_processing_purpose
  - retention_change
```

Đây là **metadata mô tả**, không phải cấu hình tự động áp dụng quyền, căn cứ pháp lý hoặc retention. Các trường `legal_review_reference`, `retention_reference` và `classification_reference` chỉ là liên kết tới những đánh giá và chính sách cần có. Không diễn giải `owner_reviewed` thành xác nhận rằng toàn bộ điều kiện pháp lý đã hoàn tất.

Có thể lưu `lawful_basis` hoặc các trường pháp lý tương tự trong register nếu tổ chức cần, nhưng giá trị phải được xác định theo luật và quy trình phê duyệt áp dụng; không suy luận từ tên mục đích.

### 7.2. Ánh xạ purpose với tài sản và luồng dữ liệu

| Thành phần | Liên kết cần có | Lợi ích |
|---|---|---|
| `purpose_id` ↔ `asset_id` | Tài sản nào phục vụ mục đích nào | Tìm dữ liệu không có mục đích hoặc bị dùng lại sai ngữ cảnh |
| `purpose_id` ↔ `flow_id` | Luồng nào chuyển dữ liệu vì mục đích nào | Kiểm soát bên nhận, bộ trường và chia sẻ |
| `purpose_id` ↔ `data_field` | Trường nào thực sự cần cho mục đích | Đánh giá thu thập tối thiểu và tác động schema |
| `purpose_id` ↔ `role/service` | Ai được thực hiện thao tác nào | Thiết kế phân quyền theo nhu cầu công việc |
| `purpose_id` ↔ `retention_rule` | Điều kiện kết thúc và thời gian giữ | Loại dữ liệu hết nhu cầu hoặc quản lý ngoại lệ |
| `purpose_id` ↔ `notice/policy` | Cam kết, thông báo và chính sách có liên quan | Rà soát tính nhất quán trước thay đổi |
| `purpose_id` ↔ `owner/version` | Ai phê duyệt, lần sửa nào | Kiểm tra lịch sử, phạm vi ảnh hưởng và trách nhiệm |

Một tài sản có thể liên quan đến nhiều mục đích; không nên gắn một “mục đích chung” cho cả database nếu mỗi bảng/trường phục vụ hoạt động khác nhau. Tương tự, một mục đích có thể đi qua nhiều service, log, backup và đối tác; cần ánh xạ tới tất cả nơi có dữ liệu thực tế.

## 8. Purpose statement chi phối tối thiểu hóa và bảo vệ dữ liệu

### 8.1. Tối thiểu hóa khi thu thập

Phát biểu mục đích giúp phân biệt **bắt buộc**, **tùy chọn** và **không cần thiết**. Nếu ứng dụng chỉ cần khu vực để tính phí giao, không tự động yêu cầu vị trí GPS chính xác. Nếu cần ngày sinh để một nghiệp vụ hợp lệ, phải xác định chính xác mục đích đó, phạm vi độ tuổi/giá trị cần dùng và liệu có cách ít dữ liệu hơn.

Một trường “thu thập để dành cho tương lai” chưa có mục đích cụ thể cần được đánh giá lại. Lưu sẵn dữ liệu không mang lại quyền sử dụng cho một tính năng về sau.

### 8.2. Tối thiểu hóa khi sử dụng và chia sẻ

Từ purpose statement, áp dụng **field projection**, giới hạn bản ghi và thời điểm truy cập. Ví dụ truy vấn chỉ lấy trường phục vụ yêu cầu giao hàng:

```sql
SELECT shipment_id, recipient_name, recipient_phone, delivery_address
FROM shipping_details
WHERE shipment_id = :shipment_id
  AND status = 'READY_FOR_DISPATCH';
```

Ví dụ SQL giả định cho thấy cách **chỉ lấy dữ liệu trong phạm vi công việc**; nó không tự thực thi xác thực hoặc phân quyền. Trước khi truy vấn, hệ thống còn phải kiểm tra người dùng/service có quyền trên đơn và mục đích xử lý hay không.

Khi chia sẻ với đối tác, mục đích phải giải thích được **ai cần**, **tại sao cần**, **cần những trường nào** và **được sử dụng trong bao lâu**. Dữ liệu được chuyển cho đối tác cũng có thể được sao chép sang log, queue hoặc backup; các nơi này cần kiểm kê và chính sách tương ứng.

### 8.3. Masking, phân loại và log

**Data classification** xác định mức nhạy cảm và biện pháp bảo vệ; **purpose statement** giải thích khi nào việc sử dụng một trường nhạy cảm là cần thiết. Một nhân viên hỗ trợ có thể xem số điện thoại đã che trong phần lớn thao tác, và chỉ được xem đầy đủ khi quy trình được phép thực sự yêu cầu liên hệ.

Log vận hành thường có mục đích khác với nghiệp vụ giao hàng hoặc gửi biên nhận: điều tra lỗi và bảo đảm hoạt động. Vì vậy không được dùng lý do “giao hàng cần địa chỉ” để biện minh việc log toàn bộ địa chỉ. Thay vào đó, kiểm tra request ID, mã lỗi, trạng thái, độ trễ và metadata nào là đủ cho mục đích kỹ thuật. Quy tắc redaction phải áp dụng trước khi dữ liệu đi vào collector, trace hoặc hệ thống báo lỗi.

### 8.4. Retention và xử lý cuối vòng đời

Mục đích giúp xác định **sự kiện kết thúc nhu cầu**, nhưng không tự xác định được một con số retention duy nhất. Thời hạn giữ còn chịu nghĩa vụ lưu trữ, tranh chấp, khôi phục, an ninh và quy định áp dụng. Một purpose register nên tham chiếu tới chính sách retention và nêu người phê duyệt ngoại lệ.

Ví dụ, thông tin giao hàng phục vụ đơn đang xử lý có thể hết nhu cầu vận hành trực tiếp sau khi giao xong, nhưng một số dữ liệu giao dịch có thể cần giữ thêm theo nghĩa vụ phù hợp. Cần quyết định cụ thể cho database, cache, export, log, analytics, backup và dữ liệu bên thứ ba; không nên suy diễn rằng tất cả phải xóa ngay ở cùng thời điểm.

**Xóa tại nguồn không đồng nghĩa xóa mọi bản sao.** Nếu backup bất biến không cho phép loại bỏ từng bản ghi ngay, quy trình cần hạn chế truy cập, đặt retention theo chính sách và xử lý nguy cơ tái xuất hiện dữ liệu khi khôi phục. Bên nhận dữ liệu phải có trách nhiệm và cơ chế phối hợp xử lý phù hợp.

## 9. Purpose creep: khi dữ liệu bị dùng lệch mục đích

**Purpose creep** là tình trạng phạm vi sử dụng dữ liệu dần mở rộng khỏi mục đích ban đầu mà thiếu đánh giá và phê duyệt tương ứng.

Ví dụ: cửa hàng thu thập số điện thoại để xác nhận giao hàng. Vài tháng sau, nhóm tăng trưởng đề nghị lấy toàn bộ số điện thoại từ đơn cũ để gửi tin nhắn quảng bá. Chức năng này sử dụng cùng một trường dữ liệu nhưng **đặt ra một mục đích mới**. Không được giả định mục đích giao hàng bao phủ việc tiếp thị.

### 9.1. Cách đánh giá yêu cầu dùng lại dữ liệu

Khi một nhóm muốn tái sử dụng dữ liệu đã có, hãy xem:

1. **Mục đích ban đầu:** phát biểu chính xác nào đã được phê duyệt, dữ liệu được thu thập trong ngữ cảnh nào?
2. **Mục đích đề xuất:** kết quả mới là gì, có thực sự liên quan hay là hoạt động khác biệt?
3. **Dữ liệu và mức nhạy cảm:** trường nào cần, có dữ liệu kết hợp hoặc khả năng nhận diện lại không?
4. **Tác động đến người có dữ liệu:** bối cảnh sử dụng mới có phù hợp với thông tin và kỳ vọng hợp lý đã cung cấp không?
5. **Điều kiện xử lý:** quy định, chính sách, căn cứ pháp lý, thông báo hoặc lựa chọn nào cần đánh giá lại?
6. **Thay đổi vòng đời:** bên nhận mới, bản sao mới, retention mới, quyền mới, nhu cầu xóa mới?
7. **Biện pháp ít dữ liệu hơn:** có thể dùng dữ liệu tổng hợp hoặc thu thập lại theo quy trình phù hợp không?

Nếu các bước chưa được xác nhận, ghi trạng thái **pending review** và chưa mở thêm luồng xử lý. Không nên dùng một câu “vì nâng cao trải nghiệm” để hợp thức hóa mọi trường hợp tái sử dụng.

### 9.2. Các mức thay đổi cần xem xét

| Thay đổi | Có thể xảy ra gì? | Hành động quản trị |
|---|---|---|
| Sửa tên service nhưng cùng kết quả và bộ trường | Chủ yếu đổi cách triển khai | Cập nhật inventory, data map và metadata kỹ thuật |
| Thêm trường email vào quy trình gửi biên nhận vốn chưa lưu email | Mở rộng dữ liệu cần thiết | Xem lại purpose statement, tính tối thiểu, điều kiện và vòng đời |
| Gửi cùng dữ liệu giao hàng cho đối tác mới | Thay đổi bên nhận và trách nhiệm | Đánh giá chia sẻ, điều kiện, hợp đồng/chính sách và data map |
| Dùng email biên nhận để quảng cáo | Mục đích xử lý khác | Đánh giá như mục đích mới, điều kiện xử lý và thông báo tương ứng |
| Sao chép production sang môi trường test | Tạo bản sao cho mục đích khác | Ưu tiên dữ liệu tổng hợp/biến đổi; phê duyệt ngoại lệ và thời hạn |
| Kéo dài thời gian giữ dữ liệu | Tăng phạm vi và rủi ro vòng đời | Xác định nhu cầu, nghĩa vụ, chính sách retention và tác động tới mọi bản sao |

Việc phân loại thay đổi thành “mới” hay “vẫn nằm trong mục đích cũ” cần người có trách nhiệm phê duyệt với căn cứ rõ ràng, không chỉ do đội phát triển tự quyết định.

## 10. Thực thi và kiểm tra trong hệ thống phần mềm

Một purpose statement được phê duyệt cần dẫn đến thay đổi cụ thể trong thiết kế. Có thể dùng **purpose-to-control matrix** để kiểm tra sự liên kết.

| Mục đích | Dữ liệu tối thiểu | Thao tác/đối tượng nhận | Kiểm soát và bằng chứng |
|---|---|---|---|
| Giao hàng | Mã đơn, tên, địa chỉ, số liên hệ cần thiết | Shipping Service, đối tác hợp lệ | DTO giới hạn field; xác thực; quyền theo đơn; kiểm soát export |
| Gửi biên nhận | Email nhận và dữ liệu giao dịch cần thể hiện | Receipt Service, email provider | PDF chỉ chứa nội dung cần; link tải có giới hạn; retention riêng |
| Điều tra lỗi API | Request ID, mã lỗi, thời gian, metadata kỹ thuật | SRE có quyền phù hợp | Redaction tại nguồn; retention log; kiểm tra payload bị ghi ngoài ý muốn |
| Phân tích hiệu năng giao hàng | Trạng thái, thời gian, khu vực ở độ chi tiết phù hợp | Analytics | Tổng hợp; hạn chế định danh; kiểm soát truy cập và thời hạn |
| Khôi phục sau sự cố | Tập dữ liệu cần thiết để khôi phục | Đội vận hành được phê duyệt | Backup mã hóa; quyền restore; RPO/RTO; retention; xử lý xóa sau khôi phục |

### 10.1. Phân quyền theo mục đích cần được thiết kế cụ thể

Một biến `purpose_id` truyền trong request có thể giúp logging, truy vết quyết định và phân tách luồng, nhưng **không đủ để chứng minh người gọi được phép**. Một consumer độc hại không thể tự khai `P-ORDER-DELIVERY` rồi được xem mọi hồ sơ. Hệ thống phải kiểm tra danh tính service/người dùng, vai trò, đối tượng dữ liệu, quan hệ với giao dịch và chính sách áp dụng.

Tương tự, việc thêm trường `purpose` vào catalog **không tự động thực thi** minimization, masking hay xóa. Cần triển khai controls và xác minh bằng test phù hợp, kiểm tra cấu hình và rà soát thực tế.

### 10.2. Kiểm tra chất lượng implementation

Các phép kiểm tra nên phản ánh ràng buộc mục đích:

- **API/DTO:** thử gọi endpoint giao hàng; bảo đảm response không chứa ngày sinh hoặc tùy chọn tiếp thị nếu không cần.
- **Authorization:** kiểm tra người không phụ trách đơn không thể lấy chi tiết liên hệ qua `purpose_id` tự khai.
- **Log:** tạo lỗi đã kiểm soát, xác nhận log chỉ có metadata cho phép, không chứa số điện thoại/địa chỉ hoặc token.
- **Export:** kiểm tra giới hạn bộ lọc đơn, role, trường và thời hạn tệp.
- **Test data:** xác nhận môi trường kiểm thử không có bản sao production chưa được phép.
- **Retention:** kiểm tra job hết hạn và quy trình xử lý bản sao, queue retry, backup và đối tác theo phạm vi thực tế.
- **Change review:** thêm field/consumer mới phải dẫn tới rà soát mapping mục đích và inventory liên quan.

## 11. Những lỗi thường gặp khi viết và quản trị mục đích

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Viết “để cải thiện dịch vụ” cho mọi dữ liệu | Không thể đánh giá trường nào cần thiết | Tách kết quả nghiệp vụ cụ thể và tập dữ liệu tối thiểu |
| Gọi “đồng bộ sang CRM” là mục đích | Nhầm thao tác công nghệ với lý do xử lý | Nêu đầu ra nghiệp vụ, ai phục vụ, phạm vi dữ liệu |
| Gộp giao hàng, marketing, phân tích vào một câu | Mất ranh giới cho tái sử dụng và quyền truy cập | Tạo `purpose_id` riêng, quyền và điều kiện xử lý riêng |
| Giả định có mục đích là đã hợp pháp | Bỏ qua đánh giá pháp lý/chính sách, thông báo và quyền chủ thể dữ liệu | Tách purpose khỏi căn cứ và điều kiện xử lý; phê duyệt theo trách nhiệm |
| Viết mục đích sau khi đã thu thập hết dữ liệu | Khó loại bỏ dữ liệu thừa và bản sao tồn đọng | Xác định mục đích ở bước thiết kế, kiểm tra trước khi thêm field |
| Chỉ đánh giá database chính | Log, queue, cache, export, backup, test và đối tác vẫn xử lý dữ liệu | Liên kết purpose với data map, inventory và downstream copies |
| Coi masking hoặc mã hóa là bằng chứng có mục đích | Kỹ thuật bảo vệ không biện minh việc thu thập không cần thiết | Đánh giá nhu cầu dữ liệu trước, rồi áp dụng kiểm soát |
| Ghi thời hạn chung cho mọi mục đích | Không phản ánh nhu cầu, nghĩa vụ và từng bản sao | Gắn mục đích với retention rule đã phê duyệt, kiểm tra ngoại lệ |
| Tự mở rộng mục đích theo yêu cầu sản phẩm mới | Dễ tạo purpose creep, không nhất quán với thông báo | Quy trình change review, phê duyệt, cập nhật metadata |
| Dùng câu quá chi tiết về công nghệ | Thay kiến trúc nhỏ cũng phải đổi mục đích nghiệp vụ | Viết mục đích ở mức kết quả, lưu công nghệ trong metadata/lineage |

## 12. Bài thực hành: viết purpose statement cho tính năng mới

**Tình huống:** Ứng dụng bán hàng chuẩn bị triển khai tính năng “Thông báo trạng thái đơn hàng”. Nhóm phát triển muốn thu thập tên, điện thoại, email, ngày sinh, địa chỉ, sở thích mua sắm và vị trí GPS. Họ định ghi toàn bộ request vào log, gửi danh sách khách hàng hàng ngày tới nhà cung cấp thông báo, lưu bản CSV để đối soát và sao chép production sang staging.

### 12.1. Yêu cầu

1. Viết **một purpose statement** cho tính năng thông báo trạng thái đơn, đủ rõ để phân biệt với mục đích gửi quảng cáo.
2. Đề xuất tập trường tối thiểu cho thông báo bằng email hoặc SMS, nêu khi nào cần từng trường.
3. Chỉ ra ít nhất **bốn dữ liệu hoặc bản sao** trong đề xuất chưa có lý do cần thiết rõ ràng.
4. Xác định nguồn, nơi nhận, mục đích và cách xử lý cuối vòng đời cho request, service thông báo, log, CSV, đối tác và môi trường test.
5. Nêu các câu hỏi cần owner/pháp lý/chính sách xác nhận trước khi triển khai, gồm điều kiện xử lý, thông báo, bên nhận, retention và quyền lựa chọn của người dùng nếu áp dụng.
6. Giải thích vì sao việc khách đã cung cấp email để đặt hàng không tự tạo quyền dùng email cho mọi chiến dịch quảng bá.

### 12.2. Gợi ý lời giải

**Purpose statement tham khảo:**

> “Sử dụng mã đơn, trạng thái đơn và kênh liên hệ do người mua cung cấp để gửi thông báo về các mốc xử lý quan trọng của chính đơn hàng đó.”

**Ánh xạ trường dữ liệu minh họa:**

| Trường | Quyết định ban đầu | Lý do |
|---|---|---|
| Mã đơn và trạng thái | Cần cho nội dung thông báo | Chỉ dùng cho đơn tương ứng |
| Email hoặc số điện thoại | Cần tùy kênh thông báo đã lựa chọn hoặc được phép sử dụng | Tránh gửi cả hai khi chỉ dùng một kênh |
| Tên | Có thể không cần, hoặc chỉ cần tên hiển thị tối thiểu | Rà soát nội dung thông báo trước khi thu thập |
| Địa chỉ giao hàng | Không cần cho thông báo trạng thái chung | Chỉ xem xét nếu một nội dung cụ thể thực sự phải xác nhận địa chỉ |
| Ngày sinh | Không có lý do rõ ràng | Loại khỏi contract tính năng này |
| Sở thích mua sắm | Không thuộc mục đích thông báo đơn | Không tự chuyển sang marketing |
| Vị trí GPS chính xác | Không có lý do rõ ràng | Loại nếu không có quy trình được phê duyệt cần vị trí |

**Cách kiểm soát luồng minh họa:** Notification Service lấy đúng mã đơn, trạng thái và kênh liên hệ; gửi thông điệp tối thiểu tới nhà cung cấp được phê duyệt. Log chỉ ghi message ID, trạng thái, thời điểm và mã lỗi không nhạy cảm. Thay CSV toàn bộ khách bằng báo cáo tổng hợp gửi thành công/thất bại. Dùng dữ liệu tổng hợp ở staging. Thời hạn lưu từng tài sản cần được owner và bên có trách nhiệm chính sách xác nhận trước khi triển khai.

**Lưu ý đánh giá:** Nếu cần phát hiện gian lận, hỗ trợ khách hàng hoặc chạy marketing, đó có thể là các mục đích khác, phải được mô tả, đánh giá và liên kết dữ liệu riêng; không tự ghép vào mục đích thông báo trạng thái đơn.

### 12.3. Tiêu chí tự chấm

Bài làm tốt phải xác định được **kết quả xử lý cụ thể**, **đối tượng và bối cảnh**, **bộ dữ liệu cần thiết**, **người nhận được cho phép**, **các hành vi ngoài phạm vi**, cùng trách nhiệm **retention/xóa và điều kiện pháp lý/chính sách cần đánh giá**. Phát biểu không nên hứa thời hạn hoặc quyền sử dụng chưa được xác minh, không dựa trên thông tin khách hàng thật để minh họa.

## 13. Checklist trước khi phê duyệt một purpose statement

- [ ] Mục đích có kết quả nghiệp vụ rõ ràng, dễ hiểu và đủ hẹp để đánh giá phạm vi.
- [ ] Đã phân biệt mục đích với thao tác kỹ thuật, căn cứ xử lý và thông báo quyền riêng tư.
- [ ] Đã nêu đối tượng hoặc tình huống sử dụng và owner chịu trách nhiệm.
- [ ] Đã xác định nhóm dữ liệu và trường thực sự cần; dữ liệu thừa được loại hoặc đánh dấu rà soát.
- [ ] Đã liên kết tài sản, `flow_id` và các bản sao liên quan trong inventory/data map.
- [ ] Đã xác định hệ thống, vai trò và đối tác nhận dữ liệu đúng mục đích.
- [ ] Đã đánh giá phân loại, quyền truy cập, masking, log redaction và kiểm soát export.
- [ ] Có retention rule, cơ chế hết hạn/xóa và cách xử lý bản sao/backup/test.
- [ ] Các điều kiện pháp lý, thông báo và quyền của chủ thể dữ liệu đã được người phụ trách kiểm tra theo quy định áp dụng.
- [ ] Có `purpose_id`, owner, phiên bản, bằng chứng phê duyệt và trigger rà soát khi thay đổi.

**Ghi nhớ:** Purpose statement không chỉ là câu mô tả đẹp trong tài liệu. Nó tạo ranh giới để **biết dữ liệu nào cần thu thập, sử dụng và chia sẻ cho kết quả nào**, từ đó kiểm chứng các quyết định về classification, minimization, masking, retention, xóa dữ liệu và kiểm soát bản sao trong toàn bộ vòng đời.
