# Tránh tính expected result bằng chính thuật toán đang được kiểm tra

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case chỉ có giá trị khi kết quả mong đợi (expected result) có căn cứ độc lập với hành vi thực tế đang kiểm tra. Nếu nhóm dùng chính hàm, công thức hoặc dữ liệu của phần mềm để tính expected result, cùng một lỗi có thể xuất hiện ở cả hai phía. Test khi đó vẫn pass dù sản phẩm sai.

Ví dụ, hệ thống tính giảm giá sai vì đưa phí vận chuyển vào cơ sở tính. Nếu test gọi lại hàm tính giảm giá của hệ thống để lấy expected result, cả kết quả thực tế và kết quả mong đợi đều chứa cùng lỗi. Việc so sánh không phát hiện được sai lệch. Người thiết kế cần dựa vào quy tắc nghiệp vụ đã được xác nhận, dữ liệu chuẩn, phép tính độc lập hoặc một quan hệ có thể kiểm chứng để tạo oracle đáng tin cậy.

Sau bài học, người học có thể:

- Giải thích vì sao expected result cần có nguồn và cách suy ra độc lập.
- Nhận diện rủi ro khi tái sử dụng thuật toán, hàm hoặc dữ liệu của hệ thống trong phần expected.
- Chọn phương pháp tạo oracle phù hợp với từng loại kiểm thử.
- Ghi rõ công thức, dữ liệu chuẩn, đơn vị, độ chính xác và điều kiện của kết quả mong đợi.
- Xử lý trường hợp chưa có oracle chính xác bằng cách làm rõ yêu cầu, kiểm tra bất biến hoặc quan hệ giữa nhiều lần chạy.

## 1. Expected result và test oracle

Expected result mô tả điều test case yêu cầu hệ thống phải tạo ra sau khi thực hiện thao tác với dữ liệu và tiền điều kiện đã cho. Kết quả có thể là:

- Giá trị trả về hoặc nội dung hiển thị.
- Trạng thái mới của đối tượng.
- Bản ghi được tạo, cập nhật hoặc giữ nguyên.
- Sự kiện, thông báo hoặc yêu cầu tích hợp được phát ra.
- Quyền được cho phép hoặc từ chối.
- Tác động phụ phải xảy ra hoặc tuyệt đối không được xảy ra.
- Thời gian phản hồi hoặc một khoảng thời gian được quy định.

**Test oracle** là nguồn hoặc cơ chế dùng để xác định kết quả nào là đúng. Expected result là kết quả cụ thể được viết trong test case; oracle là căn cứ giúp người thiết kế xác định kết quả đó.

Ví dụ, một yêu cầu nêu rằng khách hàng hạng Gold được giảm 10% giá trị hàng hóa, tối đa 100.000 đồng, không tính phí vận chuyển. Quy tắc đã được xác nhận là oracle. Với giá trị hàng hóa 650.000 đồng và phí vận chuyển 30.000 đồng, người thiết kế có thể tự tính mức giảm là 65.000 đồng và tổng thanh toán là 615.000 đồng. Đây là expected result của trường hợp đó.

Oracle cần trả lời được câu hỏi: “Vì sao kết quả này đúng?” Nếu câu trả lời chỉ là “vì chương trình đang trả về như vậy” hoặc “vì hàm tính trong test trả về như vậy”, expected result chưa có căn cứ độc lập.

## 2. Vì sao không dùng lại thuật toán đang được kiểm tra?

Mục tiêu của test là phát hiện sai lệch giữa hành vi thực tế và quy tắc mong muốn. Nếu hai phía dùng chung cách tính, dữ liệu hoặc thành phần có lỗi, sai lệch có thể bị che khuất.

### Lỗi dùng chung ở cả hai phía

Giả sử sản phẩm có hàm:

~~~text
calculateDiscount(order)
~~~

Hàm này vô tình tính cả phí vận chuyển vào giá trị được giảm. Nếu test viết:

~~~text
expected = calculateDiscount(order)
actual = checkout(order).discount
assert actual == expected
~~~

thì expected và actual đều có thể sai theo cùng một cách. Test đang xác nhận hai lần gọi cho ra cùng kết quả, chứ chưa xác nhận kết quả phù hợp với chính sách.

### Các dạng phụ thuộc làm mất tính độc lập

- **Dùng chung hàm:** expected gọi trực tiếp hàm hoặc lớp đang được kiểm thử.
- **Dùng chung thuật toán:** test tự viết lại cùng thuật toán, cùng thứ tự bước và cùng giả định với phần mềm.
- **Dùng chung dữ liệu sai:** expected lấy từ bảng hoặc dữ liệu do chính hệ thống đang kiểm tra sinh ra mà chưa xác minh.
- **Dùng chung cấu hình:** test và sản phẩm cùng đọc một cấu hình sai, nên kết quả so sánh vẫn khớp.
- **Dùng chung giả định:** cả test và sản phẩm cùng diễn giải mơ hồ theo một cách chưa được phê duyệt.
- **Dùng chung phụ thuộc:** hai phần cùng sử dụng một thư viện tính toán có lỗi hoặc một dịch vụ ngoài trả dữ liệu sai.

Tính độc lập không có nghĩa test phải được viết bằng ngôn ngữ khác hoặc không được dùng bất kỳ thư viện chung nào. Điều quan trọng là nguồn xác định kết quả và cách suy ra expected không lặp lại nguyên nhân lỗi mà test cần phát hiện.

## 3. Các cách tạo expected result độc lập

Không có một phương pháp oracle phù hợp với mọi loại kiểm thử. Hãy chọn cách dựa trên bản chất yêu cầu, mức độ phức tạp, khả năng có dữ liệu chuẩn và mức rủi ro.

### Tính độc lập từ đặc tả đã được xác nhận

Với quy tắc đơn giản, có thể tính expected bằng tay từ yêu cầu, tiêu chí chấp nhận hoặc công thức nghiệp vụ đã được chủ sở hữu xác nhận. Ghi rõ nguồn, phiên bản, đơn vị và từng bước tính.

Ví dụ: giảm 10% trên giá trị hàng hóa, không bao gồm vận chuyển, tối đa 100.000 đồng. Với giá trị hàng hóa 650.000 đồng:

~~~text
Mức giảm thô = 650.000 × 10% = 65.000 đồng
Mức giảm áp dụng = min(65.000, 100.000) = 65.000 đồng
Tổng thanh toán = 650.000 + 30.000 - 65.000
                = 615.000 đồng
~~~

Phép tính này dựa trên quy tắc nghiệp vụ và dữ liệu đầu vào. Nó không gọi hàm tính giảm giá của ứng dụng.

### Dữ liệu chuẩn hoặc bộ kết quả vàng (golden data)

Golden data là tập dữ liệu đầu vào và kết quả đã được xác minh, có nguồn đáng tin cậy và được quản lý phiên bản. Có thể lấy từ:

- Ví dụ chính thức trong đặc tả hoặc tiêu chí chấp nhận.
- Bảng tham chiếu được nghiệp vụ phê duyệt.
- Kết quả tính độc lập đã được chuyên gia xác minh.
- Bộ dữ liệu chuẩn của một định dạng hoặc giao thức.
- Dữ liệu thực tế đã được làm sạch, ẩn danh và xác nhận quyền sử dụng.

Ví dụ:

| Mã bộ dữ liệu | Hạng | Giá trị hàng hóa | Vận chuyển | Mức giảm chuẩn | Tổng thanh toán |
|---|---|---:|---:|---:|---:|
| GOLD-01 | Gold | 650.000 | 30.000 | 65.000 | 615.000 |
| GOLD-02 | Gold | 1.000.000 | 30.000 | 100.000 | 930.000 |
| SILVER-01 | Silver | 500.000 | 30.000 | 0 | 530.000 |

