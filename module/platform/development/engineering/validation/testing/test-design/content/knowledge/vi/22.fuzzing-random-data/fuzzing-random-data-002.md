# Chọn đầu vào mục tiêu và tín hiệu nhận diện lỗi

Trong **VALIDATION_TESTING_TEST_DESIGN**, fuzzing và kiểm thử dữ liệu ngẫu nhiên giúp khám phá các lỗi khó tìm bằng một số ít test case viết thủ công. Tuy nhiên, tạo thật nhiều dữ liệu bất kỳ không bảo đảm tìm được lỗi có giá trị. Người thiết kế cần chọn đúng bề mặt đầu vào, tạo dữ liệu có khả năng đi sâu vào phần xử lý quan trọng và xác định trước tín hiệu nào cho thấy hệ thống đã vi phạm yêu cầu.

Đầu vào mục tiêu là dữ liệu hoặc chuỗi thao tác được chọn để kích hoạt một vùng xử lý cụ thể. Tín hiệu nhận diện lỗi là bằng chứng có thể quan sát cho thấy hệ thống đã hỏng, xử lý sai hoặc vi phạm bất biến. Một phản hồi từ chối hợp lệ với dữ liệu sai cú pháp không phải là lỗi; ngược lại, một payload được chấp nhận nhưng làm sai số dư, tạo bản ghi trùng hoặc khiến dịch vụ treo có thể là lỗi dù không có crash.

Sau bài học, người học có thể:

- Chọn mục tiêu fuzzing theo bề mặt đầu vào, độ phức tạp và rủi ro.
- Phân biệt dữ liệu hợp lệ, dữ liệu gần hợp lệ và dữ liệu sai có chủ đích.
- Chọn seed corpus, mutation và generation phù hợp với định dạng.
- Thiết kế harness có giới hạn thời gian, tài nguyên và trạng thái.
- Xác định crash, timeout, sanitizer, assertion, bất biến và sai lệch kết quả là tín hiệu lỗi.
- Phân biệt lỗi thực với phản hồi từ chối dự kiến và nhiễu môi trường.
- Tái lập, phân loại, thu nhỏ và lưu đầu vào gây lỗi.
- Liên kết phát hiện fuzzing với yêu cầu, rủi ro, defect và regression test.

## 1. Fuzzing và kiểm thử dữ liệu ngẫu nhiên

Fuzzing là kỹ thuật đưa nhiều đầu vào khác nhau vào một mục tiêu để khám phá lỗi mà người thiết kế chưa biết trước. Đầu vào có thể được tạo ngẫu nhiên, biến đổi từ dữ liệu mẫu hoặc sinh theo cấu trúc và ràng buộc.

Kiểm thử dữ liệu ngẫu nhiên là khái niệm rộng hơn: dữ liệu được chọn ngẫu nhiên để thử hành vi. Fuzzing thường có mục tiêu khám phá lỗi ở parser, bộ xử lý dữ liệu, API, giao thức, thuật toán hoặc trạng thái hệ thống. Một chiến dịch fuzzing tốt có mục tiêu, harness, oracle, giới hạn chạy và quy trình xử lý phát hiện.

### Các kiểu fuzzing thường gặp

| Kiểu | Cách tạo đầu vào | Phù hợp khi |
|---|---|---|
| Mutation-based | Lấy dữ liệu mẫu rồi thay đổi một phần | Đã có payload hoặc file mẫu hữu ích |
| Generation-based | Sinh dữ liệu mới theo grammar, schema hoặc mô hình | Định dạng và cấu trúc có thể mô tả |
| Coverage-guided | Dùng phản hồi độ bao phủ để ưu tiên đầu vào mở ra đường chạy mới | Có thể đo coverage của mục tiêu |
| Black-box | Chỉ quan sát đầu vào và đầu ra bên ngoài | Không có instrument hoặc mã nguồn |
| Structure-aware | Hiểu cấu trúc dữ liệu khi sửa hoặc sinh | JSON, XML, giao thức, AST hoặc thông điệp lồng nhau |
| Stateful/protocol | Sinh chuỗi thông điệp hoặc thao tác theo trạng thái | API phiên, giao thức, quy trình nhiều bước |

Các kiểu này có thể kết hợp. Ví dụ, dùng payload JSON hợp lệ làm seed, mutation một số trường, rồi dùng coverage feedback để ưu tiên biến thể dẫn tới nhánh xử lý mới.

### Fuzzing không chỉ tìm crash

Crash là tín hiệu rõ, nhưng không phải lỗi nào cũng làm tiến trình dừng. Fuzzing có thể phát hiện:

- Kết quả tính toán sai.
- Dữ liệu bị mất hoặc bị nhân đôi.
- Vi phạm bất biến.
- Sai lệch giữa hai cách xử lý cùng đầu vào.
- Quyền truy cập được cấp sai.
- Timeout, vòng lặp hoặc tiêu thụ tài nguyên bất thường.
- Trạng thái không hợp lệ sau chuỗi thao tác.

Vì vậy, cần xác định oracle và tín hiệu trước khi chạy.

## 2. Chọn mục tiêu fuzzing

Mục tiêu (target) là thành phần hoặc đường xử lý nhận đầu vào và có thể quan sát được kết quả. Chọn mục tiêu đúng giúp chiến dịch tập trung vào khu vực có rủi ro và có thể kiểm tra.

### Các bề mặt đầu vào phổ biến

