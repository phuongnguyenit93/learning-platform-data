# Lộ trình học và kiến thức nền về hệ điều hành, mạng, JVM và cloud

Datadog giúp tập trung dữ liệu hạ tầng và ứng dụng, nhưng việc đọc đúng dữ liệu vẫn cần hiểu hệ thống đang hoạt động như thế nào. Một biểu đồ bộ nhớ cao có thể liên quan đến heap của JVM, bộ nhớ ngoài heap, page cache hoặc giới hạn container. Một request chậm có thể đang dùng CPU, chờ connection pool, phân giải DNS hoặc gọi một dịch vụ ở xa. Cùng một biểu hiện bề ngoài có thể dẫn tới nhiều giả thuyết khác nhau.

Lộ trình trong bài hướng tới khả năng sử dụng Datadog để quan sát, điều tra và vận hành: biết đặt câu hỏi, kiểm tra chất lượng dữ liệu, nối metrics với logs và traces, rồi xác nhận tác động của một thay đổi. Hệ điều hành, mạng, JVM và cloud là bốn nhóm kiến thức nền giúp làm được việc đó.

Người học không cần trở thành chuyên gia của cả bốn nhóm trước khi bắt đầu. Có thể học theo vòng lặp: hiểu một khái niệm, tạo một tình huống nhỏ, xem tín hiệu trong Datadog và giải thích điều vừa quan sát được.

## 1. Xác định đích đến bằng năng lực thực tế

Sau lộ trình cơ bản, người học nên có thể:

1. Xác định một service, môi trường và các tài nguyên đang phục vụ nó.
2. Giải thích các chỉ số chính về lưu lượng, lỗi, độ trễ và mức sử dụng tài nguyên.
3. Kiểm tra một nguồn dữ liệu từ nơi phát sinh đến khi truy vấn được trong Datadog.
4. Dùng metrics để đo phạm vi ảnh hưởng, traces để định vị thao tác và logs để đọc ngữ cảnh cụ thể.
5. Đọc tín hiệu JVM đủ để phân biệt vấn đề heap, CPU, GC, thread và các nguồn chờ thường gặp.
6. Liên hệ dữ liệu ứng dụng với host, container, dịch vụ cloud và thay đổi triển khai.
7. Tạo dashboard và monitor có đơn vị, phạm vi, người chịu trách nhiệm và cách xử lý dữ liệu thiếu rõ ràng.
8. Giải thích các lựa chọn về tag, lấy mẫu, khối lượng và lưu giữ dữ liệu dựa trên nhu cầu điều tra cùng chi phí.

Năng lực quan trọng là phân biệt được **điều đã quan sát**, **giả thuyết đang kiểm tra** và **kết luận có đủ bằng chứng**. Ví dụ, “CPU cao cùng lúc với độ trễ” là quan sát; “CPU là nguyên nhân chính gây chậm” là giả thuyết cần kiểm chứng thêm.

## 2. Chuẩn bị một môi trường học có thể kiểm soát

Một môi trường học nhỏ có thể gồm:

```text
Máy khách thử nghiệm
  → một ứng dụng HTTP
  → một phụ thuộc như database hoặc dịch vụ giả lập

Datadog Agent hoặc đường thu thập được hỗ trợ
  → Datadog: metrics, logs, traces và dữ liệu khác đã bật
```

Nếu mục tiêu có JVM, chọn một ứng dụng Java đơn giản làm đối tượng quan sát. Có thể chạy trực tiếp trên máy thử nghiệm hoặc trong container, tùy khả năng của môi trường. Chỉ cần đủ thành phần để thấy quan hệ giữa ứng dụng và tài nguyên; chưa cần xây ngay một cụm phân tán lớn.

Trước khi tạo tình huống lỗi, xác định:

- Phạm vi thử nghiệm và quyền thao tác.
- Cách bắt đầu, dừng và khôi phục ứng dụng.
- Lưu lượng thử có giới hạn và cách ngừng phát lưu lượng.
- Dữ liệu nào được phép gửi ra hệ thống quan sát.
- Ngân sách thu thập và các tính năng đang sử dụng.
- Bộ tag nhất quán, chẳng hạn `service:learning-api`, `env:lab` và một phiên bản có ý nghĩa.

Không dùng định danh request hoặc một giá trị ngẫu nhiên mới ở mỗi lần chạy làm tag của mọi metric. Các thuộc tính chi tiết cần được đặt ở loại tín hiệu phù hợp và theo chính sách dữ liệu của môi trường học.

### Hồ sơ cho mỗi lần thực hành

Mỗi bài thử nên để lại một ghi chép ngắn:

| Mục | Nội dung |
| --- | --- |
| Câu hỏi | Muốn biết điều gì về hệ thống? |
| Điều kiện ban đầu | Phiên bản, giới hạn tài nguyên, loại request và lưu lượng |
| Thay đổi | Một điều được thay đổi có chủ đích |
| Kỳ vọng | Tín hiệu nào dự kiến thay đổi, vì sao? |
| Quan sát | Dữ liệu thực tế và khoảng thời gian |
| Kết luận | Bằng chứng ủng hộ, bằng chứng còn thiếu và bước tiếp theo |
| Khôi phục | Cách xác nhận môi trường đã trở lại trạng thái dự kiến |

Thay đổi từng yếu tố giúp liên hệ nguyên nhân với biểu hiện. Nếu đồng thời tăng tải, giảm CPU và đổi cấu hình mạng, một kết quả chậm hơn sẽ khó giải thích.

## 3. Kiến thức nền về hệ điều hành

### 3.1. Tiến trình, luồng và bộ lập lịch

Ứng dụng chạy dưới dạng một hoặc nhiều tiến trình. Mỗi tiến trình có thể có nhiều luồng. Bộ lập lịch phân phối thời gian CPU cho các luồng có thể chạy.

Một luồng tồn tại không có nghĩa là nó luôn sử dụng CPU. Nó có thể đang chờ I/O, chờ khóa, ngủ hoặc chờ công việc mới. Vì vậy, số lượng thread tăng chỉ là một tín hiệu; cần đọc cùng trạng thái và khối lượng công việc.

Các khái niệm nên hiểu:

- PID để nhận diện tiến trình trong phạm vi hệ điều hành đang quan sát.
- Thread và việc nhiều thread cùng cạnh tranh CPU hoặc tài nguyên dùng chung.
- Context switch, khi CPU chuyển từ công việc này sang công việc khác.
- Run queue hoặc mức độ các công việc sẵn sàng chạy đang phải chờ CPU.
- Giới hạn tài nguyên của tiến trình hoặc container.

Một giá trị CPU “100%” cần được diễn giải theo công cụ và phạm vi. Có công cụ biểu diễn theo một lõi logic, có biểu đồ chuẩn hóa theo tổng số lõi hoặc giới hạn được cấp. Trước khi kết luận “CPU đã đầy”, hãy kiểm tra mẫu số của tỷ lệ đó.

### 3.2. Load average và CPU utilization khác nhau

Trên Linux, load average phản ánh số công việc đang chạy hoặc chờ ở những trạng thái được tính vào load, bao gồm một số loại chờ I/O. Nó không phải phần trăm CPU.

Load cao với CPU không cao có thể gợi ý công việc đang chờ một tài nguyên khác. Ngược lại, CPU cao có thể hợp lý khi ứng dụng xử lý được nhiều công việc mà độ trễ vẫn đáp ứng mục tiêu.

Khi điều tra, đối chiếu:

- CPU dùng cho ứng dụng và phần hệ thống.
- Số lõi hoặc giới hạn CPU thực tế.
- Dấu hiệu throttling nếu chạy với quota CPU.
- Lưu lượng và độ trễ của ứng dụng.
- Các nguồn chờ như I/O, khóa hoặc pool nội bộ.

### 3.3. Bộ nhớ có nhiều lớp

| Khái niệm | Ý nghĩa khái quát | Cách đọc trong điều tra |
| --- | --- | --- |
| Bộ nhớ vật lý | RAM của máy hoặc phạm vi tài nguyên đang xét | Đối chiếu khả năng cấp phát thực tế và nhu cầu của các tiến trình |
| Bộ nhớ ảo | Không gian địa chỉ tiến trình có thể dùng | Không đồng nhất với lượng RAM tiến trình đang chiếm |
| RSS | Các trang bộ nhớ của tiến trình đang hiện diện trong RAM theo cách công cụ đo | Có thể bao gồm nhiều phần ngoài heap ứng dụng |
| Page cache | Bộ nhớ hệ điều hành dùng để lưu dữ liệu file phục vụ truy cập | Một phần có thể thu hồi; “free thấp” chưa đủ kết luận thiếu RAM |
| Swap | Cơ chế chuyển một số trang bộ nhớ ra thiết bị lưu trữ theo cấu hình | Hoạt động swap mạnh có thể liên quan đến áp lực bộ nhớ và độ trễ |
| Giới hạn container | Ranh giới tài nguyên áp dụng cho nhóm tiến trình | Tiến trình có thể chạm giới hạn dù host vẫn còn RAM |

Trong Datadog, cần biết metric đang đo host, container hay tiến trình. Ba góc nhìn có thể cùng đúng nhưng có mẫu số và phạm vi khác nhau.

Ví dụ, container có giới hạn bộ nhớ thấp hơn nhiều so với RAM của host. Host còn nhiều bộ nhớ không chứng minh ứng dụng trong container còn khả năng cấp phát. Một lần tiến trình bị kết thúc do áp lực hoặc giới hạn bộ nhớ cũng cần được phân biệt với một lỗi cấp phát được ứng dụng ghi lại.

### 3.4. Đĩa, filesystem và I/O

Cần phân biệt:

- Dung lượng còn trống với hiệu năng đọc ghi.
- Số byte đọc ghi với số thao tác I/O.
- Thông lượng với độ trễ thao tác.
- Dung lượng dữ liệu với số inode còn khả dụng trên filesystem có cơ chế inode.
- Chờ I/O ở ứng dụng với tình trạng tài nguyên lưu trữ mà ứng dụng thực sự sử dụng.

Đĩa còn trống không có nghĩa truy vấn database sẽ nhanh. Một ứng dụng có thể chờ lưu trữ do giới hạn thông lượng, độ trễ thiết bị, thao tác đồng bộ hoặc tranh chấp với công việc khác.

Log cũng sử dụng I/O. Ghi log quá nhiều có thể làm tăng tài nguyên tiêu thụ và gây sức ép lên cả đường thu thập. Cần đọc khối lượng log cùng lưu lượng và thay đổi cấu hình logging.

### 3.5. Những công cụ cần biết đọc ở mức cơ bản

Trong môi trường Linux phù hợp, các lệnh sau có thể hỗ trợ đối chiếu dữ liệu tại chỗ:

```bash
# Xem tiến trình và một số thông tin tài nguyên
ps -eo pid,comm,%cpu,%mem,rss

# Xem bộ nhớ ở phạm vi mà môi trường lệnh nhìn thấy
free -h

# Xem dung lượng filesystem
df -h

# Xem các socket TCP đang lắng nghe
ss -lnt
```

Cú pháp và khả năng hiển thị phụ thuộc hệ điều hành, công cụ được cài và quyền truy cập. Khi chạy trong container, dữ liệu nhìn thấy có thể khác với khi chạy trên host. Kết quả tại một thời điểm cũng không nhất thiết khớp hoàn toàn một biểu đồ đã được tổng hợp theo khoảng thời gian.

**Bài thực hành nền:** giữ lưu lượng ổn định, quan sát tiến trình ứng dụng, dữ liệu host/container và độ trễ trong Datadog. Sau đó thay đổi một giới hạn tài nguyên trong môi trường thử nghiệm, ghi lại metric nào phản ánh thay đổi và phạm vi đo của nó.

## 4. Kiến thức nền về mạng

### 4.1. Tách request thành các chặng

Một request đến dịch vụ bên ngoài có thể đi qua:

```text
Tên dịch vụ
  → phân giải DNS
  → chọn địa chỉ và tuyến mạng
  → thiết lập kết nối TCP nếu cần
  → thương lượng TLS nếu dùng HTTPS
  → gửi yêu cầu HTTP
  → chờ ứng dụng phía nhận xử lý
  → nhận dữ liệu trả về
```

Kết nối có thể được tái sử dụng, nên không phải request nào cũng trả lại chi phí DNS, TCP và TLS giống nhau. Một connection pool khỏe có thể làm các chi phí khởi tạo xuất hiện ít hơn sau giai đoạn đầu.

Một span gọi HTTP dài chỉ ra phạm vi lời gọi, nhưng mức chi tiết về từng chặng phụ thuộc instrumentation. Không mặc định mọi trace đều tách sẵn DNS, kết nối và xử lý phía server.

### 4.2. DNS, địa chỉ, port và giao thức

Người học cần hiểu:

- DNS ánh xạ tên sang thông tin địa chỉ theo cơ chế phân giải và cache.
- IP và port xác định đầu kết nối trong ngữ cảnh mạng tương ứng.
- TCP cung cấp một luồng byte có cơ chế tin cậy ở tầng truyền tải; ứng dụng vẫn phải xử lý timeout và lỗi kết nối.
- UDP gửi datagram với mức bảo đảm khác TCP; việc gửi không tự chứng minh nơi nhận cuối cùng đã xử lý.
- TLS xác thực và bảo vệ kết nối theo cấu hình chứng thư cùng các bên tham gia.
- HTTP status phản ánh kết quả ở tầng HTTP, không tự mô tả mọi nguyên nhân bên dưới.

Một lỗi DNS, lỗi TLS và HTTP 503 có thể đều khiến người dùng không hoàn thành thao tác nhưng cần hướng điều tra khác nhau. Log và span nên giữ đủ loại lỗi để phân biệt chúng.

### 4.3. Timeout, retry và connection pool

Một ứng dụng có thể có timeout cho kết nối, thời gian đọc hoặc tổng thời gian thao tác. Tên và ngữ nghĩa cụ thể phụ thuộc thư viện. Khi đọc lỗi timeout, hãy xác định timeout của chặng nào và ai là bên quyết định kết thúc chờ.

Retry có thể tăng khả năng phục hồi trước lỗi tạm thời nhưng cũng có thể:

- Kéo dài thời gian người dùng phải chờ.
- Nhân số lần gọi đến một phụ thuộc đang quá tải.
- Tạo nhiều bản ghi lỗi cho một request cuối cùng đã thành công.
- Lặp một thao tác có tác dụng phụ nếu thiếu thiết kế an toàn phù hợp.

