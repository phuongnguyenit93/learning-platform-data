# Purpose change review

## 1. Purpose change review là gì?

**Purpose change review** là quá trình đánh giá có cấu trúc trước khi dữ liệu đã được thu thập hoặc sử dụng cho **mục đích A** được đề xuất xử lý tiếp cho **mục đích B**. Câu hỏi trung tâm là: *Việc sử dụng mới có phù hợp, có căn cứ và được phép không; cần giới hạn dữ liệu, người nhận, thời gian và quyền truy cập như thế nào?*

Ví dụ, hệ thống thương mại điện tử thu thập email để gửi xác nhận đơn hàng. Một nhóm khác muốn dùng danh sách email đó để quảng cáo sản phẩm. Dù cả hai hoạt động đều dùng cùng trường `email` và cùng công ty, **thông báo giao dịch** và **tiếp thị** là hai mục đích khác nhau. Quyết định thay đổi phải được xem xét riêng; việc dữ liệu đã có sẵn hoặc được mã hóa không tự tạo ra quyền tái sử dụng.

Trong module bảo vệ dữ liệu và tối thiểu hóa, mục đích là cầu nối giữa:

- **Inventory và classification:** dữ liệu nào đã tồn tại, ở đâu, độ nhạy cảm ra sao?
- **Data map:** luồng dữ liệu nào đang hoạt động, ai nhận và có chuyển tiếp không?
- **Minimization:** mục đích mới thật sự cần những trường, bản ghi, độ chính xác và thời gian lưu nào?
- **Biện pháp bảo vệ:** ai được phép đọc, có cần masking, tổng hợp, mã hóa, tách quyền hay hạn chế xuất?
- **Retention và deletion:** khi mục đích mới kết thúc, bản sao và dữ liệu phái sinh được xử lý thế nào?

Mục tiêu của bài học:

1. Nhận diện thay đổi mục đích xử lý và phân biệt với thay đổi kỹ thuật không làm đổi mục đích.
2. Viết được mô tả **mục đích hiện tại** và **mục đích đề xuất** đủ cụ thể để kiểm chứng.
3. Đánh giá mối liên hệ giữa hai mục đích, kỳ vọng của chủ thể, loại dữ liệu, tác động và biện pháp bảo vệ.
4. Xác định điều kiện về cơ sở xử lý, thông tin cho chủ thể, quyền và sự lựa chọn áp dụng trong từng bối cảnh.
5. Lập hồ sơ quyết định: chấp thuận, chấp thuận có điều kiện, yêu cầu bổ sung hoặc từ chối.
6. Ánh xạ quyết định vào API, ETL, data contracts, quyền truy cập, log, môi trường thử nghiệm và vòng đời xóa.

**Giới hạn:** bài trình bày phương pháp kiểm soát và ví dụ kỹ thuật. Kết luận pháp lý phụ thuộc khu vực tài phán, loại dữ liệu, quan hệ giữa các bên và quy định áp dụng; không có một phép tính hoặc mẫu “đạt chuẩn” tự động hợp pháp hóa mọi cách dùng dữ liệu.

## 2. Xác định purpose baseline trước khi đánh giá thay đổi

Để biết mục đích có thay đổi hay không, trước tiên cần ghi lại **mục đích đã được phê duyệt** tại thời điểm thu thập và những lần xử lý tiếp theo. Một câu quá rộng như “phục vụ kinh doanh” hoặc “cải thiện trải nghiệm” không đủ để kiểm tra giới hạn sử dụng.

Một purpose record tốt cần có:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Purpose ID** | Mục đích được định danh thế nào? | `order_transaction_notice` |
| **Kết quả cần đạt** | Tác vụ nghiệp vụ cụ thể là gì? | Gửi xác nhận và cập nhật trạng thái đơn |
| **Nguồn dữ liệu** | Dữ liệu được thu từ đâu, khi nào và trong ngữ cảnh nào? | Email người mua cung cấp trong checkout |
| **Loại và mức nhạy cảm** | Trường nào, nhãn nào, có định danh trực tiếp/gián tiếp không? | `email: Restricted`, `order_id: Confidential` |
| **Chủ thể liên quan** | Dữ liệu của ai? | Người mua/người nhận hàng |
| **Căn cứ/chính sách** | Hoạt động được phép theo cơ sở và thông báo nào? | Tham chiếu hồ sơ xử lý và chính sách hiện hành |
| **Phạm vi xử lý** | Những dịch vụ, nhóm và hành động nào được phê duyệt? | Notification Service gửi thông báo giao dịch |
| **Bên nhận** | Bên nào nhận được dữ liệu, có bên nhận tiếp theo không? | Email provider theo phạm vi hợp đồng |
| **Địa điểm/luồng** | Dữ liệu được lưu và truyền tới đâu? | Database → queue → provider |
| **Vòng đời** | Trường nào giữ đến khi nào và theo sự kiện nào? | Theo chính sách lưu giữ email giao dịch |
| **Quyền của chủ thể** | Có cơ chế xem, sửa, lựa chọn, hạn chế hoặc xóa phù hợp không? | Kênh cập nhật địa chỉ và xử lý yêu cầu |
| **Chứng cứ** | Ai duyệt, phiên bản nào, thời điểm nào? | Review record có version và owner |

Một dataset thường được dùng cho **nhiều mục đích hợp lệ**, nhưng phải khai báo từng mục đích riêng và ghi ranh giới của từng luồng. Không biến danh sách mục đích thành quyền truy cập chung cho mọi ứng dụng.

### 2.1. Cách viết mục đích đủ cụ thể

| Mô tả mơ hồ | Mô tả cụ thể hơn |
|---|---|
| “Phân tích người dùng” | Tính số đơn và doanh thu theo tháng, vùng, trên dữ liệu tổng hợp |
| “Cải thiện dịch vụ” | Đo độ trễ API và tỷ lệ lỗi mà không thu thập request body chứa dữ liệu cá nhân |
| “Chăm sóc khách hàng” | Cho nhân viên có quyền xem trạng thái một đơn để xử lý yêu cầu từ chủ đơn |
| “Phòng chống gian lận” | Phát hiện yêu cầu thanh toán bất thường bằng các trường giao dịch đã xác định, trong thời hạn điều tra có kiểm soát |
| “Huấn luyện AI” | Đánh giá một mô hình phân loại phiếu hỗ trợ trên dữ liệu đã được loại bỏ thông tin nhận dạng theo phương pháp được phê duyệt |

Mô tả cụ thể giúp đối chiếu **nhu cầu trường dữ liệu**, bên nhận, tác động và tiêu chí kết thúc sử dụng.