- API nhận JSON, XML, form hoặc multipart.
- Parser file như CSV, PDF, ảnh, tài liệu hoặc archive.
- Bộ giải mã, serializer và bộ chuyển đổi định dạng.
- Bộ xác thực schema, biểu thức hoặc ngôn ngữ truy vấn.
- Bộ xử lý thông điệp và hàng đợi.
- Giao thức mạng hoặc luồng byte.
- Hàm tính toán có miền dữ liệu rộng.
- Bộ lọc, tìm kiếm, sắp xếp và phân trang.
- Quy trình nhận lệnh có trạng thái như thanh toán, đặt hàng hoặc nhập dữ liệu.

### Tiêu chí chọn mục tiêu

Đánh giá mỗi ứng viên theo các yếu tố:

| Tiêu chí | Câu hỏi |
|---|---|
| Mức phơi nhiễm | Thành phần có nhận dữ liệu từ người dùng, hệ thống ngoài hoặc tệp tải lên không? |
| Độ phức tạp | Parser, cấu trúc lồng nhau, bộ chuyển đổi hoặc logic có nhiều nhánh không? |
| Tác động | Lỗi có thể làm mất dữ liệu, sai tiền, lộ thông tin hoặc gián đoạn dịch vụ không? |
| Lịch sử lỗi | Thành phần từng có crash, timeout, lỗi biên hoặc lỗi dữ liệu không? |
| Tần suất thay đổi | Gần đây có sửa schema, parser, thư viện hoặc hợp đồng không? |
| Khả năng quan sát | Có thể thu thập kết quả, log, trạng thái và tài nguyên không? |
| Khả năng tái lập | Có thể chạy trong môi trường kiểm soát và khởi tạo trạng thái ổn định không? |

Mục tiêu có đầu vào phong phú nhưng không có oracle đáng tin cậy có thể tạo nhiều phát hiện khó phân loại. Mục tiêu dễ quan sát nhưng ít rủi ro có thể không đáng ưu tiên. Cân bằng giữa rủi ro, khả năng khám phá và khả năng xác minh.

### Chọn phạm vi vừa đủ

Không nên fuzz toàn bộ hệ thống nếu chưa có cách kiểm soát phụ thuộc. Có thể bắt đầu ở một hàm parser hoặc API cụ thể, sau đó mở rộng sang luồng tích hợp khi harness đã ổn định.

Ví dụ:

- Mục tiêu hẹp: hàm parse ngày giờ nhận chuỗi.
- Mục tiêu trung gian: endpoint tạo đơn nhận payload JSON.
- Mục tiêu rộng: chuỗi sự kiện đặt hàng, thanh toán, giữ hàng và hủy.

Mục tiêu càng rộng thì càng cần quản lý trạng thái, dữ liệu nền và thời gian chạy.

## 3. Chọn loại đầu vào cần fuzz

Đầu vào cần phù hợp với mục tiêu và loại lỗi muốn tìm. Không phải mọi byte ngẫu nhiên đều có giá trị như nhau.

### Đầu vào có cấu trúc

Ví dụ:

- JSON có object, array, trường bắt buộc và trường tùy chọn.
- XML có phần tử, thuộc tính, namespace và lồng nhau.
- CSV có hàng, cột, dấu phân cách và ký tự trích dẫn.
- File có header, metadata, block dữ liệu và phần kết thúc.
- Thông điệp giao thức có version, length, type và payload.

Với dữ liệu có cấu trúc, nên dùng generator hoặc mutation hiểu định dạng để giữ đủ cấu trúc cho mục tiêu xử lý sâu hơn.

### Đầu vào gần hợp lệ

Đầu vào gần hợp lệ (near-valid) có cấu trúc phần lớn đúng nhưng chứa một điểm sai có chủ đích:

- Thiếu một trường bắt buộc.
- Sai kiểu ở một trường lồng.
- Độ dài khai báo khác độ dài thực.
- Giá trị enum không hỗ trợ.
- Một phần tử lặp vượt giới hạn.
- Một trường hợp lệ riêng lẻ nhưng vi phạm quan hệ với trường khác.

Near-valid thường hữu ích vì nó đi qua parser và nhiều bước xác thực trước khi chạm tới nhánh có thể lỗi.

### Đầu vào sai hoàn toàn

Ví dụ:

- Byte ngẫu nhiên.
- File rỗng hoặc bị cắt.
- JSON sai cú pháp ngay từ đầu.
- Header giao thức không hợp lệ.
- Chuỗi escape không đúng định dạng.

Các đầu vào này hữu ích để kiểm tra parser từ chối an toàn, nhưng nếu tất cả dữ liệu đều sai ngay ở bước đầu thì khó khám phá logic phía sau.

### Đầu vào có giá trị biên

Ưu tiên các giá trị:

- 0, 1, -1.
- Giá trị tối thiểu, tối đa và sát hai phía giới hạn.
- Độ dài chuỗi hoặc danh sách bằng giới hạn và vượt giới hạn một đơn vị.
- Số phần tử rỗng, một phần tử và rất nhiều phần tử.
- Số nguyên lớn, số thập phân sát ngưỡng và giá trị có độ chính xác cao.
- Ngày cuối tháng, ngày nhuận, thời điểm sát hạn và múi giờ khác nhau.
- Cấu trúc lồng sâu hoặc nhiều tham chiếu.

Không chọn biên tùy tiện. Cần lấy giới hạn từ schema, hợp đồng, kiểu dữ liệu hoặc rủi ro đã biết.

### Đầu vào theo trạng thái và chuỗi sự kiện

