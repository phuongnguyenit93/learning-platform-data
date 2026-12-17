Một trang bán vé ghi lần lượt nhật ký lúc khởi tạo, đăng ký callback qua Promise đã hoàn tất, đặt bộ hẹn giờ 0 ms và ghi nhật ký tiếp trong hàm hiện tại; khi đội QA thấy thứ tự khác sơ đồ thiết kế, hãy xây dựng cách dự đoán thứ tự thực thi và cách kiểm chứng bằng trace.
Một ứng dụng có hai callback setTimeout được đặt ở những thời điểm khác nhau và một microtask được tạo trong callback đầu; hãy phân tích thứ tự các thông báo có thể xuất hiện mà không mặc định timeout 0 ms chạy ngay lập tức.
Một form mở hộp thoại rồi cập nhật nhiều trạng thái qua queueMicrotask liên tiếp khiến trình duyệt chưa kịp vẽ loading spinner; hãy chẩn đoán cơ chế microtask checkpoint và thiết kế cách nhường thời gian cho bước render.
Một trang xem biểu đồ tạo chuỗi Promise.then tự đệ quy đến khi hoàn tất hàng triệu phần tử, làm nút hủy không nhận sự kiện; hãy xác định vì sao event loop bị đói task và đề xuất chiến lược chia nhỏ công việc.
Một tính năng đồng bộ giỏ hàng thực hiện tính toán CPU kéo dài ngay trong callback Promise, dù các request mạng đều nhanh; hãy lập phương án đo long task và tách công việc để tương tác không bị đóng băng.
Một ứng dụng thêm microtask trong handler click và đọc DOM trước khi cập nhật giao diện hiển thị; hãy phân tích ranh giới giữa hoàn tất JavaScript, microtask và cơ hội rendering khi giải thích ảnh chụp UI sai kỳ vọng.
Một hệ thống telemetry có log từ callback đồng bộ, Promise reaction và timer, nhưng dashboard lại sắp xếp theo timestamp rất gần nhau; hãy thiết kế phép thử chứng minh thứ tự logic mà không dựa vào độ chính xác đồng hồ.
Một trang có timer đăng ký trong lần render đầu và một event input phát sinh sau đó, người dùng cho rằng timer nhất định chạy trước; hãy phân tích tác động của thời gian, task source và điều kiện môi trường đến thứ tự quan sát.
Một callback Promise thành công sinh thêm một Promise reaction khác, trong khi timer đã đến hạn đang chờ; hãy lập trace các microtask nối tiếp và xác định khi nào timer mới có cơ hội chạy.
Một nhà phát triển dùng Promise.resolve rồi gọi một handler rất nặng để 'đẩy việc xuống nền'; hãy phân tích vì sao microtask không tạo luồng xử lý riêng và chọn ranh giới sử dụng worker phù hợp.
Một dashboard gắn MutationObserver cho bảng dữ liệu, thêm queueMicrotask và cập nhật DOM trong cùng lượt tác vụ; hãy xây dựng cách đo các callback và tránh giả định sai về thứ tự vẽ của trình duyệt.
Một ứng dụng Node.js ghi log từ process.nextTick, Promise.then, setTimeout và setImmediate nhưng test áp đặt thứ tự cứng cho mọi môi trường; hãy tách những bảo đảm có thể dựa vào với những thứ tự phụ thuộc ngữ cảnh thực thi.
Một service Node.js dùng process.nextTick đệ quy để xử lý queue và làm callback socket đói thời gian CPU; hãy tìm tín hiệu starvation và thay bằng cơ chế điều phối có giới hạn.
Một tác vụ Node.js đăng ký setImmediate và setTimeout từ callback I/O, còn đội kiểm thử dựa trên thứ tự ngẫu nhiên của bản chạy cũ; hãy thiết kế ca thử đúng với pha của event loop và không suy rộng sang trình duyệt.
Một SDK chạy được cả Node.js và browser sử dụng một bộ lập lịch abstraction cho microtask và task; hãy xác định phần giao kèo chung cần test và phần khác biệt nền tảng cần tách riêng.
Một ứng dụng đánh giá thứ tự log từ async function có đoạn đồng bộ trước await và đoạn sau await; hãy dựng bảng trạng thái từng thời điểm để xử lý lỗi nhận định toàn bộ thân hàm chạy bất đồng bộ.
Một hàm async chờ một giá trị đã sẵn sàng nhưng caller mong bước sau await tiếp tục ngay trong cùng call stack; hãy thiết kế test chỉ ra điểm chuyển sang microtask mà không làm giả định về tốc độ CPU.
Một worker tính toán chia làm các đợt setTimeout 0 ms nhằm cho UI phản hồi, nhưng độ trễ mỗi đợt vẫn lớn khi trang bị throttling; hãy phân tích ràng buộc timer và chiến lược lập lịch dựa trên ngân sách thời gian.
Một màn hình canvas đợi requestAnimationFrame để vẽ, trong khi logic xử lý dữ liệu liên tục tạo microtask; hãy xác định nguyên nhân FPS suy giảm và thứ tự ưu tiên giữa xử lý dữ liệu với rendering.
Một ứng dụng dùng performance.now để đo callback bị trễ sau khi chuyển tab sang nền; hãy phân biệt độ trễ do lịch trình event loop, throttling của browser và thời gian thực thi công việc.
Một dịch vụ kiểm tra hàng tồn tạo Promise bằng executor rồi tưởng rằng toàn bộ logic bên trong chỉ chạy sau tick kế tiếp; hãy xác định đoạn công việc chạy đồng bộ và cách tránh side effect ngoài dự kiến.
Một màn tải dữ liệu gắn nhiều .then và .catch ở các vị trí khác nhau nên lỗi ban đầu bị chuyển thành kết quả thành công; hãy vẽ luồng trạng thái Promise qua từng mắt xích để tìm chỗ nuốt lỗi.
Một thư viện trả Promise nhưng callback .then không return Promise từ lời gọi lưu dữ liệu, khiến thông báo 'đã lưu' xuất hiện quá sớm; hãy thiết kế kiểm thử và điều chỉnh chuỗi xử lý.
Một wrapper fetch biến HTTP 500 thành một Promise fulfilled vì chỉ chờ fetch hoàn thành; hãy phân tích ranh giới lỗi mạng và lỗi HTTP, rồi thiết kế hợp đồng trả lỗi phù hợp.
Một hệ thống đăng ký nhiều .then trên cùng Promise đã hoàn tất và nhận log sai thứ tự mong đợi vì một handler có xử lý bất đồng bộ; hãy giải thích sự khác nhau giữa thứ tự kích hoạt và thứ tự hoàn thành.
Một API trả thenable tự viết có phương thức then tạo side effect mỗi khi được gọi; khi truyền vào Promise.resolve, hãy phân tích quy trình đồng hóa thenable và cách kiểm soát tính nhất quán.
Một bộ điều phối resolve một Promise bằng Promise khác đang chờ, rồi gắn handler hiển thị đã hoàn tất; hãy giải thích vì sao quyết định trạng thái bên ngoài chưa đồng nghĩa với có kết quả cuối cùng.
Một producer cố gọi resolve rồi reject cùng một Promise để báo thành công kèm cảnh báo; hãy thiết kế mô hình kết quả mang cả dữ liệu và cảnh báo thay vì dựa vào thay đổi trạng thái lần thứ hai.
Một đoạn mã dùng finally để dừng spinner nhưng callback trong finally trả giá trị bất ngờ và che mất lỗi; hãy phân tích chuỗi Promise trước và sau finally và xây dựng quy tắc cleanup.
Một ứng dụng đính kèm .catch lên một nhánh Promise nhưng một nhánh được tạo bằng .then khác vẫn bị unhandled rejection; hãy truy vết các Promise dẫn xuất và đề xuất vị trí bắt lỗi.
Một quy trình thanh toán trả Promise.reject trong callback .then nhưng caller chỉ kiểm tra thông báo ở callback trước đó; hãy lập test chứng minh lỗi truyền xuống chuỗi như thế nào.
Một API hỗ trợ callback truyền thống và Promise cùng lúc, consumer vô tình nhận kết quả hai lần; hãy thiết kế cách chuyển đổi API sang một hợp đồng bất đồng bộ nhất quán.
Một thư viện xác thực gọi async function không có await nhưng caller tưởng vẫn có thể catch lỗi bằng try/catch đồng bộ; hãy phân tích thời điểm lỗi chuyển thành rejected Promise và sửa giao diện gọi.
Một dịch vụ cache có kết quả đồng bộ đôi khi trả object, đôi khi trả Promise; hãy thiết kế hợp đồng luôn trả Promise để caller không cần phân nhánh về kiểu giá trị.
Một lớp Promise wrapper tự xử lý timeout nhưng quên dọn timer khi tác vụ kết thúc sớm; hãy phân tích tài nguyên bị giữ lại và thiết kế nhánh cleanup cho cả fulfilled lẫn rejected.
Một nghiệp vụ nhận nhiều lỗi từ các tác vụ phụ nhưng API chỉ trả lỗi đầu tiên; hãy đánh giá cấu trúc lỗi tổng hợp và cách vẫn bảo toàn thông tin từ những tác vụ khác.
Một ứng dụng tạo Promise mà executor ném lỗi sau khi đã đăng ký thao tác nền bên ngoài; hãy xác định phần lỗi Promise có thể biểu đạt và trách nhiệm dọn side effect đã khởi chạy.
Một đội áp dụng Promise.race để tìm dữ liệu nhanh nhất giữa hai nhà cung cấp và cho rằng request thua đã tự dừng; hãy thiết kế cách đo request còn chạy và chính sách hủy.
Một giao diện dùng Promise.any để chọn máy chủ thành công đầu tiên nhưng tất cả máy chủ đều thất bại; hãy xây dựng cách xử lý AggregateError và thông báo nguyên nhân đến người dùng.
Một bản cập nhật SDK thêm Promise.allSettled vào luồng batch nhưng code cũ đọc mọi phần tử như giá trị thành công; hãy thiết kế phân nhánh theo trạng thái và báo cáo thành công từng phần.
Một hàm async lấy token rồi gọi API khác nhưng thiếu await tại bước lấy token, khiến Authorization header chứa một Promise; hãy chẩn đoán luồng kiểu dữ liệu và xây dựng test hồi quy.
Một màn hình dùng await trong vòng for để tải 100 avatar độc lập, khiến tổng thời gian bằng gần tổng độ trễ từng request; hãy thiết kế phương án chạy đồng thời có giới hạn mà vẫn giữ thứ tự hiển thị.
Một kỹ sư thay vòng for tuần tự bằng Promise.all của 1000 request rồi bị API trả 429; hãy đánh giá tốc độ đỉnh, hạn mức và cơ chế nhóm request phù hợp.
Một hàm async có try/catch quanh lệnh tạo Promise nhưng quên await thao tác có thể thất bại; hãy giải thích vì sao catch không nhận được lỗi và cách khép kín luồng xử lý.
Một đoạn mã dùng Array.forEach với callback async rồi ngay sau đó đóng kết nối database; hãy phân tích vòng đời callback và thay bằng cấu trúc chờ phù hợp với yêu cầu thứ tự.
Một ứng dụng ghi log 'done' sau khi map tạo ra mảng Promise nhưng chưa await kết quả; hãy thiết kế kiểm tra để phân biệt mảng các Promise với mảng dữ liệu đã hoàn tất.
Một batch cập nhật giá cần chạy bước xác nhận sau khi tất cả tác vụ hoàn tất, kể cả một số tác vụ lỗi; hãy lựa chọn chiến lược chờ và xây dựng báo cáo trạng thái từng item.
Một pipeline upload có bước tạo URL, gửi byte và lưu metadata bắt buộc đúng thứ tự cho từng file nhưng các file có thể xử lý song song; hãy xác định ranh giới tuần tự và đồng thời.
Một thao tác async trong finally bị lỗi khiến lỗi nghiệp vụ gốc biến mất; hãy thiết kế chính sách xử lý nhiều lỗi để bảo toàn nguyên nhân và vẫn dọn tài nguyên.
Một async function chứa đường return trong try và thao tác await để đóng tài nguyên trong finally; hãy dự đoán thời điểm Promise trả kết quả và cách xử lý nếu đóng thất bại.
Một SDK gọi async method trên object rồi destructure mất this khiến method đọc state sai; hãy phân tích binding và cách bảo toàn ngữ cảnh khi đưa vào hàm điều phối.
Một API được gọi bởi nhiều component tạo cùng một Promise tải cấu hình, nhưng mỗi component lại hủy request khi unmount; hãy thiết kế ownership riêng cho cache chia sẻ và người tiêu thụ.
Một hàm async trả về kết quả của Promise khác nhưng không await bên trong, đội debug yêu cầu thêm await để bắt stack trace; hãy đánh giá ảnh hưởng đến lỗi, stack trace và hợp đồng trả kết quả.
Một chuỗi nghiệp vụ dùng await nhưng có hai thao tác độc lập được viết nối tiếp làm tăng latency; hãy tìm dependency thật sự và đề xuất cấu trúc chạy song song không phá bất biến.
Một hệ thống trả về Promise<void> để báo hoàn tất lưu dữ liệu nhưng consumer không await trong handler click; hãy thiết kế quy tắc chống floating Promise và phản hồi UI khi thao tác lỗi.
Một job xử lý tài liệu có ba bước mỗi bước cần retry khác nhau; hãy tổ chức async functions thành từng đơn vị có deadline và lỗi riêng thay vì retry toàn bộ job.
Một service nhận kết quả từ async function như iterator rồi cố dùng await một lần để lấy mọi bản ghi; hãy phân tích giao kèo của kết quả bất đồng bộ và cách đọc từng phần.
Một hàm async có thể không bao giờ settle do dependency treo; hãy thiết kế hợp đồng timeout, cancellation và trạng thái vận hành thay vì chỉ thêm await vô hạn.
Một trang tìm kiếm dùng Promise.all tải gợi ý, lịch sử và khuyến nghị nhưng một nguồn lỗi khiến cả màn hình trắng; hãy phân tích yêu cầu sản phẩm để chọn fail-fast hay kết quả từng phần.
Một công cụ xử lý dữ liệu gửi 200 request bằng Promise.all và gặp một lỗi đầu tiên; hãy xác định số request còn chạy, cách ghi nhận kết quả và cách hủy khi cần.
Một dashboard cần hiển thị đồng thời giá từ năm nguồn nhưng phải chỉ ra nguồn chậm và lỗi độc lập; hãy thiết kế hợp đồng tổng hợp kết quả với metadata độ trễ từng nguồn.
Một API nhận một danh sách phụ thuộc có thứ tự ưu tiên, dùng Promise.race để lấy phản hồi nhanh nhất nhưng phản hồi đó có thể không hợp lệ; hãy thiết kế cơ chế chọn kết quả hợp lệ thay vì chỉ chọn settle đầu tiên.
Một dịch vụ phân bổ yêu cầu theo cụm server dùng Promise.any để lấy kết quả đầu tiên thành công; hãy xây dựng kế hoạch quan sát và cleanup cho những request chưa được dùng.
Một công cụ xử lý tập tin có 30 job độc lập, yêu cầu trả tất cả lỗi cùng vị trí input; hãy thiết kế cách chờ và gắn chỉ số đầu vào lên kết quả dù job hoàn tất ngẫu nhiên.
Một pipeline xử lý dữ liệu phân tán chạy request lấy danh sách con trước khi biết số phần tử; hãy xác định khi nào được mở rộng fan-out và cách giới hạn concurrency trên mọi cấp.
Một hệ thống chọn hai nhà cung cấp dự phòng rồi gửi request song song nhưng mỗi request đều có side effect tạo đơn hàng; hãy đánh giá nguy cơ trùng và thiết kế khóa idempotency.
Một nhóm dùng Promise.race giữa tác vụ và timer để báo timeout, rồi tưởng tác vụ đã bị hủy; hãy thiết kế cancellation thật và quy trình không xử lý kết quả đến muộn.
Một cửa hàng muốn tải ảnh nhanh hơn bằng cách gửi cùng request đến nhiều CDN; hãy cân nhắc chi phí bandwidth và chọn chính sách hủy request thua cuộc khi đã có ảnh hợp lệ.
Một API bên thứ ba cho tối đa năm tác vụ đồng thời, nhưng số yêu cầu từ UI có thể lên đến 500; hãy thiết kế semaphore hoặc worker pool với queue hữu hạn và kiểm tra khi tác vụ lỗi.
Một batch có các task chiếm permit trước khi khởi chạy, nhưng một task bị hủy và quên trả permit; hãy tìm nguyên nhân deadlock khi queue càng dài và đề xuất cách bảo đảm release.
Một pool giới hạn ba request trong khi caller tạo sẵn toàn bộ Promise trước khi đưa vào pool; hãy xác định vì sao hạn mức không còn tác dụng và sửa API nhận factory công việc.
Một hàng đợi ưu tiên công việc quan trọng nhưng job thời gian dài luôn giữ hết worker; hãy thiết kế chính sách fairness và đo thời gian chờ của job nhỏ.
Một hệ thống xử lý email có nhiều tenant, một tenant gửi 10000 job khiến tenant khác chậm; hãy thiết kế giới hạn theo tenant và giới hạn toàn hệ thống để duy trì công bằng.
Một worker pool xử lý từng item của mảng lớn nhưng mảng vẫn nằm trong bộ nhớ đến khi hoàn tất; hãy thiết kế phương thức nạp lười và giới hạn cả đầu vào lẫn số job đang chạy.
Một tính năng tự động tải tiếp trang phân trang khi request trước hoàn tất, nhưng backend trả 429; hãy thiết kế chiến lược giới hạn tốc độ riêng với giới hạn số request đồng thời.
Một hệ thống giới hạn 10 request/giây nhưng đôi lúc phát 10 request cùng lúc và bị upstream từ chối; hãy lựa chọn cơ chế pacing hoặc token bucket và tiêu chí đo burst.
Một consumer ghi dữ liệu vào kho lưu trữ chậm trong lúc producer nhận sự kiện rất nhanh; hãy xây dựng backpressure và ngưỡng từ chối trước khi bộ nhớ tăng vô hạn.
Một hệ thống cho phép 50 job chờ và năm job đang chạy nhưng người dùng tiếp tục gửi thêm; hãy thiết kế phản hồi khi quá tải cùng metadata để client có thể retry có trách nhiệm.
Một ứng dụng gửi request theo nhóm năm item, nhưng một item lỗi làm cả nhóm bị retry và tạo thao tác lặp; hãy thiết kế ghi nhận thành công một phần và khóa idempotency.
Một bộ lập lịch chạy 20 task và phải trả kết quả theo thứ tự input cho báo cáo kế toán; hãy thiết kế lưu kết quả theo chỉ số trong khi vẫn khai thác concurrency.
Một bộ xử lý cập nhật progress theo thứ tự task hoàn tất, nhưng UI cần giữ thứ tự hiển thị input; hãy tách kênh tiến độ và cấu trúc kết quả cuối cùng để tránh nhầm lẫn.
Một serverless function có thời gian chạy tối đa nhưng công việc gồm nhiều batch; hãy xác định mức concurrency, checkpoint và chiến lược bàn giao phần việc còn lại trước deadline.
Một nút 'Hủy tải' gọi AbortController.abort nhưng spinner vẫn chạy vì nhánh UI chưa xử lý lỗi hủy; hãy thiết kế state machine cho loading, success, failed và cancelled.
Một màn tìm kiếm gửi fetch có signal mới mỗi lần người dùng nhập, nhưng request cũ vẫn trả về sau request mới; hãy thiết kế giao thức hủy kết hợp sequence ID để ngăn dữ liệu cũ ghi đè.
Một thao tác fetch đã hoàn tất nhận response nhưng parsing JSON diễn ra sau khi người dùng hủy; hãy phân tích những bước còn cần kiểm tra signal trước khi cập nhật state.
Một SDK có hàm xử lý CPU thuần không hỗ trợ AbortSignal nhưng caller muốn dừng ngay; hãy đánh giá giới hạn của cancellation hợp tác và phương án chia nhỏ hoặc đưa sang worker.
Một tiến trình upload chia thành nhiều chunk có chung AbortController, khi một chunk thất bại thì những chunk còn lại vẫn gửi; hãy xây dựng chính sách hủy lan truyền và dọn các request đang bay.
Một form dùng chung AbortController cho hai tác vụ không liên quan, hủy xác thực email lại hủy cả tải danh mục; hãy phân chia ownership tín hiệu hủy theo vòng đời độc lập.
Một API nhận signal từ caller rồi tự thêm timeout, nhưng tạo controller mới mà không liên kết signal gốc; hãy thiết kế cách phối hợp nhiều nguyên nhân hủy và trả lỗi chính xác.
Một màn mở dialog chờ dữ liệu, dialog đã đóng nhưng callback Promise vẫn sửa DOM không còn tồn tại; hãy đề xuất kiểm tra vòng đời và dọn subscription phù hợp.
Một hệ thống hủy request sau 5 giây, nhưng callback trong catch luôn hiển thị lỗi mạng nghiêm trọng; hãy phân loại AbortError, timeout và lỗi kết nối thành trải nghiệm phù hợp.
Một nút lưu cho phép người dùng click hai lần liên tiếp, lần đầu bị hủy nhưng đã ghi dữ liệu phía server; hãy thiết kế chính sách ngăn thao tác lặp và phản hồi trạng thái không chắc chắn.
Một hàm async đợi signal abort trong một Promise mới nhưng không loại event listener sau khi hoàn thành bình thường; hãy phân tích nguy cơ leak và cấu trúc cleanup.
Một bộ xử lý dùng AbortSignal.timeout cho nhiều request với các SLA khác nhau; hãy thiết kế ngân sách thời gian của toàn workflow và deadline từng bước để không vượt giới hạn tổng.
Một client lấy token chung đang làm mới, nếu một người dùng hủy màn hình thì toàn bộ request khác bị hủy theo; hãy tách quyền sở hữu request chia sẻ khỏi các consumer riêng.
Một thao tác retry nhận AbortSignal nhưng vẫn chờ backoff bằng timer không thể hủy; hãy thiết kế thời gian chờ có hỗ trợ abort và kiểm thử thoát nhanh.
Một ứng dụng duy trì WebSocket sau khi component bị đóng vì chỉ abort fetch mà không đóng socket; hãy liệt kê tài nguyên phải cleanup và lập test vòng đời.
Một thao tác thanh toán bị người dùng bấm hủy sau khi server ghi thành công nhưng trước khi response tới; hãy phân biệt hủy chờ ở client với rollback nghiệp vụ và thiết kế truy vấn trạng thái.
Một tác vụ phân tích lớn đặt worker thread riêng, caller hủy giữa chừng; hãy thiết kế giao thức thông điệp dừng, timeout và terminate khi worker không hợp tác.
Một dịch vụ cung cấp cả nút pause và cancel cho tác vụ dài, nhưng implementation gộp cả hai thành abort; hãy định nghĩa khác biệt chuyển trạng thái và cách resume an toàn.
Một chức năng xuất báo cáo mất 30 giây và có nhiều người dùng đang đợi, nếu trình duyệt rời trang thì job server vẫn chạy; hãy xác định ranh giới hủy ở client và cơ chế dừng job server nếu được hỗ trợ.
Một hệ thống logging ghi 'error' cho mọi rejected Promise do hủy theo thiết kế, làm cảnh báo tăng cao; hãy xây dựng quy ước biểu diễn nguyên nhân hủy và tỷ lệ lỗi thật.
Một API gửi nhiều request có signal dùng chung rồi gọi abort sau khi một request thành công; hãy đánh giá tác động tới các request còn lại đang phục vụ nghiệp vụ khác.
Một async generator đọc từng trang dữ liệu và yield bản ghi, nhưng người dùng thoát vòng lặp sớm; hãy thiết kế khối finally để đóng cursor hoặc kết nối.
Một hàm xử lý luồng trả AsyncIterable mà consumer dùng for await...of để đọc, nhưng nguồn có thể treo; hãy thiết kế timeout và hủy xuyên suốt iterator.
Một API trả async iterator duyệt danh sách 100000 phần tử nhưng thực hiện fetch toàn bộ ở bước đầu; hãy đánh giá mức dùng bộ nhớ và chuyển thành lấy dữ liệu theo trang.
Một luồng log liên tục sinh dữ liệu mỗi mili giây trong khi consumer in chậm; hãy thiết kế quy tắc backpressure ở giao thức AsyncIterable và cơ chế drop có kiểm soát nếu cần.
Một parser đọc stream byte nơi một ký tự UTF-8 có thể chia qua hai chunk; hãy xây dựng thuật toán giải mã tăng dần không làm hỏng dữ liệu khi xử lý bất đồng bộ.
Một dịch vụ đọc file qua async iterator nhưng bị lỗi ở giữa, báo cáo vẫn ghi file hoàn chỉnh; hãy thiết kế cờ hoàn tất, xử lý lỗi và cleanup đúng vòng đời.
Một consumer chỉ muốn lấy 10 phần tử đầu từ async generator, nhưng kết nối nguồn không đóng khi break; hãy điều tra phương thức return và các nhánh cleanup khi dừng sớm.
Một pipeline vừa đọc mạng vừa giải nén vừa parse JSON streaming, hãy xác định ranh giới buffering và backpressure để không giữ toàn bộ nội dung trong RAM.
Một công cụ tải nhiều trang API và yield từng bản ghi, nhưng một trang trả lỗi 503; hãy lựa chọn retry theo trang, dừng toàn iterator hay yield thông tin lỗi kèm kết quả.
Một async generator phải ghép dữ liệu từ hai nguồn có tốc độ khác nhau; hãy thiết kế chiến lược fan-in và xử lý khi một nguồn kết thúc hoặc thất bại.
Một hệ thống thu thập telemetry muốn gom event từ nhiều async iterables thành một luồng chung; hãy tổ chức hàng đợi hữu hạn, fairness và cách đóng khi mọi nguồn kết thúc.
Một UI hiển thị progress khi iterator yield từng bước và cần hủy khi người dùng rời trang; hãy thiết kế cơ chế lan truyền AbortSignal và đảm bảo không còn event về sau.
Một ứng dụng dùng for await...of trên mảng Promise nhưng hiểu nhầm các tác vụ chỉ bắt đầu khi đến lượt; hãy phân tích thời điểm tạo Promise so với thời điểm nhận kết quả.
Một pipeline xử lý dữ liệu cần ba giai đoạn chạy đồng thời, mỗi giai đoạn trả AsyncIterable; hãy xác định điều kiện truyền lỗi và hủy giai đoạn trước khi giai đoạn sau bỏ cuộc.
Một thư viện muốn exposed async generator để phía gọi có thể nhận giá trị từng phần nhưng vẫn trả summary cuối; hãy thiết kế giao diện nhận summary mà không phụ thuộc nhầm vào giá trị return của vòng for await.
Một trang autocomplete tìm 'ja' rồi 'javascript', nhưng kết quả 'ja' đến sau và ghi đè gợi ý mới; hãy thiết kế kiểm tra freshness tại thời điểm cập nhật giao diện.
Một bảng lọc dữ liệu theo nhiều tiêu chí gửi request mỗi lần đổi filter; khi hai request hoàn tất đảo thứ tự, hãy dùng phiên bản filter để xác nhận response thuộc bộ lọc hiện tại.
Một nút đổi tab kích hoạt fetch dữ liệu cho tab A rồi tab B, nhưng cache chung lưu key theo user mà không theo tab; hãy chẩn đoán lỗi đối sánh request và thiết kế khóa cache.
Một trình soạn thảo autosave theo debounce gửi bản nội dung thứ nhất và thứ hai, nhưng server xử lý bản thứ nhất chậm hơn; hãy thiết kế versioning hoặc kiểm tra xung đột để tránh mất bản mới.
Một bộ tăng lượt xem gọi hai API cập nhật số lượng đồng thời và hiển thị theo thứ tự response; hãy thiết kế cơ chế nhất quán khi server cập nhật theo trình tự riêng.
Một biểu mẫu kiểm tra username với request async sau mỗi lần gõ, nhưng validation cũ đến muộn và báo tên mới không hợp lệ; hãy thiết kế cơ chế hủy hoặc token xác định phiên kiểm tra.
Một người dùng logout khi API profile cũ vẫn đang chạy, callback trả về ghi dữ liệu người dùng trước vào store chung; hãy thiết kế epoch/session ID để ngăn rò dữ liệu qua phiên.
Một dashboard tổng hợp doanh thu theo ngày phát nhiều request độc lập, nhưng component bị render lại và tạo request trùng; hãy thiết kế deduplication và lifecycle cho request đang chờ.
Một ứng dụng dùng optimistic update thay trạng thái đơn hàng trước khi server xác nhận, nhưng request bị lỗi sau khi người dùng chỉnh tiếp; hãy thiết kế rollback không làm mất thao tác mới.
Một tính năng gợi ý địa chỉ hiển thị kết quả cũ từ cache ngay rồi làm mới nền, response mạng cũ đến sau lựa chọn mới; hãy phân loại dữ liệu tạm và dữ liệu cuối cùng theo version.
Một giao diện kéo thả ảnh lên server theo thứ tự, nhưng upload song song trả kết quả ngẫu nhiên; hãy thiết kế ánh xạ kết quả theo file ID và bảo toàn thứ tự danh sách.
Một ứng dụng theo dõi trạng thái chuyến xe polling liên tục; request cũ phản hồi sau request mới làm thời gian lùi lại; hãy thiết kế sequence hoặc timestamp có kiểm soát để chỉ hiển thị bản mới.
Một màn nhập số điện thoại dùng async validation; component tái sử dụng cho người dùng khác nhưng callback cũ chưa hoàn tất; hãy thiết kế scope nhận diện bản ghi và reset trạng thái khi đổi identity.
Một bảng phân trang tải trang 3, sau đó người dùng quay ngay về trang 1; dữ liệu trang 3 về cuối cùng; hãy thiết kế bảo vệ state và cache theo page key.
Một hệ thống cache response Promise đang chờ, nhưng Promise bị reject và vẫn nằm trong cache; hãy thiết kế chính sách xóa cache lỗi và tránh bùng nổ retry đồng thời.
Một sự kiện WebSocket thông báo bản ghi đã sửa trong lúc fetch bản ghi cũ còn chạy; hãy thiết kế nguyên tắc áp dụng cập nhật có thứ tự và xử lý version từ server.
Một ứng dụng tài chính tính tổng từ nhiều request song song nhưng sau khi người dùng đổi đơn vị tiền tệ, các kết quả cũ vẫn được cộng; hãy thiết kế token phiên tính toán và quy tắc bỏ kết quả muộn.
Một luồng xử lý ảnh tạo các thumbnail qua Promise độc lập nhưng kết quả tới lộn thứ tự với ảnh gốc; hãy thiết kế ánh xạ theo ID, kiểm soát lỗi từng ảnh và thứ tự xuất cuối.
Một SDK tự retry thao tác ghi khi timeout nhưng response thành công đầu tiên bị trễ, khiến hai bản ghi trùng; hãy thiết kế idempotency key và phân biệt lỗi chưa biết kết quả.
Một crawler gặp lỗi 429 chứa Retry-After nhưng hiện đang dùng khoảng chờ cố định; hãy thiết kế lập lịch retry có tôn trọng server và tránh đồng loạt phát request.
Một service có ba cấp retry lồng nhau ở client HTTP, service và workflow, làm một lỗi gây hàng chục request; hãy xác định nơi nên sở hữu retry budget và cách đo số lần thử thật.
Một tính năng tự động đồng bộ dữ liệu có retry mỗi giây trong lúc mạng mất, làm pin thiết bị hao nhanh; hãy thiết kế exponential backoff với jitter và cách dừng khi người dùng tắt đồng bộ.
Một API bên ngoài đôi lúc trả 500, đôi lúc trả lỗi validation 400; hãy phân loại lỗi được phép retry và lỗi phải trả ngay, kèm báo cáo minh bạch cho caller.
Một luồng thanh toán cần retry bước đọc trạng thái nhưng không được tự động retry bước ghi tiền; hãy phân chia chính sách retry theo tính chất idempotent của thao tác.
Một workflow có timeout tổng 20 giây nhưng mỗi lần gọi API tự timeout 15 giây và retry ba lần; hãy thiết kế deadline budget bảo đảm không vượt thời hạn tổng.
Một ứng dụng dùng Promise.race với timer để phát hiện timeout, nhưng timer vẫn giữ tài nguyên sau khi request thành công; hãy thiết kế dọn timer và xử lý tác vụ thua cuộc.
Một dịch vụ có circuit breaker đang mở, nhưng queue Promise tiếp tục nhận yêu cầu mới và tích tụ bộ nhớ; hãy thiết kế phản hồi fail-fast, thời gian thử lại và giới hạn queue.
Một công cụ batch nhận nhiều kết quả thất bại từ cùng một upstream, mỗi job tự retry khiến hệ thống quá tải; hãy thiết kế cơ chế điều phối retry chia sẻ trên toàn batch.
Một thao tác async tạo tệp tạm rồi upload, khi upload thất bại trong lần retry thứ ba thì tệp vẫn tồn tại; hãy xác định trách nhiệm cleanup giữa các lần thử và lúc kết thúc.
Một request timeout ở phía client nhưng server có thể vẫn đang xử lý, người dùng bấm thử lại bằng cùng form; hãy thiết kế đối soát kết quả trước khi tạo yêu cầu mới.
Một workflow gồm nhiều bước có side effect mà thất bại ở bước cuối, yêu cầu phục hồi không thể chỉ retry toàn chuỗi; hãy thiết kế checkpoint hoặc compensation phù hợp.
Một báo cáo tuần cần lấy dữ liệu từ năm API và có thể chấp nhận thiếu một nguồn, nhưng hệ thống hiện chờ vô hạn nguồn chậm nhất; hãy xây dựng chính sách partial-result và timeout từng nguồn.
Một trang đặt mua hàng không được mất request quan trọng khi người dùng đóng tab, nhưng Promise đang chờ không bảo đảm chạy tiếp; hãy đánh giá ranh giới client và server cần chuyển trách nhiệm xử lý.
Một nhóm phát hiện unhandledrejection chỉ trên production do Promise được tạo nhưng không được return hoặc await; hãy thiết kế quy trình ghi nhận stack, liên kết operation ID và test bắt lỗi.
Một API Promise reject với chuỗi hoặc object tùy ý nên hệ thống log mất stack trace; hãy chuẩn hóa Error, cause và lớp lỗi miền nghiệp vụ ở ranh giới phù hợp.
Một hàm async bắt mọi lỗi rồi trả mảng rỗng, khiến màn hình báo 'không có dữ liệu' khi thực tế lỗi mạng; hãy thiết kế hợp đồng phân biệt empty success với failed.
Một ứng dụng dùng Promise.all và một task ném lỗi, catch chỉ có thông tin task đầu; hãy thiết kế cách thu thập các thất bại còn lại nếu nghiệp vụ cần báo tất cả.
Một service làm sạch tài nguyên trong finally nhưng cleanup cũng ném lỗi, che mất nguyên nhân ban đầu; hãy xây dựng quy tắc báo cả hai lỗi và ưu tiên phục hồi.
Một giao diện gửi dữ liệu lỗi dùng async event handler không được bao try/catch, người dùng không thấy phản hồi; hãy thiết kế chỗ xử lý lỗi và khôi phục nút tương tác.
Một SDK sinh unhandled rejection khi component unmount giữa request, dù có abort; hãy phân tích mối liên hệ giữa hủy tác vụ, catch handler và cleanup lifecycle.
Một tác vụ nền được gọi bằng void để bỏ qua Promise với lý do không cần kết quả, nhưng khi thất bại lại làm mất telemetry; hãy thiết kế helper ghi nhận lỗi và trách nhiệm giám sát.
Một chương trình lấy dữ liệu theo Promise chain nhưng mỗi catch biến lỗi thành giá trị fallback giả, cuối cùng dữ liệu sai vẫn được lưu; hãy thiết kế phân biệt lỗi có thể phục hồi với lỗi phải lan truyền.
Một hệ thống đòi đảm bảo mọi async operation đều có correlation ID, nhưng callback trong timer đánh mất ngữ cảnh request; hãy thiết kế truyền context hoặc metadata qua ranh giới bất đồng bộ.
Một nhóm debug event loop bằng console.log xen kẽ làm timing lỗi biến mất; hãy lựa chọn trace và phép kiểm thử quyết định để hạn chế hiệu ứng quan sát.
Một bộ test dùng setTimeout 10 ms để chờ microtask rồi mới assert, thỉnh thoảng thất bại trên CI; hãy thiết kế cách flush Promise reaction hoặc kiểm soát lịch trình thay vì dựa vào sleep.
Một test áp dụng fake timers nhưng Promise.then chưa hoàn thành như kỳ vọng; hãy phân biệt điều khiển timer task với điều khiển microtask khi thiết kế test.
Một unit test dùng mock fetch trả resolved Promise ngay nên không phát hiện response đảo thứ tự; hãy thiết kế deferred Promise để chủ động điều khiển thứ tự resolve và reject.
Một test nút hủy chỉ kiểm tra signal.aborted mà không xác minh tác vụ chấm dứt hoặc UI không nhận callback muộn; hãy bổ sung các assertion vòng đời cần thiết.
Một test async không return Promise từ callback kiểm thử, khiến runner đánh dấu pass trước khi assertion được chạy; hãy sửa hợp đồng test và kiểm chứng failure được runner ghi nhận.
Một nhóm mô phỏng ba request với delay ngẫu nhiên rồi kỳ vọng kết quả luôn giống snapshot; hãy tổ chức assertion bất biến theo ID và thứ tự đầu vào thay vì thứ tự hoàn thành.
Một pipeline async generator bị hủy khi consumer break, nhưng test chỉ kiểm tra số phần tử yield; hãy thiết kế spy xác minh finally và giải phóng tài nguyên nguồn.
Một job queue chạy 500 task trong CI nhưng test có thể pass dù vượt giới hạn concurrency; hãy xây dựng bộ đếm active, maxActive và kiểm tra giới hạn ở mọi nhánh lỗi.
Một benchmark so sánh Promise.all với vòng await tuần tự nhưng mô phỏng I/O bằng xử lý CPU đồng bộ; hãy thiết kế phép đo phân biệt concurrency I/O với công việc CPU-bound.
Một dashboard đo trung bình request latency nhưng người dùng than lag khi request chậm nhất; hãy bổ sung p95, p99, queue wait, retry count và các trace event loop để tìm nghẽn.
Một service quan sát số lượng Promise pending tăng nhưng không rõ đó là cache hợp lệ hay leak; hãy thiết kế metrics theo lifecycle, thời hạn và tài nguyên gắn với từng operation.
Một ứng dụng có hàng đợi tải ảnh vô hạn, worker không còn xử lý khi người dùng rời trang; hãy thiết kế stress test đo bộ nhớ, pending count và thời gian shutdown dưới tải cao.
Một feature đa nền tảng chạy qua browser và Node.js có log microtask khác ở ca sát thời điểm I/O; hãy xây dựng ma trận test tách quy tắc nền tảng khỏi invariant sản phẩm.
Một nhóm dùng lint để cấm floating Promise nhưng còn lỗi bị nuốt ở callback; hãy xây dựng chiến lược kết hợp static checks, unit tests và telemetry production.
Một API có nhiều nhánh timeout, abort, retry và kết quả muộn, nhưng log chỉ ghi success/error; hãy đề xuất state model và tập sự kiện đủ truy vết mọi lần chuyển trạng thái.
Một sản phẩm chuẩn bị phát hành chức năng upload hàng loạt 10000 tệp có retry, hủy và progress; hãy lập bộ kiểm thử về giới hạn đồng thời, lỗi từng tệp, tải bộ nhớ và shutdown an toàn.
Một ứng dụng thời gian thực dùng Promise, WebSocket, timer và AsyncIterable cùng lúc; khi người dùng logout, nhiều callback vẫn cập nhật giao diện; hãy thiết kế chiến lược hủy theo session, cleanup và kiểm tra không còn event trễ.
