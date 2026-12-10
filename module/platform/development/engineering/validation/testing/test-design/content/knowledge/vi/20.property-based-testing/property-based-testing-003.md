# Thiết kế generator bao phủ cả dữ liệu thường gặp và dữ liệu biên

## Mục tiêu

Trong property-based testing, generator tạo ra nhiều đầu vào theo một mô hình hoặc miền dữ liệu đã xác định. Chất lượng của bộ test phụ thuộc lớn vào cách generator chọn giá trị: nếu chỉ sinh dữ liệu ngẫu nhiên quanh những trường hợp thông thường, các lỗi tại ngưỡng, dữ liệu rỗng, kích thước cực đại hoặc tổ hợp bất thường có thể không bao giờ xuất hiện. Ngược lại, nếu chỉ sinh giá trị cực đoan, test có thể bỏ qua những đường đi phổ biến mà người dùng thực sự sử dụng.

Thiết kế generator cần kết hợp hai mục tiêu: phản ánh dữ liệu thường gặp trong hoạt động thực tế và chủ động đưa vào các giá trị biên hoặc trường hợp ít gặp nhưng có rủi ro cao. Hai nhóm dữ liệu bổ sung cho nhau. Dữ liệu thường gặp giúp kiểm tra hành vi chính với những phân phối thực tế; dữ liệu biên giúp phát hiện lỗi so sánh, tràn số, xử lý rỗng, giới hạn và chuyển đổi.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, generator phải bám vào yêu cầu và quy tắc nghiệp vụ để tạo đầu vào có ý nghĩa, kiểm soát được tính hợp lệ, tái lập được khi lỗi xảy ra và tạo ra bằng chứng đủ rõ. Bài học này trình bày cách mô hình hóa miền dữ liệu, kết hợp phân phối phổ biến với giá trị biên, sinh dữ liệu có quan hệ, xử lý dữ liệu không hợp lệ, dùng shrinking, đo phân phối generator và xây dựng bộ test có thể truy vết.

## 1. Generator trong property-based testing

Property-based testing (PBT) kiểm tra một hoặc nhiều thuộc tính phải đúng với nhiều đầu vào được sinh tự động. Thay vì chỉ viết vài ví dụ cố định, người kiểm thử mô tả miền đầu vào, cách tạo dữ liệu và property cần giữ.

Generator là thành phần tạo dữ liệu. Một generator tốt cần trả lời được:

- Đầu vào thuộc miền nào?
- Giá trị nào phổ biến trong thực tế?
- Giá trị biên nào cần được kiểm tra có chủ đích?
- Tổ hợp trường nào hợp lệ theo quy tắc nghiệp vụ?
- Trường hợp không hợp lệ nào cần được tạo riêng?
- Khi phát hiện lỗi, có thể tái tạo chính xác đầu vào đó không?

Ví dụ, với một hàm tính phí giao hàng, generator có thể tạo giá trị giỏ hàng, khu vực, loại thành viên và mã ưu đãi. Property có thể yêu cầu phí không âm, đơn đạt ngưỡng miễn phí không bị tính phí cơ bản, và thay đổi một trường không liên quan không làm thay đổi kết quả.

### 1.1. Generator khác với việc lấy số ngẫu nhiên

Sinh ngẫu nhiên đơn giản có thể tạo ra nhiều số nhưng không nhất thiết tạo được dữ liệu có ý nghĩa. Ví dụ, tạo độc lập `startDate` và `endDate` có thể sinh ra ngày kết thúc trước ngày bắt đầu; tạo một object đơn hàng bằng cách chọn ngẫu nhiên từng trường có thể tạo trạng thái không thể tồn tại.

Generator cần hiểu cấu trúc và ràng buộc của dữ liệu. Nó có thể tạo từng trường theo phân phối phù hợp, sau đó kết hợp chúng bằng quy tắc để tạo một đối tượng hợp lệ. Với mục tiêu kiểm thử dữ liệu sai, generator cần chủ động tạo trường hợp vi phạm một quy tắc cụ thể.

### 1.2. Phân biệt generator hợp lệ và generator lỗi

Nên tách rõ hai mục tiêu:

- **Valid generator:** tạo đầu vào hợp lệ theo schema và điều kiện nghiệp vụ. Dùng để kiểm tra property của hành vi hợp lệ.
- **Invalid generator:** tạo đầu vào vi phạm một hoặc một số quy tắc đã chọn. Dùng để kiểm tra validation, phản hồi lỗi và bảo vệ trạng thái.

Không trộn hai mục tiêu mà không gắn nhãn. Nếu một test dùng valid generator nhưng vô tình tạo dữ liệu sai cấu trúc, lỗi có thể đến từ generator thay vì SUT. Nếu invalid generator vi phạm đồng thời nhiều quy tắc, khó xác định validator phải báo lỗi nào.

### 1.3. Generator là một phần của thiết kế test

Generator không phải công cụ phụ trợ có thể viết tùy ý sau khi đã có property. Nó quyết định test sẽ quan sát những phần nào của miền dữ liệu. Một property đúng nhưng generator nghèo nàn vẫn có thể tạo cảm giác an toàn giả.

Hãy review generator như review test case: kiểm tra miền, phân phối, ràng buộc, giá trị biên, tính tái lập và khả năng tạo ra trường hợp cần thiết.

## 2. Mô hình hóa miền dữ liệu trước khi viết generator

Đừng bắt đầu bằng cách chọn một thư viện hoặc hàm random. Trước hết, xác định hợp đồng của dữ liệu và hành vi cần kiểm tra.

### 2.1. Thu thập thông tin từ nguồn có thẩm quyền

Với mỗi trường hoặc đối tượng, xác định:

- Kiểu dữ liệu và biểu diễn.
- Giá trị tối thiểu, tối đa hoặc tập giá trị được phép.
- Trường bắt buộc, tùy chọn, mặc định và `null`.
- Đơn vị, độ chính xác, locale và timezone.
- Quan hệ với trường khác.
- Quy tắc nghiệp vụ và ngoại lệ.
- Kích thước, độ sâu hoặc số lượng tối đa.
- Các giá trị phổ biến nếu có dữ liệu vận hành đáng tin cậy.
- Các lỗi đã từng xảy ra hoặc khu vực vừa thay đổi.

Không tự suy ra giới hạn chỉ từ kiểu kỹ thuật. Một trường `integer` có thể được lưu trong kiểu 64-bit nhưng nghiệp vụ chỉ cho phép từ 1 đến 100. Ngược lại, không giới hạn generator theo ví dụ trong tài liệu nếu hợp đồng cho phép miền rộng hơn.

### 2.2. Phân lớp tương đương

Chia miền thành các lớp có hành vi kỳ vọng giống nhau. Ví dụ, số lượng sản phẩm có thể có:

- Số nguyên dương trong giới hạn.
- Bằng 0.
- Số âm.
- Số thập phân.
- Vượt giới hạn tối đa.
- Thiếu hoặc không đúng kiểu.

