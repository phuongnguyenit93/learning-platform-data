# Phân loại lỗi dữ liệu, lỗi tài nguyên, lỗi môi trường và lỗi lập trình

## 1. Vì sao cần phân loại lỗi?

Khi một chương trình không thể hoàn thành thao tác, điều đầu tiên cần biết là chuyện gì đã thất bại và nguyên nhân thuộc nhóm nào. Một bản ghi đầu vào không hợp lệ cần được phản hồi hoặc cách ly; bộ nhớ tạm thời không đủ có thể cần giảm tải; máy chủ phụ thuộc không truy cập được có thể cần retry có giới hạn; còn một lỗi lập trình làm vi phạm bất biến thường cần sửa mã hoặc dừng thành phần bị ảnh hưởng.

Nếu mọi lỗi đều được xử lý bằng cùng một cách, chương trình dễ tạo ra hành vi nguy hiểm:

- Retry vô hạn một đầu vào sai định dạng.
- Tiếp tục chạy sau khi trạng thái bộ nhớ hoặc cấu trúc dữ liệu đã hỏng.
- Bỏ qua lỗi quyền truy cập rồi báo thao tác thành công.
- Đóng toàn bộ dịch vụ vì một yêu cầu người dùng không hợp lệ.
- Che mất nguyên nhân ban đầu bằng một thông báo chung như “operation failed”.

**Phân loại lỗi** là cách nhóm các tình huống thất bại theo nguyên nhân chính, phạm vi ảnh hưởng và khả năng phục hồi để chọn phản ứng phù hợp. Bài này tập trung vào bốn nhóm thường gặp: **lỗi dữ liệu, lỗi tài nguyên, lỗi môi trường và lỗi lập trình**.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên tắc dưới đây áp dụng cho tiến trình, dịch vụ, ứng dụng desktop, công cụ nền và hệ thống phần mềm nói chung; cách biểu diễn lỗi cụ thể tùy hệ điều hành, runtime và kiến trúc ứng dụng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi dữ liệu, lỗi tài nguyên, lỗi môi trường và lỗi lập trình.
2. Nhận diện một lỗi có thể tạm thời, lâu dài, dự kiến hoặc bất ngờ.
3. Chọn cách xử lý như từ chối, retry, fallback, rollback, cách ly, restart hoặc fail fast.
4. Thiết kế hợp đồng lỗi có mã, ngữ cảnh và nguyên nhân rõ ràng.
5. Quản lý tài nguyên và trạng thái khi thao tác thất bại giữa chừng.
6. Tránh retry không an toàn, che lỗi gốc hoặc để lỗi lan rộng.
7. Kiểm thử đường lỗi và thu thập bằng chứng để chẩn đoán, phục hồi.

## 2. Lỗi, nguyên nhân và failure không phải một khái niệm

Trong thực tế, các từ error, fault và failure đôi khi được dùng thay thế nhau. Để phân tích có hệ thống, có thể phân biệt:

- **Fault (nguyên nhân sai hỏng):** điều kiện hoặc khiếm khuyết có thể dẫn tới kết quả sai, ví dụ dữ liệu bị hỏng, cấu hình thiếu hoặc lỗi logic.
- **Error (trạng thái sai):** trạng thái bên trong hệ thống lệch khỏi trạng thái đúng, ví dụ bộ đếm âm ngoài dự kiến hoặc tham chiếu không còn hợp lệ.
- **Failure (thất bại quan sát được):** dịch vụ không đáp ứng hợp đồng, ví dụ yêu cầu không hoàn tất, trả dữ liệu sai hoặc tiến trình dừng.

Một fault có thể chưa gây failure nếu được phát hiện và cô lập. Một error nội bộ có thể được sửa trước khi người dùng nhìn thấy. Ngược lại, một failure có thể do nhiều fault kết hợp.

### 2.1. Phân loại theo nguyên nhân và theo khả năng phục hồi

Bốn nhóm trong bài phân loại theo **nguồn nguyên nhân**:

1. Dữ liệu không hợp lệ hoặc không nhất quán.
2. Tài nguyên không đủ hoặc không thể sử dụng.
3. Môi trường, cấu hình hoặc phụ thuộc bên ngoài không đáp ứng.
4. Logic hoặc giả định của chương trình bị sai.

Một trục phân loại khác là khả năng phục hồi:

- **Transient (tạm thời):** có thể tự hết sau một khoảng thời gian hoặc khi tải giảm.
- **Persistent (kéo dài):** tiếp tục tồn tại cho tới khi thay đổi dữ liệu, cấu hình, quyền hoặc mã.
- **Expected (dự kiến):** nằm trong các tình huống mà hợp đồng hệ thống đã tính đến.
- **Unexpected (bất ngờ):** không nằm trong luồng xử lý bình thường hoặc cho thấy giả định bị vi phạm.

Hai trục này bổ sung cho nhau. Lỗi tài nguyên có thể tạm thời khi tải tăng đột biến hoặc kéo dài khi quota cấu hình quá thấp. Lỗi dữ liệu thường cần sửa đầu vào, nhưng một dịch vụ dữ liệu bên ngoài có thể tạm thời trả bản ghi chưa sẵn sàng.

### 2.2. Một sự cố có thể thuộc nhiều nhóm

Ví dụ, tiến trình không ghi được tệp:

- Ổ đĩa đầy là vấn đề tài nguyên.
- Đường dẫn không tồn tại là vấn đề môi trường hoặc cấu hình.
- Tên tệp do người dùng gửi không hợp lệ là vấn đề dữ liệu.
- Chương trình mở tệp sai chế độ là lỗi lập trình.

Không nên chỉ dựa vào mã lỗi bề mặt. Cần xác định nguyên nhân gần nhất và nguyên nhân gốc, đồng thời ghi lại các chiều liên quan.

## 3. Bảng tổng quan bốn nhóm lỗi

| Nhóm | Nguyên nhân điển hình | Ví dụ | Phản ứng thường phù hợp |
| --- | --- | --- | --- |
| **Lỗi dữ liệu** | Đầu vào, bản ghi hoặc trạng thái dữ liệu không đáp ứng hợp đồng | Thiếu trường bắt buộc, sai kiểu, checksum không khớp | Validate, từ chối, yêu cầu sửa, cách ly hoặc phục hồi từ bản sao |
| **Lỗi tài nguyên** | Tài nguyên cần thiết không đủ, bị giới hạn hoặc đang tranh chấp | Hết bộ nhớ, hết descriptor, queue đầy, hết dung lượng đĩa | Giảm tải, giải phóng, chờ có giới hạn, backpressure hoặc tăng quota |
| **Lỗi môi trường** | Hệ điều hành, cấu hình, quyền hoặc dịch vụ phụ thuộc không đáp ứng | Thiếu biến cấu hình, DNS lỗi, chứng chỉ hết hạn, dịch vụ ngoài không sẵn sàng | Kiểm tra cấu hình, retry có giới hạn, fallback, báo vận hành hoặc phục hồi phụ thuộc |
| **Lỗi lập trình** | Logic, bất biến, vòng đời hoặc đồng bộ trong chương trình bị sai | Null ngoài dự kiến, truy cập ngoài giới hạn, race, trạng thái không hợp lệ | Sửa lỗi, fail fast hoặc cô lập thành phần; không retry mù quáng |

Đây là phân loại thực dụng, không phải danh sách loại trừ lẫn nhau. Một lỗi cụ thể cần được gắn nguyên nhân chính và có thể kèm nhãn phụ như transient, severity, retryable hoặc user-action-required.

## 4. Lỗi dữ liệu (Data Errors)

Lỗi dữ liệu xảy ra khi dữ liệu đầu vào, dữ liệu lưu trữ hoặc dữ liệu trao đổi không đáp ứng cấu trúc, miền giá trị, quy tắc nghiệp vụ hay tính toàn vẹn mà chương trình yêu cầu.

Các nguồn phổ biến:

- Người dùng gửi thiếu hoặc sai trường.
- Dữ liệu sai kiểu hoặc sai định dạng.
- Giá trị nằm ngoài miền cho phép.
- Bản ghi tham chiếu tới đối tượng không tồn tại.
- Dữ liệu bị cắt cụt, mã hóa sai hoặc checksum không khớp.
- Schema giữa các thành phần không tương thích.
- Dữ liệu đã cũ hoặc xung đột với phiên bản mới.
- Bản ghi lưu trữ không nhất quán sau một lần ghi dở.

### 4.1. Lỗi xác thực đầu vào

Ví dụ, một yêu cầu tạo tài khoản cần có tên và địa chỉ liên hệ:

~~~text
request = {
    name: "",
    contact: "not-an-address"
}

validate(request)
    -> INVALID_NAME
    -> INVALID_CONTACT
~~~

Đây thường là lỗi dự kiến. Hệ thống nên trả thông tin đủ để người gửi sửa dữ liệu, nhưng không tiết lộ thông tin nội bộ hoặc quy tắc nhạy cảm.

### 4.2. Sai kiểu, sai định dạng và sai miền giá trị

Ba lỗi này khác nhau:

- **Sai kiểu:** trường cần số nhưng nhận chuỗi không thể chuyển đổi.
- **Sai định dạng:** giá trị có kiểu đúng nhưng không tuân theo cú pháp, ví dụ ngày tháng không đúng định dạng.
- **Sai miền:** cú pháp hợp lệ nhưng giá trị không được phép, ví dụ số lượng âm khi nghiệp vụ chỉ chấp nhận số dương.

Nên phân biệt chúng trong mã lỗi để giao diện, API hoặc hệ thống nhập liệu có thể phản hồi phù hợp.

### 4.3. Dữ liệu không nhất quán

Một bản ghi có thể hợp lệ về từng trường nhưng vi phạm quan hệ giữa các trường. Ví dụ, thời điểm kết thúc sớm hơn thời điểm bắt đầu, tổng chi tiết không bằng tổng hóa đơn hoặc tham chiếu tới phiên bản không tồn tại.

Kiểm tra nhất quán cần được thực hiện ở ranh giới phù hợp. Nếu nhiều tiến trình cùng cập nhật dữ liệu, việc validate trước khi ghi chưa đủ; cần transaction, constraint hoặc cơ chế đồng bộ để tránh trạng thái thay đổi giữa lúc kiểm tra và lúc commit.

### 4.4. Dữ liệu bị hỏng hoặc không đầy đủ

Các dấu hiệu gồm:

- File kết thúc giữa một bản ghi.
- Checksum hoặc chữ ký không khớp.
- Payload không giải mã được.
- Bản ghi có version không được hỗ trợ.
- Dữ liệu bị ghi dở sau khi tiến trình hoặc thiết bị dừng đột ngột.

Không nên âm thầm thay dữ liệu hỏng bằng giá trị mặc định nếu việc đó có thể làm sai nghiệp vụ. Tùy loại dữ liệu, có thể từ chối bản ghi, cách ly, đọc bản sao, phục hồi journal hoặc yêu cầu nhập lại.

### 4.5. Schema và phiên bản dữ liệu

Khi nhiều thành phần phát triển độc lập, producer có thể gửi schema mới trong khi consumer vẫn hiểu schema cũ. Cần quy định:

- Phiên bản schema.
- Trường bắt buộc và trường tùy chọn.
- Quy tắc mặc định có ý nghĩa rõ.
- Cách bỏ qua trường không nhận diện nếu an toàn.
- Chính sách từ chối version không tương thích.
- Quy trình migration dữ liệu đã lưu.

Không nên giả định dữ liệu được tạo bởi phiên bản mới luôn tương thích ngược.

### 4.6. Cách xử lý lỗi dữ liệu

| Tình huống | Phản ứng |
| --- | --- |
| Đầu vào sai do người dùng | Từ chối có giải thích và cho phép sửa |
| Bản ghi nhập khẩu lỗi | Cách ly bản ghi, ghi lý do và tiếp tục nếu nghiệp vụ cho phép |
| Dữ liệu hỏng | Dừng xử lý phần bị ảnh hưởng, thử bản sao hoặc phục hồi có kiểm soát |
| Xung đột phiên bản | Đọc lại trạng thái mới, merge hoặc yêu cầu giải quyết xung đột |
| Schema không hỗ trợ | Từ chối rõ ràng hoặc chuyển qua bước migration đã định nghĩa |

### 4.7. Không retry cùng dữ liệu sai

Nếu payload thiếu trường hoặc sai định dạng, gửi lại nguyên payload thường không thay đổi kết quả. Retry chỉ hợp lý khi dữ liệu có thể thay đổi từ nguồn bên ngoài hoặc lỗi đọc là tạm thời; nếu không, cần sửa hoặc từ chối dữ liệu.

## 5. Lỗi tài nguyên (Resource Errors)

Lỗi tài nguyên xảy ra khi chương trình không thể lấy, giữ hoặc sử dụng một tài nguyên cần thiết. Tài nguyên có thể là bộ nhớ, CPU, luồng, descriptor, socket, dung lượng lưu trữ, kết nối, khóa, quota hoặc chỗ trống trong hàng đợi.

### 5.1. Hết bộ nhớ

Hệ thống có thể không cấp phát được bộ nhớ do:

- Tiến trình đã dùng gần hết giới hạn.
- Máy hoặc container thiếu bộ nhớ.
- Một workload tạo quá nhiều đối tượng hoặc buffer.
- Bộ nhớ bị phân mảnh hoặc vùng yêu cầu không phù hợp.
- Tài nguyên bị giữ do leak.

Phản ứng phụ thuộc phạm vi và mức độ. Có thể từ chối request mới, giảm batch, giải phóng cache có thể tái tạo hoặc hạ mức xử lý. Nếu trạng thái tiến trình không còn đáng tin cậy sau lỗi nghiêm trọng, tiếp tục thực thi có thể nguy hiểm.

### 5.2. Hết handle hoặc descriptor

Socket, tệp, pipe và nhiều đối tượng hệ thống tiêu thụ handle. Nếu một nhánh lỗi quên đóng, tiến trình có thể chạm giới hạn và không tạo được tài nguyên mới.

Cần theo dõi số handle đang mở, tuổi tài nguyên, tỷ lệ tạo/đóng và lỗi khi mở. Retry liên tục khi đã cạn descriptor thường chỉ làm tăng tải và che nguyên nhân leak.

### 5.3. Hết dung lượng hoặc quota

Ghi dữ liệu có thể thất bại khi ổ đĩa đầy, quota người dùng bị vượt hoặc vùng lưu trữ tạm không còn chỗ. Trước khi retry, cần kiểm tra nguyên nhân và bảo đảm lần ghi dở không để lại dữ liệu được xem như hoàn chỉnh.

### 5.4. Tranh chấp và không lấy được tài nguyên

Một thao tác có thể không lấy được khóa, slot kết nối hoặc worker ngay lúc đó. Đây có thể là tình trạng tạm thời nếu tài nguyên sẽ được trả lại. Cần phân biệt:

- Không lấy được ngay nhưng có thể chờ.
- Đã hết deadline chờ.
- Tài nguyên đã bị đóng hoặc không còn hợp lệ.
- Hệ thống không thể cấp tài nguyên do giới hạn cố định.

Không nên biến mọi trường hợp thành retry vô hạn.

### 5.5. CPU saturation và quá nhiều công việc

CPU bão hòa thường biểu hiện bằng latency tăng, queue dài và worker runnable chờ được lập lịch. Không phải mọi trường hợp đều trả về mã “resource exhausted”. Runtime cần đo utilization, queue depth, thời gian chờ và throughput để phát hiện.

Biện pháp có thể gồm giới hạn đồng thời, giảm kích thước batch, backpressure, ưu tiên công việc quan trọng hoặc mở rộng năng lực nếu kiến trúc cho phép.

### 5.6. Lỗi tài nguyên có thể tạo thành chuỗi lỗi

