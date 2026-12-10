# Phân lớp miền dữ liệu có thứ tự và không có thứ tự

Trong **VALIDATION_TESTING_TEST_DESIGN**, phân lớp tương đương giúp giảm số lượng test case mà vẫn bao phủ được các nhóm đầu vào có cách xử lý dự kiến giống nhau. Để áp dụng đúng, người thiết kế cần hiểu miền dữ liệu đang xét có thứ tự hay không có thứ tự. Sự khác biệt này quyết định cách chia lớp, chọn giá trị đại diện và xác định những điểm cần kiểm tra thêm.

Miền dữ liệu có thứ tự cho phép so sánh vị trí hoặc độ lớn giữa các giá trị, chẳng hạn tuổi, số lượng, số tiền, ngày và thời lượng. Miền dữ liệu không có thứ tự gồm các lựa chọn phân loại như vai trò, phương thức thanh toán, loại tài khoản hoặc định dạng tệp. Với miền có thứ tự, ngưỡng và khoảng giá trị thường tạo ra các lớp tự nhiên. Với miền không có thứ tự, lớp được hình thành dựa trên cách hệ thống xử lý từng loại hoặc nhóm lựa chọn.

Sau bài học, người học có thể:

- Phân biệt miền dữ liệu có thứ tự và không có thứ tự.
- Xác định các lớp tương đương hợp lệ và không hợp lệ theo quy tắc nghiệp vụ.
- Chọn giá trị đại diện phù hợp cho từng lớp.
- Kết hợp phân lớp tương đương với kiểm thử giá trị biên khi miền có thứ tự.
- Nhận diện khi các giá trị cùng loại vẫn phải tách thành nhiều lớp vì hành vi khác nhau.
- Duy trì liên kết giữa lớp dữ liệu, test case, yêu cầu và kết quả mong đợi.

## 1. Phân lớp tương đương là gì?

Phân lớp tương đương (equivalence partitioning) chia miền đầu vào thành các nhóm sao cho các giá trị trong cùng một nhóm được kỳ vọng xử lý theo cùng một cách đối với quy tắc đang kiểm tra. Mỗi nhóm được gọi là một lớp tương đương. Người thiết kế chọn một hoặc một số giá trị đại diện từ mỗi lớp thay vì kiểm tra mọi giá trị.

Ví dụ, nếu số lượng đặt mua phải là số nguyên từ 1 đến 100, các lớp ban đầu có thể là:

- Số nguyên nhỏ hơn 1: không hợp lệ.
- Số nguyên từ 1 đến 100: hợp lệ.
- Số nguyên lớn hơn 100: không hợp lệ.

Có thể chọn 0, 10 và 101 làm các giá trị đại diện ban đầu. Cách chọn này giúp kiểm tra ba nhóm hành vi mà không cần thử toàn bộ 100 giá trị hợp lệ.

### Điều kiện để các giá trị thuộc cùng một lớp

Hai giá trị chỉ nên nằm trong cùng một lớp khi có căn cứ cho rằng hệ thống xử lý chúng theo cùng một quy tắc và tạo ra cùng loại kết quả. Căn cứ có thể đến từ:

- Đặc tả và quy tắc nghiệp vụ.
- Miền giá trị và ràng buộc dữ liệu.
- Cách xử lý được mô tả trong tiêu chí chấp nhận.
- Hành vi đã được xác nhận với chủ sở hữu nghiệp vụ.
- Bằng chứng kiểm thử hoặc lỗi đã phát hiện.

Không chia lớp chỉ dựa trên việc các giá trị trông giống nhau. Ví dụ, hai định dạng tệp đều là văn bản nhưng một định dạng có thể được hệ thống nhập dữ liệu, định dạng còn lại chỉ được lưu trữ. Chúng không nhất thiết thuộc cùng một lớp đối với quy tắc xử lý tệp.

### Lớp hợp lệ và lớp không hợp lệ

Với mỗi trường dữ liệu, trước hết xác định các giá trị được chấp nhận và các giá trị bị từ chối. Tuy nhiên, không nên gom tất cả đầu vào không hợp lệ vào một lớp duy nhất nếu hệ thống xử lý chúng khác nhau.

Ví dụ, một trường ngày có thể có các nhóm:

- Bị thiếu: báo lỗi trường bắt buộc.
- Sai định dạng: báo lỗi định dạng.
- Đúng định dạng nhưng không tồn tại: báo ngày không hợp lệ.
- Hợp lệ nhưng nằm ngoài khoảng cho phép: báo ngoài thời hạn.

Nếu mỗi nhóm tạo thông báo, trạng thái hoặc cách xử lý khác nhau, chúng cần được tách thành các lớp riêng.

## 2. Miền dữ liệu có thứ tự

Miền có thứ tự là miền mà các giá trị có thể so sánh theo một quan hệ tự nhiên như nhỏ hơn, bằng hoặc lớn hơn. Các giá trị có thể nằm trên một trục số hoặc dòng thời gian.

Những ví dụ thường gặp:

- Tuổi, số lượng, số tiền và tỷ lệ phần trăm.
- Trọng lượng, kích thước, điểm số và thời lượng.
- Ngày bắt đầu, ngày kết thúc, thời điểm hết hạn.
- Số lần thử, số bản ghi và giới hạn dung lượng.

Với loại miền này, các quy tắc thường sử dụng điều kiện như nhỏ hơn, lớn hơn, tối thiểu, tối đa, nằm trong khoảng hoặc ngoài khoảng.

### Chia lớp theo ngưỡng và khoảng giá trị

Giả sử một dịch vụ chỉ cho phép người dùng từ đủ 18 đến hết 65 tuổi đăng ký. Nếu tuổi được biểu diễn bằng số nguyên theo năm, miền có thể chia như sau:

| Mã lớp | Miền giá trị | Loại | Hành vi dự kiến |
|---|---|---|---|
| EQ-AGE-01 | Tuổi nhỏ hơn 18 | Không hợp lệ | Từ chối đăng ký do chưa đủ tuổi |
| EQ-AGE-02 | Tuổi từ 18 đến 65, bao gồm hai đầu mút | Hợp lệ | Cho phép tiếp tục đăng ký |
| EQ-AGE-03 | Tuổi lớn hơn 65 | Không hợp lệ | Từ chối theo giới hạn độ tuổi |

Một giá trị đại diện có thể là 17, 30 và 66. Chúng đại diện cho ba lớp có hành vi dự kiến khác nhau.

Điều kiện “từ 18 đến 65” bao gồm cả 18 và 65. Nếu yêu cầu chỉ nói “trên 18”, không được tự diễn giải thành “từ 18”. Toán tử so sánh quyết định giá trị đúng tại biên thuộc lớp nào.

### Miền có nhiều khoảng hợp lệ

Không phải miền có thứ tự nào cũng chỉ có một khoảng hợp lệ. Ví dụ, hệ thống có thể cho phép đặt lịch trong vòng 7 ngày tới hoặc từ ngày thứ 30 đến ngày thứ 90, nhưng không cho phép đặt từ ngày thứ 8 đến ngày thứ 29 vì quy trình cần thời gian chuẩn bị.

Khi các khoảng tạo hành vi khác nhau, hãy chia riêng:

| Mã lớp | Số ngày tính từ hôm nay | Hành vi dự kiến |
|---|---:|---|
| EQ-DATE-01 | Nhỏ hơn 0 | Từ chối vì ngày đã qua |
| EQ-DATE-02 | 0 đến 7 | Chấp nhận theo lịch gần |
| EQ-DATE-03 | 8 đến 29 | Từ chối vì nằm trong khoảng không được đặt |
| EQ-DATE-04 | 30 đến 90 | Chấp nhận theo lịch đặt trước |
| EQ-DATE-05 | Lớn hơn 90 | Từ chối vì vượt thời hạn đặt |

Các khoảng trên chỉ là ví dụ. Trong hệ thống thực tế, phải xác định múi giờ, thời điểm bắt đầu tính, ngày nghỉ, đơn vị ngày lịch hay ngày làm việc và cách xử lý đúng tại thời điểm ranh giới.

### Miền rời rạc có thứ tự và miền liên tục

Miền có thứ tự có thể là rời rạc hoặc liên tục:

- **Rời rạc:** số lượng nguyên, số lần thử, số người. Không có giá trị hợp lệ nằm giữa hai số nguyên liên tiếp nếu kiểu dữ liệu chỉ nhận số nguyên.
- **Liên tục:** trọng lượng, thời lượng hoặc số đo có thể nhận giá trị thập phân trong độ chính xác được hỗ trợ.

