Một biểu mẫu phải kiểm tra toàn bộ mã đơn khớp regex, không chấp nhận chuỗi chỉ khớp đoạn đầu; API nào đúng?
A. Dùng re.match để kiểm tra từ đầu chuỗi
B. Dùng re.search để tìm vị trí khớp bất kỳ
C. Dùng re.findall để thu các đoạn khớp
D. Dùng re.fullmatch để kiểm tra toàn chuỗi
Đáp án đúng: D

Người dùng nhập từ khóa có dấu `.` và `*`, nhưng chức năng tìm kiếm phải coi chúng là ký tự thường; cần dùng gì?
A. Dùng re.DOTALL trước khi biên dịch regex
B. Dùng re.escape trước khi tạo biểu thức regex
C. Dùng re.MULTILINE trước khi thử regex
D. Dùng re.IGNORECASE trước khi thử regex
Đáp án đúng: B

Hai tên tiếng Việt hiển thị giống nhau nhưng mã Unicode khác dạng ghép dấu; thư viện chuẩn nào xử lý chuẩn hóa?
A. Dùng str.encode với bảng mã UTF-8
B. Dùng str.title để đổi kiểu chữ hoa
C. Dùng unicodedata.normalize với dạng NFC
D. Dùng textwrap.dedent để bỏ phần thụt
Đáp án đúng: C

Ứng dụng cần so khớp chuỗi không phân biệt chữ hoa/thường theo Unicode, vượt những trường hợp str.lower đơn giản; dùng gì?
A. Dùng str.casefold trước khi so sánh
B. Dùng str.capitalize trước khi so sánh
C. Dùng str.swapcase trước khi so sánh
D. Dùng str.title trước khi so sánh
Đáp án đúng: A

Một tool CLI cần ngắt đoạn văn thành nhiều dòng có chiều rộng chỉ định mà giữ nguyên các từ khi có thể; dùng gì?
A. Dùng textwrap.shorten với tham số width
B. Dùng textwrap.dedent để bỏ thụt đầu dòng
C. Dùng textwrap.indent để thêm tiền tố dòng
D. Dùng textwrap.fill với tham số width
Đáp án đúng: D

Chương trình cần datetime hiện tại có tzinfo UTC rõ ràng để trao đổi giữa các máy; cách tạo nào phù hợp?
A. Gọi datetime.utcnow() rồi giữ nguyên
B. Gọi datetime.now() không truyền vùng giờ
C. Gọi date.today() và tự ghép giờ phút
D. Gọi datetime.now(timezone.utc)
Đáp án đúng: D

Lịch hẹn cần hiển thị thời gian theo vùng IANA có quy tắc DST, thay vì một UTC offset cố định; nên dùng gì?
A. Dùng timezone(timedelta) cho offset cố định
B. Dùng zoneinfo.ZoneInfo cho múi giờ
C. Dùng calendar.timegm để đổi múi giờ
D. Dùng time.timezone làm vùng giờ động
Đáp án đúng: B

Một tác vụ cần đo timeout tương đối nhưng đồng hồ hệ thống có thể được chỉnh trong lúc chạy; nguồn thời gian nào phù hợp?
A. Dùng time.monotonic làm mốc chờ
B. Dùng time.time làm mốc chờ
C. Dùng datetime.now làm mốc chờ
D. Dùng date.today làm mốc chờ
Đáp án đúng: A

Nhận chuỗi datetime ISO 8601 thuộc định dạng Python hỗ trợ, cần parse thành datetime thay vì tự tách dấu; dùng gì?
A. Dùng datetime.fromisoformat với chuỗi
B. Dùng datetime.strftime với chuỗi
C. Dùng datetime.timestamp với chuỗi
D. Dùng datetime.ctime với chuỗi
Đáp án đúng: A

Cần đọc file UTF-8 nhỏ thành str qua pathlib với encoding tường minh để tránh phụ thuộc locale; gọi gì?
A. Dùng Path.read_bytes(encoding='utf-8')
B. Dùng Path.open(mode='rb') rồi nhận str
C. Dùng Path.read_text(encoding='utf-8')
D. Dùng Path.stat(encoding='utf-8')
Đáp án đúng: C

