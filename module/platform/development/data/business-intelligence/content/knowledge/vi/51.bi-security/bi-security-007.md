# Ẩn danh hoặc che dữ liệu cá nhân khi phù hợp mục đích sử dụng

Một báo cáo BI không phải lúc nào cũng cần biết một khách hàng là ai. Để phân tích doanh thu theo khu vực, hành vi theo tháng hoặc tỷ lệ giữ chân, nhóm BI thường chỉ cần nhóm dữ liệu, chỉ số và một khóa phân tích phù hợp. Đưa tên, số điện thoại, email hoặc địa chỉ đầy đủ vào mọi dashboard làm tăng nguy cơ lộ dữ liệu mà không nhất thiết tăng giá trị quyết định.

Ẩn danh hóa, giả danh hóa và che dữ liệu là các kỹ thuật khác nhau. Ẩn danh hóa hướng tới giảm khả năng nhận diện cá nhân trong dữ liệu được chia sẻ. Giả danh hóa thay định danh trực tiếp bằng mã thay thế nhưng vẫn có thể liên kết lại nếu còn khóa hoặc nguồn đối chiếu. Che dữ liệu chỉ giới hạn phần giá trị được hiển thị cho một người dùng hoặc nhóm người dùng; dữ liệu gốc vẫn tồn tại và có thể còn được truy cập bởi vai trò có quyền cao hơn.

Bài này hướng dẫn chọn kỹ thuật theo mục đích sử dụng, phân loại định danh trực tiếp và định danh gián tiếp, giảm chi tiết dữ liệu, kiểm soát rủi ro tái nhận diện, bảo vệ ở cấp hàng/cột, kiểm thử đầu ra và quản trị vòng đời dữ liệu. Trọng tâm là giữ đủ giá trị phân tích nhưng không đưa thông tin cá nhân vào báo cáo nếu không cần thiết.

Trong module **BUSINESS_INTELLIGENCE**, đây là một phần của thiết kế báo cáo có trách nhiệm: KPI phải có ý nghĩa, người xem chỉ nhận dữ liệu phù hợp vai trò, và bản export hoặc dữ liệu dẫn xuất cũng phải được quản lý như một tài sản có rủi ro riêng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu cá nhân, định danh trực tiếp, định danh gián tiếp và dữ liệu nhạy cảm.
2. Phân biệt ẩn danh hóa, giả danh hóa, masking, tokenization và mã hóa.
3. Chọn mức chi tiết dữ liệu theo mục đích báo cáo.
4. Loại bỏ trường không cần thiết và tổng hợp dữ liệu trước khi phân phối.
5. Tổng quát hóa ngày, tuổi, địa chỉ và các thuộc tính có khả năng nhận diện.
6. Áp dụng suppression cho nhóm có số lượng quá nhỏ.
7. Giải thích nguy cơ singling out, linkability và inference.
8. Hiểu giới hạn của k-anonymity, l-diversity và differential privacy.
9. Dùng token an toàn cho phân tích hành vi theo thời gian.
10. Phân biệt row-level security, column-level security và data masking.
11. Áp dụng các lớp bảo vệ trong BigQuery, Power BI và Looker.
12. Kiểm tra chart, tooltip, drill-through, export và API trước khi phát hành.
13. Quản lý khóa đối chiếu, quyền truy cập, thời hạn lưu và xóa dữ liệu.
14. Lập checklist đánh giá rủi ro tái nhận diện và tính hữu ích của báo cáo.

## 1. Xác định mục đích trước khi xử lý dữ liệu

### 1.1. Câu hỏi đầu tiên không phải là dùng kỹ thuật nào

Trước khi ẩn danh hoặc che dữ liệu, hãy xác định:
- Báo cáo phục vụ quyết định gì?
- Ai sẽ xem và sử dụng kết quả?
- Người xem cần biết một cá nhân cụ thể hay chỉ cần thống kê?
- Cần phân tích ở cấp khách hàng, hộ gia đình, giao dịch, khu vực hay tháng?
- Có cần theo dõi cùng một đối tượng qua nhiều kỳ không?
- Có cần drill-down hoặc điều tra trường hợp cụ thể không?
- Kết quả có được export, gửi email, nhúng vào ứng dụng hoặc chia sẻ bên ngoài không?
- Dữ liệu được giữ trong bao lâu?

Nếu mục tiêu là doanh thu theo vùng, dashboard thường không cần email hoặc số điện thoại. Nếu mục tiêu là đội chăm sóc khách hàng gọi lại một trường hợp cụ thể, một nhóm người dùng được ủy quyền có thể cần thông tin liên hệ trong một màn hình tác nghiệp riêng.

### 1.2. Nguyên tắc tối thiểu hóa dữ liệu

Chỉ thu thập, xử lý và hiển thị trường cần thiết cho mục đích đã xác định.

Ví dụ, báo cáo hiệu quả chiến dịch có thể chỉ cần:
- Tháng.
- Kênh marketing.
- Khu vực ở mức tỉnh/thành.
- Nhóm khách hàng.
- Số khách hàng.
- Doanh thu.
- Tỷ lệ chuyển đổi.

Nó thường không cần:
- Họ tên.
- Email.
- Số điện thoại.
- Địa chỉ nhà.
- Số giấy tờ định danh.
- Nội dung chat hoặc ghi chú tự do.

Không đưa trường nhạy cảm vào data model chỉ vì nguồn có sẵn trường đó.

### 1.3. Mục đích khác nhau cần mức dữ liệu khác nhau

| Mục đích | Chi tiết thường cần | Hướng bảo vệ |
|---|---|---|
| Dashboard điều hành | Tổng hợp theo ngày, khu vực, sản phẩm | Không hiển thị định danh cá nhân |
| Phân tích hành vi | Khóa ổn định để nối các sự kiện | Giả danh hóa, khóa đối chiếu riêng |
| Chăm sóc khách hàng | Một số thông tin liên hệ | Masking và quyền theo vai trò |
| Đối soát tài chính | Mã giao dịch, số tiền, thời điểm | Giới hạn người truy cập, chỉ hiển thị định danh khi cần |
| Phân tích nhân sự | Nhóm phòng ban, cấp bậc, kỳ lương | Tổng hợp, suppression nhóm nhỏ |
| Nghiên cứu/mô hình | Thuộc tính cần cho mô hình | De-identification, kiểm thử tái nhận diện |
| Chia sẻ công khai | Chỉ số thống kê | Tổng hợp, suppression, đánh giá disclosure risk |

Mức chi tiết phù hợp với một analyst nội bộ chưa chắc phù hợp với đối tác, nhà cung cấp hoặc báo cáo công khai.

## 2. Nhận diện dữ liệu có thể xác định một cá nhân

### 2.1. Định danh trực tiếp

Định danh trực tiếp là trường có thể nhận diện một người ngay lập tức hoặc gần như trực tiếp.

Ví dụ:
- Họ tên đầy đủ.
- Số điện thoại.
- Email cá nhân.
- Số căn cước hoặc giấy tờ định danh.
- Mã khách hàng có thể tra ngược trong hệ thống.
- Địa chỉ nhà đầy đủ.
- Ảnh chân dung.
- Tài khoản mạng xã hội.
- Mã nhân viên nếu liên kết được với danh bạ.

Một mã ID nội bộ vẫn có thể là định danh cá nhân nếu người có quyền truy cập hệ thống khác có thể tra cứu ngược.

### 2.2. Định danh gián tiếp (quasi-identifiers)

