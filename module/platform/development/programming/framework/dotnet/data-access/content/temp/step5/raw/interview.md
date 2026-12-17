Trong ADO.NET, bạn lựa chọn DbConnection và provider như thế nào khi ứng dụng phải làm việc với SQL Server và PostgreSQL?
Khi các môi trường phát triển, kiểm thử và sản xuất dùng connection string khác nhau, bạn quản lý bí mật và cấu hình kết nối ra sao?
Bạn giải thích connection pooling trong ADO.NET và những điều kiện nào khiến kết nối không được tái sử dụng như dự kiến?
Nếu số kết nối đang dùng tăng liên tục sau mỗi request, bạn điều tra việc đóng connection và giải phóng reader như thế nào?
Bạn thiết kế DbCommand với tham số có kiểu dữ liệu và kích thước phù hợp để tránh SQL injection lẫn ép kiểu bất lợi ra sao?
Khi một truy vấn tìm khách hàng được ghép chuỗi từ ô nhập, bạn sửa lớp truy cập dữ liệu để bảo đảm tham số hóa như thế nào?
Nếu kiểu tham số do ADO.NET suy luận không khớp kiểu cột có index, bạn kiểm tra ảnh hưởng lên execution plan ra sao?
Bạn xác định CommandTimeout cho một truy vấn báo cáo dài mà không che giấu vấn đề hiệu năng hoặc làm treo request như thế nào?
Khi truy vấn trả về hàng triệu bản ghi, bạn đọc dữ liệu tuần tự bằng DbDataReader để giảm lượng RAM giữ đồng thời ra sao?
Bạn phân biệt giá trị NULL của cơ sở dữ liệu với giá trị mặc định của kiểu C# khi đọc cột bằng DataReader như thế nào?
Bạn quản lý vòng đời DbConnection, DbCommand và DbDataReader bằng using hoặc await using để tránh rò rỉ tài nguyên ra sao?
Nếu người dùng hủy một HTTP request giữa lúc truy vấn đang chạy, bạn truyền CancellationToken xuống các API truy cập dữ liệu như thế nào?
Khi stored procedure trả về hai result set với cấu trúc khác nhau, bạn duyệt và ánh xạ các kết quả bằng ADO.NET ra sao?
Nếu mã đọc DataReader dựa vào ordinal cột nhưng câu SELECT bị đổi thứ tự, bạn thiết kế mapping để giảm lỗi như thế nào?
Bạn sử dụng DbTransaction cho thao tác ghi đơn hàng và chi tiết đơn sao cho lỗi ở bước thứ hai có thể rollback cả hai ra sao?
Khi một bước trong transaction ADO.NET thất bại nhưng connection vẫn mở, bạn phân biệt rollback rõ ràng với việc chỉ đóng connection như thế nào?
Bạn phân biệt thời điểm sử dụng ExecuteReader, ExecuteScalar và ExecuteNonQuery trong một repository ADO.NET như thế nào?
Nếu stored procedure có output parameter và return code, bạn xử lý việc lấy giá trị sau khi thực thi lệnh như thế nào?
Khi cần nhập hàng chục nghìn bản ghi, bạn cân nhắc bulk copy hoặc batch thay cho từng INSERT để giảm round-trip ra sao?
Bạn tách phần truy cập SQL theo tính năng đặc thù của provider khỏi giao diện repository dùng chung như thế nào?
Khi mạng bị ngắt ngay sau lệnh COMMIT, bạn xử lý tình huống kết quả ghi không chắc chắn mà không tạo thao tác lặp sai ra sao?
Nếu một repository mở connection mới trong từng phương thức gọi lồng nhau, bạn bảo đảm các thao tác thuộc cùng ranh giới transaction như thế nào?
Bạn xác định trường hợp nào nên dùng Dapper thay cho ADO.NET thuần khi cần giảm mã mapping nhưng vẫn kiểm soát SQL ra sao?
Khi dùng Dapper QueryAsync để đọc DTO, bạn bảo đảm tên alias của cột khớp tên thuộc tính được ánh xạ như thế nào?
Nếu truy vấn JOIN trả hàng bị nhân lên và Dapper ánh xạ lặp cùng đối tượng cha, bạn xử lý de-duplication trong multi-mapping ra sao?
Bạn giải thích vai trò của splitOn trong Dapper khi tách cột kết quả JOIN thành hai đối tượng như thế nào?
Khi truyền danh sách ID vào câu WHERE IN với Dapper, bạn kiểm tra cách mở rộng tham số và giới hạn số tham số của hệ quản trị ra sao?
Bạn dùng DynamicParameters trong Dapper khi cần input, output và kiểu dữ liệu rõ ràng cho stored procedure như thế nào?
Nếu một truy vấn Dapper trả rất nhiều dòng, bạn lựa chọn buffering hay đọc tuần tự và đánh giá vòng đời connection ra sao?
Bạn kết hợp QueryMultiple với nhiều tập kết quả trong cùng round-trip để giảm số lần gọi cơ sở dữ liệu như thế nào?
Khi truy vấn Dapper trả về cột nullable hoặc enum, bạn kiểm tra mapping và các trường hợp giá trị không tương thích ra sao?
Bạn truyền transaction đang mở vào các lệnh ExecuteAsync của Dapper để bảo đảm tính nguyên tử của một nghiệp vụ như thế nào?
Nếu truy vấn Dapper tải từng dòng con sau khi đọc danh sách cha, bạn nhận diện và xử lý vấn đề N+1 như thế nào?
Bạn kiểm soát việc lập câu SQL động theo cột sắp xếp từ người dùng khi tên cột không thể truyền như parameter ra sao?
Khi một API Dapper thay đổi alias của cột, bạn thiết kế kiểm thử để phát hiện DTO bị gán mặc định âm thầm như thế nào?
Bạn quản lý SQL text được viết thủ công trong Dapper để dễ xem xét hiệu năng, phân quyền và thay đổi schema như thế nào?
Bạn phân biệt trách nhiệm của Dapper với ORM đầy đủ về change tracking, quan hệ và migration khi chọn công cụ cho dự án ra sao?
Khi kết hợp Dapper để đọc và EF Core để ghi, bạn xác định cơ chế dùng chung connection hoặc transaction phù hợp như thế nào?
Nếu Dapper đọc dữ liệu không phản ánh thay đổi chưa SaveChanges trong EF Core, bạn giải thích trạng thái bộ nhớ và trạng thái database ra sao?
Bạn xác định thời gian sống phù hợp của DbContext trong ứng dụng ASP.NET Core và rủi ro của việc dùng một instance xuyên nhiều request ra sao?
Khi một DbContext bị dùng đồng thời trong hai tác vụ async, bạn nhận diện lỗi và tổ chức lại ranh giới thao tác như thế nào?
Bạn so sánh cách cấu hình mô hình EF Core bằng convention, data annotation và Fluent API khi tên bảng hoặc khóa khác chuẩn ra sao?
Bạn cấu hình khóa chính tổng hợp và ràng buộc unique index trong EF Core để ngăn dữ liệu trùng ở mức database như thế nào?
Khi quan hệ đơn hàng và dòng đơn có khóa ngoại, bạn lựa chọn delete behavior để tránh xóa dây chuyền ngoài ý muốn ra sao?
Bạn phân biệt owned entity type với entity có vòng đời độc lập khi thiết kế thông tin địa chỉ hoặc cấu hình kèm đối tượng gốc như thế nào?
Khi model có shadow property dùng làm khóa ngoại, bạn kiểm tra cách ánh xạ và truy vấn mà không lẫn với property C# ra sao?
Bạn quyết định khi nào dùng ValueConverter cho một kiểu giá trị miền thay vì lưu chuỗi tùy ý trong cơ sở dữ liệu như thế nào?
Nếu field nullable trong C# khác nullability của cột database, bạn kiểm tra mapping và migration để tránh lỗi ghi dữ liệu ra sao?
Bạn lựa chọn eager loading qua Include, explicit loading hay lazy loading dựa trên nhu cầu dữ liệu và số truy vấn phát sinh như thế nào?
Khi một màn danh sách dùng EF Core gọi thêm truy vấn lấy chi tiết cho từng hàng, bạn phát hiện và sửa N+1 queries ra sao?
Bạn sử dụng projection bằng Select sang DTO để chỉ lấy các cột cần thiết thay vì tải toàn bộ entity graph như thế nào?
Khi Include hai collection làm số dòng JOIN tăng đột biến, bạn đánh giá AsSplitQuery và chi phí round-trip, nhất quán dữ liệu ra sao?
Bạn phân biệt AsNoTracking với truy vấn có tracking khi xây endpoint chỉ đọc và khi cần cập nhật entity như thế nào?
Nếu truy vấn không tracking vẫn cần giữ một instance cho mỗi entity trùng khóa trong kết quả, bạn cân nhắc AsNoTrackingWithIdentityResolution ra sao?
Bạn giải thích cơ chế ChangeTracker của EF Core phát hiện thay đổi thuộc tính và thời điểm SaveChangesAsync ghi xuống database như thế nào?
Khi API nhận một DTO không được tracking từ client, bạn tránh dùng Update khiến mọi cột bị đánh dấu sửa ngoài ý muốn ra sao?
Bạn kiểm soát trường nào được phép cập nhật khi dùng EF Core với yêu cầu PATCH để tránh overposting những thuộc tính nhạy cảm như thế nào?
Nếu DbContext đang tracking entity cũ mà câu ExecuteUpdate thay đổi cùng hàng trong database, bạn ngăn dữ liệu tracked trở nên lỗi thời ra sao?
Bạn lựa chọn ExecuteUpdateAsync hoặc ExecuteDeleteAsync thay vì tải từng entity khi cập nhật số lượng lớn như thế nào?
Khi một LINQ expression không thể dịch sang SQL bởi provider, bạn xác định vị trí truy vấn bị lỗi và cách viết lại như thế nào?
Bạn kiểm tra SQL do EF Core tạo từ LINQ bằng ToQueryString và log có tham số để đánh giá truy vấn nặng như thế nào?
Nếu truy vấn dùng Where sau ToListAsync, bạn giải thích tác động của lọc trên bộ nhớ so với lọc tại database ra sao?
Bạn thiết kế phân trang Skip/Take với thứ tự sắp xếp xác định để tránh bản ghi trùng hoặc bị bỏ sót như thế nào?
Khi dữ liệu có nhiều bản ghi mới chèn giữa các trang, bạn đánh giá keyset pagination thay vì offset pagination ra sao?
Bạn phân biệt FirstOrDefaultAsync và SingleOrDefaultAsync khi dữ liệu có hoặc không có unique constraint như thế nào?
Nếu API truy vấn theo userId và status liên tục, bạn dùng chỉ mục phức hợp và phân tích execution plan để cải thiện tốc độ ra sao?
Bạn cân nhắc compiled query trong EF Core ở trường hợp nào và xác minh lợi ích thực thay vì mặc định bật tối ưu hóa như thế nào?
Khi cần truy vấn SQL thô trong EF Core, bạn sử dụng API tham số hóa để tránh chèn chuỗi dữ liệu người dùng ra sao?
Bạn đánh giá rủi ro của FromSqlRaw khi phần chuỗi SQL chứa tên bảng hoặc điều kiện động do client cung cấp như thế nào?
Bạn thiết kế global query filter để ẩn dữ liệu đã soft-delete mà vẫn có lối truy vấn quản trị phù hợp như thế nào?
Khi hệ thống đa tenant dùng cùng database, bạn bảo đảm tenant filter không bị bỏ qua trên các đường đọc và cập nhật ra sao?
Bạn phân biệt SaveChangesAsync với một transaction mở tường minh khi nghiệp vụ có nhiều lần lưu và truy vấn xen kẽ như thế nào?
Nếu SaveChangesAsync của EF Core ném DbUpdateException do unique constraint, bạn phân loại lỗi và phản hồi nghiệp vụ ra sao?
Bạn cấu hình property concurrency token hoặc rowversion trong EF Core để phát hiện hai người cùng sửa một hàng như thế nào?
Khi SaveChangesAsync ném DbUpdateConcurrencyException, bạn lựa chọn tải lại, hợp nhất hay yêu cầu người dùng xử lý xung đột như thế nào?
Bạn xác định thông tin bản gốc, giá trị hiện tại và giá trị trong database để hỗ trợ giải quyết optimistic concurrency trong EF Core ra sao?
Nếu một API kiểm tra số dư rồi cập nhật trong hai câu lệnh riêng, bạn phân tích nguy cơ lost update và cách bảo vệ ở database ra sao?
Bạn phân biệt optimistic concurrency với row lock hoặc pessimistic locking khi mức tranh chấp cập nhật tăng cao như thế nào?
Khi hai giao dịch cùng đặt số lượng sản phẩm cuối trong kho, bạn thiết kế ràng buộc và thao tác cập nhật có điều kiện để tránh bán vượt như thế nào?
Bạn lựa chọn isolation level nào cho nghiệp vụ đọc nhiều lần cùng một tập dữ liệu và đánh giá phantom read theo hệ quản trị ra sao?
Bạn giải thích khác biệt giữa Read Committed, Repeatable Read và Serializable khi xử lý hai yêu cầu đồng thời như thế nào?
Nếu database hỗ trợ snapshot isolation hoặc MVCC, bạn xác định ảnh hưởng của snapshot tới tính nhất quán đọc và xung đột ghi như thế nào?
Khi transaction bị deadlock và hệ quản trị chọn một bên rollback, bạn tổ chức retry với giới hạn và bảo đảm idempotency ra sao?
Bạn xác định thứ tự khóa tài nguyên ổn định để giảm deadlock khi hai giao dịch cập nhật nhiều bảng như thế nào?
Khi dùng ExecutionStrategy của EF Core có retry, bạn phối hợp retry với transaction tự mở để tránh thực thi lại sai ranh giới ra sao?
Bạn phân biệt lỗi kết nối tạm thời có thể retry với lỗi vi phạm ràng buộc dữ liệu không nên retry tự động như thế nào?
Nếu request timeout sau lệnh ghi nhưng server đã commit, bạn thiết kế khóa idempotency để thử lại an toàn như thế nào?
Khi một nghiệp vụ cần cập nhật database và phát sự kiện ra message broker, bạn đánh giá transactional outbox để tránh mất sự kiện như thế nào?
Bạn so sánh dùng TransactionScope với DbTransaction trong mã async và kiểm tra khả năng hỗ trợ của provider ra sao?
Bạn tổ chức transaction xuyên hai DbContext dùng chung database sao cho không vô tình tạo hai commit độc lập như thế nào?
Nếu thao tác trong transaction giữ lock lâu vì gọi dịch vụ ngoài, bạn tái cấu trúc ranh giới để giảm thời gian khóa như thế nào?
Bạn đo thời gian chờ lock và thời gian thực thi lệnh để phân biệt nghẽn đồng thời với truy vấn thiếu index ra sao?
Khi một transaction chỉ đọc báo cáo nhưng khóa ảnh hưởng ghi dữ liệu, bạn kiểm tra isolation và tính năng MVCC của hệ quản trị ra sao?
Bạn quyết định lúc nào transaction cần commit, rollback hoặc dùng savepoint khi có nhiều bước có thể phục hồi như thế nào?
Khi ứng dụng triển khai trên SQL Server nhưng test dùng SQLite, bạn xác định khác biệt về kiểu dữ liệu, SQL và transaction nào phải kiểm tra lại ra sao?
Bạn giải thích vai trò của migration và model snapshot trong EF Core khi lược đồ C# thay đổi qua nhiều phiên bản như thế nào?
Khi thêm một property bắt buộc cho bảng đang có dữ liệu, bạn thiết kế default hoặc backfill trước khi áp NOT NULL ra sao?
Bạn sử dụng migration script được review trước khi chạy trên production thay vì tự áp mọi thay đổi lúc ứng dụng khởi động như thế nào?
Nếu hai phiên bản ứng dụng cũ và mới chạy song song khi triển khai, bạn tổ chức expand-contract migration để tương thích tạm thời ra sao?
Khi đổi tên cột trong EF Core migration, bạn kiểm tra khả năng scaffold thành drop/add gây mất dữ liệu và điều chỉnh ra sao?
Bạn chuẩn bị cách rollback khi migration có bước chuyển đổi dữ liệu không thể đảo ngược bằng Down đơn giản như thế nào?
Nếu bảng chứa hàng trăm triệu dòng, bạn đánh giá chi phí lock và thời gian tạo index trước khi triển khai migration ra sao?
Bạn xác định khả năng migration chạy trong transaction hay có câu lệnh DDL không cho phép transaction tùy provider như thế nào?
Khi migration ở production thất bại giữa chừng, bạn kiểm tra trạng thái schema và bảng lịch sử migration trước khi chạy lại ra sao?
Bạn phát hiện schema drift khi DBA đã sửa bảng trực tiếp khác với migration history của ứng dụng như thế nào?
Bạn phân biệt EnsureCreated với Migrate trong EF Core và giải thích vì sao không trộn chúng trong quy trình triển khai schema ra sao?
Khi thay đổi quan hệ và cascade delete qua migration, bạn lập kiểm thử dữ liệu cũ và khóa ngoại trước lúc áp dụng như thế nào?
Bạn lựa chọn cách seeding dữ liệu tham chiếu cố định và tránh đưa dữ liệu biến động của người dùng vào migration như thế nào?
Nếu nâng cấp phiên bản EF Core khiến SQL sinh ra thay đổi, bạn thiết kế kiểm tra tương thích với provider và database hiện hành ra sao?
Bạn kiểm tra thứ tự triển khai ứng dụng và migration để tránh downtime khi nhiều instance khởi động đồng thời như thế nào?
Khi dùng migration bundle hoặc script SQL, bạn ghi nhận phiên bản build, người phê duyệt và kết quả áp dụng để phục vụ kiểm toán ra sao?
Bạn xác định phiên bản database đích và các tính năng riêng của provider trước khi tạo index, computed column hoặc kiểu JSON như thế nào?
Nếu migration thay đổi precision của cột decimal chứa tiền, bạn kiểm tra mất độ chính xác và dữ liệu lịch sử trước khi áp dụng ra sao?
Bạn xây dựng integration test trên database thật hoặc container để kiểm tra constraint, transaction và migration khác với EF Core InMemory như thế nào?
Khi test repository dùng SQLite in-memory nhưng production dùng PostgreSQL, bạn xác định phần hành vi SQL nào có thể cho kết quả khác nhau ra sao?
Bạn tổ chức dữ liệu seed và cleanup cho test song song để mỗi ca kiểm thử không làm nhiễu transaction của ca khác như thế nào?
Bạn xác minh timeout và cancellation của lệnh ADO.NET, Dapper và EF Core bằng integration test thay vì chỉ mock repository như thế nào?
Bạn đo số truy vấn SQL, thời gian chờ connection và execution plan để so sánh hiệu năng giữa Dapper và EF Core trên cùng dữ liệu ra sao?
Nếu endpoint chậm chỉ ở production, bạn phân tích tác động của kích thước dữ liệu, statistics, index và connection pool như thế nào?
Bạn tổ chức logging và tracing SQL với correlation ID nhưng không ghi nguyên mật khẩu, token hoặc tham số nhạy cảm ra sao?
Bạn quản lý quyền của tài khoản database theo nguyên tắc tối thiểu để ứng dụng không tự có quyền sửa schema trong runtime như thế nào?
Khi thay đổi query hoặc migration, bạn xây dựng bộ kiểm thử hồi quy về kết quả, race condition và hiệu năng trên dữ liệu đại diện như thế nào?
Bạn xác định tiêu chí chọn ADO.NET, Dapper hay EF Core cho một module dựa trên quyền kiểm soát SQL, tốc độ phát triển và chi phí bảo trì ra sao?
