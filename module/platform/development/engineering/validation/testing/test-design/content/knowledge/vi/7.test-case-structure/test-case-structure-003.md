# Chọn đầu vào, thao tác và kết quả mong đợi rõ ràng

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case cần mô tả đủ rõ để người khác có thể chuẩn bị đúng dữ liệu, thực hiện đúng hành động và đánh giá kết quả nhất quán. Ba phần cốt lõi là **đầu vào**, **thao tác** và **kết quả mong đợi**. Nếu thiếu một phần, test có thể không tái lập được, không kích hoạt đúng quy tắc hoặc không đưa ra kết luận pass/fail đáng tin cậy.

Đầu vào xác định hệ thống nhận dữ liệu và bối cảnh nào. Thao tác mô tả sự kiện hoặc hành động kích hoạt hành vi cần kiểm tra. Kết quả mong đợi nêu những gì phải quan sát được sau thao tác. Ba phần phải liên kết với mục tiêu test, yêu cầu nguồn và điều kiện ban đầu.

Sau bài học, người học có thể:

- Chọn dữ liệu đầu vào phù hợp với mục tiêu và quy tắc cần kiểm tra.
- Phân biệt tiền điều kiện, dữ liệu đầu vào, thao tác và hậu điều kiện.
- Viết bước thực hiện rõ ràng, tuần tự và có thể tái lập.
- Mô tả expected result cụ thể, có thể quan sát và có căn cứ.
- Kiểm tra cả kết quả chính, trạng thái, dữ liệu lưu và tác động phụ quan trọng.
- Hoàn thiện test case để người khác có thể thực thi và truy vết.

## 1. Cấu trúc cơ bản của một test case

Một test case thường có các thành phần sau:

| Thành phần | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| Test ID và tên | Nhận diện duy nhất trường hợp và hành vi cần kiểm tra | Test này kiểm tra hành vi nào? |
| Mục tiêu và nguồn | Giải thích lý do kiểm tra và liên kết với yêu cầu/rủi ro | Vì sao cần test và căn cứ ở đâu? |
| Tiền điều kiện | Thiết lập trạng thái cần có trước khi bắt đầu | Hệ thống phải ở trạng thái nào? |
| Dữ liệu đầu vào | Cung cấp giá trị và dữ liệu liên quan | Dùng dữ liệu cụ thể nào? |
| Thao tác | Mô tả hành động hoặc sự kiện theo trình tự | Cần làm gì để kích hoạt hành vi? |
| Kết quả mong đợi | Nêu kết quả và tác động cần xác minh | Điều gì phải đúng sau thao tác? |
| Hậu điều kiện và dọn dữ liệu | Xác định trạng thái sau test và cách trả môi trường về trạng thái phù hợp | Cần giữ lại hoặc dọn dữ liệu nào? |

Không phải dự án nào cũng dùng đúng tên trường này. Tuy nhiên, test case cần giữ được các thông tin đủ để tái lập, thực thi, đánh giá và truy vết.

### Phân biệt tiền điều kiện và dữ liệu đầu vào

Hai phần này có liên quan nhưng không giống nhau:

- **Tiền điều kiện (precondition):** trạng thái hoặc điều kiện đã tồn tại trước khi test bắt đầu, chẳng hạn tài khoản đang hoạt động hoặc đơn hàng ở trạng thái Chờ thanh toán.
- **Dữ liệu đầu vào (input):** giá trị được cung cấp hoặc dùng trong thao tác đang kiểm tra, chẳng hạn mật khẩu được nhập, số lượng đặt mua hoặc mã giao dịch trong thông báo.

Ví dụ khi kiểm tra hoàn tiền:

- Tiền điều kiện: giao dịch đã thanh toán, chưa hoàn tiền; người kiểm thử đang dùng tài khoản có quyền phù hợp.
- Dữ liệu đầu vào: mã giao dịch và số tiền yêu cầu hoàn.
- Thao tác: gửi yêu cầu hoàn tiền.
- Kết quả mong đợi: yêu cầu được xử lý theo chính sách, trạng thái và số tiền hoàn được ghi nhận đúng.

Việc phân biệt giúp biết dữ liệu nào cần tạo trước và dữ liệu nào được thay đổi trong quá trình kiểm thử.

## 2. Chọn đầu vào theo mục tiêu kiểm thử

