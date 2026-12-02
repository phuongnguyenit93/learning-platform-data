# Phân biệt lỗi chương trình, lỗi thành phần và lỗi quan sát được ở dịch vụ

## 1. Vì sao cần phân biệt các lớp lỗi?

Khi một dịch vụ trả về lỗi hoặc phản hồi chậm, câu hỏi đầu tiên thường là: “Hệ thống đang hỏng ở đâu?”. Câu trả lời không phải lúc nào cũng nằm ngay tại nơi người dùng nhìn thấy vấn đề. Một API có thể trả về HTTP 503 vì cơ sở dữ liệu không phản hồi; cơ sở dữ liệu có thể chậm vì ổ đĩa đang quá tải; ổ đĩa có thể quá tải vì một thay đổi trong chương trình làm tăng số lần ghi. Triệu chứng xuất hiện ở API, nhưng nguyên nhân có thể nằm sâu hơn trong chuỗi phụ thuộc.

Trong môn **Computer Science System Foundations**, người học cần nhìn hệ thống như một tập hợp chương trình, tiến trình, luồng, hệ điều hành, phần cứng, mạng và dịch vụ phụ thuộc lẫn nhau. Phân biệt ba lớp sau giúp mô tả vấn đề chính xác hơn:

- **Lỗi trong chương trình (program error):** hành vi sai hoặc trạng thái sai phát sinh từ mã nguồn, thuật toán, cấu hình hay cách chương trình sử dụng tài nguyên.
- **Lỗi ở thành phần (component fault/error):** một thành phần của hệ thống không cung cấp hành vi mà thành phần khác mong đợi, chẳng hạn CPU, RAM, đĩa, tiến trình, mạng, cơ sở dữ liệu hoặc dịch vụ phụ thuộc.
- **Lỗi quan sát được ở dịch vụ (service failure):** dịch vụ không đáp ứng yêu cầu đã cam kết từ góc nhìn của người gọi hoặc người dùng, ví dụ không truy cập được, trả dữ liệu sai hoặc phản hồi quá chậm.

Ba lớp có liên hệ nhân quả nhưng không đồng nghĩa. Một lỗi trong chương trình có thể chưa tạo ra lỗi quan sát được nếu nhánh mã đó chưa chạy. Một thành phần có thể gặp sự cố nhưng dịch vụ vẫn hoạt động nếu có dự phòng hoặc cơ chế suy giảm có kiểm soát. Ngược lại, một dịch vụ có thể thất bại do nhiều thành phần cùng lúc gặp vấn đề.

## 2. Phân biệt fault, error và failure

Trong tài liệu về độ tin cậy, ba từ tiếng Anh *fault*, *error* và *failure* thường mô tả ba mắt xích khác nhau. Cách dịch và cách dùng có thể thay đổi giữa tài liệu, vì vậy cần xác định rõ đang nói đến nguyên nhân, trạng thái nội bộ hay kết quả bên ngoài.

- **Fault (tác nhân lỗi/khuyết tật):** nguyên nhân có khả năng làm hệ thống hoạt động sai. Ví dụ: điều kiện biên bị viết sai, cấu hình sai, một chip nhớ hỏng hoặc cáp mạng bị lỏng.
- **Error (trạng thái sai):** trạng thái nội bộ của hệ thống đã lệch khỏi trạng thái đúng do một fault kích hoạt. Ví dụ: biến đếm mang giá trị âm ngoài dự kiến, dữ liệu trong bộ nhớ bị hỏng hoặc một bản ghi đã được cập nhật dở dang.
- **Failure (sự thất bại):** dịch vụ hoặc thành phần biểu hiện hành vi không đúng với đặc tả mà bên sử dụng kỳ vọng. Ví dụ: API trả kết quả sai, từ chối yêu cầu hợp lệ hoặc không phản hồi trong thời hạn.

Có thể hình dung chuỗi cơ bản:

~~~mermaid
flowchart LR
    F["Fault<br/>Nguyên nhân"] --> E["Error<br/>Trạng thái sai"]
    E --> P["Lan truyền qua<br/>các thành phần"]
    P --> S["Failure<br/>Dịch vụ biểu hiện sai"]
~~~

Không phải mọi fault đều được kích hoạt; không phải mọi error đều lan truyền đến đầu ra; và không phải mọi lỗi thành phần đều làm dịch vụ thất bại. Những lớp đệm như kiểm tra đầu vào, kiểm tra bất biến, cô lập tiến trình, sao chép dữ liệu và chuyển hướng lưu lượng có thể ngăn chuỗi nhân quả đi đến người dùng.

Ví dụ, một lỗi trong hàm tính phí có thể tạo ra giá trị trung gian sai. Nếu kiểm tra nghiệp vụ ở tầng sau phát hiện giá trị âm và từ chối giao dịch, người dùng có thể chỉ thấy một thông báo từ chối an toàn. Nếu không có kiểm tra, hệ thống có thể ghi sai hóa đơn và gây ra failure về tính đúng đắn dữ liệu.

## 3. Lỗi trong chương trình

Lỗi chương trình xuất hiện khi mã hoặc cách chương trình được xây dựng khiến nó thực hiện hành vi khác với yêu cầu. Nó có thể được đưa vào từ giai đoạn thiết kế, lập trình, biên dịch, triển khai hoặc thay đổi cấu hình.

### 3.1. Lỗi logic và thuật toán

Chương trình chạy bình thường về mặt kỹ thuật nhưng tính toán hoặc quyết định sai:

- Dùng toán tử so sánh lớn hơn thay vì lớn hơn hoặc bằng khiến bỏ sót trường hợp ở biên.
- Sắp xếp theo chuỗi thay vì theo giá trị số.
- Tính tổng tiền trước khi áp dụng giảm giá hoặc làm tròn sai thứ tự.
- Cập nhật trạng thái đơn hàng mà không kiểm tra trạng thái hiện tại.
- Dùng đơn vị mili giây ở nơi chương trình mong đợi giây.

Những lỗi này thường khó phát hiện bằng kiểm tra đơn giản vì chương trình không nhất thiết crash. Nó có thể trả về mã thành công cùng với dữ liệu sai.

### 3.2. Lỗi xử lý dữ liệu và giao diện

Lỗi có thể xảy ra khi chương trình diễn giải dữ liệu đầu vào không đúng:

- Không kiểm tra trường bắt buộc hoặc giá trị rỗng.
- Không xử lý ký tự Unicode, múi giờ hoặc định dạng ngày.
- Giải mã thông điệp theo sai phiên bản giao thức.
- Cắt ngắn dữ liệu khi chuyển đổi kiểu.
- Xử lý dữ liệu không đáng tin cậy mà không xác thực.

Ví dụ, một dịch vụ nhận thời gian theo UTC nhưng hiểu nhầm là giờ địa phương có thể trả về lịch hẹn lệch nhiều giờ. Máy chủ vẫn chạy, kết nối vẫn thành công, nhưng kết quả nghiệp vụ sai.

### 3.3. Lỗi đồng thời

Khi nhiều luồng hoặc tiến trình truy cập dữ liệu dùng chung, thứ tự thực thi có thể tạo ra lỗi:

- **Race condition:** kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác.
- **Data race:** nhiều luồng truy cập cùng vùng nhớ, có ít nhất một thao tác ghi, mà không có đồng bộ thích hợp theo mô hình bộ nhớ của ngôn ngữ.
- **Deadlock:** các luồng chờ tài nguyên do nhau giữ nên không thể tiếp tục.
- **Lost update:** cập nhật của một luồng bị thao tác của luồng khác ghi đè.