## 3. Những tín hiệu kích hoạt purpose change review

Không chỉ sản phẩm mới mới tạo ra mục đích mới. Một thay đổi schema hoặc một đường xuất dữ liệu cũng có thể mở rộng phạm vi xử lý.

| Tình huống | Cần hỏi gì? | Ví dụ |
|---|---|---|
| **Thêm mục đích nghiệp vụ** | Hoạt động mới nhằm đạt kết quả khác mục đích cũ không? | Email giao dịch → quảng cáo |
| **Tái sử dụng dữ liệu cho AI/ML** | Mục đích huấn luyện/suy luận có nằm trong phạm vi đã thông báo và đánh giá không? | Ticket hỗ trợ → dữ liệu huấn luyện chatbot |
| **Đối tượng nhận mới** | Bên nhận dùng dữ liệu thay mặt hay tự quyết mục đích? | Chia sẻ lịch sử đơn cho đối tác |
| **Mở rộng dữ liệu/phạm vi** | Có thêm trường, bản ghi, thời kỳ, người dùng hoặc nhóm nhạy cảm không? | Từ thống kê tháng → lịch sử từng khách hàng |
| **Thay đổi kết quả hoặc quyết định** | Dữ liệu dùng để dự đoán, xếp hạng, loại trừ hay tác động đến người dùng không? | Từ báo cáo doanh thu → chấm điểm rủi ro cá nhân |
| **Kéo dài lưu giữ** | Dữ liệu giữ lâu hơn để làm gì? | Giữ log 2 năm để khai thác hành vi |
| **Ghép dữ liệu nguồn khác** | Việc nối có làm tăng khả năng nhận dạng hay tạo suy luận mới không? | Nối hành vi mua với hồ sơ bên ngoài |
| **Chuyển tiếp/đưa sang môi trường khác** | Đích mới có sử dụng dữ liệu cho mục đích khác không? | Export production sang sandbox của nhà cung cấp |
| **Thay đổi cách dùng cùng trường** | Cách dùng mới có ngoài kỳ vọng ban đầu không? | Số điện thoại giao hàng → tạo tệp tiếp thị |

Một thay đổi thuần kỹ thuật, chẳng hạn chuyển database sang máy chủ khác nhưng giữ nguyên mục đích, trường, người truy cập và thời hạn, **có thể không phải thay đổi mục đích**. Tuy nhiên, nó vẫn phải được đánh giá theo quy trình thay đổi vị trí, nhà cung cấp, bảo mật và luồng dữ liệu nếu phát sinh rủi ro mới.

Nếu chưa chắc mục đích có thay đổi, ghi trạng thái `needs_review` và thu thập thêm thông tin; không tự coi mọi mục đích mới là “cải thiện dịch vụ” để bỏ qua đánh giá.

## 4. Luồng đánh giá từ đề xuất đến quyết định

### Bước 1: Đăng ký yêu cầu và khóa phạm vi

Người đề xuất ghi rõ:

- **Mục đích mới:** hành động, kết quả, nhóm người bị tác động và tiêu chí hoàn thành.
- **Nguồn:** dataset/field, nguồn gốc thu thập, phiên bản thông báo/chính sách có liên quan.
- **Thao tác:** đọc, lưu, so khớp, nối, xuất, dự đoán, chia sẻ, huấn luyện, xóa.
- **Bên nhận:** dịch vụ, nhân viên, nhóm, nhà cung cấp và bên nhận tiếp theo.
- **Địa điểm:** nơi xử lý, lưu, backup, log, cache, hệ thống phân tích và dữ liệu thử nghiệm.
- **Phạm vi:** số lượng/loại bản ghi, độ chi tiết, thời gian lịch sử và lịch chạy.
- **Thời hạn:** mục đích bắt đầu/kết thúc khi nào, retention nào được đề xuất.
- **Phương án thay thế:** có thể sử dụng dữ liệu tổng hợp, giả lập hoặc thu thập mới với thông tin phù hợp không?

**Điều kiện trước đánh giá:** cấm dùng luồng production mới khi yêu cầu còn chưa được quyết định. Một bản nháp hợp đồng hoặc ticket không tương đương phê duyệt.

### Bước 2: Khôi phục ngữ cảnh mục đích ban đầu

Đọc purpose record, inventory, data map, hợp đồng và những thông tin đã cung cấp cho chủ thể. Xác định:

- Dữ liệu được cung cấp trong hoàn cảnh nào?
- Điều gì người cung cấp dữ liệu có thể kỳ vọng về cách xử lý tiếp?
- Dữ liệu được thu trực tiếp hay nhận từ bên thứ ba với ràng buộc gì?
- Có lựa chọn hoặc hạn chế của chủ thể, ví dụ lựa chọn nhận quảng cáo, hay không?
- Chính sách truy cập và retention hiện tại có cho phép kéo dài hoặc chia sẻ như đề xuất không?

Nếu không tìm thấy căn cứ hoặc mô tả mục đích ban đầu, đó là **khoảng trống cần xử lý**, không phải sự cho phép mặc định.

### Bước 3: Đánh giá khả năng phù hợp và các điều kiện áp dụng

Xem xét quan hệ giữa mục đích cũ và mới, bối cảnh thu thập, loại dữ liệu, tác động đến chủ thể và các biện pháp bảo vệ dự kiến. **Không kết luận chỉ bằng tên chức năng hay việc cùng một công ty xử lý.**

Sau đó, tách câu hỏi về tính phù hợp của mục đích khỏi câu hỏi về **cơ sở được phép xử lý**. Một hoạt động có vẻ liên quan vẫn có thể cần điều kiện, thông tin, lựa chọn, đánh giá hoặc căn cứ riêng theo quy định áp dụng. Ngược lại, có tình huống quy định cho phép xử lý tiếp theo theo điều kiện cụ thể; người đánh giá phải căn cứ vào bối cảnh thực tế.

### Bước 4: Phân tích rủi ro và mức nhạy cảm của đầu ra

Đánh giá dữ liệu gốc và **dữ liệu phái sinh sau khi nối, lọc, suy luận hoặc chấm điểm**:

- Có danh tính trực tiếp/gián tiếp, thông tin tài chính, vị trí cụ thể, bí mật, dữ liệu cần bảo vệ đặc biệt?
- Có thể suy ra hành vi hoặc trạng thái cá nhân từ dữ liệu kết hợp?
- Có quyết định tự động hoặc xử lý có thể tác động đáng kể đến cá nhân?
- Ai có thể xem dữ liệu bản rõ, xuất hàng loạt, tải xuống hoặc nối với dữ liệu khác?
- Có vùng hạ tầng, nhà cung cấp hoặc thời hạn xử lý mới?
- Có rủi ro do lưu trữ lâu hơn, dùng dữ liệu cũ hoặc chất lượng dữ liệu không phù hợp mục đích?

