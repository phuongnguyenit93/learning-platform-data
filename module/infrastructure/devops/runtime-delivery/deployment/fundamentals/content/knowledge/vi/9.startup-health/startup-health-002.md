# Các giai đoạn khởi động, nạp cấu hình và kết nối phụ thuộc

Một tiến trình có thể đã được tạo và đang chạy nhưng ứng dụng vẫn chưa sẵn sàng phục vụ người dùng. Ứng dụng có thể còn đang đọc cấu hình, lấy thông tin xác thực, khởi tạo bộ nhớ đệm, phân giải DNS hoặc kết nối đến database và message broker. Nếu hệ thống điều phối gửi lưu lượng quá sớm, request có thể thất bại dù container hoặc máy chủ được báo là đang hoạt động.

**Startup lifecycle** là chuỗi bước từ lúc runtime khởi chạy tiến trình đến khi ứng dụng hoàn tất khởi tạo và đủ điều kiện làm việc. Hiểu rõ các giai đoạn này giúp nhóm triển khai xác định ứng dụng đang chờ điều gì, phân biệt lỗi khởi động với lỗi khi vận hành và thiết kế điều kiện readiness phù hợp. Với DEVOPS_DEPLOYMENT_FUNDAMENTALS, đây là phần nối giữa việc đưa artifact vào môi trường đích và việc cho phép phiên bản mới nhận lưu lượng.

## 1. Tiến trình chạy chưa có nghĩa ứng dụng đã sẵn sàng

Khi nền tảng khởi động một container hoặc service, runtime thường có thể xác nhận tiến trình đã được tạo. Nhưng điều đó chỉ cho biết lệnh khởi chạy đã bắt đầu hoặc process còn tồn tại. Ứng dụng vẫn có thể chưa:

- Nạp và xác thực cấu hình cho đúng môi trường.
- Lấy được secrets hoặc danh tính workload cần thiết.
- Mở socket và bắt đầu lắng nghe trên cổng dự kiến.
- Kết nối đến database, cache, queue hoặc dịch vụ bên ngoài.
- Tạo connection pool, tải dữ liệu tham chiếu hoặc khởi tạo thành phần nội bộ.
- Hoàn tất kiểm tra điều kiện để xử lý request nghiệp vụ.

Vì vậy, cần phân biệt ba khái niệm:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Process started | Tiến trình đã được tạo và chưa kết thúc | Runtime báo container đang chạy |
| Application initialized | Các bước khởi tạo bắt buộc đã hoàn tất | Cấu hình hợp lệ, listener đã mở, database chính truy cập được |
| Ready to serve | Ứng dụng có thể nhận loại lưu lượng đã cam kết | Readiness check thành công và endpoint được đưa vào bộ cân bằng tải |

Một số ứng dụng có thể khởi động ở chế độ suy giảm và vẫn phục vụ chức năng cốt lõi khi một phụ thuộc tùy chọn chưa sẵn sàng. Khi đó, trạng thái ready cần được định nghĩa theo khả năng phục vụ thực tế và policy của dịch vụ, không chỉ dựa vào việc mọi phụ thuộc đều kết nối thành công.

## 2. Các giai đoạn phổ biến của startup lifecycle

Trình tự chính xác tùy ngôn ngữ, framework và nền tảng, nhưng một ứng dụng dịch vụ thường trải qua các giai đoạn sau:

```mermaid
flowchart TD
    A[Runtime starts process] --> B[Bootstrap runtime]
    B --> C[Load and validate configuration]
    C --> D[Resolve workload identity and secrets]
    D --> E[Initialize local components]
    E --> F[Resolve network endpoints]
    F --> G[Connect required dependencies]
    G --> H[Open listener and complete initialization]
    H --> I[Readiness succeeds]
    I --> J[Receive traffic]
```

Các bước có thể diễn ra song song nếu không có phụ thuộc thứ tự. Ví dụ, ứng dụng có thể khởi tạo cache cục bộ trong khi chờ DNS hoặc tải chứng thư. Tuy nhiên, chỉ đánh dấu ready khi tất cả điều kiện bắt buộc đã đạt.

### Bootstrap runtime

