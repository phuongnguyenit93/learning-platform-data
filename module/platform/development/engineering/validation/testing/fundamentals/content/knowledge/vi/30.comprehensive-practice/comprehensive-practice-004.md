# Thiết kế các ca đại diện cho dữ liệu thông thường, biên và không hợp lệ

> **Chương: Thực hành tổng hợp** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một bộ test có giá trị không cần thử mọi giá trị có thể xuất hiện. Nó cần chọn các trường hợp đại diện đủ tốt để phát hiện những cách hệ thống có thể xử lý sai dữ liệu. Equivalence partitioning giúp chia miền đầu vào thành các lớp được kỳ vọng xử lý tương tự; boundary value analysis tập trung vào điểm sát giới hạn, nơi lỗi so sánh và kiểm tra thường xuất hiện; kỹ thuật kết hợp giúp kiểm tra tương tác giữa nhiều điều kiện mà không tạo ra toàn bộ tích Descartes. Bài học này hướng dẫn thiết kế test cho dữ liệu thông thường, biên và không hợp lệ, xác định oracle và expected result, kiểm tra error handling, rồi giải thích vì sao từng trường hợp được chọn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu thông thường, dữ liệu biên và dữ liệu không hợp lệ.
2. Xác định miền đầu vào và chia thành các equivalence partitions có căn cứ.
3. Áp dụng boundary value analysis cho miền số, chuỗi, ngày giờ và số lượng.
4. Xây dựng invalid classes cho lỗi cú pháp, kiểu dữ liệu, miền giá trị, trạng thái và quyền.
5. Dùng decision table và pairwise testing để chọn tổ hợp điều kiện có rủi ro.
6. Xác định oracle, expected result và observation point trước khi thực thi.
7. Kiểm tra error handling, mã lỗi, thông báo và việc không tạo side effect ngoài ý muốn.
8. Thiết kế test data có thể tái tạo, cô lập và truy vết.
9. Giải thích coverage rationale: mỗi test đại diện cho lớp, biên hoặc tương tác nào.
10. Đánh giá giới hạn của bộ test và bổ sung trường hợp theo rủi ro thay vì chỉ tăng số lượng.

## 2. Ba nhóm dữ liệu cần có trong một bộ test

### 2.1. Dữ liệu thông thường (normal data)

Là dữ liệu hợp lệ, nằm trong miền được hỗ trợ và đại diện cho cách sử dụng phổ biến.

Ví dụ:

- Số tiền nằm giữa mức tối thiểu và tối đa.
- Email có cú pháp hợp lệ và domain được chấp nhận.
- Ngày nằm trong khoảng đặt lịch được hỗ trợ.
- Tài khoản đang hoạt động và có đủ quyền.
- Số lượng hàng hóa là số nguyên dương, không vượt tồn kho.

Normal data xác minh đường đi phổ biến và giúp phát hiện lỗi chức năng cơ bản. Tuy nhiên, chỉ thử dữ liệu thông thường thường bỏ sót lỗi ở ranh giới và đường xử lý lỗi.

### 2.2. Dữ liệu biên (boundary data)

Là dữ liệu ở sát hoặc ngay tại ranh giới giữa các miền xử lý. Ví dụ với miền số nguyên từ 1 đến 8:

- Ngay dưới biên: 0.
- Tại biên dưới: 1.
- Ngay trên biên dưới: 2.
- Một giá trị giữa miền: 4.
- Ngay dưới biên trên: 7.
- Tại biên trên: 8.
- Ngay trên biên: 9.

Lỗi thường xuất hiện ở các điểm này do dùng nhầm toán tử lớn hơn/thấp hơn, sai kiểu làm tròn, lệch đơn vị, off-by-one hoặc xử lý inclusive/exclusive không nhất quán.

### 2.3. Dữ liệu không hợp lệ (invalid data)

Là dữ liệu vi phạm cú pháp, kiểu, miền giá trị, trạng thái hoặc quy tắc nghiệp vụ.

Ví dụ:

- Số tiền âm hoặc bằng 0 khi quy định yêu cầu số dương.
- Chuỗi chứa ký tự không thể phân tích thành số.
- Thiếu trường bắt buộc hoặc gửi null.
- Tài khoản bị khóa.
- Người nhận không tồn tại.
- Request không có quyền hoặc dùng sai tenant.

Invalid data không chỉ là dữ liệu sai định dạng. Một giá trị có cú pháp hợp lệ vẫn có thể không hợp lệ theo nghiệp vụ, chẳng hạn số tiền vượt hạn mức còn lại.

### 2.4. Một test có thể thuộc nhiều nhóm

Giá trị đúng bằng giới hạn trên có thể là dữ liệu hợp lệ biên; giá trị cao hơn một đơn vị là invalid boundary. Phân loại phụ thuộc rule:

- Nếu miền là từ 1 đến 8, giá trị 8 là biên hợp lệ.
- Giá trị 9 là biên không hợp lệ.
- Chuỗi "8" có thể hợp lệ nếu contract chấp nhận chuỗi số, nhưng không hợp lệ nếu JSON schema yêu cầu integer.

Không phân loại chỉ theo vẻ ngoài của dữ liệu. Hãy dựa trên contract và quy tắc có hiệu lực.

## 3. Bắt đầu từ test basis và oracle

Trước khi chọn dữ liệu, xác định điều gì làm kết quả trở thành đúng hoặc sai.

### 3.1. Test basis

Test basis có thể là:

- Requirement và acceptance criteria đã phê duyệt.
- API/schema contract.
- Bảng quyết định nghiệp vụ.
- State machine hoặc mô hình chuyển trạng thái.
- Chính sách, tiêu chuẩn hoặc giới hạn vận hành.
- Quy tắc được owner xác nhận, có version và phạm vi áp dụng.

