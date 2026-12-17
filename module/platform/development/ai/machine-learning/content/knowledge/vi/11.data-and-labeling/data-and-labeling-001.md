# Xác định nguồn dữ liệu và điều kiện thu thập, sử dụng, chia sẻ

## 1. Vì sao tìm được dữ liệu chưa có nghĩa là được phép dùng dữ liệu?

Một nhóm phát triển hệ thống học máy muốn dự báo những đơn hàng có nguy cơ giao trễ để ưu tiên hỗ trợ khách hàng. Nhóm có thể tìm thấy dữ liệu từ nhiều nơi: hệ thống đặt hàng nội bộ, đối tác vận chuyển, biểu mẫu hỗ trợ, nhật ký ứng dụng, nguồn dữ liệu thời tiết công khai hoặc các trang web bên ngoài.

Tuy nhiên, dữ liệu **có thể truy cập** không nhất thiết là dữ liệu **được phép thu thập, huấn luyện mô hình, chia sẻ hoặc giữ lại vô thời hạn**. Ngoài chất lượng dữ liệu, nhóm phải trả lời:

- Ai tạo, sở hữu hoặc quản lý dữ liệu? Nguồn nào có thẩm quyền?
- Dữ liệu phục vụ bài toán nào, ở thời điểm nào, trong phạm vi nào?
- Có quyền **thu thập**, **sử dụng** và **chia sẻ** cho đúng mục đích dự kiến không?
- Có chứa thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu bị hạn chế không?
- Dữ liệu có đủ chính xác, đầy đủ, cập nhật và đại diện cho tình huống triển khai không?
- Khi dữ liệu hoặc quyền sử dụng thay đổi, có thể truy vết và ngừng sử dụng đúng phần bị ảnh hưởng không?

Đây là bài mở đầu của chương **Dữ liệu và gán nhãn** trong mô-đun **AI_MACHINE_LEARNING**. Mô-đun hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bước nhận diện nguồn và kiểm tra điều kiện sử dụng phải diễn ra **trước** khi trích xuất dữ liệu để tạo đặc trưng, gán nhãn hoặc huấn luyện.

Sau bài học, bạn có thể:

1. Phân loại nguồn dữ liệu nội bộ, đối tác, công khai và dữ liệu mô phỏng.
2. Lập danh mục nguồn phù hợp với mục tiêu dự báo, đơn vị quan sát và thời điểm dự đoán.
3. Phân biệt điều kiện để **thu thập**, **sử dụng nội bộ**, **huấn luyện ML** và **chia sẻ**.
4. Nhận diện giới hạn về quyền, điều khoản, bảo mật, thông tin cá nhân, thời hạn lưu giữ và chuyển giao dữ liệu.
5. Thiết kế quy trình kiểm soát nguồn dữ liệu, ghi nhận lineage và xử lý trạng thái chưa đủ phê duyệt.
6. Đề xuất phương án thay thế khi một nguồn có ích nhưng chưa có quyền hoặc không phù hợp để dùng.

## 2. Bắt đầu từ bài toán, không bắt đầu từ tập dữ liệu có sẵn

Một lỗi phổ biến là thu thập mọi thứ có thể lấy được rồi mới quyết định xây dựng mô hình nào. Cách tiếp cận này tăng chi phí lưu trữ, nguy cơ rò rỉ thông tin, và có thể tạo những đặc trưng không có sẵn khi hệ thống chạy thật.

Trước khi tìm nguồn, hãy xác định **hợp đồng bài toán ML**:

| Thành phần | Câu hỏi cần chốt | Ví dụ dự báo giao trễ |
| --- | --- | --- |
| Đơn vị dự đoán | Mỗi dòng ứng với đối tượng nào? | Một đơn hàng |
| Thời điểm dự đoán \(t_0\) | Khi nào phải tạo dự đoán? | 10:00 mỗi ngày |
| Biến mục tiêu | Điều gì được xem là xảy ra? | Giao sau thời hạn đã cam kết |
| Cửa sổ quan sát | Dữ liệu quá khứ tới mốc nào được dùng? | Các sự kiện phát sinh không muộn hơn \(t_0\) và đã được ghi nhận kịp thời |
| Thời điểm có nhãn | Khi nào biết kết quả đủ tin cậy? | Sau hạn cam kết cộng độ trễ đối soát đã quy định |
| Quyết định sử dụng | Ai hành động dựa trên dự đoán? | Nhóm điều phối chủ động xem xét đơn rủi ro |
| Metric nghiệp vụ | Thế nào là cải thiện? | Tăng số đơn giao trễ được phát hiện trong giới hạn xử lý |
| Ràng buộc | Điều gì tuyệt đối không được làm? | Không dùng vị trí cá nhân quá mức hoặc dữ liệu chưa được phép chia sẻ |

Giả sử cần dự báo ở \(t_0=10{:}00\). Một trạng thái được cập nhật lúc 16:00 cùng ngày có thể là tín hiệu dự đoán rất mạnh, nhưng **không thể dùng như đặc trưng của mẫu dự đoán 10:00**. Do đó thiết kế nguồn dữ liệu phải gắn với **thời điểm thực sự biết được thông tin**.

Một nguồn phù hợp cần vượt qua hai câu hỏi độc lập:

1. **Có giá trị cho bài toán không?** Đúng đối tượng, đúng thời gian, đúng độ tin cậy và hỗ trợ dự báo.
2. **Có quyền sử dụng cho mục đích dự kiến không?** Có cơ sở và điều kiện hợp lệ cho từng hoạt động với dữ liệu.

Trả lời “có” cho câu thứ nhất **không thay thế** câu thứ hai.

## 3. Những loại nguồn dữ liệu thường gặp

### 3.1. Phân loại theo nguồn gốc và quan hệ kiểm soát

| Loại nguồn | Ví dụ | Giá trị tiềm năng | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Hệ thống nội bộ** | Cơ sở dữ liệu đơn hàng, lịch sử thanh toán, nhật ký giao dịch | Có liên hệ trực tiếp với nghiệp vụ | Mục đích gốc, phân quyền, chính sách bảo mật, thời hạn lưu giữ |
| **Dữ liệu do người dùng cung cấp trực tiếp** | Biểu mẫu, đánh giá, tệp đính kèm, khảo sát | Phản ánh nhu cầu hoặc kết quả thực tế | Thông báo mục đích, cơ sở xử lý phù hợp, độ chính xác, dữ liệu cá nhân không cần thiết |
| **Dữ liệu từ đối tác** | Trạng thái vận chuyển, kết quả kiểm tra từ bên thứ ba | Bổ sung phần dữ liệu nội bộ không có | Hợp đồng, quyền tái sử dụng, giới hạn phân phối, trách nhiệm bảo vệ |
| **Dữ liệu công khai hoặc mở** | Cơ sở dữ liệu mở, thống kê, thời tiết, dữ liệu nghiên cứu | Bối cảnh bên ngoài và đặc trưng bổ sung | Giấy phép, điều khoản API, yêu cầu ghi nguồn, phạm vi dùng thương mại/ML |
| **Dữ liệu thu thập qua thiết bị hoặc cảm biến** | GPS, cảm biến nhiệt độ, dữ liệu vận hành máy | Chi tiết theo thời gian, phục vụ mô hình vận hành | Quyền thu thập, độ chính xác, thông tin cá nhân/vị trí, giới hạn giám sát |
| **Dữ liệu tổng hợp hoặc mô phỏng** | Sự kiện giả lập, chuỗi thời gian mô phỏng, tình huống kiểm thử | Phát triển luồng và kiểm thử trường hợp hiếm | Không giả định dữ liệu mô phỏng đại diện tốt cho thực tế; xem có tạo từ dữ liệu thật nhạy cảm không |
| **Dữ liệu đã mua hoặc cấp phép** | Tập dữ liệu thương mại, dữ liệu thị trường | Nhanh có được thông tin chuyên biệt | Phạm vi giấy phép, số người dùng, cấm huấn luyện/nhúng/chia sẻ, thời hạn hợp đồng |

