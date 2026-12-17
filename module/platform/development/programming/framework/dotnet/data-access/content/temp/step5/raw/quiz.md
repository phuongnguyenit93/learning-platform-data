Một lệnh UPDATE dùng ADO.NET chỉ cần biết số hàng chịu tác động; nên gọi phương thức nào?
A. ExecuteReader trả luồng bản ghi để duyệt dữ liệu.
B. ExecuteNonQuery nhận số hàng chịu tác động.
C. ExecuteScalar lấy giá trị đầu của tập kết quả.
D. DataAdapter.Fill nạp toàn bộ dữ liệu vào bảng.
Đáp án đúng: B

Một câu SELECT COUNT(*) dùng DbCommand và chỉ trả một số; thao tác nào phù hợp?
A. ExecuteScalar đọc giá trị đơn từ kết quả.
B. ExecuteReader đọc từng hàng rồi từng cột.
C. ExecuteNonQuery chỉ lấy tổng hàng chịu tác động.
D. DataAdapter.Fill luôn tạo dữ liệu DataTable.
Đáp án đúng: A

Một bảng có hàng triệu dòng, app muốn đọc tuần tự bằng ADO.NET thay vì nạp hết vào RAM; dùng gì?
A. DbDataReader đọc tuần tự từng dòng kết quả.
B. DataTable chứa sẵn mọi hàng trong vùng nhớ.
C. DataSet giữ nhiều bảng đã tải về bộ nhớ.
D. DbParameter chứa toàn bộ kết quả SELECT.
Đáp án đúng: A

Giá trị filter lấy từ biểu mẫu phải đưa vào truy vấn SQL; thao tác nào giảm nguy cơ SQL injection?
A. Nối chuỗi SQL rồi loại dấu nháy đơn.
B. Thêm tham số với giá trị và kiểu dữ liệu.
C. Dùng nội suy chuỗi để tạo toàn bộ lệnh.
D. Escape đầu vào trong JavaScript phía client.
Đáp án đúng: B

Truy vấn lọc theo cột datetime trên SQL Server, việc gán tham số nên ưu tiên điều gì?
A. Kiểu tham số phù hợp kiểu cột đích.
B. Mọi tham số đều dùng chuỗi NVARCHAR lớn.
C. Tham số được đưa vào tên cột trong SQL.
D. Tham số chỉ lấy kiểu từ cấu hình giao diện.
Đáp án đúng: A

Một cột database trả NULL, nhưng code C# lại dùng so sánh trực tiếp với null cho giá trị đọc từ ADO.NET; cần xét gì?
A. null của C# luôn đồng nghĩa DBNull ở mọi cột.
B. DBNull.Value thể hiện NULL trong dữ liệu ADO.NET.
C. string.Empty thể hiện mọi SQL NULL được trả.
D. default(DateTime) luôn biểu diễn SQL NULL.
Đáp án đúng: B

Sau nhiều lần đọc SQL, pool connection bị cạn dù SELECT chạy nhanh; nên kiểm tra vòng đời đối tượng nào?
A. DbParameter và tên bảng phải được đổi sau SELECT.
B. DataTable phải tạo mới sau mỗi lần truy cập.
C. DbCommand phải được giữ trong static cache lâu dài.
D. DbConnection và DbDataReader phải được giải phóng.
Đáp án đúng: D

Một kết nối mở rồi đóng nhiều lần trong request, nhóm lo việc tạo kết nối vật lý mới mỗi lần; cơ chế nào có thể tái sử dụng?
A. TransactionScope giữ mọi kết nối mãi mãi.
B. DataTable cache mọi phiên đăng nhập database.
C. DbDataReader tự chia sẻ một phiên đọc chung.
D. Connection pooling quản lý kết nối vật lý.
Đáp án đúng: D

Một ứng dụng chỉ gọi ExecuteReader rồi không đọc đến cuối nhưng vẫn muốn chạy command khác trên cùng kết nối; điều gì cần xét?
A. Chỉ gán lại CommandText trên command cũ.
B. Tạo thêm DbParameter để reader tự đóng.
C. Đóng hoặc giải phóng reader khi đã đủ dữ liệu.
D. Chuyển reader thành null mà không dispose.
Đáp án đúng: C

Một truy vấn có thể chạy lâu, người dùng hủy thao tác trước khi nhận kết quả; API async nên hỗ trợ gì?
A. CancellationToken chỉ đổi trạng thái nút Cancel.
B. CancellationToken truyền tới lệnh truy vấn hỗ trợ.
C. CommandTimeout đặt bằng 0 để ngừng truy vấn.
D. Task.Delay thay việc truyền tín hiệu hủy tới DB.
Đáp án đúng: B