Golden data cần lưu nguồn, ngày xác minh, phiên bản quy tắc và người phê duyệt. Khi quy tắc đổi, đánh giá lại các giá trị bị ảnh hưởng. Không dùng kết quả do chính phiên bản phần mềm đang kiểm thử sinh ra làm dữ liệu vàng nếu chưa có bước xác minh độc lập.

### Bộ tham chiếu độc lập

Với thuật toán phức tạp, có thể so sánh phần mềm với một cách triển khai tham chiếu được xây dựng độc lập. Ví dụ, một bộ chuyển đổi định dạng có thể được so sánh với công cụ tham chiếu được duy trì riêng hoặc một triển khai chuẩn đã được xác minh.

Để tránh lỗi dùng chung:

- Xây dựng từ đặc tả hoặc nguồn khác, không sao chép mã sản phẩm.
- Dùng cấu trúc dữ liệu và cách triển khai khác nếu có thể.
- Xác minh bộ tham chiếu bằng ví dụ chuẩn và review độc lập.
- Ghi rõ phiên bản và giới hạn của bộ tham chiếu.
- Không coi hai triển khai là độc lập nếu chúng cùng dùng một thư viện hoặc dữ liệu có thể chứa cùng lỗi.

### Kiểm thử sai khác (differential testing)

Differential testing chạy cùng đầu vào qua hai hoặc nhiều triển khai độc lập rồi so sánh kết quả. Phương pháp hữu ích khi không dễ viết expected result cho từng đầu vào, chẳng hạn bộ phân tích cú pháp, bộ chuyển đổi dữ liệu hoặc phép tính phức tạp.

Ví dụ, cùng một tài liệu JSON được xử lý bởi hai parser độc lập. Nếu kết quả khác nhau, nhóm điều tra sự khác biệt theo đặc tả. Không mặc định một triển khai là đúng chỉ vì nó được dùng lâu hơn; cần xác định nguồn tham chiếu hoặc quy tắc phân xử.

### Kiểm thử dựa trên tính chất (metamorphic testing)

Khi không biết chính xác đầu ra cho từng đầu vào, có thể kiểm tra quan hệ phải đúng giữa nhiều lần chạy. Quan hệ đó gọi là tính chất hoặc quan hệ metamorphic.

Ví dụ:

- Nếu sắp xếp tăng dần một danh sách rồi thêm một phần tử nhỏ hơn mọi phần tử hiện có và sắp xếp lại, phần tử mới phải đứng đầu.
- Nếu thay đổi riêng phí vận chuyển trong ví dụ chính sách giảm giá, mức giảm thành viên phải giữ nguyên vì phí vận chuyển không nằm trong cơ sở tính.
- Nếu gửi lại một yêu cầu tạo giao dịch với cùng mã định danh idempotency theo hợp đồng, hệ thống không được tạo thêm một giao dịch mới.
- Nếu lọc một tập hợp theo điều kiện A rồi tiếp tục lọc theo điều kiện B, kết quả phải là tập con thỏa mãn cả A và B.

Metamorphic testing kiểm tra tính nhất quán giữa các lần chạy. Nó không tự chứng minh mọi đầu ra đều đúng. Tính chất được dùng làm oracle cũng phải có căn cứ từ đặc tả, toán học hoặc quy tắc nghiệp vụ.

### Bất biến và định luật bảo toàn

Bất biến là điều kiện phải luôn đúng trong phạm vi xác định. Chúng đặc biệt hữu ích khi kết quả chính khó tính độc lập nhưng quan hệ giữa dữ liệu có thể xác minh.

Ví dụ:

- Tổng số lượng tồn kho không thể âm.
- Tổng số tiền phân bổ phải bằng số tiền nguồn nếu quy tắc yêu cầu phân bổ đầy đủ.
- Một giao dịch đã xác nhận không được có hai mã định danh thu tiền khác nhau cho cùng một lần thanh toán.
- Số bản ghi sau khi chuyển đổi phải bằng số bản ghi đầu vào nếu quy tắc không cho phép loại bỏ.
- Sau khi hoàn tác, trạng thái dữ liệu phải trở về trạng thái đã được quy định trước giao dịch.