Nếu giới hạn số lượng là 1 đến 100, giá trị sát biên thường là 0, 1, 2, 99, 100 và 101. Nếu giới hạn trọng lượng là từ 0,5 kg đến 20 kg và hệ thống nhận ba chữ số thập phân, giá trị sát biên có thể là 0,499; 0,500; 0,501; 19,999; 20,000 và 20,001 kg.

Không dùng khái niệm “giá trị ngay sát biên” khi chưa biết độ chính xác hoặc đơn vị nhỏ nhất mà hệ thống chấp nhận.

## 3. Miền dữ liệu không có thứ tự

Miền không có thứ tự gồm các lựa chọn hoặc nhãn phân loại mà không có quan hệ nhỏ hơn/lớn hơn tự nhiên. Không thể nói phương thức thanh toán “lớn hơn” vai trò khách hàng hoặc định dạng PDF “nằm giữa” CSV và XML.

Ví dụ:

- Vai trò: quản trị viên, nhân viên, khách hàng, khách vãng lai.
- Phương thức thanh toán: thẻ, chuyển khoản, ví điện tử, thanh toán khi nhận hàng.
- Loại tài khoản: cá nhân, doanh nghiệp, đối tác.
- Định dạng tệp: PDF, CSV, JSON, XML.
- Khu vực giao hàng: nội thành, ngoại thành, vùng xa.

Với miền không có thứ tự, chia lớp theo loại lựa chọn và hành vi dự kiến. Không cố gắng áp dụng các ngưỡng số học hoặc phân tích giá trị liền kề.

### Ví dụ: phương thức thanh toán

Giả sử hệ thống chỉ hỗ trợ thẻ và chuyển khoản cho một loại đơn hàng nhất định:

| Mã lớp | Giá trị | Loại | Hành vi dự kiến |
|---|---|---|---|
| EQ-PAY-01 | Thẻ | Hợp lệ | Hiển thị và xử lý luồng thanh toán thẻ |
| EQ-PAY-02 | Chuyển khoản | Hợp lệ | Hiển thị thông tin chuyển khoản và chờ xác nhận |
| EQ-PAY-03 | Ví điện tử | Không hợp lệ trong loại đơn này | Từ chối lựa chọn hoặc không cung cấp phương thức |
| EQ-PAY-04 | Giá trị không thuộc danh sách hỗ trợ | Không hợp lệ | Từ chối dữ liệu không được hỗ trợ |
| EQ-PAY-05 | Không chọn phương thức | Không hợp lệ nếu trường bắt buộc | Yêu cầu người dùng chọn phương thức |

Thẻ và chuyển khoản đều hợp lệ, nhưng chúng có quy trình và kết quả khác nhau nên cần là hai lớp riêng. Nếu chỉ gom chúng thành một lớp “phương thức hợp lệ”, test có thể bỏ qua việc kiểm tra một trong hai luồng.

### Ví dụ: vai trò người dùng

Giả sử hành động phê duyệt chỉ dành cho quản lý và nhân viên kiểm soát:

| Mã lớp | Vai trò | Hành vi khi yêu cầu phê duyệt |
|---|---|---|
| EQ-ROLE-01 | Quản lý | Cho phép nếu hồ sơ và điều kiện khác hợp lệ |
| EQ-ROLE-02 | Nhân viên kiểm soát | Cho phép trong phạm vi được phân quyền |
| EQ-ROLE-03 | Nhân viên thông thường | Từ chối do không có quyền phê duyệt |
| EQ-ROLE-04 | Khách hàng | Từ chối do không có quyền nội bộ |
| EQ-ROLE-05 | Không có danh tính hoặc phiên không hợp lệ | Từ chối xác thực |

Không nên gom tất cả vai trò không được phép vào một lớp nếu hệ thống phân biệt lỗi xác thực với lỗi phân quyền hoặc ghi nhật ký khác nhau. Cùng một giá trị vai trò cũng có thể thuộc lớp khác khi mục tiêu kiểm thử thay đổi. Phân lớp luôn gắn với quy tắc cụ thể đang kiểm tra.

### Giá trị thiếu, rỗng và không xác định

Với miền phân loại, hãy phân biệt:

- Trường không được gửi.
- Trường được gửi với giá trị rỗng.
- Trường chứa khoảng trắng.
- Trường chứa giá trị không nằm trong danh sách cho phép.
- Trường chứa giá trị hợp lệ nhưng không được phép trong ngữ cảnh hiện tại.

Các trường hợp này có thể được xử lý khác nhau. Chỉ gộp chúng khi đặc tả xác nhận chúng tương đương đối với hành vi đang kiểm tra.

## 4. So sánh hai loại miền

| Khía cạnh | Miền có thứ tự | Miền không có thứ tự |
|---|---|---|
| Cách so sánh | Có thể so sánh nhỏ hơn, bằng, lớn hơn hoặc theo trình tự | Không có thứ tự tự nhiên giữa các giá trị |
| Cơ sở chia lớp | Ngưỡng, khoảng, miền hợp lệ và miền ngoài giới hạn | Nhóm loại, nhãn, lựa chọn và quy tắc xử lý |
| Ví dụ | Tuổi, số tiền, ngày, trọng lượng | Vai trò, phương thức thanh toán, định dạng tệp |
| Giá trị đại diện | Một giá trị trong mỗi khoảng hoặc lớp hành vi | Một giá trị trong mỗi nhóm hành vi |
| Kiểm tra bổ sung thường gặp | Giá trị biên và sát biên | Kiểm tra từng lựa chọn có hành vi riêng |
| Rủi ro nếu chia sai | Bỏ sót ngưỡng, khoảng hở hoặc toán tử biên | Gộp các lựa chọn có quy trình hoặc quyền khác nhau |

Một trường có thể được xem xét theo nhiều góc độ. Ví dụ, mã bưu chính có định dạng ký tự nhưng quy tắc nghiệp vụ có thể chia theo khu vực giao hàng. Bản thân chuỗi mã không nhất thiết có ý nghĩa thứ tự; việc phân lớp phải theo quy tắc mà test đang xác minh.

## 5. Quy trình phân lớp miền dữ liệu

### Bước 1: Xác định quy tắc và phạm vi

Đọc yêu cầu, tiêu chí chấp nhận và ràng buộc liên quan. Xác định trường dữ liệu nào đang được kiểm tra, quy tắc nào áp dụng và kết quả nào được kỳ vọng. Không phân lớp một trường tách rời khỏi ngữ cảnh nếu hành vi phụ thuộc vai trò, trạng thái hoặc loại giao dịch.

### Bước 2: Xác định loại miền

Hỏi liệu các giá trị có quan hệ thứ tự tự nhiên hay chỉ là các lựa chọn phân loại:

- Nếu có ngưỡng, khoảng, tối thiểu/tối đa hoặc trước/sau, miền thường có thứ tự.
- Nếu giá trị là nhãn, enum, vai trò hoặc loại lựa chọn, miền thường không có thứ tự.
- Nếu một trường có cấu trúc hỗn hợp, tách các thuộc tính cần thiết hoặc phân lớp theo quy tắc cụ thể.

### Bước 3: Liệt kê toàn bộ miền có thể nhận

Ghi nhận kiểu dữ liệu, giá trị hợp lệ, giá trị không hợp lệ, giá trị thiếu, định dạng, giới hạn và các ngoại lệ. Với miền phân loại, liệt kê các lựa chọn đã biết và cách hệ thống xử lý giá trị không được nhận diện. Với miền có thứ tự, ghi rõ khoảng và toán tử ở hai đầu.

### Bước 4: Chia các lớp theo hành vi

Tách các giá trị có kết quả hoặc quy tắc xử lý khác nhau thành các lớp khác nhau. Nếu một lớp quá rộng nhưng có bằng chứng rằng một phần của nó được xử lý khác, chia nhỏ lớp. Nếu hai lớp tạo cùng hành vi và cùng expected trong phạm vi đang xét, có thể cân nhắc gộp.

### Bước 5: Kiểm tra lớp có đầy đủ và không chồng lấn

Trong phạm vi miền đã xác định, mọi giá trị cần được phân loại vào ít nhất một lớp. Các lớp được thiết kế để không chồng lấn, trừ khi quy tắc có ưu tiên hoặc quan hệ phân loại được định nghĩa rõ.

Với miền có thứ tự, kiểm tra khoảng hở và phần giao tại biên. Với miền không có thứ tự, kiểm tra lựa chọn chưa được liệt kê và cách xử lý giá trị không xác định.