**Nội bộ** không đồng nghĩa có thể dùng cho mọi mục đích. **Công khai trên Internet** không đồng nghĩa là dữ liệu mở, vô chủ hoặc được phép sao chép để huấn luyện ML. **Mua dữ liệu** cũng không mặc nhiên trao quyền công bố lại hay chuyển cho đối tác khác.

### 3.2. Dữ liệu có nhãn và chưa có nhãn

Từ góc nhìn học máy:

- **Dữ liệu chưa có nhãn** cung cấp đặc trưng hoặc thông tin về đối tượng nhưng chưa chứa kết quả mục tiêu đáng tin.
- **Dữ liệu có nhãn** chứa kết quả được xác định theo quy tắc gán nhãn, ví dụ đơn giao đúng hạn hay giao trễ.
- **Nhãn suy ra từ một hệ thống khác** chỉ đáng tin khi biết rõ thời điểm, định nghĩa kết quả, quy trình đối soát và khả năng thiếu sự kiện.

Một bản ghi “chưa thấy đơn được giao” có thể là **chưa có kết quả**, không nhất thiết là “giao trễ”, nếu dữ liệu đối tác chưa được cập nhật đầy đủ. Vì vậy, cả nguồn **đặc trưng** và nguồn **nhãn** đều phải có danh mục, quy tắc sử dụng và kiểm tra chất lượng riêng.

### 3.3. Nguồn chính thức, nguồn dẫn xuất và dòng chảy dữ liệu

Một dữ liệu có thể đi qua nhiều tầng:

~~~mermaid
flowchart LR
    A["Hệ thống nguồn"] --> B["Trích xuất có kiểm soát"]
    B --> C["Vùng dữ liệu thô"]
    C --> D["Làm sạch / chuẩn hóa"]
    D --> E["Đặc trưng và nhãn"]
    E --> F["Tập train / validation / test"]
    F --> G["Mô hình"]
    G --> H["Dự đoán và quyết định"]
~~~

Với mỗi mũi tên, cần biết **ai xử lý**, **xử lý gì**, **có được phép không** và **dữ liệu/dẫn xuất được giữ ở đâu**. Quyền dùng bảng nguồn để phân tích nội bộ không tự đảm bảo quyền chuyển toàn bộ bảng sang nhà cung cấp mô hình bên ngoài.

## 4. Kiểm tra quyền thu thập, sử dụng và chia sẻ là ba việc khác nhau

Một nguồn có thể hợp lệ cho hoạt động này nhưng không hợp lệ cho hoạt động khác.

| Hoạt động | Ví dụ | Kiểm tra chính |
| --- | --- | --- |
| **Truy cập/xem** | Nhân viên được xem trạng thái đơn trong ứng dụng | Vai trò, phạm vi công việc, điều kiện truy cập |
| **Thu thập/trích xuất** | Sao chép bản ghi vào kho dữ liệu phân tích | Mục đích thu thập, sự cho phép, giới hạn khối lượng và phương thức |
| **Sử dụng nội bộ** | Phân tích tỷ lệ giao trễ | Phạm vi mục đích, phân quyền, nguyên tắc giảm thiểu dữ liệu |
| **Huấn luyện và đánh giá ML** | Học tham số từ các bản ghi | Có được phép sử dụng dữ liệu để học máy không, rủi ro từ thông tin cá nhân và dữ liệu dẫn xuất |
| **Suy luận vận hành** | Dự đoán rủi ro cho đơn mới | Mục đích triển khai, tác động quyết định, giới hạn truy cập kết quả |
| **Chia sẻ nội bộ** | Gửi tập tổng hợp tới đội vận hành khác | Nhu cầu công việc, quyền theo vai trò, phạm vi nhóm nhận |
| **Chia sẻ ra ngoài** | Gửi tập dữ liệu hoặc đặc trưng đến nhà thầu/cloud | Hợp đồng và điều kiện truyền dữ liệu, mục đích, bảo mật, phạm vi nhận |
| **Phát hành mô hình hoặc dữ liệu dẫn xuất** | Công bố tập huấn luyện, điểm dự báo hoặc mô hình | Quyền đối với dẫn xuất, khả năng tiết lộ thông tin gốc, cam kết bảo mật |

Một điều khoản **cho phép tải dữ liệu** có thể không cho phép **huấn luyện mô hình để cung cấp sản phẩm thương mại**. Tương tự, một nhóm được phép xem dữ liệu khách hàng nội bộ chưa chắc được phép xuất bản toàn bộ dữ liệu đó lên một kho công khai.

### 4.1. Căn cứ xử lý và nghĩa vụ đối với dữ liệu cá nhân

Trước khi xử lý dữ liệu liên quan đến cá nhân, tổ chức cần xác định **căn cứ xử lý hợp lệ theo quy định áp dụng** và mục đích được phép, chẳng hạn dựa trên sự đồng ý khi thực sự phù hợp, hoặc một căn cứ pháp lý khác nếu được phép. Không nên mặc định mọi trường hợp đều cần “tick đồng ý”, hoặc mặc định dữ liệu có được vì cung cấp dịch vụ thì được tự do dùng cho mọi bài toán mới.

Các câu hỏi cần giải quyết với đầu mối phụ trách pháp lý/quyền riêng tư:

- Mục đích đã được thông báo rõ chưa? Dùng để phục vụ đơn hàng có khác dùng để huấn luyện mô hình mới không?
- Có cần đánh giá tác động, thông báo bổ sung hoặc thực hiện quyền của chủ thể dữ liệu không?
- Dữ liệu có bao gồm trẻ em, thông tin vị trí chi tiết, dữ liệu sức khỏe hoặc nhóm thông tin nhạy cảm khác không?
- Ai là bên quyết định mục đích/phương tiện xử lý, ai chỉ xử lý theo chỉ dẫn? Trách nhiệm của nhà cung cấp/đối tác là gì?
- Có yêu cầu đặc thù về chuyển dữ liệu xuyên biên giới, lưu trữ, xóa hoặc quyền phản đối không?

**Lưu ý:** Quy định pháp lý khác nhau theo quốc gia, ngành và hoàn cảnh xử lý. Bài học đưa ra khung đánh giá nghiệp vụ/kỹ thuật, **không kết luận** một nguồn cụ thể luôn được phép hoặc luôn bị cấm theo mọi hệ thống pháp luật.

### 4.2. Điều khoản nền tảng, giấy phép và hợp đồng

Với nguồn ngoài tổ chức, cần kiểm tra bằng chứng như:

1. **Giấy phép** của tập dữ liệu: cho phép sao chép, sửa đổi, phân tích, huấn luyện và chia sẻ ở mức nào?
2. **Điều khoản dịch vụ/API**: phương thức truy cập, giới hạn truy vấn, lưu cache, sử dụng tự động, tái phân phối có điều kiện gì?
3. **Hợp đồng đối tác**: dữ liệu được cấp để thực hiện dịch vụ hay được cấp thêm quyền nghiên cứu/ML?
4. **Tài liệu quyền sở hữu trí tuệ**: có yêu cầu giữ ghi nguồn, điều kiện công bố hoặc điều khoản hạn chế sản phẩm dẫn xuất không?
5. **Thông tin cá nhân/bí mật kinh doanh**: quyền theo giấy phép nội dung chưa thay thế nghĩa vụ bảo vệ thông tin người dùng hoặc bí mật đối tác.

Một trang web **được truy cập không cần đăng nhập** không mặc nhiên được phép thu thập tự động hoặc tái sử dụng dữ liệu cho sản phẩm ML. Tập tin tải miễn phí cũng có thể có giới hạn sử dụng. Tệp có thông báo “mở” nhưng không rõ giấy phép cần được xác minh trước khi dùng.

Đối với thu thập web, cần xem xét điều khoản site, giới hạn kỹ thuật, quy tắc robots và rủi ro về quyền dữ liệu. Việc một endpoint kỹ thuật **có thể truy cập** không phải bằng chứng rằng có quyền sử dụng dữ liệu bên trong cho mục đích mới.

## 5. Thiết kế phương án thu thập có kiểm soát

### 5.1. Chỉ thu thập những trường cần thiết

**Data minimization** nghĩa là không thu thập hoặc giữ nhiều thông tin hơn mức cần thiết và có căn cứ cho mục tiêu đã xác định.

Ví dụ dự báo giao trễ lúc 10:00:

| Trường ứng viên | Có thể hữu ích? | Quyết định thiết kế |
| --- | --- | --- |
| Mã đơn ngẫu nhiên | Cần để liên kết và đối soát | Dùng khóa kỹ thuật được cấp quyền; hạn chế định danh thật |
| Khung giờ hứa giao | Rất hữu ích | Thu thập |
| Trạng thái vận chuyển biết trước 10:00 | Có ích | Thu thập kèm mốc phát sinh và mốc ghi nhận |
| Khu vực giao ở mức phù hợp | Có thể hữu ích | Ưu tiên khu vực thay vì địa chỉ chi tiết nếu đáp ứng bài toán |
| Họ tên, số điện thoại khách hàng | Thường không cần để dự báo | Không đưa vào tập đặc trưng mặc định |
| Nội dung chat hỗ trợ nguyên văn | Có thể chứa dữ liệu cá nhân và thông tin không liên quan | Chưa dùng khi chưa có mục đích rõ và kiểm soát bổ sung |
| Vị trí GPS liên tục của nhân viên | Rất nhạy cảm, chi tiết | Không thu thập nếu chưa chứng minh thật sự cần thiết và hợp lệ |

Sự có mặt của một trường trong cơ sở dữ liệu nguồn **không** làm trường đó tự động cần thiết cho mô hình.

### 5.2. Chọn phương thức thu thập phù hợp

Các phương thức phổ biến gồm:

- **Xuất dữ liệu có kiểm soát:** truy vấn từ hệ thống nội bộ với quyền chỉ đọc, giới hạn theo thời gian và danh sách cột được duyệt.
- **API chính thức:** lấy dữ liệu từ đối tác hoặc nguồn mở theo hợp đồng/điều khoản có hiệu lực.
- **Sự kiện theo luồng:** thu thập trạng thái phát sinh trong vận hành khi đã có phạm vi và quyền.
- **Biểu mẫu hoặc khảo sát:** người cung cấp biết rõ mục đích, trường nào là bắt buộc, điều kiện sử dụng và quyền liên quan.
- **Tập dữ liệu được cấp phép:** nhận tệp theo hợp đồng/giấy phép rồi kiểm tra phiên bản, nguồn gốc, hạn sử dụng.
- **Dữ liệu tổng hợp hoặc mô phỏng:** có thể dùng thử pipeline, nhưng cần chứng minh tính tương đồng trước khi dùng để đánh giá chất lượng dự báo thực tế.

Không nên đồng bộ toàn bộ bảng chỉ để dùng vài trường. Ưu tiên trích xuất có điều kiện, giới hạn cột, giới hạn thời gian và số lượng bản ghi theo thiết kế tối thiểu.

### 5.3. Xử lý thời gian phát sinh và thời gian ghi nhận

Một bản ghi có thể có ít nhất hai mốc quan trọng:

- **event_time:** khi sự kiện xảy ra trong thế giới thực hoặc hệ thống nguồn.
- **available_at / ingested_at:** khi bản ghi có thể được hệ thống dự báo truy cập.

Nếu dự báo tại \(t_0\), đặc trưng phải dựa trên thông tin có thật **và đã sẵn sàng đúng lúc đó**. Một quy tắc truy xuất cơ bản là:

\[
\text{event\_time}\le t_0
\quad\land\quad
\text{available\_at}\le t_0.
\]

Quy tắc này cần đi kèm định nghĩa đồng hồ, timezone, đồng bộ và cơ chế sửa dữ liệu muộn. Một sự kiện xảy ra lúc 09:00 nhưng được đồng bộ lúc 11:00 **không thể dùng** để mô phỏng dự đoán lúc 10:00 nếu thời điểm 10:00 hệ thống chưa biết sự kiện đó.

### 5.4. Không thu thập không kiểm soát dữ liệu “cho tương lai”

Nếu mục tiêu ban đầu chỉ là phân tích giao hàng, dữ liệu thu thập vì mục đích đó không mặc nhiên được sử dụng sau này để chấm điểm khách hàng, đánh giá nhân sự hay chuyển cho dịch vụ khác. **Thay đổi mục đích** cần đánh giá lại quyền, sự phù hợp và chính sách đã công bố.

Điều tương tự áp dụng khi đưa dữ liệu vào một dịch vụ AI bên ngoài: ngay cả khi dữ liệu dùng cho phân tích nội bộ hợp lệ, việc gửi sang nhà cung cấp khác có thể tạo **một luồng chia sẻ mới** cần thẩm định.

## 6. Danh mục nguồn dữ liệu (source inventory) và hồ sơ quyền

Trước khi lập pipeline, nên có một bảng **source inventory** cho từng tập dữ liệu và phiên bản. Tối thiểu cần các nhóm thông tin:

| Nhóm metadata | Trường nên lưu | Công dụng |
| --- | --- | --- |
| Nhận diện | source_id, tên, loại nguồn, hệ thống nguồn | Phân biệt nguồn và dữ liệu dẫn xuất |
| Quản trị | data_owner, steward, đầu mối phê duyệt | Biết ai chịu trách nhiệm |
| Bài toán | mục đích, đơn vị quan sát, tập trường cần thiết | Kiểm tra mức liên quan và tối thiểu hóa |
| Quyền | căn cứ xử lý, loại giấy phép/hợp đồng, mã phê duyệt | Tái kiểm tra quyền theo mục đích |
| Giới hạn | phạm vi đối tượng, thời gian, địa lý, hành động bị cấm | Ngăn dùng sai phạm vi |
| Chất lượng | chu kỳ cập nhật, độ trễ, định nghĩa thiếu dữ liệu | Hiểu độ tin cậy |
| Bảo vệ | phân loại dữ liệu, nhóm truy cập, cách che định danh | Thiết kế kiểm soát kỹ thuật |
| Lưu giữ | thời hạn, cách xóa/hủy, chính sách sao lưu | Ngăn giữ dữ liệu không giới hạn |
| Chia sẻ | nhóm nhận, nhà cung cấp, khu vực xử lý, khả năng onward sharing | Kiểm soát dòng dữ liệu ra ngoài |
| Truy vết | snapshot, phiên bản schema, lineage, lần rà soát cuối | Tái lập dữ liệu và giải thích mô hình |