Một thuộc tính có thể không nhận diện cá nhân khi đứng riêng, nhưng kết hợp với thuộc tính khác có thể tạo ra một nhóm rất nhỏ hoặc một người duy nhất.

Ví dụ:
- Ngày sinh chính xác.
- Giới tính.
- Phường/xã hoặc mã bưu chính nhỏ.
- Nghề nghiệp hiếm.
- Chức danh đặc thù.
- Thời gian giao dịch chính xác đến giây.
- Khu vực làm việc.
- Loại thiết bị.
- Vị trí địa lý chi tiết.
- Nhóm tuổi rất hẹp.

Ví dụ, một báo cáo chỉ hiển thị năm sinh, phường cư trú và chức danh hiếm vẫn có thể nhận diện một người khi người xem biết thêm thông tin công khai.

### 2.3. Dữ liệu nhạy cảm và dữ liệu suy luận

Một số trường có thể gây ảnh hưởng lớn nếu bị tiết lộ:
- Thông tin sức khỏe.
- Sinh trắc học.
- Tài chính cá nhân.
- Tình trạng hoặc hồ sơ riêng tư.
- Thông tin về trẻ em.
- Thông tin vị trí hoặc hành vi có tính riêng tư cao.

Các thuộc tính suy luận cũng cần chú ý. Ví dụ, dashboard có thể không chứa trường bệnh lý nhưng một bộ lọc sản phẩm, địa điểm và thời gian mua có thể cho phép suy luận một tình trạng cá nhân.

Việc phân loại pháp lý cụ thể cần đối chiếu quy định hiện hành và chính sách của tổ chức. Không nên chỉ dựa vào tên cột trong database để quyết định mức bảo vệ.

### 2.4. Bảng kiểm kê trường

| Trường | Loại rủi ro | Câu hỏi |
|---|---|---|
| customer_name | Định danh trực tiếp | Có cần hiển thị không? |
| email | Định danh trực tiếp | Có thể bỏ hoặc mask không? |
| customer_id | Định danh có thể tra ngược | Có cần token thay thế không? |
| birth_date | Định danh gián tiếp | Có thể đổi thành nhóm tuổi không? |
| district | Định danh gián tiếp | Có thể tổng hợp lên tỉnh/thành không? |
| transaction_timestamp | Định danh gián tiếp | Có thể tổng hợp theo ngày/tuần không? |
| purchase_category | Có thể suy luận | Có cần nhóm rộng hơn không? |
| free_text_note | Rủi ro khó dự đoán | Có cần loại bỏ hoặc rà soát nội dung không? |

### 2.5. Nội dung tự do có rủi ro đặc biệt

Trường ghi chú, nội dung chat, mô tả ticket hoặc bình luận có thể chứa:
- Tên người.
- Số điện thoại.
- Địa chỉ.
- Mã hồ sơ.
- Thông tin sức khỏe hoặc tài chính.
- Chi tiết sự kiện đặc thù.

Không nên cho phép trường tự do đi thẳng vào dashboard hoặc tập dữ liệu chia sẻ. Cần loại bỏ, phân loại, rà soát hoặc xử lý bằng quy trình phù hợp trước khi sử dụng.

## 3. Phân biệt các kỹ thuật bảo vệ

### 3.1. So sánh khái niệm

| Kỹ thuật | Cách hoạt động | Có thể liên kết lại không? | Mục đích |
|---|---|---|---|
| Anonymization / de-identification | Loại bỏ hoặc biến đổi thông tin để giảm nguy cơ nhận diện | Mục tiêu là không thể nhận diện hợp lý trong bối cảnh phát hành | Chia sẻ dữ liệu phân tích ít rủi ro |
| Pseudonymization | Thay định danh bằng mã thay thế | Có, nếu còn khóa hoặc dữ liệu đối chiếu | Phân tích cùng đối tượng qua nhiều kỳ |
| Masking | Che một phần hoặc toàn bộ giá trị khi hiển thị | Dữ liệu gốc vẫn còn | Giảm lộ thông tin trong giao diện |
| Tokenization | Thay dữ liệu bằng token ngẫu nhiên/được quản lý | Có thể, qua dịch vụ hoặc vault token | Tách định danh khỏi hệ thống phân tích |
| Encryption | Biến dữ liệu thành dạng mã hóa cần khóa giải mã | Có, khi có khóa | Bảo vệ dữ liệu lưu trữ/truyền tải |
| Aggregation | Nhóm nhiều bản ghi thành số liệu tổng hợp | Không trực tiếp, nhưng nhóm nhỏ có thể bị suy luận | Dashboard và báo cáo thống kê |
| Synthetic data | Tạo dữ liệu nhân tạo có đặc điểm thống kê tương tự | Không nên chứa bản ghi thật, nhưng cần kiểm thử rò rỉ | Phát triển, demo và kiểm thử |

### 3.2. Anonymization

Ẩn danh hóa hướng tới loại bỏ liên kết hợp lý giữa dữ liệu và cá nhân trong bối cảnh sử dụng hoặc chia sẻ cụ thể.

Các thao tác có thể gồm:
- Loại bỏ định danh trực tiếp.
- Tổng quát hóa quasi-identifiers.
- Gộp nhóm.
- Suppression.
- Giảm độ chính xác thời gian/vị trí.
- Thêm nhiễu theo phương pháp được kiểm soát.
- Tạo dữ liệu tổng hợp hoặc dữ liệu nhân tạo.

Không có một thao tác đơn lẻ đảm bảo dữ liệu đã ẩn danh. Cần đánh giá khả năng liên kết với nguồn dữ liệu bên ngoài và những truy vấn mà người nhận có thể thực hiện.

### 3.3. Pseudonymization

Giả danh hóa thay định danh thật bằng mã thay thế.

Ví dụ:
- customer_id = C000123.
- customer_token = TKN_8F2A...

Nếu bảng đối chiếu TKN_8F2A → customer_id vẫn tồn tại, dữ liệu vẫn có thể liên kết lại. Vì vậy, pseudonymization giảm lộ định danh trong lớp phân tích nhưng không tương đương anonymization.

Nên:
- Lưu bảng mapping trong vùng riêng.
- Giới hạn quyền truy cập mapping.
- Không đưa khóa đối chiếu vào semantic model dùng chung.
- Quản lý vòng đời token và khóa.
- Ghi log khi truy cập hoặc giải mã mapping.
- Xác định có cần dùng cùng token qua các domain hay không.

### 3.4. Masking

Masking thay đổi giá trị được hiển thị.

Ví dụ:
- Email: n***@example.com.
- Số điện thoại: ******1234.
- Mã khách hàng: ****7890.
- Tên: Nguyễn V***.

Ví dụ, email gốc nguyen.van.a@example.com có thể hiển thị thành n***@example.com và số điện thoại 0912345678 có thể hiển thị thành ******5678. Người xem chỉ nhận được phần giá trị cần thiết để nhận biết bản ghi; họ không cần thấy toàn bộ thông tin liên hệ.

Masking có thể hữu ích cho màn hình chăm sóc khách hàng hoặc dashboard nội bộ, nhưng:
- Không xóa dữ liệu gốc.
- Không tự ngăn truy cập bằng query khác nếu quyền nguồn không được kiểm soát.
- Không bảo vệ bản export nếu export trả về dữ liệu raw.
- Không ngăn suy luận từ các thuộc tính khác.

### 3.5. Tokenization và hashing

Tokenization dùng token được sinh và quản lý bởi một dịch vụ hoặc bảng ánh xạ có kiểm soát.

