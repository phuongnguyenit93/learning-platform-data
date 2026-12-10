# Kiểm tra sự vắng mặt của tác dụng phụ ngoài chủ đích

Một test case không chỉ cần xác nhận hệ thống đã làm đúng điều được yêu cầu. Nó còn cần xác nhận hệ thống không gây ra những thay đổi không được phép. Một yêu cầu bị từ chối có thể trả đúng mã lỗi nhưng vẫn âm thầm tạo đơn hàng, giữ chỗ, gửi thông báo hoặc ghi một khoản thu. Một thao tác đọc dữ liệu có thể trả đúng nội dung cho người dùng hợp lệ nhưng đồng thời làm lộ dữ liệu của tài khoản khác. Nếu chỉ kiểm tra phản hồi chính, các lỗi này rất dễ lọt qua.

**Tác dụng phụ (side effect)** là thay đổi hoặc hành vi phát sinh ngoài kết quả trực tiếp mà thao tác trả về, chẳng hạn cập nhật dữ liệu, phát sự kiện, gửi thông báo, gọi dịch vụ ngoài, tạo tài nguyên hoặc thay đổi trạng thái của một đối tượng liên quan. Tác dụng phụ có thể là một phần bắt buộc của nghiệp vụ. Vấn đề cần kiểm tra là tác dụng phụ nào được chủ đích cho phép và tác dụng phụ nào phải vắng mặt.

Trong thiết kế kiểm thử, kết quả mong đợi cần mô tả cả những điều phải xảy ra và những điều không được xảy ra. Kiểm tra sự vắng mặt có chủ đích giúp xác minh tính toàn vẹn dữ liệu, tính nguyên tử, phân quyền, khả năng thử lại an toàn và độ tin cậy của các luồng lỗi. Bằng chứng phải đủ rõ để phân biệt “không có tác dụng phụ” với “chưa quan sát được tác dụng phụ”.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện tác dụng phụ trực tiếp, gián tiếp, đồng bộ và bất đồng bộ.
- Phân biệt tác dụng phụ bắt buộc với tác dụng phụ ngoài chủ đích.
- Xác định bất biến và trạng thái cần giữ nguyên khi thao tác thất bại hoặc bị từ chối.
- Viết kết quả mong đợi có cả khẳng định dương và khẳng định âm.
- Chọn nguồn quan sát phù hợp để chứng minh một tác dụng phụ không xảy ra.
- Thiết kế kiểm thử cho giao dịch, thông điệp, thông báo, tích hợp, retry và truy cập không được phép.
- Kiểm soát thời gian quan sát, dữ liệu nền và tính cô lập để tránh kết luận sai.
- Liên kết test case với yêu cầu, hợp đồng và bằng chứng thực thi.

## 1. Tác dụng phụ và kết quả mong đợi

Khi một thao tác được thực hiện, người kiểm thử thường quan sát kết quả chính qua phản hồi API, nội dung màn hình hoặc trạng thái trả về. Tuy nhiên, thao tác đó có thể ảnh hưởng đến nhiều thành phần khác.

Ví dụ, khi người học đăng ký một khóa học, hệ thống có thể:

- Tạo bản ghi ghi danh.
- Giảm số chỗ còn lại.
- Phát sự kiện ghi danh thành công.
- Gửi email xác nhận.
- Cập nhật lịch sử hoạt động.
- Gọi dịch vụ thanh toán nếu khóa học có phí.

Những thay đổi này không mặc nhiên là tác dụng phụ ngoài chủ đích. Nếu yêu cầu quy định chúng phải xảy ra, đó là một phần của kết quả mong đợi. Ngược lại, nếu người học không đủ điều kiện và yêu cầu bị từ chối, việc tạo bản ghi ghi danh hoặc giảm số chỗ là thay đổi ngoài chủ đích.

### 1.1. Phân loại tác dụng phụ

