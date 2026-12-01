# Financial impact

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **financial impact (tác động tài chính)** của rủi ro hoặc sự cố bảo mật dữ liệu và phân biệt nó với **giá trị thương mại của dữ liệu**, **chi phí triển khai bảo mật** hay chỉ riêng **mức tiền phạt**.
- Phân tích tác động tài chính từ các tình huống ảnh hưởng đến **tính bí mật, tính toàn vẹn và tính sẵn sàng** của dữ liệu, bao gồm chi phí trực tiếp, gián tiếp, trước mắt và kéo dài.
- Liên kết tác động tài chính với **loại dữ liệu, mức phân loại, khối lượng bản ghi, phạm vi người nhận, số bản sao, mục đích xử lý và thời gian lưu giữ**.
- Xây dựng kịch bản rủi ro, xác định các thành phần tổn thất, ước lượng theo khoảng và nêu rõ giả định, độ không chắc chắn, nguy cơ tính trùng.
- Vận dụng các kỹ thuật phân loại, tối thiểu hóa thu thập, masking, giới hạn chia sẻ, retention, xóa, kiểm soát log, backup và dữ liệu kiểm thử để giảm khả năng xảy ra hoặc mức tổn thất.
- Trình bày một đánh giá tác động có thể rà soát, gồm owner, bằng chứng, hạn chế của số liệu và phương án xử lý.

## 1. Financial impact trong bảo vệ dữ liệu là gì?

**Financial impact** là **hậu quả có thể biểu diễn bằng tiền** đối với tổ chức hoặc các bên bị ảnh hưởng khi một rủi ro hoặc sự cố liên quan đến dữ liệu xảy ra. Hậu quả đó có thể phát sinh từ truy cập trái phép, tiết lộ, sửa đổi, phá hủy, thất lạc, sử dụng ngoài mục đích, mất khả dụng hoặc việc tổ chức không xử lý được dữ liệu đúng nghĩa vụ và quy trình áp dụng.

Ví dụ, hệ thống bán hàng lưu tên, điện thoại và địa chỉ giao hàng. Một tệp CSV chứa thông tin của nhiều khách hàng bị chia sẻ tới nơi không được phép. Tác động có thể bao gồm chi phí điều tra, khoanh vùng dữ liệu, khắc phục quyền truy cập, hỗ trợ khách hàng, xử lý khiếu nại, làm việc với đối tác và những khoản tổn thất kinh doanh có thể chứng minh. **Tổng tác động không nhất thiết chỉ là giá trị của file CSV, số bản ghi hoặc một khoản phạt dự đoán**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, đánh giá tác động tài chính là đầu vào để quyết định:

1. Dữ liệu hoặc luồng nào cần được ưu tiên **kiểm kê và phân loại**.
2. Trường, bản ghi hoặc bản sao nào nên **không thu thập hoặc không tạo ra**.
3. Những nơi nào cần **masking, hạn chế truy cập, kiểm soát xuất/chia sẻ**.
4. **Retention và xóa** thế nào để hạn chế dữ liệu tồn đọng mà vẫn đáp ứng mục đích và nghĩa vụ giữ.
5. Chi phí đầu tư cho kiểm soát nào có thể hợp lý so với rủi ro đã được đánh giá.

**Tác động tài chính là một chiều của đánh giá rủi ro, không phải toàn bộ mức độ nghiêm trọng.** Tổn hại quyền riêng tư, an toàn cá nhân, niềm tin, quyền và lợi ích của chủ thể dữ liệu có thể rất lớn dù khó định giá. Không nên xếp một sự cố là ít nghiêm trọng chỉ vì chưa tính ra được khoản tiền.

### 1.1. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| **Financial impact** | Nếu sự cố cụ thể xảy ra, tổn thất hoặc chi phí phát sinh có thể là gì? | Gián đoạn xử lý đơn, chi phí điều tra và khôi phục, khiếu nại |
| **Likelihood / frequency** | Sự cố có khả năng hoặc tần suất xảy ra thế nào trong một khoảng thời gian? | Ước lượng số sự kiện của một kịch bản trong một năm |
| **Financial risk / expected loss** | Kết hợp khả năng xảy ra với mức tổn thất có thể tạo ra phân bố rủi ro nào? | Tổn thất kỳ vọng hàng năm của một kịch bản đã nêu giả định |

Một sự cố có **tổn thất tiềm năng rất cao** nhưng ít khả năng xảy ra vẫn cần xem xét, nhất là khi hậu quả nghiêm trọng hoặc khó phục hồi. Một rủi ro có tác động từng lần thấp nhưng xảy ra thường xuyên cũng có thể gây thiệt hại tích lũy đáng kể.

## 2. Tác động tài chính đến từ những đâu?

Phân tích cần bám vào **kịch bản cụ thể**. Không phải mỗi sự cố đều có tất cả khoản dưới đây; chỉ đưa vào những khoản có đường nhân quả và căn cứ hợp lý.

| Nhóm | Khoản tác động có thể phát sinh | Cần kiểm tra để tránh ước lượng sai |
|---|---|---|
| **Ứng cứu và điều tra** | Phân tích nhật ký, forensics, huy động nhân sự, dịch vụ ứng cứu bên ngoài | Tính chi phí phát sinh thêm hay đã tính trong chi phí vận hành? |
| **Khắc phục và phục hồi** | Sửa lỗi, thay khóa, vá hệ thống, phục hồi dữ liệu, xác minh toàn vẹn, kiểm thử lại | Chi phí sửa chữa có bao gồm cả nâng cấp dài hạn không? |
| **Gián đoạn hoạt động** | Mất lợi nhuận đóng góp do đơn không thực hiện được, chậm giao, năng suất giảm | Phân biệt **doanh thu** với **phần lợi ích kinh tế mất thực sự** |
| **Hỗ trợ và xử lý yêu cầu** | Tổng đài, chăm sóc khách hàng, xác minh khiếu nại, hoạt động khắc phục cho người bị ảnh hưởng | Chỉ đưa chi phí có khả năng phát sinh trong kịch bản |
| **Nghĩa vụ pháp lý và hợp đồng** | Chi phí tư vấn, xử lý tranh chấp, bồi thường, chế tài nếu có căn cứ áp dụng | Không tự gán một mức phạt cố định hoặc coi mọi kịch bản đều bị phạt |
| **Đối tác và nhà cung cấp** | Phối hợp điều tra, thay đổi tích hợp, xử lý yêu cầu hợp đồng, dịch vụ thay thế | Tránh tính trùng khoản bồi hoàn, phí dịch vụ và chi phí nội bộ |
| **Mất khách hàng hoặc cơ hội** | Rời bỏ dịch vụ, giảm tỷ lệ mua lại, hủy hợp đồng, trì hoãn hợp tác | Cần mô hình giả định và bằng chứng; rất dễ phóng đại |
| **Gian lận và tài sản** | Giao dịch giả, hoàn tiền, thất thoát hàng hóa, chi phí xác minh | Chỉ tính phần thiệt hại gắn với kịch bản, sau khi xét khả năng thu hồi |
| **Dữ liệu sai hoặc bị hủy** | Gửi sai đơn, thanh toán sai, tái xử lý, đối soát, làm lại báo cáo | Kiểm tra rủi ro tác động lên tính toàn vẹn, không chỉ lộ thông tin |
| **Chi phí dài hạn** | Đánh giá lại hệ thống, giám sát tăng cường, thay nhà cung cấp, khôi phục niềm tin | Tách khoản bắt buộc do sự cố với đầu tư phát triển dự kiến từ trước |

