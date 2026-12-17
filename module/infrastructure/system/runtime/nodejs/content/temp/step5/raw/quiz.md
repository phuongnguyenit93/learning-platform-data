Câu 1: Trong Node.js, callback của setTimeout() thường được thực thi ở pha nào khi timer đã tới hạn?
A. Pha check, nơi setImmediate() được gọi.
B. Pha timers, nơi timer tới hạn được gọi.
C. Pha poll, nơi I/O sẵn sàng được xử lý.
D. Pha close, nơi kết nối đóng được xử lý.
Đáp án đúng: B

Câu 2: Ở mã CommonJS, sau khi chạy hết phần đồng bộ, thứ tự ưu tiên giữa process.nextTick() và Promise.then() là gì?
A. Hai callback xen kẽ theo thứ tự đăng ký.
B. Promise.then() luôn chạy trước nextTick().
C. Cả hai đợi đến pha timers mới được chạy.
D. process.nextTick() chạy trước Promise.then().
Đáp án đúng: D

Câu 3: Khi gọi fs.readFileSync() với tệp lớn trong handler HTTP, điều gì xảy ra?
A. Chặn luồng JavaScript cho tới khi đọc xong.
B. Chỉ chặn một tác vụ trong thread pool I/O.
C. Tự chuyển việc đọc sang worker thread riêng.
D. Đưa thao tác đọc vào hàng đợi microtask.
Đáp án đúng: A

Câu 4: Callback đăng ký qua setImmediate() được đưa vào pha nào của event loop?
A. Pha timers, xử lý callback từ bộ hẹn giờ.
B. Pha poll, xử lý callback từ hoạt động I/O.
C. Pha check, xử lý callback được đặt lịch.
D. Pha close, xử lý callback khi đóng kết nối.
Đáp án đúng: C

Câu 5: Cách nào nối Readable với Writable và quản lý cả backpressure lẫn lỗi?
A. Tự gọi writable.write(chunk) trong sự kiện data.
B. Dùng pipeline(readable, writable, callback).
C. Tự gọi readable.read() trong vòng lặp đồng bộ.
D. Dùng readable.pipe(writable) và bỏ qua sự kiện lỗi.
Đáp án đúng: B

Câu 6: Khi writable.write(chunk) trả về false, nguồn cấp dữ liệu nên làm gì?
A. Tạm ngừng ghi và tiếp tục khi có sự kiện drain.
B. Gọi end() ngay để giải phóng toàn bộ bộ đệm.
C. Ghi tiếp mọi chunk và bỏ qua giá trị trả về.
D. Gọi flush() để đẩy hết các chunk chưa xử lý.
Đáp án đúng: A

Câu 7: Với Readable ở chế độ paused, cặp thao tác nào giúp lấy chunk khi dữ liệu sẵn sàng?
A. Nghe sự kiện data rồi gọi read() thủ công.
B. Nghe sự kiện drain rồi gọi read() thủ công.
C. Nghe sự kiện readable rồi gọi read() thủ công.
D. Nghe sự kiện finish rồi gọi read() thủ công.
Đáp án đúng: C

Câu 8: Loại stream nào có thể nhận chunk đầu vào và phát chunk đầu ra đã biến đổi?
A. Readable, thông qua hàm triển khai _read().
B. Writable, thông qua hàm triển khai _write().
C. Transform, thông qua hàm triển khai _transform().
D. Duplex, thông qua hàm triển khai _final().
Đáp án đúng: C

Câu 9: Nên dùng worker_threads cho loại công việc nào để event loop chính không bị chặn?
A. Tính toán CPU nặng chạy bằng JavaScript.
B. Truy vấn bất đồng bộ qua driver cơ sở dữ liệu.
C. Đọc tệp bằng API fs.promises.readFile().
D. Nhận request qua http.createServer().
Đáp án đúng: A

Câu 10: Khi chạy lệnh hệ thống có stdout rất lớn và cần xử lý dữ liệu liên tục, API nào phù hợp?
A. exec(), gom dữ liệu đầu ra vào bộ đệm.
B. execSync(), chờ lệnh hoàn tất rồi nhận kết quả.
C. spawn(), đọc dữ liệu đầu ra dưới dạng stream.
D. fork(), chạy mô-đun Node với kênh IPC.
Đáp án đúng: C

Câu 11: Cách đọc biến môi trường PORT trong chương trình Node.js là gì?
A. process.argv.PORT, nhận đối số dòng lệnh dạng số.
B. process.env.PORT, nhận chuỗi hoặc undefined.
C. require.env.PORT, đọc giá trị từ package.json.
D. global.PORT, tự đồng bộ với hệ điều hành.
Đáp án đúng: B

