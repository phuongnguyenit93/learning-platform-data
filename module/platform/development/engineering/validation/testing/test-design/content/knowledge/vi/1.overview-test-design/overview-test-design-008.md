# Lộ trình từ yêu cầu đến bộ test có mục đích và bằng chứng bao phủ

Thiết kế test là quá trình biến thông tin về sản phẩm thành những phép kiểm tra có thể thực hiện và đánh giá được. Đầu ra tốt không chỉ là danh sách thao tác. Mỗi test case cần trả lời được bốn câu hỏi: **đang kiểm tra yêu cầu hoặc rủi ro nào, dùng dữ liệu và điều kiện nào, kết quả đúng phải là gì, và bằng chứng nào cho thấy phép kiểm tra đã được thực hiện?**

Trong phạm vi thiết kế test, mục tiêu là tạo ra một bộ kiểm tra có chủ đích: bao phủ những quy tắc quan trọng, tập trung vào các điểm dễ sai, tránh tạo nhiều test trùng lặp và giữ được đường truy vết từ yêu cầu đến kết quả. Bài này trình bày một lộ trình có thể áp dụng cho kiểm thử thủ công, API, giao diện và kiểm thử tự động.

## 1. Bắt đầu từ cơ sở kiểm thử

Trước khi viết test case, hãy xác định **cơ sở kiểm thử** (*test basis*): những thông tin được dùng để suy ra điều cần kiểm tra. Tùy dự án, cơ sở này có thể gồm:

- Yêu cầu chức năng, yêu cầu phi chức năng và tiêu chí chấp nhận.
- Quy tắc nghiệp vụ, bảng giá, chính sách, hợp đồng API và mô hình dữ liệu.
- Luồng nghiệp vụ, sơ đồ trạng thái, thiết kế giao diện và kiến trúc liên quan.
- Tiêu chuẩn, quy định, yêu cầu bảo mật hoặc yêu cầu tương thích.
- Lỗi đã xảy ra, phản hồi người dùng, dữ liệu vận hành và những khu vực có thay đổi gần đây.

Không phải mọi nguồn đều có cùng mức độ tin cậy. Khi hai tài liệu mâu thuẫn, cần ghi nhận nguồn được ưu tiên hoặc yêu cầu chủ sở hữu nghiệp vụ xác nhận. Người thiết kế test không nên tự biến một giả định thành quy tắc sản phẩm.

### Chuyển yêu cầu thành điều kiện có thể kiểm tra

Một yêu cầu hữu ích cho thiết kế test cần chỉ rõ tác nhân, điều kiện, hành vi và kết quả có thể quan sát. Ví dụ:

> Khi khách hàng đặt đơn đầu tiên với đơn hàng hợp lệ có giá trị hàng hóa từ 300.000 đồng trở lên và mã giảm giá còn hiệu lực, hệ thống áp dụng giảm giá 10% trước khi tính phí giao hàng.

Từ yêu cầu này có thể xác định các câu hỏi cần làm rõ:

- Giá trị hàng hóa được tính trước hay sau khi trừ khuyến mại khác?
- Ngưỡng 300.000 đồng có bao gồm đúng 300.000 đồng không?
- Mã giảm giá có giới hạn theo khách hàng, sản phẩm hoặc khu vực không?
- Nếu mã hết hạn và đơn hàng không đạt ngưỡng, thông báo nào được ưu tiên?
- Kết quả giảm giá được làm tròn theo quy tắc nào?

Các câu hỏi chưa có câu trả lời là điểm chưa rõ của cơ sở kiểm thử. Hãy ghi chúng thành vấn đề cần xác nhận, kèm người phụ trách và ảnh hưởng đến test. Nếu cần tiếp tục thiết kế trước khi có câu trả lời, hãy đánh dấu giả định rõ ràng để tránh nhầm nó với hành vi đã được phê duyệt.

### Tách yêu cầu thành các điều kiện kiểm thử

