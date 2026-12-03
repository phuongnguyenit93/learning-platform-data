# Phụ thuộc bắt buộc, tùy chọn và được kích hoạt theo nhu cầu

## 1. Vì sao cần phân loại phụ thuộc?

Một chương trình hiếm khi hoạt động chỉ với mã và tài nguyên của chính nó. Khi khởi động hoặc thực hiện một chức năng, chương trình có thể cần thư viện, dịch vụ bên ngoài, hệ điều hành, thiết bị, plugin, cấu hình hoặc dữ liệu do thành phần khác cung cấp. Những thành phần và điều kiện đó tạo thành **dependency (phụ thuộc)** của chương trình.

Không phải phụ thuộc nào cũng có cùng vai trò. Một thư viện mã hóa có thể cần thiết để dịch vụ khởi động; một thư viện tạo biểu đồ chỉ cần khi người dùng mở chức năng báo cáo; một plugin xuất định dạng đặc biệt có thể không được cài trên mọi máy. Nếu runtime xử lý tất cả như nhau, chương trình có thể khởi động thất bại vì một tính năng phụ, tải quá nhiều thành phần không cần thiết hoặc chỉ phát hiện một phụ thuộc quan trọng bị thiếu khi đã nhận request.

Ba cách phân loại thường gặp:

- **Required dependency (phụ thuộc bắt buộc):** chức năng hoặc phạm vi hoạt động đã cam kết không thể thực hiện đúng nếu thiếu phụ thuộc.
- **Optional dependency (phụ thuộc tùy chọn):** chương trình vẫn có thể cung cấp phần chức năng cốt lõi khi phụ thuộc không hiện diện, miễn là giới hạn được công bố và xử lý đúng.
- **On-demand dependency (phụ thuộc kích hoạt theo nhu cầu):** chỉ được nạp, khởi tạo hoặc kết nối khi chức năng cần nó được sử dụng.

Ba nhóm này mô tả những khía cạnh có liên quan nhưng không hoàn toàn loại trừ nhau. Một phụ thuộc có thể vừa bắt buộc đối với một tính năng, vừa chỉ được nạp khi tính năng đó được gọi. Một phụ thuộc tùy chọn cũng có thể được tải sẵn hoặc tải theo nhu cầu.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này xem phụ thuộc ở mức kiến trúc chương trình, môi trường thực thi và vòng đời phần mềm; các khái niệm áp dụng cho dịch vụ, ứng dụng desktop, công cụ nền, hệ thống nhúng và phần mềm có plugin.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt library, dependency, service, plugin và tài nguyên được quản lý.
2. Xác định phụ thuộc nào bắt buộc, tùy chọn hoặc chỉ cần khi chức năng được gọi.
3. Phân biệt yêu cầu về tính cần thiết với thời điểm nạp và khởi tạo.
4. Đọc dependency graph và nhận diện phụ thuộc trực tiếp, gián tiếp, xung đột hoặc chu trình.
5. Thiết kế kiểm tra khả năng, phiên bản và tương thích trước khi sử dụng.
6. Chọn cách xử lý khi phụ thuộc không có, không tương thích hoặc lỗi giữa chừng.
7. Quản lý bảo mật, đóng gói, tái lập môi trường và vòng đời của phụ thuộc.

## 2. Library và dependency không đồng nghĩa

**Library (thư viện)** là thành phần cung cấp mã, dữ liệu hoặc chức năng có thể được chương trình sử dụng. Thư viện có thể được liên kết vào chương trình, nạp khi chạy hoặc được gọi thông qua một giao diện dịch vụ.

**Dependency (phụ thuộc)** là bất kỳ thành phần, điều kiện hoặc tài nguyên nào mà một chức năng cần dựa vào để hoạt động đúng. Vì vậy, thư viện chỉ là một loại phụ thuộc.

Ví dụ về các phụ thuộc:

- Thư viện cung cấp khả năng mã hóa hoặc nén.
- Dịch vụ database hoặc dịch vụ xác thực.
- Hệ điều hành cung cấp socket, timer hoặc quyền truy cập tệp.
- Plugin bổ sung định dạng nhập/xuất.
- Driver và thiết bị phần cứng.
- Tệp cấu hình, schema, chứng chỉ hoặc bộ dữ liệu.
- Dịch vụ DNS, message broker hoặc API từ hệ thống khác.

Một chương trình có thể phụ thuộc vào một khả năng của hệ điều hành mà không cần cài một thư viện riêng. Ngược lại, có thư viện được đóng gói cùng chương trình nhưng không phải đường thực thi nào cũng cần nạp hoặc khởi tạo nó.

### 2.1. Phụ thuộc ở nhiều lớp

Có thể phân nhóm theo nơi cung cấp:

| Lớp | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Runtime/platform** | Dịch vụ hệ thống, API nền tảng, môi trường thực thi | Phiên bản, quyền, khả năng có sẵn |
| **Library** | Thành phần mã hóa, xử lý ảnh, phân tích dữ liệu | API/ABI, phiên bản, kiến trúc, giấy phép |
| **Service** | Database, API, broker, identity provider | Endpoint, xác thực, khả dụng, giao thức |
| **Plugin/extension** | Bộ xuất báo cáo, adapter, module mở rộng | Tương thích, nguồn tin cậy, khả năng được bật |
| **Resource/data** | File cấu hình, schema, model, chứng chỉ | Tồn tại, định dạng, quyền, tính toàn vẹn |
| **Device/driver** | Camera, GPU, thiết bị ngoại vi | Driver, quyền, trạng thái thiết bị |

### 2.2. Phụ thuộc có thể là chức năng hoặc điều kiện

Một tính năng có thể phụ thuộc vào việc có thiết bị camera, chứ không chỉ phụ thuộc vào một thư viện. Một thao tác có thể cần quyền truy cập thư mục hoặc một biến cấu hình. Những điều kiện này cũng cần được kiểm tra và biểu diễn trong hợp đồng vận hành.

## 3. Ba cách phân loại: tính cần thiết và thời điểm kích hoạt

Required, optional và on-demand thường bị hiểu nhầm là ba lựa chọn ngang hàng. Thực tế, có hai câu hỏi riêng:

1. **Tính cần thiết:** nếu không có phụ thuộc thì chức năng hoặc chương trình có còn đáp ứng hợp đồng không?
2. **Thời điểm kích hoạt:** phụ thuộc được nạp/khởi tạo lúc khởi động hay chỉ khi cần?

| Tính cần thiết | Kích hoạt sớm | Kích hoạt theo nhu cầu |
| --- | --- | --- |
| **Bắt buộc cho ứng dụng cốt lõi** | Kiểm tra/nạp khi khởi động; thiếu thì không thể phục vụ đúng | Có thể trì hoãn nếu chương trình có trạng thái khởi động hợp lệ nhưng chưa nhận chức năng cần phụ thuộc |
| **Tùy chọn hoặc chỉ bắt buộc cho một tính năng** | Có thể phát hiện sớm và bật/tắt tính năng | Chỉ nạp khi người dùng hoặc request gọi tính năng |