**Tổn hại cho cá nhân cũng cần được xem xét.** Người bị lộ dữ liệu có thể tốn thời gian, chi phí xử lý gian lận hoặc chịu tổn thất tài chính; tổ chức có thể có trách nhiệm hỗ trợ hay bồi thường tùy hoàn cảnh. Không nên xem chi phí của tổ chức là toàn bộ tác động lên người bị ảnh hưởng.

### 2.1. Chi phí trực tiếp và gián tiếp

**Chi phí trực tiếp** thường gắn ngay với hoạt động ứng cứu/khắc phục: trả phí cho đơn vị ứng cứu, tăng ca, cấu hình lại hệ thống, khôi phục backup, triển khai hotline. Chúng thường dễ lập chứng từ hơn.

**Chi phí gián tiếp** có thể là thời gian gián đoạn, mất đơn hàng, mất năng suất, chậm giao hoặc khách hàng ngừng sử dụng dịch vụ. Chúng thường cần ước lượng với giả định rõ: kỳ quan sát, tỷ lệ phục hồi đơn hàng, biên lợi nhuận đóng góp và hành vi khách hàng.

Hai nhóm không phải lúc nào hoàn toàn tách biệt. Chi phí xử lý thủ công trong thời gian downtime có thể vừa là chi phí vận hành tăng thêm vừa liên quan đến năng suất mất. **Chỉ tính một lần cho cùng tác động kinh tế**.

### 2.2. Ngắn hạn và dài hạn

Một rủi ro dữ liệu có thể tạo chi phí trong nhiều giai đoạn:

- **Ngay lúc phát hiện:** cô lập luồng, xác minh phạm vi, tắt export, điều tra log và backup.
- **Sau đó:** phục hồi, xác định những bản sao bị ảnh hưởng, phối hợp đối tác, xử lý yêu cầu người dùng, cập nhật kiểm soát.
- **Kéo dài:** giải quyết tranh chấp, khắc phục dữ liệu sai tồn đọng, giữ hoặc giảm khách hàng, bảo trì các biện pháp giám sát mới.

Phân tích nên xác định **khung thời gian** như 30 ngày, 12 tháng hoặc toàn bộ vòng đời sự cố; không cộng những khoản thuộc các kỳ khác nhau mà không nói rõ.

## 3. Tác động theo tính bí mật, toàn vẹn và sẵn sàng

Tác động tài chính không chỉ đến từ việc “rò rỉ” dữ liệu. Cùng một dataset có thể tạo rủi ro khác nhau khi bị đọc, sửa hoặc không thể sử dụng.

| Chiều bị ảnh hưởng | Kịch bản ví dụ | Đường dẫn tới hậu quả tài chính |
|---|---|---|
| **Confidentiality – tính bí mật** | Tệp thông tin người mua bị gửi ngoài phạm vi; log chứa token hoặc liên hệ | Điều tra, hỗ trợ, xử lý yêu cầu, tranh chấp và mất niềm tin |
| **Integrity – tính toàn vẹn** | Địa chỉ giao hàng bị thay đổi sai; trường số tiền giao dịch bị sửa; báo cáo đối soát bị nhiễm dữ liệu sai | Gửi nhầm hàng, đối soát lại, hoàn tiền, làm lại công việc, nguy cơ gian lận |
| **Availability – tính sẵn sàng** | Database đơn hàng không truy cập được; cache/backup hỏng khiến quá trình phục hồi kéo dài | Đơn không hoàn tất, vận hành ngừng trệ, phí xử lý thủ công và chi phí khôi phục |
| **Purpose limitation – giới hạn mục đích** | Dữ liệu thu cho giao hàng bị dùng cho chiến dịch khác chưa được đánh giá | Chi phí điều chỉnh quy trình, xử lý khiếu nại và hậu quả từ sử dụng sai |
| **Data lifecycle – vòng đời** | CSV, log hoặc staging còn bản sao hết nhu cầu; dữ liệu đã xóa xuất hiện lại sau restore | Phát hiện, loại bỏ bản sao, điều tra, kiểm tra lại, xử lý yêu cầu liên quan |

Để đánh giá, phải chọn **tài sản + luồng + hành vi sự cố + đối tượng tác động**. Câu “database khách hàng có impact cao” quá chung để dự trù chi phí hoặc chọn kiểm soát hợp lý.

### 3.1. Một loại dữ liệu, nhiều kịch bản khác nhau

Xét dữ liệu `recipient_phone`:

- **Tiết lộ:** số điện thoại trong file xuất bị chia sẻ sai → hậu quả liên quan tới cá nhân và chi phí xử lý sự cố.
- **Sửa sai:** số điện thoại bị thay thành giá trị không đúng → không liên hệ được để giao đơn, phát sinh giao lại và xử lý thủ công.
- **Mất khả dụng:** dịch vụ truy xuất số điện thoại bị gián đoạn → có thể ảnh hưởng các đơn đang chờ giao.
- **Lưu quá lâu:** bản xuất cũ còn ở thư mục chung → tăng phạm vi và thời gian phơi lộ khi có sự cố về sau.