Nếu requirement mâu thuẫn hoặc chưa xác định cách xử lý biên, cần làm rõ trước khi chốt expected result. Không lấy hành vi hiện tại của implementation làm oracle duy nhất.

### 3.2. Oracle và expected result

Oracle là nguồn hoặc phương pháp xác định kết quả đúng. Expected result phải cụ thể theo từng trường hợp:

- Kết quả trả về.
- Mã lỗi hoặc trạng thái HTTP.
- Trạng thái dữ liệu sau thao tác.
- Side effect được phép hoặc bị cấm.
- Thông báo cho người dùng nếu thuộc contract.
- Thời gian hoàn tất nếu có SLA.

Ví dụ, với input không hợp lệ, expected result không chỉ là “có lỗi”. Có thể cần xác minh:

1. Request bị từ chối với mã lỗi đã quy định.
2. Error code ổn định để client xử lý.
3. Message không tiết lộ thông tin nội bộ.
4. Không tạo giao dịch hoặc trừ số dư.
5. Log/audit được ghi theo chính sách.

### 3.3. Độc lập giữa expected và actual

Không dùng cùng hàm production để tính expected rồi so sánh với output của chính hàm đó. Cách này có thể lặp lại cùng defect ở cả hai phía. Expected nên được lấy từ requirement, bảng tham chiếu được phê duyệt, phép tính độc lập hoặc ví dụ tính tay đã review.

## 4. Equivalence partitioning

Equivalence partitioning (EP) chia miền input thành các lớp mà các giá trị trong cùng lớp được kỳ vọng xử lý theo cùng quy tắc. Thay vì thử mọi giá trị, chọn một hoặc một số đại diện có lý do cho mỗi lớp.

### 4.1. Chia lớp hợp lệ và không hợp lệ

Giả sử trường quantity nhận số nguyên từ 1 đến 8:

| Lớp | Miền giá trị | Loại | Expected behavior |
| --- | --- | --- | --- |
| EP-V1 | Integer từ 1 đến 8 | Hợp lệ | Chấp nhận nếu tồn kho đủ |
| EP-I1 | Integer nhỏ hơn 1 | Không hợp lệ | Từ chối theo lỗi range |
| EP-I2 | Integer lớn hơn 8 | Không hợp lệ | Từ chối theo lỗi range |
| EP-I3 | Decimal | Không hợp lệ nếu contract yêu cầu integer | Từ chối kiểu/format |
| EP-I4 | Chuỗi không phải số | Không hợp lệ | Từ chối parse/type |
| EP-I5 | Null hoặc thiếu trường | Theo contract; invalid nếu bắt buộc | Từ chối validation |

Đại diện có thể là:

- EP-V1: 4.
- EP-I1: 0.
- EP-I2: 9.
- EP-I3: 2.5.
- EP-I4: "abc".
- EP-I5: null hoặc không gửi field.

Một đại diện chỉ đủ nếu các giá trị trong lớp thực sự có cùng quy tắc và cùng kết quả. Nếu lớp hợp lệ có nhiều nhánh nghiệp vụ, cần chia nhỏ thêm.

### 4.2. Chia lớp theo nhiều chiều

Với email:

- Cú pháp hợp lệ, domain được phép.
- Cú pháp hợp lệ nhưng domain bị chặn.
- Thiếu dấu phân tách hoặc phần local/domain.
- Có khoảng trắng hoặc ký tự không hỗ trợ.
- Vượt độ dài tối đa.
- Trường rỗng/null/không được gửi.

Không gộp mọi email sai vào một lớp nếu hệ thống có thể trả lỗi khác nhau hoặc xử lý khác nhau.

### 4.3. Khi nào cần chia một lớp thành nhiều lớp?

Tách lớp nếu:

- Expected result khác nhau.
- Một lớp có nhiều rule hoặc nhánh xử lý.
- Các giá trị có rủi ro khác nhau.
- Một lớp phụ thuộc trạng thái hoặc quyền khác.
- Một giá trị đại diện không thể phát hiện lỗi ở các phần còn lại.

Ví dụ, số tiền âm và số tiền vượt hạn mức đều không hợp lệ, nhưng có thể thuộc hai rule khác nhau và cần error code khác nhau. Chúng nên là hai lớp riêng.

### 4.4. Giới hạn của equivalence partitioning

EP không chứng minh mọi giá trị trong lớp đều đúng. Nó dựa trên giả định rằng các giá trị cùng lớp được xử lý tương tự. Nếu có ngưỡng ẩn, rule theo từng khu vực hoặc kiểu dữ liệu đặc biệt, cần bổ sung lớp và test khác.

## 5. Boundary value analysis

Boundary value analysis (BVA) tập trung vào giá trị tại ranh giới và ngay sát ranh giới của một miền. Với lỗi off-by-one, BVA thường có khả năng phát hiện tốt hơn việc chọn ngẫu nhiên nhiều giá trị ở giữa miền.

### 5.1. Miền số nguyên đóng

Nếu miền hợp lệ là \(min \le x \le max\), các điểm cơ bản:

- \(min-1\): ngay dưới biên dưới, không hợp lệ.
- \(min\): đúng biên dưới, hợp lệ.
- \(min+1\): ngay trên biên dưới, hợp lệ.
- Giá trị giữa miền: đại diện normal.
- \(max-1\): ngay dưới biên trên, hợp lệ.
- \(max\): đúng biên trên, hợp lệ.
- \(max+1\): ngay trên biên trên, không hợp lệ.

Đây là cách chọn robust boundary values thường dùng. Có thể giảm số trường hợp khi rủi ro thấp hoặc mở rộng khi có nhiều điều kiện tương tác.

### 5.2. Biên mở và biên đóng

Phân biệt:

- \(x \ge min\): min được chấp nhận.
- \(x > min\): min bị từ chối.
- \(x \le max\): max được chấp nhận.
- \(x < max\): max bị từ chối.