Một yêu cầu có thể chứa nhiều quy tắc. Hãy tách thành các điều kiện nhỏ đủ độc lập để có thể thiết kế và đánh giá, chẳng hạn:

| Mã điều kiện | Nội dung cần kiểm tra | Kết quả có thể quan sát |
|---|---|---|
| CPN-01 | Mã giảm giá còn hiệu lực | Mã được chấp nhận hoặc bị từ chối |
| CPN-02 | Đơn hàng đạt giá trị tối thiểu | Điều kiện ngưỡng được áp dụng đúng |
| CPN-03 | Khách hàng thuộc nhóm được hưởng ưu đãi | Quyền áp dụng được xác định đúng |
| CPN-04 | Mức giảm giá được tính đúng | Số tiền giảm và tổng tiền chính xác |
| CPN-05 | Kết quả được thể hiện nhất quán | Giao diện, API và hóa đơn cùng phản ánh một kết quả |

Điều kiện kiểm thử (*test condition*) mô tả điều cần kiểm tra. Nó chưa nhất thiết là một test case hoàn chỉnh. Một điều kiện có thể cần nhiều test case để bao phủ các lớp dữ liệu, ranh giới hoặc tổ hợp quy tắc khác nhau.

## 2. Duy trì truy vết từ yêu cầu đến bằng chứng

Truy vết (*traceability*) là khả năng lần theo mối liên hệ giữa yêu cầu, điều kiện kiểm thử, test case, lần chạy và bằng chứng. Chuỗi truy vết cơ bản có thể biểu diễn như sau:

```text
Yêu cầu / quy tắc nghiệp vụ
          ↓
Điều kiện kiểm thử và rủi ro
          ↓
Kỹ thuật thiết kế và tiêu chí bao phủ
          ↓
Test case + dữ liệu + kết quả kỳ vọng
          ↓
Lần chạy + bằng chứng + lỗi (nếu có)
```

Truy vết cần hoạt động theo cả hai chiều. Từ một yêu cầu, nhóm có thể biết nó đã được kiểm tra bằng những test case nào. Từ một test case, nhóm có thể giải thích vì sao nó tồn tại và điều gì sẽ bị ảnh hưởng nếu quy tắc liên quan thay đổi.

Một bảng truy vết tối thiểu có thể chứa:

| Trường | Mục đích |
|---|---|
| Requirement ID | Định danh yêu cầu hoặc quy tắc nguồn |
| Condition ID | Định danh điều kiện kiểm thử |
| Risk ID | Rủi ro mà phép kiểm tra giúp phát hiện |
| Test case ID | Định danh duy nhất của test case |
| Technique | Kỹ thuật thiết kế được sử dụng |
| Data / environment | Dữ liệu và môi trường cần thiết |
| Run / result | Lần chạy, trạng thái và thời điểm thực hiện |
| Evidence | Log, ảnh chụp, phản hồi API, truy vấn dữ liệu hoặc liên kết báo lỗi |

Không nhất thiết phải tạo một công cụ riêng cho mọi dự án. Bảng tính, hệ thống quản lý test, issue tracker hoặc liên kết trong mã nguồn đều có thể đáp ứng nếu định danh ổn định, cập nhật được và người khác lần theo được.

Truy vết không đồng nghĩa với việc mỗi yêu cầu chỉ có một test case. Một yêu cầu có thể liên kết đến nhiều test case; một test case tích hợp cũng có thể kiểm tra nhiều yêu cầu. Khi một test case phục vụ nhiều yêu cầu, cần ghi rõ phần kết quả nào là bằng chứng cho từng yêu cầu để tránh tuyên bố bao phủ quá mức.

## 3. Chọn tiêu chí bao phủ trước khi chọn số lượng test

Bao phủ (*coverage*) có ý nghĩa khi nói rõ **đang đo cái gì**. Các tiêu chí thường gặp gồm:

- **Bao phủ yêu cầu:** mỗi yêu cầu có thể kiểm tra đều được liên kết với ít nhất một test case phù hợp.
- **Bao phủ quy tắc hoặc quyết định:** các nhánh và tổ hợp điều kiện quan trọng trong quy tắc nghiệp vụ đã được kiểm tra.
- **Bao phủ lớp tương đương và giá trị biên:** dữ liệu đại diện cho các nhóm hành vi và các ranh giới đã được chọn.
- **Bao phủ trạng thái và chuyển trạng thái:** các trạng thái, chuyển đổi hợp lệ và chuyển đổi bị cấm đã được xem xét.
- **Bao phủ rủi ro:** các rủi ro có mức độ ảnh hưởng cao có phép kiểm tra và bằng chứng tương xứng.

Không nên dùng số lượng test case làm đại diện duy nhất cho chất lượng. Một trăm test case cùng kiểm tra một đường đi có thể để sót một quy tắc thanh toán quan trọng. Ngược lại, một bộ test nhỏ có thể có giá trị cao nếu nó bao phủ đúng các điều kiện, ranh giới và rủi ro trọng yếu.

Hãy chọn tiêu chí bao phủ theo loại yêu cầu. Quy tắc tính phí thường phù hợp với phân lớp tương đương, giá trị biên và bảng quyết định. Quy trình có vòng đời phù hợp với kiểm thử chuyển trạng thái. Hệ thống có tác động lớn khi lỗi xảy ra cần thêm cách chọn test theo rủi ro.

## 4. Áp dụng các kỹ thuật thiết kế test

Các kỹ thuật dưới đây bổ trợ cho nhau. Không có kỹ thuật đơn lẻ nào bảo đảm bao phủ toàn bộ hành vi.

### 4.1. Phân lớp tương đương

Phân lớp tương đương (*equivalence partitioning*) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng có hành vi tương tự. Ta chọn một hoặc một vài giá trị đại diện từ mỗi nhóm thay vì thử mọi giá trị.

Ví dụ, quy tắc mã giảm giá chỉ cho phép áp dụng khi giá trị hàng hóa không nhỏ hơn 300.000 đồng. Với điều kiện riêng về giá trị đơn hàng, có thể chia lớp như sau:

| Lớp | Miền giá trị | Tính chất | Giá trị đại diện |
|---|---:|---|---:|
| EP-01 | Nhỏ hơn 0 | Dữ liệu không hợp lệ nếu hệ thống không cho phép số tiền âm | -1 |
| EP-02 | Từ 0 đến 299.999 | Dữ liệu hợp lệ nhưng không đạt ngưỡng ưu đãi | 150.000 |
| EP-03 | Từ 300.000 trở lên | Dữ liệu hợp lệ và đạt ngưỡng ưu đãi | 450.000 |

Đây là các lớp theo một điều kiện đầu vào. Trạng thái mã, loại khách hàng và sản phẩm được áp dụng cần được phân lớp riêng nếu chúng ảnh hưởng đến kết quả.

Khi xác định lớp, hãy kiểm tra xem mọi giá trị trong lớp có thực sự được xử lý theo cùng một quy tắc hay không. Nếu một nhóm chứa cả sản phẩm được giảm giá và sản phẩm bị loại trừ, nhóm đó chưa đồng nhất và cần được tách theo điều kiện sản phẩm.

### 4.2. Phân tích giá trị biên

Lỗi thường tập trung quanh ranh giới vì điều kiện so sánh có thể bị viết sai (`<` thay vì `<=`), phép làm tròn có thể lệch hoặc dữ liệu có thể bị cắt ngưỡng. Phân tích giá trị biên (*boundary value analysis*) chọn dữ liệu ở ngay dưới, đúng tại và ngay trên ranh giới.

Với ngưỡng 300.000 đồng:

| Test data | Mục đích | Kết quả mong đợi |
|---:|---|---|
| 299.999 | Ngay dưới ngưỡng | Không đủ điều kiện |
| 300.000 | Đúng tại ngưỡng | Đủ điều kiện |
| 300.001 | Ngay trên ngưỡng | Đủ điều kiện |

