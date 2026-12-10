# Số, ngày giờ, định danh và chuỗi theo mẫu

Khi chuyển yêu cầu nghiệp vụ thành test case, người kiểm thử cần xác định dữ liệu nào được chấp nhận, dữ liệu được biểu diễn theo cú pháp nào và hệ thống phải phản hồi ra sao khi dữ liệu sai. Một giá trị có thể trông hợp lệ nhưng sai miền nghiệp vụ; ngược lại, dữ liệu có ý nghĩa hợp lệ nhưng bị từ chối vì định dạng hoặc cách chuẩn hóa không đúng. Nếu không tách rõ các lớp này, test dễ bỏ sót lỗi ở ranh giới, chuyển đổi kiểu, múi giờ, định danh hoặc chuỗi Unicode.

Bài học này tập trung vào bốn nhóm dữ liệu thường gặp: **số**, **ngày giờ**, **định danh** và **chuỗi theo mẫu**. Với mỗi nhóm, cần hiểu miền giá trị, cú pháp biểu diễn, quy tắc chuẩn hóa, giới hạn, giá trị biên và các trường hợp không hợp lệ. Mục tiêu là tạo test case có đầu vào cụ thể, kết quả mong đợi rõ ràng và khả năng truy vết về yêu cầu hoặc quy tắc nguồn.

## 1. Phân biệt miền dữ liệu, cú pháp và ý nghĩa nghiệp vụ

Ba khái niệm cần được xem xét riêng:

- **Miền dữ liệu (data domain):** tập giá trị mà trường hoặc thuộc tính có thể nhận theo hợp đồng, ví dụ số nguyên từ 1 đến 99.
- **Cú pháp (syntax):** cách giá trị được biểu diễn và truyền vào hệ thống, ví dụ ngày theo định dạng YYYY-MM-DD hoặc mã có 8 ký tự chữ và số.
- **Ý nghĩa nghiệp vụ (business semantics):** điều kiện để giá trị có ý nghĩa và được phép trong tình huống cụ thể, ví dụ ngày giao hàng phải là ngày làm việc và mã khách hàng phải thuộc tổ chức đang đăng nhập.

Một giá trị cần vượt qua những lớp kiểm tra phù hợp trước khi được chấp nhận.

| Đầu vào | Cú pháp / kiểu | Miền | Ý nghĩa nghiệp vụ |
|---|---|---|---|
| 5 | Số nguyên | Từ 1 đến 10 | Có thể đặt nếu tồn kho còn ít nhất 5 |
| 5.5 | Số thập phân | Không thuộc miền số nguyên | Từ chối nếu số lượng chỉ nhận số nguyên |
| 15 | Số nguyên | Ngoài miền 1–10 | Từ chối vì vượt giới hạn |
| 5 | Số nguyên hợp lệ | Trong miền | Vẫn có thể từ chối nếu tồn kho chỉ còn 3 |
| "năm" | Chuỗi | Sai kiểu đầu vào | Từ chối theo hợp đồng dữ liệu |

Kiểm tra kiểu và miền không thay thế kiểm tra quy tắc nghiệp vụ. Một số lượng bằng 5 có thể hợp lệ về kiểu và miền nhưng không hợp lệ với tồn kho hiện tại.

### Xác định tầng kiểm tra

Khi thiết kế test, hãy ghi rõ hành vi được kiểm tra ở tầng nào:

1. Phân tích cú pháp hoặc giải mã dữ liệu đầu vào.
2. Kiểm tra kiểu, định dạng và miền giá trị.
3. Chuẩn hóa hoặc chuyển đổi biểu diễn.
4. Kiểm tra quy tắc nghiệp vụ và quan hệ với dữ liệu khác.
5. Lưu trữ, truy vấn và trả kết quả.

Ví dụ một chuỗi ngày sai định dạng có thể bị từ chối ở bước phân tích cú pháp. Một ngày đúng định dạng nhưng đã qua có thể bị từ chối ở bước nghiệp vụ. Một ngày hợp lệ nhưng nằm ngoài lịch hoạt động của cơ sở có thể bị từ chối bởi quy tắc lịch. Test case nên xác định đúng nguyên nhân mong đợi.

## 2. Thiết kế test cho dữ liệu số

Dữ liệu số xuất hiện trong số lượng, giá tiền, tỷ lệ, điểm, kích thước, thời lượng, hạn mức và chỉ số đo. Không nên xem mọi trường số là cùng một loại dữ liệu. Cần xác định kiểu số, độ chính xác, đơn vị, dấu, miền giá trị và quy tắc làm tròn.

### 2.1. Phân biệt số nguyên, số thập phân và số tiền

| Loại | Đặc điểm | Ví dụ sử dụng |
|---|---|---|
| Số nguyên | Không có phần thập phân | Số lượng, số lần thử, số người |
| Số thập phân | Có phần lẻ và độ chính xác được quy định | Tỷ lệ, trọng lượng, nhiệt độ |
| Số tiền | Đại lượng tài chính có đơn vị tiền tệ và quy tắc làm tròn | Giá, thuế, chiết khấu, số dư |
| Số đo | Có đơn vị vật lý hoặc thời lượng | Dung lượng, khoảng cách, giây |

Một trường số lượng không nên chấp nhận 2,5 nếu nghiệp vụ yêu cầu số nguyên. Một trường trọng lượng có thể cần chấp nhận 2,5 kg. Trường tiền cần xác định số chữ số thập phân theo tiền tệ và quy tắc kế toán.

### 2.2. Kiểm tra miền và giá trị biên

Giả sử số lượng được phép từ 1 đến 99, bao gồm hai đầu:

| Giá trị | Phân loại | Kết quả mong đợi |
|---:|---|---|
| -1 | Dưới miền | Từ chối |
| 0 | Ngay dưới biên dưới | Từ chối |
| 1 | Đúng biên dưới | Chấp nhận nếu điều kiện khác hợp lệ |
| 2 | Ngay trên biên dưới | Chấp nhận |
| 50 | Bên trong miền | Chấp nhận |
| 98 | Ngay dưới biên trên | Chấp nhận |
| 99 | Đúng biên trên | Chấp nhận |
| 100 | Ngay trên biên trên | Từ chối |

Đối với số nguyên, bước kế cận thường là 1. Với số thập phân, cần dùng độ phân giải mà hợp đồng hỗ trợ. Nếu tỷ lệ được nhận đến 0,01%, các giá trị sát ngưỡng phải thay đổi theo bước 0,01 điểm phần trăm, không mặc định là 1.

### 2.3. Kiểm tra độ chính xác và quy tắc làm tròn

Đặc tả cần nói rõ:

- Số chữ số thập phân được nhận.
- Có làm tròn hay từ chối khi có quá nhiều chữ số.
- Làm tròn tại từng dòng hay chỉ sau khi cộng tổng.
- Dùng phương pháp làm tròn nào.
- Đơn vị nhỏ nhất của kết quả.