Một câu INSERT dùng tham số output nhận ID do stored procedure trả về; cần thiết lập thuộc tính nào của DbParameter?
A. DbType là String cho mọi cột định danh.
B. IsNullable là false cho mọi tham số SQL.
C. SourceColumn làm SQL tự phát lại giá trị.
D. Direction là Output để đọc giá trị đầu ra.
Đáp án đúng: D

Một truy vấn ADO.NET trả hai result set, code chỉ xử lý result set đầu; thao tác nào giúp sang phần tiếp?
A. DbDataReader.Read tự chuyển sang result set khác.
B. DbDataReader.NextResult chuyển tập kết quả.
C. DbConnection.Open tự gộp hai result set.
D. DbCommand.Cancel tự chuyển tập kết quả.
Đáp án đúng: B

Một command đặt CommandTimeout=30, nhóm vẫn gặp lỗi timeout ở thời gian mở kết nối; nguyên nhân nào cần phân biệt?
A. Command timeout luôn bao cả thời gian mở socket.
B. Connection timeout khác thời hạn chạy command.
C. Transaction timeout luôn bằng connection timeout.
D. Reader timeout chỉ phụ thuộc kích thước font.
Đáp án đúng: B

Dapper được dùng để chạy SELECT và ánh xạ kết quả về danh sách Customer; phương thức nào phù hợp?
A. Execute<Customer> để ánh xạ nhiều bản ghi.
B. QuerySingle<Customer> để ánh xạ nhiều bản ghi.
C. Query<Customer> để ánh xạ nhiều bản ghi.
D. ExecuteScalar<Customer> để ánh xạ nhiều bản ghi.
Đáp án đúng: C

Dapper chạy UPDATE và app cần số hàng chịu tác động thay vì object; phương thức nào phù hợp?
A. Execute trả số hàng bị tác động theo lệnh.
B. Query trả một chuỗi bản ghi đã được ánh xạ.
C. QueryFirst trả dòng đầu tiên sau SELECT.
D. QueryMultiple trả nhiều tập kết quả liên tiếp.
Đáp án đúng: A

Một SELECT theo ID buộc phải trả đúng một hàng; nếu DB trả hai hàng thì cần phát hiện lỗi giả định; dùng gì?
A. QuerySingle<T> yêu cầu đúng một kết quả.
B. QueryFirst<T> lấy hàng đầu nếu có nhiều.
C. QueryFirstOrDefault<T> lấy hàng đầu nếu có.
D. Query<T> ánh xạ mọi hàng rồi tự chọn đầu.
Đáp án đúng: A

Một truy vấn có thể không tìm thấy người dùng, nhưng nếu có thì chỉ được đúng một bản ghi; chọn gì?
A. QueryFirstOrDefault<T> cho không hoặc một hàng.
B. QueryFirst<T> luôn yêu cầu phải có một hàng.
C. Query<T> trả mọi hàng mà không ràng buộc.
D. QuerySingleOrDefault<T> cho không hoặc một hàng.
Đáp án đúng: D

Dapper ánh xạ cột tên đầy đủ từ query SQL vào thuộc tính Name của DTO; cách nào đơn giản nhất?
A. Đổi tên database connection thành Name.
B. Thêm parameter Name vào điều kiện WHERE.
C. Đặt alias SELECT thành Name theo DTO.
D. Bật transaction để đổi tên cột tự động.
Đáp án đúng: C

Một DTO có hai loại dữ liệu quan hệ được JOIN và cần ánh xạ thành hai object liên kết; Dapper hỗ trợ kỹ thuật nào?
A. Multi-mapping cùng tham số splitOn phù hợp.
B. ExecuteScalar cùng tên cột nối mặc định.
C. QuerySingle tự ghép mọi navigation property.
D. Execute tự tự động theo dõi quan hệ object.
Đáp án đúng: A

Stored procedure dùng tham số output để trả mã kết quả; cấu trúc nào tiện quản lý hướng tham số trong Dapper?
A. CommandDefinition tự tạo output cho mọi tham số.
B. DynamicParameters cấu hình hướng Output.
C. QueryFirstOrDefault tự suy ra output từ SQL.
D. QueryMultiple tự lưu output trong result set.
Đáp án đúng: B

Dapper chạy SQL có danh sách ID trong điều kiện IN; cú pháp tham số kiểu collection cho phép điều gì?
A. Dùng SQL nối trực tiếp từng ID vào chuỗi lệnh.
B. Tự tạo bảng tạm persistent cho mọi danh sách.
C. Mở rộng tham số tập hợp thành các phần tử.
D. Dùng transaction thay cho danh sách tham số.
Đáp án đúng: C