Đầu vào phải giúp kích hoạt điều kiện mà test muốn kiểm tra. Không chọn dữ liệu chỉ vì dễ có sẵn hoặc vì nó làm kịch bản chạy thành công.

### Xác định các trường dữ liệu có ảnh hưởng

Từ yêu cầu và quy tắc nghiệp vụ, liệt kê:

- Trường bắt buộc và trường tùy chọn.
- Kiểu dữ liệu, định dạng, đơn vị và độ chính xác.
- Miền giá trị hợp lệ và không hợp lệ.
- Giá trị mặc định, giá trị rỗng và dữ liệu bị thiếu.
- Quan hệ giữa các trường.
- Vai trò, trạng thái, cấu hình và thời điểm có thể ảnh hưởng kết quả.

Ví dụ, khi kiểm tra phí giao hàng, đầu vào có thể bao gồm địa chỉ nhận, khu vực, trọng lượng, kích thước, phương thức vận chuyển và loại khách hàng. Chỉ thay đổi trọng lượng trong khi giữ các yếu tố còn lại cố định giúp xác định ảnh hưởng của trọng lượng. Nếu thay nhiều yếu tố cùng lúc, khó biết điều kiện nào làm thay đổi kết quả.

### Chọn giá trị đại diện

Khi một miền dữ liệu có nhiều giá trị, chọn các giá trị đại diện cho từng lớp tương đương. Các giá trị trong cùng một lớp được kỳ vọng xử lý theo cùng một quy tắc.

Ví dụ, với số lượng đặt mua là số nguyên dương:

| Lớp dữ liệu | Ví dụ đầu vào | Mục đích |
|---|---:|---|
| Hợp lệ | 1, 5, 20 | Kiểm tra các giá trị dương trong giới hạn |
| Không hợp lệ do bằng 0 | 0 | Kiểm tra điều kiện số lượng phải lớn hơn 0 |
| Không hợp lệ do âm | -1 | Kiểm tra từ chối số lượng âm |
| Không hợp lệ do sai kiểu | "năm" | Kiểm tra đầu vào không phải số nguyên |
| Vượt giới hạn | 101 nếu giới hạn là 100 | Kiểm tra giới hạn tối đa |

Không cần thử mọi số nguyên nếu các giá trị trong một lớp được xử lý giống nhau. Nhưng phải có căn cứ để xác định lớp và chọn đại diện.

### Chọn giá trị biên

Lỗi thường xuất hiện ở ranh giới của miền hợp lệ. Nếu giới hạn là từ 1 đến 100, các giá trị quan trọng gồm 0, 1, 2, 99, 100 và 101.

| Vị trí | Giá trị | Kỳ vọng nếu miền hợp lệ là 1–100 |
|---|---:|---|
| Ngay dưới biên dưới | 0 | Từ chối |
| Đúng biên dưới | 1 | Chấp nhận |
| Ngay trên biên dưới | 2 | Chấp nhận |
| Ngay dưới biên trên | 99 | Chấp nhận |
| Đúng biên trên | 100 | Chấp nhận |
| Ngay trên biên trên | 101 | Từ chối |

Với ngày giờ, tiền tệ, phần trăm hoặc số thập phân, cần xác định đơn vị nhỏ nhất và cách làm tròn trước khi chọn giá trị sát biên.

### Kiểm tra tổ hợp điều kiện

Khi kết quả phụ thuộc nhiều trường, chọn đầu vào theo bảng quyết định hoặc quy tắc kết hợp. Ví dụ, quyền hoàn tiền có thể phụ thuộc vào vai trò, trạng thái giao dịch và thời hạn hoàn tiền. Một test chỉ thay đổi vai trò nhưng giữ các điều kiện khác hợp lệ giúp kiểm tra riêng quyền; các tổ hợp khác cần được chọn để xác minh tương tác.

Không tạo tổ hợp ngẫu nhiên mà không gắn với điều kiện nghiệp vụ. Mỗi bộ đầu vào nên có mục tiêu rõ: kiểm tra một lớp, một biên, một tổ hợp điều kiện hoặc một rủi ro.

## 3. Làm cho dữ liệu đầu vào rõ và tái lập được

Một đầu vào có thể tái lập cần ghi giá trị cụ thể, đơn vị và nguồn dữ liệu. Các cụm như “một khách hàng hợp lệ”, “số tiền lớn” hoặc “ngày gần đây” thường không đủ để thực thi nhất quán.

### Ghi giá trị và đơn vị

