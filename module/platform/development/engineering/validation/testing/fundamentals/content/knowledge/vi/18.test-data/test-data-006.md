# Tạo dữ liệu tổng hợp thay vì phụ thuộc bản sao dữ liệu thật

**Chương:** Dữ liệu kiểm thử  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của dữ liệu kiểm thử và những rủi ro khi sao chép dữ liệu thật vào môi trường phát triển hoặc kiểm thử.
2. Phân biệt dữ liệu tổng hợp (synthetic data), dữ liệu giả lập theo kịch bản, dữ liệu đã che/masking, dữ liệu giả danh và dữ liệu đã ẩn danh.
3. Xác định dữ liệu cần thiết từ quy tắc nghiệp vụ, trạng thái, quan hệ, phân quyền và rủi ro của test case.
4. Tạo dữ liệu tổng hợp có cấu trúc, tính nhất quán và mức độ thực tế phù hợp với mục tiêu kiểm thử.
5. Sử dụng fixture, factory, builder, seed cố định và bộ sinh dữ liệu để tạo dữ liệu tái lập.
6. Bao phủ dữ liệu hợp lệ, không hợp lệ, giá trị biên, trạng thái hiếm, dữ liệu lớn và tình huống đồng thời.
7. Quản lý vòng đời dữ liệu, tính cô lập, cleanup và khả năng chạy song song mà không làm lộ dữ liệu thật.
8. Đánh giá giới hạn của dữ liệu tổng hợp và lựa chọn cách bổ sung bằng chứng khi cần dữ liệu gần với vận hành thực tế.

## 1. Vì sao dữ liệu kiểm thử quan trọng?

Một test case có thể có bước thực hiện rõ ràng nhưng vẫn không đáng tin nếu dữ liệu đầu vào không phù hợp. Ví dụ, muốn kiểm tra một khách hàng được áp dụng mức giảm giá dành cho thành viên hạng Gold, nhưng dữ liệu chỉ có khách hàng hạng Standard. Test không thể xác minh quy tắc cần kiểm tra.

Dữ liệu quyết định nhánh nào được thực thi, trạng thái nào được tạo, phép tính nào được áp dụng và kết quả nào có thể quan sát. Một bộ dữ liệu tốt cần:

- Đúng cấu trúc và kiểu dữ liệu mà hệ thống yêu cầu.
- Thỏa hoặc cố ý vi phạm các quy tắc nghiệp vụ cần kiểm tra.
- Có quan hệ nhất quán giữa các đối tượng.
- Có thể tái tạo khi chạy lại test.
- Được cô lập để test này không làm thay đổi kết quả test khác.
- Có kích thước và phân bố phù hợp với mục tiêu.
- Không làm lộ thông tin cá nhân, bí mật hoặc dữ liệu kinh doanh không cần thiết.

Nhiều nhóm chọn sao chép dữ liệu thật từ production vì dữ liệu có vẻ chân thực và đã tồn tại. Cách làm này có thể mang theo thông tin nhận dạng, lịch sử giao dịch, token, ghi chú riêng tư và các dữ liệu nhạy cảm khác. Nó cũng thường tạo ra một tập dữ liệu lớn, khó kiểm soát, khó reset và không có đủ các trường hợp biên cần thiết.

**Dữ liệu tổng hợp (synthetic data)** là dữ liệu được tạo ra có chủ đích để phục vụ kiểm thử, dựa trên schema, quy tắc, phân bố hoặc kịch bản cần đánh giá, thay vì lấy nguyên bản ghi của người dùng thật. Dữ liệu tổng hợp có thể được tạo thủ công cho một tình huống cụ thể hoặc sinh tự động từ factory, builder, generator hay công cụ chuyên dụng.

Mục tiêu không phải làm dữ liệu trông giống một khách hàng có thật. Mục tiêu là tạo ra dữ liệu đủ đại diện cho hành vi cần kiểm tra, đồng thời an toàn, có thể lặp lại và kiểm soát được.

## 2. Vì sao không nên phụ thuộc bản sao dữ liệu thật?

Sao chép dữ liệu thật vào môi trường kiểm thử có thể tạo ra nhiều vấn đề cùng lúc.

### 2.1. Rủi ro riêng tư và bảo mật

Một bản sao database có thể chứa:

- Họ tên, địa chỉ, email, số điện thoại.
- Thông tin tài khoản, định danh, hồ sơ cá nhân.
- Lịch sử mua hàng, thanh toán hoặc hoạt động.
- Nội dung trao đổi, ghi chú hỗ trợ và tệp đính kèm.
- Token, cookie, API key hoặc dữ liệu xác thực nếu quy trình xuất dữ liệu không được kiểm soát.
- Thông tin nội bộ, giá hợp đồng hoặc dữ liệu kinh doanh nhạy cảm.

Ẩn tên hoặc thay email chưa chắc đã loại bỏ mọi khả năng nhận diện. Một tổ hợp thuộc tính như ngày sinh, khu vực, nghề nghiệp và thời điểm giao dịch có thể vẫn giúp nhận ra một cá nhân. Dữ liệu thật còn có thể xuất hiện trong log, screenshot, file export hoặc artifact của CI.

### 2.2. Bản sao thường không đại diện cho trường hợp cần kiểm tra

Dữ liệu production phản ánh những gì đã xảy ra, không nhất thiết có đủ những gì test cần:

- Không có khách hàng ở đúng ngưỡng hạng thành viên.
- Không có giao dịch ở trạng thái hiếm.
- Thiếu giá trị null, rỗng, quá dài hoặc ngoài miền.
- Không có tổ hợp quyền đặc biệt.
- Không tạo được trạng thái lỗi hoặc timeout theo cách tái lập.
- Phân bố dữ liệu không phù hợp với kịch bản tải.