### Bước 6: Chọn giá trị đại diện

Chọn một giá trị cụ thể trong mỗi lớp để kiểm tra hành vi đại diện. Với lớp có rủi ro cao hoặc hành vi phức tạp, có thể chọn nhiều giá trị để kiểm tra các biến thể quan trọng. Ghi lý do chọn và dữ liệu tương ứng.

### Bước 7: Bổ sung giá trị biên hoặc tổ hợp cần thiết

Với miền có thứ tự, kết hợp kiểm thử giá trị biên để kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng. Với miền không có thứ tự, kiểm tra từng loại lựa chọn có hành vi riêng và những tương tác quan trọng với vai trò, trạng thái hoặc cấu hình.

### Bước 8: Liên kết với test case và rà soát

Gắn mã lớp vào test case, lưu nguồn yêu cầu và expected result. Rà soát xem có lớp nào chưa có test, có test nào không gắn với lớp hoặc rủi ro, và có giả định nào cần xác nhận không.

## 6. Ví dụ kết hợp miền có thứ tự và không có thứ tự

Giả sử hệ thống giao hàng có quy tắc minh họa:

- Khối lượng kiện hàng phải lớn hơn 0 và không vượt quá 20 kg.
- Khu vực giao hàng được phân loại thành nội thành, ngoại thành và vùng xa.
- Phương thức giao nhanh chỉ có ở nội thành; giao tiêu chuẩn có ở cả ba khu vực.
- Hệ thống từ chối khu vực không được hỗ trợ.

### Phân lớp khối lượng có thứ tự

| Mã lớp | Khối lượng | Hành vi |
|---|---|---|
| EQ-WGT-01 | Nhỏ hơn hoặc bằng 0 kg | Từ chối khối lượng không hợp lệ |
| EQ-WGT-02 | Lớn hơn 0 và nhỏ hơn hoặc bằng 20 kg | Chấp nhận |
| EQ-WGT-03 | Lớn hơn 20 kg | Từ chối vượt giới hạn |

Nếu hệ thống nhận chính xác tới 0,001 kg, có thể chọn 0,000; 0,001; 10,000; 20,000 và 20,001 kg để kiểm tra lớp và biên. Nếu kiểu dữ liệu hoặc độ chính xác khác, chọn giá trị sát biên theo đơn vị thực tế.

### Phân lớp khu vực không có thứ tự

| Mã lớp | Khu vực | Hành vi |
|---|---|---|
| EQ-AREA-01 | Nội thành | Cho phép giao tiêu chuẩn và giao nhanh |
| EQ-AREA-02 | Ngoại thành | Chỉ cho phép giao tiêu chuẩn |
| EQ-AREA-03 | Vùng xa | Chỉ cho phép giao tiêu chuẩn |
| EQ-AREA-04 | Khu vực không hỗ trợ | Từ chối yêu cầu giao hàng |

Ngoại thành và vùng xa đều không hỗ trợ giao nhanh, nhưng có thể có phí, thời gian hoặc quy trình xử lý khác nhau. Nếu kết quả khác nhau, phải giữ thành hai lớp riêng. Nếu mục tiêu chỉ kiểm tra khả năng chọn giao nhanh, hai khu vực có thể cùng thuộc một nhóm không được phép trong phạm vi quy tắc đó; vẫn cần giữ nguồn và giới hạn của cách gộp.

### Chọn test case đại diện

| Test ID | Lớp hoặc tổ hợp | Đầu vào | Kết quả mong đợi |
|---|---|---|---|
| TC-EP-01 | EQ-WGT-01 | Khối lượng 0 kg, nội thành, giao tiêu chuẩn | Từ chối do khối lượng không hợp lệ |
| TC-EP-02 | EQ-WGT-02 | Khối lượng 10 kg, nội thành, giao tiêu chuẩn | Chấp nhận yêu cầu giao hàng |
| TC-EP-03 | EQ-WGT-03 | Khối lượng 20,001 kg, nội thành, giao tiêu chuẩn | Từ chối do vượt giới hạn |
| TC-EP-04 | EQ-AREA-01 | 10 kg, nội thành, giao nhanh | Chấp nhận phương thức giao nhanh |
| TC-EP-05 | EQ-AREA-02 | 10 kg, ngoại thành, giao nhanh | Từ chối phương thức giao nhanh |
| TC-EP-06 | EQ-AREA-03 | 10 kg, vùng xa, giao tiêu chuẩn | Chấp nhận nếu khu vực đáp ứng quy tắc giao tiêu chuẩn |
| TC-EP-07 | EQ-AREA-04 | 10 kg, khu vực không hỗ trợ, giao tiêu chuẩn | Từ chối khu vực |