Ví dụ:

- Tốt: **subtotal = 650000 VND**, **shippingFee = 30000 VND**.
- Chưa rõ: **subtotal = 650000**, vì không biết đơn vị tiền.
- Tốt: **createdAt = 2026-12-10T09:00:00+07:00**.
- Chưa rõ: **createdAt = sáng nay**, vì phụ thuộc ngày và múi giờ thực thi.

Với số thập phân, ngày giờ, tiền tệ và dữ liệu đo lường, ghi định dạng, độ chính xác và múi giờ nếu có ảnh hưởng.

### Dùng dữ liệu có thể nhận diện

Trong test case, có thể tham chiếu mã fixture hoặc dữ liệu đã chuẩn bị:

| Data ID | Mô tả | Giá trị hoặc trạng thái quan trọng |
|---|---|---|
| CUST-GOLD-01 | Khách hàng hạng Gold | Tài khoản hoạt động, hạng Gold |
| ORDER-PENDING-01 | Đơn hàng chờ thanh toán | Trạng thái Chờ thanh toán, chưa có giao dịch thành công |
| ITEM-STOCK-01 | Sản phẩm còn một đơn vị | Số lượng khả dụng bằng 1 |

Nếu dùng mã tham chiếu, tài liệu hoặc fixture tương ứng phải được quản lý và có thể truy cập. Không dùng dữ liệu cá nhân thật nếu không cần thiết; ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh và cho phép sử dụng.

### Kiểm soát dữ liệu phụ thuộc thời gian và môi trường

Một test có thể thay đổi kết quả theo ngày, múi giờ, cấu hình, phiên bản dịch vụ hoặc dữ liệu bên ngoài. Ghi rõ những yếu tố này trong tiền điều kiện hoặc cấu hình test.

Ví dụ, kiểm tra mã ưu đãi hết hạn cần biết thời điểm hết hạn và thời điểm hệ thống đánh giá. Nếu không cố định thời gian kiểm thử hoặc không xác định múi giờ, cùng một test có thể lúc pass lúc fail.

### Giữ các yếu tố không liên quan ổn định

Khi mục tiêu là kiểm tra một biến, giữ các biến khác không đổi. Đây là cách giảm nhiễu và giúp kết luận nguyên nhân.

Ví dụ, để xác minh phí vận chuyển không tham gia cơ sở tính giảm giá, tạo hai trường hợp chỉ khác phí vận chuyển; giữ hạng thành viên và giá trị hàng hóa giống nhau. Mức giảm phải giữ nguyên theo quy tắc.

## 4. Viết thao tác rõ ràng và có trình tự

Thao tác (test steps) mô tả chính xác những gì người kiểm thử hoặc hệ thống thực hiện để kích hoạt hành vi. Mỗi bước nên dùng động từ cụ thể và chỉ rõ đối tượng tác động.

Ví dụ:

1. Mở đơn hàng DH-100 đang ở trạng thái Chờ thanh toán.
2. Gửi thông báo thanh toán thành công với mã giao dịch GD-100.
3. Truy vấn trạng thái đơn hàng DH-100.
4. Kiểm tra số bản ghi giao dịch thành công của GD-100.

Các bước này có thứ tự rõ và tạo ra bằng chứng có thể kiểm tra.

### Một bước nên có một hành động chính

Tránh gộp nhiều hành động không liên quan vào một bước:

- Chưa tốt: “Đăng nhập, tạo đơn, thanh toán, mở lịch sử và kiểm tra hoàn tiền”.
- Tốt hơn: tách mỗi hành động thành một bước, hoặc chia thành các test case theo mục tiêu.

Việc tách bước giúp xác định điểm thất bại và hỗ trợ chạy lại từ bước phù hợp.

### Nêu rõ đối tượng và giá trị thao tác

Không viết “nhập dữ liệu” nếu không chỉ rõ dữ liệu nào. Không viết “cập nhật trạng thái” nếu không nêu trạng thái đích.

Ví dụ:

- Chưa rõ: “Nhập số lượng”.
- Rõ: “Nhập số lượng đặt mua là 101 cho sản phẩm ITEM-01 có giới hạn tối đa 100”.
- Chưa rõ: “Gửi yêu cầu”.
- Rõ: “Gửi yêu cầu hoàn 200.000 VND cho giao dịch TX-100”.

### Tách thao tác khỏi expected result

