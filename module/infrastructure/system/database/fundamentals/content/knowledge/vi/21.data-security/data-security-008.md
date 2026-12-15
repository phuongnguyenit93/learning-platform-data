# Dữ liệu nhạy cảm, che dữ liệu và môi trường kiểm thử

Một nhóm phát triển cần bản sao dữ liệu để tái hiện lỗi truy vấn, kiểm tra migration và đo hiệu năng. Database sản xuất có tên, email, số điện thoại, địa chỉ và lịch sử giao dịch thật. Nếu sao chép nguyên trạng sang máy tính cá nhân hoặc môi trường kiểm thử, nhiều người và nhiều hệ thống phụ trợ có thể tiếp cận dữ liệu mà không cần quyền truy cập sản xuất.

Làm sao giữ được cấu trúc, quan hệ và đặc điểm dữ liệu đủ để kiểm thử, đồng thời giảm nguy cơ tiết lộ thông tin của khách hàng, nhân viên hoặc đối tác?

**Che dữ liệu (data masking)** là tập hợp kỹ thuật thay thế, biến đổi, ẩn hoặc giới hạn dữ liệu nhạy cảm để giảm khả năng nhận diện hoặc khai thác thông tin trong một ngữ cảnh cụ thể. Bài học này thuộc chương **Bảo mật dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung kết nối thiết kế bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch và vận hành cơ sở dữ liệu.

Sau bài này, người học có thể:

1. Nhận diện dữ liệu nhạy cảm và phân loại dữ liệu theo mức độ rủi ro.
2. Phân biệt masking, anonymization, pseudonymization, tokenization, encryption và dữ liệu tổng hợp.
3. Thiết kế quy trình tạo bản sao dữ liệu kiểm thử có kiểm soát, giữ quan hệ khóa và chất lượng dữ liệu.
4. Chọn kỹ thuật che phù hợp với mục đích kiểm thử và rủi ro tái nhận diện.
5. Bảo vệ dữ liệu trong database test, log, bản xuất, backup, pipeline CI/CD và công cụ phân tích.

Các ví dụ SQL chính sử dụng **PostgreSQL**. Một số khái niệm áp dụng rộng, nhưng chức năng masking, quyền metadata, mã hóa và cú pháp cụ thể khác nhau giữa các DBMS và phiên bản.

## 1. Dữ liệu nhạy cảm là gì?

Dữ liệu nhạy cảm là dữ liệu cần được bảo vệ vì nếu bị truy cập, tiết lộ, thay đổi hoặc sử dụng sai mục đích có thể gây hại cho cá nhân, tổ chức hoặc hệ thống. Mức độ nhạy cảm phụ thuộc vào nội dung, khả năng liên kết với nguồn khác, bối cảnh sử dụng và quy định áp dụng.

Ví dụ trong một hệ thống bán hàng:

| Nhóm dữ liệu | Ví dụ | Rủi ro nếu lộ |
| --- | --- | --- |
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ. | Nhận diện hoặc liên hệ trực tiếp một người. |
| Định danh gián tiếp | Ngày sinh, mã bưu chính, giới tính, địa điểm, nghề nghiệp. | Kết hợp nhiều thuộc tính để nhận diện một người. |
| Dữ liệu tài chính | Số tài khoản, lịch sử thanh toán, số dư, hóa đơn. | Gian lận, lừa đảo hoặc tiết lộ tình hình tài chính. |
| Dữ liệu xác thực | Mật khẩu, password hash, token phiên, API key. | Chiếm quyền truy cập hoặc mở rộng xâm nhập. |
| Dữ liệu sức khỏe | Chẩn đoán, đơn thuốc, kết quả xét nghiệm. | Tiết lộ thông tin riêng tư và gây phân biệt đối xử. |
| Dữ liệu hành vi | Lịch sử mua hàng, tìm kiếm, vị trí, hoạt động. | Suy luận sở thích, thói quen hoặc danh tính. |
| Dữ liệu tổ chức | Hợp đồng, giá nội bộ, kế hoạch kinh doanh, dữ liệu nhân sự. | Lộ bí mật thương mại hoặc ảnh hưởng hoạt động. |

**Không chỉ cột có tên như `email` hoặc `phone` mới nhạy cảm.** Một tập hợp các thuộc tính tưởng như vô hại có thể nhận diện một người khi kết hợp với dữ liệu công khai hoặc nguồn dữ liệu khác.

### 1.1. Định danh trực tiếp và gián tiếp

- **Định danh trực tiếp (direct identifier):** thuộc tính có thể nhận diện một người tương đối trực tiếp, ví dụ email cá nhân hoặc số điện thoại.
- **Định danh gián tiếp (quasi-identifier):** thuộc tính có thể nhận diện khi kết hợp với thuộc tính khác, ví dụ năm sinh, khu vực và nghề nghiệp.

Ví dụ, chỉ biết một người sống ở thành phố lớn chưa đủ nhận diện. Nhưng kết hợp ngày sinh chính xác, phường cư trú, chức danh hiếm và thời điểm giao dịch có thể thu hẹp tới một người.

### 1.2. Phân loại dữ liệu trước khi che

Một quy trình thực tế cần phân loại cả **cột, bảng, tệp và nội dung tự do**:

| Mức phân loại gợi ý | Ví dụ | Cách xử lý thường cân nhắc |
| --- | --- | --- |
| Công khai | Danh mục sản phẩm đã công bố. | Có thể dùng trong test nếu không chứa thông tin nội bộ khác. |
| Nội bộ | Mã cấu hình, thống kê vận hành. | Giới hạn người dùng và môi trường; đánh giá trước khi xuất. |
| Bảo mật | Giá hợp đồng, dữ liệu đối tác. | Chỉ cấp theo nhu cầu; dùng dữ liệu giả hoặc che khi kiểm thử. |
| Nhạy cảm cao | Định danh cá nhân, tài chính, sức khỏe, thông tin xác thực. | Ưu tiên dữ liệu tổng hợp/giả; nếu cần dữ liệu thật đã che thì áp dụng quy trình nghiêm ngặt và kiểm chứng. |

Đây là mô hình phân loại minh họa, không thay thế chính sách phân loại dữ liệu của tổ chức hoặc nghĩa vụ pháp lý tại nơi hoạt động.

## 2. Vì sao môi trường kiểm thử cũng cần bảo vệ?

Môi trường test, development, staging, demo và analytics thường có nhiều người truy cập hơn môi trường production. Công cụ debug, log SQL, file dump, notebook, CI artifact và bản sao trên máy lập trình viên có thể mở rộng phạm vi tiếp xúc với dữ liệu.

Một bản sao dữ liệu sản xuất có thể tiếp tục nhạy cảm **dù đã rời khỏi máy chủ production**. Đổi tên database từ `prod` thành `test` không làm giảm độ nhạy cảm của dữ liệu bên trong.

### 2.1. Những đường rò rỉ thường bị bỏ sót

- Bản dump SQL được tải về máy cá nhân.
- File CSV/Excel xuất từ giao diện quản trị.
- Log ứng dụng ghi request/response hoặc câu SQL có giá trị thật.
- Ảnh chụp màn hình chứa tên, email, địa chỉ hoặc token.
- CI/CD artifact giữ database snapshot hoặc file fixture.
- Backup của môi trường staging được lưu lâu hơn dự kiến.
- Dữ liệu gửi cho nhà cung cấp kiểm thử, tư vấn hoặc công cụ SaaS.
- Bản sao trong data warehouse, notebook, cache và công cụ BI.

### 2.2. Rủi ro không chỉ là “người ngoài xâm nhập”