Bất biến cần xác định phạm vi, thời điểm kiểm tra và ngoại lệ được phép. Ví dụ, tồn kho tạm thời có thể bị giữ trong một giao dịch; bất biến cần xét tổng hàng khả dụng và hàng đã giữ theo mô hình dữ liệu của hệ thống.

### Đặc tả hình thức hoặc mô hình tham chiếu

Với quy tắc trạng thái hoặc giao thức phức tạp, mô hình trạng thái, bảng quyết định, schema hoặc đặc tả hình thức có thể làm oracle. Test kiểm tra hệ thống có chuyển trạng thái, chấp nhận dữ liệu và tạo kết quả phù hợp với mô hình hay không.

Ví dụ, nếu đơn hàng chỉ được chuyển từ Chờ thanh toán sang Đã xác nhận sau khi có sự kiện thanh toán hợp lệ, mô hình trạng thái có thể xác định các chuyển tiếp được phép và bị cấm. Expected result được suy ra từ mô hình đã được duyệt, không từ trạng thái mà chương trình tình cờ tạo ra.

## 4. Quy trình xác định expected result

Có thể dùng quy trình sau cho mỗi test case:

### Bước 1: Xác định yêu cầu nguồn

Ghi mã yêu cầu, quy tắc nghiệp vụ, tiêu chí chấp nhận, phiên bản và người có thẩm quyền xác nhận. Nếu nhiều nguồn mâu thuẫn, yêu cầu làm rõ trước khi chốt expected.

### Bước 2: Xác định điều kiện và phạm vi

Liệt kê tiền điều kiện, vai trò, trạng thái ban đầu, dữ liệu đầu vào, cấu hình và thời điểm thực hiện. Xác định những yếu tố nào ảnh hưởng kết quả và những yếu tố nào phải giữ nguyên.

### Bước 3: Chọn oracle phù hợp

Chọn phép tính độc lập, bảng tham chiếu, bộ dữ liệu vàng, triển khai tham chiếu, tính chất, bất biến hoặc mô hình trạng thái. Ghi vì sao oracle đó phù hợp và giới hạn của nó.

### Bước 4: Tính hoặc suy ra expected

Thực hiện phép tính hoặc lần theo quy tắc một cách tường minh. Với kết quả phức tạp, chia thành các thành phần có thể kiểm tra riêng như giá trị trả về, trạng thái, bản ghi và sự kiện.

### Bước 5: Kiểm tra độc lập

Với trường hợp rủi ro cao, nhờ người khác review phép tính hoặc đối chiếu với nguồn tham chiếu thứ hai. Có thể dùng một công cụ tính toán độc lập, nhưng cần kiểm tra công thức và dữ liệu đầu vào thay vì tin tuyệt đối vào công cụ.

### Bước 6: Xác định độ chính xác và tính xác định

Ghi đơn vị, độ chính xác, quy tắc làm tròn, múi giờ, độ lệch cho phép và điều kiện thời gian. Nếu kết quả không cố định do thời gian, ngẫu nhiên hoặc xử lý bất đồng bộ, quy định khoảng giá trị, bất biến hoặc điều kiện đồng bộ hợp lệ.

### Bước 7: Lưu expected cùng dấu vết

Lưu giá trị mong đợi, cách suy ra, oracle, phiên bản nguồn, người xác minh và ghi chú giả định. Khi yêu cầu thay đổi, có thể xác định test case nào cần tính lại.

## 5. Ví dụ: tính expected độc lập cho chính sách giảm giá

Giả sử đặc tả đã được xác nhận như sau:

- Khách hàng Gold được giảm 10% giá trị hàng hóa.
- Mức giảm không vượt quá 100.000 đồng.
- Phí vận chuyển không được dùng để tính giảm giá.
- Khách hàng không thuộc hạng Gold không nhận mức giảm thành viên này.
- Chưa có quy tắc làm tròn cho trường hợp tạo ra phần lẻ của một đồng; những trường hợp đó cần được làm rõ trước khi chốt expected.