Ví dụ **hồ sơ minh họa**, không phải bằng chứng đã được phê duyệt:

~~~yaml
source_id: carrier_events_v1
source_type: partner_api
purpose: predict_delivery_delay_at_10am
owner: logistics_data_team
fields_requested:
  - order_link_token
  - event_time
  - available_at
  - delivery_stage
rights:
  collect: PENDING_REVIEW
  train_model: PENDING_REVIEW
  internal_inference: PENDING_REVIEW
  external_share: NOT_APPROVED
restrictions:
  - no_direct_personal_identifiers
  - limited_to_approved_orders
lineage:
  snapshot_reference: pending
  schema_version: v1
retention_policy: PENDING_APPROVAL
~~~

Những giá trị **PENDING_REVIEW** có nghĩa **chưa được phép tiếp tục hoạt động liên quan** cho đến khi có xác nhận thích hợp. Không dùng mã giả hoặc giá trị mặc định “approved” để làm bằng chứng cho phê duyệt thực tế.

### 6.1. Data lineage không chỉ là đường dẫn tệp

**Data lineage** mô tả dòng chảy dữ liệu từ nguồn gốc đến sản phẩm cuối:

\[
\text{nguồn} \to \text{snapshot} \to
\text{làm sạch} \to \text{đặc trưng/nhãn}
\to \text{tập dữ liệu} \to \text{mô hình/đầu ra}.
\]

Cần lưu đủ thông tin để biết một trường dự đoán hoặc một phiên bản mô hình phụ thuộc vào những snapshot nào, được biến đổi theo phiên bản mã nào và có kế thừa hạn chế sử dụng nào không.

Ví dụ, **mã định danh đã băm** vẫn có thể liên kết nhiều bản ghi và có khả năng bị tái nhận diện trong một số điều kiện. Đổi tên cột hay băm định danh **không tự biến mọi dữ liệu thành vô danh** và cũng không xóa mọi ràng buộc từ nguồn.

## 7. Điều kiện chia sẻ: người nhận, mục đích và dữ liệu dẫn xuất

### 7.1. Ba câu hỏi trước mỗi lần chia sẻ

Trước khi truyền dữ liệu, đặt ít nhất ba câu hỏi:

1. **Ai nhận?** Nhóm nội bộ, nhà thầu, nền tảng đám mây, đối tác kinh doanh hay công chúng?
2. **Nhận để làm gì?** Lưu trữ kỹ thuật, phân tích, gán nhãn, huấn luyện, suy luận hay tái phân phối?
3. **Nhận cái gì?** Dữ liệu thô, dữ liệu giảm định danh, bảng tổng hợp, nhãn, embedding, mô hình đã huấn luyện hay kết quả dự báo?

Dữ liệu dẫn xuất **không tự động thoát khỏi giới hạn**. Một bảng đặc trưng, điểm dự báo hay mô hình huấn luyện có thể còn chứa, suy ra hoặc làm lộ thông tin nguồn. Cần đánh giá nguy cơ tái nhận diện, trích xuất thông tin, rò rỉ thuộc tính và các điều kiện về quyền đối với dẫn xuất.

### 7.2. Dùng dịch vụ bên ngoài cũng là một luồng dữ liệu cần xem xét

Khi gửi các bản ghi vào dịch vụ gán nhãn hoặc hệ thống ML của nhà cung cấp bên ngoài, cần kiểm tra:

- Mục đích xử lý và quyền nhà cung cấp sử dụng dữ liệu cho mục đích riêng có được cho phép không.
- Hợp đồng xử lý dữ liệu, bảo mật, phân quyền, nhà thầu phụ và giới hạn chuyển tiếp.
- Vị trí xử lý/lưu trữ và các nghĩa vụ liên quan tới chuyển dữ liệu qua biên giới nếu có.
- Thời hạn lưu giữ, cơ chế xóa dữ liệu và dữ liệu có bị ghi vào nhật ký hay không.
- Khả năng kiểm toán, ứng phó sự cố và yêu cầu thông báo.

Đây là các **điểm cần thẩm định**, không phải kết luận mọi nhà cung cấp đều được phép hoặc không được phép. Việc lựa chọn tuân theo hợp đồng, chính sách và pháp luật áp dụng.

### 7.3. Chia sẻ nội bộ cũng cần nguyên tắc tối thiểu

Cùng một công ty vẫn có thể có nhiều nhóm với quyền khác nhau. Chia sẻ dataset cho nhóm phân tích có thể cần bảng đã loại thông tin trực tiếp định danh, trong khi nhóm hỗ trợ vận hành chỉ cần **danh sách các đơn cần xử lý** thay vì toàn bộ đặc trưng hoặc lịch sử giao dịch.

Nguyên tắc hữu ích là **least privilege** và **need to know**: người dùng chỉ nhận dữ liệu và quyền cần cho nhiệm vụ được phép.

### 7.4. Công bố thống kê không phải lúc nào cũng không rủi ro

Dữ liệu tổng hợp như “tỷ lệ trễ của một khu vực” thường giảm rủi ro so với từng bản ghi, nhưng các nhóm quá nhỏ hoặc tổ hợp thông tin hiếm có thể khiến người đọc suy ra thông tin về cá nhân. Cần xem kích thước nhóm, khả năng nối với nguồn ngoài và ngưỡng công bố phù hợp.

Một kỹ thuật giảm rủi ro không thay thế việc thẩm định **quyền chia sẻ** và **mục đích**.

## 8. Bảo mật, lưu giữ và xử lý thay đổi quyền

### 8.1. Các biện pháp kỹ thuật thiết yếu

Một pipeline thu thập nên có:

- **Xác thực và phân quyền:** tài khoản dịch vụ riêng, quyền tối thiểu, tách môi trường phát triển và sản xuất.
- **Bảo vệ khi truyền và lưu:** mã hóa theo chuẩn tổ chức, quản lý khóa và bí mật kết nối.
- **Hạn chế trường nhạy cảm:** loại hoặc che dữ liệu không cần thiết; giả danh hóa khi phù hợp.
- **Kiểm soát truy cập và nhật ký:** ghi ai trích xuất, mục đích, tập dữ liệu, thời điểm và khối lượng.
- **Định dạng/schema rõ:** kiểm tra tên cột, kiểu dữ liệu, timezone, các ràng buộc hợp lệ.
- **Phát hiện chất lượng bất thường:** kiểm tra trùng, null, độ trễ, sai mã khóa và sai lệch phân phối.
- **Quy trình ứng phó:** khi phát hiện truy cập sai hoặc rò rỉ, có đầu mối xử lý và khả năng cô lập nguồn/tập dữ liệu liên quan.
- **Chính sách sao lưu và xóa:** đảm bảo bản sao, tập dẫn xuất và quy trình khôi phục tuân theo thời hạn/điều kiện được phê duyệt.

**Giả danh hóa (pseudonymization)** như thay mã khách hàng bằng token vẫn có thể cho phép liên kết trở lại cá nhân qua bảng ánh xạ, nên không mặc nhiên là vô danh. **Ẩn danh hóa** đòi hỏi đánh giá rủi ro tái nhận diện trong bối cảnh cụ thể.