Khi độ rủi ro cao, có thể cần **đánh giá tác động chuyên sâu** theo chính sách tổ chức và nghĩa vụ áp dụng. Không áp dụng kết luận pháp lý một cách tự động chỉ từ số lượng trường hoặc một thang điểm tùy ý.

### Bước 5: Chứng minh tính cần thiết và tối thiểu hóa

Với từng trường, yêu cầu câu giải thích có thể kiểm chứng: *“Để thực hiện X, hệ thống cần trường Y với độ chính xác Z trong thời gian T.”*

Nếu không giải thích được, không đưa trường vào mục đích mới. Xem các phương án:

1. **Không xử lý:** mục đích mới không yêu cầu dữ liệu cá nhân.
2. **Tổng hợp:** chỉ cần số đếm, trung bình, tổng tiền theo nhóm phù hợp.
3. **Giảm độ chi tiết:** dùng nhóm tuổi hoặc vùng rộng thay vì ngày sinh/địa chỉ cụ thể.
4. **Giả lập hoặc dữ liệu tổng hợp:** đặc biệt với kiểm thử và phát triển mô hình.
5. **Masking hoặc tokenization:** chỉ cung cấp phần người nhận được phép dùng, đánh giá khả năng nối lại.
6. **Thu thập mới một cách phù hợp:** khi mục đích mới cần dữ liệu khác với phạm vi ban đầu.
7. **Giới hạn bản ghi:** chỉ các đơn đang xử lý, tenant phù hợp hoặc khoảng thời gian thật sự cần.

Pseudonymization, hashing hoặc encryption **không tự làm dữ liệu trở thành vô danh** hay tự hợp thức hóa mục đích mới. Phải đánh giá khả năng tái nhận dạng và việc còn giữ khóa hoặc bảng ánh xạ.

### Bước 6: Đánh giá bên nhận, luồng và vòng đời

Dùng data map xác định đường đi **source → transform → destination → onward recipient**. Tại mỗi vị trí, ghi:

- Nhãn nhạy cảm của dữ liệu đầu ra.
- Bên nhận, owner, mục đích và phân quyền.
- Khả năng ghi log, cache, queue, staging, backup, export.
- Khu vực/vị trí xử lý và các nghĩa vụ chuyển dữ liệu liên quan.
- Trigger xóa, thời hạn và trách nhiệm xác nhận xử lý.
- Ảnh hưởng lên quyền, lựa chọn và yêu cầu của chủ thể.

Nếu bên nhận có thể dùng dữ liệu cho mục đích độc lập hoặc chuyển tiếp, cần đánh giá rõ hoạt động đó; không gọi chung là “nhà cung cấp đã ký hợp đồng” rồi bỏ qua.

### Bước 7: Quyết định, thực thi và giám sát

Kết quả có thể là:

| Kết quả | Khi nào sử dụng | Việc cần làm |
|---|---|---|
| **Approved** | Căn cứ và kiểm soát đã đủ, phạm vi được xác định | Cập nhật purpose register, policy, quyền và data map |
| **Approved with conditions** | Chỉ cho phép sau khi loại trường, giới hạn bên nhận hoặc hoàn thành điều kiện cụ thể | Ghi điều kiện, owner, bằng chứng và chỉ mở luồng khi điều kiện đã đạt |
| **Needs clarification** | Thiếu căn cứ, thông tin bên nhận, đánh giá rủi ro hoặc retention | Chặn triển khai luồng mới, thu thập bằng chứng |
| **Requires separate authorization/process** | Mục đích mới phải đi qua cơ chế thông tin/chấp thuận/căn cứ riêng tùy trường hợp | Thực hiện cơ chế áp dụng trước khi dùng dữ liệu |
| **Rejected** | Không có mục đích cần thiết, vượt phạm vi cho phép hoặc rủi ro không được xử lý | Không triển khai, thu hồi cấu hình/đường xuất thử nghiệm |

Một quyết định “Approved with conditions” chỉ có hiệu lực khi **điều kiện đã được thực hiện và xác minh**. Không ghi “được duyệt” cho luồng đã triển khai khi mục đích hoặc phạm vi đang chờ xem xét.

## 5. Khung đánh giá tính phù hợp giữa mục đích cũ và mới

Một khung phân tích thường xét các yếu tố dưới đây. Đây là **các câu hỏi để lập luận**, không phải thuật toán tính điểm hoặc kết luận pháp lý tự động.

| Yếu tố | Câu hỏi chính | Ví dụ ít rủi ro hơn | Ví dụ đáng lo ngại hơn |
|---|---|---|---|
| **Mối liên hệ mục đích** | Mục đích mới gần mục đích thu thập đến đâu? | Đo số lần gửi thông báo thất bại nhằm vận hành chính thông báo đó | Dùng danh sách email giao dịch cho quảng cáo bên thứ ba |
| **Ngữ cảnh và kỳ vọng** | Người cung cấp dữ liệu có thể hợp lý kỳ vọng hoạt động mới không? | Kiểm tra trạng thái đơn khi người mua yêu cầu hỗ trợ | Phân tích chi tiết hành vi mua để tạo hồ sơ ngoài ngữ cảnh mua hàng |
| **Loại và độ nhạy cảm** | Dữ liệu có trực tiếp/gián tiếp định danh hoặc nhạy cảm không? | Chỉ số tổng hợp đủ lớn, đã đánh giá suy luận | Gửi địa chỉ, số điện thoại, lịch sử chi tiết |
| **Hậu quả đối với chủ thể** | Có gây bất lợi, giám sát, phân biệt, mất quyền kiểm soát hoặc ảnh hưởng khác không? | Thống kê lỗi hệ thống không gắn cá nhân | Chấm điểm cá nhân làm thay đổi quyền sử dụng dịch vụ |
| **Biện pháp bảo vệ** | Có giảm trường, tách mục đích, giới hạn truy cập, mã hóa, masking, retention không? | Chỉ dữ liệu cần, giới hạn thời gian, không export | Bên nhận có quyền tải toàn bộ và dùng tiếp tùy ý |
| **Điều kiện/căn cứ xử lý** | Mục đích mới có đáp ứng các yêu cầu áp dụng không? | Hồ sơ căn cứ và giới hạn đã được đánh giá | Dựa hoàn toàn vào việc “trước đây đã thu thập” |
| **Thông tin và lựa chọn** | Có phải cập nhật thông báo hoặc thực hiện lựa chọn/đồng ý thích hợp không? | Đã hoàn thành quy trình thông tin tương ứng | Bỏ qua lựa chọn liên hệ hoặc cam kết ban đầu |
| **Vòng đời** | Có phát sinh lưu giữ dài hơn hoặc bản sao mới không? | Tập trung gian ngắn hạn, có quy tắc xóa | Giữ dữ liệu vô thời hạn để “dùng sau” |