Ví dụ, nếu đơn giá được lưu đến hai chữ số thập phân, đầu vào 12,345 có thể bị từ chối hoặc được làm tròn thành 12,35 tùy hợp đồng. Không được tự chọn một cách rồi dùng nó làm expected result.

Với số tiền, cần kiểm tra các trường hợp có thể tạo ra sai lệch tích lũy:

| Trường hợp | Mục tiêu |
|---|---|
| Một dòng có phần lẻ | Xác minh cách làm tròn đơn giá hoặc thành tiền |
| Nhiều dòng có phần lẻ | Xác minh làm tròn từng dòng hay sau khi cộng |
| Chiết khấu theo phần trăm | Xác minh cơ sở tính và độ chính xác |
| Thuế và phí | Xác minh thứ tự áp dụng |
| Hoàn tiền một phần | Xác minh đơn vị tiền và giới hạn hoàn |

Không nên dùng kiểu số thực nhị phân cho phép tính tiền nếu có nguy cơ sai số không mong muốn. Test cần phản ánh kiểu dữ liệu và quy tắc số học thực tế của hệ thống, đồng thời so sánh theo đơn vị tiền tệ được quy định.

### 2.4. Kiểm tra dấu và giá trị đặc biệt

Tùy trường, cần xem xét:

- Số dương, số âm và số 0.
- Số có dấu cộng ở đầu.
- Số có số 0 đứng đầu.
- Số rất lớn hoặc rất nhỏ.
- Giá trị vượt phạm vi kiểu dữ liệu.
- Chuỗi rỗng, khoảng trắng hoặc ký tự không phải số.
- Giá trị không hữu hạn như NaN hoặc Infinity nếu kiểu dữ liệu và giao thức có thể biểu diễn chúng.

Không phải mọi trường đều phải chấp nhận tất cả dạng biểu diễn. Ví dụ số dư tài khoản có thể không được âm, nhưng trường điều chỉnh số dư có thể cho phép số âm. Quy tắc phụ thuộc vào ý nghĩa nghiệp vụ.

### 2.5. Kiểm tra định dạng số theo locale

Một số hệ thống nhận số từ giao diện hoặc tệp import theo định dạng địa phương. Dấu chấm và dấu phẩy có thể được dùng khác nhau làm dấu thập phân hoặc phân tách hàng nghìn.

| Chuỗi | Có thể được hiểu là |
|---|---|
| 1,234.56 | Một nghìn hai trăm ba mươi bốn phẩy năm sáu theo quy ước en-US |
| 1.234,56 | Một nghìn hai trăm ba mươi bốn phẩy năm sáu theo quy ước thường dùng ở một số locale châu Âu |
| 1 234,56 | Cách viết có dấu cách phân tách hàng nghìn và dấu phẩy thập phân |

Test cần xác định locale được áp dụng, định dạng API và hành vi khi nhận chuỗi không phù hợp. Nếu API nhận số JSON, không nên mặc định rằng quy tắc nhập liệu của giao diện cũng áp dụng cho payload API.

### 2.6. Kiểm tra tràn số và giới hạn lưu trữ

Giá trị có thể hợp lệ về mặt nghiệp vụ nhưng vượt giới hạn của kiểu dữ liệu hoặc cột lưu trữ. Hãy xác định giới hạn kỹ thuật ở các tầng nhận, tính toán, truyền và lưu dữ liệu.

Các trường hợp nên cân nhắc:

- Giá trị lớn nhất được hỗ trợ.
- Giá trị nhỏ nhất được hỗ trợ.
- Giá trị ngay trên và dưới giới hạn.
- Phép cộng hoặc nhân tạo ra kết quả vượt phạm vi dù từng đầu vào riêng lẻ hợp lệ.
- Chuyển đổi giữa kiểu số có độ rộng khác nhau.

Ví dụ hai số nguyên đều nằm trong miền đầu vào, nhưng tổng của chúng vượt giới hạn kiểu lưu trữ. Test cần xác minh hệ thống từ chối an toàn hoặc xử lý theo hợp đồng; không được để giá trị tràn thành số âm hay lưu kết quả sai.

## 3. Thiết kế test cho ngày và giờ

Ngày và giờ thường bị nhầm lẫn vì cùng được biểu diễn bằng chuỗi nhưng có ý nghĩa khác nhau. Trước khi viết test, hãy xác định dữ liệu là ngày lịch, thời gian địa phương hay một thời điểm tuyệt đối.

### 3.1. Phân biệt Date, Local DateTime và Instant

| Kiểu khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Date | Một ngày lịch, không có giờ hoặc múi giờ | Ngày sinh, ngày nghỉ |
| Local DateTime | Ngày và giờ theo đồng hồ địa phương, chưa đủ thông tin để xác định một thời điểm tuyệt đối | 09:00 ngày 12/02 |
| Instant / Timestamp có offset | Một thời điểm xác định trên dòng thời gian | 2027-02-12T02:00:00Z |
| Time of day | Giờ trong ngày, thường không gắn với ngày cụ thể | 09:30 |
| Duration | Khoảng thời gian | 90 phút |

Nếu yêu cầu ghi “hạn thanh toán lúc 17:00”, cần làm rõ múi giờ và ngày. Nếu ghi “ngày sinh”, không nên tự chuyển ngày đó thành timestamp UTC vì có thể làm đổi ngày khi hiển thị ở múi giờ khác.

### 3.2. Kiểm tra cú pháp ngày

Một định dạng ngày có thể là YYYY-MM-DD. Test cần phân biệt chuỗi đúng định dạng với ngày thực sự tồn tại.

| Đầu vào | Cú pháp | Giá trị lịch | Kết quả mong đợi |
|---|---|---|---|
| 2027-02-12 | Đúng | Có thật | Chấp nhận nếu thỏa quy tắc nghiệp vụ |
| 2027-02-30 | Đúng hình thức | Không tồn tại | Từ chối |
| 2027-13-01 | Đúng hình thức | Tháng không hợp lệ | Từ chối |
| 12-02-2027 | Khác định dạng yêu cầu | Có thể diễn giải được | Từ chối hoặc chuyển đổi chỉ khi hợp đồng cho phép |
| 2027/02/12 | Khác dấu phân cách | Có thể diễn giải được | Theo hợp đồng định dạng |
| 20270212 | Dạng rút gọn | Có thể diễn giải được | Chỉ chấp nhận nếu định dạng này được hỗ trợ |
| 2027-2-12 | Thiếu số 0 đệm | Có thể diễn giải được | Theo quy tắc cú pháp đã công bố |

Một parser dễ dãi có thể chấp nhận nhiều định dạng, nhưng điều đó không có nghĩa sản phẩm được phép làm vậy. Cần kiểm tra đúng hợp đồng đầu vào, nhất là khi nhiều hệ thống trao đổi dữ liệu.