Câu 12: Khi nhận SIGTERM, máy chủ HTTP nên thực hiện thao tác nào để tắt một cách có kiểm soát?
A. Gọi server.close() và hoàn tất request đang xử lý.
B. Giữ server.listen() hoạt động cho request mới.
C. Khởi tạo thêm worker để nhận mọi request mới.
D. Gọi process.exit(0) trước khi xử lý request còn lại.
Đáp án đúng: A

Câu 13: Trong CI, lệnh npm nào dùng lockfile để cài lại cây dependency theo trạng thái đã khóa?
A. npm update, nâng gói trong phạm vi phiên bản cho phép.
B. npm install, có thể cập nhật lockfile khi cần.
C. npm dedupe, gom các bản sao dependency tương thích.
D. npm ci, cài sạch theo package-lock.json hiện có.
Đáp án đúng: D

Câu 14: Trong quy tắc semver, dải ^1.4.2 trong package.json cho phép phiên bản nào?
A. Từ 1.4.2 đến mọi bản phát hành.
B. Từ 1.4.2 đến trước 1.5.0.
C. Chỉ phiên bản chính xác 1.4.2.
D. Từ 1.4.2 đến trước 2.0.0.
Đáp án đúng: D

Câu 15: Công cụ chỉ cần thiết khi phát triển và chạy test nên được đặt ở mục nào trong package.json?
A. dependencies, dùng cho gói chạy ứng dụng.
B. peerDependencies, dùng cho gói ngang hàng.
C. devDependencies, dùng cho gói lúc phát triển.
D. optionalDependencies, dùng cho gói tùy chọn.
Đáp án đúng: C

Câu 16: Lệnh npm run build tìm câu lệnh phải thực thi trong trường nào của package.json?
A. main.build, khai báo lệnh khi chạy bản build.
B. scripts.build, khai báo script mang tên build.
C. bin.build, khai báo thao tác đóng gói build.
D. exports.build, khai báo lệnh xuất bản build.
Đáp án đúng: B

Câu 17: Trong tệp .mjs, cú pháp nào nạp named export readFile từ node:fs/promises để gọi trực tiếp?
A. const readFile = require('node:fs/promises');
B. import readFile from 'node:fs/promises';
C. import { readFile } from 'node:fs/promises';
D. export { readFile } from 'node:fs/promises';
Đáp án đúng: C

Câu 18: Trường exports trong package.json có tác dụng chính nào với thư viện Node.js?
A. Xác định các đường dẫn import được công khai cho gói.
B. Khai báo các lệnh npm sẽ chạy khi cài thư viện.
C. Liệt kê mọi phiên bản dependency có thể dùng.
D. Chuyển toàn bộ mã nguồn sang định dạng CommonJS.
Đáp án đúng: A

Câu 19: Trong callback của http.createServer((req, res) => {}), đối tượng res dùng để làm gì?
A. Đọc method, URL và header của request nhận vào.
B. Thiết lập status, header và body của response.
C. Tạo socket để nhận thêm kết nối TCP mới.
D. Theo dõi file log chứa các request trước đó.
Đáp án đúng: B

Câu 20: Header HTTP nào cho client biết body response đang ở định dạng JSON?
A. Content-Type, nêu kiểu nội dung của body response.
B. Vary, nêu header nào làm thay đổi bản phản hồi.
C. Content-Encoding, nêu cách mã hóa body response.
D. Accept, nêu kiểu nội dung mà client mong muốn.
Đáp án đúng: A

Câu 21: Request tạo tài nguyên mới đã hoàn tất đồng bộ nên trả status HTTP nào?
A. 204 No Content, báo không có nội dung.
B. 202 Accepted, báo yêu cầu đã được nhận.
C. 201 Created, báo tài nguyên đã được tạo.
D. 304 Not Modified, báo chưa thay đổi cache.
Đáp án đúng: C

Câu 22: Trong handler HTTP bất đồng bộ, cách nào giúp xử lý lỗi từ thao tác await một cách rõ ràng?
A. Bỏ await để Promise tự gửi response khi xong.
B. Dùng try/catch quanh await rồi trả response lỗi.
C. Gọi res.end() trước khi thực hiện thao tác await.
D. Đăng ký setTimeout() để bắt mọi lỗi Promise.
Đáp án đúng: B

Câu 23: Lệnh nào chạy các bài test bằng test runner tích hợp của Node.js?
A. node --test, khám phá và thực thi các bài test.
B. node --check, kiểm tra cú pháp mà không chạy.
C. node --inspect, mở cổng debugger cho tiến trình.
D. node --watch, theo dõi tệp và chạy ứng dụng.
Đáp án đúng: A

Câu 24: Tại sao assert.deepStrictEqual() thích hợp để kiểm tra object trả về từ một hàm?
A. Chỉ so sánh địa chỉ tham chiếu của các object.
B. So sánh sau khi ép tất cả thuộc tính thành chuỗi.
C. Bỏ qua kiểu dữ liệu của từng thuộc tính object.
D. So sánh cấu trúc và giá trị với quy tắc strict.
Đáp án đúng: D