Hãy ghi **lập luận cho từng yếu tố**, có nguồn bằng chứng và phản biện khi cần. Một trường hợp dùng ít cột hơn vẫn có thể là thay đổi mục đích đáng kể nếu đầu ra tạo tác động mới. Một hoạt động kỹ thuật gần mục đích cũ vẫn có thể thiếu điều kiện pháp lý hoặc biện pháp bảo vệ cần thiết.

### 5.1. Ba tình huống dễ nhầm

**Tình huống A: Theo dõi lỗi của dịch vụ gửi email**

Mục đích cũ: gửi email xác nhận đơn. Mục đích mới được mô tả: thống kê lỗi gửi để bảo đảm thông báo hoạt động. Có quan hệ chức năng tương đối gần, nhưng **không có lý do để log toàn bộ địa chỉ và nội dung email** nếu tỷ lệ thành công và mã lỗi là đủ. Thay đổi có thể được xem xét như hoạt động hỗ trợ vận hành, vẫn phải cập nhật luồng log và retention.

**Tình huống B: Sử dụng email đơn hàng cho tiếp thị**

Mục đích cũ: hoàn tất giao dịch và gửi thông báo đơn. Mục đích mới: mời mua sản phẩm. Không thể suy luận quyền tái sử dụng từ trạng thái “có email”. Phải xem căn cứ xử lý, phạm vi lựa chọn nhận marketing, thông tin đã cung cấp, bên nhận mới và quy trình cập nhật khi người dùng thay đổi lựa chọn. Nếu thiếu điều kiện, **không chạy chiến dịch**.

**Tình huống C: Dùng dữ liệu ticket hỗ trợ để huấn luyện trợ lý AI**

Mục đích cũ: giải quyết sự cố cụ thể của khách hàng. Mục đích mới: tạo một bộ dữ liệu huấn luyện dài hạn, có thể phục vụ nhiều sản phẩm. Cần đánh giá riêng mục đích mới, thông tin nhạy cảm trong hội thoại, khả năng mô hình ghi nhớ/tiết lộ, nhà cung cấp, thời gian lưu và quy trình xóa. Có thể ưu tiên **dữ liệu giả lập hoặc tài liệu đã được biên tập và kiểm chứng**, thay vì đưa toàn bộ ticket thô sang pipeline.

## 6. Hồ sơ đánh giá thay đổi mục đích

Hồ sơ phải đủ cụ thể để người triển khai và người kiểm toán hiểu **đã chấp thuận điều gì**, không chỉ thấy một ô `approved: true`.

Ví dụ metadata YAML phục vụ tài liệu học tập:

~~~yaml
review_id: pcr-2026-014
requested_by: analytics-team
owner: order-platform-team
old_purpose:
  id: order_fulfillment
  description: Xử lý và hoàn thành đơn hàng
  evidence_ref: policies/purpose/order-fulfillment
new_purpose:
  id: monthly_revenue_reporting
  description: Báo cáo doanh thu theo tháng và vùng đủ rộng
  intended_users: [finance_analysts]
source:
  datasets: [commerce.orders, commerce.customers]
  proposed_fields:
    - order_total
    - placed_at
    - delivery_region
    - customer_id
assessment:
  relationship: related_but_distinct_reporting_use
  expectations: review_completed
  processing_basis_review: pending
  reidentification_risk: needs_group_size_assessment
  recipients: [analytics_warehouse]
  new_locations: [loc-analytics-staging, loc-warehouse]
  retention_policy_ref: policies/analytics-aggregates
minimization:
  output_fields: [month, region, order_count, revenue_total]
  prohibited_output_fields: [name, email, phone, delivery_address]
  intermediate_identifier_use: under_review
safeguards:
  schema_allowlist: required
  access_scope: finance_aggregate_read
  logging: metadata_only
  deletion_propagation: required_if_intermediate_personal_data
decision:
  status: needs_clarification
  blocking_items:
    - processing_basis_review
    - group_size_and_inference_review
  approved_by: null
  effective_at: null
~~~

Trong ví dụ, `needs_clarification` nghĩa là **chưa được phép mở luồng mới**. Trường `customer_id` có thể dùng tạm trong pipeline để tính số khách hàng duy nhất nhưng cần chứng minh tính cần thiết, quyền và retention; không mặc định bỏ qua đánh giá vì mã này không phải tên hoặc email.

Hồ sơ thực tế nên thêm phiên bản, ngày rà soát tiếp theo, thẩm quyền quyết định, kiểm tra điều kiện khi go-live và liên kết tới data contract hoặc policy enforcement. Không ghi dữ liệu cá nhân thật vào hồ sơ phê duyệt.

## 7. Ví dụ xuyên suốt: từ xử lý đơn hàng sang phân tích và marketing

Giả sử hệ thống nguồn có:

~~~text
customers(
  customer_id, full_name, email, phone,
  birth_date, marketing_opt_in
)
orders(
  order_id, customer_id, placed_at, order_total,
  delivery_address, delivery_region, order_status
)
payment_methods(
  customer_id, payment_token
)
~~~

Mục đích hiện tại gồm **xử lý đơn**, **thông báo giao dịch** và **thanh toán**. Hai nhóm đề xuất thay đổi:

- Nhóm BI muốn tính doanh thu theo tháng, vùng.
- Nhóm marketing muốn xuất danh sách email của khách hàng “đã mua nhiều lần” cho nhà cung cấp chiến dịch.

### 7.1. Phân tích đề xuất của BI

Đầu ra mong muốn có thể chỉ là:

| Trường đầu ra | Lý do | Có cần dữ liệu gốc định danh ở đầu ra không? |
|---|---|---|
| `month` | Nhóm thời gian | Không |
| `region` | Nhóm khu vực đủ rộng | Không |
| `order_count` | Đo số đơn | Không |
| `revenue_total` | Tổng doanh thu | Không |

