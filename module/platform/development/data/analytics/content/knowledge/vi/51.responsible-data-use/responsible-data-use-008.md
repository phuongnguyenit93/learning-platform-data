# Kiểm tra điều kiện sử dụng dữ liệu và phối hợp chuyên gia khi cần

> **Chương:** Trách nhiệm với dữ liệu  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao một câu hỏi phân tích cần được kiểm tra điều kiện sử dụng dữ liệu?

Một analyst dùng trợ lý phân tích để viết SQL, giải thích metric hoặc tạo Python cho báo cáo tuần. Nhóm có thể đọc được bảng booking, customer profile, payment status và support ticket. Nhưng **truy cập được dữ liệu không đồng nghĩa mọi cách sử dụng đều phù hợp hoặc được phép**.

Ví dụ, nhóm muốn dự báo booking có nguy cơ hủy để điều phối nhân sự hỗ trợ. Dữ liệu có thể chứa:

- Booking ID và customer ID.
- Thời gian tạo booking và thời điểm nhận/trả.
- Khu vực nhận tài sản.
- Giá trị giao dịch và trạng thái thanh toán.
- Nội dung chat/ticket hỗ trợ.
- Thông tin vị trí chi tiết.
- Các trường có thể tiết lộ hoặc suy luận đặc điểm nhạy cảm.

Mô hình có thể cải thiện một chỉ số dự báo khi dùng nhiều trường hơn, nhưng một số trường không cần thiết cho mục tiêu, không phù hợp với mục đích thu thập ban đầu hoặc tạo rủi ro cho khách hàng và đối tác.

Trước khi chạy query, analyst cần trả lời:

1. Câu hỏi kinh doanh cụ thể là gì?
2. Dữ liệu được thu thập từ đâu và cho mục đích nào?
3. Có căn cứ, quyền và điều kiện nào cho cách sử dụng dự kiến?
4. Những trường nào thật sự cần thiết?
5. Có thể dùng dữ liệu tổng hợp, giảm chi tiết hoặc dữ liệu giả lập không?
6. Ai cần được tham vấn trước khi xử lý?
7. Cần bảo vệ, lưu giữ và xóa dữ liệu thế nào?
8. Kết quả phân tích có thể ảnh hưởng ai và có cách kiểm tra tác động không?

Một quy trình phân tích có trách nhiệm bắt đầu từ **mục đích và điều kiện sử dụng**, sau đó mới quyết định dữ liệu, phương pháp và công cụ.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyền truy cập kỹ thuật với quyền sử dụng dữ liệu cho một mục đích cụ thể.
2. Viết mục đích phân tích đủ rõ để kiểm tra phạm vi.
3. Xác định nguồn dữ liệu, chủ sở hữu, điều kiện thu thập và hạn chế sử dụng.
4. Phân biệt consent với các căn cứ hoặc cơ chế cho phép xử lý khác.
5. Kiểm tra việc sử dụng thứ cấp có tương thích với mục đích ban đầu không.
6. Chọn trường dữ liệu tối thiểu cần thiết cho câu hỏi.
7. Phân loại dữ liệu công khai, nội bộ, bảo mật, cá nhân và nhạy cảm.
8. Phân biệt pseudonymization với anonymization.
9. Nhận diện rủi ro tái nhận dạng khi kết hợp nhiều nguồn.
10. Áp dụng kiểm soát truy cập, môi trường và chia sẻ dữ liệu.
11. Xác định thời hạn lưu giữ, xóa và quản lý bản sao.
12. Kiểm tra sai lệch và tác động tới nhóm khách hàng/đối tác.
13. Biết khi nào cần dừng và phối hợp Privacy, Legal, Security, Data Owner hoặc chuyên gia nghiệp vụ.
14. Lưu lại quyết định, giả định, ngoại lệ và bằng chứng phê duyệt.
15. Thực hành đánh giá một yêu cầu phân tích bằng Python, R và SQL.

## 3. Nguyên tắc cốt lõi khi sử dụng dữ liệu có trách nhiệm

Có thể tổ chức việc đánh giá quanh các nguyên tắc sau:

| Nguyên tắc | Câu hỏi thực hành |
| --- | --- |
| Có căn cứ và phù hợp | Có cơ sở, quyền và điều kiện thích hợp cho hoạt động này không? |
| Công bằng và minh bạch | Người liên quan có được thông tin phù hợp và có bị đối xử bất công không? |
| Giới hạn mục đích | Dữ liệu được dùng đúng mục đích đã xác định hoặc mục đích thứ cấp đã được đánh giá không? |
| Tối thiểu hóa | Có thể bỏ bớt trường hoặc giảm độ chi tiết không? |
| Chính xác | Dữ liệu có đủ đúng và cập nhật để tránh quyết định sai không? |
| Giới hạn lưu giữ | Có thời hạn và quy trình xóa phù hợp không? |
| Bảo mật | Ai được truy cập, bằng cách nào và có audit không? |
| Trách nhiệm giải trình | Có người chịu trách nhiệm và hồ sơ chứng minh quyết định không? |

Các nguyên tắc này là khung quản trị chung. Quy định cụ thể phụ thuộc pháp luật áp dụng, loại dữ liệu, ngành, hợp đồng, vai trò của tổ chức và địa điểm xử lý. Analyst không nên tự kết luận một hoạt động hợp pháp chỉ từ bảng checklist; trường hợp chưa rõ phải chuyển đúng chuyên gia.

## 4. Bắt đầu bằng câu hỏi kinh doanh và mục đích được xác định rõ

Mục đích quá rộng như “khám phá dữ liệu để tìm insight” khó đánh giá. Hãy viết rõ:

- **Quyết định cần hỗ trợ:** ai sẽ quyết định việc gì?
- **Population:** những khách hàng, booking, đối tác hoặc giao dịch nào?
- **Outcome:** cần đo hoặc dự báo điều gì?
- **Thời gian:** khoảng dữ liệu và thời hạn sử dụng.
- **Đầu ra:** thống kê tổng hợp, danh sách tác vụ, score hay mô hình?
- **Người nhận:** ai được xem và sử dụng kết quả?
- **Tác động:** kết quả chỉ hỗ trợ vận hành hay ảnh hưởng quyền lợi cá nhân?

Ví dụ mục đích đủ cụ thể:

> Ước lượng tỷ lệ booking có thể hủy trong 24 giờ tới theo ngày và khu vực để lập kế hoạch nhân sự hỗ trợ. Dùng dữ liệu booking và lịch sử trạng thái trong snapshot đã duyệt; báo cáo ở mức nhóm khu vực/ngày; không tạo danh sách xếp hạng cá nhân hoặc tự động hủy booking.

Câu này nêu rõ quyết định, outcome, thời hạn, nguồn dữ liệu dự kiến, mức tổng hợp và giới hạn sử dụng. Nó vẫn cần được đối chiếu với điều kiện thu thập và phê duyệt thực tế.

## 5. Phân biệt quyền truy cập kỹ thuật với quyền sử dụng

Một analyst có thể đọc được bảng qua warehouse role, nhưng quyền đó thường chỉ là một lớp kiểm soát. Trước khi dùng dữ liệu, cần kiểm tra các lớp sau:

| Lớp | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Identity/access | Warehouse role, service account | Tài khoản có được phép đọc nguồn này không? |
| Data ownership | Data owner/steward | Ai chịu trách nhiệm về định nghĩa và cấp quyền? |
| Purpose/authority | Notice, consent, contract, policy hoặc căn cứ phù hợp | Có thể dùng cho mục đích phân tích cụ thể này không? |
| Contractual restriction | Hợp đồng đối tác, điều khoản nhà cung cấp | Có hạn chế phân tích, chia sẻ hoặc chuyển giao không? |
| Security control | Region, encryption, network, export policy | Có được xử lý ở môi trường và địa điểm này không? |
| Downstream use | Dashboard, model, operational action | Ai được dùng kết quả và quyết định nào có thể phát sinh? |

Không dùng việc query chạy thành công làm bằng chứng cho toàn bộ các lớp. Nếu không rõ điều kiện, dừng việc trích xuất hoặc sử dụng thêm trường đó và hỏi Data Owner/Privacy/Legal theo quy trình của tổ chức.

## 6. Nguồn dữ liệu và lịch sử thu thập

Với mỗi nguồn, ghi lại tối thiểu:

- Tên hệ thống/bảng hoặc tài liệu nguồn.
- Đơn vị thu thập và owner.
- Dữ liệu được tạo bởi người dùng, đối tác, thiết bị hay hệ thống.
- Thời điểm, cách thức và thông báo/điều khoản liên quan khi thu thập.
- Mục đích đã thông báo hoặc mục đích hợp đồng.
- Phạm vi người dùng, khu vực và thời gian.
- Các hạn chế về phân tích, chia sẻ, chuyển giao và lưu giữ.
- Chất lượng, độ trễ và giới hạn của dữ liệu.

Ví dụ, vị trí GPS có thể được thu thập để thực hiện một dịch vụ theo thời điểm. Điều đó không tự động có nghĩa nhóm có thể dùng toàn bộ lịch sử vị trí chi tiết để phân khúc marketing hoặc chấm điểm rủi ro dài hạn. Cần đánh giá mục đích, kỳ vọng hợp lý, căn cứ, mức cần thiết và điều kiện áp dụng.