Runtime nạp thư viện, tạo cấu trúc nội bộ, khởi tạo framework và đọc các tham số khởi chạy cơ bản. Lỗi ở giai đoạn này thường liên quan đến binary không tương thích, thư viện thiếu, quyền file, sai entrypoint hoặc tham số dòng lệnh không hợp lệ.

Bootstrap nên thực hiện những công việc cần thiết để ứng dụng có thể tiếp tục khởi tạo. Tác vụ nặng hoặc có thể chạy sau khi phục vụ request không nên mặc định chặn toàn bộ startup.

### Nạp và xác thực cấu hình

Ứng dụng đọc cấu hình từ environment variables, file, config service hoặc tham số runtime. Cần xác định thứ tự ưu tiên khi nhiều nguồn cùng cung cấp một key, kiểu dữ liệu, giá trị mặc định và miền giá trị hợp lệ.

Nên xác thực cấu hình sớm. Nếu thiếu một key bắt buộc hoặc giá trị không hợp lệ, ứng dụng cần báo lỗi rõ ràng và dừng khởi động thay vì chạy với giá trị ngầm định nguy hiểm. Ví dụ, thiếu địa chỉ database chính không nên bị thay bằng một endpoint mặc định có thể trỏ nhầm môi trường.

### Xác định danh tính và lấy secrets

Ứng dụng cần danh tính workload để truy cập secret manager, database, queue hoặc dịch vụ khác. Nền tảng có thể cấp token ngắn hạn, certificate hoặc identity document. Ứng dụng dùng danh tính đó để lấy secrets đúng scope.

Giai đoạn này cần xử lý trường hợp credential hết hạn, quyền bị thu hồi, secret chưa được tạo hoặc secret manager tạm thời không truy cập được. Không ghi giá trị bí mật vào log. Thông báo lỗi nên nêu tên tham chiếu hoặc loại secret gặp vấn đề, không in nội dung của nó.

### Khởi tạo thành phần nội bộ

Ứng dụng có thể tạo thread pool, connection pool, cache cục bộ, bộ lập lịch, serializer, client SDK hoặc cấu trúc dữ liệu cần thiết. Những thành phần này cần có giới hạn tài nguyên rõ ràng để startup không chiếm quá nhiều CPU, bộ nhớ hoặc file descriptor.

Nếu có tác vụ nạp dữ liệu tham chiếu lớn, cần quyết định liệu dữ liệu đó có thật sự bắt buộc trước khi nhận request hay có thể tải nền sau khi ứng dụng đã sẵn sàng một phần. Quyết định này ảnh hưởng đến thời gian khởi động và cách xử lý request khi cache chưa đầy đủ.

### Phân giải endpoint và thiết lập kết nối

Ứng dụng phân giải DNS, thiết lập route, mở kết nối TCP/TLS và xác thực với các dịch vụ phụ thuộc. Một kết nối thành công ở tầng TCP chưa bảo đảm ứng dụng có quyền thực hiện truy vấn hoặc API phía bên kia đang đáp ứng đúng hợp đồng.

Với database, quá trình có thể bao gồm xác minh chứng thư, xác thực, kiểm tra quyền, tạo connection pool và thực hiện một truy vấn nhẹ. Với message broker, ứng dụng có thể cần xác minh quyền publish/consume và đăng ký subscription. Các phép kiểm tra nên giới hạn thời gian và tránh tạo tác dụng phụ.

### Hoàn tất khởi tạo và công bố readiness

Khi các điều kiện bắt buộc đã đạt, ứng dụng có thể mở listener, đăng ký endpoint hoặc báo cho nền tảng biết nó sẵn sàng. Nếu listener mở trước khi các phụ thuộc chính được xác thực, cần bảo đảm readiness vẫn thất bại cho đến khi ứng dụng thực sự xử lý được request.

Readiness thành công là tín hiệu cho phép hệ thống định tuyến lưu lượng. Nó không phải cam kết rằng ứng dụng sẽ không bao giờ lỗi; các kiểm tra sức khỏe trong quá trình vận hành vẫn cần tiếp tục theo dõi.

## 3. Nạp cấu hình theo môi trường một cách có kiểm soát

Cùng một artifact có thể được triển khai ở development, staging và production. Vì vậy, cấu hình cần được cung cấp theo môi trường mà không phải build lại ứng dụng.

Một quy trình nạp cấu hình đáng tin cậy nên:

- Xác định nguồn cấu hình và thứ tự ưu tiên rõ ràng.
- Kiểm tra key bắt buộc, kiểu dữ liệu, định dạng, giới hạn và quan hệ giữa các giá trị.
- Phân biệt cấu hình thông thường với secrets và tham chiếu secrets qua secret manager.
- Xác nhận cấu hình trỏ đến đúng endpoint và đúng môi trường.
- Ghi nhận revision hoặc version của cấu hình đã nạp để phục vụ truy vết.
- Không đưa giá trị nhạy cảm vào log, exception message hoặc diagnostic endpoint.

Ví dụ, `DB_HOST` có thể được lấy từ config của môi trường, trong khi `DB_PASSWORD` được truy xuất bằng workload identity. Cả hai phải thuộc cùng một môi trường. Việc kết hợp hostname production với credential staging có thể khiến startup thất bại hoặc tạo ra hành vi khó dự đoán.

Nếu ứng dụng hỗ trợ reload cấu hình, cần xác định key nào có thể reload an toàn và key nào yêu cầu restart. Thay đổi một connection pool hoặc certificate có thể cần tái tạo kết nối; reload một phần mà không đồng bộ trạng thái có thể khiến một số request dùng cấu hình cũ, số khác dùng cấu hình mới. Với cấu hình không thể reload, quy trình triển khai nên thay instance theo rollout thay vì sửa trực tiếp trong tiến trình.

## 4. Kết nối phụ thuộc theo mức độ thiết yếu

Không phải mọi dịch vụ mà ứng dụng sử dụng đều có cùng vai trò đối với startup. Cần phân loại phụ thuộc để tránh chờ không cần thiết hoặc đánh dấu ready khi chức năng chính chưa hoạt động.

**Phụ thuộc bắt buộc:** thiếu kết nối thì ứng dụng không thể thực hiện chức năng cốt lõi. Ví dụ, API quản lý đơn hàng cần database chính để đọc và ghi trạng thái đơn.

**Phụ thuộc tùy chọn:** có thể tạm ngừng mà ứng dụng vẫn phục vụ một phần chức năng. Ví dụ, dịch vụ gợi ý sản phẩm không sẵn sàng nhưng khách hàng vẫn có thể xem và đặt hàng.

**Phụ thuộc theo yêu cầu:** chỉ cần khi một loại request hoặc job cụ thể xuất hiện. Ví dụ, worker xử lý ảnh chỉ cần object storage khi nhận một job có tệp đính kèm.

Với mỗi phụ thuộc, cần xác định endpoint, identity, quyền, TLS, timeout, giới hạn kết nối và tiêu chí readiness. Không nên để một dịch vụ tùy chọn làm startup chờ vô thời hạn. Ngược lại, không được bỏ qua lỗi của database chính chỉ để tiến trình có thể báo ready.

### Thứ tự kết nối và phụ thuộc vòng

Nếu service A cần service B để khởi động, còn B lại cần A, hai service có thể rơi vào trạng thái chờ lẫn nhau. Cần loại bỏ phụ thuộc vòng bằng cách chuyển công việc sang giai đoạn xử lý request, dùng một thành phần bootstrap độc lập hoặc thiết kế trạng thái khởi tạo không yêu cầu hai bên cùng sẵn sàng tuyệt đối.

Trong môi trường phân tán, không nên giả định thứ tự khởi động của các service luôn cố định. Một dependency có thể khởi động chậm, restart hoặc tạm thời mất kết nối bất cứ lúc nào. Client cần có retry và timeout phù hợp; ứng dụng cần tiếp tục quan sát trạng thái phụ thuộc sau khi startup hoàn tất.

## 5. Retry, backoff và giới hạn thời gian khởi động

Một dependency có thể tạm thời chưa sẵn sàng trong lúc nền tảng đang khởi động nhiều instance. Nếu mọi instance retry liên tục với cùng chu kỳ, chúng có thể tạo ra một đợt tải đồng loạt lên dịch vụ đang phục hồi.

Một chính sách retry tốt cần:

- Dùng timeout cho từng lần kết nối và tổng thời gian chờ.
- Tăng khoảng chờ theo exponential backoff thay vì retry liên tục.
- Thêm jitter để phân tán thời điểm retry giữa các instance.
- Giới hạn số lần thử hoặc deadline tổng thể.
- Phân biệt lỗi tạm thời với lỗi cấu hình hoặc quyền không thể tự khắc phục.
- Ghi log có cấu trúc và metric về số lần retry, thời gian chờ và nguyên nhân thất bại.

Ví dụ, lỗi DNS tạm thời hoặc database đang khởi động có thể được retry trong giới hạn. Nhưng lỗi xác thực do sai credential thường cần báo lỗi sớm và dừng; retry liên tục không làm thông tin xác thực trở nên hợp lệ.

Startup deadline cần phù hợp với thời gian khởi động bình thường, kích thước workload và tốc độ scale. Deadline quá ngắn khiến ứng dụng bị restart trước khi có cơ hội hoàn tất; deadline quá dài làm rollout treo lâu và trì hoãn phát hiện lỗi thật. Nên đo thời gian startup ở môi trường gần production, bao gồm khi cache lạnh hoặc nhiều instance cùng khởi động.

## 6. Fail fast hay chạy ở chế độ suy giảm?

Khi một bước startup thất bại, ứng dụng cần quyết định dừng hay tiếp tục trong trạng thái giới hạn.

**Fail fast** phù hợp khi thiếu điều kiện bắt buộc hoặc cấu hình sai khiến ứng dụng không thể hoạt động an toàn. Ví dụ, không có khóa ký token, không kết nối được database chính hoặc không xác minh được cấu hình môi trường. Dừng sớm giúp tránh nhận request rồi trả lỗi khó hiểu hoặc ghi dữ liệu không nhất quán.

**Degraded mode** phù hợp khi phụ thuộc tùy chọn không sẵn sàng và ứng dụng đã có hành vi dự phòng được thiết kế. Ví dụ, API vẫn có thể hiển thị danh sách sản phẩm nhưng tạm ẩn gợi ý cá nhân hóa. Ứng dụng cần công bố trạng thái suy giảm, giới hạn chức năng bị ảnh hưởng và tiếp tục thử kết nối lại theo chính sách.

Không nên tự động chuyển mọi lỗi sang degraded mode. Nếu ứng dụng bỏ qua lỗi database hoặc quyền truy cập dữ liệu mà vẫn nhận request ghi, có thể tạo ra mất dữ liệu hoặc trạng thái không nhất quán. Mỗi chế độ suy giảm cần có phạm vi, hành vi, metric và điều kiện phục hồi rõ ràng.

## 7. Idempotence trong quá trình khởi tạo

Startup có thể chạy lại nhiều lần vì container bị restart, node thay thế hoặc rollout được thử lại. Vì vậy, các bước khởi tạo cần an toàn khi thực hiện lặp.

Ví dụ, tạo bảng hoặc cấu trúc cần thiết nên được quản lý bằng migration có version và cơ chế khóa phù hợp, không phải mỗi instance đều tự ý chạy một chuỗi thay đổi schema không kiểm soát. Đăng ký consumer, tạo tài nguyên bên ngoài hoặc ghi dữ liệu bootstrap cũng cần có định danh và cách xử lý khi thao tác trước đó đã hoàn thành nhưng phản hồi bị mất.

Những nguyên tắc hữu ích:

- Tách migration có điều phối khỏi startup của từng instance khi thao tác có thể ảnh hưởng toàn hệ thống.
- Dùng thao tác upsert hoặc cơ chế kiểm tra trạng thái trước khi tạo tài nguyên.
- Ghi nhận tiến độ của tác vụ khởi tạo dài và có thể tiếp tục an toàn.
- Đặt timeout và giới hạn tài nguyên cho mỗi bước.
- Không dùng startup hook để chạy tác vụ không giới hạn hoặc công việc chỉ cần thực hiện một lần nhưng không có cơ chế bầu chọn/điều phối.

Khởi tạo lặp an toàn giúp nền tảng có thể thay thế instance lỗi mà không tạo ra tác dụng phụ ngày càng lớn.

## 8. Ví dụ: khởi động Orders API

Giả sử `orders-api` cần cấu hình production, secret truy cập database, database chính và message broker. Khi container được tạo, runtime khởi chạy process. Ứng dụng đọc cấu hình và kiểm tra các trường `DB_HOST`, `BROKER_ENDPOINT` cùng `HTTP_PORT`. Sau đó workload identity lấy secret database từ secret manager.

