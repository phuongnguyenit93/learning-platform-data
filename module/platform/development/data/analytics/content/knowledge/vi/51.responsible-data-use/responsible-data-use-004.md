# Tránh lộ thông tin qua nhóm quá nhỏ hoặc biểu đồ quá chi tiết

Một dashboard onboarding cho thấy số tài khoản mới theo ngôn ngữ, thiết bị và khu vực. Người xem có thể lọc đến một tổ hợp chỉ có hai tài khoản, rồi nhận ra ai đã gặp sự cố từ một tỷ lệ ticket 100%. Dashboard không hiển thị tên hay email, nhưng người xem biết một người trong nhóm đó vừa liên hệ hỗ trợ. Chỉ một ô nhỏ hoặc một biểu đồ theo giờ cũng có thể tiết lộ thông tin mà bảng tổng hợp tưởng như đã che đi.

**Kiểm soát tiết lộ thống kê** giúp chia sẻ xu hướng đủ hữu ích cho quyết định mà hạn chế khả năng suy ra thông tin về một cá nhân hoặc một nhóm rất nhỏ. Rủi ro không chỉ đến từ ô có ít bản ghi; nó còn xuất hiện khi biểu đồ quá chi tiết, bộ lọc chồng lấn, truy vấn lặp lại, tổng phụ và các ô còn lại cho phép tính ngược một giá trị đã ẩn.

Bài thuộc chương **Trách nhiệm với dữ liệu**, module **DATA_ANALYTICS**. Người học sẽ đánh giá rủi ro từ nhóm nhỏ và độ chi tiết của biểu đồ, chọn mức tổng hợp, suppression, complementary suppression, kiểm soát bộ lọc và thiết kế dashboard an toàn. Mọi tên bảng, số liệu, ngưỡng và kết quả minh họa đều là **dữ liệu học tập tổng hợp**, không mô tả khách hàng hoặc hệ thống thực tế.

> **Nguyên tắc:** trước khi công bố một bảng hoặc biểu đồ, hãy thử xem người nhận có thể suy ra điều gì từ ô nhỏ, tổng phụ, bộ lọc, chuỗi thời gian và những báo cáo họ đã có. Ẩn một con số riêng lẻ không đủ nếu phần còn lại cho phép tính ngược.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao nhóm quá nhỏ có thể tiết lộ thông tin dù không hiển thị định danh.
2. Phân biệt nhận diện trực tiếp, tái nhận diện và suy luận thuộc tính.
3. Đánh giá rủi ro khi kết hợp nhiều chiều phân nhóm và bộ lọc.
4. Xác định mức chi tiết phù hợp cho thời gian, địa lý, thiết bị và ngôn ngữ.
5. Chọn ngưỡng suppression theo rủi ro và mục đích, không dùng một ngưỡng máy móc.
6. Áp dụng complementary suppression để ngăn tính ngược từ tổng và các ô còn lại.
7. Nhận diện differencing attack từ truy vấn chồng lấn hoặc báo cáo liên tiếp.
8. Thiết kế dashboard có tổng hợp, drill-down và export an toàn.
9. Phân biệt count, rate, denominator và rủi ro lộ thông tin qua số 0.
10. Giải thích giới hạn của k-anonymity và differential privacy.
11. Viết SQL tổng hợp và gắn cờ nhóm nhỏ trước khi xuất kết quả.
12. Dùng Python để kiểm tra kích thước ô và áp dụng suppression.
13. Kiểm tra rủi ro từ top-N, outlier, tooltip, filter và biểu đồ theo thời gian.
14. Đánh giá đánh đổi giữa bảo vệ riêng tư và tính hữu ích của báo cáo.
15. Xác định quyền truy cập, retention, export control và audit log.
16. Lập risk register cho một dashboard phân nhóm.
17. Thiết kế quy trình review trước khi công bố dữ liệu tổng hợp.
18. Xử lý sự cố khi một biểu đồ hoặc bảng đã tiết lộ ô nhỏ.
19. Viết chú thích nêu rõ mức tổng hợp và giới hạn diễn giải.
20. Giải 20 bài tập về small-cell disclosure, biểu đồ và kiểm soát tiết lộ thống kê.

## 2. Bốn câu hỏi trước khi phân tích

Trước khi mở dữ liệu, hãy trả lời:

1. **Mục đích:** vấn đề nào cần giải quyết và vì sao cần dữ liệu?
2. **Tính cần thiết:** có thể trả lời bằng dữ liệu ít nhạy cảm hơn, tổng hợp hơn hoặc ít trường hơn không?
3. **Tác động:** kết quả sẽ ảnh hưởng đến ai, bằng cách nào, và ai chịu trách nhiệm?
4. **Kiểm soát:** ai được truy cập, dữ liệu được giữ bao lâu, và điều gì xảy ra nếu có sai lệch hoặc sự cố?

Nếu chưa xác định được mục đích hoặc người chịu trách nhiệm, chưa nên thu thập thêm dữ liệu chỉ vì dữ liệu đó “có thể hữu ích”.

## 3. Tình huống thực hành: dashboard onboarding theo nhóm

Một dịch vụ phần mềm giả định muốn chia sẻ xu hướng onboarding theo ngôn ngữ giao diện và loại thiết bị. Dashboard dành cho quản lý sản phẩm và nhóm hỗ trợ; nó không cần cho phép nhận diện tài khoản riêng lẻ.

Dashboard cần trả lời số tài khoản mới và tỷ lệ có ít nhất một ticket hỗ trợ trong 7 ngày đầu. Các chiều mong muốn là tuần đăng ký, ngôn ngữ giao diện, loại thiết bị và vùng lớn. Một số tổ hợp hiếm có thể chỉ gồm 1–5 tài khoản.

**Câu hỏi kinh doanh:** làm sao chia sẻ xu hướng onboarding đủ chi tiết để phát hiện vấn đề trải nghiệm, nhưng không để người xem suy ra tài khoản nào đã gặp sự cố hoặc thuộc một nhóm quá nhỏ?

Người xem có thể đã biết một khách hàng cụ thể vừa liên hệ hỗ trợ. Vì vậy, ngay cả bảng không có ID cũng phải được đánh giá trong bối cảnh kiến thức phụ trợ của người nhận. Mục tiêu là chia sẻ số liệu tổng hợp, không phải tạo danh sách người dùng.

## 4. Xác định mục đích và giới hạn sử dụng

Một mục đích có thể kiểm tra được cần nêu:

| Thành phần | Ví dụ trong case study |
| --- | --- |
| Mục đích | Phát hiện xu hướng onboarding theo nhóm đủ lớn để cải thiện tài liệu và trải nghiệm. |
| Đối tượng | Quản lý sản phẩm, Data và Support được phân quyền. |
| Đầu ra | Bảng/biểu đồ tổng hợp theo tuần, ngôn ngữ và loại thiết bị đã được kiểm soát. |
| Hành động được phép | Ưu tiên cải thiện tài liệu hoặc trải nghiệm ở cấp nhóm. |
| Hành động không được phép | Drill-down để tìm tài khoản cụ thể hoặc suy luận ai đã mở ticket. |
| Thời hạn | Theo chu kỳ báo cáo và retention đã phê duyệt. |
| Owner | Product analytics owner cùng Data/Privacy/Security. |

Không mở rộng mục đích ngầm từ “cải thiện onboarding” sang quảng cáo, xếp hạng khách hàng, giám sát nhân viên hoặc quyết định điều kiện dịch vụ. Nếu mục đích thay đổi, cần đánh giá lại tính cần thiết, cơ sở sử dụng, thông báo, quyền truy cập và tác động.

## 5. Danh mục dữ liệu và phân loại rủi ro

Một data inventory cần mô tả nguồn, trường, mục đích, độ nhạy, người sở hữu và thời hạn:

| Trường dữ liệu | Mục đích trong pilot | Rủi ro cần xem xét |
| --- | --- | --- |
| `account_id` | Khử trùng lặp trong vùng xử lý | Định danh giả danh; không xuất ra dashboard. |
| `signup_at` | Tạo cohort theo tuần | Timestamp chính xác có thể nhận diện người. |
| `device_category` | Phân tích trải nghiệm theo loại thiết bị | Loại hiếm tạo ô nhỏ. |
| `ui_language` | Kiểm tra tài liệu theo ngôn ngữ | Tổ hợp ngôn ngữ × thiết bị có thể hiếm. |
| `region_bucket` | Phân tích theo vùng lớn | Vùng nhỏ có thể làm lộ thành viên. |
| `has_support_ticket_7d` | Tỷ lệ ticket tổng hợp | Số 0/1 trong nhóm rất nhỏ có thể tiết lộ sự cố. |
| `free_text_message` | Không cần cho dashboard | Có thể chứa thông tin cá nhân; loại khỏi tập phân tích. |
| `email`, `phone`, `full_name` | Không cần cho dashboard | Định danh trực tiếp; không xuất hoặc đưa vào chart. |

Phân loại phải dựa trên ngữ cảnh, khả năng liên kết và chính sách áp dụng; không có một danh sách trường nào luôn an toàn trong mọi hệ thống. Một trường “không có tên” vẫn có thể nhận diện khi kết hợp với thời gian, vị trí hoặc dữ liệu công khai.

## 6. Tối thiểu hóa dữ liệu

Nguyên tắc **data minimization**: chỉ thu thập và xử lý những trường cần thiết, ở độ chi tiết thấp nhất vẫn trả lời được câu hỏi.

Ví dụ:

- Dùng `device_category` như `mobile`, `desktop`, `tablet` thay vì fingerprint thiết bị.
- Dùng số bước onboarding hoàn tất thay vì lưu toàn bộ chuỗi thao tác chi tiết.
- Dùng trạng thái `has_support_ticket` thay vì sao chép nội dung ticket.
- Dùng tuần signup thay vì timestamp chính xác nếu không cần phân tích theo giờ.
- Loại email, số điện thoại, tên và nội dung chat khỏi bảng feature.
- Chỉ giữ `account_id` giả danh trong vùng xử lý được kiểm soát; không xuất nó vào báo cáo tổng hợp.

Một trường có thể hữu ích cho dự báo nhưng không cần thiết cho hành động hỗ trợ. Hãy hỏi: **nếu bỏ trường này, mục tiêu có còn đạt được không?** Nếu có, ưu tiên bỏ hoặc tổng hợp trường đó.

## 7. Giới hạn mục đích và tính minh bạch

Người dùng cần được thông tin phù hợp về cách dữ liệu được sử dụng theo chính sách và yêu cầu áp dụng. Nhóm phân tích cần phối hợp với owner để làm rõ:

- Dữ liệu được dùng cho mục đích gì.
- Loại dữ liệu nào được xử lý.
- Kết quả có ảnh hưởng đến trải nghiệm hoặc hành động nào.
- Có người xem xét hay tự động ra quyết định.
- Kênh liên hệ hoặc quy trình thực hiện quyền của người dùng nếu có.

Không tự khẳng định rằng một thông báo hoặc thao tác đồng ý chung bao phủ mọi mục đích phân tích. Cơ sở sử dụng dữ liệu, nghĩa vụ thông báo, quyền của chủ thể dữ liệu và yêu cầu lưu trữ phụ thuộc bối cảnh, hợp đồng và luật áp dụng; cần người phụ trách phù hợp xác nhận.

## 8. Vòng đời dữ liệu: thu thập, dùng, lưu và xóa

Quyền riêng tư không kết thúc khi notebook hoàn tất. Cần kiểm soát cả:

1. **Thu thập:** có đúng mục đích, nguồn và quyền xử lý?
2. **Truyền:** dữ liệu có được mã hóa và gửi qua kênh được phép?
3. **Lưu:** vùng lưu có phân quyền, mã hóa và audit?
4. **Sử dụng:** có giới hạn trường, người dùng và mục đích?
5. **Chia sẻ:** có tổng hợp, kiểm tra nhóm nhỏ và phê duyệt?
6. **Lưu giữ:** thời hạn có được xác định theo mục đích và yêu cầu áp dụng?
7. **Xóa/ẩn danh:** bản sao, cache, export và bản sao lưu được xử lý theo chính sách?

Đừng giữ bảng phân tích vô thời hạn chỉ vì có thể dùng cho một câu hỏi tương lai. Cần có lịch hết hạn, owner và quy trình xóa hoặc chuyển sang dữ liệu tổng hợp phù hợp.

## 9. Dữ liệu định danh, giả danh và ẩn danh

| Khái niệm | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Định danh trực tiếp** | Tên, email, số điện thoại hoặc ID có thể trực tiếp trỏ tới cá nhân/tài khoản. | Rủi ro cao; hạn chế dùng trong phân tích. |
| **Định danh gián tiếp** | Thuộc tính có thể nhận diện khi kết hợp, như timestamp hiếm, vùng nhỏ, thiết bị hiếm. | Nhiều trường tưởng vô hại có thể ghép thành dấu vân tay. |
| **Pseudonymization** | Thay định danh bằng mã giả, khóa liên kết được giữ riêng. | Vẫn có thể liên kết lại; không mặc nhiên là dữ liệu ẩn danh. |
| **Anonymization** | Biến đổi để không thể nhận diện lại theo tiêu chí và bối cảnh đánh giá phù hợp. | Cần đánh giá rủi ro tái nhận diện; không chỉ xóa tên. |

Hash email không tự động làm dữ liệu ẩn danh. Email có không gian giá trị dễ đoán; người có dữ liệu đối chiếu có thể thử hash các giá trị phổ biến. Nếu cần liên kết bản ghi, dùng cơ chế giả danh được quản lý khóa, phân quyền và mục đích rõ ràng.

## 10. Rủi ro tái nhận diện khi kết hợp dữ liệu

Một bảng không có tên vẫn có thể tiết lộ một người khi kết hợp các thuộc tính hiếm. Ví dụ: ngôn ngữ hiếm + thiết bị hiếm + thời điểm đăng ký chính xác + khu vực nhỏ có thể tạo một tổ hợp gần như duy nhất.

Khi đánh giá, hãy xem:

- Số tổ hợp thuộc tính gần như duy nhất.
- Khả năng liên kết với nguồn công khai hoặc bảng nội bộ khác.
- Người nhận báo cáo có hiểu biết phụ trợ gì.
- Mức độ chi tiết theo thời gian/vị trí/nhóm.
- Quy mô nhóm nhỏ và khả năng suy luận thành viên.
- Khả năng truy ngược qua ID, URL, log hoặc metadata.

Không chỉ đánh giá từng cột riêng lẻ. Rủi ro nằm ở **tổ hợp và bối cảnh chia sẻ**.

## 11. Kiểm soát nhóm nhỏ trong báo cáo

Một dashboard phân tích theo ngôn ngữ và loại thiết bị có thể tạo nhóm chỉ có một hoặc hai tài khoản. Nếu số liệu chi tiết được chia sẻ rộng, người xem có thể suy ra ai đã dùng dịch vụ.

Biện pháp tùy rủi ro:

- Gộp nhóm hiếm vào `Other` hoặc `Unknown`.
- Ẩn ô dưới ngưỡng đã phê duyệt.
- Giảm độ chi tiết thời gian hoặc địa lý.
- Không cho phép drill-down về bản ghi cá nhân.
- Kiểm tra chênh lệch giữa các truy vấn liên tiếp để tránh suy luận bằng phép trừ.
- Giới hạn export và lưu audit log.

Ngưỡng ẩn ô không phải một con số áp dụng cho mọi tình huống. Cần cân nhắc dữ liệu nhạy cảm, khả năng liên kết, quy mô người nhận, các ô giao nhau và chính sách tổ chức. **Ẩn một ô nhưng để lộ tổng và các ô còn lại** vẫn có thể cho phép tính ngược giá trị đã ẩn.

## 12. Giới hạn của k-anonymity và các phương pháp ẩn danh

K-anonymity thường xem xét liệu mỗi tổ hợp quasi-identifier có xuất hiện ở ít nhất \(k\) bản ghi hay không. Đây là một góc nhìn hữu ích về độ hiếm của tổ hợp, nhưng không bảo đảm an toàn trước mọi kiểu suy luận:

- Nếu mọi bản ghi trong nhóm đều có cùng thuộc tính nhạy cảm, người xem vẫn có thể suy ra thuộc tính đó.
- Nếu dữ liệu nền có thể liên kết với nguồn khác, nhóm k-anonymous vẫn có thể bị nhận diện.
- Tính duy nhất thay đổi theo thời gian và dữ liệu phụ trợ.
- Một bảng được bảo vệ riêng có thể mất bảo vệ khi kết hợp nhiều bảng.

L-diversity, t-closeness, generalization và suppression xử lý một số rủi ro cụ thể nhưng không thay thế đánh giá tổng thể. Chọn biện pháp dựa trên mô hình đe dọa, mục đích và khả năng truy cập thực tế.

## 13. Differential privacy: bảo vệ thông tin trong thống kê tổng hợp

Differential privacy (DP) là một khuôn khổ định lượng mức ảnh hưởng của việc thêm hoặc bỏ một cá nhân trong dữ liệu lên phân phối kết quả được công bố. Tham số \(\varepsilon\) thường biểu thị mức bảo vệ; với cùng điều kiện khác, \(\varepsilon\) nhỏ hơn thường tương ứng bảo vệ mạnh hơn nhưng kết quả có thể nhiễu hơn. Một số cơ chế còn dùng \(\delta\).

DP có thể hữu ích khi công bố thống kê tổng hợp, nhưng cần:

- Chọn đơn vị bảo vệ đúng (user, account, household...).
- Giới hạn đóng góp của mỗi đơn vị để một người không chi phối tổng.
- Chọn cơ chế và ngân sách privacy phù hợp.
- Theo dõi **privacy budget composition** qua nhiều truy vấn.
- Xác định ai được phép truy vấn và kết quả được công bố ở đâu.
- Đánh giá độ chính xác còn lại cho quyết định kinh doanh.

Không thể thêm nhiễu tùy ý rồi gọi kết quả là differential privacy. DP đòi hỏi cơ chế, giả định, ngân sách và triển khai đúng. Cũng không có một giá trị \(\varepsilon\) mặc định phù hợp cho mọi sản phẩm.

## 14. Chọn phương pháp bảo vệ theo mục đích

| Phương pháp | Hữu ích khi | Giới hạn |
| --- | --- | --- |
| **Aggregation** | Chia sẻ tỷ lệ/tổng hợp thay vì bản ghi. | Có thể bị suy luận từ nhóm nhỏ hoặc truy vấn chồng lấn. |
| **Suppression** | Ẩn ô quá nhỏ hoặc quá nhạy cảm. | Có thể tính ngược nếu không bảo vệ các ô liên quan. |
| **Generalization** | Giảm độ chi tiết ngày, vùng, tuổi hoặc loại thiết bị. | Mất chi tiết; không tự loại mọi khả năng tái nhận diện. |
| **Pseudonymization** | Liên kết bản ghi trong môi trường kiểm soát. | Vẫn là dữ liệu có thể liên kết lại qua khóa. |
| **Differential privacy** | Công bố thống kê với bảo đảm riêng tư định lượng. | Cần thiết kế ngân sách, clipping và đánh đổi độ chính xác. |
| **Secure enclave/controlled environment** | Phân tích cần dữ liệu chi tiết nhưng giới hạn môi trường. | Cần kiểm soát người dùng, export, log và vận hành. |

Không có một kỹ thuật đơn lẻ giải quyết tất cả. Có thể cần kết hợp nhiều lớp và kiểm tra cả đường dữ liệu từ nguồn đến báo cáo.

## 15. Chọn độ chi tiết của biểu đồ

Mỗi chiều phân tích có nhiều mức chi tiết. Mức thấp hơn giúp phát hiện xu hướng; mức quá chi tiết có thể làm lộ nhóm nhỏ:

| Chiều | Mức chi tiết cao | Mức tổng hợp hơn |
| --- | --- | --- |
| Thời gian | Giờ, phút, ngày | Tuần hoặc tháng |
| Địa lý | Phường, tuyến phố, tọa độ | Tỉnh/thành hoặc vùng lớn |
| Thiết bị | Model và phiên bản cụ thể | Mobile / desktop / tablet |
| Ngôn ngữ | Locale hiếm, biến thể vùng | Nhóm ngôn ngữ đủ lớn |
| Hành vi | Từng event hoặc chuỗi thao tác | Số bước/nhóm hành vi tổng hợp |
| Khách hàng | Một tài khoản | Cohort hoặc phân khúc đủ lớn |

Chọn mức chi tiết theo câu hỏi quyết định. Nếu quản lý chỉ cần biết xu hướng theo tuần, không xuất biểu đồ theo giờ. Nếu cần phát hiện vấn đề ở một thị trường nhỏ, dùng quy trình truy cập có kiểm soát thay vì đưa mọi ô nhỏ vào dashboard chung.

## 16. Fixture: bảng chéo ngôn ngữ × thiết bị

Dashboard giả định dùng **120 tài khoản** trong một cohort. Bảng nội bộ có số lượng tài khoản và số người có ít nhất một ticket trong 7 ngày:

| Ngôn ngữ | Mobile | Desktop | Tablet | Tổng |
| --- | ---: | ---: | ---: | ---: |
| **VI** | 50 / 15 | 25 / 6 | 5 / 1 | **80 / 22** |
| **EN** | 20 / 3 | 15 / 4 | 5 / 1 | **40 / 8** |
| **Tổng** | **70 / 18** | **40 / 10** | **10 / 2** | **120 / 30** |

Mỗi ô ghi **số tài khoản / số tài khoản có ticket**. Các ô Tablet chỉ có 5 tài khoản; số ticket bằng 1. Nếu biểu đồ công khai cả số lượng lẫn tỷ lệ, người xem có thể biết chính xác một tài khoản trong ô đã gặp sự cố.

Đây là dữ liệu tổng hợp giả định. Không xuất danh sách account để tạo biểu đồ này.

## 17. Primary suppression: ẩn ô có rủi ro

**Primary suppression** là ẩn trực tiếp ô không đạt tiêu chí công bố. Ví dụ chính sách minh họa:

- Không công bố ô có dưới **10 tài khoản**.
- Không công bố số sự kiện nhạy cảm trong khoảng **1–4** nếu có thể suy ra một người cụ thể.
- Không công bố tỷ lệ khi mẫu số nhỏ hơn ngưỡng, kể cả khi numerator bằng 0.
- Không hiển thị tooltip hoặc drill-down chứa giá trị gốc của ô đã ẩn.

Ngưỡng 10 và khoảng 1–4 chỉ là **quy tắc minh họa**, không phải chuẩn áp dụng phổ quát. Owner phải chọn ngưỡng dựa trên mức nhạy cảm, kiến thức phụ trợ, người nhận, chính sách và các báo cáo có thể kết hợp.

Nếu chỉ ẩn cột Tablet nhưng vẫn công bố tổng hàng và các ô còn lại, người xem có thể tính ngược. Vì vậy, primary suppression thường phải đi cùng complementary suppression.

## 18. Complementary suppression: ngăn tính ngược

**Complementary suppression** ẩn thêm một hoặc nhiều ô không nhạy cảm trực tiếp để ngăn suy ra ô đã primary-suppress từ tổng hàng, tổng cột hoặc tổng chung.

Với fixture, một cách trình bày an toàn hơn là:

| Ngôn ngữ | Mobile | Desktop | Tablet | Tổng |
| --- | ---: | ---: | ---: | ---: |
| **VI** | 50 / 15 | Suppressed | Suppressed | **80 / 22** |
| **EN** | Suppressed | Suppressed | Suppressed | **40 / 8** |
| **Tổng** | Suppressed | **40 / 10** | Suppressed | **120 / 30** |

Các ô Tablet và EN-Mobile bị ẩn theo primary suppression; các ô Desktop, tổng Mobile và tổng Tablet được ẩn bổ sung để tránh giải ngược từ các tổng. Trong hệ thống thực, cần phân tích toàn bộ hệ phương trình của bảng và các bảng liên quan; không chỉ kiểm tra từng hàng riêng lẻ. Việc chọn ô bổ sung phải bảo đảm người xem không thể giải chính xác ô nhạy cảm bằng các tổng còn lại.

## 19. Differencing attack: suy ra thay đổi từ hai báo cáo