Nếu nguồn đến từ đối tác hoặc nhà cung cấp, phải kiểm tra quyền của bên cung cấp và điều khoản chia sẻ. Một file đã được gửi cho công ty không tự động trở thành dữ liệu được dùng tùy ý.

## 7. Consent không phải câu trả lời duy nhất cho mọi trường hợp

Consent (sự đồng ý) là một cơ chế quan trọng trong một số hoạt động xử lý, nhưng không nên giả định mọi phân tích đều phải dựa vào consent hoặc chỉ cần có một checkbox là đủ.

Tùy bối cảnh và luật áp dụng, tổ chức có thể cần đánh giá các căn cứ hoặc cơ chế khác, chẳng hạn nghĩa vụ pháp lý, thực hiện hợp đồng, lợi ích hợp pháp hoặc nhiệm vụ được giao. Danh mục và điều kiện cụ thể phải do chuyên gia pháp lý/Privacy xác nhận theo thẩm quyền và thời điểm.

Khi consent là căn cứ được sử dụng, cần kiểm tra:
- Nội dung có cụ thể, dễ hiểu và đủ thông tin không?
- Người dùng có thực sự có lựa chọn phù hợp không?
- Consent có gắn với mục đích và loại xử lý cụ thể không?
- Có lưu bằng chứng, thời điểm, phiên bản thông báo và trạng thái không?
- Có cách ghi nhận việc rút lại hoặc thay đổi lựa chọn không?
- Hệ thống downstream có tôn trọng trạng thái đó không?

**Consent không tự giải quyết** giới hạn mục đích, tối thiểu hóa, bảo mật, thời hạn lưu giữ, độ chính xác hoặc quyền của người liên quan. Ngược lại, không thấy trường consent trong một bảng cũng không đủ để analyst tự kết luận hoạt động bị cấm; hãy kiểm tra hồ sơ và hỏi đúng owner.

## 8. Đánh giá mục đích thứ cấp và tính tương thích

Dữ liệu được thu thập cho một mục đích có thể được đề xuất dùng cho mục đích khác. Đây là điểm cần đánh giá trước khi tái sử dụng.

Ví dụ:
- Dữ liệu booking được thu để cung cấp dịch vụ, nay muốn dùng để dự báo tải của đội hỗ trợ.
- Dữ liệu hỗ trợ khách hàng được thu để giải quyết ticket, nay muốn dùng nội dung chat để phân khúc hành vi.
- Dữ liệu vị trí được thu để điều phối giao nhận, nay muốn dùng để đánh giá mức độ tin cậy của khách hàng.

Không phải mọi mục đích thứ cấp đều tương đương. Cần xem xét:
1. Mối liên hệ giữa mục đích mới và mục đích ban đầu.
2. Bối cảnh và kỳ vọng hợp lý của người liên quan.
3. Loại dữ liệu và mức độ nhạy cảm.
4. Hậu quả có thể xảy ra nếu dùng theo cách mới.
5. Biện pháp bảo vệ như tổng hợp, giảm chi tiết, giới hạn truy cập.
6. Căn cứ, thông báo, consent hoặc đánh giá chuyên gia cần thiết theo quy định áp dụng.

Nếu mục đích mới tạo tác động đáng kể khác với bối cảnh ban đầu, không tự coi đó là “chỉ làm analytics”. Chuyển Privacy/Legal và Data Owner để đánh giá trước.

## 9. Tối thiểu hóa dữ liệu: bắt đầu từ câu hỏi, không bắt đầu từ bảng lớn nhất

Một quy trình dễ mắc lỗi là lấy toàn bộ bảng customer profile rồi chọn trường sau. Cách có trách nhiệm là viết danh sách trường cần thiết trước, sau đó truy vấn đúng phần được duyệt.

Với câu hỏi dự báo tải hỗ trợ theo khu vực/ngày, có thể chỉ cần:
- Booking ID dạng token để loại trùng nếu cần.
- Thời gian tạo booking hoặc ngày đã chuẩn hóa.
- Khu vực nhận tài sản ở mức nhóm phù hợp.
- Booking status và mốc thời gian trạng thái.
- Booking type nếu có liên quan trực tiếp.
- Các biến vận hành đã được phê duyệt.

Có thể không cần:
- Họ tên, email, số điện thoại.
- Địa chỉ chính xác hoặc tọa độ GPS.
- Nội dung chat nguyên văn.
- Payment card/token hoặc thông tin tài khoản.
- Ngày sinh, giới tính, sức khỏe hoặc đặc điểm nhạy cảm.
- Các thuộc tính suy luận không liên quan đến quyết định.

Hãy tự hỏi: **Nếu bỏ trường này, câu hỏi có còn trả lời được ở mức đủ hữu ích không?** Nếu có, ưu tiên bỏ hoặc giảm chi tiết.


## 10. Phân loại dữ liệu trước khi chọn phương pháp

Phân loại giúp quyết định trường nào được dùng, ở môi trường nào và ai được xem. Một hệ thống có thể dùng nhãn khác nhau; hãy theo data classification policy của tổ chức.

| Nhóm minh họa | Ví dụ | Cách xử lý thường cần cân nhắc |
| --- | --- | --- |
| Công khai | Thông tin đã được công bố chính thức | Kiểm nguồn, điều khoản và tính cập nhật |
| Nội bộ | Quy trình, metric nội bộ không nhạy cảm | Chỉ dùng trong phạm vi nhân sự được cấp quyền |
| Bảo mật kinh doanh | Giá hợp đồng, doanh thu, kế hoạch chưa công bố | Giới hạn theo vai trò và mục đích |
| Dữ liệu cá nhân | ID, email, số điện thoại, vị trí có thể gắn cá nhân | Kiểm tra căn cứ, mục đích, tối thiểu hóa và quyền |
| Dữ liệu nhạy cảm | Nhóm thông tin được pháp luật/chính sách xếp nhạy cảm | Kiểm soát tăng cường và chuyên gia phù hợp |
| Secret/credential | API key, password, private key | Không đưa vào tập phân tích hoặc prompt; dùng secret manager |

Một trường không có tên “PII” vẫn có thể nhận dạng cá nhân khi kết hợp với trường khác. Ví dụ khu vực nhỏ, thời gian chính xác và loại tài sản hiếm có thể đủ để suy ra một booking cụ thể.

## 11. Dữ liệu cá nhân và dữ liệu nhạy cảm cần mức thận trọng cao hơn

Dữ liệu cá nhân có thể trực tiếp hoặc gián tiếp xác định một người. Dữ liệu nhạy cảm thường có khả năng gây tác động lớn hơn nếu bị lộ, sử dụng sai hoặc suy luận không phù hợp.

Trong bối cảnh phân tích, rủi ro không chỉ nằm ở cột nguồn:
- Một feature có thể là proxy cho thuộc tính nhạy cảm.
- Một nhóm nhỏ có thể làm lộ cá nhân trong bảng tổng hợp.
- Free-text có thể chứa thông tin sức khỏe, tài chính hoặc hoàn cảnh riêng tư.
- Model có thể suy luận đặc điểm mà người dùng chưa từng cung cấp trực tiếp.
- Score rủi ro có thể dẫn đến đối xử khác nhau dù không có cột nhạy cảm.

Không nên mặc định bỏ một cột nhạy cảm là đã loại bỏ bias hoặc rủi ro. Hãy kiểm tra proxy, mục đích, tác động và khả năng suy luận.

## 12. Pseudonymization không đồng nghĩa anonymization

| Kỹ thuật | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Masking | Che một phần giá trị | Có thể khôi phục từ phần còn lại hoặc dữ liệu khác |
| Tokenization | Thay ID bằng token | Có thể liên kết lại qua bảng ánh xạ |
| Pseudonymization | Thay định danh trực tiếp bằng mã giả | Vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết lại |
| Aggregation | Tổng hợp nhiều record | Nhóm nhỏ hoặc tổ hợp chiều có thể lộ cá nhân |
| Anonymization | Biến đổi để không còn khả năng nhận dạng hợp lý theo chuẩn áp dụng | Phải đánh giá khả năng tái nhận dạng trong bối cảnh thực tế |

Ví dụ, thay customer_id bằng hash không tự làm dữ liệu anonymous:
- ID gốc có thể bị dò nếu không gian giá trị nhỏ.
- Một bảng mapping khác có thể nối ngược.
- Thời gian và khu vực chi tiết có thể tái nhận dạng.
- Một người có thể được nhận diện bằng tổ hợp đặc điểm hiếm.

Không dùng hash đơn giản như biện pháp bảo vệ duy nhất cho định danh. Nếu cần tokenization, dùng cơ chế được tổ chức phê duyệt, quản lý khóa/bảng ánh xạ tách biệt và giới hạn người có quyền liên kết lại.

## 13. Rủi ro tái nhận dạng khi kết hợp nhiều nguồn

Một bảng tổng hợp có thể không chứa tên hoặc email nhưng vẫn tiết lộ người nếu kết hợp với dữ liệu công khai hoặc bảng khác.

Ví dụ giả định:
- Bảng A: booking theo khu vực nhỏ và giờ nhận chính xác.
- Bảng B: lịch hoạt động của một đối tác chỉ có một tài sản trong khu vực.
- Bảng C: bài đăng công khai cho biết khách thuê tài sản vào thời điểm đó.