Mỗi kịch bản cần **likelihood, phạm vi dữ liệu, chi phí và kiểm soát khác nhau**. Không nên lấy ước lượng của một kịch bản áp cho tất cả.

## 4. Dữ liệu, bản sao và ngữ cảnh làm thay đổi financial impact

Không có quy tắc “một bản ghi cá nhân tương đương một số tiền cố định”. Tác động phụ thuộc tính chất dữ liệu, quy mô, cách sử dụng và hoàn cảnh.

### 4.1. Những yếu tố có thể khuếch đại tác động

| Yếu tố | Vì sao quan trọng? | Câu hỏi cần xác minh |
|---|---|---|
| **Loại dữ liệu** | Một số loại tạo hậu quả nghiêm trọng hơn khi lộ hoặc bị sửa | Có thông tin liên hệ, chi tiết tài chính, dữ liệu rất riêng tư hay bí mật kinh doanh không? |
| **Khả năng nhận diện** | Dữ liệu có thể liên kết với một người hoặc tài khoản | Có bảng mapping, khóa đối chiếu, dữ liệu bên nhận hỗ trợ tái nhận diện không? |
| **Số bản ghi/chủ thể** | Phạm vi đối tượng chịu ảnh hưởng và khối lượng xử lý thay đổi | Có bao nhiêu bản ghi thực sự bị tác động, bao nhiêu người duy nhất? |
| **Khối lượng bản sao** | Mỗi bản sao tạo thêm bề mặt phơi lộ và công việc điều tra/xóa | Có log, cache, queue, export, backup, test, đối tác nào giữ cùng dữ liệu? |
| **Thời gian tồn tại** | Bản sao giữ lâu làm kéo dài cơ hội xảy ra sự cố | Mục đích còn hiệu lực, retention và cơ chế hết hạn có hoạt động không? |
| **Quyền và phạm vi chia sẻ** | Càng nhiều người/hệ thống nhận, càng khó kiểm soát và khoanh vùng | Ai đọc hoặc tải được, có quyền chuyển tiếp không? |
| **Khả năng phục hồi** | Dữ liệu sai hoặc downtime kéo dài làm tăng chi phí xử lý | RPO/RTO, khả năng restore và phát hiện sự cố thực tế là gì? |
| **Phụ thuộc nghiệp vụ** | Một tài sản có thể nằm trên đường xử lý doanh thu hoặc vận hành quan trọng | Bao nhiêu giao dịch phụ thuộc, có phương án thay thế không? |
| **Độ tin cậy của bằng chứng** | Không biết tài sản, owner hoặc luồng làm phạm vi tổn thất khó ước lượng | Inventory và data map có đầy đủ, cập nhật không? |

**Số lượng bản sao không trực tiếp nhân tuyến tính số tiền thiệt hại.** Một số bản sao cùng chịu chung một sự cố; số người bị ảnh hưởng có thể trùng nhau. Mỗi bản sao vẫn làm thay đổi khả năng bị ảnh hưởng và mức độ khó khăn khi điều tra, khắc phục.

### 4.2. Phân loại cấp trường và cấp tập dữ liệu

Trường `order_status` đứng riêng có thể không nhạy cảm bằng tập kết hợp `customer_name + phone + delivery_address + purchase_history`. Khi xuất file kết hợp nhiều trường, tác động tiềm năng có thể khác đáng kể so với từng cột đơn lẻ.

Vì vậy, khi đánh giá financial impact cần kiểm tra:

1. Nhãn ở cấp **field** có phản ánh đặc tính dữ liệu không?
2. Dataset/bản export có làm tăng khả năng liên kết hoặc rủi ro lộ lọt không?
3. Một bản sao được đưa vào môi trường có **quyền rộng hơn** nguồn không?
4. Đối tác nhận dữ liệu có mục đích, trách nhiệm và thời hạn giữ được xác nhận không?

Không tự động áp mức cao nhất cho mọi dữ liệu cá nhân, cũng không hạ mức bảo vệ khi dữ liệu được hash hoặc masking mà vẫn có khả năng liên kết trở lại.

## 5. Quy trình đánh giá financial impact theo kịch bản

Nên bắt đầu từ một **risk scenario** có thể kiểm chứng thay vì gán tiền cho từng bảng. Quy trình dưới đây có thể áp dụng cho một hệ thống nhỏ hoặc làm đầu vào cho đánh giá rủi ro cấp tổ chức.

### Bước 1 — Mô tả kịch bản đầy đủ

Một kịch bản nên nêu:

- **Tài sản/luồng:** dữ liệu nào và đi qua hệ thống nào.
- **Sự kiện:** tiết lộ, sửa sai, xóa nhầm, mất truy cập hoặc sử dụng sai mục đích.
- **Điểm phát sinh:** export, API, queue, log, backup, staging hay bên thứ ba.
- **Phạm vi ảnh hưởng:** số bản ghi, thời gian, người/hệ thống bị ảnh hưởng và khả năng lan sang nơi khác.
- **Kiểm soát hiện có:** quyền truy cập, masking, retention, giám sát, backup, quy trình xử lý.
- **Đường tạo thiệt hại:** hoạt động kinh doanh hay chủ thể nào bị ảnh hưởng và phát sinh chi phí ra sao.

Ví dụ: “Trong một lần chia sẻ sai quyền, bản CSV xuất từ quy trình giao hàng chứa tên, số điện thoại và địa chỉ của các đơn trong tuần có thể được người không được phép tải; tổ chức phải điều tra những bản copy và xử lý yêu cầu của người bị ảnh hưởng”.

### Bước 2 — Tìm tài sản, bản sao và nguồn bằng chứng

Dùng **data inventory** và **data map** để tìm bảng nguồn, job export, nơi lưu CSV, log thao tác, file tải về, backup và bên nhận. Khi không biết nơi nào đã nhận, ghi `needs_review` và giao owner; không ngầm coi phạm vi là “chỉ một file”.

Bằng chứng phù hợp có thể là:

- Schema và API contract chứng minh loại trường được xử lý.
- Access policy và lịch sử thay đổi cấu hình chia sẻ.
- Số bản ghi hoặc thống kê an toàn theo kỳ, không cần trích xuất dữ liệu thật.
- Báo cáo hoạt động của job, chỉ số downtime và khối lượng đơn bị ảnh hưởng.
- Báo giá dịch vụ ứng cứu, chi phí nhân sự và quy trình xử lý khiếu nại.
- Thỏa thuận, nghĩa vụ và đánh giá của bộ phận phụ trách pháp lý/chính sách.