Nếu miền dữ liệu có giới hạn dưới hoặc trên, cũng cần xem xét các ranh giới đó. Ví dụ số lượng sản phẩm có thể nhận từ 1 đến 99; những giá trị 0, 1, 2, 98, 99 và 100 có thể giúp phát hiện lỗi ở cả hai đầu miền.

Kiểm thử hai giá trị biên thường chọn một giá trị ở mỗi phía của ranh giới; kiểm thử ba giá trị biên bổ sung giá trị đúng tại ranh giới. Chọn mức nào tùy mức rủi ro, độ phức tạp của phép so sánh và thời gian kiểm thử. Với tiền tệ, ngày giờ, số thập phân hoặc phép làm tròn, cần xác định đơn vị nhỏ nhất có ý nghĩa để chọn dữ liệu biên chính xác.

### 4.3. Bảng quyết định

Bảng quyết định (*decision table testing*) phù hợp khi kết quả phụ thuộc vào tổ hợp nhiều điều kiện. Mỗi cột biểu diễn một quy tắc; các hàng mô tả điều kiện và hành động tương ứng.

Giả sử chính sách ví dụ quy định mã giảm giá 10% chỉ được áp dụng khi đồng thời thỏa mãn ba điều kiện: mã đang hoạt động, khách hàng đặt đơn đầu tiên và giá trị hàng hóa từ 300.000 đồng. Nếu không thỏa mãn, hệ thống từ chối mã. Để kết quả dễ kiểm tra, chính sách ví dụ cũng quy định thứ tự thông báo: mã không hoạt động được báo trước, tiếp theo là khách hàng không đủ điều kiện, cuối cùng là đơn hàng chưa đạt giá trị tối thiểu.

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Mã đang hoạt động? | Có | Có | Có | Có | Không | Không | Không | Không |
| Đơn đầu tiên? | Có | Có | Không | Không | Có | Có | Không | Không |
| Đạt 300.000 đồng? | Có | Không | Có | Không | Có | Không | Có | Không |
| Áp dụng giảm 10% | Có | Không | Không | Không | Không | Không | Không | Không |
| Lý do từ chối | — | Chưa đạt ngưỡng | Không phải đơn đầu | Không đủ điều kiện khách hàng | Mã không hoạt động | Mã không hoạt động | Mã không hoạt động | Mã không hoạt động |