Đừng suy ra tính inclusive chỉ từ cách viết tự nhiên như “tối thiểu”, “tối đa” nếu requirement chưa định nghĩa rõ.

### 5.3. Biên cho số thập phân

Với số tiền hoặc tỷ lệ có precision:

- Xác định đơn vị nhỏ nhất được phép.
- Xác định scale/decimal places.
- Kiểm tra đúng biên và đơn vị nhỏ nhất ở hai phía.
- Xác định rounding mode và thời điểm làm tròn.

Ví dụ miền tiền có hai chữ số thập phân: nếu min là 10.00, các giá trị 9.99, 10.00, 10.01 có ý nghĩa. Không dùng floating-point tùy tiện để so sánh tiền; dùng kiểu decimal hoặc integer minor units theo contract.

### 5.4. Biên cho ngày và thời gian

Kiểm tra:

- Ngay trước, đúng tại và ngay sau thời điểm bắt đầu.
- Ngay trước, đúng tại và ngay sau thời điểm kết thúc.
- Chuyển ngày ở timezone nghiệp vụ.
- Cuối tháng, cuối năm và năm nhuận khi có rule lịch.
- DST nếu hệ thống áp dụng timezone có chuyển đổi giờ.

Expected result cần xác định instant, timezone và quy tắc inclusive/exclusive.

### 5.5. Biên cho độ dài chuỗi và kích thước file

Nếu chuỗi tối đa 100 ký tự:

- 99, 100, 101 ký tự.
- Chuỗi rỗng/null nếu có quy tắc riêng.
- Unicode có ký tự tổ hợp hoặc emoji nếu cách đếm là byte/code point/grapheme.

Với file tối đa 10 MB, cần xác định MB là 10^6 hay MiB là 2^20 byte, tính theo file nén hay không nén, và kiểm tra đúng đơn vị trong contract.

### 5.6. Không chỉ kiểm tra giá trị biên đơn lẻ

Boundary của một field có thể tương tác với field khác. Ví dụ amount đúng mức tối đa nhưng daily limit còn lại thấp hơn. Cần test riêng boundary của amount và boundary của remaining limit, sau đó chọn các tổ hợp quan trọng.

## 6. Invalid classes và error handling

Dữ liệu không hợp lệ nên được phân loại theo nguyên nhân và quy tắc xử lý.

### 6.1. Các nhóm invalid phổ biến

| Nhóm | Ví dụ | Hướng kiểm tra |
| --- | --- | --- |
| Missing | Thiếu field bắt buộc | Validation và error contract |
| Null/empty | null, chuỗi rỗng | Phân biệt null, empty và omitted |
| Type | Gửi chuỗi thay vì integer | Schema/type validation |
| Syntax/format | Ngày sai định dạng, ký tự lạ | Parser và format rule |
| Range | Âm, bằng 0, vượt min/max | Range validation |
| Precision | Quá nhiều chữ số thập phân | Precision/rounding rule |
| Semantic | Currency không hỗ trợ | Business validation |
| State | Account locked, order already paid | State transition rule |
| Authorization | User thiếu quyền | Access control |
| Cross-field | Start date sau end date | Quan hệ giữa nhiều field |
| Resource | ID không tồn tại, quota hết | Lookup/quota rule |
| Concurrency/idempotency | Request lặp hoặc tranh chấp | Duplicate handling và invariant |

### 6.2. Error handling cần được kiểm tra ở nhiều khía cạnh

Một test invalid data nên xác minh:

1. Hệ thống từ chối input theo contract.
2. Error code/type đúng và ổn định.
3. Message đủ rõ cho đối tượng nhận, không tiết lộ stack trace hoặc secret.
4. Trường lỗi hoặc vị trí lỗi được chỉ ra nếu contract hỗ trợ.
5. Không phát sinh side effect ngoài ý muốn.
6. Log/audit/metric được ghi theo yêu cầu.
7. Hệ thống vẫn tiếp tục phục vụ request hợp lệ sau lỗi.

### 6.3. Không kiểm tra quá cứng nội dung message

Nếu message có thể được bản địa hóa hoặc thay đổi câu chữ, ưu tiên kiểm tra error code, field path và contract ổn định. Chỉ kiểm tra exact text khi nội dung đó là một phần yêu cầu được phê duyệt.

### 6.4. Không để lộ thông tin nhạy cảm

Với lỗi đăng nhập hoặc quyền:

- Không trả về chi tiết giúp dò tài khoản nếu policy không cho phép.
- Không đưa token, password hoặc secret vào response/log.
- Kiểm tra dữ liệu nhạy cảm được che theo policy.
- Xác minh request bị từ chối không tạo session hoặc thay đổi trạng thái bảo vệ.

### 6.5. Kiểm tra không có side effect

Nếu request bị từ chối, expected result có thể gồm:

- Không tạo transaction.
- Không trừ số dư.
- Không giữ hàng.
- Không phát event nghiệp vụ thành công.
- Không gửi notification thành công.

Chỉ kiểm tra HTTP 400 hoặc 422 là chưa đủ nếu thao tác có thể đã tạo side effect trước khi trả lỗi.

## 7. Kết hợp điều kiện: decision table và pairwise

Khi có nhiều điều kiện, số tổ hợp tăng nhanh. Nếu có 5 yếu tố, mỗi yếu tố 3 giá trị, toàn bộ tổ hợp có \(3^5=243\) trường hợp. Không phải lúc nào cũng cần chạy hết, nhưng cần có lý do cho cách chọn.

### 7.1. Decision table

Decision table liệt kê điều kiện và hành động/kết quả tương ứng. Nó phù hợp khi rule phụ thuộc nhiều điều kiện và thứ tự ưu tiên.

Ví dụ rule chuyển tiền:

- Tài khoản phải ACTIVE.
- KYC phải VERIFIED.
- Người nhận phải ACTIVE.
- Số tiền không vượt hạn mức còn lại.

