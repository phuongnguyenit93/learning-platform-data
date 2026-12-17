Một công cụ Rust xử lý log hàng chục gigabyte đang đọc toàn bộ tệp thành String trước khi lọc, khiến container hết RAM; nhóm cần xác định cách xử lý theo luồng và kiểm chứng bộ nhớ đỉnh.
Một ứng dụng đọc từng dòng từ ổ mạng qua BufReader nhưng phản hồi chậm khi dữ liệu đến theo từng đoạn nhỏ; cần phân biệt chi phí buffering với độ trễ quan sát.
Một chương trình ghi báo cáo CSV bằng BufWriter rồi thoát đột ngột sau khi trả mã thành công; phần cuối file bị thiếu, cần xem lại đường flush và xử lý lỗi ghi.
Một dịch vụ ghi file cấu hình mới bằng cách mở và truncate file cũ, khi mất điện giữa chừng file chỉ còn một nửa; cần xác định hợp đồng cập nhật dữ liệu bền vững.
Một công cụ sao chép tệp lớn qua std::io::copy nhưng dung lượng ổ đích cạn sau một phần ghi; cần xác định cách báo tiến độ, dọn file dở và thử lỗi I/O.
Một bộ đọc khung nhị phân gọi Read::read một lần để nhận header dài 16 byte nhưng thỉnh thoảng chỉ nhận 7 byte từ socket; cần xác định ranh giới thông điệp và EOF.
Một client nhận dữ liệu từ TCP stream nhưng sử dụng read_to_end trong khi server giữ kết nối mở; request bị treo, cần phân tích giao thức đóng khung và giới hạn dữ liệu.
Một parser đọc các trường số trong file binary viết ở máy kiến trúc khác và thấy giá trị sai; cần xác định quy ước endianness, alignment và phép kiểm tra mẫu byte.
Một chương trình dùng BufRead::lines để đọc nhật ký nhưng file có byte UTF-8 không hợp lệ; việc parse ngắt giữa chừng, cần định nghĩa chính sách lỗi dữ liệu văn bản.
Một công cụ CLI nhận đường dẫn tệp chứa tên không thể biểu diễn bằng Unicode; thao tác chuyển OsString sang String thất bại, cần xác định hợp đồng đường dẫn đa nền tảng.
Một tiện ích ghép các thành phần đường dẫn do người dùng cung cấp rồi ghi tệp vào thư mục sandbox; đầu vào có thành phần đi lên thư mục cha, cần đánh giá bảo vệ ranh giới.
Một chương trình duyệt thư mục với read_dir rồi đệ quy theo symlink; gặp vòng lặp khiến số lần duyệt tăng mãi, cần xác định ranh giới truy cập và cách phát hiện chu trình.
Một dịch vụ kiểm tra metadata của file trước khi mở nhưng tệp bị thay thế bởi tiến trình khác trong khoảng đó; cần phân tích race giữa kiểm tra và sử dụng.
Một app cập nhật quyền file trên Linux thành công nhưng thất bại trên Windows; cần xác định phần quyền portable của std::fs và phần phụ thuộc hệ điều hành.
Một worker theo dõi thư mục dữ liệu, phát hiện file vừa xuất hiện liền đọc nhưng bên ghi chưa hoàn tất; cần xác định giao thức chuyển giao file và dữ liệu sẵn sàng.
Một API lưu trữ thực hiện rename file giữa hai filesystem khác nhau và nhận lỗi; cần đánh giá cam kết di chuyển nguyên tử và phương án khi không cùng thiết bị.
Một thư viện xử lý archive giải nén đường dẫn do bên ngoài cung cấp vào thư mục đích; một entry chứa dấu chấm đi lên, cần phân tích nguy cơ ghi file ngoài phạm vi.
Một ứng dụng tạo tệp tạm bằng tên lấy từ timestamp, nhiều process đồng thời tạo trùng và làm mất dữ liệu; cần xác định cách quản lý tên và vòng đời tệp tạm.
Một bộ xử lý log sử dụng seek tới offset đã lưu rồi đọc tiếp sau restart, nhưng file log bị rotate; cần xác định danh tính file và tính đúng của checkpoint.
Một API nhận yêu cầu lưu binary và dùng String để giữ bytes, khiến dữ liệu không hợp lệ UTF-8 bị thay thế; cần xác định kiểu đầu vào và tiêu chí round-trip.
Một tiến trình Rust ghi hàng nghìn dòng mỗi giây ra stdout, khi đầu ra nối vào pipe chậm thì toàn bộ xử lý bị nghẽn; cần đánh giá backpressure và hành vi flush.
Một ứng dụng đọc stdin tương tác nhưng giữ khóa stdin quá lâu trong khi module khác cũng cần đọc; cần xác định phạm vi sử dụng lock và giao thức điều phối input.
Một công cụ tính checksum file sau khi đã ghi nhưng chưa flush hoặc sync dữ liệu; checksum đúng trong cache còn file sau sự cố thiếu dữ liệu, cần tách tính đúng và độ bền.
Một trình đọc file có hỗ trợ tìm kiếm nhanh bằng memory mapping, nhưng file có thể bị rút ngắn trong lúc đang đọc; cần đánh giá an toàn và giới hạn sử dụng vùng ánh xạ.
Một chương trình ghi thông tin trạng thái bằng file JSON chung cho nhiều worker; các worker ghi đè nhau dù từng lần ghi thành công, cần xác định chiến lược đồng bộ file.
Một tiện ích tạo thư mục bằng create_dir_all nhưng bước tạo giữa chừng lỗi quyền truy cập; cần xác định trạng thái dở dang và khả năng chạy lại mà không làm sai dữ liệu.
Một dịch vụ Rust chạy trên Unix và Windows, nhưng tên file hardcode có dấu phân cách đường dẫn riêng Unix; cần kiểm chứng hành vi của PathBuf giữa các nền tảng.
Một chương trình phải xử lý các tệp có tên chứa ký tự xuống dòng và khoảng trắng; xuất danh sách bằng chuỗi phân tách dòng làm mất ranh giới, cần thiết kế biểu diễn an toàn.
Một công cụ đóng gói ghi dữ liệu nén vào tệp đích và báo thành công dù một phép ghi trả lỗi ngắn; cần xác định kiểm tra lỗi ở mỗi tầng I/O và khi hoàn tất.
Một ứng dụng đọc file cấu hình rồi giữ PathBuf toàn cục, nhưng process thay đổi current_dir về sau; đường dẫn tương đối trỏ sang vị trí khác, cần xác định hợp đồng phân giải.
Một CLI Rust dùng std::env::args để đọc tên tệp nhưng tên chứa byte không hợp lệ UTF-8 trên Unix, làm chương trình panic; cần xác định chính sách nhận đối số hệ điều hành.
Một công cụ có cờ --output và nhiều subcommand, đầu vào thiếu giá trị nhưng parser tự viết vẫn tiếp tục chạy; cần xác định hợp đồng validation và mã thoát CLI.
Một CLI hiển thị trợ giúp và lỗi trên cùng stdout, khi được dùng trong pipeline đã làm hỏng dữ liệu kết quả; cần phân biệt kênh thông tin với kênh dữ liệu.
Một lệnh xuất báo cáo nhận tùy chọn --limit=0 nhưng kiểm tra boolean coi như chưa nhập; cần xác định miền giá trị và cách xử lý mặc định.
Một công cụ lấy tham số qua clap và đọc environment variable cùng config file, ba nguồn có giá trị khác nhau; cần xác định thứ tự ưu tiên và báo cấu hình hiệu lực.
Một tiện ích dùng biến môi trường chứa token truy cập và in nguyên struct cấu hình khi debug, khiến secret xuất hiện trong log; cần xác định mức độ hiển thị thông tin.
Một CLI xử lý nhiều tệp theo thứ tự tham số nhưng một tệp lỗi làm dừng ngay, người dùng cần báo cáo đầy đủ lỗi và tiến độ; cần xác định chính sách thành công từng phần.
Một chương trình dùng anyhow để gói lỗi I/O và parse, nhưng người gọi chỉ nhận thông báo chung; cần xác định đường đi của error context và nguồn lỗi gốc.
Một thư viện công khai kiểu Result với string lỗi tự do, khiến caller không thể phân biệt tệp thiếu và dữ liệu sai; cần xác định thiết kế lỗi có cấu trúc cho API.
Một executable dùng thiserror cho lỗi miền nghiệp vụ nhưng chuyển mọi lỗi thành mã thoát 1, automation không biết có thể retry hay không; cần phân tích hợp đồng lỗi CLI.
Một script gọi chương trình Rust từ cron, nhưng ứng dụng phụ thuộc current working directory của terminal tương tác; cần xác định các giả định môi trường khi khởi chạy.
Một service Rust nhận tín hiệu dừng trong lúc đang ghi báo cáo, rồi thoát mà không báo kết quả dở; cần xác định giới hạn shutdown và hành vi giữ nhất quán output.
Một lệnh tìm kiếm gọi external executable qua std::process::Command nhưng ghép tên file vào chuỗi shell; tên chứa ký tự điều khiển gây thực thi sai, cần phân tích ranh giới đối số.
Một chương trình con đọc dữ liệu từ stdin và ghi stdout rất nhiều; parent chỉ đọc stderr nên pipe stdout đầy và cả hai bên kẹt, cần phân tích deadlock.
Một service spawn tiến trình giải mã video, giữ Child handle nhưng không gọi wait sau khi process kết thúc; hệ thống xuất hiện zombie trên Unix, cần xác định vòng đời con.
Một CLI chạy lệnh phụ với output() để thu toàn bộ stdout, khi lệnh phát vài gigabyte thì hết RAM; cần đánh giá chiến lược đọc streaming và giới hạn tài nguyên.
Một lệnh hệ thống trả exit code 2 cùng stderr hữu ích, nhưng wrapper chỉ kiểm tra lỗi gọi spawn; cần phân biệt lỗi khởi tạo process với trạng thái hoàn thành.
Một công cụ có timeout với process con, nhưng khi deadline qua chỉ hủy Future chờ mà process vẫn tiếp tục ghi file; cần xác định vòng đời tiến trình thực tế.
Một daemon quản lý cây process con, khi dừng chỉ kill process trực tiếp và các cháu vẫn chạy; cần tìm ranh giới quản lý process group theo hệ điều hành.
Một chương trình đặt stdin, stdout và stderr của child thành pipe rồi shutdown giữa chừng; dữ liệu cuối bị mất, cần xác định thứ tự đóng luồng và chờ process.
Một ứng dụng chạy external command theo tên lấy từ cấu hình, ở production PATH khác máy phát triển nên gọi nhầm executable; cần đánh giá tin cậy đường dẫn chương trình.
Một công cụ Rust cần chuyển dữ liệu giữa process qua một định dạng nhị phân, nhưng hai bản build kiến trúc khác nhau đọc sai struct raw; cần xác định hợp đồng serialize độc lập layout.
Một ứng dụng tự viết parser đối số CLI và coi mọi chuỗi bắt đầu bằng dấu trừ là option; tên file hợp lệ bắt đầu bằng dấu trừ bị từ chối, cần xác định quy tắc nhận tham số.
Một CLI được tích hợp trong pipeline Unix nhận SIGPIPE khi consumer đóng sớm, nhưng thông báo lỗi mặc định làm log nhiễu; cần xác định hành vi kết thúc hợp lệ theo ngữ cảnh.
Một service dùng tracing subscriber và in log ở nhiều thread; sự kiện cùng request bị phân tán khó ghép, cần xác định span/correlation và định dạng đầu ra.
Một ứng dụng nhận JSON từ API có trường mới và không muốn hỏng khi dữ liệu được mở rộng, nhưng vẫn phải từ chối vài trường ngoài hợp đồng; cần xác định chính sách Serde.
Một cấu hình Serde có trường snake_case trong Rust và camelCase trong JSON; bản xuất ra thiếu tương thích với khách cũ, cần xác định quy tắc rename và thử round-trip.
Một struct Rust thêm trường bắt buộc sau khi nhiều bản config đã phát hành; deserialize dữ liệu cũ thất bại, cần xác định chiến lược default và tương thích schema.
Một hệ thống dùng serde_json::Value cho toàn bộ payload rồi ép kiểu thủ công ở nhiều tầng; lỗi sai kiểu xuất hiện muộn, cần cân nhắc ranh giới giữa dữ liệu động và kiểu hóa.
Một API Serde đọc trường amount là số thực rồi làm tròn phục vụ tính tiền, số tiền bị sai ở giá trị thập phân biên; cần xác định biểu diễn số và tiêu chí đối soát.
Một dịch vụ nhận enum Serde từ đối tác, đối tác bổ sung variant mới làm client cũ không parse được; cần xác định chính sách tương thích thông điệp.
Một mô hình dữ liệu dùng enum untagged cho hai variant có trường giống nhau, payload bị deserialize vào variant không mong đợi; cần xác định quy tắc chọn nhánh.
Một API sử dụng enum internally tagged, nhưng một variant dạng tuple không tương thích cách gắn tag được chọn; cần xác định thiết kế wire format.
Một cấu trúc JSON lồng nhau có tên trường trùng sau khi flatten, kết quả serialize gây mất dữ liệu hoặc lỗi; cần xác định quy tắc ánh xạ trường.
Một hệ thống cần biến đổi timestamp giữa chuỗi ISO và kiểu thời gian nội bộ qua Serde, nhưng timezone chưa rõ ràng; cần xác định hợp đồng dữ liệu và tình huống DST.
Một dịch vụ parse dữ liệu JSON rất lớn từ ổ cứng thành Vec toàn bộ rồi mới xử lý, dẫn tới OOM; cần phân tích streaming deserializer và cơ chế phát hiện lỗi giữa luồng.
Một bản log NDJSON bị ngắt giữa record cuối do crash, parser báo lỗi toàn tệp; cần xác định cách giữ các record đã hoàn chỉnh và báo vị trí lỗi.
Một API cho phép trường nullable hoặc vắng mặt nhưng deserialize cả hai thành Option::None; nghiệp vụ lại cần phân biệt hai trường hợp, cần thiết kế mô hình dữ liệu.
Một service dùng #[serde(default)] cho cờ bảo mật mới và mặc định thành false, làm cấu hình cũ có hành vi khác dự kiến; cần đánh giá giá trị mặc định về mặt nghiệp vụ.
Một ứng dụng cần xuất JSON ổn định cho checksum và chữ ký, nhưng key của map phát ra thứ tự khác nhau giữa lần chạy; cần xác định yêu cầu canonicalization.
Một định dạng trao đổi nhị phân lưu bytes của struct Rust trực tiếp vào mạng, khi đổi compiler hoặc kiến trúc bên nhận giải mã sai; cần xác định ranh giới wire format.
Một chương trình phát hành file dữ liệu qua bincode nhưng nâng phiên bản thư viện làm file cũ không đọc được; cần ghi rõ ràng version format và chiến lược migration.
Một API serialize một vùng bytes rất lớn bằng mảng số JSON, khiến kích thước payload và CPU tăng mạnh; cần xác định yêu cầu tương thích và ngân sách dữ liệu.
Một pipeline dùng Serde để deserialize dữ liệu không tin cậy và tạo nhiều cấp lồng nhau; dữ liệu đầu vào nhỏ vẫn tốn CPU lớn, cần đánh giá giới hạn kích thước và độ sâu.
Một CLI sử dụng serde_yaml để đọc file cấu hình, nhiều key trùng có thể làm kết quả gây bất ngờ; cần xác định chính sách duplicate key và phép kiểm thử.
Một ứng dụng nội bộ dùng postcard để truyền dữ liệu trên UART, nhưng đầu cuối khác kiểu số hoặc thứ tự field; cần xác định thỏa thuận định dạng và version.
Một struct chứa PathBuf và OsString cần trao đổi giữa hai hệ điều hành, nhưng bên nhận chỉ hiểu UTF-8; cần xác định hợp đồng serialize đường dẫn.
Một bộ parser có custom Deserialize implementation dùng visitor và bỏ qua kiểm tra phạm vi số, khiến số vượt giới hạn đi vào state; cần kiểm chứng bất biến dữ liệu.
Một dịch vụ phải log payload lỗi Serde nhưng có thông tin định danh cá nhân trong JSON; cần xác định cách cung cấp lỗi hữu ích mà không rò dữ liệu.
Một API công khai thêm #[serde(rename)] vào một field đã phát hành, client cũ không đọc được response; cần xác định ảnh hưởng semver và chiến lược đổi tên.
Một worker giữ Vec có capacity hàng triệu phần tử sau khi clear, heap không giảm dù len bằng 0; cần phân biệt kích thước logic và vùng cấp phát giữ lại.
Một parser nhiều vòng liên tục clone String để tránh lifetime phức tạp, profile ghi lượng cấp phát tăng theo request; cần xác định chi phí sở hữu và cách đo.
Một service nhận dữ liệu qua Bytes/Vec<u8> rồi chuyển qua String và trở lại bytes vài lần, CPU copy tăng; cần phân tích điều kiện UTF-8 và ranh giới sở hữu.
Một API giữ subslice của buffer lớn lâu hơn dự kiến, khiến object lớn không thể giải phóng theo vòng đời mong muốn; cần xác định nguồn sở hữu buffer và retention.
Một thư viện public expose raw pointer tới Vec storage, sau đó push làm reallocation và con trỏ cũ bị sử dụng; cần xác định bất biến địa chỉ và thời gian sống.
Một chương trình dùng capacity thay vì len khi tạo slice từ Vec bằng raw parts, vùng chưa khởi tạo bị đọc như dữ liệu hợp lệ; cần xác định điều kiện khởi tạo.
Một thư viện thao tác vùng bytes bằng slice::from_raw_parts, nhưng pointer null được truyền cùng length bằng 0; cần kiểm tra tiền điều kiện an toàn của slice.
Một thuật toán sửa dữ liệu qua hai mutable slice được tạo unsafe và chúng chồng lấn, lỗi chỉ xuất hiện khi compiler tối ưu; cần xác định bất biến aliasing.
Một parser dùng pointer.add trên bộ đệm chưa kiểm tra độ dài, với input ngắn có thể truy cập ngoài vùng cấp phát; cần phân tích ranh giới và phép thử lỗi.
Một thư viện lưu NonNull<T> để tránh null pointer nhưng vẫn sử dụng con trỏ sau khi owner đã drop; cần xác định vì sao non-null không chứng minh lifetime.
Một chương trình dùng MaybeUninit<T> để cấp phát mảng lớn và một nhánh lỗi bỏ qua khởi tạo vài phần tử; cần xác định khi nào có thể giả định toàn mảng đã khởi tạo.
Một lớp wrapper dùng ManuallyDrop<T> để tối ưu cleanup nhưng gặp panic trước khi gọi destructor, làm resource bị rò; cần xác định trách nhiệm drop ở mọi đường thoát.
Một cấu trúc có Drop implementation đóng file handle, đồng thời method close đóng handle trước; khi biến rời scope, destructor đóng lần hai, cần xác định state của resource.
Một API FFI trả raw pointer được giải phóng bằng hàm Rust riêng, nhưng caller C lại dùng free trực tiếp; cần xác định ranh giới allocator và ownership.
Một ứng dụng ghi struct Rust có padding bytes trực tiếp ra file để tiết kiệm serialization, thông tin bộ nhớ chưa khởi tạo bị lộ; cần xác định layout và an toàn dữ liệu.
Một plugin native cần giao tiếp bằng cấu trúc repr(C), nhưng hai phía giả định layout của enum Rust thông thường; cần xác định cam kết ABI thực sự.
Một chương trình nhận địa chỉ của trường trong repr(packed) struct rồi tạo tham chiếu bình thường, gây vấn đề căn chỉnh; cần xác định thao tác truy cập hợp lệ.
Một parser đọc giá trị u64 từ mảng bytes bằng cách ép con trỏ trên CPU yêu cầu alignment; chương trình crash ở kiến trúc ARM, cần phân tích alignment và endianness.
Một ứng dụng dùng UnsafeCell<T> trong wrapper tự viết và gắn Sync không điều kiện; nhiều thread sửa T đồng thời gây lỗi, cần xác định hợp đồng đồng bộ.
Một thư viện triển khai unsafe Send cho kiểu giữ pointer tới bộ nhớ thread-local; khi object được move sang thread khác thì truy cập sai, cần kiểm tra bất biến di chuyển.
Một thư viện có unsafe block nhỏ nhưng safe API công khai cho phép caller gây UB qua input hợp lệ, cần đánh giá đầy đủ hợp đồng an toàn và đường gọi.
Một hệ thống có lỗi chỉ xuất hiện ở bản Release khi tối ưu con trỏ, trong Debug luôn đúng; cần phân biệt giả định không hợp lệ với lỗi scheduling hoặc compiler.
Một hàm chuyển từ &mut [u8] thành hai phần qua unsafe, tính index biên sai khiến vùng chồng lấn; cần xác định test ranh giới và lý do cần chứng minh phân chia.
Một chương trình dùng mem::transmute để chuyển integer sang enum không bảo đảm discriminant hợp lệ; lỗi khó tái hiện, cần đánh giá bất biến kiểu của đích.
Một thư viện dùng mem::forget để tránh destructor chạy, nhưng đối tượng chứa socket và bộ nhớ cấp phát không được thu hồi; cần xác định hợp đồng dọn dẹp.
Một wrapper bảo vệ resource dùng std::mem::take trong quá trình đổi trạng thái nhưng panic để lại giá trị mặc định không hợp lệ; cần xác định bất biến sau lỗi.
Một cache nhiều thread dùng Arc<Mutex<T>> nhưng giữ lock trong lúc gọi I/O chậm, throughput giảm khi tăng worker; cần xác định thời gian giữ khóa và contention.
Một worker dùng Rc<RefCell<T>> rồi cố move vào std::thread::spawn, compiler từ chối; cần phân tích quyền truy cập xuyên thread và chọn mô hình sở hữu.
Một service chỉ thay Box<T> thành Arc<T> để truyền cho worker, nhưng nội dung T chứa Cell nên không thể chia sẻ an toàn; cần phân biệt reference counting với thread safety.
Một thư viện lưu dữ liệu trả về từ FFI vào &str với lifetime dài hơn bộ nhớ của phía C, sau khi C giải phóng thì ứng dụng đọc sai; cần xác định ownership và lifetime.
Một binary Rust gọi hàm C có chữ ký nhận pointer và length, nhưng phía Rust truyền kích thước theo số phần tử thay vì số byte; cần xác định giao thức ABI.
Một chương trình gọi C API yêu cầu chuỗi NUL-terminated nhưng truyền trực tiếp bytes của String, gây đọc quá cuối bộ đệm; cần xác định ranh giới chuỗi FFI.
Một FFI wrapper tạo CString từ dữ liệu có NUL bên trong, quá trình tạo thất bại với một số tên file; cần xác định dữ liệu nào có thể biểu diễn qua C string.
Một API C trả const char* trỏ tới buffer nội bộ được tái sử dụng ở lần gọi sau; Rust wrapper giữ &str lâu ngày, cần xác định tuổi thọ của bộ nhớ.
Một plugin dùng extern "C" với chữ ký khác phiên bản header phía C; lời gọi sai chỉ trên target 32-bit, cần xác định kiểu integer và độ rộng con trỏ.
Một callback Rust được truyền sang thư viện C rồi gọi từ native thread khác, callback truy cập state Rust không đồng bộ; cần xác định yêu cầu Send/Sync và chuyển giao thread.
Một thư viện C giữ function pointer callback sau khi Rust object context đã bị drop, dẫn tới truy cập vùng chết; cần xác định thời điểm unregister và vòng đời context.
Một hàm Rust được gọi qua FFI gây panic khi nhận dữ liệu bất thường; bên gọi C không biết cách nhận lỗi, cần xác định ranh giới unwind và giao thức lỗi.
Một C API trả mã lỗi và đặt errno theo OS thread, nhưng wrapper gọi thêm hàm C trước khi đọc lỗi; thông tin lỗi bị thay đổi, cần xác định thời điểm lấy lỗi.
Một thư viện native cấp phát buffer theo cặp create/destroy riêng, Rust wrapper dùng Vec::from_raw_parts để nhận quyền sở hữu; cần kiểm tra tương thích allocator và layout.
Một dịch vụ Rust gọi thư viện C xử lý ảnh, thư viện giữ pointer tới pixel sau khi hàm trả về; Rust giải phóng Vec quá sớm, cần xác định hợp đồng borrow qua FFI.
Một API C cho phép gọi lại từ nhiều thread nhưng Rust wrapper dùng global mutable state không khóa; lỗi đua xuất hiện dưới tải, cần xác định hợp đồng an toàn đồng thời.
Một plugin chia sẻ struct repr(C) chứa bool và enum giữa Rust và thư viện hệ thống; hai toolchain khác nhau hiểu giá trị/size khác nhau, cần kiểm tra định dạng ABI.
Một hệ thống dùng bindgen từ header C mới nhưng binary native còn bản cũ; build thành công nhưng lỗi lúc chạy, cần xác định cách kiểm chứng phiên bản ABI.
Một project Rust cần gọi thư viện C++ qua FFI và vô tình để exception đi qua biên C ABI, gây crash; cần xác định giao thức chuyển lỗi giữa hai ngôn ngữ.
Một chương trình xây staticlib để nhúng vào ứng dụng ngoài nhưng bên tích hợp không có header khai báo tương ứng; cần xác định phiên bản API và cách phân phối ABI.
Một thành phần nhận pointer từ bên ngoài không cho biết ai sở hữu, Rust wrapper chọn tự free; lỗi double-free xuất hiện dưới tải, cần xác định hợp đồng ownership trước khi viết safe facade.
Một parser binary viết bằng iterator an toàn chạy đúng nhưng p99 cao, nhóm muốn đổi sang unsafe pointer arithmetic; cần yêu cầu bằng chứng profile và kiểm thử tính tương đương.
Một pipeline xử lý hàng triệu record có nhiều allocation nhỏ và clone String; flamegraph cho thấy allocator chiếm nhiều CPU, cần xác định vùng phát sinh và phép đo trước/sau.
Một chương trình đọc dữ liệu bằng std::fs::read rồi parse nhiều lần, thời gian benchmark gồm cả cache hệ điều hành; cần tách chi phí I/O và CPU parsing.
Một dịch vụ xử lý mạng có throughput tăng khi tăng số thread đến một mức rồi giảm, CPU vẫn cao; cần phân tích contention, scheduling và locality.
Một cấu trúc AoS chứa nhiều trường nhưng thuật toán chỉ duyệt một trường số, cache miss tăng trên tập dữ liệu lớn; cần đánh giá bố trí dữ liệu và kích thước bộ nhớ.
Một chương trình đặt inline(always) cho nhiều hàm nhỏ, binary size tăng và i-cache miss xấu đi; cần xác định tiêu chí benchmark thay vì tin rằng inline luôn nhanh.
Một nhóm đổi hashing algorithm cho HashMap và thấy test micro nhanh hơn, nhưng production có input đối kháng; cần đánh giá trade-off bảo mật, phân phối khóa và hiệu năng.
Một thư viện sử dụng Vec::with_capacity với estimate quá lớn, throughput nhanh hơn chút nhưng RSS đỉnh vượt ngân sách; cần so sánh allocation count và memory footprint.
Một ứng dụng muốn tái dùng buffer nhưng giữ Arc<Mutex<Vec<u8>>> chung cho mọi request, lock contention trở thành nút nghẽn; cần đánh giá phạm vi reuse.
Một công cụ dùng iterator chain trong hot loop, đội muốn thay bằng vòng lặp thủ công vì cho rằng iterator chậm; cần xây thí nghiệm compiler optimization và dữ liệu đại diện.
Một benchmark Rust chạy một lần ở debug build, rồi kết luận phiên bản mới chậm hơn; cần kiểm soát build profile, warmup, tần suất CPU và biến môi trường.
Một tối ưu giảm thời gian trung bình nhưng làm tail latency tăng khi cấp phát khối lớn; cần thiết kế bộ đo p95/p99, peak RSS và throughput cùng workload.
Một crate bật LTO và codegen-units thấp để cải thiện tốc độ, nhưng thời gian build CI tăng mạnh; cần xác định mục tiêu tối ưu build-time hay runtime.
Một bản build có PGO theo workload thử nhỏ, production xử lý dữ liệu khác nên hiệu năng giảm; cần đánh giá độ đại diện của profile huấn luyện.
Một binary tăng kích thước sau khi dùng generic monomorphization trên nhiều kiểu, startup và cache instruction chịu tác động; cần phân tích trade-off specialization.
Một dịch vụ được profile trên x86_64 với SIMD nhưng deploy trên target ARM không có cùng instruction set; cần xác định tính portable của tối ưu và feature detection.
Một worker tăng tốc bằng unchecked indexing nhưng dữ liệu lỗi đôi lúc tạo chỉ số ngoài mảng; cần xác định vì sao lợi ích microbenchmark không bù rủi ro UB.
Một team so sánh hai bản build nhưng một bản bật panic=abort, bản kia unwind; kết quả benchmark và kích thước binary lệch, cần cố định cấu hình khi đối chiếu.
Một dự án cần xuất crate chạy trong môi trường không có hệ điều hành và standard library, nhưng code đang dùng std::fs và std::thread; cần tách phần phụ thuộc std.
Một firmware Rust dùng #![no_std] nhưng thư viện phụ thuộc std qua default features, build cho bare-metal thất bại; cần phân tích feature graph và điều kiện biên dịch.
Một target nhúng thiếu allocator nhưng crate phụ thuộc Vec và String trong phần core; linker báo thiếu global allocator, cần xác định nhu cầu alloc và kiến trúc bộ nhớ.
Một ứng dụng no_std xử lý dữ liệu trong bộ đệm cố định, input vượt dung lượng làm lỗi không được báo; cần xác định giới hạn tài nguyên và hợp đồng xử lý dữ liệu.
Một firmware có panic handler tự reset thiết bị, làm mất thông tin lỗi field; cần xác định chính sách panic và phương thức quan sát phù hợp môi trường không std.
Một chương trình được cross-compile với Rust target triple ARM nhưng linker script đặt sai địa chỉ RAM/flash, build thành công mà thiết bị không boot; cần xác định các thành phần toolchain phải khớp.
Một crate phát hành cho x86_64, aarch64 và wasm32, nhưng dùng điều kiện cfg(target_arch = "x86_64") trong logic public khiến kết quả API khác nhau; cần xác định kiểm thử đa target.
Một thư viện tính checksum đọc số nguyên theo native endian; cùng dữ liệu có kết quả khác giữa host và thiết bị nhúng, cần xác định giao thức byte order.
Một thiết bị nhận gói mạng bằng DMA ghi vào buffer mà compiler có thể tối ưu lệnh đọc thông thường; cần đánh giá quy tắc volatile, đồng bộ và ownership buffer.
Một firmware truy cập thanh ghi memory-mapped của peripheral bằng tham chiếu Rust thông thường, compiler loại bỏ lần đọc cần thiết; cần xác định ranh giới thao tác phần cứng.
Một ứng dụng no_std có interrupt handler và main loop cùng sửa counter, dữ liệu cập nhật mất dưới tải; cần xác định mô hình atomic hoặc critical section theo target.
Một target nhúng không hỗ trợ atomic 64-bit nhưng thư viện bắt buộc AtomicU64, build thất bại; cần xác định capability của target và chiến lược đồng bộ.
Một thiết bị có stack rất nhỏ, hàm xử lý packet tạo mảng local vài chục KB khiến reset ngẫu nhiên; cần xác định giới hạn stack và mô hình bố trí buffer.
Một no_std crate sử dụng println! để debug trên board không có console, build hoặc chạy thất bại; cần thiết kế ranh giới giao diện log và backend thiết bị.
Một firmware liên lạc UART dùng Serde với format có allocation ngầm, bộ nhớ heap không được cấp; cần xác định ngân sách RAM và lựa chọn biểu diễn dữ liệu.
Một executable cho wasm32-unknown-unknown vô tình gọi chức năng filesystem của host, runtime báo không hỗ trợ; cần xác định tính sẵn có của môi trường thực thi.
Một chương trình WASI cần đọc file qua quyền được cấp trước, nhưng test ở host Linux bỏ qua giới hạn sandbox; cần xác định khả năng I/O và quyền theo runtime.
Một crate phải hỗ trợ cả std và no_std bằng feature flag, hai cấu hình expose API khác nhau làm downstream build lỗi; cần định nghĩa ma trận kiểm thử feature.
Một ứng dụng nhúng sử dụng allocator arena chỉ giải phóng khi kết thúc batch, sự cố giữa batch giữ hết RAM; cần xác định vòng đời cấp phát và chiến lược phục hồi.
Một bản build bare-metal cần đặt bảng vector ngắt vào section đặc biệt, nhưng thuộc tính section và linker script không đồng nhất; thiết bị không nhận interrupt, cần xác định kiểm chứng nhị phân.
Một thư viện FFI chỉ được test trên Linux x86_64, khi cross-compile sang Windows dùng calling convention khác gây lỗi; cần xác định ma trận ABI và target.
Một dự án nâng phiên bản rustc để dùng tính năng language mới, nhưng toolchain dùng trong thiết bị công nghiệp chậm hơn; cần xác định MSRV và chiến lược tương thích.
Một thư viện hỗ trợ nhiều target dùng cargo features chọn backend khác nhau nhưng hai feature có thể bật đồng thời và conflict; cần xác định quy tắc cấu hình tính năng.
Một nhóm bật sanitizer và Miri để rà mã unsafe nhưng một số đường FFI không được kiểm chứng bởi các công cụ đó; cần xác định giới hạn bằng chứng và chiến lược kiểm thử.
Một sản phẩm cần xác nhận cải tiến Rust systems trước khi release, nhưng benchmark chỉ đo hàm nhỏ không phản ánh I/O, Serde và native calls; cần thiết kế kiểm chứng end-to-end.
Một binary CLI chạy nhanh ở máy phát triển nhưng chậm trên máy khách dùng ổ mạng và CPU yếu, cần xác định thành phần I/O, allocation và process overhead trong phép đo.
Một bản cập nhật crate công khai đổi kiểu lỗi và cách serialize JSON, ứng dụng downstream vỡ dù test nội bộ vẫn xanh; cần xác định khả năng tương thích API và dữ liệu.
Một hệ thống Rust có lỗi khi shutdown: process con còn sống, buffer chưa flush và callback FFI còn đăng ký, cần xây tiêu chí kiểm chứng vòng đời tài nguyên từ khởi chạy đến kết thúc.