Với API có trạng thái, một thông điệp riêng có thể hợp lệ nhưng không hợp lệ ở trạng thái hiện tại. Cần fuzz cả chuỗi:

- Tạo → cập nhật → hủy.
- Thanh toán → callback → retry.
- Đăng nhập → thu hồi quyền → truy cập lại.
- Tạo bản ghi → xóa bản ghi cha → truy cập bản ghi con.

Chuỗi sự kiện cần có trạng thái khởi tạo và quy tắc chuyển tiếp để expected có thể xác định.

## 4. Xây dựng seed corpus

Seed corpus là tập đầu vào ban đầu dùng làm điểm xuất phát cho mutation hoặc để hướng dẫn generator. Corpus tốt đại diện cho các cấu trúc và đường xử lý quan trọng.

### Nguồn seed

- Ví dụ trong đặc tả và tài liệu API.
- Test case hiện có.
- Payload mẫu đã được làm sạch.
- File hợp lệ nhỏ và file gần giới hạn.
- Dữ liệu từ defect hoặc incident đã loại thông tin nhạy cảm.
- Mẫu thông điệp cho từng version hoặc loại giao dịch.
- Các trường hợp tối thiểu và tối đa trong schema.

Không sao chép dữ liệu production có thông tin cá nhân hoặc bí mật vào corpus nếu chưa có cơ chế xử lý được phê duyệt. Dùng dữ liệu giả lập, tổng hợp hoặc đã ẩn danh theo chính sách.

### Đa dạng quan trọng hơn số lượng thuần túy

Một corpus có hàng nghìn file gần giống nhau có thể ít hữu ích hơn một corpus nhỏ bao phủ:

- Các loại thông điệp khác nhau.
- Các phiên bản schema.
- Cấu trúc rỗng, nhỏ và lồng nhau.
- Các nhánh thành công và lỗi.
- Trường tùy chọn, trường lặp và trường mở rộng.
- Các trường hợp từng gây lỗi.

### Loại bỏ seed trùng lặp

Có thể nhóm các seed có cùng cấu trúc hoặc cùng coverage để giảm chi phí. Tuy nhiên, không xóa các seed đại diện cho lỗi lịch sử hoặc một nhánh nghiệp vụ quan trọng chỉ vì chúng giống nhau về kích thước.

### Seed tối thiểu

Seed nhỏ giúp mutation nhanh và dễ hiểu. Ví dụ, với parser JSON, có thể giữ:

- Object rỗng nếu được phép.
- Object tối thiểu hợp lệ.
- Object có một trường tùy chọn.
- Array một phần tử.
- Object lồng.
- Một payload gần hợp lệ có một lỗi.

Corpus có thể bổ sung seed phức tạp hơn khi mục tiêu cần nhiều cấu trúc.

## 5. Mutation và generation

Mutation thay đổi dữ liệu có sẵn. Generation tạo dữ liệu mới từ mô hình hoặc quy tắc.

### Mutation ở cấp byte hoặc ký tự

Các biến đổi cơ bản:

- Thêm, xóa hoặc thay byte.
- Lặp một đoạn dữ liệu.
- Đổi ký tự đầu/cuối.
- Cắt dữ liệu ở vị trí bất kỳ.
- Thay ký tự đặc biệt hoặc mã hóa.
- Thay độ dài hoặc offset nếu định dạng có trường tương ứng.

Mutation cấp byte hữu ích với parser nhị phân hoặc bộ giải mã, nhưng có thể phá cấu trúc quá sớm với định dạng phức tạp.

### Mutation có nhận thức cấu trúc

Với JSON, có thể:

- Xóa hoặc thêm trường.
- Đổi kiểu string thành number, boolean hoặc null.
- Đổi giá trị enum.
- Tạo object lồng sâu hơn.
- Tạo array rỗng, rất dài hoặc có phần tử sai kiểu.
- Thêm khóa trùng nếu parser có thể nhận.
- Thay đổi thứ tự trường hoặc escape.

Với XML, có thể:

- Thiếu thẻ đóng.
- Thay namespace.
- Đổi thuộc tính.
- Lặp phần tử.
- Thay thứ tự phần tử khi schema quy định thứ tự.
- Tạo phần tử rỗng hoặc nil theo các biến thể hợp đồng.
- Cắt nội dung giữa thẻ.

### Generation theo grammar hoặc schema

Generator có thể sinh payload theo:

- JSON Schema hoặc mô hình object.
- XSD hoặc grammar XML.
- Grammar của ngôn ngữ hoặc giao thức.
- Mô hình tham số API.
- Mô hình trạng thái và sự kiện.

Generator cấu trúc giúp tạo nhiều đầu vào có thể đi sâu vào logic. Nên có cả generator hợp lệ và generator âm để kiểm tra hai mục tiêu khác nhau.

### Kết hợp mutation và generation

Một chiến lược hiệu quả:

1. Sinh payload hợp lệ theo schema.
2. Chọn một hoặc vài trường để mutation.
3. Giữ phần lớn cấu trúc để mục tiêu xử lý sâu.
4. Đưa payload vào harness.
5. Ghi nhận coverage và tín hiệu lỗi.
6. Lưu đầu vào mở ra đường chạy mới hoặc gây lỗi.

### Không để mutation phá hết cấu trúc

Nếu mục tiêu là xác thực quy tắc giảm giá, một payload JSON sai cú pháp không giúp kiểm tra logic giảm giá. Hãy giữ JSON hợp lệ và thay discount, subtotal hoặc loại khách hàng. Nếu mục tiêu là parser, dữ liệu sai cú pháp lại có giá trị.

