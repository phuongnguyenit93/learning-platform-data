Nhóm dữ liệu Python chuyển từ SQLAlchemy 1.x sang 2.x, một lớp truy cập vẫn gọi cách thực thi truy vấn cũ và ngầm commit sau mỗi lệnh; cần phân tích vòng đời Connection và giao dịch theo mô hình 2.x trước khi sửa như thế nào?
Một chương trình nhập 50.000 sản phẩm qua SQLAlchemy Core nhưng hiện tạo kết nối mới cho từng dòng; cần thiết kế ranh giới giao dịch, tái sử dụng kết nối và cách kiểm chứng tính nguyên tử của mỗi lô ra sao?
Kho dữ liệu có bảng đơn hàng chỉ lưu số tiền bằng kiểu số thực, khiến tổng thanh toán lệch vài đồng khi cộng nhiều dòng; khi định nghĩa cột bằng SQLAlchemy cần lựa chọn kiểu dữ liệu và kiểm thử làm tròn như thế nào?
Ứng dụng nội bộ chèn hóa đơn bằng Core rồi cần lấy khóa chính do cơ sở dữ liệu cấp để tạo các dòng hóa đơn liên quan; cần xác định chiến lược nhận giá trị khóa theo từng dialect ra sao?
Một truy vấn Core chọn ba cột từ hai bảng nhưng lớp chuyển đổi kết quả đang truy cập chúng như thuộc tính của một đối tượng ORM; cần xác định cấu trúc Row hoặc mapping và hợp đồng dữ liệu đầu ra thế nào?
Phòng kế toán cần báo cáo tổng tiền theo khách hàng kể cả khách chưa phát sinh đơn; truy vấn Core hiện dùng inner join làm mất khách rỗng, cần thiết kế phép nối và đối chiếu tổng như thế nào?
Truy vấn tìm đơn quá hạn kết hợp điều kiện trạng thái, thời gian và khách hàng; nhóm đang ghép SQL bằng chuỗi từ đầu vào người dùng, cần chuyển sang biểu thức Core an toàn và kiểm chứng điều kiện ra sao?
Một trường lọc chỉ cho phép sắp xếp theo tên, ngày hoặc giá nhưng tên cột nhận trực tiếp từ request; cần xây cách ánh xạ tên hợp lệ sang biểu thức SQLAlchemy để tránh injection như thế nào?
Nhà phát triển dùng một câu lệnh SQL văn bản có tham số nhưng truyền tên bảng động theo cách tương tự tham số giá trị; cần phân biệt định danh SQL và giá trị bind khi triển khai an toàn ra sao?
Một truy vấn thống kê bán hàng dùng hàm cửa sổ để xếp hạng đơn theo doanh thu từng tháng; cần so sánh khả năng biểu đạt bằng Core với SQL văn bản và kiểm tra kết quả thế nào?
Kho hàng hỗ trợ SQLite khi chạy thử và PostgreSQL khi triển khai, trong khi câu lệnh upsert đang gắn chặt vào một dialect; cần định nghĩa chiến lược tương thích hoặc phân nhánh truy cập dữ liệu như thế nào?
Một tác vụ cập nhật hàng loạt giá bán cần biết số bản ghi thực sự bị ảnh hưởng; cần chọn dữ liệu trả về từ thao tác UPDATE trong Core và kiểm chứng tác động trong giao dịch ra sao?
Nhân viên yêu cầu tìm sản phẩm có tên chứa dấu phần trăm và dấu gạch dưới, nhưng truy vấn LIKE đang coi chúng là wildcard; cần xác định cách xử lý ký tự đặc biệt và kiểm thử ra sao?
Nhóm kỹ thuật muốn bỏ toàn bộ dữ liệu bảng thử nghiệm khi chạy test, nhưng lời gọi xóa đang vô tình thực hiện ngoài giao dịch mong muốn; cần thiết kế phạm vi Connection và rollback như thế nào?
Hệ thống theo dõi trạng thái yêu cầu theo ngày, truy vấn Core so chuỗi ngày với cột timestamp có múi giờ khiến kết quả lệch ở ranh giới nửa đêm; cần thống nhất kiểu thời gian và phép lọc như thế nào?
Một truy vấn lấy top khách hàng dùng LIMIT nhưng không có thứ tự ổn định khi số tiền bằng nhau; cần xác định thứ tự phụ và bài kiểm thử tính xác định của trang kết quả ra sao?
Ứng dụng dùng metadata phản chiếu từ cơ sở dữ liệu cũ, trong đó tên bảng và khóa ngoại không theo quy ước; cần kiểm tra cách reflection ảnh hưởng đến biểu thức Core và mapping ORM như thế nào?
Dữ liệu bán hàng có khóa chính kép từ mã công ty và mã đơn, nhưng lớp truy cập chỉ lọc mã đơn; cần thiết kế khóa ghép và kiểm thử phạm vi định danh thế nào?
Một bảng dòng đơn có số thứ tự chỉ duy nhất trong từng đơn, nhưng truy vấn sửa một dòng bỏ điều kiện mã đơn; cần xác định constraint và tiêu chí kiểm thử chống ghi nhầm như thế nào?
Một bảng danh mục có cột trạng thái chỉ cho phép ba giá trị nhưng chương trình vẫn chèn trạng thái lạ; cần kết hợp kiểm tra ở tầng Python và ràng buộc cơ sở dữ liệu như thế nào?
Nhóm thiết kế dùng mapped class kiểu SQLAlchemy 2.x nhưng chú thích Mapped cho một số cột không khớp với nullable của schema; cần xác định hậu quả và cách kiểm thử tính nhất quán ra sao?
ORM ánh xạ một khách hàng có nhiều địa chỉ nhận hàng, mỗi địa chỉ lại có loại và hiệu lực riêng; cần định nghĩa quan hệ, khóa ngoại và cách truy vấn địa chỉ hiện hành như thế nào?
Một tác vụ tạo khách hàng kèm ba địa chỉ, sau đó lỗi ở địa chỉ thứ ba khiến hai địa chỉ đầu vẫn lưu; cần thiết kế Session và transaction để toàn bộ thao tác thành công hoặc hủy như thế nào?
Quan hệ giữa sản phẩm và danh mục là nhiều-nhiều, mỗi liên kết còn có độ ưu tiên và ngày hiệu lực; cần cân nhắc bảng trung gian có đối tượng mapping riêng thay vì chỉ secondary ra sao?
Một đối tượng cha có nhiều dòng con; nhân viên xóa một dòng khỏi collection nhưng bảng con vẫn giữ bản ghi do chưa cấu hình đúng vòng đời; cần xác định khi nào dùng delete-orphan hoặc cơ chế xóa khác?
Chủ doanh nghiệp muốn xóa khách hàng nhưng giữ hóa đơn lịch sử vì kiểm toán, trong khi ORM đang cascade xóa cả hóa đơn; cần phân định trách nhiệm xóa và chính sách lưu dữ liệu như thế nào?
Một bản ghi con có khóa ngoại với ON DELETE CASCADE, nhưng ORM đồng thời phát nhiều DELETE cho từng con; cần kiểm tra tương tác giữa cascade ORM và cascade cơ sở dữ liệu ra sao?
Mapping hai quan hệ cùng tham chiếu một bảng người dùng, một cho người tạo và một cho người duyệt; ORM báo đường dẫn khóa ngoại mơ hồ, cần thiết kế cách nêu rõ từng quan hệ như thế nào?
Đối tượng đơn hàng và khách hàng được khai báo quan hệ hai chiều, nhưng thay đổi collection một phía không đồng bộ như mong đợi; cần kiểm tra back_populates và cách thử nhất quán trạng thái ra sao?
Nhóm dùng custom equality dựa trên các cột mutable cho đối tượng ORM và nhận thấy cache trong một tập hợp Python hoạt động sai sau sửa; cần phân biệt identity trong Session với logic so sánh nghiệp vụ như thế nào?
Đơn hàng lưu ảnh chụp giá sản phẩm tại thời điểm mua, nhưng tầng ORM luôn lấy giá hiện tại từ bảng sản phẩm; cần tách dữ liệu lịch sử của dòng đơn và quan hệ sản phẩm như thế nào?
Một thuộc tính tổng tiền của đơn được tính từ các dòng hàng nhưng ứng dụng cần lọc và sắp xếp trực tiếp trong SQL; cần đánh giá hybrid property hoặc biểu thức SQL riêng theo nhu cầu như thế nào?
Kho tài liệu lưu metadata JSON trong PostgreSQL, nhưng SQLite của môi trường kiểm thử xử lý phép lọc JSON khác; cần thiết kế lớp truy cập và kiểm thử cho từng dialect ra sao?
Một bảng giao dịch có số dư lưu bằng Numeric và các cột audit tự tạo theo mặc định Python, nhưng dữ liệu chèn từ công cụ khác không có giá trị audit; cần phân biệt Python default và server default như thế nào?
Với trường trạng thái dạng Enum, nhóm cần bổ sung giá trị mới mà không làm ứng dụng cũ đọc lỗi; cần xây kế hoạch schema và chiến lược tương thích giữa phiên bản ứng dụng ra sao?
Session dùng chung cho hai tác vụ xử lý đơn song song, khiến trạng thái identity map và giao dịch lẫn nhau; cần thiết kế phạm vi Session theo đơn vị công việc như thế nào?
Một hàm repository tự commit sau mỗi thao tác, trong khi hàm nghiệp vụ muốn tạo đơn và giữ hàng tồn cùng một giao dịch; cần xác định quyền sở hữu commit và cách hợp thành repository ra sao?
Nhà phát triển gọi flush rồi tưởng dữ liệu đã bền vững, nhưng quy trình bị rollback; cần xây bài kiểm thử phân biệt flush, commit và rollback như thế nào?
Ứng dụng thêm bản ghi rồi chạy truy vấn kiểm tra trùng trong cùng Session, nhưng autoflush gửi INSERT trước khi code quyết định giữ; cần phân tích tác động của autoflush và no_autoflush ra sao?
Một đối tượng được cập nhật rồi Session.commit khiến thuộc tính bị expire và lần đọc sau truy vấn lại cơ sở dữ liệu; cần giải thích vòng đời expire_on_commit và chọn cấu hình hợp lý như thế nào?
Một đối tượng ORM được trả về khỏi hàm sau khi Session đóng, giao diện đọc thuộc tính quan hệ chưa tải và gặp lỗi detached; cần xác định hợp đồng trả dữ liệu và chiến lược tải trước ra sao?
Quy trình thanh toán gặp IntegrityError khi chèn mã giao dịch trùng; sau đó cùng Session cố truy vấn tiếp nhưng ở trạng thái lỗi; cần thiết kế rollback và tái sử dụng Session đúng cách như thế nào?
Một lô nhập 200 bản ghi có một bản sai, yêu cầu bỏ riêng bản đó mà giữ các bản hợp lệ; cần thiết kế SAVEPOINT với begin_nested và đánh giá giới hạn theo database ra sao?
Một tác vụ điều chỉnh hai tài khoản ngân sách cùng lúc nhưng chỉ một UPDATE thành công; cần xác định điểm bắt đầu và kết thúc giao dịch để không phát sinh trạng thái nửa vời ra sao?
Hai người mua cùng đọc số lượng tồn kho là một rồi đặt hàng gần như đồng thời, khiến tồn kho âm; cần chọn cơ chế cập nhật có điều kiện hoặc khóa hàng và bài thử race condition như thế nào?
Hai nhân viên đồng thời sửa số điện thoại khách hàng, lần ghi sau đè mất lần ghi trước; cần thiết kế optimistic locking hoặc kiểm tra version để phát hiện xung đột ra sao?
Quy trình xuất tiền sử dụng SELECT FOR UPDATE nhưng bài kiểm thử SQLite vẫn chạy dù thiếu hành vi khóa tương ứng; cần phân biệt bảo đảm theo dialect và cách thử trên database đích như thế nào?
Ứng dụng phát sinh deadlock khi hai giao dịch cập nhật các dòng theo thứ tự ngược nhau; cần thiết kế ranh giới retry, idempotency và kiểm thử rollback ra sao?
Một yêu cầu tạo thanh toán được gửi lại sau timeout nhưng cơ sở dữ liệu đã commit ở lần đầu; cần thiết kế ràng buộc idempotency và xử lý xung đột để không ghi tiền hai lần như thế nào?
Quy trình sử dụng transaction context manager nhưng một nhánh bắt lỗi và tiếp tục mà không biết giao dịch đã hỏng; cần kiểm thử điều kiện commit hoặc rollback khi exception xảy ra ra sao?
Một nhóm đặt isolation level cao để tránh đọc sai nhưng tốc độ ghi giảm rõ rệt; cần thiết kế thử nghiệm so tính đúng đắn và throughput giữa các mức cô lập như thế nào?
Một repository mở giao dịch rất lâu trong lúc tải tệp và gọi dịch vụ ngoài, gây giữ connection và lock; cần xác định phần thao tác nào thuộc phạm vi transaction thật sự ra sao?
Trong cùng một Session, truy vấn lại bản ghi vừa sửa cho kết quả như cũ vì identity map giữ đối tượng đã tải; cần đánh giá khi nào refresh hoặc expire cần thiết ra sao?
Một tiến trình bulk UPDATE qua SQLAlchemy Core thay đổi cột trạng thái, nhưng các ORM object đã tải trong Session vẫn hiển thị trạng thái cũ; cần thiết kế đồng bộ trạng thái như thế nào?
Nhóm dùng bulk insert cho hàng chục nghìn dòng thay vì thêm từng đối tượng ORM, nhưng thiếu ID phát sinh cho các bước sau; cần đánh giá cách nhận kết quả và trade-off hiệu năng ra sao?
Hàm báo cáo đọc 100.000 đối tượng ORM và giữ toàn bộ trong identity map, làm RAM tăng mạnh; cần xác định chiến lược đọc theo lô và vòng đời Session như thế nào?
Trang danh sách khách hàng hiển thị 50 đơn của 50 khách, nhưng truy vấn phát sinh thêm một câu SQL cho từng khách; cần phát hiện N+1 và chọn loader strategy như thế nào?
Một trang hiển thị danh sách 100 khách kèm các đơn gần đây, nhóm dùng joinedload cho quan hệ một-nhiều làm số hàng kết quả tăng đột biến; cần xem xét selectinload và cơ chế unique của Result ra sao?
ORM truy vấn một đối tượng có hai collection lớn bằng joined eager loading, khiến số dòng nhân chéo; cần thiết kế chiến lược tải quan hệ để giảm dữ liệu truyền về như thế nào?
Đội kỹ thuật lọc các đơn có dòng hàng đắt tiền bằng join nhưng collection tải trong ORM lại thiếu dòng không thỏa điều kiện; cần phân biệt join để lọc với tải quan hệ đầy đủ ra sao?
Một truy vấn chỉ cần tên khách và tổng tiền nhưng đang tải toàn bộ cây đối tượng ORM, gồm cột văn bản lớn; cần thiết kế projection hoặc deferred loading và đo lượng dữ liệu ra sao?
Ứng dụng truy xuất 1.000 dòng con riêng lẻ bằng lazy load, trong khi một truy vấn selectinload cần ít lượt round-trip hơn; cần lập benchmark công bằng theo số bản ghi và thời gian như thế nào?
Trang danh sách phân trang bằng OFFSET ngày càng chậm ở trang 10.000 và bị lặp hàng khi có bản ghi mới; cần đánh giá keyset pagination với thứ tự ổn định như thế nào?
Một báo cáo đếm khách có ít nhất một đơn nhưng join nhiều dòng đơn làm count phóng đại; cần xác định đơn vị đếm và lựa chọn distinct hoặc subquery ra sao?
Một chỉ mục được tạo trên cột ngày nhưng truy vấn bọc cột bằng hàm chuyển ngày khiến kế hoạch thực thi không dùng index; cần phân tích cách viết biểu thức và đo hiệu năng như thế nào?
Ứng dụng lọc các đơn theo tenant, trạng thái và thời gian; khi số dòng tăng lên hàng triệu, cần chọn thứ tự cột trong composite index dựa trên workload như thế nào?
Nhóm bật logging SQLAlchemy ở mức quá chi tiết để tìm N+1 nhưng nhật ký chứa tham số nhạy cảm; cần thiết kế quan sát truy vấn và kiểm soát lộ dữ liệu như thế nào?
Một thao tác ghi đơn hàng cần thực thi trong khoảng 100 mili giây nhưng pool chờ connection lâu ở giờ cao điểm; cần đo thời gian checkout, pool_size, max_overflow và nhu cầu thật như thế nào?
Service tạo Engine mới cho mỗi repository thay vì tái sử dụng trong phạm vi ứng dụng, khiến số connection tăng vượt giới hạn database; cần thiết kế vòng đời Engine và pool như thế nào?
Sau khi database đóng các kết nối nhàn rỗi qua đêm, yêu cầu đầu ngày gặp lỗi connection đã chết; cần đánh giá pool_pre_ping hoặc cơ chế recycle thích hợp ra sao?
Một tiến trình fork nhiều worker sau khi đã mở Engine và pool, dẫn đến dùng lại kết nối không an toàn giữa tiến trình; cần thiết kế thời điểm tạo hoặc dispose pool ra sao?
Một giao dịch giữ connection trong lúc ứng dụng chờ người dùng nhập thông tin, gây hết pool; cần xác định ranh giới công việc độc lập và cơ chế hoàn trả connection thế nào?
Ứng dụng có hai loại thao tác đọc báo cáo và ghi giao dịch, nhưng đều dùng chung connection pool nhỏ; cần đánh giá workload, ngưỡng timeout và phân bổ pool theo tài nguyên ra sao?
Nhóm thử chạy cùng một AsyncSession đồng thời cho ba coroutine đọc và ghi, xuất hiện lỗi trạng thái giao dịch; cần xác định nguyên tắc sở hữu AsyncSession theo task và giới hạn song song ra sao?
Trong AsyncSession, một quan hệ chưa tải được truy cập như thuộc tính đồng bộ sau khi query, gây lỗi do cần IO ngầm; cần lựa chọn eager loading hoặc cách truy cập bất đồng bộ phù hợp như thế nào?
Một hàm async gọi repository dùng Session đồng bộ và thực thi truy vấn nặng trực tiếp, chặn event loop; cần xác định ranh giới giữa async engine, sync engine và phần việc CPU-bound ra sao?
Ứng dụng thiết lập AsyncEngine nhưng quên đóng các connection và dispose engine khi test kết thúc, khiến test suite có cảnh báo tài nguyên; cần thiết kế fixture dọn dẹp thế nào?
Một tác vụ async đang trong transaction thì bị hủy do timeout; cần kiểm chứng rollback và hoàn trả connection cho pool sau cancellation ra sao?
Trong tác vụ import bất đồng bộ, nhóm dùng một AsyncSession cho cả luồng streaming hàng nghìn bản ghi và thực hiện thêm truy vấn khi connection đang bận; cần thiết kế vòng đời result và session để tránh xung đột ra sao?
Một phần logic dùng Session và phần khác dùng AsyncSession trên cùng database, nhưng hai bên truyền ORM instance qua lại; cần thiết kế hợp đồng dữ liệu và phạm vi identity map như thế nào?
Ứng dụng cần tải quan hệ con cho 500 cha trong AsyncSession, nhưng lazy loading tự phát sinh truy vấn không được await; cần kiểm chứng selectinload và giới hạn số round-trip như thế nào?
AsyncSession cấu hình expire_on_commit mặc định làm thuộc tính đã commit cần truy vấn lại qua thao tác đồng bộ ngoài ý muốn; cần đánh giá cấu hình và cách giữ dữ liệu sau commit ra sao?
Chương trình chạy các bài test async liên tiếp trên nhiều event loop nhưng tái sử dụng engine không đúng vòng đời, dẫn đến lỗi connection hoặc loop; cần xác định fixture phạm vi engine như thế nào?
Một hệ thống đa tenant dùng schema riêng trên PostgreSQL nhưng lớp ORM luôn truy vấn schema mặc định; cần xác định cơ chế chọn schema ở connection và cách kiểm tra không truy cập chéo tenant ra sao?
Nhóm thêm chính sách lọc tenant ở repository nhưng một quan hệ lazy load không áp bộ lọc, làm lộ bản ghi tenant khác; cần thiết kế kiểm soát quyền xuyên suốt đường truy xuất như thế nào?
Cơ sở dữ liệu có cột chứa dữ liệu cá nhân mã hóa, nhưng ORM repr và debug log in giá trị ra ngoài; cần thiết kế ánh xạ và logging để giảm rò rỉ thông tin như thế nào?
Một phép tìm kiếm xuất CSV đọc toàn bộ bảng trong một transaction dài rồi giữ snapshot cũ nhiều phút; cần đánh giá ảnh hưởng isolation, streaming và việc kết thúc transaction sớm ra sao?
Alembic autogenerate thấy một cột đổi tên và đề xuất drop cột cũ, add cột mới, có nguy cơ mất dữ liệu; cần kiểm tra revision tự sinh và sửa kế hoạch migration như thế nào?
Schema cần bổ sung cột bắt buộc cho bảng 3 triệu dòng có dữ liệu cũ; cần thiết kế migration nhiều bước với nullable, backfill và ràng buộc NOT NULL như thế nào?
Nhóm thêm unique constraint trên email nhưng database đang có bản ghi trùng khác biệt chữ hoa và chữ thường; cần định nghĩa quy tắc làm sạch dữ liệu và thứ tự migration ra sao?
Một bảng lớn cần đổi kiểu cột giá từ chuỗi sang Numeric, nhưng có nhiều chuỗi không thể chuyển đổi; cần xây kế hoạch kiểm tra, xử lý dữ liệu và xác nhận sau migration như thế nào?
Nhóm muốn thêm index cho bảng giao dịch lớn vào giờ phục vụ, nhưng việc tạo index có thể khóa ghi tùy database; cần xác định cách triển khai riêng cho PostgreSQL và kiểm tra ràng buộc giao dịch Alembic ra sao?
Ứng dụng mới đọc cột customer_name trong khi phiên bản cũ vẫn ghi vào full_name, triển khai diễn ra từng cụm máy; cần lập kế hoạch expand-contract tương thích hai phiên bản như thế nào?
Nhóm xóa một cột ngay sau khi deploy phiên bản ứng dụng mới nhưng một worker cũ chưa khởi động lại vẫn dùng cột đó; cần xác định tiêu chí kiểm tra và mốc contract schema ra sao?
Alembic phát sinh hai revision song song ở các nhánh phát triển, khi nâng cấp xuất hiện nhiều head; cần quyết định merge revision và kiểm tra dependency như thế nào?
Trên một môi trường mới, Alembic được stamp lên revision mới nhất nhưng bảng thực tế còn ở schema cũ; cần phân biệt stamp và upgrade cùng cách xác minh schema ra sao?
Một revision gồm thay đổi schema và nạp dữ liệu tham chiếu, chạy nửa chừng rồi lỗi; cần xác định tính giao dịch của migration theo dialect và cách chạy lại an toàn thế nào?
Nhóm sửa nội dung revision Alembic đã được áp dụng ở production để chữa lỗi cho môi trường mới; cần phân tích rủi ro lịch sử migration và chiến lược revision bổ sung như thế nào?
Một migration đổi tên bảng nhưng foreign key và index có tên do database tạo ngẫu nhiên, gây lỗi khi rollback; cần kiểm tra naming convention và thao tác đổi tên như thế nào?
Migration thay đổi cột JSON sang cấu trúc quan hệ chuẩn hóa, dữ liệu cũ lớn và có phần không hợp lệ; cần thiết kế backfill theo lô và đối soát tính đầy đủ ra sao?
Nhóm chạy Alembic autogenerate sau khi thay đổi Python-side default nhưng revision không phản ánh phần mong đợi; cần phân biệt default do Python và server_default của cơ sở dữ liệu như thế nào?
Một ứng dụng chạy PostgreSQL nhưng test SQLite phải dùng batch_alter_table để sửa bảng; cần xác định giới hạn từng dialect và bài kiểm thử migration đa môi trường như thế nào?
Schema cần đổi ENUM hoặc CHECK constraint của trạng thái đơn hàng mà vẫn giữ các giá trị lịch sử; cần xây thứ tự tương thích ứng dụng, dữ liệu và ràng buộc như thế nào?
Một migration tạo foreign key từ đơn hàng tới khách hàng nhưng dữ liệu cũ chứa hàng nghìn mã khách không tồn tại; cần thiết kế phát hiện, xử lý và kiểm chứng toàn vẹn trước khi bật ràng buộc ra sao?
Nhóm dự định thêm cột version và ràng buộc optimistic locking vào bảng đang hoạt động; cần bố trí migration và cập nhật ORM mapping để không làm hỏng các giao dịch đang chạy như thế nào?
Một revision thêm cột giá trị lớn cần backfill từ bảng phụ nhưng truy vấn update một lần làm giữ lock lâu; cần xác định cách phân lô, điểm tiếp tục và kiểm chứng số dòng như thế nào?
Môi trường staging và production có cùng Alembic revision ID nhưng schema thực tế lệch vì có thay đổi thủ công; cần thiết kế kiểm tra drift và quy trình khôi phục có kiểm soát ra sao?
Phép downgrade một revision sẽ xóa dữ liệu từng được ghi trong cột mới; cần đánh giá khả năng phục hồi, backup và giới hạn an toàn trước khi cung cấp downgrade như thế nào?
Một bộ test repository dùng SQLite in-memory nhưng production PostgreSQL hỗ trợ kiểu dữ liệu và khóa khác, khiến test xanh nhưng triển khai lỗi; cần phân tầng test theo dialect và hành vi thực như thế nào?
Test về cascade xóa bản ghi dùng SQLite nhưng không bật kiểm tra foreign key, nên xóa cha vẫn không lỗi dù còn con; cần cấu hình môi trường test và xác nhận constraint như thế nào?
Nhóm tạo fixture Session cấp module và cho nhiều test ghi dữ liệu vào, khiến test sau phụ thuộc test trước; cần thiết kế isolation theo giao dịch hoặc database tạm thế nào?
Test repository cần rollback sau mỗi ca nhưng code bên trong lại gọi commit, khiến dữ liệu test thoát ra ngoài savepoint; cần thiết kế fixture transaction và nested transaction để giữ cách ly ra sao?
Ba test chạy song song dùng chung cùng một database và trùng khóa tự sinh trong dữ liệu giả, kết quả không ổn định; cần chọn cơ chế namespace hoặc database độc lập như thế nào?
Repository trả về danh sách đúng trên SQLite nhưng trên PostgreSQL thứ tự các dòng cùng ngày không ổn định; cần thiết kế truy vấn order_by và bài test bất biến thế nào?
Nhóm chỉ mock Session để kiểm tra nghiệp vụ, vì vậy không phát hiện unique violation và transaction rollback thật; cần xác định phần nào phải kiểm thử với database thật như thế nào?
Bạn cần kiểm thử rằng một thao tác tạo đơn bị lỗi ở dòng hàng thứ ba không để lại đơn cha hoặc giảm tồn kho, trong khi chưa có CLI hoặc web; cần chuẩn bị fixture và kiểm tra hậu điều kiện như thế nào?
Một test AsyncSession có coroutine đang chạy khi fixture đóng engine, làm phát sinh lỗi lúc teardown; cần quản lý thứ tự hoàn tất task và dọn connection ra sao?
Bộ test migration chạy Alembic từ schema rỗng lên head rồi tạo mẫu dữ liệu, nhưng không thử nâng cấp từ revision cũ có dữ liệu; cần bổ sung kiểm tra nâng cấp trên bản schema lịch sử như thế nào?
Nhóm muốn đảm bảo Core query và ORM query cho cùng báo cáo doanh thu cho kết quả nhất quán; cần thiết kế dữ liệu kiểm thử có null, dòng trùng và quan hệ nhiều-nhiều ra sao?
Để giảm thời gian kiểm thử, nhóm tái dùng một database tồn tại lâu nhưng cần phát hiện migration drift; cần xác định khi nào tạo schema mới và khi nào đối chiếu schema thực tế như thế nào?
Một hành vi quan trọng chỉ lỗi dưới hai giao dịch đồng thời, còn unit test tuần tự đều xanh; cần thiết kế test concurrency trên database đích và các điều kiện thành công, rollback như thế nào?
Đội phát triển cần xác nhận rằng một repository không tự ghi ngoài phạm vi transaction caller sở hữu; cần thiết kế test với begin, flush, rollback và đọc bằng Session độc lập ra sao?
Trước khi tích hợp vào CLI hay dịch vụ web, nhóm muốn bàn giao tầng lưu trữ SQLAlchemy 2.x có thể thay thế adapter; cần xác định hợp đồng repository, quản lý Session, migration và bộ kiểm thử độc lập tối thiểu nào?