Giả sử báo cáo A cho biết một nhóm có **12 tài khoản**. Báo cáo B áp dụng thêm bộ lọc loại một tài khoản cụ thể và cho biết **11 tài khoản**. Người xem có thể suy ra tài khoản bị loại là thành viên của nhóm A.

Đây là **differencing attack**: lấy hiệu giữa hai thống kê chồng lấn để suy ra thông tin của một cá nhân hoặc nhóm nhỏ.

Các nguồn tạo điều kiện cho kiểu suy luận này:

- Dashboard cho phép thêm/bỏ một filter tùy ý.
- Báo cáo tuần này và tuần trước gần như giống hệt nhau.
- Người dùng có thể lọc theo từng account, thiết bị hoặc khu vực.
- Nhiều dashboard công bố các tổng có quan hệ đại số.
- Một ô bị ẩn ở báo cáo này nhưng lộ trong báo cáo khác.

Biện pháp gồm giới hạn truy vấn, kiểm tra chồng lấn, complementary suppression, query history, access control và cơ chế privacy budget nếu dùng DP.

## 20. Tổng phụ và bảng chéo có thể làm lộ ô ẩn

Một bảng chéo có thể có tổng theo hàng, tổng theo cột, tổng chung và các bộ lọc. Mỗi tổng tạo thêm phương trình. Khi số ẩn ít, hệ phương trình có thể đủ để giải ra giá trị.

Trước khi công bố:

1. Liệt kê tất cả ô bị ẩn và ô bổ sung.
2. Liệt kê tổng hàng, tổng cột, tổng chung và biểu đồ liên quan.
3. Kiểm tra có thể suy ra giá trị ẩn bằng phép cộng/trừ không.
4. Kiểm tra bảng khác trong cùng dashboard hoặc báo cáo trước đây.
5. Nếu vẫn giải được, ẩn thêm ô/tổng hoặc giảm mức chi tiết.

Đừng chỉ nhìn một bảng độc lập. Người nhận có thể tải nhiều báo cáo, kết hợp chúng và tính ngược.

## 21. Biểu đồ theo thời gian: ngày và giờ có thể nhận diện người

Biểu đồ theo ngày/giờ rất hữu ích cho vận hành, nhưng khi cohort nhỏ, một spike đơn lẻ có thể trùng với thời điểm một người dùng thực hiện hành động hiếm.

Ví dụ, một nhóm chỉ có 3 tài khoản đăng ký trong một ngày; 1 tài khoản tạo ticket. Biểu đồ theo giờ có thể cho thấy chính xác thời điểm tài khoản đó hoạt động nếu người xem biết lịch sự cố.

Biện pháp:

- Dùng tuần/tháng thay cho ngày/giờ khi nhóm nhỏ.
- Dùng cửa sổ trượt đủ rộng và cố định; tránh cửa sổ tùy chỉnh từng ngày.
- Không công bố cả tổng tích lũy lẫn chuỗi con có thể lấy hiệu.
- Làm tròn hoặc áp dụng suppression theo chính sách đã duyệt.
- Giữ nguyên snapshot và quy tắc cập nhật để các lần phát hành không vô tình tiết lộ phần tăng thêm.

## 22. Địa lý, thiết bị và top-N

Các chiều hiếm thường làm nhóm nhỏ xuất hiện:

- Phường/xã hoặc khu vực rất nhỏ.
- Model thiết bị cũ hoặc phiên bản ứng dụng hiếm.
- Ngôn ngữ/locale ít người chọn.
- Kênh acquisition hoặc campaign chỉ có vài người.
- Top-N danh mục với một mục chỉ có một tài khoản.

Nên dùng vùng địa lý lớn, loại thiết bị tổng quát và nhóm `Other` khi cần. Nhưng gộp `Other` cũng cần xem tổng của nó; nếu chỉ còn một danh mục bị loại, người xem có thể suy ra danh mục đó. Không công bố tọa độ, địa chỉ hoặc thuộc tính hiếm nếu câu hỏi kinh doanh không đòi hỏi.

## 23. Tooltip, legend, filter và export cũng là một phần của biểu đồ

Một chart đã suppression ở phần thân vẫn có thể lộ dữ liệu qua:

- Tooltip hiển thị giá trị gốc khi hover.
- Legend cho biết tên nhóm hiếm.
- Bảng dữ liệu phía dưới biểu đồ chứa count chính xác.
- URL hoặc query parameter giữ filter cá nhân hóa.
- Export CSV bỏ qua suppression.
- Drill-down mở ra bảng chi tiết hơn.
- Tooltip hiển thị numerator/denominator của tỷ lệ đã ẩn.

Kiểm tra toàn bộ tương tác, không chỉ ảnh chụp dashboard. Quy tắc suppression phải được áp dụng ở **lớp dữ liệu/semantic layer hoặc API**, không chỉ ẩn bằng CSS ở giao diện.

## 24. Tỷ lệ, mẫu số và số 0

Một tỷ lệ có thể tiết lộ nhiều hơn count:

- Nhóm có 2 tài khoản và tỷ lệ ticket 50% cho biết có đúng một tài khoản có ticket.
- Nhóm có 3 tài khoản và tỷ lệ 100% cho biết cả ba đều có ticket.
- Nhóm có 10 tài khoản và tỷ lệ 0% có thể tiết lộ không ai gặp một sự kiện nhạy cảm.

Vì vậy, không chỉ kiểm tra denominator. Cần đánh giá numerator, complement, count, rate và bối cảnh. Với dữ liệu nhạy cảm, số 0 cũng có thể tiết lộ sự vắng mặt của một sự kiện hoặc tình trạng.

## 25. Bảo vệ riêng tư không được che giấu vấn đề cần xử lý

Suppression giúp hạn chế tiết lộ nhưng cũng có thể làm một nhóm nhỏ biến mất khỏi dashboard. Nếu nhóm đó đang gặp lỗi sản phẩm nghiêm trọng, chỉ ẩn ô và kết thúc phân tích có thể khiến vấn đề không được xử lý.

Phân biệt hai đầu ra:

- **Báo cáo chia sẻ rộng:** đã tổng hợp/suppression, không cho phép suy ra cá nhân.
- **Điều tra nội bộ có kiểm soát:** người được ủy quyền xem dữ liệu chi tiết trong môi trường phù hợp để khắc phục sự cố.

Không hạ ngưỡng suppression công khai để làm lộ nhóm nhỏ. Thay vào đó, chuyển phát hiện cho owner có quyền điều tra; ghi rõ mục đích, người truy cập và thời hạn. Cách này giữ được khả năng khắc phục mà không biến dashboard chung thành kênh tiết lộ.

## 26. Làm tròn và thêm nhiễu: không tự tạo bảo đảm giả

Làm tròn số hoặc thêm nhiễu ngẫu nhiên có thể giảm độ chính xác của suy luận, nhưng **không tự động tạo ra differential privacy**. Nếu cùng một giá trị được làm tròn nhất quán ở nhiều báo cáo, người xem vẫn có thể kết hợp để thu hẹp khoảng giá trị.

Nếu dùng DP, cần cơ chế được thiết kế đúng, đơn vị bảo vệ, giới hạn đóng góp, ngân sách privacy, composition và kiểm thử triển khai. Nếu chỉ dùng rounding/noise thông thường, hãy mô tả đó là biện pháp giảm chi tiết, không tuyên bố có bảo đảm DP.

## 27. Quy trình phát hành bảng/biểu đồ an toàn

1. Chốt câu hỏi, người nhận và quyết định được hỗ trợ.
2. Chọn mức chi tiết thấp nhất vẫn trả lời được câu hỏi.
3. Tính kích thước từng ô và các count/rate nhạy cảm.
4. Áp dụng primary suppression.
5. Phân tích tổng hàng, tổng cột, tổng chung và các báo cáo chồng lấn.
6. Áp dụng complementary suppression hoặc giảm mức chi tiết.
7. Kiểm tra tooltip, filter, drill-down, export và API.
8. Đánh giá rủi ro tái nhận diện theo kiến thức phụ trợ của người nhận.
9. Xin phê duyệt owner khi dữ liệu/nhóm nhạy cảm hoặc rủi ro còn lại đáng kể.
10. Lưu phiên bản, snapshot, quy tắc suppression và quyết định phát hành.

