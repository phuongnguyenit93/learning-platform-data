Trong SQLAlchemy 2.x, tạo Engine bằng create_engine() chủ yếu chuẩn bị thành phần nào?
A. Dialect và pool; kết nối DBAPI thường lấy khi cần dùng
B. Session và identity map; mọi truy vấn chạy ngay khi tạo
C. Transaction và Result; một giao dịch bắt đầu ngay
D. MetaData và schema; mọi bảng được tạo trước truy vấn
Đáp án đúng: A

Trong SQLAlchemy Core, Table gắn với MetaData có vai trò chính nào?
A. Mô tả cấu trúc bảng và cột để xây biểu thức SQL
B. Giữ trạng thái từng đối tượng ORM trong suốt Session
C. Tự quản lý mọi migration theo phiên bản Alembic
D. Thay Connection điều phối giao dịch và trả kết quả
Đáp án đúng: A

Khi muốn xây SELECT theo cú pháp SQLAlchemy 2.x, cách nào phù hợp?
A. Dùng Session.commit() để trả về các dòng được chọn
B. Dùng MetaData.create_all() để lấy dữ liệu bảng
C. Dùng select() rồi chạy qua Connection.execute()
D. Dùng Engine.dispose() để chạy biểu thức SELECT
Đáp án đúng: C

Với select(User) trả về ORM entity, cách lấy trực tiếp danh sách User nào phù hợp?
A. Gọi session.begin(stmt).all() để lấy entity
B. Lấy ORM entity bằng session.scalars(stmt).all()
C. Gọi session.flush(stmt).all() để lấy entity
D. Gọi session.execute(stmt).keys() để lấy entity
Đáp án đúng: B

Khi chạy SQL văn bản có giá trị do người dùng cung cấp, cách ràng buộc nào an toàn?
A. Dùng str() thay bind parameter trong mọi câu lệnh
B. Đặt giá trị vào tên bảng để dialect tự chuyển đổi
C. Dùng text() với tham số bind, không nối giá trị vào SQL
D. Nối trực tiếp giá trị vào chuỗi SQL trước khi chạy
Đáp án đúng: C

Trong khối with engine.begin() thực hiện hai lệnh ghi, nếu lệnh thứ hai gây ngoại lệ thì sao?
A. Giao dịch rollback khi thoát khối do ngoại lệ
B. Engine.dispose() được gọi để xóa mọi dữ liệu đã ghi
C. Lệnh ghi đầu tự commit trước khi lệnh thứ hai chạy
D. Khối engine.begin() luôn commit dù có ngoại lệ xảy ra
Đáp án đúng: A

Với Connection lấy từ engine.connect(), thay đổi bằng INSERT trong giao dịch thường cần gì để bền vững?
A. Gọi engine.dispose() để xác nhận phần đã cập nhật
B. Gọi connection.close() vì đóng sẽ commit mặc định
C. Gọi connection.commit() hoặc dùng ngữ cảnh giao dịch
D. Gọi connection.execute(select(...)) để tự commit
Đáp án đúng: C

Muốn thêm nhiều dòng qua Core Insert mà không tạo từng đối tượng ORM, cách nào phù hợp?
A. Gọi Session.refresh() với danh sách dữ liệu đầu vào
B. Gọi select(table) rồi gán danh sách hàng vào Result
C. Thực thi insert(table) với bộ tham số cho nhiều dòng
D. Gọi MetaData.reflect() để ghi thêm từng dòng mới
Đáp án đúng: C

Sau khi thêm cột vào mô hình ORM, vì sao metadata.create_all() không thay thế migration?
A. Nó chỉ tạo Session mới, không làm việc với schema
B. Nó chỉ áp dụng index, bỏ qua định nghĩa bảng mới
C. Nó luôn xóa bảng cũ rồi dựng lại toàn bộ bảng mới
D. Chỉ tạo bảng thiếu và không sửa các bảng đã có
Đáp án đúng: D

Một câu Core SELECT cần lọc hàng có total lớn hơn 100; phương án nào đúng?
A. Thêm điều kiện bằng stmt.prefix_with(total > 100)
B. Thêm điều kiện bằng stmt.where(table.c.total > 100)
C. Thêm điều kiện bằng stmt.returning(total > 100)
D. Thêm điều kiện bằng stmt.values(total > 100)
Đáp án đúng: B