Test phụ thuộc vào một bản sao có thể chạy được hôm nay nhưng không còn chạy được sau khi dữ liệu bị thay đổi.

### 2.3. Khó tái lập và cô lập

Một người dùng thật có thể mua thêm hàng, đổi địa chỉ hoặc đóng tài khoản. Một đơn hàng có thể chuyển trạng thái do tác vụ nền. Nếu nhiều test cùng dùng một bản ghi, kết quả phụ thuộc vào thứ tự chạy và thời điểm.

Việc reset toàn bộ bản sao lớn cũng tốn thời gian và có thể ảnh hưởng nhiều nhóm. Một test cần một đơn PENDING có thể thất bại khi bản ghi đã chuyển PAID do job chạy trước đó.

### 2.4. Tốn chi phí và tạo phụ thuộc vận hành

Xuất, chuyển, lưu, làm sạch, đồng bộ và refresh dữ liệu production cần quy trình, quyền truy cập, thời gian và giám sát. Một bộ dữ liệu tổng hợp nhỏ, được quản lý bằng mã hoặc fixture, thường dễ dựng lại hơn và có thể chạy trên nhiều môi trường.

### 2.5. Dữ liệu thật có thể che giấu defect

Hệ thống có thể đã được tối ưu hoặc vô tình phụ thuộc vào một đặc điểm của dữ liệu hiện tại. Nếu chỉ chạy với dữ liệu quen thuộc, test có thể không phát hiện:

- Chuỗi Unicode hoặc ký tự đặc biệt.
- Giá trị null, trường thiếu hoặc định dạng bất thường.
- ID dài, trùng hoặc không theo thứ tự.
- Ngày tháng ở múi giờ khác.
- Dữ liệu có quan hệ không theo giả định của code.
- Số lượng lớn hoặc phân bố lệch.

Dữ liệu tổng hợp cho phép chủ động tạo các tình huống này.

## 3. Phân biệt các loại dữ liệu

Không phải mọi dữ liệu không chứa tên thật đều là dữ liệu tổng hợp. Cần phân biệt nguồn gốc và cách biến đổi.

| Loại dữ liệu | Cách hình thành | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Synthetic data** | Sinh mới từ quy tắc, schema, phân bố hoặc kịch bản | Chủ động, tái lập, có thể thiết kế biên và lỗi | Có thể thiếu tính đại diện nếu mô hình sinh quá đơn giản |
| **Fixture / scenario data** | Bộ dữ liệu nhỏ, xác định trước cho một test hoặc nhóm test | Dễ đọc, ổn định, giải thích được | Không phù hợp cho mọi quy mô hoặc mọi tổ hợp |
| **Factory / builder data** | Tạo đối tượng từ cấu hình mặc định có thể ghi đè | Giảm lặp, linh hoạt và dễ tạo biến thể | Factory quá thông minh có thể che giấu trạng thái thực |
| **Masked data** | Thay một số trường trong dữ liệu nguồn | Có thể giữ một phần cấu trúc hoặc phân bố | Quan hệ giữa trường có thể bị lộ hoặc trở nên không nhất quán |
| **Pseudonymized data** | Thay định danh bằng mã khác nhưng vẫn có khả năng liên kết qua bảng/khóa | Hữu ích trong một số quy trình phân tích được kiểm soát | Vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết hoặc tái nhận diện |
| **Anonymized data** | Biến đổi nhằm làm cho cá nhân không còn có thể được nhận diện theo tiêu chuẩn áp dụng | Có thể giảm rủi ro riêng tư | Khó bảo đảm tuyệt đối; tổ hợp dữ liệu và nguồn ngoài có thể tạo rủi ro tái nhận diện |
| **Production copy** | Sao chép nguyên hoặc gần nguyên dữ liệu vận hành | Có cấu trúc và phân bố thực tế | Rủi ro riêng tư, khó reset, có dữ liệu nhạy cảm và khó kiểm soát |

### 3.1. Masking không đồng nghĩa với synthetic

Ví dụ, thay một email thật bằng user001@example.test là masking một trường. Nếu giữ nguyên toàn bộ bản ghi, lịch sử giao dịch, địa chỉ, ghi chú và mối liên hệ với các bản ghi khác, dữ liệu vẫn bắt nguồn từ người dùng thật.

### 3.2. Pseudonymization không phải xóa hoàn toàn khả năng nhận diện

Nếu một bảng ánh xạ vẫn liên kết mã mới với khách hàng thật, dữ liệu vẫn có thể được quy về cá nhân bởi bên giữ bảng đó hoặc qua một nguồn liên quan. Không nên coi dữ liệu giả danh là dữ liệu tổng hợp.

### 3.3. Synthetic data cũng cần được đánh giá

Dữ liệu được sinh từ mô hình học trên dữ liệu thật không tự động an toàn. Nếu mô hình ghi nhớ hoặc tái tạo bản ghi hiếm, đầu ra có thể chứa thông tin nhạy cảm. Dữ liệu tổng hợp cần được thiết kế và đánh giá để tránh sao chép nguyên mẫu, bí mật hoặc thuộc tính nhận diện.

## 4. Xác định dữ liệu cần có từ test case

Không nên tạo dữ liệu trước rồi cố tìm test để dùng. Hãy bắt đầu từ hành vi cần xác minh.

### 4.1. Từ mục tiêu đến dữ liệu

Với mỗi test case, xác định:

1. Đối tượng nghiệp vụ nào tham gia?
2. Những trường nào ảnh hưởng đến quyết định?
3. Trạng thái ban đầu là gì?
4. Quan hệ giữa các đối tượng ra sao?
5. Giá trị nào hợp lệ, không hợp lệ và ở ranh giới?
6. Có vai trò, quyền hoặc tenant nào liên quan?
7. Cần dữ liệu lịch sử hay trạng thái đã phát sinh trước đó?
8. Có yếu tố thời gian, múi giờ, locale hoặc thứ tự sự kiện không?
9. Dữ liệu cần được giữ lại, thay đổi hay dọn sau test?

### 4.2. Tạo dữ liệu tối thiểu nhưng đủ điều kiện

Ví dụ test tính giảm giá cho thành viên Gold:

- Một khách hàng ở hạng Gold.
- Một sản phẩm có giá xác định.
- Một giỏ hàng với số lượng cụ thể.
- Một chương trình giảm giá đang hiệu lực.
- Một cấu hình thuế/phí đã biết.

Không cần tạo hàng nghìn khách hàng nếu test chỉ xác minh công thức cho một tình huống. Dữ liệu tối thiểu giúp test dễ hiểu và failure dễ chẩn đoán.

### 4.3. Tách dữ liệu nền và dữ liệu riêng của test

- **Dữ liệu nền (reference/seed data):** danh mục, vai trò, loại tiền, cấu hình hoặc mã trạng thái cần có cho nhiều test.
- **Dữ liệu riêng của test:** khách hàng, đơn hàng, giao dịch và bản ghi được tạo để kiểm tra một kịch bản.

Dữ liệu nền cần ổn định, có phiên bản và được tạo theo quy trình seed. Dữ liệu riêng nên được tạo trong setup và dọn trong teardown hoặc được gắn nhãn theo test run.

## 5. Tạo dữ liệu tổng hợp có cấu trúc và nhất quán

Dữ liệu có thể hợp lệ về kiểu nhưng vẫn sai về nghiệp vụ. Ví dụ, một đơn hàng tham chiếu khách hàng không tồn tại; giao dịch có currency khác với đơn; hoặc đơn đã SHIPPED nhưng không có địa chỉ giao hàng.

### 5.1. Tôn trọng schema và ràng buộc dữ liệu

Kiểm tra:

- Kiểu dữ liệu, độ dài và định dạng.
- Trường bắt buộc, nullable và default.
- Unique constraint.
- Foreign key và quan hệ.
- Enum hoặc tập giá trị được phép.
- Quy tắc ngày tháng và thứ tự thời gian.
- Độ chính xác số thập phân và đơn vị đo.

### 5.2. Tôn trọng bất biến nghiệp vụ

Ví dụ:

- Ngày kết thúc hợp đồng không trước ngày bắt đầu.
- Tổng tiền đơn bằng tổng dòng hàng, phí, thuế và giảm giá theo quy tắc.
- Số lượng tồn kho không âm.
- Giao dịch REFUNDED phải liên kết với giao dịch đã thu tiền.
- Người dùng thuộc tenant A không tham chiếu dữ liệu riêng của tenant B.
- Token hết hạn không thể được sử dụng như token còn hiệu lực.

### 5.3. Tạo dữ liệu liên quan theo một kịch bản

Thay vì tạo từng bảng độc lập, hãy tạo một scenario có ngữ nghĩa:

~~~text
Scenario: đơn hàng đã thanh toán
  Customer:
    id: customer-test-001
    tier: GOLD
    active: true
  Product:
    id: product-test-001
    unit_price: 200000
    available_quantity: 5
  Order:
    id: order-test-001
    customer_id: customer-test-001
    status: PAID
    currency: VND
    quantity: 2
  Payment:
    id: payment-test-001
    order_id: order-test-001
    status: CAPTURED
    amount: 400000
    currency: VND
~~~

Các giá trị chỉ minh họa. Khi có thuế, phí hoặc khuyến mãi, cần tính tổng theo quy tắc đã xác nhận. Scenario giúp nhìn thấy quan hệ giữa đối tượng và tránh tạo bản ghi rời rạc.

### 5.4. Không ép mọi test dùng một bộ dữ liệu khổng lồ

Một bộ dữ liệu dùng chung cho mọi test dễ trở nên khó hiểu và tạo phụ thuộc ẩn. Hãy tạo scenario nhỏ theo mục tiêu, tái sử dụng builder hoặc factory để giảm lặp, và chỉ chia sẻ dữ liệu nền thực sự ổn định.

## 6. Tạo dữ liệu bao phủ các trường hợp quan trọng

Một bộ dữ liệu tổng hợp tốt không chỉ có những bản ghi “đẹp”. Nó cần thể hiện các phân vùng, biên và trạng thái có rủi ro.

### 6.1. Phân hoạch tương đương

Với trường số lượng từ 1 đến 100:

| Phân hoạch | Giá trị ví dụ | Expected |
|---|---:|---|
| Dưới miền hợp lệ | 0 | Từ chối |
| Trong miền hợp lệ | 25 | Chấp nhận nếu đủ tồn |
| Trên miền hợp lệ | 101 | Từ chối |
| Sai kiểu | abc | Lỗi validation |
| Thiếu/null | null | Từ chối theo hợp đồng |

Chọn đại diện từ mỗi phân hoạch để giảm số test nhưng vẫn kiểm tra được quy tắc.

### 6.2. Giá trị biên

Với miền 1 đến 100, tạo 0, 1, 2, 99, 100 và 101. Với ngày hiệu lực, tạo thời điểm ngay trước, tại và sau ngưỡng. Với chuỗi, kiểm tra độ dài tối đa và ký tự Unicode. Với tiền, kiểm tra đơn vị nhỏ nhất và quy tắc làm tròn.

### 6.3. Trạng thái và chuyển trạng thái

Tạo dữ liệu cho:

- DRAFT, PENDING, APPROVED, DECLINED, CANCELLED.
- Đã hết hạn và còn hiệu lực.
- Đã xử lý và chưa xử lý.
- Đang giữ tài nguyên và đã giải phóng.
- Có quyền và không có quyền.
- Bản ghi bị xóa mềm và đang hoạt động.

Không chỉ tạo mỗi trạng thái độc lập; cần tạo các cặp trạng thái và sự kiện để kiểm tra chuyển trạng thái hợp lệ và không hợp lệ.

### 6.4. Dữ liệu lỗi và dữ liệu bất thường

Ví dụ:

- Chuỗi rỗng, khoảng trắng, ký tự điều khiển.
- Unicode kết hợp, emoji, ký tự có dấu.
- Số âm, số rất lớn, số thập phân nhiều chữ số.
- Timestamp không hợp lệ hoặc nằm ở múi giờ khác.
- ID không tồn tại, trùng hoặc sai định dạng.
- Payload thiếu trường, thừa trường hoặc sai schema.
- Tệp rỗng, quá lớn, phần mở rộng không khớp nội dung.

Dữ liệu bất thường phải được tạo trong phạm vi an toàn, không chứa mã độc hoặc payload gây hại cho môi trường dùng chung.

### 6.5. Dữ liệu hiếm và tổ hợp điều kiện

Một số defect chỉ xuất hiện khi nhiều điều kiện kết hợp, ví dụ:

- Khách hàng Gold dùng mã giảm giá đúng ngày hết hạn.
- Đơn có nhiều dòng hàng, một dòng hết tồn trong lúc checkout.
- Tài khoản bị khóa nhưng session cũ vẫn còn.
- Callback đến lặp sau khi đơn đã hủy.
- Hai người cùng giữ sản phẩm cuối.

Không nhất thiết tạo mọi tổ hợp. Dùng bảng quyết định, pairwise hoặc ưu tiên theo rủi ro để chọn tập đại diện.

## 7. Các cách tạo dữ liệu tổng hợp

### 7.1. Fixture cố định

Fixture là bộ dữ liệu xác định trước, phù hợp với test cần tính rõ ràng và tái lập cao.

Ưu điểm:

- Dễ đọc và dễ review.
- Kết quả ổn định.
- Phù hợp với test nghiệp vụ quan trọng.

Giới hạn:

- Dễ lặp và khó mở rộng nếu quá nhiều bản ghi.
- Có thể bỏ sót biến thể nếu fixture chỉ chứa happy path.
- Dữ liệu tĩnh cần được cập nhật khi schema thay đổi.

### 7.2. Factory và builder

Factory tạo đối tượng với giá trị mặc định hợp lệ; builder cho phép khai báo các thuộc tính quan trọng của scenario.

Ví dụ pseudocode:

~~~typescript
const customer = customerFactory()
  .withTier("GOLD")
  .active()
  .build();

const order = orderBuilder()
  .forCustomer(customer)
  .withItem(product, 2)
  .withStatus("PENDING_PAYMENT")
  .build();
~~~

Giá trị mặc định nên tạo ra một đối tượng hợp lệ. Test chỉ ghi đè những trường liên quan tới mục tiêu. Tránh factory tự tạo quá nhiều đối tượng hoặc side effect ẩn khiến người đọc không biết dữ liệu thực sự được tạo.

### 7.3. Generator theo quy tắc

Generator tạo nhiều giá trị theo miền và ràng buộc:

- Email ở domain dành cho kiểm thử.
- Ngày tháng trong một khoảng đã định.
- Số lượng trong miền hợp lệ.
- Tên và chuỗi Unicode từ bộ dữ liệu giả.
- Quan hệ cha-con với ID nhất quán.

Generator cần kiểm tra đầu ra theo schema và bất biến. Một bộ sinh ngẫu nhiên không bảo đảm dữ liệu hợp lệ nếu không áp dụng ràng buộc.

### 7.4. Property-based testing

Property-based testing sinh nhiều đầu vào để kiểm tra một thuộc tính tổng quát thay vì chỉ một ví dụ.

Ví dụ thuộc tính:

- Tổng tiền không âm với mọi giỏ hợp lệ.
- Số lượng sau khi đặt không vượt quy tắc tồn kho.
- Áp dụng cùng idempotency key không tạo thêm giao dịch.
- Chuỗi được chuẩn hóa không làm mất ký tự hợp lệ.

Khi một đầu vào làm test thất bại, framework có thể thu nhỏ (shrink) dữ liệu để tìm trường hợp đơn giản nhất tái hiện lỗi. Cần lưu seed và ví dụ thất bại để chạy lại.

### 7.5. Sinh dữ liệu theo phân bố

Với kiểm thử hiệu năng hoặc dung lượng, dữ liệu cần có số lượng và phân bố phù hợp:

- Số lượng khách hàng, đơn và sản phẩm.
- Tỷ lệ trạng thái đơn.
- Số dòng hàng trung bình và tối đa.
- Phân bố ngày tạo và lịch sử.
- Mức độ trùng lặp hoặc độ lệch giữa các tenant.

Không nên sinh toàn bộ bản ghi giống nhau nếu workload thật có độ đa dạng. Tuy nhiên, phân bố cần dựa trên mục tiêu và số liệu đã được phép sử dụng, không cần sao chép bản ghi cá nhân.

### 7.6. Kết hợp nhiều phương pháp

Một bộ kiểm thử thường dùng:

- Fixture cố định cho các scenario trọng yếu.
- Factory/builder để tạo dữ liệu nền và đối tượng liên quan.
- Generator để tạo biến thể và biên.
- Property-based test để kiểm tra thuộc tính tổng quát.
- Dataset lớn tổng hợp để đánh giá hiệu năng.