Chỉ phát hành khi cả bảng, biểu đồ và các đường tương tác đều tuân thủ cùng một chính sách.

## 28. SQL: gắn cờ ô nhỏ trước khi xuất dashboard

Giả sử `analytics.onboarding_weekly_account` có **một dòng/account/snapshot**, với các trường `snapshot_id`, `signup_week`, `ui_language`, `device_category`, `region_bucket` và `has_support_ticket_7d`. Ví dụ PostgreSQL dưới đây tính ở grain tuần × ngôn ngữ × thiết bị:

~~~sql
WITH cell_counts AS (
    SELECT
        signup_week,
        COALESCE(ui_language, 'Unknown') AS ui_language,
        COALESCE(device_category, 'Unknown') AS device_category,
        COUNT(*) AS n_accounts,
        COUNT(*) FILTER (
            WHERE has_support_ticket_7d IS TRUE
        ) AS ticket_accounts,
        COUNT(*) FILTER (
            WHERE has_support_ticket_7d IS FALSE
        ) AS no_ticket_accounts,
        COUNT(*) FILTER (
            WHERE has_support_ticket_7d IS NULL
        ) AS unknown_outcome_accounts
    FROM analytics.onboarding_weekly_account
    WHERE snapshot_id = 'onboarding_20261210'
    GROUP BY
        signup_week,
        COALESCE(ui_language, 'Unknown'),
        COALESCE(device_category, 'Unknown')
),
primary_flags AS (
    SELECT *,
        (
            n_accounts < 10
            OR ticket_accounts BETWEEN 1 AND 4
            OR no_ticket_accounts BETWEEN 1 AND 4
            OR unknown_outcome_accounts > 0
        ) AS suppress_primary
    FROM cell_counts
)
SELECT
    signup_week,
    ui_language,
    device_category,
    CASE WHEN suppress_primary
         THEN NULL ELSE n_accounts END AS published_accounts,
    CASE WHEN suppress_primary
         THEN NULL ELSE ticket_accounts END AS published_ticket_accounts,
    CASE WHEN suppress_primary
         THEN NULL
         ELSE ticket_accounts::numeric / NULLIF(n_accounts, 0)
    END AS published_ticket_rate,
    CASE
         WHEN unknown_outcome_accounts > 0 THEN 'QUALITY_HOLD'
         WHEN suppress_primary THEN 'PRIMARY_SUPPRESSED'
         ELSE 'REVIEW_COMPLEMENTARY'
    END AS release_status
FROM primary_flags
ORDER BY signup_week, ui_language, device_category;
~~~

Ngưỡng 10 tài khoản và 1–4 ticket chỉ minh họa. Query này thực hiện **primary suppression**, chưa đủ điều kiện phát hành: phải kiểm tra complementary suppression trên tổng hàng/cột, các filter khác và dashboard liên quan. `unknown_outcome_accounts > 0` được giữ ở trạng thái cần xử lý; không tự biến NULL thành FALSE. Query giả định một hàng/account/snapshot; trước đó cần kiểm tra khóa bằng `GROUP BY account_id HAVING COUNT(*) > 1` trong snapshot và xử lý duplicate theo quy tắc đã duyệt. Nếu ngôn ngữ/thiết bị có NULL, giữ thành nhóm `Unknown` rồi áp dụng suppression như các nhóm khác. Không xuất các cột `n_accounts` hoặc `ticket_accounts` gốc từ CTE ra một endpoint khác có quyền rộng hơn.

## 29. Python: kiểm tra primary suppression và chuẩn bị review

Code dùng **pandas** trên bảng tổng hợp giả định, không nạp account ID:

~~~python
import pandas as pd

cells = pd.DataFrame([
    ("VI", "Mobile", 50, 15),
    ("VI", "Desktop", 25, 6),
    ("VI", "Tablet", 5, 1),
    ("EN", "Mobile", 20, 3),
    ("EN", "Desktop", 15, 4),
    ("EN", "Tablet", 5, 1),
], columns=[
    "ui_language", "device_category",
    "n_accounts", "ticket_accounts"
])

MIN_GROUP_SIZE = 10
SMALL_EVENT_MIN = 1
SMALL_EVENT_MAX = 4

cells["no_ticket_accounts"] = (
    cells["n_accounts"] - cells["ticket_accounts"]
)
cells["suppress_primary"] = (
    (cells["n_accounts"] < MIN_GROUP_SIZE)
    | cells["ticket_accounts"].between(
        SMALL_EVENT_MIN, SMALL_EVENT_MAX
    )
    | cells["no_ticket_accounts"].between(
        SMALL_EVENT_MIN, SMALL_EVENT_MAX
    )
)

cells["published_n"] = cells["n_accounts"].where(
    ~cells["suppress_primary"]
)
cells["published_tickets"] = cells["ticket_accounts"].where(
    ~cells["suppress_primary"]
)
cells["published_rate"] = (
    cells["ticket_accounts"] / cells["n_accounts"]
).where(~cells["suppress_primary"])

assert cells.loc[
    (cells["ui_language"] == "VI")
    & (cells["device_category"] == "Tablet"),
    "suppress_primary"
].item()
assert cells.loc[
    (cells["ui_language"] == "EN")
    & (cells["device_category"] == "Mobile"),
    "suppress_primary"
].item()
assert cells.loc[
    (cells["ui_language"] == "VI")
    & (cells["device_category"] == "Mobile"),
    "published_n"
].item() == 50

# Primary suppression is not release approval.
release_ready = False
print(cells[[
    "ui_language", "device_category",
    "published_n", "published_tickets",
    "published_rate", "suppress_primary"
]])
~~~

Code này chỉ tìm ô cần **primary suppression**. Nó cố ý đặt `release_ready = False`: trước khi chia sẻ cần kiểm tra các tổng và truy vấn chồng lấn, chọn complementary suppression, áp dụng quy tắc nhóm nhỏ cho toàn bộ dashboard rồi mới phê duyệt. Không được xuất bảng gốc chỉ vì cột đã được masking trong một DataFrame.

## 30. Kiểm tra đầu ra trước khi công bố

Primary suppression chỉ tạo ra một bản nháp đã đánh dấu ô nhỏ. Trước khi phát hành, cần:

1. So sánh bảng gốc trong vùng được phép với bảng sẽ công bố.
2. Xác minh mọi ô dưới ngưỡng đã bị ẩn ở cả bảng, chart, tooltip và export.
3. Kiểm tra complementary suppression với tổng hàng, cột và tổng chung.
4. Thử các bộ lọc có thể tạo tập con gần như giống nhau.
5. So sánh với các báo cáo đã phát hành trước đó để tìm differencing risk.
6. Kiểm tra giá trị 0, 1 và tỷ lệ có mẫu số nhỏ.
7. Xác nhận mức tổng hợp vẫn trả lời được câu hỏi kinh doanh.
8. Ghi snapshot, phiên bản quy tắc và người phê duyệt.

Nếu chưa chứng minh được bảng không thể suy ra ô nhạy cảm trong bối cảnh người nhận, giữ ở trạng thái **REVIEW / NOT FOR RELEASE**.

## 31. Bảo mật dữ liệu: mô hình đe dọa cơ bản

Hãy xác định tài sản cần bảo vệ, tác nhân có thể gây rủi ro, đường truy cập và hậu quả:

| Tài sản | Mối đe dọa | Kiểm soát ví dụ |
| --- | --- | --- |
| Bảng feature | Truy cập vượt quyền hoặc export trái phép | RBAC, row/column-level controls, audit log. |
| Mapping ID giả danh | Lộ khóa liên kết | Lưu riêng, quyền rất hạn chế, rotation theo quy trình. |
| Notebook và output | Chia sẻ nhầm hoặc commit dữ liệu | Secret scanning, review artifact, repository permissions. |
| Credential | Lộ trong code/log/prompt | Secret manager, short-lived credentials, rotation. |
| Dashboard | Drill-down hoặc export quá chi tiết | Aggregation, suppression, export controls. |
| Dashboard/query endpoint | Truy vấn chồng lấn hoặc export hàng loạt để suy luận ô ẩn | Rate limit, authentication, query review, monitoring, output restrictions. |
| Pipeline | Dependency hoặc code độc hại | Pin dependencies, code review, signed artifact khi phù hợp. |