Connection pool hữu hạn cũng tạo ra thời gian chờ. Một request có thể chậm trước khi thực sự được gửi ra mạng. Nếu chỉ nhìn thời gian xử lý của server nhận, có thể bỏ sót phần chờ pool ở phía gọi.

### 4.4. Proxy, NAT và load balancer làm thay đổi góc nhìn

Client có thể đi qua nhiều thành phần trung gian trước khi đến ứng dụng. Địa chỉ nhìn thấy tại server có thể là proxy hoặc load balancer, không phải địa chỉ gốc của người dùng. Header chuyển tiếp cần được xử lý theo quy tắc tin cậy của hệ thống, vì dữ liệu do client tự gửi không mặc nhiên đáng tin.

Load balancer có timeout và health check riêng. Một server có thể đang chạy nhưng chưa đạt điều kiện để nhận traffic. Một phản hồi lỗi từ proxy cũng có thể xảy ra trước khi request đến ứng dụng.

Khi điều tra trong Datadog, so sánh dữ liệu theo từng lớp: máy khách, load balancer, service và phụ thuộc. Thời lượng giữa các lớp khác nhau có thể giúp xác định phần chưa được quan sát.

### 4.5. Đọc các loại dữ liệu mạng

| Tín hiệu | Câu hỏi có thể hỗ trợ |
| --- | --- |
| Lưu lượng mạng theo byte | Có thay đổi lớn về lượng dữ liệu truyền không? |
| Số kết nối | Ứng dụng có mở quá nhiều hoặc tích tụ kết nối không? |
| Lỗi kết nối và timeout | Giao tiếp thất bại ở điều kiện nào? |
| Độ trễ lời gọi trong trace | Request đang chờ phụ thuộc nào và trong bao lâu? |
| Metrics của load balancer | Lớp trung gian có lỗi hoặc thiếu backend khỏe không? |
| Logs của ứng dụng và proxy | Bên nào ghi nhận lỗi, mã lỗi và thời điểm nào? |

Các khả năng quan sát mạng trong Datadog phụ thuộc tích hợp, dữ liệu đã bật và phạm vi truy cập. Không nên chờ một biểu đồ có thể trả lời mọi câu hỏi về mạng mà chưa kiểm tra nguồn dữ liệu của nó.

**Bài thực hành nền:** tạo một lời gọi đến phụ thuộc thử nghiệm, đo trường hợp bình thường và trường hợp phụ thuộc trả lời chậm. So sánh độ trễ phía gọi, thời gian xử lý phía nhận và log timeout nếu có. Giải thích phần thời gian nào đã được đo trực tiếp, phần nào còn thiếu.

## 5. Kiến thức nền về JVM

JVM là một môi trường thực thi bên trong tiến trình hệ điều hành. Quan sát JVM cần kết hợp góc nhìn runtime với góc nhìn tiến trình, container và service.

### 5.1. Các lớp bộ nhớ của ứng dụng Java

Một cách hình dung khái quát:

```text
Giới hạn bộ nhớ host hoặc container
└─ Tiến trình Java
   ├─ Java heap
   ├─ Metadata lớp và các cấu trúc runtime
   ├─ Thread stacks
   ├─ Code đã được biên dịch và các vùng nội bộ
   ├─ Direct/native buffers và thư viện native
   └─ Những phần bộ nhớ khác theo runtime và ứng dụng
```

Danh sách nhằm nhấn mạnh rằng heap chỉ là một phần. Giới hạn heap không phải giới hạn toàn bộ bộ nhớ tiến trình. Đặt heap sát giới hạn container có thể để quá ít khoảng trống cho các phần khác.

Các câu hỏi quan trọng:

- Heap đang dùng, heap đã cấp và giới hạn heap khác nhau như thế nào?
- RSS tăng có đi cùng heap sau GC tăng không?
- Số thread hoặc direct buffer có tăng không?
- Tiến trình có chạm giới hạn container hoặc bị hệ điều hành kết thúc không?
- Có log lỗi cấp phát từ JVM hay chỉ có dấu hiệu tiến trình biến mất?

Không lấy một biểu đồ heap thấp để kết luận chắc chắn tiến trình không có áp lực bộ nhớ.

### 5.2. Cấp phát và garbage collection

Ứng dụng tạo object, và garbage collector thu hồi bộ nhớ của các object không còn truy cập được theo cơ chế của collector. Các collector có thiết kế và metric khác nhau, nên không nên áp một mô hình chi tiết duy nhất cho mọi JVM.

Ở mức nền tảng, cần hiểu:

- Tốc độ cấp phát: ứng dụng tạo object nhanh đến đâu.
- Lượng bộ nhớ còn sống: dữ liệu vẫn cần giữ sau các đợt thu gom phù hợp.
- Tần suất và thời lượng GC.
- Các khoảng pause có thể ảnh hưởng đến tiến độ xử lý request.
- Chi phí CPU của hoạt động quản lý bộ nhớ.

