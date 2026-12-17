Trong JavaScript chạy trên một luồng chính, bạn sẽ giải thích quy tắc run-to-completion và thời điểm một callback có thể bắt đầu thực thi như thế nào?
Khi một đoạn mã đồng thời ghi log đồng bộ, đăng ký Promise.then và đặt setTimeout với thời gian chờ bằng 0, bạn sẽ phân tích thứ tự log và các điều kiện có thể làm kết quả thay đổi ra sao?
Bạn phân biệt task queue và microtask queue trong event loop trình duyệt như thế nào khi cả setTimeout và queueMicrotask được lên lịch ở cùng một lượt thực thi?
Một Promise đã được resolve trước khi gọi then; bạn giải thích vì sao callback then vẫn không chạy đồng bộ ngay tại biểu thức đăng ký như thế nào?
Khi một callback microtask lại đăng ký thêm microtask khác, bạn sẽ dự đoán thứ tự thực thi của các callback đã có trong hàng đợi và callback mới ra sao?
Một ứng dụng liên tục bổ sung microtask bằng queueMicrotask khiến nút bấm không phản hồi; bạn sẽ phân tích tác động của chuỗi microtask lên task và rendering như thế nào?
Khi một task thay đổi DOM rồi thêm Promise.then thực hiện phép tính lớn, bạn sẽ kiểm tra thời điểm trình duyệt có thể vẽ giao diện mới ra sao?
Bạn sẽ so sánh requestAnimationFrame, setTimeout và queueMicrotask khi cần cập nhật animation trước lần vẽ kế tiếp của trình duyệt như thế nào?
Trong trình duyệt, một sự kiện click đang chạy đồng bộ và đồng thời sinh Promise callback; bạn giải thích quan hệ giữa event listener, microtask checkpoint và lần xử lý sự kiện sau ra sao?
Một ứng dụng dùng vòng lặp đồng bộ để xử lý hàng triệu bản ghi trước khi await tác vụ I/O; bạn giải thích vì sao giao diện vẫn bị treo và cách đo nguyên nhân như thế nào?
Khi chuyển logic lên Node.js, bạn xác định những khác biệt quan trọng giữa event loop của Node và trình duyệt trước khi dự đoán thứ tự callback bằng cách nào?
Trong chương trình Node.js CommonJS, bạn phân tích quan hệ giữa process.nextTick, Promise.then và queueMicrotask khi các callback được lên lịch từ cùng một đoạn mã như thế nào?
Một bài kiểm tra chuyển từ CommonJS sang ES module trong Node.js làm thứ tự log của nextTick và Promise khác đi; bạn sẽ tìm hiểu bối cảnh nạp module và checkpoint như thế nào?
Trong Node.js, bạn so sánh setImmediate với setTimeout có độ trễ 0 khi đăng ký ở top-level và khi đăng ký bên trong callback I/O như thế nào?
Một CLI Node.js đệ quy gọi process.nextTick để xử lý hàng đợi; bạn phân tích nguy cơ khiến I/O callbacks bị trì hoãn và các hướng điều phối công bằng như thế nào?
Bạn sẽ giải thích vì sao truyền một callback vào setTimeout không bảo đảm callback bắt đầu đúng tại mốc thời gian đã yêu cầu như thế nào?
Một Promise được tạo bằng new Promise với executor ghi log và gọi resolve ngay; bạn dự đoán thời điểm executor và handler then chạy trong cùng một đoạn mã như thế nào?
Khi một hàm trả về Promise nhưng tác vụ mạng đã bắt đầu trước khi người gọi await, bạn phân biệt khởi động công việc và chờ kết quả như thế nào?
Một then callback trả về giá trị thường, callback khác trả về Promise và callback thứ ba không return; bạn sẽ xác định trạng thái cùng giá trị của chuỗi Promise ở mỗi trường hợp ra sao?
Khi Promise được resolve bằng một thenable do thư viện cung cấp, bạn giải thích quá trình tiếp nhận trạng thái của thenable và các rủi ro liên quan như thế nào?
Một handler trong Promise.then ném exception nhưng lời gọi then không có catch ở chuỗi tiếp theo; bạn sẽ phân tích đường lan truyền lỗi và điểm cần gắn bộ xử lý ra sao?
Bạn so sánh throw trong executor của Promise với throw trong callback setTimeout khi muốn dự đoán Promise nào sẽ bị reject như thế nào?
Một Promise chain bắt lỗi bằng catch rồi trả về dữ liệu dự phòng; bạn phân tích trạng thái mà bước then tiếp theo quan sát được ra sao?
Khi một callback finally trả về Promise bị reject hoặc tự ném lỗi, bạn xác định tác động lên kết quả gốc của Promise như thế nào?
Bạn sẽ giải thích sự khác biệt giữa hàm async trả về giá trị thường, trả về Promise và ném lỗi trước await khi người gọi nhận kết quả như thế nào?
Một hàm async có nhiều câu lệnh await nối tiếp nhưng các request không phụ thuộc nhau; bạn sẽ xác định điểm phát sinh độ trễ cộng dồn như thế nào?
Khi await một giá trị không phải Promise hoặc await Promise đã fulfilled, bạn dự đoán thời điểm phần còn lại của async function được tiếp tục như thế nào?
Trong một try/catch bao quanh await, bạn sẽ phân biệt lỗi reject được bắt và lỗi xuất hiện ở một Promise đã tạo nhưng không await ra sao?
Bạn sẽ giải thích trường hợp return await trong try/finally hoặc try/catch khác với return Promise trực tiếp về xử lý lỗi và thời điểm chạy finally như thế nào?
Một hàm xử lý danh sách bằng array.forEach với callback async và trả kết quả ngay; bạn phân tích vì sao caller không chờ toàn bộ thao tác và nơi lỗi có thể bị bỏ sót như thế nào?
Bạn sẽ chọn for...of với await hay Promise.all trên array.map async khi công việc có phụ thuộc thứ tự và khi công việc hoàn toàn độc lập như thế nào?
Khi dùng Promise.all cho danh sách request có thời lượng khác nhau, bạn giải thích thứ tự các phần tử trong mảng kết quả so với thứ tự hoàn thành như thế nào?
Một Promise trong Promise.all bị reject sớm còn các request khác vẫn đang chạy; bạn sẽ thiết kế xử lý lỗi và hủy các công việc còn lại như thế nào?
Bạn sẽ dùng Promise.allSettled để lập báo cáo kết quả thành công và thất bại của từng bản ghi mà không mất thông tin lỗi như thế nào?
Khi dùng Promise.any để chọn endpoint phản hồi thành công đầu tiên, bạn phân tích hành vi nếu tất cả endpoint đều thất bại và dữ liệu lỗi được tổng hợp như thế nào?
Một hệ thống dùng Promise.race giữa request và timer để báo timeout; bạn giải thích vì sao request thua cuộc vẫn có thể tiếp tục chạy và cách dọn dẹp ra sao?
Khi nhiều Promise hoàn tất trong cùng lượt event loop, bạn sẽ phân tích thứ tự handler then dựa trên thời điểm enqueue microtask thay vì chỉ nhìn thứ tự khai báo như thế nào?
Một pipeline nhận một triệu URL nhưng tạo Promise cho tất cả trước khi đưa vào Promise.all; bạn đánh giá tác động lên bộ nhớ, socket và giới hạn dịch vụ như thế nào?
Bạn sẽ thiết kế một hàng đợi chỉ chạy tối đa năm request cùng lúc mà vẫn bảo đảm tất cả công việc cuối cùng được xử lý như thế nào?
Trong một bộ giới hạn đồng thời, nếu một task bị reject thì bạn sẽ bảo đảm trả slot và khởi động task đang chờ bằng cơ chế nào?
Một service có công việc ngắn và dài chung hàng đợi, trong đó task dài chiếm slot quá lâu; bạn đánh giá fairness và khả năng starvation giữa các nhóm yêu cầu như thế nào?
Khi hệ thống API trả HTTP 429 và yêu cầu tôn trọng Retry-After, bạn kết hợp bộ giới hạn đồng thời với cơ chế điều tiết tốc độ như thế nào?
Bạn sẽ phân biệt concurrency limit với rate limit khi một dịch vụ chỉ cho phép số request nhất định mỗi giây nhưng mỗi request có thời lượng rất khác nhau như thế nào?
Một batch gồm hàng nghìn bản ghi cần ghi kết quả theo thứ tự đầu vào dù các thao tác xử lý hoàn thành sai thứ tự; bạn sẽ tổ chức lưu chỉ số và kết quả như thế nào?
Khi kết quả có thể xuất ngay khi hoàn thành để giảm độ trễ, bạn so sánh chiến lược giữ thứ tự đầu vào với xuất theo thứ tự hoàn thành ra sao?
Hai lời gọi cùng khóa dữ liệu xuất hiện đồng thời; bạn sẽ thiết kế cơ chế gom các Promise đang chạy để tránh gửi hai request trùng nhau như thế nào?
Một cache lưu Promise đang pending và request đầu tiên bị reject; bạn đánh giá việc giữ hay loại bỏ entry để những lần gọi sau có thể thử lại như thế nào?
Một ô tìm kiếm gửi request theo mỗi lần gõ phím; response cũ về sau response mới và ghi đè giao diện, bạn sẽ tổ chức quy tắc chỉ chấp nhận kết quả còn hợp lệ như thế nào?
Bạn so sánh đánh số phiên bản request với việc AbortController hủy request trước khi khởi tạo request tìm kiếm mới để chống kết quả lỗi thời như thế nào?
Một bộ lọc có debounce khi gõ nhưng vẫn nhận kết quả của request trước khi người dùng đổi tiêu chí; bạn phân biệt debounce và xử lý race condition trong luồng tìm kiếm như thế nào?
Một trang chuyển route trong lúc fetch đang pending và callback sau đó cố cập nhật state của component đã rời màn hình; bạn sẽ thiết kế lifecycle cleanup như thế nào?
Bạn sẽ truyền AbortSignal xuyên qua nhiều tầng service khi một tác vụ bao gồm fetch, parse và xử lý dữ liệu mà caller có quyền hủy ra sao?
Một hàm nhận AbortSignal đã bị abort từ trước khi bắt đầu; bạn thiết kế hành vi từ chối và quy tắc không khởi chạy công việc mới như thế nào?
Khi AbortController.abort được gọi nhưng thư viện bên dưới không hỗ trợ tín hiệu hủy, bạn phân biệt hủy sự quan tâm của caller với thực sự dừng tài nguyên đang sử dụng như thế nào?
Một tác vụ có cả timeout cục bộ và nút Cancel do người dùng bấm; bạn sẽ phối hợp nhiều điều kiện hủy mà vẫn xác định được nguyên nhân lỗi như thế nào?
Khi task đã hoàn tất ngay trước lúc gọi abort, bạn đánh giá race giữa kết quả và tín hiệu hủy cùng hành vi API trả cho caller ra sao?
Một hàm async đăng ký listener vào AbortSignal trong mỗi lần gọi nhưng không dọn listener sau khi xong; bạn sẽ phát hiện và tránh tích lũy listener như thế nào?
Bạn sẽ thiết kế retry cho GET request idempotent có backoff và jitter như thế nào để hàng nghìn client không cùng thử lại một lúc?
Một thao tác thanh toán không idempotent bị timeout sau khi server đã xử lý; bạn phân tích nguy cơ gửi lại và cách xác minh trạng thái nghiệp vụ trước khi retry như thế nào?
Khi người dùng bấm Cancel trong lúc task đang ngủ chờ backoff, bạn sẽ bảo đảm lịch retry không tiếp tục sau tín hiệu hủy ra sao?
Một pipeline có ba bước phụ thuộc nhau và bước cuối thất bại; bạn sẽ quyết định lỗi nào được lan truyền, công việc nào cần rollback và kết quả từng bước được ghi nhận như thế nào?
Khi một tác vụ background không được await trong handler HTTP, bạn tổ chức thu thập lỗi, đo trạng thái và đóng tiến trình để tránh unhandled rejection như thế nào?
Bạn sẽ đối chiếu sự kiện unhandledrejection trên browser với cơ chế unhandledRejection của Node.js khi thiết kế quan sát lỗi Promise như thế nào?
Một EventEmitter trong Node gọi listener async trả về Promise reject, nhưng emitter không chờ kết quả; bạn xác định con đường lan truyền lỗi và cách đăng ký xử lý ra sao?
Trong một UI có nhiều request chồng lấn, bạn thiết kế trạng thái loading để việc hoàn thành một request không tắt spinner khi request khác vẫn chưa xong như thế nào?
Bạn sẽ kiểm thử một hàm async reject sau hai bước Promise mà không để test kết thúc trước khi assertion bất đồng bộ chạy bằng cách nào?
Khi test dùng fake timers với setTimeout và queueMicrotask, bạn phân biệt việc tiến đồng hồ giả với việc flush Promise reactions để không đưa ra kết luận sai như thế nào?
Một bài test race condition chỉ hỏng khi API trả theo thứ tự ngược với lúc gửi; bạn sẽ dùng deferred Promise điều khiển thứ tự hoàn thành để tái hiện lỗi như thế nào?
Trong test có retry và timeout, bạn tổ chức clock giả, tín hiệu hủy và assertion sau cleanup để chứng minh không còn công việc đang pending như thế nào?
Một module ES có top-level await trong chuỗi import; bạn sẽ phân tích ảnh hưởng của nó đến thời điểm các module phụ thuộc có thể bắt đầu đánh giá như thế nào?
Khi dynamic import được gọi nhiều lần để tải module theo nhu cầu, bạn đánh giá việc chia sẻ đánh giá module và thời điểm Promise hoàn tất như thế nào?
Một async generator phát trang dữ liệu từ API, bạn sẽ thiết kế vòng đời request và yield để caller có thể xử lý dần mà không nạp tất cả vào RAM như thế nào?
Bạn sẽ giải thích khác biệt giữa iterator đồng bộ và async iterator qua Symbol.iterator, Symbol.asyncIterator và for await...of như thế nào?
Một vòng for await...of dừng sớm bằng break khi đã đủ dữ liệu; bạn sẽ thiết kế phương thức return và khâu giải phóng tài nguyên của async iterator như thế nào?
Khi async generator ném lỗi sau khi đã yield vài phần tử, bạn phân tích trạng thái của vòng for await...of và khả năng giữ các kết quả đã nhận ra sao?
Một nguồn dữ liệu phát nhanh hơn consumer có thể xử lý, bạn thiết kế backpressure giữa async iterator, queue và nguồn phát như thế nào để tránh tăng bộ nhớ vô hạn?
Bạn sẽ sử dụng ReadableStream ở trình duyệt để đọc dần HTTP response, xử lý từng chunk và phản hồi khi mạng ngắt giữa chừng như thế nào?
Khi lấy reader từ ReadableStream bằng getReader, bạn quản lý lock, cancel và releaseLock ra sao nếu caller hủy tác vụ giữa lúc đọc?
Một ứng dụng Node.js dùng for await...of để xử lý dữ liệu từ stream file; bạn đánh giá cách dừng sớm, đóng nguồn và kiểm tra lỗi I/O như thế nào?
Khi một async iterator chuyển bytes thành dòng văn bản, bạn xử lý UTF-8 bị cắt ngang giữa hai chunk để không tạo ký tự sai như thế nào?
Bạn sẽ thiết kế chức năng gộp hai async iterable có tốc độ khác nhau mà vẫn xác định chính sách công bằng và kết thúc nguồn như thế nào?
Một worker pool trả kết quả theo thời điểm hoàn tất nhưng downstream đòi thứ tự logic tăng dần, bạn sẽ dùng buffer sắp xếp lại thế nào mà không giữ bộ nhớ không giới hạn?
Khi hai hàm async cùng đọc rồi cập nhật một biến đếm chia sẻ qua các bước await, bạn phân tích lost update trong JavaScript đơn luồng như thế nào?
Một API dữ liệu có thể thay đổi trong thời gian chờ giữa hai await; bạn sẽ dùng snapshot hoặc phiên bản dữ liệu để tránh áp dụng quyết định dựa trên trạng thái cũ như thế nào?
Một tiến trình Node cần lưu ngữ cảnh request qua nhiều callback và await để gắn correlation ID vào log; bạn đánh giá AsyncLocalStorage so với truyền tham số tường minh như thế nào?
Bạn sẽ phân biệt việc dùng Web Worker hoặc worker_threads cho tính toán CPU nặng với việc chỉ tách tác vụ bằng Promise hoặc setTimeout như thế nào?
Một worker tính toán kết quả lâu nhưng người dùng hủy yêu cầu; bạn thiết kế trao đổi tín hiệu hủy, chấm dứt worker và giải phóng bộ nhớ như thế nào?
Khi nhiều async task cập nhật cùng một tài nguyên ngoài như tệp hoặc cơ sở dữ liệu, bạn lựa chọn semaphore, mutex hay giao dịch để bảo đảm nhất quán như thế nào?
Một ứng dụng tích lũy hàng nghìn Promise chờ sự kiện không bao giờ đến; bạn sẽ dùng heap snapshot, tracing và timeout để tìm nguồn giữ tham chiếu như thế nào?
Khi đo độ trễ của pipeline bất đồng bộ, bạn sẽ tách thời gian chờ hàng đợi, thời gian I/O và thời gian xử lý callback bằng các mốc quan sát nào?
Bạn sẽ thiết kế tiêu chí kiểm thử cho một hệ thống nhận hàng nghìn tác vụ với lỗi ngẫu nhiên để chứng minh giới hạn đồng thời, thứ tự đầu ra và cancellation vẫn đúng như thế nào?