Threat model cần xét cả lỗi vô ý, tài khoản bị chiếm, người nội bộ lạm quyền, vendor và lỗi cấu hình. Không chỉ tập trung vào hacker bên ngoài.

## 32. Quyền truy cập tối thiểu và phân tách nhiệm vụ

Áp dụng **least privilege**:

- Analyst chỉ đọc các bảng và trường cần cho nhiệm vụ.
- Mapping định danh được tách khỏi feature table.
- Người phê duyệt quyền truy cập không nhất thiết là người sử dụng dữ liệu hàng ngày.
- Quyền export được giới hạn riêng với quyền query.
- Production và development dùng role/credential khác nhau.
- Quyền tạm thời có ngày hết hạn.
- Quyền của nhân sự rời dự án được thu hồi kịp thời.
- Audit log được bảo vệ và có người theo dõi.

Không dùng tài khoản dùng chung để chạy notebook. Tài khoản cá nhân/role có định danh giúp truy lại ai đã truy cập và hành động nào được thực hiện.

## 33. Bảo vệ dữ liệu trong SQL, notebook và log

Một số thực hành:

1. Không `SELECT *` từ bảng chứa dữ liệu cá nhân nếu chỉ cần ba trường.
2. Không in DataFrame chứa email/phone vào notebook output.
3. Không ghi giá trị cá nhân vào exception hoặc application log.
4. Dùng parameterized query cho giá trị đầu vào; không nối chuỗi SQL từ input không tin cậy.
5. Giới hạn số dòng và quyền export.
6. Dùng bảng staging tổng hợp hoặc fixture giả lập khi review.
7. Xóa output/cached result theo retention.
8. Không đưa dữ liệu thô vào prompt AI công cộng hoặc công cụ chưa được phê duyệt.

Ví dụ an toàn hơn là query tổng hợp theo nhóm và snapshot, sau đó kiểm tra ngưỡng ô nhỏ trước khi chia sẻ. Không cần xuất `account_id` để trình bày số lượng hoặc tỷ lệ ở cấp nhóm.

## 34. Rủi ro AI trong phân tích có trách nhiệm

Khi dùng AI để viết SQL, Python, diễn giải hoặc tạo báo cáo:

- Không đưa PII, secrets hoặc dữ liệu nội bộ chưa được phép vào prompt.
- Không yêu cầu AI suy đoán thuộc tính nhạy cảm từ tên, ảnh, địa chỉ hoặc hành vi.
- Không xem code do AI tạo là đã được kiểm thử.
- Không để AI tự chọn nhóm audit hoặc ngưỡng fairness mà không có căn cứ.
- Không cho AI quyết định hành động bất lợi đối với cá nhân.
- Kiểm tra hallucination về schema, chính sách và nguồn dữ liệu.
- Giữ human review, log phiên bản và nguồn gốc kết quả.
- Đánh giá rủi ro khi gửi dữ liệu đến vendor hoặc dịch vụ bên ngoài.

AI có thể giúp phát hiện câu hỏi cần hỏi thêm, nhưng không thay thế Privacy/Security, legal review hoặc chủ sở hữu quyết định.

## 35. Risk register: ghi rủi ro thành việc có người chịu trách nhiệm

Không chỉ viết “có rủi ro quyền riêng tư”. Hãy mô tả tình huống, tác động, khả năng, kiểm soát và owner:

| ID | Rủi ro trong dashboard | Tác động tiềm tàng | Kiểm soát/owner |
| --- | --- | --- | --- |
| **R1** | Ô có dưới 10 tài khoản vẫn xuất hiện trong chart. | Người xem nhận diện nhóm nhỏ hoặc một tài khoản. | Primary suppression; Data analyst. |
| **R2** | Ẩn một ô nhưng lộ tổng hàng/cột. | Có thể tính ngược giá trị đã ẩn. | Complementary suppression; Analytics engineer. |
| **R3** | Hai bộ lọc gần giống nhau cho phép differencing. | Suy ra sự kiện của một người. | Query controls, review overlap; Dashboard owner. |
| **R4** | Tooltip/export bỏ qua suppression. | Giá trị gốc bị lộ dù chart đã che. | Enforce ở semantic layer/API; BI owner. |
| **R5** | Biểu đồ theo giờ/khu vực nhỏ. | Thời điểm hoặc nơi hoạt động có thể nhận diện người. | Tổng hợp tuần/vùng lớn; Product analytics. |
| **R6** | Báo cáo mới so với báo cáo cũ tiết lộ phần tăng thêm. | Suy ra thành viên mới hoặc một sự kiện. | Release comparison, snapshot review; Data owner. |
| **R7** | Người xem không được phân quyền tải bảng chi tiết. | Dữ liệu bị chia sẻ ngoài mục đích. | RBAC, export control, audit log; Security. |
| **R8** | Ngưỡng suppression quá cao làm mất tín hiệu cần điều tra. | Vấn đề sản phẩm ở nhóm nhỏ không được xử lý. | Kênh điều tra nội bộ có kiểm soát; Product owner. |

Risk register cần ghi thêm trạng thái, ngày review, bằng chứng kiểm soát, residual risk và người có thẩm quyền chấp nhận rủi ro còn lại.

## 36. Đánh giá mức độ rủi ro và ưu tiên xử lý

Một cách sàng lọc đơn giản là đánh giá **khả năng xảy ra** và **mức độ tác động** theo thang đã thống nhất, ví dụ 1–5. Có thể dùng tích hai điểm để ưu tiên, nhưng không xem nó là phép đo khoa học tuyệt đối:

\[
\mathrm{PriorityScore}=
\mathrm{Likelihood}\times\mathrm{Impact}.
\]

Ví dụ minh họa:

| Rủi ro | Likelihood | Impact | Điểm ưu tiên | Hướng xử lý |
| --- | ---: | ---: | ---: | --- |
| Dashboard lộ ô nhóm rất nhỏ | 3 | 4 | **12** | Primary/complementary suppression và giảm chi tiết. |
| Differencing qua hai bộ lọc | 3 | 5 | **15** | Giới hạn truy vấn, kiểm tra overlap và query history. |
| Tooltip/export lộ giá trị gốc | 2 | 5 | **10** | Enforce suppression ở API/semantic layer. |
| Nhóm nhỏ bị ẩn nên mất tín hiệu vận hành | 3 | 3 | **9** | Kênh điều tra nội bộ có kiểm soát, owner rõ. |

Sự cố nghiêm trọng về an toàn, bảo mật hoặc quyền riêng tư có thể cần **dừng ngay** dù điểm tích số không cao. Không dùng điểm số để trì hoãn nghĩa vụ báo cáo hoặc xử lý incident.

Phân biệt:

- **Inherent risk:** rủi ro trước kiểm soát.
- **Control effectiveness:** bằng chứng cho thấy biện pháp hoạt động.
- **Residual risk:** rủi ro còn lại sau kiểm soát.
- **Risk acceptance:** người có thẩm quyền chấp nhận residual risk trong phạm vi và thời hạn rõ.

## 37. Quy trình review trước khi phát hành dashboard

Một luồng review tối thiểu:

1. **Intake:** ghi câu hỏi, người nhận báo cáo và quyết định cần hỗ trợ.
2. **Data inventory:** liệt kê nguồn, trường, độ chi tiết, owner và retention.
3. **Necessity:** bỏ trường và chiều phân tích không cần thiết.
4. **Granularity review:** chọn tuần/tháng, vùng lớn và nhóm đủ rộng.
5. **Small-cell scan:** tính số lượng, numerator, complement và mẫu số của từng ô.
6. **Disclosure review:** primary suppression, complementary suppression và differencing tests.
7. **Interaction review:** kiểm tra tooltip, filter, drill-down, URL, export và API.
8. **Security review:** quyền truy cập, log, secret, môi trường và người nhận.
9. **Approval:** owner xác nhận usefulness, residual risk, snapshot, rule version và thời hạn.
10. **Monitoring/retirement:** theo dõi thay đổi, xử lý incident, hết hạn thì thu hồi quyền và xóa theo chính sách.