Dữ liệu kiểm kê và bằng chứng đánh giá **không nên chứa một bản sao dữ liệu cá nhân thô mới** chỉ nhằm tính tổn thất.

### Bước 3 — Phân nhóm hậu quả tài chính

Đối với từng nhóm chi phí, ghi **cơ chế phát sinh**, **đơn vị đo**, **giả định**, **nguồn dữ liệu** và **owner ước lượng**.

| Thành phần | Đơn vị và công thức gợi ý | Nguồn kiểm chứng |
|---|---|---|
| Giờ ứng cứu | Giờ công thực phát sinh × chi phí giờ công thích hợp | Incident ticket, timesheet, đơn giá nội bộ |
| Dịch vụ ngoài | Phí thực tế hoặc báo giá phục vụ kịch bản | Hợp đồng, báo giá, hóa đơn |
| Phục hồi vận hành | Số tác vụ phải làm lại × chi phí tăng thêm mỗi tác vụ | Báo cáo vận hành, lịch sử xử lý |
| Mất đơn | Số đơn thực sự mất × **lợi nhuận đóng góp** mỗi đơn | Đơn hàng, tỷ lệ khôi phục, số liệu tài chính |
| Khiếu nại/hỗ trợ | Số trường hợp dự kiến × chi phí tăng thêm mỗi trường hợp | Thống kê chăm sóc khách hàng |
| Chi phí dài hạn | Mức thay đổi có căn cứ theo kịch bản và khung thời gian | Phân tích kinh doanh, quyết định quản trị |

Ví dụ không nên dùng **toàn bộ doanh thu** của đơn không xử lý để kết luận “thiệt hại” khi có thể giao lại sau đó hoặc tiết kiệm được chi phí biến đổi. Cần phân biệt doanh thu chậm thu, doanh thu mất thực, lợi nhuận đóng góp, chi phí tăng thêm và khoản đã tính ở nhóm khác.

### Bước 4 — Ước lượng theo khoảng hoặc theo các kịch bản

Thông thường không đủ chứng cứ để cho ra một số duy nhất. Có thể lập **thấp / điển hình / cao** hoặc dùng khoảng có giải thích:

- **Mức thấp:** sự cố được phát hiện sớm, số bản sao hạn chế, ít gián đoạn.
- **Mức điển hình:** phạm vi vừa phải theo những gì đã biết, điều tra và khắc phục thông thường.
- **Mức cao:** dữ liệu lan rộng hơn, mất thời gian xác minh, gián đoạn kéo dài hoặc trách nhiệm phát sinh lớn hơn.

Ba mức chỉ là **giả định phục vụ phân tích**, không phải ba xác suất được mặc định bằng nhau hay một dự báo chính xác. Nên ghi rõ điều kiện nào dẫn tới mỗi mức.

### Bước 5 — Kiểm tra trùng lặp, bất định và yếu tố phi tài chính

Tránh:

- Cộng **doanh thu mất** với **lợi nhuận đóng góp mất** cho cùng các đơn.
- Cộng toàn bộ chi phí nhân viên cố định với chi phí thời gian tăng thêm mà không giải thích.
- Tính một vụ khiếu nại ở cả “hỗ trợ” và “bồi thường” nếu hai con số đã bao gồm cùng một khoản.
- Cộng nhiều sự cố tương quan như thể chúng độc lập.
- Tự gán mức phạt, nghĩa vụ hoặc bồi thường pháp lý khi chưa có căn cứ.
- Xem tác động quyền riêng tư hay an toàn cá nhân là bằng 0 chỉ vì chưa đổi được thành tiền.

Nếu thông tin quan trọng chưa biết, đưa vào phần **uncertainty / open question**, chọn biện pháp thận trọng phù hợp và giao người chịu trách nhiệm xác minh.

### Bước 6 — Chọn kiểm soát và đánh giá lại

Kiểm soát có thể giảm **khả năng xảy ra**, **phạm vi dữ liệu chịu ảnh hưởng**, **thời gian phát hiện**, **thời gian khôi phục** hoặc **mức thiệt hại mỗi lần**. Sau khi đề xuất biện pháp, đánh giá lại cùng kịch bản để so sánh trên một cơ sở nhất quán.

Không khẳng định “đã giảm rủi ro” chỉ vì một tài liệu chính sách được xuất bản. Cần có config, quyền truy cập, code, test và bằng chứng vận hành hỗ trợ kết luận.

## 6. Cách tính minh họa

Các công thức dưới đây chỉ là **khung ước lượng**, không phải tiêu chuẩn bắt buộc hoặc con số dùng trực tiếp cho mọi doanh nghiệp.

### 6.1. Tổn thất của một sự kiện

Có thể mô tả:

```text
Loss_per_event
  = incident_response
  + restoration
  + business_interruption
  + customer_support
  + contractual_or_legal_costs_when_applicable
  + other_non_overlapping_costs
```

Từng khoản cần cùng **đơn vị tiền**, khung thời gian, phạm vi và không tính trùng. Một số khoản có thể bằng 0 trong kịch bản; một số chưa thể biết nên phải để dạng khoảng hoặc “cần đánh giá thêm”.

**Ví dụ thuần giả định** về một đợt gián đoạn và khôi phục dữ liệu giao dịch:

| Khoản | Giả định trong bài tập | Giá trị minh họa |
|---|---|---:|
| Điều tra và ứng cứu | Công sức bổ sung và hỗ trợ ngoài | 120 triệu VND |
| Phục hồi và kiểm thử lại | Restore, kiểm tra toàn vẹn và xử lý dữ liệu | 180 triệu VND |
| Thiệt hại kinh doanh | Lợi nhuận đóng góp từ các đơn thực sự mất | 260 triệu VND |
| Hỗ trợ/đối soát tăng thêm | Vận hành thủ công và khách hàng | 90 triệu VND |
| Chi phí liên quan khác | Chỉ tính các khoản không trùng và có căn cứ | 50 triệu VND |
| **Tổng giả định** | | **700 triệu VND** |