Ví dụ, hai luồng cùng đọc số lượng tồn kho là 5, mỗi luồng trừ 4 rồi ghi lại kết quả 1. Cả hai yêu cầu có thể được xác nhận dù tổng lượng hàng được đặt là 8. Đây là lỗi trong logic phối hợp cập nhật; nó có thể trở thành lỗi toàn vẹn dữ liệu ở thành phần lưu trữ và cuối cùng thành failure nghiệp vụ.

### 3.4. Lỗi tài nguyên và vòng đời

Chương trình cũng có thể dùng tài nguyên không đúng cách:

- Rò rỉ bộ nhớ hoặc bộ mô tả tệp.
- Không đóng kết nối khi hoàn tất.
- Tạo quá nhiều luồng hoặc tiến trình.
- Giữ khóa quá lâu.
- Không giới hạn kích thước hàng đợi.
- Thử lại vô hạn khi một dịch vụ phụ thuộc đã ngừng hoạt động.

Các lỗi này có thể không biểu hiện ngay. Một chương trình rò rỉ bộ nhớ có thể hoạt động tốt trong vài giờ rồi bị hệ điều hành kết thúc khi vượt giới hạn RAM. Đây là ví dụ về một lỗi chương trình gây ra sự cố ở thành phần tiến trình và dẫn đến gián đoạn dịch vụ.

### 3.5. Lỗi cấu hình và triển khai

Một chương trình đúng vẫn có thể hoạt động sai nếu cấu hình hoặc môi trường không phù hợp:

- Kết nối nhầm cơ sở dữ liệu.
- Dùng sai khóa, chứng chỉ hoặc quyền truy cập.
- Đặt timeout quá ngắn hoặc quá dài.
- Khai báo giới hạn bộ nhớ nhỏ hơn nhu cầu thực tế.
- Triển khai phiên bản không tương thích với schema hoặc giao thức.
- Thiếu biến môi trường hoặc dùng giá trị mặc định không an toàn.

Khi điều tra, cần phân biệt lỗi nằm trong mã với lỗi phát sinh từ cấu hình triển khai. Cả hai có thể làm ứng dụng sai, nhưng cách sửa và nhóm chịu trách nhiệm có thể khác nhau.

## 4. Lỗi ở thành phần hệ thống

Một **thành phần (component)** là một bộ phận có ranh giới và vai trò tương đối rõ trong hệ thống. Thành phần có thể là phần cứng, tiến trình, máy ảo, container, dịch vụ mạng, cơ sở dữ liệu hoặc một dịch vụ bên ngoài.

Lỗi thành phần thường được phân loại theo cách thành phần biểu hiện:

| Dạng lỗi | Biểu hiện | Ví dụ |
|---|---|---|
| Crash / dừng | Thành phần ngừng chạy hoặc không còn phản hồi | Tiến trình DB bị dừng, máy chủ khởi động lại |
| Omission / bỏ sót | Không gửi hoặc không nhận được thông điệp cần thiết | Gói tin bị mất, worker không xử lý tác vụ |
| Timing / sai thời điểm | Phản hồi quá sớm, quá muộn hoặc vượt thời hạn | Truy vấn DB mất 10 giây trong khi API chỉ chờ 2 giây |
| Response / phản hồi sai | Có phản hồi nhưng giá trị hoặc trạng thái không hợp lệ | Dịch vụ trả mã lỗi sai hoặc dữ liệu không nhất quán |
| Byzantine / hành vi tùy ý | Thành phần có thể đưa ra các phản hồi không nhất quán hoặc tùy ý | Một nút bị xâm nhập phát dữ liệu mâu thuẫn |

Dạng Byzantine thường được bàn trong hệ phân tán có mô hình đe dọa đặc biệt; phần lớn hệ thống ứng dụng thông thường tập trung vào crash, omission, timing và response fault.

### 4.1. Phần cứng và tài nguyên máy