Một thư mục dự án có nhiều thư mục con, muốn duyệt đệ quy tất cả tệp `.csv` qua pathlib; dùng gì?
A. Dùng Path.glob('*.csv') trên thư mục gốc
B. Dùng Path.iterdir() rồi lọc thư mục gốc
C. Dùng Path.exists() cho từng tên dự đoán
D. Dùng Path.rglob('*.csv') để duyệt sâu
Đáp án đúng: D

Tập lệnh cần thư mục tạm tự được dọn khi rời phạm vi, kể cả khi xử lý ném lỗi; lựa chọn nào?
A. Dùng tempfile.gettempdir rồi ghi trực tiếp
B. Dùng tempfile.TemporaryDirectory với with
C. Dùng os.mkdir trong thư mục làm việc
D. Dùng pathlib.Path.mkdir rồi giữ thư mục
Đáp án đúng: B

Cần sao chép file và cố gắng giữ metadata như thời gian sửa đổi khi hệ điều hành hỗ trợ; API nào hợp lý?
A. Dùng shutil.copyfile để sao chép file
B. Dùng shutil.move để thay vị trí file
C. Dùng shutil.copy2 để sao chép file
D. Dùng shutil.copyfileobj chỉ copy stream
Đáp án đúng: C

Một tác vụ duyệt file con trực tiếp trong thư mục và kiểm tra file type với ít lời gọi stat riêng; dùng API nào?
A. Dùng os.listdir để nhận danh sách tên
B. Dùng os.scandir để nhận DirEntry
C. Dùng os.getcwd để lấy thư mục hiện tại
D. Dùng os.path.basename cho từng tên file
Đáp án đúng: B

Đã ghi file tạm bên cạnh file cấu hình và muốn thay file đích tồn tại theo thao tác đổi tên; chọn gì?
A. Dùng os.rename trên mọi hệ điều hành
B. Dùng shutil.copytree cho file đích
C. Dùng os.replace cho file đích
D. Dùng os.link rồi xóa tệp nguồn
Đáp án đúng: C

Dữ liệu CSV có hàng tiêu đề và ứng dụng muốn đọc mỗi dòng theo tên cột thay vì chỉ số; dùng gì?
A. Dùng csv.reader trả dict theo cột
B. Dùng csv.writer trả dict theo cột
C. Dùng csv.Sniffer tự trả mọi bản ghi
D. Dùng csv.DictReader trả dict theo cột
Đáp án đúng: D

Viết CSV bằng csv.writer trên Python cần xử lý newline theo khuyến nghị thư viện để tránh dòng trống thừa; mở file thế nào?
A. Mở file text với newline='\n' khi ghi CSV
B. Mở file nhị phân với encoding='utf-8'
C. Mở file text với newline='' khi ghi CSV
D. Mở file text với errors='ignore'
Đáp án đúng: C

Xuất dữ liệu JSON chứa tiếng Việt, muốn giữ chữ Unicode dễ đọc thay vì escape thành chuỗi \u; dùng option nào?
A. Dùng json.dumps(..., sort_keys=True)
B. Dùng json.dumps(..., ensure_ascii=False)
C. Dùng json.dumps(..., indent=None)
D. Dùng json.dumps(..., skipkeys=True)
Đáp án đúng: B

Dữ liệu JSON chứa số thập phân tiền tệ, cần tránh tạo float nhị phân trong quá trình parse; cấu hình nào phù hợp?
A. Dùng json.loads với parse_int=Decimal
B. Dùng json.dumps với default=Decimal
C. Dùng json.loads rồi ép từ float sang Decimal
D. Dùng json.loads với parse_float=Decimal
Đáp án đúng: D

Một file log `.gz` chứa văn bản UTF-8, cần đọc tuần tự các dòng mà không giải nén cả file ra đĩa; làm gì?
A. Dùng gzip.open với mode='rb' rồi nhận str
B. Dùng zipfile.ZipFile để đọc trực tiếp gzip
C. Dùng gzip.open với mode='rt' và encoding
D. Dùng io.StringIO để tự giải nén nội dung
Đáp án đúng: C