Không có dữ liệu thực tế nào được dùng cho bảng trên. Đây không phải mức tổn thất trung bình, không hàm ý luôn phát sinh phí pháp lý hay chế tài. Trong dự án thật, từng dòng phải có **giải thích, nguồn, chủ sở hữu và giới hạn ước lượng**.

### 6.2. Tổn thất kỳ vọng theo năm

Một phép tính đơn giản thường dùng khi đánh giá rủi ro:

```text
Expected_Annual_Loss = Annual_Event_Frequency × Average_Loss_Per_Event
```

Nếu một kịch bản giả định có **tần suất kỳ vọng 0,2 sự kiện/năm** và **tổn thất kỳ vọng có điều kiện 1,5 tỷ VND/sự kiện**, ta có:

```text
0,2 × 1,5 tỷ VND = 0,3 tỷ VND/năm
```

Giá trị **300 triệu VND/năm** là kết quả tính toán theo giả định, **không có nghĩa mỗi năm chắc chắn mất 300 triệu** hoặc cứ 5 năm chính xác xảy ra một lần. Nó cũng không thể hiện đầy đủ sự kiện hiếm nhưng tổn thất rất lớn, rủi ro liên quan nhau hoặc thay đổi môi trường theo thời gian.

Phép tính chỉ hợp lý khi định nghĩa kịch bản, tần suất, chi phí và thời kỳ thống nhất. Nếu không đủ căn cứ định lượng, hãy dùng **đánh giá định tính có chứng cứ**, thay vì đưa xác suất chính xác giả tạo.

### 6.3. Ước lượng downtime

Đối với hoạt động có giao dịch, có thể bắt đầu từ:

```text
Potential_Lost_Contribution
  = Transactions_Permanently_Lost
    × Contribution_Per_Transaction
```

Số giao dịch **bị hoãn** có thể được xử lý sau, nên không tự tính như giao dịch mất. Ngoài ra còn chi phí khôi phục, chuyển xử lý thủ công hoặc phí theo hợp đồng nếu thực sự áp dụng.

Ví dụ, nếu có 1.000 đơn bị ảnh hưởng nhưng 800 đơn được xử lý lại thành công, phần cơ sở ban đầu chỉ là **200 đơn mất**, cần xác minh xem đơn nào thật sự bị mất và giá trị đóng góp thực tế. Không dùng 1.000 đơn nhân doanh thu để mặc định là tổn thất.

## 7. Đánh giá mức tác động khi dữ liệu chưa đủ để quy ra tiền

Nhiều tổ chức dùng thang **Low – Medium – High – Critical** hoặc tên tương đương để sàng lọc. Đây là **thang nội bộ cần được định nghĩa và phê duyệt**, không có mức tiền tuyệt đối áp dụng cho mọi tổ chức.

| Mức minh họa | Đặc điểm tài chính thường xét | Minh họa điều kiện |
|---|---|---|
| **Low** | Chi phí xử lý trong khả năng vận hành thông thường, ảnh hưởng kinh doanh hạn chế | Khoanh vùng nhanh, không mất giao dịch đáng kể |
| **Medium** | Cần điều phối nhiều nhóm, chi phí khắc phục hoặc gián đoạn có ý nghĩa | Phải phục hồi một job và xử lý thủ công nhiều đơn |
| **High** | Tổn thất lớn so với ngưỡng chịu đựng của đơn vị, nhiều tài sản hoặc đối tác ảnh hưởng | Quy trình doanh thu trọng yếu gián đoạn kéo dài, nhiều bản sao cần điều tra |
| **Critical** | Có thể đe dọa khả năng duy trì hoạt động hoặc tạo hậu quả rất nghiêm trọng | Mất toàn vẹn dữ liệu trọng yếu, phục hồi phức tạp và tác động lan rộng |

Các ngưỡng cụ thể cần gắn với **quy mô doanh nghiệp, ngân sách, khả năng chịu đựng rủi ro và mức độ trọng yếu của dịch vụ**. Khi chỉ có tác động định tính, ghi rõ lý do và bằng chứng; không gán nhãn “Critical” chỉ do có từ khóa “personal data”.

### 7.1. Vì sao phải xem thêm phi tài chính?

Có thể xảy ra tình huống chi phí điều tra chỉ ở mức thấp nhưng dữ liệu lộ ra gây nguy cơ đáng kể về an toàn, quyền riêng tư hoặc ảnh hưởng không cân xứng tới một nhóm người. Một ma trận chỉ dùng tiền sẽ bỏ sót các tác động ấy.

Đánh giá mức phân loại và quyết định xử lý cần xem **nhiều chiều tác động**: tài chính, hoạt động, pháp lý/chính sách, uy tín, quyền và lợi ích cá nhân, an toàn và khả năng phục hồi. Điểm tổng hợp phải có quy tắc rõ, tránh để một tác động tài chính thấp xóa đi tác động phi tài chính cao.

## 8. Ví dụ xuyên suốt: bản xuất dữ liệu giao hàng

Một nền tảng bán hàng có dữ liệu `order_id`, tên người nhận, điện thoại, địa chỉ và trạng thái giao hàng. Job tích hợp định kỳ tạo file CSV cho đối tác vận chuyển; nhân viên nội bộ cũng có quyền tải bản xuất. File không có TTL rõ ràng và một số bản cũ nằm trong thư mục chia sẻ.

### 8.1. Kịch bản rủi ro

**Sự kiện:** Một bản CSV cũ được chia sẻ sai người nhận hoặc thư mục có quyền đọc quá rộng.

**Tài sản bị ảnh hưởng:** Dữ liệu giao hàng, những bản CSV, log tải file và các bản sao có thể đã chuyển tiếp.

**Đường gây thiệt hại:** Điều tra nguồn và nơi nhận, dừng chia sẻ, rà soát quyền, hỗ trợ người bị ảnh hưởng theo quy trình, kiểm tra nghĩa vụ xử lý sự cố, dọn dữ liệu tồn đọng và xử lý hậu quả kinh doanh khi có căn cứ.

**Điểm bất định:** Không biết chính xác bao nhiêu file đã được tải, số người duy nhất trong các file, đối tác có lưu tiếp không, trách nhiệm hợp đồng ra sao. Những khoảng trống này cần owner xác minh, không thể tự điền bằng số ước lượng như thể đã có chứng cứ.

### 8.2. Dùng inventory và data map để giới hạn phạm vi