- **CPU:** quá tải, nhiệt độ cao, lỗi phần cứng hoặc tranh chấp CPU khiến tác vụ không được chạy đúng hạn.
- **RAM:** thiếu bộ nhớ, lỗi bit, áp lực cấp phát hoặc hệ điều hành phải thu hồi trang liên tục.
- **Lưu trữ:** đĩa đầy, độ trễ I/O cao, lỗi đọc/ghi hoặc thiết bị chuyển sang trạng thái chỉ đọc.
- **Nguồn và nhiệt:** mất điện, quá nhiệt hoặc nguồn không ổn định làm máy chủ tắt hoặc khởi động lại.

### 4.2. Hệ điều hành và môi trường chạy

Hệ điều hành quản lý tiến trình, luồng, bộ nhớ ảo, tệp, socket và quyền. Một tiến trình có thể bị kết thúc bởi OOM killer khi máy thiếu bộ nhớ; container có thể bị giới hạn CPU hoặc RAM; hệ thống tệp có thể hết dung lượng inode dù vẫn còn dung lượng byte.

Các sự kiện này là biểu hiện ở lớp thành phần hoặc môi trường. Nguyên nhân sâu hơn có thể là lỗi chương trình, tải tăng đột biến, cấu hình giới hạn sai hoặc lỗi phần cứng.

### 4.3. Mạng và dịch vụ phụ thuộc

Mạng có thể gây mất gói, độ trễ cao, phân vùng mạng hoặc phân giải DNS thất bại. Một dịch vụ phụ thuộc có thể bị dừng, giới hạn tốc độ, từ chối xác thực hoặc thay đổi giao thức.

Trong hệ phân tán, việc gửi yêu cầu không đồng nghĩa bên nhận đã xử lý thành công. Nếu kết nối bị ngắt sau khi yêu cầu được xử lý nhưng trước khi phản hồi đến nơi gửi, bên gọi không thể chỉ dựa vào timeout để biết thao tác đã hoàn tất hay chưa. Với thao tác có tác động dữ liệu, cần thiết kế khóa định danh yêu cầu, tính lũy đẳng hoặc cơ chế tra cứu trạng thái để tránh thực hiện trùng.

## 5. Failure quan sát được ở dịch vụ

Từ góc nhìn người dùng, điều quan trọng là dịch vụ có đáp ứng đúng hợp đồng hay không. Một dịch vụ có thể được xem là thất bại khi vi phạm một hoặc nhiều yêu cầu về tính sẵn sàng, thời gian phản hồi, tính đúng đắn hoặc độ mới của dữ liệu.

Các biểu hiện thường gặp:

- **Không sẵn sàng (unavailability):** không thể thiết lập kết nối, không nhận được phản hồi hoặc tỷ lệ yêu cầu thất bại vượt ngưỡng.
- **Độ trễ cao (high latency):** phản hồi đến sau thời hạn mà người dùng hoặc hệ thống gọi chấp nhận.
- **Kết quả sai (incorrect response):** trả sai dữ liệu, sai trạng thái hoặc thực hiện thao tác nhiều lần.
- **Dữ liệu cũ (stale data):** trả về bản sao chưa phản ánh cập nhật đã được xác nhận.
- **Suy giảm chức năng (degraded service):** một chức năng không hoạt động, nhưng phần còn lại vẫn đáp ứng.
- **Mất dữ liệu hoặc mất cập nhật (data loss):** thao tác đã được xác nhận nhưng kết quả không còn tồn tại sau đó, vượt quá cam kết của dịch vụ.

Ví dụ, một API trả HTTP 200 nhưng trả sai số dư tài khoản vẫn là failure về tính đúng đắn. Một API trả HTTP 503 trong vài giây có thể là failure về khả dụng. Một API trả kết quả đúng sau 30 giây có thể là failure về độ trễ nếu hợp đồng yêu cầu phản hồi trong 2 giây.

### 5.1. Chỉ số dịch vụ