Review không phải một lần ký duyệt để rồi bỏ quên. Mỗi thay đổi về bộ lọc, chiều phân nhóm, mức thời gian/địa lý, ngưỡng suppression, tổng phụ hoặc nhóm người nhận cần được đánh giá lại.

## 38. Người review và người nhận báo cáo

Người phê duyệt dashboard cần có khả năng kiểm tra:

- Ô nào đã bị primary suppression và lý do.
- Complementary suppression đã được xem xét trên toàn bộ tổng hàng/cột chưa.
- Người nhận có thể kết hợp dashboard với báo cáo nào khác.
- Tooltip, export và filter có cùng quy tắc với bảng chính không.
- Mức tổng hợp có còn hữu ích cho quyết định đã nêu không.
- Có kênh điều tra nội bộ nếu một ô nhỏ chứa tín hiệu vận hành quan trọng không.

Người nhận báo cáo không nên cố khôi phục ô bị ẩn bằng phép trừ, so sánh filter hoặc kết hợp nguồn khác. Nếu cần điều tra một nhóm nhỏ, phải yêu cầu quy trình truy cập có kiểm soát và ghi nhận mục đích/owner; không tự tìm danh tính từ dashboard.

## 39. Giám sát sau triển khai

Theo dõi cả hiệu quả và rủi ro:

| Nhóm | Chỉ số/tín hiệu |
| --- | --- |
| **Data quality** | Freshness, completeness, duplicate, null và snapshot consistency. |
| **Cell sizes** | Số ô dưới ngưỡng, số event hiếm, denominator nhỏ theo từng chiều. |
| **Disclosure risk** | Ô có thể suy ra qua tổng, filter, báo cáo trước và export. |
| **Dashboard behavior** | Tooltip, drill-down, filter, URL, export và API có bypass suppression không. |
| **Access** | Người xem, quyền query/export, truy cập bất thường và audit log. |
| **Utility** | Tỷ lệ ô bị ẩn, câu hỏi kinh doanh còn trả lời được không, nhóm quan trọng bị mất tín hiệu. |
| **Lifecycle** | Retention, hết hạn, snapshot và phiên bản rule suppression. |

Đặt lịch review và trigger rõ. Ví dụ: khi một filter mới tạo ô dưới ngưỡng, không trả dữ liệu chi tiết; khi thêm tổng mới có thể làm suy ra ô ẩn, chạy lại complementary suppression; khi người nhận hoặc nguồn dữ liệu thay đổi, đánh giá lại kiến thức phụ trợ và quyền truy cập. Không chọn ngưỡng sau khi xem kết quả chỉ để dashboard có vẻ đầy đủ.

## 40. Giao tiếp kết quả và giới hạn sử dụng

Một báo cáo có trách nhiệm nên nói rõ:

- Mục đích, người nhận và mức chi tiết của báo cáo.
- Nguồn, snapshot, kỳ thời gian và các chiều phân nhóm.
- Quy tắc primary/complementary suppression và phiên bản đang dùng.
- Các ô bị ẩn, nhóm được gộp và giới hạn của biểu đồ.
- Các tương tác đã kiểm tra: tooltip, filter, drill-down và export.
- Rủi ro suy luận còn lại và residual risk.
- Kênh điều tra nội bộ có kiểm soát nếu cần xem nhóm nhỏ.
- Người phê duyệt, thời hạn và điều kiện xem xét lại.

Ví dụ diễn giải phù hợp:

> “Dashboard dùng cohort tuần và nhóm thiết bị/ngôn ngữ tổng quát. Các ô dưới ngưỡng công bố được ẩn; một số ô bổ sung và tổng phụ cũng được ẩn để tránh tính ngược. Tooltip, filter và export áp dụng cùng quy tắc. Bảng chia sẻ rộng không cho phép drill-down đến tài khoản. Nếu cần điều tra một tín hiệu thuộc nhóm nhỏ, hãy yêu cầu quy trình truy cập nội bộ có kiểm soát thay vì suy luận từ báo cáo.”

Tránh ghi “ô đã ẩn nên dữ liệu an toàn tuyệt đối”. Hãy nêu rõ những chiều đã tổng hợp, các rủi ro còn lại và giới hạn suy luận của báo cáo.

## 41. Checklist và sai lầm thường gặp

### 41.1. Checklist trước khi phát hành bảng hoặc biểu đồ

| Mảng | Câu hỏi kiểm tra |
| --- | --- |
| **Purpose** | Mục đích, người nhận và quyết định cần hỗ trợ có rõ? |
| **Granularity** | Tuần/tháng, vùng lớn và nhóm thiết bị có đủ dùng không? |
| **Cell size** | Có tính cả count, numerator, complement và denominator cho mọi ô? |
| **Primary suppression** | Ô nhỏ và giá trị nhạy cảm đã được ẩn nhất quán? |
| **Complementary suppression** | Tổng hàng/cột/tổng chung có cho phép tính ngược không? |
| **Differencing** | Filter chồng lấn hoặc báo cáo trước có thể tiết lộ phần chênh? |
| **Chart interactions** | Tooltip, legend, drill-down, URL và export có bypass suppression? |
| **Linkage** | Có thể kết hợp với nguồn khác hoặc kiến thức phụ trợ của người nhận? |
| **Utility** | Báo cáo sau suppression vẫn trả lời đúng câu hỏi? |
| **Security** | Least privilege, audit log, export control và retention? |
| **Approval** | Owner đã review rule, snapshot, residual risk và người nhận? |
| **Monitoring** | Có lịch kiểm tra khi filter, schema hoặc population thay đổi? |

### 41.2. Sai lầm thường gặp

1. Chỉ ẩn tên mà vẫn công bố timestamp, khu vực hoặc tổ hợp thiết bị hiếm.
2. Chọn ngưỡng k cố định cho mọi loại dữ liệu mà không đánh giá rủi ro.
3. Ẩn một ô nhưng để tổng hàng/cột cho phép tính ngược.
4. Chỉ suppression count mà vẫn công bố tỷ lệ có mẫu số nhỏ.
5. Cho rằng số 0 luôn an toàn.
6. Không kiểm tra các báo cáo đã phát hành và truy vấn chồng lấn.
7. Ẩn ở chart nhưng tooltip hoặc export vẫn trả số gốc.
8. Để filter tự do tạo tập con chỉ có một tài khoản.
9. Hiển thị top-N khiến danh mục hiếm bị nhận diện.
10. Dùng biểu đồ theo giờ/ngày khi tuần đã đủ trả lời câu hỏi.
11. Gộp nhóm vào Other nhưng để lộ một danh mục còn lại.
12. Dùng rounding như thể đã có bảo đảm differential privacy.
13. Coi bảng tổng hợp là an toàn mà không kiểm tra linkage.
14. Để endpoint API trả dữ liệu chi tiết hơn dashboard.
15. Chỉ kiểm tra từng bảng riêng lẻ, bỏ qua tổng và các dashboard liên quan.
16. Hạ ngưỡng suppression công khai để tìm tín hiệu trong nhóm nhỏ.
17. Ẩn nhóm nhỏ mà không có kênh điều tra nội bộ có kiểm soát.
18. Không ghi version của rule suppression và snapshot.
19. Không kiểm tra người nhận có kiến thức phụ trợ gì.
20. Cho rằng một lần review đủ cho mọi filter, chart và lần phát hành sau.

## 42. Bài tập vận dụng

**Bài 1–18** dùng fixture dashboard onboarding: 120 tài khoản trong một cohort; VI-Mobile **50 tài khoản/15 có ticket**, VI-Desktop **25/6**, VI-Tablet **5/1**, EN-Mobile **20/3**, EN-Desktop **15/4**, EN-Tablet **5/1**. Ngưỡng minh họa: nhóm dưới **10 tài khoản** hoặc số ticket/không-ticket trong khoảng **1–4** phải primary-suppress. Đây chưa phải ngưỡng phổ quát; cần complementary suppression trước khi phát hành. **Bài 19–20** là tình huống quản trị độc lập.