Ví dụ, pool kết nối cạn làm request chờ lâu; request chờ giữ buffer; bộ nhớ tăng; tiến trình bắt đầu từ chối cấp phát; cuối cùng nhiều request thất bại cùng lúc. Khi điều tra, cần tìm nút thắt ban đầu thay vì chỉ xử lý lỗi cuối cùng là thiếu bộ nhớ.

## 6. Lỗi môi trường (Environment Errors)

Lỗi môi trường xảy ra khi điều kiện bên ngoài chương trình không đáp ứng yêu cầu thực thi. Mã chương trình có thể đúng nhưng không thể hoàn thành công việc do cấu hình, quyền, hệ điều hành, mạng, thiết bị hoặc dịch vụ phụ thuộc.

### 6.1. Cấu hình thiếu hoặc sai

Ví dụ:

- Thiếu đường dẫn tới tệp cấu hình.
- Endpoint dịch vụ phụ thuộc sai.
- Cổng hoặc giao diện mạng không phù hợp.
- Chứng chỉ hoặc khóa không được cài đặt.
- Giá trị timeout hoặc quota không hợp lý.
- Cấu hình giữa các node không đồng nhất.

Cấu hình nên được kiểm tra sớm khi khởi động. Nếu thiếu cấu hình bắt buộc, fail startup với thông báo rõ ràng thường tốt hơn chạy một phần rồi thất bại khó hiểu ở request đầu tiên.

### 6.2. Quyền truy cập

Tiến trình có thể không đủ quyền đọc tệp, ghi thư mục, bind cổng, truy cập thiết bị hoặc kết nối tới tài nguyên. Cần phân biệt lỗi quyền với tài nguyên không tồn tại và lỗi tạm thời.

Không nên tự động nâng quyền hoặc nới quyền truy cập để “sửa” lỗi. Phản ứng phù hợp là báo rõ tài nguyên và thao tác bị từ chối, đồng thời giữ nguyên ranh giới bảo mật.

### 6.3. Dịch vụ phụ thuộc không sẵn sàng

Một chương trình có thể phụ thuộc database, DNS, API bên ngoài, message broker hoặc dịch vụ xác thực. Phụ thuộc có thể:

- Không thể kết nối.
- Phản hồi chậm hoặc timeout.
- Tạm thời từ chối do quá tải.
- Trả lỗi xác thực hoặc quyền.
- Thay đổi schema hoặc giao thức.
- Trả kết quả không rõ sau khi client timeout.

Chính sách cần xét loại lỗi và hợp đồng của dịch vụ phụ thuộc. Không phải mọi lỗi HTTP hoặc mọi lỗi kết nối đều retry an toàn.

### 6.4. Mạng và phân giải tên

DNS lỗi, route không có, kết nối bị reset hoặc mạng bị partition có thể làm thao tác thất bại. Một số lỗi tự hết, một số phản ánh cấu hình hoặc hạ tầng sai. Cần ghi endpoint, loại lỗi và thời điểm, nhưng không đưa bí mật hoặc dữ liệu nhạy cảm vào log.

### 6.5. Thời gian, chứng chỉ và đồng hồ

Đồng hồ hệ thống lệch có thể làm chứng chỉ bị coi là chưa hiệu lực/hết hạn, token hết hạn sai thời điểm hoặc deadline hoạt động không đúng. Cần phân biệt wall clock với monotonic clock và kiểm tra đồng bộ thời gian khi phù hợp.

### 6.6. Hệ điều hành, driver và thiết bị

Thiết bị có thể không được kết nối, driver không tải, phiên bản hệ điều hành thiếu tính năng hoặc chính sách sandbox chặn thao tác. Những tình huống này cần báo ở tầng vận hành hoặc cung cấp đường fallback nếu chức năng có thể suy giảm.

### 6.7. Cách xử lý lỗi môi trường

- Kiểm tra và xác thực cấu hình khi khởi động.
- Phân biệt quyền, thiếu tài nguyên và lỗi mạng.
- Retry có giới hạn với lỗi tạm thời.
- Dùng fallback khi có phương án thay thế an toàn.
- Báo vận hành khi cần thay đổi cấu hình hoặc hạ tầng.
- Không tiếp tục báo thành công nếu phụ thuộc bắt buộc chưa đáp ứng.

## 7. Lỗi lập trình (Programming Errors)

Lỗi lập trình xuất phát từ logic, cấu trúc dữ liệu, quản lý vòng đời hoặc giả định sai trong chính chương trình. Ví dụ:

- Truy cập null hoặc tham chiếu không hợp lệ.
- Vượt giới hạn mảng hoặc buffer.
- Dùng tài nguyên sau khi đã đóng.
- Giải phóng hai lần.
- Data race hoặc deadlock.
- Chuyển trạng thái không hợp lệ.
- Vi phạm bất biến nghiệp vụ do logic sai.
- Xử lý sai partial I/O hoặc kết quả timeout.
- Không xử lý một trường hợp mà API có thể trả về.

### 7.1. Lỗi phát hiện được và lỗi tiềm ẩn

Một số lỗi được runtime hoặc hệ điều hành phát hiện ngay, ví dụ truy cập bộ nhớ không hợp lệ trong môi trường có kiểm tra. Một số lỗi khác tạo ra kết quả sai nhưng chương trình vẫn chạy, như tính sai công thức hoặc bỏ sót một nhánh cập nhật.

### 7.2. Invariant violation

Invariant là điều kiện phải luôn đúng tại các điểm xác định trong chương trình. Ví dụ:

- Số phần tử trong queue không âm.
- Một request chỉ có một trạng thái kết thúc.
- Một socket chỉ được owner đóng một lần.
- Tổng phân bổ không vượt giới hạn đã cam kết.

Nếu invariant bị vi phạm, đây thường là dấu hiệu lỗi logic, race hoặc dữ liệu đã bị hỏng. Không nên chỉ sửa giá trị quan sát được rồi tiếp tục nếu không biết trạng thái nào còn đáng tin cậy.

### 7.3. Lỗi lập trình không nên retry mù quáng

Nếu một hàm luôn truy cập ngoài giới hạn hoặc luôn đi vào nhánh trạng thái không hợp lệ, retry cùng thao tác thường chỉ lặp lại lỗi. Cần ghi lại ngữ cảnh, cô lập phạm vi ảnh hưởng và sửa nguyên nhân.

### 7.4. Fail fast có chọn lọc

Fail fast nghĩa là dừng sớm khi phát hiện trạng thái mà chương trình không thể tiếp tục một cách đáng tin cậy. Điều này phù hợp với invariant quan trọng bị phá vỡ hoặc trạng thái bộ nhớ không an toàn.

Không nên fail toàn bộ tiến trình vì mọi lỗi người dùng hoặc mọi lỗi phụ thuộc. Phạm vi dừng cần tương ứng phạm vi trạng thái đã bị ảnh hưởng:

- Từ chối một request nếu chỉ request đó sai.
- Dừng một worker nếu trạng thái worker bị hỏng và có thể cô lập.
- Khởi động lại một thành phần nếu supervisor có thể phục hồi trạng thái sạch.
- Dừng tiến trình nếu tiếp tục có nguy cơ làm hỏng dữ liệu hoặc gây mất an toàn.

## 8. Phân biệt lỗi theo nhiều chiều

Chỉ gắn một nhãn “data/resource/environment/programming” có thể chưa đủ để chọn cách xử lý. Có thể bổ sung các chiều:

| Chiều phân loại | Câu hỏi |
| --- | --- |
| **Transient / persistent** | Lỗi có thể tự hết hay cần thay đổi dữ liệu/cấu hình/mã? |
| **Retryable** | Thử lại có khả năng thành công và có an toàn không? |
| **Expected / unexpected** | Đây có phải tình huống nằm trong hợp đồng bình thường? |
| **Scope** | Ảnh hưởng một trường, một request, một worker hay toàn tiến trình? |
| **Severity** | Có làm mất dữ liệu, vi phạm bảo mật hoặc ngừng dịch vụ không? |
| **Action required** | Người dùng, vận hành hay nhà phát triển cần làm gì? |
| **Outcome known** | Hệ thống biết thao tác chưa xảy ra, đã xảy ra hay chưa rõ? |