| Rule | Account active | KYC verified | Recipient active | Limit đủ | Expected |
| --- | --- | --- | --- | --- | --- |
| R1 | Có | Có | Có | Có | Chấp nhận |
| R2 | Không | Có | Có | Có | Từ chối account |
| R3 | Có | Không | Có | Có | Từ chối KYC |
| R4 | Có | Có | Không | Có | Từ chối recipient |
| R5 | Có | Có | Có | Không | Từ chối limit |

Đây là các rule một điều kiện lỗi tại một thời điểm để xác định rõ nguyên nhân. Nếu nhiều điều kiện cùng sai, expected error precedence phải được định nghĩa; không tự đoán thứ tự.

### 7.2. Pairwise testing

Pairwise chọn tập test sao cho mọi cặp giá trị giữa hai yếu tố đều xuất hiện ít nhất một lần. Nó có thể giảm số lượng test so với exhaustive combinations khi tương tác chủ yếu xảy ra theo cặp.

Pairwise không bảo đảm phát hiện mọi lỗi phụ thuộc ba hoặc nhiều yếu tố cùng lúc. Với rủi ro cao, rule phức tạp hoặc lịch sử defect cho thấy tương tác nhiều chiều, cần thêm targeted combinations hoặc exhaustive testing trong phạm vi nhỏ.

### 7.3. Khi nào dùng exhaustive combinations?

Ưu tiên exhaustive khi:

- Số tổ hợp nhỏ.
- Mỗi tổ hợp có hậu quả cao.
- Rule có nhiều tương tác và không thể giả định pairwise đủ.
- Không gian trạng thái hữu hạn và có thể kiểm tra toàn bộ.

Nếu không thể exhaustive:

- Phân tích risk.
- Chọn decision table cho rule.
- Dùng pairwise cho yếu tố độc lập tương đối.
- Bổ sung case cho biên và tương tác critical.
- Ghi rõ tổ hợp chưa được kiểm tra.

### 7.4. Tránh tổ hợp không thể xảy ra

Một số tổ hợp không hợp lệ theo mô hình nghiệp vụ. Ví dụ account chưa được tạo thì không thể có trạng thái đã xác minh KYC. Đánh dấu constraint và không tạo test vô nghĩa, trừ khi mục tiêu là kiểm tra xử lý dữ liệu hỏng tại boundary.

## 8. Quy trình thiết kế test data đại diện

1. Đọc requirement/contract và xác định field, trạng thái, rule.
2. Ghi miền giá trị hợp lệ, đơn vị, precision và biên.
3. Chia valid/invalid equivalence partitions.
4. Chọn representative values cho từng lớp.
5. Bổ sung BVA cho mọi biên có rủi ro.
6. Liệt kê các điều kiện tương tác và constraint.
7. Dùng decision table, pairwise hoặc exhaustive theo rủi ro.
8. Xác định oracle và expected result cho từng case.
9. Xác định observation point và side effect cần kiểm tra.
10. Chuẩn bị data/setup có thể tái tạo, cô lập và cleanup.
11. Trace từng case tới requirement/risk.
12. Review gap: lớp nào, biên nào, tổ hợp nào chưa có bằng chứng?

### 8.1. Test case cần mô tả được lý do chọn

Ngoài input và expected, ghi thêm:

- Partition ID hoặc boundary được đại diện.
- Requirement/risk ID.
- Điều kiện tiền đề.
- Kết quả quan sát.
- Side effect cần có/không được có.
- Lý do ưu tiên.

Nhờ đó, khi rule thay đổi, nhóm biết test nào bị ảnh hưởng và không phải suy luận lại từ tên test.

## 9. Worked example: thiết kế test cho số tiền chuyển khoản

Ví dụ giả định để minh họa phương pháp. Trong một hệ thống thật, các giới hạn và mã lỗi phải lấy từ requirement đã phê duyệt.

### 9.1. Test basis của ví dụ

API chuyển tiền nội bộ có quy tắc:

1. amount là số nguyên VND.
2. Số tiền hợp lệ từ 10.000 đến 50.000.000 VND, bao gồm cả hai biên.
3. Tài khoản gửi phải ACTIVE và KYC VERIFIED.
4. Người nhận phải ACTIVE.
5. amount không được lớn hơn hạn mức chuyển tiền còn lại trong ngày.
6. Khi thành công, hệ thống tạo đúng một transfer và ghi nợ đúng một lần.
7. Khi validation thất bại, không tạo transfer và không ghi nợ.

Để ví dụ rõ ràng, giả định contract trả error code riêng cho từng nhóm: AMOUNT_REQUIRED, AMOUNT_TYPE_INVALID, AMOUNT_OUT_OF_RANGE, ACCOUNT_NOT_ACTIVE, KYC_REQUIRED, RECIPIENT_NOT_ACTIVE và DAILY_LIMIT_EXCEEDED. Thứ tự ưu tiên khi nhiều điều kiện cùng sai cần được định nghĩa riêng; các test dưới đây cố ý chỉ làm sai một điều kiện mỗi lần.

### 9.2. Xác định equivalence partitions

| ID | Điều kiện | Partition | Đại diện | Expected |
| --- | --- | --- | --- | --- |
| A-V1 | Integer trong [10.000, 50.000.000] | Số tiền hợp lệ | 1.000.000 | Qua kiểm tra amount |
| A-I1 | Thiếu/null | Không có amount | null/omitted | AMOUNT_REQUIRED |
| A-I2 | Không phải integer | Sai kiểu | "100000", 10000.5, true | AMOUNT_TYPE_INVALID theo JSON contract |
| A-I3 | Integer nhỏ hơn 10.000 | Dưới min | 9.999 | AMOUNT_OUT_OF_RANGE |
| A-I4 | Integer lớn hơn 50.000.000 | Trên max | 50.000.001 | AMOUNT_OUT_OF_RANGE |
| A-I5 | Giá trị không parse/overflow | Ngoài biểu diễn hỗ trợ | Chuỗi số quá lớn | Từ chối theo schema/validation contract |