Một người có tài khoản hợp lệ trong môi trường test vẫn có thể không có lý do nghiệp vụ để xem dữ liệu khách hàng thật. Nguy cơ có thể đến từ:

- Phân quyền rộng hơn cần thiết.
- Máy trạm thiếu kiểm soát hoặc bị chia sẻ.
- Môi trường test có bảo mật mạng yếu hơn production.
- Dữ liệu tồn tại lâu, không có chủ sở hữu hoặc lịch xóa.
- Bản sao bị chia sẻ qua email/chat hoặc dịch vụ bên ngoài.
- Nhà phát triển vô tình đưa dữ liệu thật vào fixture, unit test hoặc ví dụ tài liệu.

**Nguyên tắc:** môi trường ít quan trọng hơn về tính sẵn sàng không có nghĩa được phép hạ thấp bảo vệ dữ liệu.

## 3. Phân biệt masking, anonymization, pseudonymization, tokenization và encryption

Các thuật ngữ này có liên quan nhưng không đồng nghĩa. Chọn sai kỹ thuật có thể tạo cảm giác an toàn trong khi dữ liệu vẫn có thể liên kết hoặc khôi phục.

| Kỹ thuật | Cách hoạt động | Có thể khôi phục/liên kết? | Mục tiêu điển hình |
| --- | --- | --- | --- |
| **Data masking** | Thay thế, che, biến đổi hoặc giới hạn giá trị hiển thị/sử dụng. | Tùy phương pháp; có thể không thể hoặc có thể ánh xạ ngược. | Tạo dữ liệu ít nhạy cảm cho test/demo hoặc giới hạn hiển thị. |
| **Anonymization** | Biến đổi dữ liệu để cá nhân không còn có thể được nhận diện bằng phương tiện hợp lý trong bối cảnh xét đến. | Không nên còn khả năng tái nhận diện hợp lý; đánh giá rủi ro vẫn cần thiết. | Phân tích/chia sẻ dữ liệu khi đã giảm rủi ro nhận diện đủ mức. |
| **Pseudonymization** | Thay định danh bằng mã giả; có thể liên kết lại qua bảng ánh xạ hoặc thông tin bổ sung. | Có, nếu còn khóa/bảng ánh xạ hoặc dữ liệu bổ trợ. | Giảm lộ danh tính trong xử lý có kiểm soát. |
| **Tokenization** | Thay giá trị bằng token; hệ thống token vault hoặc cơ chế ánh xạ quản lý liên kết. | Thường có thể tra ngược qua hệ thống token được bảo vệ. | Giảm việc lưu/hiển thị giá trị gốc ở nhiều hệ thống. |
| **Encryption** | Biến đổi bằng thuật toán mật mã và khóa để người không có khóa không đọc được. | Có thể giải mã khi có khóa phù hợp. | Bảo vệ tính bí mật khi lưu trữ/truyền tải. |
| **Redaction** | Xóa hoặc che phần nội dung cụ thể, ví dụ chỉ giữ bốn số cuối. | Phần đã xóa có thể không khôi phục từ bản đã xử lý; phần còn lại vẫn có thể nhận diện. | Hiển thị tối thiểu hoặc loại bỏ trường không cần thiết. |
| **Synthetic data** | Tạo dữ liệu mới theo quy tắc hoặc mô hình, không sao chép trực tiếp bản ghi cá nhân thật. | Không cần bảng ánh xạ với người thật nếu tạo đúng cách; mô hình vẫn có thể rò rỉ nếu học thuộc dữ liệu. | Kiểm thử, demo, phát triển và thử nghiệm tải. |

### 3.1. Masking không tự động có nghĩa là anonymization

Ví dụ thay email `lan.nguyen@example.com` thành `user-001@example.test` là masking. Nếu một bảng riêng lưu `user-001` tương ứng với người thật, dữ liệu đã được pseudonymize chứ chưa được anonymize.

Ngay cả khi xóa bảng ánh xạ, các trường như ngày sinh chính xác, địa chỉ, giao dịch hiếm và thời điểm có thể giúp liên kết lại với nguồn khác. Cần đánh giá **toàn bộ bản ghi và bối cảnh chia sẻ**, không chỉ cột định danh trực tiếp.

### 3.2. Pseudonymization vẫn cần bảo vệ như dữ liệu nhạy cảm

Mã giả có thể duy trì khả năng liên kết bản ghi qua nhiều bảng hoặc nhiều lần chạy. Khả năng liên kết đó rất hữu ích cho kiểm thử, nhưng cũng có nghĩa người có quyền truy cập đủ rộng có thể suy luận hành vi của cùng một người.

Hãy giới hạn:

- Ai được truy cập bảng ánh xạ hoặc token vault.
- Ai có thể kết hợp dữ liệu giả với nguồn nhận diện.
- Mục đích và thời hạn sử dụng mã giả.
- Việc xuất mã giả sang môi trường khác.

## 4. Nguyên tắc chọn cách che dữ liệu

Trước khi viết SQL hoặc chọn công cụ masking, hãy trả lời các câu hỏi:

1. **Mục đích kiểm thử là gì?** Kiểm tra giao diện, quy tắc nghiệp vụ, migration, báo cáo hay hiệu năng?
2. **Trường nào thật sự cần?** Có thể bỏ cột hoặc dùng dữ liệu tổng hợp thay vì sao chép không?
3. **Quan hệ nào phải giữ?** PK/FK, unique, phân bố, thứ tự thời gian, nhóm khách hàng hoặc trạng thái giao dịch.
4. **Mức độ liên kết cần thiết?** Có cần cùng một khách luôn có cùng mã giả giữa các bảng/lần chạy không?
5. **Ai sẽ truy cập?** Developer, QA, nhà cung cấp, CI runner, analyst hay người dùng demo?
6. **Bản sao tồn tại bao lâu?** Có lịch hết hạn, xóa và xác nhận xóa không?
7. **Dữ liệu còn khả năng tái nhận diện không?** Có quasi-identifier hoặc nguồn đối chiếu không?
8. **Cách xử lý có thể lặp lại và kiểm tra được không?** Có log phiên bản quy tắc, kiểm tra ràng buộc và bằng chứng phê duyệt không?

### 4.1. Data minimization

Chỉ đưa vào môi trường test dữ liệu cần thiết cho mục tiêu kiểm thử. Ví dụ:

- Test giao diện danh sách khách hàng có thể chỉ cần tên giả, email giả, trạng thái và mã giả.
- Test tính tiền có thể cần số lượng, đơn giá, thuế, giảm giá và trạng thái; không cần tên thật, địa chỉ nhà hoặc số điện thoại.
- Test tích hợp gửi email có thể dùng mailbox sandbox hoặc domain không gửi tới người thật.
- Test quyền truy cập có thể dùng tài khoản giả với vai trò tương ứng, không cần bản sao mật khẩu/token production.

**Loại bỏ trường không cần thường an toàn và đơn giản hơn việc giữ lại rồi cố che chúng.**

### 4.2. Giữ đúng tính chất cần kiểm thử

Che dữ liệu không được làm mất các đặc tính quan trọng:

| Mục tiêu test | Đặc tính cần giữ |
| --- | --- |
| Ràng buộc quan hệ | PK/FK hợp lệ, cardinality và quan hệ cha-con. |
| Kiểm tra email | Định dạng hợp lệ, duy nhất nếu nghiệp vụ yêu cầu, domain sandbox. |
| Kiểm tra tìm kiếm | Tiền tố, độ dài, ký tự Unicode, dấu và quy tắc chuẩn hóa. |
| Kiểm tra phân quyền | Vai trò, quyền, tenant và phạm vi hàng. |
| Kiểm thử báo cáo | Phân bố, nhóm, ngoại lệ, thời gian và các tổng hợp cần thiết. |
| Kiểm thử tải | Số lượng hàng, độ lệch phân bố, kích thước bản ghi và tính nóng của dữ liệu. |