### Suy ra kết quả bằng quy tắc

Với hạng Gold, gọi giá trị hàng hóa là G và phí vận chuyển là S:

~~~text
Mức giảm thô = G × 10%
Mức giảm áp dụng = giá trị nhỏ hơn giữa mức giảm thô và 100.000
Tổng thanh toán = G + S - Mức giảm áp dụng
~~~

Với hạng khác Gold:

~~~text
Mức giảm thành viên = 0
Tổng thanh toán = G + S
~~~

Đây là cách diễn giải trực tiếp từ quy tắc. Trong test, expected nên được lưu dưới dạng giá trị cụ thể và phép tính độc lập. Không gọi hàm tính tiền của sản phẩm để sinh ra các giá trị này.

### Bộ trường hợp có expected

| Test ID | Đầu vào | Cách suy ra | Expected result |
|---|---|---|---|
| TC-ER-01 | Gold; G = 650.000; S = 30.000 | 650.000 × 10% = 65.000; 650.000 + 30.000 - 65.000 | Giảm 65.000; tổng thanh toán 615.000 đồng |
| TC-ER-02 | Gold; G = 1.000.000; S = 30.000 | 10% = 100.000, đúng mức trần | Giảm 100.000; tổng thanh toán 930.000 đồng |
| TC-ER-03 | Gold; G = 1.200.000; S = 0 | 10% = 120.000, áp dụng giới hạn 100.000 | Giảm 100.000; tổng thanh toán 1.100.000 đồng |
| TC-ER-04 | Silver; G = 500.000; S = 30.000 | Không có giảm thành viên | Giảm 0; tổng thanh toán 530.000 đồng |
| TC-ER-05 | Gold; G = 650.000; S = 80.000 | Thay đổi riêng S không đổi cơ sở tính giảm | Giảm 65.000; tổng thanh toán 665.000 đồng |

TC-ER-05 còn là một kiểm tra quan hệ: so với TC-ER-01, chỉ phí vận chuyển thay đổi 50.000 đồng, nên mức giảm giữ nguyên và tổng thanh toán tăng đúng 50.000 đồng. Đây là một oracle metamorphic dựa trên quy tắc loại trừ phí vận chuyển.

### Ví dụ không được tự chốt expected

Nếu G = 999.999 đồng, mức giảm thô là 99.999,9 đồng. Đặc tả chưa nói làm tròn xuống, làm tròn gần nhất hay giữ phần thập phân. Không nên tự chọn một kết quả chỉ vì ngôn ngữ lập trình hoặc cơ sở dữ liệu đang dùng một quy tắc mặc định.

Ghi trường hợp này là cần làm rõ. Sau khi chủ sở hữu nghiệp vụ xác nhận quy tắc làm tròn, cập nhật expected và bổ sung trường hợp biên tương ứng. Nếu hệ thống lưu tiền theo đơn vị nhỏ hơn đồng, cần xác định đơn vị lưu trữ và cách hiển thị riêng.

## 6. Expected result phải mô tả cả tác động phụ

Một test chỉ kiểm tra giá trị trả về có thể bỏ sót lỗi dữ liệu hoặc trạng thái. Expected result cần phản ánh toàn bộ hành vi quan trọng trong phạm vi test.

Ví dụ, khi thanh toán bị từ chối:

- API hoặc giao diện trả về kết quả từ chối phù hợp.
- Đơn không chuyển sang trạng thái Đã thanh toán.
- Không tạo bản ghi thanh toán thành công.
- Hàng đã giữ được giải phóng nếu quy tắc yêu cầu.
- Không phát thông báo xác nhận thanh toán.
- Sự kiện lỗi được ghi nhận theo chính sách giám sát.