Mỗi lớp cần có điều kiện xác định. Generator có thể chọn nhiều giá trị trong một lớp, nhưng phải biết lớp nào đã được sinh và lớp nào chưa xuất hiện.

### 2.3. Giá trị biên và lân cận biên

Với miền hợp lệ từ `min` đến `max`, các giá trị đáng chú ý thường gồm:

- `min` và `max`.
- Giá trị ngay bên trong biên, như `min + step` và `max - step`.
- Giá trị ngay bên ngoài biên, như `min - step` và `max + step`.
- Giá trị đại diện ở giữa miền.

`step` phụ thuộc kiểu và đơn vị. Với số nguyên có thể là 1; với decimal có thể là đơn vị nhỏ nhất được phép; với thời gian có thể là 1 giây hoặc 1 millisecond theo độ chính xác của hợp đồng.

### 2.4. Dữ liệu phổ biến phải dựa trên ngữ cảnh

“Thường gặp” không phải lúc nào cũng có nghĩa là phân phối đều. Trong một hệ thống thương mại, số lượng một sản phẩm thường là 1 hoặc vài đơn vị; đơn hàng có thể tập trung ở một số mức tiền; tên có thể có độ dài ngắn hơn nhiều so với giới hạn.

Nếu có dữ liệu vận hành, dùng dữ liệu đã tổng hợp và được phép sử dụng để hiểu phân phối. Nếu không có, bắt đầu từ quy tắc nghiệp vụ và các ví dụ đại diện, sau đó ghi rõ phân phối là giả định kiểm thử. Không coi phân phối nhân tạo là thống kê thật của người dùng.

## 3. Kết hợp dữ liệu thường gặp và dữ liệu biên

Một generator hữu ích cần dành chỗ cho cả hai nhóm. Nếu chỉ lấy mẫu ngẫu nhiên đều trên một miền rất rộng, giá trị biên có xác suất rất nhỏ. Nếu chỉ lấy biên, test suite không phản ánh những tổ hợp người dùng thường tạo.

### 3.1. Nhóm dữ liệu thường gặp

Dữ liệu thường gặp nên đại diện cho hành vi sử dụng thực tế hoặc use case chính. Ví dụ:

- Số lượng sản phẩm thường là 1 đến vài đơn vị.
- Chuỗi tên có độ dài vừa phải, dùng ký tự và dấu phổ biến trong ngôn ngữ hỗ trợ.
- Đơn hàng có số dòng và giá trị ở mức thông thường.
- Ngày giao nằm trong một khoảng thời gian hợp lý.
- Object có các trường tùy chọn thường được cung cấp hoặc bỏ trống theo cách sản phẩm sử dụng.

Nhóm này kiểm tra đường đi chính, cách xử lý dữ liệu phổ biến và sự tương tác giữa các trường trong điều kiện thực tế.

### 3.2. Nhóm dữ liệu biên

Dữ liệu biên được đưa vào có chủ đích:

- Giá trị tối thiểu và tối đa.
- Ngay dưới và ngay trên ngưỡng.
- Chuỗi rỗng, một ký tự và chuỗi đạt giới hạn độ dài.
- Danh sách rỗng, một phần tử và số phần tử tối đa.
- Timestamp ngay trước, đúng tại và ngay sau thời hạn.
- Giá trị có độ chính xác tối đa được phép.
- Cấu trúc lồng sâu nhất được hỗ trợ.
- Giá trị đặc biệt như 0, số âm, Unicode kết hợp hoặc phần tử trùng.

Một số giá trị biên là hợp lệ, một số nằm ngoài miền. Hãy phân loại rõ để property mong đợi đúng loại phản hồi.

### 3.3. Vì sao random thuần túy dễ bỏ lỡ biên?

Giả sử một trường số nguyên có miền từ 0 đến 1.000.000. Nếu chọn đều, xác suất sinh đúng giá trị 0 trong một lần rất nhỏ. Một triệu lần chạy vẫn không bảo đảm sinh được đúng 0, 1.000.000 hoặc các giá trị ngay sát biên.

Vì vậy, giá trị biên cần được đưa vào chiến lược lấy mẫu một cách có chủ đích. Tăng số lần chạy không thay thế thiết kế phân phối.

### 3.4. Phân phối hỗn hợp

Có thể chia lượt sinh thành các nhóm:

- Mẫu thường gặp theo phân phối đã chọn.
- Mẫu biên được chọn từ danh sách hoặc chiến lược sinh quanh ngưỡng.
- Mẫu hiếm nhưng hợp lệ như Unicode, danh sách lớn hoặc timestamp đặc biệt.
- Mẫu không hợp lệ được sinh bởi invalid generator riêng.

Ví dụ minh họa một chiến lược có 70% mẫu thường gặp, 20% mẫu biên và 10% mẫu hiếm nhưng hợp lệ. Đây chỉ là tỷ lệ khởi đầu để giải thích cách trộn; dự án cần điều chỉnh theo rủi ro, dữ liệu thực tế, chi phí chạy và mục tiêu coverage.

Không dùng một tỷ lệ cố định cho mọi miền. Với parser, dữ liệu biên và malformed input có thể cần tỷ trọng lớn hơn; với luồng nghiệp vụ phổ biến, dữ liệu thực tế có thể chiếm phần lớn lượt chạy.

### 3.5. Bảo đảm biên được chạy, không chỉ tăng xác suất

Một phân phối ngẫu nhiên có trọng số vẫn không bảo đảm một giá trị cụ thể xuất hiện trong mọi lần chạy. Với biên quan trọng, nên có một tập test xác định hoặc một vòng sinh có quota bắt buộc.

Ví dụ:

1. Mỗi lần chạy suite đều chạy các giá trị `min`, `max`, `min - step` và `max + step`.
2. Các lượt còn lại sinh mẫu thường gặp và mẫu biến thiên.
3. Thêm các giá trị quanh biên như `min + 1`, `max - 1` theo rủi ro.

Cách này kết hợp độ ổn định của ví dụ cố định với khả năng khám phá của property-based testing.

## 4. Thiết kế chiến lược lấy mẫu

Generator có thể dùng nhiều chiến lược lấy mẫu. Chọn chiến lược theo cấu trúc miền và điều gì cần được bao phủ.

### 4.1. Uniform sampling

Uniform sampling chọn đều trong một miền. Nó hữu ích khi mọi giá trị có ý nghĩa tương đương hoặc khi muốn khám phá rộng mà không có phân phối ưu tiên.

Nhược điểm là miền lớn làm giá trị biên khó xuất hiện. Với enum nhỏ, uniform có thể phù hợp; với số liên tục hoặc khoảng rất rộng, cần kết hợp boundary sampling.

### 4.2. Weighted sampling

Weighted sampling gán trọng số cho từng lớp hoặc nhóm giá trị. Ví dụ, có thể ưu tiên số lượng 1 đến 5, nhưng vẫn dành tỷ trọng cho số lượng lớn và các biên.

Trọng số nên gắn với lý do: tần suất sử dụng, rủi ro, lịch sử lỗi hoặc mục tiêu khám phá. Ghi lại trọng số để người review hiểu vì sao generator tạo nhiều giá trị ở nhóm này hơn nhóm khác.