Để đánh giá failure từ góc nhìn người dùng, cần xác định các chỉ số mức dịch vụ (Service Level Indicators, SLI):

| Chỉ số | Cách hiểu | Ví dụ phép đo |
|---|---|---|
| Availability | Tỷ lệ yêu cầu hợp lệ được phục vụ thành công | Số yêu cầu thành công / tổng yêu cầu hợp lệ |
| Latency | Thời gian hoàn thành yêu cầu | p50, p95, p99 của thời gian phản hồi |
| Error rate | Tỷ lệ yêu cầu có kết quả lỗi theo định nghĩa dịch vụ | Số yêu cầu lỗi / tổng yêu cầu |
| Correctness | Kết quả có đúng quy tắc nghiệp vụ không | So sánh với bất biến, kiểm tra đối soát |
| Freshness | Dữ liệu có đủ mới so với nguồn chuẩn không | Độ trễ đồng bộ hoặc tuổi của bản sao |
| Throughput | Lượng công việc xử lý trong một đơn vị thời gian | Yêu cầu/giây hoặc tác vụ/phút |

Không phải mọi mã HTTP 4xx đều là lỗi dịch vụ. Ví dụ, yêu cầu sai định dạng hoặc người dùng không có quyền có thể là kết quả hợp lệ theo hợp đồng. Ngược lại, nếu hệ thống trả 200 với dữ liệu sai thì chỉ đếm mã trạng thái thành công sẽ bỏ sót failure. Vì vậy, SLI phải phản ánh ý nghĩa thực tế của yêu cầu.

### 5.2. Health check và trải nghiệm người dùng

Health check nội bộ thường trả lời câu hỏi một tiến trình có đang chạy hoặc có thể nhận việc hay không. Nó hữu ích cho bộ điều phối container và hệ thống giám sát, nhưng không chứng minh toàn bộ dịch vụ đang hoạt động tốt.

Ví dụ, API có thể trả health check thành công vì tiến trình vẫn sống, trong khi mọi truy vấn tìm kiếm đều timeout do DB bị quá tải. Ngược lại, một phụ thuộc phụ như dịch vụ gửi email có thể tạm thời không sẵn sàng nhưng API đọc hồ sơ vẫn hoạt động bình thường.

Nên phân biệt:

- **Liveness:** tiến trình còn sống và có thể tiếp tục chạy hay cần khởi động lại?
- **Readiness:** thành phần đã sẵn sàng nhận lưu lượng hoặc công việc chưa?
- **Dependency health:** các dịch vụ phụ thuộc quan trọng có đang đáp ứng không?
- **User-facing SLI:** người dùng thực sự nhận được kết quả đúng và đúng hạn không?

Health check nên được thiết kế để hỗ trợ hành động phù hợp. Nếu mọi lỗi phụ thuộc đều làm liveness thất bại, hệ thống có thể khởi động lại hàng loạt tiến trình đang khỏe, khiến sự cố nặng hơn.

## 6. Một lỗi có thể đi qua nhiều lớp như thế nào?

### 6.1. Ví dụ: rò rỉ kết nối cơ sở dữ liệu

1. Một nhánh mã mở kết nối DB nhưng quên trả kết nối về connection pool.
2. Số kết nối đang sử dụng tăng dần cho đến khi pool cạn.
3. Các yêu cầu mới phải chờ kết nối hoặc timeout.
4. API trả 500/503 hoặc phản hồi quá chậm.
5. Người dùng không thể hoàn tất giao dịch.

| Lớp | Quan sát |
|---|---|
| Chương trình | Lỗi vòng đời tài nguyên: không đóng/trả kết nối |
| Thành phần | Connection pool hết kết nối khả dụng |
| Dịch vụ | Tỷ lệ timeout tăng, latency p95/p99 tăng, giao dịch thất bại |

Nếu chỉ nhìn dashboard API, nhóm vận hành có thể thấy lỗi 503 nhưng chưa biết kết nối bị rò rỉ. Cần kết hợp log, metric của pool và trace để tìm nguyên nhân.