Không cần đưa `email`, `phone`, `birth_date` hoặc `payment_token` vào warehouse báo cáo. Nếu ETL đang nối dữ liệu người dùng để xác định vùng, nên xem xét liệu `orders.delivery_region` đã đủ. Nếu cần nối, giới hạn thời gian tồn tại và quyền của tập trung gian.

Ví dụ truy vấn báo cáo trên **view đã được cho phép và được giảm trường**:

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS revenue_month,
    delivery_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_order_reporting_source
GROUP BY DATE_TRUNC('month', placed_at), delivery_region;
~~~

`authorized_order_reporting_source` là view nguồn giả định đã được kiểm soát mục đích, quyền và phạm vi. Báo cáo còn cần kiểm tra **nhóm nhỏ, truy vấn chênh lệch và khả năng kết hợp với nguồn khác**; việc tổng hợp không tự chứng minh dữ liệu đã hoàn toàn vô danh.

**Quyết định có thể có:** yêu cầu hoàn tất đánh giá mục đích/căn cứ, giới hạn schema, bảo vệ dữ liệu trung gian và thử nghiệm rủi ro suy luận trước khi bật pipeline.

### 7.2. Phân tích đề xuất của marketing

Marketing dự kiến cần `email` và danh sách khách hàng đã mua nhiều lần. Câu hỏi cần làm rõ gồm:

- Có căn cứ/điều kiện nào cho phép dùng email và lịch sử mua để gửi hoặc cá nhân hóa quảng cáo?
- `marketing_opt_in` đại diện cho phạm vi gì, lúc nào có hiệu lực, có thể thay đổi/thu hồi ra sao?
- Tại thời điểm tạo danh sách, khách hàng có còn thuộc tập được phép liên hệ không?
- Nhà cung cấp chiến dịch có được dùng email cho mục đích của họ hay chuyển tiếp không?
- Có cần truyền lịch sử giao dịch chi tiết, hay chỉ cần phân nhóm đã được phê duyệt?
- Có thể thực hiện lựa chọn và gửi thông báo ngay tại hệ thống nguồn để giảm chia sẻ?
- Bản xuất, log của chiến dịch và bản sao phía nhà cung cấp được xử lý khi kết thúc thế nào?

Nếu thiếu bằng chứng về phạm vi sử dụng phù hợp, trạng thái phải là **chờ đánh giá hoặc từ chối**. Không dùng `marketing_opt_in = true` như căn cứ tự động cho mọi chiến dịch hoặc đối tác; ý nghĩa của thuộc tính và quyền xử lý cần được xác minh theo thông tin đã cung cấp và quy định áp dụng.

### 7.3. So sánh quyết định

| Tiêu chí | Báo cáo doanh thu BI | Chiến dịch marketing |
|---|---|---|
| Mục đích mới | Thống kê vận hành/tài chính | Liên hệ hoặc định hướng hành vi mua |
| Dữ liệu tối thiểu | Tháng, vùng, số đơn, tổng doanh thu | Thông tin liên hệ đủ điều kiện, phân nhóm nếu được phép |
| Định danh trực tiếp ở đầu ra | Không cần | Có thể cần để liên hệ |
| Bên nhận | Warehouse và người dùng BI | Hệ thống chiến dịch, nhà cung cấp và bên nhận tiếp theo |
| Rủi ro chính | Tái nhận dạng từ nhóm nhỏ/dữ liệu trung gian | Sử dụng ngoài kỳ vọng, chia sẻ ngoài phạm vi |
| Điều kiện bảo vệ | Projection, tổng hợp, giới hạn truy vấn/retention | Kiểm tra phạm vi cho phép, lựa chọn liên hệ, tối thiểu hóa và xóa tại đích |
| Kết luận ban đầu | Cần hoàn tất đánh giá và kiểm soát | Không mở luồng khi chưa xác định đủ điều kiện |

Không có câu trả lời mặc định “BI được, marketing không được” cho mọi tổ chức. Sự khác biệt là **các câu hỏi, biện pháp và bằng chứng bắt buộc phải xem xét**.

## 8. Thiết kế data flow để ngăn sử dụng sai mục đích

Một kiến trúc nên phân biệt **dữ liệu được thu**, **quyền theo mục đích** và **dữ liệu được xuất**.

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu<br/>có classification"] --> B["Purpose registry<br/>mục đích đang được phép"]
    B --> C["Policy gate<br/>identity + purpose + scope"]
    C --> D["Projection / masking<br/>chỉ trường được duyệt"]
    D --> E["Bên nhận được duyệt"]
    E --> F["Retention / deletion<br/>theo flow"]
    G["Purpose change request"] --> H{"Review + quyết định"}
    H -->|"Đủ điều kiện"| B
    H -->|"Chưa đủ / từ chối"| I["Giữ chặn luồng mới"]
    E --> J["Audit metadata<br/>không chứa plaintext"]
~~~

**Review không thay thế enforcement.** Ngay cả khi mục đích mới được chấp thuận, hệ thống phải giới hạn dữ liệu tại các đường truy cập: API, view, data pipeline, job chạy nền, export và người dùng trực tiếp.

### 8.1. Giả mã kiểm soát purpose tại điểm truy cập

~~~text
function exportDataForPurpose(actor, purposeId, datasetId, requestedScope):
    decision = purposeRegistry.getCurrentDecision(purposeId, datasetId)

    require(decision.status == "approved")
    require(decision.conditionsSatisfied == true)
    requireAuthorized(actor, purposeId, datasetId, requestedScope)

    allowedFields = decision.allowedFields
    allowedRecords = resolveRecordScope(actor, decision, requestedScope)

    data = queryOnlyAllowedProjection(
        datasetId,
        allowedFields,
        allowedRecords
    )

    output = applyApprovedTransformations(data, decision)
    auditMetadataOnly(actor, purposeId, datasetId, allowedFields, requestedScope)

    sendOnlyToApprovedRecipient(output, decision.recipientId)
~~~

Đây là **giả mã mô tả hành vi**, không phải sản phẩm policy engine. Trong triển khai thật, kiểm tra danh tính, phạm vi bản ghi, tenant và quyền xuất phải thực hiện trên nguồn dữ liệu tin cậy. Không nhận `purposeId` do client tự khai rồi coi đó là bằng chứng được phép dùng dữ liệu; phải đối chiếu với danh tính dịch vụ, tác vụ và quyết định hiện hành.

### 8.2. Data contract theo mục đích

Một data contract cho warehouse doanh thu có thể ghi:

~~~yaml
contract_id: orders-monthly-revenue-v2
purpose_id: monthly_revenue_reporting
producer: orders-platform
recipient: analytics-platform
fields:
  - revenue_month
  - region
  - order_count
  - revenue_total
prohibited_fields:
  - customer_id
  - email
  - phone
  - birth_date
  - delivery_address
  - payment_token
controls:
  aggregation_review: required
  schema_allowlist: required
  cross_tenant_access: denied
  bulk_export: approved_reports_only
  audit: metadata_only
retention_policy_ref: policies/monthly-revenue-report
change_control:
  require_purpose_review_on:
    - new_field
    - new_recipient
    - new_use_case
    - extended_retention
~~~

Một contract chỉ là cam kết ở dạng dữ liệu; cần **kiểm tra schema, policy và quyền thật** để không truyền thêm trường khi nguồn thay đổi hoặc khi công cụ BI tự dùng `SELECT *`.

### 8.3. Thực thi phân tách purpose

Các lựa chọn bổ trợ:

- **View hoặc schema chuyên biệt** cho từng mục đích, thay vì cấp bảng đầy đủ cho nhiều dịch vụ.
- **RBAC/ABAC** kết hợp danh tính, mục đích, nhiệm vụ, tenant, thời gian và mức nhạy cảm.
- **Allowlist outbound fields** theo từng data contract/recipient.
- **Purpose tags** trong data catalog và lineage; kiểm tra khi pipeline đổi input/output.
- **Audit metadata** ghi actor, purpose, resource, hành động và quyết định; tránh log bản rõ.
- **Quy trình thu hồi** quyền, job, token truy cập và bản sao khi mục đích hết hiệu lực.

Không thay thế kiểm soát theo mục đích bằng “đã mã hóa” hay “chỉ dịch vụ nội bộ truy cập”. Dịch vụ có khóa giải mã vẫn có thể sử dụng bản rõ sai mục đích.

## 9. Retention và deletion khi mục đích thay đổi

Một thay đổi mục đích dễ dẫn đến hiện tượng **purpose creep**: dữ liệu tiếp tục được giữ “phòng khi cần” dù mục đích trước đã kết thúc. Đánh giá phải lập kế hoạch vòng đời cụ thể cho từng loại dữ liệu và từng vị trí.

Ví dụ cùng dữ liệu email:

| Luồng/mục đích | Dữ liệu cần | Sự kiện kết thúc tham khảo | Câu hỏi khi xóa |
|---|---|---|---|
| Xử lý đơn hàng | Thông tin liên hệ giao dịch cần thiết | Hoàn tất mục đích và các nghĩa vụ liên quan | Có còn căn cứ lưu cho hỗ trợ/tranh chấp không? |
| Thông báo giao dịch | Email, mã sự kiện cần gửi | Hoàn thành tác vụ và nghĩa vụ lưu liên quan | Queue, retry, log/provider còn bản sao không? |
| Chiến dịch đã được phép | Liên hệ và thuộc tính chọn lọc theo phạm vi | Kết thúc chiến dịch, thay đổi lựa chọn hoặc thời hạn chính sách | Danh sách export/nhà cung cấp có xử lý yêu cầu không? |
| Báo cáo doanh thu | Chỉ số tháng/vùng | Theo chính sách báo cáo/tài chính | Bảng trung gian có còn định danh hoặc khóa nối không? |

Quy tắc cần phân biệt **mục đích cũ vẫn tiếp tục**, **mục đích mới được phép** và **mục đích đã hết**. Nếu mục đích cũ kết thúc nhưng có một mục đích khác còn căn cứ để giữ một phần dữ liệu, chỉ giữ **phần cần thiết** theo chính sách đó; không mặc định giữ mọi bản sao.

Quy trình đề xuất:

1. Xác định mọi bản ghi, trường, dữ liệu phái sinh và bản sao bị ảnh hưởng.
2. Liên kết mỗi vị trí/bản sao với những mục đích còn đang có hiệu lực.
3. Với các mục đích hết hiệu lực, xử lý xóa, ẩn, ngừng truy cập hoặc chuyển trạng thái theo nghĩa vụ và chính sách.
4. Kiểm soát warehouse, search index, cache, queue, log, export, dữ liệu kiểm thử và đối tác.
5. Với backup không hỗ trợ xóa từng bản ghi tức thời, dùng chính sách vòng đời và **tái áp yêu cầu xóa khi phục hồi**.
6. Lưu chứng cứ hoàn thành, ngoại lệ được phê duyệt, owner và điểm rà soát.

**Không thể chứng minh mọi dữ liệu đã được xóa chỉ bằng việc xóa bảng nguồn hoặc hủy một khóa dùng chung.** Phải xem xét bản rõ, khóa dự phòng, tập dữ liệu phái sinh và bản sao ở bên nhận.

## 10. Các đường rò rỉ mục đích dễ bị quên

### 10.1. Log và monitoring

Nhóm sản phẩm muốn nghiên cứu hành vi người dùng từ log lỗi. Nếu log chứa email, địa chỉ hoặc request body được ghi để chẩn đoán sự cố, việc chuyển sang phân tích hành vi có thể là **mục đích khác**. Nên xác định xem metadata không định danh có đủ không, giảm log ngay từ nguồn và đánh giá lại retention trước khi dùng.

### 10.2. Data warehouse và data lake

ETL thường xuất nguyên bảng để “dễ phân tích về sau”. Đó là dấu hiệu scope không gắn với mục đích cụ thể. Khi mở báo cáo mới, phải so lại trường cần, bản ghi, quyền BI, lịch sử dữ liệu và nguy cơ nối nguồn; không suy ra mọi use case analytics đã được phê duyệt chỉ vì dữ liệu có trong warehouse.

### 10.3. Bản sao thử nghiệm và staging

Chuyển dữ liệu production sang staging để phát triển tính năng có thể tạo ra **người nhận, môi trường và mục đích mới**. Ưu tiên dữ liệu tổng hợp/giả lập. Nếu cần dữ liệu thật trong tình huống được phê duyệt, phải ghi phạm vi, người có quyền, biện pháp giảm nhạy cảm, retention và xóa.

### 10.4. Nhà cung cấp và bên nhận tiếp theo

Một đối tác ban đầu chỉ xử lý thông báo giao dịch nhưng sau đó muốn dùng dữ liệu để đo hiệu quả quảng cáo hoặc đào tạo mô hình riêng. Đó là sự thay đổi phải được đánh giá tại **bên nhận**, kể cả khi doanh nghiệp nguồn không đổi một dòng code. Cần kiểm tra quyền sử dụng tiếp, hợp đồng, nhà thầu phụ, vị trí xử lý, cơ chế chấm dứt và xóa.