## 8. Tính thực tế mà không sao chép người dùng thật

Dữ liệu tổng hợp cần đủ gần với quy tắc và cấu trúc thực tế để phát hiện defect. Nhưng “trông giống thật” không đồng nghĩa với sao chép một cá nhân.

### 8.1. Dùng miền dữ liệu dành cho kiểm thử

- Email dùng domain dành cho test như example.test theo cấu hình môi trường.
- Số điện thoại dùng dải số được quy định cho môi trường thử hoặc giá trị giả không thể liên lạc.
- Địa chỉ là dữ liệu hư cấu, không gắn với cá nhân thật.
- Tài khoản dùng username và định danh test.
- Tệp đính kèm chứa nội dung tổng hợp, không lấy hồ sơ thật.

Đối với định dạng hoặc checksum cần hợp lệ, có thể tạo giá trị đáp ứng cấu trúc mà không trỏ tới một định danh thật. Phải bảo đảm hệ thống test không gửi email, SMS hoặc giao dịch ra ngoài ngoài ý muốn.

### 8.2. Giữ phân bố và tương quan có ý nghĩa

Ví dụ khách hàng Gold thường có số đơn cao hơn khách hàng mới. Nếu generator tạo mọi khách hàng Gold với số đơn bằng 0, dữ liệu có thể hợp lệ theo schema nhưng không phản ánh quy tắc cần kiểm tra.

Có thể giữ các quan hệ tổng quát:

- Tài khoản mới có lịch sử ngắn.
- Đơn hoàn tất có timestamp và payment reference phù hợp.
- Giao dịch refund liên kết với giao dịch capture.
- Sản phẩm ngừng kinh doanh không nhận đơn mới.

Không cần dùng đúng các giá trị hoặc chuỗi sự kiện của một khách hàng thật. Hãy tạo các quan hệ theo quy tắc nghiệp vụ.

### 8.3. Dùng dữ liệu tổng hợp có kiểm soát cho AI/ML

Nếu dữ liệu được tạo từ mô hình hoặc thuật toán học từ dữ liệu thật:

- Xem xét khả năng ghi nhớ bản ghi hiếm.
- Kiểm tra đầu ra có tái tạo thông tin nhận diện hoặc bí mật không.
- Không đưa dữ liệu nhạy cảm vào prompt hoặc dịch vụ bên ngoài nếu chưa được phép.
- Đánh giá sai lệch phân bố và nhóm bị thiếu.
- Ghi rõ dữ liệu được sinh theo phương pháp nào và giới hạn sử dụng.

Synthetic không tự động đồng nghĩa với an toàn, đại diện hoặc không thiên lệch.

## 9. Ví dụ thực hành: tạo bộ dữ liệu tổng hợp cho mua hàng

### 9.1. Mục tiêu kiểm thử

Kiểm tra quy tắc đặt hàng:

1. Khách hàng hoạt động có thể đặt sản phẩm còn hàng.
2. Thành viên Gold được giảm giá theo chính sách.
3. Đơn chỉ chuyển PAID khi gateway sandbox xác nhận.
4. Không tạo charge trùng khi retry.
5. Không bán vượt tồn kho.

### 9.2. Danh sách scenario

| Scenario | Customer | Product stock | Payment | Mục tiêu |
|---|---|---:|---|---|
| S1 | GOLD, active | 5 | APPROVED | Happy path và giảm giá |
| S2 | STANDARD, active | 5 | APPROVED | Không áp dụng ưu đãi Gold |
| S3 | GOLD, active | 0 | Chưa gọi | Hết hàng |
| S4 | GOLD, active | 5 | DECLINED | Từ chối thanh toán |
| S5 | GOLD, active | 5 | Timeout sau xử lý | Đối soát, không charge trùng |
| S6 | GOLD, locked | 5 | Chưa gọi | Không cho tài khoản bị khóa đặt hàng |

Các scenario dùng ID, tên, email và transaction reference được sinh mới cho môi trường thử. Không cần sao chép khách hàng hoặc giao dịch thật.

### 9.3. Ví dụ dữ liệu dưới dạng JSON

~~~json
{
  "scenarioId": "ORDER-GOLD-APPROVED-001",
  "customer": {
    "id": "cust-test-001",
    "email": "gold-buyer-001@example.test",
    "tier": "GOLD",
    "status": "ACTIVE"
  },
  "product": {
    "id": "prod-test-001",
    "unitPrice": 200000,
    "currency": "VND",
    "availableQuantity": 5
  },
  "cart": {
    "items": [
      {
        "productId": "prod-test-001",
        "quantity": 2
      }
    ],
    "promotionCode": "GOLD-TEST-10"
  },
  "payment": {
    "provider": "SANDBOX",
    "result": "APPROVED",
    "idempotencyKey": "order-test-run-001"
  }
}
~~~

### 9.4. Kiểm tra dữ liệu trước khi chạy

Trước khi thực thi, xác minh:

- Customer ID là duy nhất trong namespace test.
- Email thuộc domain test và không gửi ra ngoài.
- Product tồn tại và có đủ số lượng.
- Promotion code được cấu hình cho đúng hạng thành viên và thời hạn.
- Currency và đơn vị tiền nhất quán.
- Tổng tiền dự kiến được tính độc lập theo quy tắc đã duyệt.
- Idempotency key không bị dùng bởi test khác.
- Gateway endpoint đang trỏ sandbox.

### 9.5. Expected và bằng chứng

Với S1:

- Đơn được tạo với đúng customer và product.
- Giá, giảm giá và tổng tiền khớp expected.
- Gateway sandbox trả APPROVED.
- Một payment transaction được liên kết với đơn.
- Đơn chuyển PAID.
- Tồn kho được cập nhật đúng một lần.
- Event và thông báo theo hợp đồng được tạo đúng.