Không nên coi SHA-256 trực tiếp trên email hoặc số điện thoại là ẩn danh an toàn. Các giá trị này có không gian đoán được; kẻ tấn công có thể hash danh sách email/số điện thoại phổ biến để dò ngược.

Nếu cần token ổn định:
- Dùng token ngẫu nhiên hoặc HMAC với khóa bí mật được quản lý tập trung.
- Lưu khóa trong KMS/secret manager.
- Không đặt khóa trong SQL, workbook hoặc dashboard.
- Giới hạn quyền sử dụng dịch vụ tokenization.
- Đánh giá khả năng liên kết giữa các tập dữ liệu.
- Luân chuyển khóa theo chính sách và có kế hoạch xử lý token cũ.

Hash không khóa hoặc salt công khai không tự biến định danh thành dữ liệu ẩn danh.

### 3.6. Encryption khác anonymization

Mã hóa bảo vệ dữ liệu khi lưu hoặc truyền, nhưng người có quyền giải mã vẫn có thể nhận diện cá nhân. Mã hóa là biện pháp bảo mật cần thiết, song không thay thế việc giảm thiểu trường dữ liệu hoặc ẩn danh hóa khi chia sẻ.

## 4. Chọn kỹ thuật theo mục đích báo cáo

### 4.1. Ma trận lựa chọn

| Nhu cầu | Kỹ thuật ưu tiên | Ví dụ |
|---|---|---|
| Báo cáo tổng doanh thu theo vùng | Aggregation, generalization | Tỉnh/thành và tháng |
| Theo dõi hành vi cùng khách hàng | Pseudonymization/tokenization | Token ổn định thay customer ID |
| Hiển thị thông tin liên hệ cho CS | Masking + role-based access | Chỉ hiện một phần email |
| Chia sẻ báo cáo ra ngoài tổ chức | Anonymization, suppression, risk review | Gộp nhóm và ẩn nhóm nhỏ |
| Kiểm thử dashboard | Synthetic data | Tập dữ liệu nhân tạo |
| Phân tích nhân sự | Aggregation, generalization, suppression | Nhóm phòng ban, không hiển thị cá nhân |
| Điều tra giao dịch được ủy quyền | Restricted raw access + audit | Truy cập qua workflow được phê duyệt |

### 4.2. Cây quyết định

~~~text
Bắt đầu: Báo cáo cần trường liên quan cá nhân?
                    |
              Không  |  Có
                |    |
                v    v
          Dùng dữ liệu    Người xem cần nhận diện
          tối thiểu       cá nhân cụ thể?
                              /       \
                            Không      Có
                             |          |
                             v          v
                     Tổng hợp, loại   Có quyền và mục đích
                     định danh,        được phê duyệt?
                     đánh giá risk       /       \
                                        Không     Có
                                         |         |
                                         v         v
                                     Không đưa   Masking/limited
                                     raw data    access theo vai trò
                                         |
                                         v
                              Kiểm thử tái nhận diện,
                              export và downstream
~~~

Nếu người xem chỉ cần KPI, không đưa định danh vào report. Nếu một quy trình cần liên hệ cá nhân, tách màn hình tác nghiệp có quyền hạn rõ ràng khỏi dashboard phân tích tổng hợp.

## 5. Loại bỏ và tổng quát hóa dữ liệu

### 5.1. Loại bỏ trường không cần thiết

Cách đơn giản và hiệu quả nhất thường là không đưa định danh vào dataset phục vụ dashboard.

Ví dụ, thay vì đưa toàn bộ bảng customers vào mô hình bán hàng, tạo một curated view chỉ có:
- customer_token.
- order_month.
- province.
- customer_segment.
- order_count.
- net_revenue.

Không cần tạo trường email_masked nếu dashboard không dùng email.

### 5.2. Tổng quát hóa ngày

| Giá trị gốc | Giá trị tổng quát |
|---|---|
| 2026-12-15 09:42:31 | Tháng 12/2026 |
| 2026-12-15 | Tuần 51/2026 |
| 1992-04-19 | Nhóm tuổi 30–39 |
| 08:03:15 | Ca sáng |

Tổng quát hóa làm giảm khả năng nhận diện nhưng cũng giảm độ chi tiết phân tích. Chọn mức đủ dùng cho mục đích báo cáo.

### 5.3. Tổng quát hóa vị trí

| Giá trị gốc | Có thể chuyển thành |
|---|---|
| Số nhà, tên đường | Phường/xã |
| Phường/xã | Quận/huyện hoặc tỉnh/thành |
| Tọa độ GPS chính xác | Lưới địa lý rộng hoặc khu vực |
| Cửa hàng cụ thể | Cụm cửa hàng hoặc vùng kinh doanh |

Không dùng tọa độ chính xác trong dashboard công khai nếu không có mục đích rõ ràng và đánh giá rủi ro.

### 5.4. Nhóm tuổi và số tiền

Thay vì hiển thị tuổi chính xác, có thể dùng nhóm:
- Dưới 18.
- 18–24.
- 25–34.
- 35–44.
- 45–54.
- 55 trở lên.

Thay vì số tiền chi tiêu chính xác của một người, có thể dùng dải:
- Dưới 1 triệu.
- 1–5 triệu.
- 5–10 triệu.
- Trên 10 triệu.

Ranh giới nhóm phải được thiết kế theo mục tiêu phân tích và phân bố dữ liệu. Nhóm quá hẹp có thể vẫn tạo ra tổ hợp duy nhất.

### 5.5. Suppression nhóm nhỏ

Nếu một nhóm chỉ có một hoặc hai cá nhân, hiển thị giá trị chính xác có thể làm lộ thông tin.

Ví dụ:
- Không hiển thị doanh thu của nhóm chỉ có một khách hàng.
- Gộp nhóm vào vùng lớn hơn.
- Hiển thị “< 10” thay vì số chính xác.
- Loại bỏ ô dữ liệu có nguy cơ nhận diện.

Ngưỡng 10 trong ví dụ không phải quy tắc pháp lý hay mức an toàn mặc định. Tổ chức cần xác định ngưỡng theo độ nhạy cảm, quy mô dữ liệu và bối cảnh phát hành.

### 5.6. Suppression bổ sung

Ẩn một ô nhỏ chưa đủ nếu người xem có thể lấy tổng trừ các ô còn lại để suy ra giá trị đã ẩn.

Ví dụ:
- Tổng doanh thu nhóm A là 100.
- Nhóm A1 là 40.
- Nhóm A2 bị ẩn.
- Nhóm A3 là 20.

Người xem có thể tính A2 = 100 - 40 - 20 = 40.

Cần cân nhắc ẩn thêm một ô khác, gộp nhóm hoặc thay tổng bằng khoảng giá trị. Đây là complementary suppression.

## 6. Đánh giá nguy cơ tái nhận diện

### 6.1. Ba kiểu rủi ro chính

- **Singling out:** tách ra một người duy nhất trong tập dữ liệu.
- **Linkability:** liên kết nhiều bản ghi hoặc nguồn dữ liệu để suy ra cùng một cá nhân.
- **Inference:** suy luận thuộc tính nhạy cảm của cá nhân từ dữ liệu còn lại.

### 6.2. Ví dụ tái nhận diện

Một bảng không có tên hoặc email nhưng có:
- Ngày sinh chính xác.
- Phường cư trú.
- Giới tính.
- Nghề nghiệp hiếm.
- Thời điểm giao dịch.

Khi kết hợp với một nguồn công khai hoặc thông tin người xem đã biết, tổ hợp này có thể xác định một cá nhân.