### 10.5. AI/ML và dữ liệu phái sinh

Mô hình học từ dữ liệu có thể tạo ra artifact, embedding, chỉ mục, tập huấn luyện và log suy luận. **Xóa dòng dữ liệu nguồn không tự đảm bảo mọi ảnh hưởng của dữ liệu đó đã biến mất khỏi các artifact.** Vì vậy kế hoạch purpose change cần ghi công nghệ, loại dữ liệu được dùng, quyền truy cập, các bản sao, phương thức kiểm soát/xóa và giới hạn kỹ thuật cần đánh giá.

## 11. Chứng cứ và vai trò trong quy trình phê duyệt

| Vai trò | Trách nhiệm điển hình |
|---|---|
| **Người đề xuất** | Mô tả mục đích, lý do cần dữ liệu, trường/bản ghi, kết quả và phương án thay thế |
| **Data owner** | Xác nhận mục đích hiện hành, chất lượng dữ liệu, phạm vi sử dụng và owner của dữ liệu |
| **Product/business owner** | Xác nhận nhu cầu thực, tác động nghiệp vụ và cách giải thích cho người dùng |
| **Security/engineering** | Đánh giá phân quyền, mã hóa, masking, logging, export, data flow và khả năng kiểm soát |
| **Privacy/legal/compliance** | Đánh giá điều kiện/căn cứ áp dụng, thông tin tới chủ thể, nghĩa vụ, hợp đồng và rủi ro |
| **Data platform/vendor owner** | Xác nhận vị trí, ETL, nhà cung cấp, retention và cơ chế xóa/thu hồi ở đích |
| **Người phê duyệt được ủy quyền** | Ghi quyết định, điều kiện, hiệu lực, trách nhiệm và lịch rà soát |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng **trách nhiệm phải được xác định**, nhất là khi dữ liệu nhạy cảm được mở rộng phạm vi hoặc xử lý bởi bên khác.

Tài liệu tối thiểu để truy vết quyết định:

- Đề xuất trước/sau và mục đích hiện hành có nguồn chứng cứ.
- Tập trường, phạm vi bản ghi, nhãn và kết quả biến đổi.
- Ma trận yếu tố đánh giá, các điểm chưa chắc chắn và kết luận.
- Cơ sở/chính sách áp dụng và việc thông tin/cơ chế lựa chọn đã được thực hiện nếu cần.
- Data map cập nhật: nguồn, đích, bên nhận và onward transfer.
- Retention, deletion, kiểm soát kỹ thuật, kết quả thử nghiệm.
- Quyết định, owner, ngày hiệu lực, điều kiện trước go-live, phiên bản và lần rà soát sau.

## 12. Kiểm thử purpose change review trong quy trình triển khai

Không nên chỉ có tài liệu phê duyệt mà không có biện pháp phát hiện khi triển khai khác tài liệu.

| Ca kiểm tra | Kết quả mong đợi |
|---|---|
| Request mục đích mới đang `needs_clarification` | Không cấp quyền truy cập hoặc mở export |
| Pipeline BI thêm `email` vào schema nguồn | Không tự phát cột mới sang đích do allowlist |
| Tài khoản không có quyền báo cáo tài chính yêu cầu export | Bị từ chối và ghi audit metadata |
| Người dùng khác tenant truy cập báo cáo chi tiết | Bị giới hạn theo tenant và quyền |
| Nhà cung cấp đổi đích xử lý hoặc chuyển tiếp | Trigger rà soát lại mục đích/bên nhận/rủi ro |
| Chỉ số tổng hợp có nhóm rất nhỏ | Bị rà soát hoặc giới hạn đầu ra theo chính sách |
| Log exception xuất hiện số điện thoại/địa chỉ | Phát hiện rò rỉ và loại bỏ tại nguồn ghi |
| Mục đích mới hết thời hạn | Thu hồi quyền/job, xử lý bản sao và ghi nhận kết quả |
| Dữ liệu đã xóa được phục hồi từ backup | Kích hoạt lại quy tắc xóa trước khi tái sử dụng |
| Thay đổi lựa chọn liên hệ | Loại khỏi luồng liên hệ không còn đủ điều kiện |
| Reviewer chưa hoàn tất điều kiện trước triển khai | Deployment/release gate giữ trạng thái chưa được phép |

Cơ chế thực thi có thể là policy engine, quy trình review và kiểm tra cấu hình, test contract, hoặc nhiều lớp kết hợp. Tự động hóa có thể ngăn vi phạm đã định nghĩa nhưng **không thay thế đánh giá ngữ cảnh và căn cứ xử lý**.

## 13. Sai lầm phổ biến

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| “Dữ liệu đã tồn tại nên được dùng lại” | Mục đích mở rộng không được đánh giá | Tạo request và xét phạm vi mới trước khi xử lý |
| Mô tả mục đích “cải thiện dịch vụ” quá rộng | Không thể kiểm tra tính cần thiết | Viết kết quả, trường, người nhận, thời gian cụ thể |
| Đồng nhất tính tương thích với tính hợp pháp | Bỏ sót điều kiện riêng cho hoạt động mới | Đánh giá cả bối cảnh mục đích và cơ sở/điều kiện áp dụng |
| Chỉ xem dữ liệu đầu vào | Bỏ sót thông tin suy luận từ join, profile hoặc mô hình | Phân loại lại đầu ra và dữ liệu phái sinh |
| Hash/mã hóa rồi tự coi là vô danh | Dữ liệu vẫn có thể truy ngược hoặc nối lại | Đánh giá khả năng tái nhận dạng và quyền khóa |
| Quyết định “approved” nhưng không giới hạn trường | Pipeline có thể xuất `SELECT *` | Projection/allowlist và data contract |
| Không xem log/queue/backup và dữ liệu thử nghiệm | Có bản sao ngoài mục đích mới | Data map đến từng đích, retention riêng |
| Không tính đến bên nhận tiếp theo | Đối tác dùng dữ liệu ngoài phạm vi | Review thỏa thuận, nhà thầu phụ và onward transfer |
| Không cập nhật thông tin hoặc lựa chọn khi cần | Chủ thể không biết hoặc không kiểm soát hoạt động mới | Quy trình thông tin/quyền phù hợp với từng trường hợp |
| Tự động gộp các mục đích sau khi duyệt | Quyền truy cập lan rộng, khó ngừng một mục đích | Purpose ID riêng, phạm vi quyền và retention riêng |
| Xóa primary rồi đóng ticket | Warehouse, cache, export và đối tác còn dữ liệu | Propagate deletion, kiểm chứng và kiểm soát restore |
| Không tái đánh giá khi schema hoặc use case đổi | Mục đích cũ bị mở rộng âm thầm | Trigger review và phát hiện schema drift |