Bước thực hiện mô tả điều được làm; expected result mô tả điều hệ thống phải tạo ra. Không trộn hai phần:

~~~text
Bước: Gửi yêu cầu hoàn tiền 200.000 VND cho giao dịch TX-100.
Expected: Hệ thống tạo một yêu cầu hoàn tiền 200.000 VND và cập nhật trạng thái theo chính sách.
~~~

Không viết “Nhấn hoàn tiền và hệ thống hoàn thành thành công” trong phần thao tác, vì câu đó đã đưa kết luận vào bước thực hiện.

### Chỉ rõ phương thức thực hiện phù hợp

Nếu kiểm tra hành vi nghiệp vụ, thao tác có thể được mô tả ở mức nghiệp vụ. Nếu kiểm tra API, giao thức hoặc giao diện, nêu endpoint, phương thức, payload hoặc thao tác UI khi đó là một phần của mục tiêu.

Ví dụ kiểm tra hợp đồng API:

~~~text
1. Gửi POST /orders với payload có quantity = 101.
2. Ghi nhận HTTP status và response body.
~~~

Ví dụ kiểm tra nghiệp vụ:

~~~text
1. Khách hàng gửi đơn đặt 101 sản phẩm khi giới hạn cho phép là 100.
~~~

Mức chi tiết cần phù hợp với tầng kiểm thử, tránh gắn mọi test nghiệp vụ với bố cục giao diện hoặc tên hàm nội bộ.

## 5. Viết kết quả mong đợi có thể đánh giá

Expected result mô tả kết quả mà hệ thống phải tạo ra. Kết quả cần rõ, có thể quan sát và có căn cứ từ yêu cầu, quy tắc hoặc oracle đã xác nhận.

### Tránh kết quả mơ hồ

| Expected chưa rõ | Expected có thể kiểm chứng |
|---|---|
| Đơn được tạo thành công | Một đơn mới được tạo với trạng thái Chờ thanh toán và mã đơn không rỗng |
| Thanh toán lỗi | Đơn không chuyển sang Đã xác nhận và không có bản ghi thanh toán thành công |
| Giá được tính đúng | Tổng thanh toán là 615.000 VND theo các thành phần đã nêu |
| Người dùng không được phép | API trả kết quả từ chối theo hợp đồng; dữ liệu phê duyệt không thay đổi |
| Hệ thống hoạt động bình thường | Thời gian phản hồi không vượt ngưỡng đã quy định trong điều kiện tải cụ thể |

Các từ “thành công”, “thất bại”, “đúng” hoặc “bình thường” chỉ có ý nghĩa khi được bổ sung tiêu chí quan sát.

### Kiểm tra nhiều lớp kết quả

Một thao tác có thể tạo nhiều tác động cần xác minh:

1. **Đầu ra trực tiếp:** giá trị trả về, mã trạng thái, nội dung thông báo.
2. **Trạng thái nghiệp vụ:** đơn hàng, giao dịch hoặc hồ sơ chuyển sang trạng thái nào.
3. **Dữ liệu lưu trữ:** bản ghi nào được tạo, trường nào thay đổi và dữ liệu nào phải giữ nguyên.
4. **Sự kiện và tích hợp:** thông điệp nào được phát, số lần phát và định danh liên quan.
5. **Tài nguyên:** tồn kho, hạn mức hoặc số dư được giữ, sử dụng hay giải phóng.
6. **Tác động bị cấm:** không tạo bản ghi trùng, không thu tiền hai lần, không cấp quyền trái phép.

Không phải test nào cũng cần kiểm tra mọi lớp. Chọn những lớp liên quan trực tiếp tới mục tiêu và rủi ro của test.

### Ghi số lượng và tính duy nhất

Nếu yêu cầu nói chỉ tạo một bản ghi, expected cần xác minh số lượng bằng một. Chỉ kiểm tra “bản ghi tồn tại” không phát hiện trường hợp tạo trùng.

Nếu yêu cầu nói không thay đổi dữ liệu khi bị từ chối, cần so sánh dữ liệu trước và sau hoặc kiểm tra các trường liên quan không đổi. Không suy ra điều đó chỉ từ mã phản hồi lỗi.

### Expected cho thời gian và xử lý bất đồng bộ

Nếu có yêu cầu thời gian, ghi ngưỡng và điều kiện đo. Nếu hệ thống xử lý nền, xác định trạng thái cuối, thời hạn chờ và cách quan sát hoàn tất.