### 3.1. Required không nhất thiết phải nạp ngay khi process vừa chạy

Một dịch vụ có thể khởi động ở chế độ quản trị hoặc health-check trong khi một tính năng chuyên biệt chưa được kích hoạt. Phụ thuộc của tính năng đó vẫn là bắt buộc đối với tính năng, nhưng chưa nhất thiết là điều kiện để toàn bộ tiến trình bắt đầu.

Điều quan trọng là phân biệt:

- **Startup requirement:** thiếu phụ thuộc thì ứng dụng không thể vào trạng thái sẵn sàng theo hợp đồng.
- **Feature requirement:** thiếu phụ thuộc thì một chức năng cụ thể không thể hoạt động.
- **Request-time requirement:** chỉ một loại request cần phụ thuộc.

### 3.2. Optional không có nghĩa là không quan trọng

Một phụ thuộc có thể tùy chọn đối với chức năng cốt lõi nhưng rất quan trọng đối với nhóm người dùng cụ thể. Nếu nó vắng mặt, ứng dụng phải công bố chức năng nào bị tắt và không được giả vờ rằng kết quả vẫn đầy đủ.

### 3.3. On-demand nói về thời điểm, không tự nói về mức độ quan trọng

Một thư viện có thể chỉ được nạp khi mở chức năng giải mã một định dạng, nhưng khi đã chọn định dạng đó thì thư viện là bắt buộc. On-demand giúp tránh chi phí khi chức năng chưa được sử dụng; nó không tự biến lỗi thiếu phụ thuộc thành lỗi có thể bỏ qua.

## 4. Required dependency: phụ thuộc bắt buộc

Một phụ thuộc là bắt buộc khi thiếu nó sẽ làm chương trình hoặc một chức năng đã cam kết không thể hoạt động đúng.

Ví dụ:

- Dịch vụ xác thực bắt buộc đối với endpoint cần xác minh danh tính.
- Thư viện giải mã bắt buộc để đọc định dạng dữ liệu mà sản phẩm cam kết hỗ trợ.
- Schema bắt buộc để diễn giải dữ liệu đã lưu.
- Dịch vụ lưu trữ bắt buộc để commit một giao dịch.
- Driver bắt buộc đối với chức năng điều khiển thiết bị cụ thể.

### 4.1. Xác định phạm vi bắt buộc

Không nên gắn nhãn required chỉ vì một thành phần được dùng ở đâu đó trong mã. Cần hỏi:

- Bắt buộc cho toàn bộ tiến trình hay chỉ một chức năng?
- Bắt buộc để khởi động hay chỉ trước khi nhận loại request cụ thể?
- Có thể thay bằng thành phần tương đương không?
- Nếu phụ thuộc mất sau khi khởi động, phạm vi nào bị ảnh hưởng?
- Có thể tiếp tục ở chế độ suy giảm mà vẫn giữ hợp đồng không?

### 4.2. Kiểm tra sớm

Với startup requirement, nên kiểm tra khả năng tồn tại, phiên bản, quyền, cấu hình và kết nối cần thiết trước khi đánh dấu ứng dụng sẵn sàng.

~~~text
startup():
    verifyRequiredRuntime()
    verifyRequiredLibraries()
    verifyRequiredConfiguration()
    verifyRequiredServices()

    if anyRequiredCheckFailed:
        reportStartupFailure()
        stopStartup()

    markReady()
~~~

Đây là mã giả. Việc kiểm tra kết nối phụ thuộc có thể cần timeout và chính sách riêng; không nên để startup chờ vô hạn.

### 4.3. Không chỉ kiểm tra “có tồn tại”

Một thư viện có thể hiện diện nhưng thiếu API cần dùng; dịch vụ có thể trả lời nhưng sai giao thức; schema có thể tồn tại nhưng ở phiên bản không tương thích. Required dependency cần được kiểm tra theo capability và contract, không chỉ theo tên hoặc đường dẫn.

### 4.4. Khi phụ thuộc bắt buộc mất sau startup

Một phụ thuộc bắt buộc có thể trở nên unavailable khi dịch vụ đã chạy. Ứng dụng cần chuyển trạng thái phù hợp:

- Tạm ngừng nhận request cần phụ thuộc.
- Đánh dấu readiness không đạt nếu dịch vụ không thể đáp ứng.
- Retry hoặc reconnect có giới hạn nếu lỗi tạm thời.
- Bảo toàn dữ liệu và trạng thái giao dịch.
- Báo lỗi cho caller mà không trả kết quả giả.

Không phải mọi phụ thuộc mất đều cần kết thúc toàn bộ tiến trình; phạm vi phụ thuộc và khả năng phục hồi quyết định phản ứng.

## 5. Optional dependency: phụ thuộc tùy chọn

Optional dependency hỗ trợ chức năng bổ sung nhưng không cần thiết để ứng dụng cung cấp phần cốt lõi đã cam kết.

Ví dụ:

- Plugin xuất một định dạng báo cáo hiếm dùng.
- Thư viện tạo thumbnail trong khi chức năng xem nội dung gốc vẫn hoạt động.
- Dịch vụ gợi ý giúp tăng trải nghiệm nhưng không ảnh hưởng thao tác chính.
- Bộ tích hợp với thiết bị không có trên mọi máy.
- Thành phần gửi telemetry tùy chọn.

### 5.1. Xác định fallback

Khi optional dependency không có, chương trình cần biết có thể làm gì:

- Ẩn hoặc vô hiệu hóa tính năng liên quan.
- Hiển thị thông báo rằng tính năng không khả dụng.
- Dùng một cách triển khai thay thế đã được kiểm thử.
- Trả kết quả suy giảm với giới hạn được công bố.
- Bỏ qua công việc phụ không ảnh hưởng nghiệp vụ chính.

### 5.2. Fallback phải giữ đúng ý nghĩa

Ví dụ, nếu thư viện tạo thumbnail không có, ứng dụng có thể hiển thị ảnh gốc. Nhưng nếu dịch vụ kiểm tra quyền không có, không được tự động cho phép truy cập để giữ trải nghiệm. Tính tùy chọn phải được đánh giá theo an toàn và hợp đồng nghiệp vụ.

### 5.3. Không biến lỗi của required dependency thành optional

Một thành phần có thể được đóng gói tùy chọn nhưng lại trở thành bắt buộc khi một chức năng được bật. Nếu người dùng bật tính năng đó mà phụ thuộc thiếu, phải báo lỗi rõ ràng; không nên âm thầm bỏ qua và trả kết quả thiếu.