| Loại tác dụng phụ | Ví dụ | Cách quan sát thường dùng |
|---|---|---|
| Thay đổi dữ liệu | Tạo, sửa, xóa bản ghi; cập nhật số dư hoặc số chỗ | Truy vấn dữ liệu, snapshot trước/sau, API đọc trạng thái |
| Thay đổi trạng thái | Chuyển đơn hàng sang Đã xác nhận hoặc tài khoản sang Bị khóa | API trạng thái, lịch sử chuyển trạng thái, sự kiện miền |
| Tác động tài chính | Tạo khoản thu, hoàn tiền, giữ hạn mức hoặc phát sinh phí | Sổ giao dịch, mã giao dịch, đối soát với cổng thanh toán |
| Phát sự kiện hoặc thông điệp | Đẩy message vào queue, ghi event vào outbox, phát webhook | Event log, message broker, outbox hoặc consumer test |
| Giao tiếp bên ngoài | Gọi dịch vụ email, SMS, thanh toán, lưu trữ hoặc phân tích | Mock/spy, request log, nhật ký tích hợp |
| Thông báo cho người dùng | Gửi email, SMS, push notification hoặc thông báo trong ứng dụng | Hộp thư thử nghiệm, notification store, mock gateway |
| Sử dụng tài nguyên | Tạo file, phiên, khóa, tác vụ nền hoặc tài nguyên tạm | Danh sách tài nguyên, log tác vụ, trạng thái cleanup |
| Ghi nhận kiểm toán | Tạo audit log, lịch sử truy cập hoặc dấu vết thay đổi | Audit store, nhật ký bảo mật |

Audit log là tác dụng phụ theo nghĩa kỹ thuật, nhưng thường là hành vi bắt buộc. Một yêu cầu bị từ chối có thể phải tạo audit record để phục vụ bảo mật trong khi không được tạo đơn hàng hay giao dịch. Vì vậy, không thể dùng một khẳng định chung như “không có bản ghi nào được tạo”; phải xác định chính xác loại bản ghi nào được phép và loại nào bị cấm.

### 1.2. Tác dụng phụ đồng bộ và bất đồng bộ

**Tác dụng phụ đồng bộ** xảy ra trong quá trình xử lý yêu cầu và thường có thể quan sát ngay sau phản hồi, chẳng hạn một bản ghi được cập nhật trong cùng giao dịch cơ sở dữ liệu.

**Tác dụng phụ bất đồng bộ** xảy ra sau khi yêu cầu chính đã hoàn tất, chẳng hạn worker đọc message rồi gửi email, cập nhật báo cáo hoặc đồng bộ dữ liệu sang hệ thống khác. Một phản hồi API thành công hoặc thất bại không nhất thiết cho biết mọi tác động nền đã hoàn tất.

Với tác dụng phụ bất đồng bộ, cần xác định:

- Sự kiện nào kích hoạt xử lý nền.
- Thành phần nào nhận và xử lý sự kiện.
- Thời gian tối đa hoặc điều kiện hoàn tất theo hợp đồng.
- Cách xác định một tác động đã xảy ra, chưa xảy ra hay đang chờ.
- Cách xử lý khi thông điệp lặp, đến trễ hoặc được thử lại.

Không kết luận tác dụng phụ vắng mặt chỉ vì kiểm tra ngay sau phản hồi mà chưa đến thời điểm xử lý theo thiết kế.

## 2. Xác định điều gì phải xảy ra và điều gì phải vắng mặt

Trước khi viết test case, hãy chuyển yêu cầu thành hai nhóm kết quả:

1. **Khẳng định dương (positive assertion):** điều hệ thống phải thực hiện hoặc trả về.
2. **Khẳng định âm (negative assertion):** điều hệ thống không được thực hiện hoặc không được thay đổi.

Ví dụ, khi người học không đủ điều kiện đăng ký khóa học:

| Nhóm | Kết quả mong đợi |
|---|---|
| Phải xảy ra | API trả lỗi phù hợp và giải thích điều kiện chưa đạt |
| Phải xảy ra | Ghi nhận audit event về lần đăng ký bị từ chối nếu chính sách yêu cầu |
| Phải vắng mặt | Không tạo bản ghi ghi danh |
| Phải vắng mặt | Không giảm số chỗ còn lại |
| Phải vắng mặt | Không phát sự kiện EnrollmentCreated |
| Phải vắng mặt | Không gửi email xác nhận ghi danh |
| Phải vắng mặt | Không tạo khoản thu hoặc yêu cầu thanh toán |

Một kết quả mong đợi đầy đủ cần chỉ rõ đối tượng, phạm vi, thời điểm và điều kiện. “Không gửi email” còn mơ hồ nếu hệ thống có thể gửi email từ worker sau vài giây. Có thể diễn đạt rõ hơn: “Trong thời gian xử lý được quy định cho yêu cầu bị từ chối, không có thông điệp xác nhận ghi danh mang mã tương quan của yêu cầu trong notification store hoặc hộp thư thử nghiệm.”

### 2.1. Xác định bất biến cần giữ nguyên

**Bất biến (invariant)** là điều kiện phải luôn đúng trong phạm vi đã xác định, kể cả khi thao tác thất bại. Ví dụ:

- Tổng số ghi danh đã xác nhận không vượt quá sức chứa.
- Số dư không đổi khi giao dịch thanh toán bị từ chối trước khi thu tiền.
- Một mã giao dịch chỉ tạo tối đa một khoản thu được ghi nhận.
- Người dùng không thể thay đổi dữ liệu ngoài quyền sở hữu.
- Đơn hàng bị từ chối không có trạng thái Đã xác nhận.
- Một yêu cầu lỗi không để lại tài nguyên tạm chưa được giải phóng nếu hợp đồng yêu cầu cleanup.

Bất biến cần có phạm vi rõ. Ví dụ, “số dư không đổi” phải chỉ ra tài khoản nào, loại số dư nào, thời điểm so sánh và có cho phép phí xử lý hay không. Nếu nghiệp vụ yêu cầu ghi audit log hoặc tăng bộ đếm số lần thử, các thay đổi đó có thể được phép dù dữ liệu nghiệp vụ chính phải giữ nguyên.

### 2.2. Tách thay đổi được phép khỏi thay đổi bị cấm

Một bảng kiểm kê giúp tránh bỏ sót:

| Đối tượng hoặc kênh | Khi thao tác thành công | Khi thao tác bị từ chối hoặc thất bại |
|---|---|---|
| Bản ghi nghiệp vụ chính | Tạo hoặc cập nhật theo yêu cầu | Không tạo hoặc không đổi theo hợp đồng |
| Dữ liệu liên quan | Cập nhật nhất quán nếu được quy định | Giữ nguyên hoặc rollback nếu yêu cầu |
| Sự kiện miền | Phát sự kiện thành công phù hợp | Không phát sự kiện thành công; có thể phát sự kiện từ chối nếu quy định |
| Thông báo người dùng | Gửi thông báo đúng loại | Không gửi thông báo xác nhận; có thể gửi thông báo lỗi nếu được yêu cầu |
| Giao dịch tài chính | Ghi nhận đúng số tiền và trạng thái | Không thu tiền hoặc hoàn tiền ngoài quy định |
| Audit log | Ghi hành động và tác nhân | Có thể ghi lần từ chối hoặc truy cập bị chặn |
| Tài nguyên tạm | Được giữ hoặc giải phóng theo vòng đời | Được dọn dẹp nếu thao tác không hoàn tất |

Không giả định mọi hệ thống đều có cùng chính sách. Hãy dùng yêu cầu, đặc tả, hợp đồng API, hợp đồng sự kiện và quy tắc dữ liệu làm căn cứ. Nếu nguồn chưa xác định thay đổi nào được phép, ghi câu hỏi cần xác nhận trước khi dùng nó làm oracle.

## 3. Quy trình thiết kế kiểm tra sự vắng mặt

Thực hiện theo các bước sau để biến một quy tắc thành test case có thể chứng minh:

1. **Xác định hành động được kiểm tra.** Nêu rõ thao tác, tác nhân, đối tượng và điều kiện kích hoạt.
2. **Đọc hợp đồng và quy tắc nghiệp vụ.** Xác định kết quả trực tiếp, tác dụng phụ bắt buộc và tác dụng phụ bị cấm.
3. **Liệt kê đối tượng có thể bị ảnh hưởng.** Xem dữ liệu chính, dữ liệu liên quan, trạng thái, giao dịch, sự kiện, thông báo, dịch vụ ngoài và tài nguyên.
4. **Chọn bất biến.** Ghi rõ giá trị hoặc trạng thái nào phải giữ nguyên, cùng phạm vi và thời điểm so sánh.
5. **Thiết lập trạng thái ban đầu.** Tạo dữ liệu sạch, ghi nhận snapshot hoặc giá trị baseline và dùng mã tương quan riêng cho lần thực thi.
6. **Kích hoạt tình huống.** Thực hiện thao tác thành công, bị từ chối, timeout, retry hoặc lỗi theo kịch bản.
7. **Quan sát mọi kênh liên quan.** Kiểm tra phản hồi, dữ liệu, sự kiện, message, thông báo, giao tiếp ngoài và audit log theo chính sách.
8. **Đợi đúng điều kiện quan sát.** Với xử lý bất đồng bộ, chờ đến khi hoàn tất hoặc đến giới hạn thời gian đã định; không dùng một khoảng chờ tùy tiện để kết luận.
9. **Đối chiếu với kết quả mong đợi.** Xác nhận tác dụng phụ phải xảy ra, tác dụng phụ phải vắng mặt và bất biến vẫn đúng.
10. **Lưu bằng chứng và dọn dữ liệu thử.** Ghi mã tương quan, thời điểm, snapshot, log và kết quả; cleanup không được làm mất bằng chứng cần thiết.