## 6. Tỷ lệ dữ liệu hợp lệ và không hợp lệ

Không có một tỷ lệ đúng cho mọi chiến dịch. Tỷ lệ phụ thuộc vào tầng đang kiểm thử:

- Parser và decoder cần cả dữ liệu sai cú pháp lẫn dữ liệu hợp lệ và gần hợp lệ.
- Business logic cần nhiều dữ liệu hợp lệ để đi qua validation và tiếp cận logic sâu.
- API validation cần dữ liệu sai có kiểm soát để xác minh từ chối.
- Stateful workflow cần chuỗi sự kiện hợp lệ cùng các chuỗi vi phạm chuyển tiếp.

### Tránh chỉ tạo dữ liệu bị từ chối ngay

Nếu 99% payload bị parser từ chối ở bước đầu, coverage của các bước sau có thể rất thấp. Có thể tăng tỷ lệ seed hợp lệ, dùng structure-aware mutation hoặc sinh payload theo schema để đi sâu hơn.

### Dùng nhiều chiến dịch theo mục tiêu

Thay vì ép một corpus phục vụ mọi thứ, có thể tách:

- Chiến dịch parser: cú pháp, encoding, độ dài và cấu trúc.
- Chiến dịch schema: trường, kiểu, số lần xuất hiện và ràng buộc.
- Chiến dịch nghiệp vụ: tổ hợp trường và quan hệ miền.
- Chiến dịch trạng thái: chuỗi sự kiện, retry và sự kiện sai thứ tự.

Mỗi chiến dịch cần oracle và tín hiệu riêng.

## 7. Thiết kế harness cho mục tiêu fuzzing

Harness là phần chuẩn bị dữ liệu, gọi mục tiêu, thu kết quả và phát hiện tín hiệu lỗi. Harness không tốt có thể làm mất lỗi, tạo lỗi giả hoặc khiến chiến dịch không tái lập.

### Thành phần chính

| Thành phần | Trách nhiệm |
|---|---|
| Input loader | Đọc seed hoặc dữ liệu được sinh |
| Setup | Tạo trạng thái ban đầu và dữ liệu phụ thuộc |
| Target invocation | Gọi hàm, API, parser hoặc chuỗi thao tác |
| Oracle/checks | Xác minh kết quả và bất biến |
| Timeout/resource guard | Giới hạn thời gian và tài nguyên |
| Cleanup/reset | Đưa môi trường về trạng thái ổn định |
| Result collector | Lưu đầu vào, log, lỗi và metadata |

### Harness nên ổn định và cô lập

- Mỗi lần chạy cần trạng thái ban đầu xác định.
- Dữ liệu từ lần chạy trước không được ảnh hưởng lần sau trừ khi đó là mục tiêu stateful.
- Dịch vụ phụ thuộc nên được giả lập hoặc cấu hình có kiểm soát.
- Đồng hồ, random seed và cấu hình cần có thể tái lập.
- Cleanup phải chạy cả khi mục tiêu crash hoặc timeout.

Với fuzzing stateful, reset toàn bộ trạng thái sau mỗi input có thể tốn kém. Có thể tạo phiên hoặc fixture mới theo nhóm, nhưng phải bảo đảm chuỗi đầu vào bắt đầu từ trạng thái được biết.

### Giới hạn tài nguyên

Đặt giới hạn cho:

- Thời gian chạy mỗi input.
- Bộ nhớ tối đa.
- Kích thước payload.
- Độ sâu lồng nhau.
- Số phần tử hoặc số bước trong chuỗi.
- Số lần retry và số request mỗi chiến dịch.

Giới hạn phải đủ rộng để kiểm tra vùng rủi ro nhưng không để một input làm treo toàn bộ worker. Ghi rõ giới hạn để phân biệt timeout do cấu hình quá chặt với lỗi hiệu năng thực.

### Không dùng hệ thống production làm đích fuzzing tùy tiện

Chạy fuzzing ở môi trường kiểm thử được kiểm soát, với dữ liệu giả lập và quyền phù hợp. Nếu cần kiểm tra một hệ thống đang vận hành, phải có phạm vi, lịch chạy và cơ chế bảo vệ được chủ sở hữu cho phép. Một chiến dịch tạo tải lớn có thể gây ảnh hưởng tới người dùng hoặc dữ liệu thật.

## 8. Tín hiệu nhận diện lỗi

Trước khi chạy, xác định tín hiệu nào được xem là lỗi và bằng chứng nào cần thu thập. Không nên chỉ dựa vào exit code hoặc mã HTTP.

### Crash và lỗi bộ nhớ

Tín hiệu:

- Tiến trình kết thúc bất thường.
- Assertion nội bộ thất bại.
- Sanitizer báo truy cập bộ nhớ không hợp lệ.
- Stack trace hoặc exception không được xử lý.
- Corruption hoặc lỗi giải phóng tài nguyên.

Crash cần được tái lập và phân loại. Một exception được thiết kế để từ chối đầu vào sai không nhất thiết là defect nếu được xử lý đúng và không làm hỏng tiến trình.

### Timeout, treo và vòng lặp

Tín hiệu:

- Một input vượt timeout hợp đồng hoặc giới hạn đã xác định.
- Tiến trình không tiến triển.
- Hàng đợi hoặc số tác vụ tăng không giới hạn.
- Một thao tác nhỏ làm thời gian xử lý tăng bất thường.