### 3.3. Kiểm tra ngày nhuận và ngày cuối tháng

Lịch có những trường hợp đặc biệt:

- Ngày 29 tháng 2 chỉ tồn tại trong năm nhuận.
- Tháng có 28, 29, 30 hoặc 31 ngày.
- Chuyển từ cuối tháng sang đầu tháng tiếp theo.
- Chuyển từ cuối năm sang đầu năm.

| Ngày | Kỳ vọng |
|---|---|
| 2024-02-29 | Ngày hợp lệ trong năm nhuận |
| 2025-02-29 | Không phải ngày hợp lệ |
| 2027-04-30 | Ngày hợp lệ |
| 2027-04-31 | Không hợp lệ |
| 2027-12-31 | Ngày hợp lệ ở cuối năm |
| 2028-01-01 | Ngày hợp lệ ở đầu năm mới |

Nếu hệ thống tính ngày đến hạn, ngày lặp định kỳ hoặc ngày giao hàng, cần kiểm tra cách xử lý khi cộng tháng vào ngày cuối tháng. Ví dụ thêm một tháng vào ngày 31 có thể đưa đến ngày cuối tháng tiếp theo hoặc báo lỗi, tùy quy tắc.

### 3.4. Kiểm tra múi giờ và offset

Một timestamp có thể biểu diễn cùng thời điểm theo nhiều offset khác nhau. Ví dụ:

~~~text
2027-02-12T09:00:00+07:00
2027-02-12T02:00:00Z
~~~

Hai giá trị trên biểu diễn cùng một thời điểm. Nếu hệ thống so sánh thời điểm, kết quả phải nhất quán sau khi quy đổi. Nếu hệ thống lưu giờ địa phương của một lịch hẹn, cần giữ đúng múi giờ nghiệp vụ để hiển thị và tính lịch.

Test nên xác minh:

- Có bắt buộc offset hoặc múi giờ không?
- Timestamp không có offset được hiểu theo múi giờ nào?
- Hệ thống lưu UTC hay lưu thời gian địa phương kèm zone?
- Khi trả dữ liệu, offset có được giữ hoặc chuyển đổi theo hợp đồng không?
- Hai timestamp tương đương về thời điểm có được so sánh như nhau không?

Không được tự giả định mọi timestamp không có offset là UTC. Hành vi này phải được quy định rõ.

### 3.5. Giờ mùa hè và thời điểm không tồn tại hoặc bị lặp

Một số múi giờ có chuyển đổi giờ mùa hè. Khi đồng hồ địa phương tiến lên, có thể có một khoảng giờ không tồn tại. Khi đồng hồ lùi lại, một khoảng giờ có thể xuất hiện hai lần.

Với lịch hẹn theo giờ địa phương, cần xác định hệ thống xử lý thế nào khi:

- Người dùng chọn một giờ không tồn tại trong ngày chuyển đổi.
- Người dùng chọn một giờ xuất hiện hai lần.
- Dữ liệu có offset rõ ràng nhưng zone được lưu không khớp.

Hành vi có thể là từ chối, yêu cầu chọn offset, hoặc tự chọn một lần xuất hiện theo chính sách. Test cần dùng múi giờ có quy tắc chuyển đổi và ngày cụ thể, thay vì chỉ kiểm tra một chuỗi giờ.

### 3.6. Kiểm tra biên thời gian

Với một khoảng hiệu lực từ thời điểm A đến B, hãy xác định đầu mút có bao gồm hay không. Ví dụ quy tắc chỉ có hiệu lực khi now nhỏ hơn thời điểm kết thúc:

~~~text
now < expires_at
~~~

Nếu độ chính xác là mili giây, hãy kiểm tra:

| Vị trí | Giá trị |
|---|---|
| Ngay trước | expires_at trừ 1 ms |
| Đúng thời điểm | expires_at |
| Ngay sau | expires_at cộng 1 ms |

Kết quả tại đúng thời điểm phụ thuộc điều kiện < hay <= đã được phê duyệt. Không nên dùng sleep tùy ý để kiểm tra thời gian; hãy cố định clock hoặc truyền thời điểm tham chiếu nếu kiến trúc cho phép.

### 3.7. Kiểm tra thời lượng và khoảng ngày

Với quy tắc “đặt trước tối thiểu 2 giờ và tối đa 30 ngày”, cần xác định:

- Tính theo giờ tuyệt đối hay giờ địa phương?
- Có bao gồm đúng 2 giờ và đúng 30 ngày không?
- Thời lượng tính từ lúc gửi yêu cầu hay lúc hệ thống nhận?
- Có làm tròn đến phút hoặc ngày không?
- Ngày nghỉ và giờ đóng cửa có ảnh hưởng không?

Chọn các giá trị ngay dưới, đúng tại và ngay trên mỗi ngưỡng. Với quy tắc lịch làm việc, cần bổ sung ngày cuối tuần, ngày lễ và múi giờ.

## 4. Thiết kế test cho định danh

Định danh (*identifier*) dùng để phân biệt một người, tài khoản, đơn hàng, giao dịch, sản phẩm hoặc tài nguyên. Một định danh có thể gồm chữ số nhưng không nhất thiết là một đại lượng số.

Ví dụ mã khách hàng 001245 là một chuỗi định danh. Không được chuyển thành số 1245 nếu các số 0 ở đầu có ý nghĩa trong hợp đồng.

### 4.1. Phân biệt định danh với đại lượng số

| Giá trị | Bản chất | Có nên thực hiện phép toán số học? |
|---|---|---|
| Số lượng 12 | Đại lượng số | Có, theo quy tắc số lượng |
| Mã khách hàng 001245 | Định danh | Không |
| Số điện thoại 0901234567 | Chuỗi định danh/liên hệ | Không |
| Mã bưu chính 700000 | Chuỗi theo định dạng địa lý | Không |
| Số thứ tự dòng 12 | Số thứ tự | Có thể so sánh thứ tự, không nhất thiết mang ý nghĩa đại lượng |

Nếu định danh được lưu dưới kiểu số, các số 0 ở đầu có thể bị mất và định dạng có thể thay đổi. Test cần xác minh giá trị được giữ nguyên qua nhập, lưu, truy vấn, export và tích hợp.

### 4.2. Kiểm tra cú pháp định danh

Một định danh có thể có quy tắc:

- Độ dài tối thiểu và tối đa.
- Tập ký tự được phép.
- Tiền tố hoặc hậu tố.
- Dấu phân cách.
- Chữ hoa/thường.
- Check digit hoặc checksum.
- Quy tắc duy nhất trong một phạm vi.

Ví dụ mã khách hàng gồm chữ C theo sau bởi 8 chữ số:

~~~text
C[0-9]{8}
~~~

Các trường hợp test:

| Đầu vào | Lý do | Kết quả |
|---|---|---|
| C00124567 | Đúng mẫu và độ dài | Chấp nhận cú pháp |
| C1234567 | Thiếu một chữ số | Từ chối |
| c00124567 | Sai hoa/thường nếu mẫu phân biệt | Theo hợp đồng |
| C0012A567 | Có chữ cái ở vị trí chỉ cho phép số | Từ chối |
| X00124567 | Sai tiền tố | Từ chối |
| C001245670 | Dài hơn mẫu | Từ chối |
| C 00124567 | Có khoảng trắng | Theo quy tắc chuẩn hóa hoặc từ chối |

Một giá trị đúng mẫu chưa chắc tồn tại hoặc thuộc actor hiện tại. Cần tách kiểm tra cú pháp, tồn tại, duy nhất và quyền truy cập.

### 4.3. Kiểm tra định danh duy nhất trong phạm vi

Tính duy nhất có thể áp dụng toàn hệ thống hoặc chỉ trong một phạm vi:

- Mã đơn hàng duy nhất toàn hệ thống.
- Mã sản phẩm duy nhất trong một nhà cung cấp.
- Tên đăng nhập duy nhất trong một tổ chức.
- Số chứng từ duy nhất theo năm tài chính.

Test cần tạo bản ghi trùng trong cùng phạm vi và ngoài phạm vi để xác minh đúng ràng buộc.

| Phạm vi | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Cùng tổ chức | Tên đăng nhập đã tồn tại | Từ chối nếu phải duy nhất trong tổ chức |
| Tổ chức khác | Cùng tên đăng nhập | Chấp nhận nếu uniqueness chỉ theo tổ chức |
| Cùng hệ thống | Mã giao dịch đã tồn tại | Từ chối hoặc xử lý idempotent theo hợp đồng |

Nếu hai yêu cầu tạo cùng định danh đồng thời, test tuần tự có thể không phát hiện race condition. Cần test đồng thời riêng và xác minh chỉ một thao tác thành công nếu quy tắc yêu cầu duy nhất.

### 4.4. Kiểm tra định danh có checksum

Một số định danh có chữ số kiểm tra để phát hiện lỗi nhập hoặc lỗi truyền. Test nên có:

- Mã hợp lệ có checksum đúng.
- Mã sai một chữ số làm checksum không khớp.
- Mã có độ dài sai.
- Mã có ký tự không được phép.
- Mã có checksum đúng nhưng không tồn tại trong hệ thống.

Checksum đúng chỉ xác minh tính nhất quán của mã theo thuật toán; không chứng minh mã được cấp hợp lệ hoặc thuộc về người đang sử dụng. Không nên nhầm kiểm tra checksum với xác thực danh tính.

### 4.5. Định danh nhạy cảm với chữ hoa/thường và chuẩn hóa

Hợp đồng cần xác định định danh có phân biệt chữ hoa/thường hay không. Ví dụ mã ABC123 có thể được xem tương đương với abc123 nếu hệ thống chuẩn hóa về chữ hoa; trong hệ thống khác, chúng có thể là hai mã khác nhau.

Hãy kiểm tra:

- Chữ hoa và chữ thường.
- Khoảng trắng đầu/cuối.
- Dấu phân cách có được phép bỏ qua không.
- Unicode có được chuẩn hóa không.
- Cách lưu và cách trả về có nhất quán không.
- Tìm kiếm có dùng cùng quy tắc so sánh với tạo mới không.

Nếu chuẩn hóa, cần xác định chuẩn hóa trước hay sau khi kiểm tra uniqueness. Hai định danh khác hình thức nhưng trở thành giống nhau sau chuẩn hóa có thể tạo xung đột.

## 5. Thiết kế test cho chuỗi theo mẫu

Chuỗi theo mẫu (*pattern-based string*) là dữ liệu văn bản phải tuân theo một cấu trúc nhất định, chẳng hạn email, số điện thoại, mã bưu chính, SKU, mã giao dịch hoặc tên người dùng.

Một mẫu cú pháp thường dùng biểu thức chính quy (*regular expression*), nhưng biểu thức chính quy chỉ kiểm tra phần cấu trúc mà nó được thiết kế. Nó không tự chứng minh dữ liệu có thật, còn hiệu lực hoặc thuộc về người dùng.

### 5.1. Xác định tập ký tự được phép

Đặc tả cần làm rõ:

- Chỉ chấp nhận chữ Latin hay hỗ trợ Unicode?
- Có chấp nhận chữ hoa và chữ thường không?
- Có cho phép chữ số không?
- Có cho phép khoảng trắng, dấu gạch nối, dấu chấm hoặc dấu gạch dưới không?
- Có cho phép ký tự tổ hợp hoặc emoji không?
- Có tự loại bỏ khoảng trắng đầu/cuối không?

Ví dụ tên đăng nhập chỉ cho phép chữ cái ASCII, số và dấu gạch dưới, dài từ 4 đến 20 ký tự:

~~~text
^[A-Za-z0-9_]{4,20}$
~~~

Test cần kiểm tra cả độ dài và ký tự:

| Đầu vào | Đặc điểm | Kết quả |
|---|---|---|
| minh_01 | 7 ký tự được phép | Chấp nhận |
| abc | Ngắn hơn 4 | Từ chối |
| account_name_123456 | Dài hơn 20 nếu đếm theo mẫu | Từ chối |
| user-name | Có dấu gạch nối không được phép | Từ chối |
| tênuser | Có ký tự ngoài ASCII | Từ chối theo mẫu này |
| user 01 | Có khoảng trắng | Từ chối |

Nếu sản phẩm muốn hỗ trợ tên tiếng Việt hoặc Unicode, cần sửa yêu cầu và mẫu. Không nên dùng một regex ASCII rồi xem đó là quy tắc phổ quát cho mọi tên người dùng.

### 5.2. Độ dài chuỗi và cách đếm ký tự

“Tối đa 40 ký tự” có thể có nhiều cách hiểu:

- Số byte trong encoding.
- Số code point Unicode.
- Số đơn vị mã UTF-16.
- Số grapheme cluster mà người dùng nhìn thấy như một ký tự.

Các cách đếm này có thể cho kết quả khác nhau. Một ký tự hiển thị có thể được tạo từ nhiều code point, ví dụ chữ cái và dấu kết hợp. Emoji có thể gồm nhiều code point.

Test cần xác định cách đếm trong hợp đồng và tạo dữ liệu sát biên theo đúng đơn vị đó. Hãy kiểm tra cả đầu vào, lưu trữ và hiển thị để phát hiện cắt chuỗi hoặc sai lệch độ dài.

### 5.3. Unicode normalization