Một biểu đồ heap tăng rồi giảm có thể là hoạt động bình thường. Một xu hướng tăng của bộ nhớ còn sống trong điều kiện tải tương đương có thể là dấu hiệu cần kiểm tra thêm, nhưng chưa đủ để khẳng định memory leak. Cache, loại request, dữ liệu làm nóng hoặc thay đổi tải cũng có thể tác động.

Khi xem GC trong Datadog, đối chiếu pause, CPU, allocation và độ trễ ứng dụng trong cùng khoảng. Tổng thời gian GC theo một phút không tự cho biết request nào bị ảnh hưởng hoặc các pause phân bố ra sao.

### 5.3. Threads, khóa và pool

Ứng dụng Java thường có các pool xử lý request, công việc nền và kết nối. Những giới hạn này có thể gây chờ ngay cả khi CPU và heap chưa cao.

Các trạng thái thread là dữ liệu chẩn đoán cần đọc trong ngữ cảnh. Chẳng hạn, thread ở trạng thái `RUNNABLE` không luôn chứng minh nó đang tiêu thụ CPU tại thời điểm lấy mẫu. `BLOCKED` trong mô hình trạng thái Java gắn với việc chờ vào monitor lock; các loại chờ khác có thể biểu hiện bằng trạng thái khác.

Những câu hỏi nên đặt:

- Pool có hết worker hoặc hết connection không?
- Queue có tăng và thời gian chờ có kéo dài không?
- Có nhiều thread cùng đợi một khóa hoặc một phụ thuộc không?
- Tăng thread có tăng throughput hay chỉ tăng tranh chấp?
- Dữ liệu trạng thái lấy ở một thời điểm có phù hợp với xu hướng nhiều phút không?

Thread dump có thể giúp nhìn các stack và trạng thái ở một thời điểm; profile có thể giúp thấy hoạt động được tổng hợp qua thời gian. Mỗi công cụ có phạm vi bằng chứng khác nhau.

### 5.4. JIT, warm-up và trạng thái ổn định

JVM có thể nạp lớp và biên dịch mã trong quá trình chạy. Hiệu năng ngay sau khởi động có thể khác khi ứng dụng đã làm nóng, cache đã có dữ liệu và kết nối đã được thiết lập.

So sánh hai phiên bản cần lưu ý tuổi của tiến trình, phân phối traffic và điều kiện tài nguyên. Nếu phiên bản mới vừa khởi động còn phiên bản cũ đã chạy lâu, một phần khác biệt có thể đến từ warm-up.

Sự kiện deploy, thời điểm khởi động và tag `version` giúp đặt số liệu runtime vào bối cảnh đó.

### 5.5. Nối dữ liệu JVM với APM và profiler

| Dữ liệu | Vai trò trong điều tra |
| --- | --- |
| JVM metrics | Quan sát xu hướng heap, GC, thread và runtime theo dữ liệu được thu thập |
| Metrics tiến trình/container | Kiểm tra CPU, tổng bộ nhớ và các giới hạn bên ngoài JVM |
| APM traces | Xác định thao tác hoặc phụ thuộc chiếm thời gian của request |
| Application logs | Đọc lỗi, trạng thái và ngữ cảnh nghiệp vụ |
| Profiles | Tìm stack hoặc hàm gắn với tài nguyên và loại profile được hỗ trợ |

Traces trả lời “request đi đâu và chậm ở thao tác nào”; profile có thể trả lời sâu hơn về mã thực thi trong tiến trình. Nếu request chủ yếu chờ một dịch vụ ngoài, profile CPU có thể không cho thấy nguồn chính của độ trễ.

**Bài thực hành nền:** chạy một endpoint có xử lý dữ liệu vừa phải, ghi lại baseline heap, GC, CPU và độ trễ. Sau đó thay đổi một hành vi như lượng cấp phát hoặc thời gian chờ ở phụ thuộc thử nghiệm. Giải thích vì sao hai tình huống có thể cùng làm request chậm nhưng tạo dấu vết runtime khác nhau.

## 6. Kiến thức nền về cloud và container

### 6.1. Nhận diện ranh giới tài nguyên

Các khái niệm cần biết gồm:

- Account, project hoặc subscription là ranh giới quản trị và tài nguyên theo nhà cung cấp.
- Region và availability zone mô tả vị trí cùng miền lỗi ở cấp phù hợp.
- VM là một đơn vị tính toán có hệ điều hành; container là cách đóng gói và cô lập tiến trình trên nền tảng đang chạy nó.
- Dịch vụ managed có một phần vận hành do nhà cung cấp chịu trách nhiệm.
- Load balancer, database, cache, queue và storage có metric, giới hạn và điểm lỗi riêng.

Một service có thể chạy trên nhiều instance, pod hoặc VM. Tài nguyên vật lý biến đổi không nên làm mất khả năng tìm theo danh tính logic của service.

