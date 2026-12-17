Câu 1: Khi fact doanh thu lưu từng dòng đơn hàng, grain đúng của bảng là gì?
A. Một hàng cho mỗi sản phẩm trong danh mục hàng
B. Một hàng cho mỗi khách hàng trong mỗi tháng
C. Một hàng cho mỗi dòng sản phẩm thuộc một đơn
D. Một hàng cho mỗi đơn hàng trong từng ngày
Đáp án đúng: C

Câu 2: Với số lượng và doanh thu trong fact bán hàng, phép tổng hợp nào hợp lệ?
A. Cộng cả hai số đo qua các chiều phân tích hợp lệ
B. Không cộng được hai số đo vì ở mức giao dịch
C. Chỉ cộng doanh thu khi có khóa khách hàng riêng
D. Chỉ cộng số lượng theo chiều thời gian giao dịch
Đáp án đúng: A

Câu 3: Trong star schema, thuộc tính vùng của cửa hàng đặt ở đâu?
A. Bảng summary mới lưu vùng cho người dùng
B. Bảng nhật ký tác vụ lưu vùng mỗi lần nạp
C. Fact doanh thu lặp vùng trên từng dòng bán
D. Dimension cửa hàng lưu tên vùng kinh doanh
Đáp án đúng: D

Câu 4: Một khách được đổi nhóm nhưng báo cáo cũ phải giữ nhóm trước; chọn cách gì?
A. Snapshot fact xóa hàng trước ngày đổi nhóm khách
B. SCD Type 1 thay nhóm cũ trên mọi bản ghi khách
C. Dimension lưu duy nhất nhóm khách mới hiện tại
D. SCD Type 2 lưu phiên bản nhóm khách theo thời gian
Đáp án đúng: D

Câu 5: Khóa surrogate mang lại tác dụng nào khi mã khách nguồn bị đổi?
A. Chỉ lưu mã nguồn mới nhất mà không lưu lịch sử
B. Dùng mã lần chạy ETL làm khóa cho từng khách hàng
C. Giữ khóa trong kho độc lập với mã hệ thống nguồn
D. Đổi tất cả fact sang tên khách thay khóa tham chiếu
Đáp án đúng: C

Câu 6: Fact đã đến nhưng dimension khách chưa được cấp khóa; nên làm gì?
A. Dùng thành viên tạm và đối chiếu khi dim đến
B. Gán fact vào khóa khách gần nhất theo timestamp
C. Bỏ fact khỏi tất cả lần nạp cho đến hết năm
D. Tạm gán khách từ dimension có tên gần giống
Đáp án đúng: A

Câu 7: Sự kiện tham dự không có số đo nhưng cần phân tích ai tham dự; chọn bảng gì?
A. Bảng nhật ký job lưu nhãn lớp của người tham dự
B. Periodic snapshot lưu doanh thu mỗi ngày sự kiện
C. Factless fact lưu từng quan hệ tham dự sự kiện
D. Dimension có số đo đếm người trong từng cột
Đáp án đúng: C

Câu 8: Theo dõi đơn từ tạo tới giao và hoàn tất trong một hàng fact; chọn mẫu gì?
A. Transaction fact chỉ lưu trạng thái cuối mỗi đơn
B. Accumulating snapshot cập nhật các mốc tiến trình
C. Dimension sản phẩm chứa tất cả thời điểm giao hàng
D. Periodic snapshot chụp mọi đơn tại mỗi cuối ngày
Đáp án đúng: B

Câu 9: Nhiều bộ phận cần phân tích theo cùng phân loại sản phẩm; dùng gì?
A. Dimension riêng từng bộ phận với khóa khác nhau
B. Fact riêng từng bộ phận nhưng đổi tên phân loại
C. Conformed dimension dùng chung định nghĩa sản phẩm
D. Bảng tổng hợp xóa thuộc tính phân loại hàng hóa
Đáp án đúng: C

Câu 10: Một fact cần tham chiếu ngày đặt và ngày giao; thiết kế nào phù hợp?
A. Date dimension dùng hai khóa vai trò cho hai ngày
B. Dùng hai bản fact và không tham chiếu date dim
C. Chỉ nối date dimension theo ngày đơn được tạo
D. Chỉ lưu một timestamp để thể hiện cả hai mốc
Đáp án đúng: A