Một ký tự có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ cái kèm dấu kết hợp. Hai chuỗi có thể nhìn giống nhau nhưng có byte khác nhau.

Nếu sản phẩm chuẩn hóa Unicode, hãy xác định dạng chuẩn được dùng, chẳng hạn NFC hoặc NFKC, và thời điểm chuẩn hóa. Test nên gồm:

- Chuỗi đã ở dạng chuẩn.
- Chuỗi có dạng tương đương nhưng code point khác.
- Hai chuỗi sau chuẩn hóa trở thành giống nhau.
- Định danh có thể va chạm sau chuẩn hóa.
- Chuỗi chứa ký tự tương tự về hình thức nhưng thuộc bảng chữ cái khác nếu rủi ro có liên quan.

Không nên tự chuẩn hóa mọi chuỗi. Với mật khẩu, chữ ký, mã nhị phân hoặc dữ liệu mà từng code point có ý nghĩa, việc chuẩn hóa có thể làm thay đổi giá trị. Quy tắc phải theo hợp đồng của trường.

### 5.4. Khoảng trắng và ký tự điều khiển

Khoảng trắng có thể xuất hiện ở đầu, cuối hoặc giữa chuỗi. Một số hệ thống trim trước khi lưu; một số giữ nguyên; một số từ chối.

Các trường hợp cần cân nhắc:

- Chuỗi rỗng.
- Chỉ chứa dấu cách.
- Có dấu cách đầu hoặc cuối.
- Có nhiều dấu cách liên tiếp.
- Có tab hoặc xuống dòng.
- Có ký tự điều khiển hoặc ký tự không hiển thị.
- Có dấu cách không ngắt dòng (non-breaking space).

Nếu hệ thống tự trim, hãy kiểm tra giá trị chuẩn hóa được lưu và phản hồi cho người dùng. Nếu trim làm hai định danh khác nhau trở thành giống nhau, cần kiểm tra uniqueness sau chuẩn hóa.

### 5.5. Phân biệt chuỗi rỗng, null và thiếu thuộc tính

Ba trường hợp này không đồng nghĩa:

| Dạng đầu vào | Ý nghĩa thường gặp |
|---|---|
| Thuộc tính không xuất hiện | Người gửi không cung cấp trường |
| Giá trị null | Trường có mặt nhưng không có giá trị |
| Chuỗi rỗng | Có giá trị văn bản với độ dài bằng 0 |
| Chuỗi chỉ có khoảng trắng | Có ký tự nhưng có thể không có nội dung hữu ích |

API có thể áp dụng quy tắc khác nhau cho từng trường hợp. Với trường bắt buộc, cả ba có thể bị từ chối nhưng mã lỗi hoặc thông báo có thể khác. Với trường tùy chọn, thiếu thuộc tính có thể hợp lệ trong khi chuỗi rỗng không hợp lệ.

Không nên thay tất cả các trường hợp này bằng một test “giá trị trống” nếu hợp đồng phân biệt chúng.

## 6. Ví dụ cho các chuỗi nghiệp vụ phổ biến

### 6.1. Email

Email thường cần nhiều hơn một kiểm tra regex. Có thể tách:

1. Cấu trúc cơ bản theo tập định dạng được sản phẩm hỗ trợ.
2. Độ dài từng phần và toàn địa chỉ.
3. Quy tắc chữ hoa/thường và chuẩn hóa.
4. Kiểm tra domain hoặc chính sách domain nếu có.
5. Xác minh quyền sở hữu qua email xác nhận nếu nghiệp vụ yêu cầu.

Ví dụ test:

| Đầu vào | Mục tiêu |
|---|---|
| user@example.com | Định dạng cơ bản hợp lệ |
| user.example.com | Thiếu dấu phân cách theo định dạng |
| user@ | Thiếu phần domain |
| @example.com | Thiếu phần local |
| user name@example.com | Khoảng trắng không được phép theo chính sách |
| chuỗi vượt giới hạn | Kiểm tra giới hạn độ dài |

Regex đơn giản có thể không bao phủ mọi địa chỉ email hợp lệ theo tiêu chuẩn. Hãy xác định tập địa chỉ mà sản phẩm cam kết hỗ trợ, tránh tuyên bố một biểu thức ngắn là validator hoàn chỉnh.

### 6.2. Số điện thoại

Số điện thoại nên được kiểm tra theo quốc gia hoặc kế hoạch đánh số được hỗ trợ. Một chuỗi chỉ gồm chữ số có thể sai độ dài hoặc không thuộc dải số hợp lệ.

Các trường hợp:

- Có mã quốc gia và không có mã quốc gia.
- Có dấu cộng ở đầu.
- Có dấu cách hoặc dấu phân cách.
- Có số 0 đầu theo quy tắc quốc gia.
- Quá ngắn hoặc quá dài.
- Có chữ cái hoặc ký tự không được phép.
- Số có cấu trúc đúng nhưng chưa được cấp hoặc không thể xác minh.

Không chuyển số điện thoại thành kiểu số vì có thể mất số 0 đầu và định dạng. Nếu hệ thống chuẩn hóa về dạng E.164, hãy kiểm tra cả đầu vào được chấp nhận và giá trị chuẩn hóa được lưu.

### 6.3. Mã bưu chính

Mã bưu chính có định dạng khác nhau theo quốc gia và có thể chứa chữ cái, số, khoảng trắng hoặc dấu phân cách. Không nên dùng một mẫu chung cho mọi quốc gia.

Test cần xác định quốc gia hoặc vùng áp dụng, độ dài, tập ký tự, khoảng trắng và cách chuẩn hóa. Một mã đúng mẫu chưa chắc là mã đang được cấp hoặc thuộc địa chỉ cụ thể.

### 6.4. SKU và mã sản phẩm

Mã SKU có thể chứa tiền tố nhà cung cấp, nhóm sản phẩm và số thứ tự. Test cần phân biệt:

- Đúng mẫu nhưng chưa tồn tại.
- Tồn tại nhưng ngừng kinh doanh.
- Tồn tại và có thể bán.
- Sai tiền tố hoặc checksum.
- Trùng trong cùng nhà cung cấp.
- Cùng chuỗi nhưng khác chữ hoa/thường nếu chính sách có phân biệt.

Đừng dùng một test regex để kết luận sản phẩm có thể đặt mua. Cú pháp, tồn tại, trạng thái kinh doanh và tồn kho là các quy tắc khác nhau.

## 7. Xử lý chuẩn hóa và xác minh giá trị sau chuyển đổi

Một số đầu vào được chuẩn hóa trước khi lưu hoặc xử lý. Chuẩn hóa có thể gồm:

- Loại bỏ khoảng trắng đầu/cuối.
- Chuyển chữ hoa hoặc chữ thường.
- Chuẩn hóa Unicode.
- Chuẩn hóa định dạng số hoặc ngày.
- Quy đổi timestamp về UTC.
- Chuyển số điện thoại về định dạng chuẩn.
- Chuẩn hóa dấu phân cách hoặc tiền tố định danh.