Nếu mọi số điện thoại được thay bằng cùng một chuỗi, một kiểm thử `UNIQUE(phone)` có thể thất bại dù dữ liệu production hợp lệ. Nếu mọi đơn hàng được đặt cùng một ngày, báo cáo theo tháng không còn đại diện.

## 5. Các phương pháp che dữ liệu phổ biến

### 5.1. Thay thế bằng giá trị tổng hợp

Thay tên, email, số điện thoại hoặc địa chỉ bằng giá trị được tạo cho test:

| Trước xử lý (ví dụ giả lập) | Sau xử lý |
| --- | --- |
| Nguyễn An | Test User 001 |
| an@example.com | user-001@example.test |
| 0901234567 | TEST-PHONE-000001 |
| 12 Đường A, Quận B | Test Address 001 |

Nên dùng domain dành cho ví dụ/test như `example.test` hoặc domain sandbox do tổ chức quản lý. Không tạo email/số điện thoại ngẫu nhiên có khả năng trỏ tới người thật.

### 5.2. Generalization — giảm độ chi tiết

Thay giá trị chính xác bằng nhóm rộng hơn:

- Ngày sinh chính xác → năm sinh hoặc nhóm tuổi.
- Địa chỉ cụ thể → quận, tỉnh hoặc vùng.
- Thu nhập chính xác → khoảng thu nhập.
- Thời gian đến giây → ngày hoặc tháng.

Generalization giữ một phần giá trị phân tích nhưng có thể làm giảm độ chính xác. Nhóm quá rộng có thể khiến test nghiệp vụ theo ngày/tuổi không còn phù hợp.

### 5.3. Suppression — bỏ trường hoặc bản ghi

Xóa hẳn cột không cần, đặt `NULL` cho trường tùy chọn hoặc loại các bản ghi không cần thiết. Suppression đơn giản nhưng có thể ảnh hưởng:

- Ràng buộc `NOT NULL`.
- Khóa duy nhất.
- Quy tắc nghiệp vụ bắt buộc.
- Kết quả thống kê và độ phủ trường hợp biên.

Không đặt `NULL` một cách máy móc nếu ứng dụng production không cho phép `NULL`; hãy thay bằng giá trị tổng hợp hợp lệ khi cần giữ schema.

### 5.4. Shuffling — hoán đổi giá trị

Hoán đổi giá trị giữa các hàng, ví dụ phân phối lại tên hoặc mã vùng. Shuffling có thể giữ phân bố tổng thể nhưng làm mất quan hệ giữa các thuộc tính của cùng một người.

Nếu chỉ hoán đổi email mà giữ nguyên địa chỉ, ngày sinh và lịch sử giao dịch, tổ hợp thuộc tính vẫn có thể nhận diện người thật. Shuffling không tự động bảo đảm anonymization.

### 5.5. Date shifting — dịch chuyển ngày

Dịch toàn bộ ngày theo một khoảng cố định hoặc dịch theo từng thực thể để giảm khả năng liên kết thời gian:

- Dịch cùng một số ngày cho toàn bộ dữ liệu giúp giữ khoảng cách thời gian giữa các sự kiện.
- Dịch riêng theo từng khách giúp giảm liên kết giữa khách, nhưng có thể làm mất thứ tự thời gian giữa các khách.
- Dịch theo bội số của bảy ngày có thể giữ thứ trong tuần.

Nếu báo cáo cần so sánh theo mùa, ngày lễ hoặc thời điểm pháp lý, date shifting có thể làm sai kết luận. Ngày giờ cũng có thể là quasi-identifier khi kết hợp với sự kiện công khai.

### 5.6. Bucketing và perturbation

- **Bucketing:** làm tròn hoặc gom số tiền vào khoảng, ví dụ 1.234.567 đồng thành nhóm 1,2–1,3 triệu.
- **Perturbation:** thêm nhiễu có kiểm soát vào giá trị số hoặc thời gian.

Các kỹ thuật này có thể giữ xu hướng thống kê nhưng làm thay đổi giá trị từng bản ghi. Với kiểm thử kế toán, tính tiền hoặc đối soát, cần dữ liệu tổng hợp có kết quả kỳ vọng xác định thay vì thêm nhiễu tùy tiện.

## 6. Quy trình che tĩnh cho bản sao kiểm thử

**Static data masking** biến đổi dữ liệu trong một bản sao/staging được kiểm soát rồi tạo ra dataset đã che để đưa sang môi trường test. Đây là lựa chọn thường gặp khi developer và QA cần bộ dữ liệu ổn định trong thời gian dài.

```mermaid
flowchart TD
    A["Phê duyệt mục đích và phạm vi"] --> B["Phân loại trường nhạy cảm"]
    B --> C["Trích xuất vào staging bị giới hạn"]
    C --> D["Áp dụng quy tắc masking"]
    D --> E["Kiểm tra chất lượng và rủi ro tái nhận diện"]
    E --> F{"Kiểm tra đạt?"}
    F -->|Không| D
    F -->|Có| G["Xuất dataset đã che"]
    G --> H["Nạp vào môi trường test"]
    H --> I["Giới hạn truy cập và thời hạn"]
    I --> J["Xóa staging, mapping và bản tạm theo chính sách"]
```

### 6.1. Các bước vận hành

1. **Xác định chủ sở hữu và phê duyệt:** ghi rõ mục đích, môi trường nhận, người truy cập và thời hạn.
2. **Lập danh mục dữ liệu:** bảng/cột, định danh trực tiếp, quasi-identifier, nội dung tự do, tệp đính kèm và dữ liệu log liên quan.
3. **Giảm dữ liệu:** chọn đúng bảng, cột và khoảng thời gian cần cho test.
4. **Trích xuất có kiểm soát:** dùng tài khoản chỉ đọc, đường truyền được bảo vệ và staging cô lập; không tải bản gốc về máy cá nhân.
5. **Biến đổi:** áp dụng mapping, thay thế, generalization, date shift, suppression hoặc dữ liệu tổng hợp.
6. **Kiểm tra quan hệ và chất lượng:** PK/FK, unique, phân bố, ràng buộc, trường hợp biên và nghiệp vụ.
7. **Đánh giá tái nhận diện:** thử kết hợp quasi-identifier với nguồn đối chiếu hợp lý.
8. **Phê duyệt phát hành:** chỉ xuất bản đã che khi kiểm tra đạt và người chịu trách nhiệm chấp thuận.
9. **Nạp và cấp quyền:** tài khoản test riêng, ít quyền nhất, không tái sử dụng credential production.
10. **Dọn dẹp:** xóa staging, mapping, file trung gian, artifact và backup tạm theo lịch; xác minh kết quả.

### 6.2. Bản gốc phải được bảo vệ trong toàn pipeline

Masking không có ích nếu bản gốc đã được sao chép sang nơi không kiểm soát trước khi biến đổi. Pipeline cần:

- Chạy trong vùng xử lý tin cậy, giới hạn người vận hành.
- Mã hóa dữ liệu khi truyền và khi lưu nếu phù hợp với mô hình rủi ro.
- Tách tài khoản đọc nguồn, tài khoản xử lý và tài khoản test.
- Không ghi giá trị gốc vào log hoặc thông báo lỗi.
- Hạn chế bản sao tạm và quyền tải xuống.
- Ghi nhận ai chạy pipeline, phiên bản quy tắc, thời gian và kết quả kiểm tra.