Một truy vấn Dapper đặt buffered: false và caller chưa duyệt hết dữ liệu; ràng buộc nào cần nhớ?
A. Đóng kết nối trước khi duyệt để giảm RAM.
B. Giữ kết nối và reader còn sống khi tiếp tục duyệt.
C. Chuyển danh sách sang AsNoTracking của EF Core.
D. Gọi SaveChanges để giải phóng reader Dapper.
Đáp án đúng: B

Một team sửa property trên object nhận từ Dapper rồi mong DB tự được cập nhật khi kết thúc request; nhận định nào đúng?
A. Dapper ghi object khi kết nối bị Dispose cuối request.
B. Dapper tạo ChangeTracker cho mọi query được chạy.
C. Dapper không tự theo dõi rồi ghi thay đổi object.
D. Dapper gửi UPDATE khi property setter được gọi.
Đáp án đúng: C

Cùng một transaction đang mở ở ADO.NET, lệnh Dapper cần thuộc cùng transaction đó; cần truyền gì?
A. Đối tượng transaction vào lời gọi Dapper.
B. Tên connection string vào trường SQL comment.
C. Tên role database vào tham số object Dapper.
D. Một flag buffered để tự vào transaction.
Đáp án đúng: A

Một API chạy QueryAsync nhiều lần nhưng phương thức caller luôn chặn đồng bộ lấy Result; rủi ro nào cần giảm?
A. Tự chuyển mọi request thành transaction serializable.
B. Chặn thread và nguy cơ nghẽn khi tải cao.
C. Tự làm Dapper tracking như DbContext của EF.
D. Đổi các kiểu dữ liệu SQL thành chuỗi tự động.
Đáp án đúng: B

Một query Dapper lấy danh sách khách và với mỗi khách gọi thêm query lấy đơn hàng; vấn đề hiệu năng nào cần kiểm tra?
A. QuerySingle làm mất dữ liệu sau lần gọi đầu.
B. Buffered luôn khóa toàn bộ bảng cho đến cuối.
C. Mô hình N+1 tạo nhiều round trip tới DB.
D. DynamicParameters tự lặp lại lệnh SQL ngầm.
Đáp án đúng: C

Một stored procedure trả thông tin đơn và chi tiết đơn ở hai result set; phương thức Dapper nào tiện đọc cả hai?
A. QueryMultiple rồi đọc các result set lần lượt.
B. ExecuteScalar rồi tự nhận mọi result set.
C. QueryFirst chỉ cần gọi một lần cho cả hai.
D. Execute sẽ trả DTO của cả hai result set.
Đáp án đúng: A

Ứng dụng ASP.NET Core dùng EF Core, mỗi web request cần một đơn vị làm việc ngắn; vòng đời nào thường hợp lý?
A. DbContext scoped theo đơn vị request.
B. DbContext singleton dùng chung mọi request.
C. DbContext static giữ xuyên nhiều request.
D. DbContext transient mới cho mọi entity.
Đáp án đúng: A

Màn danh sách chỉ đọc sản phẩm và không sửa object, lựa chọn nào giảm chi phí tracking?
A. AsTracking trên truy vấn chỉ đọc.
B. AsNoTracking trên truy vấn chỉ đọc.
C. UpdateRange trên các entity vừa đọc.
D. Attach toàn bộ entity sau khi đọc.
Đáp án đúng: B

Một query EF Core cần giữ cùng object instance cho các hàng trùng khóa nhưng không giữ tracking dài hạn; dùng gì?
A. AsNoTracking luôn trả cùng instance cho khóa.
B. AsTracking hoàn toàn không dùng ChangeTracker.
C. AsNoTrackingWithIdentityResolution phù hợp.
D. AsEnumerable tự kích hoạt identity resolution.
Đáp án đúng: C

Một truy vấn LINQ gọi ToList trước khi Where lọc hàng trăm nghìn bản ghi; vấn đề nào xảy ra?
A. Lọc vẫn chắc chắn được chuyển nguyên về SQL.
B. Lọc tự thêm index tương ứng ở database.
C. Lọc tự kết hợp được vào Include trước đó.
D. Lọc diễn ra trên dữ liệu đã materialize.
Đáp án đúng: D

Một truy vấn EF Core chứa AsEnumerable trước phần Where; phần Where phía sau sẽ chạy ở đâu?
A. EF Core luôn chuyển mọi Where phía sau vào SQL.
B. Bộ provider chuyển Where thành trigger database.
C. LINQ chạy ở bộ nhớ ứng dụng sau ranh giới.
D. Migration tự thêm index để chạy Where.
Đáp án đúng: C