Trong Declarative Mapping kiểu SQLAlchemy 2.x, Mapped[int] kết hợp mapped_column() dùng để làm gì?
A. Khai báo kết nối của Engine tới pool cho lớp model
B. Khai báo hàm SQL chạy mỗi khi Session được tạo mới
C. Khai báo một revision Alembic trong lớp định nghĩa
D. Khai báo thuộc tính ORM ánh xạ tới cột có kiểu
Đáp án đúng: D

Trong model Order có customer_id là ForeignKey, relationship("Customer") bổ sung khả năng nào?
A. Chuyển mọi truy vấn Customer sang một database khác
B. Tự thêm một cột customer_id mới độc lập vào bảng
C. Cho ORM truy cập Customer liên quan qua quan hệ
D. Tự sinh revision mới cho ForeignKey trong Alembic
Đáp án đúng: C

Session identity map giúp điều gì khi đọc cùng một bản ghi theo khóa chính trong cùng Session?
A. Tự đồng bộ dữ liệu thay đổi từ mọi Session khác
B. Giữ cùng thực thể Python cho một khóa đã nạp
C. Thay thế ràng buộc UNIQUE của database ở mọi bảng
D. Bảo đảm mọi truy vấn ORM đều không phát SQL tới DB
Đáp án đúng: B

Sau session.add(obj), muốn phát INSERT lấy khóa sinh tự động nhưng chưa commit, nên dùng gì?
A. Gọi session.expire_all() để ép ghi và lấy khóa
B. Gọi session.close() để ép ghi và lấy khóa mới
C. Gọi session.rollback() để phát INSERT giữ dữ liệu
D. Gọi session.flush() khi giao dịch vẫn đang mở
Đáp án đúng: D

Trong Session mặc định có autoflush, truy vấn ORM sau khi sửa thuộc tính có thể gây ra điều gì?
A. Session bỏ mọi đối tượng đã sửa ra khỏi identity map
B. Session tự commit giao dịch trước mọi SELECT mới
C. Engine đóng toàn bộ kết nối trước lần SELECT đó
D. Các thay đổi pending có thể được flush trước câu SELECT
Đáp án đúng: D

Sau khi Session.commit() với expire_on_commit mặc định, điều gì thường xảy ra với dữ liệu ORM đã nạp?
A. Identity map trở thành bảng dữ liệu bất biến của Engine
B. Mọi quan hệ được eager load trở lại trước lúc commit
C. Thuộc tính bị expire và có thể được tải lại lúc truy cập
D. Mọi đối tượng bị xóa khỏi database khi Session kết thúc
Đáp án đúng: C

Khi dùng Session trong khối with Session(engine) as session, thoát khối bình thường mà không commit có ý nghĩa gì?
A. Session đóng và tự commit mọi thay đổi đã pending
B. Session đóng nhưng giữ giao dịch đang mở đến lần dùng sau
C. Session tự chạy migration cho các bảng có thay đổi
D. Session đóng; thay đổi chưa commit không được lưu bền
Đáp án đúng: D

Khi flush gặp IntegrityError rồi cần dùng tiếp cùng Session, thao tác thường cần làm gì?
A. Rollback Session trước khi tiếp tục giao dịch mới
B. Refresh từng đối tượng để tiếp tục transaction cũ
C. Commit Session ngay để bỏ qua phần ghi thất bại
D. Chỉ close Result rồi chạy tiếp cùng transaction
Đáp án đúng: A

Muốn xử lý thử một thao tác có thể lỗi mà vẫn giữ giao dịch ngoài, công cụ nào phù hợp khi DB hỗ trợ?
A. Dùng session.begin_nested() tạo SAVEPOINT bên trong
B. Dùng session.flush() để commit giao dịch ngoài ngay
C. Dùng session.close() để tạo điểm khôi phục dữ liệu
D. Dùng engine.dispose() để ghi một điểm SAVEPOINT
Đáp án đúng: A