### 8.1. Retryable không đồng nghĩa transient

Một lỗi có thể tạm thời nhưng retry không an toàn nếu thao tác đã tạo tác dụng phụ trước khi client mất phản hồi. Ngược lại, một thao tác thất bại do xung đột phiên bản có thể được thử lại sau khi đọc và hợp nhất trạng thái mới.

### 8.2. Expected không đồng nghĩa có thể bỏ qua

Hết timeout có thể là tình huống đã dự kiến, nhưng vẫn cần trả lỗi, giải phóng tài nguyên và cập nhật trạng thái request. “Đã tính đến” không có nghĩa “không cần xử lý”.

### 8.3. Scope quyết định phạm vi phục hồi

Một bản ghi sai có thể được cách ly mà không dừng batch. Một lỗi invariant trong cấu trúc dùng chung có thể yêu cầu dừng worker hoặc tiến trình. Cần tránh cả hai cực: phục hồi quá rộng và tiếp tục quá xa.

## 9. Phát hiện lỗi ở đúng ranh giới

Lỗi nên được phát hiện càng gần nơi có đủ thông tin để xác định nguyên nhân càng tốt, nhưng việc phản hồi cần được thực hiện ở ranh giới phù hợp.

### 9.1. Ranh giới đầu vào

Kiểm tra cấu trúc, kiểu, kích thước, miền giá trị và quyền của dữ liệu khi nó đi vào hệ thống. Validate sớm giúp lỗi dữ liệu không lan vào các tầng sâu.

### 9.2. Ranh giới tài nguyên

Khi cấp phát bộ nhớ, mở socket, lấy kết nối hoặc submit worker, kiểm tra kết quả ngay. Không giả định tài nguyên luôn có sẵn.

### 9.3. Ranh giới phụ thuộc

Khi gọi hệ điều hành hoặc dịch vụ ngoài, chuyển lỗi nền tảng thành mô hình lỗi mà tầng ứng dụng hiểu được, đồng thời giữ nguyên nguyên nhân gốc để chẩn đoán.

### 9.4. Ranh giới nghiệp vụ

Kiểm tra bất biến và điều kiện nghiệp vụ trước khi commit. Nếu một thao tác cần cập nhật nhiều trường, dùng transaction hoặc cơ chế đồng bộ để kiểm tra và cập nhật như một đơn vị phù hợp.

### 9.5. Ranh giới tiến trình

Ở tầng cao nhất, quyết định request thất bại, worker bị thay thế, dịch vụ suy giảm hay tiến trình cần dừng. Không nên để từng tầng tự đưa ra quyết định shutdown toàn hệ thống mà không có chính sách chung.

## 10. Hợp đồng lỗi có cấu trúc

Một lỗi hữu ích cho cả chương trình và người vận hành cần nhiều thông tin hơn một chuỗi văn bản chung.

Một mô hình khái niệm:

~~~text
Error {
    category: RESOURCE
    code: CONNECTION_POOL_EXHAUSTED
    retryable: true
    severity: DEGRADED
    operation: "acquire-connection"
    resource: "primary-database-pool"
    requestId: "req-..."
    cause: "pool-at-capacity"
    userMessage: "Dịch vụ đang bận, hãy thử lại sau"
}
~~~

Các trường có thể gồm:

- Category và code ổn định.
- Thao tác hoặc thành phần gặp lỗi.
- Nguyên nhân gốc hoặc lỗi nền tảng.
- Retryability và điều kiện retry.
- Severity và phạm vi ảnh hưởng.
- Request ID, operation ID hoặc correlation ID.
- Thời điểm và deadline liên quan.
- Thông điệp an toàn cho người dùng.
- Ngữ cảnh kỹ thuật dành cho log nội bộ.

Không phải hệ thống nào cũng cần tất cả trường. Điều quan trọng là mã lỗi ổn định, nguyên nhân không bị mất và thông tin nhạy cảm không bị lộ ra ngoài.

### 10.1. Error code ổn định hơn câu chữ

Ứng dụng khác có thể dựa vào mã lỗi để quyết định retry, hiển thị hướng dẫn hoặc thống kê. Câu chữ có thể thay đổi theo ngôn ngữ hoặc phiên bản; không nên dùng nội dung thông báo làm giao thức máy-máy.

### 10.2. Giữ nguyên cause

Khi chuyển lỗi từ tầng hệ điều hành lên tầng nghiệp vụ, có thể bổ sung ngữ cảnh nhưng nên giữ nguyên nguyên nhân gốc. Ví dụ, request failed cần giữ thông tin rằng nguyên nhân là DNS resolution, permission denied hay connection timeout.

### 10.3. Không trả chi tiết nội bộ cho người dùng

Stack trace, đường dẫn nội bộ, địa chỉ máy chủ, token, query hoặc thông tin xác thực có thể nhạy cảm. User-facing message nên mô tả hành động cần thiết; chi tiết kỹ thuật được lưu ở kênh vận hành có kiểm soát.

## 11. Cơ chế biểu diễn lỗi không phải là phân loại lỗi

Một runtime hoặc API có thể biểu diễn lỗi bằng:

- Mã trả về.
- Exception hoặc error object.
- Signal hoặc event.
- Trạng thái trong completion record.
- Giá trị sentinel hoặc kết quả phân biệt thành công/thất bại.
- Trạng thái tiến trình hoặc mã thoát.

Đó là **cách truyền thông tin lỗi**, không phải nguyên nhân của lỗi. Ví dụ, cùng một mã trả về thất bại có thể đại diện cho lỗi dữ liệu, lỗi tài nguyên hoặc lỗi môi trường tùy API.

### 11.1. Exception

Exception có thể giúp truyền lỗi qua nhiều tầng mà không phải kiểm tra mã trả về ở mọi dòng. Tuy nhiên, cần xác định exception nào là tình huống dự kiến, exception nào là lỗi bất ngờ và ranh giới nào phải bắt/biến đổi chúng.

Không nên bắt mọi exception rồi bỏ qua. Điều đó có thể che lỗi lập trình và làm chương trình tiếp tục với trạng thái không hợp lệ.

### 11.2. Error code và status

Mã trả về phù hợp với API hệ thống, thư viện hoặc giao thức cần kết quả tường minh. Cần phân biệt thành công, thất bại, không có dữ liệu, would-block, EOF và trạng thái retryable nếu API quy định.

### 11.3. Signal và event

Signal/event có thể báo rằng một điều kiện hoặc lỗi đã xảy ra. Handler vẫn cần lấy trạng thái chi tiết qua API tương ứng; notification không nhất thiết chứa toàn bộ nguyên nhân.

### 11.4. Exit code

Exit code giúp tiến trình cha, scheduler hoặc supervisor biết tiến trình kết thúc theo trạng thái nào. Nên định nghĩa nhóm mã thoát ổn định và không nhồi toàn bộ chẩn đoán vào một số duy nhất.

## 12. Retry có kiểm soát

Retry là thử lại thao tác sau một thất bại. Nó hữu ích với lỗi tạm thời nhưng có thể làm sự cố nặng hơn nếu dùng sai.

### 12.1. Điều kiện để retry

Trước khi retry, cần trả lời:

1. Lỗi có khả năng tạm thời không?
2. Thao tác trước có thể đã tạo tác dụng phụ chưa?
3. Retry có idempotent hoặc có khóa chống trùng không?
4. Còn thời gian trong deadline không?
5. Retry có làm tăng tải lên hệ thống đang quá tải không?
6. Có giới hạn số lần và khoảng chờ không?

### 12.2. Exponential backoff và jitter

Một chính sách thường gặp là tăng dần khoảng chờ giữa các lần retry và thêm jitter để nhiều client không đồng loạt thử lại:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
wait = randomBetween(0, delay)
retryUntil(deadline)
~~~

