Doanh nghiệp bán lẻ nhận doanh thu từ POS mỗi giờ và đơn thương mại điện tử mỗi ngày; dashboard tổng doanh thu cộng trùng đơn mua trực tuyến nhận hàng tại cửa hàng vì cùng giao dịch xuất hiện ở hai nguồn.
Hệ thống ERP gửi file CSV bán hàng lúc 02:00 mỗi ngày nhưng đôi khi gửi lại file của hôm trước; pipeline nhập đủ cả hai lần làm số lượng giao dịch trong bảng fact tăng gấp đôi.
Đội dữ liệu nhận bản ghi giao dịch ngân hàng theo giờ với khóa chính chỉ duy nhất trong từng chi nhánh; kho tập trung dùng khóa đó làm mã toàn cục và ghi đè giao dịch giữa hai chi nhánh.
Một công ty có 14 nguồn CRM cùng xuất trường customer_id nhưng định dạng và phạm vi định danh khác nhau; sau hợp nhất, một khách hàng có ba hồ sơ và hai người khác nhau bị ghép vào một tài khoản.
Ứng dụng di động lưu thời gian tạo sự kiện theo múi giờ thiết bị, máy chủ lưu theo UTC; báo cáo khách hoạt động mỗi ngày lệch giữa hai hệ thống ở thời điểm gần nửa đêm.
Dữ liệu clickstream được đẩy liên tục nhưng bộ phận phân tích cần bảng báo cáo cuối ngày bất biến; sự kiện đến muộn sau giờ chốt khiến tổng chuyển đổi hôm qua thay đổi không có dấu vết.
API đối tác cho phép đọc 500 bản ghi mỗi trang, song thứ tự phân trang thay đổi trong lúc có giao dịch mới; một lần thu thập bỏ sót một số bản ghi và lặp một số bản ghi khác.
Một API đối tác giới hạn 100 yêu cầu mỗi phút và trả lỗi 429 vào giờ cao điểm; tác vụ thu thập theo lịch bị thất bại nhiều ngày liên tiếp và không biết điểm tiếp tục hợp lệ.
Hệ thống kế toán gửi dữ liệu XML, JSON và CSV cho cùng một loại chứng từ; trường số tiền dùng dấu phẩy thập phân ở một nguồn và dấu chấm ở nguồn khác làm giá trị bị đọc sai.
Pipeline tải dữ liệu đơn hàng từ nhiều chi nhánh chỉ dựa vào updated_at; một chi nhánh có đồng hồ chậm 15 phút khiến bản ghi mới không bao giờ được nạp vào lần chạy kế tiếp.
Dữ liệu thanh toán có một số bản ghi cập nhật ngược trạng thái từ hoàn thành sang hoàn tiền; luồng nạp chỉ append và kho báo cáo tiếp tục ghi nhận toàn bộ số tiền thanh toán ban đầu.
Nhà cung cấp gửi file số dư khách hàng đã được nén, nhưng file đến trễ và thay thế bản cũ cùng tên; quy trình chỉ kiểm tên file nên bỏ qua bản sửa quan trọng.
Một sự kiện đặt hàng được gửi thành công tới message broker nhưng bên phát không nhận được xác nhận và gửi lại; kho lakehouse ghi nhận hai đơn giống nhau từ cùng một yêu cầu.
Một bảng nguồn chỉ có 15 triệu dòng nhưng phải tải lại toàn bộ mỗi đêm; thời gian chạy vượt cửa sổ bảo trì khi dữ liệu tăng 30% theo quý.
Nhóm cần nạp dữ liệu tồn kho từ hệ quản trị giao dịch mà không làm ảnh hưởng tốc độ bán hàng; việc truy vấn toàn bảng giờ cao điểm gây khóa và tăng thời gian phản hồi của POS.
Khi khởi tạo luồng CDC từ cơ sở dữ liệu sản xuất, snapshot ban đầu diễn ra đồng thời với các cập nhật mới; bảng đích thiếu một số thay đổi ở ranh giới chuyển từ snapshot sang log.
Một bản ghi CDC cho sản phẩm bị xóa ở nguồn nhưng phía kho chỉ nhận thay đổi thêm và sửa; sản phẩm đã ngừng kinh doanh vẫn xuất hiện trong báo cáo hàng đang bán.
Log CDC có sự kiện cập nhật trạng thái đơn hàng đến trước sự kiện tạo đơn do hai partition xử lý khác nhau; bảng đích tạm ghi đơn không tồn tại rồi bị tác vụ kiểm tra chất lượng từ chối.
Khách hàng sửa địa chỉ ba lần trong một giây và sự kiện CDC có cùng timestamp; logic chọn bản mới nhất theo thời gian không thể xác định thứ tự cập nhật cuối cùng.
Khi broker giữ lại dữ liệu bảy ngày, một consumer bị dừng mười ngày; sau khi khởi động lại, pipeline bắt đầu ở offset mới và thiếu toàn bộ sự kiện của ba ngày.
Một pipeline cần bảo đảm giao dịch được xử lý một lần về mặt nghiệp vụ dù consumer có thể đọc lại message sau crash; báo cáo đang cộng thêm doanh thu mỗi lần phát lại.
Dữ liệu sensor gửi cùng bản đo nhiều lần vì mạng chập chờn, nhưng mã thiết bị và thời gian đo không đủ phân biệt lần đo lại với hai phép đo hợp lệ trong cùng một giây.
Luồng Kafka chứa sự kiện của nhiều ứng dụng và mỗi ứng dụng dùng schema riêng; sau khi một producer đổi tên trường bắt buộc, consumer của kho bắt đầu bỏ qua toàn bộ sự kiện mới.
Một hệ thống gán event_time từ thiết bị IoT và processing_time trên máy chủ; báo cáo thời gian thực có đỉnh bất thường khi thiết bị mất mạng gửi bù dữ liệu sau hai giờ.
Đội phân tích muốn tổng số giao dịch theo cửa sổ 5 phút nhưng các sự kiện có thể đến muộn đến 20 phút; dashboard ban đầu và dashboard sau cập nhật cho các khoảng thời gian khác nhau.
Hệ thống vận tải ghi nhận xe vào kho theo thứ tự event_time, nhưng message được xử lý sai thứ tự; trạng thái xe bị chuyển từ đã rời kho trở lại đang xếp hàng.
Luồng streaming có hàng trăm nghìn sự kiện mỗi giây nhưng một khóa customer_id tập trung 40% lưu lượng; một task xử lý bị chậm trong khi phần lớn task khác gần như nhàn rỗi.
Job tính chỉ số vận hành gần thời gian thực bị backlog khi đối tác tăng gấp năm lần dữ liệu; độ trễ cập nhật dashboard vượt cam kết 2 phút dù broker vẫn nhận đủ message.
Nhóm phát triển dùng watermark 10 phút để đóng cửa sổ sự kiện, nhưng hệ thống cửa hàng ngoại tuyến gửi dữ liệu sau một giờ; giao dịch thật bị loại khỏi kết quả tổng hợp.
Dữ liệu kết nối giữa dòng đặt xe và dòng thanh toán có độ trễ khác nhau; một số chuyến chưa có thanh toán đúng thời điểm join nên dashboard hiển thị doanh thu bằng 0.
Một pipeline tính doanh số theo ngày trong Spark Structured Streaming phải khởi động lại sau lỗi; kết quả được ghi ra hai lần vì checkpoint và đích ghi không nhất quán.
Warehouse lưu một bảng fact_order ở mức một dòng trên mỗi đơn nhưng báo cáo muốn phân tích giảm giá theo sản phẩm; phép join sang bảng chi tiết làm doanh thu bị nhân theo số dòng hàng.
Bộ phận marketing muốn tính số khách mua lại từ bảng fact chứa mỗi dòng hàng trên hóa đơn; một khách mua ba sản phẩm trong một đơn bị tính thành ba lượt mua.
Một chuỗi cửa hàng thay đổi tên vùng bán hàng hàng quý; dashboard so sánh doanh thu năm trước theo vùng hiện tại hoặc theo vùng tại thời điểm bán cho kết quả khác nhau.
Thẻ khách hàng được phát lại sau khi mất, giữ cùng khách hàng nhưng mã thẻ thay đổi; mô hình dimension dựa trên mã thẻ khiến lịch sử doanh thu phân tán thành nhiều khách hàng.
Đơn hàng được thanh toán bằng hai phương thức trong một giao dịch; bảng fact_payment có hai dòng, khi join trực tiếp với fact_order_item làm giá trị mỗi sản phẩm xuất hiện hai lần.
Một doanh nghiệp quản lý số tiền theo VND và USD; dữ liệu tỷ giá ở ngày đặt hàng khác ngày thanh toán, nhưng bảng fact chỉ lưu tổng tiền đã quy đổi mà không giữ cơ sở tính.
Nhân viên bán hàng chuyển phòng ban ngày 15/08, trong khi báo cáo doanh thu tháng 08 muốn phân bổ theo phòng ban từng ngày; bảng dimension chỉ giữ phòng ban mới nhất.
Hệ thống có ba nguồn tạo ra khái niệm khách hàng đang hoạt động với định nghĩa khác nhau; tầng semantic của warehouse xuất cùng tên chỉ số nhưng các dashboard không khớp nhau.
Nhóm thiết kế muốn lưu lịch sử giá sản phẩm hiệu lực từ ngày 01/05 nhưng một thay đổi được nhập hồi tố ngày 20/05; báo cáo ngày 10/05 đang dùng giá hiện hành thay vì giá hiệu lực.
Bảng dimension customer dùng SCD Type 2 nhưng bản cập nhật thông tin có cùng effective_from với bản trước; hai phiên bản cùng hiệu lực khiến một giao dịch join thành hai dòng.
Một bảng fact chứa dữ liệu liên tục nhiều năm nhưng chưa phân vùng theo thời gian; truy vấn báo cáo bảy ngày gần nhất quét toàn bộ dữ liệu và chi phí tăng nhanh.
Kho dữ liệu có bảng fact rộng chứa thông tin địa chỉ hiện tại của khách; khi khách sửa địa chỉ, báo cáo vận chuyển lịch sử thay đổi theo dù kiện hàng đã được giao tháng trước.
Nhóm phân tích cần so sánh doanh thu gộp, doanh thu thuần và giá trị đơn đặt; bảng dữ liệu chưa tách hoàn tiền, hủy đơn và chiết khấu nên các chỉ số có cùng tên nhưng khác giá trị.
Kho dữ liệu nhận dấu thời gian đến từ ba thị trường nhưng chỉ dùng trường date theo UTC; báo cáo doanh thu ngày địa phương của thị trường Nhật bị cắt lệch hai giờ cuối ngày.
Lakehouse đang dùng tầng bronze để lưu dữ liệu gốc nhưng pipeline tự sửa định dạng ngày tháng ngay ở bronze; khi có tranh chấp, không còn bản nguồn để đối chiếu.
Tài liệu nguồn chứa thông tin cá nhân và dữ liệu doanh thu; nhóm muốn đưa vào silver chung cho nhiều phòng ban nhưng chưa xác định quyền xem trường nhạy cảm trước khi xuất bảng gold.
Một bảng Delta/Iceberg được cập nhật bằng MERGE theo mã giao dịch, nhưng mã giao dịch không duy nhất giữa các cửa hàng; một bản cập nhật tại cửa hàng A ghi đè dòng cửa hàng B.
Hàng triệu file Parquet nhỏ được tạo sau mỗi micro-batch trên object storage; truy vấn Spark phải mở quá nhiều file và thời gian liệt kê metadata vượt thời gian đọc dữ liệu.
Nhóm chọn partition theo customer_id cho bảng sự kiện có 8 triệu khách hàng; mỗi lần ghi tạo vô số thư mục nhỏ và hiệu năng đọc dữ liệu theo ngày giảm.
Job ghi dữ liệu vào lakehouse bị lỗi ở bước cuối nhưng một phần file đã xuất hiện trên storage; truy vấn bên ngoài định dạng bảng giao dịch đọc cả phần dữ liệu chưa được commit.
Đội dữ liệu chạy OPTIMIZE/compaction cho bảng hồ sơ giao dịch trong lúc job streaming đang ghi; một số consumer dùng file path cố định bị lỗi vì file đã được thay thế.
Một nhóm dùng time travel để đối soát báo cáo tháng trước, nhưng tác vụ vacuum đã xóa file lịch sử cần thiết trước khi hết thời hạn kiểm toán.
Schema nguồn bổ sung trường loyalty_tier và đổi kiểu discount_amount từ số nguyên sang số thập phân; tầng silver vẫn theo schema cũ khiến job nạp thất bại giữa ngày.
Nhóm vừa mở rộng schema để lưu địa chỉ dạng cấu trúc, vừa cần hỗ trợ những job đọc schema cũ; các bản ghi lịch sử và bản ghi mới không thể union trực tiếp.
Người dùng báo chỉ số tháng trước thay đổi sau khi chạy backfill bảng gold; quy trình chưa ghi rõ phiên bản dữ liệu nguồn, mã xử lý và ngày thực hiện lần tính lại.
Doanh nghiệp giữ dữ liệu gốc 90 ngày, dữ liệu phân tích 3 năm và audit log 5 năm; chính sách lifecycle trên object storage xóa cả snapshot cần cho báo cáo kiểm toán.
Một job dbt incremental lọc bản ghi theo ngày tạo lớn hơn ngày cuối cùng trong đích; bản ghi cũ được sửa hôm nay nhưng không được cập nhật vì ngày tạo không thay đổi.
Mô hình dbt có unique_key là mã đơn hàng nhưng bảng dữ liệu ở mức dòng sản phẩm; lần chạy incremental ghi đè các dòng cùng đơn và bỏ sót một số sản phẩm.
Một refactor đổi tên model staging trong dbt; các model downstream vẫn chạy ở môi trường dev nhưng deployment production thất bại do quan hệ phụ thuộc khác nhau.
Kiểm tra dbt unique và not_null đều đạt trên staging nhưng model join sang bảng dimension làm số hàng tăng gấp đôi; dashboard doanh thu sau build vượt doanh thu nguồn.
Kiểm tra dbt relationships báo nhiều khóa khách hàng chưa tồn tại do bảng dimension nạp sau bảng fact; pipeline báo lỗi chất lượng dù dữ liệu hoàn chỉnh ở cuối batch.
Bảng fact có trạng thái đơn hàng ngoài tập giá trị accepted_values sau khi sản phẩm ra mắt quy trình đổi trả mới; job dbt tiếp tục chạy nhưng kết quả business logic không xử lý trạng thái đó.
Nhóm dùng dbt snapshots để lưu lịch sử bảng giá nhưng nguồn không có trường updated_at đáng tin cậy; một lần thay đổi giá và đổi lại trong ngày không được phát hiện.
Bộ phận dữ liệu duy trì model dbt cho nhiều thị trường với điều kiện thuế khác nhau; logic điều kiện được sao chép vào 12 model và kết quả dần không nhất quán.
Quy trình build dbt chạy full-refresh cho bảng 600 triệu dòng sau mỗi thay đổi nhỏ trong staging; thời gian triển khai và chi phí warehouse tăng đột biến.
Một data contract quy định trường order_total không âm nhưng upstream mới gửi đơn hoàn tiền với giá trị âm; việc chọn giữa điều chỉnh contract và tách nghiệp vụ chưa được thống nhất.
Nhà cung cấp dữ liệu thay trường customer_phone từ bắt buộc sang tùy chọn mà không báo; dashboard phân nhóm khách hàng mất một phần lớn thông tin liên hệ.
Chỉ số số lượng giao dịch giảm 35% trong một ngày dù kiểm tra not_null vẫn đạt; file của một chi nhánh chưa được nạp nhưng pipeline không theo dõi mức độ đầy đủ theo nguồn.
Dòng dữ liệu có giá trị vận chuyển âm bất thường ở vài khu vực; hệ thống kiểm tra chỉ xét schema và kiểu dữ liệu nên chấp nhận toàn bộ bản ghi bất thường vào bảng gold.
Khi một bảng staging chứa tỷ lệ bản ghi không hợp lệ 0,4%, job đang dừng toàn bộ luồng báo cáo; hai phòng ban bất đồng về ngưỡng chấp nhận và cách xử lý các dòng bị cách ly.
Một pipeline xử lý đơn hàng bỏ qua 2.000 dòng lỗi parsing và đánh dấu chạy thành công; số lượng đơn ở gold thấp hơn nguồn nhưng không có bảng kiểm soát lỗi.
Nhóm muốn đối soát số bản ghi và tổng tiền giữa nguồn, bronze, silver và gold; mỗi tầng lọc hoặc hợp nhất dữ liệu theo quy tắc khác nhau nên số lượng giảm mà chưa có giải thích truy vết.
Hệ thống thu thập dữ liệu đặt vé từ đối tác bị trễ một ngày nhưng báo cáo sáng vẫn ghi nhãn dữ liệu mới nhất; người dùng vận hành ra quyết định theo thông tin cũ.
Một chỉ số được tính từ bảng silver đã cập nhật nhưng bảng gold chỉ làm mới lúc 04:00; dashboard hiển thị dữ liệu theo hai mốc khác nhau mà không ghi timestamp lần làm mới.
Nhóm cần giám sát 150 pipeline nhưng chỉ có cảnh báo job thất bại; một pipeline chạy thành công với đầu ra rỗng trong ba ngày không tạo bất kỳ cảnh báo nào.
Sau khi upstream đổi định dạng trường ngày, số dòng bị cách ly tăng gấp 20 lần; hệ thống chỉ lưu tổng số lỗi, không ghi nguồn và mẫu nguyên nhân khiến điều tra kéo dài.
Airflow DAG chạy thu thập lúc 01:00, biến đổi lúc 02:00, báo cáo lúc 03:00; công việc thu thập đến trễ nhưng tác vụ biến đổi vẫn đọc tập dữ liệu của ngày trước.
Luồng xử lý phụ thuộc ba nguồn từ các nhà cung cấp khác nhau; một nguồn thường đến trễ 45 phút và DAG có cơ chế đợi cố định 10 phút, khiến bảng tổng hợp thiếu dữ liệu.
Job điều phối thất bại sau khi ghi được nửa bảng kết quả và được tự động retry ba lần; bảng đích tăng số dòng ở mỗi lần thử lại vì thao tác ghi không idempotent.
Một DAG bị tắt lịch chạy trong ba ngày rồi bật lại; tùy chọn catchup gây chạy đồng thời hàng trăm kỳ lịch sử làm nghẽn warehouse sản xuất.
Một đợt backfill dữ liệu năm trước cần chạy lại nhiều partition nhưng các dashboard đang dùng bảng gold hàng ngày; tác vụ ghi đè partition gây kết quả tạm thời không hoàn chỉnh.
Pipeline xử lý 1 TB dữ liệu hằng đêm bằng Spark; sau khi thêm join với bảng dimension nhỏ, thời gian chạy tăng từ 40 phút lên 3 giờ vì shuffle trên toàn bộ bảng.
Spark join giữa fact 500 triệu dòng và dimension có một khóa null xuất hiện rất nhiều lần; một partition xử lý quá lâu dù các executor khác hoàn thành sớm.
Trong Spark, một bước groupBy customer_id khiến số lượng shuffle partition quá ít so với kích thước dữ liệu; một số executor hết bộ nhớ và ứng dụng bị retry nhiều lần.
Một job Spark báo bộ nhớ heap cao dù dữ liệu đầu vào không tăng; nhóm vừa thêm thao tác cache cho ba DataFrame nhưng không giải phóng các tập không còn dùng.
Nhóm xử lý dữ liệu văn bản nhiều ngôn ngữ bằng UDF Python trong Spark; chi phí tuần tự hóa làm tốc độ giảm mạnh so với các phép biến đổi dựng sẵn.
Spark đọc bảng Parquet 20 TB nhưng thực tế chỉ cần một tuần và ba cột; cấu hình truy vấn làm mất partition pruning và column pruning nên đọc hầu hết dữ liệu.
Một bảng dimension nhỏ được broadcast join trong Spark, nhưng sau đợt mở rộng dữ liệu nó tăng lên hàng GB; executor bắt đầu hết bộ nhớ khi broadcast không còn phù hợp.
Job Spark ghi 300 GB sang object storage nhưng tạo 200.000 file rất nhỏ; tải lên chậm và các tác vụ downstream tốn nhiều phút để mở danh sách file.
Dữ liệu của một số khách hàng lớn tạo các phân vùng không cân bằng trong Spark; nâng số executor không cải thiện đáng kể thời gian vì một task cuối chiếm phần lớn khối lượng.
Nhóm chuyển cùng một phép biến đổi từ SQL warehouse sang Spark nhưng số thập phân và cách xử lý null khác nhau; tổng doanh thu lệch vài đơn vị tiền tại một số đơn hàng.
Việc thay đổi định nghĩa một bảng chuẩn gây tác động dây chuyền tới hàng chục dashboard nhưng không có thông tin bảng upstream/downstream; nhóm chỉ phát hiện lỗi sau khi người dùng khiếu nại.
Cột customer_segment trong dashboard được tạo từ ba phép biến đổi qua staging, silver và gold; khi phân khúc bất thường, nhóm không truy được nguồn và phiên bản quy tắc tạo ra giá trị.
Một quy trình đổi tên trường giữa ingestion và model dbt mà không cập nhật catalog; analyst dựa vào mô tả dữ liệu cũ và hiểu sai ý nghĩa doanh thu.
Một sự cố có bảng gold bị thiếu đơn ở một chi nhánh, nhưng lineage không ghi mối quan hệ phụ thuộc tới API nguồn cụ thể; đội trực vận hành không biết ai sở hữu nguồn thiếu.
Hệ thống lưu lineage theo tên bảng nhưng không theo phiên bản code và khoảng chạy; khi cần tái lập báo cáo ngày 31/12, không xác định được logic và nguồn đã dùng lúc đó.
Nhân viên phân tích được cấp quyền đọc toàn bộ bronze để tự làm báo cáo; tầng dữ liệu này có email, số điện thoại và mã định danh nhạy cảm chưa được giảm thiểu.
Một khách hàng yêu cầu xóa dữ liệu cá nhân nhưng dữ liệu của họ còn trong bản snapshot, cache tính toán và bản sao phục hồi lakehouse; đội dữ liệu chưa có bản đồ phụ thuộc để kiểm soát phạm vi xóa.
Nhóm tạo bộ dữ liệu huấn luyện từ hành vi khách hàng nhưng pipeline dùng cả sự kiện phát sinh sau thời điểm dự đoán; mô hình thử nghiệm có điểm rất cao nhưng hiệu quả vận hành thấp.
Một dashboard KPI cần dữ liệu gần thời gian thực trong 30 giây còn báo cáo tài chính chốt mỗi ngày; đội kỹ thuật dự định dùng một bảng tính liên tục cho cả hai mà chưa xử lý dữ liệu đến muộn.
Khi triển khai thay đổi schema giữa hai môi trường, bản staging dùng dữ liệu mẫu còn production có giá trị null bất thường; pipeline chỉ thất bại sau khi chạy trên 200 triệu dòng thật.
DataOps pipeline cho phép merge code khi kiểm tra cú pháp thành công nhưng không chạy kiểm thử hợp đồng schema, dbt tests hoặc kiểm tra mẫu dữ liệu; lỗi chỉ xuất hiện sau khi production làm mới bảng gold.
Hệ thống chạy hai phiên bản pipeline trong lúc triển khai dần; phiên bản mới sử dụng công thức doanh thu khác nhưng cả hai đang ghi vào cùng một bảng đích.
Sau khi chạy lại job thất bại, bảng tổng hợp tuần có số liệu khác với bản đã xuất cho kế toán; đội vận hành chưa lưu checkpoint, đầu vào và phiên bản biến đổi để tái lập kết quả.
Dữ liệu từ đối tác bị sai trong một ngày và đã lan tới bronze, silver, gold và hai dashboard; nhóm cần xác định các bảng phụ thuộc và những kỳ chạy phải tái xử lý.
Pipeline ingest đặt trạng thái thành công sau khi file được tải xuống, nhưng dữ liệu chưa được parse và đối soát; dashboard downstream được kích hoạt trước khi tập dữ liệu đủ điều kiện sử dụng.
Điều phối pipeline cho nhiều khách hàng trên cùng cụm xử lý khiến batch của một khách hàng lớn chiếm toàn bộ tài nguyên; báo cáo của khách hàng nhỏ trễ so với cam kết dù nguồn đã sẵn sàng.
Chi phí xử lý dữ liệu tăng 60% sau khi thêm lịch cập nhật mỗi 15 phút; chỉ số kinh doanh không được sử dụng thường xuyên hơn và chưa có đánh giá chi phí trên mỗi lần làm mới.
Một báo cáo phải hoàn thành trước 07:00 và sử dụng bốn upstream có SLA khác nhau; dashboard thường hoàn thành lúc 07:30 nhưng các cảnh báo chỉ dựa vào việc job có lỗi hay không.
Khách hàng phát hiện doanh thu tháng đã khóa bị thay đổi do dữ liệu hoàn tiền đến muộn; hệ thống chưa phân biệt báo cáo ghi nhận theo sự kiện phát sinh và báo cáo chốt kỳ kế toán.
Bảng nguồn order_events có trường trạng thái đơn gồm created, paid, shipped, refunded; một đối tác mới thêm partial_refund nhưng các phép biến đổi gold đang âm thầm bỏ qua trạng thái này.
Một pipeline sử dụng bảng lookup ngoại tệ được cập nhật hàng ngày trong khi bảng sự kiện được backfill cho năm trước; kết quả quy đổi tiền lịch sử thay đổi theo bảng tỷ giá mới nhất.
Đội dữ liệu muốn chia sẻ một data product với phòng pháp chế; bảng gold hiện thiếu định nghĩa trường, ngày làm mới, nguồn gốc và owner nên người nhận không thể xác định có phù hợp mục đích sử dụng.
Trong tuần lễ bán hàng cao điểm, dung lượng clickstream tăng gấp mười lần; job Spark theo batch hàng giờ không còn hoàn thành trước lượt kế tiếp và các lần chạy bắt đầu chồng lấn.
Nhóm dùng cùng một pipeline cho dữ liệu nhà máy và dữ liệu giao dịch tài chính; bảng nguồn đầu tiên cho phép chấp nhận mất bản ghi cảm biến, còn nguồn thứ hai không được phép thất thoát giao dịch.
Đội vận hành nhận khiếu nại rằng chỉ số khách hàng mới giảm 20%, nhưng log job không có lỗi; đầu vào CRM thay định dạng mã khách mà các phép test null và số dòng không phát hiện.
Một model dbt thay đổi logic loại bỏ đơn hủy nhưng downstream không làm mới toàn bộ partition đã tính trước đó; báo cáo sau triển khai pha trộn hai định nghĩa doanh thu.
Pipeline sản xuất được cấu hình timeout 30 phút, trong khi mùa cao điểm Spark cần 35 phút để hoàn tất; tác vụ bị retry liên tục và chi phí compute tăng dù không có lỗi dữ liệu.
Một kho lakehouse có bảng phải phục vụ 100 người dùng đồng thời và job ELT ghi lớn mỗi giờ; truy vấn phân tích bị chậm bất thường khi công việc ghi dữ liệu bắt đầu.
Nhóm lưu dữ liệu đơn vị tiền tệ và dấu âm theo nhiều hệ thống nguồn; phép biến đổi làm tròn từ số thập phân sang số nguyên ở tầng staging khiến đối soát công nợ lệch qua nhiều kỳ.
Hệ thống muốn hiển thị trạng thái đơn mới nhất nhưng các bản CDC đến theo partition với thứ tự trễ; dùng thời gian đến để chọn bản mới nhất làm trạng thái đơn quay về giá trị cũ.
Chính sách bảo mật yêu cầu dữ liệu nhân viên chỉ tồn tại ở khu vực EU, song job backfill được cấu hình chạy trên cụm ở khu vực khác để giảm chi phí mà chưa kiểm tra nơi lưu bản trung gian.
Khi một nguồn có dữ liệu không hợp lệ, hệ thống cách ly bản ghi nhưng vẫn phát hành bộ dữ liệu gold cho người dùng; hợp đồng dữ liệu chưa định nghĩa rõ mức độ đầy đủ tối thiểu trước công bố.
Một pipeline tính số người dùng hoạt động theo sự kiện app, nhưng SDK gửi phiên app_started lặp khi mạng chập chờn; số phiên tăng đột biến trong khi số tài khoản thực không đổi.
Đối tác đặt vé gửi bản ghi hủy phòng trước bản ghi đặt ban đầu trong đợt đồng bộ trễ; bảng gold tạm tạo doanh thu âm và báo cáo mỗi giờ nhảy giữa hai giá trị.
Nhóm chuẩn hóa trường thời gian theo UTC nhưng bỏ thông tin múi giờ nguồn; khi đối soát nghiệp vụ tại chi nhánh, ngày hoạt động gốc không thể xác định chính xác.