Với thao tác được phép, cũng cần kiểm tra tác động không mong muốn không xảy ra. Ví dụ, người không có quyền phê duyệt phải bị từ chối và dữ liệu phê duyệt không được thay đổi.

Expected nên cụ thể theo từng lớp:

| Lớp kết quả | Ví dụ |
|---|---|
| Đầu ra | Mã trạng thái, giá trị, nội dung hoặc cấu trúc phản hồi |
| Trạng thái nghiệp vụ | Đơn vẫn ở Chờ thanh toán hoặc chuyển sang Đã xác nhận |
| Dữ liệu lưu trữ | Số bản ghi, trường được cập nhật, khóa liên kết |
| Sự kiện và tích hợp | Số thông điệp phát ra, loại sự kiện và định danh giao dịch |
| Tài nguyên | Hàng được giữ/giải phóng, hạn mức được sử dụng/hoàn lại |
| Tác động bị cấm | Không thu tiền lần hai, không cấp quyền, không tạo bản ghi trùng |

Chỉ kiểm tra các tác động có liên quan tới mục tiêu và rủi ro của test case. Tránh thêm những kỳ vọng không có trong yêu cầu.

## 7. Xử lý kết quả không xác định hoặc không cố định

Một số kết quả phụ thuộc thời gian, dữ liệu ngẫu nhiên, lịch chạy hoặc hệ thống ngoài. Khi đó, expected không nhất thiết là một giá trị duy nhất, nhưng vẫn cần tiêu chí có thể đánh giá.

### Thời gian

Nếu yêu cầu quy định xử lý trong tối đa 2 giây, expected có thể là thời gian phản hồi không vượt quá 2 giây trong điều kiện môi trường và tải đã nêu. Cần ghi điểm bắt đầu/kết thúc đo, cách lấy mẫu và điều kiện tải.

### Số thực và sai số

Với phép tính khoa học hoặc đo lường, quy định dung sai tuyệt đối hoặc tương đối dựa trên yêu cầu. Không tự chọn epsilon tùy tiện sau khi nhìn thấy kết quả thực tế.

Ví dụ, có thể quy định sai số tuyệt đối không quá 0,001 đơn vị nếu đặc tả và độ chính xác thiết bị cho phép. Cần ghi đơn vị và phương pháp so sánh.

### Ngẫu nhiên

Nếu kết quả chứa yếu tố ngẫu nhiên, kiểm tra miền giá trị, phân phối, tính duy nhất hoặc tính chất được yêu cầu thay vì đòi một chuỗi cố định. Khi có seed được hỗ trợ, có thể cố định seed để tái lập test; cần phân biệt kiểm tra logic với kiểm tra chất lượng ngẫu nhiên thống kê.

### Xử lý bất đồng bộ

Với tác vụ nền hoặc thông điệp, expected có thể là trạng thái cuối trong một thời hạn, số lần phát sự kiện và tính duy nhất của kết quả. Đồng bộ bằng điều kiện chờ có giới hạn hoặc cơ chế quan sát trạng thái. Không dùng sleep cố định như bằng chứng rằng tác vụ đã hoàn tất.

### Dữ liệu hoặc dịch vụ bên ngoài

Ghi phiên bản dữ liệu, hợp đồng, thời điểm truy vấn và cách xử lý khi nguồn không sẵn sàng. Nếu nguồn có thể thay đổi, dùng snapshot đã xác minh cho test hồi quy và một bộ kiểm thử riêng để kiểm tra khả năng tương thích với dữ liệu mới.

## 8. Những dấu hiệu expected result thiếu tin cậy