```mermaid
flowchart LR
    O[(Order DB)] -->|Thông tin giao hàng| J[Export Job]
    J -->|CSV theo lô| S[(Object Storage)]
    S -->|Download| U[Nhân viên được cấp quyền]
    S -->|Tệp giao hàng| P[Đối tác vận chuyển]
    J -->|Metadata lỗi| L[(Log Collector)]
    S -->|Backup / Version| B[(Bản sao lưu)]
```

Cần xác minh liệu có file tạm trên server, cache của trình duyệt, bản tải về của nhân viên, kho nhận của đối tác, object version hoặc backup. **Mỗi đường mới được phát hiện có thể làm thay đổi phạm vi điều tra và chi phí**, nhưng không được tự suy rằng tất cả đã bị lộ.

### 8.3. Hành động giảm financial impact

| Phát hiện | Kiểm soát đề xuất | Cơ chế giảm hậu quả |
|---|---|---|
| File chứa mọi đơn và nhiều trường dư | Chỉ xuất đơn đang giao, trường cần thiết; ưu tiên API truy vấn theo phạm vi nếu phù hợp | Giảm lượng dữ liệu có thể bị ảnh hưởng mỗi sự kiện |
| Quyền tải file quá rộng | Phân quyền theo vai trò, đơn/phạm vi, ghi nhận truy cập ở mức cần thiết | Giảm khả năng tiếp cận ngoài nhu cầu và hỗ trợ khoanh vùng |
| Bản xuất tồn tại vô thời hạn | Retention theo mục đích, TTL và quy trình hết hạn có kiểm chứng | Giảm số bản sao tồn đọng và thời gian phơi lộ |
| Log ghi nguyên nội dung export | Redaction/không ghi payload, kiểm tra collector và retry | Tránh thêm một bản sao dữ liệu cá nhân ở hệ thống quan sát |
| Staging dùng file CSV thật | Sinh dữ liệu kiểm thử tổng hợp hoặc biến đổi có đánh giá | Giảm khả năng sự cố lan sang môi trường có quyền khác |
| Không rõ bên nhận và bản sao | Bổ sung inventory/lineage, owner, quy tắc chia sẻ và đầu mối xử lý | Giảm thời gian, nguồn lực và độ bất định khi điều tra |
| Không có quy trình xóa khi hết hạn | Theo dõi xóa ở nguồn, export, cache và bên nhận theo chính sách | Giảm tích lũy bản sao và chi phí xử lý sau này |

Lưu ý: **minimization giúp giảm tổn thất tiềm năng nhưng không thay thế việc bảo vệ dữ liệu còn lại**. Một file chỉ có mười dòng nhưng chứa thông tin rất riêng tư vẫn có thể tạo tác động nghiêm trọng. Cần đánh giá cả mức nhạy cảm và quyền của người bị ảnh hưởng.

## 9. So sánh rủi ro trước và sau kiểm soát

Có thể lập bảng đánh giá một kịch bản bằng các tham số **được gắn nhãn giả định**. Ví dụ nội bộ sau không dựa trên dữ liệu sự cố thực:

| Tham số | Trước khi kiểm soát | Sau khi kiểm soát |
|---|---:|---:|
| Tần suất kỳ vọng của kịch bản | 0,25 lần/năm | 0,08 lần/năm |
| Tổn thất kỳ vọng có điều kiện mỗi sự kiện | 2 tỷ VND | 0,8 tỷ VND |
| **Tổn thất kỳ vọng hàng năm** | **500 triệu VND** | **64 triệu VND** |
| **Chênh lệch kỳ vọng** | | **436 triệu VND/năm** |

Trong bảng, cả tần suất và tổn thất **đều giả định** để minh họa cách so sánh. Chênh lệch 436 triệu VND/năm không phải khoản tiết kiệm tiền mặt chắc chắn và không thể dùng để tuyên bố kiểm soát có hiệu quả thực tế khi chưa kiểm chứng tham số.

Nếu muốn so sánh chi phí kiểm soát với tác động kinh tế, cần tính chi phí **triển khai, vận hành, duy trì, đánh giá lại, ảnh hưởng hiệu năng và tác dụng phụ** trong cùng kỳ. Một phương án giảm rủi ro kỳ vọng vẫn cần xem tổn thất cực đoan, nghĩa vụ bắt buộc và tác động phi tài chính.

### 9.1. Kiểm soát tác động lên tham số nào?

- **Giới hạn field và bản ghi:** chủ yếu làm giảm phạm vi và mức tổn thất khi lộ/sử dụng sai.
- **Phân quyền và xác thực:** có thể làm giảm khả năng truy cập sai; cần có test và giám sát.
- **Giảm thời gian giữ và số bản sao:** giảm thời gian/điểm phơi lộ, làm việc xóa và khoanh vùng đơn giản hơn.
- **Masking ở điểm hiển thị:** hạn chế lộ tình cờ; chỉ có giá trị khi API và bản xuất cũng được thiết kế đúng.
- **Log redaction:** giảm việc tạo thêm bản sao nhạy cảm và nhu cầu xử lý log sau sự cố.
- **Backup và thử nghiệm khôi phục:** có thể giảm thời gian downtime và tổn thất do mất khả dụng hoặc sai dữ liệu; phải duy trì số bản cần thiết.
- **Incident response và data map:** có thể giảm thời gian phát hiện, điều tra và phục hồi.

Một biện pháp có thể ảnh hưởng nhiều tham số; tránh cộng “lợi ích” của các biện pháp chồng lặp như thể hoàn toàn độc lập.

## 10. Những giới hạn và rủi ro khi ước lượng

### 10.1. Tổn thất tài chính không thể suy trực tiếp từ số bản ghi

Giả sử có 100.000 bản ghi bị đưa vào vùng lưu không đúng cấu hình. Chưa thể lấy một “đơn giá cho mỗi bản ghi” để kết luận thiệt hại. Cần kiểm tra loại dữ liệu, số người duy nhất, thời gian truy cập, khả năng bị tải, bên nhận, mức khai thác, nghĩa vụ áp dụng và chi phí thực tế hoặc có căn cứ.

Mức tổn thất không phải lúc nào tăng tuyến tính: hệ thống ứng cứu có chi phí cố định, còn chi phí hỗ trợ và điều tra có thể tăng theo quy mô. Khi số bản sao chồng lên nhau, đếm từng bản ghi của mọi bản copy sẽ **tính trùng số người**.