Kết hợp A, B, C có thể xác định booking/khách cụ thể.

Trước khi chia sẻ hoặc xuất dữ liệu, xem xét:
1. Quasi-identifiers: khu vực, tuổi, thời gian, loại tài sản, nhóm nghề nghiệp.
2. Tính hiếm của tổ hợp giá trị.
3. Các nguồn phụ mà người nhận có thể truy cập.
4. Mức độ chi tiết theo thời gian/địa lý.
5. Khả năng truy vấn nhiều lần để suy ra giá trị bị ẩn.
6. Quyền và mục đích của người nhận.

Không có một ngưỡng k-anonymity duy nhất bảo đảm an toàn trong mọi tình huống. Ngưỡng nhóm nhỏ, suppression và noise phải được lựa chọn theo threat model, loại dữ liệu, người nhận và policy; cần chuyên gia Privacy/Security đánh giá khi rủi ro đáng kể.

## 14. Bảo vệ dữ liệu trong notebook, query và môi trường làm việc

Notebook thường giữ nhiều thứ hơn analyst nghĩ: cell output, variable state, cached data, temporary file, chart tooltip và checkpoint.

Thực hành nên áp dụng:
- Dùng workspace được tổ chức phê duyệt, có quyền theo vai trò.
- Truy vấn trong môi trường phù hợp với classification.
- Không tải raw personal data về máy cá nhân nếu không được phép.
- Không đính kèm dữ liệu thật vào ticket/chat hoặc công cụ AI chưa được duyệt.
- Không để secret trong notebook, environment dump hoặc Git.
- Xóa output nhạy cảm trước khi chia sẻ notebook.
- Giới hạn export, download, clipboard và external sharing theo policy.
- Dùng synthetic/sample data đã được phê duyệt cho demo.
- Kiểm tra file tạm, logs, cache và backup.
- Ghi nguồn, snapshot và owner vào notebook/report.

Việc notebook nằm trong private repository không tự chứng minh mọi collaborator có quyền xem dữ liệu bên trong. Quyền của artifact phải phù hợp với mức nhạy cảm của nội dung.

## 15. Truy cập theo nguyên tắc least privilege

Chỉ cấp quyền cần thiết cho vai trò và thời hạn công việc:

| Vai trò | Quyền ví dụ |
| --- | --- |
| Analyst | Đọc view đã giảm định danh, query giới hạn |
| Senior analyst/reviewer | Đọc artifact, test result và dữ liệu cần cho review |
| Data steward | Quản lý định nghĩa, quality và access request |
| Data owner | Phê duyệt mục đích và phạm vi nguồn theo thẩm quyền |
| Privacy/Legal | Tư vấn điều kiện xử lý, quyền và nghĩa vụ |
| Security | Kiểm soát môi trường, access, encryption và incident |
| Engineer/operator | Chạy pipeline theo service identity được giới hạn |

Không dùng shared account để bỏ qua audit. Quyền tạm thời nên có owner, lý do, thời hạn hết hiệu lực và log cấp/thu hồi.

Nếu phân tích chỉ cần số liệu tổng hợp, cấp quyền vào view tổng hợp thay vì raw table. Nếu chỉ cần một schema, không cấp quyền toàn warehouse.

## 16. Chia sẻ dữ liệu và sử dụng nhà cung cấp

Trước khi gửi dữ liệu cho đối tác, consultant, cloud service hoặc AI provider, cần kiểm tra:
- Bên nhận có vai trò gì và có được phép nhận dữ liệu không?
- Hợp đồng/data processing terms có bao phủ mục đích này không?
- Loại dữ liệu nào được phép chuyển?
- Có yêu cầu region, residency, encryption hoặc subprocessor không?
- Ai được truy cập phía bên nhận?
- Có dùng dữ liệu để huấn luyện/cải thiện dịch vụ không, và điều khoản nào áp dụng?
- Thời hạn lưu, xóa, backup và xác nhận xóa ra sao?
- Có quy trình thông báo, xử lý và phối hợp khi xảy ra incident không?
- Có hạn chế onward transfer hoặc tái sử dụng không?

Không tải dữ liệu thật lên chatbot hoặc notebook cloud chỉ vì thao tác tiện. Chỉ dùng dịch vụ và cấu hình đã được tổ chức đánh giá, phê duyệt cho loại dữ liệu và mục đích tương ứng.

## 17. Thời hạn lưu giữ và xóa dữ liệu

Mỗi hoạt động cần xác định:
- Mục đích và thời hạn cần thiết.
- Thời điểm bắt đầu tính thời hạn.
- Nguồn authoritative về retention.
- Artifact nào chứa dữ liệu gốc, bản trích xuất hoặc bản dẫn xuất.
- Cách xóa ở warehouse, object storage, notebook, logs, cache và backup.
- Ngoại lệ như legal hold hoặc điều tra incident.
- Người xác nhận việc xóa/ẩn danh hóa.

Không giữ raw extract vô thời hạn chỉ vì có thể cần lại. Ngược lại, cũng không xóa audit evidence bắt buộc hoặc dữ liệu đang bị legal hold. Khi không rõ retention schedule, hỏi Data Owner/Privacy/Legal trước khi xóa hoặc kéo dài thời hạn.

## 18. Chất lượng và độ chính xác cũng là trách nhiệm sử dụng dữ liệu

Dữ liệu sai, lỗi thời hoặc thiếu đại diện có thể gây hại dù được truy cập đúng quyền.

Trước khi phân tích:
- Kiểm tra định nghĩa, grain, khóa và duplicate.
- Xác minh missingness và cách xử lý.
- Kiểm tra thời gian sự kiện, timezone và late arrival.
- So sánh với nguồn authoritative.
- Ghi known limitations và dữ liệu chưa mature.
- Không biến giá trị thiếu thành “không có sự kiện” nếu hai trạng thái khác nhau.
- Không dùng nhãn sai hoặc proxy yếu làm ground truth.
- Đánh giá tác động khi một nhóm có coverage thấp hơn nhóm khác.

Kết quả cần mô tả mức độ chắc chắn và giới hạn. Một biểu đồ chính xác về mặt tính toán vẫn có thể dẫn tới quyết định sai nếu nguồn hoặc định nghĩa không phù hợp.

## 19. Fairness: kiểm tra tác động lên các nhóm liên quan

Một mô hình dự báo hoặc phân khúc có thể hoạt động tốt trung bình nhưng sai lệch với một nhóm nhỏ.

Ví dụ:
- Khu vực có ít lịch sử bị dự báo thiếu chính xác.
- Khách mới bị đánh dấu rủi ro cao vì thiếu dữ liệu.
- Đối tác nhỏ có tỷ lệ hủy quan sát cao do một vài trường hợp.
- Ngôn ngữ hoặc cách viết trong ticket làm model phân loại khác nhau.
- Feature về khu vực trở thành proxy cho thu nhập hoặc đặc điểm nhạy cảm.

Các câu hỏi nên đặt:
1. Nhóm nào có mặt trong dữ liệu và nhóm nào thiếu?
2. Chất lượng dữ liệu, missingness và error rate có khác theo nhóm không?
3. False positive/false negative ảnh hưởng nhóm nào nhiều hơn?
4. Metric trung bình có che nhóm chịu thiệt hại không?
5. Có feature/proxy nào không cần thiết không?
6. Có thể kiểm tra bằng dữ liệu tổng hợp hoặc đánh giá chuyên gia không?
7. Có quy trình khiếu nại, sửa dữ liệu và human review không?

Không phải lúc nào cũng được phép thu thập thêm thuộc tính nhạy cảm chỉ để đo fairness. Việc đánh giá fairness cũng cần căn cứ, mục đích, bảo vệ và chuyên gia phù hợp.

## 20. Phân biệt hỗ trợ quyết định với quyết định tự động

Một score hoặc phân khúc có thể ảnh hưởng trực tiếp tới khách hàng/đối tác, dù báo cáo ban đầu chỉ được mô tả là “insight”.

Hãy xác định đầu ra sẽ được dùng thế nào:

| Mức sử dụng | Ví dụ | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| Tổng hợp mô tả | Tỷ lệ hủy theo tuần/khu vực | Kiểm dữ liệu và disclosure |
| Hỗ trợ vận hành | Dự báo tải để phân bổ nhân sự | Theo dõi sai số và người chịu trách nhiệm |
| Ưu tiên xem xét | Danh sách booking cần kiểm tra thủ công | Giải thích, review và cơ chế sửa |
| Quyết định ảnh hưởng quyền lợi | Từ chối dịch vụ, thay đổi giá hoặc hạn chế tài khoản | Đánh giá chuyên gia, quy trình công bằng và phê duyệt nghiêm ngặt |
| Tự động thực thi | Hệ thống tự hủy/khóa/điều chỉnh giao dịch | Không triển khai chỉ dựa vào một score; cần kiểm soát chuyên biệt |

Nếu mục đích hoặc tác động thay đổi, đó là thay đổi phạm vi sử dụng dữ liệu và mô hình; cần đánh giá lại trước khi mở rộng.


## 21. Đánh giá rủi ro trước khi xử lý