Câu 25: Khi test hàm có gọi API bên ngoài, lựa chọn nào giúp phép thử ổn định và độc lập?
A. Gọi API thật và bỏ qua thời gian phản hồi.
B. Ghi kết quả API vào biến global dùng chung.
C. Tăng timeout để tránh lỗi từ dịch vụ thật.
D. Dùng mock trả về phản hồi được xác định trước.
Đáp án đúng: D

Câu 26: Khi test code sử dụng timer, cách nào giúp xác minh thời gian mà không cần chờ thật?
A. Thay mọi timer bằng vòng lặp chạy đồng bộ.
B. Dùng fake timer và chủ động tiến thời gian ảo.
C. Gọi process.exit() ngay sau khi tạo timer.
D. Tăng timeout của test lên nhiều lần.
Đáp án đúng: B

Câu 27: API tích hợp nào cho phép đánh dấu mốc và đo khoảng thời gian thực thi trong Node.js?
A. process.exit() kết hợp với process.kill().
B. console.count() kết hợp với console.clear().
C. performance.mark() và performance.measure().
D. require.resolve() kết hợp với createRequire().
Đáp án đúng: C

Câu 28: Khi CPU tăng cao và event loop phản hồi chậm, công cụ nào giúp tìm hàm JavaScript tốn CPU?
A. CPU profiler được mở qua Node inspector.
B. Heap snapshot của các object còn tham chiếu.
C. Thống kê dependency trong package-lock.json.
D. Nhật ký header của các request HTTP.
Đáp án đúng: A

Câu 29: Chỉ số nào cho thấy vòng lặp sự kiện bị trễ khi công việc đồng bộ chặn luồng?
A. Số gói được khóa trong package-lock.json.
B. Độ trễ đo bởi monitorEventLoopDelay().
C. Dung lượng file log tính theo byte.
D. Số socket TCP được mở trong một phút.
Đáp án đúng: B

Câu 30: Nếu heap tăng sau mỗi đợt tải và không giảm đáng kể sau GC, cách nào phù hợp để tìm rò rỉ?
A. So sánh CPU profile qua nhiều lần gửi request.
B. Đo số lượng lượt event loop trong mỗi giây.
C. So sánh heap snapshot qua nhiều thời điểm tải.
D. Đếm tổng TCP connection khi chạy bài test.
Đáp án đúng: C

Câu 31: Khi client hủy request đang gọi dịch vụ khác, cơ chế nào có thể chuyển tín hiệu hủy tới API hỗ trợ?
A. PerformanceObserver cung cấp entry để truyền yêu cầu hủy.
B. EventEmitter cung cấp once để truyền yêu cầu hủy.
C. AsyncLocalStorage cung cấp store để truyền yêu cầu hủy.
D. AbortController cung cấp signal để truyền yêu cầu hủy.
Đáp án đúng: D

Câu 32: Nếu EventEmitter phát sự kiện error mà không có listener, Node.js thường xử lý ra sao?
A. Bỏ qua lỗi rồi tiếp tục nhận sự kiện tiếp theo.
B. Chuyển lỗi sang worker đang chạy gần nhất.
C. Tự chuyển lỗi thành Promise rejection.
D. Ném lỗi và có thể làm tiến trình kết thúc.
Đáp án đúng: D

Câu 33: Khi chạy node cli.js --port 3000, hai phần tử đầu của process.argv thường là gì?
A. Đường dẫn Node.js và đường dẫn tệp cli.js.
B. Danh sách biến môi trường và tên package.
C. Tên tùy chọn --port và giá trị 3000.
D. Thư mục làm việc và tên tiến trình hiện tại.
Đáp án đúng: A

Câu 34: Trường nào trong package.json ánh xạ tên lệnh CLI tới tệp thực thi khi đóng gói?
A. types ánh xạ tên lệnh tới chương trình CLI.
B. main ánh xạ tên lệnh tới chương trình CLI.
C. files ánh xạ tên lệnh tới chương trình CLI.
D. bin ánh xạ tên lệnh tới chương trình CLI.
Đáp án đúng: D

Câu 35: CLI cần báo cho shell rằng đầu vào không hợp lệ. Thao tác nào phù hợp?
A. Gọi console.log() để in thông báo ra stdout.
B. Ghi thông báo lỗi vào bộ đệm của stdin.
C. Đổi process.title thành mã lỗi cần trả về.
D. Đặt process.exitCode thành một giá trị khác 0.
Đáp án đúng: D

Câu 36: Trong CLI, nên gửi thông báo lỗi vào đâu để tách khỏi dữ liệu kết quả?
A. stdout, để ghép chung với dữ liệu kết quả.
B. stderr, để tách riêng khỏi dữ liệu kết quả.
C. stdin, để shell có thể gửi tiếp lệnh mới.
D. argv, để giữ lỗi trong danh sách đối số.
Đáp án đúng: B