Không dùng thời gian chờ tùy ý. Ví dụ, nếu yêu cầu quy định xử lý trong tối đa 5 giây, test cần đo trong môi trường và tải đã nêu, với điểm bắt đầu/kết thúc rõ ràng.

## 6. Ví dụ hoàn chỉnh: tính giá đơn hàng

Giả sử quy tắc đã được xác nhận:

- Khách hàng Gold được giảm 10% giá trị hàng hóa.
- Phí vận chuyển không tham gia cơ sở tính.
- Mức giảm tối đa là 100.000 VND.
- Hạng Silver không nhận mức giảm thành viên Gold.

### Test case: Gold được giảm trên giá trị hàng hóa

~~~text
Test ID: TC-DIS-01
Tên: Ưu đãi - Tính giảm 10% giá trị hàng hóa cho khách Gold

Mục tiêu:
Xác minh mức giảm được tính trên giá trị hàng hóa, không bao gồm
phí vận chuyển và tuân thủ giới hạn tối đa.

Nguồn:
BR-DISCOUNT-01, BR-DISCOUNT-02

Tiền điều kiện:
- Khách hàng CUST-GOLD-01 đang hoạt động và có hạng Gold.
- Giỏ hàng có thể thanh toán.

Dữ liệu đầu vào:
- Giá trị hàng hóa: 650.000 VND
- Phí vận chuyển: 30.000 VND
- Tỷ lệ giảm: 10%
- Mức giảm tối đa: 100.000 VND

Thao tác:
1. Đăng nhập bằng khách hàng CUST-GOLD-01.
2. Mở giỏ hàng có giá trị hàng hóa 650.000 VND.
3. Chọn phương thức giao hàng có phí 30.000 VND.
4. Yêu cầu hệ thống tính và hiển thị tổng tiền.

Kết quả mong đợi:
- Giá trị dùng để tính giảm là 650.000 VND.
- Mức giảm thành viên là 65.000 VND.
- Phí vận chuyển là 30.000 VND và không được giảm.
- Tổng thanh toán là 615.000 VND.

Hậu điều kiện:
- Không tạo đơn hàng hoặc giao dịch thanh toán nếu thao tác chỉ là xem tổng tiền.
~~~

Expected được tính độc lập từ quy tắc: 650.000 × 10% = 65.000; tổng thanh toán = 650.000 + 30.000 - 65.000 = 615.000 VND. Test không dùng hàm tính giá của sản phẩm để tạo expected.

### Các test case bổ sung quanh giới hạn

| Test ID | Đầu vào chính | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| TC-DIS-02 | Gold; hàng hóa 999.990 VND; vận chuyển 0 VND | Tính tổng tiền | Giảm 99.999 VND; tổng thanh toán 899.991 VND |
| TC-DIS-03 | Gold; hàng hóa 1.000.000 VND; vận chuyển 0 VND | Tính tổng tiền | Giảm đúng mức trần 100.000 VND; tổng thanh toán 900.000 VND |
| TC-DIS-04 | Gold; hàng hóa 1.000.010 VND; vận chuyển 0 VND | Tính tổng tiền | Mức giảm không vượt 100.000 VND; tổng thanh toán 900.010 VND |
| TC-DIS-05 | Silver; hàng hóa 500.000 VND; vận chuyển 30.000 VND | Tính tổng tiền | Không có giảm thành viên Gold; tổng thanh toán 530.000 VND |

Các giá trị 999.990, 1.000.000 và 1.000.010 VND giúp kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng mà mức giảm 10% đạt 100.000 VND. Các phép tính không tạo phần lẻ của một đồng, nên không phụ thuộc vào quy tắc làm tròn chưa được nêu.

## 7. Ví dụ: kiểm tra dữ liệu đầu vào không hợp lệ

Giả sử số lượng đặt mua phải là số nguyên từ 1 đến 100. Một test case cho biên trên có thể viết:

~~~text
Test ID: TC-QTY-06
Tên: Đặt hàng - Từ chối số lượng vượt giới hạn tối đa

Mục tiêu:
Xác minh hệ thống không chấp nhận số lượng lớn hơn 100 cho một dòng hàng.

Tiền điều kiện:
- Sản phẩm ITEM-01 đang được phép đặt hàng.
- Tồn kho đủ để không làm nhiễu điều kiện giới hạn số lượng.