### 5.4. Khả năng suy giảm cần quan sát được

Nên công bố trạng thái tính năng, lý do không khả dụng và phiên bản phụ thuộc nếu phù hợp. Điều này giúp vận hành phân biệt “tính năng không được cài” với “tính năng đã cài nhưng đang lỗi”.

## 6. On-demand dependency: phụ thuộc được kích hoạt theo nhu cầu

On-demand dependency chỉ được nạp, khởi tạo, kết nối hoặc cấp phát khi một đường thực thi cần nó.

Ví dụ:

- Nạp plugin nhập một định dạng hiếm khi người dùng chọn định dạng đó.
- Mở kết nối tới kho lưu trữ lạnh khi có yêu cầu truy xuất.
- Khởi tạo bộ xử lý video khi người dùng mở nội dung video.
- Nạp thành phần xuất PDF khi chức năng xuất được gọi.
- Tạo kết nối database tới một shard chỉ khi có request thuộc shard đó.

### 6.1. Lợi ích

- Giảm thời gian và chi phí khởi động.
- Giảm bộ nhớ khi tính năng chưa được dùng.
- Không phải kết nối tới mọi dịch vụ trong mọi phiên.
- Giảm bề mặt mã và thành phần được nạp trong đường chạy thông thường.
- Cho phép triển khai tính năng theo nhu cầu.

### 6.2. Chi phí

- Lần sử dụng đầu tiên có thể chậm hơn.
- Lỗi thiếu hoặc không tương thích chỉ xuất hiện khi kích hoạt.
- Nhiều request đầu tiên có thể cùng tranh chấp khởi tạo.
- Việc hủy hoặc shutdown cần xét thành phần đang được nạp.
- Trạng thái “chưa khởi tạo”, “đang khởi tạo”, “sẵn sàng” và “khởi tạo thất bại” cần được quản lý.

### 6.3. Lazy loading và lazy initialization

Hai khái niệm thường được gộp:

- **Lazy loading:** trì hoãn việc nạp mã hoặc tài nguyên cho tới khi cần.
- **Lazy initialization:** trì hoãn việc tạo đối tượng, kết nối hoặc trạng thái runtime cho tới lần sử dụng đầu.

Một thành phần có thể được nạp sẵn nhưng khởi tạo muộn; hoặc mã chỉ được nạp khi chức năng được gọi. Cần xác định rõ bước nào đang được trì hoãn.

### 6.4. On-demand vẫn cần kiểm tra trước khi sử dụng

Khi chức năng được gọi, runtime cần xác minh phụ thuộc có thể được nạp và đáp ứng contract. Nếu không, trả lỗi ở đúng ranh giới chức năng và cleanup mọi tài nguyên đã tạo một phần.

## 7. Ma trận phân loại theo chức năng

Một ứng dụng có thể chia phụ thuộc theo từng chức năng thay vì gắn một nhãn chung cho toàn bộ tiến trình:

| Chức năng | Phụ thuộc | Tính cần thiết | Thời điểm kích hoạt |
| --- | --- | --- | --- |
| Đăng nhập | Dịch vụ xác thực | Bắt buộc cho đăng nhập | Kết nối khi request tới |
| Đọc dữ liệu cốt lõi | Database chính | Bắt buộc cho truy vấn dữ liệu | Có thể tạo pool khi startup |
| Xem nội dung | Bộ giải mã định dạng phổ biến | Bắt buộc cho định dạng đó | Có thể nạp sẵn |
| Xuất PDF | Thành phần tạo PDF | Bắt buộc cho chức năng xuất PDF | On-demand |
| Tạo thumbnail | Bộ xử lý ảnh nâng cao | Tùy chọn nếu có fallback ảnh gốc | On-demand |
| Gợi ý nội dung | Dịch vụ recommendation | Tùy chọn cho trải nghiệm | On-demand |
| Health check cơ bản | Không cần dịch vụ gợi ý | Không phụ thuộc | Chạy độc lập |

### 7.1. Một phụ thuộc có thể có nhiều vai trò

Database có thể bắt buộc cho endpoint đọc dữ liệu nhưng không cần cho trang health-check tĩnh. Thư viện có thể bắt buộc với một định dạng file nhưng tùy chọn với ứng dụng tổng thể.

### 7.2. Phân loại cần gắn với capability

Thay vì chỉ ghi “dependency X là optional”, nên ghi rõ “X là bắt buộc cho capability Y, được nạp theo nhu cầu và có fallback Z nếu capability Y không được bật”. Cách mô tả này giúp startup check và feature check không mâu thuẫn.

## 8. Dependency graph: đồ thị phụ thuộc

Một chương trình có thể phụ thuộc trực tiếp vào A và B; A lại phụ thuộc C; B phụ thuộc D. Các quan hệ đó tạo thành dependency graph.

~~~text
              Application
               /       \
              v         v
        Library A    Service B
           |             |
           v             v
        Library C     Library D
~~~

### 8.1. Direct dependency

Direct dependency là thành phần mà một thành phần khác khai báo hoặc gọi trực tiếp. Ví dụ, ứng dụng gọi API của Library A nên A là phụ thuộc trực tiếp.

### 8.2. Transitive dependency

Transitive dependency là phụ thuộc gián tiếp xuất hiện thông qua một phụ thuộc khác. Nếu A cần C, ứng dụng có thể phải cung cấp C dù mã ứng dụng không gọi C trực tiếp.

### 8.3. Vì sao cần biết toàn bộ graph?

- Một dependency gián tiếp có thể gây xung đột phiên bản.
- Một bản cập nhật nhỏ của A có thể kéo theo thay đổi C.
- Lỗ hổng bảo mật có thể nằm trong thành phần không được ứng dụng gọi trực tiếp.
- Kích thước triển khai và thời gian khởi động phụ thuộc tổng graph.
- Chuỗi phụ thuộc dịch vụ có thể làm tăng latency và tạo điểm lỗi liên hoàn.

### 8.4. Chu trình phụ thuộc

Nếu A cần B để khởi tạo còn B lại cần A, graph có chu trình. Chu trình có thể làm thứ tự khởi tạo không xác định hoặc dẫn tới trạng thái khởi tạo dở dang. Cần tách giao diện, trì hoãn một bước hoặc thiết kế lại ranh giới để loại bỏ chu trình.

## 9. Thứ tự khởi tạo và dependency graph

Khi khởi tạo nhiều thành phần, thứ tự phải tôn trọng quan hệ phụ thuộc. Nếu B cần A sẵn sàng, A phải được khởi tạo trước khi B sử dụng.

~~~text
1. Load configuration
2. Initialize platform services
3. Initialize required libraries
4. Establish required service connections
5. Initialize dependent components
6. Validate readiness
7. Accept work
~~~