Một data use assessment nên ghi cả khả năng xảy ra và mức độ tác động. Không cần biến mọi câu hỏi nhỏ thành một dự án đánh giá dài, nhưng phải nhận diện trường hợp có dữ liệu nhạy cảm, quy mô lớn, kết hợp nhiều nguồn, profiling hoặc tác động đáng kể.

Khung đánh giá ban đầu:

| Chiều | Câu hỏi |
| --- | --- |
| Purpose | Mục đích có rõ, cụ thể và được phê duyệt không? |
| Data | Có dữ liệu cá nhân/nhạy cảm, free-text hoặc vị trí chi tiết không? |
| Necessity | Có thể trả lời bằng dữ liệu ít chi tiết hơn không? |
| Scale | Có bao nhiêu người, record, khu vực và thời gian? |
| Linkability | Có thể nối với nguồn khác để tái nhận dạng không? |
| Recipients | Ai truy cập, nhận output hoặc có thể tái sử dụng? |
| Impact | Sai số hoặc phân loại sai gây hậu quả gì? |
| Retention | Dữ liệu giữ bao lâu, xóa ở đâu? |
| Security | Có export, external processing, cross-region hoặc tool access không? |
| Controls | Có masking, aggregation, access control, review và audit không? |

Một risk register nên có risk ID, mô tả, affected group, likelihood, impact, existing controls, residual risk, owner, due date và quyết định xử lý.

## 22. Khi nào cần Privacy Impact Assessment hoặc đánh giá chuyên sâu?

Một số tín hiệu cần đánh giá chuyên sâu theo policy và luật áp dụng:

- Xử lý quy mô lớn dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Kết hợp nhiều nguồn để tạo hồ sơ hoặc suy luận đặc điểm cá nhân.
- Theo dõi hành vi/vị trí trong thời gian dài.
- Profiling, scoring hoặc phân loại có thể ảnh hưởng quyền lợi.
- Dùng dữ liệu cho mục đích mới khác đáng kể với mục đích ban đầu.
- Chia sẻ cho nhà cung cấp, đối tác hoặc chuyển dữ liệu qua biên giới.
- Dùng công nghệ mới hoặc AI có mức tự động hóa cao.
- Không thể giải thích rõ căn cứ, thời hạn, quyền hoặc biện pháp bảo vệ.

Tên gọi và nghĩa vụ chính thức của đánh giá tác động phụ thuộc pháp luật, quy mô, loại dữ liệu và vai trò của tổ chức. Analyst không tự quyết định rằng “không cần DPIA” chỉ vì dự án nhỏ hoặc dữ liệu đã được pseudonymize. Hãy hỏi Privacy/Legal khi có trigger hoặc khi policy yêu cầu.

## 23. Khi nào phải dừng và phối hợp chuyên gia?

Dừng việc trích xuất, mở rộng quyền hoặc chạy phân tích trên trường dữ liệu đang nghi vấn khi gặp một trong các trường hợp:

| Tín hiệu | Chuyên gia/owner cần phối hợp |
| --- | --- |
| Không rõ mục đích ban đầu, căn cứ hoặc consent | Privacy / Legal / Data Owner |
| Nguồn từ đối tác, hợp đồng có giới hạn | Legal / Vendor owner / Data Owner |
| Dữ liệu nhạy cảm hoặc profiling | Privacy / Legal / chuyên gia nghiệp vụ |
| Muốn chia sẻ cho AI provider hoặc dịch vụ ngoài | Security / Privacy / Legal / Procurement |
| Chuyển dữ liệu giữa quốc gia/vùng | Privacy / Legal / Security |
| Phát hiện quyền truy cập quá rộng hoặc credential lộ | Security / Data Platform owner |
| Có nguy cơ tái nhận dạng | Privacy / Security |
| Mô hình có thể ảnh hưởng quyền lợi hoặc đối xử với cá nhân | Business owner / Risk / Legal / Privacy |
| Có sự cố lộ, dùng sai hoặc truy cập trái phép | Incident response / Security / Privacy |
| Không rõ thời hạn lưu/xóa hoặc legal hold | Legal / Records owner / Data Owner |

Khi escalation:
1. Mô tả mục đích, nguồn và trường dữ liệu cụ thể.
2. Nêu cách sử dụng, người nhận và output dự kiến.
3. Ghi phần nào đã được xử lý và phần nào đang tạm dừng.
4. Đưa ra lựa chọn giảm rủi ro như aggregation, masking hoặc bỏ trường.
5. Ghi người nhận, quyết định, điều kiện và thời điểm xem xét lại.

Không gửi toàn bộ dữ liệu thật vào email/ticket để hỏi quyền. Chia sẻ metadata và ví dụ synthetic đủ để chuyên gia hiểu vấn đề.

## 24. Phối hợp chuyên gia không có nghĩa chuyển trách nhiệm phân tích

Các vai trò có trách nhiệm khác nhau:

- **Analyst:** mô tả mục đích, dữ liệu, phương pháp, biến sử dụng, output và rủi ro; thực hiện đúng phạm vi đã duyệt.
- **Data Owner/Steward:** xác nhận nguồn, định nghĩa, chất lượng và quyền quản trị dữ liệu theo thẩm quyền.
- **Privacy:** đánh giá tác động quyền riêng tư, minimization, transparency và yêu cầu liên quan.
- **Legal:** đánh giá luật, hợp đồng, căn cứ, thông báo và nghĩa vụ.
- **Security:** kiểm soát kỹ thuật, access, encryption, secrets và incident.
- **Business Owner:** chịu trách nhiệm về mục đích, người dùng output và quyết định nghiệp vụ.
- **Model/Risk specialist:** đánh giá fairness, model risk, validation và monitoring khi phù hợp.

Chuyên gia tư vấn hoặc phê duyệt trong phạm vi trách nhiệm của họ; analyst vẫn phải bảo đảm query, metric, code và diễn giải chính xác. Không dùng câu “Legal đã xem” để thay thế data quality hoặc statistical review.

## 25. Quy trình kiểm tra trước khi dùng dữ liệu

Có thể áp dụng một workflow theo cổng:

1. **Define:** viết mục đích, quyết định, population, output và người nhận.
2. **Discover:** liệt kê nguồn, owner, lịch sử thu thập, schema và hợp đồng.
3. **Authorize:** kiểm tra căn cứ, notice/consent nếu liên quan, quyền và policy.
4. **Minimize:** xác định field allowlist, grain, thời gian và mức tổng hợp tối thiểu.
5. **Assess:** phân loại dữ liệu, rủi ro tái nhận dạng, fairness và downstream impact.
6. **Escalate:** chuyển Privacy/Legal/Security/Data Owner khi có trigger.
7. **Protect:** cấp quyền least privilege, môi trường và kiểm soát export phù hợp.
8. **Analyze:** chạy query/model trong phạm vi được duyệt, lưu provenance.
9. **Review:** kiểm tra số liệu, bias, output disclosure và mục đích sử dụng.
10. **Retain/delete:** lưu đúng hạn và xóa bản sao theo quy trình.
11. **Reassess:** đánh giá lại khi mục đích, nguồn, người nhận hoặc tác động thay đổi.

Nếu một gate quan trọng chưa đạt, không tiếp tục chỉ vì deadline. Có thể chuyển sang phương án ít rủi ro hơn, chẳng hạn dùng synthetic data để phát triển code hoặc báo cáo tổng hợp không chứa định danh.

## 26. Mẫu Data Use Assessment

Dùng mẫu ngắn sau để ghi nhận quyết định. Mẫu này không thay thế biểu mẫu chính thức của tổ chức.

~~~text
DATA USE ID:
REQUESTED BY / BUSINESS OWNER:
ANALYTICS OWNER:
REQUEST DATE:

1. PURPOSE
- Business question:
- Decision supported:
- Population and time period:
- Intended output:
- Intended recipients:
- Prohibited downstream uses:

2. DATA SOURCES
- Source/table/document:
- Data owner/steward:
- Collection context and original purpose:
- Contract/notice/consent/policy reference:
- Data snapshot and schema version:

3. DATA MINIMIZATION
- Required fields and why:
- Excluded fields:
- Can aggregate/synthesize/pseudonymize?
- Join keys and linkability:
- Retention period and deletion plan:

4. RISK
- Personal/sensitive/business-confidential data:
- Re-identification risk:
- Fairness and downstream impact:
- External provider/cross-region sharing:
- Security controls:
- Residual risk and owner:

5. REVIEW / DECISION
- Privacy review:
- Legal review:
- Security review:
- Data Owner approval:
- Business approval:
- Conditions / restrictions:
- Decision: APPROVED / APPROVED_WITH_CONDITIONS / HOLD / REJECTED
- Review date / reassessment trigger:
~~~

Một quyết định APPROVED_WITH_CONDITIONS chỉ cho phép hoạt động trong các điều kiện được ghi. Analyst phải chuyển điều kiện thành kiểm soát có thể xác minh, ví dụ view chỉ có field allowlist, cấm export, hoặc chỉ phát hành aggregate.

## 27. Ca thực hành: dự báo tải hỗ trợ cho booking marketplace

Một nhóm vận hành muốn dự báo số booking cần hỗ trợ trong 24 giờ tới theo ngày và khu vực. Mục tiêu là phân ca nhân sự, không phải chấm điểm mức độ đáng tin của từng khách.

**Dữ liệu dưới đây hoàn toàn giả định, chỉ dùng để học tập.**