Test cần xác định ba giá trị:

1. Giá trị người dùng gửi.
2. Giá trị chuẩn hóa sau khi hệ thống xử lý.
3. Giá trị trả về hoặc lưu trữ mà hợp đồng công bố.

Ví dụ đầu vào mã khách hàng có khoảng trắng:

~~~text
"  C00124567  "
~~~

Nếu hợp đồng yêu cầu trim, giá trị lưu có thể là C00124567. Nếu hợp đồng yêu cầu từ chối khoảng trắng, kết quả phải là lỗi validation. Test cần kiểm tra cả giá trị trả về và dữ liệu lưu, không chỉ thông báo trên giao diện.

### Kiểm tra tính nhất quán qua round-trip

Round-trip là quá trình gửi, lưu, đọc lại và so sánh dữ liệu theo quy tắc chuyển đổi đã công bố.

Ví dụ:

1. Gửi mã định danh có số 0 ở đầu.
2. Lưu bản ghi.
3. Đọc lại qua API.
4. Export dữ liệu nếu chức năng này thuộc phạm vi.
5. Xác minh định danh không bị chuyển thành số hoặc mất ký tự.

Với thời gian, round-trip cần so sánh cùng một instant sau khi quy đổi offset. Với số tiền, cần so sánh theo đơn vị và độ chính xác quy định. Không nhất thiết chuỗi trả về phải giống nguyên văn đầu vào nếu hợp đồng cho phép chuẩn hóa; điều quan trọng là ngữ nghĩa được bảo toàn.

## 8. Thiết kế lớp hợp lệ và không hợp lệ cho từng miền

Với mỗi trường, hãy lập phân hoạch có căn cứ. Một mẫu hữu ích:

| Trường | Lớp | Đặc điểm | Giá trị đại diện | Expected |
|---|---|---|---|---|
| Quantity | Hợp lệ | Số nguyên trong giới hạn | 5 | Chấp nhận nếu đủ tồn kho |
| Quantity | Ngoài miền | Số âm hoặc vượt tối đa | 0 hoặc 101 | Từ chối |
| Date | Định dạng hợp lệ | Ngày thực sự tồn tại | 2027-02-12 | Chấp nhận cú pháp |
| Date | Ngày không tồn tại | Ngày/tháng không phù hợp lịch | 2027-02-30 | Từ chối |
| Identifier | Đúng mẫu | Đúng tiền tố và độ dài | C00124567 | Qua kiểm tra cú pháp |
| Identifier | Sai mẫu | Sai tiền tố hoặc độ dài | X00124567 | Từ chối |
| String | Đúng mẫu | Ký tự và độ dài được phép | minh_01 | Chấp nhận cú pháp |
| String | Sai mẫu | Ký tự bị cấm | user-name | Từ chối |

Không nên gộp tất cả lỗi thành một lớp nếu kết quả cần phân biệt. Ví dụ null, sai kiểu và sai định dạng có thể trả mã lỗi khác nhau và cần test riêng.

### Kết hợp với Boundary Value Analysis

Sau khi chia lớp, chọn giá trị ngay dưới, đúng tại và ngay trên ranh giới:

- Số lượng từ 1 đến 99: 0, 1, 2 và 98, 99, 100.
- Chuỗi từ 4 đến 20 ký tự: độ dài 3, 4, 5 và 19, 20, 21.
- Tệp tối đa 10 MiB: 10 MiB trừ 1 byte, đúng 10 MiB và cộng 1 byte.
- Thời điểm hết hạn: ngay trước, đúng tại và ngay sau thời điểm kết thúc theo độ chính xác hỗ trợ.

Phân lớp giúp xác định nhóm; BVA kiểm tra điểm chuyển. Hai kỹ thuật nên được dùng bổ sung khi rủi ro của biên đáng kể.

## 9. Kiểm tra quan hệ giữa nhiều trường dữ liệu

Một giá trị có thể đúng kiểu và đúng miền riêng nhưng vẫn không hợp lệ khi kết hợp với trường khác.

Ví dụ:

- Ngày kết thúc phải sau ngày bắt đầu.
- Số trẻ không vượt tổng số khách.
- Chiết khấu không vượt giá trị hàng hóa nếu chính sách cấm điều đó.
- Số lượng đặt không vượt tồn kho có thể bán.
- Ngày giao hàng phải sau ngày đặt và nằm trong lịch hoạt động.
- Mã định danh phải thuộc tổ chức hoặc tài khoản đang thực hiện hành động.

Hãy tách test cho miền riêng và test cho quan hệ liên trường:

| Test | Trường A | Trường B | Mục tiêu |
|---|---|---|---|
| D-01 | start = 10:00 | end = 11:00 | Quan hệ hợp lệ |
| D-02 | start = 10:00 | end = 10:00 | Kiểm tra biên bằng nhau |
| D-03 | start = 11:00 | end = 10:00 | Kiểm tra thứ tự không hợp lệ |

Để kết luận rõ, giữ các điều kiện khác hợp lệ. Nếu cả định dạng ngày và quan hệ thời gian cùng sai, hệ thống có thể trả lỗi đầu tiên và test không chứng minh được quy tắc quan hệ.

## 10. Kiểm tra cú pháp ở nhiều điểm nhập dữ liệu

Một hệ thống có thể nhận cùng loại dữ liệu từ nhiều kênh:

- Biểu mẫu giao diện.
- API công khai.
- Tệp CSV hoặc Excel import.
- Thông điệp từ hàng đợi.
- Callback dịch vụ ngoài.
- Dữ liệu đồng bộ từ hệ thống khác.

Các kênh có thể dùng parser và quy tắc validation khác nhau. Cần xác định hợp đồng của từng kênh và test các đường vào có rủi ro.

Ví dụ giao diện tự trim khoảng trắng nhưng API không trim. Nếu cùng một trường được lưu qua hai kênh, dữ liệu có thể không nhất quán. Test nên so sánh:

| Kênh | Đầu vào | Hành vi mong đợi |
|---|---|---|
| UI | Chuỗi có khoảng trắng đầu/cuối | Theo quy tắc UI đã công bố |
| API | Cùng chuỗi | Theo hợp đồng API |
| Import | Cùng chuỗi trong một ô | Theo quy tắc import |

Không nhất thiết mọi kênh phải có hành vi giống hệt nếu hợp đồng khác nhau. Nhưng khác biệt cần có chủ đích, được ghi rõ và không tạo dữ liệu sai hoặc bỏ qua kiểm tra bảo mật.

## 11. Tránh các giả định sai khi dùng regex và parser

Regex và parser là công cụ hữu ích, nhưng có thể tạo cảm giác rằng một trường đã được xác thực đầy đủ.