Một API cần buffer nhị phân trong RAM với giao diện read/write/seek tương tự file; dùng đối tượng nào?
A. Dùng io.StringIO cho bộ đệm bytes
B. Dùng tempfile.NamedTemporaryFile trong RAM
C. Dùng io.BytesIO cho bộ đệm bytes
D. Dùng memoryview cho file-like object
Đáp án đúng: C

Cần xử lý từng entry trong file ZIP mà không giải toàn bộ archive ra thư mục; cách nào phù hợp?
A. Dùng ZipFile.open để đọc thành viên ZIP
B. Dùng ZipFile.extractall trước mỗi lần đọc
C. Dùng shutil.unpack_archive để đọc từng dòng
D. Dùng gzip.open để đọc thành viên ZIP
Đáp án đúng: A

Một chương trình đếm số lượt xuất hiện của từng từ từ iterable và muốn lấy từ phổ biến nhất; cấu trúc nào phù hợp?
A. Dùng collections.Counter cùng most_common
B. Dùng collections.OrderedDict cùng sort
C. Dùng collections.ChainMap cùng keys
D. Dùng collections.namedtuple cùng count
Đáp án đúng: A

Đọc các dòng sự kiện rồi nhóm theo tên dịch vụ, muốn thêm dữ liệu vào danh sách mà không tự kiểm tra key; dùng gì?
A. Dùng collections.Counter(list) để nhóm
B. Dùng collections.defaultdict(list) để nhóm
C. Dùng collections.deque(list) để nhóm
D. Dùng collections.ChainMap(list) để nhóm
Đáp án đúng: B

Ứng dụng chỉ giữ 100 event gần nhất; muốn phần tử cũ tự rời hàng khi thêm event mới vượt ngưỡng; dùng gì?
A. Dùng collections.deque(maxlen=100)
B. Dùng collections.deque(maxsize=100)
C. Dùng queue.Queue(maxsize=100)
D. Dùng list với tham số maxlen=100
Đáp án đúng: A

Một generator đọc hàng triệu bản ghi, chỉ cần lấy 200 phần tử đầu mà không tạo list toàn bộ; dùng gì?
A. Dùng list(iterator) rồi lấy 200 đầu
B. Dùng itertools.cycle(iterator, 200)
C. Dùng itertools.repeat(iterator, 200)
D. Dùng itertools.islice(iterator, 200)
Đáp án đúng: D

Với iterable rất lớn, cần lấy năm bản ghi có điểm số cao nhất mà không sắp xếp toàn bộ dữ liệu; dùng gì?
A. Dùng heapq.nlargest(5, rows, key=...)
B. Dùng sorted(rows, key=...) rồi lấy năm đầu
C. Dùng heapq.nsmallest(5, rows, key=...)
D. Dùng itertools.islice(rows, 5) trực tiếp
Đáp án đúng: A

Lệnh `report --limit 10` cần tự parse cờ, chuyển kiểu số và báo lỗi nếu giá trị không hợp lệ; thư viện nào hỗ trợ?
A. Dùng sys.argv rồi tự kiểm tra các kiểu
B. Dùng getopt.getopt rồi tự ép kiểu
C. Dùng argparse.add_argument(type=int)
D. Dùng os.environ rồi tự ép kiểu
Đáp án đúng: C

Công cụ CLI có các lệnh con `import`, `export` với tập tham số riêng và thông báo help tương ứng; dùng gì?
A. Dùng ArgumentParser.parse_known_args()
B. Dùng ArgumentParser.set_defaults()
C. Dùng ArgumentParser.format_help()
D. Dùng ArgumentParser.add_subparsers()
Đáp án đúng: D

Một package nhiều module cần logger phân cấp theo tên module và dùng cấu hình logging chung; API lấy logger nào đúng?
A. Dùng logging.getLogger(__name__)
B. Dùng logging.getLogger() cho root logger
C. Dùng logging.basicConfig() làm logger
D. Dùng logging.captureWarnings() làm logger
Đáp án đúng: A