Danh sách đơn hàng cần số lượng và tên khách, nhưng code đang Include toàn bộ Customer và Items; tối ưu nào phù hợp?
A. Dùng Include thêm mọi quan hệ liên quan khác.
B. Dùng Select chiếu đúng các trường cần thiết.
C. Dùng AsTracking cho mọi bản ghi cần thống kê.
D. Dùng SaveChangesAsync trước mỗi lần đọc.
Đáp án đúng: B

Một truy vấn EF Core Include hai collection và tạo quá nhiều hàng JOIN lặp; lựa chọn nào đáng thử?
A. AsSingleQuery để tạo thêm JOIN lặp.
B. AsSplitQuery để giảm bùng nổ kết hợp.
C. AsTracking để tự phân tách câu SQL.
D. IgnoreQueryFilters để giảm số JOIN.
Đáp án đúng: B

Một màn danh sách cần tránh N+1 do lazy loading navigation trong vòng lặp; hướng nào phù hợp?
A. Gọi navigation sau khi đã dispose DbContext.
B. Đặt QueryTrackingBehavior thành Tracking toàn cục.
C. Bật lazy loading cho mọi quan hệ hơn nữa.
D. Eager loading hoặc projection theo nhu cầu.
Đáp án đúng: D

Một navigation property chưa được nạp và code yêu cầu tải có chủ đích sau khi đã lấy entity; dạng tải nào phù hợp?
A. Explicit loading thông qua Entry và Load.
B. Global filter tự tải navigation còn thiếu.
C. ValueConverter tự chạy SELECT cho navigation.
D. Shadow property tự tải liên kết còn thiếu.
Đáp án đúng: A

Khi chỉnh thuộc tính entity được query với tracking rồi gọi SaveChangesAsync, EF Core dựa vào gì để phát UPDATE?
A. Migration history phát hiện property đã đổi.
B. DbSet.Local luôn ghi mọi entity vào DB.
C. ChangeTracker xác định trạng thái các entity.
D. Database view tự đồng bộ mọi property.
Đáp án đúng: C

Một entity được tải bằng AsNoTracking rồi sửa thuộc tính, sau đó SaveChanges mà chưa gắn lại; điều gì thường xảy ra?
A. Mọi thay đổi sẽ được ghi vì có khóa chính.
B. EF Core tự tạo trigger UPDATE theo khóa.
C. SaveChanges tự chuyển object sang Added state.
D. Thay đổi chưa được tracker quản lý để lưu.
Đáp án đúng: D

Một bảng lớn cần cập nhật giá cho nhiều record mà không nạp từng entity; tính năng EF Core nào phù hợp?
A. UpdateRange luôn dùng một SQL UPDATE duy nhất.
B. SaveChangesAsync tự xử lý update theo predicate.
C. ExecuteUpdateAsync phát UPDATE theo query.
D. AttachRange tự tạo bulk UPDATE không cần load.
Đáp án đúng: C

Một hệ thống cần xóa nhiều record theo điều kiện và không cần materialize từng entity; tính năng nào phù hợp?
A. RemoveRange tự chuyển thành một lệnh DELETE set.
B. AsNoTracking tự xóa object theo predicate.
C. ChangeTracker.Clear tự xóa row ở database.
D. ExecuteDeleteAsync chạy xóa trực tiếp trên DB.
Đáp án đúng: D

Một query liên tục đọc dữ liệu tenant, cần lọc theo TenantId ở nhiều nơi; cấu hình EF Core nào hỗ trợ mặc định?
A. Global query filter đặt điều kiện trên entity.
B. Database migration gắn filter cho mọi request.
C. ValueConverter áp policy cho mọi endpoint.
D. Lazy loading tự gắn tenant khi đọc navigation.
Đáp án đúng: A

Một query EF Core dùng FromSqlRaw với tên bảng và giá trị lấy từ user nối chuỗi; rủi ro cần xử lý thế nào?
A. Chỉ bọc tên bảng trong dấu nháy để an toàn.
B. Đặt AsNoTracking để loại bỏ SQL injection.
C. Bật ChangeTracker để kiểm tra input SQL.
D. Tham số hóa giá trị, kiểm soát identifier SQL.
Đáp án đúng: D

Một query SQL có giá trị động được viết bằng FormattableString cho EF Core; API nào bảo vệ tham số dữ liệu?
A. FromSqlRaw tự an toàn với mọi nối chuỗi SQL.
B. FromSqlInterpolated tham số hóa các giá trị.
C. AsEnumerable tham số hóa toàn bộ fragment.
D. ToQueryString tự tham số hóa nội dung đầu vào.
Đáp án đúng: B