### 6.2. Tài nguyên ngắn hạn và autoscaling

Autoscaling thay đổi số lượng tài nguyên theo chính sách. Khi xem metrics, cần phân biệt:

- Tổng tải trên toàn service.
- Tải trung bình hoặc phân bố trên mỗi instance.
- Số lượng instance đang sẵn sàng phục vụ.
- Công suất được cấp và mức sử dụng công suất đó.

Ví dụ, CPU trung bình mỗi instance giảm sau khi scale out không nhất thiết có nghĩa công việc mỗi request đã rẻ hơn. Tổng lượng CPU có thể tăng hoặc giữ nguyên trong khi tải được chia cho nhiều instance.

Một container thay thế có ID mới nhưng vẫn thuộc cùng service. Tag ổn định như service, environment, cluster hoặc region giúp theo dõi qua vòng đời tài nguyên. Định danh tài nguyên chi tiết vẫn có ích để điều tra một instance cụ thể.

### 6.3. IAM và quyền tích hợp

Tích hợp cloud cần đúng quyền để đọc hoặc nhận các dữ liệu được chọn. Người học nên hiểu vai trò, chính sách và phạm vi quyền ở mức đủ để phân biệt:

- Không có tài nguyên.
- Có tài nguyên nhưng tích hợp chưa được phép đọc.
- Có quyền đọc metadata nhưng chưa có quyền với loại dữ liệu cần dùng.
- Dữ liệu nằm ở account hoặc region khác phạm vi đang xem.

Quyền nên phù hợp công việc cần làm. Tránh dùng quyền quá rộng để che đi việc chưa hiểu tích hợp thực sự cần gì. Khóa, token và thông tin xác thực phải được quản lý theo cơ chế bí mật của môi trường.

### 6.4. Độ trễ và ngữ nghĩa của metrics cloud

Metrics từ nhà cung cấp có thể được công bố theo khoảng và đến sau thời điểm đo. Kiểu tổng hợp, đơn vị và nhịp cập nhật của mỗi metric cần được đọc đúng.

Một tỷ lệ trung bình của nhà cung cấp không nhất thiết tương đương tỷ lệ tính từ dữ liệu request tại ứng dụng. Một metric ở load balancer có thể bao gồm hoặc loại trừ những trường hợp khác với metric của service.

Khi nối dữ liệu cloud với Datadog, kiểm tra định danh tài nguyên, region, đơn vị, cửa sổ và độ trễ. Monitor đánh giá quá sát hiện tại có thể gặp cửa sổ chưa có dữ liệu đầy đủ.

### 6.5. Trách nhiệm vận hành vẫn cần được phân định

Với database managed, nhóm ứng dụng vẫn cần hiểu pool kết nối, truy vấn, timeout và mức tải. Nhà cung cấp quản lý một phần hạ tầng không có nghĩa mọi vấn đề hiệu năng đều được giải quyết tự động.

Đối với một sự cố, hãy xác định nhóm nào có thể kiểm tra hoặc thay đổi từng lớp: ứng dụng, cluster, network, dịch vụ managed và tài khoản cloud. Dashboard cùng thông báo cần giúp đưa vấn đề đến đúng nơi chịu trách nhiệm.

**Bài thực hành nền:** chọn một tài nguyên cloud hoặc container đang được phép quan sát. Nối nó với service, xác định region hoặc cluster, xem sự kiện thay thế/scale nếu có và giải thích ảnh hưởng lên biểu đồ tổng so với biểu đồ theo instance.

## 7. Lộ trình học Datadog theo các chặng có đầu ra

Các chặng dưới đây có thể lặp lại theo độ phức tạp tăng dần. Người đã có nền tảng có thể dùng đầu ra để tự kiểm tra và đi nhanh qua những phần đã nắm.

| Chặng | Trọng tâm | Kiến thức nền đi kèm | Đầu ra cần có |
| --- | --- | --- | --- |
| 1 | Nhận diện hệ thống và tín hiệu | Service, tiến trình, request, đơn vị thời gian | Sơ đồ service, phụ thuộc và các tín hiệu hiện có |
| 2 | Thu thập hạ tầng | CPU, bộ nhớ, đĩa, container | Dữ liệu host/container có thể truy vấn, biết phạm vi đo |
| 3 | Logs có cấu trúc | Timestamp, mức độ, định danh, dữ liệu nhạy cảm | Tìm được một thao tác theo thuộc tính và giải thích parser |
| 4 | APM và tương quan | HTTP, tracing context, timeout, retry | Một trace có ý nghĩa và đường nối sang log khi đã cấu hình |
| 5 | JVM và profiles | Heap, GC, threads, JIT, tài nguyên tiến trình | Phân tích một tình huống CPU, bộ nhớ hoặc chờ có bằng chứng |
| 6 | Cloud và hệ thống nhiều tài nguyên | IAM, region, managed service, autoscaling | Nối tài nguyên động với service và hiểu độ trễ dữ liệu |
| 7 | Dashboard và monitor | Tổng hợp, cửa sổ thời gian, ngưỡng, dữ liệu thiếu | Dashboard đọc được, monitor có người nhận và được kiểm chứng |
| 8 | Vận hành và tối ưu thu thập | Điều tra, cardinality, sampling, lưu giữ | Một báo cáo điều tra và một đề xuất cải thiện dữ liệu/chi phí |