Các test case này kiểm tra đại diện từng lớp và một số tổ hợp có ý nghĩa. Trong thực tế, cần xác định thêm phí giao hàng, thời gian dự kiến và điều kiện vùng xa nếu chúng là kết quả thuộc phạm vi.

## 7. Khi nào cần chia nhỏ hoặc gộp lớp?

Phân lớp tương đương là giả thuyết rằng các giá trị trong lớp có hành vi giống nhau. Giả thuyết này cần được xem xét lại khi có thông tin hoặc bằng chứng mới.

### Chia nhỏ lớp khi hành vi khác nhau

Ví dụ, ban đầu nhóm gom mọi mã ưu đãi không hợp lệ thành một lớp. Trong quá trình phân tích, yêu cầu cho thấy:

- Mã không tồn tại bị từ chối ngay.
- Mã hết hạn được hiển thị lý do hết hạn.
- Mã đã dùng được liên kết với đơn trước và không thể dùng lại.
- Mã không áp dụng cho sản phẩm hiện tại được giữ lại để khách chọn sản phẩm khác.

Các trường hợp này tạo kết quả khác nhau, vì vậy nên tách thành các lớp. Việc gom chung sẽ khiến test không bao phủ đủ các quy tắc.

### Gộp lớp khi có cùng hành vi trong phạm vi kiểm tra

Giả sử hệ thống từ chối mọi mã vùng không nằm trong danh sách giao hàng với cùng mã lỗi, cùng trạng thái và cùng cách xử lý. Nếu không có quy tắc riêng theo từng mã vùng, có thể dùng một lớp “mã vùng không hỗ trợ” và chọn một vài đại diện phù hợp.

Gộp lớp không có nghĩa chỉ kiểm tra một giá trị trong mọi hoàn cảnh. Nếu có nguy cơ dữ liệu đặc biệt, vùng mới được bổ sung hoặc hệ thống tích hợp theo từng khu vực, cần bổ sung trường hợp dựa trên rủi ro.

### Dấu hiệu một lớp chưa tốt

- Lớp chứa giá trị có kết quả mong đợi khác nhau.
- Không thể nêu một quy tắc chung cho mọi giá trị trong lớp.
- Test đại diện pass nhưng một giá trị khác trong lớp liên tục gây lỗi.
- Lớp trộn lẫn lỗi định dạng, lỗi nghiệp vụ và lỗi quyền.
- Không xác định được giá trị nào thuộc lớp hoặc lớp có chồng lấn.

Khi phát hiện lỗi ở một giá trị, hãy xem xét liệu lớp cần được chia nhỏ hay lỗi nằm ở một trường hợp riêng. Không tự động tạo lớp mới cho mọi giá trị gây lỗi nếu chưa có lý do hành vi.

## 8. Phân lớp nhiều trường dữ liệu

Một test case thường có nhiều trường đầu vào. Nếu có 4 lớp cho trường A, 3 lớp cho trường B và 5 lớp cho trường C, kiểm tra mọi tổ hợp có thể tạo ra 60 trường hợp. Số lượng tăng nhanh khi thêm trường.

Không cần luôn kiểm tra toàn bộ tích Descartes của các lớp. Có thể chọn tổ hợp theo quy tắc nghiệp vụ, bảng quyết định, mức rủi ro và kỹ thuật bao phủ tổ hợp.

### Giữ rõ lớp của từng trường

Ví dụ, khi kiểm tra ưu đãi:

- Hạng khách hàng: Gold, Silver, khách vãng lai.
- Trạng thái mã: hợp lệ, hết hạn, đã sử dụng.
- Loại sản phẩm: được áp dụng, bị loại trừ.

Mỗi trường được phân lớp riêng trước. Sau đó xác định tổ hợp nào thực sự ảnh hưởng tới quyết định áp dụng mã. Không nên tạo test cho mọi tổ hợp nếu một số tổ hợp bị cấm hoặc không thể xuất hiện trong nghiệp vụ.