Câu 11: Một đơn có thể nhận nhiều ưu đãi đồng thời; biểu diễn quan hệ thế nào?
A. Đưa mọi mã ưu đãi vào một chuỗi trong fact
B. Gộp tất cả ưu đãi thành thuộc tính của khách
C. Chỉ lưu mã ưu đãi đầu tiên ở bảng đơn hàng
D. Bridge table nối đơn và nhiều mã ưu đãi
Đáp án đúng: D

Câu 12: Nguồn phát sinh insert, update và delete trong transaction log; nên thu thập ra sao?
A. Chỉ thu tập bản ghi mới trong báo cáo mỗi tháng
B. Dùng CDC đọc sự kiện từ log giao dịch nguồn
C. Chỉ đọc số hàng cuối ngày bằng full table scan
D. Dùng snapshot không giữ vị trí giao dịch nguồn
Đáp án đúng: B

Câu 13: Batch incremental dựa vào updated_at có rủi ro chính nào?
A. Mọi lần xóa đều sinh updated_at ở hệ thống nguồn
B. Bỏ sót thay đổi đến muộn ngoài khoảng watermark
C. Tất cả cập nhật đều nhận được đúng thứ tự gửi
D. Mọi mã khách hàng luôn tăng theo thời gian sửa
Đáp án đúng: B

Câu 14: Job nạp lỗi rồi được retry; đặc tính ghi nào giúp tránh nhân đôi?
A. Full replace mọi bảng dù job chỉ sửa một phân vùng
B. Random key write đổi khóa khi mỗi bản ghi được thử
C. Idempotent write cho cùng kết quả sau khi chạy lại
D. Append-only write tăng số hàng ở mỗi lần retry
Đáp án đúng: C

Câu 15: Hai CDC update cùng khóa đến ngược thứ tự phát sinh; nên dùng khóa sắp xếp nào?
A. Thứ tự theo tên cột được thay đổi gần nhất
B. Vị trí log hoặc phiên bản giao dịch ở nguồn
C. Thời điểm pipeline nhận được các thông báo
D. Thời điểm job đẩy sự kiện vào vùng bronze
Đáp án đúng: B

Câu 16: Cần chạy lại dữ liệu tháng trước sau khi sửa logic; thiết kế nào đúng?
A. Nạp thêm toàn bộ tháng cũ mà không khử trùng
B. Backfill phân vùng đã chọn và đối chiếu kết quả
C. Retry mọi DAG mà không giới hạn kỳ dữ liệu
D. Xóa kỳ hiện tại để thay bằng dữ liệu quá khứ
Đáp án đúng: B

Câu 17: CDC gửi tombstone cho bản ghi bị xóa; hệ thống đích nên làm gì?
A. Giữ bản ghi cũ và loại bỏ mọi sự kiện tombstone
B. Dùng tombstone để sinh khóa mới cho hàng dữ liệu
C. Tự đổi bản ghi thành giao dịch có tiền bằng không
D. Áp dụng chính sách xóa đã định cho bảng đích
Đáp án đúng: D

Câu 18: Báo cáo chỉ cần dữ liệu mới vào mỗi sáng; cách nạp nào phù hợp?
A. Batch theo lịch và công bố rõ thời điểm hoàn tất
B. Full refresh ở mỗi lần người dùng mở dashboard
C. Streaming liên tục dù không cần cập nhật trong ngày
D. Microbatch tùy ý không cần quy định cửa sổ kỳ
Đáp án đúng: A

Câu 19: Sự kiện xảy ra lúc 09:00 và tới pipeline lúc 09:08; event time là mốc nào?
A. Cuối ngày theo thời gian job chốt dữ liệu
B. 09:08 theo thời điểm pipeline nhận vào hàng đợi
C. 09:00, mốc sự kiện thật xảy ra tại nguồn
D. 09:08 theo thời điểm tác vụ bắt đầu xử lý
Đáp án đúng: C

Câu 20: Watermark trong tổng hợp streaming thường có chức năng gì?
A. Xác định cách đặt tên file dữ liệu đối tác
B. Xác định số partition đầu vào cho tất cả topic
C. Giới hạn số executor được cấp cho Spark
D. Giới hạn độ trễ cho trạng thái cửa sổ sự kiện
Đáp án đúng: D

Câu 21: Cần đếm sự kiện mỗi 10 phút, không có vùng cửa sổ chồng nhau; dùng gì?
A. Hopping window với bước nhảy ngắn hơn cửa sổ
B. Session window theo khoảng gián đoạn hoạt động
C. Tumbling window với các cửa sổ không chồng
D. Sliding window cập nhật từng lần có sự kiện
Đáp án đúng: C