Đây là mã giả minh họa. Cần giới hạn số lần, tổng thời gian và mức ngẫu nhiên. Nếu dịch vụ phụ thuộc trả hướng dẫn retry-after, nên tôn trọng hợp đồng đó trong giới hạn deadline.

### 12.3. Không retry lỗi không thể tự hết

Ví dụ, dữ liệu sai schema, quyền truy cập bị từ chối hoặc lỗi logic xác định thường không tự hết khi chờ. Retry cùng yêu cầu chỉ tiêu tốn tài nguyên.

### 12.4. Retry có thể khuếch đại quá tải

Khi dịch vụ đã quá tải, nhiều client retry cùng lúc có thể tạo thêm tải và làm dịch vụ khó phục hồi. Backoff, jitter, giới hạn đồng thời, circuit breaker và admission control giúp tránh retry storm.

## 13. Idempotency và kết quả không rõ

Một thao tác **idempotent** khi thực hiện lặp lại với cùng ý nghĩa không làm thay đổi kết quả cuối ngoài lần đầu. Đọc một giá trị thường có thể idempotent; tạo đơn hàng hoặc trừ tiền thường không tự idempotent nếu không có cơ chế chống trùng.

### 13.1. Timeout không cho biết thao tác chưa xảy ra

Client có thể timeout sau khi server đã commit nhưng trước khi phản hồi tới client. Client không biết kết quả là thành công hay thất bại. Retry mù quáng có thể tạo giao dịch thứ hai.

### 13.2. Idempotency key

Một request có thể mang ID ổn định. Server lưu kết quả hoặc trạng thái xử lý theo ID đó; lần retry cùng ID được nhận diện là cùng một thao tác nghiệp vụ.

~~~text
handle(request):
    if resultStore.contains(request.idempotencyKey):
        return resultStore.get(request.idempotencyKey)

    result = performOperation(request)
    resultStore.save(request.idempotencyKey, result)
    return result
~~~

Đây là mô hình khái niệm. Trong triển khai, thao tác nghiệp vụ và lưu idempotency record cần được phối hợp bằng transaction hoặc giao thức nhất quán để tránh crash giữa hai bước.

### 13.3. Exactly-once cần một hợp đồng rộng hơn

Một lần gửi mạng hoặc một lần nhận message không tự bảo đảm nghiệp vụ chỉ xảy ra đúng một lần. Thường cần kết hợp at-least-once delivery với deduplication, transaction, idempotency hoặc trạng thái bền vững.

## 14. Fallback và graceful degradation

Khi một thành phần không sẵn sàng, chương trình có thể dùng phương án thay thế nếu vẫn giữ được hợp đồng quan trọng.

Ví dụ:

- Dùng cache đọc khi dịch vụ dữ liệu chính tạm thời không truy cập được.
- Tắt một tính năng tùy chọn khi dịch vụ phụ trợ lỗi.
- Trả kết quả gần đúng nếu nghiệp vụ cho phép.
- Dùng hàng đợi bền vững để trì hoãn công việc.
- Chuyển sang chế độ chỉ đọc khi không thể ghi an toàn.

### 14.1. Fallback phải có điều kiện

Cache có thể cũ; kết quả gần đúng có thể không phù hợp với giao dịch tài chính; hàng đợi trì hoãn không giải quyết được deadline ngắn. Fallback cần nói rõ dữ liệu nào có thể cũ, thao tác nào bị tắt và trạng thái nào được phép trả.

### 14.2. Không che lỗi bằng giá trị mặc định

Trả về danh sách rỗng khi database lỗi có thể khiến người dùng tưởng rằng không có dữ liệu. Trả về số 0 khi phép tính thất bại có thể gây sai nghiệp vụ. Chỉ dùng default khi đó là giá trị có ý nghĩa theo hợp đồng.

### 14.3. Circuit breaker

Circuit breaker theo dõi lỗi của một phụ thuộc. Khi lỗi vượt ngưỡng, nó tạm ngừng gửi request mới tới phụ thuộc để tránh làm hệ thống quá tải, sau đó thử lại có kiểm soát.

Các trạng thái khái niệm:

~~~text
CLOSED -> OPEN -> HALF_OPEN
   ^                 |
   +---- success ---+
          failure -> OPEN
~~~

Circuit breaker không sửa lỗi của phụ thuộc. Nó bảo vệ hệ thống gọi khỏi việc liên tục chờ một dịch vụ đang lỗi và tạo điều kiện phục hồi.

### 14.4. Bulkhead

Bulkhead tách tài nguyên theo nhóm công việc hoặc phụ thuộc. Nếu một nhóm bị chặn, nhóm khác vẫn có cơ hội tiến triển. Ví dụ, pool riêng cho truy vấn chậm và công việc CPU giúp một loại lỗi không chiếm hết worker dùng chung.

## 15. Transaction, rollback và compensation

Khi một thao tác gồm nhiều bước, lỗi giữa chừng có thể để lại trạng thái một phần. Cần xác định cách đưa hệ thống về trạng thái hợp lệ.

### 15.1. Rollback

Rollback hoàn tác các thay đổi chưa commit trong phạm vi transaction có hỗ trợ. Nó phù hợp khi các bước có thể được thực hiện trong cùng một ranh giới giao dịch.

### 15.2. Compensation

Trong hệ thống phân tán hoặc quy trình kéo dài, không phải mọi bước đều có thể rollback kỹ thuật. Có thể cần một thao tác bù để khôi phục ý nghĩa nghiệp vụ, ví dụ hủy đặt chỗ đã tạo hoặc hoàn tiền cho một giao dịch đã ghi nhận.

Compensation không nhất thiết xóa lịch sử. Nó tạo một sự kiện mới để đưa trạng thái nghiệp vụ về kết quả chấp nhận được.

### 15.3. Saga

Saga là cách tổ chức một quy trình nhiều bước thành các transaction cục bộ, mỗi bước có hành động bù tương ứng khi quy trình thất bại. Saga cần xử lý retry, duplicate, timeout và trường hợp hành động bù cũng thất bại.

### 15.4. Checkpoint và phục hồi

Với tác vụ dài, có thể lưu checkpoint sau các bước đã hoàn tất. Khi tiến trình dừng, hệ thống có thể tiếp tục từ checkpoint thay vì làm lại toàn bộ. Checkpoint cần được ghi bền vững và nhất quán với dữ liệu đã commit.

## 16. Xử lý trạng thái một phần và lỗi không rõ kết quả

Một thao tác có thể thất bại sau khi đã tạo một phần tác dụng:

- Ghi được một phần tệp.
- Gửi được một phần thông điệp.
- Cập nhật một dịch vụ nhưng chưa cập nhật dịch vụ khác.
- Tạo tài nguyên rồi lỗi trước khi trả handle cho caller.
- Commit thành công nhưng mất phản hồi.

### 16.1. Không báo thành công khi chưa đủ điều kiện

Nếu một quy trình gồm nhiều bước, chỉ công bố thành công khi các điều kiện commit đã được thỏa mãn. Nếu một phần công việc đã xảy ra nhưng chưa hoàn tất, trạng thái nên thể hiện PENDING, PARTIAL hoặc UNKNOWN theo hợp đồng thay vì giả vờ thành công/thất bại hoàn toàn.

### 16.2. Lưu tiến trình và operation ID

Operation ID giúp tra cứu trạng thái khi client không biết kết quả. Hệ thống có thể cung cấp API truy vấn tiến trình hoặc kết quả theo ID thay vì yêu cầu client tạo một thao tác mới.

### 16.3. Phục hồi phải có tính lặp an toàn

Nếu worker khởi động lại và tiếp tục từ checkpoint, mỗi bước cần nhận diện bước đã hoàn tất hay chưa. Dùng sequence, transaction, idempotency hoặc trạng thái durable để tránh lặp tác dụng phụ.

## 17. Cleanup tài nguyên khi có lỗi

Khi một thao tác thất bại, chương trình vẫn phải giải phóng tài nguyên đã lấy trước đó. Đây là phần quan trọng của error handling.

Ví dụ:

~~~text
resourceA = acquireA()
resourceB = acquireB()