### 6.3. Kiểm tra dữ liệu bên ngoài

Đánh giá các nguồn mà người nhận có thể kết hợp:
- Website công ty.
- Danh bạ nhân viên.
- Mạng xã hội.
- Hồ sơ công khai.
- Danh sách khách hàng.
- Dữ liệu giao dịch khác.
- Thông tin địa điểm và thời gian.

Không đánh giá dữ liệu chỉ trong phạm vi một file CSV. Cần xét toàn bộ bối cảnh mà người nhận có thể truy cập.

### 6.4. Kiểm tra nhiều lần truy vấn

Một dashboard cho phép lọc quá chi tiết có thể tạo ra nguy cơ dù từng chart riêng lẻ đã suppression.

Ví dụ:
1. Người dùng xem doanh thu toàn vùng.
2. Lọc theo ngày.
3. Lọc theo cửa hàng.
4. Lọc theo một nhóm sản phẩm rất nhỏ.
5. So sánh tổng trước và sau khi loại một khách hàng.

Nếu các truy vấn chồng lấn cho phép suy ra một cá nhân, cần giới hạn filter, áp suppression nhất quán hoặc cung cấp cơ chế kiểm soát truy vấn.

### 6.5. K-anonymity

Một tập dữ liệu đạt k-anonymity khi mỗi tổ hợp quasi-identifiers xuất hiện ít nhất k lần.

Ví dụ với k = 5:
- Mỗi nhóm cùng tuổi, khu vực và giới tính phải có ít nhất 5 bản ghi.
- Nếu nhóm chỉ có 1–4 bản ghi, cần tổng quát hóa hoặc suppression.

K-anonymity giúp giảm khả năng singling out trong một mô hình cụ thể, nhưng:
- Không ngăn được inference nếu mọi người trong nhóm có cùng thuộc tính nhạy cảm.
- Không tự xử lý mọi nguồn dữ liệu bên ngoài.
- Không đảm bảo an toàn trước các lần truy vấn liên kết.
- K càng lớn có thể làm giảm giá trị phân tích.

### 6.6. L-diversity và T-closeness

L-diversity yêu cầu mỗi nhóm tương đương có đủ đa dạng về thuộc tính nhạy cảm. Nó giúp giảm rủi ro khi tất cả bản ghi trong nhóm có cùng một giá trị nhạy cảm.

T-closeness kiểm tra phân bố thuộc tính nhạy cảm trong từng nhóm có gần với phân bố chung của tập dữ liệu hay không.

Các mô hình này hữu ích cho đánh giá dữ liệu bảng, nhưng không thay thế đánh giá toàn bộ bối cảnh phát hành, quyền truy cập và các nguồn dữ liệu bên ngoài.

### 6.7. Differential privacy

Differential privacy là một cách thiết kế cơ chế thống kê nhằm giới hạn mức ảnh hưởng của việc một cá nhân có mặt hoặc không có mặt trong tập dữ liệu lên kết quả được công bố.

Thường dùng:
- Thêm nhiễu được hiệu chỉnh vào truy vấn thống kê.
- Giới hạn số truy vấn hoặc tổng ngân sách privacy.
- Theo dõi composition khi nhiều truy vấn được kết hợp.
- Ghi lại epsilon/privacy budget theo cơ chế được chọn.

Không nên tự thêm một số ngẫu nhiên tùy ý rồi gọi là differential privacy. Cần cơ chế đã được phân tích, tham số rõ ràng và kiểm soát ngân sách. Kết quả có thể không còn chính xác tuyệt đối, nên phải đánh giá trade-off với mục đích báo cáo.

## 7. Thiết kế token và khóa đối chiếu

### 7.1. Khi nào cần token ổn định?

Nếu cần phân tích:
- Tần suất mua theo khách hàng.
- Retention cohort.
- Customer lifetime value.
- Hành trình qua nhiều tháng.
- Tỷ lệ khách quay lại.

Một khóa ổn định có thể cần thiết để nối bản ghi của cùng một người mà không hiển thị định danh trực tiếp.

### 7.2. Kiến trúc tách biệt

~~~text
Customer system (raw identifiers)
            |
            v
Restricted tokenization service
            |
       +----+-----+
       |          |
       v          v
Token mapping   Analytics token
vault           dataset
(very limited)  (analyst access)
                    |
                    v
             Aggregate BI mart
                    |
                    v
                Dashboard
~~~

Bảng mapping phải được lưu ở vùng riêng, với quyền hạn chế và audit. Analyst dùng token ở lớp phân tích, không cần quyền truy cập mapping.

### 7.3. Không dùng cùng token ở mọi nơi một cách mặc định

Nếu cùng một token được dùng ở nhiều domain, người có quyền truy cập nhiều bộ dữ liệu có thể liên kết hành vi của cá nhân giữa các hệ thống.

Có thể dùng token khác nhau theo mục đích hoặc domain:
- Token phân tích bán hàng.
- Token chăm sóc khách hàng.
- Token nghiên cứu.
- Token chia sẻ với đối tác.

Việc tách token giảm khả năng liên kết chéo nhưng tăng độ phức tạp quản trị. Cần xác định rõ ai có quyền liên kết các domain.

### 7.4. Quản lý vòng đời mapping

- Chỉ một nhóm được ủy quyền truy cập.
- Không copy mapping vào workbook hoặc dashboard.
- Ghi log thao tác tra cứu.
- Xác định thời hạn giữ token.
- Có quy trình thu hồi quyền.
- Có quy trình xóa mapping khi hết mục đích.
- Quản lý khóa và backup theo chính sách.
- Đánh giá tác động khi rotate key hoặc thay token service.

## 8. Masking và phân quyền ở cấp dữ liệu

### 8.1. Ba lớp kiểm soát khác nhau

| Kiểm soát | Bảo vệ điều gì? | Ví dụ |
|---|---|---|
| Row-level security (RLS) | Người dùng được xem dòng nào | Nhân viên chỉ xem vùng phụ trách |
| Column-level security (CLS/OLS) | Người dùng được xem cột nào | Analyst không thấy số định danh |
| Data masking | Giá trị nào được hiển thị | Email được che một phần |

Có thể kết hợp cả ba. Masking không thay thế RLS; RLS không tự ẩn cột; ẩn cột trong giao diện không nhất thiết ngăn query trực tiếp ở nguồn.

### 8.2. Bảo vệ ở lớp nguồn

Ưu tiên thực thi chính sách gần nguồn dữ liệu:
- Phân loại cột.
- Policy tags hoặc column-level permissions.
- Dynamic masking theo role.
- Row access policies.
- Dataset/project permissions.
- Audit log.

Nếu chỉ che dữ liệu trong một visual, người dùng có thể vẫn xem raw data qua export, Analyze in Excel, query khác hoặc kết nối trực tiếp nếu họ có quyền.

### 8.3. Ví dụ BigQuery

BigQuery hỗ trợ data masking theo cột thông qua data policies và policy tags. Tổ chức có thể cấu hình nhóm có quyền xem raw value, nhóm chỉ xem masked value và nhóm không có quyền truy cập cột.

Ví dụ phân quyền:
- Finance: full access vào trường định danh khi có nhiệm vụ được duyệt.
- BI Analyst: masked access.
- Marketing dashboard viewer: không có quyền đọc trường email/phone.

BigQuery row-level security có thể giới hạn các dòng theo user/group. Cần kiểm tra policy được gắn vào đúng bảng và role.

### 8.4. Ví dụ Power BI

