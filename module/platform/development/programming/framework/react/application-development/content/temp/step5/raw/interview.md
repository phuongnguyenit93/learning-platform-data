Khi bắt đầu một ứng dụng React có nhiều tính năng độc lập, bạn sẽ phân chia thư mục theo feature và xác định ranh giới giữa component, hook và service như thế nào để dễ bảo trì?
Một màn thương mại điện tử có danh sách, bộ lọc và giỏ hàng; bạn sẽ xác định thành phần nào sở hữu trạng thái và thành phần nào chỉ nhận props như thế nào?
Bạn sẽ giải thích sự khác nhau giữa React element, component và DOM node khi phân tích việc một giao diện được dựng lại ra sao?
Khi component cha render lại do bộ lọc thay đổi, bạn sẽ xác định phần nào của cây component thực sự cần cập nhật và cách kiểm chứng điều đó như thế nào?
Một danh sách sản phẩm bị sắp xếp lại làm giá trị nhập trong từng hàng chuyển sang sản phẩm khác; bạn sẽ chẩn đoán vấn đề về key và định danh như thế nào?
Khi một component được tái sử dụng cho nhiều màn có cùng cấu trúc nhưng nội dung khác nhau, bạn sẽ quyết định giữa cấu hình qua props và tách thành nhiều component riêng như thế nào?
Một thẻ sản phẩm nhận hàng chục props không liên quan rồi truyền qua nhiều tầng; bạn sẽ tổ chức component composition để giảm prop drilling mà không đưa toàn bộ dữ liệu vào Context ra sao?
Bạn sẽ thiết kế giao diện component dùng children và các vùng nội dung linh hoạt thế nào để cùng một dialog có thể phục vụ xác nhận xóa và chỉnh sửa hồ sơ?
Trong một hệ thống thiết kế, bạn sẽ phân biệt component trình bày với component gắn nghiệp vụ và tránh biến mọi thành phần giao diện thành lớp trừu tượng quá phức tạp ra sao?
Một trang có nhiều biến thể thẻ thống kê nhưng mỗi biến thể tự sao chép layout; bạn sẽ tìm ranh giới tái sử dụng mà vẫn giữ tính rõ ràng của mã như thế nào?
Một component thực hiện yêu cầu mạng ngay trong render; bạn sẽ phân biệt công việc thuần khi render với side effect cần đặt ở event handler hoặc effect ra sao?
Một component tính tổng tiền bằng cách sửa trực tiếp mảng props nhận từ cha; bạn sẽ xác định rủi ro của việc thay đổi dữ liệu đầu vào trong render ra sao?
Khi cập nhật một danh sách trong state, bạn sẽ áp dụng nguyên tắc bất biến và sử dụng ID ổn định để tránh sửa nhầm đối tượng như thế nào?
Một màn hình có nhiều state có thể tính được từ cùng dữ liệu nguồn, bạn sẽ quyết định phần nào nên tính trong render thay vì lưu thêm state độc lập ra sao?
Một ứng dụng phải hỗ trợ dark mode ở mọi route; bạn sẽ đặt trạng thái theme ở đâu và tách nó khỏi dữ liệu nghiệp vụ của từng màn như thế nào?
Khi dùng useState để tăng số lượng hai lần trong cùng một handler, bạn sẽ phân biệt cập nhật bằng giá trị cũ với hàm cập nhật dựa trên state trước đó ra sao?
Một ô tìm kiếm có giá trị hiển thị chậm hơn thao tác gõ vì dùng state ở nhiều nơi; bạn sẽ xác định nguồn dữ liệu duy nhất và cách đồng bộ đầu vào ra sao?
Bạn sẽ quyết định khi nào dùng useReducer thay vì nhiều useState cho một luồng form có các bước, lỗi validation và trạng thái submit như thế nào?
Một reducer cho phép chuyển từ đang xử lý sang hoàn tất hoặc hủy; bạn sẽ thiết kế action và bất biến trạng thái để không nhận các chuyển trạng thái trái quy tắc ra sao?
Một component nhận props initialValue và khởi tạo state, nhưng props đổi mà nội dung không đổi; bạn sẽ phân tích đó là dữ liệu khởi tạo hay trạng thái phải được điều khiển từ cha như thế nào?
Khi cần đặt lại toàn bộ state của một form sau khi chuyển sang hồ sơ khác, bạn sẽ so sánh reset có chủ đích với việc thay đổi key của component ra sao?
Một ứng dụng dùng Context chứa cả người dùng, giỏ hàng và cấu hình; mọi ô sản phẩm đều render lại khi theme đổi, bạn sẽ phân tích điểm phân tách Context thế nào?
Bạn sẽ lựa chọn Context, Redux hoặc một thư viện store nhỏ theo phạm vi chia sẻ, tần suất cập nhật và nhu cầu quan sát lịch sử trạng thái ra sao?
Một chức năng lưu lựa chọn sản phẩm trong store nhưng cũng giữ bản sao ở state của từng route; bạn sẽ xử lý hiện tượng hai nguồn dữ liệu lệch nhau như thế nào?
Khi một tính năng có draft form chưa lưu và bản dữ liệu đã xác nhận trên server, bạn sẽ đặt mỗi loại trạng thái vào đâu để tránh ghi đè thay đổi người dùng ra sao?
Một event handler giữ giá trị state cũ trong callback chạy sau một khoảng chờ; bạn sẽ chẩn đoán stale closure và lựa chọn cách đọc giá trị mới nhất như thế nào?
Bạn sẽ phân biệt useRef với useState khi cần giữ tham chiếu tới phần tử DOM, ID timer hoặc số liệu phải hiển thị lại trên giao diện ra sao?
Một màn mở nhiều timer sau mỗi lần điều hướng và tiếp tục cập nhật sau khi bị tháo khỏi cây, bạn sẽ tổ chức cleanup trong useEffect như thế nào?
Khi useEffect phụ thuộc một object được tạo mới mỗi lần render, bạn sẽ giải thích vì sao effect chạy lặp và cách ổn định phụ thuộc ra sao?
Một effect vừa đọc dữ liệu từ API vừa sửa state mà chính nó đang theo dõi, bạn sẽ điều tra vòng cập nhật lặp và chọn kiến trúc khác như thế nào?
Bạn sẽ phân biệt effect dùng để đồng bộ với hệ thống bên ngoài và phép tính dữ liệu dẫn xuất không cần effect bằng ví dụ từ một màn bộ lọc ra sao?
Khi React chạy StrictMode trong môi trường phát triển và effect setup/cleanup nhiều lần, bạn sẽ xác minh tài nguyên có được quản lý đúng mà không tắt kiểm tra như thế nào?
Một component đăng ký sự kiện resize trên window nhưng sau khi rời route vẫn hoạt động, bạn sẽ quản lý callback và cleanup để tránh rò rỉ như thế nào?
Khi cần gọi một API sau khi người dùng bấm Lưu, bạn sẽ so sánh việc gọi trong event handler với kích hoạt gián tiếp bằng một effect theo cờ trạng thái ra sao?
Một component có hook được gọi trong nhánh if dựa trên dữ liệu người dùng, bạn sẽ giải thích rủi ro vi phạm quy tắc gọi Hooks và cách cấu trúc lại như thế nào?
Bạn sẽ thiết kế một custom hook cho phân trang và bộ lọc thế nào để tái sử dụng logic mà không làm rò state giữa các instance khác nhau của màn?
Một hook tùy chỉnh phải nhận callback từ component cha, bạn sẽ quản lý phụ thuộc và tính ổn định tham chiếu để không vô tình đăng ký lại listener ra sao?
Một component con chỉ cần chọn một sản phẩm từ danh sách lớn, bạn sẽ quyết định khi nào dùng React.memo, useMemo hoặc useCallback và cách đo hiệu quả thực tế ra sao?
Bạn sẽ xác định trường hợp memoization gây thêm chi phí hoặc làm mã khó hiểu mà không giảm render có ý nghĩa trong một ứng dụng React như thế nào?
Một ứng dụng sử dụng Suspense để hiển thị trạng thái chờ của vùng nội dung; bạn sẽ thiết kế boundary và fallback để không làm biến mất toàn bộ trang như thế nào?
Một lỗi render của widget biểu đồ làm cả trang biến mất; bạn sẽ đặt error boundary ở đâu và thiết kế giao diện phục hồi để giới hạn phạm vi lỗi ra sao?
Khi người dùng chuyển giữa hai hồ sơ, một yêu cầu dữ liệu cũ vẫn đang chạy; bạn sẽ phối hợp hủy request và kiểm tra phiên dữ liệu hiện tại như thế nào?
Bạn sẽ phân biệt việc giảm ưu tiên cập nhật giao diện với việc hủy hoặc debounce yêu cầu mạng khi tối ưu một ô tìm kiếm có nhiều dữ liệu ra sao?
Một trang danh sách dùng React Router và cần giữ bộ lọc trong URL để chia sẻ liên kết, bạn sẽ lựa chọn dữ liệu nào đặt ở search params thay vì state cục bộ ra sao?
Khi một đường dẫn có tham số ID không thuộc tài khoản đang đăng nhập, bạn sẽ kiểm tra phân quyền và trạng thái lỗi ở cả phía server và client như thế nào?
Một liên kết sâu mở trang chi tiết lúc ứng dụng chưa có thông tin phiên, bạn sẽ tổ chức luồng tải session, chuyển hướng đăng nhập và quay về URL ban đầu ra sao?
Bạn sẽ phân biệt điều hướng client-side và tải trang đầy đủ khi sử dụng Link và điều hướng chương trình trong React Router như thế nào?
Một luồng checkout có nhiều bước và người dùng muốn dùng Back/Forward của trình duyệt, bạn sẽ tổ chức route và lưu trạng thái từng bước như thế nào?
Ứng dụng có hai layout khác nhau cho khu vực quản trị và khách hàng, bạn sẽ dùng nested routes và vị trí render nội dung con để tránh lặp cấu trúc thế nào?
Sau khi đăng xuất, người dùng vẫn thấy dữ liệu của phiên trước khi bấm nút Back, bạn sẽ dọn cache và bảo vệ route theo ranh giới phiên như thế nào?
Khi người dùng truy cập đường dẫn không tồn tại hoặc ID sản phẩm đã bị xóa, bạn sẽ phân biệt trang 404 với lỗi tải tạm thời và lỗi phân quyền ra sao?
Một route tải nhiều dữ liệu trước khi hiển thị, bạn sẽ cân nhắc loader của router so với fetch trong component về hủy, cache và xử lý lỗi như thế nào?
Một màn chỉnh sửa điều hướng sang mục khác khi còn dữ liệu chưa lưu, bạn sẽ thiết kế lời nhắc xác nhận mà vẫn tôn trọng lịch sử trình duyệt ra sao?
Khi ứng dụng triển khai dưới một đường dẫn con trên máy chủ, bạn sẽ cấu hình base path và quy tắc trả HTML để reload deep link không bị 404 như thế nào?
Một ứng dụng có nhiều route lớn nhưng bundle đầu tải quá nặng, bạn sẽ phân tách mã theo route và đặt fallback tải thành phần sao cho không làm mất ngữ cảnh người dùng ra sao?
Bạn sẽ tổ chức cấu trúc feature cho trang sản phẩm gồm routes, UI, hooks, gọi API và kiểm thử để tránh import vòng và phụ thuộc chéo không cần thiết như thế nào?
Một biểu mẫu đăng ký dùng input controlled nhưng giá trị nhập bị đặt lại khi component cha dựng lại, bạn sẽ kiểm tra cách cấp value và hàm onChange như thế nào?
Bạn sẽ phân biệt input controlled với uncontrolled theo yêu cầu validation, kích thước form và tích hợp thư viện giao diện bên thứ ba ra sao?
Một form chỉnh sửa hồ sơ có bản nháp riêng và nút Hủy; bạn sẽ tổ chức trạng thái draft với dữ liệu server để người dùng không lưu vẫn không thay đổi dữ liệu gốc như thế nào?
Một form có email, mật khẩu và xác nhận mật khẩu; bạn sẽ phân tách validation từng trường với quy tắc liên trường và thời điểm hiển thị lỗi ra sao?
Một form đăng ký kiểm tra tên tài khoản có tồn tại bằng API khi người dùng gõ; bạn sẽ kiểm soát debounce và bỏ kết quả kiểm tra cũ thế nào?
Khi một ứng dụng React dùng React Hook Form cho hàng chục trường, bạn sẽ xác định trường nào cần watch và cách tránh render lại cả form trên mọi phím gõ ra sao?
Một modal sửa thông tin nhận dữ liệu mới từ server trong lúc người dùng đang nhập, bạn sẽ quyết định có tự cập nhật form hay giữ bản nháp để tránh mất thao tác như thế nào?
Một form gửi lên server rồi nhận lỗi validation theo từng field, bạn sẽ ánh xạ lỗi trả về thành thông báo rõ ràng và duy trì giá trị đã nhập như thế nào?
Một nút submit được bấm hai lần khi mạng chậm, bạn sẽ thiết kế trạng thái đang gửi và bảo vệ thao tác trùng ở cả client lẫn API như thế nào?
Một form tải tệp cần hiển thị tiến trình và hủy thao tác; bạn sẽ tổ chức vòng đời file object, request và thông báo lỗi khi người dùng rời trang ra sao?
Khi người dùng thêm và xóa nhiều hàng địa chỉ động trong form, bạn sẽ dùng định danh ổn định để lỗi validation và trạng thái nhập không chuyển nhầm hàng như thế nào?
Một form nhập tiền tệ và ngày tháng được dùng ở nhiều quốc gia, bạn sẽ phân biệt chuỗi hiển thị theo locale với giá trị chuẩn gửi lên API như thế nào?
Bạn sẽ thiết kế một component nhập liệu dùng chung để liên kết label, hint, trạng thái lỗi và mô tả trợ giúp mà không buộc mọi trang tự viết thuộc tính accessibility ra sao?
Một bảng quản trị có bộ lọc áp dụng ngay và nút Đặt lại, bạn sẽ xác định lúc nào state của form khác với state truy vấn đang áp dụng như thế nào?
Một wizard nhập nhiều bước có thể tải lại trang giữa chừng; bạn sẽ lựa chọn cách lưu nháp an toàn và phục hồi theo phiên người dùng ra sao?
Một form thành công được chuyển sang trang xác nhận, nhưng người dùng Back và bấm Lưu lại; bạn sẽ phân biệt chặn gửi trùng phía UI với tính idempotent của server ra sao?
Khi ứng dụng truy xuất danh sách từ API, bạn sẽ phân biệt server state với UI state và giải thích vì sao không nên sao chép toàn bộ cache dữ liệu vào Context ra sao?
Một component gọi fetch trong useEffect, sau đó từ khóa tìm kiếm đổi nhanh và phản hồi đến sai thứ tự; bạn sẽ ngăn dữ liệu cũ ghi đè mới như thế nào?
Bạn sẽ lựa chọn giữa dùng fetch trong hook tùy chỉnh và một thư viện quản lý server state như TanStack Query theo tiêu chí caching, retry và invalidation như thế nào?
Một API trả mã HTTP 500 kèm body JSON hợp lệ; bạn sẽ kiểm tra response.ok và ánh xạ lỗi để không hiển thị thông báo thành công sai như thế nào?
Khi một API trả trường JSON có thể null hoặc thiếu, bạn sẽ tổ chức kiểu dữ liệu và xử lý trạng thái thiếu dữ liệu ở tầng client ra sao?
Một danh sách sản phẩm có cursor phân trang, nhưng thao tác tải tiếp khi cuộn nhanh thêm cùng bản ghi hai lần; bạn sẽ chặn request trùng và gộp theo ID như thế nào?
Một trang có nút Tải thêm và bộ lọc danh mục; khi danh mục đổi giữa lúc trang sau đang tải, bạn sẽ đảm bảo kết quả phân trang thuộc đúng bộ lọc mới như thế nào?
Một query cache đang được nhiều route dùng chung, bạn sẽ thiết kế query key để không trộn kết quả của hai tài khoản hoặc hai bộ lọc khác nhau như thế nào?
Một người dùng sửa thông tin sản phẩm rồi quay về danh sách vẫn thấy giá cũ trong cache, bạn sẽ lựa chọn invalidate, cập nhật cache trực tiếp hoặc tải lại như thế nào?
Một thao tác đánh dấu yêu thích cần cập nhật UI tức thì; bạn sẽ thiết kế optimistic update và rollback nếu API trả lỗi như thế nào?
Hai lần sửa cùng bản ghi được gửi gần nhau, nhưng phản hồi cũ về sau và ghi đè giá trị mới; bạn sẽ thiết kế phiên yêu cầu hoặc version để xử lý race condition ra sao?
Một API đôi khi trả lỗi mạng và đôi khi trả lỗi xác thực; bạn sẽ phân loại lỗi retry được với lỗi cần chuyển người dùng sang đăng nhập lại như thế nào?
Khi API trả HTTP 429 và Retry-After, bạn sẽ kiểm soát việc thử lại để không tạo vòng lặp request hoặc làm máy chủ quá tải ra sao?
Một trang tổng quan cần kết hợp dữ liệu từ ba API, nhưng chỉ một nguồn lỗi; bạn sẽ thiết kế trạng thái tải và lỗi từng phần để phần còn lại vẫn có thể hiển thị như thế nào?
Một màn danh sách hiển thị nội dung cũ trong lúc tải bộ lọc mới và người dùng tưởng đó là kết quả cuối, bạn sẽ cung cấp dấu hiệu đang tải phù hợp ra sao?
Một ứng dụng cần tìm kiếm theo từ khóa với mạng chập chờn, bạn sẽ cân nhắc debounce, AbortController và giới hạn request đồng thời thế nào?
Bạn sẽ đánh giá khi nào dùng WebSocket hoặc Server-Sent Events thay vì polling để cập nhật bảng thông báo và cách dọn kết nối khi route thay đổi ra sao?
Một ứng dụng offline-first cho phép chỉnh sửa bản ghi trong khi mất mạng, bạn sẽ tổ chức kho cục bộ, hàng đợi đồng bộ và trạng thái chờ gửi như thế nào?
Người dùng cập nhật một bản ghi offline trên hai thiết bị, bạn sẽ thiết kế thông tin phiên bản và trải nghiệm xử lý xung đột khi đồng bộ trở lại như thế nào?
Một thao tác xóa offline bị phục hồi sau khi tải lại dữ liệu máy chủ, bạn sẽ ghi nhận tombstone và quy tắc đồng bộ xóa để tránh tái xuất hiện như thế nào?
Sau khi người dùng đăng xuất rồi đăng nhập tài khoản khác, bạn sẽ phân vùng hoặc xóa cache và dữ liệu lưu cục bộ để tránh lộ dữ liệu tài khoản trước ra sao?
Khi ứng dụng lưu token truy cập, bạn sẽ phân tích rủi ro của localStorage, cookie và XSS trước khi lựa chọn kiến trúc xác thực phía client như thế nào?
Một ứng dụng dùng cookie phiên để gọi API khác origin, bạn sẽ giải thích vai trò của CORS, SameSite, credentials và bảo vệ CSRF trong luồng này ra sao?
Một trang React hiển thị nội dung HTML do người dùng nhập, bạn sẽ kiểm soát việc render HTML để giảm rủi ro XSS mà vẫn giữ nội dung được phép như thế nào?
Bạn sẽ tổ chức một thư viện component Button, Input và Dialog để bảo đảm trạng thái, hành vi bàn phím và nhãn truy cập thống nhất giữa các feature ra sao?
Một modal mở từ nút Xóa nhưng khi đóng focus không trở về nút gọi và Tab vẫn di chuyển vào nội dung phía sau, bạn sẽ kiểm tra quy tắc focus management như thế nào?
Một biểu mẫu có biểu tượng lỗi màu đỏ nhưng không có mô tả bằng chữ, bạn sẽ bổ sung thông tin mà người dùng trình đọc màn hình cũng nhận biết được như thế nào?
Một ô nhập có placeholder nhưng không có label và báo lỗi validation ở dưới, bạn sẽ thiết kế liên kết label và thông báo lỗi bằng thuộc tính HTML phù hợp như thế nào?
Khi một danh sách kết quả tải bất đồng bộ cập nhật số lượng bản ghi, bạn sẽ thông báo thay đổi cho công nghệ hỗ trợ mà không làm ngắt tương tác như thế nào?
Một menu tùy chỉnh chỉ hoạt động bằng chuột nhưng không dùng được với bàn phím, bạn sẽ kiểm tra tab order, phím điều hướng và vai trò phần tử ra sao?
Một bảng dữ liệu có hàng nghìn ô, bạn sẽ chọn HTML table thật hay giao diện lưới tương tác dựa trên hành vi người dùng và yêu cầu hỗ trợ bàn phím như thế nào?
Một nút trông giống liên kết nhưng thực hiện thao tác xóa, bạn sẽ chọn ngữ nghĩa button hoặc anchor theo hành vi và lý do hỗ trợ truy cập ra sao?
Khi một trang hiển thị ảnh sản phẩm, bạn sẽ phân biệt ảnh trang trí với ảnh truyền đạt thông tin để viết alt text có ý nghĩa như thế nào?
Một giao diện hỗ trợ nhiều cỡ chữ và ngôn ngữ, bạn sẽ kiểm tra việc zoom, nội dung dài và bố cục responsive để không cắt mất điều khiển quan trọng như thế nào?
Bạn sẽ tổ chức việc chuyển đổi theme và token thiết kế để bảo đảm độ tương phản, trạng thái focus và khả năng đọc trên nhiều màn hình ra sao?
Một trang báo lỗi tải dữ liệu bằng toast biến mất sau vài giây, bạn sẽ thiết kế cách khôi phục và thông báo lỗi bền vững phù hợp với người dùng bàn phím như thế nào?
Một ứng dụng có nhiều chức năng tạo file hoặc gọi clipboard, bạn sẽ thiết kế thông báo thành công và quyền truy cập phù hợp với sự kiện do người dùng khởi tạo như thế nào?
Bạn sẽ kiểm thử một component form bằng React Testing Library như thế nào để xác minh hành vi theo vai trò và tên truy cập thay vì phụ thuộc class CSS ra sao?
Một test chỉ tìm phần tử qua data-testid nên không phát hiện nút bị mất tên truy cập; bạn sẽ bổ sung kiểm thử theo role và accessible name ra sao?
Một biểu mẫu có yêu cầu bất đồng bộ và thông báo lỗi, bạn sẽ dùng userEvent và chờ kết quả thích hợp để tránh test không ổn định ra sao?
Khi kiểm thử màn gọi API, bạn sẽ giả lập phản hồi mạng bằng MSW hoặc abstraction tương đương để không phụ thuộc server production như thế nào?
Một test chỉ kiểm tra luồng tải thành công, bạn sẽ bổ sung các tình huống lỗi mạng, dữ liệu rỗng và kết quả về sai thứ tự để kiểm tra UI ra sao?
Một component con chỉ render theo props và không cần API, bạn sẽ phân biệt unit test logic thuần với component test tương tác để chọn phạm vi phù hợp như thế nào?
Khi một tính năng dùng store dùng chung, bạn sẽ thiết lập dữ liệu ban đầu riêng cho mỗi test để không rò state giữa những bài kiểm thử như thế nào?
Một modal phải khóa focus và đóng bằng phím Escape, bạn sẽ viết kiểm thử tương tác bàn phím và xác minh focus trở về phần tử gọi sau khi đóng ra sao?
Một luồng điều hướng cần giữ tham số bộ lọc sau khi chuyển route rồi Back, bạn sẽ dùng integration test để kiểm tra hành vi lịch sử trình duyệt như thế nào?
Bạn sẽ thiết kế kiểm thử đăng nhập bao gồm quyền truy cập route, token hết hạn và xóa cache khi đăng xuất mà không dùng thông tin cá nhân thật ra sao?
Khi một bộ lọc dùng debounce khiến test phải chờ bằng thời gian thực, bạn sẽ tổ chức fake timer hoặc đồng hồ kiểm thử để kết quả lặp lại ổn định ra sao?
Một tính năng thêm hàng vào giỏ hoạt động đúng ở unit test nhưng lỗi khi kết hợp router và server cache, bạn sẽ xác định ranh giới integration test cần bổ sung ra sao?
Trong luồng thanh toán qua nhiều trang và phụ thuộc trạng thái phiên, bạn sẽ chọn những hành vi nào để kiểm thử end-to-end trên trình duyệt thật thay vì chỉ dựa vào test component?
Một trang dữ liệu dài bị giật khi gõ từ khóa, bạn sẽ dùng React DevTools Profiler để tìm component render nhiều và đo trước sau khi tối ưu ra sao?
Một danh sách có hàng chục nghìn bản ghi làm trình duyệt chậm và dùng nhiều RAM, bạn sẽ cân nhắc phân trang, virtualization và giới hạn dữ liệu giữ trong bộ nhớ như thế nào?
Khi một biểu đồ xử lý dữ liệu lớn chặn main thread, bạn sẽ chọn cách chia nhỏ công việc hoặc dùng Web Worker và đo độ trễ tương tác ra sao?
Một ứng dụng dùng useMemo cho hầu hết giá trị nhỏ nhưng hiệu năng không cải thiện, bạn sẽ xác định bằng phép đo nào liệu memoization đang có ích như thế nào?
Một component hiển thị ảnh lớn phía dưới trang làm tải trang chậm, bạn sẽ cân nhắc kích cỡ ảnh, lazy loading và chỉ số trải nghiệm người dùng ra sao?
Một ứng dụng React được chia nhiều route nhưng JavaScript ban đầu quá lớn, bạn sẽ kiểm tra bundle analysis và áp dụng code splitting ở ranh giới tính năng như thế nào?
Khi dữ liệu server được tải lại trên từng route dù còn hợp lệ trong cache, bạn sẽ đo chi phí request và cấu hình thời gian tươi mới phù hợp như thế nào?
Một trang vừa chuyển route vừa tải nhiều tệp lớn, bạn sẽ dùng trạng thái pending và ưu tiên nội dung chính để giảm cảm giác chờ mà không che giấu lỗi như thế nào?
Bạn sẽ dùng các chỉ số Core Web Vitals như LCP, INP và CLS để đánh giá bản phát hành React và xác định thay đổi giao diện nào cần ưu tiên tối ưu ra sao?
Khi website hỗ trợ deep link bằng client-side routing, bạn sẽ cấu hình máy chủ phục vụ ứng dụng để reload route không trả 404 và vẫn giữ xử lý asset đúng như thế nào?
Một dự án React có các biến cấu hình API khác nhau cho development, staging và production; bạn sẽ ngăn bí mật server bị đóng gói vào JavaScript client như thế nào?
Khi triển khai phiên bản mới mà trình duyệt vẫn dùng bundle cũ qua cache, bạn sẽ thiết kế tên tài nguyên có hash và chính sách cache phù hợp ra sao?
Một bản phát hành có lỗi chỉ xảy ra ở trình duyệt cụ thể, bạn sẽ sử dụng source map có kiểm soát và thông tin phiên bản để điều tra mà không rò dữ liệu nhạy cảm ra sao?
Bạn sẽ tổ chức một quy trình CI cho ứng dụng React gồm kiểm tra kiểu, lint, unit test, build và smoke test trước khi cho phép triển khai như thế nào?
Một ứng dụng đã phát hành bản cập nhật nhưng tỷ lệ lỗi API và thời gian hiển thị trang tăng, bạn sẽ xác định chỉ số theo dõi và tiêu chí rollback như thế nào?
Khi phát hành theo giai đoạn cho một nhóm người dùng nhỏ, bạn sẽ tổ chức feature flag, thống kê lỗi và khả năng tắt tính năng mà không phải phát hành lại toàn bộ như thế nào?