### 6.3. Không biến đổi trực tiếp production để tạo test

Không chạy script `UPDATE` che dữ liệu trực tiếp trên production chỉ để lấy bản sao. Một lỗi mapping, điều kiện `WHERE` sai hoặc rollback không đầy đủ có thể phá dữ liệu thật.

Thông thường, nên xử lý một snapshot/copy trong staging được cô lập, rồi chỉ xuất dữ liệu đã qua kiểm tra. Nếu kiến trúc yêu cầu xử lý tại chỗ, cần quy trình được phê duyệt riêng, có backup, kiểm soát giao dịch, kiểm thử script và kế hoạch khôi phục.

## 7. Ví dụ PostgreSQL: tạo bộ dữ liệu test và giữ quan hệ khóa

Ta có hệ thống bán hàng gồm khách hàng và đơn hàng. Bản test cần giữ mối quan hệ giữa khách và đơn, nhưng không cần tên, email, điện thoại hoặc mã định danh production.

**Ví dụ này dùng dữ liệu giả lập và schema staging được bảo vệ.** Không chạy trực tiếp trên production. Các schema `secure_stage` và `test_data` cần được tạo trước trong database thực hành.

### 7.1. Cấu trúc nguồn giả lập

```sql
CREATE SCHEMA secure_stage;
CREATE SCHEMA test_data;

CREATE TABLE secure_stage.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    city TEXT,
    birth_date DATE
);

CREATE TABLE secure_stage.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES secure_stage.customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status TEXT NOT NULL,
    note TEXT
);
```

Trong hệ thống thực, các bảng này có thể có nhiều cột và ràng buộc hơn. Hãy lập danh sách đầy đủ cả cột JSON, địa chỉ, ghi chú, file đính kèm và dữ liệu audit; PII thường xuất hiện trong trường tự do chứ không chỉ cột được đặt tên rõ.

Chạy DDL minh họa trong một database thực hành mới hoặc schema dùng riêng cho bài học. Việc đặt hai schema cạnh nhau trong cùng database **không tự tạo ranh giới bảo mật**; môi trường thật cần tách quyền, tài khoản và vùng mạng, và có thể cần tách database/instance cho staging nhạy cảm.

### 7.2. Dữ liệu giả lập minh họa

```sql
INSERT INTO secure_stage.customers
    (customer_id, full_name, email, phone, city, birth_date)
VALUES
    (101, 'Nguyen An', 'an@example.invalid', 'TEST-PHONE-SOURCE-001',
     'City A', DATE '1990-03-12'),
    (102, 'Tran Binh', 'binh@example.invalid', 'TEST-PHONE-SOURCE-002',
     'City B', DATE '1985-08-25'),
    (103, 'Le Chi', 'chi@example.invalid', NULL,
     'City A', DATE '1995-11-04');

INSERT INTO secure_stage.orders
    (order_id, customer_id, ordered_at, total_amount, status, note)
VALUES
    (9001, 101, TIMESTAMPTZ '2026-10-01 09:00:00+07',
     1250000, 'confirmed', 'Giao giờ hành chính'),
    (9002, 101, TIMESTAMPTZ '2026-10-05 10:30:00+07',
     450000, 'shipped', 'Khách gọi trước khi giao'),
    (9003, 102, TIMESTAMPTZ '2026-10-06 14:00:00+07',
     800000, 'draft', NULL),
    (9004, 103, TIMESTAMPTZ '2026-10-08 16:00:00+07',
     2100000, 'confirmed', 'Không để hàng trước cửa');
```

Đây là các giá trị ví dụ, không phải dữ liệu khách hàng thật. Trong pipeline thực, source snapshot vẫn phải được xử lý như dữ liệu nhạy cảm cho đến khi hoàn tất kiểm tra masking.

### 7.3. Tạo bảng ánh xạ tạm thời

Để giữ quan hệ nhất quán giữa bảng khách hàng và đơn hàng, ta tạo mapping trong phiên xử lý được bảo vệ. Bản đồ chỉ tồn tại tạm thời và không được xuất sang môi trường test.

```sql
BEGIN;

CREATE TEMP TABLE customer_mask_map
ON COMMIT DROP
AS
SELECT
    customer_id AS source_customer_id,
    'TEST-CUST-' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        AS test_customer_id,
    'Test User ' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        AS test_full_name,
    'user-' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        || '@example.test' AS test_email,
    'TEST-PHONE-' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        AS test_phone,
    'Test Region ' ||
        (row_number() OVER (ORDER BY customer_id) % 3 + 1)::text
        AS test_city,
    (floor(random() * 11)::integer - 5) * 7 AS date_shift_days
FROM secure_stage.customers;

CREATE TEMP TABLE order_mask_map
ON COMMIT DROP
AS
SELECT
    order_id AS source_order_id,
    'TEST-ORDER-' ||
        lpad(row_number() OVER (ORDER BY order_id)::text, 8, '0')
        AS test_order_id
FROM secure_stage.orders;
```

Hai bảng tạm giữ khóa nguồn để nối trong quá trình biến đổi. Chúng nằm trong phiên/transaction được giới hạn; sau commit, `ON COMMIT DROP` yêu cầu PostgreSQL xóa bảng tạm. Với dữ liệu thật, mapping có thể cần được quản lý bởi công cụ masking chuyên dụng và phải có chính sách xóa/xác minh riêng.

**Lưu ý về ví dụ:** `random()` ở đây chỉ tạo độ dịch ngày minh họa, không phải hàm sinh token mật mã. Mã test được đánh số để dễ đọc và có thể tiết lộ số lượng/thứ tự bản ghi; với dữ liệu nhạy cảm thật, chọn token ngẫu nhiên bằng CSPRNG hoặc công cụ masking được kiểm soát, không dựa vào ID tuần tự nếu điều đó làm lộ thông tin.

### 7.4. Tạo bảng khách hàng đã che

```sql
CREATE TABLE test_data.customers (
    customer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    city TEXT
);

INSERT INTO test_data.customers (
    customer_id, full_name, email, phone, city
)
SELECT
    test_customer_id,
    test_full_name,
    test_email,
    test_phone,
    test_city
FROM customer_mask_map;
```

Bảng test không chứa `source_customer_id`, email gốc, điện thoại gốc hoặc ngày sinh chính xác. Các giá trị email thuộc domain dành cho test; số điện thoại dùng tiền tố không định tuyến.

### 7.5. Tạo bảng đơn hàng và thay khóa ngoại đồng bộ

```sql
CREATE TABLE test_data.orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL
        REFERENCES test_data.customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status TEXT NOT NULL,
    note TEXT
);

INSERT INTO test_data.orders (
    order_id, customer_id, ordered_at,
    total_amount, status, note
)
SELECT
    om.test_order_id,
    cm.test_customer_id,
    o.ordered_at + cm.date_shift_days * INTERVAL '1 day',
    round(o.total_amount / 1000.0) * 1000,
    o.status,
    CASE
        WHEN o.note IS NULL THEN NULL
        ELSE '[TEST NOTE]'
    END
FROM secure_stage.orders AS o
JOIN customer_mask_map AS cm
  ON cm.source_customer_id = o.customer_id
JOIN order_mask_map AS om
  ON om.source_order_id = o.order_id;

COMMIT;
```

Kết quả:

- Mỗi khách nguồn được ánh xạ sang một mã test ổn định trong lần chạy này.
- Mọi đơn của cùng khách tham chiếu cùng `test_customer_id`.
- Mã đơn cũng được thay bằng mã test.
- Ngày đơn được dịch cùng một độ lệch cho từng khách, giữ khoảng cách thời gian giữa các đơn của khách đó.
- Số tiền được làm tròn đến nghìn để minh họa; nếu test tính tiền chính xác, cần tạo dữ liệu tổng hợp riêng và kiểm soát expected result.
- Ghi chú tự do được thay hoàn toàn vì có thể chứa PII.

### 7.6. Kiểm tra khóa ngoại và tính duy nhất

```sql
SELECT COUNT(*) AS order_count
FROM test_data.orders;

SELECT COUNT(*) AS customers_without_orders
FROM test_data.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM test_data.orders AS o
    WHERE o.customer_id = c.customer_id
);

SELECT email, COUNT(*)
FROM test_data.customers
GROUP BY email
HAVING COUNT(*) > 1;

SELECT COUNT(*) AS invalid_customer_references
FROM test_data.orders AS o
LEFT JOIN test_data.customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

Truy vấn cuối phải trả 0 hàng lỗi (count bằng 0) nếu bảng và FK được nạp đúng. Cần bổ sung kiểm tra số hàng, miền giá trị, `NOT NULL`, unique, phân bố, thời gian, trạng thái và các quy tắc nghiệp vụ của hệ thống thật.

**Điểm quan trọng:** mã test đánh số trong ví dụ chỉ nhằm minh họa. Nếu mã nguồn, thứ tự hoặc số lượng bản ghi cũng nhạy cảm, cần thay bằng token ngẫu nhiên và đánh giá các thuộc tính còn có thể liên kết lại.

## 8. Dữ liệu giả lập (synthetic data) và khi nào nên ưu tiên

**Synthetic data** là dữ liệu được tạo mới theo quy tắc, phân bố hoặc mô hình để mô phỏng đặc điểm của hệ thống. Nó có thể được tạo thủ công, bằng script, công cụ sinh dữ liệu, mô hình thống kê hoặc mô hình học máy.

Ví dụ dữ liệu khách hàng tổng hợp:

```sql
INSERT INTO test_data.customers (
    customer_id, full_name, email, phone, city
)
VALUES
    ('SYN-CUST-0001', 'Synthetic User 1',
     'synthetic-1@example.test', 'TEST-PHONE-100001', 'Test Region 1'),
    ('SYN-CUST-0002', 'Synthetic User 2',
     'synthetic-2@example.test', 'TEST-PHONE-100002', 'Test Region 2');
```

### 8.1. Ưu điểm

- Không cần sao chép trực tiếp bản ghi khách hàng thật.
- Có thể tạo trường hợp biên hiếm như số lượng lớn, giá âm bị từ chối, dữ liệu NULL hoặc trạng thái bất thường.
- Có thể tái tạo bộ test nhỏ, xác định và lặp lại được.
- Dễ tạo dữ liệu đủ lớn cho kiểm thử hiệu năng mà không phải dùng toàn bộ production.
- Có thể kiểm soát domain email, số điện thoại, địa chỉ và token để tránh liên hệ người thật.

### 8.2. Hạn chế

- Dữ liệu giả có thể không phản ánh phân bố, skew, tương quan hoặc chuỗi thời gian thực.
- Bộ dữ liệu quá sạch có thể bỏ sót lỗi do dữ liệu legacy hoặc không nhất quán.
- Mô hình sinh dữ liệu được huấn luyện trên dữ liệu thật có thể ghi nhớ hoặc tái tạo mẫu hiếm nếu không được đánh giá.
- Dữ liệu sinh không đúng ràng buộc có thể khiến test không đại diện.

### 8.3. Kết hợp dữ liệu tổng hợp và dữ liệu đã che

Một chiến lược hợp lý:

- Dùng synthetic data cho unit test, integration test, demo và đa số môi trường phát triển.
- Dùng static masking có kiểm soát khi cần tái hiện phân bố hoặc quan hệ dữ liệu production.
- Dùng snapshot rất nhỏ đã giảm dữ liệu cho một số lỗi đặc thù, với phê duyệt và thời hạn.
- Dùng fixture cố định có expected result cho kiểm thử logic.

Không có một phương pháp phù hợp mọi tình huống. Mục tiêu kiểm thử quyết định mức độ cần giữ tính giống dữ liệu thật.

## 9. Masking tĩnh và masking động

| Đặc điểm | Static masking | Dynamic masking |
| --- | --- | --- |
| Thời điểm | Biến đổi bản sao trước khi cấp cho môi trường. | Che giá trị khi truy vấn/hiển thị theo người dùng hoặc chính sách. |
| Dữ liệu lưu | Bản test đã được biến đổi. | Dữ liệu gốc có thể vẫn tồn tại trong bảng nguồn. |
| Phù hợp | Developer/QA cần bộ dữ liệu ổn định. | Giới hạn hiển thị cho người dùng hoặc vai trò trong một hệ thống. |
| Rủi ro | Bản gốc và mapping có thể rò rỉ trong pipeline. | Quyền cao, đường truy cập khác, export hoặc backup có thể lộ dữ liệu gốc. |
| Khả năng kiểm thử | Dữ liệu nhất quán trong môi trường test. | Có thể kiểm tra giao diện theo vai trò nhưng vẫn phụ thuộc dữ liệu nguồn. |

### 9.1. Dynamic masking không thay thế phân quyền

Dynamic masking thường thay đổi cách dữ liệu được hiển thị, nhưng không nhất thiết ngăn người dùng truy cập dữ liệu gốc qua truy vấn khác, view khác, export, stored procedure hoặc quyền cao hơn.

**Masking không phải ranh giới bảo mật duy nhất.** Cần kết hợp quyền bảng/cột, view, row-level security, kiểm soát export, audit và bảo vệ tài khoản đặc quyền.

### 9.2. Ví dụ view che một phần email trong PostgreSQL

Giả sử bảng `customers` có email gốc và chỉ một nhóm người dùng được phép xem đầy đủ. Có thể tạo view cho nhóm chỉ cần thông tin hiển thị:

```sql
CREATE VIEW customer_public_view AS
SELECT
    customer_id,
    full_name,
    CASE
        WHEN email IS NULL THEN NULL
        WHEN position('@' IN email) > 1
            THEN left(email, 1) || '***' ||
                 substring(email FROM position('@' IN email))
        ELSE '***'
    END AS masked_email
FROM customers;