### Dùng bảng quyết định khi các điều kiện tương tác

Nếu kết quả phụ thuộc vào nhiều điều kiện, bảng quyết định giúp thể hiện tổ hợp và hành động:

| Hạng Gold | Mã còn hạn | Sản phẩm được áp dụng | Kết quả |
|---|---|---|---|
| Có | Có | Có | Áp dụng ưu đãi theo quy tắc |
| Có | Không | Có | Từ chối mã do hết hạn |
| Có | Có | Không | Không áp dụng mã cho sản phẩm |
| Không | Có | Có | Áp dụng hoặc từ chối theo điều kiện hạng đã xác nhận |

Dòng cuối cố ý để mở theo chính sách thực tế: không được tự suy ra điều kiện hạng nếu yêu cầu chưa quy định. Khi bảng quyết định đã đầy đủ, chọn các test case đại diện cho mỗi quy tắc khác nhau.

### Dùng kiểm thử tổ hợp có chọn lọc

Khi số lớp lớn, có thể dùng pairwise hoặc kỹ thuật bao phủ tổ hợp để bảo đảm các cặp giá trị quan trọng xuất hiện ít nhất một lần. Tuy nhiên, pairwise không bảo đảm phát hiện lỗi chỉ xuất hiện ở tổ hợp ba hoặc nhiều điều kiện. Với quy tắc tài chính, quyền truy cập hoặc trạng thái có hậu quả lớn, phải kiểm tra các tổ hợp bắt buộc theo nghiệp vụ và rủi ro.

## 9. Liên kết phân lớp với kiểm thử giá trị biên

Phân lớp tương đương xác định các nhóm hành vi. Kiểm thử giá trị biên tập trung vào các điểm tại và xung quanh ranh giới giữa những nhóm đó. Hai kỹ thuật bổ trợ cho nhau.

Ví dụ, miền hợp lệ từ 1 đến 100:

| Giá trị | Lớp tương đương | Vai trò trong kiểm thử |
|---:|---|---|
| 0 | Không hợp lệ dưới biên | Sát dưới giới hạn tối thiểu |
| 1 | Hợp lệ | Đúng giới hạn tối thiểu |
| 2 | Hợp lệ | Sát trên giới hạn tối thiểu |
| 50 | Hợp lệ | Đại diện giữa lớp |
| 99 | Hợp lệ | Sát dưới giới hạn tối đa |
| 100 | Hợp lệ | Đúng giới hạn tối đa |
| 101 | Không hợp lệ trên biên | Sát trên giới hạn tối đa |

Một giá trị đại diện ở giữa lớp có thể đủ cho kiểm tra phân lớp cơ bản, nhưng không thay thế kiểm thử biên. Lỗi so sánh lớn hơn với lớn hơn hoặc bằng thường chỉ lộ ra tại đúng ngưỡng.

Với miền không có thứ tự, không có khái niệm biên số học giữa các lựa chọn. Thay vào đó, cần kiểm tra từng lựa chọn có quy tắc riêng và các giá trị không thuộc danh sách.

## 10. Ghi nhận lớp tương đương và truy vết

Để người khác có thể hiểu và duy trì phân lớp, ghi các thông tin sau:

| Trường | Nội dung |
|---|---|
| Partition ID | Mã lớp duy nhất trong phạm vi trường và quy tắc |
| Trường dữ liệu | Tên trường hoặc thuộc tính được phân lớp |
| Quy tắc nguồn | Requirement ID, Rule ID và phiên bản |
| Miền giá trị | Khoảng, tập lựa chọn hoặc điều kiện thuộc lớp |
| Loại lớp | Hợp lệ hoặc không hợp lệ |
| Hành vi dự kiến | Cách hệ thống xử lý giá trị trong lớp |
| Giá trị đại diện | Giá trị cụ thể được chọn để kiểm tra |
| Test ID | Test case bao phủ lớp và các biên liên quan |
| Giả định / giới hạn | Điều chưa rõ hoặc phạm vi không được bao phủ |

Ví dụ ma trận truy vết:

| Partition ID | Giá trị đại diện | Test ID | Trạng thái bao phủ |
|---|---|---|---|
| EQ-AGE-01 | 17 | TC-AGE-01 | Đã có test |
| EQ-AGE-02 | 30 | TC-AGE-02 | Đã có test; cần kiểm tra biên 18 và 65 |
| EQ-AGE-03 | 66 | TC-AGE-03 | Đã có test |
| EQ-PAY-01 | Thẻ | TC-PAY-01 | Đã có test |
| EQ-PAY-02 | Chuyển khoản | TC-PAY-02 | Đã có test |
| EQ-PAY-03 | Ví điện tử | TC-PAY-03 | Đã có test |

Khi quy tắc thay đổi, cập nhật miền, điều kiện lớp, giá trị đại diện và test case liên quan. Nếu lớp bị chia hoặc gộp, giữ dấu vết lịch sử để hiểu vì sao phạm vi bao phủ thay đổi.

## 11. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Gom mọi giá trị không hợp lệ vào một lớp | Bỏ qua cách xử lý lỗi khác nhau | Tách theo nguyên nhân và kết quả nghiệp vụ |
| Xem mọi giá trị hợp lệ là cùng một lớp | Bỏ sót các lựa chọn có quy trình riêng | Chia theo hành vi, không chỉ theo tính hợp lệ |
| Dùng giá trị giữa miền thay cho kiểm tra biên | Bỏ sót lỗi tại ngưỡng | Bổ sung giá trị ngay dưới, đúng tại và ngay trên biên |
| Áp dụng thứ tự cho enum hoặc nhãn | Tạo lớp không có ý nghĩa | Phân nhóm theo loại và quy tắc xử lý |
| Không xác định toán tử biên | Không biết giá trị bằng ngưỡng được chấp nhận hay từ chối | Làm rõ toán tử nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn hoặc lớn hơn hoặc bằng trong yêu cầu |
| Không xét đơn vị và độ chính xác | Chọn sai giá trị sát biên | Ghi đơn vị nhỏ nhất và độ chính xác đầu vào |
| Chia lớp theo dữ liệu mẫu hiện có | Có thể bỏ sót miền hợp lệ chưa xuất hiện | Dựa trên đặc tả và miền giá trị được phép |
| Kiểm tra mọi tổ hợp một cách máy móc | Số test tăng mà không tăng tương ứng giá trị bao phủ | Dùng bảng quyết định và ưu tiên theo rủi ro |
| Không liên kết lớp với test | Không biết lớp nào chưa được kiểm tra | Dùng Partition ID và ma trận truy vết |

## 12. Checklist trước khi hoàn tất phân lớp

- [ ] Đã xác định trường dữ liệu và quy tắc nghiệp vụ cần kiểm tra.
- [ ] Đã xác định miền có thứ tự hay không có thứ tự.
- [ ] Các lớp phản ánh hành vi xử lý giống nhau trong cùng lớp.
- [ ] Lớp hợp lệ và không hợp lệ được phân biệt rõ.
- [ ] Các trường hợp thiếu, rỗng, sai định dạng và không được hỗ trợ được xem xét riêng.
- [ ] Miền có thứ tự đã ghi rõ khoảng, toán tử và đơn vị.
- [ ] Giá trị biên được bổ sung ở các ngưỡng quan trọng.
- [ ] Miền không có thứ tự đã xem xét từng lựa chọn có hành vi riêng.
- [ ] Các lớp không chồng lấn và bao phủ miền cần kiểm tra.
- [ ] Giá trị đại diện có lý do lựa chọn.
- [ ] Tổ hợp nhiều trường được chọn theo quy tắc và rủi ro.
- [ ] Mỗi lớp có liên kết tới test case và nguồn yêu cầu.
- [ ] Giả định và khoảng trống yêu cầu được ghi nhận để xác nhận.

## Kết luận

Miền dữ liệu có thứ tự được phân lớp chủ yếu theo ngưỡng và khoảng giá trị; miền không có thứ tự được phân lớp theo loại lựa chọn và hành vi xử lý. Cả hai đều cần dựa trên quy tắc đã xác nhận, chọn giá trị đại diện có căn cứ và tách những trường hợp tạo kết quả khác nhau. Khi kết hợp phân lớp với giá trị biên, bảng quyết định và truy vết, nhóm có thể giảm số test mà vẫn giữ được độ bao phủ có ý nghĩa.