### 10.2. Không dùng “mức phạt tối đa” như tổn thất mặc định

Mức phạt, bồi thường hoặc trách nhiệm hợp đồng phụ thuộc quy định, bối cảnh, hành vi, thẩm quyền và diễn biến cụ thể. Trong tài liệu kiến thức tổng quan, chỉ nên ghi **khoản cần đánh giá**; nếu định lượng phải có nguồn phù hợp và người chịu trách nhiệm kiểm chứng. Không suy đoán rằng mọi sự cố dữ liệu cá nhân đều dẫn đến cùng một khoản phạt.

### 10.3. Không sử dụng con số chính xác giả tạo

Một phép tính có xác suất `0.000137` do người viết tự chọn thường **ít đáng tin hơn khoảng đánh giá có giải thích**. Khi thiếu lịch sử sự cố hoặc dữ liệu gần tương đồng, nên dùng khoảng và phân tích nhạy cảm: biến nào làm kết quả thay đổi mạnh nhất, giả định nào cần ưu tiên xác minh.

### 10.4. Không gộp rủi ro sự cố với ngân sách bảo vệ

Chi phí định kỳ để duy trì backup hoặc triển khai masking là **chi phí kiểm soát**. Tổn thất do dữ liệu sai hoặc bị lộ là **tác động sự cố**. Hai nhóm có thể được đặt cạnh nhau khi ra quyết định đầu tư, nhưng không tự trộn vào `Loss_per_event` khi báo cáo tổn thất.

### 10.5. Không bỏ qua đối tượng bị ảnh hưởng

Đánh giá tài chính từ góc nhìn doanh nghiệp chưa cho biết đầy đủ hậu quả với khách hàng, nhân viên hoặc đối tác. Cần xét tác động tới chủ thể dữ liệu và những quyền lợi không thể quy tiền đáng tin cậy, theo chính sách và nghĩa vụ áp dụng.

## 11. Hồ sơ đánh giá financial impact và trách nhiệm

Một bản đánh giá có thể lưu cùng risk register hoặc data catalog, liên kết tới các mã tài sản, luồng và mục đích. Nên tách **giá trị giả định** khỏi **bằng chứng đã xác minh**.

### 11.1. Ví dụ YAML minh họa

```yaml
assessment_id: RISK-SHIPPING-EXPORT-001
scenario: unauthorized_access_to_shipping_export
business_process: shipment_fulfillment

assets:
  - orders.shipping_details
  - shipping.csv_export
  - logs.export_audit
related_flows:
  - flow.orders.export
  - flow.export.partner_delivery

data_categories:
  - recipient_contact
  - delivery_address
classification_reference: data-classification-policy
purpose_reference: shipment-fulfillment-purpose

impact_dimensions:
  confidentiality: high
  integrity: needs_review
  availability: low
  financial: needs_quantitative_validation
  privacy_rights: separate_assessment_required

financial_estimate:
  currency: VND
  horizon: 12_months
  method: scenario_range
  low_amount: null
  most_likely_amount: null
  high_amount: null
  evidence_status: insufficient

existing_controls:
  - approved_partner_access
proposed_controls:
  - minimize_export_fields
  - add_export_expiry
  - review_download_permissions
  - verify_log_redaction

assessment_owner: security-risk
business_owner: logistics-operations
verification_state: pending
open_questions:
  - actual_download_scope
  - recipient_copy_retention
  - affected_unique_recipients
review_triggers:
  - new_export_field
  - new_partner
  - access_policy_change
  - retention_policy_change
```

Bản ghi trên **không phải cấu hình chạy được**, không khẳng định sự cố đã xảy ra, không gán xác suất hoặc số tiền chưa có căn cứ và không tự xác định nghĩa vụ pháp lý. Tên mức `high`/`low` chỉ mô tả đánh giá mẫu; thang chính thức cần tham chiếu tiêu chí được tổ chức phê duyệt.

### 11.2. Bằng chứng và owner

| Phần cần xác nhận | Đầu mối thông thường | Ví dụ bằng chứng |
|---|---|---|
| Mục đích và phạm vi dữ liệu | Data/Business Owner | Purpose statement, yêu cầu nghiệp vụ, danh sách field |
| Tài sản và bản sao | Engineering/Data Governance | Inventory, data map, schema, job/export config |
| Bề mặt truy cập | Security/Engineering | IAM/ACL, kiểm tra quyền, audit metadata |
| Ảnh hưởng vận hành | Operations/Finance | Thời gian downtime, số tác vụ làm lại, đơn mất thực |
| Chi phí khắc phục | SRE/Incident Response | Hồ sơ ứng cứu, giờ công, báo giá |
| Nghĩa vụ pháp lý và hợp đồng | Privacy/Legal/Vendor Management | Đánh giá theo quy định và thỏa thuận áp dụng |
| Retention và xóa | Data Owner/SRE/Engineering | Lịch hết hạn, kết quả job, trạng thái ngoại lệ |
| Quyết định chấp nhận hoặc xử lý rủi ro | Người có thẩm quyền theo quy trình | Risk decision, kế hoạch, thời hạn và kết quả kiểm chứng |

Khi một tham số thiếu căn cứ, ghi **pending** và giao trách nhiệm làm rõ. Một phép tính Excel hoặc YAML đẹp không thay thế bằng chứng.

## 12. Bài thực hành: đánh giá financial impact của lỗi log chứa dữ liệu cá nhân

**Tình huống:** Ứng dụng đặt hàng gửi `order_id`, tên người nhận, điện thoại và địa chỉ tới Shipping Worker. Sau một lần thay đổi cấu hình, đường xử lý lỗi ghi nguyên payload vào hệ thống log tập trung. Log có retention dài hơn nhu cầu phân tích lỗi và được một số nhóm nội bộ khác truy cập. Nhóm vận hành phát hiện vấn đề và đề xuất bật redaction, giảm trường trong event, rút ngắn retention của log theo mục đích đã phê duyệt và bổ sung test.

### 12.1. Yêu cầu