REVOKE ALL ON customers FROM app_readonly;
GRANT SELECT ON customer_public_view TO app_readonly;
```

Đây là ví dụ quyền tối giản; phải xác minh owner, quyền trên schema, quyền kế thừa role, view security semantics và các đường truy cập khác. Không cấp quyền đọc bảng gốc cho `app_readonly` nếu mục tiêu là chỉ xem giá trị đã che.

Ví dụ có thể hiển thị `a***@example.com`; nó vẫn để lộ domain và ký tự đầu, nên chưa chắc phù hợp nếu người nhận có nguồn đối chiếu. Cần chọn mức che theo rủi ro và mục đích.

## 10. Tokenization và quản lý bảng ánh xạ

Tokenization thay giá trị gốc bằng token không mang ý nghĩa trực tiếp. Hệ thống token vault hoặc dịch vụ quản lý ánh xạ có thể chuyển token về giá trị gốc cho những quy trình được phép.

Ví dụ:

| Giá trị gốc | Token |
| --- | --- |
| Mã khách hàng thật | `tok_cus_8f...` |
| Email thật | `tok_eml_2a...` |
| Số tài khoản thật | `tok_acc_7c...` |

Token không nên được tạo bằng cách nối tiền tố vào giá trị gốc, mã hóa Base64 hoặc hash không có khóa rồi coi là an toàn.

### 10.1. Bảng ánh xạ là tài sản nhạy cảm

Nếu hệ thống giữ bảng:

```text
token_id -> original_value
```

thì người có quyền đọc bảng có thể liên kết token với dữ liệu gốc. Bảng ánh xạ cần:

- Được lưu tách biệt khỏi database test.
- Mã hóa khi lưu/truyền và giới hạn tài khoản truy cập.
- Có audit cho thao tác tra ngược.
- Có thời hạn lưu, quy trình thu hồi và xóa.
- Không xuất cùng dataset đã che.

### 10.2. Hash không khóa không phải masking an toàn

Email, số điện thoại hoặc mã định danh có miền giá trị đoán được. Nếu dùng SHA256(email) không có bí mật, người tấn công có thể tính hash của danh sách email dự đoán rồi đối chiếu.

HMAC với khóa bí mật có thể giảm nguy cơ dò từ điển khi khóa được bảo vệ tốt, nhưng kết quả vẫn **liên kết ổn định** và có thể cho phép theo dõi cùng một người qua nhiều tập dữ liệu. Nếu khóa lộ, rủi ro tăng mạnh.

Không tự xây cơ chế tokenization bằng hash tùy tiện. Dùng dịch vụ hoặc thư viện mật mã được đánh giá, quản lý khóa riêng và thiết kế token theo yêu cầu liên kết thực tế.

## 11. Những dữ liệu thường bị bỏ quên khi masking

Chỉ che các cột `name`, `email`, `phone` có thể chưa đủ.

### 11.1. Nội dung tự do

Các trường như `note`, `description`, `comment`, `support_message`, `address_detail` hoặc JSON có thể chứa:

- Tên và số điện thoại được nhập tự do.
- Địa chỉ giao hàng.
- Thông tin sức khỏe hoặc tài chính.
- Mã đơn, email, token hoặc URL có tham số bí mật.
- Nội dung khiếu nại hoặc trao đổi với nhân viên.

Nếu không có bộ phát hiện/che đáng tin cậy, thay toàn bộ nội dung tự do bằng văn bản tổng hợp hoặc loại bỏ trường đó an toàn hơn việc chỉ dùng regex đơn giản.

### 11.2. Tệp đính kèm và metadata

PDF, ảnh, file âm thanh, tài liệu scan có thể chứa dữ liệu nhạy cảm trong nội dung hoặc metadata:

- Tên tác giả, tên máy, đường dẫn cục bộ.
- EXIF/GPS trong ảnh.
- Nội dung OCR, chữ ký, mã QR.
- Tên tệp hoặc thư mục chứa mã khách hàng.
- Comment, revision history và embedded object trong tài liệu.

Không nên chỉ đổi tên file. Cần xử lý nội dung và metadata hoặc loại tệp khỏi bộ dữ liệu test.

### 11.3. Log, event, cache và backup

Masking bảng chính không tự động che:

- Audit/event table.
- Change data capture (CDC), message queue và dead-letter queue.
- Search index, cache và materialized view.
- Backup, snapshot, replica và bản export cũ.
- Log ứng dụng, tracing, error reporting và analytics.

Lập danh mục luồng dữ liệu từ nguồn đến nơi tiêu thụ để không bỏ sót bản sao.

## 12. Chất lượng dữ liệu sau masking

Một dataset đã che chỉ hữu ích nếu vẫn đáp ứng mục đích kiểm thử và không tái tạo rủi ro cũ.

### 12.1. Kiểm tra tính toàn vẹn quan hệ

- Mỗi FK trỏ đến một hàng cha tồn tại.
- PK vẫn duy nhất và không NULL.
- Unique constraint vẫn hợp lệ sau thay thế.
- Quan hệ một-nhiều/nhiều-nhiều giữ đúng cardinality cần thiết.
- Các bảng lịch sử, audit và detail dùng cùng một mapping nhất quán.

### 12.2. Kiểm tra miền và phân bố

- Giá trị nằm trong miền hợp lệ của ứng dụng.
- Tỷ lệ NULL, trạng thái, nhóm tuổi hoặc vùng còn phù hợp với mục tiêu.
- Phân bố lệch/skew và các trường hợp hiếm được giữ hoặc tổng hợp có chủ đích.
- Ngày tháng giữ các khoảng thời gian cần kiểm thử.
- Các phép tính tổng hợp có expected result đã xác định.

### 12.3. Kiểm tra rủi ro tái nhận diện

- Không còn định danh trực tiếp ngoài phạm vi được phê duyệt.
- Quasi-identifier không tạo nhóm quá hiếm hoặc dễ đối chiếu.
- Không có dữ liệu thật trong free-text, file, log hoặc metadata.
- Không có mapping/token vault trong môi trường nhận.
- Không thể dễ dàng ghép bản test với nguồn công khai hoặc bản export khác để suy ra danh tính.

### 12.4. Kiểm tra bằng truy vấn

Ví dụ PostgreSQL kiểm tra FK orphan:

```sql
SELECT COUNT(*) AS orphan_orders
FROM test_data.orders AS o
LEFT JOIN test_data.customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

Kiểm tra email trùng:

```sql
SELECT email, COUNT(*)
FROM test_data.customers
GROUP BY email
HAVING COUNT(*) > 1;
```

Kiểm tra định dạng email test:

```sql
SELECT COUNT(*) AS non_test_emails
FROM test_data.customers
WHERE email NOT LIKE '%@example.test';
```

Các truy vấn này chỉ là một phần kiểm tra kỹ thuật. Chúng không chứng minh dataset đã anonymize hoặc không còn dữ liệu nhạy cảm; cần kiểm tra cả nội dung tự do, file và khả năng liên kết.

## 13. Kiểm soát môi trường test sau khi nạp dữ liệu

Sau khi dataset đã che được nạp, tiếp tục bảo vệ môi trường:

### 13.1. Tài khoản và quyền riêng

- Tạo role test riêng, không dùng tài khoản production.
- Chỉ cấp quyền trên schema/bảng cần thiết.
- Tách quyền đọc, ghi, migration và quản trị.
- Không dùng chung password, API key, service account hoặc certificate với production.
- Không sao chép password hash, session token, reset token, private key hoặc secret production; tạo thông tin xác thực mới cho test và lưu trong secret store riêng.
- Hạn chế superuser; audit thao tác đặc quyền.

### 13.2. Mạng và tích hợp

- Chặn kết nối từ test tới hệ thống thanh toán/email/SMS production.
- Dùng sandbox endpoint và secret riêng.
- Không để job test gửi email hoặc thông báo tới người thật.
- Giới hạn inbound/outbound network theo mục đích.
- Không đưa credential production vào biến môi trường hoặc CI secret của test.

### 13.3. Log và quan sát

- Không log giá trị gốc, token, mật khẩu hoặc nội dung nhạy cảm.
- Dùng mã tương quan giả hoặc ID kỹ thuật không thể liên kết ngược.
- Giới hạn quyền truy cập log và thời hạn lưu.
- Che query parameter, request body và exception message có chứa dữ liệu.
- Kiểm tra tracing, APM, crash dump và error reporting.

### 13.4. Backup, snapshot và thời hạn lưu

Dataset test, backup của nó và bản xuất trung gian đều có chính sách lưu riêng:

- Ghi rõ chủ sở hữu, mục đích, nơi lưu và thời hạn.
- Mã hóa backup khi phù hợp và giới hạn quyền restore.
- Xóa bản sao khi hết hạn, kể cả artifact và snapshot phụ thuộc.
- Kiểm tra quy trình xóa trong hệ thống lưu trữ có versioning/retention.
- Không khôi phục backup production nguyên trạng vào test mà bỏ qua pipeline masking.

## 14. Khác biệt giữa các DBMS và công cụ

Masking thường là quy trình kết hợp công cụ ETL, script SQL, chức năng DBMS và dịch vụ quản lý dữ liệu. Không phải mọi DBMS đều có cùng chức năng built-in.

| Hệ quản trị | Khả năng/cơ chế thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| PostgreSQL | View, role/grant, row-level security, hàm/trigger, extension và pipeline ETL bên ngoài. | Không có một cơ chế static masking tích hợp duy nhất bao quát mọi nhu cầu; dynamic masking cần thiết kế quyền/view phù hợp. |
| SQL Server | Dynamic Data Masking, permissions, row-level security, backup encryption và công cụ ETL. | Dynamic Data Masking chủ yếu kiểm soát cách giá trị hiển thị; không thay thế quyền truy cập và không biến dữ liệu thành anonymized. |
| MySQL | View, privilege, stored routine, công cụ ETL và các tính năng bảo vệ dữ liệu theo phiên bản/edition. | Cần xác minh tính năng cụ thể của phiên bản/edition; không giả định có cùng cơ chế masking với SQL Server. |
| SQLite | View, ứng dụng kiểm soát truy cập, tạo bản database test đã biến đổi. | SQLite là thư viện nhúng; bảo vệ file, quyền hệ điều hành và bản sao quan trọng. |

### 14.1. PostgreSQL

Có thể tạo bản sao test đã biến đổi bằng SQL trong staging, dùng role/grant và view để giới hạn hiển thị. RLS có thể giới hạn hàng theo chính sách, nhưng RLS không tự thay thế masking cột hoặc biến đổi dữ liệu. Superuser, owner hoặc role có quyền bypass cần được quản lý riêng.

### 14.2. SQL Server

Dynamic Data Masking có thể che một phần giá trị khi người dùng truy vấn tùy quyền. Người có quyền cao hoặc quyền không bị áp dụng masking vẫn có thể xem giá trị gốc; dữ liệu xuất, backup và bản sao cũng cần kiểm soát riêng.

### 14.3. MySQL

Có thể dùng view với quyền giới hạn, stored routine hoặc pipeline tạo bản sao đã che. Cần kiểm tra quyền trên bảng gốc, view, routine, DEFINER/INVOKER semantics và các phiên bản đang vận hành.

### 14.4. SQLite

Do database thường là file được ứng dụng mở trực tiếp, cần kiểm soát quyền file, thư mục, backup, bản sao và ứng dụng có thể đọc file. Một view che dữ liệu không ngăn người có quyền đọc trực tiếp file database.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao rủi ro | Cách làm phù hợp hơn |
| --- | --- | --- |
| Đổi tên database thành test rồi sao chép nguyên dữ liệu | Dữ liệu vẫn nhạy cảm như cũ. | Tạo dataset synthetic hoặc masking trước khi cấp quyền. |
| Chỉ che tên và email | Quasi-identifier, free text, file và log vẫn có thể nhận diện. | Phân loại toàn bộ luồng dữ liệu và đánh giá liên kết. |
| Dùng hash không khóa cho email/điện thoại | Có thể dò từ điển vì miền giá trị dễ đoán. | Dùng tokenization hoặc HMAC/key management được đánh giá. |
| Dùng cùng một giá trị giả cho mọi hàng | Phá unique, phân bố và quan hệ kiểm thử. | Sinh giá trị giả duy nhất, nhất quán theo mapping. |
| Sinh email/phone ngẫu nhiên có thể là thật | Có thể gửi nhầm tới người thật. | Dùng domain/test namespace và số không định tuyến. |
| Xuất bảng ánh xạ cùng dataset | Có thể khôi phục danh tính. | Giữ mapping trong vùng bảo vệ, không xuất. |
| Dùng dynamic masking như cơ chế bảo mật duy nhất | Đường truy cập khác hoặc role cao có thể thấy dữ liệu gốc. | Kết hợp least privilege, view/RLS, audit và static masking khi cần. |
| Che từng bảng độc lập | FK, lịch sử và quan hệ giữa bảng có thể bị phá. | Dùng mapping chung và biến đổi theo dependency graph. |
| Bỏ qua ghi chú và JSON | PII có thể nằm trong nội dung tự do. | Quét, thay toàn bộ hoặc loại trường. |
| Quên file đính kèm và metadata | EXIF, OCR, tên file và lịch sử chỉnh sửa có thể lộ dữ liệu. | Xử lý nội dung/metadata hoặc không đưa vào test. |
| Không kiểm tra backup/log | Bản gốc vẫn tồn tại ở nơi khác. | Bao phủ toàn pipeline, retention và deletion. |
| Cho rằng masking đồng nghĩa anonymization | Có thể còn liên kết hoặc tái nhận diện. | Đánh giá rủi ro theo bối cảnh và nguồn bổ trợ. |
| Dùng bản test vô thời hạn | Mở rộng thời gian và số người tiếp xúc. | Đặt expiry, owner, rà soát và xóa có xác nhận. |
| Chỉ kiểm tra SQL chạy thành công | Dữ liệu có thể vẫn sai phân bố hoặc lộ quasi-identifier. | Kiểm tra chất lượng, quan hệ và re-identification. |

## 16. Bài tập vận dụng có lời giải

### Bài 1 — Nhận diện dữ liệu nhạy cảm

Một bảng có `customer_name`, `email`, `birth_date`, `city`, `order_count`. Cột nào có thể là định danh trực tiếp, cột nào có thể là quasi-identifier?

**Đáp án:** `customer_name` và `email` thường là định danh trực tiếp. `birth_date` và `city` có thể là quasi-identifier; `order_count` cũng có thể góp phần nhận diện khi kết hợp với các thuộc tính khác. Cần đánh giá toàn bộ bản ghi và nguồn đối chiếu.

### Bài 2 — Masking hay anonymization?

Email được thay bằng `user-001@example.test`, còn bảng ánh xạ `user-001 → email thật` vẫn tồn tại. Dataset này có phải anonymized không?

**Đáp án:** Không nên gọi là anonymized. Đây là pseudonymization/masking có thể liên kết ngược vì bảng ánh xạ vẫn tồn tại.

### Bài 3 — Dữ liệu test giao diện

Nhóm QA chỉ cần kiểm tra tên hiển thị, email và trạng thái đơn. Có cần sao chép địa chỉ nhà, ngày sinh và số tài khoản không?

**Đáp án:** Không nếu không phục vụ mục tiêu test. Áp dụng data minimization; chỉ cung cấp trường cần thiết và dùng dữ liệu synthetic hoặc đã che.

### Bài 4 — Giữ khóa ngoại

Bạn thay `customer_id` trong bảng `customers` nhưng không thay `orders.customer_id`. Điều gì có thể xảy ra?

**Đáp án:** FK có thể bị orphan/vi phạm ràng buộc, hoặc các đơn không còn liên kết đúng khách. Cần một mapping chung và áp dụng đồng bộ ở bảng cha và bảng con.

### Bài 5 — Hash email

Vì sao `SHA256(email)` không có khóa bí mật chưa đủ để bảo vệ email?

**Đáp án:** Email có thể đoán được. Kẻ tấn công có thể hash danh sách email phổ biến rồi đối chiếu. Cần tokenization hoặc cơ chế HMAC/khóa được quản lý an toàn, đồng thời đánh giá khả năng liên kết.