Với S5:

- Response timeout không được xem ngay là thất bại giao dịch.
- Hệ thống tra cứu theo idempotency key hoặc transaction reference.
- Chỉ có một charge thành công.
- Đơn đạt trạng thái cuối đúng sau đối soát.

## 10. Tái lập dữ liệu và kiểm soát ngẫu nhiên

Dữ liệu ngẫu nhiên có ích để mở rộng biến thể, nhưng nếu không kiểm soát seed, test thất bại có thể khó tái hiện.

### 10.1. Seed cố định

Seed là giá trị khởi tạo cho bộ sinh giả ngẫu nhiên. Dùng cùng seed và cùng thuật toán giúp tạo lại cùng chuỗi dữ liệu trong cùng điều kiện.

~~~typescript
const seed = 481516;
const random = createSeededRandom(seed);
const customer = customerFactory({ random }).build();
const cart = cartFactory({ random, customer }).build();
~~~

Khi test thất bại, ghi seed, phiên bản generator, cấu hình và scenario ID. Không chỉ ghi “test random bị lỗi”.

### 10.2. Tái lập còn phụ thuộc môi trường

Cùng seed chưa chắc tạo cùng kết quả nếu:

- Phiên bản thư viện generator thay đổi.
- Thứ tự gọi hàm random khác.
- Múi giờ hoặc locale khác.
- Đồng hồ hệ thống thay đổi.
- Dữ liệu nền hoặc schema khác.
- Test chạy song song và chia sẻ generator.

Vì vậy, cần ghi cả seed lẫn phiên bản, cấu hình và dữ liệu nền liên quan. Với test nghiệp vụ quan trọng, nên dùng fixture hoặc scenario có giá trị cố định.

### 10.3. Kiểm soát thời gian

Không nên dựa vào thời gian hiện tại của máy cho mọi test. Dùng clock giả lập hoặc thời điểm cố định khi kiểm tra:

- Token hết hạn.
- Ngày bắt đầu/kết thúc khuyến mãi.
- Kỳ thanh toán.
- Chuyển ngày và múi giờ.
- Thời gian lưu giữ hoặc SLA.

Nếu cần kiểm tra hành vi thật của scheduler, phải có test riêng với đồng hồ và môi trường được kiểm soát.

## 11. Cô lập dữ liệu giữa các test và lần chạy

### 11.1. Dùng namespace riêng

Gắn định danh theo test run, chẳng hạn:

- run-20261214-order-001
- tenant hoặc account test riêng.
- prefix cho object storage và queue.
- tag cho bản ghi được tạo bởi suite.

ID nên duy nhất trong phạm vi hệ thống và không chứa thông tin cá nhân thật.

### 11.2. Tránh phụ thuộc thứ tự

Mỗi test cần chuẩn bị dữ liệu mà nó cần. Không nên giả định:

- Test trước đã tạo customer.
- Một test khác chưa thay đổi tồn kho.
- Job nền chưa xử lý event.
- Database còn nguyên sau lần chạy trước.

Nếu chia sẻ dữ liệu nền, giữ dữ liệu đó bất biến trong thời gian suite chạy và tách dữ liệu ghi mới theo từng test.

### 11.3. Chạy song song

Khi nhiều worker hoặc test process cùng chạy:

- Dùng ID và namespace riêng.
- Tránh cập nhật cùng một bản ghi.
- Dùng transaction hoặc API setup có tính cô lập khi phù hợp.
- Không để cleanup của test A xóa dữ liệu test B.
- Giới hạn tài nguyên dùng chung như tài khoản, mailbox và sandbox quota.
- Nếu mục tiêu là kiểm tra race condition, tạo test cạnh tranh chuyên biệt với barrier và expected rõ.

### 11.4. Dọn dữ liệu

Cleanup nên:

1. Thu thập bằng chứng trước.
2. Xác định chính xác các đối tượng do test tạo.
3. Dọn theo thứ tự quan hệ và dependency.
4. Xử lý message/job đang chờ theo quy trình.
5. Ghi nhận lỗi cleanup riêng.
6. Không xóa dữ liệu dùng chung hoặc dữ liệu ngoài namespace.

Một số side effect như email sandbox hoặc audit event không thể xóa. Hãy dùng sink riêng hoặc đánh dấu dữ liệu thử thay vì giả định mọi thứ có thể rollback.

## 12. Quản lý dữ liệu cho các mục tiêu kiểm thử khác nhau

| Mục tiêu | Đặc điểm dữ liệu cần có | Cách tạo phù hợp |
|---|---|---|
| Functional | Giá trị hợp lệ, không hợp lệ, biên và trạng thái | Fixture, builder, generator |
| Integration | ID và quan hệ nhất quán qua nhiều thành phần | Scenario factory, seed và setup API |
| E2E | Tài khoản, dữ liệu nghiệp vụ và dependency sandbox | Fixture theo hành trình, namespace riêng |
| Security | Vai trò, quyền, tenant, token và trạng thái truy cập | Bộ tài khoản tổng hợp theo ma trận quyền |
| Performance | Quy mô, phân bố và tương quan dữ liệu gần workload mục tiêu | Bulk generator, seed theo phân bố |
| Recovery | Trạng thái giữa chừng, event lặp, timeout và dữ liệu chưa hoàn tất | Fault scenario, event fixture và generator |
| Compatibility | Locale, encoding, timezone, thiết bị và định dạng | Bộ dữ liệu đa ngôn ngữ, ngày giờ và định dạng |
| Accessibility/usability | Nội dung, vai trò, nhãn, trạng thái và tác vụ đại diện | Scenario theo hành trình người dùng |