Lưu ý: Nếu API contract cho phép chuỗi số hoặc decimal có quy tắc làm tròn, phải thay đổi partition và expected theo contract đó. Không mặc định mọi API đều từ chối cùng một kiểu dữ liệu.

### 9.3. Boundary value analysis

Với miền đóng [10.000, 50.000.000] VND:

| Test ID | Amount (VND) | Vị trí | Expected |
| --- | ---: | --- | --- |
| B1 | 9.999 | min - 1 | Từ chối |
| B2 | 10.000 | min | Chấp nhận nếu các điều kiện khác hợp lệ |
| B3 | 10.001 | min + 1 | Chấp nhận nếu các điều kiện khác hợp lệ |
| B4 | 30.000.000 | Bên trong miền | Chấp nhận nếu các điều kiện khác hợp lệ |
| B5 | 49.999.999 | max - 1 | Chấp nhận nếu các điều kiện khác hợp lệ |
| B6 | 50.000.000 | max | Chấp nhận nếu các điều kiện khác hợp lệ |
| B7 | 50.000.001 | max + 1 | Từ chối |

Các case B2, B3, B5 và B6 cần account, recipient và daily limit hợp lệ để không bị một rule khác chặn trước. Nếu daily limit còn lại thấp hơn amount, test sẽ không cô lập được boundary của amount.

### 9.4. Boundary của daily limit còn lại

Giả sử daily limit còn lại là 1.000.000 VND và amount đang nằm trong miền hợp lệ:

| Test ID | Amount | Remaining limit | Expected |
| --- | ---: | ---: | --- |
| L1 | 999.999 | 1.000.000 | Chấp nhận |
| L2 | 1.000.000 | 1.000.000 | Chấp nhận nếu rule là amount <= remaining |
| L3 | 1.000.001 | 1.000.000 | DAILY_LIMIT_EXCEEDED |

Test này tách boundary của daily limit khỏi boundary min/max của amount. Nếu amount 50.000.001 vừa vượt max vừa vượt daily limit, không thể biết rule nào đã được kiểm tra trước nếu contract chưa quy định precedence.

### 9.5. Test invalid classes cho account và recipient

| Test ID | Account | KYC | Recipient | Amount/limit | Expected |
| --- | --- | --- | --- | --- | --- |
| S1 | LOCKED | VERIFIED | ACTIVE | Hợp lệ/đủ | ACCOUNT_NOT_ACTIVE |
| S2 | ACTIVE | PENDING | ACTIVE | Hợp lệ/đủ | KYC_REQUIRED |
| S3 | ACTIVE | VERIFIED | INACTIVE | Hợp lệ/đủ | RECIPIENT_NOT_ACTIVE |
| S4 | ACTIVE | VERIFIED | ACTIVE | Amount > remaining | DAILY_LIMIT_EXCEEDED |

Mỗi test giữ các điều kiện khác hợp lệ để xác định đúng rule bị vi phạm.

### 9.6. Kiểm tra error handling và side effect

Với mỗi invalid case, không chỉ assert error code. Kiểm tra:

- HTTP/status hoặc result type theo contract.
- Error code và field path.
- Không có transfer record.
- Số dư tài khoản không đổi.
- Không phát event TransferCompleted.
- Không gọi gateway/ledger side effect nếu validation phải xảy ra trước.
- Log không chứa password, token hoặc dữ liệu nhạy cảm.

Nếu hệ thống ghi audit record cho lần từ chối, đó là side effect được phép và cần expected result riêng. Không áp dụng quy tắc “không có side effect nào” một cách tuyệt đối nếu policy yêu cầu audit.

### 9.7. Decision table cho các điều kiện nghiệp vụ

| Rule | Account ACTIVE | KYC VERIFIED | Recipient ACTIVE | Daily limit đủ | Expected |
| --- | --- | --- | --- | --- | --- |
| D1 | Có | Có | Có | Có | Thành công |
| D2 | Không | Có | Có | Có | ACCOUNT_NOT_ACTIVE |
| D3 | Có | Không | Có | Có | KYC_REQUIRED |
| D4 | Có | Có | Không | Có | RECIPIENT_NOT_ACTIVE |
| D5 | Có | Có | Có | Không | DAILY_LIMIT_EXCEEDED |

Bảng này tạo baseline cho các rule độc lập. Có thể bổ sung trường hợp nhiều điều kiện sai cùng lúc nếu thứ tự ưu tiên hoặc bảo mật của error response là yêu cầu quan trọng.

### 9.8. Coverage rationale

| Nhóm test | Rủi ro được kiểm tra | Vì sao cần |
| --- | --- | --- |
| A-V1 | Đường đi hợp lệ | Xác minh request hợp lệ không bị từ chối |
| A-I1, A-I2 | Thiếu/sai kiểu dữ liệu | Ngăn parser hoặc validation xử lý sai |
| A-I3, A-I4 | Ngoài miền | Phát hiện thiếu range validation |
| B1-B7 | Off-by-one tại min/max | Phát hiện dùng sai <, <=, >, >= |
| L1-L3 | Hạn mức còn lại | Bảo vệ không vượt daily limit |
| S1-S4/D2-D5 | Trạng thái và eligibility | Xác minh các rule nghiệp vụ độc lập |
| Invalid side-effect checks | Tính toàn vẹn giao dịch | Ngăn ghi nợ hoặc tạo transfer khi bị từ chối |
| Success invariant | Ghi nhận đúng một lần | Ngăn duplicate transfer/debit |

Không phải mọi test phải chạy qua UI. Unit tests có thể bao phủ phép kiểm tra range; component/integration tests cần xác minh trạng thái account, daily limit và ledger; system/acceptance tests chọn luồng chuyển tiền đại diện.