### 9.1. Khởi tạo theo thứ tự topo

Với graph không có chu trình, có thể tìm một thứ tự mà mỗi node chỉ được khởi tạo sau các dependency của nó. Đây là cách khái quát để tránh gọi một thành phần khi nền tảng nó cần chưa sẵn sàng.

### 9.2. Khởi tạo song song

Các dependency không phụ thuộc nhau có thể được khởi tạo song song. Tuy nhiên, cần giới hạn concurrency, thu thập lỗi và chỉ đánh dấu sẵn sàng khi tất cả dependency bắt buộc của capability cần phục vụ đã đạt trạng thái phù hợp.

### 9.3. Khởi tạo một phần

Nếu một dependency tùy chọn lỗi, chương trình có thể tiếp tục với capability bị tắt. Nếu một dependency bắt buộc cho startup lỗi, startup cần thất bại hoặc chuyển sang chế độ chưa sẵn sàng theo hợp đồng.

### 9.4. Cleanup theo thứ tự ngược

Nếu B được khởi tạo dựa trên A, thường cần dừng B trước rồi mới đóng A. Shutdown theo thứ tự ngược giúp thành phần phụ thuộc không truy cập tài nguyên nền đã bị giải phóng.

## 10. Phiên bản và tương thích

Phụ thuộc có thể tồn tại nhưng không tương thích với chương trình. Cần phân biệt:

- **Presence:** thành phần có hiện diện không?
- **Version:** phiên bản nào đang được cung cấp?
- **API compatibility:** giao diện mà chương trình gọi có tồn tại và giữ ngữ nghĩa không?
- **ABI compatibility:** cách gọi ở mức nhị phân, layout dữ liệu và quy ước gọi có tương thích không?
- **Behavioral compatibility:** hành vi thực tế có đáp ứng contract không?
- **Platform compatibility:** kiến trúc CPU, hệ điều hành và môi trường có hỗ trợ không?

### 10.1. Version range

Một ứng dụng có thể yêu cầu phiên bản tối thiểu hoặc một khoảng phiên bản. Khoảng quá rộng có thể nhận phiên bản chưa kiểm thử; khoảng quá hẹp có thể gây khó triển khai và cập nhật.

### 10.2. API/ABI khác nhau

API là giao diện ở mức lập trình; ABI là hợp đồng nhị phân giữa các thành phần đã biên dịch. Một thay đổi có thể giữ API nhưng phá ABI, hoặc giữ ABI nhưng đổi hành vi. Vì vậy, chỉ kiểm tra tên thư viện hoặc version string không đủ cho mọi trường hợp.

### 10.3. Capability detection

Thay vì chỉ hỏi “phiên bản có đủ mới không?”, có thể kiểm tra capability cụ thể mà chương trình cần. Cách này hữu ích khi nhà cung cấp thêm tính năng theo bản vá, cấu hình hoặc nền tảng.

### 10.4. Không giả định phiên bản mới luôn tương thích

Phiên bản mới có thể bỏ API, thay hành vi mặc định hoặc đổi giao thức. Cần kiểm tra contract, migration notes và kiểm thử tương thích trước khi triển khai.

## 11. Dynamic loading và plugin

Dynamic loading là việc nạp một thành phần mã khi chương trình đang chạy, thay vì đưa toàn bộ mã vào một binary cố định. Plugin là một dạng mở rộng có thể được phát hiện và nạp theo một giao diện đã định nghĩa.

### 11.1. Các bước nạp

~~~text
Discover candidate
       |
       v
Verify source and compatibility
       |
       v
Load module
       |
       v
Resolve required interfaces
       |
       v
Initialize module
       |
       v
Register capability
       |
       v
Use / eventually unload
~~~

### 11.2. Load thành công chưa có nghĩa khởi tạo thành công

Hệ thống có thể tìm thấy và nạp được module nhưng bước resolve interface hoặc initialize vẫn thất bại. Cần phân biệt lỗi không tìm thấy, lỗi định dạng, lỗi phiên bản, lỗi symbol/API và lỗi khởi tạo.

### 11.3. Unload và vòng đời đối tượng

Không nên unload một module khi còn callback, object, thread hoặc function pointer của module đang được sử dụng. Cần dừng nhận công việc mới, chờ các lần gọi đang hoạt động kết thúc, giải phóng đối tượng thuộc module rồi mới unload theo hợp đồng.

### 11.4. Plugin là ranh giới tin cậy

Plugin có thể chạy mã trong cùng tiến trình và có quyền tương đương tiến trình chủ. Chỉ nạp plugin từ nguồn tin cậy, xác minh tính toàn vẹn và giới hạn quyền qua sandbox hoặc tiến trình riêng khi cần cô lập.

## 12. Lazy loading và lần sử dụng đầu tiên

On-demand loading giúp giảm chi phí ban đầu nhưng chuyển một phần chi phí và rủi ro sang request đầu tiên.

### 12.1. First-use latency

Request đầu tiên có thể phải:

- Tìm module.
- Đọc mã hoặc dữ liệu từ storage.
- Resolve symbol hoặc interface.
- Cấp phát bộ nhớ.
- Khởi tạo cấu trúc nội bộ.
- Kết nối dịch vụ.
- Thực hiện handshake hoặc tải model.

Do đó, latency lần đầu có thể cao hơn các lần tiếp theo. Cần đo riêng cold path và warm path.

### 12.2. Concurrent first-use

Nhiều request có thể cùng gọi một tính năng chưa khởi tạo. Nếu mỗi request tự nạp và khởi tạo một bản, có thể tạo duplicate resource hoặc race.

Một cơ chế khởi tạo dùng chung có thể có trạng thái:

~~~text
UNINITIALIZED -> INITIALIZING -> READY
                       |
                       v
                     FAILED
~~~

Các request đồng thời cần chờ cùng kết quả khởi tạo hoặc nhận lỗi theo chính sách. Cần tránh deadlock nếu quá trình khởi tạo lại gọi vào chính thành phần đang INITIALIZING.

### 12.3. Retry initialization

Nếu khởi tạo thất bại do lỗi tạm thời như dịch vụ chưa sẵn sàng, có thể cho phép retry có giới hạn. Nếu lỗi do phiên bản không tương thích hoặc cấu hình sai, retry liên tục không giúp ích.

### 12.4. Prewarm

Nếu tính năng cần latency ổn định, chương trình có thể prewarm phụ thuộc trước khi nhận request hoặc trước một giai đoạn tải cao. Đây là đánh đổi giữa thời gian khởi động/tài nguyên và độ trễ lần đầu.

## 13. Optional capability và feature detection

Một chương trình có thể phát hiện capability thay vì giả định mọi môi trường đều giống nhau.

Ví dụ:

- Thiết bị có hỗ trợ tăng tốc phần cứng không?
- Hệ điều hành có API cần thiết không?
- Plugin xuất định dạng có được cài không?
- Dịch vụ phụ thuộc có hỗ trợ phiên bản giao thức yêu cầu không?
- Thư viện có cung cấp tính năng cụ thể không?

### 13.1. Capability-based selection

Ứng dụng có thể chọn một trong các đường triển khai:

~~~text
if hardwareAccelerationAvailable:
    useHardwarePath()
else if optimizedLibraryAvailable:
    useOptimizedSoftwarePath()
else:
    useBasicSoftwarePath()
~~~

Các đường thay thế cần cho kết quả tương đương theo hợp đồng, hoặc công bố rõ giới hạn về chất lượng/hiệu năng.

### 13.2. Feature detection khác version check

Version check suy ra khả năng từ số phiên bản; feature detection kiểm tra trực tiếp capability. Feature detection thường linh hoạt hơn khi nhà cung cấp backport tính năng hoặc đóng gói khác nhau.

### 13.3. Không fallback khi làm thay đổi bảo mật

Nếu capability thiếu là xác minh chữ ký, mã hóa hoặc kiểm tra quyền, fallback có thể làm giảm bảo mật. Cần fail closed nếu không còn đáp ứng yêu cầu an toàn.

## 14. Khi phụ thuộc không có hoặc không hoạt động

Phản ứng cần dựa trên tính cần thiết, thời điểm kích hoạt và trạng thái thao tác.

| Trường hợp | Phản ứng thường phù hợp |
| --- | --- |
| Required startup dependency thiếu | Không đánh dấu ready; báo startup failure |
| Required feature dependency thiếu khi feature được gọi | Từ chối chức năng với mã lỗi rõ |
| Optional dependency thiếu | Tắt capability hoặc dùng fallback đã định nghĩa |
| On-demand dependency load thất bại | Kết thúc lần kích hoạt, cleanup phần đã tạo, cho retry nếu nguyên nhân cho phép |
| Service dependency tạm thời mất | Timeout, retry có giới hạn, circuit breaker hoặc degraded mode |
| Dependency không tương thích | Từ chối nạp/sử dụng; yêu cầu nâng cấp hoặc cấu hình đúng |
| Dependency trả dữ liệu sai | Cách ly kết quả, giữ nguyên trạng thái an toàn và báo lỗi contract |

### 14.1. Không coi mọi lỗi nạp là optional

Nếu một thành phần bắt buộc cho chức năng hiện tại không nạp được, chương trình phải báo chức năng thất bại. Việc bỏ qua lỗi và tiếp tục có thể tạo kết quả thiếu hoặc sai.

### 14.2. Không retry lỗi cấu hình hoặc tương thích vô hạn

Thiếu file, sai version, sai ABI hoặc quyền bị từ chối thường cần thay đổi môi trường. Retry ngay không làm điều kiện thay đổi.

### 14.3. Dependency health khác process health

Tiến trình có thể còn sống nhưng một dependency không sẵn sàng. Cần phân biệt liveness (tiến trình còn hoạt động) với readiness/capability health (có thể phục vụ chức năng nào).

## 15. Fallback và graceful degradation

Fallback là phương án thay thế khi phụ thuộc chính không dùng được. Graceful degradation là khả năng tiếp tục cung cấp một phần chức năng trong khi công bố giới hạn.

### 15.1. Fallback có cùng hợp đồng

Nếu thay thư viện nén bằng một implementation khác, cần xác minh định dạng đầu ra và khả năng đọc tương thích. Nếu thay dịch vụ dữ liệu bằng cache, cần công bố độ mới và giới hạn consistency.

### 15.2. Fallback có thể tốn tài nguyên hơn

Đường xử lý dự phòng bằng phần mềm có thể tiêu thụ CPU nhiều hơn đường tăng tốc phần cứng. Cần giới hạn concurrency hoặc giảm chất lượng để tránh fallback làm quá tải hệ thống.

### 15.3. Fallback không che nguyên nhân

Nên ghi nhận dependency chính bị lỗi, fallback nào được dùng và kết quả có bị suy giảm không. Nếu chỉ log thành công cuối cùng, vận hành có thể không nhận ra hệ thống đang chạy ở chế độ dự phòng lâu dài.

### 15.4. Circuit breaker cho service dependency

Với dịch vụ ngoài, circuit breaker có thể tạm ngừng request mới sau nhiều lỗi, sau đó thử lại một số request trong trạng thái half-open. Cơ chế này bảo vệ ứng dụng khỏi chờ lâu và tránh tạo retry storm.

## 16. Dependency failure và lỗi dây chuyền

Một phụ thuộc có thể là điểm chung của nhiều chức năng. Khi nó chậm hoặc ngừng hoạt động, các request chờ có thể giữ worker, connection và buffer, khiến các thành phần khác cũng cạn tài nguyên.

~~~text
Dependency chậm
      |
      v
Request chờ lâu
      |
      v
Worker / connection bị giữ
      |
      v
Queue tăng và tài nguyên cạn
      |
      v
Các request không liên quan cũng thất bại
~~~

### 16.1. Timeout

Mỗi lời gọi phụ thuộc cần timeout phù hợp và nên nằm trong deadline tổng của request. Timeout không tự dừng công việc ở phía server; cần cancellation hoặc operation tracking nếu hợp đồng hỗ trợ.

### 16.2. Bulkhead

Tách pool hoặc giới hạn concurrency theo dependency giúp lỗi của một dịch vụ không chiếm toàn bộ worker. Một dependency chậm chỉ ảnh hưởng phạm vi được cấp tài nguyên cho nó.

### 16.3. Circuit breaker

Circuit breaker ngăn request tiếp tục đi vào một dependency đang lỗi. Nó cần threshold, thời gian mở, probe và chính sách phục hồi có thể quan sát được.

### 16.4. Admission control

Khi không còn khả năng xử lý, từ chối sớm hoặc trả trạng thái bận có thể tốt hơn nhận thêm request rồi để chúng giữ tài nguyên vô hạn.

## 17. Version conflict và dependency resolution

Khi nhiều thành phần yêu cầu các phiên bản khác nhau của cùng một thư viện, hệ thống cần một chính sách resolution.

Ví dụ:

~~~text
Application A requires Library X >= 2 and < 4
Plugin B requires Library X >= 3 and < 5
Shared range: Library X >= 3 and < 4
~~~

Nếu không có khoảng phiên bản chung, cần chọn một trong các hướng:

- Nâng cấp hoặc thay thế một thành phần.
- Dùng phiên bản cô lập nếu nền tảng hỗ trợ.
- Chạy plugin trong tiến trình riêng.
- Thay giao diện tích hợp bằng giao thức ổn định.
- Từ chối tổ hợp không tương thích.