Power BI có thể dùng:
- Row-level security để lọc dòng theo role.
- Object-level security để giới hạn bảng/cột trong semantic model.
- Sensitivity labels để phân loại và bảo vệ nội dung theo Microsoft Purview.

Lưu ý quan trọng:
- RLS trong Power BI áp dụng cho người dùng có workspace Viewer.
- Workspace Admin, Member và Contributor không bị RLS giới hạn như Viewer.
- Sensitivity label không tự biến dữ liệu thành ẩn danh.
- RLS không thay thế OLS nếu cần giới hạn cột.

Phải kiểm thử bằng đúng vai trò workspace và tài khoản người dùng thực tế.

### 8.5. Ví dụ Looker

Looker có thể dùng:
- access_filter kết hợp user attributes để giới hạn dòng.
- access_grant và required_access_grants để giới hạn Explore, join, view hoặc field.
- Quyền folder và model để giới hạn khả năng truy cập nội dung.

access_filter được khai báo ở từng Explore cần bảo vệ. Nếu bỏ sót một Explore, dữ liệu ở Explore đó có thể không được giới hạn như dự kiến.

### 8.6. Dynamic data masking không phải bảo vệ tuyệt đối

Một số cơ chế masking được áp dụng khi query chạy và trả về giá trị đã che cho người dùng không có quyền. Người có quyền cao hơn vẫn có thể xem raw value.

Dynamic masking giúp giảm lộ dữ liệu ngoài ý muốn, nhưng không tự ngăn người có quyền truy vấn suy luận thông tin hoặc kết hợp dữ liệu từ nguồn khác. Cần least privilege, auditing và kiểm soát query.

## 9. Xử lý dữ liệu trong pipeline BI

### 9.1. Các lớp dữ liệu

Một kiến trúc có thể gồm:

| Lớp | Nội dung | Quyền |
|---|---|---|
| Raw | Dữ liệu nguồn, có thể chứa định danh trực tiếp | Rất hạn chế |
| Restricted/PII | Bảng định danh và mapping token | Chỉ nhóm được ủy quyền |
| Curated | Dữ liệu đã chuẩn hóa, giảm trường | Theo mục đích |
| Analytics mart | Token, nhóm, chỉ số tổng hợp | Analyst theo role |
| Semantic model | Dimensions/measures đã quản trị | Người dùng theo role |
| Report/export | Kết quả hiển thị hoặc file tải xuống | Theo audience và sensitivity |

### 9.2. Không đưa raw PII vào mọi lớp

Khi tạo mart:
- Chọn đúng trường cần thiết.
- Thay customer_id bằng token nếu cần liên kết.
- Bỏ email, phone, full address nếu không cần.
- Generalize ngày sinh và vị trí.
- Loại nội dung free text chưa được kiểm tra.
- Ghi định nghĩa các trường đã biến đổi.

### 9.3. Ví dụ SQL tạo bảng tổng hợp

Ví dụ BigQuery SQL dưới đây minh họa báo cáo theo tháng, khu vực và nhóm sản phẩm. Bảng nguồn analytics đã được giả danh hóa và không chứa bảng mapping.

~~~sql
CREATE OR REPLACE TABLE analytics.sales_monthly_region AS
SELECT
  DATE_TRUNC(order_date, MONTH) AS order_month,
  province,
  product_category,
  COUNT(DISTINCT customer_token) AS customer_count,
  SUM(net_revenue) AS net_revenue,
  COUNT(DISTINCT order_id) AS order_count
FROM analytics.sales_pseudonymized
GROUP BY
  order_month,
  province,
  product_category
HAVING COUNT(DISTINCT customer_token) >= 10;
~~~

Điều kiện HAVING là ví dụ suppression cho nhóm có ít hơn 10 khách hàng. Ngưỡng thực tế phải được đánh giá theo dữ liệu và rủi ro. Nếu tổng hoặc các nhóm còn lại cho phép suy ra ô bị ẩn, cần complementary suppression hoặc gộp nhóm.

### 9.4. Không dùng token trong dashboard nếu không cần

Nếu dashboard chỉ hiển thị số khách hàng và doanh thu:
- Không đưa customer_token vào chart.
- Không thêm token vào tooltip.
- Không để token xuất hiện trong drill-through.
- Không cho export underlying data nếu không cần.
- Không đưa token vào tên file hoặc link.

Một trường được giả danh hóa vẫn là một khóa có thể liên kết dữ liệu; chỉ hiển thị nó khi có lý do phân tích.

### 9.5. Kiểm soát dữ liệu dẫn xuất

Dữ liệu dẫn xuất cũng có thể nhạy cảm:
- Nhóm khách hàng có nguy cơ tài chính.
- Dự đoán sức khỏe.
- Xác suất nghỉ việc.
- Mức chi tiêu của hộ gia đình.
- Điểm tín dụng hoặc khả năng thanh toán.

Không giả định dữ liệu dẫn xuất đã an toàn chỉ vì không còn tên hoặc email.

## 10. Bảo vệ dashboard và bản export

### 10.1. Những nơi định danh có thể xuất hiện

Kiểm tra:
- Chart dimension và metric.
- Tooltip.
- Drill-down.
- Drill-through.
- Filter controls.
- Search box.
- Table detail.
- Conditional formatting.
- Custom SQL.
- Calculated fields.
- Underlying data export.
- PDF/CSV/XLSX.
- Email subscription.
- Embedded report.
- API response.
- Screenshot và log.

### 10.2. Không chỉ che trên màn hình

Nếu email được che trong table visual nhưng export CSV trả về email gốc, chính sách vẫn có lỗ hổng.

Kiểm tra riêng:
- Export summarized data.
- Export underlying data.
- Analyze in Excel.
- Download workbook.
- Copy/paste.
- Print/PDF.
- Email delivery.
- API hoặc embedded query.

Giới hạn export theo nhu cầu và role. Với dữ liệu nhạy cảm, có thể cần tắt export hoặc yêu cầu phê duyệt.

### 10.3. Kiểm soát filter

Filter có thể tạo nhóm nhỏ:
- Một ngày.
- Một cửa hàng.
- Một sản phẩm hiếm.
- Một độ tuổi.
- Một nhân viên.

Nếu kết hợp filter tạo ra nhóm một người, suppression phải hoạt động trên kết quả cuối cùng, không chỉ trên một chart tổng hợp ban đầu.

### 10.4. Tooltip và drill-through

Không đặt email, số điện thoại hoặc mã định danh vào tooltip chỉ vì tiện cho người dùng.

Drill-through nên dẫn đến một màn hình có kiểm soát quyền riêng. Dashboard tổng hợp không nên mở raw detail cho mọi người xem.

### 10.5. Cache và bản sao

Masking ở query layer không nhất thiết tự bảo vệ:
- File đã export trước đó.
- Cache hoặc extract được tạo bằng quyền khác.
- Bản sao trong workbook cá nhân.
- Snapshot gửi qua email.
- Bảng staging hoặc log.
- File lưu cục bộ.

Xác định nơi dữ liệu được sao chép và chính sách xóa/retention cho từng bản.

## 11. Kiểm thử tính hữu ích và rủi ro riêng tư

### 11.1. Hai mục tiêu phải được kiểm tra song song

Một bản dữ liệu xử lý tốt cần:
- Giảm rủi ro nhận diện.
- Giữ đủ thông tin để trả lời câu hỏi phân tích.

Ẩn quá nhiều có thể khiến báo cáo không còn hữu ích. Giữ quá nhiều chi tiết có thể khiến cá nhân bị nhận diện. Cần đo cả hai.