Câu 22: State của streaming join hai luồng tăng liên tục; nên kiểm tra gì?
A. Tăng batch size để state được xóa tự động
B. Bỏ watermark để giữ không giới hạn sự kiện trễ
C. Đặt hạn lưu state và dọn trạng thái hết hạn
D. Tăng partition để giảm số sự kiện đang chờ khớp
Đáp án đúng: C

Câu 23: Đầu vào theo at-least-once có tính chất nào cần xử lý?
A. Một sự kiện sẽ luôn chỉ được giao đúng một lần
B. Một sự kiện luôn có thứ tự chung cho mọi phân vùng
C. Một sự kiện tự có transaction trong mọi hệ lưu trữ
D. Một sự kiện có thể được giao nhiều lần cho đích
Đáp án đúng: D

Câu 24: Để đạt exactly-once ở đầu ra bảng phân tích, cần phối hợp gì?
A. Checkpoint offset và commit đích có bảo đảm phù hợp
B. Đổi tên bảng đích sau mỗi lần job chạy xong
C. Tăng số consumer để loại được các sự kiện bị trùng
D. Bật retry vô hạn cho mọi lỗi và không cần khóa
Đáp án đúng: A

Câu 25: Sau crash, consumer Kafka nên đọc tiếp dựa vào thông tin nào?
A. Mã giao dịch cuối của mọi producer cùng lúc
B. Số cột mới xuất hiện trong bảng warehouse đích
C. Tên file Parquet được tạo trong lần đọc trước đó
D. Offset đã commit của từng partition được phân công
Đáp án đúng: D

Câu 26: Payload sự kiện vi phạm data contract; pipeline nên xử lý thế nào?
A. Tiếp tục bỏ kiểm tra với toàn bộ sự kiện sau
B. Tự thay schema nguồn theo giá trị vừa nhận
C. Cách ly sự kiện sai để phân tích và xử lý lại
D. Tự chuyển mọi cột không hợp lệ thành chuỗi rỗng
Đáp án đúng: C

Câu 27: Schema sự kiện thêm cột tùy chọn; tiêu chí nào cần kiểm tra trước triển khai?
A. Tương thích schema với phiên bản consumer hiện hành
B. Tương thích độ lớn của mỗi batch Spark hiện tại
C. Tương thích số lượng partition của topic cùng thời kỳ
D. Tương thích số lượng nhãn dùng trong dashboard
Đáp án đúng: A

Câu 28: CDR hay event thuộc kỳ đã chốt mới đến sau; xử lý nào bảo toàn nghiệp vụ?
A. Bỏ bản ghi đến muộn để giữ nguyên báo cáo kỳ trước
B. Xóa cả phân vùng cũ và thay bằng đúng một bản ghi
C. Thay event time bằng mốc nhận vào pipeline gần nhất
D. Điều chỉnh kỳ theo chính sách và giữ dấu vết bản gốc
Đáp án đúng: D

Câu 29: Sự kiện lỗi được xử lý lại sau khi sửa dữ liệu; nên lưu dấu vết gì?
A. Số thứ tự hàng ở bảng summary cuối cùng
B. Mã sự kiện và trạng thái các lần xử lý lại
C. Mã ngẫu nhiên khác nhau tại từng bước retry
D. Tên tập file được tạo trong lần nạp gần nhất
Đáp án đúng: B

Câu 30: Nhiều job ghi chung bảng lakehouse, cần cơ chế nào của định dạng bảng?
A. File CSV tự ghi chồng mà không cần log giao dịch
B. Folder dữ liệu chỉ giữ bản ghi cuối cùng của bảng
C. ACID transaction và kiểm soát commit cạnh tranh
D. Các tác vụ sửa file trực tiếp không quản lý phiên bản
Đáp án đúng: C

Câu 31: Trong kiến trúc bronze-silver-gold, silver chủ yếu chịu trách nhiệm gì?
A. Lưu cấu hình job, log chạy và biến môi trường
B. Chuẩn hóa, kiểm tra và làm sạch dữ liệu từ bronze
C. Trình bày KPI phục vụ trực tiếp bảng điều khiển
D. Lưu nguyên trạng mọi bản ghi đầu vào chưa xử lý
Đáp án đúng: B