### 4.3. Stratified sampling

Stratified sampling chia miền thành các lớp rồi lấy mẫu từ từng lớp. Cách này giúp bảo đảm mọi lớp quan trọng có đại diện trong một đợt chạy.

Ví dụ với số lượng sản phẩm:

| Lớp | Mẫu có thể chọn | Mục tiêu |
|---|---|---|
| Rất nhỏ | 1, 2, 3 | Đường đi thường gặp |
| Trung bình | Một số giá trị giữa miền | Hành vi thông thường |
| Gần tối đa | `max - 2`, `max - 1`, `max` | Giới hạn trên |
| Ngoài miền | 0, -1, `max + 1` | Validation và từ chối |

Các lớp cần phản ánh hợp đồng thực tế. Bảng chỉ là ví dụ cho một miền có giới hạn trên.

### 4.4. Boundary-focused sampling

Boundary-focused sampling chọn từ các biên và vùng lân cận. Có thể sinh `b - delta`, `b`, `b + delta` cho mỗi ngưỡng `b`.

Với nhiều ngưỡng, tạo tập các điểm quan trọng từ từng ngưỡng, rồi kết hợp có kiểm soát. Tránh lấy tích Descartes của mọi điểm biên nếu số trường lớn; ưu tiên tổ hợp có liên quan đến rule và rủi ro.

### 4.5. Example-based seeding

Seed generator bằng các ví dụ đã biết, dữ liệu hồi quy đã khử nhạy cảm hoặc fixture chuẩn. Sau đó, generator có thể mở rộng bằng cách biến đổi một phần dữ liệu.

Seed giúp giữ những trường hợp từng phát hiện lỗi và tạo đầu vào gần với use case thực tế. Mỗi seed nên có ID, nguồn, lý do tồn tại và expected property.

### 4.6. Adaptive sampling

Trong một số công cụ, generator có thể ưu tiên các vùng dữ liệu ít được sinh hoặc vùng thường gây lỗi. Cách thích nghi hữu ích khi miền lớn, nhưng cần theo dõi để phân phối không bị lệch mà bỏ qua nhóm phổ biến.

Không để bộ sinh chỉ tập trung quanh một lỗi vừa tìm thấy. Giữ các quota hoặc tầng phân phối tối thiểu cho những lớp quan trọng khác.

## 5. Sinh dữ liệu số và giá trị biên

Số là miền dễ minh họa nhưng cũng dễ sinh sai nếu bỏ qua kiểu, đơn vị và độ chính xác.

### 5.1. Số nguyên có giới hạn

Giả sử số lượng hợp lệ là số nguyên từ 1 đến 100. Generator hợp lệ nên tạo:

- Giá trị thường gặp như 1, 2, 3 hoặc các số nhỏ theo phân phối nghiệp vụ.
- Giá trị giữa miền.
- Các biên 1 và 100.
- Giá trị gần biên như 2 và 99.

Invalid generator có thể tạo 0, -1, 101, số thập phân hoặc giá trị không đúng kiểu. Không đưa các giá trị này vào valid generator.

Ví dụ pseudocode:

```text
valid_quantity():
    choose one of:
        common: integer from 1 to 5
        middle: integer from 6 to 95
        near_boundary: one of [1, 2, 99, 100]

invalid_quantity():
    choose one of [0, -1, 101, 1.5, null, "two"]
```

### 5.2. Decimal và tiền tệ

Với tiền, dùng biểu diễn decimal hoặc đơn vị nhỏ nhất nguyên theo hợp đồng. Không dùng float nhị phân làm nguồn expected value nếu quy tắc yêu cầu độ chính xác tiền tệ.

Generator nên xét:

- 0 và số tiền tối thiểu.
- Số tiền thường gặp.
- Ngưỡng áp dụng phí hoặc ưu đãi.
- Giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- Số chữ số thập phân tối đa.
- Giá trị vượt giới hạn.
- Giá trị âm nếu cần kiểm tra từ chối hoặc hoàn tiền.
- Trường hợp làm tròn và phân bổ cho nhiều dòng.

Nếu đơn vị nhỏ nhất là đồng và hệ thống không cho phần lẻ, generator không nên vô tình tạo `100.25` như dữ liệu hợp lệ. Nếu sản phẩm hỗ trợ nhiều loại tiền có số chữ số thập phân khác nhau, generator cần gắn currency với precision tương ứng.

### 5.3. Số rất lớn và tràn

Giới hạn nghiệp vụ có thể thấp hơn giới hạn kiểu dữ liệu. Tạo riêng các giá trị gần giới hạn nghiệp vụ và giới hạn kỹ thuật nếu chúng có liên quan. Kiểm tra phép cộng, nhân hoặc tích lũy có thể tràn ở đâu.

Đừng tạo số cực lớn tùy tiện rồi kết luận mọi kết quả sai là lỗi. Expected result cần nêu rõ hệ thống phải từ chối, dùng kiểu rộng hơn hay xử lý theo quy tắc cụ thể.

### 5.4. Phân phối số thực tế

Nếu dữ liệu thực tế tập trung ở một vùng, dùng weighted hoặc stratified sampling để tạo nhiều mẫu ở vùng đó. Vẫn cần đưa vào biên và giá trị hiếm. Có thể dùng histogram từ dữ liệu đã tổng hợp để chọn bucket, nhưng không sao chép dữ liệu nhạy cảm hoặc giả định mẫu lịch sử đại diện cho mọi tương lai.

## 6. Sinh chuỗi, Unicode và giới hạn độ dài

Chuỗi có nhiều chiều hơn độ dài: encoding, tập ký tự, whitespace, chuẩn hóa Unicode, format và nội dung có ý nghĩa.

### 6.1. Độ dài theo hợp đồng

Trước khi sinh chuỗi, xác định giới hạn được tính theo:

- Byte sau encoding.
- Unicode code point.
- UTF-16 code unit.
- Grapheme cluster hoặc ký tự người dùng nhìn thấy.

Các cách tính này có thể cho kết quả khác nhau. Ví dụ một ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một ký tự cơ sở cộng dấu kết hợp. Generator cần dùng đúng đơn vị mà hệ thống kiểm tra.

### 6.2. Nhóm chuỗi cần sinh

- Chuỗi rỗng nếu được phép.
- Một ký tự.
- Chuỗi thường gặp với chữ cái, chữ số và dấu cách.
- Chuỗi ở gần giới hạn độ dài.
- Chuỗi đúng bằng giới hạn.
- Chuỗi vượt giới hạn.
- Khoảng trắng đầu/cuối và chuỗi chỉ có whitespace.
- Unicode có dấu, emoji hoặc ký tự ngoài ASCII nếu được hỗ trợ.
- Dấu nháy, dấu gạch chéo ngược, dấu phân cách và ký tự cần escape.
- Chuỗi trùng, khác hoa/thường hoặc khác dạng chuẩn hóa.

### 6.3. Sinh chuỗi có cấu trúc