1. Nêu câu hỏi kinh doanh và vì sao dashboard không cần account ID.
2. Tính tổng số tài khoản và tổng số tài khoản có ticket trong fixture.
3. Tính tỷ lệ ticket cho VI-Mobile và EN-Mobile.
4. Theo ngưỡng primary suppression, những ô nào phải ẩn?
5. Vì sao chỉ ẩn hai ô Tablet là chưa đủ?
6. Giải thích complementary suppression bằng bảng chéo ngôn ngữ × thiết bị.
7. Báo cáo A có 12 tài khoản; báo cáo B thêm một filter và còn 11. Người xem có thể suy ra gì?
8. Nêu ba biện pháp giảm differencing attack từ dashboard có nhiều filter.
9. Vì sao biểu đồ theo giờ có thể rủi ro hơn biểu đồ theo tuần?
10. Nêu ba chiều nên tổng hợp hơn trong dashboard này và mức thay thế đề xuất.
11. Một nhóm có 3 tài khoản và 1 ticket. Tỷ lệ là bao nhiêu và vì sao không nên công bố?
12. Viết SQL PostgreSQL tổng hợp theo tuần/ngôn ngữ/thiết bị và gắn cờ ô nhỏ.
13. Viết logic Python đánh dấu primary suppression cho ô có 5 tài khoản.
14. Tooltip đã ẩn số trong chart nhưng export CSV vẫn chứa count gốc. Cần sửa ở đâu?
15. Vì sao `Other` cũng có thể làm lộ danh mục hiếm?
16. Phân biệt primary suppression, complementary suppression và differential privacy.
17. Nêu ít nhất năm kiểm soát bảo mật cho dashboard, API và export.
18. Viết risk register ngắn cho rủi ro tính ngược một ô đã ẩn.
19. **Tình huống độc lập:** Một dashboard đã phát hành lộ nhóm chỉ có hai tài khoản. Nêu các bước xử lý ngay và cách phòng ngừa tái diễn.
20. **Tình huống độc lập:** Quản lý yêu cầu bỏ suppression vì “cần xem mọi phân khúc”. Viết phản hồi nêu phương án thay thế vẫn hỗ trợ quyết định.

### Tự đối chiếu

1. Dashboard cần giúp Product/Support thấy xu hướng onboarding theo nhóm để cải thiện tài liệu. Account ID không cần cho quyết định ở cấp nhóm; chỉ cần số tổng hợp và mức chi tiết đã kiểm soát.
2. Tổng tài khoản: \(50+25+5+20+15+5=\boxed{120}\). Tổng ticket: \(15+6+1+3+4+1=\boxed{30}\).
3. VI-Mobile: \(15/50=\boxed{30\%}\). EN-Mobile: \(3/20=\boxed{15\%}\). Đây là tỷ lệ mô tả, nhưng khi công bố vẫn phải xét nhóm và count.
4. VI-Tablet (5 tài khoản), EN-Tablet (5), EN-Mobile (3 ticket), EN-Desktop (4 ticket) bị primary-suppress theo quy tắc minh họa. Nếu complement không-ticket cũng nằm 1–4 hoặc có missing outcome, ô cũng bị ẩn.
5. Vì tổng hàng/cột và các ô còn lại có thể cho phép tính ngược. Nếu công bố VI total80, VI-Mobile50 và VI-Desktop25, người xem suy ra VI-Tablet=5 dù ô Tablet đã ẩn.
6. Ẩn ô nhỏ trực tiếp là primary suppression. Ẩn thêm một ô khác hoặc tổng liên quan để hệ phương trình không giải được ô nhạy cảm là complementary suppression. Cần xét toàn bộ bảng chéo và báo cáo liên quan.
7. Người xem có thể suy ra một tài khoản thuộc nhóm A nhưng không thuộc nhóm B; nếu filter chỉ loại đúng một người, phần chênh lệch bằng 1 tiết lộ membership của cá nhân đó.
8. Giới hạn filter tùy ý; chặn truy vấn gần trùng/chồng lấn; suppression và query history; gộp thời gian/nhóm; kiểm soát quyền truy cập và export.
9. Một spike theo giờ/ngày có thể trùng với thời điểm một người thực hiện hành động hiếm; tuần/tháng gộp nhiều quan sát và giảm khả năng liên kết thời điểm cụ thể.
10. Thời gian: ngày/giờ → tuần/tháng; địa lý: phường → tỉnh/vùng lớn; thiết bị: model cụ thể → mobile/desktop/tablet. Chọn mức vẫn trả lời câu hỏi.
11. \(1/3=\boxed{33,33\%}\). Tỷ lệ này cho biết có đúng một tài khoản có ticket; nếu người xem biết hai tài khoản còn lại thì có thể nhận diện người gặp sự cố. Cần suppression hoặc tổng hợp.
12. Dùng CTE group by tuần/ngôn ngữ/thiết bị; đếm tổng, ticket, no-ticket và unknown; gắn cờ khi n<10 hoặc ticket/no-ticket 1–4. Query ở mục 28 minh họa. Chỉ là primary suppression; phải kiểm tra complementary suppression trước release.
13. Ví dụ: `suppress = (n_accounts < 10) | ticket_accounts.between(1, 4) | no_ticket_accounts.between(1, 4)`. Với n=5, điều kiện đầu đã TRUE; không xuất count/rate gốc.
14. Sửa ở semantic layer/API hoặc lớp dữ liệu trước khi chart nhận dữ liệu; export và tooltip phải dùng cùng dữ liệu đã suppression. Không chỉ ẩn số bằng CSS.
15. Nếu chỉ còn một danh mục bị gộp vào Other, người xem có thể suy ra Other chính là danh mục đó. Cần xem quy mô và số nhóm được gộp; có thể suppression hoặc gộp rộng hơn.
16. Primary suppression ẩn ô trực tiếp; complementary suppression ẩn thêm ô/tổng để ngăn tính ngược; differential privacy dùng cơ chế toán học và ngân sách privacy được thiết kế/kiểm chứng. Rounding đơn thuần không phải DP.
17. RBAC/least privilege; quyền export riêng; suppression ở API; audit log; rate limit; kiểm tra filter/query chồng lấn; không lưu PII trong URL/log; retention và review quyền.
18. Ví dụ: “Ô tablet chỉ có 5 tài khoản, có thể nhận diện thành viên; rủi ro tăng khi tổng hàng/cột được công bố. Primary suppression các ô tablet, complementary suppression một số ô/tổng liên quan, tắt drill-down/export chi tiết, kiểm tra differencing; owner là dashboard/data owner, review trước mỗi lần đổi filter hoặc snapshot.”
19. Gỡ/khóa dashboard hoặc export liên quan; thông báo owner và Privacy/Security theo quy trình; bảo toàn log; xác định người nhận, dữ liệu và thời gian phơi lộ; đánh giá khả năng suy luận; sửa suppression ở API/semantic layer; kiểm tra các bản sao/export; phát hành lại sau review và ghi incident/lessons learned.
20. Không bỏ suppression cho dashboard chia sẻ rộng. Đề xuất mức tổng hợp hơn, gộp tuần/vùng/thiết bị, cung cấp chỉ số tổng thể, hoặc mở một quy trình điều tra nội bộ có kiểm soát với người được ủy quyền, mục đích và thời hạn rõ ràng.

## Ghi nhớ

**Một bảng tổng hợp vẫn có thể tiết lộ thông tin nếu nhóm quá nhỏ hoặc biểu đồ quá chi tiết.** Hãy chọn độ chi tiết thấp nhất vẫn trả lời câu hỏi, kiểm tra count, numerator, complement và denominator, rồi áp dụng primary suppression. Tiếp đó kiểm tra tổng hàng/cột, filter chồng lấn và báo cáo trước để quyết định complementary suppression. Đừng quên tooltip, drill-down, URL, API và export; tất cả phải dùng cùng quy tắc. Trong fixture 120 tài khoản, các ô nhỏ hoặc có 1–4 ticket được ẩn theo ngưỡng minh họa; bảng chưa được phát hành cho tới khi kiểm tra khả năng tính ngược. Giữ một kênh điều tra nội bộ có kiểm soát để xử lý tín hiệu quan trọng ở nhóm nhỏ mà không làm lộ dữ liệu trong dashboard chung. Ghi lại snapshot, rule version, owner, người nhận và residual risk; đánh giá lại khi filter, nguồn hoặc mức chi tiết thay đổi.