## 14. Bài thực hành: đánh giá ba đề xuất xử lý tiếp

Một nền tảng lưu:

~~~text
customer_profiles(
  customer_id, email, phone, birth_date, marketing_opt_in
)
orders(
  order_id, customer_id, amount, status,
  delivery_region, delivery_address, placed_at
)
support_tickets(
  ticket_id, customer_id, message_body, created_at
)
~~~

Các mục đích hiện tại đã được khai báo: xử lý đơn và giao hàng; thông báo giao dịch; giải quyết phiếu hỗ trợ. Nhóm sản phẩm đưa ra ba đề xuất:

1. **Báo cáo:** tính tổng doanh thu theo tháng và vùng để lập kế hoạch tồn kho.
2. **Tiếp thị:** xuất email và lịch sử mua hàng cho một đối tác xây chiến dịch cá nhân hóa.
3. **AI hỗ trợ:** dùng nguyên văn `support_tickets.message_body` và email để huấn luyện trợ lý trả lời tự động.

### Yêu cầu

- Với mỗi đề xuất, viết một mục đích cụ thể và chỉ rõ khác biệt so với mục đích hiện tại.
- Liệt kê dữ liệu cần và có thể bỏ, giảm độ chi tiết hoặc thay thế bằng dữ liệu giả/tổng hợp.
- Xác định loại dữ liệu nhạy cảm và rủi ro sau khi JOIN, phân nhóm hoặc xây mô hình.
- Xác định bên nhận, vùng xử lý cần xác minh, dữ liệu phái sinh, backup/log và thời hạn đề xuất.
- Phân tích quan hệ mục đích ban đầu/mới, kỳ vọng, tác động, điều kiện/căn cứ và lựa chọn của chủ thể.
- Đưa ra một trong các quyết định: `approved`, `approved_with_conditions`, `needs_clarification` hoặc `rejected`. Mỗi quyết định phải có **lập luận và bằng chứng cần thu thập**.
- Đề xuất ít nhất ba kiểm soát có thể kiểm chứng trong code/pipeline và cơ chế xóa khi hết mục đích.

### Gợi ý đánh giá

**Đề xuất 1 – báo cáo doanh thu:** có thể giới hạn đầu ra ở tháng, vùng, số đơn và doanh thu. Không cần email, số điện thoại, ngày sinh, địa chỉ chi tiết hoặc văn bản ticket. Nếu pipeline cần dùng `customer_id` để tổng hợp, đánh giá phần trung gian và xóa sau khi xử lý; kiểm tra nguy cơ nhóm nhỏ. Quyết định phù hợp có thể là **chờ làm rõ hoặc duyệt có điều kiện**, phụ thuộc kết quả đánh giá căn cứ, mục đích và rủi ro.

**Đề xuất 2 – tiếp thị:** đây là use case khác với giao dịch; cần làm rõ phạm vi lựa chọn liên hệ, căn cứ xử lý, dữ liệu dùng để phân nhóm, bên nhận/nhà thầu phụ và quyền sử dụng tiếp. Không gửi toàn bộ lịch sử mua hàng mặc định. Nếu thiếu điều kiện xử lý, **chưa cho phép export**. Không suy ra `marketing_opt_in` bao phủ mọi hoạt động chỉ từ tên cột.

**Đề xuất 3 – AI hỗ trợ:** văn bản ticket có thể chứa thông tin nhạy cảm không có trong schema. Huấn luyện mô hình làm phát sinh tập train, embedding, checkpoint/artifact và nhà cung cấp mới; việc xóa/phục hồi cần đánh giá trước. Có thể thử **kịch bản giả lập, văn bản đã biên tập và dữ liệu tổng hợp** trước khi dùng dữ liệu thật. Yêu cầu đánh giá riêng về mục đích, sự cần thiết, an toàn và quyền của chủ thể.

Bài đạt yêu cầu khi người học có thể chỉ ra: *mục đích cũ/mới, ranh giới được phép, loại/trường dữ liệu, rủi ro, bên nhận, quyết định có điều kiện, biện pháp thực thi và vòng đời kết thúc*. Chỉ trả lời “mục đích mới có lợi cho doanh nghiệp” là chưa đủ.

## 15. Checklist trước khi cho phép mục đích mới

- [ ] Mục đích ban đầu có hồ sơ và nguồn bằng chứng rõ ràng.
- [ ] Mục đích mới được mô tả cụ thể, xác định được kết quả và ngày/điều kiện kết thúc.
- [ ] Đã đánh giá mức độ liên hệ giữa hai mục đích, bối cảnh và kỳ vọng ban đầu.
- [ ] Đã đánh giá cơ sở/điều kiện xử lý, thông tin và lựa chọn áp dụng.
- [ ] Có danh sách field, bản ghi, loại dữ liệu và nhãn cho nguồn lẫn đầu ra.
- [ ] Tính cần thiết của mỗi trường đã được chứng minh; đã xem xét phương án giảm dữ liệu.
- [ ] Có đánh giá về khả năng nối dữ liệu, suy luận, nhóm nhỏ và dữ liệu phái sinh.
- [ ] Data map bao phủ bên nhận, nhà thầu phụ, vùng xử lý, log, staging, backup và export.
- [ ] Quyền theo tác vụ, mục đích, vai trò, tenant và bản ghi được kiểm soát.
- [ ] Data contract, schema allowlist và chính sách export đã được cập nhật.
- [ ] Có retention, deletion và cơ chế thu hồi khi mục đích kết thúc.
- [ ] Điều kiện phải hoàn tất trước khi mở luồng được theo dõi và xác minh.
- [ ] Có reviewer, owner, quyết định, version, ngày hiệu lực và lịch rà soát.
- [ ] Khi thay schema, người nhận, mục đích, thời gian lưu hoặc phương pháp xử lý sẽ đánh giá lại.

**Điểm cần ghi nhớ:** Purpose change review bảo đảm dữ liệu đã thu thập **không tự động trở thành nguồn dùng cho bất kỳ mục đích mới nào**. Quy trình tốt bắt đầu từ mục đích rõ ràng, đối chiếu ngữ cảnh/căn cứ, chứng minh tính cần thiết, giới hạn bên nhận và kiểm soát kỹ thuật, rồi duy trì retention và xóa đến tận bản sao cuối cùng.