## 10. Ví dụ code cho test data đại diện

Ví dụ Python/pytest dưới đây minh họa cách biểu diễn các boundary cases. Hàm được gọi là service giả định; test thực tế phải dùng API hoặc component của dự án và oracle độc lập.

```python
import pytest


@pytest.mark.parametrize(
    ("amount", "expected_error"),
    [
        (9_999, "AMOUNT_OUT_OF_RANGE"),
        (10_000, None),
        (10_001, None),
        (30_000_000, None),
        (49_999_999, None),
        (50_000_000, None),
        (50_000_001, "AMOUNT_OUT_OF_RANGE"),
    ],
)
def test_transfer_amount_boundaries(
    transfer_service,
    valid_account,
    active_recipient,
    amount,
    expected_error,
):
    result = transfer_service.validate(
        account=valid_account,
        recipient=active_recipient,
        amount=amount,
        remaining_daily_limit=50_000_000,
    )

    if expected_error is None:
        assert result.accepted is True
    else:
        assert result.error_code == expected_error
```

Đoạn code trên chỉ minh họa assertion range. Với test thành công thật, cần kiểm tra transfer record, ledger debit và idempotency theo contract; với test bị từ chối, cần xác minh không có side effect ngoài dự kiến.

### 10.1. Kiểm tra invalid type và không có side effect

```python
@pytest.mark.parametrize(
    "amount",
    [None, "100000", 10000.5, True, "abc"],
)
def test_invalid_amount_is_rejected_without_debit(
    transfer_service,
    valid_account,
    active_recipient,
    ledger_spy,
    transfer_repository,
    amount,
):
    result = transfer_service.transfer(
        account=valid_account,
        recipient=active_recipient,
        amount=amount,
    )

    assert result.accepted is False
    assert result.error_code in {
        "AMOUNT_REQUIRED",
        "AMOUNT_TYPE_INVALID",
    }
    ledger_spy.debit.assert_not_called()
    assert transfer_repository.created_count == 0
```

Ví dụ này giả định service từ chối trước khi gọi ledger và repository. Nếu contract yêu cầu ghi audit record, hãy kiểm tra audit riêng thay vì coi mọi write là sai.

## 11. Thiết kế tổ hợp có chủ đích

Trong ví dụ chuyển tiền, các yếu tố gồm:

- Amount class: valid, below min, above max, invalid type.
- Account: active, locked.
- KYC: verified, pending.
- Recipient: active, inactive.
- Daily limit: sufficient, insufficient.

Nếu chạy mọi tổ hợp, số case tăng nhanh. Chọn chiến lược:

1. Dùng EP/BVA cho amount.
2. Dùng decision table cho rule account/KYC/recipient/limit.
3. Test riêng từng invalid rule để xác định error.
4. Thêm tổ hợp rủi ro cao như account locked đồng thời amount vượt limit nếu error precedence/security có ý nghĩa.
5. Dùng pairwise cho những cấu hình phụ ít rủi ro và tương tác chủ yếu theo cặp.
6. Dùng exhaustive cho một không gian nhỏ nếu mỗi tổ hợp đều quan trọng.

### 11.1. Không dùng pairwise thay cho phân tích nghiệp vụ

Pairwise có thể không phát hiện lỗi chỉ xuất hiện khi ba điều kiện cùng đúng, ví dụ:

- Account ở trạng thái PENDING_CLOSURE.
- KYC sắp hết hạn.
- Recipient thuộc nhóm bị hạn chế.

Nếu nghiệp vụ có rule kết hợp ba điều kiện, phải tạo test targeted cho tổ hợp đó dù pairwise đã chạy.

### 11.2. Tách lỗi đơn và lỗi kết hợp

Khi test nhiều điều kiện sai cùng lúc, kết quả có thể phụ thuộc thứ tự validation. Nên có:

- Single-fault tests: chỉ một điều kiện sai để xác minh từng rule.
- Multi-fault tests: nhiều điều kiện sai để xác minh error precedence hoặc không tiết lộ thông tin nhạy cảm.

Không suy ra precedence từ thứ tự code nếu contract chưa xác định.

## 12. Thiết kế expected result cho lỗi và ngoại lệ

Expected result của một invalid test nên xác định:

| Thành phần | Câu hỏi |
| --- | --- |
| Error category | Lỗi input, nghiệp vụ, quyền hay dependency? |
| Error code | Client có thể xử lý ổn định bằng code nào? |
| Status | HTTP/status/result type nào theo contract? |
| Field path | Có chỉ ra trường sai không? |
| Message | Có rõ ràng và không lộ nội bộ không? |
| State | Entity giữ trạng thái nào sau khi bị từ chối? |
| Side effect | Có/không có write, debit, event, notification nào? |
| Retry | Có được retry không; retry có an toàn/idempotent không? |
| Observability | Log/metric/audit cần ghi gì? |

### 12.1. Phân biệt validation error và operational error

- Validation error: input hoặc điều kiện nghiệp vụ không được chấp nhận.
- Authorization error: caller không có quyền thực hiện.
- Not-found/resource error: tài nguyên không tồn tại hoặc không thể truy cập theo policy.
- Conflict/state error: trạng thái hiện tại không cho phép hành động.
- Operational error: dependency, network hoặc tài nguyên hệ thống gặp sự cố.

Không chuyển operational failure thành validation error chỉ để đơn giản hóa test. Error category cần phản ánh contract và hỗ trợ client/ops xử lý đúng.

### 12.2. Kiểm tra retry và idempotency

Với giao dịch tài chính, test request lặp cần xác minh:

- Cùng idempotency key có tạo một giao dịch logic duy nhất không?
- Retry sau timeout có trả về cùng kết quả hoặc trạng thái phù hợp không?
- Không ghi nợ hai lần.
- Event không bị phát trùng theo contract.