### 8.2. Vòng đời dữ liệu và thời hạn lưu giữ

Không có một thời hạn lưu giữ đúng cho mọi nguồn. Thời hạn phải dựa trên mục đích, quy định/hợp đồng, nhu cầu kiểm toán hợp lệ và cơ chế xóa phù hợp. Khi một nguồn hết quyền sử dụng, cần xác định phạm vi tác động:

~~~mermaid
flowchart TD
    A["Nguồn bị thay đổi quyền / hết hạn / có yêu cầu xóa"] --> B["Xác minh phạm vi dữ liệu chịu ảnh hưởng"]
    B --> C["Tìm các bản sao và phiên bản dẫn xuất qua lineage"]
    C --> D["Đánh giá yêu cầu ngừng sử dụng / xóa / hạn chế"]
    D --> E["Xử lý dataset, pipeline và quyền truy cập"]
    E --> F["Đánh giá tác động đến mô hình và đầu ra"]
    F --> G["Ghi nhận hành động, kiểm tra lại, phê duyệt"]
~~~

Không thể mặc định **xóa một dòng khỏi bảng nguồn** đã loại mọi ảnh hưởng khỏi mô hình đã huấn luyện; cần chính sách và đánh giá kỹ thuật về khả năng tiếp tục sử dụng, huấn luyện lại hoặc các biện pháp phù hợp khác. Quyết định cụ thể phụ thuộc nghĩa vụ áp dụng và đặc tính mô hình.

## 9. Tình huống xuyên suốt: nguồn dữ liệu cho mô hình dự báo giao trễ

### 9.1. Định nghĩa bài toán mẫu

Giả sử nhóm vận hành muốn xếp hạng các đơn còn đang giao vào **10:00 hằng ngày**, nhằm chọn một số đơn có nguy cơ **giao sau thời hạn đã cam kết** để nhân viên chủ động kiểm tra.

Đối với mỗi đơn \(i\):

- \(t_{0,i}\): thời điểm 10:00 của ngày dự đoán.
- \(d_i\): thời hạn giao đã cam kết, được xác định từ thông tin có hiệu lực trước \(t_{0,i}\).
- \(y_i=1\): đơn được xác nhận giao sau \(d_i\), hoặc không có giao đúng hạn trong một tập sự kiện đã được chứng nhận đầy đủ đến mốc đối soát.
- \(y_i=0\): có bằng chứng giao **không muộn hơn** \(d_i\).
- Nhãn **chưa xác định**: bằng chứng chưa đủ, nguồn chưa đối soát hoàn tất hoặc thời gian quan sát chưa chín.

Chỉ tạo nhãn sau khi kết quả có đủ bằng chứng theo **định nghĩa và cửa sổ đối soát đã chốt**. Không biến “chưa thấy trạng thái đã giao” trong luồng cập nhật trễ thành \(y=1\) một cách máy móc.

Khi huấn luyện mô hình cho các quyết định lúc 10:00, chỉ được dùng đặc trưng có mặt ở hệ thống **tại 10:00** của mỗi mẫu.

### 9.2. Danh mục nguồn ứng viên

| Nguồn ứng viên | Dữ liệu cần | Giá trị dự báo | Ràng buộc/điều kiện cần kiểm tra | Trạng thái minh họa |
| --- | --- | --- | --- | --- |
| **Đơn hàng nội bộ** | Mã liên kết, mốc tạo đơn, deadline, loại dịch vụ | Xác định đối tượng, thời hạn, đặc trưng | Phạm vi sử dụng nội bộ, nguồn chính thức, không xuất tên/số điện thoại | **Xem xét quyền nội bộ** |
| **Sự kiện vận chuyển của đối tác** | Trạng thái, event_time, available_at | Tiến độ trước 10:00 và nhãn đối soát | Hợp đồng API, quyền dùng cho ML, độ trễ, phạm vi chia sẻ | **Chờ phê duyệt** |
| **Dữ liệu thời tiết lịch sử được cấp phép** | Thời tiết tại khu vực và thời điểm phù hợp | Bối cảnh về điều kiện giao | Giấy phép/API, giới hạn lưu giữ, định nghĩa mốc dự báo | **Chờ xác minh giấy phép** |
| **Nội dung chat hỗ trợ nguyên văn** | Văn bản của khách và nhân viên | Có thể chứa tín hiệu sự cố | Nhiều thông tin cá nhân và ngoài mục đích; cần giảm thiểu, kiểm soát thêm | **Không thu thập vào tập ban đầu** |
| **GPS liên tục của nhân viên giao hàng** | Vị trí chi tiết theo thời gian | Có thể có tín hiệu vị trí | Tính cần thiết, quyền riêng tư người lao động, mục đích sử dụng, bảo mật | **Không đưa vào phương án ban đầu** |
| **Dữ liệu mô phỏng tuyến đường** | Tình huống giả lập | Kiểm thử thuật toán/pipeline | Cần xác minh tính đại diện trước khi đánh giá ML thật | **Chỉ kiểm thử kỹ thuật** |

**Các trạng thái trên là giả định của bài học**, không đại diện cho phê duyệt thực tế của bất kỳ tổ chức nào. Chúng minh họa việc **chưa phê duyệt thì chưa trích xuất để huấn luyện**.

### 9.3. Thiết kế ranh giới sử dụng

Có thể chia kiến trúc thành các bước:

~~~mermaid
flowchart TD
    A["Định nghĩa bài toán và thời điểm dự đoán"] --> B["Danh mục nguồn và đánh giá cần thiết"]
    B --> C{"Quyền và điều kiện đã được xác minh?"}
    C -- "Không / chưa rõ" --> D["Tạm dừng nguồn, yêu cầu làm rõ"]
    C -- "Có" --> E["Trích xuất tối thiểu và bảo vệ dữ liệu"]
    E --> F["Ghi lineage, event_time, available_at"]
    F --> G["Kiểm tra chất lượng và độ đầy đủ"]
    G --> H["Tạo đặc trưng tại t0, gán nhãn khi đủ quan sát"]
    H --> I["Chia train / validation / test theo thời gian"]
    I --> J["Huấn luyện, đánh giá và kiểm soát đầu ra"]
~~~

Trong đó, việc kiểm tra quyền không phải “một lần rồi thôi”: khi đổi mục đích, thay nhà cung cấp, mở rộng nhóm nhận hoặc dữ liệu thay đổi điều kiện sử dụng, cần đánh giá lại.

### 9.4. Hai lỗi điển hình

**Lỗi 1 — Rò rỉ thời gian:** mẫu đại diện cho đơn tại 10:00 nhưng chứa trạng thái “đã giao trễ” chỉ biết lúc 16:00. Mô hình có thể đạt điểm kiểm thử rất cao nhưng không dùng được lúc 10:00. Phải kiểm tra event_time **và** available_at khi tạo đặc trưng.

**Lỗi 2 — Có dữ liệu nhưng chưa có quyền dùng:** hợp đồng với đối tác chỉ phục vụ tra cứu vận đơn, chưa nói rõ quyền lưu lâu dài để huấn luyện mô hình. Nhóm không nên mặc định rằng truy cập API thành công đồng nghĩa được phép huấn luyện hoặc chuyển dữ liệu sang nhà cung cấp cloud. Cần làm rõ phạm vi quyền và phương án xử lý trước khi sử dụng.