Với nghiệp vụ cần tạo Order và các Item theo một đơn vị công việc, cách quản lý Session nào phù hợp?
A. Commit ngay sau mỗi item dù đơn chưa hoàn thành
B. Bao các thay đổi trong một session.begin() transaction
C. Mở Session khác nhau cho từng dòng trong cùng đơn
D. Gọi Base.metadata.create_all() giữa các lần thêm item
Đáp án đúng: B

Nếu quan hệ Parent.children được cấu hình delete-orphan, ý nghĩa kỳ vọng nào đúng?
A. Child bị xóa khi bị gỡ khỏi quan hệ cha phù hợp
B. Child được giữ nguyên dù đã bị xóa khỏi cả database
C. Mọi Child chỉ bị xóa sau khi chạy revision Alembic
D. ForeignKey của Child được tự chuyển thành khóa chính
Đáp án đúng: A

Một trang lấy 100 Order rồi truy cập order.customer qua lazy load cho từng dòng; vấn đề hiệu năng thường gặp là gì?
A. Nhiều câu SELECT bổ sung cho mỗi Order tạo mẫu N+1
B. Session mặc định tự tạo 100 kết nối DBAPI mới
C. Mỗi lần đọc customer sẽ tự tạo một migration mới
D. SELECT ban đầu bắt buộc tạo bảng tạm cho mọi Order
Đáp án đúng: A

Khi cần tải collection Order.items cho một nhóm Order mà tránh JOIN nhân hàng, phương án nào phù hợp?
A. Dùng raiseload(Order.items) để tải collection trước
B. Dùng joinedload(Order.items) vì không tạo hàng nhân
C. Dùng selectinload(Order.items) tải theo nhóm khóa
D. Dùng lazyload(Order.items) vì chỉ tạo một SELECT chung
Đáp án đúng: C

Khi dùng joinedload() cho collection một-nhiều với ORM Result, điều gì thường cần gọi trước all()?
A. Gọi merge() trên Result để nhận đúng số entity
B. Gọi unique() để loại entity cha bị nhân từ JOIN
C. Gọi refresh() trên Result để nhóm các collection
D. Gọi commit() trên Result để giữ khóa chính duy nhất
Đáp án đúng: B

Muốn lọc Order theo thuộc tính của Item và vẫn tải Order.items, cách nghĩ nào đúng?
A. Dùng lazyload để tự bổ sung điều kiện JOIN vào WHERE
B. Dùng raiseload để lọc Item rồi tải collection trước
C. Dùng joinedload làm điều kiện WHERE cho mọi Item
D. JOIN dùng để lọc, loader option dùng để tải
Đáp án đúng: D

Khi muốn phát hiện các lần tải quan hệ ngoài dự kiến trong một truy vấn ORM, tùy chọn nào hữu ích?
A. Dùng raiseload() để ngăn tải quan hệ ngoài dự kiến
B. Dùng joinedload() để phát ngoại lệ nếu có truy vấn
C. Dùng lazyload() cho mọi quan hệ để đếm SELECT
D. Dùng selectinload() để cấm truy cập mọi collection
Đáp án đúng: A

Khi nhiều luồng xử lý yêu cầu khác nhau cùng ghi database, nên tổ chức Session thế nào?
A. Dùng một Result chung cho mọi luồng để commit
B. Dùng một Session chia sẻ cho mọi luồng để đồng bộ
C. Mỗi luồng hoặc tác vụ dùng một Session độc lập
D. Dùng một Connection đồng thời cho tất cả tác vụ
Đáp án đúng: C

Trong AsyncSession, truy cập quan hệ chưa nạp bằng attribute thông thường có thể gặp gì?
A. Quan hệ luôn tự nạp như đã eager load từ SELECT
B. Lỗi do I/O ngầm khi truy cập thuộc tính trong async
C. Session tự commit để kích hoạt lazy load quan hệ
D. Driver tự chuyển mọi truy vấn sang luồng đồng bộ
Đáp án đúng: B

Trong một asyncio.gather gồm ba tác vụ ghi độc lập, cách quản lý AsyncSession nào phù hợp?
A. Truyền chung một AsyncSession cho cả ba tác vụ ghi
B. Tạo AsyncSession riêng cho mỗi tác vụ chạy đồng thời
C. Dùng Session đồng bộ chung rồi không cần await nữa
D. Gọi await chung một lần để ba tác vụ chia sẻ Session
Đáp án đúng: B