Entity cần lưu enum Status dưới dạng chuỗi trên database; cơ chế mapping nào có thể dùng?
A. ConcurrencyToken để đổi enum và chuỗi.
B. ValueConverter để đổi enum và chuỗi.
C. QueryFilter để đổi enum và chuỗi.
D. NavigationFixup để đổi enum và chuỗi.
Đáp án đúng: B

Một entity chỉ dùng cho một truy vấn báo cáo và không có khóa, không cần cập nhật qua tracker; cấu hình nào phù hợp?
A. Owned entity type bắt buộc phải tự có khóa.
B. Shadow property tự thêm khóa cho mọi SELECT.
C. Regular entity type không cần định nghĩa khóa.
D. Keyless entity type cho dữ liệu đọc báo cáo.
Đáp án đúng: D

Một đội muốn xem SQL do LINQ query sinh ra mà chưa chạy truy vấn; API EF Core nào hữu ích?
A. SaveChanges tạo SQL SELECT cho truy vấn.
B. EnsureCreated in mọi SQL SELECT ra console.
C. ToQueryString xem lệnh SQL của truy vấn.
D. FindAsync xem lệnh SQL trước khi chạy.
Đáp án đúng: C

Một API danh sách phải lấy trang 3 bằng Skip/Take, nhưng thứ tự không cố định giữa các request; cần thêm gì?
A. OrderBy ổn định kèm khóa phân biệt duy nhất.
B. AsNoTracking để có thứ tự tự nhiên ổn định.
C. Include tất cả quan hệ để cố định thứ tự.
D. SaveChanges để đóng băng vị trí bản ghi.
Đáp án đúng: A

Một bảng ghi liên tục được thêm dòng mới, OFFSET pagination gây trùng/bỏ sót giữa các trang; hướng nào phù hợp?
A. Offset tăng đều và bỏ qua khóa sắp xếp.
B. Dùng Count(*) trước mọi trang để giữ khóa.
C. Keyset pagination theo khóa sắp xếp ổn định.
D. Dùng một DbContext lâu dài qua nhiều người dùng.
Đáp án đúng: C

Một truy vấn EF Core chỉ cần ba cột để tạo DTO, nhưng đang lấy nguyên entity có nhiều cột lớn; cần cân nhắc gì?
A. Tracking thêm tất cả navigation liên quan.
B. Lazy loading cho các cột đơn giản.
C. Transaction Serializable cho mọi SELECT.
D. Projection chỉ lấy các cột thực sự cần.
Đáp án đúng: D

Một điều kiện WHERE áp hàm lên cột IndexedDate trước khi so sánh, khiến index khó dùng; hướng nào tốt hơn?
A. Đổi toàn bộ WHERE thành xử lý client.
B. Áp thêm hàm chuyển kiểu vào cột IndexedDate.
C. So sánh phạm vi trực tiếp trên cột ngày.
D. Chuyển index thành biến local của DbContext.
Đáp án đúng: C

Một truy vấn chậm trong sản xuất nhưng nhanh trên database thử nghiệm ít bản ghi; cần thu thông tin nào?
A. Số dòng mã C# trong repository đang dùng.
B. Tên phương thức repository chứa truy vấn đó.
C. Kích thước ảnh của màn danh sách kết quả.
D. Kế hoạch thực thi và thống kê dữ liệu thực.
Đáp án đúng: D

Một query dùng Include nhiều quan hệ nhưng endpoint chỉ cần một tổng hợp theo khách hàng; cách nào hợp lý?
A. Nạp tất cả entity để tính trên UI client.
B. Bật lazy loading rồi duyệt navigation từng hàng.
C. Gọi SaveChanges trước khi tính thống kê.
D. Thực hiện GroupBy và aggregate ở DB nếu được dịch.
Đáp án đúng: D

ADO.NET cần chuyển tiền giữa hai tài khoản và cả hai lệnh UPDATE phải cùng thành công; cần tổ chức gì?
A. Hai DbConnection độc lập tự commit sau mỗi lệnh.
B. Một DataReader cho từng lệnh UPDATE tài khoản.
C. DbTransaction chung và Commit sau hai lệnh.
D. Hai DbCommand không có transaction rồi ghép log.
Đáp án đúng: C

Một DbCommand thực hiện trong transaction ADO.NET vừa mở trên connection; command cần gắn gì?
A. Thuộc tính CommandTimeout thay cho transaction.
B. Thuộc tính Transaction trỏ đúng transaction.
C. Thuộc tính CommandType trỏ đúng transaction.
D. Thuộc tính UpdatedRowSource thay transaction.
Đáp án đúng: B