Những sai lầm thường gặp:

- Dùng regex email đơn giản rồi kết luận mọi địa chỉ đúng chuẩn đều được hỗ trợ.
- Kiểm tra số điện thoại chỉ bằng số lượng chữ số mà không xét quốc gia.
- Kiểm tra ngày bằng hình thức chuỗi mà không xác minh ngày tồn tại.
- Kiểm tra mã đúng mẫu nhưng không kiểm tra tồn tại, trạng thái hoặc quyền.
- Dùng regex không neo đầu/cuối khiến chuỗi có thêm ký tự vẫn khớp một phần.
- Quên xử lý Unicode, khoảng trắng hoặc ký tự điều khiển.
- Dùng parser tự động suy đoán locale và chấp nhận định dạng không được hỗ trợ.
- Chuẩn hóa trước validation theo cách làm mất dữ liệu hoặc tạo va chạm định danh.

Một regex cho mẫu đầy đủ thường cần neo đầu và cuối nếu toàn chuỗi phải khớp. Ví dụ:

~~~text
^[A-Z]{2}[0-9]{6}$
~~~

Nếu bỏ neo cuối, một chuỗi có phần đuôi thừa có thể vẫn được xem là khớp trong một số cách sử dụng regex. Hãy kiểm tra cách thư viện được gọi và cờ xử lý, không chỉ nhìn biểu thức.

Với mẫu phức tạp, cần xem xét thời gian thực thi và nguy cơ regex quá tốn tài nguyên với đầu vào dài hoặc được tạo có chủ đích. Giới hạn độ dài đầu vào và dùng mẫu có độ phức tạp phù hợp là một phần của kiểm tra chất lượng.

## 12. Ví dụ tổng hợp: tạo hồ sơ khách hàng

Giả sử yêu cầu được xác nhận:

- Mã khách hàng do hệ thống cấp, có tiền tố C và 8 chữ số.
- Tên hiển thị dài từ 2 đến 40 ký tự theo số code point sau chuẩn hóa NFC.
- Ngày sinh là ngày lịch hợp lệ theo định dạng YYYY-MM-DD.
- Điểm tích lũy là số nguyên từ 0 đến 100.000.
- Email phải thuộc tập định dạng mà sản phẩm hỗ trợ và được xác minh trước khi dùng cho thông báo.

### Phân tích miền và cú pháp

| Trường | Cú pháp / kiểu | Miền hoặc quy tắc | Kiểm tra bổ sung |
|---|---|---|---|
| Customer ID | C theo sau 8 chữ số | Duy nhất, do hệ thống cấp | Không cho client tự chọn nếu hợp đồng cấm |
| Display name | Unicode string | 2–40 code point sau NFC | Ký tự được phép, khoảng trắng |
| Date of birth | YYYY-MM-DD | Ngày lịch tồn tại | Tuổi tối thiểu nếu nghiệp vụ quy định |
| Loyalty points | Integer | 0–100.000 | Cập nhật theo quy tắc tích điểm |
| Email | Chuỗi theo tập định dạng hỗ trợ | Độ dài và cấu trúc hợp lệ | Xác minh quyền sở hữu nếu yêu cầu |

### Các test case đại diện

| Test ID | Đầu vào | Mục tiêu | Expected |
|---|---|---|---|
| TC-CUST-001 | Tên 10 code point, ngày hợp lệ, điểm 0 | Giá trị hợp lệ trong miền | Tạo hồ sơ |
| TC-CUST-002 | Tên 1 code point | Biên dưới chuỗi | Từ chối độ dài |
| TC-CUST-003 | Tên 40 code point | Đúng biên trên | Chấp nhận nếu ký tự hợp lệ |
| TC-CUST-004 | Tên 41 code point | Vượt biên trên | Từ chối |
| TC-CUST-005 | Ngày 2025-02-29 | Ngày không tồn tại | Từ chối ngày |
| TC-CUST-006 | Ngày 2024-02-29 | Ngày nhuận hợp lệ | Chấp nhận cú pháp |
| TC-CUST-007 | Điểm -1 | Dưới miền | Từ chối |
| TC-CUST-008 | Điểm 100.001 | Trên miền | Từ chối |
| TC-CUST-009 | Email sai mẫu | Sai cú pháp | Từ chối |
| TC-CUST-010 | Hai tên Unicode tương đương sau NFC | Kiểm tra chuẩn hóa và uniqueness nếu áp dụng | Kết quả theo chính sách trùng tên |

### Ví dụ test case chi tiết cho ngày nhuận

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-CUST-006 |
| Mục tiêu | Xác minh hệ thống chấp nhận ngày 29 tháng 2 của năm nhuận |
| Requirement | REQ-CUST-DOB-01 |
| Đầu vào | Ngày sinh 2024-02-29 |
| Tiền điều kiện | API tạo hồ sơ sẵn sàng; các trường bắt buộc khác hợp lệ |
| Bước 1 | Gửi yêu cầu tạo hồ sơ với ngày sinh 2024-02-29 |
| Kết quả bước 1 | Parser nhận ngày theo định dạng YYYY-MM-DD |
| Kết quả cuối | Ngày sinh được lưu đúng ngày lịch 2024-02-29 và đọc lại không bị đổi ngày do múi giờ |
| Bằng chứng | Request/response, Customer ID và giá trị ngày đọc lại |

Test này chỉ xác minh ngày lịch hợp lệ. Nếu sản phẩm còn quy tắc tuổi tối thiểu hoặc giới hạn ngày sinh trong quá khứ, cần bổ sung các điều kiện đó trong test riêng để tránh gộp nhiều mục tiêu.

## 13. Mẫu thiết kế test cho miền dữ liệu và cú pháp

Có thể dùng bảng sau để lập kế hoạch cho từng trường:

| Trường | Kiểu / cú pháp | Miền hợp lệ | Lớp không hợp lệ | Biên cần kiểm tra | Chuẩn hóa | Expected / oracle |
|---|---|---|---|---|---|---|
| Tên trường | Kiểu dữ liệu | Tập giá trị được phép | Sai kiểu, sai mẫu, thiếu | Min/max hoặc ngưỡng | Trim, case, Unicode | Chấp nhận/từ chối và giá trị lưu |

Với mỗi test case, nên ghi:

- Requirement ID hoặc rule ID.
- Field và domain được kiểm tra.
- Test data nguyên bản.
- Locale, timezone, encoding hoặc đơn vị liên quan.
- Điều kiện trước và trạng thái dữ liệu.
- Hành động nhập hoặc truyền dữ liệu.
- Kết quả validation.
- Giá trị sau chuẩn hóa nếu có.
- Kết quả lưu và đọc lại nếu thuộc phạm vi.
- Bằng chứng và mã lỗi.

### Ví dụ mẫu cho một test số