Ứng dụng phân giải DNS, thiết lập TLS và tạo connection pool tới database. Một truy vấn chỉ đọc xác nhận schema và quyền cần thiết; ứng dụng đồng thời xác minh có thể kết nối message broker và đăng ký consumer theo cơ chế idempotent. Dịch vụ gợi ý sản phẩm là tùy chọn nên nếu chưa sẵn sàng, API vẫn có thể khởi động với tính năng gợi ý bị tắt theo policy.

Sau khi database và broker bắt buộc đã sẵn sàng, ứng dụng mở listener và readiness endpoint trả về thành công. Nền tảng bắt đầu đưa request vào instance. Nếu database không kết nối được trong startup deadline, ứng dụng báo lỗi rõ ràng và không nhận traffic. Nếu broker tùy chọn của một chức năng phụ gặp lỗi, ứng dụng có thể báo degraded state và tiếp tục phục vụ các chức năng không phụ thuộc vào nó.

Ví dụ này cho thấy readiness phải phản ánh khả năng phục vụ của ứng dụng. Process còn sống không đủ; listener mở cũng chưa đủ nếu request chính vẫn thất bại do phụ thuộc bắt buộc chưa sẵn sàng.

## 9. Quan sát và chẩn đoán startup

Startup thường chỉ kéo dài vài giây hoặc vài phút, nên log và metric cần đủ chi tiết để tìm ra bước bị chậm hoặc thất bại. Có thể ghi nhận:

- Thời điểm bắt đầu process và thời gian của từng giai đoạn bootstrap.
- Revision cấu hình đã nạp và kết quả validation, không ghi giá trị secret.
- Danh tính workload được sử dụng và kết quả truy cập secret manager ở dạng an toàn.
- Thời gian DNS, TLS handshake, xác thực và thiết lập connection pool.
- Trạng thái từng dependency, số lần retry và nguyên nhân thất bại.
- Thời điểm listener mở, thời điểm readiness thành công và thời gian từ process start đến ready.
- Số lần restart, startup timeout và số instance chưa sẵn sàng trong rollout.

Nên dùng một correlation ID hoặc deployment/release ID để liên kết log startup với lần triển khai. Thông tin này giúp so sánh phiên bản mới với phiên bản trước, xác định một dependency chậm bất thường hay một cấu hình mới làm tăng thời gian khởi động.

Tránh ghi toàn bộ environment variables hoặc nội dung cấu hình vào log để chẩn đoán. Hãy ghi tên key, trạng thái validation và nguồn/revision của cấu hình; với secrets, chỉ ghi định danh tham chiếu không nhạy cảm nếu policy cho phép.

## 10. Checklist trước khi đưa instance vào nhận traffic

Trước khi readiness được công bố, nhóm vận hành nên xác nhận:

- Process khởi chạy đúng entrypoint và runtime tương thích với artifact.
- Cấu hình bắt buộc được nạp, validate và thuộc đúng môi trường.
- Workload identity có quyền cần thiết; secrets và chứng thư được lấy an toàn.
- Listener mở đúng địa chỉ và port dự kiến.
- DNS, route, TLS và các kết nối mạng bắt buộc hoạt động.
- Database, broker và các hard dependency đáp ứng tiêu chí sẵn sàng.
- Phụ thuộc tùy chọn có degraded mode đã được xác định và quan sát được.
- Retry, backoff, timeout và startup deadline có giới hạn phù hợp.
- Các bước bootstrap có thể chạy lại an toàn và không tạo tác dụng phụ trùng lặp.
- Readiness chỉ thành công khi ứng dụng có thể phục vụ loại traffic đã cam kết.
- Log và metric đủ để xác định giai đoạn khởi động chậm hoặc thất bại.

Startup lifecycle rõ ràng giúp nhóm phân biệt tiến trình đã chạy với ứng dụng đã sẵn sàng. Khi cấu hình được xác thực sớm, danh tính và secrets được cấp đúng, phụ thuộc được kết nối theo mức độ thiết yếu và mọi bước có timeout cùng khả năng quan sát, rollout sẽ ít gặp lỗi khởi động khó chẩn đoán và chỉ chuyển lưu lượng khi instance thực sự có thể phục vụ.