Nếu trường yêu cầu email, mã đơn, số điện thoại hoặc mã bưu chính, không dùng chuỗi bất kỳ cho valid generator. Tạo theo grammar hoặc schema của trường, sau đó tạo invalid generator bằng cách thay đổi một đặc điểm cụ thể.

Ví dụ email hợp lệ có thể được sinh từ local part, dấu `@` và domain theo tập quy tắc được hỗ trợ. Invalid generator có thể bỏ `@`, tạo domain rỗng hoặc thêm dấu cách ở vị trí bị cấm. Không giả định một regex đơn giản đại diện cho mọi chuẩn email nếu sản phẩm hỗ trợ phạm vi rộng hơn.

### 6.4. Tách invalid generator theo loại lỗi

Để kiểm tra thông báo và quy tắc validation, tạo các generator riêng cho:

- Sai format.
- Quá ngắn hoặc quá dài.
- Ký tự không hỗ trợ.
- Escape không hợp lệ.
- Encoding không giải mã được.
- Nội dung có thể hợp lệ về cú pháp nhưng vi phạm quy tắc nghiệp vụ.

Mỗi generator nên ưu tiên vi phạm một quy tắc chính để test có thể xác định lỗi mong đợi.

## 7. Sinh ngày giờ và dữ liệu phụ thuộc thời gian

Ngày giờ cần gắn với một mốc tham chiếu. Nếu generator chọn ngày dựa trên thời gian hiện tại thật, cùng một seed có thể tạo kết quả khác vào ngày khác.

### 7.1. Dùng clock tham chiếu

Xác định `referenceNow` hoặc clock giả cho test. Từ đó sinh thời điểm:

- Trước hạn một đơn vị thời gian.
- Đúng tại hạn.
- Sau hạn một đơn vị thời gian.
- Cách xa hạn trong vùng thường gặp.
- Cuối ngày hoặc đầu ngày theo timezone.

Ví dụ, nếu mã ưu đãi hết hạn tại `2026-12-31T23:59:59Z`, hãy tạo thời điểm trước, đúng và sau mốc theo độ chính xác được hỗ trợ. Hợp đồng cần làm rõ thời điểm hết hạn có inclusive hay exclusive.

### 7.2. Năm nhuận và ngày cuối tháng

Sinh các trường hợp như ngày 29 tháng 2 trong năm nhuận, ngày cuối tháng, chuyển tháng và chuyển năm. Với lịch địa phương hoặc timezone có quy tắc giờ mùa hè, cần xem xét thời điểm bị bỏ qua hoặc lặp lại.

Không tạo ngày không tồn tại trong valid generator. Có thể dùng invalid generator để kiểm tra parser hoặc validator từ chối ngày sai.

### 7.3. Offset và timezone

Nếu hợp đồng chấp nhận offset, sinh UTC, offset dương, offset âm và timestamp không có timezone trong generator riêng nếu được phép. So sánh theo instant khi ngữ nghĩa yêu cầu cùng thời điểm; so sánh chuỗi khi format biểu diễn cũng thuộc hợp đồng.

### 7.4. Tránh phụ thuộc vào đồng hồ máy chạy

Test nên kiểm soát clock hoặc truyền thời điểm tham chiếu vào logic. Tránh để generator tự gọi đồng hồ hệ thống ở nhiều vị trí, vì đầu vào có thể vượt qua ngưỡng trong khi test đang chạy.

## 8. Sinh collection và cấu trúc lồng nhau

Danh sách, tập hợp và object lồng nhau có thể gây lỗi ở số lượng, thứ tự, trùng lặp và độ sâu.

### 8.1. Kích thước collection

Chọn các lớp:

- Rỗng.
- Một phần tử.
- Một vài phần tử thường gặp.
- Kích thước trung bình.
- Gần giới hạn.
- Đúng giới hạn.
- Vượt giới hạn cho invalid generator.

Với list có thứ tự, kiểm tra thứ tự được giữ. Với set hoặc collection không có thứ tự, assertion nên so sánh theo quy tắc thành viên thay vì vị trí.

### 8.2. Phần tử trùng và phần tử đặc biệt

Generator có thể tạo phần tử trùng, `null`, phần tử rỗng hoặc phần tử có giá trị biên nếu schema cho phép. Nếu phần tử phải duy nhất, valid generator cần đảm bảo uniqueness; invalid generator tạo một phần tử trùng có chủ đích.

### 8.3. Độ sâu lồng nhau

Với JSON, cây hoặc object đệ quy, đặt giới hạn độ sâu để generator không tạo dữ liệu vô hạn hoặc làm test tốn tài nguyên. Phân phối có thể ưu tiên cấu trúc nông thường gặp và dành một phần cho độ sâu gần giới hạn.

### 8.4. Shrinking collection

Khi tìm thấy lỗi với một danh sách lớn, shrinking nên thử bỏ phần tử, giảm độ sâu và đơn giản hóa giá trị để tạo ví dụ nhỏ nhất vẫn tái hiện lỗi. Nếu thứ tự hoặc quan hệ phần tử quan trọng, shrinker phải giữ được điều kiện cần thiết.

## 9. Sinh dữ liệu có quan hệ giữa các trường

Đây là điểm quan trọng nhất khi tạo object nghiệp vụ. Sinh từng trường độc lập thường tạo ra dữ liệu vô nghĩa hoặc vi phạm điều kiện ngoài mục tiêu.

### 9.1. Dùng generator có điều kiện

Ví dụ một khoảng thời gian có `startDate` và `endDate`, với điều kiện `startDate <= endDate`. Valid generator có thể:

1. Sinh `startDate` trong miền cho phép.
2. Sinh `duration` không âm trong miền phù hợp.
3. Tính `endDate = startDate + duration`.

Cách này tạo dữ liệu hợp lệ theo cấu trúc thay vì sinh hai ngày rồi loại bỏ phần lớn kết quả.

### 9.2. Tạo dữ liệu từ mô hình miền

Với đơn hàng:

- Mỗi dòng có SKU hợp lệ và số lượng dương.
- Tổng tiền được tính từ dòng hàng theo công thức.
- Mã giảm giá được chọn theo điều kiện áp dụng.
- Địa chỉ giao hàng thuộc khu vực được hỗ trợ.
- Trạng thái thanh toán phù hợp với trạng thái đơn.

Tạo object từ các quan hệ này giúp valid generator tạo ra đơn có ý nghĩa. Nếu muốn kiểm tra bất biến tổng tiền, có thể sinh các thành phần độc lập rồi tính expected total bằng công thức tham chiếu riêng.

### 9.3. Không dùng filter quá rộng

Một cách đơn giản là sinh ngẫu nhiên tất cả trường rồi dùng `assume` hoặc filter để bỏ dữ liệu không hợp lệ. Cách này có thể gây lãng phí vì phần lớn mẫu bị loại, làm generator chậm hoặc không tạo đủ dữ liệu.