Trong SQLAlchemy async, expire_on_commit=False thường nhằm hỗ trợ điều gì?
A. Chuyển mọi thao tác AsyncSession thành không đồng bộ
B. Buộc mọi câu SELECT phát lại ngay sau mỗi commit
C. Giữ thuộc tính đã nạp để đọc sau commit
D. Tự động rollback nếu đối tượng bị sửa sau commit
Đáp án đúng: C

Để làm việc async với PostgreSQL qua asyncpg, cấu hình Engine nào phù hợp?
A. Dùng create_async_engine với URL postgresql+asyncpg
B. Dùng create_async_engine với URL postgresql+psycopg2
C. Dùng Session(engine) tự đổi driver thành asyncpg
D. Dùng create_engine với URL sqlite+pysqlite chung
Đáp án đúng: A

Trong kiểm thử async tạo schema từ metadata trên AsyncConnection, cách chạy DDL đồng bộ nào phù hợp?
A. Dùng await conn.run_sync(Base.metadata.create_all)
B. Dùng await Base.metadata.create_all(conn) trực tiếp
C. Dùng conn.sync_engine.execute(Base.metadata.create_all)
D. Dùng await AsyncSession.refresh(Base.metadata) trực tiếp
Đáp án đúng: A

Khi kết nối từ pool có thể bị server đóng do rảnh lâu, cấu hình nào giúp kiểm tra trước checkout?
A. Bật expire_on_commit để ping trước mọi câu SELECT
B. Bật echo để tự động tái tạo mọi kết nối bị đóng
C. Bật pool_pre_ping để kiểm tra trước checkout
D. Bật autoflush để thay kết nối khi server ngắt
Đáp án đúng: C

Trong pool có pool_size=5 và max_overflow=2, tối đa bao nhiêu kết nối checkout đồng thời thuộc pool này?
A. Tối đa 10 kết nối vì pool tự nhân đôi giới hạn
B. Tối đa 7 kết nối khi 5 thường và 2 overflow
C. Tối đa 2 kết nối vì pool_size chỉ dành ghi
D. Tối đa 5 kết nối vì overflow chỉ dùng cho idle
Đáp án đúng: B

Một tác vụ giữ Session đang transaction khi gọi API ngoài mất 30 giây, trong lúc pool thường xuyên hết chỗ; nên cải thiện gì?
A. Tăng expire_on_commit để đóng pool khi chờ API
B. Tắt pool_pre_ping để kết nối không bị checkout
C. Dùng joinedload để tự giải phóng transaction đang mở
D. Thu hẹp transaction và trả connection cho pool sớm
Đáp án đúng: D

Khi cần cập nhật một cờ trên hàng trăm nghìn dòng mà không dùng logic từng object, giải pháp nào giảm chi phí tải ORM?
A. Dùng session.expunge_all() để cập nhật mọi hàng
B. Phát UPDATE theo tập qua session.execute(update(...))
C. Dùng joinedload() rồi sửa từng object ở Python
D. Dùng session.refresh() lần lượt trên mọi hàng đã đọc
Đáp án đúng: B

Một truy vấn lọc theo account_id chậm dù ORM dùng select() đúng, cách chẩn đoán nào thích hợp nhất?
A. Chạy alembic revision để làm mới SQL query plan
B. Kiểm tra SQL thực thi, execution plan và index
C. Chuyển session.scalars() sang session.add_all()
D. Đổi autoflush thành autocommit mà không đo gì
Đáp án đúng: B

Một API chỉ cần id và name của 100.000 khách thay vì cả ORM entity cùng quan hệ; nên tối ưu truyền dữ liệu thế nào?
A. Dùng select(User) rồi joinedload mọi relationship
B. Dùng Session.merge() cho toàn bộ hàng đã nạp
C. Chọn đúng cột bằng select(User.id, User.name)
D. Dùng session.refresh() cho từng User sau SELECT
Đáp án đúng: C

Một báo cáo duyệt hàng triệu record và đang gọi .all() tạo danh sách rất lớn; nên xem xét gì?
A. Gọi session.commit() sau mỗi dòng chỉ để giải phóng
B. Tăng eager load mọi quan hệ để lấy thêm dữ liệu
C. Đọc theo lô với yield_per hoặc streaming kết quả
D. Chuyển tất cả Result thành list trước khi xử lý
Đáp án đúng: C