### 11.2. Kiểm thử rủi ro

- Có định danh trực tiếp nào còn lại không?
- Có quasi-identifiers kết hợp tạo nhóm duy nhất không?
- Có nhóm quá nhỏ không?
- Có thể liên kết với nguồn ngoài không?
- Có thể suy ra thuộc tính nhạy cảm không?
- Có thể dùng nhiều filter để lấy chênh lệch không?
- Có token ổn định xuất hiện ở nhiều domain không?
- Người xem có quyền truy cập mapping hoặc raw source không?
- Export có lộ giá trị gốc không?
- Có log hoặc file tạm chứa định danh không?

### 11.3. Kiểm thử giá trị phân tích

- Tổng doanh thu có khớp nguồn trong phạm vi được phép không?
- Count có bị thay đổi do suppression không?
- Có mất nhóm quan trọng không?
- Tỷ lệ có còn tính đúng mẫu số không?
- Trend theo tháng có còn hữu ích không?
- Nhóm tuổi/khu vực có đủ chi tiết cho quyết định không?
- Có cần tăng độ chính xác cho nhóm người dùng được phê duyệt không?

Nếu suppression làm tổng không còn bằng tổng nguồn, hãy ghi rõ đó là chỉ số đã suppression, không trình bày như tổng chính xác.

### 11.4. Kiểm thử bằng tài khoản thực tế

Tạo nhóm kiểm thử:
- Data owner có quyền raw.
- Analyst có quyền pseudonymized.
- Manager có quyền xem tổng hợp theo vùng.
- Viewer chỉ có quyền dashboard.
- External/guest user nếu có chia sẻ ngoài tổ chức.

Với từng tài khoản:
1. Mở report.
2. Chọn filter.
3. Mở tooltip và drill-through.
4. Thử export.
5. Truy vấn hoặc dùng Analyze in Excel nếu được cấp quyền.
6. Kiểm tra chỉ thấy dữ liệu đúng role.
7. Thử truy cập trực tiếp data source nếu có quyền.
8. Xác nhận log ghi nhận truy cập phù hợp.

### 11.5. Kiểm thử âm (negative testing)

Không chỉ xác nhận người được phép thấy dữ liệu. Hãy kiểm tra người không được phép có thực sự không thấy:
- Raw email.
- Phone.
- Customer ID.
- Mapping table.
- Sensitive attributes.
- Rows ngoài phạm vi.
- Export underlying data.
- Các field bị ẩn qua API hoặc query khác.

## 12. Quy trình phát hành báo cáo có dữ liệu cá nhân

### 12.1. Bước 1 – Ghi mục đích

- Business purpose.
- Audience.
- Decision supported.
- Data fields required.
- Data cutoff.
- Retention.
- Export/delivery channels.

### 12.2. Bước 2 – Phân loại dữ liệu

Đánh dấu:
- Direct identifiers.
- Quasi-identifiers.
- Sensitive attributes.
- Derived sensitive attributes.
- Business-confidential fields.
- Fields not required.

### 12.3. Bước 3 – Chọn phương án

Quyết định:
- Remove.
- Aggregate.
- Generalize.
- Suppress.
- Pseudonymize/tokenize.
- Mask.
- Restrict access.
- Differential privacy hoặc synthetic data nếu phù hợp.

Có thể kết hợp nhiều kỹ thuật.

### 12.4. Bước 4 – Thiết kế quyền

- Row-level restrictions.
- Column-level restrictions.
- Data masking.
- Workspace/report permissions.
- Database roles.
- Export restrictions.
- Audit logging.

Không dựa hoàn toàn vào filter giao diện của dashboard để bảo vệ dữ liệu.

### 12.5. Bước 5 – Đánh giá disclosure risk

- Singling out.
- Linkability.
- Inference.
- Small-cell disclosure.
- Repeated-query risk.
- External data linkage.

Ghi lại giả định và giới hạn của đánh giá.

### 12.6. Bước 6 – Kiểm thử

- Reconciliation.
- Utility tests.
- Negative access tests.
- Export tests.
- RLS/OLS/masking tests.
- Re-identification review.

### 12.7. Bước 7 – Phê duyệt và phát hành

- Business owner xác nhận mục đích.
- Data owner xác nhận dữ liệu.
- Security/privacy owner đánh giá kiểm soát.
- Legal/DPO tham gia khi cần.
- Report owner ghi nhận phiên bản và người được cấp quyền.

### 12.8. Bước 8 – Giám sát sau phát hành

- Review access log.
- Theo dõi export/download.
- Kiểm tra thay đổi audience.
- Kiểm tra filter mới.
- Kiểm tra schema mới.
- Review nguy cơ tái nhận diện khi dữ liệu được kết hợp với nguồn mới.
- Rà soát quyền và retention định kỳ.

## 13. Quản trị, pháp lý và vòng đời dữ liệu

### 13.1. Quy định bảo vệ dữ liệu cá nhân tại Việt Nam

Tại thời điểm biên soạn bài này:
- Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 có hiệu lực từ ngày 01/01/2026.
- Nghị định 356/2025/NĐ-CP quy định chi tiết một số điều và biện pháp thi hành Luật, có hiệu lực từ ngày 01/01/2026.

Nhóm BI cần phối hợp với bộ phận pháp chế, DPO hoặc đầu mối bảo vệ dữ liệu của tổ chức để xác định:
- Mục đích và phạm vi xử lý.
- Cơ sở xử lý phù hợp.
- Thông báo và quyền của chủ thể dữ liệu.
- Loại dữ liệu và mức độ nhạy cảm.
- Thời hạn lưu trữ.
- Chia sẻ cho bên xử lý hoặc bên nhận dữ liệu.
- Chuyển dữ liệu xuyên biên giới nếu có.
- Hồ sơ đánh giá và nghĩa vụ áp dụng cho hoạt động cụ thể.

Không suy luận rằng một báo cáo đã mask hoặc hash là tự động đáp ứng mọi yêu cầu pháp lý. Việc xác định dữ liệu đã được khử nhận dạng và nghĩa vụ còn lại cần được đánh giá theo văn bản hiện hành và bối cảnh xử lý.

### 13.2. Purpose limitation

Không tái sử dụng dữ liệu cho mục đích khác chỉ vì đã có sẵn trong warehouse.

Ví dụ:
- Dữ liệu thu để xử lý đơn hàng không mặc nhiên được dùng cho mọi phân tích hành vi.
- Dữ liệu nhân sự không tự động được chia sẻ cho quản lý ngoài phạm vi cần thiết.
- Dữ liệu được pseudonymize vẫn có thể là dữ liệu cá nhân có khả năng liên kết.

### 13.3. Retention và deletion

Xác định:
- Raw identifiers giữ bao lâu?
- Token mapping giữ bao lâu?
- Analytics dataset giữ bao lâu?
- Extract và cache có thời hạn thế nào?
- Export file được lưu ở đâu?
- Bản sao email hoặc file tải về được quản lý ra sao?
- Khi hết mục đích, dữ liệu nào phải xóa hoặc hủy liên kết?

Không giữ mapping vô thời hạn nếu không còn mục đích và căn cứ phù hợp.

### 13.4. Vendor và cross-border processing

Nếu dữ liệu được xử lý bởi:
- BI SaaS.
- Cloud data warehouse.
- Connector bên thứ ba.
- Nhà cung cấp dịch vụ email.
- Công cụ nhúng báo cáo.
- Đối tác phân tích.

