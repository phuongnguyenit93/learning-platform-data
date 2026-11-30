# Định nghĩa dữ liệu cá nhân

**Chương:** Dữ liệu cá nhân  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu, từ xác định mục đích, giảm thiểu thu thập, thông báo minh bạch và bảo đảm quyền của chủ thể dữ liệu đến chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Khi xây dựng một hệ thống, chúng ta dễ nhận ra họ tên, số điện thoại hay số giấy tờ là dữ liệu cá nhân. Nhưng còn mã học viên, địa chỉ IP, lịch sử xem bài giảng, kết quả một mô hình dự đoán hoặc một bảng thống kê chỉ có ba người thì sao? Câu trả lời không nằm ở việc trường dữ liệu có tên “full_name” hay không. Điều quan trọng là **thông tin có liên quan đến một cá nhân đã được xác định hoặc có thể được xác định hay không, xét trong bối cảnh xử lý thực tế**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Diễn giải định nghĩa dữ liệu cá nhân bằng những tiêu chí có thể áp dụng khi thiết kế sản phẩm và kiểm kê dữ liệu.
2. Phân biệt dữ liệu nhận diện **trực tiếp** và **gián tiếp**, cùng vai trò của thông tin bổ sung trong khả năng định danh.
3. Xác định dữ liệu cá nhân trong các tình huống như log, cookie, mã giả, hồ sơ người dùng, dữ liệu suy luận, dữ liệu công khai và thống kê tổng hợp.
4. Phân biệt thông tin cá nhân nói chung với những nhóm dữ liệu có thể đòi hỏi bảo vệ tăng cường; hiểu giới hạn của việc xóa tên, băm, mã hóa và giả danh.
5. Áp dụng tiêu chí phân loại để giảm dữ liệu thu thập, lựa chọn cơ chế truy cập, thời hạn lưu giữ và cách đáp ứng yêu cầu của chủ thể dữ liệu.

> **Lưu ý về phạm vi pháp lý:** Pháp luật từng quốc gia, ngành và thời điểm có thể sử dụng câu chữ, danh mục và ngoại lệ khác nhau. Bài này trình bày cách hiểu mang tính nền tảng và thực hành. Khi xử lý thực tế, phải kiểm tra định nghĩa, phân nhóm, căn cứ xử lý và nghĩa vụ trong quy định đang áp dụng; không dùng ví dụ trong bài như một kết luận pháp lý cho mọi trường hợp.

## 2. Định nghĩa làm việc: ba yếu tố phải xem cùng nhau

**Dữ liệu cá nhân (personal data)** là thông tin **liên quan đến một cá nhân** đã được nhận diện hoặc **có thể nhận diện**, trực tiếp hay gián tiếp, trong bối cảnh và bằng những phương tiện xác định danh tính có thể được sử dụng một cách hợp lý. Thông tin có thể tồn tại dưới dạng văn bản, số, hình ảnh, âm thanh, dấu vết thiết bị, sự kiện hệ thống hoặc kết quả suy luận.

Ba câu hỏi sau giúp phân tích một mục dữ liệu:

| Câu hỏi | Giải thích | Ví dụ |
|---|---|---|
| **1. Có liên quan đến một con người không?** | Thông tin có mô tả, đánh giá, ảnh hưởng đến hoặc được dùng để ra quyết định về một cá nhân không? | Điểm kiểm tra, yêu cầu hỗ trợ, nhận xét về khả năng học tập của một học viên. |
| **2. Người đó đã được nhận diện chưa?** | Thông tin có chỉ ra người cụ thể ngay trong bản ghi hoặc trong hệ thống liên quan không? | Email cá nhân liên kết với tài khoản; bản ghi kết quả kèm mã học viên có bảng ánh xạ. |
| **3. Nếu chưa, có thể nhận diện hợp lý không?** | Có thể dùng mã định danh, dữ liệu khác, quyền truy cập, khả năng liên kết hoặc phân tích để xác định người không? | Chuỗi hoạt động với ID trình duyệt cố định có thể liên kết với tài khoản khi người dùng đăng nhập. |

Các yếu tố này không phải ba điều kiện độc lập phải cùng mang giá trị “có”. Câu hỏi thứ hai và thứ ba là hai nhánh **đã nhận diện hoặc có thể nhận diện**; yếu tố xuyên suốt là sự liên quan đến cá nhân.