Dapper được gọi trong một transaction đã mở và cần tham gia transaction đó; điều gì cần truyền?
A. Transaction tương ứng vào lời gọi Query hoặc Execute.
B. Connection string dưới dạng object parameter.
C. Buffered false cho mọi command trong giao dịch.
D. Giá trị timeout bằng thời gian giao dịch mở.
Đáp án đúng: A

Một luồng nghiệp vụ gọi SaveChangesAsync hai lần, cần tất cả thay đổi cùng rollback nếu bước hai lỗi; cần gì?
A. Dựa vào transaction mặc định của từng lần Save.
B. Dùng AsNoTracking cho mọi entity thay đổi.
C. Gọi ChangeTracker.Clear sau lần Save thứ nhất.
D. Mở transaction bao cả hai lần SaveChanges.
Đáp án đúng: D

Một lần SaveChangesAsync thay đổi nhiều entity ở provider quan hệ, thông thường EF Core bảo đảm điều gì?
A. Các thay đổi trong một lần Save là atomic.
B. Mỗi entity luôn commit ở transaction riêng biệt.
C. Mọi lần Save trên nhiều context đều atomic.
D. Mọi tác vụ ngoài DB cùng rollback với Save.
Đáp án đúng: A

Một hệ thống muốn bảo đảm có thông điệp sau khi commit đơn hàng dù broker tạm ngưng; mẫu thiết kế nào phù hợp?
A. Gửi event trước rồi rollback dữ liệu DB nếu lỗi.
B. Chỉ gửi event bằng fire-and-forget sau Save.
C. Lưu outbox event trong cùng transaction DB.
D. Gọi broker bên trong transaction SQL bình thường.
Đáp án đúng: C

Dưới Read Committed, một transaction đọc lại cùng row và thấy giá trị đổi bởi transaction khác; hiện tượng nào xảy ra?
A. Dirty read từ dữ liệu chưa được commit.
B. Non-repeatable read giữa hai lần đọc.
C. Phantom read chỉ do thêm một bảng mới.
D. Lost update bắt buộc ở mọi lần SELECT.
Đáp án đúng: B

Transaction A đọc danh sách WHERE Amount > 100, transaction B thêm hàng phù hợp rồi A đọc lại thấy thêm hàng; hiện tượng nào?
A. Dirty read từ một INSERT đã rollback.
B. Non-repeatable read trên một row không đổi.
C. Lost update do hai transaction cùng ghi row.
D. Phantom read làm tập bản ghi thay đổi.
Đáp án đúng: D

Hai transaction khóa tài nguyên theo thứ tự ngược nhau, DB phát hiện bế tắc và hủy một transaction; cách xử lý ứng dụng nào hợp lý?
A. Retry có giới hạn cho toàn đơn vị công việc an toàn.
B. Retry vô hạn riêng lệnh SQL cuối bị chặn.
C. Commit nửa giao dịch rồi bỏ qua exception.
D. Tắt mọi transaction để tránh khóa database.
Đáp án đúng: A

Ứng dụng bắt lỗi SQL rồi retry toàn giao dịch tạo đơn hàng; điều kiện nào cần cân nhắc để không ghi trùng?
A. Tăng số row được UpdateRange trong retry.
B. Bảo đảm thao tác retry có tính idempotent.
C. Đổi tên DbContext mỗi lần retry để tránh trùng.
D. Dùng AsNoTracking ngay sau khi rollback.
Đáp án đúng: B

Một transaction cần mức cô lập cao để ngăn các bất thường do thao tác concurrent; việc lựa chọn cần dựa trên gì?
A. Số lượng DbSet được khai báo trong ứng dụng.
B. Loại framework giao diện đang render request.
C. Mức isolation và đặc tính của database provider.
D. Số row được ánh xạ bằng DynamicParameters.
Đáp án đúng: C

Hai người cùng sửa một bản ghi EF Core, muốn phát hiện bản ghi bị đổi từ lúc đọc; cơ chế nào phù hợp?
A. No-tracking query bảo đảm phát hiện mọi thay đổi.
B. Optimistic concurrency token được so khi UPDATE.
C. ExecuteUpdate tự phát hiện conflict theo mặc định.
D. Include navigation ngăn concurrent modification.
Đáp án đúng: B

Dùng SQL Server, cột rowversion được EF Core cấu hình IsRowVersion; công dụng nào chính?
A. Timestamp luôn chứa ngày giờ cập nhật theo UTC.
B. Token tự đổi khi row được cập nhật để kiểm tra xung đột.
C. Rowversion tự khóa tất cả SELECT của transaction.
D. Rowversion tự lưu lại bản cũ để rollback.
Đáp án đúng: B