Timeout đơn lẻ có thể do môi trường chậm. Cần chạy lại trong điều kiện kiểm soát, quan sát CPU, bộ nhớ, thread hoặc log để xác định có phải lỗi.

### Tiêu thụ tài nguyên bất thường

Tín hiệu:

- Bộ nhớ tăng theo kích thước input nhanh hơn dự kiến.
- CPU tăng mạnh với payload nhỏ.
- File hoặc handle không được giải phóng.
- Kích thước đầu vào nhỏ gây phân bổ hoặc đệ quy quá lớn.
- Một chuỗi lệnh làm hàng đợi hoặc bản ghi tạm tích lũy.

Đặt baseline và ngưỡng phù hợp với môi trường. Không kết luận rò rỉ chỉ từ một lần đo không ổn định.

### Assertion và bất biến nghiệp vụ

Tín hiệu:

- Tổng tiền không khớp công thức.
- Số dư hoặc tồn kho âm ngoài chính sách.
- Tạo giao dịch hoặc vận đơn trùng.
- Trạng thái chuyển tới một tổ hợp không được phép.
- Quan hệ tham chiếu bị đứt.
- Dữ liệu sau parse/serialize bị mất hoặc thay đổi ý nghĩa.

Đây thường là các lỗi không làm tiến trình crash nhưng có tác động nghiệp vụ lớn.

### Sai lệch kết quả

Nếu có hai cách triển khai hoặc hai hệ thống tham chiếu, cùng một input có thể được so sánh:

- Parser A và parser B.
- Phiên bản cũ và phiên bản mới.
- Kết quả hệ thống và model tham chiếu độc lập.
- Dữ liệu trước và sau round-trip.

Khác biệt không tự động là lỗi. Cần xác định hợp đồng nào là chuẩn và liệu hai hệ thống có cùng phạm vi hỗ trợ.

### Phản hồi bất ngờ

Ví dụ:

- Payload sai schema nhưng vẫn được chấp nhận.
- Payload hợp lệ bị từ chối.
- API trả thành công nhưng không tạo dữ liệu cần thiết.
- API trả lỗi nhưng đã tạo giao dịch một phần.
- Quyền bị từ chối nhưng nội dung nhạy cảm vẫn xuất hiện.

Mã HTTP 4xx với đầu vào không hợp lệ thường là hành vi dự kiến. Mã 2xx không tự chứng minh xử lý đúng; cần kiểm tra tác động và trạng thái sau đó.

## 9. Xây dựng oracle và phân biệt lỗi với hành vi từ chối hợp lệ

Oracle là tiêu chí xác định đầu vào đã được xử lý đúng hay chưa. Với fuzzing, oracle có thể kết hợp nhiều tín hiệu.

### Oracle theo hợp đồng

Kiểm tra:

- Dữ liệu hợp lệ được chấp nhận.
- Dữ liệu sai được từ chối theo hợp đồng.
- Lỗi có mã hoặc loại phù hợp nếu hợp đồng quy định.
- Không có tác động một phần ngoài dự kiến.

### Oracle theo bất biến

Sau mỗi input hoặc chuỗi thao tác, xác minh các bất biến như:

- Tổng phân bổ cộng phần còn lại bằng số tiền nguồn.
- Số lượng giữ không vượt tồn kho.
- Một khóa idempotency không tạo tác động trùng.
- Bản ghi con không tham chiếu bản ghi cha không tồn tại.

### Oracle theo model tham chiếu

Với logic phức tạp, có thể duy trì model nhỏ và so sánh trạng thái hệ thống sau từng thao tác. Model phải độc lập đủ mức với implementation để không chia sẻ cùng lỗi.

### Oracle vi sai (differential)

Đưa cùng input vào hai triển khai hoặc phiên bản có hợp đồng tương đương, rồi so sánh kết quả. Trước khi kết luận, cần chuẩn hóa các khác biệt không có ý nghĩa như thứ tự thuộc tính, định dạng thông báo hoặc metadata.

### Bảng phân loại phản hồi

| Đầu vào | Quan sát | Đánh giá ban đầu |
|---|---|---|
| Sai cú pháp | Bị từ chối có kiểm soát, không có tác động | Hành vi dự kiến |
| Sai cú pháp | Crash hoặc ghi dữ liệu một phần | Tín hiệu lỗi |
| Hợp lệ | Được xử lý và kết quả đúng | Pass |
| Hợp lệ | Bị từ chối trái hợp đồng | Tín hiệu lỗi |
| Hợp lệ | Được chấp nhận nhưng vi phạm bất biến | Tín hiệu lỗi |
| Bất kỳ | Timeout lặp lại và có thể tái lập | Cần điều tra lỗi hiệu năng hoặc treo |
| Bất kỳ | Một lần timeout không tái lập trong môi trường nhiễu | Chưa đủ bằng chứng |

## 10. Ví dụ thực hành: fuzzing API nhận JSON

Giả sử API tạo yêu cầu hoàn tiền nhận:

~~~json
{
  "transactionId": "TX-100",
  "refundAmount": 25000,
  "reason": "DAMAGED_ITEM"
}
~~~

Quy tắc minh họa:

- transactionId phải tham chiếu giao dịch đã thu tiền.
- refundAmount là số dương và không vượt số tiền còn có thể hoàn.
- reason thuộc tập giá trị được hỗ trợ.
- Gửi lại cùng idempotency key không tạo thêm khoản hoàn.

### Chọn đầu vào

Seed corpus:

- Payload hợp lệ tối thiểu.
- Payload có reason khác.
- Payload có trường tùy chọn nếu schema hỗ trợ.
- Payload với refundAmount sát giới hạn.
- Payload đã từng gây lỗi.