## 10. Chất lượng dữ liệu là điều kiện cần, không đủ

Một tập dữ liệu **hợp pháp/hợp lệ để sử dụng** vẫn có thể **không đủ chất lượng** cho bài toán ML. Ngược lại, dữ liệu chất lượng rất cao vẫn không được dùng nếu không đáp ứng quyền và phạm vi mục đích.

Các chiều chất lượng quan trọng:

| Chiều | Ví dụ kiểm tra | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Độ đầy đủ** | Tỷ lệ đơn thiếu trạng thái vận chuyển, nhãn chưa chín | Nhãn sai, đánh giá lạc quan |
| **Độ chính xác** | Thời gian giao trong hệ nguồn có khớp sự kiện thực tế? | Đặc trưng/nhãn nhiễu |
| **Tính nhất quán** | Các trạng thái có cùng định nghĩa ở mọi đối tác? | Kết quả so sánh sai |
| **Tính kịp thời** | Độ trễ event_time → available_at | Rò rỉ hoặc tín hiệu không có khi triển khai |
| **Tính đại diện** | Đủ vùng, mùa vụ, loại dịch vụ và trường hợp khó? | Mô hình khái quát kém |
| **Độ ổn định** | Tỷ lệ thiếu và phân phối có thay đổi theo thời gian? | Data drift |
| **Khả năng truy vết** | Có thể tái tạo snapshot và các bước biến đổi? | Không tái lập kết quả |
| **Tính phù hợp quyền** | Mục đích ML và các bên nhận có được phép? | Rủi ro pháp lý, hợp đồng và niềm tin |

Nếu một đối tác chỉ gửi trạng thái cho những đơn đã xử lý thành công, tập dữ liệu dễ bị **selection bias**. Nếu đánh giá trên dữ liệu của một vùng nhưng triển khai ở vùng khác, mô hình có thể kém hiệu quả. Nhận biết nguồn và điều kiện thu thập giúp nhìn ra cả **sai lệch do quy trình tạo dữ liệu**, không chỉ lỗi định dạng.

### 10.1. Nhận diện dữ liệu nhạy cảm không cần thiết

Ngay cả khi không dùng một cột trực tiếp như giới tính hay độ tuổi, một số trường địa lý, hành vi hoặc thiết bị có thể là **biến đại diện (proxy)**. Cần đánh giá tác động lên các nhóm đối tượng và mục tiêu nghiệp vụ; tránh thu thập đặc trưng nhạy cảm chỉ vì chúng tăng điểm dự báo trên dữ liệu lịch sử.

Các phân tích công bằng phải cân nhắc cả ràng buộc về quyền xử lý dữ liệu nhạy cảm và phương pháp đánh giá được phê duyệt. Không nên suy đoán đặc điểm cá nhân từ dữ liệu thiếu căn cứ.

## 11. Quy trình duyệt nguồn theo ba trạng thái

Thay vì dùng một ô “approved = true/false”, nên phân biệt:

- **APPROVED:** bằng chứng quyền sử dụng và các điều kiện vận hành đã được xác minh trong đúng phạm vi/mục đích.
- **PENDING:** chưa đủ thông tin hoặc đang chờ đánh giá, **chưa được sử dụng** cho hoạt động bị ảnh hưởng.
- **REJECTED:** có giới hạn hoặc điều kiện không thể đáp ứng trong thiết kế hiện tại; không sử dụng nguồn cho hoạt động đó.

Quan trọng: phê duyệt phải gắn với **hoạt động cụ thể**, không gắn với nguồn một cách chung chung. Ví dụ cùng một nguồn có thể **APPROVED** cho phân tích tổng hợp nội bộ nhưng **PENDING** cho huấn luyện ML hoặc **REJECTED** cho công bố công khai.

Một bảng quyết định minh họa:

| Hoạt động | Đơn hàng nội bộ | API đối tác vận chuyển | Thời tiết bên ngoài |
| --- | --- | --- | --- |
| Xem dữ liệu trong hệ thống nguồn | APPROVED nếu đúng vai trò | Theo hợp đồng API | Theo điều khoản truy cập |
| Trích xuất vào môi trường phân tích | Cần quyền và giới hạn cột | PENDING tới khi rõ phạm vi | PENDING tới khi xác minh giấy phép |
| Huấn luyện mô hình | Cần đánh giá mục đích và dữ liệu cá nhân | PENDING nếu hợp đồng chưa rõ | PENDING nếu điều khoản chưa rõ |
| Gửi bản ghi cho nhà cung cấp thứ ba | PENDING hoặc REJECTED theo phạm vi | PENDING riêng, không kế thừa quyền truy cập | PENDING riêng theo giấy phép và hợp đồng |
| Công bố dữ liệu ra công chúng | Không suy ra từ quyền nội bộ | Không suy ra từ API | Chỉ theo điều khoản cho phép và kiểm tra thông tin dẫn xuất |

### 11.1. Mã giả kiểm soát nguồn

~~~text
ASSESS_SOURCE(source, intended_action):
    if business_purpose_is_unclear:
        return PENDING("Need a defined purpose")

    if permission_is_explicitly_denied_for_action:
        return REJECTED("Action outside permitted scope")

    if privacy_or_contract_review_is_required_but_missing:
        return PENDING("Approval/evidence incomplete")

    if dataset_scope_or_retention_cannot_be_enforced:
        return PENDING("Controls missing")

    if required_data_quality_or_time_check_has_not_passed:
        return PENDING("Quality validation incomplete")

    return APPROVED("Within verified purpose and controls")
~~~

Đây là **mô hình quy trình kiểm soát**, không phải một bộ máy xác định hợp pháp tự động. Điều kiện phê duyệt thật phải do tổ chức định nghĩa theo pháp luật và hợp đồng áp dụng; không thể thay thế đánh giá chuyên môn chỉ bằng việc mã chạy ra chữ APPROVED.

## 12. Ví dụ Python: kiểm tra phạm vi nguồn trước khi dùng

Đoạn mã tự chứa sau minh họa một bước rà soát **trạng thái hồ sơ**, không thực hiện thu thập dữ liệu và không xác định quyền hợp pháp thay cho người có thẩm quyền.

~~~python
from dataclasses import dataclass
from enum import Enum


class ReviewStatus(Enum):
    APPROVED = "APPROVED"
    PENDING = "PENDING"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class SourceRecord:
    name: str
    purpose: str
    allowed_actions: frozenset
    rights_review: ReviewStatus
    safeguards_ready: bool
    data_quality_checked: bool


def check_source(source, action, intended_purpose):
    reasons = []

    if source.rights_review is ReviewStatus.REJECTED:
        return ReviewStatus.REJECTED, ["Rights review rejected"]

    if source.purpose != intended_purpose:
        reasons.append("Purpose mismatch")

    if action not in source.allowed_actions:
        reasons.append("Action not yet authorized")

    if source.rights_review is not ReviewStatus.APPROVED:
        reasons.append("Rights review incomplete")

    if not source.safeguards_ready:
        reasons.append("Required safeguards not verified")

    if not source.data_quality_checked:
        reasons.append("Quality/time checks not completed")

    if reasons:
        return ReviewStatus.PENDING, reasons

    return ReviewStatus.APPROVED, ["Within recorded approval"]


internal_orders = SourceRecord(
    name="orders_snapshot",
    purpose="delivery_delay_prediction",
    allowed_actions=frozenset({"internal_analysis", "model_training"}),
    rights_review=ReviewStatus.APPROVED,
    safeguards_ready=True,
    data_quality_checked=True,
)