try:
    performOperation(resourceA, resourceB)
finally:
    releaseIfOwned(resourceB)
    releaseIfOwned(resourceA)
~~~

### 17.1. Cleanup theo thứ tự ngược

Nếu tài nguyên B phụ thuộc A, thường cần giải phóng B trước rồi mới giải phóng A. Thứ tự cleanup phải theo quan hệ phụ thuộc, không chỉ theo thứ tự tên biến.

### 17.2. Partial initialization

Nếu khởi tạo nhiều tài nguyên và bước thứ ba thất bại, hai bước trước có thể đã thành công. Cần lưu rõ tài nguyên nào đã được tạo và chỉ cleanup những tài nguyên đang thuộc quyền sở hữu.

### 17.3. Cleanup cũng có thể thất bại

Đóng socket, flush dữ liệu hoặc giải phóng tài nguyên có thể trả lỗi. Cần quyết định lỗi cleanup có làm thay đổi kết quả chính hay chỉ được ghi nhận bổ sung.

Không nên để lỗi cleanup che mất nguyên nhân chính đã làm thao tác thất bại. Có thể giữ lỗi chính làm primary cause và đính kèm cleanup error.

### 17.4. Cleanup phải an toàn khi gọi lặp nếu kiến trúc cần

Trong luồng hủy, timeout và shutdown có thể cùng yêu cầu cleanup. State machine hoặc ownership guard giúp chỉ một đường thực hiện giải phóng thực tế, tránh double-close và double-free.

## 18. Propagation: truyền lỗi qua các tầng

Một lỗi thường đi qua nhiều tầng:

~~~text
Hệ điều hành / thư viện
          |
          v
Adapter hoặc runtime boundary
          |
          v
Service / domain logic
          |
          v
API hoặc giao diện người dùng
          |
          v
Log, metric và trace
~~~

Mỗi tầng nên bổ sung ngữ cảnh phù hợp mà không làm mất nguyên nhân gốc.

### 18.1. Chuyển lỗi ở ranh giới

Ví dụ, một lỗi hệ thống khi mở tệp có thể được chuyển thành lỗi domain như REPORT_STORAGE_UNAVAILABLE, kèm cause gốc permission denied hoặc disk full. Caller nghiệp vụ không cần phụ thuộc trực tiếp vào mã lỗi của mọi hệ điều hành.

### 18.2. Không bắt rồi bỏ qua

Đoạn xử lý kiểu “catch all rồi tiếp tục” có thể biến lỗi lập trình thành dữ liệu sai hoặc làm mất thông tin chẩn đoán. Nếu không thể phục hồi ở tầng hiện tại, hãy truyền lỗi lên tầng có đủ ngữ cảnh để quyết định.

### 18.3. Chỉ xử lý lỗi tại nơi có thể đưa ra quyết định

Một tầng thấp có thể biết socket đã đóng nhưng không biết request có thể retry hay không. Tầng cao hơn có thể biết nghiệp vụ idempotent, deadline và tác dụng phụ. Hãy giữ thông tin kỹ thuật ở dưới và để chính sách phục hồi ở tầng có đủ ngữ cảnh.

### 18.4. Chuyển lỗi không làm thay đổi sự thật

Khi ánh xạ lỗi, không được biến timeout thành “không tìm thấy” hoặc biến lỗi quyền thành “dữ liệu rỗng” chỉ để caller dễ xử lý. Mã lỗi mới cần giữ đúng ý nghĩa và cause.

## 19. Phạm vi cô lập và phục hồi

Phục hồi tốt cần giới hạn phạm vi ảnh hưởng.

| Phạm vi lỗi | Ví dụ | Phản ứng có thể phù hợp |
| --- | --- | --- |
| Trường dữ liệu | Một trường không hợp lệ | Từ chối trường hoặc bản ghi |
| Một bản ghi | Checksum sai | Cách ly bản ghi, xử lý các bản ghi khác nếu an toàn |
| Một request | Timeout hoặc đầu vào sai | Kết thúc request và cleanup tài nguyên của nó |
| Một worker | Worker gặp trạng thái không thể tiếp tục | Cô lập, ghi chẩn đoán và thay worker nếu trạng thái chung an toàn |
| Một pool/phụ thuộc | Database hoặc pool kết nối lỗi | Circuit breaker, bulkhead, giảm tải |
| Một tiến trình | Invariant quan trọng bị phá vỡ | Dừng có kiểm soát hoặc để supervisor khởi động lại |
| Toàn hệ thống | Mất phụ thuộc thiết yếu hoặc dữ liệu không đáng tin cậy | Chuyển chế độ bảo trì, fail closed hoặc phục hồi theo kế hoạch |

### 19.1. Không phục hồi rộng hơn mức cần thiết

Một bản ghi sai không nên làm dừng cả batch nếu có thể cách ly an toàn. Một lỗi request không nên làm dừng toàn dịch vụ. Phạm vi cô lập nhỏ giúp tăng tính sẵn sàng.

### 19.2. Không phục hồi hẹp hơn mức an toàn

Nếu lỗi đã làm hỏng cấu trúc dùng chung, chỉ trả lỗi cho một request rồi tiếp tục dùng cấu trúc đó có thể gây lỗi dây chuyền. Khi không thể chứng minh trạng thái còn đúng, cần dừng hoặc tái tạo thành phần ở phạm vi thích hợp.

### 19.3. Supervisor và restart

Một supervisor có thể phát hiện tiến trình con kết thúc bất thường rồi khởi động lại. Restart chỉ có ích khi:

- Trạng thái có thể phục hồi từ nguồn bền vững.
- Công việc đang xử lý có thể retry an toàn hoặc được đánh dấu chưa rõ.
- Tiến trình mới không lặp tác dụng phụ.
- Nguyên nhân môi trường không còn hoặc có chính sách backoff.

Restart liên tục một tiến trình luôn lỗi có thể tạo crash loop. Cần giới hạn tần suất, ghi nhận exit reason và chuyển sang trạng thái cần can thiệp nếu vượt ngưỡng.

## 20. Graceful degradation và chế độ an toàn

Khi không thể cung cấp đầy đủ chức năng, chương trình có thể chuyển sang chế độ suy giảm:

- Chỉ đọc khi ghi không an toàn.
- Tắt tính năng phụ thuộc vào dịch vụ đang lỗi.
- Trả dữ liệu cache kèm thông tin độ mới nếu nghiệp vụ cho phép.
- Tạm dừng nhận request mới để xử lý hàng đợi hiện tại.
- Từ chối thao tác nhạy cảm khi không thể xác minh quyền hoặc trạng thái.

### 20.1. Fail open và fail closed

Với một số quyết định, hệ thống phải chọn:

- **Fail open:** tiếp tục cho phép hoạt động khi không thể xác minh một điều kiện.
- **Fail closed:** từ chối hoạt động khi không thể xác minh.

Chọn lựa phụ thuộc rủi ro. Ví dụ, nếu không thể xác minh quyền truy cập thì thường cần fail closed. Với một tính năng hiển thị không thiết yếu, có thể cho phép fallback để tiếp tục phần còn lại.

### 20.2. Degradation phải được công bố rõ

Nếu trả dữ liệu cũ, kết quả gần đúng hoặc tắt một phần tính năng, giao diện và API nên thể hiện trạng thái phù hợp. Không nên trả một phản hồi trông như đầy đủ trong khi đã bỏ qua một bước bắt buộc.

## 21. Timeout, deadline và cancellation

Timeout là một giới hạn thời gian chờ; deadline là thời điểm cuối cùng mà toàn bộ thao tác cần hoàn tất; cancellation là yêu cầu dừng công việc. Chúng liên quan nhưng không đồng nghĩa.

### 21.1. Timeout cần có ngân sách

Một request có thể gọi nhiều dịch vụ nối tiếp. Nếu mỗi lần gọi có timeout riêng dài hơn thời gian còn lại, tổng thời gian có thể vượt deadline. Nên truyền deadline hoặc ngân sách thời gian còn lại qua các tầng.