Câu 32: Parquet có ưu thế gì khi truy vấn chỉ lấy vài cột?
A. Lưu JSON mỗi dòng thành một object storage file
B. Lưu theo cột nên giảm dữ liệu cần đọc từ đĩa
C. Lưu toàn bộ cột ở cùng một chuỗi văn bản
D. Lưu theo hàng nên tránh lọc dữ liệu không dùng
Đáp án đúng: B

Câu 33: Điều kiện SQL nào giúp pruning khi bảng partition theo ngày?
A. Đổi thời gian giao dịch thành chuỗi ở SELECT
B. Sắp xếp bảng theo giá trị số tiền tăng dần
C. Lọc tên sản phẩm không liên quan đến phân vùng
D. Lọc trực tiếp trên cột ngày phân vùng của bảng
Đáp án đúng: D

Câu 34: Hàng triệu file nhỏ trong data lake thường gây chi phí gì?
A. Overhead metadata và mở file cho mỗi tác vụ đọc
B. Loại yêu cầu thống kê kích thước phân vùng
C. Giảm số tác vụ cần tạo khi dữ liệu tăng lên
D. Giảm tổng thao tác lập danh sách file của Spark
Đáp án đúng: A

Câu 35: Streaming ghi quá nhiều file nhỏ; biện pháp bảo trì nào phù hợp?
A. Vacuum xóa mọi snapshot đang được phục vụ
B. Full refresh thay tên cột để thay đổi metadata
C. Compaction gộp file thành kích thước phù hợp
D. Schema inference dự đoán lại tên bảng đích
Đáp án đúng: C

Câu 36: Bảng hay lọc theo customer_id; clustering có tác dụng chính nào?
A. Đổi mã khách hàng thành khóa ngẫu nhiên mới
B. Tách mỗi dòng thành một phân vùng riêng biệt
C. Xóa thống kê của các file đã được tối ưu
D. Đưa dữ liệu liên quan gần nhau để bớt file đọc
Đáp án đúng: D

Câu 37: CDC gồm update và delete trên bảng lakehouse; thao tác nào phù hợp?
A. MERGE theo khóa và loại thay đổi của từng bản ghi
B. APPEND toàn bộ thông báo thành bản cuối dùng trực tiếp
C. DROP bảng đích trước khi xử lý từng CDC event
D. GROUP BY rồi bỏ tất cả trường thời gian phiên bản
Đáp án đúng: A

Câu 38: Cần so lại bảng trước một lần update sai; khả năng nào cần có?
A. Time travel về snapshot trước lúc cập nhật
B. Partition pruning bỏ các kỳ không liên quan
C. Broadcast join sao chép bảng sang mọi executor
D. Compaction gộp các file của kỳ đang bị lỗi
Đáp án đúng: A

Câu 39: Khi xóa thông tin cá nhân trong lakehouse, phạm vi nào cần kiểm tra?
A. Kiểu file CSV trong vùng lưu trữ tạm của hệ thống
B. Bản hiện tại, lịch sử snapshot và chính sách lưu
C. Số batch Spark đã từng đọc cột thông tin cá nhân
D. Dashboard đang sử dụng bản được cập nhật gần nhất
Đáp án đúng: B

Câu 40: Hai writer ghi vào cùng bảng lakehouse đồng thời; cần xác minh điều gì?
A. Phát hiện xung đột và bảo đảm commit nhất quán
B. Dùng overwrite thay cho commit có kiểm soát
C. Xếp thứ tự writer theo timestamp do client gửi
D. Chỉ kiểm tra số file do mỗi writer tạo ra
Đáp án đúng: A

Câu 41: Spark chưa tính kết quả sau các transformation cho tới action; đó là gì?
A. Materialization tự ghi file sau mỗi phép biến đổi
B. Static cache lưu dữ liệu sau mọi lệnh select
C. Eager evaluation tính ngay sau mỗi phép filter
D. Lazy evaluation trì hoãn thực thi đến action
Đáp án đúng: D

Câu 42: Phép groupBy theo khóa trong Spark thường tạo ra loại chi phí gì?
A. Chỉ đổi tên cột mà không phân phối lại hàng
B. Broadcast bảng kết quả cuối về driver trước khi tính
C. Checkpoint dữ liệu vào một bảng quan hệ ở nguồn
D. Shuffle trao đổi bản ghi giữa các partition
Đáp án đúng: D

Câu 43: Join fact lớn với dimension nhỏ vừa bộ nhớ; tối ưu nào hợp lý?
A. Broadcast bảng nhỏ để giảm shuffle ở fact lớn
B. Cross join rồi lọc dù đã biết khóa join chính xác
C. Collect fact vào driver rồi join bằng vòng lặp
D. Sort-merge join bằng cách nhân bản toàn bộ fact
Đáp án đúng: A