carrier_events = SourceRecord(
    name="carrier_events",
    purpose="delivery_delay_prediction",
    allowed_actions=frozenset({"shipment_lookup"}),
    rights_review=ReviewStatus.PENDING,
    safeguards_ready=True,
    data_quality_checked=False,
)

for source in (internal_orders, carrier_events):
    status, reasons = check_source(
        source,
        action="model_training",
        intended_purpose="delivery_delay_prediction",
    )
    print(source.name, status.value, reasons)
~~~

Kết quả minh họa:

~~~text
orders_snapshot APPROVED ['Within recorded approval']
carrier_events PENDING ['Action not yet authorized', 'Rights review incomplete', 'Quality/time checks not completed']
~~~

**Cách hiểu đúng:** trường **rights_review=APPROVED** của mẫu là **dữ kiện giả định trong mã**. Để sử dụng thật, phải có hồ sơ phê duyệt xác thực, điều kiện ràng buộc được lưu trữ và một bước phê duyệt không thể tự ý bỏ qua. Mã chỉ cho thấy cách **không để trạng thái thiếu chứng cứ bị ngầm hiểu là có quyền**.

Một hệ thống hoàn chỉnh còn cần kiểm tra phạm vi đối tượng, mục đích chi tiết, thời hạn phê duyệt, người nhận, dữ liệu cá nhân, nơi lưu, version của nguồn và các yêu cầu pháp lý/hợp đồng tương ứng.

## 13. Tình huống lỗi và phương án thay thế

| Vấn đề phát hiện | Không nên làm | Phương án phù hợp hơn |
| --- | --- | --- |
| Thiếu quyền dùng dữ liệu đối tác để huấn luyện | Sao chép dữ liệu rồi “xin phép sau” | Làm rõ hợp đồng/quyền trước; sử dụng nguồn đã được duyệt trong thời gian chờ |
| Nguồn web công khai nhưng không rõ giấy phép | Coi công khai là được sao chép, thương mại hóa | Xác minh điều khoản; dùng API/dataset có giấy phép rõ hoặc đổi nguồn |
| Dữ liệu cá nhân không cần thiết | Trích xuất toàn bộ bản ghi rồi xóa thủ công tùy ý | Thiết kế danh sách cột tối thiểu ngay tại bước trích xuất |
| Trạng thái giao hàng có độ trễ | Dùng dữ liệu tới sau \(t_0\) rồi kiểm thử như dữ liệu quá khứ | Lưu event_time và available_at; tạo snapshot đúng thời điểm |
| Dataset chỉ gồm đơn giao thành công | Kết luận mô hình đại diện mọi đơn | Kiểm tra thiếu dữ liệu, điều kiện tham gia và sai lệch mẫu |
| Không có nhãn đủ chín | Gán “không trễ” cho tất cả đơn chưa thấy trễ | Định nghĩa cửa sổ quan sát, đối soát và nhãn chưa biết |
| Chưa có thỏa thuận với nhà cung cấp gán nhãn | Gửi tệp chứa dữ liệu khách hàng ngay | Giảm thiểu dữ liệu, thẩm định bên nhận, hợp đồng và biện pháp bảo vệ |
| Hết hạn quyền lưu giữ | Giữ dataset và bản sao vô hạn | Rà soát lineage, ngừng sử dụng/xóa/hạn chế theo nghĩa vụ áp dụng |
| Đổi mục đích từ chăm sóc đơn sang chấm điểm nhân viên | Dùng lại dữ liệu vì cùng nguồn | Tổ chức đánh giá mục đích mới, tác động và quyền sử dụng |
| Nhà cung cấp nguồn thay đổi schema | Huấn luyện tiếp như dữ liệu không đổi | Kiểm tra phiên bản schema, giá trị thiếu, phân phối và tương thích |

## 14. Bài tập thực hành: lập nguồn dữ liệu cho mô hình ML

### 14.1. Đề bài

Một trung tâm học trực tuyến muốn dự báo **người học có nguy cơ không hoàn thành bài tập của tuần tiếp theo** để gửi lời nhắc học tập.

Mỗi dự đoán thực hiện vào **20:00 Chủ nhật**; đơn vị dự đoán là một người học đăng ký lớp trong tuần đó. Dữ liệu được đề xuất:

| Mã | Nguồn ứng viên | Tình trạng được biết |
| --- | --- | --- |
| D1 | Nhật ký hoàn thành bài tập nội bộ | Có quyền xem phục vụ tổ chức lớp; chưa rõ phạm vi tái dùng để huấn luyện ML |
| D2 | Số lượt đăng nhập từ hệ thống học tập | Chỉ cần tổng hợp theo tuần; có thể tính nội bộ |
| D3 | Nội dung tin nhắn riêng giữa người học và tư vấn viên | Có thông tin cá nhân; chưa có đánh giá về tính cần thiết và quyền dùng |
| D4 | Lịch nghỉ lễ từ cơ sở dữ liệu mở | Có URL tải nhưng nhóm chưa kiểm tra giấy phép |
| D5 | Kết quả bài tập của tuần tiếp theo | Chỉ có sau thời điểm 20:00 Chủ nhật |
| D6 | Tập dữ liệu giả lập về việc nộp bài | Được tạo để thử pipeline, chưa đối chiếu với phân phối người học thật |

Yêu cầu:

1. Xác định nguồn nào **cần xem xét trước khi thu thập hoặc huấn luyện** và vì sao.
2. Phân biệt đặc trưng có thể có vào 20:00 Chủ nhật với nhãn xuất hiện sau đó.
3. Đề xuất một thiết kế **tối thiểu hóa dữ liệu** cho D2 và D3.
4. Lập bảng source inventory ngắn cho hai nguồn bạn chọn, gồm: chủ sở hữu, mục đích, trường cần thiết, quyền, độ trễ và cách chia sẻ.
5. Nếu bộ phận vận hành muốn gửi dữ liệu chi tiết sang một nhà cung cấp ML bên ngoài, cần rà soát thêm ít nhất bốn nhóm điều kiện nào?
6. Có nên dùng D6 để báo cáo “mô hình đạt 95% chính xác trên người học thật” không? Giải thích.

Các thông tin trên là **dữ kiện học tập giả định**. Không tự suy ra đã có phê duyệt hoặc hợp đồng khi đề bài chưa nói.

### 14.2. Gợi ý tự kiểm tra trước khi xem đáp án

Một phương án đủ chặt cần chỉ rõ: (a) mục đích và thời điểm dự đoán, (b) quyền huấn luyện không được suy ra từ quyền xem, (c) đặc trưng phải có trước \(t_0\), (d) nhãn cần thời gian quan sát, (e) hạn chế dữ liệu cá nhân không cần thiết, và (f) thay đổi bên nhận là một hoạt động chia sẻ cần thẩm định riêng.

### 14.3. Đáp án tham khảo

**Câu 1:** D1 cần xác minh quyền tái sử dụng cho ML dù đã có quyền xem phục vụ tổ chức lớp. D2 có thể là nguồn phù hợp sau khi xác định mục đích và quyền xử lý sự kiện đăng nhập. D3 chưa có căn cứ để trích xuất nguyên văn; nên tạm loại khỏi tập ban đầu. D4 cần kiểm tra giấy phép, giới hạn sử dụng và yêu cầu ghi nguồn. D5 là **nguồn nhãn tương lai**, không được đưa vào đặc trưng tại thời điểm dự đoán. D6 chỉ hỗ trợ phát triển và kiểm thử kỹ thuật khi chưa chứng minh độ đại diện.