~~~text
Test ID: TC-QTY-BOUNDARY-001
Requirement: REQ-ORDER-QTY-01
Field: quantity
Domain: integer 1..99 inclusive
Position: exactly lower boundary
Input: 1
Preconditions: product active; stock >= 1
Action: submit order line
Expected: request accepted; quantity stored as 1
Evidence: request, response, order line record
~~~

Mẫu này làm rõ test đang kiểm tra biên của trường số lượng. Điều kiện tồn kho được đặt đủ lớn để không ảnh hưởng đến mục tiêu.

## 14. Truy vết từ yêu cầu đến lớp dữ liệu và test case

Khả năng truy vết giúp xác định mỗi quy tắc dữ liệu đã có test nào, và khi yêu cầu thay đổi cần cập nhật những test nào.

Một chuỗi truy vết có thể là:

~~~text
Requirement
   -> Data field / domain
      -> Syntax and normalization rule
         -> Equivalence class / boundary
            -> Test case
               -> Test run / evidence / defect
~~~

Ví dụ:

| Requirement | Field / rule | Lớp hoặc biên | Test case |
|---|---|---|---|
| REQ-BOOK-01 | guest_count là số nguyên 1–8 | Dưới, tại và trên biên dưới | TC-GUEST-001, 002, 003 |
| REQ-CUST-02 | Date of birth là ngày lịch hợp lệ | Ngày nhuận và ngày không tồn tại | TC-DATE-004, 005 |
| REQ-ID-01 | Customer ID theo mẫu C + 8 chữ số | Đúng mẫu và sai mẫu | TC-ID-006, 007 |
| REQ-USER-03 | Username 4–20 ký tự theo mẫu | Độ dài và tập ký tự | TC-STR-008, 009, 010 |

Khi quy tắc thay đổi, ví dụ độ dài tên tăng từ 40 lên 60 code point, hãy cập nhật phân hoạch, biên, expected result và test case liên quan. Không chỉ sửa con số trong một test mà bỏ qua các trường hợp sát biên cũ và mới.

## 15. Những lỗi thường gặp

- **Nhầm định danh với số:** làm mất số 0 đầu hoặc thay đổi biểu diễn.
- **Chỉ kiểm tra cú pháp:** bỏ qua tồn tại, uniqueness, trạng thái và quyền.
- **Không ghi đơn vị:** số tiền, trọng lượng hoặc thời lượng bị hiểu sai.
- **Bỏ qua độ chính xác:** expected result không khớp quy tắc làm tròn.
- **Nhầm Date với Instant:** ngày lịch bị đổi do chuyển múi giờ.
- **Không xác định offset:** cùng chuỗi giờ được hiểu khác nhau giữa môi trường.
- **Chỉ kiểm tra định dạng ngày:** chấp nhận ngày không tồn tại.
- **Dùng regex quá đơn giản:** từ chối dữ liệu hợp lệ hoặc chấp nhận chuỗi có phần thừa.
- **Không xét Unicode:** độ dài và uniqueness sai sau chuẩn hóa.
- **Gộp null, thiếu và chuỗi rỗng:** bỏ sót khác biệt trong hợp đồng API.
- **Không kiểm tra round-trip:** dữ liệu bị đổi sau khi lưu hoặc export.
- **Không kiểm tra đầu vào từ nhiều kênh:** UI, API và import tạo dữ liệu không nhất quán.
- **Bỏ qua tràn số hoặc giới hạn kích thước:** dữ liệu hợp lệ riêng lẻ tạo kết quả vượt khả năng lưu trữ.

## 16. Checklist rà soát

| Nhóm | Câu hỏi |
|---|---|
| Kiểu dữ liệu | Trường là integer, decimal, money, date, timestamp, identifier hay string? |
| Miền | Min/max, tập enum và điều kiện bao gồm đầu mút đã rõ chưa? |
| Cú pháp | Định dạng, dấu phân cách, encoding và locale đã được xác định chưa? |
| Đơn vị | Tiền tệ, độ dài, thời lượng và độ phân giải có được ghi rõ không? |
| Số | Có kiểm tra dấu, số 0 đầu, độ chính xác, làm tròn và tràn số không? |
| Ngày giờ | Có phân biệt ngày lịch, giờ địa phương và instant không? |
| Múi giờ | Offset, zone và cách xử lý thời điểm mơ hồ có rõ không? |
| Định danh | Có giữ nguyên biểu diễn, kiểm tra mẫu, uniqueness và phạm vi không? |
| Chuỗi | Tập ký tự, độ dài, Unicode, khoảng trắng và normalization có rõ không? |
| Thiếu dữ liệu | Null, thiếu thuộc tính, chuỗi rỗng và khoảng trắng có được phân biệt không? |
| Quan hệ | Các ràng buộc giữa nhiều trường đã được kiểm tra chưa? |
| Kênh nhập | UI, API, import và dịch vụ ngoài có cùng hợp đồng hoặc khác biệt có chủ đích không? |
| Round-trip | Giá trị có được bảo toàn qua lưu, đọc và export không? |
| Truy vết | Mỗi lớp và biên có liên kết với yêu cầu và test case không? |

## 17. Quy trình thực hành

Khi thiết kế test cho một trường dữ liệu, hãy làm theo trình tự:

1. Xác định ý nghĩa nghiệp vụ và phân biệt kiểu dữ liệu với định danh.
2. Ghi miền hợp lệ, kiểu, cú pháp, đơn vị và độ chính xác.
3. Xác định null, thiếu, rỗng, sai kiểu và các dạng biểu diễn không được hỗ trợ.
4. Chia lớp tương đương hợp lệ và không hợp lệ.
5. Chọn giá trị ngay dưới, đúng tại và ngay trên các biên quan trọng.
6. Xác định quy tắc chuẩn hóa, locale, timezone, encoding và cách lưu.
7. Kiểm tra quan hệ với các trường khác và trạng thái nghiệp vụ.
8. Xác định hành vi ở từng kênh nhập dữ liệu có liên quan.
9. Viết test case với đầu vào cụ thể, expected result và bằng chứng.
10. Kiểm tra round-trip, tính duy nhất và tính nhất quán khi phù hợp.
11. Liên kết test với yêu cầu và cập nhật khi miền hoặc cú pháp thay đổi.

Một test dữ liệu tốt không dừng ở việc xác nhận chuỗi có đúng mẫu hoặc số có nằm trong khoảng. Nó phải xác minh đúng ý nghĩa, cách biểu diễn, giới hạn và hành vi sau chuyển đổi. Khi phân biệt rõ miền dữ liệu, cú pháp và quy tắc nghiệp vụ, nhóm có thể thiết kế test chính xác hơn cho số, ngày giờ, định danh và chuỗi theo mẫu, đồng thời tạo bằng chứng đủ rõ để truy vết và điều tra lỗi.