Một truy vấn ORM lọc và sắp xếp danh sách lớn nhưng dùng OFFSET rất sâu; hướng cải thiện nào đáng cân nhắc?
A. Bỏ ORDER BY để OFFSET chạy đúng hơn
B. Dùng joinedload mọi quan hệ trước OFFSET sâu
C. Dùng SAVEPOINT trên từng hàng để phân trang
D. Dùng keyset pagination khi có thứ tự ổn định
Đáp án đúng: D

Để Alembic autogenerate so schema database với model SQLAlchemy, cần cấu hình gì trong env.py?
A. Chỉ tạo Session mới vì Alembic tự tìm mọi model
B. Truyền target_metadata của model cho Alembic
C. Truyền session.identity_map làm metadata cho migration
D. Gọi engine.dispose() trước khi chạy mỗi revision
Đáp án đúng: B

Khi đổi tên một cột nhưng chạy alembic revision --autogenerate, điều gì cần rà thủ công?
A. Alembic chắc chắn nhận ra phép đổi tên không cần kiểm
B. Autogenerate luôn chuyển dữ liệu cũ sang cột mới
C. Revision tự chạy vào database ngay khi sinh file
D. Diff có thể là xóa cột cũ và thêm cột mới
Đáp án đúng: D

Sau khi tạo file revision Alembic bằng autogenerate, bước nào đưa thay đổi vào database?
A. Gọi MetaData.reflect() để đồng bộ revision đã tạo
B. Gọi Session.flush() để áp toàn bộ DDL của revision
C. Chạy alembic revision thêm lần nữa để tự nâng cấp
D. Rà migration rồi chạy alembic upgrade đến revision
Đáp án đúng: D

Một revision thêm cột NOT NULL vào bảng đang có dữ liệu lịch sử; nên kiểm tra điều gì trước triển khai?
A. Chỉ tên model vì Alembic tự điền dữ liệu thiếu
B. Backfill dữ liệu trước khi thêm NOT NULL
C. Chỉ tên revision vì DB tự sinh giá trị hợp lệ
D. Chỉ quan hệ ORM vì NOT NULL không ảnh hưởng SQL
Đáp án đúng: B

Khi muốn kiểm tra downgrade một migration xóa cột chứa dữ liệu, điều gì quan trọng?
A. Kiểm tra nguy cơ mất dữ liệu khi downgrade
B. Bỏ kiểm tra vì schema mới có revision ID rõ ràng
C. Dùng autoflush để tự khôi phục giá trị cột cũ
D. Coi downgrade luôn khôi phục toàn bộ nội dung cột
Đáp án đúng: A

Trong test tầng lưu trữ cần xác nhận UniqueConstraint hoạt động, cách kiểm thử nào đáng tin?
A. Thử insert trùng trên DB test và kiểm tra lỗi khi ghi
B. Mock mọi lệnh Session.add và coi constraint đã được kiểm
C. Chỉ gọi Base.metadata.create_all() rồi assert không lỗi
D. Chỉ kiểm tra type hint trên Mapped mà không ghi DB
Đáp án đúng: A

Một bộ test dùng SQLite in-memory nhưng production chạy PostgreSQL với kiểu và constraint đặc thù; cần lưu ý gì?
A. Coi mọi hành vi SQL và migration là hoàn toàn giống
B. Chỉ mock Engine vì các constraint sẽ được kiểm đủ
C. Bỏ kiểm thử trên PostgreSQL vì dùng chung ORM model
D. Bổ sung test trên dialect PostgreSQL thực tế
Đáp án đúng: D

Khi kiểm thử nhiều hàm repository có ghi dữ liệu, thiết kế cô lập test nào phù hợp?
A. Chỉ mock Result và bỏ kiểm thử commit hoặc rollback
B. Tái sử dụng một Session dài hạn không reset giữa test
C. Dùng chung bảng prod rồi xóa thủ công sau khi chạy
D. Mỗi test dùng DB hoặc transaction riêng và cleanup
Đáp án đúng: D