### Bối cảnh và nguồn

| Nguồn | Trường có thể có | Mục đích thu thập ban đầu giả định |
| --- | --- | --- |
| Booking fact | booking_id, customer_id, created_at, status, pickup_area | Thực hiện và quản lý booking |
| Booking status history | booking_id, status, changed_at | Theo dõi vòng đời booking |
| Support ticket | ticket_id, booking_id, message_text, category | Tiếp nhận và xử lý yêu cầu hỗ trợ |
| Location event | customer_id, latitude, longitude, event_time | Hỗ trợ một số chức năng dịch vụ theo thời điểm |
| Payment fact | booking_id, payment_status, payment_reference | Đối soát giao dịch |

### Câu hỏi và phạm vi dự kiến

- **Question:** Dự báo số booking phát sinh yêu cầu hỗ trợ trong 24 giờ tới theo ngày/khu vực.
- **Decision:** Phân ca và chuẩn bị năng lực hỗ trợ.
- **Population:** Booking đủ điều kiện trong giai đoạn đã được xác định.
- **Output:** Forecast tổng hợp theo ngày và nhóm khu vực.
- **Recipients:** Nhóm vận hành được chỉ định.
- **Prohibited use:** Không xếp hạng cá nhân, không tự động hủy booking, không dùng score cho pricing hoặc từ chối dịch vụ.

### Đánh giá sơ bộ trường dữ liệu

| Trường | Có cần cho mục tiêu? | Hướng xử lý minh họa |
| --- | --- | --- |
| booking_id | Có thể cần để loại trùng | Token/ID nội bộ trong view giới hạn |
| created_at | Có | Chuẩn hóa timezone và bucket thời gian |
| status / changed_at | Có | Chỉ dùng trạng thái cần cho định nghĩa outcome |
| pickup_area | Có thể cần | Dùng nhóm khu vực phù hợp, tránh địa chỉ chi tiết |
| customer_id | Thường không cần cho aggregate forecast | Loại khỏi view phân tích |
| message_text | Chưa chứng minh cần thiết | Không đưa vào mô hình ban đầu |
| latitude/longitude | Không cần cho forecast theo khu vực | Không truy xuất; dùng area group đã duyệt |
| payment_reference | Không cần | Loại khỏi view |
| payment_status | Chỉ dùng nếu có lý do liên quan outcome | Xác nhận với owner trước khi thêm |

Đây là đánh giá nghiệp vụ sơ bộ, **không phải phê duyệt pháp lý**. Trước khi dùng nguồn thật, nhóm phải xác minh purpose, quyền, thông báo/điều khoản, retention và phạm vi được phê duyệt. Nếu không xác minh được, dùng synthetic data để xây pipeline.


## 28. Quyết định cho ca thực hành và các điều kiện cần xác minh

Với mục tiêu dự báo tải hỗ trợ ở mức ngày/khu vực, lựa chọn ít rủi ro hơn là bắt đầu bằng dữ liệu trạng thái booking đã chuẩn hóa và khu vực tổng hợp. Không cần đưa nội dung chat nguyên văn, tọa độ chính xác, payment reference hoặc customer profile vào pipeline đầu tiên.

Trước khi triển khai với dữ liệu thật, nhóm cần xác minh:
- Data Owner cho booking và status history.
- Mục đích thu thập và điều kiện tái sử dụng cho workforce planning.
- Căn cứ/notice/contract và mọi điều kiện theo policy hiện hành.
- Data snapshot, metric definition và cách xác định booking cần hỗ trợ.
- Khu vực có đủ lớn để không lộ booking/khách qua nhóm hiếm không.
- Người nhận forecast và việc forecast có được dùng cho mục đích khác không.
- Retention của snapshot, output và notebook.
- Security controls của warehouse view và dashboard.

Nếu các điều kiện được xác nhận, có thể tạo view chỉ chứa ngày, nhóm khu vực, booking token và outcome vận hành cần thiết. Nếu mục đích thay đổi sang xếp hạng khách hoặc tự động hạn chế dịch vụ, phải đánh giá lại từ đầu; approval cho workforce planning không tự mở rộng sang mục đích mới.

## 29. SQL: truy vấn từ view đã được phê duyệt

Ví dụ minh họa PostgreSQL. Giả định Data Owner đã tạo view chỉ chứa các cột được duyệt và quyền truy cập đã được cấp.

~~~sql
-- Ví dụ view đã được phê duyệt:
-- analytics_approved.booking_support_features_v1
-- Các trường: booking_token, created_at, area_group,
-- support_required_within_24h