Một test case tốt cần có cả bước chuẩn bị và cách quan sát. Nếu không có quyền truy cập nguồn dữ liệu hoặc kênh tích hợp cần thiết, hãy ghi rõ giới hạn kiểm chứng thay vì khẳng định rằng không có tác dụng phụ.

## 4. Ví dụ xuyên suốt: từ chối ghi danh khi khóa học đã đủ chỗ

Giả sử một khóa học có sức chứa tối đa 30 người. Khi đủ 30 người đã ghi danh, yêu cầu mới phải bị từ chối. Hợp đồng minh họa quy định:

- **ENR-01:** API trả mã lỗi CAPACITY_REACHED khi không còn chỗ.
- **ENR-02:** Yêu cầu bị từ chối không tạo bản ghi ghi danh và không làm giảm số chỗ.
- **ENR-03:** Chỉ yêu cầu ghi danh thành công mới phát sự kiện EnrollmentCreated và gửi email xác nhận.
- **ENR-04:** Mọi lần thử ghi danh, kể cả bị từ chối, đều tạo audit record gồm tác nhân, khóa học, thời điểm và kết quả.

### 4.1. Xác định trạng thái ban đầu

Thiết lập khóa học có sức chứa 30 và 30 người học đã ghi danh. Chọn người học thứ 31 chưa có bản ghi ghi danh trong khóa học. Ghi lại:

- Sức chứa tối đa: 30.
- Số bản ghi ghi danh trước thao tác: 30.
- Số chỗ còn lại trước thao tác: 0.
- Trạng thái ghi danh của người học thử: chưa ghi danh.
- Số sự kiện EnrollmentCreated liên quan đến mã tương quan thử nghiệm: 0.
- Số email xác nhận liên quan đến mã tương quan thử nghiệm: 0.
- Số audit record liên quan đến lần thử mới: 0.

Baseline giúp phân biệt dữ liệu có sẵn từ trước với dữ liệu phát sinh do test. Không nên chỉ đếm tổng số email hoặc sự kiện trong môi trường dùng chung vì dữ liệu của các test khác có thể làm kết quả sai lệch.

### 4.2. Kết quả mong đợi

| Thành phần quan sát | Kết quả mong đợi sau thao tác |
|---|---|
| Phản hồi API | Trả CAPACITY_REACHED |
| Bản ghi ghi danh của người học thử | Không tồn tại |
| Tổng số ghi danh | Vẫn bằng 30 |
| Số chỗ còn lại | Vẫn bằng 0 |
| Sự kiện EnrollmentCreated | Không phát sinh cho yêu cầu bị từ chối |
| Email xác nhận ghi danh | Không gửi cho người học thử |
| Audit record | Có đúng một bản ghi từ chối với thông tin theo ENR-04 |
| Trạng thái khóa học | Vẫn ở trạng thái cho phép ghi danh hoặc trạng thái ban đầu theo dữ liệu thử |

Điểm cần chú ý: audit record phải xuất hiện, trong khi sự kiện thành công và email xác nhận phải vắng mặt. Nếu chỉ kiểm tra “không có bản ghi mới”, test case sẽ báo sai vì audit record là tác dụng phụ được yêu cầu.

### 4.3. Mô tả test case

| Trường | Nội dung |
|---|---|
| Mã | TC-ENR-NEG-001 |
| Mục tiêu | Xác minh yêu cầu ghi danh bị từ chối không tạo tác dụng phụ thành công |
| Tiền điều kiện | Khóa học có sức chứa 30; đã có đủ 30 ghi danh; người học thử chưa ghi danh |
| Dữ liệu | course_id và learner_id dành riêng cho test; correlation_id duy nhất |
| Bước thực hiện | Gửi yêu cầu ghi danh với người học thử; lưu phản hồi và correlation_id |
| Kết quả dương | API trả CAPACITY_REACHED; audit record ghi nhận lần thử bị từ chối |
| Kết quả âm | Không có enrollment mới, không thay đổi số chỗ, không có EnrollmentCreated và không có email xác nhận |
| Bằng chứng | Phản hồi API, snapshot dữ liệu trước/sau, event log, notification store và audit record |
| Truy vết | ENR-01, ENR-02, ENR-03, ENR-04 |

Test case này có thể được mở rộng bằng cách gửi hai yêu cầu đồng thời khi chỉ còn một chỗ. Khi đó, phải xác minh chỉ một yêu cầu được ghi danh, yêu cầu còn lại bị từ chối, tổng số ghi danh không vượt 30 và chỉ có một sự kiện thành công tương ứng.