Cần kiểm tra hợp đồng, phạm vi truy cập, vị trí xử lý, quyền của nhà cung cấp, logging, retention và quy trình incident theo yêu cầu tổ chức và pháp luật hiện hành.

### 13.5. Privacy by design

Đưa yêu cầu bảo vệ dữ liệu vào ngay khi:
- Thiết kế schema.
- Tạo semantic model.
- Chọn dimension.
- Tạo calculated field.
- Thiết kế filter.
- Thiết kế drill-through.
- Cấu hình export.
- Tạo subscription.
- Chia sẻ dashboard.

Không chờ đến lúc dashboard hoàn tất mới tìm cách che các cột đã được đưa vào quá nhiều nơi.

## 14. Tình huống thực hành: dashboard phân tích khách hàng

Một doanh nghiệp bán lẻ muốn tạo dashboard cho đội Marketing để phân tích:
- Doanh thu theo tháng.
- Khách hàng theo tỉnh/thành.
- Nhóm tuổi.
- Category sản phẩm.
- Tỷ lệ khách quay lại.

Bảng nguồn có:
- customer_id.
- full_name.
- email.
- phone.
- date_of_birth.
- full_address.
- order_id.
- order_timestamp.
- province.
- product_category.
- net_revenue.

Đội Marketing không cần gọi trực tiếp khách hàng từ dashboard. Nhóm chăm sóc khách hàng có quy trình riêng để liên hệ khi được phân công.

### 14.1. Chọn trường cần giữ

Dashboard Marketing có thể dùng:
- customer_token.
- order_month.
- province.
- age_band.
- product_category.
- net_revenue.
- order_id hoặc chỉ số tổng hợp phù hợp.

Loại khỏi semantic model dùng chung:
- full_name.
- email.
- phone.
- full_address.
- date_of_birth chính xác.
- customer_id gốc.

### 14.2. Xử lý dữ liệu

- Tạo token customer qua dịch vụ được kiểm soát.
- Giữ bảng mapping trong vùng restricted.
- Chuyển date_of_birth thành age_band.
- Chuyển order_timestamp thành order_month.
- Giữ province thay cho full_address.
- Tổng hợp số khách hàng và doanh thu.
- Suppress nhóm có quá ít khách hàng.
- Không đưa token vào chart hoặc export.

### 14.3. Quyền truy cập

| Nhóm | Quyền |
|---|---|
| Data Steward | Quản lý nguồn và mapping theo phê duyệt |
| Marketing Analyst | Xem token và dữ liệu tổng hợp |
| Marketing Manager | Xem KPI theo vùng/category |
| Customer Service | Dùng hệ thống tác nghiệp riêng để xem thông tin liên hệ được phép |
| Dashboard Viewer | Chỉ xem báo cáo tổng hợp |

### 14.4. Kiểm tra trước phát hành

1. Đối soát doanh thu với nguồn.
2. Kiểm tra age_band và province không tạo nhóm quá nhỏ.
3. Kiểm tra customer_token không xuất hiện trong tooltip.
4. Kiểm tra export không chứa email/phone.
5. Kiểm tra filter kết hợp không thể cô lập một khách hàng.
6. Kiểm thử bằng tài khoản Marketing Analyst.
7. Kiểm thử bằng tài khoản Dashboard Viewer.
8. Xác nhận bảng mapping không thể truy cập từ workspace BI.

### 14.5. Kết quả mong đợi

Marketing có thể trả lời:
- Doanh thu tăng hay giảm theo tháng?
- Khu vực nào có nhiều khách hàng quay lại?
- Nhóm tuổi nào mua category nào?
- Tỷ lệ retention thay đổi thế nào?

Họ không cần biết tên, email hoặc số điện thoại của từng người để trả lời các câu hỏi này.

## 15. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Xóa tên nhưng giữ ngày sinh và địa chỉ chính xác | Có thể tái nhận diện qua quasi-identifiers | Tổng quát hóa và đánh giá tổ hợp thuộc tính |
| Coi customer_id là vô danh | Người có mapping có thể tra ngược | Tokenize và giới hạn bảng đối chiếu |
| Hash email bằng SHA-256 không khóa | Có thể dò bằng từ điển email phổ biến | Token ngẫu nhiên hoặc HMAC với khóa quản lý riêng |
| Coi masking là anonymization | Raw data vẫn tồn tại và có thể bị truy cập | Kết hợp quyền nguồn và đánh giá disclosure risk |
| Chỉ che trên chart | Export hoặc API vẫn lộ dữ liệu | Kiểm tra mọi kênh xuất dữ liệu |
| Ẩn cột trong Excel | Người dùng có thể bỏ ẩn hoặc đọc nguồn | Bảo vệ ở nguồn và quyền file |
| Dùng RLS để che cột | Người dùng vẫn có thể thấy cột | Dùng column-level/object-level security |
| Không kiểm tra quyền workspace Power BI | Admin/Member/Contributor có thể không bị RLS giới hạn | Phân quyền Viewer phù hợp và test role thực tế |
| Bỏ access_filter ở một Explore Looker | Explore đó có thể trả dữ liệu không giới hạn | Kiểm tra mọi Explore cần bảo vệ |
| Suppress nhóm nhỏ nhưng không suppress tổng bổ sung | Có thể suy ra giá trị đã ẩn | Complementary suppression |
| Dùng k-anonymity như bảo đảm tuyệt đối | Không ngăn mọi inference hoặc linkability | Đánh giá nhiều loại rủi ro và bối cảnh phát hành |
| Thêm nhiễu tùy ý rồi gọi differential privacy | Không có bảo đảm privacy được chứng minh | Dùng cơ chế, ngân sách và tham số được quản trị |
| Dùng synthetic data không kiểm tra | Có thể ghi nhớ hoặc tiết lộ mẫu dữ liệu thật | Kiểm tra leakage và disclosure risk |
| Token giống nhau giữa mọi hệ thống | Tăng khả năng liên kết chéo | Tách token theo domain/mục đích khi cần |
| Không quản lý tooltip/drill-through | Định danh lộ ở chi tiết | Kiểm tra toàn bộ interaction |
| Không xóa export cũ | Dữ liệu còn tồn tại ngoài hệ thống chính | Quản lý retention và bản sao |
| Chỉ test bằng admin | Không phát hiện trải nghiệm và quyền người dùng thực | Test bằng các role đại diện |
| Không đánh giá mục đích sử dụng | Giữ quá nhiều hoặc ẩn quá mức | Xác định business purpose và audience trước |

## 16. Bài tập thực hành

Dùng tình huống dashboard Marketing ở mục 14.

**Câu 1.** Phân biệt định danh trực tiếp và quasi-identifiers. Nêu ba ví dụ cho mỗi loại.

**Câu 2.** Phân biệt anonymization, pseudonymization và masking.

**Câu 3.** Vì sao customer_id không mặc nhiên là dữ liệu vô danh?

**Câu 4.** Vì sao hash trực tiếp email bằng SHA-256 không đủ để bảo vệ danh tính?

**Câu 5.** Dashboard doanh thu theo tỉnh/thành có cần full_address không? Giải thích.

**Câu 6.** Vì sao nhóm có dưới 10 khách hàng có thể cần suppression?

**Câu 7.** Complementary suppression xử lý nguy cơ gì?

**Câu 8.** K-anonymity giảm rủi ro nào và không giải quyết hết rủi ro nào?

**Câu 9.** L-diversity và T-closeness bổ sung điều gì?

**Câu 10.** Differential privacy khác với việc thêm một số ngẫu nhiên tùy ý thế nào?

