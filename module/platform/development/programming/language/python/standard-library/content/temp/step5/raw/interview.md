Một tiện ích Python nhận đường dẫn tệp từ người dùng trên cả Windows và Linux, nhưng đoạn mã hiện tự nối chuỗi bằng dấu gạch chéo; bạn sẽ dùng pathlib để xây dựng và kiểm chứng đường dẫn ra sao?
Một job quét thư mục bằng Path.rglob rồi ghi kết quả vào thư mục con của chính nguồn, khiến mỗi lần chạy lại thu thập thêm đầu ra cũ; bạn sẽ giới hạn phạm vi duyệt và loại trừ tệp thế nào?
Một chương trình tự động xóa ảnh cũ dựa trên tên thư mục nhưng đường dẫn người dùng nhập có thành phần .. dẫn ra ngoài vùng được phép; bạn sẽ xác minh đường dẫn đích trước khi xóa như thế nào?
Một script dùng Path.exists để kiểm tra tệp trước khi ghi, nhưng tiến trình khác có thể tạo tệp cùng tên ngay sau đó; bạn sẽ giải quyết rủi ro kiểm tra rồi mới thao tác ra sao?
Một nhóm dùng os.listdir để tìm hàng triệu tệp trong thư mục và nhận thấy hiệu năng giảm khi cần đọc metadata từng tệp; bạn sẽ so sánh cách duyệt với os.scandir như thế nào?
Một pipeline sao chép cây thư mục bằng shutil.copytree nhưng phải giữ symlink ở một số vị trí và bỏ qua dữ liệu tạm; bạn sẽ xác định chính sách sao chép và kiểm tra kết quả ra sao?
Một chương trình dùng shutil.move để chuyển file giữa hai ổ đĩa, nhưng lại giả định thao tác luôn nguyên tử như đổi tên trong cùng filesystem; bạn sẽ thiết kế khả năng khôi phục khi đang chuyển như thế nào?
Một worker ghi báo cáo trực tiếp vào file chính rồi bị dừng giữa chừng, khiến file đầu ra dở dang; bạn sẽ phối hợp tempfile và os.replace để bảo vệ kết quả cũ ra sao?
Một nhóm tạo file tạm bằng tên cố định dưới thư mục chia sẻ, khiến hai tác vụ đồng thời ghi đè dữ liệu của nhau; bạn sẽ dùng tempfile và quản lý vòng đời tài nguyên như thế nào?
Một tác vụ mở hàng nghìn file trong vòng lặp nhưng chỉ đóng ở nhánh thành công, làm tiến trình cạn descriptor khi xuất hiện lỗi; bạn sẽ vận dụng context manager để xử lý ra sao?
Một bộ thu thập dữ liệu phải giữ nhiều file và kết nối mở tùy số nguồn nhập, khiến cú pháp with lồng nhau khó kiểm soát; bạn sẽ vận dụng contextlib.ExitStack như thế nào?
Một công cụ dùng os.environ để lấy khóa truy cập nhưng không xử lý khi biến bị thiếu hoặc chứa giá trị không hợp lệ; bạn sẽ xác định cấu hình bắt buộc và lỗi khởi động ra sao?
Một script chạy ổn trong terminal nhưng lỗi khi chạy theo lịch vì current working directory không giống thư mục mã nguồn; bạn sẽ xử lý đường dẫn dựa trên vị trí nào như thế nào?
Một chương trình cần chạy trên Linux và Windows nhưng phụ thuộc lệnh shell cp hoặc rm, khiến môi trường mới thất bại; bạn sẽ chọn các API os và shutil có tính khả chuyển ra sao?
Một thư mục đầu vào có symlink trỏ về vùng cha nên thao tác duyệt đệ quy có nguy cơ xử lý lặp dữ liệu; bạn sẽ thiết kế chính sách theo symlink và phát hiện vòng thế nào?
Một hệ thống đổi tên hàng nghìn tệp theo mẫu mới, nhưng hai tên cũ ánh xạ vào cùng một tên đích; bạn sẽ xây bản xem trước và giải quyết xung đột tên như thế nào?
Một script theo dõi tệp mới dựa vào mtime nhưng các hệ thống nguồn dùng đồng hồ khác nhau, khiến có bản ghi bị bỏ sót; bạn sẽ bổ sung tiêu chí nhận diện thay đổi và checkpoint ra sao?
Một nhóm cần kiểm tra dung lượng trống trước khi giải nén tệp lớn nhưng vẫn muốn xử lý khi dự báo sai do tiến trình khác cùng ghi; bạn sẽ kết hợp dự phòng và xử lý lỗi như thế nào?
Một công cụ xử lý tên tệp chứa dấu tiếng Việt, ký tự kết hợp và dấu cách, nhưng so sánh tên theo chuỗi thô làm xuất hiện mục trùng; bạn sẽ áp dụng chuẩn hóa Unicode ở ranh giới nào?
Một file log đang được tiến trình khác ghi liên tục và script cần đọc các dòng mới mà không giữ toàn bộ file trong RAM; bạn sẽ thiết kế luồng đọc và xử lý dòng chưa hoàn chỉnh ra sao?
Một pipeline mở file CSV bằng encoding mặc định và đọc sai dữ liệu tiếng Việt trên máy Windows, dù Linux chạy đúng; bạn sẽ xác định encoding và kiểm soát lỗi giải mã như thế nào?
Một báo cáo văn bản xuất trên Windows bị chèn thêm dòng trắng khi xử lý CSV, còn Linux không gặp; bạn sẽ giải thích cách quản lý newline giữa open và csv.writer như thế nào?
Một tệp CSV từ đối tác có dấu phân cách là dấu chấm phẩy và cột mô tả chứa dấu xuống dòng trong dấu nháy; bạn sẽ sử dụng csv.reader để tránh tách sai bản ghi ra sao?
Một lệnh xuất CSV tạo giá trị bắt đầu bằng dấu bằng từ dữ liệu người dùng, khiến phần mềm bảng tính diễn giải thành công thức; bạn sẽ đánh giá an toàn khi xuất và kiểm thử nội dung thế nào?
Một ứng dụng nhận dữ liệu JSON có trường tiền tệ rất dài nhưng phép parse mặc định làm mất độ chính xác cần dùng; bạn sẽ chọn cơ chế chuyển số thích hợp khi dùng json ra sao?
Một API trả JSON thiếu trường tùy chọn ở một số bản ghi, nhưng pipeline dùng truy cập khóa trực tiếp rồi dừng toàn bộ; bạn sẽ thiết kế xác thực schema và giá trị mặc định ra sao?
Một script dùng json.dumps với object datetime và Decimal rồi nhận TypeError khi kết xuất, khiến nhóm định chuyển mọi giá trị thành chuỗi; bạn sẽ thiết kế serializer có hợp đồng rõ ràng ra sao?
Một job phải xử lý file JSON Lines vài gigabyte nhưng hiện gọi json.load cho toàn bộ nội dung và hết bộ nhớ; bạn sẽ tổ chức parse theo từng dòng và ghi nhận dòng lỗi thế nào?
Một nhóm dùng sort_keys để tạo JSON ổn định nhằm tính hash đầu ra, nhưng số thực và kiểu dữ liệu đầu vào vẫn đổi kết quả; bạn sẽ định nghĩa dạng biểu diễn chuẩn ra sao?
Một hệ thống tải cấu hình dạng TOML nhưng môi trường chạy dùng phiên bản Python chưa cung cấp tomllib; bạn sẽ kiểm tra mức tương thích và chọn cách triển khai ra sao?
Một tệp cấu hình INI chứa nhiều section, các tên tùy chọn tương tự nhau và ký tự nội suy, khiến configparser trả kết quả khác dự kiến; bạn sẽ xác định quy tắc đọc và kiểm chứng ra sao?
Một công cụ nhận XML từ đối tác và dùng ElementTree để tìm phần tử theo namespace, nhưng truy vấn không khớp dù tên tag nhìn giống nhau; bạn sẽ xử lý namespace và kiểm thử ra sao?
Một chương trình duyệt tài liệu XML rất lớn và giữ toàn bộ cây trong bộ nhớ, gây tăng RAM theo kích thước tệp; bạn sẽ xem xét iterparse và cơ chế giải phóng phần tử như thế nào?
Một hệ thống phải đọc XML không tin cậy từ bên ngoài, nhưng team muốn dùng parser mặc định cho mọi định dạng mà không xét nguy cơ XML đặc biệt; bạn sẽ đánh giá giới hạn và phương án an toàn thế nào?
Một email HTML chứa dữ liệu khách hàng được ghép thẳng vào thẻ hiển thị và một phần dữ liệu làm vỡ nội dung; bạn sẽ dùng các tiện ích thoát ký tự của thư viện chuẩn ở đâu?
Một bộ phân tích dữ liệu dùng re.match để kiểm tra toàn bộ mã đơn hàng, nhưng chuỗi có hậu tố sai vẫn được chấp nhận; bạn sẽ xác định điểm neo và hình thức kiểm tra toàn chuỗi như thế nào?
Một regex phức tạp dùng để phân tích văn bản đầu vào từ Internet khiến CPU tăng đột biến với một chuỗi được tạo có chủ ý; bạn sẽ đánh giá nguy cơ backtracking và giới hạn xử lý ra sao?
Một ứng dụng làm sạch văn bản bằng split đơn giản nhưng mất dấu cách có ý nghĩa trong chuỗi trích dẫn và nội dung nhiều dòng; bạn sẽ lựa chọn công cụ parsing phù hợp như thế nào?
Một hệ thống so sánh hai bản cấu hình dạng văn bản và muốn xuất bản diff để người vận hành duyệt, nhưng khác biệt xuống dòng làm báo cáo nhiễu; bạn sẽ dùng difflib và chuẩn hóa ra sao?
Một script xử lý tên người dùng bằng lower nhưng các ký tự Unicode đặc biệt không so sánh như dự kiến, khiến phát hiện trùng thiếu chính xác; bạn sẽ xem xét casefold và unicodedata như thế nào?
Một chương trình dùng string.Template để điền thông báo email nhưng dữ liệu có ký tự đô la và biến mẫu bị thiếu, gây lỗi khi chạy đêm; bạn sẽ kiểm tra template và trường đầu vào ra sao?
Một công cụ tạo báo cáo console cho terminal có chiều rộng khác nhau, khiến các đoạn văn bị vỡ dòng khó đọc; bạn sẽ vận dụng textwrap và xác định giới hạn trình bày như thế nào?
Một ứng dụng tính tổng tiền hóa đơn bằng float và khi xuất hàng nghìn giao dịch có sai số làm tròn, khiến đối soát lệch; bạn sẽ xây phép tính với decimal và chính sách rounding ra sao?
Một bộ xử lý dữ liệu thống kê tính trung bình trên tập chứa giá trị thiếu và số cực đoan, nhưng nhóm chọn mean mà không kiểm tra phân phối; bạn sẽ đánh giá statistics và bước kiểm tra dữ liệu như thế nào?
Một chức năng đổi đơn vị dùng fractions để lưu tỷ lệ chính xác nhưng kết quả biểu diễn không thuận tiện khi xuất JSON; bạn sẽ thiết kế ranh giới tính toán và serialization ra sao?
Một dịch vụ tạo mã ngẫu nhiên cho tên file tạm nhạy cảm bằng random rồi coi đó là token bảo mật, khiến rủi ro đoán trước tăng; bạn sẽ phân biệt random và secrets trong thiết kế ra sao?
Một API xác thực chữ ký thông điệp so sánh HMAC bằng toán tử == thông thường, khiến nhóm bảo mật yêu cầu rà cơ chế so sánh; bạn sẽ dùng hashlib, hmac và so sánh an toàn thế nào?
Một nhóm dùng uuid.uuid4 làm mã phiên chạy nhưng lại suy ra thứ tự tạo công việc từ chuỗi UUID, khiến báo cáo sắp xếp sai; bạn sẽ tách định danh và thông tin thời gian ra sao?
Một job đọc timestamp UTC nhưng hiển thị theo múi giờ địa phương bằng cách cộng cố định bảy giờ, khiến sự kiện ở vùng có DST sai; bạn sẽ dùng datetime và zoneinfo như thế nào?
Một lịch chạy đặt vào giờ địa phương bị lặp trong ngày chuyển từ giờ mùa hè, khiến sự kiện có thể gắn hai instant khác nhau; bạn sẽ mô hình hóa giờ mơ hồ với datetime ra sao?
Một bộ xử lý nhận datetime không có tzinfo từ API rồi so sánh với thời điểm UTC có tzinfo, gây lỗi hoặc sai logic; bạn sẽ xác định hợp đồng thời gian aware và naive ra sao?
Một hệ thống tính thời hạn đơn hàng bằng timedelta 24 giờ nhưng nghiệp vụ yêu cầu ngày làm việc theo lịch địa phương, khiến deadline lệch; bạn sẽ phân biệt khoảng thời gian và ngày lịch thế nào?
Một script dùng time.time để đo timeout của kết nối dài nhưng đồng hồ hệ thống bị chỉnh khiến kết quả đo âm hoặc tăng bất thường; bạn sẽ chọn time.monotonic và giải thích tiêu chí ra sao?
Một benchmark xử lý chuỗi dùng time.time cho một lần chạy, khiến số liệu bị nhiễu do warmup và lập lịch tiến trình; bạn sẽ thiết kế phép đo với timeit và thống kê lặp lại ra sao?
Một báo cáo cần tạo lịch tháng có ngày bắt đầu tuần theo quy định doanh nghiệp, nhưng thư viện calendar đang dùng cấu hình khác; bạn sẽ thiết kế cách sinh và kiểm thử ngày lịch như thế nào?
Một job xử lý thông báo chậm theo lịch đã lên nhưng script dùng sleep trong vòng lặp và không thể dừng ngay khi có yêu cầu; bạn sẽ đánh giá cách điều phối và cơ chế hủy ra sao?
Một pipeline muốn đếm tần suất mã trạng thái trong nhiều triệu sự kiện nhưng hiện viết nhiều vòng lặp và dictionary phức tạp; bạn sẽ đánh giá collections.Counter về độ đúng và tốc độ như thế nào?
Một hàng đợi tác vụ cục bộ dùng list.pop(0) liên tục và chậm khi hàng đợi dài, khiến nhóm muốn thay cấu trúc dữ liệu; bạn sẽ so sánh deque với list trong tình huống này thế nào?
Một báo cáo nhóm dữ liệu theo mã cửa hàng, nhưng khóa chưa có được xử lý bằng if lặp lại ở mọi nơi và đôi khi quên khởi tạo; bạn sẽ thiết kế việc gom nhóm bằng defaultdict như thế nào?
Một công cụ cần giữ tối đa 100 mẫu log cuối cùng cho mỗi job nhưng hiện giữ toàn bộ lịch sử trong RAM; bạn sẽ xác định cấu trúc deque có maxlen và quy tắc loại dữ liệu ra sao?
Một parser có các mức cấu hình mặc định, phòng ban và người dùng; nhóm ghép dictionary rồi làm mất dấu nguồn của giá trị; bạn sẽ so sánh ChainMap với cách hợp nhất rõ ràng ra sao?
Một pipeline dùng namedtuple cho bản ghi bất biến nhưng cần dần bổ sung validation và phương thức nghiệp vụ; bạn sẽ đánh giá chuyển sang dataclasses hoặc kiểu khác như thế nào?
Một đối tượng dataclass có field list mặc định dùng chung do khai báo sai, khiến các bản ghi mới chứa dữ liệu của bản ghi cũ; bạn sẽ phân tích giá trị mặc định có thể biến đổi ra sao?
Một job tuần tự hóa dataclass bằng asdict để gửi qua API, nhưng dữ liệu lồng sâu làm copy ngoài ý muốn và tăng RAM; bạn sẽ xác định chi phí chuyển đổi và phương án đo ra sao?
Một pipeline lưu trạng thái xử lý với Enum nhưng dữ liệu cũ vẫn chứa giá trị chuỗi không còn hợp lệ, làm bước khôi phục thất bại; bạn sẽ thiết kế ánh xạ tương thích và validation như thế nào?
Một chương trình dùng itertools.groupby để gom các giao dịch theo ngày nhưng đầu vào chưa được sắp xếp, khiến một ngày bị chia thành nhiều nhóm; bạn sẽ xác định tiền điều kiện của nhóm dữ liệu ra sao?
Một công cụ cần tạo mọi cặp sản phẩm để so sánh nhưng số lượng cặp tăng rất nhanh khi kho lớn, khiến quá trình hết giờ; bạn sẽ đánh giá itertools.combinations và giới hạn khối lượng ra sao?
Một batch muốn nối các luồng dữ liệu nhiều nguồn mà không sao chép toàn bộ vào list trung gian, nhưng vẫn cần bảo toàn thứ tự; bạn sẽ dùng itertools.chain và thiết kế kiểm thử thế nào?
Một báo cáo chỉ cần 20 giá trị lớn nhất trong vài triệu bản ghi, nhưng nhóm sort toàn bộ dữ liệu rồi mới cắt; bạn sẽ so sánh heapq.nlargest với sắp xếp toàn phần như thế nào?
Một job tra vị trí chèn trong danh sách đã sắp xếp nhưng nhiều nơi tự viết binary search và sai khi có khóa trùng; bạn sẽ ứng dụng bisect và xác định quy tắc thứ tự ra sao?
Một bộ lọc tính toán lặp lại cùng một kết quả tốn CPU, nên nhóm dùng lru_cache nhưng dữ liệu đầu vào thay đổi theo phiên; bạn sẽ thiết kế khóa cache và giới hạn vòng đời như thế nào?
Một hàm decorated bằng functools.wraps hoạt động trong lúc gọi nhưng hệ thống introspection không thấy metadata đúng khi thiếu wraps ở decorator cũ; bạn sẽ kiểm tra hợp đồng wrapper ra sao?
Một chương trình dùng operator.itemgetter để sắp xếp bản ghi nhưng có dòng thiếu trường, khiến lỗi giữa batch; bạn sẽ xác định schema và chính sách giá trị thiếu trước sorting như thế nào?
Một công cụ hợp nhất dữ liệu từ nhiều API và cần tính checksum của từng file, nhưng hiện dùng Python hash() rồi lưu qua các lần chạy; bạn sẽ lựa chọn thuật toán băm ổn định ra sao?
Một tác vụ đóng gói zip của nhiều thư mục nhưng có hai file cùng đường dẫn tương đối trong archive, khiến bên nhận không biết chọn file nào; bạn sẽ xây manifest và kiểm tra zipfile như thế nào?
Một job đọc file zip được cung cấp bởi đối tác nhưng tên entry chứa đường dẫn tuyệt đối hoặc thành phần .. gây rủi ro ghi ra ngoài thư mục đích; bạn sẽ kiểm tra và giới hạn trích xuất ra sao?
Một script cần xử lý file tar tải về từ Internet và phát hiện symlink hoặc hardlink đi ra ngoài vùng giải nén; bạn sẽ thiết kế chính sách kiểm tra entry trước khi gọi tarfile như thế nào?
Một chương trình giải nén tệp nhỏ thành hàng gigabyte dữ liệu, khiến ổ đĩa máy chủ đầy, dù tổng kích thước archive ban đầu rất thấp; bạn sẽ đặt giới hạn tài nguyên ra sao?
Một pipeline có dữ liệu văn bản lặp nhiều và cần chọn giữa gzip, bz2 và lzma, nhưng chỉ đo tỉ lệ nén mà bỏ qua thời gian; bạn sẽ so sánh trade-off trên dữ liệu thực như thế nào?
Một API dùng base64 để chuyển nội dung nhị phân qua JSON, nhưng nhóm nhầm encoding với bảo mật và ghi token trực tiếp trong log; bạn sẽ xác định ranh giới dữ liệu và an toàn như thế nào?
Một ứng dụng gửi gói tin nhị phân gồm header nhiều byte và payload, nhưng kết quả khác nhau giữa kiến trúc CPU; bạn sẽ dùng struct với endianness rõ ràng và kiểm thử ra sao?
Một chương trình dùng array cho tập số nguyên lớn nhưng chọn sai typecode theo nền tảng, khiến độ rộng dữ liệu không như dự kiến; bạn sẽ kiểm tra layout và giới hạn giá trị thế nào?
Một dịch vụ đồng bộ catalog bằng sqlite3 nhưng cập nhật hai bảng bằng hai transaction tách rời, khiến sự cố giữa chừng tạo dữ liệu không nhất quán; bạn sẽ thiết kế phạm vi giao dịch ra sao?
Một script dùng string formatting để ghép điều kiện SQL từ dữ liệu người dùng, khiến vừa lỗi ký tự đặc biệt vừa có nguy cơ injection; bạn sẽ vận dụng placeholder của sqlite3 như thế nào?
Một job đọc hàng triệu bản ghi SQLite bằng fetchall rồi hết RAM, trong khi chỉ cần xử lý từng phần; bạn sẽ thiết kế cursor, fetchmany và phân đoạn công việc ra sao?
Một ứng dụng SQLite có hai worker cùng ghi dẫn đến database is locked trong giờ cao điểm, khiến nhóm muốn tăng thread vô hạn; bạn sẽ đánh giá transaction, timeout và mô hình concurrency ra sao?
Một tool tạo bảng tạm SQLite để xử lý dữ liệu nhưng sau crash còn file journal và lần chạy lại không xác định được trạng thái; bạn sẽ thiết kế rollback và khôi phục như thế nào?
Một pipeline lưu đường dẫn tương đối trong database nhưng khi chuyển máy sang thư mục khác thì file liên quan không tìm được; bạn sẽ thiết kế dữ liệu định vị và quy tắc resolve như thế nào?
Một script chạy query SQL rồi không kiểm tra số bản ghi cập nhật, dẫn đến báo thành công dù điều kiện WHERE không khớp dòng nào; bạn sẽ xác định hậu điều kiện và logging như thế nào?
Một ứng dụng dùng shelve để lưu object Python giữa các phiên, nhưng định mở trực tiếp kho lưu trữ do nguồn không đáng tin cấp; bạn sẽ đánh giá serialization và mức tin cậy ra sao?
Một đội muốn dùng pickle để trao đổi object giữa hai hệ thống nhưng đồng thời nhận dữ liệu từ người ngoài, khiến nguy cơ thực thi mã tăng; bạn sẽ chọn định dạng và kiểm tra input thế nào?
Một lệnh xử lý chuỗi liên tục tạo BytesIO mới cho mỗi bản ghi và giữ lại mọi buffer, khiến bộ nhớ tăng; bạn sẽ đánh giá vai trò io.BytesIO và thời điểm giải phóng ra sao?
Một công cụ ghi file UTF-16 từ hệ thống cũ rồi gửi qua API nhận UTF-8, nhưng nhóm chuyển đổi bằng cách thao tác byte thủ công; bạn sẽ thiết kế decode và encode theo ranh giới ra sao?
Một ứng dụng có nhiều lớp buffer đọc ghi qua TextIOWrapper, khiến vị trí con trỏ không trùng sau khi trộn thao tác text và binary; bạn sẽ phân định trách nhiệm từng lớp I/O như thế nào?
Một parser xử lý ký tự lỗi bằng errors='ignore' rồi âm thầm mất dữ liệu gốc, khiến kiểm toán không thể truy dấu; bạn sẽ lựa chọn chính sách giải mã và ghi nhận lỗi như thế nào?
Một job xuất file JSON lớn được ghi bằng stream nhưng nếu giữa chừng lỗi thì tệp không còn JSON hợp lệ, gây hỏng job kế tiếp; bạn sẽ thiết kế file tạm và commit kết quả như thế nào?
Một ứng dụng CLI có nhiều subcommand như import, validate và report, nhưng hiện dùng if-else phân tích argv thủ công; bạn sẽ thiết kế argparse subparsers và trợ giúp như thế nào?
Một người vận hành truyền --limit -1 vào công cụ xóa tệp và chương trình hiểu sai ý nghĩa, khiến số lượng xóa vượt quy định; bạn sẽ dùng argparse để xác thực miền giá trị thế nào?
Một lệnh CLI hỗ trợ cả --quiet và --verbose nhưng khi dùng đồng thời lại ghi log ở mức không dự kiến; bạn sẽ thiết kế ngữ nghĩa tùy chọn và mức log rõ ràng ra sao?
Một chương trình dùng sys.argv để xác định file đầu vào nhưng khi import thành thư viện thì tự chạy thao tác xóa; bạn sẽ tách entrypoint và API importable như thế nào?
Một công cụ đọc dữ liệu từ sys.stdin qua pipeline shell, nhưng khi chạy tương tác thì chờ vô hạn không báo gì; bạn sẽ thiết kế giao diện stdin và điều kiện kết thúc đầu vào ra sao?
Một ứng dụng định in kết quả JSON máy có thể đọc lên stdout nhưng log trình chạy cũng in cùng luồng làm JSON hỏng; bạn sẽ tổ chức logging qua stderr và exit code như thế nào?
Một hệ thống ghi nhật ký bằng print ở nhiều module, khiến không thể lọc theo mức độ hoặc gắn ngữ cảnh job; bạn sẽ thiết kế logging với logger theo module như thế nào?
Một ứng dụng Python tạo logger và thêm handler mỗi lần một hàm được gọi, khiến cùng sự kiện xuất hiện nhiều lần trong tệp log; bạn sẽ kiểm tra cấu hình handler và propagation ra sao?
Một file log của job chạy đêm tăng hàng gigabyte vì không quay vòng, khiến ổ đĩa đầy và script ngừng; bạn sẽ chọn RotatingFileHandler hoặc TimedRotatingFileHandler thế nào?
Một thư viện bên thứ ba ghi nội dung nhạy cảm vào log DEBUG, nhưng môi trường production bật DEBUG toàn cục; bạn sẽ cấu hình logger hierarchy và bộ lọc dữ liệu ra sao?
Một script chạy cùng nhiều worker và mọi worker ghi đồng thời vào một file bằng FileHandler, khiến log bị xen kẽ; bạn sẽ thiết kế QueueHandler hoặc nơi tổng hợp log như thế nào?
Một pipeline có nhiều bước đồng thời nhưng mỗi dòng log không có run ID nên khó liên hệ nguyên nhân một báo cáo sai; bạn sẽ truyền ngữ cảnh vào LogRecord như thế nào?
Một job báo lỗi trong một tác vụ nền nhưng luồng chính vẫn trả mã thoát 0 cho scheduler, khiến người vận hành tưởng thành công; bạn sẽ tổ chức xử lý exception và exit status ra sao?
Một ứng dụng cần gọi chương trình chuyển đổi ngoài nhưng hiện ghép command thành chuỗi có tham số do người dùng nhập, dẫn tới nguy cơ shell injection; bạn sẽ thiết kế subprocess.run thế nào?
Một script gọi subprocess.run với check=False rồi dùng đầu ra dù tiến trình con báo lỗi, khiến báo cáo sai âm thầm; bạn sẽ kiểm tra returncode và stderr theo hợp đồng ra sao?
Một công cụ bên ngoài in hàng trăm MB ra stdout nhưng chương trình dùng Popen và chỉ chờ wait, khiến tiến trình con có thể bị nghẽn pipe; bạn sẽ quản lý giao tiếp process như thế nào?
Một chương trình gọi công cụ ngoài không đặt timeout nên job lịch bị treo khi tiến trình con kẹt, làm lịch sau chồng lên nhau; bạn sẽ thiết kế timeout, kill và cleanup ra sao?
Một lệnh Python chạy chương trình ngoài với encoding mặc định và giải mã sai thông báo tiếng Việt từ Windows, khiến log khó đọc; bạn sẽ cấu hình text và encoding ở subprocess như thế nào?
Một pipeline dùng subprocess với môi trường kế thừa toàn bộ biến của process chính, vô tình truyền token bí mật cho công cụ ngoài; bạn sẽ chọn danh sách biến môi trường tối thiểu ra sao?
Một service chạy lệnh có tên lấy từ PATH nhưng bị một binary khác cùng tên trong thư mục không tin cậy đánh tráo; bạn sẽ kiểm tra đường dẫn executable và môi trường thực thi như thế nào?
Một job phải dừng cả cây tiến trình con khi nhận lệnh hủy, nhưng hiện chỉ chấm dứt tiến trình cha và để lại worker; bạn sẽ thiết kế quản lý process group theo từng hệ điều hành ra sao?
Một tiện ích dùng shlex để phân tách command string nhưng sau đó bật shell=True, khiến các ký tự đặc biệt vẫn có thể được diễn giải; bạn sẽ xác định nơi có nguy cơ thực thi shell thế nào?
Một công cụ tự động nhận tín hiệu SIGTERM trong container nhưng mất dữ liệu vì đang ghi file trực tiếp, khiến lần restart lỗi; bạn sẽ thiết kế signal handler và điểm dừng an toàn ra sao?
Một chương trình phát hiện tên máy qua socket nhưng DNS lookup có thể chậm hoặc thất bại trong mạng doanh nghiệp; bạn sẽ quản lý timeout và fallback khi phân giải tên ra sao?
Một ứng dụng truyền dữ liệu qua TCP socket và giả định một lần recv trả đủ thông điệp, khiến thông báo bị cắt dưới tải; bạn sẽ thiết kế framing và vòng đọc theo giao thức như thế nào?
Một dịch vụ UDP gửi gói tin trạng thái nhưng đôi khi không đến hoặc bị trùng, trong khi báo cáo đòi dữ liệu chính xác; bạn sẽ xác định cam kết truyền và cơ chế xác nhận ra sao?
Một client dùng urllib.request lấy JSON từ endpoint HTTPS nhưng không đặt timeout và bỏ qua lỗi HTTP, dẫn tới tác vụ treo hoặc dữ liệu sai; bạn sẽ xử lý response và exception như thế nào?
Một API trả HTTP 429 với Retry-After nhưng script lặp ngay không có giới hạn, khiến tài khoản bị chặn lâu hơn; bạn sẽ thiết kế chiến lược retry và tôn trọng quota ra sao?
Một công cụ dùng urllib.parse.urljoin ghép URL với đường dẫn do người dùng nhập, nhưng giá trị có thể trở thành một URL tuyệt đối khác origin; bạn sẽ xác minh host đích ra sao?
Một tác vụ tạo URL query bằng nối chuỗi, khiến giá trị có dấu &, dấu cộng và tiếng Việt bị hiểu sai; bạn sẽ vận dụng urllib.parse.urlencode và kiểm tra ngược ra sao?
Một script dùng urlparse rồi kiểm tra tiền tố chuỗi để cho phép tải từ miền đối tác, nhưng URL chứa userinfo hoặc host gần giống lọt qua; bạn sẽ xác định quy tắc kiểm tra hostname như thế nào?
Một hệ thống tải tệp từ URL do người dùng nhập và có nguy cơ truy cập địa chỉ mạng nội bộ, khiến đội bảo mật yêu cầu chống SSRF; bạn sẽ dùng ipaddress và kiểm soát DNS ra sao?
Một ứng dụng kết nối máy chủ nội bộ bằng ssl nhưng nhóm vô hiệu hóa kiểm tra certificate để vượt lỗi, gây rủi ro MITM; bạn sẽ xác minh trust store và danh tính máy chủ như thế nào?
Một script kiểm tra chứng thư TLS trên máy phát triển thì đạt nhưng trên container lại thất bại do thiếu CA, khiến người vận hành định tắt verify; bạn sẽ thiết kế cách phân phối CA đáng tin ra sao?
Một công cụ gửi email bằng smtplib nhưng thất bại ở server yêu cầu TLS, và thông tin đăng nhập có thể xuất hiện trong log; bạn sẽ thiết kế phiên SMTP và bảo vệ secret như thế nào?
Một chương trình dựng email có tiêu đề và file đính kèm tiếng Việt nhưng bên nhận thấy tên tệp bị lỗi mã hóa; bạn sẽ sử dụng email.message và kiểm tra MIME như thế nào?
Một worker lấy email từ mailbox và phân tích từng part để tìm file đính kèm nhưng chọn nhầm nội dung HTML inline; bạn sẽ xác định ranh giới MIME và loại attachment ra sao?
Một ứng dụng dùng http.server để tạo endpoint thử nghiệm nhanh nhưng đội muốn đưa thẳng lên Internet như service production; bạn sẽ đánh giá giới hạn vận hành và bảo mật của công cụ ra sao?
Một nhóm dùng threading cho phép nhiều tác vụ tải dữ liệu mạng chạy đồng thời nhưng thấy CPU-bound transform không nhanh hơn như mong đợi; bạn sẽ phân tích GIL và loại công việc như thế nào?
Một job nhiều thread cùng tăng bộ đếm trong dictionary mà không có cơ chế đồng bộ, khiến kết quả thay đổi ngẫu nhiên; bạn sẽ thiết kế Lock hoặc cấu trúc thông điệp như thế nào?
Một hệ thống có producer và consumer dùng list chung rồi sleep để chờ phần tử mới, làm CPU tốn và đôi khi mất tín hiệu; bạn sẽ thiết kế queue.Queue cùng quy tắc dừng ra sao?
Một worker dùng concurrent.futures.ThreadPoolExecutor để tải tệp nhưng không xử lý exception trong Future, khiến job vẫn báo thành công; bạn sẽ thu thập kết quả và lỗi từng task như thế nào?
Một pipeline xử lý ảnh bằng ProcessPoolExecutor nhưng dữ liệu ảnh được gửi qua pickle rất lớn, làm thời gian IPC vượt chi phí xử lý; bạn sẽ đánh giá chia việc và đường truyền dữ liệu như thế nào?
Một ứng dụng multiprocessing chạy trên Windows báo lỗi khi khởi tạo worker vì module tự tạo process ngay khi import, khiến chương trình lặp spawn; bạn sẽ kiểm tra entrypoint như thế nào?
Một job dùng asyncio.gather cho nhiều request nhưng một coroutine ném lỗi, làm nhóm khó thu kết quả của các request khác; bạn sẽ xác định chính sách lỗi và hủy tác vụ ra sao?
Một tác vụ asyncio gọi hàm I/O đồng bộ mất hàng chục giây trong event loop, khiến mọi request khác chậm dù đã dùng async; bạn sẽ nhận diện blocking call và cách tách nó như thế nào?
Một nhóm dùng asyncio.wait_for để áp timeout nhưng coroutine bị hủy vẫn để lại tài nguyên tạm chưa đóng, khiến lần chạy sau thất bại; bạn sẽ thiết kế cancellation cleanup ra sao?
Một service chạy nhiều tác vụ nền bằng asyncio.create_task nhưng không giữ tham chiếu hoặc quản lý lỗi, khiến lỗi bị bỏ qua; bạn sẽ thiết kế vòng đời task và quan sát exception ra sao?
Một pipeline dùng contextvars gắn mã request vào log khi xử lý async, nhưng khi chuyển tác vụ qua thread thì ngữ cảnh không còn như kỳ vọng; bạn sẽ kiểm tra cơ chế lan truyền context ra sao?
Một ứng dụng cần phát sinh sự kiện đúng thời điểm nhưng dùng threading.Timer với nhiều đối tượng sống lâu, khiến việc hủy và shutdown khó kiểm soát; bạn sẽ thiết kế scheduler và cleanup thế nào?
Một bộ test đơn vị dùng unittest.TestCase nhưng setup tạo tệp thật trong thư mục người dùng, khiến CI làm hỏng dữ liệu; bạn sẽ thiết kế tempfile và fixture an toàn như thế nào?
Một hàm giao tiếp HTTP được test bằng unittest.mock nhưng mock luôn trả response hợp lệ, khiến đường xử lý timeout và lỗi JSON không được bao phủ; bạn sẽ cấu trúc kịch bản lỗi ra sao?
Một đội dùng patch vào sai namespace nên unit test vẫn gọi mạng thật dù tưởng đã mock, gây flakiness trên CI; bạn sẽ giải thích nguyên tắc patch nơi tên được tra cứu như thế nào?
Một dự án dùng doctest làm ví dụ API nhưng kết quả in ra chứa thứ tự phần tử không ổn định, khiến test không đáng tin; bạn sẽ thiết kế ví dụ có output xác định ra sao?
Một hàm chuyển đổi dữ liệu chạy chậm sau khi thay phiên bản Python, nhưng nhóm chỉ dựa trên cảm giác khi dùng CLI; bạn sẽ xây phép đo cProfile, timeit và dataset đại diện như thế nào?
Một tiến trình Python dùng bộ nhớ ngày càng tăng dù các đối tượng đầu vào đã được xử lý, nhưng profiler CPU không cho thấy nguyên nhân; bạn sẽ dùng tracemalloc để tìm nguồn cấp phát ra sao?
Một batch dùng gc.collect liên tục để chữa tăng RAM nhưng throughput giảm mà không giải quyết tham chiếu còn sống; bạn sẽ xác minh nguyên nhân bộ nhớ và vai trò của gc như thế nào?
Một service ghi log đã xong sau mỗi vòng nhưng khi chạy lại có bản ghi bị xử lý hai lần do file checkpoint ghi chưa bền vững; bạn sẽ thiết kế fsync, checkpoint và tính idempotent thế nào?
Một dự án chuẩn bị bàn giao công cụ tiêu thụ API, tệp và cron cho nhóm vận hành, nhưng không có kiểm tra khi nguồn mất mạng hoặc đổi schema; bạn sẽ xây runbook và checklist phục hồi ra sao?
Một job tổng hợp báo cáo dùng nhiều thành phần thư viện chuẩn nhưng không ghi phiên bản Python, timezone và mã hóa đầu vào trong manifest, khiến kết quả khó tái tạo; bạn sẽ thiết kế metadata thế nào?