Khi SaveChanges bị xung đột optimistic concurrency do UPDATE không còn khớp token, exception nào thường được ném?
A. DbUpdateConcurrencyException cho xung đột cập nhật.
B. DbUpdateException cho mọi xung đột theo mặc định.
C. OperationCanceledException cho xung đột token.
D. ObjectDisposedException cho xung đột token.
Đáp án đúng: A

Một ứng dụng cần xử lý DbUpdateConcurrencyException sau khi người khác sửa cùng dữ liệu; hướng nào hợp lý?
A. Retry vô hạn mà không đọc lại dữ liệu trên DB.
B. Lấy dữ liệu mới và quyết định merge hoặc báo conflict.
C. Ghi đè mọi thuộc tính và coi đó là thành công.
D. Tắt concurrency token ở mọi bản ghi trong bảng.
Đáp án đúng: B

Dapper thực hiện UPDATE Orders SET Status=@Status WHERE Id=@Id nhưng không xét version; cần thêm gì để phát hiện lost update?
A. Điều kiện ORDER BY theo Status mới của bản ghi.
B. Lệnh SELECT COUNT sau UPDATE bất kể transaction.
C. Tham số output chứa tên của lớp DTO hiện tại.
D. Điều kiện WHERE theo version cũ và kiểm tra affected rows.
Đáp án đúng: D

Một lệnh UPDATE có điều kiện version kỳ vọng ảnh hưởng 0 hàng, ứng dụng không rõ có conflict hay row bị xóa; cách nào phù hợp?
A. Coi mọi trường hợp 0 hàng là đã commit thành công.
B. Ghi bản ghi mới bất kể row còn tồn tại hay không.
C. Truy vấn trạng thái hiện tại để phân biệt nguyên nhân.
D. Tắt transaction để UPDATE tác động lại hàng.
Đáp án đúng: C

Một client gửi entity detached đã sửa lên API, EF Core dùng concurrency token gốc để kiểm tra; dữ liệu nào cần giữ?
A. Original value của concurrency token đã đọc.
B. Chỉ CurrentValue của token mới do client tạo.
C. Thời điểm máy client bắt đầu gửi request.
D. Chỉ trạng thái navigation khi mở form sửa.
Đáp án đúng: A

Để tránh hai request lấy cùng số thứ tự rồi ghi trùng, hệ thống nên dựa trên biện pháp nào ở DB?
A. Kiểm tra tồn tại ở client trước khi gửi.
B. Dùng biến static chung cho mọi instance.
C. Tăng timeout của SELECT trước khi INSERT.
D. Unique constraint cùng xử lý lỗi cạnh tranh.
Đáp án đúng: D

Nhóm vừa thay đổi model EF Core và cần tạo migration để rà soát schema; lệnh CLI nào phù hợp?
A. dotnet ef database update với tên migration.
B. dotnet ef migrations add với tên migration.
C. dotnet ef migrations list với tên migration.
D. dotnet ef dbcontext info với tên migration.
Đáp án đúng: B

Một migration đã được áp dụng vào database, EF Core thường theo dõi lịch sử đó ở đâu?
A. Bảng lịch sử migration do EF Core quản lý.
B. Cache query của mỗi instance DbContext.
C. Danh sách DbSet được tạo khi khởi động.
D. File JSON chứa dữ liệu kết quả truy vấn.
Đáp án đúng: A

Một cột cũ chứa dữ liệu đang được thay bằng hai cột mới không nullable; chiến lược nào giúp tránh hỏng dữ liệu?
A. Xóa cột cũ ngay rồi tự chờ dữ liệu hồi phục.
B. Đổi tên mọi cột trong một bước không kiểm tra.
C. Triển khai thêm cột, backfill rồi siết ràng buộc.
D. Tắt transaction rồi tạo cột NOT NULL trực tiếp.
Đáp án đúng: C

Một migration đổi tên cột nhưng scaffold tạo DropColumn và AddColumn, trong khi cột có dữ liệu quan trọng; cần xem gì?
A. Giữ DropColumn vì EF Core tự sao lưu dữ liệu.
B. Xóa bảng lịch sử migration để sinh lại cột.
C. Chạy EnsureCreated để bảo toàn dữ liệu cũ.
D. Chỉnh migration thành RenameColumn phù hợp.
Đáp án đúng: D

App chạy trên PostgreSQL nhưng script migration được sinh cho SQL Server; rủi ro nào cần xem xét?
A. Query có thể tự chuyển thành Dapper command.
B. ASP.NET middleware sẽ sửa cú pháp SQL.
C. Migration chỉ có tác dụng trong môi trường debug.
D. SQL và kiểu dữ liệu phụ thuộc database provider.
Đáp án đúng: D