## 5. Chọn oracle để chứng minh sự vắng mặt

Kiểm tra sự vắng mặt khó hơn kiểm tra sự hiện diện. Nếu một bản ghi tồn tại, có thể truy vấn và tìm thấy nó. Nếu không tìm thấy bản ghi, vẫn cần chắc chắn rằng đã truy vấn đúng nơi, đúng mã, đúng khoảng thời gian và sau khi xử lý đã hoàn tất.

### 5.1. Nguồn quan sát

| Nguồn quan sát | Có thể chứng minh | Giới hạn cần lưu ý |
|---|---|---|
| Phản hồi API | Mã lỗi, trạng thái và dữ liệu trả về | Không chứng minh không có thay đổi phía sau |
| Snapshot hoặc truy vấn dữ liệu | Bản ghi, trường và quan hệ dữ liệu có hoặc không có | Cần đúng database, transaction đã commit và bộ lọc |
| Event store hoặc outbox | Sự kiện đã được ghi hoặc không được ghi trong phạm vi quan sát | Sự kiện có thể được phát qua broker khác hoặc chưa được chuyển tiếp |
| Message broker hoặc consumer test | Message được gửi, nhận, xử lý hoặc không xử lý | Cần xét retry, dead-letter queue và thời gian lưu |
| Mock/spy của dịch vụ ngoài | Số lần gọi, tham số và thứ tự gọi trong test | Chỉ chứng minh tương tác trong phạm vi mock, không chứng minh hệ thống thật không nhận request khác |
| Notification store hoặc hộp thư thử nghiệm | Thông báo có hoặc không được tạo/gửi | Cần chờ xử lý nền và xác định đúng người nhận, loại thông báo |
| Audit log | Hành động và tác nhân được ghi nhận | Audit log có thể được ghi ở một pipeline riêng và đến trễ |
| Metrics và tracing | Số lần gọi, lỗi, thời gian và đường đi qua thành phần | Thiếu telemetry không đồng nghĩa hành vi không xảy ra |

Hãy ưu tiên oracle gần với hợp đồng và tác dụng phụ cần xác minh. Nếu yêu cầu cấm gọi cổng thanh toán, kiểm tra mock/spy của client thanh toán trong kiểm thử tích hợp có thể phù hợp. Nếu cần chứng minh không có khoản thu thực tế, phải kiểm tra sổ giao dịch hoặc môi trường cổng thanh toán thử nghiệm theo cách được hỗ trợ.

### 5.2. So sánh trạng thái trước và sau

Với dữ liệu có thể truy vấn, hãy lưu baseline trước khi thao tác và so sánh sau đó. Ví dụ:

| Thuộc tính | Trước | Sau kỳ vọng | Cách kết luận |
|---|---:|---:|---|
| Số ghi danh | 30 | 30 | Không tăng |
| Số chỗ còn lại | 0 | 0 | Không giảm |
| Bản ghi của learner thử | 0 | 0 | Không tạo |
| Sự kiện thành công theo correlation_id | 0 | 0 | Không phát |
| Audit record từ chối theo correlation_id | 0 | 1 | Có đúng một lần ghi |

Đối với tập dữ liệu lớn, có thể so sánh các trường và bản ghi thuộc phạm vi thay vì dump toàn bộ database. Cần xác định rõ những trường có thể thay đổi hợp lệ như updated_at, audit timestamp hoặc bộ đếm retry. Nếu so sánh toàn bộ đối tượng mà không loại trừ trường hệ thống hợp lệ, test có thể thất bại giả.

### 5.3. Phạm vi quan sát và thời điểm kết luận

Một khẳng định âm phải có giới hạn quan sát. Ví dụ:

- Không có bản ghi giao dịch mới cho mã yêu cầu trong database sau khi transaction kết thúc.
- Không có message xác nhận trong outbox hoặc broker sau khi publisher hoàn tất.
- Không có email xác nhận trong notification store sau khi pipeline thông báo xử lý xong.
- Không có request đến dịch vụ thanh toán trong suốt lần thực thi được trace theo correlation_id.

Nếu xử lý nền có SLA, hãy dùng thời điểm hoàn tất hoặc giới hạn thời gian theo hợp đồng. Nếu hệ thống dùng eventual consistency, cần chờ điều kiện đồng bộ đã được định nghĩa, ví dụ consumer offset đã vượt qua message hoặc trạng thái xử lý đã đạt terminal state. Chỉ dùng một khoảng sleep cố định mà không có điều kiện quan sát có thể gây flaky test.