Ưu tiên sinh trực tiếp từ miền hợp lệ và ràng buộc. Dùng filter cho điều kiện hiếm, khó biểu diễn trực tiếp hoặc khi tỷ lệ loại bỏ nhỏ và được theo dõi.

### 9.4. Tách generator hợp lệ và near-valid

Near-valid data gần như hợp lệ nhưng cố tình vi phạm một điều kiện. Ví dụ, đơn có tất cả trường hợp lệ nhưng tổng tiền không khớp tổng dòng hàng. Đây là đầu vào hữu ích để kiểm tra validation và tính toàn vẹn.

Thiết kế generator near-valid bằng cách:

1. Sinh một object hợp lệ.
2. Chọn một invariant cần vi phạm.
3. Thay đổi đúng trường hoặc quan hệ liên quan.
4. Giữ các điều kiện khác hợp lệ.

Nhờ vậy, nếu SUT chấp nhận dữ liệu sai, test có thể chỉ ra invariant nào bị vi phạm.

## 10. Sinh tổ hợp nhiều trường có kiểm soát

Khi một object có nhiều trường, tích số tổ hợp có thể lớn. Không nhất thiết sinh toàn bộ tổ hợp Cartesian.

### 10.1. Xác định tương tác có ý nghĩa

Liệt kê những quan hệ có thể làm thay đổi hành vi. Ví dụ, phí giao hàng phụ thuộc vào `cartTotal` và `region`; quyền hủy phụ thuộc `role` và `orderStatus`; hoàn tiền phụ thuộc `paymentStatus` và `refundAmount`.

Chỉ những trường có tương tác cần thiết mới nên kết hợp sâu trong cùng một property. Các trường độc lập có thể được sinh theo phân phối riêng.

### 10.2. Pairwise và tổ hợp bậc cao

Pairwise sampling có thể giúp bao phủ mọi cặp giá trị giữa các tham số mà không sinh toàn bộ tích. Nhưng nếu rule phụ thuộc đồng thời ba hoặc nhiều condition, hãy thêm tổ hợp mục tiêu cho rule đó.

Ví dụ, mã ưu đãi chỉ áp dụng khi khách hàng là thành viên, giỏ đạt ngưỡng và mã còn hạn. Đây là tương tác ba điều kiện; pairwise đơn thuần không bảo đảm test tổ hợp cả ba cùng đúng.

### 10.3. Phân phối theo scenario

Thay vì sinh mọi trường độc lập, có thể chọn một scenario trước:

- Đơn hàng thường.
- Đơn gần ngưỡng miễn phí.
- Đơn có nhiều dòng.
- Đơn có giảm giá.
- Đơn có trường tùy chọn thiếu.
- Đơn near-valid có một invariant bị vi phạm.

Sau đó, generator tạo các trường phù hợp với scenario. Cách này giúp kiểm soát ý nghĩa của tổ hợp và dễ liên kết với rủi ro.

## 11. Tạo invalid data có chủ đích

Invalid data cần được tạo theo loại lỗi và expected behavior. Mục tiêu không phải tạo dữ liệu rác ngẫu nhiên càng nhiều càng tốt.

### 11.1. Một lỗi chính mỗi mẫu

Với validation, tạo dữ liệu vi phạm một quy tắc chính trong khi phần còn lại hợp lệ. Ví dụ:

- Quantity bằng 0 nhưng SKU và giá hợp lệ.
- Email sai format nhưng các trường khác hợp lệ.
- Tổng tiền không khớp dòng hàng nhưng schema đúng.
- Người dùng không có quyền nhưng token và request format hợp lệ.

Điều này giúp xác định validator đã phát hiện đúng lỗi và phản hồi có thể kiểm tra.

### 11.2. Invalid generator theo lớp

Nên có generator riêng cho:

- Sai kiểu.
- Thiếu trường bắt buộc.
- Giá trị ngoài miền.
- Sai format hoặc encoding.
- Quan hệ liên trường không hợp lệ.
- Trạng thái không cho phép hành động.
- Dữ liệu tham chiếu không tồn tại.
- Quyền không hợp lệ.

### 11.3. Fuzzing không cấu trúc và dữ liệu có cấu trúc

Fuzzing byte hoặc ký tự ngẫu nhiên có thể hữu ích để kiểm tra parser không crash, nhưng không thay thế generator theo schema cho dữ liệu nghiệp vụ. Kết hợp cả hai khi phạm vi yêu cầu: generator cấu trúc cho dữ liệu hợp lệ/near-valid và fuzzing cho độ bền của parser.

### 11.4. Expected result cho invalid data

Không chỉ kiểm tra “bị từ chối”. Nếu hợp đồng quy định mã lỗi, trường lỗi, vị trí hoặc trạng thái không đổi, hãy assertion các thuộc tính đó. Với một request bị từ chối, xác minh không tạo side effect ngoài quy định.

## 12. Shrinking và giữ nguyên tính hợp lệ

Khi property thất bại, framework thường cố đơn giản hóa đầu vào để tìm ví dụ nhỏ nhất tái hiện lỗi. Quá trình này gọi là shrinking.

### 12.1. Vì sao shrinking quan trọng?

Một lỗi có thể được phát hiện với object gồm 40 trường, 100 dòng hàng và chuỗi dài. Ví dụ lớn khó đọc và khó tái lập. Shrinking có thể giảm thành một dòng hàng và một giá trị cụ thể, giúp tìm nguyên nhân.

### 12.2. Shrink phải giữ ràng buộc cần thiết

Với valid generator, shrinker cần giữ dữ liệu hợp lệ. Nếu giảm `startDate` và `endDate` độc lập, có thể tạo `endDate < startDate`, khiến lỗi ban đầu biến mất hoặc test chuyển sang kiểm tra validation.

Với invalid generator, shrinker cần giữ lại vi phạm mục tiêu. Ví dụ, khi kiểm tra tổng tiền không khớp dòng hàng, shrinker có thể giảm số dòng nhưng vẫn phải duy trì chênh lệch.

### 12.3. Ưu tiên shrink có ý nghĩa nghiệp vụ

Thứ tự shrink có thể gồm:

- Giảm số lượng phần tử.
- Giảm độ sâu cấu trúc.
- Rút ngắn chuỗi.
- Đưa số về 0, 1 hoặc biên gần nhất.
- Đơn giản hóa enum hoặc trạng thái.
- Giảm số điều kiện đang hoạt động.

Không phải giá trị nhỏ nhất luôn là ví dụ tốt nhất. Với lỗi ở ngưỡng 200.000, ví dụ nhỏ nhất có thể là đúng ngưỡng; shrinker nên giữ quan hệ với ngưỡng thay vì luôn kéo số về 0.

### 12.4. Lưu ví dụ lỗi sau khi shrink

Khi tìm thấy lỗi, lưu:

- Input đã shrink.
- Seed hoặc thông tin tái lập của lần sinh.
- Property và phiên bản generator.
- Phiên bản SUT.
- Kết quả actual và expected.
- Mã lỗi hoặc log cần thiết đã loại dữ liệu nhạy cảm.

Thêm ví dụ này vào regression corpus để lỗi không quay lại khi generator hoặc code thay đổi.