### 21.2. Timeout không chứng minh thao tác chưa xảy ra

Đặc biệt với mạng, client timeout có thể xảy ra sau khi server đã commit. Cần operation ID hoặc idempotency để truy vấn và retry an toàn.

### 21.3. Cancellation phải lan truyền có kiểm soát

Khi request bị hủy, các tác vụ con và I/O đang chờ cần nhận yêu cầu cancellation nếu API hỗ trợ. Nhưng cần chờ trạng thái cuối trước khi giải phóng tài nguyên mà chúng còn sử dụng.

### 21.4. Không retry sau deadline đã hết

Nếu request đã hết thời gian cho phép, retry có thể tạo thêm tải nhưng không còn cơ hội trả kết quả đúng hạn. Có thể ghi nhận công việc để xử lý nền nếu hợp đồng cho phép, còn không nên kết thúc request.

## 22. Logging, metrics và tracing cho lỗi

Chẩn đoán cần trả lời: lỗi gì, xảy ra ở đâu, ảnh hưởng ai, lặp lại bao nhiêu lần và có phục hồi được không.

### 22.1. Structured logging

Một bản ghi có cấu trúc có thể gồm:

~~~text
timestamp=...
level=ERROR
category=ENVIRONMENT
code=DEPENDENCY_TIMEOUT
operation=load-profile
request_id=req-...
dependency=profile-service
attempt=2
retryable=true
cause=connect-timeout
~~~

Trường cụ thể phụ thuộc hệ thống. Nên tránh ghi password, token, khóa bí mật, payload nhạy cảm hoặc dữ liệu cá nhân không cần thiết.

### 22.2. Metrics

Các metric hữu ích:

- Số lỗi theo category và code.
- Tỷ lệ lỗi trên tổng request.
- Số lần retry và retry thành công.
- Số request timeout/cancel.
- Queue depth và thời gian chờ tài nguyên.
- Số handle/socket đang mở.
- Mức dùng bộ nhớ, CPU, disk và connection pool.
- Số lần circuit breaker mở.
- Số worker hoặc tiến trình restart.

Không nên đưa request ID hoặc thông điệp lỗi tự do làm label có cardinality cao. Dùng mã lỗi ổn định và nhóm tài nguyên phù hợp.

### 22.3. Tracing

Trace giúp nối lỗi qua nhiều tầng hoặc dịch vụ. Nên gắn span cho thao tác phụ thuộc, retry, transaction và cleanup. Điều này giúp phân biệt lỗi phát sinh ở ứng dụng với lỗi từ dịch vụ bên ngoài.

### 22.4. Phân biệt lỗi người dùng với lỗi hệ thống

Dashboard nên tách validation error dự kiến khỏi lỗi tài nguyên, lỗi môi trường và lỗi lập trình. Nếu gộp mọi trường hợp vào một tỷ lệ error duy nhất, đội vận hành có thể đánh giá sai mức độ sự cố.

## 23. Kiểm thử đường lỗi và khả năng phục hồi

Một chương trình chỉ được kiểm thử trên đường thành công thường có nhiều lỗi ẩn trong cleanup, timeout và trạng thái một phần.

### 23.1. Kiểm thử dữ liệu

- Trường thiếu, sai kiểu, sai định dạng và ngoài miền.
- Payload lớn hơn giới hạn.
- Schema version cũ và mới.
- Bản ghi trùng, thiếu hoặc không nhất quán.
- Dữ liệu bị cắt cụt hoặc checksum sai.

### 23.2. Kiểm thử tài nguyên

- Cấp phát bộ nhớ thất bại.
- Hết descriptor hoặc connection pool.
- Queue đầy.
- Disk full hoặc quota exceeded.
- Khóa bị giữ lâu và worker bị chặn.
- CPU saturation và tải tăng đột biến.

### 23.3. Kiểm thử môi trường

- Tệp cấu hình thiếu hoặc sai.
- Quyền truy cập bị từ chối.
- DNS hoặc dịch vụ phụ thuộc không sẵn sàng.
- Timeout, reset kết nối và chứng chỉ không hợp lệ.
- Thiết bị hoặc mount point biến mất.
- Đồng hồ hệ thống lệch.

### 23.4. Kiểm thử lỗi lập trình

- Invariant bị vi phạm trong môi trường thử nghiệm.
- Race, deadlock và use-after-close.
- Trạng thái không hợp lệ khi hủy hoặc shutdown.
- Lỗi ở mọi điểm giữa quy trình nhiều bước.
- Duplicate completion và callback đến muộn.

### 23.5. Fault injection

Fault injection chủ động tạo điều kiện lỗi để kiểm tra phản ứng. Có thể làm một lần gọi phụ thuộc timeout, một lần cấp phát thất bại, một thao tác ghi chỉ hoàn tất một phần hoặc worker bị dừng giữa hai bước.

Nên dùng môi trường thử nghiệm và kiểm soát phạm vi. Mục tiêu là xác minh hệ thống giữ được bất biến, cleanup đúng và báo lỗi có thể chẩn đoán.

### 23.6. Kiểm tra phục hồi, không chỉ kiểm tra lỗi được phát hiện

Sau khi tạo lỗi, cần xác minh:

- Tài nguyên có được giải phóng không?
- Dữ liệu có còn nhất quán không?
- Request có trạng thái cuối rõ không?
- Retry có tạo tác dụng phụ trùng không?
- Thành phần có trở lại phục vụ bình thường không?
- Có log/metric đủ để hiểu chuyện gì xảy ra không?

## 24. Ví dụ tổng hợp: xử lý một yêu cầu tạo báo cáo

Giả sử dịch vụ nhận yêu cầu tạo báo cáo, đọc dữ liệu từ database, ghi tệp kết quả và trả đường dẫn cho người dùng.

### 24.1. Các lỗi có thể xảy ra

| Bước | Lỗi | Nhóm chính | Phản ứng |
| --- | --- | --- | --- |
| Nhận request | Thiếu khoảng thời gian | Dữ liệu | Từ chối và yêu cầu sửa |
| Validate | Ngày kết thúc trước ngày bắt đầu | Dữ liệu | Trả lỗi nghiệp vụ |
| Lấy kết nối | Pool hết slot tạm thời | Tài nguyên | Chờ có giới hạn hoặc từ chối có kiểm soát |
| Truy vấn | Database timeout | Môi trường | Retry có giới hạn nếu thao tác an toàn |
| Xử lý | Công thức tính sai invariant | Lập trình | Ghi chẩn đoán, dừng request hoặc thành phần phù hợp |
| Ghi tệp | Disk full | Tài nguyên/môi trường | Không công bố file dở; báo vận hành |
| Trả phản hồi | Client đã ngắt kết nối | Môi trường/giao tiếp | Dọn tài nguyên; lưu kết quả nếu hợp đồng hỗ trợ truy vấn lại |

### 24.2. Quy trình có trạng thái

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
DATA_LOADED
   |
   v
REPORT_BUILT
   |
   v
FILE_COMMITTED
   |
   v
COMPLETED

Any step may transition to:
FAILED / CANCELLED / TIMED_OUT
~~~

Không nên trả trạng thái COMPLETED trước khi tệp đã được ghi và commit theo hợp đồng. Nếu ghi tệp thất bại giữa chừng, tệp tạm cần được dọn hoặc cách ly; không để người dùng tải một kết quả chưa hoàn chỉnh.

### 24.3. Retry và truy vấn trạng thái

Nếu client timeout sau khi server đã commit file, request có thể được truy vấn lại bằng operation ID. Nếu client gửi lại cùng idempotency key, server có thể trả kết quả đã lưu thay vì tạo báo cáo thứ hai.

## 25. Quy trình chọn cách xử lý lỗi

Khi nhận một lỗi, có thể dùng trình tự sau:

1. **Xác định sự thật:** thao tác đã xảy ra, chưa xảy ra hay kết quả chưa rõ?
2. **Phân loại nguyên nhân:** dữ liệu, tài nguyên, môi trường hay lập trình.
3. **Xác định tính chất:** transient/persistent, expected/unexpected, retryable hay không.
4. **Xác định phạm vi:** một bản ghi, request, worker, phụ thuộc hay tiến trình.
5. **Bảo vệ trạng thái:** dừng thao tác nguy hiểm, giữ invariant và ngăn tác dụng phụ lặp.
6. **Cleanup:** giải phóng tài nguyên theo ownership và thứ tự phụ thuộc.
7. **Chọn phản ứng:** từ chối, retry, fallback, rollback, compensation, cách ly, restart hoặc fail fast.
8. **Truyền lỗi:** giữ cause, mã lỗi ổn định và ngữ cảnh cần thiết.
9. **Quan sát:** ghi log, metric và trace mà không làm lộ dữ liệu nhạy cảm.
10. **Xác nhận phục hồi:** kiểm tra trạng thái sau lỗi và khả năng tiếp tục phục vụ.

## 26. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Mọi lỗi đều nên retry.”**  
Lỗi dữ liệu hoặc lỗi lập trình thường không tự hết; retry có thể lặp tác dụng phụ hoặc làm quá tải.

**Nhầm lẫn 2 — “Transient nghĩa là retry luôn an toàn.”**  
Thao tác có thể đã commit trước khi phản hồi bị mất. Cần xét idempotency và outcome.

**Nhầm lẫn 3 — “Lỗi dữ liệu chỉ là lỗi người dùng.”**  
Dữ liệu lưu trữ bị hỏng, schema không tương thích hoặc trạng thái không nhất quán cũng là lỗi dữ liệu.

**Nhầm lẫn 4 — “Hết tài nguyên luôn là lỗi môi trường.”**  
Có thể do leak, queue không giới hạn hoặc thuật toán tạo quá nhiều công việc; nguyên nhân gốc nằm trong chương trình.

**Nhầm lẫn 5 — “Cấu hình sai là lỗi lập trình.”**  
Mã có thể đúng nhưng môi trường triển khai cung cấp cấu hình không đáp ứng hợp đồng.

**Nhầm lẫn 6 — “Bắt exception rồi tiếp tục là phục hồi.”**  
Nếu trạng thái đã hỏng, tiếp tục có thể tạo lỗi dây chuyền. Cần xác định phạm vi và tính nhất quán.

**Nhầm lẫn 7 — “Rollback luôn hoàn tác được mọi thứ.”**  
Tác dụng phụ ở dịch vụ ngoài hoặc thao tác đã commit có thể cần compensation thay vì rollback kỹ thuật.

**Nhầm lẫn 8 — “Timeout nghĩa là thao tác chưa xảy ra.”**  
Client có thể mất phản hồi sau khi server đã hoàn tất. Cần truy vấn trạng thái hoặc idempotency key.

**Nhầm lẫn 9 — “Giá trị mặc định giúp chương trình luôn tiếp tục.”**  
Default sai ý nghĩa có thể che lỗi và tạo dữ liệu nghiệp vụ sai.

**Nhầm lẫn 10 — “Restart luôn sửa được lỗi.”**  
Restart không sửa dữ liệu hỏng, cấu hình sai hoặc lỗi logic lặp lại; có thể tạo crash loop.

**Nhầm lẫn 11 — “Cleanup là việc phụ sau khi xử lý lỗi.”**  
Không cleanup đúng có thể gây leak, double-close hoặc làm lần xử lý tiếp theo thất bại.

**Nhầm lẫn 12 — “Một mã lỗi chung là đủ.”**  
Caller và vận hành cần mã ổn định, category, cause và ngữ cảnh để chọn hành động đúng.

## 27. Tự kiểm tra kiến thức

### Tình huống A: dữ liệu sai định dạng

Một request gửi ngày tháng không thể phân tích. Có nên retry cùng payload sau vài giây?

**Gợi ý:** không. Đây là lỗi dữ liệu có tính chất lâu dài với cùng payload; trả lỗi xác thực để người gửi sửa.

### Tình huống B: connection pool đầy

Một request không lấy được kết nối vì tất cả slot đang bận. Cần kiểm tra gì trước khi retry?

**Gợi ý:** xem queue wait, deadline, thời gian giữ connection và liệu pool có bị leak hoặc quá tải. Retry/chờ cần giới hạn và có backpressure.

### Tình huống C: permission denied

Chương trình không đọc được tệp cấu hình do thiếu quyền. Đây thuộc nhóm nào và nên phản ứng ra sao?

**Gợi ý:** lỗi môi trường/quyền. Báo tài nguyên và thao tác bị từ chối; sửa quyền theo chính sách, không tự nâng quyền.

### Tình huống D: invariant bị phá vỡ

Một queue có số phần tử âm do lỗi cập nhật đồng thời. Có nên chỉ đặt lại về 0 rồi tiếp tục?

**Gợi ý:** không nếu chưa hiểu trạng thái. Đây là dấu hiệu lỗi lập trình hoặc đồng bộ; cô lập và bảo vệ dữ liệu, thu thập chẩn đoán.

### Tình huống E: timeout sau commit

Client timeout khi tạo đơn hàng nhưng server có thể đã commit. Retry có thể tạo điều gì?

**Gợi ý:** đơn hàng trùng. Dùng idempotency key hoặc API truy vấn trạng thái theo operation ID.

### Tình huống F: ghi tệp thất bại giữa chừng

Một báo cáo chỉ được ghi một phần rồi disk full. Có nên trả đường dẫn tệp như thành công không?

**Gợi ý:** không. Chỉ công bố sau commit; tệp tạm phải được dọn hoặc cách ly.

### Tình huống G: dịch vụ phụ thuộc liên tục lỗi

Nhiều worker retry ngay lập tức tới một dịch vụ đang quá tải. Điều gì có thể xảy ra?

**Gợi ý:** retry storm làm tải tăng và kéo dài sự cố. Dùng backoff, jitter, giới hạn đồng thời và circuit breaker.

### Tình huống H: restart lặp

Supervisor khởi động lại tiến trình nhưng tiến trình luôn chết vì cấu hình thiếu. Cần thay đổi gì?

**Gợi ý:** fail startup với lỗi cấu hình rõ, giới hạn restart/backoff và yêu cầu sửa cấu hình thay vì lặp vô hạn.

## 28. Ghi nhớ cốt lõi

**Phân loại lỗi theo nguyên nhân giúp chọn cách xử lý và phạm vi phục hồi phù hợp.** Bốn nhóm chính là lỗi dữ liệu, lỗi tài nguyên, lỗi môi trường và lỗi lập trình; mỗi nhóm có đặc điểm và rủi ro khác nhau.

- Lỗi dữ liệu cần validate, từ chối, cách ly hoặc phục hồi dữ liệu; không retry nguyên payload sai.
- Lỗi tài nguyên cần giới hạn tải, cleanup, backpressure và kiểm tra leak/quota.
- Lỗi môi trường cần kiểm tra cấu hình, quyền, hệ điều hành và dịch vụ phụ thuộc; retry chỉ khi có điều kiện.
- Lỗi lập trình cần bảo vệ invariant, thu thập chẩn đoán, sửa logic hoặc cô lập phạm vi không còn đáng tin cậy.
- Transient/persistent, retryable, severity và scope là các chiều bổ sung cho phân loại nguyên nhân.
- Retry phải có deadline, giới hạn, backoff và bảo đảm idempotency khi có tác dụng phụ.
- Fallback, rollback, compensation, checkpoint và restart giải quyết những loại trạng thái khác nhau.
- Cleanup tài nguyên là một phần của xử lý lỗi; lỗi cleanup không nên che nguyên nhân chính.
- Error code ổn định, cause, request ID, log, metric và trace giúp chẩn đoán và phục hồi.
- Kiểm thử phải bao gồm dữ liệu sai, tài nguyên cạn, môi trường lỗi, trạng thái một phần và đường shutdown.

Một hệ thống vững chắc không chỉ phát hiện lỗi mà còn giữ được trạng thái nhất quán, giới hạn phạm vi ảnh hưởng và có cách phục hồi phù hợp. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