### 6.2. Ví dụ: lưu trữ chậm

1. Thiết bị lưu trữ gặp độ trễ ghi cao hoặc hàng đợi I/O tăng.
2. DBMS chờ ghi trang dữ liệu hoặc nhật ký lâu hơn.
3. Các truy vấn giữ tài nguyên lâu, hàng đợi kết nối tăng.
4. Dịch vụ gọi DB bị chậm và có thể timeout.
5. Người dùng thấy trang tải lâu hoặc thao tác thất bại.

Ở đây, lỗi thành phần lưu trữ có thể là tác nhân ban đầu. DBMS và API có thể hoạt động đúng theo thiết kế nhưng vẫn biểu hiện lỗi ở dịch vụ do phụ thuộc bị chậm.

### 6.3. Ví dụ: chương trình tính sai

1. Một hàm áp dụng sai quy tắc làm tròn tiền.
2. Kết quả tính toán nội bộ lệch so với giá trị đúng.
3. Dữ liệu sai được ghi vào DB vì không có kiểm tra nghiệp vụ bổ sung.
4. API trả HTTP 200 cùng hóa đơn sai.
5. Người dùng nhìn thấy kết quả thành công về giao thức nhưng sai về nghiệp vụ.

Trường hợp này cho thấy kiểm tra availability và error rate theo mã trạng thái là chưa đủ. Hệ thống còn cần kiểm tra tính đúng đắn của dữ liệu, đối soát và các bất biến nghiệp vụ.

## 7. Một thành phần lỗi không nhất thiết làm dịch vụ lỗi

Hệ thống có thể hạn chế lan truyền lỗi bằng cách tạo ranh giới và cơ chế phục hồi:

- **Redundancy (dự phòng):** có nhiều bản sao hoặc nút có thể đảm nhận cùng chức năng. Khi một nút lỗi, hệ thống chuyển sang nút khác nếu dữ liệu và trạng thái cho phép.
- **Failover (chuyển đổi dự phòng):** chuyển yêu cầu sang thành phần dự phòng. Cần kiểm soát trạng thái, tính nhất quán và thời gian chuyển đổi.
- **Timeout:** giới hạn thời gian chờ để một yêu cầu không chiếm tài nguyên vô hạn.
- **Retry có giới hạn:** thử lại lỗi tạm thời với backoff và jitter; chỉ thử lại khi biết thao tác có thể lặp an toàn hoặc đã có cơ chế chống trùng.
- **Circuit breaker:** tạm ngừng gửi yêu cầu đến phụ thuộc đang lỗi để tránh tiếp tục làm quá tải.
- **Bulkhead:** giới hạn tài nguyên riêng cho từng nhóm công việc để sự cố ở một nhóm không chiếm hết tài nguyên của nhóm khác.
- **Graceful degradation:** giảm chức năng không thiết yếu nhưng vẫn giữ chức năng cốt lõi.
- **Queue và load shedding:** hấp thụ tải trong giới hạn hoặc từ chối sớm công việc vượt năng lực để bảo vệ phần còn lại.

Các cơ chế này không xóa bỏ fault ban đầu. Chúng giúp cô lập, giảm ảnh hưởng hoặc phục hồi để dịch vụ tiếp tục đáp ứng một phần hay toàn bộ yêu cầu.

Ví dụ, nếu dịch vụ đề xuất sản phẩm bị lỗi, cửa hàng trực tuyến có thể tạm ẩn phần đề xuất nhưng vẫn cho phép tìm kiếm, xem giỏ hàng và thanh toán. Đây là suy giảm có kiểm soát; người dùng vẫn có thể hoàn thành tác vụ quan trọng.

## 8. Quan sát và khoanh vùng sự cố