## 6. Tác dụng phụ trong các tình huống lỗi và thử lại

Nhiều lỗi tác dụng phụ xuất hiện khi hệ thống thất bại giữa chừng hoặc xử lý lại một yêu cầu. Cần thiết kế test riêng cho các tình huống này.

### 6.1. Thao tác bị từ chối trước khi bắt đầu

Nếu đầu vào không hợp lệ hoặc người dùng không có quyền, hệ thống thường phải từ chối trước khi tạo thay đổi nghiệp vụ. Kiểm tra:

- Không tạo hoặc sửa đối tượng nghiệp vụ.
- Không phát sự kiện thành công.
- Không gửi thông báo thành công.
- Không gọi dịch vụ ngoài nếu hợp đồng quy định phải kiểm tra trước.
- Có thể ghi audit log hoặc log bảo mật theo chính sách.

Ví dụ, người học không có quyền xem báo cáo của người khác có thể nhận 403; hệ thống không được trả dữ liệu, tạo file export hoặc ghi một lượt tải thành công. Nếu chính sách yêu cầu ghi audit về truy cập bị từ chối, audit record vẫn phải có.

### 6.2. Lỗi xảy ra giữa giao dịch

Một thao tác có thể cập nhật nhiều bản ghi. Nếu một bước thất bại, hệ thống có thể phải rollback toàn bộ thay đổi để giữ tính nguyên tử.

Ví dụ, ghi danh có thu phí gồm tạo enrollment, giữ chỗ và tạo yêu cầu thanh toán. Nếu bước giữ chỗ thất bại, cần xác định hợp đồng yêu cầu rollback enrollment và không tạo khoản thu hay không. Test case nên chủ động gây lỗi ở từng điểm có thể thất bại và kiểm tra trạng thái cuối của tất cả đối tượng liên quan.

Không mặc định mọi hệ thống phân tán đều có một transaction ACID xuyên dịch vụ. Có thể hệ thống dùng saga hoặc quy trình bù trừ. Khi đó, kết quả mong đợi có thể là một chuỗi trạng thái trung gian rồi hoàn tác, hoàn tiền hoặc giải phóng tài nguyên. Test cần kiểm tra kết quả cuối và các hành động bù trừ được quy định.

### 6.3. Timeout và retry

Timeout không chứng minh thao tác phía nhận chưa xảy ra. Dịch vụ đích có thể đã xử lý xong nhưng phản hồi bị mất. Khi bên gọi thử lại, hệ thống phải tuân theo hợp đồng về idempotency hoặc mã yêu cầu duy nhất.

Các kiểm tra điển hình:

- Gửi cùng yêu cầu với cùng idempotency key nhiều lần.
- Giả lập timeout sau khi dịch vụ đích đã xử lý.
- Thử lại sau khi phản hồi bị mất.
- Gửi lại callback hoặc message giống hệt.
- Gửi hai yêu cầu đồng thời với cùng mã nghiệp vụ nếu hợp đồng có quy định.

Kết quả mong đợi có thể là chỉ một giao dịch nghiệp vụ được tạo, các lần gọi sau nhận lại kết quả trước đó, không có thông báo trùng và không phát sinh khoản thu hoặc giữ chỗ lặp. Nếu hệ thống được phép ghi log mỗi lần retry, hãy phân biệt log kỹ thuật với giao dịch nghiệp vụ.

### 6.4. Hủy hoặc bù trừ

Một thao tác có thể thành công một phần rồi bị hủy. Khi đó, kiểm thử cần phân biệt:

- Hành động đã xảy ra và phải được giữ lại.
- Hành động đã xảy ra nhưng phải được bù trừ.
- Hành động chưa xảy ra và phải tiếp tục vắng mặt.
- Dấu vết kiểm toán phải được lưu để giải thích quá trình.

Ví dụ, khi ghi danh đã giữ chỗ nhưng thanh toán thất bại, hệ thống có thể chuyển ghi danh sang Thanh toán thất bại và giải phóng chỗ. Bản ghi lịch sử vẫn có thể tồn tại để kiểm toán; điều cần vắng mặt là trạng thái ghi danh đang hoạt động hoặc khoản thu thành công. Không nên dùng tiêu chí “không còn bản ghi nào” nếu thiết kế yêu cầu lưu lịch sử.

## 7. Tác dụng phụ và quyền truy cập

Với kiểm thử bảo mật, tác dụng phụ ngoài chủ đích có thể là rò rỉ dữ liệu hoặc thay đổi tài nguyên mà người dùng không có quyền. Kết quả mong đợi cần bao gồm cả việc từ chối hành động lẫn việc không làm lộ hoặc thay đổi dữ liệu.

