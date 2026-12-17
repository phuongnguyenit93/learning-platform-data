Một dịch vụ Python dùng pathlib.Path để tập hợp toàn bộ tệp báo cáo trong thư mục, nhưng cron chạy với working directory khác môi trường phát triển; đường dẫn tương đối khiến chương trình lấy nhầm dữ liệu của tháng trước.
Một nhóm vận hành dùng Path.glob để lấy các tệp hóa đơn theo mẫu, nhưng dựa vào thứ tự trả về của hệ thống tệp để ghép dữ liệu; báo cáo xuất ra có thứ tự dòng khác nhau giữa máy Windows và Linux.
Một công cụ dọn thư mục sử dụng shutil.rmtree với đường dẫn được tạo từ mã khách nhập vào, nhưng mã có đoạn đi lên thư mục cha; thư mục ngoài phạm vi được phép có nguy cơ bị xóa.
Một chương trình chép tài liệu bằng shutil.copy rồi đối soát metadata trên máy đích; bản sao không giữ đầy đủ mốc thời gian và quyền như bản gốc nên quy trình kiểm toán báo sai khác.
Một script chạy Path.rename để chuyển file đã xử lý lên ổ mạng khác, nhưng thao tác không hỗ trợ di chuyển qua hai filesystem theo cách nhóm giả định; tệp đích không được tạo và trạng thái batch vẫn báo thành công.
Một job tạo file JSON kết quả bằng cách ghi trực tiếp vào tên đích rồi bị dừng lúc ghi giữa chừng; tiến trình khác đọc thấy JSON chưa hoàn chỉnh vì thiếu bước ghi tạm và thay thế nguyên tử.
Một hệ thống nhận tệp từ nhiều chi nhánh có tên giống nhau, nhưng công cụ sử dụng shutil.move sang một thư mục chung mà không kiểm tra đích; tài liệu của một chi nhánh có thể thay thế tài liệu khác.
Một trình quét dùng os.walk đi vào cây thư mục có symbolic link dẫn ngược về vùng đã duyệt; nếu bật chế độ theo liên kết, lượng đường dẫn xử lý có thể tăng vô hạn và làm chương trình treo.
Một script dùng os.stat để chọn tệp cũ theo st_mtime nhưng nội dung được đồng bộ từ nguồn khác với thời gian sửa đổi mới; chính sách lưu trữ theo tuổi tài liệu không còn đúng với nghiệp vụ.
Một tác vụ thu gom tệp chỉ dùng Path.suffix để nhận dạng CSV nhưng có tên như report.csv.gz; bộ lọc bỏ qua định dạng nén dù đó là đầu vào hợp lệ của hệ thống.
Một chương trình gọi os.listdir rồi mặc định mọi mục là tệp thông thường; khi xuất hiện subdirectory hay broken symlink, thao tác đọc bằng open thất bại giữa lô mà không có danh sách mục bỏ qua.
Một công cụ tạo thư mục xuất dữ liệu bằng Path.mkdir khi hai worker cùng chạy, một bên phát hiện thư mục đã tồn tại và thoát lỗi; xử lý cạnh tranh cần phân biệt thư mục hợp lệ với đường dẫn bị chiếm bởi tệp.
Một dịch vụ ghi log và dữ liệu vào cùng thư mục, nhưng số lượng tệp tăng đến hàng trăm nghìn; việc dùng một thư mục phẳng làm thao tác liệt kê chậm và khó kiểm tra nhóm nào đã xử lý.
Một pipeline xử lý tệp nhiều gigabyte dùng Path.read_bytes để nạp toàn bộ nội dung trước khi kiểm tra checksum; khi chạy song song nhiều tệp, RAM tăng vượt giới hạn container.
Một script mở tệp văn bản bằng encoding mặc định của hệ điều hành, rồi được chạy trên máy có locale khác; tên người Việt bị lỗi ký tự hoặc gặp UnicodeDecodeError trên một số nguồn.
Một hệ thống đọc tệp chứa BOM UTF-8 bằng encoding='utf-8' và so header đầu với tên cột mong đợi; ký tự BOM còn ở đầu làm tên cột đầu tiên không khớp dù nhìn trên màn hình giống nhau.
Một công cụ duyệt log bằng for line in file nhưng mỗi bản ghi có thể trải nhiều dòng, nhất là stack trace; bộ lọc coi các dòng tiếp theo là sự kiện độc lập và báo sai số lỗi thực tế.
Một ứng dụng dùng io.StringIO làm buffer tạo báo cáo rồi lưu cả nội dung rất lớn trong bộ nhớ; hệ thống xuất nhiều báo cáo song song làm peak RAM cao dù có thể stream từng phần.
Một script đọc dữ liệu nhị phân qua io.BytesIO và truyền memoryview cho module downstream; buffer bị đóng hoặc thay đổi trước khi consumer xong, khiến hợp đồng vòng đời dữ liệu trở nên không rõ ràng.
Một chương trình đặt newline mặc định khi xuất CSV và được chuyển giữa Windows và Linux; các tệp có dòng trống ngoài ý muốn hoặc kiểu xuống dòng không nhất quán khi xử lý bằng chương trình khác.
Một hệ thống lưu nhiều tệp tạm bằng tempfile.NamedTemporaryFile rồi yêu cầu một subprocess mở lại theo tên trên Windows; cách chia sẻ handle làm subprocess gặp lỗi truy cập trong khi cùng mã chạy được trên Linux.
Một job tạo tempfile.TemporaryDirectory rồi trả đường dẫn đến một tác vụ nền để xử lý sau; thư mục đã bị xóa khi context manager kết thúc, khiến tác vụ nền không thể tìm thấy dữ liệu.
Một công cụ cần tạo file kết quả tạm trong cùng volume với đích để thay bằng os.replace, nhưng thư mục tạm được tạo trên ổ khác; bước publish không còn bảo đảm tính nguyên tử như dự định.
Một script xuất dữ liệu bằng os.replace vào đường dẫn dùng chung trong khi người dùng đang mở tệp bằng phần mềm khác; khóa tệp và khác biệt hệ điều hành khiến thao tác publish thất bại bất chợt.
Một hệ thống lưu hồ sơ vào tệp ZIP bằng zipfile nhưng chỉ tin tên mục bên trong archive; tên có đường dẫn đi lên thư mục cha tạo rủi ro giải nén ngoài thư mục staging nếu không chuẩn hóa đích.
Một ứng dụng mở ZIP từ khách hàng bằng zipfile rồi giải nén toàn bộ, nhưng nội dung có tỷ lệ nén cực cao; dung lượng sau giải nén có thể vượt quota mặc dù file tải lên rất nhỏ.
Một công cụ dùng zipfile.ZipFile để ghi nhiều báo cáo và quên đóng archive khi một bước ném lỗi; central directory chưa hoàn chỉnh khiến bản ZIP giao cho khách không mở được.
Một script đọc tệp tar qua tarfile để triển khai tài liệu, nhưng thành viên có symlink hoặc đường dẫn tuyệt đối; nếu tin metadata archive, công cụ có thể tạo liên kết tới vị trí ngoài vùng cho phép.
Một pipeline nén log bằng gzip rồi tính checksum trên byte nén để nhận diện dữ liệu giống nhau; metadata và cách tạo stream nén có thể làm các file gzip khác byte dù nội dung giải nén giống nhau.
Một công cụ đọc tệp lớn có đuôi .gz bằng gzip.open nhưng cố dùng seek tùy ý tới hàng triệu vị trí; chi phí giải nén lại làm thao tác tra cứu ngẫu nhiên chậm bất thường.
Một hệ thống chép file qua shutil.copyfileobj với buffer nhỏ và cần tính hash khi truyền; quy trình hiện đọc lại toàn file sau khi sao chép nên tổng I/O tăng mạnh trên ổ mạng.
Một công cụ lưu bản sao lưu theo mã tệp mà chỉ dựa vào tên và kích thước để nhận trùng; nội dung đã thay đổi nhưng cùng kích thước khiến dữ liệu mới không được lưu vào kho backup.
Một chương trình sử dụng contextlib.ExitStack để mở hàng trăm tài nguyên tùy điều kiện; một nhánh chỉ đăng ký cleanup sau khi bắt đầu xử lý nên lỗi giữa bước mở và đăng ký để lọt handle.
Một script cần duyệt nhiều tệp nhị phân, nhưng chỉ xử lý ngoại lệ FileNotFoundError; tệp đang bị khóa hoặc thiếu quyền đọc được gộp thành lỗi không rõ nguyên nhân và dừng cả lô.
Một bộ xử lý tạo báo cáo theo thư mục ngày nhưng dùng ký tự tên file từ người dùng chưa được kiểm tra; trên Windows một số tên là thiết bị dành riêng hoặc có ký tự cấm, làm một phần kết quả không thể ghi.
Một ứng dụng làm sạch dữ liệu khách hàng bằng str.lower rồi đối chiếu tên có dấu tiếng Việt, nhưng cùng một ký tự Unicode có thể có nhiều dạng mã hóa; hai tên hiển thị giống nhau vẫn không khớp khóa tra cứu.
Một hệ thống so sánh định danh người dùng bằng str.lower mà yêu cầu không phân biệt chữ hoa thường quốc tế; một số ký tự có quy tắc case folding đặc biệt khiến kết quả đối chiếu thiếu nhất quán.
Một bộ lọc log dùng re.match để tìm mã lỗi ở bất kỳ vị trí nào trong dòng, nhưng biểu thức chỉ khớp đầu chuỗi; nhiều lỗi có tiền tố timestamp không được nhận diện.
Một script trích mã đơn bằng re.search với pattern dùng dấu chấm không escape, khiến nó chấp nhận cả ký tự không phải dấu chấm trong mã tài liệu và phân loại nhầm các tệp.
Một pipeline parse log dùng biểu thức chính quy với nhóm lặp tham lam trên chuỗi rất dài; khi dữ liệu có cấu trúc gần khớp nhưng thiếu phần kết thúc, thời gian xử lý tăng mạnh do backtracking.
Một công cụ kiểm tra email bằng một regex quá đơn giản rồi coi đó là bằng chứng địa chỉ có thể nhận thư; các miền không tồn tại vẫn được chấp nhận trong luồng gửi thông báo quan trọng.
Một bộ xử lý văn bản dùng re.sub với replacement chứa dấu gạch chéo ngược lấy từ người dùng; chuỗi thay thế bị diễn giải như escape hoặc backreference và nội dung cuối không như dự định.
Một script sử dụng str.split(',') để tách dữ liệu danh sách nhân viên, nhưng tên đơn vị có dấu phẩy đặt trong ngoặc kép; quy trình tạo nhiều trường hơn schema và làm lệch dữ liệu.
Một chương trình dùng textwrap.fill để định dạng biên bản rồi tính số ký tự trên từng dòng bằng len; các ký tự Unicode có chiều rộng hiển thị khác nhau khiến cột văn bản bị lệch khi in.
Một hệ thống dùng string.Template để dựng thông báo từ biến môi trường, nhưng tên biến trong template không tồn tại; thay thế thất bại và job dừng sau khi đã tạo các file khác.
Một công cụ xây báo cáo text bằng format string lấy tên field tùy ý từ cấu hình; khi field không tồn tại hoặc tham chiếu cấu trúc lồng nhau sai, việc render ném lỗi thay vì có thông tin kiểm tra trước.
Một pipeline dùng difflib.SequenceMatcher để nhận diện tài liệu gần trùng, nhưng mỗi cặp văn bản dài làm so sánh tốn nhiều CPU; thời gian tăng khó kiểm soát khi tập tài liệu lên hàng chục nghìn bản.
Một chương trình tạo mã hóa URL bằng urllib.parse.quote nhưng không xác định rõ phần path và query; ký tự dấu gạch chéo hoặc khoảng trắng được escape khác mục đích, làm endpoint đích không hiểu tài nguyên.
Một hệ thống nhận timestamp Unix tính bằng mili giây nhưng truyền trực tiếp vào datetime.fromtimestamp như thể đơn vị là giây; ngày kết quả vượt miền hợp lệ hoặc sai lệch rất lớn.
Một báo cáo dùng datetime.now không có timezone để ghi thời điểm chạy, rồi chuyển sang máy chủ UTC; các file được gắn tên theo ngày máy chủ thay vì ngày nghiệp vụ tại địa phương.
Một ứng dụng chuyển giờ hẹn từ múi giờ khách sang giờ lưu trữ bằng zoneinfo nhưng nhập naive datetime; thời điểm thực bị diễn giải theo múi giờ mặc định không được người dùng xác nhận.
Một quy trình đặt lịch lúc 01:30 ở vùng có daylight-saving time; một ngày có hai lần 01:30 và ứng dụng không xử lý thuộc tính fold nên lịch có thể được gắn sai lần xuất hiện.
Một phần mềm quản lý ca trực tính thời lượng bằng cách trừ hai giờ địa phương quanh lúc đổi giờ mùa hè; kết quả khác số giờ thực tế vì chưa thống nhất phép tính trên thời điểm tuyệt đối.
Một script dùng datetime.strptime với pattern chỉ chứa năm, tháng, ngày trong khi dữ liệu đầu vào còn thông tin múi giờ; parse thất bại ở những dòng mới được hệ thống nguồn nâng cấp.
Một ứng dụng tạo hạn xử lý bằng cách cộng timedelta(days=30) và coi như cộng một tháng lịch; các hồ sơ tạo ngày 31 nhận hạn khác quy định tháng kế tiếp của nghiệp vụ.
Một hệ thống tính mốc hết hạn bằng time.time và kiểm tra từng giây, nhưng đồng hồ hệ thống có thể được chỉnh lùi hoặc tiến; phép đo khoảng chờ cần phân biệt clock wall và monotonic.
Một tác vụ retry dùng time.sleep dài trong một worker duy nhất; khi có yêu cầu hủy job, chương trình không phản hồi kịp vì luồng đang ngủ mà không có cơ chế đánh thức.
Một ứng dụng hiển thị ngày theo locale thông qua locale.setlocale trên tiến trình có nhiều luồng; thay đổi locale toàn cục giữa các yêu cầu gây định dạng số và thời gian không nhất quán.
Một script parse lịch từ tệp CSV có các ngày 29/02 trong năm không nhuận; việc im lặng đổi sang 28/02 khiến báo cáo không phân biệt dữ liệu gốc sai với phép sửa có chủ ý.
Một hệ thống thống kê sự kiện bằng collections.Counter nhưng đưa vào các khóa gần giống nhau khác khoảng trắng và hoa thường; số lượt của cùng một sự kiện nghiệp vụ bị chia thành nhiều nhóm.
Một pipeline nhóm hồ sơ bằng itertools.groupby mà dữ liệu chưa được sort theo key; một mã khách xuất hiện rải rác tạo nhiều nhóm riêng và tổng cộng không đúng kỳ vọng.
Một công cụ kết hợp hai iterator bằng itertools.zip_longest rồi dùng fillvalue=0 cho mọi trường bị thiếu; trường văn bản bị biến thành số và các hàng lệch đầu vào không được cảnh báo.
Một dịch vụ dùng itertools.tee để cho hai consumer đọc lại cùng iterator mạng, nhưng consumer thứ hai rất chậm; buffer lưu các phần tử chưa đọc ngày càng lớn và bộ nhớ tăng theo chênh lệch tốc độ.
Một chương trình dùng itertools.cycle để lặp danh sách yêu cầu và quên điều kiện dừng; job tiếp tục chạy sau khi đã hoàn thành nhiệm vụ, chiếm một worker suốt đêm.
Một hệ thống tạo các cặp sản phẩm bằng itertools.product trên hai danh sách hàng chục nghìn phần tử; số kết hợp bùng nổ dù chỉ một số cặp đáp ứng điều kiện báo cáo.
Một ứng dụng dùng collections.deque để giữ hàng đợi sự kiện nhưng đặt maxlen hữu hạn; khi có burst dữ liệu, phần tử cũ bị loại âm thầm trước khi được gửi đi.
Một bộ tổng hợp dùng collections.defaultdict(list) cho hàng triệu khách hàng và lưu tất cả transaction từng khách; cấu trúc dữ liệu chiếm nhiều RAM dù báo cáo cuối chỉ cần tổng tiền và số giao dịch.
Một chức năng cache dùng functools.lru_cache cho hàm nhận tham số đại diện mỗi request, nhưng không giới hạn giá trị khóa hợp lý; bộ nhớ cache và số lượng bản ghi tăng theo lưu lượng người dùng.
Một thư viện xử lý stream dùng itertools.islice để đọc phần đầu dữ liệu rồi cố duyệt lại iterator gốc để tổng hợp; những phần tử đã tiêu thụ không còn xuất hiện khiến kết quả thống kê thiếu dữ liệu.
Một script tạo iterator generator đọc các dòng nhật ký rồi trả về từ hàm đã đóng file trong context manager; chỉ tới khi caller bắt đầu duyệt, mã mới phát hiện stream nguồn không còn mở.
Một công cụ hợp nhất CSV dùng csv.reader nhưng vẫn mở tệp với newline mặc định trên Windows; dữ liệu xuất có thêm dòng trống và quy trình nhập vào hệ thống đối tác hiểu nhầm số lượng bản ghi.
Một hệ thống nhận bảng CSV có dấu phẩy trong tên tổ chức và xuống dòng trong ô ghi chú, nhưng script dùng str.split thay cho csv.DictReader; trường dữ liệu bị lệch mà không có lỗi cấu trúc rõ ràng.
Một bộ import dùng csv.DictReader đọc header có hai cột trùng tên sau bước chuẩn hóa; bản ghi dictionary không giữ đủ cả hai cột nguồn và số tiền ở một cột có nguy cơ bị bỏ qua.
Một ứng dụng xuất CSV chứa văn bản người dùng bắt đầu bằng dấu bằng hoặc dấu cộng, rồi gửi cho nhân viên mở bằng Excel; các ô có thể được diễn giải như công thức thay vì dữ liệu.
Một tác vụ xử lý CSV từ ba quốc gia dùng một dialect cố định cho dấu phân cách và ký tự quote; các tệp từ thị trường dùng dấu chấm phẩy bị đưa cả dòng vào một cột.
Một job dùng csv.Sniffer để suy luận định dạng từ một đoạn đầu tệp chứa rất ít dòng và nhiều ô trống; dialect đoán sai cho phần dữ liệu còn lại và việc parse mất cột mà không được cảnh báo.
Một dịch vụ chuyển object datetime, Decimal và UUID vào json.dumps mà không có chính sách serialize; lỗi TypeError chỉ xuất hiện trên những giao dịch có kiểu dữ liệu đặc biệt.
Một chương trình đọc JSON có cùng tên khóa lặp hai lần trong một object; json.loads mặc định giữ một giá trị cuối nên thông tin xung đột của nguồn bị che đi trong quá trình xác thực.
Một công cụ gửi dữ liệu định danh số rất lớn qua JSON cho hệ thống dùng số thực dấu phẩy động; mã khách có nguy cơ bị làm tròn dù Python bên gửi vẫn biểu diễn được số nguyên chính xác.
Một service ghi nhiều object JSON độc lập nối liên tiếp vào cùng một tệp bằng các lần json.dump; file kết quả không còn là một JSON document hợp lệ để bên nhận parse toàn bộ.
Một ứng dụng đọc JSON từ API nhưng trường amount thập phân được parse thành float; khi cộng dữ liệu tài chính, số liệu có thể lệch dù biểu diễn text ban đầu chứa đúng chữ số.
Một bộ xử lý ghi JSON Lines cho các sự kiện nhưng một bên nhận cố gọi json.load trên toàn tệp; parser gặp lỗi extra data thay vì đọc từng dòng sự kiện độc lập.
Một chương trình dùng json.dumps với ensure_ascii mặc định rồi so checksum byte với hệ thống khác xuất UTF-8 trực tiếp; hai file JSON biểu diễn cùng nội dung nhưng hash khác nhau.
Một hệ thống chuyển cấu hình từ INI sang JSON nhưng configparser mặc định hạ chữ thường tên option; các key phân biệt hoa thường trong ứng dụng đích bị đổi hoặc va chạm.
Một công cụ cấu hình có phần trăm trong chuỗi kết nối và đọc qua configparser với interpolation mặc định; các dấu % bị xử lý như cú pháp tham chiếu khiến giá trị không thể đọc nguyên dạng.
Một ứng dụng đặt mật khẩu dịch vụ trong tệp INI thuộc thư mục dùng chung rồi ghi lại nội dung cấu hình khi debug; secret bị lộ qua log dù thư viện đọc cấu hình không có lỗi.
Một script sử dụng tomllib để đọc tệp TOML rồi gọi hàm ghi cấu hình theo kỳ vọng thư viện hỗ trợ cả chiều xuất; quy trình cập nhật cấu hình bị chặn vì tomllib chỉ hỗ trợ parsing.
Một ứng dụng triển khai trên Python phiên bản cũ nhưng dùng tomllib vốn có ở các bản mới; service ngừng khởi động sau khi chuyển runtime mà không có kiểm tra phiên bản tối thiểu.
Một hệ thống đọc tệp TOML có các giá trị thời gian và múi giờ, nhưng mã xử lý giả định mọi thời điểm luôn timezone-aware; những giá trị local datetime không kèm offset tạo sai lệch khi so sánh.
Một công cụ lấy dữ liệu XML từ đối tác và dùng xml.etree.ElementTree tìm đường dẫn không kèm namespace; toàn bộ kết quả tìm kiếm rỗng dù tài liệu có đủ node.
Một bộ nhập XML có những element tên giống nhau ở các namespace khác nhau; parser chỉ đọc local name khiến mã sản phẩm của hai chuẩn dữ liệu bị gộp nhầm.
Một ứng dụng chuyển XML thành dictionary đơn giản nhưng dữ liệu có các phần tử lặp và thuộc tính quan trọng; quá trình làm phẳng mất thứ tự hoặc ghi đè những trường cùng tên.
Một pipeline xử lý feed XML lớn dùng ElementTree.parse để nạp toàn bộ cây vào RAM; kích thước file tăng hàng chục lần khiến job đêm vượt giới hạn bộ nhớ.
Một công cụ đọc XML bên ngoài mà không giới hạn kích thước hay độ phức tạp đầu vào; dữ liệu được chế tạo để làm parser sử dụng nhiều tài nguyên hơn mức an toàn của dịch vụ.
Một bộ máy báo cáo lưu trạng thái xử lý bằng pickle rồi nhận file checkpoint từ nguồn không đáng tin; việc unpickle có thể thực thi hành vi không mong muốn thay vì chỉ khôi phục dữ liệu.
Một chương trình thay định dạng trao đổi JSON bằng pickle để lưu tùy ý mọi object; hệ thống khác dùng phiên bản Python và định nghĩa class khác không thể đọc checkpoint một cách ổn định.
Một job dùng sqlite3 lưu lịch sử các tệp đã xử lý nhưng tạo câu SQL bằng cách nối tên file vào chuỗi; tên file chứa dấu nháy làm truy vấn lỗi và dữ liệu đầu vào có thể can thiệp câu lệnh.
Một hệ thống tạo checkpoint bằng sqlite3 và ghi commit sau mỗi bản ghi, dẫn đến độ trễ lớn khi nhập hàng trăm nghìn dòng; nhóm chưa xác định ranh giới transaction phù hợp.
Một script mở hai kết nối sqlite3 cho hai worker cùng ghi vào một database file; khi tranh chấp khóa, một worker báo database is locked và mất bản cập nhật nếu không có chính sách xử lý.
Một pipeline lưu trạng thái job ở SQLite nhưng không có transaction bao quanh bước ghi checkpoint và đánh dấu kết quả; sự cố giữa hai thao tác khiến lần resume bỏ qua một đầu ra chưa được công bố.
Một chương trình dùng sqlite3.Row để tra cột theo tên nhưng query SELECT lấy hai cột từ hai bảng có tên giống nhau; mapping theo tên trở nên mơ hồ và dữ liệu được trích sai.
Một hệ thống ghi danh sách người nhận bằng email.message.EmailMessage nhưng không phân biệt header với nội dung body; ký tự xuống dòng từ nguồn nhập có thể phá định dạng metadata nếu không được kiểm soát.
Một công cụ tạo thư MIME bằng email.message rồi gắn tệp đính kèm hàng trăm MB trực tiếp vào một message trong RAM; quá trình tạo thư bị chậm và tiêu tốn nhiều bộ nhớ.
Một pipeline xác thực nội dung tệp bằng hashlib.sha256 và so kết quả giữa nguồn và đích; một nhánh dùng hash của đường dẫn hoặc metadata thay vì byte dữ liệu nên kiểm tra không chứng minh được tính toàn vẹn.
Một hệ thống chọn lọc tệp ZIP dựa trên tên đuôi .json nhưng bên trong chứa binary hoặc dữ liệu sai encoding; bước gọi json.loads lỗi khi xử lý muộn mà không có manifest kiểm tra đầu vào.
Một công cụ Python nhận lệnh dọn dữ liệu qua argparse nhưng chỉ có tham số positional là thư mục đích; nhân viên nhầm tham số khi chạy định kỳ và chương trình thao tác trên thư mục không được phê duyệt.
Một CLI tự động gửi báo cáo cho phép cùng lúc chọn --dry-run và --send, nhưng không định nghĩa quy tắc ưu tiên giữa hai cờ; một số người dùng tưởng chỉ xem trước trong khi email thật vẫn được gửi.
Một script sử dụng argparse type=int cho tham số số ngày lưu dữ liệu nhưng không kiểm tra miền giá trị; người vận hành nhập số âm làm bộ lọc chọn cả tài liệu mới để xóa.
Một bộ công cụ có nhiều tác vụ như import, export và audit nhưng dồn mọi cờ vào một parser; cùng tên tham số được hiểu khác nhau theo loại tác vụ, gây lỗi cấu hình khó phát hiện từ help.
Một ứng dụng gọi sys.argv trực tiếp để xử lý dấu cách và option tùy chọn, rồi nhận tham số chứa đường dẫn bắt đầu bằng dấu gạch; công cụ nhầm một tên tệp hợp lệ thành option không biết.
Một CLI hỗ trợ đọc mật khẩu từ tham số dòng lệnh để thuận tiện tự động hóa; giá trị nhạy cảm có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình mà nhân viên không chủ ý công khai.
Một tác vụ chạy bằng cron sử dụng sys.exit với mã 0 ngay cả khi 12 tệp đầu vào bị lỗi; bộ điều phối lịch đánh dấu thành công và không kích hoạt cảnh báo cho người trực vận hành.
Một ứng dụng dùng logging.basicConfig sau khi thư viện khác đã thiết lập handler; cấu hình mới không có tác dụng như mong đợi nên log chẩn đoán không được ghi đúng đường dẫn.
Một module xử lý tài liệu thêm FileHandler mỗi lần chạy hàm main trong tiến trình lâu dài; cùng một sự kiện được ghi nhiều lần và số file descriptor đang mở tăng đều.
Một dịch vụ dùng logger.exception trong khối except rồi thêm thông tin khách hàng nguyên dạng vào log; dữ liệu cá nhân đi vào kho nhật ký tập trung không đúng chính sách lưu trữ.
Một công cụ sử dụng RotatingFileHandler với giới hạn kích thước nhỏ nhưng nhiều tiến trình cùng ghi vào một tệp log; file rotation bị tranh chấp và có thể làm mất hoặc đảo thứ tự bản ghi.
Một ứng dụng ghi log với định dạng không có timestamp, process ID và run ID; khi có hai job trùng lịch, đội vận hành không thể xác định dòng lỗi thuộc lần xử lý nào.
Một script tạo log debug trên thư mục chỉ đọc của account dịch vụ; lỗi mở FileHandler khiến toàn bộ quy trình thất bại ngay từ startup dù phần xử lý dữ liệu không yêu cầu ghi tệp tại đó.
Một hệ thống cấu hình logging từ tệp và dùng disable_existing_loggers không như mong muốn; log của các thư viện HTTP và job con biến mất sau khi nâng cấp cấu hình production.
Một công cụ khởi chạy chương trình ngoài bằng subprocess.run với shell=True và ghép trực tiếp tên tệp do người dùng nhập; ký tự đặc biệt có thể được shell diễn giải thành lệnh khác.
Một script gọi subprocess.run để chuyển đổi tài liệu nhưng không đặt timeout; một bản PDF bị treo làm toàn bộ job đêm không bao giờ hoàn tất hoặc trả trạng thái lỗi.
Một chương trình gọi một executable bằng subprocess nhưng chỉ xem exit code, bỏ qua stderr; công cụ ngoài trả mã 0 kèm cảnh báo mất trang khiến hệ thống gửi bản báo cáo thiếu nội dung.
Một pipeline mở nhiều Popen nối qua pipe nhưng không đọc stderr của tiến trình phát sinh rất nhiều log; bộ đệm pipe đầy làm chuỗi xử lý dừng dù các tiến trình vẫn còn sống.
Một ứng dụng chạy subprocess và truyền toàn bộ dữ liệu rất lớn qua capture_output=True; output được gom vào RAM, khiến batch lỗi bộ nhớ dù phần kết quả chỉ cần ghi ra file.
Một script chọn executable bằng tên trần thay vì đường dẫn tuyệt đối trong môi trường có PATH thay đổi; máy production chạy bản công cụ cũ hoặc một file cùng tên ở thư mục khác.
Một công cụ truyền input văn bản tới subprocess nhưng chưa thống nhất text=True và encoding giữa caller với chương trình con; ký tự tiếng Việt bị lỗi khi đọc stdout trên Windows.
Một service cần gửi tín hiệu dừng cho một subprocess tree nhưng chỉ terminate tiến trình cha; các tiến trình con vẫn giữ tệp đầu ra và tiếp tục xử lý sau khi job đã bị đánh dấu hủy.
Một tác vụ tự động chạy công cụ ngoài rồi ghi kết quả vào cơ sở dữ liệu, nhưng retry khi subprocess bị timeout có thể chạy thêm một bản song song; cùng một tài liệu được xử lý hai lần.
Một script thiết lập current working directory khác qua subprocess.run(cwd=...) mà vẫn truyền đường dẫn tương đối tới tài liệu nguồn; chương trình con nhận sai vị trí file và báo thiếu dữ liệu.
Một chương trình tạo lệnh subprocess từ list đối số nhưng dùng check=False cho mọi lần gọi; tiến trình con trả mã lỗi khác 0 và bước Python tiếp theo vẫn xuất thông báo thành công.
Một hệ thống gọi urllib.request.urlopen tới API mà không có timeout; kết nối được thiết lập nhưng server không trả dữ liệu, làm một worker bị chặn lâu hơn SLA đã thỏa thuận.
Một bộ tải dữ liệu sử dụng urllib.parse.urlencode để dựng query nhưng truyền danh sách nhiều giá trị của cùng một khóa mà không cấu hình doseq; server nhận một chuỗi danh sách thay vì các tham số lặp.
Một script tải tệp bằng urllib.request nhưng không kiểm tra mã HTTP, Content-Type và kích thước trước khi lưu; trang lỗi HTML được đặt tên .csv rồi đi vào báo cáo như dữ liệu.
Một ứng dụng lấy endpoint URL từ tệp CSV và dùng urllib.request mở mọi địa chỉ; người dùng có thể cung cấp URL trỏ tới tài nguyên nội bộ mà job không được phép truy cập.
Một bộ nhận dữ liệu từ socket.recv giả định mỗi lần gọi nhận đúng một thông điệp JSON hoàn chỉnh; khi TCP chia nhỏ hoặc ghép nhiều thông điệp, parser báo lỗi ngẫu nhiên.
Một dịch vụ tự triển khai giao thức trên socket nhưng không giới hạn độ dài frame được client công bố; một request xấu làm tiến trình cấp phát vùng đệm lớn quá mức cần thiết.
Một chương trình gửi email bằng smtplib mà chỉ kiểm tra không phát sinh exception khi SMTP chấp nhận thư; bộ phận vận hành kết luận thư đã tới inbox dù server nhận chỉ mới đưa vào hàng chuyển phát.
Một công cụ SMTP dùng starttls nhưng không phân biệt kết nối đã mã hóa với cấu hình máy chủ không hỗ trợ; quy trình có thể gửi thông tin đăng nhập trong trạng thái không đạt chính sách bảo mật.
Một ứng dụng tạo email MIME qua email.message và gắn file đính kèm theo đường dẫn nhập; đường dẫn được thao tác không kiểm tra phạm vi nên chương trình có thể gửi nhầm tệp nội bộ.
Một hệ thống gửi nhiều thư từ cron và retry khi socket timeout sau lệnh DATA; server có thể đã nhận thư đầu nên lượt thử lại có nguy cơ gửi thông báo trùng đến người nhận.
Một công cụ đồng bộ tệp chạy đồng thời bằng ThreadPoolExecutor nhưng các worker cùng ghi vào một CSV kết quả; các dòng bị xen kẽ hoặc mất dữ liệu dù mỗi tệp nguồn được xử lý chính xác riêng rẽ.
Một ứng dụng tạo hàng nghìn futures qua concurrent.futures rồi gọi result theo thứ tự nộp việc; một tác vụ đầu tiên rất chậm khiến các kết quả đã xong phía sau không được xử lý kịp thời.
Một dịch vụ dùng ProcessPoolExecutor cho tác vụ CPU-bound nhưng truyền một object chứa lock và kết nối socket tới worker; bước serialize dữ liệu hoặc khởi tạo process thất bại ngoài môi trường phát triển.
Một chương trình sử dụng multiprocessing trên Windows nhưng chạy mã khởi tạo worker ngay tại top level của module; phương thức spawn làm các tiến trình con khởi động lại logic chính hoặc tạo process đệ quy.
Một pipeline dùng multiprocessing.Queue để gửi hàng triệu object lớn qua nhiều process; chi phí pickle và truyền dữ liệu chiếm phần lớn thời gian, còn RAM tăng theo backlog chưa được tiêu thụ.
Một service dùng threading.local để lưu thông tin người dùng theo thread pool và không xóa sau request; thread được tái sử dụng nên request tiếp theo có thể nhìn thấy dữ liệu của người dùng trước.
Một ứng dụng bất đồng bộ lưu request ID bằng biến toàn cục cho các coroutine; khi hai request chạy xen kẽ, log bị trộn ngữ cảnh vì state không được tách theo task qua contextvars.
Một trình tải API dùng asyncio.gather để chạy nhiều coroutine nhưng quên giới hạn concurrency; hàng nghìn kết nối cùng mở vượt quota của đối tác dù tốc độ xử lý ban đầu rất cao.
Một nhóm dùng asyncio để tải dữ liệu theo lô nhưng gọi time.sleep trong coroutine xử lý retry; event loop bị chặn và các request không liên quan đều tăng độ trễ.
Một thư viện dùng asyncio.wait_for quanh thao tác gửi dữ liệu, nhưng coroutine con có bước cleanup dài sau khi bị cancel; nhóm nhầm rằng timeout đồng nghĩa với mọi side effect đã dừng ngay.
Một tác vụ chạy nền được tạo bằng asyncio.create_task rồi không giữ tham chiếu hoặc theo dõi exception; lỗi của task không được đưa vào trạng thái job chính và báo cáo vẫn được gửi như thành công.
Một hệ thống dùng queue.Queue giữa thread sản xuất và thread tiêu thụ, nhưng quên gọi task_done ở một nhánh exception; thread điều phối chờ join mãi dù queue đã không còn item.
Một ứng dụng sử dụng queue.Queue không giới hạn cho các event đến nhanh hơn khả năng xử lý; trong một đợt tăng tải, bộ nhớ tăng liên tục dù CPU chưa đạt ngưỡng tối đa.
Một bộ đọc socket dùng selectors để quản lý nhiều kết nối nhưng không unregister descriptor đã đóng; bộ chọn còn trạng thái cũ và vòng lặp sự kiện phát sinh lỗi khi hệ điều hành tái sử dụng descriptor.
Một script dùng socketserver.ThreadingTCPServer để nhận lệnh điều khiển nhưng callback cập nhật dictionary dùng chung mà không đồng bộ; nhiều client đồng thời tạo trạng thái không nhất quán.
Một ứng dụng đăng ký signal handler để dừng job nhưng handler gọi nhiều thao tác I/O và lock phức tạp; việc shutdown giữa xử lý tạo deadlock hoặc trạng thái dở dang khó khôi phục.
Một nhiệm vụ chạy trên Windows dùng signal.SIGTERM để kiểm tra khả năng dừng như trên Linux; môi trường thực thi có tập tín hiệu hỗ trợ khác và quy trình đóng không còn tương thích.
Một script dùng atexit.register để lưu checkpoint khi kết thúc nhưng tiến trình có thể bị kill đột ngột; nhóm dựa vào callback atexit để bảo đảm dữ liệu luôn được ghi trong mọi sự cố.
Một dịch vụ ghi exception bằng traceback.format_exc nhưng gọi hàm này bên ngoài khối xử lý lỗi; log nhận thông báo không có exception hiện hành và mất thông tin cần điều tra.
Một chương trình sinh mật khẩu tạm bằng random.choice rồi gửi cho tài khoản mới; yêu cầu bảo mật cần nguồn ngẫu nhiên phù hợp với token nhạy cảm thay vì bộ sinh ngẫu nhiên mô phỏng.
Một hệ thống xác nhận webhook bằng so sánh trực tiếp chuỗi HMAC tạo bởi hmac và hashlib; nhóm chưa xem xét tính nhất quán của encoding, canonical payload và thao tác so sánh signature.
Một công cụ phát hành tệp dùng hashlib.sha256 để chứng minh tính toàn vẹn, nhưng file được thay đổi sau khi tính hash mà trước khi upload; manifest có thể không mô tả đúng byte đã gửi.
Một chương trình mã hóa dữ liệu nhị phân thành base64 rồi coi kết quả là dữ liệu đã được bảo vệ; tài liệu nhạy cảm vẫn có thể được giải mã trực tiếp bởi bất kỳ ai nhận chuỗi.
Một script dùng uuid.uuid4 tạo mã lần chạy nhưng chỉ ghi mã vào tên file, không gắn vào các bản ghi log; khi job gặp sự cố, đội hỗ trợ không liên kết được output với từng bước xử lý.
Một ứng dụng lưu trạng thái cấu hình bằng dataclasses.asdict trên object có cấu trúc lồng nhau và tham chiếu lớn; thao tác tạo bản sao dữ liệu không cần thiết làm tăng peak memory khi xuất báo cáo.
Một pipeline dùng functools.partial để gắn tham số vào callback gửi email, nhưng partial giữ tham chiếu tới một object tài liệu rất lớn; queue callback tồn tại lâu làm dữ liệu cũ không được giải phóng.
Một tiện ích nhập plugin bằng importlib theo tên module từ cấu hình bên ngoài, nhưng không kiểm soát danh sách module được phép; cấu hình có thể dẫn tới việc chạy mã không thuộc quy trình được phê duyệt.
Một ứng dụng đóng gói template cùng Python package, nhưng lúc chạy trên môi trường cài bằng wheel lại đọc tệp theo đường dẫn tương đối từ source checkout; template không còn nằm ở vị trí dự kiến.
Một bộ kiểm thử dùng unittest.mock.patch nhắm vào module định nghĩa hàm HTTP, nhưng code ứng dụng đã import trực tiếp hàm ở nơi khác; mock không chặn lời gọi mạng và test vô tình truy cập dịch vụ thật.
Một quy trình tự động hóa có test bằng tempfile.TemporaryDirectory nhưng kiểm tra sau khi rời context; dữ liệu đầu ra đã bị dọn trước khi assertion đọc file và lỗi bị hiểu nhầm là thao tác xuất thất bại.
Một script so kết quả kiểm thử của hai phiên bản bằng unittest nhưng phụ thuộc thứ tự dữ liệu từ os.listdir; cùng chức năng đôi khi pass và đôi khi fail vì test không chuẩn hóa đầu vào.
Một dịch vụ dùng time.perf_counter để đo thời gian từng giai đoạn nhưng lấy mốc từ time.time ở bước sau; hai hệ đồng hồ không cùng gốc khiến metric thời gian âm hoặc bất thường.
Một công cụ cảnh báo dựa trên logging.handlers.QueueHandler để tách ghi log khỏi worker, nhưng không có chính sách dừng QueueListener và flush; một phần log cuối cùng mất khi process thoát.
Một quy trình định kỳ ghi trạng thái bằng sqlite3 và gửi báo cáo mạng ngay trong transaction còn mở; timeout mạng giữ khóa database quá lâu và khiến những job khác bị chặn khi cập nhật tiến độ.
Một nhóm bàn giao công cụ dùng toàn thư viện chuẩn nhưng không ghi phiên bản Python, timezone, encoding và cấu hình hệ điều hành trong manifest; cùng input chạy ở máy khác tạo đầu ra khác hoặc phát sinh lỗi.