Đây là nhóm test riêng với invalid input; không chỉ là một giá trị boundary.

## 13. Chuẩn bị và quản lý test data

### 13.1. Dữ liệu phải có thể tái tạo

Ghi:

- Test ID và data set ID.
- Giá trị input và đơn vị.
- State ban đầu của account/recipient.
- Remaining limit.
- Timezone/clock nếu rule có thời hạn.
- Seed nếu có random.
- Build/environment.

### 13.2. Dữ liệu phải được cô lập

- Tạo account và recipient riêng cho test.
- Dùng ID duy nhất theo test/run.
- Không chia sẻ mutable account giữa các test song song.
- Cleanup theo ownership.
- Không reset dữ liệu của nhóm khác.

### 13.3. Dữ liệu nhạy cảm

Không dùng số tài khoản, tên hoặc thông tin cá nhân thật trong ví dụ/tài liệu. Dùng dữ liệu tổng hợp hoặc đã được phê duyệt; che secret và định danh khi lưu evidence.

### 13.4. Tránh dữ liệu không hợp lệ vô nghĩa

Invalid data cần đại diện cho một rule có thể xảy ra tại boundary. Chuỗi hàng triệu ký tự có thể gây kiểm tra tải/DoS, nhưng không nên đưa vào bộ validation cơ bản nếu chưa có mục tiêu và giới hạn an toàn. Với giá trị cực lớn, dùng test boundary theo schema/implementation limits trong môi trường được kiểm soát.

## 14. Đánh giá coverage và lý do chọn test

Coverage không chỉ là số lượng test. Hãy xem từng lớp, biên và rule đã có bằng chứng hay chưa.

### 14.1. Coverage matrix

| Requirement/risk | EP | BVA | Combination | Error handling | Evidence |
| --- | --- | --- | --- | --- | --- |
| Amount hợp lệ | A-V1 | B2-B6 | Kết hợp limit đủ | Success result | Transfer/ledger state |
| Amount dưới/trên range | A-I3/A-I4 | B1/B7 | Single-fault | Error code, no debit | Response và state |
| Sai type/missing | A-I1/A-I2 | Không phải trọng tâm | Single-fault | Field/type error | Request/response |
| Daily limit | Limit partitions | L1-L3 | Amount × remaining limit | DAILY_LIMIT_EXCEEDED | Balance/transfer state |
| Account/KYC/recipient | State partitions | State transition nếu có | Decision table | Error precedence | State và audit |
| Request lặp | Idempotency class | Retry/time boundary | Concurrent duplicate | Conflict/replay handling | Một transfer logic |

### 14.2. Coverage rationale

Với mỗi test, trả lời:

- Nó đại diện cho equivalence class nào?
- Nó kiểm tra boundary nào?
- Nó xác minh rule hoặc interaction nào?
- Nó có risk/requirement ID nào?
- Evidence nào chứng minh expected result?
- Trường hợp nào vẫn chưa được kiểm tra?

### 14.3. Không nhầm số lượng test với coverage

Một bộ 100 test chỉ thử dữ liệu thông thường có thể kém hơn 12 test được chọn đúng lớp, biên và rule. Ngược lại, 12 test không đủ nếu có nhiều trạng thái hoặc rủi ro độc lập chưa được đại diện. Đánh giá dựa trên risk traceability và khả năng phát hiện defect, không chỉ đếm test.

## 15. Quy trình review test design

Trước khi đưa test vào suite:

1. Requirement/contract đã có version và owner chưa?
2. Miền dữ liệu và đơn vị đã rõ chưa?
3. EP có bao gồm lớp hợp lệ và invalid quan trọng chưa?
4. BVA có kiểm tra cả phía trong và ngoài biên chưa?
5. Tổ hợp có rule interaction nào cần decision table/exhaustive không?
6. Pairwise có giới hạn nào cần bổ sung targeted tests không?
7. Expected result có độc lập và cụ thể không?
8. Error handling có kiểm tra state/side effect không?
9. Test data có thể tái tạo và cô lập không?
10. Mỗi test có coverage rationale và traceability không?

## 16. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ thử một giá trị bình thường | Bỏ sót off-by-one và invalid classes | Bổ sung EP và BVA |
| Chỉ thử min/max | Bỏ sót giá trị ngay ngoài biên | Thêm min-1, min+1, max-1, max+1 khi miền rời rạc phù hợp |
| Gộp mọi input sai thành một lớp | Bỏ sót error code/behavior khác nhau | Tách lớp theo rule và expected result |
| Dùng actual làm expected | Có thể chấp nhận defect hiện tại | Dùng oracle độc lập |
| Chỉ assert HTTP 400 | Không biết lỗi nào và side effect ra sao | Assert error code, field, state và side effect |
| Thử mọi tổ hợp không phân tích | Suite phình to, nhiều case vô ích | Dùng decision table, pairwise và risk-based selection |
| Tin pairwise phát hiện mọi tương tác | Bỏ sót lỗi 3-way hoặc rule đặc biệt | Bổ sung targeted combinations |
| Dùng test data chung | Collision và order dependency | ID/namespace riêng, cleanup theo ownership |
| Không kiểm tra invalid side effect | Request bị từ chối nhưng vẫn ghi dữ liệu | Read-back state và verify no unintended write |
| Không ghi lý do chọn case | Khó bảo trì khi requirement đổi | Trace partition/boundary/risk |
| Tự đoán rule khi requirement mơ hồ | Expected result không có thẩm quyền | Xin owner xác nhận trước khi chốt |

## 17. Bài tập vận dụng

### Bài tập 1 — Chia equivalence partitions

Một trường số lượng cho phép integer từ 1 đến 20. Giá trị phải không vượt tồn kho hiện có.

**Yêu cầu:**

1. Chia valid và invalid partitions.
2. Chọn ít nhất một đại diện cho mỗi lớp.
3. Nêu expected result.

