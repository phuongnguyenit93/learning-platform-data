Bạn xác định ranh giới giữa Django model, quy tắc nghiệp vụ và schema cơ sở dữ liệu khi thiết kế một hệ thống quản lý đơn hàng như thế nào?
Khi chọn field cho giá tiền, số lượng, timestamp và mã định danh, bạn cân nhắc độ chính xác, phạm vi và cách lưu trữ ra sao?
Bạn phân biệt ý nghĩa của null, blank và default trên một Django field ở tầng database và tầng validation như thế nào?
Bạn quyết định dùng null=True cho CharField trong trường hợp nào và đánh giá rủi ro có nhiều biểu diễn dữ liệu rỗng ra sao?
Khi bổ sung default cho một field mới trên bảng lớn, bạn đánh giá tác động schema và dữ liệu hiện có như thế nào?
Bạn lựa chọn primary key dạng số tăng dần, UUID hoặc khóa nghiệp vụ dựa trên các yêu cầu truy cập và index ra sao?
Bạn thiết kế UniqueConstraint cho mã sản phẩm chỉ duy nhất trong phạm vi một tổ chức và xử lý dữ liệu null như thế nào?
Bạn phân biệt CheckConstraint với kiểm tra trong clean() hoặc form validation khi dữ liệu cũng được ghi bằng bulk update ra sao?
Bạn lựa chọn choices hoặc enumeration cho trường trạng thái và chuẩn bị thay đổi khi xuất hiện trạng thái nghiệp vụ mới như thế nào?
Bạn tổ chức field created_at và updated_at để phân biệt thời gian hệ thống, thời gian nghiệp vụ và múi giờ ra sao?
Bạn xác định tác động của auto_now, auto_now_add và default khi thực hiện save(), update() hoặc bulk_update() như thế nào?
Khi model có property tính từ nhiều field, bạn quyết định tính trong Python hay bằng biểu thức database ra sao?
Bạn thiết kế __str__() để không vô tình phát thêm nhiều truy vấn khi Django admin hiển thị danh sách lớn như thế nào?
Bạn đánh giá việc chọn abstract base model, multi-table inheritance hoặc proxy model theo cấu trúc lưu trữ và truy vấn ra sao?
Bạn thiết kế kiểm tra start_date trước end_date ở tầng model và database để không phụ thuộc riêng vào form như thế nào?
Bạn lựa chọn db_index, Meta.indexes và composite index dựa trên những mẫu lọc và sắp xếp được đo thực tế ra sao?
Bạn đánh giá thứ tự cột trong composite index có tác động gì tới các truy vấn theo tổ chức và thời gian như thế nào?
Bạn thiết kế soft delete, manager và constraint để bản ghi đã xóa mềm không cản trở mã duy nhất đang hoạt động ra sao?
Khi cần lưu lịch sử thay đổi chứ không chỉ trạng thái mới nhất của model, bạn thiết kế versioning và kiểm tra tính toàn vẹn như thế nào?
Bạn quyết định dùng ForeignKey, OneToOneField và ManyToManyField cho khách hàng, địa chỉ và đơn hàng theo quy tắc nghiệp vụ nào?
Bạn phân biệt on_delete=CASCADE, PROTECT, RESTRICT, SET_NULL và SET_DEFAULT theo hệ quả xóa và khả năng bảo toàn dữ liệu ra sao?
Một người dùng yêu cầu xóa tài khoản nhưng hóa đơn phải giữ để đối soát; bạn thiết kế quan hệ và chính sách xóa như thế nào?
Khi model có hai ForeignKey tới User, bạn chọn related_name và kiểm tra va chạm tên truy cập quan hệ ngược ra sao?
Bạn đánh giá khi nào cần explicit through model cho quan hệ nhiều-nhiều thay vì bảng trung gian Django tự tạo như thế nào?
Bạn thiết kế quan hệ nhiều-nhiều chứa số lượng, thời hạn hiệu lực và unique constraint giữa hai bản ghi như thế nào?
Khi thêm ForeignKey bắt buộc vào bảng lớn đã có dữ liệu, bạn thực hiện backfill và bật ràng buộc qua những bước nào?
Bạn phân biệt truy vấn thuận qua ForeignKey với truy vấn ngược bằng related manager và hệ quả lên số lần truy cập database ra sao?
Bạn lưu cây danh mục bằng quan hệ tự tham chiếu và lựa chọn chiến lược truy vấn phân cấp theo độ sâu dữ liệu như thế nào?
Bạn xử lý dữ liệu mồ côi của hệ thống cũ trước khi áp dụng foreign key constraint thật ở database ra sao?
Bạn đánh giá nguy cơ xóa dây chuyền khi đổi on_delete trên mạng quan hệ nhiều cấp và chuẩn bị kiểm tra như thế nào?
Bạn lựa chọn GenericForeignKey trong tình huống nào và lý giải đánh đổi về toàn vẹn tham chiếu ở database ra sao?
Bạn mô tả tính lazy của QuerySet và xác định các thao tác nào làm nó được đánh giá để phát sinh SQL như thế nào?
Bạn kết hợp filter(), exclude() và Q object để diễn tả điều kiện AND, OR và phủ định mà không viết SQL chuỗi ra sao?
Bạn lựa chọn get(), first(), exists() hoặc count() dựa trên yêu cầu lấy một đối tượng, kiểm tra tồn tại hay đếm ra sao?
Bạn giải thích khác biệt về truy vấn và bộ nhớ khi dùng len(queryset), queryset.count() và list(queryset) trên tập lớn như thế nào?
Một QuerySet đã được đánh giá nhưng database vừa có thay đổi; bạn giải thích và kiểm soát cache kết quả QuerySet ra sao?
Bạn dùng values() và values_list() thay cho instance model trong trường hợp nào để giảm số field và bộ nhớ ra sao?
Bạn thiết kế truy vấn phân trang có thứ tự ổn định để tránh lặp hoặc thiếu bản ghi khi dữ liệu thay đổi trong lúc duyệt như thế nào?
Bạn phân tích khác biệt về kết quả giữa order_by(), distinct() và annotate() khi join qua quan hệ một-nhiều ra sao?
Khi lọc theo ManyToMany khiến bản ghi cha xuất hiện nhiều lần, bạn xác định nguyên nhân JOIN và lựa chọn cách xử lý như thế nào?
Bạn quyết định dùng iterator() khi nào và đánh giá tác động của nó lên cache QuerySet hoặc xử lý batch ra sao?
Một API hỗ trợ lọc động theo tham số người dùng; bạn xây QuerySet an toàn thay vì ghép SQL từ đầu vào như thế nào?
Bạn giải thích cách slice QuerySet chuyển thành LIMIT/OFFSET và những giới hạn của việc tiếp tục thay đổi truy vấn ra sao?
Bạn kiểm tra các lookup __in, __range, __isnull và __icontains khi dữ liệu có null hoặc collation khác nhau như thế nào?
Khi tìm kiếm chuỗi đa ngôn ngữ không phân biệt hoa thường, bạn đánh giá ảnh hưởng của collation và backend database ra sao?
Bạn phân biệt aggregate trên toàn QuerySet với annotate trên mỗi bản ghi khi tính tổng item và doanh thu theo đơn hàng như thế nào?
Bạn dùng alias hoặc annotate cho biểu thức tính lặp lại mà không làm sai ý nghĩa phép group hoặc số lượng bản ghi ra sao?
Bạn đánh giá union(), intersection() và difference() theo số cột, kiểu dữ liệu và các giới hạn của câu truy vấn như thế nào?
Bạn dùng Subquery và OuterRef khi cần ngày giao dịch gần nhất theo khách hàng để thay cho vòng lặp truy vấn Python ra sao?
Bạn lựa chọn Exists khi chỉ cần biết một khách hàng có đơn hàng chưa thanh toán thay vì tải toàn bộ quan hệ ra sao?
Bạn thiết kế truy vấn xếp hạng hoặc tổng lũy kế theo nhóm bằng Window expression và kiểm tra hỗ trợ từ backend ra sao?
Bạn dùng F expression để tăng counter hoặc trừ số lượng ngay tại database và phân biệt với đọc-sửa-ghi ở Python như thế nào?
Bạn sử dụng Case và When để cập nhật hoặc annotate trạng thái theo điều kiện mà không lấy từng bản ghi vào bộ nhớ ra sao?
Bạn kết hợp Coalesce, Cast và ExpressionWrapper trong phép tính có null hoặc nhiều kiểu số như thế nào?
Bạn quyết định khi nào dùng RawSQL thay cho ORM expression và đảm bảo parameterization đối với đầu vào thế nào?
Bạn xử lý timezone-aware datetime khi lọc theo ngày địa phương trong database lưu timestamp UTC ra sao?
Khi nhóm giao dịch theo tháng, bạn dùng TruncMonth và kiểm chứng mốc thời gian theo múi giờ như thế nào?
Bạn kiểm tra sự khác biệt của SQL NULL với Python None khi dùng so sánh, sắp xếp và phép toán trong expression ra sao?
Bạn xem câu SQL Django sinh ra và phân tích execution plan để kiểm chứng tối ưu thay vì suy đoán từ code Python như thế nào?
Khi nhiều phép annotate và JOIN khiến tổng tiền bị nhân lên, bạn nhận diện nhân bản hàng và tổ chức lại truy vấn ra sao?
Bạn tìm các bản ghi không có quan hệ con và so sánh cách dùng lookup isnull với Exists theo khối lượng dữ liệu như thế nào?
Bạn xác định cách lấy top N theo từng nhóm bằng window function hoặc subquery để tránh N+1 trong Python ra sao?
Bạn định nghĩa custom QuerySet và custom Manager để chia sẻ filter nghiệp vụ nhưng vẫn nối chuỗi truy vấn như thế nào?
Bạn phân biệt default manager và base manager và đánh giá nguy cơ manager mặc định làm mất dữ liệu khi truy xuất quan hệ ra sao?
Khi dùng soft delete, bạn thiết kế manager thông thường và manager dành cho quản trị để vẫn truy xuất bản ghi ẩn như thế nào?
Bạn quyết định đặt phương thức xử lý ở model instance, Manager, QuerySet hay service nghiệp vụ theo nguyên tắc trách nhiệm nào?
Bạn tổ chức manager trong ứng dụng nhiều tenant sao cho không vô tình truy vấn lẫn dữ liệu giữa các tenant như thế nào?
Bạn thiết kế QuerySet tùy biến để kết hợp các filter nghiệp vụ với order_by(), annotate() và prefetch_related() như thế nào?
Bạn đánh giá override save() so với signal hoặc service nghiệp vụ cho thao tác tạo dữ liệu liên quan trong transaction ra sao?
Khi dùng post_save signal, bạn tránh xử lý trùng và nhận biết đường ghi nào không phát signal như bulk update ra sao?
Bạn sử dụng transaction.on_commit để kích hoạt tác vụ nền sau khi dữ liệu đã commit, tránh lỗi gửi trước rollback như thế nào?
Bạn kiểm thử một manager tự lọc trạng thái để không làm sai các báo cáo cần gồm cả bản ghi đã đóng như thế nào?
Bạn phân biệt select_related() và prefetch_related() theo kiểu quan hệ và cơ chế SQL được sử dụng ra sao?
Một trang hiển thị 100 đơn hàng kèm khách và các item; bạn phối hợp select_related và prefetch_related để tránh N+1 như thế nào?
Bạn đo số query phát sinh khi truy cập related objects trong vòng lặp và xác định nguồn truy vấn ẩn bằng cách nào?
QuerySet đã prefetch quan hệ nhưng đoạn code sau gọi filter() trên related manager; bạn kiểm tra khả năng dùng lại cache ra sao?
Bạn dùng Prefetch với queryset tùy biến và to_attr khi cần hai tập quan hệ con có filter khác nhau như thế nào?
Bạn xác định giới hạn của select_related() khi quan hệ có nhiều bản ghi con và vì sao không dùng nó thay mọi prefetch ra sao?
Bạn kiểm soát bộ nhớ khi prefetch một quan hệ có hàng trăm nghìn bản ghi con cho một bản ghi cha như thế nào?
Bạn cân nhắc only() hoặc defer() cho bảng có cột lớn và phát hiện truy vấn bổ sung khi truy cập field hoãn thế nào?
Bạn xử lý tập dữ liệu lớn theo batch trong khi hạn chế bộ nhớ, query cache và thời gian giữ connection ra sao?
Khi serializer đọc property của model và tạo thêm query theo từng bản ghi, bạn phát hiện và sửa N+1 như thế nào?
Bạn chọn annotate để đếm các bản ghi quan hệ thay vì prefetch toàn bộ chỉ để lấy số lượng như thế nào?
Bạn dùng SQL logging hoặc debug toolbar để quan sát số query, thời gian và tham số khi kiểm tra ORM như thế nào?
Bạn phân biệt autocommit mặc định với transaction.atomic khi thao tác nghiệp vụ cần ghi nhiều bảng liên quan như thế nào?
Một request tạo đơn hàng và trừ tồn kho nhưng lỗi ở bước cuối; bạn dùng atomic để tránh dữ liệu dở dang ra sao?
Bạn giải thích savepoint trong transaction.atomic lồng nhau và tác động của exception với transaction đang hoạt động ra sao?
Bạn lựa chọn select_for_update khi nào để bảo vệ hàng có nhiều request sửa đồng thời và lưu ý khác biệt backend ra sao?
Hai request cùng đọc tồn kho còn một sản phẩm; bạn ngăn cả hai tạo đơn thành công bằng khóa, cập nhật điều kiện và constraint ra sao?
Bạn so sánh F expression với select_for_update trong trường hợp cập nhật counter và trường hợp phải đọc rồi kiểm tra điều kiện ra sao?
Bạn phân biệt lost update, dirty read, non-repeatable read và phantom read khi đánh giá isolation level như thế nào?
Bạn đánh giá thời gian sống transaction ảnh hưởng đến contention, deadlock, lock wait và độ trễ API ra sao?
Khi database trả deadlock hoặc serialization failure, bạn thiết kế retry có giới hạn và tránh nhân đôi tác động ngoài hệ thống như thế nào?
Bạn chọn thứ tự khóa nhất quán khi cập nhật nhiều bản ghi để giảm khả năng hai transaction deadlock ra sao?
Bạn xử lý gửi email hoặc gọi dịch vụ ngoài trong transaction để tránh gửi thành công khi dữ liệu bị rollback thế nào?
Bạn xây thao tác ghi idempotent để worker có thể chạy lại sau timeout hoặc nhận cùng thông điệp nhiều lần như thế nào?
Bạn bảo vệ invariant số dư không âm hoặc tồn kho hợp lệ bằng constraint database và transaction ở service như thế nào?
Bạn chọn optimistic concurrency bằng version field thay cho pessimistic locking trong hoàn cảnh nào và vì sao?
Bạn kiểm thử race condition bằng hai kết nối database thật thay vì gọi tuần tự hai hàm trong cùng một transaction ra sao?
Bạn đánh giá khác biệt giữa SQLite trong test và PostgreSQL production đối với select_for_update, lock và isolation như thế nào?
Bạn so sánh save() từng instance với QuerySet.update() về signal, validation, auto timestamp và số SQL round-trip ra sao?
Bạn dùng bulk_create với hàng nghìn bản ghi và xác định logic save() hoặc signal nào không tự chạy như thế nào?
Bạn lựa chọn bulk_update hoặc F expression khi cần cập nhật đồng loạt và phân tích số truy vấn sinh ra ra sao?
Bạn xử lý dữ liệu trùng khi hai tiến trình bulk_create chạy đồng thời và cân nhắc hỗ trợ conflict của backend ra sao?
Bạn xác định batch size khi import lớn để cân đối câu SQL, dung lượng transaction và khả năng phục hồi ra sao?
Bạn xóa dữ liệu số lượng lớn có quan hệ nhiều tầng và kiểm tra tác động cascade, thời gian khóa, độ dài transaction như thế nào?
Bạn lưu log hoặc staging data cho quy trình import có thể chạy lại mà không tạo thêm bản ghi trùng ra sao?
Bạn mô tả quan hệ giữa makemigrations, migration files và migrate để phân biệt model state với schema database thực tế như thế nào?
Bạn review một migration Django theo tiêu chí schema, dữ liệu, lock và khả năng đảo ngược trước khi đưa vào production ra sao?
Bạn phân biệt AddField, AlterField, RenameField và RemoveField về tác động dữ liệu và độ an toàn khi triển khai như thế nào?
Bạn thêm cột bắt buộc vào bảng lớn bằng chiến lược thêm cột, backfill rồi siết ràng buộc theo từng bước ra sao?
Bạn thiết kế migration để cả phiên bản ứng dụng cũ và mới vẫn hoạt động trong lúc deploy rolling update như thế nào?
Một field đổi tên từ fullname sang display_name khi nhiều instance ứng dụng chạy lệch phiên bản; bạn thực hiện chuyển đổi an toàn ra sao?
Bạn quyết định khi nào chạy data migration bằng RunPython và khi nào dùng command backfill riêng theo lô như thế nào?
Khi viết RunPython, bạn lấy historical model từ apps registry thay vì import model hiện tại để migration có thể chạy lại ra sao?
Bạn thiết kế reverse migration khi thao tác chuyển dữ liệu có thể làm mất thông tin và giải thích giới hạn rollback như thế nào?
Bạn xử lý migration phụ thuộc nhiều app và phát hiện chu trình trong dependency graph của migrations như thế nào?
Một migration đã chạy trên production bị sửa nội dung trong commit sau; bạn phân tích rủi ro lịch sử khác nhau và cách khắc phục ra sao?
Bạn đánh giá khi nào dùng SeparateDatabaseAndState và kiểm chứng trạng thái Django với schema database thực tế như thế nào?
Bạn thực hiện tạo index lớn theo cách hạn chế lock và đánh giá yêu cầu non-atomic migration theo database ra sao?
Bạn chuẩn bị dữ liệu lịch sử có vi phạm unique hoặc foreign key trước khi bật constraint mới như thế nào?
Bạn quyết định khi nào squash migrations và kiểm thử các môi trường chưa áp dụng đầy đủ lịch sử migration ra sao?
Bạn kiểm chứng thời gian migration trên bản sao database có kích thước tương tự production trước khi phát hành như thế nào?
Code mới được deploy trước migration và gặp lỗi cột không tồn tại; bạn tổ chức thứ tự triển khai và readiness gate ra sao?
Bạn xây kế hoạch rollback khi migration đã xóa cột hoặc biến đổi dữ liệu không thể đảo ngược mà code cũ còn cần như thế nào?
Bạn theo dõi lock duration, thời gian ALTER TABLE và truy vấn bị chặn khi thay đổi schema trên bảng nhiều traffic ra sao?
Bạn xử lý khi django_migrations ghi một trạng thái nhưng database đã bị chỉnh thủ công khiến schema drift ra sao?
Bạn phân biệt TestCase và TransactionTestCase khi kiểm tra rollback, khóa hàng và hành vi commit thật như thế nào?
Bạn kiểm thử UniqueConstraint, CheckConstraint và on_delete trực tiếp với database thay vì chỉ gọi full_clean() như thế nào?
Bạn dùng assertNumQueries để bảo vệ khỏi N+1 mà không biến test thành phụ thuộc dễ vỡ vào fixture như thế nào?
Bạn tạo fixture thể hiện quan hệ một-nhiều, null, trạng thái hiếm và giá trị biên để kiểm tra QuerySet như thế nào?
Bạn kiểm thử custom QuerySet trả kết quả tương đương khi các bộ lọc nghiệp vụ được ghép theo thứ tự khác nhau ra sao?
Bạn kiểm thử data migration bắt đầu từ schema cũ, áp dụng thay đổi rồi so dữ liệu sau chuyển đổi như thế nào?
Bạn xây test nâng cấp từ các phiên bản cũ, kể cả khi môi trường bỏ qua một hoặc nhiều lần phát hành ứng dụng như thế nào?
Bạn mô phỏng database mất kết nối giữa transaction và kiểm tra rollback, retry, trạng thái sau phục hồi như thế nào?
Bạn kiểm thử hai transaction đồng thời ghi cùng bản ghi để xác minh cách chống lost update và phản hồi conflict ra sao?
Bạn chọn test backend giống production cho các truy vấn có JSONField, row lock, index đặc biệt hay window function như thế nào?
Bạn đo số query của luồng đọc danh sách qua serializer và property trên model, không chỉ số query của view như thế nào?
Bạn xác minh một signal được gọi đúng khi save nhưng không giả định nó hoạt động với QuerySet.update hoặc bulk_create ra sao?
Bạn đo execution plan và thời gian trên dữ liệu đủ lớn thay vì đánh giá tối ưu chỉ từ test database vài bản ghi như thế nào?
Bạn đưa điều kiện integrity, độ dài khóa, thời gian thực thi và khả năng rollback vào tiêu chí nghiệm thu migration như thế nào?
Bạn diễn tập backup và restore trước một migration không đảo ngược để xác định khả năng thực sự khôi phục dữ liệu ra sao?
Bạn dùng QuerySet.explain() để đọc index scan, sequential scan, join strategy và cardinality estimation như thế nào?
Một truy vấn có index nhưng vẫn chậm; bạn phân tích độ chọn lọc, thống kê dữ liệu và điều kiện không tận dụng index ra sao?
Bạn đánh đổi lợi ích truy vấn với chi phí ghi, dung lượng và thời gian tạo composite index như thế nào?
Bạn theo dõi connection pool và số kết nối khi nhiều process Django cùng phục vụ request để tránh cạn kết nối ra sao?
Bạn đánh giá CONN_MAX_AGE và kết nối tồn tại lâu khi triển khai sau pooler hoặc xảy ra failover database ra sao?
Bạn dùng read replica cho báo cáo nhưng dữ liệu vừa ghi chưa kịp đồng bộ; bạn bảo đảm hành vi đọc sau ghi như thế nào?
Bạn tổ chức database router trong hệ thống nhiều database và nhận diện giới hạn transaction xuyên database như thế nào?
Bạn lựa chọn raw SQL hoặc stored procedure trong tình huống nào và giữ parameterization, test, migration trong tầm kiểm soát ra sao?
Bạn phân biệt IntegrityError, OperationalError và DatabaseError để quyết định phản hồi, logging và retry như thế nào?
Bạn đo CPU, I/O, lock wait và query latency khi một luồng ORM chậm đột ngột sau bản phát hành mới ra sao?
Bạn chuẩn bị backup nhất quán và diễn tập khôi phục tại điểm thời gian cần thiết khi data migration gây sai lệch production ra sao?
Bạn thiết kế chính sách xóa dữ liệu cá nhân và retention khi đối tượng liên quan tới lịch sử giao dịch cần giữ lại ra sao?
Bạn phát hiện schema drift giữa các môi trường và ngăn thay đổi database ngoài quy trình migrations đã kiểm soát như thế nào?
Bạn đối soát số bản ghi, tổng tiền và quan hệ mồ côi sau một đợt import hoặc backfill lớn như thế nào?
Một migration bị dừng giữa chừng trên production; bạn kiểm tra migration record, transaction và hướng chạy lại an toàn ra sao?
Bạn đặt các tiêu chí code review Django ORM nào để kiểm soát query count, transaction boundary, constraint và khả năng tương thích phiên bản?