Câu 44: Một mã khách chiếm phần lớn dữ liệu ở Spark join; dấu hiệu gì xuất hiện?
A. Skew khiến một vài task xử lý lâu hơn các task khác
B. Schema drift làm mọi cột trong join đổi kiểu dữ liệu
C. File nhỏ làm mọi partition nhận lượng dữ liệu đều
D. Late event làm mọi stage phải chạy lại từ đầu
Đáp án đúng: A

Câu 45: Sau khi lọc dữ liệu, có quá nhiều partition nhỏ; nên cân nhắc gì?
A. Explode nhân bản dòng trước khi giảm partition
B. Collect mọi hàng về driver để chia lại dữ liệu
C. Repartition tăng mạnh số partition sau khi lọc
D. Coalesce giảm partition mà không cần shuffle lớn
Đáp án đúng: D

Câu 46: DataFrame trung gian được dùng nhiều lần; tối ưu nào phù hợp?
A. Collect mọi hàng về driver ở từng nhánh xử lý
B. Cache nếu lợi ích tính lại lớn hơn chi phí lưu
C. Shuffle lại toàn bộ dữ liệu sau mỗi lần sử dụng
D. Checkpoint rồi xóa mọi bảng nguồn ngay sau đó
Đáp án đúng: B

Câu 47: Spark AQE thường điều chỉnh kế hoạch truy vấn dựa vào gì?
A. Thống kê điểm chuẩn từ tập dữ liệu validation
B. Thống kê thực thi thu được trong quá trình chạy
C. Thứ tự các cột được viết trong câu lệnh SELECT
D. Cấu hình CPU của máy dùng để viết mã nguồn
Đáp án đúng: B

Câu 48: Filter từng partition không cần shuffle là loại phép biến đổi nào?
A. Wide transformation luôn trao đổi mọi hàng qua mạng
B. Action luôn trả toàn bộ dữ liệu về Spark driver
C. Narrow transformation chỉ dựa vào partition gốc
D. Broadcast operation nhân bản mỗi hàng ở mọi máy
Đáp án đúng: C

Câu 49: Trong dbt, ref('dim_customer') thể hiện ý nghĩa gì?
A. Tự cấu hình lịch chạy DAG theo thời gian thực
B. dbt ref ghi phụ thuộc và relation mô hình
C. Tự sinh primary key vật lý của kho dữ liệu
D. Đọc dữ liệu trực tiếp từ API của hệ thống bán hàng
Đáp án đúng: B

Câu 50: Source freshness trong dbt dùng để xác minh gì?
A. Độ trễ cập nhật nguồn so với ngưỡng thời gian
B. Model SQL đầu ra có đủ khóa ngoại và chỉ mục
C. Mọi cột bảng nguồn có đúng kiểu dữ liệu thiết kế
D. Job chạy có đủ số executor Spark theo kế hoạch
Đáp án đúng: A

Câu 51: Kiểm thử unique và not_null trên mã dòng dữ liệu nhằm bảo đảm gì?
A. Mã dòng luôn là số tự tăng liên tiếp mỗi ngày
B. Khóa không thiếu và không bị trùng giữa các hàng
C. Mã dòng giống một mã dùng ở bảng dimensional
D. Mã dòng được tạo từ partition key của warehouse
Đáp án đúng: B

Câu 52: Kiểm thử relationships trong dbt xác nhận tính chất nào?
A. Mọi trường dữ liệu phải dùng cùng một đơn vị đo
B. Số lượng dòng ở hai bảng phải bằng nhau sau join
C. Tập dữ liệu có cùng thời gian cập nhật gần nhất
D. Khóa tham chiếu phải tồn tại trong bảng đích
Đáp án đúng: D

Câu 53: Mô hình dbt incremental hoạt động thế nào ở lần chạy tiếp theo?
A. Chỉ thêm cột mới nhưng không cập nhật hàng đã có
B. Xây lại toàn bộ warehouse mỗi khi chạy mô hình
C. Xóa bản ghi lịch sử của tất cả staging models
D. Xử lý dữ liệu mới hoặc đổi bằng incremental
Đáp án đúng: D

