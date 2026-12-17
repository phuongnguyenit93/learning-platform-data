Bạn sẽ quyết định dùng SQLAlchemy Core hay ORM cho một tầng lưu trữ Python có cả truy vấn tổng hợp lớn và thao tác theo đối tượng nghiệp vụ dựa trên những tiêu chí nào?
Một dự án đang dùng kiểu truy vấn ORM cũ và muốn thống nhất với SQLAlchemy 2.x, bạn sẽ tổ chức việc chuyển sang các câu lệnh select và thực thi thống nhất như thế nào?
Khi định nghĩa mô hình người dùng bằng DeclarativeBase, Mapped và mapped_column trong SQLAlchemy 2.x, bạn sẽ thể hiện kiểu Python, khả năng null và khóa chính thế nào để tránh bất nhất?
Hai bảng đơn hàng và dòng đơn cần khóa ngoại và ràng buộc duy nhất theo mã dòng trong từng đơn, bạn sẽ biểu diễn và kiểm thử các ràng buộc này ở tầng mô hình như thế nào?
Một hệ thống có nhiều bảng và cần quy ước tên nhất quán cho khóa ngoại, chỉ mục và ràng buộc duy nhất, bạn sẽ xây dựng naming convention trong MetaData để hỗ trợ migration ra sao?
Khi thiết kế quan hệ một-nhiều giữa đơn hàng và dòng đơn, bạn sẽ chọn cách khai báo relationship và back_populates thế nào để điều hướng đối tượng rõ ràng?
Một đơn hàng có thể tham gia nhiều chương trình và mỗi lần tham gia có ngày hiệu lực riêng, bạn sẽ chọn bảng liên kết có thuộc tính thay vì quan hệ nhiều-nhiều đơn giản như thế nào?
Một bản ghi chỉ được tồn tại trong phạm vi đối tượng cha, bạn sẽ phân biệt cascade của ORM, delete-orphan và quy tắc xóa tại cơ sở dữ liệu khi thiết kế vòng đời dữ liệu ra sao?
Đơn hàng được phép có nhiều dòng nhưng mỗi mã SKU chỉ xuất hiện một lần trong mỗi đơn, bạn sẽ chọn ràng buộc ở cơ sở dữ liệu và kiểm tra lỗi vi phạm như thế nào?
Một cột có giá trị mặc định ở phía Python khác với giá trị mặc định của cơ sở dữ liệu, bạn sẽ đánh giá tác động lên các bản ghi được tạo ngoài ORM và cách đọc lại sau INSERT ra sao?
Khi xây dựng truy vấn Core để tổng hợp doanh thu theo khách hàng với nhiều dòng đơn, bạn sẽ xác định JOIN, GROUP BY và phép tổng hợp nào để tránh nhân bản số tiền?
Một truy vấn nối ba bảng có quan hệ một-nhiều khiến kết quả trả về nhiều dòng cho cùng đơn hàng, bạn sẽ nhận diện hạt kết quả và sửa truy vấn thế nào trước khi chuyển sang đối tượng ORM?
Với một truy vấn có thể không trả dòng nào hoặc trả nhiều dòng, bạn sẽ phân biệt cách xử lý kết quả khi dùng scalar_one, scalar_one_or_none và scalars như thế nào?
Một trang danh sách chỉ cần mã và tên sản phẩm, bạn sẽ chọn truy vấn cột Core hay tải toàn bộ đối tượng ORM và cân nhắc chi phí truyền dữ liệu ra sao?
Báo cáo cho phép lọc theo chuỗi do người dùng nhập, bạn sẽ dùng tham số ràng buộc thay cho ghép trực tiếp SQL như thế nào để bảo toàn an toàn truy vấn?
Khi cùng một mô hình được triển khai trên SQLite để thử nghiệm và PostgreSQL trong vận hành, bạn sẽ xác định các khác biệt kiểu dữ liệu và cú pháp SQL cần kiểm chứng ra sao?
Một cột thời gian được ghi từ nhiều múi giờ nhưng báo cáo cần so sánh thứ tự sự kiện, bạn sẽ lựa chọn kiểu thời gian và quy ước UTC khi lưu qua SQLAlchemy như thế nào?
Một cột JSON cần lọc theo thuộc tính bên trong trên PostgreSQL, bạn sẽ xem xét khả năng hỗ trợ của dialect và giới hạn di chuyển sang hệ quản trị khác ra sao?
Bạn sẽ phân biệt trách nhiệm của Engine, Connection và Session trong SQLAlchemy 2.x khi tổ chức mã cho một tầng dữ liệu độc lập như thế nào?
Hai truy vấn trong cùng Session cùng lấy một hàng theo khóa chính, bạn sẽ giải thích vai trò identity map và cách xác nhận đối tượng đang phản ánh dữ liệu mới nhất ra sao?
Một đối tượng mới được thêm vào Session nhưng chưa commit, bạn sẽ mô tả khác biệt giữa add, flush và commit cũng như thời điểm có thể đọc khóa do cơ sở dữ liệu cấp như thế nào?
Một truy vấn SELECT vô tình kích hoạt autoflush và gửi bản ghi đang sửa xuống cơ sở dữ liệu trước khi lập báo cáo, bạn sẽ chẩn đoán và kiểm soát hành vi này ra sao?
Bạn sẽ mô tả các trạng thái transient, pending, persistent và detached của một đối tượng ORM để giải thích lỗi khi cập nhật ngoài Session như thế nào?
Sau commit, ứng dụng đọc một thuộc tính đã bị expire trong khi Session đã đóng, bạn sẽ xác định nguyên nhân và lựa chọn cách lấy dữ liệu cần thiết trước khi đóng như thế nào?
Một đối tượng ORM được tạo trong Session A rồi chuyển sang Session B để cập nhật, bạn sẽ xử lý trạng thái detached và vai trò của merge thế nào để tránh xung đột?
Một nghiệp vụ tạo đơn, trừ số dư và ghi lịch sử phải thành công hoặc thất bại cùng nhau, bạn sẽ đặt ranh giới transaction và điều phối commit, rollback ở lớp nào?
Một lần flush gây IntegrityError do khóa duy nhất bị vi phạm, bạn sẽ giải thích trạng thái Session sau lỗi và cách khôi phục trước khi thực hiện truy vấn tiếp theo như thế nào?
Một bước nhập dữ liệu cho phép bỏ qua từng bản ghi lỗi nhưng giữ các bản ghi hợp lệ trong giao dịch lớn, bạn sẽ cân nhắc SAVEPOINT và begin_nested như thế nào?
Hai tác vụ cùng cập nhật số lượng tồn của một bản ghi, bạn sẽ phân tích nguy cơ ghi đè thay đổi và lựa chọn kiểm soát phiên bản hoặc khóa hàng ra sao?
Một tác vụ giữ transaction mở trong lúc gọi dịch vụ bên ngoài bị chậm, bạn sẽ đánh giá tác động lên khóa, kết nối và thiết kế ranh giới giao dịch như thế nào?
Trong một báo cáo đọc nhiều bảng, dữ liệu bị thay đổi giữa hai câu SELECT, bạn sẽ phân biệt các mức cô lập giao dịch và kiểm chứng hành vi theo hệ quản trị như thế nào?
Một nghiệp vụ cần đọc rồi cập nhật hàng đang bị nhiều worker cạnh tranh, bạn sẽ xem xét SELECT FOR UPDATE và các giới hạn theo dialect để bảo đảm tính nhất quán ra sao?
Bạn sẽ tổ chức vòng đời Session theo từng đơn vị công việc thay vì dùng một Session toàn cục cho nhiều tác vụ đồng thời như thế nào?
Một Session sống lâu trả về giá trị cũ dù cơ sở dữ liệu đã được sửa bởi tiến trình khác, bạn sẽ giải thích cơ chế cache mức đối tượng và chọn refresh hoặc expire ra sao?
Khi xử lý hàng nghìn đối tượng ORM trong một phiên, bạn sẽ phát hiện bộ nhớ tăng do identity map và thiết kế cách xử lý theo lô như thế nào?
Một hàm repository nhận đối tượng được tải từ Session đã đóng, bạn sẽ thiết kế hợp đồng dữ liệu trả về để tránh phụ thuộc vào lazy loading ngoài ranh giới lưu trữ ra sao?
Khi chuyển tầng truy cập dữ liệu sang bất đồng bộ, bạn sẽ cấu hình async engine, driver tương thích và AsyncSession khác với bản đồng bộ như thế nào?
Hai coroutine đồng thời dùng chung một AsyncSession để thêm và sửa dữ liệu, bạn sẽ phân tích rủi ro trạng thái giao dịch và quy tắc sở hữu Session theo tác vụ ra sao?
Một đoạn mã AsyncSession truy cập quan hệ chưa tải và phát sinh lỗi liên quan đến I/O ngầm, bạn sẽ truy tìm nguyên nhân và chọn chiến lược tải quan hệ chủ động ra sao?
Bạn sẽ đặt ranh giới async transaction thế nào để một chuỗi thao tác nhiều bảng chỉ commit khi tất cả bước đã hoàn tất và rollback khi xảy ra lỗi?
Sau khi commit trong AsyncSession, ứng dụng cần đọc thuộc tính để tạo kết quả trả về, bạn sẽ cân nhắc expire_on_commit và cách tránh truy vấn bất đồng bộ phát sinh ngầm ra sao?
Một tác vụ async chạy truy vấn chậm nhưng bị hủy giữa chừng, bạn sẽ bảo đảm Session, transaction và kết nối được kết thúc an toàn như thế nào?
Trang danh sách tải 100 đơn hàng rồi truy cập khách hàng của từng đơn, làm phát sinh hơn 100 truy vấn bổ sung, bạn sẽ phát hiện và giải quyết vấn đề N+1 như thế nào?
Một trang cần tải đơn hàng cùng nhiều dòng đơn, bạn sẽ so sánh selectinload và joinedload về số truy vấn, số dòng truyền về và đặc điểm quan hệ như thế nào?
Khi dùng joinedload trên một collection và truy vấn trả nhiều dòng vật lý cho cùng đối tượng cha, bạn sẽ giải thích việc xử lý kết quả duy nhất để tránh nhân bản đối tượng ra sao?
Một quan hệ ORM không nên bị truy cập ngoài các truy vấn đã thiết kế, bạn sẽ dùng cơ chế ngăn lazy loading ngoài ý muốn để kiểm tra ranh giới repository như thế nào?
Một truy vấn lọc đơn hàng theo thuộc tính khách và đồng thời tải chi tiết quan hệ, bạn sẽ phân biệt JOIN phục vụ điều kiện lọc với tùy chọn eager loading ra sao?
Một dashboard bị chậm do truy vấn ORM trả hàng chục nghìn dòng không cần thiết, bạn sẽ ưu tiên giới hạn cột, lọc phía cơ sở dữ liệu và phân trang theo tiêu chí nào?
Một truy vấn phân trang bằng OFFSET ngày càng chậm khi đi sâu vào lịch sử giao dịch, bạn sẽ so sánh với phân trang dựa trên khóa có thứ tự ổn định như thế nào?
Bạn sẽ dùng log SQL, thời gian truy vấn và kế hoạch thực thi từ cơ sở dữ liệu để phân biệt chậm do ORM, JOIN hay thiếu chỉ mục ra sao?
Một truy vấn thường lọc theo mã khách và sắp xếp theo ngày tạo, bạn sẽ đánh giá chỉ mục tổng hợp cùng chi phí cập nhật chỉ mục khi dữ liệu tăng như thế nào?
Khi cập nhật hàng loạt bản ghi bằng Core mà Session đang giữ đối tượng ORM tương ứng, bạn sẽ giải quyết nguy cơ trạng thái trong bộ nhớ không đồng bộ với cơ sở dữ liệu ra sao?
Một tác vụ nhập hàng chục nghìn bản ghi cần tốc độ cao nhưng vẫn phải kiểm tra ràng buộc và quan hệ, bạn sẽ so sánh thao tác bulk với thêm từng đối tượng ORM như thế nào?
Dịch vụ chạy với số lượng tác vụ đồng thời tăng cao và liên tục chờ lấy kết nối, bạn sẽ đọc các chỉ số pool_size, max_overflow, pool_timeout và giới hạn kết nối của cơ sở dữ liệu ra sao?
Một kết nối trong pool bị máy chủ cơ sở dữ liệu đóng sau thời gian nhàn rỗi, bạn sẽ cân nhắc kiểm tra kết nối trước khi dùng và tái tạo kết nối như thế nào?
Một bài kiểm thử tạo nhiều Engine nhưng không giải phóng chúng, khiến kết nối còn tồn tại sau khi bài thử kết thúc, bạn sẽ thiết kế vòng đời dispose và cleanup ra sao?
Bạn sẽ bảo vệ thông tin đăng nhập cơ sở dữ liệu và hạn chế dữ liệu nhạy cảm bị lộ trong log câu lệnh SQL khi cấu hình tầng lưu trữ như thế nào?
Khi khởi tạo Alembic cho dự án có nhiều mô hình ORM, bạn sẽ tổ chức target_metadata và việc import mô hình để autogenerate nhận ra đầy đủ schema ra sao?
Một lệnh autogenerate đề xuất xóa cột cũ rồi thêm cột mới sau khi đổi tên thuộc tính ORM, bạn sẽ kiểm tra và chỉnh migration để bảo toàn dữ liệu như thế nào?
Một migration thêm cột NOT NULL vào bảng đã có hàng triệu bản ghi, bạn sẽ thiết kế các bước mở rộng schema, điền dữ liệu và áp ràng buộc để giảm rủi ro triển khai ra sao?
Hai nhánh phát triển tạo hai revision Alembic cùng xuất phát từ một revision cha, bạn sẽ nhận diện multiple heads và đưa lịch sử migration về trạng thái nhất quán như thế nào?
Một migration thay đổi kiểu cột có thể làm mất dữ liệu khi downgrade, bạn sẽ quyết định phạm vi hỗ trợ quay lui và cách ghi nhận bước không đảo ngược được ra sao?
Một môi trường đã có schema do công cụ khác tạo nhưng chưa có lịch sử Alembic, bạn sẽ xác minh trạng thái trước khi dùng stamp để tránh đánh dấu nhầm bản migration ra sao?
Khi kiểm tra thay đổi schema trước khi triển khai, bạn sẽ kết hợp xem xét script migration, chạy upgrade trên cơ sở dữ liệu thử và đối chiếu cấu trúc sau nâng cấp như thế nào?
Một migration thành công trên PostgreSQL nhưng lỗi trên SQLite vì ALTER TABLE khác nhau, bạn sẽ quyết định chiến lược kiểm thử theo dialect và cách viết migration tương thích ra sao?
Bạn sẽ thiết kế lớp repository và các kiểm thử hành vi lưu trữ để có thể chạy độc lập mà chưa phụ thuộc vào CLI hoặc ứng dụng web như thế nào?
Một bài test dùng SQLite in-memory nhưng môi trường thật dùng PostgreSQL, bạn sẽ xác định các kiểm thử chỉ phù hợp cho logic chung và các kiểm thử bắt buộc chạy trên PostgreSQL ra sao?
Bạn sẽ tổ chức fixture tạo schema, mở transaction cho từng bài kiểm thử và rollback sau khi chạy để bảo đảm các bài kiểm thử không ảnh hưởng lẫn nhau như thế nào?
Một bài kiểm thử repository chạy thành công khi gọi từng trường hợp riêng lẻ nhưng thất bại khi chạy cả bộ, bạn sẽ tìm trạng thái Session, dữ liệu và kết nối còn sót giữa các test ra sao?
Khi kiểm thử AsyncSession, bạn sẽ quản lý vòng đời event loop, async engine và transaction của fixture để không rò kết nối sau khi bài kiểm thử kết thúc như thế nào?
Một bài test ghi bản ghi trùng mã nhưng cơ sở dữ liệu thử không bật thực thi ràng buộc khóa ngoại, bạn sẽ kiểm tra sự khác biệt về ràng buộc giữa môi trường thử và vận hành ra sao?
Bạn sẽ thiết kế bài kiểm thử tranh chấp cập nhật cùng một hàng từ hai giao dịch để kiểm chứng giải pháp khóa hoặc kiểm soát phiên bản thay vì chỉ kiểm tra luồng đơn ra sao?
Một nhóm thay đổi mô hình ORM nhưng quên tạo revision Alembic, bạn sẽ bổ sung bước kiểm tra schema so với metadata và kiểm thử migration vào quy trình xác nhận tầng dữ liệu như thế nào?