Mutation:

- Xóa transactionId.
- Đổi refundAmount thành chuỗi, null, 0, số âm hoặc số rất lớn.
- Đổi reason thành enum không hỗ trợ.
- Thêm trường không biết đến.
- Tạo object hoặc array sai kiểu.
- Gửi cùng payload với key lặp.

### Tín hiệu nhận diện lỗi

- Payload sai bị từ chối nhưng API vẫn tạo Refund record.
- Refund amount vượt số tiền có thể hoàn.
- Một idempotency key tạo nhiều giao dịch hoàn.
- Payload hợp lệ bị từ chối do parser diễn giải sai kiểu.
- Một input nhỏ làm API timeout hoặc tiêu thụ tài nguyên bất thường.

### Test case fuzzing mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-FUZZ-API-01 |
| Target | Endpoint tạo yêu cầu hoàn tiền |
| Seed | Payload hoàn tiền hợp lệ |
| Chiến lược | Structure-aware mutation trên trường và giá trị |
| Tiền điều kiện | Giao dịch TX-100 đã thu tiền; số tiền còn có thể hoàn đã biết |
| Oracle | Hợp đồng API, số dư hoàn và số Refund record |
| Tín hiệu lỗi | Chấp nhận số tiền vượt giới hạn, tạo bản ghi khi từ chối, duplicate side effect, crash hoặc timeout tái lập |
| Bằng chứng | Payload, seed, response, transaction/refund ID, log và trạng thái sau xử lý |

Các payload sai kiểu hoặc thiếu trường có thể bị từ chối đúng. Điều cần tìm là từ chối không an toàn, chấp nhận sai hoặc tác động dữ liệu trái hợp đồng.

## 11. Ví dụ thực hành: fuzzing parser tệp có cấu trúc

Giả sử hệ thống nhập CSV có các cột:

~~~text
customerId,productCode,quantity,unitPrice
~~~

### Đầu vào mục tiêu

- File hợp lệ có một hàng.
- File nhiều hàng.
- File chỉ có header.
- File rỗng.
- File có dấu phân cách hoặc dấu nháy trong nội dung.
- File có dòng bị cắt.
- File có encoding khác.
- File có trường thiếu hoặc thừa.
- File có hàng rất dài hoặc nhiều cột.

### Mutation và generation

- Xóa dấu phân cách.
- Thêm dấu nháy chưa đóng.
- Thêm dòng trống.
- Lặp header.
- Thay quantity bằng chuỗi hoặc số âm.
- Tạo trường chứa dấu xuống dòng.
- Cắt file giữa một bản ghi.
- Tăng số hàng hoặc độ dài trường trong giới hạn chiến dịch.

### Tín hiệu lỗi

- Parser crash hoặc treo.
- Một hàng lỗi làm mất các hàng hợp lệ trước đó trái hợp đồng.
- Hàng sai được nhập như dữ liệu hợp lệ.
- Số cột bị lệch nhưng dữ liệu được ánh xạ sang trường khác.
- Tổng số bản ghi nhập không khớp số hàng được chấp nhận và từ chối.
- File nhỏ làm bộ nhớ tăng bất thường.

Expected cần dựa trên chính sách nhập file: toàn bộ file thất bại, bỏ qua hàng lỗi hay nhập từng phần. Không tự coi một chiến lược là đúng nếu hợp đồng chưa quy định.

## 12. Coverage và tín hiệu hướng dẫn chiến dịch

Coverage cho biết đầu vào đã kích hoạt những phần nào của mục tiêu. Đây là tín hiệu để chọn đầu vào tiếp theo, không phải bằng chứng rằng hệ thống không còn lỗi.

### Coverage-guided fuzzing

Khi công cụ có thể đo coverage, nó có thể giữ lại đầu vào mở ra nhánh hoặc đường chạy mới. Điều này giúp tránh lặp lại quá nhiều payload có cùng hành vi.

Có thể theo dõi:

- Function hoặc block coverage.
- Branch coverage.
- Đường xử lý parser.
- Loại thông điệp hoặc schema version đã đi qua.
- Trạng thái hoặc chuyển tiếp đã đạt.

### Coverage không đồng nghĩa với chất lượng

Một chiến dịch có coverage cao vẫn có thể bỏ sót:

- Expected result sai nhưng không có assertion.
- Nhánh đã chạy nhưng dữ liệu không đủ để kiểm tra bất biến.
- Trạng thái hiếm hoặc thứ tự sự kiện chưa được tạo.
- Tác động nghiệp vụ chỉ xuất hiện sau khi xử lý bất đồng bộ.
- Đường đi qua code nhưng không kiểm tra kết quả.

Kết hợp coverage với oracle, rủi ro và mô hình miền. Khi coverage không tăng, xem lại seed, cấu trúc generator, ràng buộc hoặc cách khởi tạo trạng thái.

### Tín hiệu không phải coverage

Các tín hiệu như crash, timeout, invariant violation và sai lệch kết quả là phát hiện lỗi. Coverage là phản hồi về mức độ khám phá code hoặc mô hình. Không gộp hai loại thành một chỉ số duy nhất.

## 13. Triage, tái lập và thu nhỏ đầu vào gây lỗi

Một chiến dịch fuzzing có thể tạo nhiều phát hiện giống nhau hoặc không ổn định. Triage giúp chuyển tín hiệu thô thành defect có thể xử lý.

### Xác nhận phát hiện