### 17.1. Không chỉ nhìn version string

Version string không bảo đảm ABI, hành vi hoặc giao thức tương thích. Cần kiểm tra capability và contract cần thiết.

### 17.2. Isolation

Một số hệ thống cho phép nhiều phiên bản thư viện cùng tồn tại trong các phạm vi nạp khác nhau hoặc trong các tiến trình riêng. Cách này tăng khả năng tương thích nhưng làm tăng bộ nhớ, độ phức tạp và yêu cầu quản lý giao tiếp.

### 17.3. Pinning và update

Pin phiên bản giúp triển khai tái lập nhưng có thể trì hoãn bản vá bảo mật. Cần có quy trình cập nhật, kiểm thử và thay đổi lock/manifest có kiểm soát.

## 18. Đóng gói và triển khai phụ thuộc

Phụ thuộc có thể được cung cấp cùng ứng dụng, cài ở cấp hệ thống, tải từ kho package, nạp từ thư mục plugin hoặc được cung cấp qua dịch vụ mạng.

### 18.1. Bundled dependency

Đóng gói cùng ứng dụng giúp kiểm soát phiên bản và giảm phụ thuộc vào cấu hình máy đích. Tuy nhiên, cần quản lý kích thước, giấy phép, bản vá và kiến trúc nền tảng.

### 18.2. System dependency

Dùng thư viện hệ thống có thể giảm kích thước gói và tận dụng bản vá của hệ điều hành. Nhưng môi trường triển khai phải bảo đảm phiên bản và ABI phù hợp.

### 18.3. External service dependency

Dịch vụ ngoài không được đóng gói cùng binary. Cần quản lý endpoint, credentials, DNS, TLS, timeout, retry và health state.

### 18.4. Manifest và lock information

Manifest mô tả phụ thuộc mong muốn và version range; lock information ghi lại tổ hợp đã được resolve cụ thể. Hai loại thông tin giúp tái lập môi trường và phát hiện thay đổi ngoài dự kiến.

### 18.5. Reproducible deployment

Để hai môi trường triển khai tương đương, cần kiểm soát phiên bản, nguồn tải, checksum/signature, cấu hình và capability của nền tảng. Chỉ ghi “dùng phiên bản mới nhất” thường không đủ để tái lập.

## 19. Bảo mật và chuỗi cung ứng phụ thuộc

Mỗi dependency mở rộng bề mặt mã và ranh giới tin cậy của chương trình.

Các rủi ro:

- Thành phần có lỗ hổng đã biết.
- Gói bị thay thế hoặc giả mạo.
- Dependency gián tiếp không được theo dõi.
- Plugin không tin cậy chạy trong cùng tiến trình.
- Tên module hoặc search path bị lợi dụng để nạp nhầm mã.
- Thành phần không còn được bảo trì.
- Giấy phép không phù hợp với cách phân phối.

### 19.1. Chỉ nạp từ nguồn tin cậy

Kiểm tra nguồn, checksum hoặc chữ ký của artifact. Tránh tìm kiếm module từ thư mục có thể bị người dùng hoặc tiến trình khác ghi tùy tiện nếu module có quyền chạy trong tiến trình chủ.

### 19.2. Least privilege

Nếu dependency có thể chạy trong tiến trình riêng, giới hạn quyền truy cập tài nguyên và giao tiếp qua interface hẹp. Nếu chạy cùng tiến trình, cần hiểu rằng nó thường có thể truy cập bộ nhớ và quyền của tiến trình chủ.

### 19.3. Theo dõi transitive dependency

Lỗ hổng có thể nằm sâu trong graph. Cần inventory hoặc Software Bill of Materials (SBOM) để biết thành phần và phiên bản thực sự được triển khai.

### 19.4. Cập nhật có kiểm soát

Cập nhật bảo mật cần được kiểm thử tương thích, triển khai theo đợt khi phù hợp và có phương án rollback. Trì hoãn vô thời hạn cũng tạo rủi ro.

## 20. Vòng đời của dependency

Phụ thuộc có vòng đời riêng, từ lúc phát hiện cho tới khi được giải phóng:

~~~text
DISCOVERED
    |
    v
VERIFIED
    |
    v
LOADED / CONNECTED
    |
    v
INITIALIZED
    |
    v
READY / IN_USE
    |
    v
STOPPING
    |
    v
RELEASED / UNLOADED
~~~

### 20.1. Phát hiện và xác minh

Runtime xác định dependency ở đâu, phiên bản nào, nguồn có tin cậy không và capability cần thiết có sẵn không.

### 20.2. Nạp và khởi tạo

Nạp mã hoặc kết nối dịch vụ là một bước; khởi tạo trạng thái là bước khác. Cả hai đều có thể thất bại và cần cleanup phần đã tạo.

### 20.3. Sử dụng

Trong lúc sử dụng, cần theo dõi health, giới hạn tài nguyên và trạng thái lỗi. Một dependency có thể chuyển từ READY sang DEGRADED hoặc UNAVAILABLE.

### 20.4. Dừng và giải phóng

Ngừng nhận request mới, chờ lời gọi đang hoạt động, flush hoặc đóng phiên nếu cần rồi giải phóng tài nguyên. Không unload module khi còn code hoặc callback của nó đang chạy.

### 20.5. Reference count và ownership

Nếu nhiều thành phần dùng chung dependency, cần biết ai giữ reference và khi nào có thể giải phóng. Reference count có thể giúp xác định thời điểm không còn consumer, nhưng vẫn cần xử lý chu trình tham chiếu và thao tác đồng thời.

## 21. Quan sát và chẩn đoán phụ thuộc

Để hiểu vì sao chức năng không hoạt động, cần quan sát từng dependency thay vì chỉ nhìn trạng thái tiến trình.

| Chỉ số/thông tin | Câu hỏi cần trả lời |
| --- | --- |
| **Dependency inventory** | Ứng dụng đang dùng những thành phần nào? |
| **Version/source** | Phiên bản và nguồn artifact là gì? |
| **Load/initialize result** | Nạp và khởi tạo có thành công không? |
| **Activation mode** | Dependency được dùng từ startup hay on-demand? |
| **Capability status** | Chức năng nào đang khả dụng hoặc bị tắt? |
| **Connection health** | Service dependency có kết nối và phản hồi được không? |
| **First-use latency** | Lần kích hoạt đầu tốn bao lâu? |
| **Call latency/error rate** | Lời gọi phụ thuộc chậm hoặc lỗi với tỷ lệ nào? |
| **Queue/pool usage** | Phụ thuộc có giữ worker hoặc connection quá lâu không? |
| **Fallback count** | Có bao nhiêu lần chuyển sang đường dự phòng? |
| **Circuit state** | Circuit breaker đang đóng, mở hay half-open? |
| **Resource ownership** | Có dependency hoặc handle nào chưa được giải phóng? |