Dữ liệu đầu vào:
- Sản phẩm: ITEM-01
- Số lượng: 101

Thao tác:
1. Mở giỏ hàng.
2. Thêm ITEM-01 với số lượng 101.
3. Gửi yêu cầu cập nhật giỏ hàng.

Kết quả mong đợi:
- Hệ thống từ chối số lượng 101 theo quy tắc giới hạn.
- Giỏ hàng không ghi nhận số lượng 101.
- Không tạo đơn hàng từ yêu cầu không hợp lệ.
- Người dùng nhận được thông báo chỉ rõ giới hạn cho phép.
~~~

Tiền điều kiện nêu tồn kho đủ để test tập trung vào giới hạn số lượng. Nếu tồn kho chỉ có 10, hệ thống có thể từ chối vì hết hàng trước khi kiểm tra giới hạn, khiến test không chứng minh được quy tắc cần kiểm tra.

## 8. Ví dụ: kiểm tra trạng thái và tác động sau thao tác

Khi kiểm tra chuyển trạng thái, cần ghi trạng thái ban đầu, sự kiện kích hoạt và trạng thái mong đợi. Nếu thao tác bị từ chối, cũng phải xác định dữ liệu nào không được thay đổi.

~~~text
Test ID: TC-PAY-04
Tên: Thanh toán - Giữ đơn ở trạng thái chờ khi giao dịch bị từ chối

Mục tiêu:
Xác minh kết quả từ chối thanh toán không xác nhận đơn và không
ghi nhận một giao dịch thành công.

Tiền điều kiện:
- Đơn DH-200 đang ở trạng thái Chờ thanh toán.
- Chưa có giao dịch thành công cho DH-200.
- Nhà cung cấp thử nghiệm được cấu hình trả kết quả từ chối.

Dữ liệu đầu vào:
- Mã đơn: DH-200
- Mã giao dịch: GD-200
- Kết quả nhà cung cấp: Bị từ chối

Thao tác:
1. Gửi yêu cầu thanh toán cho DH-200.
2. Nhận phản hồi từ chối cho GD-200.
3. Truy vấn trạng thái đơn và bản ghi giao dịch.

Kết quả mong đợi:
- DH-200 không chuyển sang Đã xác nhận hoặc Đã thanh toán.
- Không có bản ghi thanh toán thành công cho GD-200.
- Kết quả từ chối được lưu hoặc trả về theo hợp đồng tích hợp.
- Không phát thông báo xác nhận thanh toán.
~~~

Nếu chính sách quy định giải phóng hàng đã giữ khi thanh toán bị từ chối, thêm kết quả đó. Nếu chính sách chưa được nêu, ghi câu hỏi làm rõ thay vì tự thêm kỳ vọng.

## 9. Các lỗi thường gặp khi viết đầu vào, thao tác và expected

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Đầu vào ghi “dữ liệu hợp lệ” | Không thể tái lập trường hợp | Ghi giá trị, kiểu, đơn vị và mã dữ liệu cụ thể |
| Không ghi trạng thái ban đầu | Kết quả phụ thuộc dữ liệu tồn tại từ lần chạy trước | Nêu tiền điều kiện và cách thiết lập |
| Thay đổi nhiều biến không liên quan | Khó xác định nguyên nhân của kết quả | Giữ các biến khác ổn định hoặc giải thích mục tiêu tổ hợp |
| Bước thực hiện gộp nhiều hành động | Khó tìm điểm lỗi | Tách thành các bước có thứ tự và động từ rõ |
| Thao tác không nêu đối tượng | Người thực thi có thể chọn sai dữ liệu | Ghi ID, trường và giá trị cần thao tác |
| Expected chỉ ghi “thành công” | Không có tiêu chí pass/fail | Nêu giá trị, trạng thái và tác động cụ thể |
| Chỉ kiểm tra phản hồi, bỏ qua dữ liệu lưu | Có thể bỏ sót giao dịch trùng hoặc cập nhật sai | Kiểm tra các lớp kết quả liên quan tới mục tiêu |
| Dùng dữ liệu môi trường không ổn định | Test lúc pass lúc fail | Dùng fixture, snapshot hoặc dữ liệu được kiểm soát |
| Expected lấy từ chính thuật toán đang kiểm thử | Lỗi chung có thể bị che giấu | Dùng oracle độc lập đã xác nhận |
| Không có hậu điều kiện hoặc dọn dữ liệu | Test sau bị ảnh hưởng bởi test trước | Ghi cách khôi phục trạng thái hoặc cách ly dữ liệu |