### “Liên quan đến” rộng hơn việc gọi tên một người

Thông tin có thể liên quan đến cá nhân vì:

- **Nội dung:** dữ liệu trực tiếp nói về họ, như tên, địa chỉ liên hệ, điểm thi, lịch sử mua hàng.
- **Mục đích sử dụng:** tổ chức thu thập hoặc phân tích thông tin để đánh giá, theo dõi hay tác động đến họ; ví dụ một chuỗi click dùng để dự đoán nguy cơ bỏ học.
- **Hệ quả:** dữ liệu được sử dụng để đưa ra quyết định ảnh hưởng đến người đó, kể cả khi bản ghi ban đầu chỉ chứa một mã.

Ví dụ, tên khóa học “An toàn dữ liệu cơ bản” trong danh mục khóa học không phải thông tin về một cá nhân cụ thể. Nhưng bản ghi “học viên #572 đã đăng ký khóa An toàn dữ liệu cơ bản” có thể là dữ liệu cá nhân nếu mã #572 được gắn với một người.

### “Có thể nhận diện” không đòi hỏi phải biết tên thật ngay lập tức

Một người có thể được **phân biệt ổn định** với người khác qua một định danh thiết bị, mã khách hàng hoặc tài khoản, dù hệ thống phân tích không biết họ tên. Khả năng nhận diện cần xem xét nguồn dữ liệu bổ sung có thể sử dụng hợp lý, chi phí, thời gian, khả năng kỹ thuật và các điều kiện truy cập thực tế. Không nên khẳng định một tập dữ liệu vô danh chỉ vì nhóm đang xem nó chưa được cấp quyền xem bảng ánh xạ.

Ngược lại, cũng không mặc nhiên kết luận mọi chuỗi ký tự ngẫu nhiên là dữ liệu cá nhân: phải xem chuỗi đó có gắn với người hoặc có thể được liên kết hợp lý với người nào trong bối cảnh sử dụng không.

## 3. Nhận diện trực tiếp và gián tiếp

| Loại dấu hiệu | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| **Định danh trực tiếp** | Họ tên kết hợp thông tin phân biệt, email cá nhân, số điện thoại cá nhân, số giấy tờ, ảnh nhận diện rõ khuôn mặt. | Một trường riêng lẻ có đủ phân biệt một người chưa; dữ liệu có thuộc nhóm cần bảo vệ đặc biệt không? |
| **Định danh tài khoản** | user_id, learner_id, mã khách hàng, ID đăng ký, tên tài khoản. | Có bảng ánh xạ, hệ thống đăng nhập hoặc đầu mối có khả năng truy về cá nhân không? |
| **Định danh thiết bị và mạng** | Cookie ID, advertising ID, địa chỉ IP, mã thiết bị hoặc session ID. | Có gắn với người dùng hay hộ gia đình, được theo dõi qua thời gian hoặc liên kết với thông tin đăng nhập không? |
| **Dấu hiệu vị trí / thời gian / hành vi** | Vị trí chính xác, lịch sử di chuyển, giờ truy cập, tổ hợp các sự kiện học tập hiếm gặp. | Khi kết hợp nhiều trường có thể phân biệt, tìm lại hoặc suy ra danh tính một người không? |
| **Dấu hiệu sinh trắc** | Khuôn mặt, giọng nói, mẫu vân tay dùng cho nhận dạng; đặc trưng sinh trắc được trích xuất. | Có đang được dùng để xác minh/nhận dạng không; quy định nào điều chỉnh việc xử lý? |
| **Thông tin tạo ra từ mô hình** | Điểm rủi ro bỏ học, nhóm sở thích, hồ sơ dự đoán mức độ tập trung gắn với tài khoản. | Kết quả có đang mô tả hoặc ảnh hưởng đến một người cụ thể không? |

**Trực tiếp** và **gián tiếp** mô tả cách liên kết thông tin với cá nhân, không phải hai mức độ “có được bảo vệ” hay “không cần bảo vệ”. Dữ liệu gián tiếp vẫn có thể là dữ liệu cá nhân và vẫn cần nguyên tắc xử lý phù hợp.

### Tình huống: một mã học viên

Giả sử hệ thống ghi:

~~~json
{
  "learner_id": "LRN-82F4",
  "course_id": "PRIV-101",
  "completed": true,
  "last_access": "2026-11-12T09:20:00Z"
}
~~~

Nếu hệ thống quản lý tài khoản có bản ghi nối **LRN-82F4** với học viên An, toàn bộ bản ghi tiến độ trên có liên quan đến một cá nhân đã có thể xác định. Việc không gửi họ tên sang dịch vụ học tập là một biện pháp giảm rủi ro hữu ích, nhưng không khiến lịch sử học tự động thành dữ liệu ẩn danh.

Thậm chí khi bảng ánh xạ nằm ở một dịch vụ khác, cần xem ai có khả năng ghép dữ liệu, quy trình ghép và các nguồn đối chiếu khác. Việc định danh là vấn đề **quan hệ giữa dữ liệu, cá nhân và bối cảnh**, không phải thuộc tính cố định của mỗi cột.

## 4. Ví dụ phân loại trong sản phẩm và hạ tầng

| Thông tin | Đánh giá ban đầu | Lý do |
|---|---|---|
| Địa chỉ email riêng của học viên | **Dữ liệu cá nhân** | Gắn trực tiếp hoặc giúp liên hệ/xác định cá nhân. |
| Họ và tên đầy đủ kèm mã sinh viên | **Dữ liệu cá nhân** | Xác định hoặc giúp xác định người cụ thể. |
| Điểm bài kiểm tra gắn với learner_id | **Dữ liệu cá nhân** | Mô tả học viên có thể nhận diện qua tài khoản. |
| Địa chỉ IP lưu cùng timestamp và user_id | **Dữ liệu cá nhân** | Có khả năng liên hệ hoạt động với người dùng. |
| Cookie ID cố định trên trình duyệt | **Cần đánh giá như dữ liệu cá nhân** nếu cho phép theo dõi hoặc liên kết hành vi với người dùng | Không có họ tên vẫn có thể phân biệt và liên kết một người theo thời gian. |
| Nội dung một ticket hỗ trợ | **Có thể chứa dữ liệu cá nhân** | Có email, tình huống cá nhân, tệp đính kèm hoặc thông tin người khác. |
| Ảnh chụp màn hình giao diện chứa tên người dùng | **Dữ liệu cá nhân** đối với phần có thể liên kết đến cá nhân | File ảnh và cả bản sao trong công cụ quản lý lỗi cần kiểm soát. |
| Tên giảng viên công khai trên website | **Có thể là dữ liệu cá nhân** | Đã công khai không làm mất mối liên hệ với cá nhân. |
| Email chung \`support@example.org\` không gắn cá nhân | **Không nhất thiết là dữ liệu cá nhân** | Xem hộp thư thực tế có đại diện cho hoặc bị liên kết với người cụ thể không. |
| Tên doanh nghiệp và mã số doanh nghiệp | **Không mặc nhiên là dữ liệu cá nhân** | Thông tin về pháp nhân; nhưng dữ liệu cá nhân của người đại diện, chủ sở hữu có thể xuất hiện kèm theo. |
| Số lượng người hoàn thành khóa A: 1.284 | **Thường là thống kê tổng hợp** | Chưa nhận diện cá nhân nếu không có cách liên kết hợp lý với họ. |
| Số người đỗ lớp đặc biệt gồm đúng một học viên | **Có nguy cơ là dữ liệu cá nhân** | Bối cảnh lớp có thể tiết lộ kết quả của cá nhân duy nhất. |
| Cấu hình máy chủ \`max_connections=200\` | **Thông thường không phải dữ liệu cá nhân** | Mô tả hệ thống, chưa gắn với người cụ thể. |
| Văn bản phản hồi học viên, đã bỏ tên nhưng còn chi tiết nghề nghiệp và sự kiện hiếm | **Có thể vẫn là dữ liệu cá nhân** | Có nguy cơ tái nhận diện từ các dấu hiệu nội dung. |

Trong thực hành kiểm kê, không nên đánh giá một nhóm trường chỉ dựa vào tên cột. Cần xem **giá trị thực tế**, **dữ liệu đi kèm**, **ngữ cảnh nghiệp vụ**, **khả năng liên kết** và **người có quyền truy cập**.

## 5. Dữ liệu cá nhân cơ bản và dữ liệu cần bảo vệ tăng cường

Khái niệm **dữ liệu cá nhân** trả lời câu hỏi “có liên quan đến một người đã hoặc có thể nhận diện không?”. Việc phân nhóm theo **mức độ nhạy cảm** trả lời thêm câu hỏi “nếu sử dụng sai hoặc bị lộ, thông tin có thể gây tổn hại đáng kể như thế nào và phải tuân thủ nghĩa vụ bổ sung nào?”.

Các nhóm thường cần xem xét kỹ hơn, tùy pháp luật áp dụng, bao gồm:

- Dữ liệu sức khỏe, bệnh án hoặc thông tin khuyết tật.
- Dữ liệu sinh trắc dùng để nhận dạng duy nhất một người.
- Dữ liệu tài chính, tài khoản hoặc lịch sử giao dịch trong những trường hợp được điều chỉnh.
- Thông tin đời sống riêng tư, niềm tin, quan điểm hoặc những thuộc tính được pháp luật phân loại là nhạy cảm.
- Dữ liệu vị trí chính xác hoặc lịch sử di chuyển chi tiết.
- Dữ liệu về trẻ em hoặc các nhóm dễ bị tổn thương, vốn có thể yêu cầu bảo vệ và cơ chế đồng ý/đại diện đặc thù.

Danh sách trên là **những nhóm cần rà soát**, không phải danh mục pháp lý đóng áp dụng cho tất cả khu vực. Một trường “ngày sinh” hoặc “địa chỉ IP” có thể có yêu cầu khác nhau theo ngữ cảnh; sự nhạy cảm đôi khi xuất hiện khi **kết hợp** nhiều trường hoặc khi suy luận ra đặc điểm riêng tư.

**Ví dụ:** tiến độ học một khóa kỹ thuật thường là dữ liệu cá nhân nếu gắn với học viên. Nhưng tên khóa học và mẫu hành vi cũng có thể vô tình tiết lộ thông tin sức khỏe hay một hoàn cảnh riêng tư của người học. Vì vậy, chỉ phân loại dựa vào tiêu đề bảng dữ liệu là chưa đủ.

## 6. Giả danh, ẩn danh, mã hóa và dữ liệu tổng hợp

Những khái niệm này cần được phân biệt khi đánh giá một hệ thống có đang xử lý dữ liệu cá nhân hay không.

| Khái niệm | Ví dụ | Hệ quả đối với việc phân loại |
|---|---|---|
| **Giả danh (pseudonymization)** | Thay email bằng mã học viên và giữ bảng ánh xạ ở hệ thống khác với quyền truy cập giới hạn. | Giảm khả năng nhận diện trực tiếp, nhưng thường **vẫn là dữ liệu cá nhân** vì có thể liên kết trở lại. |
| **Ẩn danh (anonymization)** | Xử lý và đánh giá để không thể nhận diện lại cá nhân bằng những phương tiện có khả năng được sử dụng một cách hợp lý trong bối cảnh. | Nếu thực sự đã ẩn danh đáp ứng tiêu chí áp dụng, dữ liệu kết quả có thể không còn là dữ liệu cá nhân; phải đánh giá cả nguy cơ liên kết và tái nhận diện. |
| **Mã hóa (encryption)** | Mã hóa cơ sở dữ liệu, lưu khóa giải mã ở dịch vụ chuyên dụng. | Bên có khả năng giải mã vẫn xử lý thông tin liên quan đến cá nhân; **mã hóa không đồng nghĩa ẩn danh**. |
| **Băm (hashing)** | Băm email thành một giá trị hex cố định để nối bảng. | Email có tập giá trị dễ đoán hoặc có thể được đối chiếu; **băm đơn thuần không bảo đảm ẩn danh**. |
| **Che bớt dữ liệu (masking)** | Hiển thị \`a***@example.org\` cho nhân viên hỗ trợ. | Hạn chế lộ thông tin trên giao diện; dữ liệu gốc vẫn tồn tại, có thể vẫn nhận diện được người. |
| **Tổng hợp (aggregation)** | Thống kê tỷ lệ hoàn thành theo một nhóm 500 học viên. | Có thể giảm khả năng nhận diện, nhưng cần rà soát nhóm nhỏ, bộ lọc giao nhau và phép suy luận ngược. |

### Thế nào là “ẩn danh đủ tốt”?

Không thể chỉ xóa cột họ tên rồi tuyên bố dữ liệu đã ẩn danh. Cần xem ít nhất ba nguy cơ:

1. **Phân biệt một cá nhân (singling out):** một bản ghi hoặc chuỗi hoạt động có thể được tách ra là của cùng một người không?
2. **Liên kết (linkability):** có thể ghép các bản ghi giữa nhiều tập dữ liệu hoặc với dữ liệu bên ngoài không?
3. **Suy luận (inference):** có thể rút ra thông tin về một người cụ thể, kể cả từ thống kê, không?

Khả năng tái nhận diện phụ thuộc công nghệ, dữ liệu có sẵn, quy mô mẫu và người có thể tiếp cận dữ liệu. Vì vậy việc đánh giá không dừng ở kỹ thuật biến đổi ban đầu; nó có thể cần được xem xét lại khi nguồn dữ liệu, công nghệ hoặc cách chia sẻ thay đổi.

### Ví dụ: báo cáo kết quả học

Nhóm phân tích xuất báo cáo theo phòng ban:

| Phòng ban | Số học viên | Số hoàn thành khóa |
|---|---:|---:|
| A | 128 | 95 |
| B | 1 | 1 |
| C | 76 | 49 |

Dù không có họ tên, dòng phòng ban **B** có thể tiết lộ kết quả của đúng một người nếu người đọc biết nhân sự phòng ban đó. Việc xuất báo cáo tổng hợp không tự đảm bảo ẩn danh. Có thể cân nhắc gộp nhóm, giảm chi tiết, đặt ngưỡng tối thiểu và hạn chế các bộ lọc làm xuất hiện nhóm quá nhỏ, tùy yêu cầu phân tích thực tế.

## 7. Dữ liệu suy luận và dữ liệu tạo mới vẫn có thể là dữ liệu cá nhân

Không phải mọi dữ liệu cá nhân đều do người dùng tự nhập. Hệ thống có thể **quan sát**, **tính toán** hoặc **suy luận** thông tin về một người:

- Từ nhật ký đăng nhập: “người này thường học vào ban đêm”.
- Từ bài làm: “học viên có thể gặp khó khăn với nội dung về bảo mật”.
- Từ mô hình dự đoán: “xác suất bỏ khóa học là 0,82”.
- Từ phản hồi văn bản: “người dùng có biểu hiện bức xúc với dịch vụ”.

Nếu các kết luận này được gắn với một cá nhân đã hoặc có thể nhận diện, chúng thường cần được xem xét như dữ liệu cá nhân. Chúng không thoát khỏi phạm vi bảo vệ chỉ vì là **đầu ra của thuật toán**, khác với dữ liệu đầu vào hoặc có vẻ mang tính ước lượng.

Cần phân biệt thêm:

- **Dữ liệu quan sát:** sự kiện hệ thống ghi nhận, ví dụ thời điểm xem bài giảng.
- **Dữ liệu do người dùng cung cấp:** thông tin hồ sơ, câu trả lời khảo sát.
- **Dữ liệu suy luận:** nhãn, điểm số hoặc dự đoán được rút ra từ thông tin khác.
- **Dữ liệu dẫn xuất:** chỉ số tính toán như số ngày học liên tiếp hay tỷ lệ hoàn thành.

Nguồn gốc khác nhau có thể ảnh hưởng yêu cầu về minh bạch, độ chính xác, thời hạn lưu và quyền của cá nhân, nhưng không tự quyết định dữ liệu có phải là dữ liệu cá nhân hay không.

## 8. Phân loại theo bối cảnh: một trường dữ liệu có thể đổi ý nghĩa

Xét chuỗi \`2026-11-12 09:20\`:

- Trong bản lịch phát hành hệ thống, đó chỉ là một thời điểm.
- Khi nằm trong bản ghi “học viên LRN-82F4 đăng nhập lúc 09:20”, nó trở thành một phần lịch sử hoạt động của cá nhân.
- Khi nằm trong báo cáo “có 130 lượt đăng nhập trong khung 9–10 giờ” và không thể phân biệt người dùng bằng phương tiện hợp lý, nó có thể chỉ còn mang tính thống kê.

Tương tự, tên một doanh nghiệp có thể là thông tin về pháp nhân; nhưng tên, số điện thoại cá nhân và hoạt động của **người đại diện** doanh nghiệp vẫn có thể là dữ liệu cá nhân. Địa chỉ email dùng chung có thể không xác định cá nhân, còn email theo dạng tên người có thể dễ dàng liên kết với người cụ thể.

Việc đánh giá cần xét **toàn bộ luồng xử lý**, không chỉ góc nhìn của một dịch vụ nhỏ. Dịch vụ phân tích chỉ thấy mã giả có thể vẫn tạo hồ sơ cá nhân khi hệ thống vận hành ghép mã giả ấy về tài khoản; bên khác có dữ liệu bổ trợ có thể tái nhận diện dữ liệu từng được coi là “đã bỏ tên”.

~~~mermaid
flowchart TD
    A["Một trường hoặc tập dữ liệu"] --> B{"Có nói về / tác động đến cá nhân?"}
    B -->|"Không"| C["Thường không phải dữ liệu cá nhân trong bối cảnh này"]
    B -->|"Có"| D{"Đã nhận diện một người?"}
    D -->|"Có"| E["Xử lý như dữ liệu cá nhân"]
    D -->|"Chưa"| F{"Có thể nhận diện hợp lý qua liên kết / ngữ cảnh?"}
    F -->|"Có"| E
    F -->|"Chưa có bằng chứng"| G["Đánh giá nguồn phụ trợ, khả năng tái nhận diện và lưu kết quả phân loại"]
    G --> H["Rà soát lại khi bối cảnh thay đổi"]
~~~

Sơ đồ là **quy trình nhận diện sơ bộ**, không thay thế việc đánh giá theo định nghĩa pháp lý cụ thể. Nếu chưa chắc, đừng vội gán “không phải dữ liệu cá nhân” chỉ vì trường dữ liệu trông có vẻ kỹ thuật.

## 9. Hệ quả trực tiếp đối với thiết kế và quản trị dữ liệu

Phân loại đúng dữ liệu cá nhân là bước đầu cho các quyết định xuyên suốt vòng đời:

| Giai đoạn | Cần làm sau khi nhận diện dữ liệu cá nhân | Ví dụ |
|---|---|---|
| **Xác định mục đích** | Mô tả dữ liệu được sử dụng để làm gì, căn cứ xử lý theo quy định áp dụng. | Thu email cho tài khoản khác với dùng email gửi tin tiếp thị. |
| **Thiết kế (Privacy by Design)** | Đánh giá sự cần thiết và các lựa chọn ít xâm phạm trước khi thiết kế schema/API. | Chỉ lưu tiến độ theo mã học viên, không thêm ngày sinh nếu tính năng không cần. |
| **Mặc định (Privacy by Default)** | Giới hạn phạm vi truy cập và chia sẻ từ đầu. | Không công khai điểm số cá nhân trên bảng xếp hạng mặc định. |
| **Thu thập / thông báo** | Giảm tối đa trường cần lấy và giải thích hoạt động xử lý một cách dễ hiểu. | Thông báo nhật ký hành vi được dùng cho gợi ý khóa học nếu có xử lý tương ứng. |
| **Lưu trữ / sử dụng** | Áp dụng phân quyền, bảo mật, chất lượng dữ liệu, ghi nhận hoạt động cần thiết. | Chỉ nhân sự đúng nhiệm vụ mới xem lịch sử học gắn với danh tính. |
| **Chia sẻ** | Xác định bên nhận, vai trò, hợp đồng/chỉ dẫn phù hợp, điều kiện chuyển dữ liệu và thông tin người dùng cần biết. | Nhà cung cấp phân tích chỉ nhận các trường cần cho mục đích đã xác định. |
| **Lưu giữ / xóa** | Ấn định thời hạn hoặc tiêu chí thời hạn; quản lý bản sao, xóa hay xử lý dữ liệu khi phù hợp. | Có quy tắc hết hạn cho log truy cập và bản sao trên kho phân tích. |
| **Quyền của chủ thể** | Có khả năng tìm, sửa, xuất, hạn chế hoặc xóa dữ liệu thuộc phạm vi yêu cầu hợp lệ. | Khi học viên yêu cầu xem dữ liệu, phải tra cả lịch sử học và hồ sơ gợi ý tương ứng. |
| **Đánh giá tác động** | Xác định rủi ro đối với cá nhân, xem nhu cầu thực hiện PIA/DPIA theo tính chất xử lý và pháp luật. | Gợi ý học tập thông thường khác với mô hình dùng dữ liệu sức khỏe để phân loại người học. |

### Bản đồ dữ liệu là công cụ thiết yếu

Một danh mục dữ liệu cá nhân trong hệ thống nên ghi được: **tên dữ liệu**, **mục đích**, **nguồn thu**, **đối tượng liên quan**, **khả năng định danh**, **mức độ nhạy cảm theo khung áp dụng**, **nơi lưu**, **bên truy cập/nhận**, **thời hạn lưu**, **quy trình xóa** và **đầu mối phụ trách**.

Ví dụ một mô tả tối giản, chỉ để minh họa cấu trúc:

~~~yaml
data_element: learner_progress
subject: learner
personal_data: true
identification: indirect_via_learner_id
purpose: track_course_completion
fields:
  - learner_id
  - course_id
  - completion_status
controls:
  - role_based_access
  - separation_of_identity_mapping
  - retention_review
notes: "Xác định căn cứ xử lý, thời hạn và nghĩa vụ thực tế theo quy định áp dụng."
~~~

Các tên khóa và giá trị ở đây là ví dụ kỹ thuật, **không phải một schema tuân thủ pháp luật**. Không nên sao chép như cấu hình sản xuất khi chưa xác định chính sách và các quyết định kiểm soát cụ thể.

## 10. Những nhầm lẫn phổ biến

**“Không có họ tên là đã ẩn danh.”** Sai. Mã tài khoản, tổ hợp địa điểm-thời gian, cookie và các dấu hiệu hành vi vẫn có thể định danh gián tiếp.

**“Thông tin công khai không phải dữ liệu cá nhân.”** Sai. Một người có thể công khai danh tính, nhưng dữ liệu về họ vẫn liên quan đến họ; tính công khai không tự tạo quyền sử dụng vô hạn.

**“Dữ liệu do AI suy ra không phải dữ liệu cá nhân vì người dùng chưa cung cấp.”** Sai. Nếu kết quả dự đoán nói về một học viên có thể nhận diện, kết quả đó vẫn có thể là dữ liệu cá nhân.

**“Mã hóa hoặc băm là biến dữ liệu thành ẩn danh.”** Sai. Mã hóa còn giải mã được; băm các giá trị dễ đoán có thể bị đối chiếu; giả danh có thể nối lại với danh tính.

**“Mọi dữ liệu cá nhân đều nhạy cảm như nhau.”** Sai. Mức độ rủi ro và phân loại theo luật có thể khác, nhưng dữ liệu ít nhạy cảm hơn vẫn cần được xử lý đúng mục đích và có biện pháp tương ứng.

**“Dữ liệu thống kê luôn là vô danh.”** Sai. Báo cáo có nhóm quá nhỏ hoặc nhiều chiều lọc có thể để lộ dữ liệu của một người.

**“Bên cung cấp dịch vụ chỉ thấy mã người dùng nên hoàn toàn không xử lý dữ liệu cá nhân.”** Chưa chắc. Phải xem khả năng liên kết, vai trò, chỉ dẫn và toàn bộ bối cảnh hệ thống.

**“Nếu thu thập được bằng kỹ thuật thì có thể sử dụng cho mọi mục đích.”** Sai. Việc phân loại dữ liệu là bước đầu; sử dụng hợp lệ còn đòi hỏi mục đích rõ ràng, căn cứ xử lý, minh bạch và các nghĩa vụ liên quan.

## 11. Tình huống thực hành có lời giải

Nền tảng học trực tuyến muốn gửi gợi ý học tập theo nhu cầu của từng học viên. Nhóm dữ liệu đang xem năm nguồn:

1. Bảng \`users\` có email, tên và mã học viên.
2. Bảng \`lesson_events\` chỉ có mã học viên, bài học, timestamp và trạng thái hoàn thành.
3. Log HTTP có địa chỉ IP, user agent, đường dẫn bài học, timestamp; một số log có session ID.
4. Báo cáo toàn hệ thống “12.400 lượt hoàn thành bài học trong tháng”.
5. Báo cáo một lớp học chỉ có đúng một người đạt chứng chỉ.

**Câu hỏi A — Nguồn nào chứa hoặc có nguy cơ chứa dữ liệu cá nhân?**

- **(1): Có.** Dữ liệu gắn với học viên, có định danh trực tiếp.
- **(2): Có.** Mã học viên có thể được nối với bảng \`users\`, và lịch sử tiến độ mô tả một người cụ thể.
- **(3): Có thể có, cần xử lý thận trọng như dữ liệu cá nhân trong bối cảnh liên kết.** Session ID, IP, timestamp và đường dẫn có thể giúp phân biệt hoặc xác định hành vi của học viên khi kết hợp với dữ liệu đăng nhập.
- **(4): Có thể chỉ là thống kê tổng hợp.** Nếu không có khả năng nhận diện hợp lý qua thông tin khác, báo cáo này có thể không còn là dữ liệu cá nhân.
- **(5): Có nguy cơ tiết lộ dữ liệu cá nhân.** Người biết danh sách lớp có thể suy ra kết quả của cá nhân duy nhất.

**Câu hỏi B — Chỉ đổi mã học viên trong nguồn (2) thành chuỗi ngẫu nhiên thì đã ẩn danh chưa?**

**Chưa đủ.** Nếu còn bảng ánh xạ hoặc có thể nối bản ghi với tài khoản, đó có thể chỉ là **giả danh**. Phải kiểm tra khả năng liên kết và tái nhận diện trong bối cảnh của cả hệ thống.

**Câu hỏi C — Có nên đưa cả (1), (2), (3), (4), (5) sang dịch vụ gợi ý không?**

**Không mặc nhiên.** Trước hết cần xác định mục đích chính xác. Với gợi ý dựa trên tiến độ, có thể chỉ cần mã học viên và dữ liệu học phù hợp từ (2), tùy thiết kế; email, toàn bộ log HTTP và kết quả lớp rất nhỏ chưa chắc cần thiết. Cần xác định căn cứ xử lý, thông báo, cách chia sẻ, thời hạn lưu và kiểm soát truy cập trước khi triển khai.

**Câu hỏi D — Nếu dịch vụ gợi ý tạo điểm “nguy cơ bỏ học”, điểm này là dữ liệu gì?**

Đó là **dữ liệu suy luận**; khi gắn với một học viên có thể nhận diện, nó có thể là **dữ liệu cá nhân**. Nhóm sản phẩm cần xem rủi ro sai lệch, quyền của người học, mức minh bạch và việc dùng điểm số trong quyết định.

## 12. Danh sách tự kiểm khi phân loại một tập dữ liệu

Trước khi kết luận, người phụ trách có thể tự kiểm:

- [ ] Tập dữ liệu có mô tả, đánh giá, theo dõi hoặc ảnh hưởng đến **một cá nhân** không?
- [ ] Có trường nhận diện trực tiếp hoặc ID có thể gắn với tài khoản, thiết bị, phiên truy cập không?
- [ ] Có hệ thống khác, bảng ánh xạ, người quản trị hoặc nguồn dữ liệu phụ trợ có thể nối về cá nhân không?
- [ ] Có nguy cơ suy ra cá nhân từ tổ hợp thuộc tính hiếm, dấu thời gian, vị trí hoặc nhóm thống kê quá nhỏ không?
- [ ] Đã phân biệt dữ liệu **giả danh**, **mã hóa**, **băm**, **tổng hợp** với dữ liệu **thực sự ẩn danh** chưa?
- [ ] Đã xác định mức nhạy cảm và nghĩa vụ đặc thù theo quy định áp dụng chưa?
- [ ] Đã ghi mục đích, sự cần thiết, các bên nhận, thời hạn lưu và cơ chế xử lý quyền của chủ thể dữ liệu chưa?
- [ ] Đã có người chịu trách nhiệm rà soát phân loại khi thêm dữ liệu, tính năng hoặc đối tác mới chưa?

**Điểm cần nhớ:** Định nghĩa dữ liệu cá nhân không bị giới hạn bởi một danh sách trường như họ tên, email hay số điện thoại. Một thông tin thuộc phạm vi này khi nó liên quan đến **cá nhân đã được nhận diện hoặc có thể nhận diện hợp lý trong bối cảnh xử lý**. Nhận diện đúng là tiền đề để thực hiện giảm thiểu thu thập, Privacy by Design, minh bạch, quản lý chia sẻ, lưu giữ, xóa dữ liệu và bảo vệ quyền của chủ thể dữ liệu một cách nhất quán.