Không có một dataset duy nhất phù hợp cho mọi loại test. Hãy tạo tập dữ liệu nhỏ cho test chức năng, tập quan hệ cho integration, dữ liệu có phân bố cho performance và dữ liệu theo vai trò cho security.

## 13. Khi nào có thể cần dữ liệu gần với production?

Một số rủi ro phụ thuộc vào quy mô, phân bố hoặc đặc điểm dữ liệu vận hành. Dữ liệu tổng hợp có thể chưa mô hình hóa đầy đủ mọi quan hệ hoặc độ lệch của dữ liệu thật.

Trước hết, hãy thử:

- Tạo phân bố tổng hợp dựa trên thống kê đã được phép sử dụng.
- Tạo các quan hệ và trạng thái hiếm theo quy tắc.
- Tạo dataset lớn với kích thước và độ lệch có chủ đích.
- So sánh hành vi và metric tổng hợp với ngưỡng mục tiêu.
- Dùng canary, synthetic monitoring hoặc thử nghiệm an toàn trên production nếu phù hợp.

Nếu một dự án thực sự cần dữ liệu nguồn gần production, đó là một quyết định riêng cần quy trình phê duyệt, đánh giá quyền riêng tư/bảo mật, giới hạn trường dữ liệu, masking/biến đổi phù hợp, kiểm soát truy cập, thời hạn lưu giữ và kiểm tra khả năng tái nhận diện. Việc che một vài trường không tự động làm dữ liệu an toàn.

Trong phạm vi bài học này, dữ liệu tổng hợp là lựa chọn mặc định để thiết kế test case và dựng môi trường. Mọi ngoại lệ dùng dữ liệu nguồn cần được người có thẩm quyền đánh giá và phê duyệt theo chính sách của tổ chức.

## 14. Những lỗi thường gặp khi tạo dữ liệu tổng hợp

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Sinh dữ liệu ngẫu nhiên không có ràng buộc | Bản ghi sai schema hoặc bất biến | Sinh theo schema và domain rule |
| Dùng một fixture cho mọi test | Thiếu nhánh và phụ thuộc ngầm | Tạo scenario riêng theo mục tiêu |
| Factory tạo quá nhiều side effect | Khó hiểu setup và khó dọn | Giữ factory đơn giản, khai báo rõ quan hệ |
| Không lưu seed | Không tái hiện được failure | Ghi seed, phiên bản generator và cấu hình |
| Chỉ sinh happy path | Bỏ sót biên và trạng thái lỗi | Bổ sung phân hoạch, biên và scenario rủi ro |
| Dùng dữ liệu thật rồi chỉ đổi tên | Vẫn có thể nhận diện hoặc rò rỉ | Tạo mới từ quy tắc, đánh giá dữ liệu biến đổi |
| Dữ liệu không nhất quán giữa service | Test lỗi do setup, không phải hành vi cần thử | Dùng scenario builder và xác minh quan hệ |
| Chia sẻ bản ghi giữa test song song | Race và kết quả không ổn định | Namespace, ID và dữ liệu riêng |
| Cleanup quá rộng | Xóa dữ liệu của test khác | Gắn owner/run ID và dọn theo phạm vi |
| Gửi email/SMS thật từ dữ liệu giả | Tác động ra ngoài môi trường test | Dùng sink, sandbox và chặn outbound mặc định |
| Dataset lớn nhưng phân bố không thực tế | Kết quả performance không đại diện | Mô hình hóa workload và phân bố |
| Cho rằng synthetic luôn an toàn | Có thể lộ dữ liệu nếu generator ghi nhớ nguồn | Đánh giá nguồn, phương pháp và đầu ra |

## 15. Checklist tạo và sử dụng dữ liệu kiểm thử

### Trước khi tạo

- [ ] Mục tiêu test và các điều kiện cần có đã rõ.
- [ ] Đã xác định schema, quan hệ và bất biến.
- [ ] Đã chọn dữ liệu nền và dữ liệu riêng cho test.
- [ ] Đã xác định giá trị hợp lệ, biên, không hợp lệ và trạng thái hiếm.
- [ ] Đã chọn phương pháp fixture, factory, builder hoặc generator.
- [ ] Không cần sao chép dữ liệu cá nhân thật cho kịch bản.

### Khi tạo và chạy

- [ ] Dữ liệu có ID duy nhất và quan hệ nhất quán.
- [ ] Email, số điện thoại và địa chỉ thuộc bộ dữ liệu dành cho test.
- [ ] Không có credential, token hoặc bí mật thật.
- [ ] Seed và phiên bản generator được ghi khi dùng ngẫu nhiên.
- [ ] Dữ liệu được cô lập giữa test và test run.
- [ ] Dependency được cấu hình sandbox hoặc sink an toàn.
- [ ] Assertion kiểm tra cả dữ liệu lẫn hành vi cần thiết.

### Sau khi chạy

- [ ] Bằng chứng được lưu trước cleanup.
- [ ] Cleanup chỉ tác động dữ liệu do test tạo.
- [ ] Lỗi cleanup được ghi nhận riêng.
- [ ] Dataset nền có phiên bản và cách tái tạo.
- [ ] Giới hạn về tính đại diện được ghi trong báo cáo.

## 16. Bài tập vận dụng

### Bài tập 1 — Thiết kế dữ liệu cho quy tắc thành viên

**Tình huống:** Thành viên Silver được giảm 5%, Gold được giảm 10%; đơn tối thiểu 200.000 đồng mới được áp mã. Hãy tạo các scenario tổng hợp để kiểm tra quy tắc.

**Gợi ý đáp án:**