**Gợi ý đáp án:**

- Valid: integer 1..20 và <= stock.
- Invalid: thiếu/null, sai type, <1, >20, lớn hơn stock.
- Tách trường hợp stock bằng 0, stock đúng bằng quantity và stock nhỏ hơn quantity.
- Expected gồm accepted/rejected, error code theo contract và state tồn kho sau thao tác.

### Bài tập 2 — Boundary value analysis

Một trường ngày đặt lịch chấp nhận từ ngày hiện tại đến tối đa 90 ngày sau, tính theo timezone nghiệp vụ.

**Yêu cầu:** Chọn các giá trị ngay trước, tại và sau hai biên; nêu điều cần làm rõ.

**Gợi ý đáp án:**

- Hôm qua, hôm nay, ngày mai.
- Ngày thứ 89, 90 và 91 tính từ mốc được định nghĩa.
- Cần xác định “90 ngày” là calendar days hay 90 × 24 giờ; timezone, giờ chốt và inclusive/exclusive.

### Bài tập 3 — Invalid classes và error handling

API yêu cầu trường amount là integer dương, nhưng nhận null, chuỗi "1000", số thập phân 1000.5 và số âm.

**Yêu cầu:** Phân loại từng input và đề xuất expected result.

**Gợi ý đáp án:**

- null: required/null rule.
- string: type rule nếu schema yêu cầu integer.
- decimal: type/precision rule.
- negative: range/business rule.
- Với từng trường hợp, xác minh error code, field path và không phát sinh debit/transfer.

### Bài tập 4 — Decision table

Một thao tác yêu cầu user ACTIVE, đã xác minh danh tính, có role phù hợp và resource thuộc đúng tenant.

**Yêu cầu:** Viết decision table cho trường hợp thành công và từng điều kiện bị vi phạm đơn lẻ. Chọn một multi-fault case nếu có rule bảo mật.

**Gợi ý đáp án:** Có một rule thành công khi cả bốn điều kiện đúng; bốn rule từ chối tương ứng cho inactive, unverified, missing role và wrong tenant. Multi-fault case dùng để xác minh không tiết lộ resource existence nếu policy yêu cầu.

### Bài tập 5 — Tính coverage rationale

Một suite có 6 test: ba normal values, một min, một max và một invalid type. Requirement còn có daily limit và account state.

**Yêu cầu:** Chỉ ra gap và đề xuất test bổ sung.

**Gợi ý đáp án:** Chưa có outside-boundary, remaining-limit boundary, account state, KYC/recipient rule, invalid missing/null và no-side-effect. Bổ sung theo risk; không chỉ thêm nhiều normal values.

### Bài tập 6 — Worked example chuyển tiền

Với miền amount [10.000, 50.000.000] VND và remaining daily limit 1.000.000 VND:

**Yêu cầu:**

1. Xác định expected cho amount 9.999, 10.000, 10.001, 1.000.000 và 1.000.001.
2. Chỉ ra tiền điều kiện cần giữ cố định.
3. Nêu evidence cần thu thập cho case bị từ chối.

**Gợi ý đáp án:**

- 9.999: ngoài min, từ chối.
- 10.000 và 10.001: amount hợp lệ, limit đủ, có thể chấp nhận nếu account/KYC/recipient hợp lệ.
- 1.000.000: bằng remaining limit, chấp nhận theo rule <=.
- 1.000.001: vượt remaining limit, từ chối.
- Giữ account ACTIVE, KYC VERIFIED, recipient ACTIVE và dữ liệu độc lập.
- Evidence: request, error code, correlation ID, transfer read-back, balance trước/sau và event/outbox theo claim.

## 18. Checklist hoàn tất một bộ test đại diện

### Test basis và oracle

- [ ] Requirement/contract có version và owner.
- [ ] Miền dữ liệu, đơn vị, precision và inclusive/exclusive rõ.
- [ ] Expected result được xác định độc lập với implementation.

### Equivalence partitions

- [ ] Có valid partitions.
- [ ] Có invalid partitions theo type, syntax, range, state và rule.
- [ ] Các lớp có expected khác nhau đã được tách.
- [ ] Mỗi lớp quan trọng có representative value.

### Boundary values

- [ ] Đã kiểm tra tại biên.
- [ ] Đã kiểm tra ngay bên trong và ngoài biên.
- [ ] Đã xem xét biên ngày/giờ, độ dài, precision và đơn vị khi liên quan.

### Combinations và error handling

- [ ] Có decision table cho rule tương tác.
- [ ] Pairwise chỉ dùng khi phù hợp; multi-way risk có targeted tests.
- [ ] Single-fault và multi-fault cases được phân biệt.
- [ ] Error code, state và side effect được xác minh.

### Data và coverage

- [ ] Test data có thể tái tạo và được cô lập.
- [ ] Có coverage rationale và traceability.
- [ ] Gap và giới hạn chưa kiểm tra được ghi rõ.
- [ ] Cleanup và dữ liệu nhạy cảm được quản lý theo policy.

---

## Ghi nhớ

Thiết kế test đại diện bắt đầu từ requirement và oracle, sau đó chia dữ liệu thành equivalence partitions, chọn boundary values và bổ sung tổ hợp theo rủi ro. Normal data xác minh đường đi phổ biến; boundary data phát hiện lỗi ở giới hạn; invalid classes xác minh validation, error handling và tính toàn vẹn trạng thái. Với nhiều điều kiện, dùng decision table để làm rõ rule, pairwise để giảm tổ hợp khi phù hợp và targeted/exhaustive tests cho tương tác quan trọng. Expected result phải cụ thể, độc lập với implementation và bao gồm side effect được phép hoặc bị cấm. **Một bộ test tốt được đánh giá bằng những rủi ro và lớp dữ liệu nó đại diện cùng bằng chứng nó tạo ra, không chỉ bằng số lượng test case.**
