Trong một ứng dụng cần nhiều kết nối đồng thời, mô hình xử lý I/O của Node.js hoạt động như thế nào?
Bạn phân biệt tác vụ chạy trên luồng JavaScript chính với tác vụ được libuv xử lý ở đâu như thế nào?
Event loop của Node.js trải qua những giai đoạn nào và điều đó ảnh hưởng ra sao đến lịch chạy callback?
Khi phối hợp Promise, process.nextTick(), setTimeout() và setImmediate(), bạn xác định thứ tự thực thi bằng cách nào?
Vì sao một đoạn tính toán CPU dài có thể làm chậm các yêu cầu HTTP khác dù các thao tác I/O là bất đồng bộ?
Bạn sẽ nhận biết và giảm tình trạng event loop bị chặn trong một dịch vụ đang chạy như thế nào?
Khi nào nên chuyển tác vụ sang worker_threads thay vì giữ trên luồng chính?
Bạn chọn child_process, worker_threads hay cluster cho các kiểu công việc nào, và vì sao?
Libuv thread pool có vai trò gì đối với các tác vụ như filesystem, DNS hoặc mã hóa?
Điều gì xảy ra khi số tác vụ dùng thread pool tăng quá cao, và bạn sẽ đánh giá tình trạng này ra sao?
Bạn quản lý lỗi từ callback, Promise và async/await nhất quán bằng cách nào?
Khi một Promise bị từ chối mà không được xử lý, bạn sẽ thiết kế hành vi ứng dụng như thế nào?
Bạn sẽ hủy một thao tác bất đồng bộ kéo dài bằng AbortController trong những tình huống nào?
Làm thế nào để tránh race condition khi nhiều lời gọi bất đồng bộ cùng cập nhật trạng thái chung?
Bạn sẽ thực hiện timeout, retry và backoff ra sao để tránh gây tải thêm khi dịch vụ phụ thuộc chậm?
Bạn lựa chọn xử lý tuần tự, Promise.all() hay giới hạn đồng thời cho một nhóm tác vụ I/O dựa trên tiêu chí nào?
Các dạng Readable, Writable, Duplex và Transform stream khác nhau như thế nào trong một pipeline dữ liệu?
Cơ chế backpressure trong stream hoạt động thế nào và dấu hiệu nào cho thấy nó chưa được xử lý đúng?
Bạn xác định highWaterMark phù hợp cho stream như thế nào khi bộ nhớ có giới hạn?
Khi đọc một tệp lớn, bạn sẽ chọn đọc toàn bộ hay dùng stream dựa trên những ràng buộc nào?
pipeline() giúp quản lý lỗi và giải phóng tài nguyên qua nhiều stream như thế nào?
Bạn xử lý lỗi hoặc đóng kết nối giữa chừng trong quá trình truyền dữ liệu bằng stream ra sao?
Buffer, chuỗi Unicode và mã hóa UTF-8 ảnh hưởng như thế nào đến xử lý dữ liệu nhị phân?
Bạn sẽ xây dựng một CLI Node.js nhận cờ, đối số vị trí và thông báo trợ giúp theo nguyên tắc nào?
Bạn thiết kế đầu vào stdin, đầu ra stdout và thông báo lỗi stderr cho công cụ dòng lệnh như thế nào?
Bạn quyết định mã thoát (exit code) của CLI trong các kịch bản thành công, nhập sai và lỗi hệ thống ra sao?
Khi người dùng nhấn Ctrl+C trong CLI đang xử lý tệp, bạn sẽ dừng an toàn và dọn dẹp tài nguyên như thế nào?
Bạn tổ chức cấu hình qua tham số dòng lệnh, biến môi trường và tệp cấu hình với thứ tự ưu tiên ra sao?
Những trường nào trong package.json quyết định cách chạy ứng dụng, phân phối CLI và công khai API thư viện?
CommonJS và ECMAScript Modules khác nhau ra sao về nạp module, đường dẫn và khả năng tương thích?
Khi xây dựng thư viện phục vụ cả ESM và CommonJS, bạn sẽ thiết kế exports và kiểm thử ra sao?
Bạn phân loại dependencies, devDependencies và peerDependencies dựa trên tình huống sử dụng thực tế nào?
Bạn giải thích tác động của quy tắc semantic versioning đối với cập nhật thư viện như thế nào?
Sự khác nhau giữa npm install và npm ci có ý nghĩa gì với build lặp lại trong CI?
Bạn sử dụng lockfile và kiểm soát phiên bản Node.js thế nào để giảm khác biệt giữa môi trường phát triển và triển khai?
Nếu dependency có lỗ hổng, bạn sẽ đánh giá và xử lý nâng cấp như thế nào để hạn chế ảnh hưởng tương thích?
Bạn sẽ xuất bản và duy trì một gói npm dùng lại được theo các bước và tiêu chí chất lượng nào?
Bạn tổ chức API bất đồng bộ của thư viện Node.js như thế nào để người dùng xử lý lỗi và hủy tác vụ dễ dàng?
Khi phải thay đổi API thư viện đã được sử dụng rộng rãi, bạn quản lý deprecation và tính tương thích như thế nào?
Bạn sẽ xây dựng HTTP server tối thiểu bằng module http của Node.js như thế nào và cân nhắc giới hạn gì?
Một HTTP request đi qua những bước nào từ khi kết nối được mở đến khi server gửi xong response?
Bạn phân tích method, URL, headers và body của request ra sao mà vẫn giới hạn lượng dữ liệu nhận vào?
Bạn sẽ tổ chức route, kiểm tra dữ liệu đầu vào và ánh xạ lỗi thành HTTP status code như thế nào?
Khi tải lên tệp lớn qua HTTP, bạn sẽ xử lý stream, giới hạn kích thước và kết nối bị ngắt ra sao?
Bạn lựa chọn nội dung và thời điểm gửi response headers như thế nào khi cần trả dữ liệu theo luồng?
Bạn đặt timeout cho HTTP server và các lời gọi ra ngoài như thế nào để tránh request treo?
Bạn xác định cần dùng keep-alive, connection pooling hoặc giới hạn kết nối trong trường hợp nào?
Những biện pháp nào giúp giảm rủi ro khi HTTP server nhận dữ liệu không đáng tin cậy từ Internet?
Bạn sẽ bảo vệ bí mật cấu hình và tránh rò rỉ dữ liệu nhạy cảm trong log HTTP như thế nào?
Bạn thiết kế bộ kiểm thử unit cho hàm xử lý bất đồng bộ như thế nào để bao phủ cả nhánh lỗi?
Khi kiểm thử CLI, bạn sẽ xác minh arguments, stdout, stderr và exit code như thế nào?
Một bài kiểm thử tích hợp HTTP server cần kiểm tra những hành vi nào khác với unit test?
Bạn sẽ mô phỏng clock, I/O và dịch vụ ngoài trong test khi nào, và khi nào cần dùng tài nguyên thật?
Khi kiểm thử stream, bạn sẽ tạo tình huống backpressure, lỗi giữa chừng hoặc hủy tác vụ như thế nào?
Bạn xử lý test không ổn định do race condition, timer hoặc tài nguyên chưa đóng bằng cách nào?
Bạn dùng công cụ nào của Node.js để đo thời gian, bộ nhớ và mức sử dụng CPU tại những đoạn mã quan trọng?
Nếu latency tăng nhưng CPU thấp, bạn sẽ lần lượt kiểm tra những giả thuyết nào?
Nếu CPU tăng vọt khi tải cao, bạn sẽ lấy và diễn giải CPU profile thế nào để tìm điểm nghẽn?
Nếu bộ nhớ của tiến trình tăng dần qua nhiều giờ, bạn sẽ điều tra heap và nguồn rò rỉ như thế nào?
Bạn theo dõi event loop delay, throughput và percentile latency để đánh giá hiệu năng ra sao?
Bạn thiết kế kịch bản load test cho HTTP service như thế nào để kết quả phản ánh tải thực tế?
Khi kết quả benchmark không ổn định, bạn phân biệt ảnh hưởng của warm-up, GC và môi trường đo như thế nào?
Bạn sẽ tích hợp log có cấu trúc, metrics và distributed tracing để chẩn đoán một request lỗi như thế nào?
Khi nhận SIGTERM trong lúc triển khai, bạn sẽ ngừng nhận kết nối mới và hoàn tất request đang xử lý như thế nào?
Bạn kiểm soát thời gian khởi động, health check và readiness của dịch vụ Node.js trong môi trường triển khai ra sao?
Bạn sẽ giới hạn tài nguyên và khôi phục dịch vụ như thế nào khi một tiến trình Node.js gặp lỗi nghiêm trọng?
Để bảo đảm tương thích, bạn sẽ chọn ma trận phiên bản Node.js và hệ điều hành cho CI như thế nào?
Khi CLI hoặc server gặp sự cố chỉ ở môi trường sản xuất, bạn thu thập bằng chứng gì trước khi sửa lỗi?