Một bản migration thêm index trên bảng rất lớn và hệ thống cần giảm downtime; cần kiểm tra điều gì?
A. Tần suất vẽ lại UI sau khi thêm index.
B. Phương án tạo index và khóa trên provider đích.
C. Số lượng navigation có trong DbContext.
D. Tên class repository gọi bảng liên quan.
Đáp án đúng: B

Dự án có nhiều instance cùng khởi động và đều tự gọi Database.Migrate(); rủi ro nào cần tránh?
A. Các instance cùng tranh chấp thao tác đổi schema.
B. Các instance tự chia sẻ kết nối được pool cùng lúc.
C. Các instance tự sinh role mới cho mọi user.
D. Các instance tự chạy SELECT trước khi request.
Đáp án đúng: A

Một release cần chạy migration qua deployment pipeline, đội muốn kiểm tra trước SQL sẽ thi hành; cách nào phù hợp?
A. Chạy lại mọi migration trong trình duyệt người dùng.
B. Bật lazy loading khi chạy trên production.
C. Sinh và rà soát script SQL cho provider đích.
D. Dùng AsNoTracking để xem lệnh ALTER TABLE.
Đáp án đúng: C

Một bảng đã được sửa thủ công ở production và schema khác snapshot trong source; rủi ro nào cần quản lý?
A. Schema drift và lịch sử migration không khớp.
B. Tự tăng tracking của entity khi truy vấn.
C. Dapper bỏ qua mọi DbParameter theo mặc định.
D. ChangeTracker tự sửa schema khi SaveChanges.
Đáp án đúng: A

Một migration xóa cột chứa dữ liệu và bản release cần khả năng rollback; cần chuẩn bị gì?
A. Chỉ tạo hàm Down để mọi dữ liệu tự trở lại.
B. Đặt AsTracking để cột không bao giờ bị xóa.
C. Kế hoạch phục hồi dữ liệu vì Down có thể không đủ.
D. Dùng QuerySingle trước lệnh DROP để lưu dữ liệu.
Đáp án đúng: C

Một hệ thống hỗ trợ rolling deployment với bản app cũ và mới chạy đồng thời; thay đổi schema nên theo hướng nào?
A. Thay đổi phá vỡ schema ngay khi node đầu nâng.
B. Xóa mọi cột cũ trước khi phát hành bản mới.
C. Đổi toàn bộ khóa chính trong cùng lần deploy.
D. Expand-contract để hai phiên bản cùng hoạt động.
Đáp án đúng: D

Integration test EF Core chạy bằng InMemory provider, nhưng production dùng PostgreSQL; giới hạn chính nào cần nhớ?
A. InMemory bảo đảm SQL như PostgreSQL production.
B. InMemory có cùng ràng buộc foreign key mặc định.
C. InMemory luôn sinh execution plan như provider thật.
D. InMemory không thay thế kiểm thử SQL và transaction thật.
Đáp án đúng: D

Một app xử lý lỗi deadlock bằng retry, nhưng kết quả đôi khi ghi trùng dữ liệu; test cần tái hiện điều gì?
A. Thời gian render giao diện sau khi commit.
B. Tên tham số DbCommand trên mỗi request.
C. Sự cố giữa commit và xác nhận kết quả kèm retry.
D. Kích thước danh sách đối tượng trong tracker.
Đáp án đúng: C

Một request tạo nhiều record trong một transaction, bước thứ hai lỗi và vẫn thấy record bước một; bài test cần xác minh gì?
A. Dữ liệu đầu vào được serialize thành JSON.
B. Trình ghi log có thấy exception hay không.
C. Rollback thật trên database sau lỗi giữa giao dịch.
D. Thời gian sống của DbContext trong DI.
Đáp án đúng: C

Một raw SQL dùng tham số nhưng tên bảng được ghép từ input client; biện pháp nào phù hợp?
A. Whitelist identifier hợp lệ trước khi ghép SQL.
B. Dùng DbParameter trực tiếp thay tên bảng trong SQL.
C. Gọi AsNoTracking để bỏ qua SQL injection.
D. Đặt timeout thấp để ngăn identifier xấu.
Đáp án đúng: A

Một hệ thống cần log câu SQL chậm nhưng dữ liệu cá nhân có thể nằm trong tham số; cách quan sát nào phù hợp?
A. Ghi thời gian và metadata, tránh log giá trị nhạy cảm.
B. Bật log mọi giá trị tham số ở mức Info cho production.
C. Ghi connection string nguyên vẹn vào log khi lỗi.
D. Ghi toàn bộ kết quả SELECT để đo thời gian.
Đáp án đúng: A