Ví dụ, người học A thử truy cập tài liệu riêng của người học B:

| Hạng mục | Kết quả mong đợi |
|---|---|
| Phản hồi | 403 hoặc 404 theo chính sách công bố tài nguyên |
| Nội dung trả về | Không chứa nội dung, tên file hoặc metadata nhạy cảm của B |
| Dữ liệu của B | Không bị sửa, xóa hoặc thay đổi quyền |
| Tài nguyên export | Không tạo file hoặc link tải cho A |
| Sự kiện truy cập thành công | Không phát |
| Audit bảo mật | Có thể ghi nhận truy cập bị từ chối theo chính sách |

Kiểm tra nhiều kênh truy cập, không chỉ màn hình. Nếu API trả lỗi nhưng file đã được tạo ở storage hoặc link tải đã được phát, hệ thống vẫn có lỗi. Với tài nguyên có thể truy cập qua URL trực tiếp, cần xác minh quyền ở điểm tải tài nguyên.

## 8. Tránh kết luận sai khi kiểm tra sự vắng mặt

Các khẳng định âm dễ tạo ra kết quả không ổn định nếu dữ liệu nền, thời gian hoặc phạm vi quan sát không được kiểm soát.

### 8.1. Dữ liệu thử phải cô lập

Dùng định danh riêng cho người dùng, đơn hàng, khóa học, giao dịch và mã tương quan. Nếu dùng chung dữ liệu giữa các test, một test khác có thể tạo bản ghi hoặc thông điệp cùng loại khiến khẳng định âm thất bại. Ngược lại, cleanup quá sớm có thể xóa dấu vết mà test cần tìm.

Ưu tiên:

- Tạo fixture dành riêng cho test.
- Gắn correlation_id hoặc test_run_id vào yêu cầu và dữ liệu có hỗ trợ.
- Lọc theo đúng người dùng, đối tượng, loại hành động và khoảng thời gian.
- Chụp baseline ngay trước thao tác.
- Dọn dữ liệu sau khi đã lưu bằng chứng.

### 8.2. Tránh khẳng định âm quá rộng

Không nên kiểm tra “không có email nào được gửi trong hệ thống” khi môi trường có nhiều test và người dùng khác. Hãy kiểm tra “không có email loại EnrollmentConfirmation cho learner_id và correlation_id của lần thử này”.

Không nên kiểm tra “database không thay đổi” nếu hệ thống được phép ghi audit log, cập nhật thời điểm truy cập hoặc tăng bộ đếm retry. Hãy liệt kê trường và bảng cần giữ nguyên, cùng các thay đổi được phép.

### 8.3. Phân biệt không xảy ra với chưa xảy ra

Với tác dụng phụ bất đồng bộ, trạng thái “chưa thấy” có thể có nghĩa:

- Sự kiện chưa được phát.
- Sự kiện đã phát nhưng chưa được consumer xử lý.
- Consumer đang retry.
- Dữ liệu đã được ghi nhưng chưa hiển thị do eventual consistency.
- Test đang truy vấn sai nơi hoặc sai khóa.

Chỉ kết luận “không xảy ra” khi đã kiểm tra đúng nguồn và điều kiện hoàn tất theo hợp đồng. Nếu hết thời gian quan sát mà chưa thể xác định, kết quả nên là bị chặn hoặc không xác định, kèm bằng chứng và giới hạn, thay vì tự động PASS.

### 8.4. Không phụ thuộc quá mức vào chi tiết nội bộ

Kiểm tra tác dụng phụ cần đủ sâu để chứng minh hành vi, nhưng không nên gắn test với một chi tiết triển khai không được cam kết. Nếu hợp đồng chỉ yêu cầu không tạo giao dịch, test có thể kiểm tra sổ giao dịch hoặc API đọc trạng thái; không nhất thiết phải phụ thuộc vào tên bảng nội bộ nếu cấu trúc lưu trữ có thể thay đổi.

Mock và spy hữu ích để kiểm tra tương tác, nhưng không thay thế bằng chứng ở hệ thống thật khi mục tiêu là xác minh toàn bộ luồng tích hợp. Chọn mức quan sát phù hợp với rủi ro và hợp đồng.

## 9. Mẫu mô tả kết quả mong đợi có khẳng định âm

Có thể dùng mẫu sau khi viết test case:

**Sau khi [tác nhân] thực hiện [hành động] trong điều kiện [tiền điều kiện], hệ thống phải [kết quả trực tiếp]. Hệ thống phải tạo/cập nhật [tác dụng phụ được phép]. Hệ thống không được tạo/cập nhật/phát/gửi [tác dụng phụ bị cấm]. Các bất biến [danh sách] phải giữ nguyên. Xác minh qua [nguồn quan sát] trong [điều kiện hoặc thời hạn quan sát].**

Ví dụ:

“Sau khi người học gửi yêu cầu ghi danh vào khóa học đã đủ chỗ, API phải trả CAPACITY_REACHED. Hệ thống phải ghi audit record về lần thử bị từ chối. Hệ thống không được tạo enrollment, phát EnrollmentCreated, gửi email xác nhận hoặc tạo yêu cầu thanh toán. Tổng số ghi danh và số chỗ còn lại phải giữ nguyên. Xác minh bằng phản hồi API, snapshot dữ liệu, event log, notification store và audit record theo correlation_id sau khi xử lý hoàn tất.”

### 9.1. Checklist cho một test case

- [ ] Đã xác định hành động và điều kiện kích hoạt.
- [ ] Đã liệt kê tác dụng phụ được phép.
- [ ] Đã liệt kê tác dụng phụ bị cấm.
- [ ] Đã xác định bất biến và phạm vi dữ liệu phải giữ nguyên.
- [ ] Đã thiết lập baseline và định danh riêng cho lần chạy.
- [ ] Đã chọn oracle cho từng kênh có thể bị ảnh hưởng.
- [ ] Đã xác định điều kiện hoàn tất hoặc thời gian quan sát cho xử lý bất đồng bộ.
- [ ] Đã kiểm tra retry, timeout hoặc xử lý lặp khi liên quan.
- [ ] Đã phân biệt audit/log hợp lệ với thay đổi nghiệp vụ không được phép.
- [ ] Đã lưu bằng chứng đủ để người khác tái kiểm tra kết luận.

## 10. Truy vết và báo cáo kết quả

Khẳng định âm cần được truy vết như các kết quả mong đợi khác. Một ma trận có thể liên kết yêu cầu, tác dụng phụ và bằng chứng:

| Mã nguồn | Quy tắc | Tác dụng phụ phải vắng mặt | Tác dụng phụ được phép | Test case / bằng chứng |
|---|---|---|---|---|
| ENR-02 | Từ chối khi đủ chỗ | Không tạo enrollment, không giảm chỗ | Không có thay đổi nghiệp vụ | TC-ENR-NEG-001; snapshot trước/sau |
| ENR-03 | Chỉ thành công mới phát sự kiện | Không có EnrollmentCreated, không gửi email xác nhận | Không có thông báo thành công | TC-ENR-NEG-001; event log và notification store |
| ENR-04 | Ghi nhận mọi lần thử | Không áp dụng | Có audit record từ chối | TC-ENR-NEG-001; audit record theo correlation_id |

Khi một yêu cầu thay đổi, ví dụ quy định gửi email thông báo cả khi ghi danh bị từ chối, cần cập nhật danh sách tác dụng phụ được phép, kết quả mong đợi, test case và ma trận truy vết. Không giữ lại khẳng định âm cũ nếu chính sách mới đã cho phép hành vi đó.

Trong báo cáo thực thi, nên ghi riêng:

- Khẳng định dương đạt hoặc không đạt.
- Khẳng định âm đạt hoặc không đạt.
- Kênh quan sát đã kiểm tra.
- Thời điểm và điều kiện kết thúc quan sát.
- Bằng chứng, mã tương quan và phạm vi dữ liệu.
- Giới hạn quan sát hoặc phụ thuộc chưa sẵn sàng.

Một test case chỉ đạt khi tất cả khẳng định bắt buộc đều đạt. Nếu API trả đúng mã lỗi nhưng vẫn tạo giao dịch, test case phải FAIL. Nếu không quan sát được queue vì môi trường không cung cấp quyền, kết quả không thể được xem là PASS cho khẳng định về message.

## Kết luận

Kiểm tra sự vắng mặt của tác dụng phụ ngoài chủ đích giúp phát hiện những lỗi không thể nhìn thấy chỉ từ phản hồi chính của một thao tác. Muốn có kết luận đáng tin cậy, người thiết kế phải phân biệt tác dụng phụ được phép và bị cấm, xác định bất biến, thiết lập baseline, chọn oracle cho từng kênh và quan sát đến đúng thời điểm xử lý hoàn tất. Khi kết quả mong đợi bao gồm cả điều phải xảy ra và điều phải vắng mặt, test case sẽ bảo vệ tốt hơn dữ liệu, giao dịch, quyền truy cập và trải nghiệm người dùng.