### Bài 6 — Date shifting

Một hệ thống cần test khoảng thời gian giữa các đơn của cùng khách. Có thể dịch mọi ngày của khách theo cùng một độ lệch không?

**Đáp án:** Có thể giữ khoảng cách thời gian giữa các sự kiện của khách đó. Tuy nhiên, dịch riêng từng khách có thể làm sai thứ tự giữa khách, mùa vụ và liên kết với sự kiện công khai; cần kiểm tra mục tiêu báo cáo.

### Bài 7 — Dynamic masking

Một vai trò không thấy email đầy đủ qua view che. Có thể khẳng định dữ liệu đã an toàn nếu vai trò đó vẫn có quyền `SELECT` bảng gốc không?

**Đáp án:** Không. Quyền đọc bảng gốc có thể cho phép truy cập email thật qua truy vấn khác. Phải thu hồi quyền trực tiếp và kiểm tra mọi đường truy cập.

### Bài 8 — Free-text

Bảng đã che `name`, `email`, `phone` nhưng trường `support_note` vẫn giữ nguyên. Vì sao còn rủi ro?

**Đáp án:** Ghi chú có thể chứa tên, địa chỉ, số điện thoại, thông tin sức khỏe, mã đơn hoặc nội dung riêng tư. Cần quét/che đáng tin cậy, thay toàn bộ bằng nội dung test hoặc loại trường.

### Bài 9 — Kiểm tra email test

Viết SQL PostgreSQL đếm email không thuộc domain `example.test` trong `test_data.customers`.

**Đáp án:**

```sql
SELECT COUNT(*) AS invalid_email_count
FROM test_data.customers
WHERE email NOT LIKE '%@example.test';
```

Đây là kiểm tra kỹ thuật, không phải bằng chứng dataset đã anonymized.

### Bài 10 — Mapping và quyền truy cập

Ai nên có quyền đọc bảng ánh xạ từ mã test về khách hàng thật?

**Đáp án:** Chỉ dịch vụ/người có nhiệm vụ được phê duyệt và thực sự cần tra ngược, với least privilege, audit, bảo vệ khóa và thời hạn. Developer/QA thông thường không nên nhận bảng ánh xạ.

### Bài 11 — Synthetic data

Một bộ test cần 10 triệu đơn để đo tải. Có nhất thiết phải dùng 10 triệu đơn production đã che không?

**Đáp án:** Không. Có thể sinh dữ liệu tổng hợp quy mô lớn theo phân bố và quan hệ phù hợp. Chỉ dùng snapshot đã che nếu có mục tiêu cần tái hiện đặc tính thực mà synthetic data chưa mô phỏng được.

### Bài 12 — Tái nhận diện

Dataset không có tên/email nhưng giữ ngày sinh chính xác, mã bưu chính và nghề nghiệp hiếm. Có thể tuyên bố đã anonymize không?

**Đáp án:** Không thể kết luận chỉ từ việc bỏ định danh trực tiếp. Các quasi-identifier có thể kết hợp với nguồn khác để nhận diện; cần đánh giá bối cảnh và mức rủi ro.

### Bài 13 — Backup môi trường test

Database test đã được masking nhưng backup cũ của staging vẫn chứa bản gốc. Cần xử lý gì?

**Đáp án:** Xác định vị trí, quyền và retention của backup; ngừng truy cập/chia sẻ, xóa hoặc xử lý theo quy trình đã phê duyệt, xác minh bản sao và snapshot phụ thuộc. Masking database hiện tại không làm thay đổi backup cũ.

### Bài 14 — Chọn kỹ thuật theo mục tiêu

Test giao diện cần tên/email giả; test báo cáo cần phân bố theo nhóm tuổi và khu vực; test đối soát cần số tiền chính xác. Đề xuất cách xử lý.

**Đáp án:** Dùng synthetic name/email cho giao diện; generalization hoặc dữ liệu tổng hợp giữ phân bố tuổi/khu vực cho báo cáo; dùng fixture/synthetic transaction có expected amount xác định cho đối soát. Chỉ dùng bản sao đã che nếu cần tái hiện phân bố thật và có kiểm soát.

### Bài 15 — Đánh giá pipeline

Một pipeline xuất dump production, gửi file qua email cho developer, sau đó chạy script che trong máy cá nhân. Nêu ít nhất năm vấn đề.

**Đáp án gợi ý:** (1) Bản gốc đã rời vùng tin cậy; (2) email không phải kênh chia sẻ được kiểm soát; (3) máy cá nhân có thể thiếu bảo vệ; (4) log/file tạm có thể giữ PII; (5) mapping/khóa có thể lộ; (6) không có kiểm tra phê duyệt và audit; (7) backup/CI artifact không được bao phủ; (8) quyền truy cập và thời hạn không rõ. Nên xử lý trong staging cô lập, biến đổi trước khi xuất, kiểm tra và cấp quyền riêng.

## 17. Checklist tạo và vận hành dữ liệu kiểm thử

Trước khi cấp dataset:

1. **Mục đích:** xác định chính xác test case, người nhận và thời hạn.
2. **Phân loại:** nhận diện direct identifier, quasi-identifier, thông tin tài chính/xác thực và free-text.
3. **Giảm dữ liệu:** bỏ bảng/cột/hàng không cần thiết.
4. **Chọn kỹ thuật:** synthetic, static masking, generalization, tokenization hoặc dynamic masking theo mục tiêu.
5. **Giữ quan hệ:** PK/FK, unique, mapping nhất quán và phụ thuộc giữa bảng.
6. **Bảo vệ pipeline:** staging, tài khoản, mạng, log, khóa, file tạm và quyền xuất.
7. **Kiểm tra chất lượng:** ràng buộc, phân bố, trường hợp biên và expected result.
8. **Kiểm tra tái nhận diện:** quasi-identifier, nguồn bổ trợ, nội dung tự do và metadata.
9. **Cấp quyền:** role test riêng, least privilege, không có credential production.
10. **Kiểm soát bản sao:** log, backup, snapshot, CI artifact, notebook, cache và export.
11. **Giới hạn thời hạn:** owner, expiry, lịch rà soát, xóa và xác minh.
12. **Ghi bằng chứng:** phiên bản quy tắc, kết quả kiểm tra, phê duyệt và lịch sử xử lý.

## Ghi nhớ

**Dữ liệu nhạy cảm vẫn nhạy cảm khi được sao chép sang môi trường test.** Đổi tên database hoặc chỉ che một vài cột không đủ để giảm rủi ro. Cần phân loại toàn bộ luồng dữ liệu, loại bỏ những trường không cần và chọn kỹ thuật phù hợp với mục tiêu kiểm thử.

**Masking, pseudonymization, tokenization, anonymization và encryption có mục đích khác nhau.** Bản dữ liệu đã che vẫn có thể liên kết hoặc tái nhận diện nếu còn bảng ánh xạ, quasi-identifier, nội dung tự do hoặc nguồn đối chiếu. Hãy giữ khóa và mapping trong vùng bảo vệ, không xuất chúng cùng dữ liệu test.

Một pipeline tốt xử lý dữ liệu trong staging được kiểm soát, giữ tính toàn vẹn quan hệ, kiểm tra chất lượng và rủi ro tái nhận diện trước khi cấp quyền. Bảo vệ tiếp tục áp dụng cho log, backup, file đính kèm, CI/CD và mọi bản sao. **Chỉ đưa vào môi trường kiểm thử dữ liệu cần thiết, đã được xử lý và có thời hạn sử dụng rõ ràng.**