Trong `except` cần ghi thông điệp kèm traceback của exception đang được xử lý bằng thư viện chuẩn; dùng gì?
A. Dùng logging.error không kèm exc_info
B. Dùng logging.exception ở nhánh except
C. Dùng logging.info không kèm exc_info
D. Dùng logging.debug không kèm exc_info
Đáp án đúng: B

Ứng dụng ghi log ra file nhưng cần xoay file theo dung lượng tối đa thay vì để một file tăng mãi; handler nào phù hợp?
A. Dùng logging.handlers.TimedRotatingFileHandler
B. Dùng logging.FileHandler không xoay file
C. Dùng logging.StreamHandler ghi console
D. Dùng logging.handlers.RotatingFileHandler
Đáp án đúng: D

Tool gọi chương trình ngoài bằng đối số chứa tên file do người dùng nhập, muốn tránh shell diễn giải ký tự đặc biệt; cách nào?
A. Dùng subprocess.run với chuỗi, shell=True
B. Dùng subprocess.run với argv list, shell=False
C. Dùng os.system với chuỗi lệnh đã ghép
D. Dùng subprocess.Popen với chuỗi, shell=True
Đáp án đúng: B

Khi chương trình con exit code khác 0, tác vụ cần ném CalledProcessError ngay từ lời gọi run; dùng tham số nào?
A. Dùng subprocess.run(..., capture_output=True)
B. Dùng subprocess.run(..., text=True)
C. Dùng subprocess.run(..., check=True)
D. Dùng subprocess.run(..., shell=True)
Đáp án đúng: C

Một script có thể bị treo bởi chương trình con; cần giới hạn thời gian chờ lời gọi subprocess.run bằng tham số nào?
A. Dùng subprocess.run(..., input=5)
B. Dùng subprocess.run(..., timeout=5)
C. Dùng subprocess.run(..., cwd=5)
D. Dùng subprocess.run(..., env=5)
Đáp án đúng: B

Đã tạo Popen với stdout=PIPE và stderr=PIPE; muốn đợi hoàn thành, thu cả hai luồng tránh nghẽn pipe; dùng gì?
A. Dùng proc.wait() rồi đọc riêng từng pipe
B. Dùng proc.poll() rồi chỉ đọc stdout
C. Dùng proc.communicate() để lấy cả hai
D. Dùng proc.send_signal() rồi đọc stderr
Đáp án đúng: C

Query URL cần truyền danh sách hai giá trị cho cùng một khóa `tag`, mã hóa đúng để server nhận cả hai; dùng gì?
A. Dùng urllib.parse.urlencode với doseq=True
B. Dùng urllib.parse.urlencode với doseq=False
C. Dùng urllib.parse.quote cho dict nhiều giá trị
D. Dùng urllib.parse.urlparse cho dict dữ liệu
Đáp án đúng: A

Cần gửi HTTP request có header Authorization bằng thư viện chuẩn trước khi gọi urlopen; nên tạo đối tượng nào?
A. Dùng urllib.request.Request(headers=...)
B. Dùng urllib.request.urlopen(headers=...)
C. Dùng urllib.parse.urlencode(headers=...)
D. Dùng http.client.HTTPResponse(headers=...)
Đáp án đúng: A

Một client TCP biết frame dài N byte, socket.recv(N) đôi khi trả ít hơn N; xử lý đúng là gì?
A. Gọi recv một lần và mặc định đã đủ N
B. Đặt socket.settimeout rồi luôn nhận đủ N
C. Gọi socket.sendall để nhận phần còn thiếu
D. Lặp recv đến đủ N byte hoặc gặp EOF
Đáp án đúng: D

Ứng dụng dùng sqlite3 tìm đơn theo mã do user nhập, tránh SQL injection và xử lý bind dữ liệu đúng kiểu; viết câu lệnh nào?
A. Dùng f-string ghép user input vào câu SQL
B. Dùng cursor.execute với placeholder `?`
C. Dùng cursor.executescript với chuỗi đã ghép
D. Dùng str.format chèn input vào câu SQL
Đáp án đúng: B
