Khi doanh nghiệp có hệ thống giao dịch, log ứng dụng và dữ liệu đối tác ở nhiều định dạng, bạn sẽ xác định ranh giới giữa data lake, warehouse và lakehouse như thế nào?
Đối với nền tảng phân tích vừa cần dữ liệu lịch sử đầy đủ vừa cần bảng tổng hợp cho dashboard, bạn sẽ thiết kế các lớp dữ liệu thô, chuẩn hóa và phục vụ ra sao?
Khi chọn kiến trúc kho dữ liệu cho doanh nghiệp có nhiều đơn vị sở hữu dữ liệu, bạn sẽ cân nhắc mô hình dữ liệu dùng chung và quyền sở hữu của từng miền như thế nào?
Nếu một nhóm muốn đọc trực tiếp dữ liệu thô từ lakehouse để báo cáo chính thức, bạn sẽ đánh giá các rủi ro về schema, chất lượng và tính nhất quán ra sao?
Khi số lượng truy vấn phân tích tăng đột biến vào cuối tháng, bạn sẽ lựa chọn cách phân tách lưu trữ và năng lực tính toán theo những tiêu chí nào?
Đối với kho dữ liệu phục vụ cả phân tích tương tác và xử lý theo lô, bạn sẽ làm rõ yêu cầu độ mới, độ trễ truy vấn và ngân sách trước khi chọn kiến trúc như thế nào?
Khi hai phòng ban xây dựng định nghĩa doanh thu khác nhau trên cùng dữ liệu giao dịch, bạn sẽ xác định mô hình dữ liệu và quy trình thống nhất chỉ số dùng chung ra sao?
Trong kiến trúc lakehouse sử dụng bảng có giao dịch, bạn sẽ đánh giá nhu cầu snapshot nhất quán và khả năng khôi phục phiên bản dữ liệu bằng những bài toán nào?
Nếu bảng lakehouse chứa hàng triệu tệp rất nhỏ sau nhiều lần nạp liên tục, bạn sẽ kiểm tra ảnh hưởng đến truy vấn và chiến lược bảo trì dữ liệu như thế nào?
Khi quy mô dữ liệu của một bảng tăng nhanh nhưng đa số truy vấn chỉ đọc vài ngày gần nhất, bạn sẽ lựa chọn partition và cách bố trí dữ liệu để tránh quét thừa ra sao?
Đối với một bảng dữ liệu có nhiều giá trị null và các cột thay đổi theo phiên bản nguồn, bạn sẽ xác định quy tắc schema evolution để không làm sai truy vấn lịch sử như thế nào?
Khi bảng phân tích phải lưu cả bản ghi hiện hành và dữ liệu được xóa theo yêu cầu kinh doanh, bạn sẽ phân định quyền xóa, thời hạn lưu và tính nhất quán của các bản sao ra sao?
Trong mô hình dimensional, bạn sẽ xác định grain của fact bán hàng khi một đơn có nhiều dòng sản phẩm và được thanh toán nhiều đợt như thế nào?
Nếu sự kiện hoàn tiền đến sau ngày bán hàng vài tuần, bạn sẽ thiết kế fact và quy tắc ghi nhận thời điểm để báo cáo doanh thu không bị đếm hai lần ra sao?
Khi một thuộc tính khách hàng đổi từ khu vực A sang khu vực B, bạn sẽ lựa chọn cách lưu lịch sử ở dimension dựa trên những câu hỏi phân tích nào?
Đối với dimension thay đổi chậm, bạn sẽ xử lý sự kiện cập nhật đến muộn có ngày hiệu lực nằm giữa hai phiên bản lịch sử như thế nào?
Nếu dữ liệu giao dịch tham chiếu mã sản phẩm chưa xuất hiện trong dimension, bạn sẽ tổ chức bản ghi tạm và đối soát khóa ngoại mà không làm mất fact ra sao?
Khi một sản phẩm đổi mã trên hệ thống nguồn nhưng vẫn là cùng thực thể kinh doanh, bạn sẽ thiết kế khóa nghiệp vụ và khóa thay thế cho dimension như thế nào?
Trong một hệ thống có nhiều nguồn cung cấp thông tin khách hàng, bạn sẽ xác định tiêu chí ghép định danh và quản lý trường hợp không chắc chắn ra sao?
Nếu một dashboard cần phân tích số dư tại cuối mỗi ngày chứ không phải tổng giao dịch, bạn sẽ lựa chọn dạng fact và quy tắc chụp dữ liệu thời điểm nào?
Khi dữ liệu tồn kho theo giờ được đưa vào kho dữ liệu, bạn sẽ làm thế nào để phân biệt phép cộng qua sản phẩm với phép cộng qua thời gian?
Đối với số liệu đơn hàng có nhiều múi giờ, bạn sẽ mô hình hóa thời điểm sự kiện và ngày nghiệp vụ để báo cáo không lệch ở ranh giới ngày như thế nào?
Khi một số thuộc tính được cập nhật trong bảng nguồn nhưng không có lịch sử thay đổi, bạn sẽ đánh giá giới hạn tái lập trạng thái quá khứ và phương án thu thập bổ sung ra sao?
Nếu hai bản ghi CDC cập nhật cùng một khóa xuất hiện không theo thứ tự commit, bạn sẽ xác định cách sắp xếp phiên bản để tạo trạng thái hiện hành chính xác như thế nào?
Khi thiết kế pipeline nạp dữ liệu theo lô từ cơ sở dữ liệu giao dịch, bạn sẽ xác định điểm bắt đầu, điểm kết thúc và ranh giới nhất quán của mỗi lần trích xuất ra sao?
Đối với nguồn có cột updated_at không đáng tin cậy vì nhiều thao tác không cập nhật cột đó, bạn sẽ cân nhắc những phương pháp thu thập tăng dần thay thế nào?
Nếu một pipeline incremental đang chạy bị dừng sau khi ghi một phần dữ liệu nhưng trước khi lưu watermark, bạn sẽ thiết kế khả năng chạy lại an toàn như thế nào?
Khi một API đối tác giới hạn số yêu cầu mỗi phút và trả dữ liệu phân trang, bạn sẽ xây dựng chiến lược truy xuất, lưu checkpoint và xử lý trang bị lặp ra sao?
Đối với tệp dữ liệu hằng ngày có thể được gửi lại với cùng tên nhưng nội dung sửa đổi, bạn sẽ xác định danh tính phiên bản đầu vào và quy tắc nạp lại như thế nào?
Nếu một nhà cung cấp bỏ cột bắt buộc khỏi tệp CSV mà không báo trước, bạn sẽ phát hiện thay đổi hợp đồng dữ liệu và ngăn dữ liệu sai đi xuống các lớp phục vụ ra sao?
Khi nhận bảng từ đối tác có mã hóa ký tự, định dạng ngày và dấu thập phân không đồng nhất, bạn sẽ thiết kế bước kiểm tra trước nạp như thế nào?
Trong quá trình chuyển dữ liệu từ hệ thống nguồn sang object storage, bạn sẽ kiểm chứng tính đầy đủ bằng số bản ghi, checksum và metadata bàn giao như thế nào?
Nếu pipeline phải nạp lại dữ liệu của một tháng trước sau khi nguồn sửa lỗi, bạn sẽ phân biệt backfill với lịch nạp thường ngày để tránh ghi đè kết quả mới ra sao?
Khi thay đổi lược đồ nguồn từ một cột địa chỉ sang nhiều thành phần địa chỉ, bạn sẽ đảm bảo pipeline chuyển đổi và các bảng tiêu thụ tiếp tục tương thích như thế nào?
Đối với dữ liệu phát sinh từ nhiều chi nhánh với lịch gửi khác nhau, bạn sẽ xác định tiêu chí hoàn thành một batch và cách công bố mức độ đầy đủ ra sao?
Khi nguồn gửi bản ghi xóa qua CDC, bạn sẽ quyết định xóa vật lý hay ghi trạng thái xóa ở các lớp lakehouse dựa trên yêu cầu lịch sử như thế nào?
Nếu hệ thống nguồn phát lại sự kiện cũ sau khi khởi động, bạn sẽ thiết kế khóa nhận dạng và cơ chế khử trùng để pipeline không tạo bản ghi lặp ra sao?
Khi có sự kiện được tạo lúc 09:00 nhưng đến hệ thống xử lý lúc 09:10, bạn sẽ phân biệt event time và processing time trong các chỉ số thời gian thực như thế nào?
Đối với báo cáo theo cửa sổ 5 phút, bạn sẽ chọn cách sử dụng watermark và thời gian chờ sự kiện muộn để cân đối độ mới với độ đầy đủ ra sao?
Nếu một sự kiện đến sau khi watermark đã đóng cửa sổ tổng hợp, bạn sẽ xác định chính sách cập nhật bổ sung, ghi nhận sai số hay tính lại kết quả như thế nào?
Khi dữ liệu streaming có thể xuất hiện hai lần do retry giữa message broker và consumer, bạn sẽ thiết kế ghi kết quả idempotent theo khóa sự kiện ra sao?
Trong một pipeline streaming phải cập nhật cả bảng tổng hợp lẫn checkpoint, bạn sẽ xác định cơ chế khôi phục nào ngăn kết quả bị thiếu hoặc ghi lặp sau lỗi như thế nào?
Khi số lượng sự kiện đột ngột gấp mười lần bình thường, bạn sẽ đo backlog, throughput và độ trễ đầu cuối để quyết định cách mở rộng xử lý như thế nào?
Đối với sự kiện có quan hệ trước sau của cùng một đơn hàng, bạn sẽ thiết kế khóa phân vùng và quy tắc xử lý thứ tự trong hệ thống streaming ra sao?
Nếu cùng một topic chứa nhiều phiên bản schema sự kiện, bạn sẽ đảm bảo consumer tương thích với phiên bản cũ và mới trong thời gian chuyển đổi như thế nào?
Khi dịch vụ xử lý streaming cần join luồng giao dịch với luồng cập nhật trạng thái khách hàng, bạn sẽ đặt giới hạn trạng thái lưu giữ và quy tắc join theo thời gian ra sao?
Nếu một job streaming bị lỗi liên tục do một thông điệp không hợp lệ, bạn sẽ xác định cơ chế cách ly thông điệp và khả năng tiếp tục xử lý phần dữ liệu hợp lệ như thế nào?
Khi cần đồng bộ bảng phân tích gần thời gian thực nhưng không bắt buộc từng mili giây, bạn sẽ so sánh micro-batch và xử lý liên tục theo những tiêu chí nào?
Đối với kết quả tổng hợp thời gian thực được đối soát với batch cuối ngày, bạn sẽ định nghĩa chênh lệch chấp nhận được và phương án hiệu chỉnh như thế nào?
Khi dữ liệu đầu vào có tỷ lệ null tăng sau khi nâng cấp ứng dụng nguồn, bạn sẽ xây dựng kiểm tra chất lượng nào để phát hiện và đánh giá ảnh hưởng nghiệp vụ ra sao?
Nếu cột doanh thu hợp lệ về kiểu số nhưng xuất hiện giá trị âm bất thường, bạn sẽ phân biệt lỗi dữ liệu với nghiệp vụ hoàn tiền bằng những quy tắc nào?
Đối với bảng giao dịch, bạn sẽ tổ chức kiểm tra uniqueness, not null và referential integrity tại các lớp dữ liệu khác nhau như thế nào?
Khi một pipeline có đầy đủ số bản ghi nhưng giá trị tổng tiền thấp hơn hệ thống nguồn, bạn sẽ đối soát cấp dòng và phép tổng hợp để tìm sai lệch ra sao?
Nếu dữ liệu khách hàng có định danh trùng do nhiều hệ thống gửi lên, bạn sẽ thiết kế metric chất lượng và quy trình xử lý trùng lặp như thế nào?
Khi hệ thống nguồn chuyển một trường trạng thái sang enum mới, bạn sẽ phát hiện giá trị chưa biết và quyết định nên cách ly hay chấp nhận có cảnh báo ra sao?
Đối với bảng dữ liệu được dùng cho báo cáo tài chính, bạn sẽ xác định ngưỡng pass hoặc fail và cách ghi bằng chứng kiểm tra trước khi công bố như thế nào?
Nếu lỗi chất lượng chỉ ảnh hưởng một phân vùng ngày nhưng dữ liệu các ngày khác vẫn tốt, bạn sẽ thiết kế cách cô lập phân vùng bị lỗi và tiếp tục phục vụ an toàn ra sao?
Khi một quy tắc chất lượng có ngoại lệ được phê duyệt theo mùa, bạn sẽ quản lý phiên bản, thời gian hiệu lực và người phê duyệt quy tắc như thế nào?
Đối với pipeline có dữ liệu đến muộn, bạn sẽ tách chỉ số freshness và completeness để không đánh đồng dữ liệu chưa tới với dữ liệu bị mất ra sao?
Khi tính chất lượng của dữ liệu từ nhiều nguồn, bạn sẽ thiết kế bảng theo dõi có thể truy từ chỉ số lỗi về bản ghi, nguồn và thời điểm phát sinh như thế nào?
Nếu một cột dữ liệu nhạy cảm được làm mờ trong bảng phục vụ nhưng vẫn lộ qua bảng trung gian, bạn sẽ phân tích phạm vi bảo vệ dữ liệu theo toàn tuyến như thế nào?
Khi tạo DAG điều phối các bước lấy dữ liệu, biến đổi và xuất báo cáo, bạn sẽ xác định phụ thuộc theo dữ liệu đã sẵn sàng thay vì chỉ theo giờ chạy như thế nào?
Đối với job có thể chạy lại sau lỗi nhưng bước xuất file cho đối tác không được lặp, bạn sẽ thiết kế ranh giới idempotency và cơ chế xác nhận bàn giao ra sao?
Nếu một DAG chạy mỗi ngày nhưng mất nhiều giờ và có nguy cơ chồng sang lần chạy hôm sau, bạn sẽ lựa chọn chính sách concurrency và xử lý khoảng ngày như thế nào?
Khi tác vụ phụ thuộc hai nguồn cập nhật vào các giờ khác nhau, bạn sẽ xác định điều kiện kích hoạt dựa trên phân vùng hoặc dấu mốc dữ liệu nào?
Đối với quy trình có bước lấy dữ liệu tốn kém, bạn sẽ đặt retry, backoff và timeout để giảm chi phí nhưng vẫn đáp ứng thời hạn như thế nào?
Nếu một bước cuối DAG thất bại sau khi các bảng đầu ra đã ghi thành công, bạn sẽ thiết kế cách chạy lại chỉ phần cần thiết và giữ trạng thái nhất quán ra sao?
Khi cần backfill 90 ngày dữ liệu, bạn sẽ sắp xếp thứ tự chạy và giới hạn song song để không làm gián đoạn pipeline phục vụ hiện tại như thế nào?
Đối với tác vụ quan trọng phải hoàn tất trước 07:00, bạn sẽ đo SLA, thời gian trễ bắt đầu và nguyên nhân vượt hạn bằng những sự kiện nào?
Nếu dữ liệu của ngày hôm qua chưa đủ nhưng dashboard phải hoạt động, bạn sẽ quyết định cách đánh dấu dữ liệu tạm thời và công bố mốc cập nhật ra sao?
Khi một bước pipeline được thay đổi giao diện đầu ra, bạn sẽ phối hợp lịch triển khai giữa job tạo dữ liệu và các job tiêu thụ phụ thuộc như thế nào?
Đối với Spark job xử lý bảng lớn, bạn sẽ đọc physical plan để nhận biết các bước shuffle và tính toán lại dữ liệu gây tốn tài nguyên ra sao?
Khi một phép join trong Spark chạy chậm vì vài khóa có số lượng bản ghi vượt trội, bạn sẽ phân tích skew và lựa chọn phương án xử lý ra sao?
Nếu bảng dimension nhỏ đủ để đưa tới các executor, bạn sẽ đánh giá điều kiện dùng broadcast join và giới hạn bộ nhớ như thế nào?
Đối với pipeline có nhiều lần filter và select liên tiếp, bạn sẽ kiểm tra khả năng pushdown và giảm dữ liệu đọc trước khi tối ưu số executor ra sao?
Khi số lượng partition của Spark quá nhỏ gây thiếu song song hoặc quá lớn tạo nhiều task nhỏ, bạn sẽ điều chỉnh dựa trên dữ liệu profiling như thế nào?
Nếu job Spark có nhiều lần spill ra đĩa và thời gian garbage collection cao, bạn sẽ xác định nguyên nhân bộ nhớ và chiến lược giảm áp lực như thế nào?
Đối với dữ liệu lưu dạng Parquet, bạn sẽ đánh giá lợi ích của projection, partition pruning và thống kê tệp trong truy vấn như thế nào?
Khi pipeline ghi hàng nghìn tệp nhỏ từ Spark vào lakehouse, bạn sẽ thiết kế kích thước tệp và lịch compaction dựa trên mẫu truy vấn như thế nào?
Nếu một Spark job xuất sai kết quả sau khi tăng số lượng partition, bạn sẽ kiểm tra giả định về thứ tự bản ghi và tính xác định của phép tổng hợp ra sao?
Khi chọn giữa cache dữ liệu trung gian và tính lại trong Spark, bạn sẽ ước lượng số lần tái sử dụng, dung lượng và chi phí bộ nhớ như thế nào?
Trong dự án dbt, bạn sẽ phân tách source, staging, intermediate và mart để các phép biến đổi có thể kiểm thử và tái sử dụng như thế nào?
Khi bảng đích dbt incremental cần nhận cả bản ghi mới và bản ghi được sửa, bạn sẽ xác định unique key và chiến lược merge như thế nào?
Nếu logic của một model dbt thay đổi cho cả dữ liệu lịch sử, bạn sẽ quyết định lúc nào cần full refresh và cách kiểm soát tác động lên dashboard ra sao?
Đối với dbt snapshot theo dõi thay đổi của thông tin khách hàng, bạn sẽ xác định chiến lược phát hiện thay đổi và xử lý bản ghi xóa như thế nào?
Khi một source trong dbt không cập nhật hai ngày dù pipeline vẫn chạy thành công, bạn sẽ thiết lập kiểm tra freshness và cảnh báo như thế nào?
Nếu các model dbt có quan hệ phụ thuộc phức tạp, bạn sẽ dùng DAG của dự án để chọn tập model cần chạy khi một bảng nguồn bị thay đổi như thế nào?
Đối với macro dbt dùng chung nhiều model, bạn sẽ tổ chức kiểm thử và kiểm soát phiên bản để tránh thay đổi ngoài dự kiến như thế nào?
Khi báo cáo doanh thu có phép biến đổi logic trong dbt, bạn sẽ ghi tài liệu định nghĩa cột và phép kiểm tra nghiệp vụ để người phân tích hiểu đúng ra sao?
Nếu một dbt model bắt đầu thất bại sau khi nguồn đổi kiểu dữ liệu, bạn sẽ xác định điểm phát hiện sớm và chiến lược tương thích lược đồ như thế nào?
Khi xây dựng CI cho dbt, bạn sẽ chọn tập model và kiểm thử đủ đại diện để đánh giá pull request mà không cần chạy lại toàn bộ kho dữ liệu ra sao?
Đối với hệ thống có nhiều pipeline cùng tiêu thụ bảng chung, bạn sẽ xây dựng lineage từ cột dữ liệu nguồn đến chỉ số dashboard như thế nào?
Nếu một cột ở bảng nguồn được đổi tên, bạn sẽ xác định các pipeline, model và dashboard chịu ảnh hưởng trước khi triển khai như thế nào?
Khi thông tin lineage tự động không ghi nhận đầy đủ logic bên trong UDF, bạn sẽ bổ sung metadata thủ công và đánh dấu mức tin cậy của quan hệ phụ thuộc ra sao?
Đối với mỗi lần chạy pipeline, bạn sẽ lưu những thông tin nào về dữ liệu đầu vào, phiên bản mã, tham số và output để có thể tái lập kết quả như thế nào?
Nếu một số liệu trên dashboard bị nghi sai, bạn sẽ truy ngược từ chỉ số cuối qua transformation, batch và nguồn đầu vào để tìm thời điểm phát sinh lỗi ra sao?
Khi các lớp dữ liệu có quyền truy cập khác nhau, bạn sẽ thiết kế phân quyền theo vai trò và nguyên tắc tối thiểu để bảo vệ dữ liệu nhạy cảm như thế nào?
Đối với dữ liệu cá nhân nằm trong bản sao lưu và partition lịch sử, bạn sẽ đánh giá yêu cầu xóa hoặc ẩn danh trên toàn vòng đời dữ liệu như thế nào?
Nếu hai nhóm cùng thay đổi schema bảng phục vụ, bạn sẽ sử dụng data contract và chính sách thông báo thay đổi để tránh làm hỏng người tiêu thụ ra sao?
Khi sử dụng catalog dữ liệu, bạn sẽ định nghĩa owner, độ nhạy cảm, lịch cập nhật và quy tắc mô tả dataset để người dùng chọn nguồn đáng tin ra sao?
Đối với pipeline ghi dữ liệu lên cloud storage, bạn sẽ quản lý secrets và danh tính thực thi để tránh khóa truy cập bị đưa vào mã nguồn hoặc log như thế nào?
Khi xây dựng DataOps CI/CD, bạn sẽ phân chia các bước lint, unit test, integration test và kiểm tra dữ liệu mẫu giữa các môi trường như thế nào?
Nếu thay đổi pipeline trên staging chạy đúng nhưng production có phân bố dữ liệu khác hẳn, bạn sẽ thiết kế kiểm thử đặc thù dữ liệu và rollout có kiểm soát ra sao?
Khi triển khai một pipeline mới thay thế pipeline cũ, bạn sẽ chạy song song và đối chiếu số liệu trong bao lâu, theo tiêu chí chênh lệch nào để quyết định chuyển nguồn?
Đối với hệ thống phải khôi phục sau lỗi ghi dữ liệu, bạn sẽ xác định điểm khôi phục, cách rollback và độ trễ có thể chấp nhận dựa trên yêu cầu nghiệp vụ như thế nào?
Nếu storage hoặc compute service không khả dụng tạm thời, bạn sẽ thiết kế retry và cơ chế giảm tải để tránh tạo thêm backlog gây nghẽn khi dịch vụ phục hồi ra sao?
Trong giám sát DataOps, bạn sẽ kết hợp metric độ mới, số dòng, lỗi chất lượng, thời gian chạy và chi phí để phát hiện suy giảm dù job vẫn báo thành công như thế nào?
Khi một cảnh báo pipeline thường xuyên tự phục hồi và gây mệt mỏi cho trực vận hành, bạn sẽ đặt ngưỡng, thời gian chờ và quy tắc phân cấp sự cố như thế nào?
Đối với job đột nhiên tăng chi phí gấp ba lần, bạn sẽ phân tích tác động của dữ liệu tăng, thay đổi code, shuffle và cấu hình tài nguyên như thế nào?
Nếu có nhiều pipeline cần ưu tiên trong giờ cao điểm, bạn sẽ phân bổ compute và lịch chạy dựa trên SLA và mức quan trọng của dữ liệu đầu ra ra sao?
Khi một dự án có nhu cầu giữ dữ liệu ba năm nhưng truy vấn thường xuyên chỉ trong ba tháng, bạn sẽ xác định chính sách lưu trữ nóng lạnh và vòng đời dữ liệu như thế nào?
Đối với sự cố sai dữ liệu đã lan tới nhiều báo cáo, bạn sẽ xây dựng quy trình xác định phạm vi ảnh hưởng, sửa dữ liệu và thông báo tới người tiêu thụ như thế nào?
Khi nhóm muốn tăng tốc phát triển pipeline mà vẫn giữ chất lượng, bạn sẽ chọn bộ metric DataOps nào để đo tần suất phát hành, tỷ lệ lỗi và thời gian phục hồi như thế nào?
Nếu doanh nghiệp chuyển từ warehouse truyền thống sang lakehouse theo từng miền dữ liệu, bạn sẽ lập lộ trình di chuyển, đối soát và cắt chuyển để hạn chế gián đoạn ra sao?
