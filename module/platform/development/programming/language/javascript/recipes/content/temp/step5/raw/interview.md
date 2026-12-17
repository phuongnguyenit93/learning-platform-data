Khi xây hàm loại bỏ phần tử trùng khỏi mảng chứa số, chuỗi và NaN, bạn sẽ xác định quy tắc so sánh, thứ tự kết quả và những test đầu vào biên như thế nào?
Với danh sách đơn hàng cần nhóm theo trạng thái, bạn sẽ thiết kế utility groupBy nhận key selector ra sao để kiểm tra nhóm thiếu khóa, khóa trùng và kết quả rỗng như thế nào?
Khi tổng hợp doanh thu từ mảng object có giá trị tiền dạng chuỗi và số, bạn sẽ chọn cách chuẩn hóa đầu vào và kiểm thử NaN, giá trị âm, độ chính xác như thế nào?
Nếu cần sắp xếp danh sách người dùng theo tên có dấu và tuổi mà không sửa mảng gốc, bạn sẽ thiết kế comparator ổn định và xác minh kết quả với dữ liệu trùng khóa như thế nào?
Với hàm phân trang một mảng có page và pageSize từ URL, bạn sẽ chuẩn hóa chỉ số trang, xử lý giá trị âm hoặc vượt giới hạn và kiểm chứng metadata trả về như thế nào?
Khi viết utility chia mảng thành các chunk có kích thước cho trước, bạn sẽ xử lý size bằng không, mảng rỗng, phần dư và kiểm tra không thất lạc phần tử như thế nào?
Nếu hai danh sách object cần được nối theo cùng mã sản phẩm, bạn sẽ chọn cấu trúc tra cứu và quy tắc giải quyết mã bị lặp để giữ thứ tự kết quả như thế nào?
Với hàm chuyển danh sách phẳng có parentId thành cây, bạn sẽ thiết kế hành vi khi thiếu cha, có chu trình hoặc ID trùng và kiểm chứng tính toàn vẹn của cây như thế nào?
Khi viết hàm flatten cây thư mục thành danh sách đường dẫn, bạn sẽ xử lý nút có tên rỗng, cây sâu và thứ tự traversal để kết quả tái lập được như thế nào?
Nếu một bộ lọc động nhận nhiều điều kiện từ giao diện, bạn sẽ phân biệt các giá trị null, undefined, chuỗi rỗng và số không trước khi áp dụng predicate như thế nào?
Khi xây tiện ích chọn một số field từ object theo danh sách key, bạn sẽ kiểm tra trường thiếu, key symbol và nguy cơ sao chép field không mong muốn như thế nào?
Với hàm omit loại bỏ một nhóm thuộc tính khỏi object cấu hình, bạn sẽ giữ object gốc bất biến và kiểm thử thuộc tính không enumerable hoặc kế thừa như thế nào?
Nếu một tiện ích merge hai object cấu hình có nested array, bạn sẽ xác định rõ merge sâu hay thay thế và kiểm tra khác biệt khi field có giá trị null như thế nào?
Khi xây deepClone cho object chứa Date, Map, Set và tham chiếu vòng, bạn sẽ chọn hợp đồng hỗ trợ kiểu và cách xác minh bản sao không chia sẻ reference ra sao?
Với utility so sánh hai cấu trúc dữ liệu để phát hiện thay đổi, bạn sẽ xác định cách xử lý thứ tự mảng, NaN, undefined và vòng tham chiếu như thế nào?
Nếu cần chuyển object thành chuỗi query cho URL, bạn sẽ quyết định cách mã hóa mảng, ký tự Unicode, null và giá trị lặp để giải mã ngược nhất quán như thế nào?
Khi parse query string thành bộ lọc, bạn sẽ xử lý nhiều giá trị cùng key, kiểu dữ liệu kỳ vọng và tham số không hợp lệ trước khi dùng cho API như thế nào?
Với danh sách bản ghi có trường ngày và tên, bạn sẽ thiết kế hàm tìm kiếm kết hợp lọc, sắp xếp và phân trang để tránh kết quả không ổn định như thế nào?
Khi viết utility chuyển đổi một mảng record thành CSV, bạn sẽ xử lý dấu phẩy, dấu ngoặc kép, xuống dòng và giá trị thiếu để có thể nhập lại chính xác như thế nào?
Nếu cần parse CSV do người dùng tải lên, bạn sẽ chọn parser phù hợp cho field có xuống dòng và thử các trường hợp quote sai, BOM, header trùng như thế nào?
Với hàm lấy giá trị theo đường dẫn lồng trong object, bạn sẽ phân biệt key thật có dấu chấm với cú pháp path và kiểm tra khi gặp null hoặc thiếu field như thế nào?
Khi cập nhật một field lồng sâu theo path mà không làm đổi object nguồn, bạn sẽ kiểm tra đường dẫn trống, array index và tham chiếu giữa các nhánh như thế nào?
Nếu dữ liệu từ API có thể chứa khóa __proto__ hoặc constructor, bạn sẽ thiết kế utility tạo dictionary và merge an toàn để tránh prototype pollution như thế nào?
Khi xây hàm đếm tần suất xuất hiện của giá trị trong mảng, bạn sẽ phân biệt object identity với equality của primitive và kiểm thử dữ liệu rất lớn như thế nào?
Với utility loại bỏ phần tử khỏi danh sách theo predicate, bạn sẽ trả về kết quả mới hay sửa tại chỗ và xác minh các item kề nhau cùng bị loại như thế nào?
Khi viết hàm tính tập giao, hợp và hiệu của hai mảng, bạn sẽ định nghĩa thứ tự, phần tử trùng và tiêu chí bằng nhau để đảm bảo output nhất quán như thế nào?
Nếu cần tạo chỉ mục tra cứu theo ID cho mảng object, bạn sẽ xử lý ID rỗng, số và chuỗi trông giống nhau, cũng như bản ghi trùng ID như thế nào?
Với utility tính median hoặc percentile của mảng số, bạn sẽ xác định quy tắc nội suy và kiểm chứng mảng rỗng, giá trị ngoại lai, dữ liệu chưa sắp xếp như thế nào?
Khi chuyển Map hoặc Set sang định dạng có thể lưu JSON, bạn sẽ định nghĩa đầu ra và chiến lược khôi phục kiểu mà không mất giá trị đặc biệt như thế nào?
Nếu API đưa về danh sách record thiếu một số trường, bạn sẽ thiết kế normalization để cấp mặc định đúng kiểu và nhận diện dữ liệu hỏng thay vì che lỗi như thế nào?
Với utility tạo slug từ tiêu đề tiếng Việt, bạn sẽ chuẩn hóa Unicode, xử lý ký tự đặc biệt, khoảng trắng liên tiếp và kiểm tra khả năng trùng slug như thế nào?
Khi cắt chuỗi theo số ký tự hiển thị, bạn sẽ phân biệt code unit, code point và grapheme để emoji ghép không bị cắt đôi như thế nào?
Nếu viết hàm rút gọn mô tả theo độ dài và thêm dấu ba chấm, bạn sẽ kiểm thử chuỗi Unicode, độ dài bằng không và dấu cách cuối kết quả như thế nào?
Với tiện ích tìm kiếm không phân biệt dấu và chữ hoa, bạn sẽ xây bước chuẩn hóa chuỗi ra sao để không làm sai chữ ghép và kiểm tra nhiều locale như thế nào?
Khi tách và ghép từ trong đoạn văn có dấu câu và xuống dòng, bạn sẽ thiết kế quy tắc tokenization và các trường hợp biên để không xóa nội dung như thế nào?
Nếu cần escape văn bản từ người dùng để hiển thị trên trang, bạn sẽ phân biệt textContent và HTML parsing và viết test chống chuỗi chứa thẻ nguy hiểm như thế nào?
Với hàm thay thế placeholder trong thông báo có nhiều tên biến, bạn sẽ xử lý khóa thiếu, ký tự đặc biệt trong giá trị và tránh chèn HTML không an toàn như thế nào?
Khi dùng biểu thức chính quy để trích mã sản phẩm từ chuỗi, bạn sẽ thiết kế giới hạn mẫu và kiểm tra input rất dài để tránh backtracking quá tốn CPU như thế nào?
Nếu cần kiểm tra địa chỉ email trên form, bạn sẽ xác định phần validation tối thiểu ở client và những tình huống không thể xác thực bằng regex đơn giản như thế nào?
Với tiện ích mask số điện thoại trong log, bạn sẽ chuẩn hóa input và kiểm chứng vẫn che đúng dữ liệu khi chuỗi có khoảng trắng, mã vùng hoặc ký tự lạ như thế nào?
Khi định dạng số và tiền tệ với Intl.NumberFormat, bạn sẽ lựa chọn locale, currency và rounding để kiểm chứng cùng một giá trị ở nhiều thị trường như thế nào?
Nếu muốn chuyển chuỗi số có dấu phân cách hàng nghìn của nhiều locale thành số, bạn sẽ xác định giới hạn parser và kiểm thử input mơ hồ như thế nào?
Với utility so khớp chuỗi theo prefix hoặc suffix, bạn sẽ xử lý Unicode normalization và chữ hoa chữ thường để tránh trường hợp nhìn giống nhưng không khớp như thế nào?
Khi xây hàm trích đoạn văn bản quanh từ khóa tìm kiếm, bạn sẽ xử lý nhiều lần xuất hiện, chỉ số Unicode và khoảng cắt gần đầu hoặc cuối chuỗi như thế nào?
Nếu cần kiểm tra số ký tự tối đa cho tên hiển thị, bạn sẽ xác định tính theo byte, code point hay grapheme và viết các test với emoji và ký tự có dấu như thế nào?
Khi nhận chuỗi ngày giờ từ API có và không có ký hiệu múi giờ, bạn sẽ thiết kế parser như thế nào để tránh hai trình duyệt hiểu khác nhau và kiểm chứng bằng test gì?
Với tiện ích hiển thị timestamp theo múi giờ của người dùng, bạn sẽ dùng Intl.DateTimeFormat ra sao và kiểm tra kết quả tại ranh giới đổi ngày như thế nào?
Nếu hệ thống cần lấy ngày bắt đầu và kết thúc tháng theo lịch địa phương, bạn sẽ xử lý múi giờ, tháng hai và năm nhuận để tránh sai phạm vi lọc như thế nào?
Khi cộng thêm một ngày lịch vào thời điểm gần lúc chuyển giờ mùa hè, bạn sẽ phân biệt cộng 24 giờ với cộng một ngày trên lịch và kiểm chứng ra sao?
Với hàm kiểm tra hai khoảng thời gian có giao nhau, bạn sẽ xác định biên đóng hay mở và thử các trường hợp hai khoảng chỉ chạm đầu mút như thế nào?
Nếu API trả thời điểm hết hạn token theo UTC, bạn sẽ so sánh với đồng hồ client như thế nào và xử lý trường hợp clock skew hoặc thiết bị đổi giờ ra sao?
Khi tạo utility định dạng thời gian tương đối như vài phút trước, bạn sẽ xác định mốc cập nhật UI, quy tắc làm tròn và trường hợp timestamp tương lai như thế nào?
Với lịch nhắc việc lặp hằng tuần theo giờ địa phương, bạn sẽ thiết kế việc tính lần tiếp theo khi xảy ra thay đổi DST hoặc giờ không tồn tại như thế nào?
Nếu nhập một ngày sinh không có phần giờ, bạn sẽ lưu và hiển thị ra sao để người dùng ở các múi giờ khác nhau không thấy lệch ngày như thế nào?
Khi lấy số ngày giữa hai ngày lịch, bạn sẽ phân biệt khoảng cách theo lịch và số mili giây chia cho độ dài ngày cố định để kiểm thử qua DST như thế nào?
Với utility kiểm tra ngày hợp lệ từ chuỗi tháng và ngày, bạn sẽ tránh việc Date tự normalize ngày sai và thử năm nhuận cùng tháng có 30 ngày như thế nào?
Nếu màn hình cần nhóm giao dịch theo ngày của chi nhánh ở múi giờ khác người dùng, bạn sẽ quy định múi giờ nhóm và đối chiếu dữ liệu sát nửa đêm như thế nào?
Khi làm bộ chọn khoảng ngày để gọi API, bạn sẽ quyết định dùng khoảng nửa mở, cách serialize timestamp UTC và cách kiểm chứng không mất record cuối ngày như thế nào?
Với hàm format ngày nhiều locale có thứ tự tháng và ngày khác nhau, bạn sẽ dùng dữ liệu cấu trúc thay vì tách chuỗi hiển thị bằng dấu gạch như thế nào?
Nếu cần lọc bản ghi theo thứ trong tuần nhưng server và client ở hai múi giờ khác nhau, bạn sẽ xác định thứ dựa trên lịch địa phương hay UTC và kiểm tra ra sao?
Khi tính tuổi từ ngày sinh, bạn sẽ xác định cách xử lý người sinh ngày 29 tháng 2 và thời điểm chuyển sinh nhật theo địa phương như thế nào?
Với utility làm tròn timestamp đến phút hoặc giờ gần nhất, bạn sẽ xử lý input âm, các giá trị sát ranh giới và ảnh hưởng của múi giờ như thế nào?
Nếu ngày giờ nhập từ form cần gửi qua API cho một cuộc hẹn thực, bạn sẽ lưu cả timezone ID hay offset và làm rõ trường hợp giờ trùng khi DST như thế nào?
Khi xây debounce cho hộp tìm kiếm, bạn sẽ định nghĩa leading, trailing, thời gian chờ và cách cancel callback khi component bị gỡ khỏi DOM như thế nào?
Nếu cần hàm throttle xử lý sự kiện scroll, bạn sẽ kiểm tra tần suất thực tế, cuộc gọi đầu/cuối và độ trễ dưới sự kiện dồn dập như thế nào?
Với utility once để chỉ cho một thao tác init chạy một lần, bạn sẽ xác định hành vi khi lần đầu ném lỗi hoặc trả Promise bị reject như thế nào?
Khi viết memoize cho hàm nhận nhiều object và primitive, bạn sẽ thiết kế khóa cache, giới hạn bộ nhớ và kiểm chứng không trả sai kết quả với object khác reference như thế nào?
Nếu một hàm pure nhận cấu hình tùy chọn, bạn sẽ áp dụng giá trị mặc định ra sao để phân biệt tham số bị thiếu với giá trị null hoặc false hợp lệ như thế nào?
Với utility compose nhiều phép biến đổi dữ liệu, bạn sẽ quy định thứ tự thực thi, xử lý lỗi giữa pipeline và test đầu ra qua các phép biến đổi như thế nào?
Khi xây curry cho hàm có nhiều đối số, bạn sẽ định nghĩa cách truyền từng nhóm tham số và hành vi khi có đối số thừa hoặc giá trị mặc định như thế nào?
Nếu một hàm wrapper cần đo thời gian thực thi của cả hàm sync và async, bạn sẽ bảo toàn this, args, kết quả và exception/rejection như thế nào?
Khi làm utility timeout cho Promise, bạn sẽ phân biệt việc ngừng chờ với thật sự hủy thao tác nền và viết test cho tác vụ không hỗ trợ AbortSignal như thế nào?
Với hàm retry request idempotent, bạn sẽ thiết kế số lần thử, exponential backoff, jitter và điều kiện lỗi được phép retry để tránh ghi lặp như thế nào?
Nếu nhận phản hồi HTTP 429 có Retry-After, bạn sẽ xác định thời điểm thử lại, giới hạn tổng thời gian và trường hợp header sai định dạng như thế nào?
Khi xây một scheduler giới hạn tối đa N Promise đang chạy, bạn sẽ bảo đảm không vượt giới hạn, giữ kết quả theo input và xử lý lỗi một task như thế nào?
Với batch request cần kết quả kể cả khi một số lời gọi thất bại, bạn sẽ so sánh Promise.all và Promise.allSettled trong việc giữ thứ tự và phân loại kết quả như thế nào?
Nếu cần lấy phản hồi đầu tiên hợp lệ từ nhiều endpoint dự phòng, bạn sẽ xác định điều kiện thắng, cách hủy request thua và lỗi tổng hợp khi tất cả thất bại như thế nào?
Khi viết utility chạy task tuần tự từ một mảng callback, bạn sẽ tránh gọi tất cả Promise ngay từ đầu và kiểm chứng thứ tự side effect như thế nào?
Với queue bất đồng bộ có giới hạn kích thước, bạn sẽ quy định cách từ chối hoặc chờ khi đầy và test shutdown còn task đang xử lý như thế nào?
Nếu cần giới hạn tốc độ API ở mức vài yêu cầu mỗi giây, bạn sẽ thiết kế hàng đợi và đồng hồ thời gian để phân biệt rate limit với concurrency limit như thế nào?
Khi một tác vụ bất đồng bộ cần nhận AbortSignal, bạn sẽ chuyển tín hiệu hủy qua nhiều helper và kiểm tra cleanup listener, timer hoặc socket như thế nào?
Với hàm sleep hỗ trợ AbortSignal, bạn sẽ xử lý signal đã hủy trước khi gọi, hủy trong lúc chờ và giải phóng timer ở mọi đường hoàn tất như thế nào?
Nếu dùng Promise.race để đặt thời hạn công việc, bạn sẽ giải thích rủi ro tác vụ thua còn tiếp tục chạy và xây phép kiểm chứng tài nguyên còn mở như thế nào?
Khi một thao tác lưu form có thể bị kích hoạt hai lần do người dùng bấm nhanh, bạn sẽ phối hợp khóa giao diện với idempotency phía API và test gửi trùng như thế nào?
Với utility deduplicate các lời gọi HTTP trùng tham số đang chạy, bạn sẽ xác định cache key, cách chia sẻ Promise và hành vi khi một caller hủy như thế nào?
Nếu xây cache kết quả bất đồng bộ theo TTL, bạn sẽ quản lý kết quả lỗi, stale value và tình huống nhiều caller cùng cache miss như thế nào?
Khi chuỗi các thao tác phải rollback nếu bước cuối thất bại, bạn sẽ xác định phạm vi các side effect có thể đảo ngược và kiểm thử lỗi ở từng bước như thế nào?
Với hàm poll trạng thái job cho đến khi thành công hoặc timeout, bạn sẽ thiết kế thời điểm chờ giữa các lần gọi và xử lý hủy khi tab không còn cần kết quả như thế nào?
Nếu một module cần gửi thao tác lên server theo đúng thứ tự, bạn sẽ thiết kế hàng đợi Promise và kiểm chứng không tiếp tục chạy sai khi có rejection như thế nào?
Khi làm tiện ích đo latency của API bằng performance.now, bạn sẽ phân biệt thời gian đơn điệu với Date.now và kiểm thử trường hợp đồng hồ hệ thống đổi giờ như thế nào?
Khi viết wrapper fetch trả dữ liệu JSON, bạn sẽ phân biệt lỗi mạng với HTTP status không thành công và kiểm thử body rỗng hoặc JSON sai cú pháp như thế nào?
Với API nhận cả JSON và FormData, bạn sẽ đặt Content-Type ở đâu để không làm hỏng multipart boundary và kiểm tra payload gửi thực tế như thế nào?
Nếu một endpoint trả HTTP 204 khi lưu thành công, bạn sẽ thiết kế hàm đọc response tránh parse JSON rỗng và kiểm chứng hợp đồng kết quả như thế nào?
Khi gửi query params chứa nhiều giá trị cùng tên lên API, bạn sẽ dùng URL và URLSearchParams thế nào để đảm bảo encoding và thứ tự tham số như thế nào?
Với hàm gọi API có Bearer token, bạn sẽ quản lý việc thêm authorization header và xử lý token hết hạn mà không lặp vô hạn refresh như thế nào?
Nếu nhiều request cùng gặp lỗi 401, bạn sẽ thiết kế cơ chế chỉ chạy một lần làm mới token và phát lại request an toàn với body có thể đọc lại như thế nào?
Khi xây client API có phân trang bằng cursor, bạn sẽ xử lý cursor trống, trang trùng và điều kiện kết thúc để không bỏ hay lặp bản ghi như thế nào?
Với endpoint trả phân trang theo Link header, bạn sẽ parse đường dẫn tiếp theo và kiểm chứng không gọi sang host ngoài danh sách tin cậy như thế nào?
Nếu người dùng gõ từ khóa rất nhanh, bạn sẽ kết hợp AbortController và số phiên bản request để kết quả cũ không ghi đè kết quả mới như thế nào?
Khi triển khai upload qua fetch, bạn sẽ kiểm tra response, timeout và giới hạn hỗ trợ đo tiến trình để không hiển thị phần trăm sai như thế nào?
Với utility tải file từ URL, bạn sẽ xác minh MIME type, dung lượng, tên tệp và trường hợp server trả HTML lỗi thay vì nội dung nhị phân như thế nào?
Nếu API dùng ETag để giảm dữ liệu tải xuống, bạn sẽ gửi If-None-Match và xử lý HTTP 304 cùng bản cache hiện có như thế nào?
Khi client phải đọc dữ liệu từ response stream thay vì đợi cả body, bạn sẽ giới hạn kích thước buffer và xử lý stream bị ngắt giữa chừng như thế nào?
Với API dùng Server-Sent Events, bạn sẽ thiết kế reconnect, last event ID, cleanup và cách tránh xử lý sự kiện trùng sau mất mạng như thế nào?
Nếu kết nối WebSocket cần gửi message theo thứ tự, bạn sẽ điều phối queue khi socket chưa mở và xử lý message còn chờ sau khi đóng kết nối như thế nào?
Khi xây tiện ích báo lỗi API chuẩn hóa cho UI, bạn sẽ phân biệt lỗi validation, unauthorized, rate limit, lỗi server và thông điệp không được lộ chi tiết nhạy cảm như thế nào?
Với wrapper API có idempotency key cho POST quan trọng, bạn sẽ quy định khi nào tái sử dụng key và kiểm chứng kết quả khi mạng mất sau lúc server đã commit như thế nào?
Nếu ứng dụng cần chèn dữ liệu lỗi từ API vào thông báo UI, bạn sẽ bảo đảm render an toàn và giới hạn trường hiển thị thay vì dùng raw HTML như thế nào?
Khi cần đọc header Cross-Origin từ fetch, bạn sẽ phân biệt hạn chế CORS với lỗi JavaScript và kiểm tra header được server expose ra sao?
Với request hỗ trợ gửi cookie, bạn sẽ cấu hình credentials và đánh giá SameSite/CSRF theo môi trường triển khai trước khi tái sử dụng wrapper như thế nào?
Nếu một API client nhận URL từ input người dùng, bạn sẽ xác định danh sách scheme hoặc host chấp nhận và thử URL chứa redirect hoặc ký tự mã hóa như thế nào?
Khi một response JSON chứa trường lớn ngoài nhu cầu màn hình, bạn sẽ thiết kế hàm mapping dữ liệu tối thiểu và kiểm chứng không giữ reference tới payload nhạy cảm như thế nào?
Với client gọi nhiều API phụ thuộc nhau, bạn sẽ phân biệt các lời gọi có thể song song và lời gọi phải đợi kết quả trước để đo tổng thời gian như thế nào?
Nếu API đổi schema giữa hai phiên bản, bạn sẽ viết adapter chuẩn hóa dữ liệu cùng test hợp đồng để giao diện xử lý trường cũ và mới như thế nào?
Khi một thao tác API cần log để chẩn đoán, bạn sẽ chọn metadata nào được ghi như request ID và duration, đồng thời tránh lưu token hoặc body nhạy cảm như thế nào?
Với trang có danh sách động, bạn sẽ thiết kế event delegation tại phần tử cha và kiểm thử click trên các item thêm sau khi trang đã khởi tạo như thế nào?
Nếu một nút được render lại nhiều lần bằng innerHTML, bạn sẽ phân tích việc listener trực tiếp biến mất và lựa chọn tạo node bằng DOM API an toàn như thế nào?
Khi cập nhật một danh sách hàng nghìn phần tử, bạn sẽ đánh giá DocumentFragment, batch DOM updates và cách đo layout thrashing để giảm giật giao diện như thế nào?
Với tiện ích tạo một thành phần DOM từ dữ liệu người dùng, bạn sẽ dùng createElement và textContent ra sao để kiểm tra chuỗi chứa thẻ HTML và ký tự đặc biệt như thế nào?
Nếu một component cần đóng khi click ngoài vùng, bạn sẽ xác định target, composedPath và tình huống click trên phần tử con hoặc Shadow DOM như thế nào?
Khi xây modal bằng JavaScript thuần, bạn sẽ quản lý focus trap, đóng bằng Escape và khôi phục focus về nút mở để kiểm chứng accessibility như thế nào?
Với tooltip xuất hiện khi hover hoặc focus, bạn sẽ xử lý thiết bị cảm ứng, Escape và trường hợp phần tử kích hoạt bị remove khỏi DOM như thế nào?
Nếu một form cần validation khi người dùng nhập và lúc submit, bạn sẽ thiết kế thứ tự kiểm tra, thông điệp ARIA và xử lý dữ liệu không hợp lệ như thế nào?
Khi sử dụng FormData để đọc checkbox, radio và file input, bạn sẽ xác định cách phân biệt trường thiếu, nhiều giá trị cùng tên và giá trị rỗng như thế nào?
Với utility lấy dữ liệu form thành object, bạn sẽ tránh ghi đè các field lặp và xử lý tên trường chứa ký tự lồng nhau một cách có kiểm soát như thế nào?
Nếu một form dùng submit handler để gửi API bất đồng bộ, bạn sẽ khóa nút gửi, giữ dữ liệu nhập và khôi phục UI khi request thất bại hoặc hủy như thế nào?
Khi một ô tìm kiếm cần gợi ý theo thời gian thực, bạn sẽ kết hợp debounce, trạng thái tải và thông báo accessibility để thử với mạng chậm như thế nào?
Với tính năng tự động lưu bản nháp khi người dùng nhập, bạn sẽ xử lý các đợt lưu đến sai thứ tự, điều kiện offline và trạng thái dirty của form như thế nào?
Nếu một giao diện dùng MutationObserver theo dõi node mới, bạn sẽ giới hạn phạm vi quan sát và disconnect khi ngừng dùng để kiểm chứng không tăng callback vô hạn như thế nào?
Khi triển khai lazy loading ảnh bằng IntersectionObserver, bạn sẽ chọn root margin, unobserve sau tải và fallback khi API không hỗ trợ như thế nào?
Với nút sao chép văn bản vào clipboard, bạn sẽ đánh giá quyền truy cập, secure context và trường hợp trình duyệt từ chối để đưa ra phản hồi UI như thế nào?
Nếu ứng dụng cần lưu vị trí scroll khi chuyển qua lại các màn hình, bạn sẽ chọn mốc khôi phục sau render và thử nội dung có chiều cao thay đổi như thế nào?
Khi định dạng một bảng dữ liệu bằng cách gán class theo trạng thái, bạn sẽ kiểm soát DOM updates, thứ tự hiển thị và dữ liệu thiếu field như thế nào?
Với thao tác kéo thả phần tử theo thứ tự, bạn sẽ cập nhật cả state dữ liệu lẫn DOM và kiểm chứng khả năng dùng bàn phím thay vì chỉ chuột như thế nào?
Nếu một trang dùng ResizeObserver để điều chỉnh layout, bạn sẽ chẩn đoán vòng cập nhật kích thước liên tiếp và quản lý cleanup khi node bị tháo như thế nào?
Khi lưu tùy chọn giao diện bằng localStorage, bạn sẽ phân biệt chuỗi JSON hợp lệ với dữ liệu cũ hoặc lỗi và kiểm thử trường hợp storage bị vô hiệu hóa như thế nào?
Với tiện ích quản lý sessionStorage, bạn sẽ xác định vòng đời dữ liệu giữa tab, reload và phiên trình duyệt để kiểm chứng lúc nào state được giữ như thế nào?
Nếu cần lưu một danh sách lớn dùng offline, bạn sẽ đánh giá giới hạn của localStorage so với IndexedDB về dung lượng, tốc độ và transaction như thế nào?
Khi dữ liệu localStorage được hai tab cùng chỉnh sửa, bạn sẽ xử lý storage event, phiên bản bản ghi và thay đổi từ chính tab hiện tại như thế nào?
Với utility đồng bộ trạng thái giữa nhiều tab bằng BroadcastChannel, bạn sẽ thiết kế message schema, chống vòng echo và cleanup lúc đóng màn hình như thế nào?
Nếu dữ liệu đăng nhập có cookie HttpOnly, bạn sẽ phân biệt thông tin JavaScript đọc được với cơ chế browser tự gửi cookie và kiểm chứng không lộ token như thế nào?
Khi một app lưu bản nháp nhạy cảm trong trình duyệt, bạn sẽ đánh giá nguy cơ XSS, thời hạn giữ dữ liệu và quy tắc xóa khi người dùng đăng xuất như thế nào?
Với IndexedDB chứa hàng nghìn bản ghi, bạn sẽ thiết kế key và index để tra cứu theo ngày, đồng thời kiểm tra trùng khóa và lỗi transaction như thế nào?
Nếu cần nâng schema IndexedDB giữa hai phiên bản, bạn sẽ viết bước migration và kiểm thử trình duyệt đã mở nhiều tab ngăn nâng cấp như thế nào?
Khi một utility IndexedDB dùng Promise bọc các request, bạn sẽ xử lý transaction hoàn tất, abort và tình huống transaction bị đóng trước thao tác async tiếp theo như thế nào?
Với tính năng xóa dữ liệu cache người dùng, bạn sẽ quyết định xóa ở localStorage, IndexedDB và CacheStorage những phạm vi nào để không ảnh hưởng dữ liệu khác như thế nào?
Nếu browser báo QuotaExceededError khi ghi dữ liệu offline, bạn sẽ xác định chính sách thu gọn, dữ liệu ưu tiên và phản hồi cho người dùng như thế nào?
Khi dùng CacheStorage để lưu phản hồi API, bạn sẽ thiết kế cache key theo tài khoản, phiên bản và yêu cầu xác thực để tránh đọc nhầm dữ liệu riêng tư như thế nào?
Với chiến lược stale-while-revalidate cho nội dung công khai, bạn sẽ quy định lúc trả cache cũ, làm mới nền và kiểm chứng hành vi khi server trả lỗi như thế nào?
Nếu trang cần hoạt động khi mất mạng, bạn sẽ xác định các đường dẫn và tài nguyên phải có trước, rồi kiểm thử cold start offline khác warm start như thế nào?
Khi ứng dụng dùng Service Worker để cache tài nguyên, bạn sẽ thiết kế cài đặt, kích hoạt và chiến lược dọn cache cũ mà không phá các tab đang mở như thế nào?
Nếu một Service Worker mới thay đổi định dạng dữ liệu lưu offline, bạn sẽ phối hợp phiên bản asset với migration để trang cũ và worker mới không đọc sai dữ liệu như thế nào?
Với thao tác gửi form khi offline, bạn sẽ thiết kế hàng đợi bền vững, idempotency key và kết quả đồng bộ lại khi mạng trở về như thế nào?
Nếu hai thiết bị cùng sửa một ghi chú khi offline, bạn sẽ xác định conflict policy, trường version và thông báo cho người dùng khi đồng bộ lại như thế nào?
Khi navigator.onLine báo có mạng nhưng API không phản hồi, bạn sẽ đánh giá tình trạng kết nối thực tế bằng phép thử có timeout và tránh poll quá mức như thế nào?
Với tính năng tải trước nội dung đọc ngoại tuyến, bạn sẽ cân nhắc dung lượng cache, khả năng bị eviction và cách hiển thị nội dung chưa tải xong như thế nào?
Nếu một app cần xóa bản ghi offline sau khi server xác nhận, bạn sẽ xử lý response mất giữa lúc server commit và client nhận để tránh gửi lặp như thế nào?
Khi người dùng chuyển tài khoản trên cùng trình duyệt, bạn sẽ kiểm tra việc tách hoặc xóa cache, queue offline và thông tin cũ giữa hai danh tính như thế nào?
Với thử nghiệm offline trong trình duyệt, bạn sẽ tạo kịch bản mất mạng giữa lúc upload hoặc submit và xác minh không tạo bản ghi nhân đôi sau reconnect như thế nào?
Khi nhận File từ input hoặc thao tác kéo thả, bạn sẽ kiểm tra tên, kích thước, MIME type và nội dung thực thay vì tin hoàn toàn metadata như thế nào?
Với chức năng xem trước ảnh người dùng chọn, bạn sẽ tạo object URL và xác định lúc revoke để không rò bộ nhớ mà ảnh vẫn hiển thị như thế nào?
Nếu cần đọc một file văn bản lớn, bạn sẽ so sánh FileReader, Blob.text và stream với tiêu chí bộ nhớ, encoding và khả năng hủy như thế nào?
Khi đọc tệp UTF-8 theo chunk, bạn sẽ dùng TextDecoder có chế độ stream như thế nào để không làm hỏng ký tự nhiều byte bị cắt ngang ranh giới như thế nào?
Với utility tạo file JSON tải xuống, bạn sẽ xác định Blob type, đặt tên file, thu hồi URL tạm và kiểm chứng nội dung sau khi tải như thế nào?
Nếu người dùng tải CSV được tạo từ dữ liệu nhập tự do, bạn sẽ xử lý dấu phân cách, BOM và công thức bảng tính nguy hiểm để kiểm chứng file mở an toàn như thế nào?
Khi cần đọc header một file nhị phân bằng ArrayBuffer và DataView, bạn sẽ kiểm tra endian, offset, độ dài và input bị cắt để tránh đọc vượt phạm vi như thế nào?
Với file có kích thước vượt khả năng giữ hoàn toàn trong RAM, bạn sẽ xây pipeline đọc từng phần và giới hạn buffer, tiến trình hủy và báo tiến độ như thế nào?
Nếu tính checksum của file lớn ở browser, bạn sẽ xác định cách đọc dữ liệu và đo chi phí CPU để cân nhắc sử dụng Web Worker mà không khóa giao diện như thế nào?
Khi một Web Worker xử lý file nhận ArrayBuffer qua postMessage, bạn sẽ quyết định sao chép hay chuyển quyền sở hữu buffer và kiểm tra trạng thái sau transfer như thế nào?
Với chức năng kéo thả nhiều file, bạn sẽ xử lý file trùng tên, giới hạn tổng kích thước, sắp xếp theo ý người dùng và các loại file không được hỗ trợ như thế nào?
Nếu muốn cho người dùng lưu nội dung qua File System Access API, bạn sẽ thiết kế fallback, xin quyền phù hợp và xử lý trường hợp browser không hỗ trợ như thế nào?
Khi một API upload cần chia file thành các phần để retry, bạn sẽ quản lý index, checksum, trạng thái đã gửi và xử lý phần cuối có kích thước nhỏ hơn như thế nào?
Với tiện ích phát hiện định dạng file từ byte đầu, bạn sẽ xác định giới hạn magic bytes và trường hợp định dạng có thể giả mạo hoặc lồng ghép như thế nào?
Nếu đọc file do bên ngoài cung cấp có thể gây giải nén quá lớn, bạn sẽ đặt hạn mức thời gian, dung lượng và số phần tử trước khi parse như thế nào?
Khi xây hàm đọc một tệp JSON lớn từ người dùng, bạn sẽ quy định schema đầu vào, lỗi parse dễ hiểu và vị trí thông tin không được phép xuất ra log như thế nào?
Với một utility dùng chung ở browser và Node.js, bạn sẽ tách phụ thuộc DOM và File API, lựa chọn input chuẩn và tạo bộ test chạy cả hai môi trường như thế nào?
Nếu một recipe phụ thuộc API browser mới, bạn sẽ kiểm tra feature detection, quyền truy cập và hành vi fallback để cùng một mẫu không hỏng trên browser cũ như thế nào?
Khi tài liệu hóa utility tái sử dụng, bạn sẽ nêu ví dụ đầu vào, kết quả quan sát, tác dụng phụ, kiểu lỗi và ít nhất một test trường hợp biên như thế nào?
Với một thư viện recipes có cả hàm thuần và hàm đụng DOM hoặc mạng, bạn sẽ chọn ranh giới module và cách mock phụ thuộc để unit test không bị flaky như thế nào?
Khi chuẩn bị phát hành bộ tiện ích JavaScript thuần, bạn sẽ kiểm tra tree shaking, môi trường ESM, khả năng tương thích và regression test cho các recipe hiện có như thế nào?