1. Viết **một risk scenario** chỉ rõ tài sản, sự kiện, nơi log được lưu, nhóm dữ liệu, đối tượng có thể truy cập và phạm vi chưa chắc chắn.
2. Tách **financial impact** thành các thành phần: điều tra/khoanh vùng, chỉnh sửa cấu hình và code, kiểm tra lại, dọn dữ liệu theo chính sách, hỗ trợ hoặc hậu quả khác nếu có căn cứ.
3. Giải thích vì sao **không thể tính ngay một khoản thiệt hại bằng số bản ghi log nhân một đơn giá cố định**.
4. Phân tích ảnh hưởng tới tính bí mật, toàn vẹn, sẵn sàng, quyền riêng tư và tách chúng khỏi mức tiền chưa định lượng.
5. Liệt kê những nơi bản sao có thể còn: log collector, archive, backup, export log và hệ thống của bên nhận nếu có.
6. Đề xuất kiểm soát giảm **khả năng** hoặc **mức tổn thất**; xác định owner và bằng chứng kiểm tra.
7. Dựa trên dữ liệu **giả định** bên dưới, tính tổn thất kỳ vọng trước/sau kiểm soát và nêu các giới hạn của kết luận.

**Giả định chỉ dùng để luyện phép tính:** trước kiểm soát tần suất kỳ vọng 0,3 sự kiện/năm, tổn thất kỳ vọng có điều kiện 900 triệu VND/sự kiện; sau kiểm soát 0,1 sự kiện/năm và 400 triệu VND/sự kiện.

### 12.2. Lời giải tham khảo

**Kịch bản:** “Ứng dụng gửi payload giao hàng chứa thông tin liên hệ tới kho log tập trung khi có lỗi; một nhóm không phục vụ xử lý giao hàng có thể truy cập log này, làm phát sinh nhu cầu điều tra, giới hạn quyền và xử lý các bản sao không còn mục đích”.

**Những khoản cần đánh giá:** thời gian người phụ trách tìm phạm vi log, loại bỏ hoặc hạn chế dữ liệu theo quy trình; sửa code/config, kiểm tra các đường log; phối hợp nhóm chịu trách nhiệm và đối tác nếu thực sự có dữ liệu truyền ra; chi phí hỗ trợ hoặc xử lý nghĩa vụ khi xác định phát sinh. Không tự gán thêm “tiền phạt” khi chưa biết sự kiện và quy định áp dụng.

**Phép tính theo giả định:**

```text
Trước: 0,3 × 900 triệu = 270 triệu VND/năm
Sau:   0,1 × 400 triệu =  40 triệu VND/năm
Chênh lệch kỳ vọng:       230 triệu VND/năm
```

Kết quả **không chứng minh** kiểm soát sẽ tiết kiệm 230 triệu tiền mặt mỗi năm. Cả bốn tham số đều giả định; cần xác minh điều kiện, chi phí vận hành kiểm soát, rủi ro sự cố hiếm và tác động phi tài chính.

| Kiểm soát | Cơ chế giảm tác động | Bằng chứng nên có |
|---|---|---|
| Redaction tại điểm ghi log | Ngăn thêm bản sao thông tin liên hệ ở collector | Test log normal/error/retry, kiểm tra cấu hình phiên bản triển khai |
| Giảm payload event theo mục đích | Giảm dữ liệu sẵn có để vô tình đi vào log | Event schema và contract test |
| Quyền truy cập kho log | Giảm khả năng đọc ngoài nhu cầu công việc | Review IAM/ACL và test quyền |
| Retention/hết hạn có kiểm chứng | Giảm thời gian tồn tại của log không còn cần thiết | Cấu hình lifecycle và báo cáo thực thi |
| Inventory và data map cập nhật | Tìm log/archive/backup và owner xử lý nhanh hơn | Asset/flow mapping, review gần nhất |
| Kiểm soát bản sao test | Tránh tái tạo lỗi ở môi trường ít kiểm soát hơn | Test fixtures tổng hợp và chính sách truy cập |

### 12.3. Tiêu chí tự kiểm tra

Một bài làm đạt yêu cầu khi xác định được **kịch bản rõ**, **đường tạo thiệt hại tài chính**, **những phần chưa chắc chắn**, **các yếu tố phi tài chính**, **kiểm soát cụ thể cùng bằng chứng**, và **phân biệt số liệu giả định với dữ liệu thực**.

## 13. Checklist khi đánh giá tác động tài chính dữ liệu

- [ ] Có kịch bản rõ: tài sản, hành vi, nguồn, nơi nhận và đối tượng bị ảnh hưởng.
- [ ] Đã xét tính bí mật, toàn vẹn, sẵn sàng, giới hạn mục đích và tác động vòng đời.
- [ ] Đã xem dữ liệu ở cấp field, dataset và tập kết hợp, cùng nhãn phân loại.
- [ ] Đã kiểm kê database, API, event, cache, log, export, BI, backup, test và bên thứ ba.
- [ ] Các khoản tổn thất có cơ chế phát sinh, đơn vị, phạm vi thời gian, owner và nguồn dữ liệu.
- [ ] Đã phân biệt chi phí ứng cứu, mất lợi ích kinh tế, chi phí kiểm soát và hậu quả dài hạn.
- [ ] Không tính trùng người bị ảnh hưởng, bản sao, doanh thu và lợi nhuận đóng góp.
- [ ] Không tự gán mức phạt hoặc nghĩa vụ pháp lý khi chưa có đánh giá theo quy định áp dụng.
- [ ] Có khoảng giả định hoặc cách thể hiện độ không chắc chắn, nhất là khi dữ liệu ít.
- [ ] Đã xác định tác động tới quyền và lợi ích cá nhân, kể cả khi khó quy đổi thành tiền.
- [ ] Đã phân tích cách minimization, masking, quyền, retention, xóa, log redaction và backup tác động tới rủi ro.
- [ ] Có trách nhiệm phê duyệt, quyết định xử lý, bằng chứng kiểm soát và lịch đánh giá lại.

**Ghi nhớ:** Financial impact giúp diễn giải hậu quả bảo mật dữ liệu thành các khoản có thể đánh giá bằng tiền, nhưng chỉ có giá trị khi **kịch bản, phạm vi, giả định và bằng chứng được trình bày rõ**. Kiểm kê, phân loại và tối thiểu hóa dữ liệu giúp giảm những gì có thể bị ảnh hưởng; kiểm soát truy cập, masking, retention, xóa và bảo vệ bản sao giúp hạn chế cả khả năng sự cố lẫn mức tổn thất trong toàn bộ vòng đời.
