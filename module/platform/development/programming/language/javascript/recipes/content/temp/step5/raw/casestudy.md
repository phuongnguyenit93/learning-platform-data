Ứng dụng nhập đơn từ hai API có ID đôi khi là số, đôi khi là chuỗi; cùng một đơn hiển thị hai lần, cần xác định quy tắc nhận diện và kiểm chứng với ID bằng 0.
Báo cáo doanh thu nhận các giá trị amount âm, null, bằng 0 và không có trường; tổng tiền lệch sổ kế toán, cần định nghĩa đầu vào hợp lệ và các trường hợp biên.
Trang thống kê nhóm giao dịch theo tháng và chi nhánh, nhưng tháng không có dữ liệu bị mất khỏi biểu đồ; cần xác định kết quả với các tổ hợp không phát sinh.
Danh sách sản phẩm sort theo giá, rồi tên, nhưng nhiều mặt hàng đồng giá đổi thứ tự khi tải lại; cần định nghĩa tiêu chí phá hòa và dữ liệu kiểm thử.
Một tiện ích lấy năm đơn lớn nhất đã sort trực tiếp mảng nguồn, khiến màn hình khác đổi thứ tự; cần đánh giá yêu cầu bất biến và phép kiểm tra side effect.
Một màn hình so sánh hai tập quyền có phần tử trùng và thứ tự bất kỳ; cần tạo danh sách quyền thêm, bỏ và giữ nguyên, kể cả khi một tập rỗng.
Bộ lọc theo giá và trạng thái bỏ sót sản phẩm có giá 0 do kiểm tra giá trị truthy; cần xác định quy tắc phân biệt giá trị hợp lệ với trường vắng mặt.
Tiện ích phân trang mảng 103 phần tử theo kích cỡ 20 nhưng trang cuối mất dữ liệu; cần định nghĩa hành vi với page âm, vượt cuối và size bằng 0.
Một danh mục dạng cây có nút không có children, node mồ côi và liên kết vòng; cần xác định hợp đồng chuyển thành đường dẫn lá và cách báo cấu trúc sai.
Một bảng tra cứu dùng tên khách làm key của object, có tên trùng với thuộc tính kế thừa; cần xác định khả năng xung đột khóa và kiểm chứng dữ liệu.
Ứng dụng bỏ bản ghi trùng bằng khóa ghép tenantId và invoiceId; hai cặp ID khác nhau tạo cùng chuỗi ghép, cần xác định cách định danh không mơ hồ.
Tiện ích tìm phần tử đầu tiên trả index 0 nhưng caller coi là không tìm thấy; cần định nghĩa kết quả khi khớp đầu mảng và khi không có phần tử.
Biểu đồ nhận các điểm đo không theo thứ tự và có timestamp trùng; cần xác định kết quả sắp xếp, xử lý bản ghi trùng và so sánh với dữ liệu gốc.
Chương trình merge hồ sơ từ hai nguồn với bản cập nhật thiếu một số field; cần xác định điều kiện ghi đè mà không xóa dữ liệu vẫn còn giá trị.
Một cấu hình lồng nhiều tầng được clone nông; thay đổi danh sách con vô tình sửa cache nguồn, cần định nghĩa độ sâu sao chép và phép kiểm tra bất biến.
Một hàm tính trung bình gặp tập rỗng và score không phải số, UI hiển thị NaN; cần xác định miền dữ liệu hợp lệ và trường hợp cần trả lỗi.
Ứng dụng join bảng giao dịch và sản phẩm theo productId, nhưng một số khóa không tồn tại hoặc trùng; cần xác định kết quả và cách ghi nhận quan hệ lỗi.
Tiện ích chọn bản ghi mới nhất theo updatedAt gặp chuỗi ngày không hợp lệ; cần xác định quy tắc bỏ qua, phá hòa và thứ tự đầu ra có thể kiểm chứng.
Bộ xử lý dựng cây theo parentId từ mảng phẳng, nhưng có vòng lặp cha-con và root trùng; cần nhận diện dữ liệu hỏng mà không chạy đệ quy vô hạn.
Một báo cáo làm tròn từng dòng tiền trước khi tính tổng và lệch với việc làm tròn tổng; cần định nghĩa quy tắc rounding và phép đối chiếu với số sát ranh.
Một ô nhập giới hạn 50 ký tự nhưng emoji nối và dấu Unicode bị cắt làm đôi; cần xác định đơn vị ký tự hiển thị và cách kiểm thử độ dài thực.
Hai tên tiếng Việt nhìn giống nhau nhưng một chuỗi dùng dấu tổ hợp, phép so trùng trả sai; cần xác định chuẩn Unicode normalization cho dữ liệu.
Tính năng tìm kiếm không dấu phải highlight vị trí đúng trong chuỗi gốc có dấu; cần xác định ánh xạ vị trí sau khi chuẩn hóa và thử với ký tự ghép.
Tiện ích tạo slug từ tiêu đề có emoji, dấu và khoảng trắng liên tiếp, nhiều tiêu đề thành cùng slug; cần định nghĩa kết quả và cách phát hiện đụng.
Bộ tìm hashtag dùng regex nhưng không nhận tag đứng cạnh dấu câu hoặc ký tự Unicode; cần xác định tập ký tự và ví dụ biên để kiểm chứng.
Trình soạn thảo làm sạch text bằng cách xóa mọi khoảng trắng, làm mất xuống dòng của ghi chú; cần định nghĩa ký tự được loại và được giữ.
Trang bình luận chèn văn bản người dùng bằng innerHTML rồi thực thi thẻ HTML lạ; cần xác định kết quả hiển thị văn bản an toàn và phép thử bảo mật.
Tiện ích thay placeholder trong email gặp nội dung có dấu đô la và backslash, kết quả bị biến đổi; cần xác định hợp đồng thay thế nguyên văn.
Một bộ đọc CSV tách các cột theo dấu phẩy đơn giản, gặp ô chứa dấu nháy và xuống dòng thì lệch cột; cần xác định quy tắc escape và round-trip.
Một form từ chối chuỗi trống nhưng chấp nhận chuỗi chỉ có khoảng trắng Unicode; cần xác định tập whitespace và tiêu chí dữ liệu hợp lệ.
Ứng dụng định dạng tiền theo locale của thiết bị, snapshot test khác nhau giữa máy dev và CI; cần xác định cấu hình locale và kết quả kiểm tra.
Trang sort tên theo localeCompare cho thứ tự khác giữa các runtime; cần xác định locale cụ thể, options và phần kết quả được bảo đảm.
Người dùng tìm chuỗi chứa dấu sao và dấu ngoặc nhưng ứng dụng tạo RegExp trực tiếp khiến pattern đổi nghĩa; cần phân biệt tìm nguyên văn và biểu thức.
Tiện ích rút gọn đoạn văn thêm dấu ba chấm nhưng cắt giữa cụm emoji và xuống dòng; cần xác định giới hạn hiển thị và trường hợp đặc biệt.
Một URL tìm kiếm được ghép thủ công từ dấu & và # trong tên sản phẩm, server nhận sai tham số; cần xác định encoding và thử round-trip qua URL.
Query string chứa cùng một key nhiều lần nhưng bước chuyển thành object chỉ giữ giá trị cuối; cần xác định hợp đồng giữ đa giá trị và thứ tự.
Form số điện thoại quốc tế xóa mọi ký tự không phải chữ số, làm mất dấu cộng và số 0 đầu; cần xác định quy tắc làm sạch theo miền dữ liệu.
Ứng dụng nhập ngày sinh YYYY-MM-DD nhưng chuyển qua Date rồi serialize làm lùi một ngày ở múi giờ âm; cần phân biệt ngày lịch và thời điểm.
Lịch sự kiện lưu timestamp UTC, khách ở hai múi giờ nhìn thấy ngày khác nhau; cần xác định kết quả mong đợi cho sự kiện sát nửa đêm.
Tiện ích cộng một tháng vào ngày 31 bị tràn sang tháng kế, khiến hạn thanh toán sai; cần xác định chính sách với ngày không tồn tại trong tháng đích.
Người dùng đặt nhắc việc lúc 02:30 trong ngày chuyển sang giờ mùa hè; mốc thời gian không tồn tại, cần định nghĩa cách xử lý và thông báo.
Ca làm việc đi qua lúc đồng hồ lùi một giờ, hiệu giờ địa phương không phải thời lượng thực; cần phân biệt elapsed time với wall-clock.
Lịch hẹn thêm năm ngày làm việc nhưng có cuối tuần và ngày lễ của nhiều quốc gia; cần xác định lịch nguồn và kết quả với ngày bắt đầu cuối tuần.
Báo cáo nhóm giao dịch theo ngày trong múi giờ khách, nhưng server dùng timezone hệ điều hành; cần xác định biên ngày và cách kiểm tra lệch vùng.
Đồng hồ đếm ngược dùng setInterval giảm số giây, khi tab chạy nền số đếm chậm hơn thực tế; cần xác định mốc thời gian dùng cho kết quả.
API nhận timestamp ISO không có offset và hai browser diễn giải không giống nhau; cần định nghĩa format chấp nhận và cách báo đầu vào mơ hồ.
Hàm sắp xếp các mốc ngày nhận null và chuỗi sai định dạng, comparator trả NaN; cần xác định cách phân loại và xử lý dữ liệu không hợp lệ.
Báo cáo lọc giao dịch đến hết ngày cuối nhưng mất bản ghi ngay trước nửa đêm; cần xác định khoảng thời gian inclusive và exclusive.
Trang hiển thị thời gian tương đối theo nhiều locale nhưng nhãn sai ở ngưỡng ngày; cần xác định phép làm tròn đơn vị và đầu ra cần kiểm chứng.
Người dùng đặt lịch cố định theo giờ địa phương, sau khi đổi múi giờ ứng dụng chạy sai; cần phân biệt thời điểm tuyệt đối và lịch theo địa phương.
Hàm tính số ngày giữa hai ngày lịch bằng mili giây chia 24 giờ bị lệch quanh DST; cần xác định khái niệm ngày lịch và bộ test.
Biểu mẫu nhận 29/02 của năm không nhuận, Date tự chuẩn hóa sang tháng sau; cần xác định điều kiện kiểm tra đầu vào trước khi lưu.
Tiện ích định dạng giá bằng Intl.NumberFormat nhận amount null và currency không hợp lệ, UI hiện giá sai; cần xác định lỗi và giá trị đầu ra.
Một utility áp dụng default bằng toán tử || khiến các giá trị 0, false và chuỗi rỗng hợp lệ bị thay; cần xác định ngữ nghĩa của dữ liệu thiếu.
Hàm clone object bằng JSON stringify/parse làm mất Date, Map và Set, nhưng màn hình vẫn dùng kết quả; cần xác định tập kiểu bắt buộc bảo toàn.
Hàm deep equality gặp object tự tham chiếu và tập Map/Set, đệ quy không dừng; cần xác định miền dữ liệu và cách kiểm thử chu trình.
Tiện ích merge cấu hình có array, object và null; giá trị từ người dùng xóa nhầm dữ liệu mặc định, cần định nghĩa chính sách merge cho từng kiểu.
Utility lấy giá trị theo path profile.address.city không phân biệt trường thiếu và trường có undefined; cần định nghĩa kết quả quan sát được.
Memoization dùng JSON.stringify làm cache key nên object tương đương khác thứ tự property bị cache miss; cần xác định khả năng ổn định khóa.
Bộ nhớ cache của tiện ích tính phí vận chuyển không có giới hạn, số entry tăng theo thời gian; cần xác định thời hạn, kích cỡ và chỉ số đo.
Hàm debounce của input được tạo lại sau mỗi lần render, API vẫn gọi theo từng phím; cần xác định thời gian sống của wrapper và tình huống gõ nhanh.
Nút lưu dùng throttle 500 ms nhưng người dùng giữ Enter vẫn tạo request trùng khi request trước chưa xong; cần xác định hợp đồng ngăn thao tác.
Utility once đánh dấu hoàn thành ngay cả khi lần khởi tạo đầu ném exception, các lần thử sau không chạy; cần xác định chính sách sau thất bại.
Một wrapper retry làm mất this và tham số ban đầu của method, khiến hàm khác hành vi khi bọc; cần xác định giao diện và phép kiểm tra.
Chuỗi hàm compose đồng bộ chứa một bước trả Promise, hàm sau nhận sai dữ liệu; cần xác định giao thức sync/async và thứ tự kết quả.
Một predicate được dựng từ cấu hình lọc có operator chưa hỗ trợ, hệ thống vô tình cho qua mọi record; cần xác định lỗi cấu hình và kết quả an toàn.
Tiện ích phân trang mảng nhận số trang âm, size thập phân và trang vượt cuối; cần xác định ranh giới, thông báo lỗi và phép kiểm chứng.
Hàm tạo ID tạm bằng Math.random bị trùng trong đợt import lớn; cần xác định mức duy nhất cần bảo đảm và kiểm tra nguy cơ xung đột.
Ứng dụng gọi ba API bằng Promise.all, một nguồn lỗi làm mất hai kết quả thành công; cần định nghĩa cách hiển thị kết quả một phần.
Dashboard dùng Promise.allSettled để tải nhiều widget, một widget timeout nhưng những cái khác sẵn sàng; cần xác định trạng thái từng phần.
Ứng dụng gọi 500 fetch đồng thời khiến server trả 429; cần xác định giới hạn concurrency và kiểm chứng bằng số request đang chạy.
Ô tìm kiếm gửi request mỗi lần đổi query, response cũ về sau response mới và ghi đè dữ liệu; cần xác định phiên bản kết quả hiện thời.
Người dùng chuyển trang trong lúc fetch đang chạy nhưng request vẫn tiếp tục; cần xác định vòng đời AbortController và trạng thái sau hủy.
Hàm timeout sử dụng Promise.race để trả lỗi nhưng request nền không bị hủy; cần phân biệt timeout quan sát với cancellation thực tế.
HTTP client tự retry POST thanh toán khi mất mạng, giao dịch có thể đã được xử lý và bị tạo trùng; cần xác định ngữ nghĩa request lặp.
Sự cố downstream khiến toàn bộ client retry cùng thời điểm, gây retry storm; cần xác định exponential backoff và jitter để kiểm chứng.
Danh sách vô hạn gửi hai request cùng cursor vì người dùng cuộn nhanh, dữ liệu bị trùng; cần xác định trạng thái tải và phép dedup.
Fetch nhận status 404 với body JSON nhưng client chỉ parse JSON rồi coi thành công; cần xác định phân loại lỗi HTTP trước khi xử lý dữ liệu.
API trả HTTP 204 không có body, code luôn gọi response.json và nhận parse error; cần xác định hợp đồng phản hồi rỗng.
Gateway đôi lúc trả trang HTML thay vì JSON khi lỗi, frontend parse thất bại và che nguyên nhân; cần xác định kiểm tra Content-Type.
Form upload tạo FormData chứa Blob nhưng tự đặt Content-Type không có boundary, server không đọc được; cần xác định cấu trúc request.
Chức năng lưu nháp gửi nhiều PUT, response từ bản cũ đến muộn và đè trạng thái mới; cần xác định version và điều kiện chấp nhận.
Widget polling trạng thái job tiếp tục chạy sau khi component bị hủy; cần xác định thời điểm dừng, cleanup và trạng thái hoàn tất.
Nhiều request đồng thời chờ refresh token, nếu refresh thất bại toàn bộ hàng đợi treo; cần xác định lan truyền lỗi và giới hạn chờ.
Các component cùng tải một endpoint lúc mở trang tạo nhiều fetch trùng; cần xác định khả năng cache Promise và hành vi khi lần đầu lỗi.
Widget muốn trả cache còn hạn hoặc stale data khi offline; cần xác định thời gian sống dữ liệu và dấu hiệu trạng thái mà người dùng thấy.
Một pipeline phải tạo bản ghi cha trước khi gửi các API tạo con, nhưng network trả response khác thứ tự; cần xác định phụ thuộc xử lý.
Ứng dụng đọc NDJSON theo chunk mạng, mỗi record bị cắt giữa các chunk nên parser lỗi; cần xác định ranh giới record và hiển thị dần.
Async generator tải từng batch, sau khi người dùng cancel socket vẫn mở; cần xác định hợp đồng dừng và dọn tài nguyên.
WebSocket reconnect phát lại message cũ, bảng thông báo có dòng trùng; cần xác định event ID và ngữ nghĩa xử lý lặp.
Client API ghi Authorization header vào log khi gặp lỗi, thông tin đăng nhập bị lộ; cần xác định redaction và kiểm chứng log đầu ra.
Nút retry bị nhấn liên tục tạo nhiều request chưa xong, response cũ cập nhật state; cần xác định khả năng bấm lại và xử lý kết quả muộn.
Tiện ích gọi nhiều thao tác async nhận AbortSignal, nhưng timer callback vẫn chạy sau abort; cần xác định ownership và cleanup.
Bảng có nghìn nút xóa được tạo động, mỗi lần render thêm listener làm một click chạy hai lần; cần xác định event delegation và ID hàng.
Modal không đóng bằng Escape và focus mất khi đóng; cần xác định thao tác keyboard, vị trí focus và tình trạng dữ liệu chưa lưu.
Tab panel thay nội dung nhưng giữ focus ở tab bị ẩn; cần xác định trạng thái ARIA và phép kiểm tra điều hướng bàn phím.
Combobox lọc option theo text, index mục đang chọn trở nên vượt ngoài kết quả mới; cần xác định hành vi khi danh sách trống.
Popup đóng khi click bên ngoài, nhưng click nút trong popup kích hoạt cả handler cha; cần phân tích bubbling của event.
Bộ lọc cập nhật hàng trăm DOM node từng mục khiến giao diện giật; cần xác định reflow, repaints và thời điểm hiển thị.
MutationObserver theo dõi node mới nhưng callback tự sửa DOM làm vòng lặp vô hạn; cần xác định điều kiện bỏ qua và disconnect.
Gallery lazy-load ảnh gần viewport, cuộn nhanh khiến nhiều ảnh không cần vẫn được tải; cần xác định ngưỡng và hủy tác vụ.
Sticky header dùng scroll listener cập nhật style liên tục làm giảm FPS; cần xác định tần suất tối đa và cách kiểm chứng frame time.
Nút sao chép bằng Clipboard API chạy ở localhost nhưng thất bại trên trang không bảo mật; cần xác định điều kiện hỗ trợ và fallback.
Tooltip dùng innerHTML với dữ liệu từ data attribute chưa tin cậy; cần xác định kết quả text mong đợi và phép thử ngăn thực thi mã.
Vùng drop file có nhiều node lồng nhau, một thao tác drop được xử lý hai lần; cần xác định đường truyền event và biên vùng nhận.
Form thay subtree bằng innerHTML làm mất listener của các input mới; cần xác định cách đăng ký sự kiện và hành vi sau render lại.
Thông báo thành công chỉ đổi màu, screen reader không nhận biết; cần xác định cách công bố trạng thái accessibility và kiểm thử.
Ô tìm kiếm có nút clear xóa input nhưng danh sách kết quả không reset; cần xác định nguồn dữ liệu và sự kiện cập nhật.
Bảng cho chọn nhiều hàng, sau sort class selected bị gắn sai record; cần xác định khóa ổn định và đồng bộ DOM với state.
Form email sử dụng cả required HTML và validator riêng, tạo hai thông báo khác nhau; cần xác định trình tự validation.
Form có tuổi bằng 0 và opt-in bằng false, cả hai bị coi là thiếu; cần xác định cách phân biệt giá trị falsy với vắng dữ liệu.
Form vé có ngày về phụ thuộc ngày đi; khi đổi ngày đi lỗi trên ngày về không được tính lại, cần xác định validation liên trường.
Form kiểm tra username qua API, response cũ hợp lệ nhưng user đã sửa username trước submit; cần xác định dữ liệu nào đã xác minh.
Form chọn nhiều file nhưng chỉ kiểm tra tổng dung lượng, file bị cấm vẫn qua; cần xác định validation từng file và trường hợp rỗng.
Nút submit bị disabled trong lúc xử lý, request lỗi nhưng nút không bật lại; cần xác định state sau success, failure và cancel.
Form tự lưu sau debounce nhưng người dùng rời trang khi timer chưa chạy; cần xác định trạng thái nháp chưa lưu và cảnh báo.
Nhiều checkbox cùng name được chuyển từ FormData sang object đơn trị khiến mất lựa chọn; cần định nghĩa kết quả khi chọn nhiều hoặc không chọn.
Input tiền theo locale dùng dấu phẩy thập phân nhưng parser trả NaN; cần tách biểu diễn UI với giá trị số nghiệp vụ.
Form nhiều bước lưu state cục bộ từng bước, người dùng quay lại thì dữ liệu mất; cần xác định nguồn state xuyên quy trình.
Input password đổi type khi hiện mật khẩu làm con trỏ nhảy vị trí; cần xác định hành vi focus và selection mong đợi.
Trang có hai form, nhấn Enter trong input làm submit nhầm form; cần xác định liên kết control và test bàn phím.
Form địa chỉ tự điền từ API, response đến sau khi user sửa tay làm ghi đè; cần xác định quyền ưu tiên dữ liệu mới.
API PATCH nhận FormData, nhưng serialize bỏ field null vốn là yêu cầu xóa thuộc tính; cần phân biệt thiếu field với null.
Form xác nhận xóa yêu cầu gõ tên tài nguyên, khoảng trắng thừa làm so sánh sai; cần xác định chính sách chuẩn hóa.
Ứng dụng lưu theme trong localStorage nhưng storage bị chặn trong chế độ riêng tư; cần xác định fallback và trạng thái giao diện.
Form lưu nháp có thông tin cá nhân trong localStorage và còn nguyên sau logout; cần xác định thời điểm xóa và bảo mật dữ liệu.
Hai tab đồng bộ state bằng storage event nhưng tab ghi không nhận chính event của nó; cần xác định cập nhật nội bộ và liên tab.
Cấu hình lưu localStorage có schema cũ thiếu trường sau deploy, màn hình không mở; cần xác định migration và default hợp lệ.
Danh sách yêu thích lưu localStorage vượt hạn mức gây QuotaExceededError; cần xác định ứng xử và ưu tiên dữ liệu cần giữ.
IndexedDB nâng schema nhưng một tab cũ giữ connection, phiên mới bị blocked; cần xác định giao tiếp giữa các tab.
Truy vấn hóa đơn offline theo customerId quét toàn bộ IndexedDB object store, tốc độ giảm theo dữ liệu; cần xác định index.
Ứng dụng queue thao tác tạo đơn khi offline và gửi lại sau refresh làm đơn trùng; cần xác định ID idempotency và trạng thái đồng bộ.
Một tab offline sửa record đã thay đổi trên server, khi online ghi đè bản mới; cần xác định chính sách giải quyết xung đột.
Service worker giữ cache JavaScript cũ sau deploy, bản offline gọi API mới và lỗi; cần xác định phiên bản cache và quy trình cập nhật.
Trang offline cache danh mục nhưng vô tình lưu response chứa hồ sơ cá nhân; sau logout dữ liệu vẫn hiển thị, cần xác định ranh giới riêng tư.
Cache Storage được dùng lưu response API bất kể loại dữ liệu, trong đó có thông tin nhạy cảm; cần xác định chính sách lưu và xóa.
Ứng dụng muốn dùng background sync khi có mạng nhưng browser không hỗ trợ; cần xác định cơ chế fallback và trạng thái chờ gửi.
Tiện ích lưu nháp với TTL bảy ngày, đồng hồ thiết bị bị chỉnh lùi khiến bản quá hạn còn sống; cần xác định chính sách expiration.
Ứng dụng kết hợp memory state, localStorage và IndexedDB, xóa dữ liệu website vẫn thấy bản ghi cũ; cần xác định nguồn sự thật.
FileReader đọc file ảnh, user đổi file trong lúc file trước chưa xong, preview cũ xuất hiện; cần xác định thứ tự và cancellation.
Ứng dụng đọc CSV 300 MB bằng File.text rồi split một lần, browser treo; cần xác định xử lý theo chunk và giới hạn RAM.
Công cụ xuất CSV chứa dấu nháy, dấu phẩy và xuống dòng trong ô, mở bằng spreadsheet bị lệch; cần xác định escape và round-trip.
Tệp xuất được tạo bằng URL.createObjectURL nhiều lần nhưng không revoke, bộ nhớ tăng; cần xác định lifetime của Blob URL.
Tiện ích tải JSON với tên file có dấu tiếng Việt và dấu cách, browser lưu tên sai; cần xác định encode tên và kiểm tra.
Form upload file dùng fetch báo 100% khi gửi xong dữ liệu nhưng server vẫn xử lý; cần định nghĩa trạng thái progress quan sát.
Client chỉ kiểm tra đuôi file .png, nhưng người dùng đổi tên file bất kỳ thành .png; cần xác định độ tin cậy của MIME và bytes.
Trình đọc file có BOM và byte UTF-8 không hợp lệ, text hiển thị ký tự thay thế; cần xác định chính sách decode và báo lỗi.
Web Worker xử lý mảng lớn nhưng postMessage copy object rất lâu và làm UI vẫn đơ; cần đo chi phí truyền dữ liệu.
Worker transfer ArrayBuffer sang main thread rồi tiếp tục đọc buffer đã detach; cần xác định quyền sở hữu sau transfer.
Ứng dụng xử lý ảnh bằng OffscreenCanvas nhưng browser mục tiêu không hỗ trợ; cần xác định capability detection và fallback.
Tiện ích tải nhiều file để tạo ZIP, một file lỗi nhưng gói vẫn báo thành công; cần xác định hợp đồng kết quả toàn phần hoặc một phần.
CSV có ô bắt đầu bằng dấu bằng, khi mở bảng tính bị hiểu như công thức; cần xác định chính sách xuất dữ liệu không tin cậy.
Ứng dụng đọc nhiều file async, callback hoàn tất không theo thứ tự người dùng chọn; cần xác định thứ tự và xử lý file trùng tên.
Thư viện recipe chạy cả browser và Node.js nhưng dùng DOM và localStorage ở import time; test server lỗi, cần xác định ranh giới môi trường.
Utility dùng chung giữa nhiều widget sửa object đầu vào làm lỗi phụ thuộc thứ tự render; cần xác định hợp đồng bất biến và hồi quy.
Một tối ưu mảng nhanh với 10 phần tử nhưng tăng allocation với 100.000 phần tử; cần thiết kế benchmark có dữ liệu đại diện.
Recipe fetch dùng chung bỏ qua AbortSignal, khi chuyển trang request vẫn ghi vào UI cũ; cần kiểm chứng cancellation xuyên các lớp.
Thư viện utility đổi từ lỗi có cấu trúc sang null làm caller không phân biệt được tình huống; cần xác định hợp đồng tương thích.
Test Unicode, locale và timezone chỉ chạy trên một máy, production ở khu vực khác sai ngày; cần xác định ma trận kiểm chứng đa môi trường.
Ứng dụng offline ghi file và metadata ở hai bước, tab đóng giữa chừng gây trạng thái nửa hoàn tất; cần xác định phục hồi từng bước.
Importer CSV làm sạch rồi gửi API, lỗi ở record thứ 800 làm mất báo cáo các record đã thành công; cần định nghĩa kết quả từng record.
Nhóm tái sử dụng các recipe DOM, storage, data và async giữa nhiều sản phẩm; cần xác định input, output, ca biên và cleanup phải kiểm chứng.