## 13. Tính tái lập và kiểm soát độ phức tạp

Generator cần khám phá được nhiều dữ liệu nhưng test thất bại phải tái lập được.

### 13.1. Seed và replay

Ghi seed hoặc dữ liệu đầu vào đầy đủ khi test fail. Chỉ seed có thể không đủ nếu thuật toán generator, phiên bản thư viện hoặc thứ tự sinh thay đổi; lưu cả ví dụ đã thu nhỏ giúp replay ổn định hơn.

### 13.2. Kiểm soát kích thước

Đặt giới hạn cho:

- Số lần sinh.
- Độ dài chuỗi.
- Số phần tử collection.
- Độ sâu object đệ quy.
- Kích thước byte.
- Số lượng request hoặc bước trong sequence.

Giới hạn cần dựa trên hợp đồng, mục tiêu hiệu năng và môi trường. Không để generator tạo cấu trúc quá lớn ngoài mục tiêu rồi khiến suite chậm hoặc thiếu ổn định.

### 13.3. Tách profile chạy

Có thể duy trì nhiều profile:

- **Fast profile:** số lần sinh nhỏ, tập trung dữ liệu thường gặp và biên quan trọng; chạy thường xuyên.
- **Standard profile:** nhiều lớp và tổ hợp hơn; chạy trong pipeline chính.
- **Extended profile:** số lần sinh lớn, dữ liệu phức tạp và fuzzing có kiểm soát; chạy theo lịch hoặc trước mốc phát hành.

Tên và tần suất là lựa chọn của dự án. Quan trọng là mỗi profile có mục tiêu và phạm vi rõ, không dùng profile nhỏ để tuyên bố đã khám phá toàn bộ miền.

### 13.4. Tránh test flaky

Nguyên nhân phổ biến gồm đồng hồ thật, dữ liệu dùng chung, thứ tự phụ thuộc, random không lưu seed, dependency không ổn định và generator tạo object không hợp lệ ngoài ý muốn.

Kiểm soát clock, fixture, seed và môi trường; cô lập dữ liệu; chờ điều kiện thay vì sleep cố định; ghi rõ input khi fail.

## 14. Đo chất lượng phân phối của generator

Không thể đánh giá generator chỉ bằng số lần sinh. Cần biết nó đã tạo ra những lớp nào và tần suất ra sao.

### 14.1. Phân loại và đếm mẫu

Gắn nhãn cho mỗi mẫu theo lớp hoặc đặc điểm:

- Common / typical.
- Boundary minimum / maximum.
- Near boundary.
- Empty / singleton / maximum size.
- Unicode / special format.
- Invalid type / invalid range / invalid relation.
- Scenario hoặc risk ID.

Sau khi chạy, kiểm tra histogram hoặc thống kê để xác minh phân phối thực tế gần với chiến lược đã thiết kế.

### 14.2. Coverage của generator

Có thể theo dõi:

- Tỷ lệ mẫu thuộc từng lớp tương đương.
- Số lần mỗi biên quan trọng xuất hiện.
- Số tổ hợp rule được sinh.
- Số mẫu bị loại bởi constraint.
- Tỷ lệ valid và invalid.
- Kích thước, độ sâu và độ dài phân phối.
- Tỷ lệ test bị skip hoặc không thực thi được.

Đây là số liệu về chất lượng lấy mẫu, không thay thế code coverage hoặc requirement coverage.

### 14.3. Dùng quota cho lớp quan trọng

Nếu một lớp phải xuất hiện trong mỗi run, dùng quota hoặc test xác định thay vì trông chờ xác suất. Ví dụ, mỗi suite phải có ít nhất một mẫu ở `min`, `max` và đúng ngưỡng nghiệp vụ.

Với lớp phổ biến, có thể đặt tỷ trọng tối thiểu. Với lớp hiếm nhưng hậu quả cao, dùng test riêng hoặc quota đảm bảo.

### 14.4. Theo dõi tỷ lệ loại bỏ

Nếu generator sinh 10.000 mẫu nhưng 9.900 mẫu bị filter, chiến lược có thể không hiệu quả. Xem lại cách tạo dữ liệu và chuyển sang sinh trực tiếp từ miền hợp lệ hoặc phân rã thành các generator có điều kiện.

Tỷ lệ loại bỏ cao cũng có thể chỉ ra constraint mâu thuẫn hoặc miền khả thi nhỏ hơn dự kiến. Điều tra trước khi tăng số lần sinh.

## 15. Ví dụ thiết kế generator cho đơn hàng

Giả sử hợp đồng minh họa quy định:

- Đơn có từ 1 đến 20 dòng hàng.
- Mỗi dòng có SKU dạng chuỗi định danh, số lượng từ 1 đến 100 và đơn giá không âm.
- Tổng tiền bằng tổng `quantity × unitPrice` của các dòng, theo quy tắc decimal đã xác định.
- Địa chỉ thuộc khu vực được hỗ trợ.
- Phí giao hàng được miễn khi subtotal từ 500.000 đồng trở lên.
- Mã ưu đãi có thể được áp dụng nếu còn hạn và đáp ứng điều kiện riêng.

Đây là quy tắc ví dụ để minh họa. Dự án thực tế phải dùng schema và business rule đã phê duyệt.

### 15.1. Xác định scenario và lớp dữ liệu

| Thành phần | Dữ liệu thường gặp | Dữ liệu biên cần có |
|---|---|---|
| Số dòng hàng | 1–5 dòng | 1 và 20; 0 và 21 cho invalid |
| Quantity | 1–3 | 1, 100; 0, 101 cho invalid |
| Unit price | Mức giá phổ biến | 0, giá tối thiểu, giá tối đa, precision limit |
| SKU | Chuỗi mã phổ biến | Độ dài min/max, số 0 đầu, ký tự không hợp lệ |
| Subtotal | Dưới ngưỡng và mức thông thường | 499.999, 500.000, 500.001 |
| Địa chỉ | Khu vực hỗ trợ phổ biến | Ranh giới vùng, khu vực không hỗ trợ |
| Coupon | Mã hợp lệ và không có mã | Hết hạn ngay tại thời điểm kiểm tra, sai điều kiện |

### 15.2. Tạo valid order theo cấu trúc

Pseudocode:

```text
valid_order():
    line_count = weighted_choice(
        common: integer(1, 5),
        boundary: one_of(1, 20),
        other_valid: integer(6, 19)
    )

    lines = repeat line_count times:
        sku = valid_sku()
        quantity = weighted_choice(
            common: integer(1, 3),
            boundary: one_of(1, 100),
            other_valid: integer(4, 99)
        )
        unit_price = valid_decimal_price()
        create line(sku, quantity, unit_price)

    address = supported_address()
    subtotal = sum_exact_decimal(lines)
    coupon = coupon_compatible_with(subtotal)

    return order(lines, address, subtotal, coupon)
```