### Chặng 1: đặt câu hỏi trước khi mở công cụ

Chọn một hành trình như “người dùng gọi endpoint và nhận kết quả”. Xác định service nào tham gia, phụ thuộc nào có thể làm chậm và thế nào là kết quả thành công.

Phân loại câu hỏi:

- Sức khỏe: có đang lỗi hoặc chậm không?
- Phạm vi: bao nhiêu request, service hoặc khu vực bị ảnh hưởng?
- Cơ chế: thời gian hoặc lỗi xuất hiện ở đâu?
- Thay đổi: điều gì vừa được triển khai hoặc cấu hình lại?

Đầu ra là bản đồ quan sát ban đầu. Có thể ghi rõ những khoảng chưa có dữ liệu; không cần giả định hệ thống đã đủ instrumentation.

### Chặng 2: chứng minh dữ liệu hạ tầng đang đi đúng đường

Kiểm tra nguồn, thành phần thu thập và nơi dữ liệu xuất hiện. Dùng một vài metrics cơ bản rồi giải thích đơn vị, host/container liên quan và nhịp cập nhật.

Chưa cần xây dashboard lớn. Một biểu đồ được hiểu đúng có giá trị hơn nhiều widget không rõ phạm vi.

### Chặng 3: làm cho log có thể tìm và hiểu

Thống nhất timestamp, service, môi trường, mức độ và trường cần điều tra. Tìm một thao tác cụ thể rồi xác nhận dữ liệu đã được phân tích đúng.

Thực hành phân biệt “không có log” với “bộ lọc chưa khớp”. Kiểm tra quyền đọc nguồn, thời gian, pipeline và chính sách dữ liệu trước khi kết luận ứng dụng không chạy nhánh đó.

### Chặng 4: theo dõi request qua các phụ thuộc

Bắt đầu từ một request bình thường rồi xem một request chậm. Đọc span cha, span con, thời gian chồng lấp và thao tác chờ.

Thử nối log với trace bằng cơ chế tương quan phù hợp. Xác nhận ngữ cảnh truyền qua ranh giới service, thay vì chỉ kiểm tra rằng mỗi service có trace riêng.

### Chặng 5: giải thích điều xảy ra trong JVM

Đối chiếu JVM metrics với tổng tài nguyên của tiến trình và container. Chọn một câu hỏi cụ thể, chẳng hạn “độ trễ tăng có đi cùng GC pause không?” hoặc “CPU chủ yếu nằm ở stack nào?”.

Dùng profiler khi môi trường hỗ trợ loại profile cần thiết. Ghi rõ phạm vi thời gian và service/version; không biến profile của cả tiến trình thành bằng chứng chỉ của một request nếu chưa có liên kết tương ứng.

### Chặng 6: giữ ngữ cảnh khi tài nguyên thay đổi

Quan sát việc scale, thay thế instance hoặc triển khai phiên bản mới. So sánh tag logic ổn định với định danh tài nguyên ngắn hạn.

Kiểm tra dữ liệu từ dịch vụ cloud đến theo nhịp nào và có độ trễ bao nhiêu trong quan sát thực tế. Sử dụng kết quả này khi thiết kế monitor.

### Chặng 7: chuyển dữ liệu thành tín hiệu hành động

Dashboard cần trả lời những câu hỏi đã chọn: lưu lượng, lỗi, độ trễ và tài nguyên hoặc phụ thuộc liên quan. Đặt đơn vị và phạm vi rõ ràng.

Monitor cần có ý nghĩa vận hành, truy vấn phù hợp, cửa sổ, ngưỡng, chính sách dữ liệu thiếu và nơi nhận. Kiểm chứng cả phát hiện, thông báo và phục hồi trong môi trường thử nghiệm được phép.

### Chặng 8: điều tra và cải tiến

Tạo một tình huống thử có kiểm soát rồi lập báo cáo ngắn:

1. Biểu hiện và phạm vi ảnh hưởng.
2. Dòng thời gian có mốc thay đổi.
3. Các giả thuyết đã kiểm tra.
4. Metrics, logs, traces hoặc profiles hỗ trợ kết luận.
5. Hành động giảm ảnh hưởng và bằng chứng phục hồi.
6. Khoảng mù dữ liệu và một thay đổi ưu tiên tiếp theo.

Sau đó xem dữ liệu nào hữu ích, dữ liệu nào lặp hoặc không có người dùng, tag nào tăng quá nhiều giá trị và chính sách thu thập nào cần điều chỉnh.