| Dấu hiệu | Rủi ro | Cách xử lý |
|---|---|---|
| Expected gọi lại hàm đang kiểm thử | Lỗi chung ở cả expected và actual | Tính độc lập từ quy tắc hoặc dùng oracle khác |
| Expected được tạo từ output hiện tại của sản phẩm | Đóng băng lỗi thành dữ liệu chuẩn | Xác minh bằng nguồn độc lập trước khi lưu |
| Test chép nguyên thuật toán sản phẩm | Hai phía có thể cùng sai do cùng cách hiểu | Dùng biểu diễn khác, ví dụ bảng quy tắc hoặc tính tay |
| Expected chỉ ghi “thành công” | Không xác định được điều gì phải đúng | Ghi giá trị, trạng thái và tác động quan sát được |
| Dùng số làm tròn nhưng không nêu quy tắc | Kết quả có thể khác giữa nền tảng | Làm rõ độ chính xác, đơn vị và cách làm tròn |
| Dùng dữ liệu chuẩn không có nguồn hoặc phiên bản | Không thể xác minh khi quy tắc đổi | Lưu nguồn, ngày xác nhận và người phê duyệt |
| So sánh hai triển khai cùng dùng thư viện lõi | Lỗi thư viện có thể xuất hiện ở cả hai | Kiểm tra mức độc lập và bổ sung oracle khác |
| Tự chọn kết quả cho yêu cầu mơ hồ | Test áp đặt chính sách chưa được duyệt | Ghi câu hỏi và chờ xác nhận |

## 9. Lưu dấu vết của expected result

Expected result phải có thể được xem xét lại khi yêu cầu, dữ liệu hoặc thuật toán thay đổi. Với mỗi kết quả quan trọng, lưu:

- Test ID và mục tiêu kiểm tra.
- Mã yêu cầu hoặc quy tắc nguồn cùng phiên bản.
- Dữ liệu đầu vào và tiền điều kiện.
- Expected cụ thể và đơn vị.
- Oracle được dùng: phép tính độc lập, bảng chuẩn, mô hình, bất biến hoặc quan hệ metamorphic.
- Cách suy ra kết quả và các bước tính quan trọng.
- Quy tắc độ chính xác, làm tròn, dung sai hoặc thời gian.
- Người xác minh và ngày xác minh, nếu quy trình yêu cầu.
- Giả định hoặc giới hạn còn tồn tại.

Khi quy tắc thay đổi, xác định những expected bị ảnh hưởng và tính lại từ nguồn mới. Không sửa giá trị expected chỉ để làm cho test pass nếu chưa có thay đổi yêu cầu được phê duyệt.

## 10. Checklist trước khi chốt expected result

- [ ] Expected có nguồn từ yêu cầu, quy tắc hoặc mô hình đã được xác nhận.
- [ ] Expected không gọi lại hàm hoặc dùng lại thuật toán đang được kiểm thử.
- [ ] Dữ liệu chuẩn hoặc bộ tham chiếu có nguồn và phiên bản.
- [ ] Các bước tính hoặc suy luận có thể được người khác kiểm tra.
- [ ] Đơn vị, độ chính xác, làm tròn và dung sai đã rõ.
- [ ] Điều kiện thời gian, ngẫu nhiên và bất đồng bộ có tiêu chí đánh giá phù hợp.
- [ ] Trạng thái, dữ liệu lưu, sự kiện và tác động phụ quan trọng được mô tả.
- [ ] Các tác động bị cấm cũng được xác định khi liên quan.
- [ ] Rủi ro dùng chung thư viện, dữ liệu hoặc giả định đã được xem xét.
- [ ] Yêu cầu mơ hồ được làm rõ thay vì tự đặt kết quả.
- [ ] Test ID có thể truy ngược tới oracle và nguồn yêu cầu.
- [ ] Expected được xem xét lại khi nguồn hoặc quy tắc thay đổi.

## Kết luận

Expected result đáng tin cậy cần được suy ra từ một oracle có căn cứ và đủ độc lập với thuật toán đang kiểm tra. Phép tính thủ công, dữ liệu vàng, triển khai tham chiếu, kiểm thử sai khác, tính chất và bất biến cung cấp những cách tiếp cận khác nhau. Khi nguồn, cách suy ra, độ chính xác và giới hạn được ghi lại, test case có thể phát hiện lỗi thực sự thay vì chỉ xác nhận hai phần cùng lặp lại một kết quả sai.