- Silver với tổng 200.000: kiểm tra mức giảm 5%.
- Gold với tổng 200.000: kiểm tra mức giảm 10%.
- Gold với tổng 199.999: kiểm tra không đủ điều kiện.
- Standard với tổng 200.000: kiểm tra không có ưu đãi thành viên.
- Gold với mã hết hạn: kiểm tra từ chối mã.
- Gold với mã đã dùng hết quota: kiểm tra giới hạn.

Mỗi scenario dùng customer ID, order ID và mã thử riêng; expected tính độc lập theo quy tắc đã duyệt.

### Bài tập 2 — Phân biệt synthetic và masked data

**Tình huống:** Nhóm export database thật, thay tên và email bằng chuỗi giả, nhưng giữ nguyên địa chỉ, lịch sử đơn và ghi chú hỗ trợ.

Đây có phải dữ liệu tổng hợp không? Nêu rủi ro và phương án cải thiện.

**Gợi ý đáp án:**

Đây chủ yếu là dữ liệu đã masking một số trường, không phải dữ liệu tổng hợp hoàn toàn. Các trường còn lại và tổ hợp thuộc tính có thể nhận diện người dùng hoặc tiết lộ thông tin nhạy cảm. Nên tạo customer, order, address và support note mới theo schema/quy tắc; nếu cần giữ phân bố, dùng thống kê tổng hợp đã được phép và kiểm tra rủi ro tái nhận diện.

### Bài tập 3 — Tái lập lỗi từ dữ liệu ngẫu nhiên

**Tình huống:** Property-based test thất bại với một giỏ hàng ngẫu nhiên, nhưng lần chạy sau không tái hiện.

Hãy nêu thông tin cần lưu và cách tái hiện.

**Gợi ý đáp án:**

- Seed và phiên bản generator/framework.
- Scenario ID và dữ liệu đầu vào đã shrink.
- Build/commit, cấu hình, locale, timezone và clock.
- Thứ tự thao tác hoặc event nếu có concurrency.
- Log/trace và expected.
- Tạo fixture cố định từ đầu vào thất bại để tái hiện; sau đó giữ property test để tiếp tục khám phá.

### Bài tập 4 — Tạo dữ liệu cho kiểm thử đồng thời

**Tình huống:** Kho còn một sản phẩm. Hai người mua cùng gửi yêu cầu đặt sản phẩm.

Hãy mô tả dữ liệu cần tạo, cách thực thi và bất biến cần xác minh.

**Gợi ý đáp án:**

- Hai customer tổng hợp độc lập, hai giỏ hàng riêng, một product có stock = 1.
- Dùng barrier để hai request bắt đầu gần như đồng thời.
- Ghi request ID, order ID, reservation ID và timestamp.
- Bất biến: tối đa một reservation thành công; không có tồn kho âm; đơn còn lại nhận kết quả hết hàng hoặc trạng thái phù hợp; không charge người không được cấp hàng theo quy tắc.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Synthetic data là gì?  
**Đáp án:** Dữ liệu được tạo mới từ schema, quy tắc, phân bố hoặc kịch bản nhằm phục vụ kiểm thử, không sao chép nguyên bản ghi người dùng thật.

**Câu 2.** Đổi tên và email trong bản sao database có biến dữ liệu đó thành synthetic data không?  
**Đáp án:** Không. Đó là masking một số trường; các thuộc tính và quan hệ còn lại vẫn có thể bắt nguồn từ người thật và tạo rủi ro nhận diện.

**Câu 3.** Vì sao dữ liệu cần giữ quan hệ và bất biến nghiệp vụ?  
**Đáp án:** Để test chạy trên trạng thái hợp lệ hoặc trạng thái lỗi được chủ động thiết kế, tránh failure do setup không nhất quán.

**Câu 4.** Seed có tác dụng gì?  
**Đáp án:** Giúp tái tạo chuỗi dữ liệu giả ngẫu nhiên trong cùng điều kiện; cần lưu thêm phiên bản generator và cấu hình.

**Câu 5.** Khi nào dùng fixture, khi nào dùng generator?  
**Đáp án:** Fixture phù hợp scenario quan trọng cần rõ và ổn định; generator phù hợp tạo nhiều biến thể, dữ liệu biên hoặc quy mô lớn có ràng buộc.

**Câu 6.** Dữ liệu tổng hợp có luôn an toàn không?  
**Đáp án:** Không. Phải xem nguồn và phương pháp sinh; mô hình học từ dữ liệu thật có thể ghi nhớ hoặc tái tạo thông tin nhạy cảm.

**Câu 7.** Vì sao cần namespace riêng khi chạy song song?  
**Đáp án:** Để test không ghi đè, xóa hoặc thay đổi dữ liệu của test khác, từ đó giữ kết quả ổn định và tái lập.

## Ghi nhớ

Dữ liệu kiểm thử quyết định nhánh nào được thực thi và bằng chứng nào có thể thu thập. Hãy tạo dữ liệu tổng hợp từ schema, quy tắc nghiệp vụ và mục tiêu test; giữ quan hệ, bất biến, phân bố và trạng thái phù hợp. Dùng fixture cho scenario quan trọng, factory/builder để tạo đối tượng liên quan, generator và property-based testing cho biến thể, seed để tái lập.

Không xem masking hoặc pseudonymization là đồng nghĩa với synthetic data, và không mặc định dữ liệu tổng hợp luôn an toàn. Cô lập dữ liệu theo test run, dùng endpoint/sink thử nghiệm, lưu bằng chứng trước cleanup và ghi rõ giới hạn đại diện. Dữ liệu tốt giúp test an toàn, dễ lặp, dễ chẩn đoán và chủ động bao phủ các tình huống mà bản sao dữ liệu thật có thể không chứa.