**Câu 2:** Các thống kê nộp bài hoặc đăng nhập đã phát sinh **và sẵn sàng tại 20:00 Chủ nhật** có thể là đặc trưng ứng viên, nếu quyền sử dụng phù hợp. Kết quả hoàn thành bài tập của tuần tiếp theo chỉ dùng để **tạo nhãn** khi kết quả đã đủ thời gian quan sát và đối soát; không dùng làm đặc trưng của dự đoán trước đó.

**Câu 3:** D2 có thể được tổng hợp thành **số phiên đăng nhập trong 7 ngày** hoặc **số ngày hoạt động**, gắn với mã học viên kỹ thuật thay vì địa chỉ IP/thiết bị chi tiết nếu không cần. Với D3, **không thu thập nguyên văn mặc định**; nếu có nhu cầu thật, phải thẩm định mục đích/quyền và xem liệu chỉ cần một trạng thái nghiệp vụ đã xác minh, chẳng hạn “đã nhận yêu cầu hỗ trợ”, thay vì nội dung tin nhắn không.

**Câu 4:** Ví dụ danh mục hai nguồn:

| Nguồn | Chủ sở hữu | Mục đích/trường | Quyền hiện tại | Độ trễ và chia sẻ |
| --- | --- | --- | --- | --- |
| D1 | Đội quản lý đào tạo | Số bài đã nộp trước \(t_0\), mã lớp | Chờ xác minh dùng cho ML | Chỉ dùng snapshot đúng \(t_0\); chưa chia sẻ ra ngoài |
| D2 | Đội nền tảng học tập | Số ngày có hoạt động trong tuần | Chờ kiểm tra và phê duyệt phạm vi | Độ trễ theo luồng log; chỉ chia sẻ chỉ số tổng hợp theo quyền |

**Câu 5:** Cần kiểm tra quyền/chỉ dẫn đối với nhà cung cấp, mục đích xử lý, loại thông tin cá nhân, điều khoản bảo mật và nhà thầu phụ, khu vực xử lý/chuyển giao, thời hạn lưu/xóa và nhật ký, biện pháp kiểm soát truy cập, quyền đối với dữ liệu và mô hình dẫn xuất. Chỉ gửi những trường thật sự cần khi các điều kiện đã được đáp ứng.

**Câu 6:** Không. Dataset mô phỏng chỉ có thể kiểm tra code, schema, các trường hợp bất thường hoặc mô phỏng một số kịch bản. Không thể lấy độ chính xác trên dữ liệu giả lập làm bằng chứng về chất lượng trên **người học thật chưa gặp** nếu chưa có đánh giá độc lập với dữ liệu thực hợp lệ và đại diện.

## 15. Checklist trước khi đưa nguồn vào dự án

Trước khi nhóm kỹ thuật được phép dùng một nguồn để xây mô hình, cần có câu trả lời rõ cho:

1. **Mục đích:** mô hình giải quyết vấn đề gì, ai nhận kết quả, sử dụng để quyết định gì?
2. **Nguồn:** dữ liệu tới từ đâu, ai quản lý, có phải nguồn chính thức không?
3. **Thời gian:** timestamp, độ trễ, snapshot, cửa sổ nhãn có được định nghĩa và kiểm tra không?
4. **Quyền thu thập:** việc lấy bản sao có được cho phép cho đúng phương thức và phạm vi không?
5. **Quyền sử dụng:** phân tích, gán nhãn, huấn luyện, suy luận và dùng kết quả có phù hợp không?
6. **Quyền chia sẻ:** người nhận, nhà thầu phụ, nơi xử lý, nội bộ/bên ngoài, dữ liệu dẫn xuất có được phép không?
7. **Thông tin cá nhân:** có căn cứ xử lý thích hợp, giảm thiểu dữ liệu, phân quyền và bảo vệ không?
8. **Giấy phép/hợp đồng:** có điều kiện ghi nguồn, thời hạn, điều khoản cấm hoặc giới hạn onward sharing không?
9. **Chất lượng:** dữ liệu đầy đủ, không rò rỉ thời gian, có nhãn chín và đại diện cho bài toán không?
10. **Lưu giữ:** thời hạn, hủy/xóa, xử lý thu hồi quyền và dữ liệu phụ thuộc đã rõ chưa?
11. **Truy vết:** có mã nguồn, phiên bản, người phê duyệt, bản chụp và lineage tới mô hình không?
12. **Rà soát lại:** có điểm kiểm soát khi đổi mục đích, đối tác, schema, luật hoặc nơi triển khai không?

Nếu một câu trả lời trọng yếu vẫn là **“chưa rõ”**, trạng thái đúng thường là **PENDING** cho hoạt động liên quan, không phải mặc định **APPROVED**.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Nguồn dữ liệu** | Nơi phát sinh hoặc cung cấp bản ghi; phải biết trách nhiệm và quyền kiểm soát. |
| **Source inventory** | Hồ sơ tập trung về mục đích, chủ sở hữu, quyền, giới hạn, chất lượng và chia sẻ. |
| **Data provenance/lineage** | Dấu vết nguồn gốc và các bước biến đổi đến tập ML, mô hình và đầu ra. |
| **Thu thập** | Tiếp nhận hoặc sao chép dữ liệu theo mục đích/phương thức được phép. |
| **Sử dụng** | Phân tích, gán nhãn, huấn luyện và suy luận; mỗi hoạt động có thể có giới hạn khác nhau. |
| **Chia sẻ** | Truyền dữ liệu hoặc dẫn xuất cho bên nhận; cần xác định người nhận và phạm vi. |
| **Data minimization** | Chỉ xử lý các trường và khoảng thời gian cần thiết cho mục tiêu hợp lệ. |
| **Point-in-time correctness** | Đặc trưng chỉ dựa trên thông tin đã tồn tại và có thể truy cập tại thời điểm dự đoán. |
| **Nhãn chưa chín** | Chưa đủ thời gian/bằng chứng để xác định kết quả; không tự gán âm tính. |
| **Phê duyệt theo hoạt động** | Được xem không có nghĩa được huấn luyện hoặc chia sẻ; quyền phải gắn với mục đích cụ thể. |
| **APPROVED / PENDING / REJECTED** | Ba trạng thái giúp phân biệt đủ cơ sở, thiếu chứng cứ và không được phép. |
| **Bảo mật và lưu giữ** | Quản lý quyền truy cập, mã hóa, thời hạn và xử lý khi quyền thay đổi. |

**Kết luận:** Chọn nguồn dữ liệu cho AI/ML là sự kết hợp giữa **giá trị đối với bài toán**, **quyền thu thập–sử dụng–chia sẻ**, **chất lượng theo thời gian** và **khả năng quản trị vòng đời**. Dữ liệu có ích nhưng chưa đủ quyền cần được giữ ở trạng thái chờ, không được dùng trước rồi hợp thức hóa sau. Một tập dữ liệu được xây dựng từ những nguồn có hồ sơ rõ, phạm vi sử dụng hợp lệ, dấu vết biến đổi và kiểm tra chất lượng sẽ tạo nền tảng vững hơn cho bước gán nhãn, huấn luyện, đánh giá sai số và triển khai mô hình có thể giải thích, kiểm toán.