Một hệ thống có khả năng quan sát tốt cung cấp dữ liệu để hiểu điều gì đang xảy ra bên trong từ những gì bên ngoài có thể đo được. Ba nhóm dữ liệu phổ biến:

- **Metrics (chỉ số):** số liệu theo thời gian như request rate, error rate, latency, CPU, RAM, số kết nối, hàng đợi và độ trễ I/O.
- **Logs (nhật ký):** sự kiện có ngữ cảnh như request ID, mã lỗi, thành phần, thao tác, thời điểm và kết quả.
- **Traces (dấu vết phân tán):** đường đi của một yêu cầu qua nhiều dịch vụ, thể hiện thời gian và lỗi ở từng span.

Một quy trình khoanh vùng thực tế:

1. Xác nhận ảnh hưởng từ góc nhìn người dùng: chức năng nào lỗi, khu vực nào bị ảnh hưởng, bắt đầu từ lúc nào và mức độ ra sao.
2. Xác định SLI bị vi phạm: availability, latency, correctness hay freshness.
3. Tìm khoảng thời gian bắt đầu sự cố và đối chiếu với lần triển khai, thay đổi cấu hình, tải tăng hoặc sự kiện hạ tầng.
4. Dùng trace để xác định thành phần nào chiếm nhiều thời gian hoặc trả lỗi; dùng log để tìm ngữ cảnh; dùng metric để kiểm tra xu hướng và mức bão hòa.
5. Phân biệt tác nhân ban đầu với hệ quả. Ví dụ, API timeout có thể là hệ quả của DB chậm; tăng timeout đơn thuần có thể chỉ làm hàng đợi dài hơn.
6. Áp dụng biện pháp giảm ảnh hưởng an toàn, sau đó sửa nguyên nhân và xác minh SLI phục hồi.
7. Ghi lại timeline, nguyên nhân gốc, yếu tố góp phần và hành động ngăn tái diễn.

Cần đồng bộ thời gian giữa các máy hoặc lưu timestamp có múi giờ rõ ràng. Nếu đồng hồ lệch, thứ tự log và trace có thể gây hiểu nhầm về quan hệ nhân quả.

## 9. Phân biệt triệu chứng, nguyên nhân gốc và yếu tố góp phần

Khi báo cáo sự cố, không nên dừng ở câu “API trả 503”. Đó là triệu chứng. Cần tìm hiểu vì sao API trả 503 và điều gì khiến điều kiện đó xuất hiện.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Triệu chứng (symptom) | Người dùng hoặc giám sát nhìn thấy gì? | 12% yêu cầu thanh toán trả 503 |
| Tác nhân trực tiếp | Điều gì khiến thao tác thất bại ngay lúc đó? | Pool kết nối DB không còn kết nối trống |
| Nguyên nhân gốc (root cause) | Vì sao tình trạng trực tiếp xảy ra? | Nhánh xử lý lỗi không trả kết nối về pool |
| Yếu tố góp phần | Điều gì làm sự cố dễ xảy ra hoặc nghiêm trọng hơn? | Không có giới hạn thời gian cho một truy vấn phụ |
| Lỗ hổng phát hiện | Vì sao không phát hiện sớm? | Không theo dõi số kết nối đang chờ và tuổi kết nối |

Nguyên nhân gốc không nhất thiết là một dòng mã. Nó có thể là quyết định kiến trúc, quy trình triển khai, thiếu giới hạn tài nguyên, thiếu kiểm tra hoặc sự kết hợp của nhiều yếu tố.

## 10. Bảng phân loại nhanh

Khi nhận một báo cáo sự cố, có thể dùng bảng sau để đặt câu hỏi ban đầu:

| Dấu hiệu | Lớp cần kiểm tra trước | Câu hỏi gợi ý |
|---|---|---|
| Chỉ một đầu vào cụ thể làm kết quả sai | Chương trình | Có lỗi biên, chuyển kiểu hoặc xác thực dữ liệu không? |
| Một tiến trình liên tục tăng RAM | Chương trình / runtime | Có rò rỉ, cache không giới hạn hoặc hàng đợi tăng không? |
| Nhiều dịch vụ cùng timeout tới một DB | Thành phần phụ thuộc | DB, mạng hoặc pool kết nối có quá tải không? |
| Một nút lỗi nhưng nút khác vẫn phục vụ | Thành phần | Cơ chế dự phòng và đồng bộ trạng thái có hoạt động không? |
| API trả 200 nhưng dữ liệu sai | Dịch vụ / tính đúng đắn | Có kiểm tra bất biến và đối soát nghiệp vụ không? |
| Health check xanh nhưng người dùng không thể hoàn tất tác vụ | Dịch vụ | Health check có phản ánh đường đi thực tế của yêu cầu không? |
| Độ trễ p99 tăng trong khi p50 ổn định | Thành phần / tải / hàng đợi | Có một nhóm yêu cầu chậm, tranh chấp hoặc tail latency không? |

Đây là hướng dẫn khoanh vùng, không phải kết luận tự động. Một triệu chứng có thể có nhiều nguyên nhân; cần bằng chứng từ log, metric, trace, cấu hình và kiểm tra tái hiện.

## 11. Từ phân loại lỗi đến thiết kế chịu lỗi

Phân loại đúng giúp chọn biện pháp phù hợp:

- Nếu là lỗi logic, cần kiểm thử đơn vị, kiểm thử thuộc tính, review và kiểm tra bất biến.
- Nếu là lỗi đồng thời, cần dùng khóa, atomic operation, transaction hoặc cấu trúc dữ liệu an toàn luồng phù hợp.
- Nếu là lỗi tài nguyên, cần giới hạn, giải phóng đúng vòng đời, backpressure và theo dõi mức sử dụng.
- Nếu là lỗi thành phần tạm thời, có thể dùng timeout, retry có giới hạn, circuit breaker hoặc failover.
- Nếu là lỗi dịch vụ về tính đúng đắn, cần xác thực đầu ra, đối soát và kiểm thử theo quy tắc nghiệp vụ.
- Nếu là lỗi khả dụng hoặc độ trễ, cần xem xét dự phòng, phân vùng tải, giảm chức năng và tối ưu nút thắt đã đo được.

Kiểm thử chịu lỗi (fault-injection testing) có thể chủ động tạo một số tình huống như ngắt kết nối, dừng tiến trình, tăng độ trễ hoặc làm đầy một vùng đĩa thử nghiệm để xem hệ thống phản ứng ra sao. Chỉ nên thực hiện trong môi trường và phạm vi đã kiểm soát, với phương án dừng và khôi phục rõ ràng. Mục tiêu là kiểm chứng giả định về phát hiện, cô lập và phục hồi.

## 12. Ghi nhớ

- Lỗi chương trình bắt nguồn từ mã, thuật toán, xử lý dữ liệu, đồng thời, tài nguyên hoặc cấu hình.
- Lỗi thành phần là hành vi sai hoặc không sẵn sàng ở một bộ phận như tiến trình, hệ điều hành, phần cứng, mạng, cơ sở dữ liệu hay dịch vụ phụ thuộc.
- Failure ở dịch vụ là điều người dùng hoặc bên gọi thực sự nhận thấy: không sẵn sàng, chậm, sai kết quả, dữ liệu cũ hoặc mất cập nhật.
- Fault có thể tạo ra error nội bộ; error có thể lan truyền và trở thành failure, nhưng các cơ chế cô lập và phục hồi có thể chặn chuỗi này.
- Cần đo dịch vụ bằng SLI có ý nghĩa, kết hợp metrics, logs và traces để phân biệt triệu chứng với nguyên nhân.
- Thiết kế chịu lỗi gồm phát hiện, cô lập, giới hạn ảnh hưởng, phục hồi và xác minh dịch vụ đã trở lại đúng hợp đồng.