1. Lưu chính xác input gây lỗi.
2. Chạy lại trong cùng phiên bản và cấu hình.
3. Xác minh tín hiệu có lặp lại không.
4. Kiểm tra log, stack trace, trạng thái và tài nguyên.
5. Xác định lỗi có thuộc mục tiêu và hợp đồng không.

### Phân nhóm phát hiện

Có thể nhóm theo:

- Stack trace hoặc vị trí lỗi.
- Loại assertion hoặc bất biến.
- Thành phần và đường xử lý.
- Mẫu input hoặc bước kích hoạt.
- Nguyên nhân gốc đã xác nhận.

Không gộp hai lỗi chỉ vì chúng cùng trả mã 500. Ngược lại, nhiều payload khác nhau có thể kích hoạt cùng một lỗi gốc và chỉ cần một defect với các trường hợp tái hiện liên quan.

### Shrinking hoặc minimization

Rút gọn đầu vào để giữ lỗi trong khi loại bỏ phần không cần thiết:

- Bỏ trường hoặc phần tử không liên quan.
- Giảm độ dài chuỗi.
- Giảm số hàng hoặc kích thước mảng.
- Giảm số bước trong chuỗi sự kiện.
- Đơn giản hóa giá trị nhưng vẫn giữ lỗi.
- Loại bỏ các byte hoặc đoạn dữ liệu không cần thiết.

Với định dạng có cấu trúc, dùng shrinker hiểu schema để tránh làm input sai theo cách khiến lỗi biến mất quá sớm.

### Lưu thông tin tái lập

Mỗi phát hiện cần giữ:

- Input gốc và input đã thu nhỏ.
- Seed hoặc cách tái tạo.
- Phiên bản mục tiêu và cấu hình.
- Môi trường, dependency và giới hạn timeout.
- Log, stack trace, response và bằng chứng trạng thái.
- Thời điểm và số lần tái lập.

Không chỉ lưu tên file corpus. Nội dung đầu vào phải được bảo toàn để người khác có thể chạy lại.

## 14. Quản lý false positive và flaky signal

Một tín hiệu có thể bị gây ra bởi môi trường hoặc harness thay vì lỗi của mục tiêu.

### Nguồn nhiễu thường gặp

- Mạng chậm hoặc dịch vụ phụ thuộc không ổn định.
- Máy chạy test thiếu tài nguyên.
- Timeout đặt quá thấp.
- Dữ liệu nền thay đổi giữa các lần chạy.
- Cache hoặc trạng thái chưa được reset.
- Hệ thống có xử lý bất đồng bộ chưa hoàn tất.
- Log hoặc monitor mất sự kiện.

### Cách xác minh

- Chạy lại input trong môi trường ổn định.
- Tăng quan sát nhưng không tùy tiện nới mọi giới hạn.
- So sánh với baseline của input hợp lệ tương đương.
- Reset dữ liệu và trạng thái trước mỗi lần chạy.
- Dùng clock hoặc dependency giả lập nếu phù hợp.
- Kiểm tra nhiều lần để phân biệt lỗi tái lập và nhiễu.

Nếu tín hiệu chỉ xuất hiện không ổn định, ghi rõ tần suất và điều kiện. Không bỏ qua một lỗi hiếm có tác động cao chỉ vì khó tái lập; cần cải thiện khả năng quan sát và giữ bằng chứng.

## 15. Ưu tiên đầu vào theo rủi ro

Không thể fuzz mọi tổ hợp với thời gian hữu hạn. Chọn đầu vào theo rủi ro và mục tiêu khám phá.

| Nhóm đầu vào | Rủi ro thường nhắm tới | Ví dụ |
|---|---|---|
| Dữ liệu biên | Overflow, sai giới hạn, lỗi off-by-one | Kích thước tối đa, số âm, số rất lớn |
| Near-valid | Lỗi xác thực sâu, sai ánh xạ | Sai một trường trong payload hợp lệ |
| Cấu trúc lồng | Đệ quy, giới hạn độ sâu, lỗi parser | Object lồng nhiều tầng |
| Trường tùy chọn | Default, null, missing và tương thích | Bỏ trường hoặc gửi null |
| Chuỗi sự kiện | Race, retry, trạng thái không hợp lệ | Callback lặp hoặc đến muộn |
| Dữ liệu lịch sử lỗi | Tái diễn nguyên nhân đã biết | Payload từ defect đã làm sạch |
| Trường mở rộng/version | Tương thích consumer | Enum hoặc trường mới |

Có thể xếp hạng theo tác động, khả năng xảy ra, mức phơi nhiễm và khả năng xác minh. Ưu tiên cao cho mục tiêu có thể gây mất tiền, lộ dữ liệu, sai trạng thái hoặc gián đoạn dịch vụ.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chọn mục tiêu chỉ vì dễ fuzz | Tốn thời gian ở vùng ít rủi ro | Dựa trên bề mặt đầu vào, lịch sử lỗi và tác động |
| Chỉ sinh byte ngẫu nhiên cho dữ liệu có cấu trúc | Parser từ chối quá sớm, ít đi sâu | Dùng seed và mutation hiểu cấu trúc |
| Chỉ dùng dữ liệu hợp lệ | Bỏ sót parser và validation edge cases | Bổ sung near-valid và malformed có mục tiêu |
| Chỉ dùng dữ liệu sai hoàn toàn | Không chạm tới logic nghiệp vụ | Tăng payload hợp lệ và gần hợp lệ |
| Không có oracle | Không biết xử lý sai nhưng vẫn trả thành công | Xác định bất biến và expected trước khi chạy |
| Coi mọi HTTP 4xx là lỗi | Tạo false positive | Đối chiếu với hợp đồng và tính hợp lệ của input |
| Chỉ tìm crash | Bỏ sót sai dữ liệu và tác động nghiệp vụ | Theo dõi invariant, response, state và resource |
| Không reset trạng thái | Kết quả phụ thuộc lần chạy trước | Thiết kế setup và cleanup xác định |
| Timeout không có baseline | Nhầm môi trường chậm thành lỗi | Đo baseline và xác minh khả năng tái lập |
| Không lưu input gây lỗi | Không thể tái hiện hoặc sửa | Lưu input, seed, phiên bản và log |
| Không thu nhỏ phát hiện | Khó hiểu nguyên nhân và tạo regression | Minimize input có nhận thức cấu trúc |
| Dùng corpus có dữ liệu nhạy cảm | Rủi ro lộ thông tin | Làm sạch hoặc tạo dữ liệu tổng hợp |