## 8. Chọn nhánh học sâu theo công việc

| Vai trò hoặc nhu cầu | Phần nên học sâu hơn | Kết quả mong muốn |
| --- | --- | --- |
| Backend Java | JVM, instrumentation, truy vấn, pool và phụ thuộc | Giải thích độ trễ và tài nguyên đến mức mã hoặc thao tác |
| Hạ tầng/SRE | Hệ điều hành, container, network, cloud, cảnh báo | Định vị miền lỗi và phản ứng ổn định khi tài nguyên thay đổi |
| Nhóm nền tảng | Thu thập, tag, tương quan, quyền và chi phí | Tạo chuẩn dùng chung và giảm các khoảng mù giữa nhiều service |
| Chủ service | Hành trình người dùng, lỗi, độ trễ, dashboard, vận hành | Biết sức khỏe service và có hướng xử lý khi bị ảnh hưởng |

Các nhánh vẫn cần nền chung. Người làm ứng dụng cần hiểu giới hạn container; người làm hạ tầng cần hiểu một request có thể đang chờ pool hoặc retry trong ứng dụng.

## 9. Những lối học dễ gây hiểu sai

### Học theo tên màn hình

Biết mở một trang là kỹ năng thao tác. Để điều tra được, cần biết dữ liệu trong trang đó được tạo, lấy mẫu, tổng hợp và lọc như thế nào. Với mỗi màn hình mới, hãy hỏi nó giúp kiểm tra giả thuyết nào.

### Cố nhớ mọi metric

Số lượng metric có thể rất lớn và thay đổi theo tích hợp. Cách bền vững hơn là hiểu đại lượng, đơn vị, nguồn và phạm vi, rồi tìm metric phù hợp với câu hỏi.

### Coi dữ liệu tương quan là nguyên nhân

Deployment, CPU và độ trễ cùng tăng tạo ra hướng điều tra. Kết luận cần thêm cơ chế, phạm vi và kiểm chứng. Giữ nguyên sự khác biệt giữa quan sát và giả thuyết trong ghi chép.

### Bỏ qua dữ liệu thiếu

Một biểu đồ trống có thể phản ánh mất telemetry. Học cách kiểm tra đường thu thập, timestamp và bộ lọc là một phần của năng lực quan sát, không chỉ là công việc cài đặt ban đầu.

### Bật mọi dữ liệu ngay từ đầu

Khối lượng lớn có thể làm khó tìm thông tin và tăng chi phí. Mở rộng thu thập theo những câu hỏi chưa trả lời được, giữ các tín hiệu cần cho sự cố quan trọng và xem lại lựa chọn sau mỗi bài thực hành.

### So sánh trong điều kiện không tương đương

Hai phiên bản cần được đối chiếu với traffic, tài nguyên, tuổi tiến trình và loại request phù hợp. Một thay đổi về cache hoặc autoscaling có thể làm lệch cách hiểu nếu chỉ xem một giá trị trung bình.

## 10. Tự đánh giá trước khi chuyển sang bài thực hành lớn

Có thể dùng các câu hỏi sau để kiểm tra mức sẵn sàng:

1. Nếu CPU hiển thị 100%, tôi xác định mẫu số và giới hạn tài nguyên ở đâu?
2. Nếu RSS cao nhưng heap thấp, tôi sẽ kiểm tra những phần nào khác?
3. Nếu request chậm nhưng CPU thấp, những nguồn chờ nào đáng xem?
4. Tôi phân biệt được DNS, kết nối, TLS, HTTP error và timeout bằng dữ liệu nào?
5. Retry làm thay đổi số lần gọi, độ trễ và số log lỗi như thế nào?
6. Tôi biết service đang chạy trên host/container hoặc tài nguyên cloud nào không?
7. Khi một instance bị thay thế, tôi còn tìm được lịch sử theo service và version không?
8. Nếu không thấy dữ liệu, tôi biết kiểm tra nguồn, collector, pipeline và truy vấn theo thứ tự nào?
9. Tôi giải thích được sự khác nhau giữa một trace được giữ để điều tra và metric về toàn bộ lưu lượng không?
10. Tôi biết monitor đánh giá phạm vi nào, xử lý dữ liệu thiếu ra sao và gửi thông báo đến đâu không?
11. Tôi có thể nêu một tag hữu ích và một tag có nguy cơ cardinality cao không?
12. Sau một thay đổi, tôi có đủ dữ liệu để xác nhận phục hồi hay chỉ thấy một biểu đồ giảm?

Không cần trả lời mọi câu ngay trong lần học đầu tiên. Những câu chưa trả lời được chính là đầu vào cho vòng thực hành tiếp theo. Khi mỗi lần học tạo ra một sơ đồ rõ hơn, một phép đo hiểu đúng hơn hoặc một cuộc điều tra có bằng chứng tốt hơn, người học đang tiến tới khả năng vận hành hệ thống bằng Datadog một cách chủ động.