SELECT
    DATE_TRUNC(
        'day',
        created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS booking_day,
    area_group,
    COUNT(*) AS eligible_bookings,
    SUM(
        CASE WHEN support_required_within_24h
             THEN 1 ELSE 0 END
    ) AS bookings_needing_support,
    AVG(
        CASE WHEN support_required_within_24h
             THEN 1.0 ELSE 0.0 END
    ) AS support_rate
FROM analytics_approved.booking_support_features_v1
WHERE created_at >= $1
  AND created_at < $2
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

Điểm cần chú ý:
- Query đọc từ view đã duyệt, không tự join raw customer, location hoặc payment tables.
- Tham số thời gian dùng placeholder theo PostgreSQL driver ($1, $2), không nối chuỗi do người dùng nhập vào SQL.
- Ngày được bucket theo Asia/Ho_Chi_Minh; cutoff đầu vào phải là timestamptz đã xác định rõ.
- Outcome phải có định nghĩa rõ và đủ thời gian quan sát.
- Nếu bảng view có nhiều dòng/booking, cần xử lý grain trước khi tính COUNT.
- Kết quả nhóm nhỏ có thể cần suppression hoặc gộp khu vực theo policy.
- Không đưa output chi tiết vào dashboard có audience rộng hơn approval.

Tên view và cột chỉ là ví dụ. Không tự tạo view production hoặc mở quyền chỉ dựa trên đoạn SQL học tập này.

## 30. Python: kiểm tra allowlist và tổng hợp ở mức nhóm

Ví dụ dùng pandas trên một file synthetic hoặc view đã được phê duyệt. Việc loại cột sau khi tải dữ liệu không thay thế kiểm soát quyền ở nguồn; cách tốt nhất là nguồn chỉ trả về các trường được phép.

~~~python
import pandas as pd

ALLOWED_COLUMNS = [
    "booking_token",
    "created_at",
    "area_group",
    "support_required_within_24h",
]

# df được nạp từ approved view hoặc synthetic fixture.
missing = set(ALLOWED_COLUMNS) - set(df.columns)
if missing:
    raise ValueError(f"Missing required fields: {sorted(missing)}")

# Chỉ giữ allowlist đã được duyệt.
analysis = df.loc[:, ALLOWED_COLUMNS].copy()

assert analysis["booking_token"].notna().all()
assert analysis["booking_token"].is_unique
assert analysis["area_group"].notna().all()
assert analysis["support_required_within_24h"].notna().all()

analysis["created_at"] = pd.to_datetime(
    analysis["created_at"],
    utc=True,
    errors="raise"
)

analysis["booking_day"] = (
    analysis["created_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.date
)

summary = (
    analysis.groupby(["booking_day", "area_group"], as_index=False)
    .agg(
        eligible_bookings=("booking_token", "nunique"),
        bookings_needing_support=(
            "support_required_within_24h", "sum"
        ),
    )
)

summary["support_rate"] = (
    summary["bookings_needing_support"]
    / summary["eligible_bookings"]
)

print(summary.head())
~~~

Ví dụ không đọc tên, email, nội dung chat, GPS hoặc payment reference. Trong thực tế:
- Tạo approved view trước khi analyst query.
- Không giả định booking_token là anonymous; nó vẫn có thể liên kết.
- Kiểm tra timezone và outcome maturity.
- Thêm suppression theo policy trước khi export.
- Không lưu raw analysis dataframe vào artifact chia sẻ nếu không cần.

## 31. R: tổng hợp dữ liệu đã giảm định danh

Ví dụ dùng base R trên bảng được cấp quyền hoặc dữ liệu synthetic:

~~~r
allowed <- c(
  "booking_token",
  "created_at",
  "area_group",
  "support_required_within_24h"
)

stopifnot(all(allowed %in% names(df)))

analysis <- df[, allowed, drop = FALSE]

stopifnot(
  !anyNA(analysis$booking_token),
  !anyDuplicated(analysis$booking_token),
  !anyNA(analysis$area_group),
  !anyNA(analysis$support_required_within_24h)
)

analysis$created_at <- as.POSIXct(
  analysis$created_at,
  tz = "UTC"
)

analysis$booking_day <- as.Date(
  analysis$created_at,
  tz = "Asia/Ho_Chi_Minh"
)

summary <- aggregate(
  cbind(
    eligible = rep(1, nrow(analysis)),
    support = as.integer(
      analysis$support_required_within_24h
    )
  ),
  by = list(
    booking_day = analysis$booking_day,
    area_group = analysis$area_group
  ),
  FUN = sum
)

summary$support_rate <- (
  summary$support / summary$eligible
)

print(head(summary))
~~~

Đoạn mã giả định mỗi dòng là một booking duy nhất và outcome là boolean không thiếu. Nếu dữ liệu có nhiều trạng thái/booking, phải xác định grain và outcome trước khi aggregate. Không dùng tokenized ID để nối ngược nếu không có quyền và nhu cầu đã được duyệt.

## 32. Suppression và kiểm soát nhóm nhỏ khi báo cáo

Một bảng theo ngày và khu vực có thể vô tình làm lộ một booking nếu một ô chỉ có một record. Có thể cần:
- Gộp các nhóm địa lý hoặc thời gian.
- Suppress cell nhỏ theo policy.
- Tránh hiển thị cả tổng và các thành phần cho phép suy ngược cell bị ẩn.
- Kiểm tra khả năng differencing giữa nhiều lần query.
- Giới hạn người xem và export.
- Đánh giá output cùng các nguồn mà audience có thể truy cập.

Ví dụ dưới đây dùng ngưỡng 10 **chỉ để minh họa kỹ thuật**, không phải chuẩn pháp lý hoặc ngưỡng mặc định:

~~~python
MIN_CELL_SIZE = 10

report = summary.copy()
report["support_rate_display"] = report["support_rate"].where(
    report["eligible_bookings"] >= MIN_CELL_SIZE
)

report["suppressed"] = (
    report["eligible_bookings"] < MIN_CELL_SIZE
)

# Chỉ phát hành các cột đã được phê duyệt.
published = report[
    [
        "booking_day",
        "area_group",
        "eligible_bookings",
        "support_rate_display",
        "suppressed",
    ]
]
~~~

Suppression chỉ ẩn ô nhỏ theo một quy tắc; nó không tự bảo đảm anonymization. Nếu người nhận biết tổng, có thể suy ra ô bị ẩn bằng phép trừ. Cần kiểm tra complementary suppression và các truy vấn kết hợp.

## 33. Viết kết luận đúng phạm vi và nêu giới hạn

Một kết quả phù hợp cho ca thực hành có thể viết:

> Phân tích mô tả số booking cần hỗ trợ theo ngày và nhóm khu vực trong snapshot được phê duyệt. Kết quả phục vụ lập kế hoạch năng lực đội hỗ trợ. Bảng báo cáo không chứa định danh trực tiếp, nội dung chat, tọa độ GPS hoặc payment reference. Các nhóm nhỏ được xử lý theo quy tắc suppression của báo cáo. Forecast là công cụ hỗ trợ phân ca, không dùng để đánh giá độ tin cậy của cá nhân hoặc tự động hạn chế dịch vụ. Kết quả chỉ áp dụng cho population, khoảng thời gian và định nghĩa outcome đã ghi; cần kiểm tra độ trễ cập nhật và sai số theo khu vực trước khi sử dụng.

Kết luận nên nói rõ:
- Nguồn và snapshot.
- Population, thời gian và định nghĩa outcome.
- Mức tổng hợp.
- Những giới hạn và nhóm có dữ liệu mỏng.
- Ai được nhận output và dùng cho quyết định nào.
- Những mục đích không được phép suy rộng từ phân tích này.

Không viết “dữ liệu đã ẩn danh” nếu chỉ bỏ tên hoặc thay customer ID bằng token. Không viết “đã được pháp lý phê duyệt” nếu chưa có approval record tương ứng.

## 34. Lưu hồ sơ và bằng chứng quyết định sử dụng dữ liệu

Một data use record nên liên kết:
- Data Use ID và business question.
- Source IDs, owners, collection purpose và data snapshot.
- Field allowlist và lý do cần từng trường.
- Purpose/authority/notice/contract reference do owner xác nhận.
- Classification, privacy/security risk và biện pháp giảm thiểu.
- Privacy/Legal/Security review khi có yêu cầu.
- Approved environment, recipients và output scope.
- Retention/deletion plan.
- Analyst, approver, thời điểm và reassessment trigger.

Hồ sơ cần lưu ở nơi có access control và retention phù hợp. Không lưu raw dataset hoặc thông tin cá nhân vào form assessment chỉ để “có bằng chứng”.


## 35. Quyền và yêu cầu của người liên quan

Tùy luật áp dụng và loại hoạt động, cá nhân có thể có quyền hoặc cơ chế yêu cầu liên quan đến dữ liệu của họ. Analyst không tự diễn giải hoặc tự xử lý yêu cầu pháp lý nếu không có thẩm quyền.

Khi nhận được yêu cầu như truy cập, sửa, xóa, rút consent, phản đối hoặc hạn chế xử lý:
1. Chuyển yêu cầu tới kênh privacy/data subject request chính thức.
2. Không xác minh danh tính bằng cách gửi thêm dữ liệu nhạy cảm qua kênh không an toàn.
3. Ghi nhận source systems và derived artifacts có thể liên quan.
4. Phối hợp Data Owner/Privacy để xác định phạm vi, ngoại lệ và thời hạn.
5. Kiểm tra pipeline downstream và bản sao theo hướng dẫn.
6. Lưu trạng thái hoàn thành theo policy, không tự tạo bản sao dữ liệu để xử lý riêng.

Một yêu cầu xóa có thể ảnh hưởng tới raw table, feature store, notebook, export, backup và các bảng dẫn xuất. Analyst cần giúp xác định lineage, nhưng quyết định pháp lý và xử lý chính thức thuộc vai trò được giao.

## 36. Sự cố dữ liệu: dừng, bảo toàn bằng chứng và báo đúng kênh

Nếu phát hiện dữ liệu bị truy cập sai quyền, export nhầm, chia sẻ nhầm, xuất hiện trong prompt/log không được duyệt hoặc có nguy cơ tái nhận dạng:

- Dừng hoạt động có thể làm rủi ro tăng thêm.
- Không tự xóa log hoặc sửa dấu vết để che sự cố.
- Không gửi tiếp dữ liệu để nhờ người khác điều tra.
- Báo ngay theo incident response channel của tổ chức.
- Ghi thời điểm, hệ thống, loại dữ liệu, phạm vi ước tính và hành động đã thực hiện.
- Giữ bằng chứng theo hướng dẫn Security/Privacy.
- Hỗ trợ xác định run IDs, query IDs, artifact paths và recipients.
- Chỉ khởi động lại khi owner có thẩm quyền cho phép.

Không tự kết luận “không có ảnh hưởng” chỉ vì chưa thấy khiếu nại. Việc đánh giá phạm vi và nghĩa vụ thông báo phải do incident/privacy/legal owners thực hiện.

## 37. Dùng AI và công cụ bên ngoài trong xử lý dữ liệu

Trước khi đưa dữ liệu vào AI assistant, notebook cloud, API hoặc dịch vụ bên ngoài, kiểm tra:
- Công cụ/deployment có được phê duyệt cho loại dữ liệu đó không?
- Cấu hình logging, retention, training và data region ra sao?
- Có subprocessor hoặc onward transfer không?
- Có thể dùng synthetic, aggregate hoặc masked context thay dữ liệu thật không?
- Prompt có chứa IDs, free text, credentials hoặc business-confidential details không?
- Tool có thể ghi dữ liệu, gửi email, gọi API hoặc tạo side effect không?
- Ai chịu trách nhiệm kiểm tra output và xóa dữ liệu khi hết hạn?

Nếu chưa rõ, không paste raw data vào công cụ để “thử trước”. Hỏi Security/Privacy/Legal hoặc dùng dữ liệu synthetic.

## 38. Kiểm tra tác động trước khi mở rộng phạm vi sử dụng

Một phân tích được duyệt cho một nhóm vận hành không tự động được phép dùng cho mục đích khác. Trước khi mở rộng, đánh giá lại:

| Thay đổi | Vì sao cần đánh giá lại |
| --- | --- |
| Workforce planning → individual customer scoring | Đổi mục đích và tác động |
| Aggregate dashboard → named case list | Tăng khả năng nhận dạng |
| Internal team → external partner | Đổi recipient và điều kiện chia sẻ |
| Booking status → raw support messages | Thêm free-text có thể nhạy cảm |
| One city → all regions/countries | Thay quy mô và luật áp dụng |
| Human review → automatic action | Tăng mức độ ảnh hưởng và tự động hóa |
| 30-day snapshot → long-term profile | Đổi thời gian và khả năng profiling |

Đổi model, feature hoặc người nhận output cũng có thể làm thay đổi rủi ro. Cần cập nhật data use assessment và approval trước khi triển khai thay đổi có ảnh hưởng.

## 39. Những lỗi thường gặp khi sử dụng dữ liệu

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Có quyền đọc nên dùng mọi mục đích | Vượt phạm vi cho phép | Kiểm tra purpose/authority riêng |
| Mục đích ghi “analytics” | Không thể đánh giá tính cần thiết | Nêu quyết định, population, output và recipient |
| Cho rằng luôn cần consent | Có thể xác định sai căn cứ | Chuyển Privacy/Legal xác định cơ chế phù hợp |
| Cho rằng có consent là đủ | Bỏ qua minimization, security, retention | Kiểm tra toàn bộ nghĩa vụ và điều kiện |
| Dùng dữ liệu cũ cho mục đích mới mà không review | Purpose drift | Đánh giá tính tương thích và phê duyệt |
| Lấy cả bảng rồi lọc sau | Tăng exposure không cần thiết | Field allowlist và approved view từ nguồn |
| Hash ID rồi gọi anonymous | Tái nhận dạng qua mapping/linkage | Pseudonymization đúng cách, threat model |
| Bỏ tên nhưng giữ GPS/time chính xác | Tái nhận dạng | Giảm độ chi tiết, aggregation, risk review |
| Dùng free-text mặc định | Có thể lộ thông tin nhạy cảm | Loại bỏ hoặc xử lý có phê duyệt |
| Không kiểm hợp đồng đối tác | Chia sẻ vượt điều khoản | Legal/vendor owner review |
| Upload dữ liệu thật lên chatbot tiện lợi | Lộ dữ liệu ngoài môi trường duyệt | Dùng tool được duyệt hoặc synthetic data |
| Giữ notebook/export vô thời hạn | Tăng bề mặt rò rỉ | Retention và deletion inventory |
| Báo cáo nhóm nhỏ | Suy ra record/cá nhân | Suppression, grouping, differencing review |
| Chỉ đo metric trung bình | Che tác động không đều | Fairness/error analysis theo nhóm phù hợp |
| Dùng score tự động từ phân tích mô tả | Tác động ngoài mục đích | Xác định downstream use và approval |
| Legal đã xem nên khỏi kiểm query | Sai số vẫn lọt | Analyst chịu trách nhiệm method/code/metric |
| Xóa log khi có incident | Mất bằng chứng | Giữ audit trail theo incident owner |
| Không có owner hoặc reassessment trigger | Mục đích trôi dạt | Owner, due date và review condition |

## 40. Bài tập thực hành: đánh giá một yêu cầu sử dụng dữ liệu

Dùng ca dự báo tải hỗ trợ booking ở mục 27. Các nguồn, trường và mục đích đều giả định. Hãy trả lời trước khi xem đáp án ở mục 41.

### A. Mục đích, quyền và nguồn

1. Viết lại mục đích “khám phá dữ liệu để tìm insight” thành một mục đích có thể đánh giá.
2. Vì sao warehouse role đọc được bảng không đủ chứng minh quyền sử dụng?
3. Liệt kê ít nhất sáu thông tin cần biết về nguồn dữ liệu trước khi phân tích.
4. Consent có phải lúc nào cũng là căn cứ duy nhất không? Giải thích.
5. Khi nào việc dùng dữ liệu booking cho workforce planning có thể cần đánh giá mục đích thứ cấp?
6. Nêu bốn yếu tố để đánh giá tính tương thích giữa mục đích ban đầu và mục đích mới.
7. Nếu dữ liệu đến từ đối tác, cần kiểm tra những điều khoản nào?
8. Vì sao không nên suy đoán căn cứ xử lý từ việc một trường consent không xuất hiện trong bảng?

### B. Tối thiểu hóa, phân loại và bảo vệ

9. Chọn các trường tối thiểu cho forecast tải hỗ trợ theo ngày/khu vực.
10. Nêu ít nhất năm trường nên loại khỏi pipeline ban đầu và giải thích.
11. Phân biệt masking, tokenization, pseudonymization và anonymization.
12. Vì sao hash customer ID không tự làm dữ liệu anonymous?
13. Nêu ba cách tái nhận dạng có thể xảy ra khi kết hợp nhiều nguồn.
14. Vì sao suppression ngưỡng 10 không phải bảo đảm ẩn danh tuyệt đối?
15. Nêu năm kiểm soát cần có cho notebook chứa dữ liệu hạn chế.
16. Khi gửi dữ liệu cho AI provider, cần xác minh những điều gì?
17. Nêu bốn thành phần cần có trong retention/deletion plan.

### C. Fairness, downstream impact và escalation

18. Nêu ba cách một mô hình forecast có thể bất lợi cho nhóm nhỏ.
19. Vì sao bỏ cột nhạy cảm chưa chắc loại bỏ bias?
20. Phân biệt dashboard aggregate, danh sách ưu tiên xem xét và quyết định tự động.
21. Khi nào cần Privacy/Legal review trước khi chạy?
22. Khi nào cần Security tham gia?
23. Nếu mục đích đổi từ workforce planning sang xếp hạng độ tin cậy khách hàng, cần làm gì?
24. Nếu phát hiện dữ liệu thật đã bị paste vào AI tool chưa được phê duyệt, các bước đầu tiên là gì?

### D. Hồ sơ và thực hành

25. Nêu tối thiểu tám trường trong Data Use Assessment.
26. Ai chịu trách nhiệm về mục đích, nguồn, điều kiện pháp lý, bảo mật và tính đúng của phân tích?
27. Viết một query tổng hợp theo ngày/khu vực chỉ sử dụng approved view.
28. Vì sao cần kiểm grain và uniqueness trước khi tính support rate?
29. Viết một đoạn kết luận báo cáo nêu mục đích, mức tổng hợp và giới hạn sử dụng.
30. Viết một quyết định ngắn cho ca mục 27: approve, approve with conditions, hold hay reject; nêu bằng chứng còn thiếu và bước tiếp theo.

## 41. Đáp án và hướng suy luận cho 30 bài tập

1. Ví dụ: “Dự báo số booking cần hỗ trợ trong 24 giờ tới theo ngày và nhóm khu vực để phân ca nhân sự; chỉ dùng snapshot và field đã duyệt, output tổng hợp cho nhóm vận hành.”
2. Access control kỹ thuật chỉ là một lớp; còn phải kiểm tra mục đích, căn cứ, hợp đồng, policy, recipient, security và downstream use.
3. Source/system, owner, collection context, original purpose, notice/consent/contract reference, coverage, retention, sharing restrictions, schema, freshness và known limitations.
4. Không. Tùy luật và bối cảnh có thể có căn cứ/cơ chế khác; Privacy/Legal xác nhận theo trường hợp. Không tự chọn căn cứ.
5. Khi purpose ban đầu chỉ là cung cấp dịch vụ nhưng nay dữ liệu được tái sử dụng để dự báo/điều phối nội bộ; cần kiểm tra notice, căn cứ, kỳ vọng, loại dữ liệu và hậu quả.
6. Mối liên hệ purpose, bối cảnh/kỳ vọng, loại và độ nhạy dữ liệu, hậu quả, biện pháp bảo vệ và yêu cầu pháp lý/notice.
7. Purpose, data categories, recipients, onward transfer, retention/deletion, security, region, subprocessor, audit và incident obligations.
8. Consent có thể được quản lý ở hệ thống khác; sự vắng mặt của một cột không chứng minh trạng thái hoặc căn cứ pháp lý.
9. booking token để deduplicate nếu cần, created_at/day, area_group, status/time và outcome đã định nghĩa; chỉ các trường được Data Owner duyệt.
10. Tên, email, số điện thoại, GPS chính xác, support message nguyên văn, payment reference, ngày sinh hoặc thuộc tính nhạy cảm không cần cho mục tiêu.
11. Masking che một phần; tokenization thay ID bằng token có cơ chế mapping; pseudonymization thay định danh nhưng có thể nối lại; anonymization yêu cầu không còn khả năng nhận dạng hợp lý theo chuẩn áp dụng.
12. Có thể dò ID, nối bảng mapping hoặc kết hợp quasi-identifiers như thời gian/khu vực.
13. Link với dữ liệu công khai, nối với bảng đối tác, hoặc differencing nhiều bảng/queries để suy ra record hiếm.
14. Tổng và các cell khác có thể cho phép suy ngược; ngưỡng phụ thuộc threat model, recipient và policy.
15. Workspace được duyệt, role access, không export tùy tiện, xóa output/cache, secret management, snapshot/provenance, retention và audit.
16. Provider/deployment approved, data region, logging/retention/training, subprocessor, contract, access, tool side effects và xóa dữ liệu.
17. Data/artifact inventory, retention period/start event, authoritative schedule, deletion locations (warehouse/notebook/log/cache/backup), legal hold exception và deletion owner/evidence.
18. Nhóm ít dữ liệu có forecast sai hơn; false positive cao hơn; missingness/coverage thấp khiến score phân biệt; aggregate nhỏ làm lộ.
19. Proxy như khu vực, thời gian hoặc hành vi có thể tương quan với thuộc tính nhạy cảm; model vẫn suy luận được.
20. Aggregate dashboard mô tả nhóm; priority list hướng người xem xét tới record; automated decision tự gây tác động. Mức kiểm soát tăng theo ảnh hưởng.
21. Không rõ purpose/authority/consent, dữ liệu nhạy cảm, profiling, mục đích thứ cấp, dữ liệu quy mô lớn, quyền người liên quan hoặc chuyển dữ liệu.
22. External provider, access quá rộng, credential, export, cross-region, prompt/tool permissions, incident hoặc rủi ro tái nhận dạng.
23. Dừng mở rộng, viết mục đích mới, đánh giá căn cứ/notice/contract, minimization, fairness và impact; hỏi Privacy/Legal/Data Owner và chỉ tiếp tục sau approval mới.
24. Dừng gửi thêm, báo incident channel, ghi thời điểm/tool/data category/ước lượng phạm vi, không tự xóa log, giữ bằng chứng và làm theo Security/Privacy.
25. Data Use ID, purpose, decision, population, recipients, source/owner, collection purpose, authority reference, field allowlist, classification, risks, controls, retention, reviews, approver và reassessment trigger.
26. Analyst chịu trách nhiệm mô tả và thực thi phân tích; Data Owner về nguồn/định nghĩa/quyền quản trị; Privacy/Legal về tư vấn điều kiện; Security về kỹ thuật; Business Owner về mục đích/decision. Vai trò phê duyệt theo thẩm quyền tổ chức.
27. SELECT date bucket, area group, count eligible và sum/avg outcome từ approved view, với time parameters và group by date/area; không join raw identifiers.
28. Duplicate rows làm tăng denominator/numerator; một booking có nhiều event có thể bị đếm nhiều lần và làm sai rate.
29. Nêu nguồn/snapshot, population/time window, aggregate grain, recipient, limitations, suppression và prohibited use.
30. **HOLD** nếu chưa xác minh purpose/authority/contract/notice và Data Owner approval. Dùng synthetic data để phát triển pipeline; gửi Data Use Assessment cho Privacy/Legal/Data Owner; chỉ chạy dữ liệu thật sau khi có điều kiện và field allowlist được xác nhận.


## 42. Khu vực lưu trữ và chuyển dữ liệu qua biên giới

Dữ liệu có thể được lưu ở warehouse, cloud region, backup hoặc nhà cung cấp đặt tại nhiều quốc gia. Nơi analyst đang làm việc không nhất thiết là nơi dữ liệu được xử lý.

Trước khi chuyển hoặc cho phép truy cập từ khu vực khác, kiểm tra:
- Data categories và chủ thể liên quan.
- Nơi lưu trữ chính, backup, logs và disaster recovery.
- Region của model/API, retrieval service và subprocessor.
- Người dùng/nhà thầu có thể truy cập từ đâu.
- Hợp đồng, notice, căn cứ và nghĩa vụ áp dụng.
- Yêu cầu về đánh giá, phê duyệt, thông báo hoặc hồ sơ theo luật hiện hành.
- Cơ chế bảo vệ, kiểm soát onward transfer và xóa.

Không suy luận rằng dữ liệu đã pseudonymize thì tự do chuyển vùng. Token hoặc dữ liệu kết hợp vẫn có thể nhận dạng. Các yêu cầu cụ thể thay đổi theo quốc gia, loại dữ liệu, vai trò tổ chức và thời điểm; chuyển Privacy/Legal/Security để xác nhận trước khi triển khai.

## 43. Theo dõi sau khi được phê duyệt

Approval là quyết định trong một phạm vi và thời điểm nhất định, không phải giấy phép vô thời hạn cho mọi cách dùng sau này.

Theo dõi:
- Data source, purpose hoặc recipient có thay đổi không.
- Field mới, join mới hoặc feature mới có được thêm không.
- Model output có chuyển từ aggregate sang individual score không.
- Số lượng người, thời gian hoặc khu vực có mở rộng không.
- Access logs và export có bất thường không.
- Retention/deletion có được thực hiện không.
- Complaint, opt-out, correction hoặc incident có phát sinh không.
- Model error hoặc fairness gap có tăng theo nhóm không.

Đặt reassessment trigger khi thay đổi mục đích, data category, recipient, region, scale, model action hoặc risk level. Ghi owner, ngày review và điều kiện cần phê duyệt lại.

## 44. Chỉ số theo dõi trách nhiệm sử dụng dữ liệu

Có thể đo chất lượng quản trị bằng các chỉ số quy trình, nhưng không nên biến chúng thành mục tiêu hình thức:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Tỷ lệ use case có purpose/owner | Mức độ xác định trách nhiệm | Không chứng minh purpose hợp lệ |
| Tỷ lệ nguồn có lineage và owner | Khả năng truy xuất | Cần kiểm tính chính xác |
| Tỷ lệ field có lý do sử dụng | Mức minimization | Không thay thế privacy review |
| Tỷ lệ access review đúng hạn | Quản trị quyền | Cần thu hồi quyền thừa |
| Tỷ lệ artifact có retention/deletion | Quản lý vòng đời | Cần xác minh xóa cả bản sao |
| Số incident và near miss | Tín hiệu về rủi ro | Số báo cáo thấp không nhất thiết an toàn |
| Fairness/error gap theo nhóm | Tác động không đồng đều | Chỉ đo khi có căn cứ và dữ liệu phù hợp |
| Tỷ lệ use case được reassess khi scope đổi | Kiểm soát purpose drift | Cần theo dõi trigger thực tế |

Không đặt mục tiêu “giảm số incident được báo cáo” vì có thể khuyến khích che giấu sự cố. Khuyến khích báo cáo sớm, xử lý đúng và giảm tái diễn.

## 45. Checklist trước khi truy vấn hoặc chia sẻ dữ liệu

~~~text
A. PURPOSE / AUTHORITY
[ ] Câu hỏi kinh doanh và quyết định được hỗ trợ đã rõ.
[ ] Population, outcome, thời gian và recipient đã xác định.
[ ] Original purpose và collection context đã được kiểm.
[ ] Căn cứ/notice/consent/contract được owner phù hợp xác nhận.
[ ] Secondary use đã được đánh giá nếu mục đích khác ban đầu.
[ ] Downstream use và mục đích bị cấm được ghi.

B. DATA / MINIMIZATION
[ ] Source, owner, schema, snapshot và lineage đã biết.
[ ] Field allowlist có lý do cho từng trường.
[ ] PII, sensitive data, free text, GPS và identifiers đã phân loại.
[ ] Có thể dùng aggregate/synthetic/less granular data không?
[ ] Pseudonymization và re-identification risks đã được đánh giá.
[ ] Grain, duplicates, missingness, quality và maturity đã kiểm.

C. SECURITY / SHARING / RETENTION
[ ] Least privilege và approved environment được dùng.
[ ] Export, notebook, cache, logs và backup được quản lý.
[ ] AI/provider/recipient/region/subprocessor đã được phê duyệt.
[ ] Không có secret/PII không cần thiết trong prompt hoặc artifact.
[ ] Retention, deletion, legal hold và owner được ghi.
[ ] Audit trail và incident channel đã biết.

D. IMPACT / EXPERT REVIEW
[ ] Fairness, proxy và error differences đã được cân nhắc.
[ ] Output có thể ảnh hưởng quyền lợi hoặc tự động hành động không?
[ ] Nhóm nhỏ và khả năng differencing đã được kiểm.
[ ] Privacy/Legal/Security/Data Owner đã được hỏi khi có trigger.
[ ] Approval ghi rõ scope, điều kiện, recipient và reassessment trigger.
[ ] Không tiếp tục nếu còn blocker quan trọng chưa được giải quyết.

E. AFTER ANALYSIS
[ ] Kết luận chỉ áp dụng đúng population, purpose và output đã duyệt.
[ ] Data limitations, uncertainty và suppressed cells được ghi.
[ ] Không mở rộng use case khi chưa reassess.
[ ] Output, notebook và extracts được lưu/xóa đúng policy.
[ ] Incident hoặc sai lệch được báo và xử lý theo quy trình.
~~~

### Ba câu tự kiểm trước khi chạy query

1. **Tôi có thể giải thích vì sao từng trường dữ liệu là cần thiết cho mục đích này không?**
2. **Tôi có bằng chứng rằng nguồn, cách xử lý, người nhận và môi trường đã được cho phép không?**
3. **Nếu người có dữ liệu hoặc chuyên gia Privacy hỏi, tôi có thể truy xuất quyết định, điều kiện và người phê duyệt không?**

Nếu chưa trả lời được, dừng phần xử lý đang có rủi ro và hỏi đúng owner. Có thể tiếp tục phát triển logic bằng dữ liệu synthetic trong khi chờ xác nhận.

## 46. Kết luận: dùng dữ liệu đúng mục đích, đúng phạm vi và có người chịu trách nhiệm

Phân tích dữ liệu có trách nhiệm không bắt đầu từ việc analyst có thể query được bảng nào. Nó bắt đầu từ câu hỏi kinh doanh, mục đích, nguồn dữ liệu, điều kiện sử dụng và tác động đến những người liên quan.

Trong ca dự báo tải hỗ trợ, nhóm có thể bắt đầu bằng booking status, thời gian và khu vực đã tổng hợp nếu các điều kiện sử dụng được xác nhận. Không cần mặc định lấy customer profile, nội dung chat, tọa độ GPS hoặc payment reference. Nếu muốn chuyển từ workforce planning sang xếp hạng độ tin cậy khách hàng, đó là thay đổi mục đích và tác động, cần đánh giá và phê duyệt lại.

Analyst chịu trách nhiệm làm rõ câu hỏi, tối thiểu hóa trường, kiểm tra chất lượng, lưu provenance và không vượt phạm vi. Data Owner, Privacy, Legal, Security và Business Owner tham gia theo trách nhiệm của họ. Khi thiếu căn cứ, gặp dữ liệu nhạy cảm, chia sẻ ra ngoài, chuyển vùng hoặc có nguy cơ ảnh hưởng quyền lợi, cần dừng và phối hợp chuyên gia thay vì tự suy đoán.

**Thông điệp cuối:** Một kết quả phân tích chỉ có giá trị khi cách tạo ra và cách sử dụng nó đều có thể giải thích, kiểm tra và chịu trách nhiệm. Dùng ít dữ liệu cần thiết nhất, đúng mục đích đã được xác nhận, trong phạm vi được bảo vệ và được xem xét lại khi bối cảnh thay đổi.