### 21.1. Phân biệt missing, disabled và unhealthy

- **Missing:** không tìm thấy hoặc chưa được cài.
- **Disabled:** có mặt nhưng không được bật theo cấu hình/chính sách.
- **Incompatible:** hiện diện nhưng không đáp ứng version/API/ABI/capability.
- **Unhealthy:** đã hoạt động nhưng hiện không đáp ứng.
- **Not initialized:** chưa được kích hoạt hoặc chưa hoàn tất khởi tạo.

Các trạng thái này cần thông báo khác nhau vì hành động khắc phục cũng khác nhau.

### 21.2. Gắn correlation ID

Khi một request gọi nhiều dependency, gắn request ID/trace ID giúp xác định dependency nào tạo độ trễ hoặc lỗi. Không nên log credentials hoặc payload nhạy cảm.

### 21.3. Readiness theo capability

Một ứng dụng có thể vẫn live nhưng không sẵn sàng cho một số chức năng. Health endpoint nên phân biệt liveness tổng thể với readiness và trạng thái capability nếu kiến trúc yêu cầu.

## 22. Kiểm thử phụ thuộc

Kiểm thử không chỉ xác minh đường thành công mà cần kiểm tra những trường hợp dependency vắng mặt, sai phiên bản hoặc ngừng hoạt động.

### 22.1. Required dependency

- Không tìm thấy thư viện bắt buộc.
- Phiên bản không tương thích.
- Thiếu cấu hình hoặc quyền.
- Service không thể kết nối khi startup.
- Service mất sau khi ứng dụng đã sẵn sàng.

### 22.2. Optional dependency

- Không cài plugin tùy chọn.
- Tắt capability bằng cấu hình.
- Fallback hoạt động đúng.
- Giao diện/API công bố giới hạn.
- Lỗi của tính năng phụ không làm hỏng chức năng cốt lõi.

### 22.3. On-demand dependency

- Chưa nạp trước lần dùng đầu.
- Nạp thành công lần đầu và tái sử dụng về sau.
- Nhiều request cùng kích hoạt.
- Nạp hoặc khởi tạo thất bại giữa chừng.
- Hủy request khi đang khởi tạo.
- Shutdown khi module/service đang được sử dụng.

### 22.4. Version và supply chain

- Version thấp hơn hoặc cao hơn khoảng cho phép.
- ABI/API thiếu capability.
- Artifact checksum/signature không đúng.
- Dependency gián tiếp có phiên bản dễ bị tổn thương.
- Môi trường triển khai khác lock information.

### 22.5. Fault injection

Có thể chủ động làm service timeout, từ chối kết nối, trả dữ liệu sai hoặc làm bước load plugin thất bại. Sau đó kiểm tra ứng dụng giữ invariant, cleanup và phục hồi đúng phạm vi.

## 23. Ví dụ tổng hợp: ứng dụng xử lý tài liệu

Một ứng dụng quản lý tài liệu có thể có các chức năng đọc, tìm kiếm, xem trước và xuất PDF.

### 23.1. Bản đồ phụ thuộc

| Chức năng | Phụ thuộc | Phân loại |
| --- | --- | --- |
| Khởi động giao diện và đọc cấu hình | Runtime nền tảng, cấu hình cốt lõi | Required startup |
| Đọc tài liệu đã hỗ trợ | Bộ giải mã định dạng cơ bản | Required cho định dạng tương ứng |
| Tìm kiếm nội dung | Dịch vụ chỉ mục | Required cho tìm kiếm, có thể on-demand |
| Xem trước ảnh | Bộ xử lý ảnh | Optional nếu có thể hiển thị bản gốc |
| Xuất PDF | Thành phần tạo PDF | Required cho chức năng xuất, on-demand |
| Đồng bộ đám mây | Dịch vụ đồng bộ | Optional nếu chế độ offline được hỗ trợ |

### 23.2. Luồng kích hoạt

~~~text
Application startup
    |
    +--> Verify core runtime/configuration
    |
    +--> Initialize local document access
    |
    +--> Mark core application ready

User opens PDF export
    |
    +--> Discover PDF module
    +--> Verify version and signature
    +--> Load and initialize module
    +--> Export document
    +--> Release temporary resources
~~~

### 23.3. Nếu phụ thuộc xuất PDF không có

Ứng dụng vẫn có thể mở và đọc tài liệu. Khi người dùng chọn xuất PDF, ứng dụng báo tính năng không khả dụng và hướng dẫn cài thành phần phù hợp. Nó không được báo xuất thành công hoặc tạo một file rỗng giả.

### 23.4. Nếu module có nhưng không tương thích

Ứng dụng từ chối nạp module, ghi version/capability mismatch và giữ chức năng cốt lõi hoạt động. Không nên cố gọi API không tồn tại hoặc bỏ qua lỗi khởi tạo.

## 24. Ví dụ tổng hợp: dịch vụ có database và dịch vụ gợi ý

Một dịch vụ web cần database để đọc/ghi nghiệp vụ, còn dịch vụ gợi ý chỉ tăng chất lượng phản hồi.

### 24.1. Required và optional theo capability

- Database là required cho endpoint nghiệp vụ cần dữ liệu.
- Recommendation service là optional đối với phản hồi cốt lõi.
- Cả hai có thể được kết nối theo nhu cầu hoặc qua pool tạo sẵn tùy yêu cầu latency.

### 24.2. Startup

Startup kiểm tra cấu hình database, schema và khả năng kết nối cần thiết. Nếu database không đáp ứng, dịch vụ không đánh dấu ready cho endpoint nghiệp vụ. Dịch vụ gợi ý có thể chưa cần kết nối hoặc được đánh dấu degraded.

### 24.3. Request

~~~text
handleRequest(request):
    coreData = loadRequiredData(request)

    try:
        suggestions = loadOptionalSuggestions(request)
    catch optionalDependencyUnavailable:
        suggestions = unavailable

    return buildResponse(coreData, suggestions)
~~~

Mã giả này chỉ hợp lệ nếu gợi ý thực sự là tùy chọn và phản hồi có thể công bố việc không có gợi ý. Nếu request yêu cầu gợi ý như một điều kiện bắt buộc, lỗi cần được trả về thay vì âm thầm bỏ qua.

### 24.4. Khi database mất sau startup

Dịch vụ cần ngừng nhận hoặc từ chối request cần database, giữ trạng thái liveness nếu tiến trình còn hoạt động và báo readiness không đạt theo chính sách. Không được trả kết quả rỗng để che việc database không truy cập được.

## 25. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Dependency luôn là library.”**  
Dependency còn có thể là service, driver, thiết bị, cấu hình, dữ liệu hoặc capability của hệ điều hành.