**Câu 11.** Phân biệt RLS, CLS/OLS và data masking.

**Câu 12.** Vì sao Power BI RLS phải được kiểm tra theo workspace role?

**Câu 13.** Vì sao Looker access_filter phải có ở từng Explore cần bảo vệ?

**Câu 14.** Nêu các vị trí trong dashboard có thể làm lộ định danh ngoài chart chính.

**Câu 15.** Lập một checklist kiểm thử âm trước khi phát hành dashboard Marketing.

**Câu 16.** Vì sao bảng token mapping phải được lưu riêng và giới hạn quyền?

**Câu 17.** Nêu các vấn đề quản trị cần xác nhận theo quy định bảo vệ dữ liệu cá nhân hiện hành.

### Gợi ý tự đối chiếu

1. Định danh trực tiếp như tên, email, điện thoại; quasi-identifiers như ngày sinh, địa chỉ nhỏ, thời gian giao dịch.
2. Anonymization giảm khả năng nhận diện; pseudonymization thay ID bằng token nhưng có thể liên kết; masking che giá trị hiển thị.
3. Vì có thể tra ngược bằng mapping hoặc kết hợp nguồn khác.
4. Email có thể đoán được; kẻ tấn công hash danh sách email để đối chiếu.
5. Không; tỉnh/thành thường đủ cho câu hỏi tổng hợp.
6. Vì nhóm nhỏ có thể chứa rất ít cá nhân và dễ bị suy luận.
7. Ngăn tính ngược giá trị ô đã ẩn từ tổng và các ô còn lại.
8. Giảm singling out theo quasi-identifiers; không bảo vệ mọi inference, linkability và nguồn dữ liệu ngoài.
9. L-diversity tăng đa dạng thuộc tính nhạy cảm; T-closeness so sánh phân bố trong nhóm với phân bố chung.
10. Differential privacy cần cơ chế và ngân sách được định nghĩa, có bảo đảm toán học; nhiễu tùy ý không có bảo đảm.
11. RLS giới hạn dòng; CLS/OLS giới hạn cột/bảng; masking che giá trị.
12. RLS Power BI không giới hạn Admin, Member và Contributor như Viewer.
13. Vì access_filter áp dụng theo Explore; bỏ sót Explore có thể để dữ liệu không được lọc.
14. Tooltip, drill-through, filter, export, API, email, PDF và log.
15. Dùng tài khoản không có quyền để thử raw ID, email, phone, mapping, filter nhỏ và export.
16. Vì mapping cho phép liên kết token với danh tính thật.
17. Mục đích xử lý, cơ sở phù hợp, quyền chủ thể, loại dữ liệu, retention, chia sẻ, chuyển dữ liệu và đánh giá theo yêu cầu áp dụng.

### Checklist nghiệm thu ẩn danh hóa và che dữ liệu cá nhân

- [ ] Mục đích báo cáo và audience đã được ghi.
- [ ] Đã xác định trường tối thiểu cần thiết.
- [ ] Đã phân loại direct identifiers, quasi-identifiers và sensitive attributes.
- [ ] Đã kiểm tra dữ liệu suy luận và free-text.
- [ ] Đã quyết định loại bỏ, tổng hợp, tổng quát hóa, masking hay tokenization.
- [ ] Pseudonymization được phân biệt rõ với anonymization.
- [ ] Token mapping được lưu riêng và hạn chế quyền.
- [ ] Không dùng hash không khóa làm biện pháp ẩn danh duy nhất.
- [ ] Đã xem xét khả năng liên kết với dữ liệu bên ngoài.
- [ ] Đã đánh giá singling out, linkability và inference.
- [ ] Đã kiểm tra nhóm nhỏ và complementary suppression.
- [ ] K-anonymity/l-diversity hoặc phương pháp khác được dùng đúng phạm vi.
- [ ] Differential privacy chỉ được tuyên bố khi cơ chế và ngân sách được quản trị.
- [ ] RLS, CLS/OLS và masking được thiết kế theo đúng mục đích.
- [ ] Đã kiểm tra quyền ở database/warehouse và semantic model.
- [ ] Đã kiểm tra tooltip, drill-through, filter và export.
- [ ] Đã kiểm tra PDF, email, API và embedded report.
- [ ] Đã kiểm thử bằng tài khoản có quyền và không có quyền.
- [ ] Đã đối soát tính hữu ích và KPI sau biến đổi.
- [ ] Đã ghi retention và quy trình xóa mapping/export.
- [ ] Đã xác nhận yêu cầu pháp chế/DPO khi cần.
- [ ] Có owner phê duyệt trước khi phát hành.
- [ ] Có log và quy trình xử lý khi phát hiện lộ dữ liệu.

## 17. Tài liệu tham khảo chính thức

- [Luật số 91/2025/QH15 — Luật Bảo vệ dữ liệu cá nhân](https://vanban.chinhphu.vn/?docid=214590&pageid=27160): văn bản luật của Quốc hội, có hiệu lực từ ngày 01/01/2026.
- [Nghị định số 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160): quy định chi tiết một số điều và biện pháp thi hành Luật Bảo vệ dữ liệu cá nhân, có hiệu lực từ ngày 01/01/2026.
- [NIST SP 800-188 — De-Identifying Government Datasets: Techniques and Governance](https://csrc.nist.gov/pubs/sp/800/188/final): de-identification, quasi-identifiers, disclosure risk, k-anonymity, differential privacy và quản trị.
- [Google Cloud — Introduction to data masking in BigQuery](https://docs.cloud.google.com/bigquery/docs/column-data-masking-intro): masking theo cột, policy tags và phân tầng quyền.
- [Google Cloud — Introduction to row-level security in BigQuery](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro): giới hạn dòng theo user/group.
- [Microsoft Learn — Row-level security with Power BI](https://learn.microsoft.com/en-us/power-bi/service-admin-rls): vai trò, DAX filter, giới hạn workspace và kiểm thử role.
- [Microsoft Learn — Apply sensitivity labels in Power BI](https://learn.microsoft.com/en-us/power-bi/enterprise/service-security-apply-data-sensitivity-labels): phân loại và bảo vệ nội dung Power BI bằng sensitivity labels.
- [Microsoft Learn — Dynamic data masking in SQL Server](https://learn.microsoft.com/en-us/sql/relational-databases/security/dynamic-data-masking?view=sql-server-ver17): masking động và giới hạn bảo vệ trước truy vấn suy luận.
- [Google Cloud — Looker access_filter](https://docs.cloud.google.com/looker/docs/reference/param-explore-access-filter): giới hạn dòng bằng user attributes và access_filter theo Explore.
- [Google Cloud — User attributes in Looker](https://docs.cloud.google.com/looker/docs/admin-panel-users-user-attributes): gán thuộc tính người dùng và sử dụng trong filter/access control.

**Ghi nhớ:** Chọn kỹ thuật theo mục đích. Nếu không cần nhận diện cá nhân, hãy loại định danh và tổng hợp dữ liệu trước khi phát hành. Nếu cần theo dõi cùng một đối tượng, dùng token có kiểm soát và giữ mapping riêng. Nếu chỉ cần che thông tin trong giao diện, masking phải đi cùng phân quyền nguồn và kiểm soát export. Luôn kiểm tra khả năng tái nhận diện từ quasi-identifiers, filter kết hợp, tooltip, drill-through và bản sao dữ liệu. Một dashboard chỉ được phát hành khi vừa đáp ứng mục tiêu phân tích vừa có kiểm soát quyền và rủi ro riêng tư phù hợp.