Điểm quan trọng là generator tạo coupon tương thích với điều kiện của đơn nếu mục tiêu là valid order. Nếu mục tiêu là kiểm tra từ chối coupon, dùng generator riêng tạo một đơn hợp lệ rồi gắn coupon hết hạn hoặc không đủ điều kiện.

### 15.3. Tạo boundary order quanh ngưỡng

Nếu đơn vị nhỏ nhất là đồng, tạo các mẫu có subtotal chính xác 499.999, 500.000 và 500.001. Do subtotal được tính từ các dòng hàng, generator cần tìm tổ hợp `quantity × unitPrice` tạo đúng tổng hoặc xây dựng một dòng có giá trị phù hợp trong miền.

Không sửa trực tiếp trường `subtotal` nếu hợp đồng yêu cầu subtotal phải bằng tổng các dòng. Làm vậy sẽ tạo object mâu thuẫn và kiểm tra nhầm validation thay vì quy tắc miễn phí giao hàng.

### 15.4. Tạo near-valid order

Để kiểm tra tổng tiền không nhất quán:

1. Sinh một đơn hợp lệ.
2. Tính subtotal tham chiếu từ các dòng.
3. Thay subtotal lưu trong payload bằng một giá trị lệch đúng một đơn vị nhỏ nhất.
4. Giữ SKU, quantity, unit price và địa chỉ hợp lệ.
5. Gửi payload và xác minh validator từ chối hoặc server tự tính lại theo hợp đồng.

Đây là một near-valid generator. Nó tạo ra một vi phạm có chủ đích, giúp assertion tập trung vào invariant tổng tiền.

### 15.5. Property và assertion minh họa

Với valid order:

- Parser hoặc API chấp nhận dữ liệu hợp lệ.
- Số dòng sau khi lưu bằng số dòng đầu vào.
- SKU giữ nguyên chính xác, kể cả số 0 đầu.
- Tổng tiền được tính theo decimal và công thức đã xác định.
- Phí giao hàng tuân theo ngưỡng.
- Mỗi dòng có quantity trong miền cho phép.

Với near-valid order:

- Dữ liệu vi phạm invariant bị từ chối hoặc được chuẩn hóa theo hợp đồng.
- Không tạo giao dịch hoặc đơn có tổng tiền sai.
- Trạng thái và dữ liệu trước đó không bị thay đổi ngoài quy tắc.
- Phản hồi chỉ ra lỗi phù hợp nếu API quy định.

### 15.6. Lưu seed và ví dụ hồi quy

Khi property thất bại, lưu seed, order đã shrink, phiên bản generator và SUT. Nếu lỗi là subtotal sai ở ngưỡng, thêm một fixture cụ thể cho `499.999`, `500.000` hoặc `500.001` tùy trường hợp gây lỗi. Fixture hồi quy giúp bảo đảm tình huống quan trọng vẫn được kiểm tra ngay cả khi phân phối random thay đổi.

## 16. Ví dụ pseudocode cho generator hỗn hợp

Một generator có thể kết hợp lấy mẫu thường gặp, boundary và dữ liệu hiếm như sau:

```text
generate_input():
    category = weighted_choice(
        common = 70,
        boundary = 20,
        rare_valid = 10
    )

    if category == common:
        value = generate_from_realistic_distribution()
    else if category == boundary:
        value = choose_boundary_or_neighbor()
    else:
        value = generate_rare_but_valid_value()

    record_category(value, category)
    return value
```

Tỷ trọng 70/20/10 chỉ minh họa. Trong triển khai thật, tỷ trọng cần được cấu hình và kiểm tra qua thống kê. Nếu một biên bắt buộc phải xuất hiện mỗi lần, đưa nó vào test xác định hoặc quota riêng, không dựa vào trọng số.

### 16.1. Sinh dữ liệu theo scenario trước

Với object có nhiều trường phụ thuộc, chọn scenario trước rồi mới sinh dữ liệu:

```text
scenario = choose_one_of(
    typical_order,
    order_at_free_shipping_threshold,
    order_with_maximum_lines,
    order_with_expired_coupon,
    order_with_inconsistent_total
)

input = build_data_for(scenario)
expected = oracle_for(scenario)
```

Ưu điểm là mỗi mẫu có ý nghĩa rõ và có thể gắn với risk ID. Nhược điểm là cần duy trì danh mục scenario và bảo đảm generator không chỉ chọn một số scenario quen thuộc.

### 16.2. Kết hợp ví dụ xác định và random

Một suite có thể chạy:

1. Bộ ví dụ xác định cho tất cả biên trọng yếu.
2. Bộ scenario đại diện cho luồng phổ biến.
3. Property-based cases với seed được ghi lại.
4. Invalid/near-valid cases theo từng loại lỗi.
5. Regression corpus từ lỗi đã phát hiện.

Cách kết hợp này giúp giữ tính ổn định của các test trọng yếu và vẫn mở rộng khả năng khám phá.

## 17. Thiết kế oracle cho dữ liệu được sinh

Generator tạo nhiều đầu vào; property xác định điều gì phải đúng với từng đầu vào. Không có oracle tốt thì test chỉ chạy nhiều dữ liệu mà không chứng minh được điều gì.

### 17.1. Property theo invariant

Ví dụ:

- Tổng tiền không âm nếu mọi thành phần không âm.
- Số lượng lưu sau khi tạo bằng số lượng hợp lệ đã gửi.
- Sắp xếp một danh sách không làm thay đổi tập phần tử.
- Serialize rồi parse lại giữ tương đương ngữ nghĩa.
- Tính lại kết quả không làm thay đổi dữ liệu nếu thao tác idempotent.

### 17.2. Metamorphic relation

Khi không dễ biết kết quả chính xác cho mọi đầu vào, kiểm tra quan hệ giữa các lần chạy:

- Thêm một dòng hàng có số lượng dương và giá dương không làm subtotal giảm.
- Thay thứ tự các dòng không làm thay đổi tổng tiền nếu thứ tự không có ý nghĩa nghiệp vụ.
- Chuẩn hóa lặp lại cho cùng kết quả.
- Thêm whitespace ở vị trí không có ý nghĩa không làm thay đổi cấu trúc đã parse.

Chỉ dùng quan hệ khi yêu cầu xác nhận nó. Ví dụ, thay thứ tự dòng có thể ảnh hưởng ưu tiên xử lý hoặc hiển thị, nên không phải lúc nào cũng bất biến.

### 17.3. Oracle độc lập với generator

Không dùng cùng một hàm tính toán để vừa tạo expected vừa kiểm tra actual nếu điều đó có thể lặp lại cùng lỗi. Generator có thể tạo dữ liệu theo một cách; oracle nên được xây từ công thức hoặc mô hình độc lập đã review.

Ví dụ, generator tạo các dòng hàng. Oracle tính tổng bằng decimal theo quy tắc được phê duyệt. Nếu SUT dùng cùng implementation với oracle, lỗi chung có thể khiến test pass sai.

### 17.4. Assertion cho invalid input

Property của invalid input có thể là:

- Validation từ chối theo loại lỗi.
- Không lưu dữ liệu sai.
- Không tạo side effect.
- Trạng thái trước đó không thay đổi.
- Thông báo lỗi không chứa dữ liệu nhạy cảm.