Câu 54: dbt snapshot hữu ích khi cần kết quả gì?
A. Lưu lịch sử thuộc tính nguồn khi có thay đổi
B. Bảng tóm tắt phân vùng được ghi mỗi vài giây
C. Bộ bảng chỉ chứa trạng thái nguồn mới nhất
D. Bảng cache dữ liệu dùng riêng trong phiên test
Đáp án đúng: A

Câu 55: dbt seed phù hợp với kiểu dữ liệu nào?
A. Sự kiện clickstream chạy liên tục theo từng giây
B. Bảng tham chiếu nhỏ lưu dưới dạng file CSV
C. Dữ liệu ảnh gốc theo định dạng nhị phân lớn
D. Log CDC hàng triệu bản ghi từ message broker
Đáp án đúng: B

Câu 56: dbt exposure dùng để mô tả phụ thuộc với gì?
A. Phiên giao dịch tạm trong hệ thống OLTP nguồn
B. Spark executor nơi giữ dataframe được cache
C. Dashboard hay ứng dụng phụ thuộc dbt model
D. Partition Kafka mà consumer đang phân công đọc
Đáp án đúng: C

Câu 57: Một task DAG phụ thuộc hai task upstream; khi nào mới nên chạy?
A. Khi các điều kiện phụ thuộc upstream đã được thỏa
B. Ngay khi một upstream có bản ghi nhiều hơn bên kia
C. Ngay khi một upstream bắt đầu nhưng chưa hoàn tất
D. Ngay khi đồng hồ đến giờ dù các nguồn chưa sẵn
Đáp án đúng: A

Câu 58: Task nạp dữ liệu lỗi mạng rồi retry; thiết kế nào phù hợp?
A. Append lại toàn bộ dữ liệu mà không đối chiếu khóa
B. Bỏ toàn bộ lịch sử chạy trước để bắt đầu lại job
C. Ghi idempotent với khóa định danh ổn định khi retry
D. Đặt tên bảng đích mới khác nhau cho mọi lần thử
Đáp án đúng: C

Câu 59: Backfill doanh thu tháng 4 sau khi sửa SQL; cần kiểm soát yếu tố gì?
A. Append tháng 4 mà không kiểm tra khóa nghiệp vụ
B. Chỉ chạy lại tháng hiện tại vì đang là kỳ mở
C. Bỏ qua downstream do đã có kết quả lưu trước
D. Phạm vi dữ liệu chạy lại và tác động đến các kỳ khác
Đáp án đúng: D

Câu 60: File đối tác phải upload xong mới cho chạy downstream; cách điều phối nào tốt?
A. Chạy downstream trước rồi xóa các dòng thiếu
B. Sleep đúng năm phút mỗi lần đến giờ tác vụ chạy
C. Sensor hoặc event xác nhận file đã sẵn sàng và đầy đủ
D. Đọc file ngày trước khi không thấy file mới đến
Đáp án đúng: C

Câu 61: Nguồn đổi cột amount từ số sang chuỗi trái data contract; nên kiểm gì?
A. Kiểm tra schema sai so với data contract
B. Bỏ kiểm tra kiểu vì số liệu nhìn giống nhau
C. Cho phép downstream tự xử lý kiểu chuỗi mới
D. Ép dữ liệu sang số khi nạp mà không cảnh báo
Đáp án đúng: A

Câu 62: Tổng doanh thu raw và mart lệch sau xử lý hoàn; nên bắt đầu so ở đâu?
A. So số dòng fact trước và sau bước nạp lại
B. So số lượng đơn hàng và bỏ giá trị khoản hoàn
C. Đối chiếu giao dịch và quy tắc ghi nhận hoàn
D. So tổng doanh thu theo kỳ mà bỏ khóa giao dịch
Đáp án đúng: C

Câu 63: Cần truy ra nguồn và phép biến đổi tạo KPI sai; công cụ thông tin nào hữu ích?
A. Danh sách bảng cùng tên KPI ở môi trường staging
B. Lineage từ KPI tới nguồn và chuỗi biến đổi
C. Tên SQL của các biểu đồ trong dashboard cuối
D. Lịch chạy DAG và thời điểm dashboard cập nhật
Đáp án đúng: B

Câu 64: Job báo thành công nhưng dữ liệu không cập nhật; cần theo dõi gì?
A. Chỉ cờ success của task cuối trong công cụ DAG
B. Freshness, số hàng và biến động phân phối dữ liệu
C. Chỉ số commit ở repository triển khai pipeline
D. Chỉ version của hệ thống dashboard nội bộ
Đáp án đúng: B