## 17. Mẫu kế hoạch và test case fuzzing

### Mẫu kế hoạch fuzzing

| Trường | Nội dung |
|---|---|
| Fuzz Campaign ID | Mã chiến dịch |
| Target | Hàm, API, parser, file format hoặc quy trình |
| Mục tiêu rủi ro | Lỗi hoặc bất biến cần tìm |
| Input type | JSON, XML, file, byte stream, tham số hoặc chuỗi sự kiện |
| Seed corpus | Nguồn và cấu trúc seed |
| Strategy | Mutation, generation, coverage-guided, stateful |
| Validity mix | Dữ liệu hợp lệ, near-valid và malformed |
| Harness | Setup, invocation, oracle và cleanup |
| Resource limits | Timeout, bộ nhớ, kích thước và số bước |
| Failure signals | Crash, assertion, invariant, timeout, mismatch |
| Reproducibility | Seed, phiên bản và môi trường |
| Owner / scope | Người phụ trách và phạm vi được phép |

### Mẫu test case

~~~text
Test ID:
Fuzz Campaign ID:
Tên:
Target:
Requirement / Rule / Risk ID:

Mục tiêu:
Loại đầu vào:
Seed hoặc generator:
Tiền điều kiện:
Trạng thái ban đầu:

Chiến lược mutation/generation:
Giới hạn chạy:
- Timeout:
- Kích thước:
- Bộ nhớ:
- Số bước:

Oracle:
Failure signals:
- Crash/assertion:
- Timeout/hang:
- Invariant violation:
- Unexpected acceptance/rejection:
- Differential mismatch:
- Resource anomaly:

Bằng chứng:
Input gây lỗi:
Seed / phiên bản:
Input sau minimization:
Defect ID:
Regression Test ID:
~~~

### Ma trận truy vết

| Requirement / Risk | Target | Input family | Failure signal | Test / Campaign |
|---|---|---|---|---|
| RULE-REFUND-01 | API tạo hoàn tiền | JSON near-valid, giá trị biên | Hoàn vượt giới hạn, duplicate record | TC-FUZZ-API-01 |
| INV-IMPORT-01 | CSV parser/importer | File rỗng, cắt cụt, nhiều hàng | Crash, lệch cột, mất dữ liệu | FUZZ-CSV-01 |
| INV-ORDER-02 | Quy trình đơn hàng | Chuỗi sự kiện và retry | Chuyển trạng thái sai, vận đơn trùng | FUZZ-ORDER-01 |

Các ID là ví dụ minh họa; dự án cần dùng mã quản lý thực tế và gắn phát hiện với defect, regression tương ứng.

## 18. Checklist trước khi chạy chiến dịch

- [ ] Target và phạm vi được chọn theo rủi ro.
- [ ] Loại đầu vào và định dạng đã xác định.
- [ ] Có seed đại diện cho cấu trúc, phiên bản và đường xử lý quan trọng.
- [ ] Có chiến lược mutation hoặc generation phù hợp.
- [ ] Dữ liệu hợp lệ, near-valid và malformed được cân đối theo mục tiêu.
- [ ] Generator tôn trọng constraint khi kiểm tra luồng hợp lệ.
- [ ] Test âm có chủ đích cho dữ liệu vi phạm.
- [ ] Harness có setup, invocation, oracle và cleanup rõ.
- [ ] Trạng thái ban đầu có thể tái lập.
- [ ] Timeout, bộ nhớ, kích thước và số bước có giới hạn.
- [ ] Failure signals được định nghĩa trước.
- [ ] Hành vi từ chối hợp lệ được phân biệt với lỗi.
- [ ] Có cách thu thập input, seed, log và trạng thái sau lỗi.
- [ ] Có quy trình tái lập, phân nhóm và minimization.
- [ ] Dữ liệu corpus tuân thủ chính sách bảo mật.
- [ ] Phát hiện được liên kết với yêu cầu, rủi ro, defect và regression.

## Kết luận

Fuzzing có giá trị khi chọn đúng mục tiêu, đầu vào có khả năng đi tới vùng xử lý cần kiểm tra và tín hiệu lỗi được xác định rõ. Seed corpus, mutation, generation và dữ liệu near-valid giúp mở rộng đường chạy; harness ổn định cùng oracle độc lập giúp phân biệt lỗi thật với hành vi từ chối dự kiến. Khi lưu được input, seed, bằng chứng và phản ví dụ đã thu nhỏ, mỗi phát hiện có thể trở thành defect và regression test có thể tái lập.