## 10. Mẫu ghi test case có thể tái sử dụng

Có thể dùng mẫu sau để chuẩn hóa cách viết:

~~~text
Test ID:
Tên test:
Mục tiêu:
Yêu cầu / Quy tắc / Risk ID:
Ưu tiên:

Tiền điều kiện:
-

Dữ liệu đầu vào:
- Tên trường / đối tượng:
- Giá trị:
- Kiểu / đơn vị / định dạng:
- Nguồn hoặc Data ID:

Thao tác:
1.
2.
3.

Kết quả mong đợi:
- Đầu ra:
- Trạng thái:
- Dữ liệu lưu:
- Sự kiện / tích hợp:
- Tác động không được xảy ra:

Hậu điều kiện:
Dọn dữ liệu:
Môi trường / phiên bản:
Ghi chú / giả định:
~~~

Không phải test case nào cũng cần điền mọi dòng. Hãy bỏ trường không liên quan, nhưng không bỏ thông tin thiết yếu để tái lập và đánh giá.

## 11. Review test case trước khi thực thi

Trước khi đưa test vào bộ kiểm thử, review theo thứ tự:

1. **Mục tiêu:** hành vi cần kiểm tra có rõ và liên kết với nguồn không?
2. **Tiền điều kiện:** trạng thái ban đầu có đủ và có thể thiết lập không?
3. **Đầu vào:** dữ liệu có cụ thể, hợp lệ với mục tiêu và đủ để kích hoạt điều kiện không?
4. **Thao tác:** các bước có đúng thứ tự, có thể thực hiện và không chứa kết luận mong đợi không?
5. **Expected:** kết quả có cụ thể, quan sát được và có oracle đáng tin cậy không?
6. **Tác động phụ:** có cần kiểm tra trạng thái, dữ liệu, sự kiện hoặc tác động bị cấm không?
7. **Tái lập:** người khác có thể chạy lại trong điều kiện đã ghi không?
8. **Dọn dẹp:** test có để lại dữ liệu hoặc trạng thái ảnh hưởng test khác không?
9. **Truy vết:** kết quả có thể liên kết về yêu cầu, quy tắc và rủi ro không?

Nếu thiếu yêu cầu hoặc expected chưa rõ, dừng việc chốt kết quả cho trường hợp đó và ghi câu hỏi cần xác nhận. Một test case có vẻ chi tiết nhưng dựa trên giả định chưa được duyệt vẫn có thể dẫn đến kết luận sai.

## 12. Checklist trước khi hoàn tất test case

- [ ] Test ID, tên và mục tiêu xác định rõ hành vi cần kiểm tra.
- [ ] Yêu cầu, quy tắc hoặc rủi ro nguồn được liên kết.
- [ ] Tiền điều kiện mô tả trạng thái cần có trước khi chạy.
- [ ] Đầu vào có giá trị cụ thể, kiểu, đơn vị và định dạng khi cần.
- [ ] Dữ liệu được chọn để kiểm tra lớp, biên hoặc tổ hợp điều kiện phù hợp.
- [ ] Các yếu tố không liên quan được giữ ổn định hoặc được giải thích.
- [ ] Thao tác có thứ tự và dùng động từ cụ thể.
- [ ] Mỗi bước nêu rõ đối tượng và hành động cần thực hiện.
- [ ] Expected result có thể quan sát và có căn cứ độc lập.
- [ ] Trạng thái, dữ liệu lưu và tác động phụ quan trọng được kiểm tra.
- [ ] Các tác động không được phép xảy ra được nêu rõ khi liên quan.
- [ ] Hậu điều kiện và cách dọn dữ liệu không ảnh hưởng test khác.
- [ ] Người khác có thể tái lập test từ thông tin đã ghi.

## Kết luận

Một test case rõ ràng kết nối được dữ liệu đầu vào, thao tác và kết quả mong đợi trong cùng một mục tiêu kiểm thử. Đầu vào cần đại diện đúng điều kiện, thao tác phải có trình tự và expected phải có tiêu chí quan sát được. Khi bổ sung tiền điều kiện, hậu điều kiện và truy vết, test case có thể được thực thi nhất quán, phân tích khi thất bại và duy trì khi yêu cầu thay đổi.