Không chỉ kiểm tra SUT không crash. Với một parser, từ chối có kiểm soát và báo vị trí lỗi có thể là một phần của hợp đồng.

## 18. Lỗi thường gặp khi thiết kế generator

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng random uniform | Biên và lớp hiếm khó xuất hiện | Kết hợp stratified, weighted và boundary sampling |
| Chỉ sinh giá trị biên | Bỏ qua phân phối sử dụng thường gặp | Dành tỷ trọng cho dữ liệu thực tế và scenario phổ biến |
| Chọn trọng số không có căn cứ | Generator lệch và khó giải thích | Ghi lý do từ rủi ro, nghiệp vụ hoặc dữ liệu tổng hợp |
| Sinh từng trường độc lập | Object không nhất quán | Dùng generator có quan hệ và ràng buộc |
| Dùng filter quá rộng | Lãng phí mẫu và test chậm | Sinh trực tiếp từ miền hợp lệ |
| Trộn valid và invalid data | Không rõ property nào áp dụng | Tách generator và gắn nhãn |
| Vi phạm nhiều quy tắc trong một mẫu | Khó xác định validator nào sai | Tạo near-valid sample vi phạm một quy tắc chính |
| Không bảo đảm biên quan trọng xuất hiện | Lỗi tại ngưỡng có thể bị bỏ lỡ | Dùng quota hoặc test xác định |
| Không ghi seed hoặc input khi fail | Lỗi khó tái lập | Lưu seed, input đã shrink và phiên bản generator |
| Shrinker phá vỡ ràng buộc | Ví dụ rút gọn không còn tái hiện lỗi | Giữ invariant của valid/invalid generator |
| Không đo phân phối | Không biết generator đã sinh lớp nào | Gắn nhãn, thống kê histogram và tỷ lệ loại bỏ |
| Tạo cấu trúc quá lớn | Suite chậm hoặc thiếu ổn định | Giới hạn kích thước theo hợp đồng và profile |
| Dùng dữ liệu production không phù hợp | Rủi ro lộ thông tin | Dùng dữ liệu tổng hợp hoặc đã khử nhận dạng |
| Property quá yếu | Chạy nhiều mẫu nhưng không phát hiện sai lệch | Viết invariant và oracle có khả năng phân biệt |

## 19. Quy trình xây dựng và review generator

Một quy trình thực tế có thể áp dụng cho từng miền dữ liệu:

1. **Xác định hợp đồng:** lấy kiểu, miền, giới hạn, quan hệ và quy tắc từ nguồn đã phê duyệt.
2. **Phân lớp dữ liệu:** xác định lớp thường gặp, lớp biên, lớp hiếm và lớp không hợp lệ.
3. **Chọn phân phối:** dùng uniform, weighted, stratified hoặc scenario-based theo mục tiêu.
4. **Tạo valid generator:** sinh dữ liệu đúng cấu trúc và giữ các invariant.
5. **Tạo boundary generator:** đưa các ngưỡng và lân cận vào một cách có chủ đích.
6. **Tạo invalid/near-valid generator:** vi phạm từng quy tắc riêng biệt.
7. **Thiết kế shrinker:** bảo toàn điều kiện cần để tái hiện lỗi.
8. **Viết property và oracle:** xác định kết quả, bất biến hoặc quan hệ phải giữ.
9. **Kiểm tra generator:** xác minh phân phối, lớp, quota và tỷ lệ loại bỏ.
10. **Chạy và lưu bằng chứng:** ghi seed, input, actual, expected và phiên bản.
11. **Bổ sung regression:** lưu ví dụ lỗi đã shrink vào corpus.
12. **Review định kỳ:** cập nhật theo thay đổi schema, rule và dữ liệu vận hành.

### 19.1. Những câu hỏi khi review generator

- Generator có tạo được mọi lớp quan trọng không?
- Dữ liệu thường gặp có phản ánh use case và phân phối hợp lý không?
- Các biên có được chạy chắc chắn hay chỉ có xác suất?
- Các trường phụ thuộc có luôn nhất quán trong valid generator không?
- Invalid generator có cô lập được nguyên nhân chính không?
- Shrinking có giữ điều kiện cần thiết không?
- Test fail có thể tái lập từ log hoặc fixture không?
- Có số liệu cho biết lớp nào được sinh và lớp nào thiếu không?
- Property có đủ mạnh để phát hiện lỗi của miền đó không?
- Mọi giả định về phân phối hoặc giới hạn có được ghi rõ không?

## 20. Checklist trước khi chốt generator

- [ ] Hợp đồng, schema và nguồn giới hạn dữ liệu đã được xác định.
- [ ] Các lớp tương đương và quy tắc nghiệp vụ đã được liệt kê.
- [ ] Dữ liệu thường gặp có căn cứ hoặc được ghi rõ là giả định.
- [ ] Giá trị min, max, ngay dưới, đúng tại và ngay trên ngưỡng được xem xét.
- [ ] Các lớp hiếm nhưng có rủi ro như Unicode, collection lớn và timestamp đặc biệt được cân nhắc.
- [ ] Valid generator luôn tạo dữ liệu hợp lệ theo các ràng buộc cần thiết.
- [ ] Invalid generator tách theo loại vi phạm và không trộn với valid generator.
- [ ] Dữ liệu liên thuộc tính được tạo theo mô hình thay vì chọn độc lập.
- [ ] Tỷ trọng và quota có lý do, có thể quan sát và điều chỉnh.
- [ ] Biên quan trọng có test xác định hoặc quota bảo đảm xuất hiện.
- [ ] Filter và tỷ lệ loại bỏ được kiểm soát.
- [ ] Shrinker giữ tính hợp lệ hoặc giữ vi phạm mục tiêu.
- [ ] Seed, input đã shrink và phiên bản generator được lưu khi fail.
- [ ] Property và oracle kiểm tra kết quả, invariant hoặc quan hệ có ý nghĩa.
- [ ] Phân phối thực tế của generator được thống kê theo lớp.
- [ ] Kích thước và độ phức tạp được giới hạn phù hợp.
- [ ] Regression corpus chứa các trường hợp từng phát hiện lỗi.
- [ ] Test data tuân thủ chính sách bảo vệ dữ liệu.
- [ ] Generator được truy vết đến requirement, risk hoặc test condition.

Generator tốt không chỉ tạo ra nhiều dữ liệu. Nó phải tạo đúng loại dữ liệu cần thiết, giữ quan hệ hợp lệ, đưa các biên quan trọng vào suite một cách có chủ đích và tái lập được khi phát hiện lỗi. Kết hợp phân phối thường gặp với boundary sampling, scenario-based generation và invalid data có kiểm soát giúp property-based testing vừa phản ánh cách hệ thống được sử dụng, vừa thăm dò những điểm dễ phát sinh sai lệch. Giá trị cuối cùng vẫn đến từ property và oracle đủ mạnh để xác định hành vi nào đúng, hành vi nào sai.