Bảng này có tám tổ hợp vì có ba điều kiện nhị phân. Với số điều kiện lớn hơn, số tổ hợp tăng nhanh theo cấp số nhân. Có thể rút gọn bằng ký hiệu “không quan trọng” (*don't care*) khi một điều kiện không ảnh hưởng đến hành động trong quy tắc đó. Chỉ rút gọn khi logic nghiệp vụ cho phép; không được bỏ tổ hợp chỉ để giảm số test.

Từ bảng, có thể tạo ít nhất một test cho mỗi quy tắc cần bao phủ. Cũng cần xác minh thứ tự ưu tiên thông báo, vì cùng một đầu vào có thể vi phạm nhiều điều kiện. Nếu sản phẩm không quy định thứ tự, đó là câu hỏi cần làm rõ trước khi khẳng định kết quả kỳ vọng.

### 4.4. Kiểm thử chuyển trạng thái

Kiểm thử chuyển trạng thái (*state transition testing*) dùng khi hành vi phụ thuộc vào trạng thái hiện tại và sự kiện xảy ra. Một trạng thái hợp lệ có thể cho phép một số hành động và từ chối những hành động khác.

Ví dụ vòng đời thanh toán đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Pending: Tạo yêu cầu thanh toán
    Pending --> Paid: Cổng thanh toán xác nhận thành công
    Pending --> Failed: Cổng thanh toán báo thất bại
    Failed --> Pending: Khách hàng thử lại
    Paid --> Refunded: Hoàn tiền được chấp nhận
    Refunded --> [*]
    Paid --> Paid: Gửi lại xác nhận / yêu cầu lặp
```

Sơ đồ chỉ là mô hình ví dụ. Hành vi khi nhận thông điệp lặp phải được đặc tả rõ, chẳng hạn hệ thống giữ nguyên trạng thái Paid và không ghi nhận thêm một khoản thu. Từ mô hình, hãy thiết kế kiểm tra cho:

- Trạng thái có thể đạt được và dữ liệu đi kèm trạng thái đó.
- Chuyển đổi hợp lệ, ví dụ Pending sang Paid.
- Chuyển đổi không hợp lệ, ví dụ hoàn tiền khi đơn vẫn Pending.
- Chuỗi sự kiện, ví dụ Pending → Failed → Pending → Paid.
- Sự kiện lặp hoặc đến sai thứ tự, ví dụ nhận xác nhận thanh toán hai lần.

Một test chuyển trạng thái cần nêu trạng thái ban đầu, sự kiện, trạng thái mong đợi và tác động phụ mong đợi. Với thanh toán, tác động phụ có thể gồm số giao dịch được ghi nhận, số dư, thông báo gửi đi và tính nhất quán giữa đơn hàng với cổng thanh toán.

### 4.5. Thiết kế test theo rủi ro

Kiểm thử theo rủi ro (*risk-based testing*) ưu tiên nỗ lực dựa trên khả năng xảy ra lỗi và hậu quả nếu lỗi xảy ra. Có thể dùng thang điểm đơn giản:

\[
Rủi\ ro = Khả\ năng\ xảy\ ra \times Mức\ độ\ ảnh\ hưởng
\]

Thang điểm chỉ là công cụ sắp xếp ưu tiên, không phải xác suất chính xác. Nhóm cần thống nhất tiêu chí và cách diễn giải trước khi so sánh các rủi ro.

| Rủi ro | Khả năng | Ảnh hưởng | Ưu tiên kiểm tra |
|---|---|---|---|
| Thanh toán thành công nhưng đơn vẫn ở trạng thái chưa thanh toán | Trung bình | Rất cao | Rất cao |
| Gửi lại yêu cầu thanh toán làm phát sinh thu tiền hai lần | Trung bình | Rất cao | Rất cao |
| Mã giảm giá bị áp dụng sai ngưỡng | Cao | Trung bình | Cao |
| Nhãn phụ trên giao diện hiển thị sai | Trung bình | Thấp | Thấp hơn |

Ưu tiên cao thường cần nhiều góc kiểm tra hơn: luồng thành công, luồng lỗi, thử lại, thông điệp lặp, dữ liệu bất thường và tính nhất quán giữa các hệ thống. Với rủi ro thấp, có thể chọn kiểm tra đại diện hoặc dựa vào kiểm tra ở cấp khác.

Đánh giá rủi ro cần xét cả phạm vi ảnh hưởng, khả năng phát hiện lỗi, tần suất sử dụng, độ mới của mã, độ phức tạp tích hợp và lịch sử sự cố. Khi có thay đổi lớn hoặc lỗi nghiêm trọng mới xuất hiện, thứ tự ưu tiên cần được cập nhật.

## 5. Viết test case có thể thực hiện và đánh giá

Một test case tốt phải đủ rõ để một người khác có thể chuẩn bị dữ liệu, thực hiện các bước và so sánh kết quả mà không cần đoán ý người viết. Tùy công cụ, các trường có thể được tổ chức khác nhau, nhưng nội dung cốt lõi nên gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Test case ID / tiêu đề | Mã duy nhất và mục tiêu ngắn gọn |
| Requirement / Condition / Risk ID | Liên kết đến cơ sở kiểm thử và rủi ro |
| Technique / coverage | Kỹ thuật và tiêu chí bao phủ liên quan |
| Priority | Mức ưu tiên thực hiện |
| Preconditions | Trạng thái hệ thống, tài khoản, cấu hình và dữ liệu ban đầu |
| Test data | Giá trị đầu vào cụ thể, kể cả đơn vị và định dạng |
| Steps | Các thao tác theo thứ tự có thể lặp lại |
| Expected result | Kết quả quan sát được ở từng điểm cần xác minh |
| Postconditions | Trạng thái hoặc dữ liệu cần có sau khi chạy |
| Environment / build | Phiên bản, môi trường và cấu hình liên quan |
| Actual result / status | Kết quả thực tế và trạng thái lần chạy |
| Evidence / defect ID | Bằng chứng và mã lỗi nếu có |

Ví dụ test case cho ngưỡng mã giảm giá:

| Thuộc tính | Giá trị |
|---|---|
| ID | TC-CPN-BOUNDARY-002 |
| Mục tiêu | Xác minh đơn hàng đúng ngưỡng được áp dụng mã giảm giá |
| Liên kết | REQ-CPN-01, CPN-02, EP-03, Risk-CPN-01 |
| Kỹ thuật | Giá trị biên, phân lớp tương đương |
| Tiền điều kiện | Mã `SAVE10` đang hoạt động; khách hàng đủ điều kiện dùng mã; giỏ hàng chỉ có sản phẩm được áp dụng |
| Dữ liệu | Giá trị hàng hóa = 300.000 đồng; mã = `SAVE10` |
| Bước 1 | Mở giỏ hàng của khách hàng đã đăng nhập |
| Bước 2 | Thêm sản phẩm để tổng giá trị hàng hóa bằng đúng 300.000 đồng |
| Bước 3 | Nhập mã `SAVE10` và yêu cầu áp dụng |
| Kết quả kỳ vọng | Mã được chấp nhận; tiền giảm bằng 30.000 đồng nếu chính sách tính 10% trên toàn bộ giá trị hàng hóa; tổng tiền và phần tóm tắt đơn hàng phản ánh cùng kết quả |
| Bằng chứng | Phản hồi API hoặc ảnh chụp phần tóm tắt đơn hàng, kèm mã đơn và phiên bản build |

Ví dụ trên giả định chính sách giảm 10% trên toàn bộ giá trị hàng hóa và không có giới hạn giảm tối đa. Nếu chính sách thực tế khác, phải thay kết quả kỳ vọng theo quy tắc đã xác nhận. Đây là lý do test case cần liên kết đến yêu cầu cụ thể thay vì chỉ ghi “áp dụng mã thành công”.

### Viết kết quả kỳ vọng có thể quan sát

Kết quả kỳ vọng nên cụ thể và có thể kiểm chứng. “Hệ thống hoạt động đúng” hoặc “hiển thị thông tin phù hợp” không đủ để đánh giá. Hãy nêu:

- Giá trị hoặc trạng thái mong đợi, ví dụ `discountAmount = 30000`.
- Vị trí quan sát, ví dụ trường trong phản hồi API hoặc dòng tổng tiền trên giao diện.
- Quy tắc so sánh, ví dụ bằng tuyệt đối, trong sai số cho phép hoặc không thay đổi.
- Tác động phụ cần xác minh, ví dụ chỉ tạo một giao dịch thanh toán.

Nếu kết quả phụ thuộc thời gian, múi giờ, ngôn ngữ, thứ tự xử lý hoặc dịch vụ bên ngoài, hãy ghi rõ điều kiện tương ứng. Với kết quả ngẫu nhiên hoặc phi đồng bộ, cần định nghĩa khoảng chờ, điều kiện hoàn tất và cách thu thập bằng chứng.

## 6. Tạo bộ test gọn nhưng có bằng chứng bao phủ

Sau khi thiết kế test case, hãy rà soát bộ test theo từng điều kiện và tiêu chí bao phủ. Ví dụ cho chính sách mã giảm giá:

| Test case | Dữ liệu / tình huống | Mục tiêu bao phủ |
|---|---|---|
| TC-CPN-001 | Mã hoạt động, khách hàng đủ điều kiện, đơn 450.000 đồng | Luồng áp dụng thành công |
| TC-CPN-002 | Đơn 299.999 đồng | Giá trị ngay dưới ngưỡng |
| TC-CPN-003 | Đơn 300.000 đồng | Giá trị đúng tại ngưỡng |
| TC-CPN-004 | Đơn 300.001 đồng | Giá trị ngay trên ngưỡng |
| TC-CPN-005 | Mã không hoạt động, các điều kiện khác đạt | Quy tắc từ chối do mã |
| TC-CPN-006 | Khách hàng không thuộc nhóm được hưởng, các điều kiện khác đạt | Quy tắc từ chối do khách hàng |
| TC-CPN-007 | Mã không hoạt động và đơn dưới ngưỡng | Thứ tự ưu tiên thông báo |

Danh sách này minh họa một tập con có mục đích; bảng quyết định đầy đủ có thể yêu cầu thêm test cho các tổ hợp còn lại. Khi quyết định bỏ một tổ hợp, cần ghi tiêu chí loại trừ hoặc lý do rủi ro để người đánh giá hiểu được giới hạn bao phủ.

Một báo cáo bao phủ nên nêu rõ mẫu số và nguồn dữ liệu. Ví dụ:

\[
Bao\ phủ\ yêu\ cầu = \frac{Số\ yêu\ cầu\ có\ test\ liên\ kết}{Tổng\ số\ yêu\ cầu\ có\ thể\ kiểm\ thử} \times 100\%
\]

Chỉ số này cho biết yêu cầu nào đã có test liên kết; nó không chứng minh test đã chạy thành công hoặc kiểm tra đủ sâu. Cần phân biệt:

- **Đã thiết kế:** có test case liên kết với điều kiện hoặc yêu cầu.
- **Đã thực thi:** test case đã được chạy trên một môi trường và phiên bản xác định.
- **Đạt:** kết quả thực tế khớp kết quả kỳ vọng.
- **Không đạt:** có sai khác cần phân tích, thường dẫn đến báo lỗi hoặc điều tra thêm.
- **Bị chặn / không thể chạy:** thiếu môi trường, dữ liệu, quyền hoặc phụ thuộc cần thiết.

Vì vậy, báo cáo nên trình bày riêng bao phủ thiết kế, bao phủ thực thi và kết quả đạt/không đạt. Với kiểm thử chuyển trạng thái, báo cáo số trạng thái và chuyển đổi đã được kiểm tra trên tổng số trạng thái/chuyển đổi trong mô hình. Với kiểm thử theo rủi ro, báo cáo các rủi ro cao đã có test và bằng chứng, cùng rủi ro còn tồn tại.

Bằng chứng có thể là log, request/response, ảnh chụp, video thao tác, bản ghi dữ liệu, báo cáo tự động hoặc liên kết defect. Bằng chứng cần có ngữ cảnh đủ để tái hiện: test case ID, thời điểm, build, môi trường, dữ liệu định danh không nhạy cảm và kết quả. Không đưa mật khẩu, token hoặc dữ liệu cá nhân không cần thiết vào ảnh chụp hay log.

## 7. Rà soát, bảo trì và đánh giá tác động thay đổi

Thiết kế test không kết thúc khi lưu test case. Khi yêu cầu, mã nguồn, cấu hình hoặc dữ liệu thay đổi, nhóm cần đánh giá lại các liên kết và giả định liên quan.

Một vòng rà soát hiệu quả có thể kiểm tra:

1. **Tính đúng:** kết quả kỳ vọng phản ánh đúng quy tắc đã được xác nhận.
2. **Tính đầy đủ:** có luồng chính, luồng thay thế, dữ liệu biên, lỗi và chuyển trạng thái quan trọng.
3. **Tính độc lập:** test có tiền điều kiện rõ và không phụ thuộc ngầm vào thứ tự chạy của test khác.
4. **Tính lặp lại:** dữ liệu, môi trường và bước thực hiện đủ rõ để chạy lại.
5. **Tính quan sát:** có thể xác định đạt/không đạt bằng kết quả cụ thể.
6. **Tính truy vết:** có liên kết đến yêu cầu, rủi ro và bằng chứng.
7. **Tính hiệu quả:** loại bỏ test trùng lặp khi chúng không bổ sung tiêu chí bao phủ hoặc rủi ro mới.

Khi yêu cầu thay đổi, dùng truy vết để tìm các test case bị ảnh hưởng. Nếu ngưỡng ưu đãi đổi từ 300.000 lên 350.000 đồng, ít nhất các test ở sát ngưỡng, các quy tắc trong bảng quyết định, dữ liệu kiểm thử và tài liệu kết quả kỳ vọng cần được xem xét. Nếu thay đổi trạng thái thanh toán, hãy rà soát cả chuyển đổi trực tiếp lẫn chuỗi sự kiện có liên quan.

Giữ lịch sử thay đổi của test case và bảng quyết định giúp giải thích vì sao một test được thêm, sửa hoặc bỏ. Khi bỏ test, nên ghi lại lý do và tiêu chí bao phủ được thay thế để tránh mất dấu một kiểm tra quan trọng.

## 8. Những lỗi thiết kế thường gặp

- **Chỉ kiểm tra luồng thành công:** bỏ qua dữ liệu không hợp lệ, điều kiện từ chối và lỗi tích hợp.
- **Chọn dữ liệu tùy ý:** có nhiều giá trị nhưng không đại diện rõ cho lớp tương đương hoặc ranh giới.
- **Bỏ sót tổ hợp điều kiện:** kiểm tra từng điều kiện riêng lẻ nhưng không kiểm tra khi nhiều điều kiện cùng đúng hoặc cùng sai.
- **Chỉ kiểm tra trạng thái, bỏ qua chuyển đổi:** biết một đơn hàng có trạng thái Paid nhưng không xác minh được cách hệ thống đi đến trạng thái đó.
- **Kết quả kỳ vọng mơ hồ:** người chạy test phải tự diễn giải thế nào là đúng.
- **Truy vết hình thức:** liên kết test với yêu cầu nhưng nội dung test không thực sự kiểm tra yêu cầu đó.
- **Đồng nhất thiết kế với thực thi:** có test case không có nghĩa test đã chạy hoặc yêu cầu đã đạt.
- **Không cập nhật sau thay đổi:** test tiếp tục phản ánh quy tắc cũ và tạo cảm giác bao phủ sai lệch.

## 9. Quy trình thực hành từ đầu đến cuối

Với một yêu cầu mới hoặc một thay đổi nghiệp vụ, có thể thực hiện theo trình tự sau:

1. Thu thập và xác nhận cơ sở kiểm thử; ghi rõ điểm chưa rõ và giả định.
2. Tách yêu cầu thành điều kiện kiểm thử có thể quan sát.
3. Xác định rủi ro, mức độ ảnh hưởng và tiêu chí bao phủ phù hợp.
4. Chọn kỹ thuật: phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái hoặc kết hợp chúng.
5. Tạo test case với tiền điều kiện, dữ liệu, bước thực hiện và kết quả kỳ vọng cụ thể.
6. Liên kết test case với yêu cầu, điều kiện, rủi ro và tiêu chí bao phủ.
7. Rà soát khoảng trống, trùng lặp, tính độc lập và khả năng tái hiện.
8. Khi thực thi, lưu kết quả và bằng chứng gắn với build, môi trường và lần chạy.
9. Cập nhật bộ test khi có thay đổi hoặc lỗi mới, đồng thời đánh giá lại rủi ro còn tồn tại.

Một bộ test có mục đích là bộ test mà nhóm có thể giải thích được **vì sao từng phép kiểm tra tồn tại, nó bao phủ điều gì, kết quả đúng được xác định ra sao và bằng chứng nằm ở đâu**. Khi những liên kết đó rõ ràng, việc đánh giá mức độ sẵn sàng, điều tra lỗi và bảo trì kiểm thử sẽ dựa trên thông tin có thể kiểm chứng thay vì cảm nhận về số lượng test.