**Nhầm lẫn 2 — “Required nghĩa là phải nạp ngay khi process khởi động.”**  
Một dependency có thể bắt buộc cho một capability nhưng chỉ được kích hoạt khi capability đó được gọi.

**Nhầm lẫn 3 — “Optional nghĩa là lỗi của nó có thể bỏ qua trong mọi trường hợp.”**  
Optional chỉ đúng trong phạm vi đã xác định. Khi tính năng phụ được yêu cầu như điều kiện bắt buộc, phải báo lỗi rõ.

**Nhầm lẫn 4 — “On-demand là một mức độ quan trọng.”**  
On-demand mô tả thời điểm nạp/khởi tạo; required/optional mô tả tính cần thiết.

**Nhầm lẫn 5 — “Chỉ cần kiểm tra file thư viện có tồn tại.”**  
Phải kiểm tra version, API/ABI, capability, kiến trúc và hành vi cần thiết.

**Nhầm lẫn 6 — “Dependency gián tiếp không cần quản lý.”**  
Transitive dependency có thể chứa lỗ hổng, xung đột hoặc tăng chi phí triển khai.

**Nhầm lẫn 7 — “Nạp thành công nghĩa là dùng được.”**  
Resolve interface và initialize vẫn có thể thất bại; capability thực tế cần được xác minh.

**Nhầm lẫn 8 — “Lazy loading luôn làm ứng dụng nhanh hơn.”**  
Nó giảm chi phí startup nhưng có thể tăng first-use latency và tạo race khi nhiều request cùng khởi tạo.

**Nhầm lẫn 9 — “Có thể unload module ngay khi không còn request mới.”**  
Callback, object, thread hoặc function pointer cũ có thể vẫn đang sử dụng module.

**Nhầm lẫn 10 — “Fallback luôn an toàn.”**  
Fallback có thể thay đổi dữ liệu, bảo mật hoặc ý nghĩa nghiệp vụ; cần giữ đúng contract.

**Nhầm lẫn 11 — “Phiên bản mới nhất luôn tương thích.”**  
Version mới có thể phá API/ABI hoặc đổi hành vi. Cần kiểm thử và kiểm tra capability.

**Nhầm lẫn 12 — “Tiến trình live nghĩa là mọi chức năng đều sẵn sàng.”**  
Một tiến trình có thể sống nhưng dependency hoặc capability cụ thể đang unavailable.

## 26. Tự kiểm tra kiến thức

### Tình huống A: plugin xuất PDF

Ứng dụng đọc tài liệu bình thường nhưng không cài plugin xuất PDF. Đây là lỗi startup hay lỗi capability?

**Gợi ý:** nếu xuất PDF là tính năng tùy chọn, ứng dụng cốt lõi vẫn có thể ready. Khi người dùng gọi xuất PDF, báo capability unavailable.

### Tình huống B: dependency bắt buộc theo nhu cầu

Một bộ giải mã chỉ được nạp khi mở định dạng hiếm, nhưng định dạng đó đã được sản phẩm cam kết hỗ trợ. Nó là required hay optional?

**Gợi ý:** required cho capability giải mã định dạng đó; on-demand về thời điểm nạp. Hai thuộc tính độc lập.

### Tình huống C: dependency có nhưng sai ABI

File thư viện hiện diện và version string đúng, nhưng giao diện nhị phân không tương thích. Có nên tiếp tục load?

**Gợi ý:** không. Presence/version không chứng minh ABI compatibility; từ chối sử dụng và báo mismatch.

### Tình huống D: hai request cùng khởi tạo

Hai request đồng thời kích hoạt một module chưa được nạp. Cần tránh điều gì?

**Gợi ý:** tránh nạp/initialize hai lần, duplicate resource hoặc race. Dùng trạng thái khởi tạo dùng chung và để các request chờ cùng kết quả.

### Tình huống E: optional recommendation service timeout

Phản hồi cốt lõi vẫn có thể được tạo mà không có gợi ý. Ứng dụng nên làm gì?

**Gợi ý:** dùng fallback đã định nghĩa, công bố gợi ý không khả dụng và ghi nhận dependency failure; không làm request cốt lõi thất bại nếu hợp đồng cho phép.

### Tình huống F: database mất

Tiến trình vẫn chạy nhưng database bắt buộc cho endpoint nghiệp vụ không truy cập được. Có nên trả danh sách rỗng?

**Gợi ý:** không. Báo dependency unavailable, điều chỉnh readiness/capability và không giả vờ truy vấn thành công.

### Tình huống G: unload plugin

Không còn request mới gọi plugin nhưng một callback của plugin vẫn đang chạy. Có thể unload ngay không?

**Gợi ý:** không. Chờ lời gọi đang hoạt động kết thúc và giải phóng object/callback trước khi unload.

### Tình huống H: dependency gián tiếp có lỗ hổng

Ứng dụng không gọi trực tiếp thư viện C nhưng thư viện A mà ứng dụng dùng lại phụ thuộc C. Có cần theo dõi C không?

**Gợi ý:** có. Transitive dependency nằm trong graph triển khai và có thể ảnh hưởng bảo mật, tương thích và kích thước.

## 27. Ghi nhớ cốt lõi

**Required, optional và on-demand mô tả những khía cạnh khác nhau của phụ thuộc.** Required/optional nói về mức độ cần thiết của một capability; on-demand nói về thời điểm nạp, khởi tạo hoặc kết nối.

- Dependency rộng hơn library: có thể là service, driver, thiết bị, cấu hình, dữ liệu hoặc capability của hệ điều hành.
- Required cần được kiểm tra ở đúng phạm vi: startup, feature hoặc request.
- Optional cần fallback có điều kiện và công bố rõ chức năng bị suy giảm.
- On-demand giảm chi phí startup nhưng có thể tăng first-use latency và phát sinh race khi khởi tạo đồng thời.
- Dependency graph gồm direct và transitive dependency; cần kiểm soát chu trình, version conflict và thứ tự khởi tạo.
- Presence không đồng nghĩa compatibility; cần kiểm tra API, ABI, behavior, platform và capability.
- Dynamic loading/plugin cần xác minh nguồn, giao diện, quyền và vòng đời unload.
- Fallback, timeout, circuit breaker và bulkhead giúp cô lập lỗi dependency mà không che nguyên nhân.
- Manifest, lock information, checksum, signature và inventory giúp triển khai tái lập và quản lý supply chain.
- Shutdown phải dừng consumer trước provider và chỉ giải phóng dependency khi không còn thao tác sử dụng.

Quản lý phụ thuộc tốt giúp chương trình khởi động đúng điều kiện, chỉ kích hoạt thành phần khi cần và phản ứng có kiểm soát khi một capability không sẵn sàng. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
