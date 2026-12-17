Bạn phân biệt vai trò của .NET SDK, .NET runtime, host và framework đích khi xây dựng một ứng dụng dòng lệnh như thế nào?
Một repository build được trên máy cá nhân nhưng thất bại ở CI vì SDK khác phiên bản; bạn xác định và khóa SDK bằng những cơ chế nào?
Bạn cấu hình global.json để kiểm soát phiên bản SDK được chọn và đánh giá chính sách roll-forward cho các môi trường như thế nào?
Một project target một phiên bản .NET nhưng máy chạy chỉ cài runtime khác; bạn phân tích khả năng chạy và thông báo lỗi khởi động ra sao?
Bạn phân biệt bản SDK được dùng để build với runtime thực sự được ứng dụng sử dụng sau khi publish như thế nào?
Bạn lựa chọn giữa bản .NET có vòng đời hỗ trợ dài và bản có tính năng mới dựa trên thời hạn sản phẩm, môi trường vận hành ra sao?
Khi đổi phiên bản SDK của solution, bạn xác định những phần cần kiểm chứng ngoài việc code biên dịch thành công như thế nào?
Bạn giải thích vai trò của CLR, JIT và thư viện nền tảng đối với hành vi chạy chương trình .NET như thế nào?
Bạn phân biệt CoreCLR, Native AOT và môi trường thực thi tùy chọn khi ứng dụng có yêu cầu khởi động nhanh như thế nào?
Bạn đánh giá lý do build thành công với compiler mới nhưng một API lại không có sẵn trong framework đích như thế nào?
Bạn xác định sự khác biệt giữa TargetFramework, TargetFrameworks và RuntimeIdentifier trong một project SDK-style như thế nào?
Bạn kiểm tra một gói NuGet chỉ hỗ trợ một số framework trong khi project dùng framework khác bằng cách nào?
Bạn tổ chức solution chứa thư viện nghiệp vụ, CLI, dự án kiểm thử và công cụ nội bộ để tránh phụ thuộc vòng như thế nào?
Bạn phân biệt .sln hoặc định dạng solution khác với .csproj khi lập kế hoạch build và tham chiếu project như thế nào?
Bạn thiết kế project reference giữa thư viện và ứng dụng CLI thay vì sao chép trực tiếp file mã nguồn như thế nào?
Bạn xác định lúc nào cần tách một project thư viện mới thay vì giữ các namespace khác nhau trong cùng một project như thế nào?
Bạn lựa chọn ranh giới module để tầng xử lý dữ liệu không phụ thuộc trực tiếp logic hiển thị đầu ra của ứng dụng CLI ra sao?
Bạn sử dụng Directory.Build.props và Directory.Build.targets để chia sẻ những cấu hình nào và tránh ảnh hưởng ngoài ý muốn ra sao?
Bạn kiểm tra thứ tự nhập các file props và targets khi một thuộc tính MSBuild bị ghi đè mà không rõ nguyên nhân như thế nào?
Bạn phân biệt cấu hình Debug và Release ở cấp project, solution và pipeline để tránh đưa thiết lập thử nghiệm vào gói phát hành ra sao?
Một solution có nhiều chương trình dòng lệnh nhưng chỉ một bộ model chung; bạn quản lý phụ thuộc và trách nhiệm phiên bản thư viện chung như thế nào?
Bạn kiểm tra việc một project reference bị chuyển thành package reference có ảnh hưởng gì đến chu kỳ phát hành và khả năng debug như thế nào?
Bạn thiết kế namespace, tên assembly và tên package để giảm nhầm lẫn khi một thư viện được dùng qua nhiều repository như thế nào?
Bạn lập quy tắc phân tách mã nguồn, test, fixture, tài liệu và artifact tạo ra trong repo .NET như thế nào?
Bạn quyết định một thư viện dùng chung nên target một framework cụ thể, .NET Standard hoặc multi-target dựa trên người dùng thư viện như thế nào?
Bạn kiểm tra API tương thích giữa các TFM khi thư viện multi-target dùng một tính năng không tồn tại ở target thấp hơn ra sao?
Bạn tổ chức mã biên dịch có điều kiện theo TFM mà tránh khiến hành vi công khai khác biệt khó kiểm soát như thế nào?
Khi thư viện multi-target phát hành các assembly khác nhau, bạn kiểm thử công khai API và hành vi trên từng target như thế nào?
Bạn xử lý trường hợp một dependency NuGet cung cấp asset khác nhau cho các target framework của cùng package ra sao?
Bạn phân biệt framework compatibility với runtime compatibility khi thiết kế thư viện phục vụ ứng dụng chạy Windows và Linux như thế nào?
Một package chỉ cung cấp native binaries cho một số kiến trúc; bạn xác định ràng buộc về RID và khả năng phân phối ra sao?
Bạn chuẩn bị kế hoạch nâng TFM cho ứng dụng CLI khi người dùng cuối còn chạy môi trường không thể nâng runtime như thế nào?
Bạn xác định khi nào một polyfill hoặc adapter phù hợp hơn việc nâng framework đích của toàn bộ solution ra sao?
Bạn phát hiện một API bị obsolete hoặc thay hành vi khi nâng phiên bản framework và xây bộ kiểm tra tương thích như thế nào?
Bạn phân biệt package reference trực tiếp với dependency bắc cầu và kiểm tra phiên bản cuối cùng được restore bằng cách nào?
Hai package cần những phiên bản khác nhau của cùng dependency; bạn phân tích quá trình giải quyết phiên bản và nguy cơ runtime như thế nào?
Bạn tổ chức quản lý phiên bản NuGet tập trung bằng Directory.Packages.props và xác định trường hợp nào cần ngoại lệ ra sao?
Bạn giải thích vai trò của NuGet lock file và quyết định khi nào bật locked mode để build CI tái lập như thế nào?
Một gói được publish lại với nội dung khác nhưng cùng version trong nguồn private; bạn kiểm chứng tính bất biến và nguồn package như thế nào?
Bạn thiết kế cấu hình nuget.config khi công ty dùng cả public feed và private feed mà không để lộ thông tin xác thực ra sao?
Bạn phân biệt lỗi restore do mất mạng, không tìm thấy version, credentials sai và xung đột dependency như thế nào?
Bạn quyết định dùng floating package version hay version được khóa cho ứng dụng sản xuất dựa trên rủi ro và yêu cầu cập nhật ra sao?
Khi nâng một package lớn, bạn xác định các thay đổi breaking về API, runtime asset và transitive dependencies bằng cách nào?
Bạn kiểm tra license, nguồn phát hành và cảnh báo lỗ hổng của package trước khi thêm vào ứng dụng như thế nào?
Bạn đánh giá package source mapping để giảm nguy cơ một package nội bộ bị lấy nhầm từ registry công khai ra sao?
Bạn kiểm tra vì sao một file được gói dưới contentFiles hoặc build targets lại ảnh hưởng đến project tiêu thụ package như thế nào?
Bạn tạo một NuGet package từ thư viện SDK-style và quyết định metadata, symbol package và tài liệu XML cần kèm ra sao?
Một thư viện phát hành bản vá nhưng package của ứng dụng downstream vẫn dùng API cũ; bạn xác định đường dependency và chiến lược cập nhật ra sao?
Bạn phân biệt các giai đoạn restore, build, test, pack và publish trong pipeline .NET về đầu vào, đầu ra và tác dụng phụ như thế nào?
Bạn giải thích MSBuild property, item và target đóng vai trò gì khi project thực hiện build ra sao?
Một project dùng cấu hình trong Directory.Build.props nhưng giá trị không có hiệu lực; bạn truy vết điểm override bằng cách nào?
Bạn lựa chọn lúc nào thêm target trước hoặc sau Build thay vì sửa mã trong lệnh script ngoài MSBuild như thế nào?
Bạn kiểm tra một custom MSBuild target chạy lại không cần thiết và thiết kế inputs, outputs để tận dụng incremental build ra sao?
Bạn dùng binary log của MSBuild để phân tích lỗi điều kiện hoặc thời gian build kéo dài như thế nào?
Khi build cùng source hai lần cho ra artifact không giống nhau, bạn kiểm tra timestamp, đường dẫn tuyệt đối và yếu tố không quyết định như thế nào?
Bạn phân biệt việc xóa bin, obj và restore cache khi một lỗi build chỉ xảy ra trên máy một kỹ sư ra sao?
Bạn thiết kế build song song cho nhiều project mà tránh tình trạng các target ghi đè cùng file artifact như thế nào?
Bạn kiểm tra thứ tự target dependency và điều kiện chạy khi một file được sinh sau thời điểm compiler cần nó ra sao?
Bạn xử lý warning trong CI theo cách nào để tránh mọi warning đều bị bỏ qua nhưng vẫn cho phép có ngoại lệ có chủ đích?
Bạn lựa chọn cách đặt version assembly, package version và informational version để truy vết binary ngoài production như thế nào?
Bạn quản lý file tài nguyên sinh mã và source generator trong build nhằm tránh phụ thuộc máy phát triển như thế nào?
Khi một package chỉ hoạt động ở Debug vì điều kiện MSBuild sai, bạn so sánh property values giữa Debug và Release như thế nào?
Bạn phân biệt compiler error, analyzer warning, linker hoặc publish error với lỗi khởi động runtime khi chẩn đoán pipeline như thế nào?
Bạn cấu hình nullable reference types trong solution nhiều project và đánh giá tiến trình siết cảnh báo mà không gây nhiễu quá lớn ra sao?
Bạn lựa chọn language version của C# độc lập tới mức nào với TFM và SDK đang dùng trong pipeline như thế nào?
Bạn dùng Roslyn analyzer và file .editorconfig để chuẩn hóa chất lượng mã nhưng tránh quy tắc style chặn xử lý lỗi khẩn cấp ra sao?
Bạn giải thích source generator ảnh hưởng đến quá trình biên dịch và cách debug mã được tạo khi build thất bại như thế nào?
Một build dùng constants theo điều kiện khiến mã Release khác Debug; bạn thiết kế kiểm thử để phát hiện chênh lệch hành vi ra sao?
Bạn phân biệt output DLL, PDB, deps.json và runtimeconfig.json của một ứng dụng .NET và tác dụng mỗi loại lúc vận hành như thế nào?
Bạn kiểm tra vì sao một assembly build được nhưng không nạp được một dependency lúc chạy trong môi trường khác ra sao?
Bạn xây API công khai của thư viện .NET theo các nguyên tắc nào để ứng dụng CLI và dự án khác dùng lại mà không phụ thuộc triển khai nội bộ?
Bạn quyết định kiểu nào nên public, internal hoặc private và đánh giá ảnh hưởng tới khả năng mở rộng API về sau ra sao?
Bạn lựa chọn cách trả kết quả lỗi bằng exception, result type hoặc giá trị tùy chọn dựa trên tính chất bất thường và hợp đồng thư viện như thế nào?
Bạn thiết kế CancellationToken trong API async của thư viện để caller có thể hủy công việc I/O dài ra sao?
Bạn đánh giá việc thêm tham số bắt buộc hay đổi kiểu trả về của một public method có tác động thế nào đến tương thích nguồn và binary ra sao?
Bạn lựa chọn overload mới, optional parameter hoặc API mới hoàn toàn để mở rộng thư viện có nhiều khách hàng đang dùng như thế nào?
Bạn tổ chức semantic versioning cho package thư viện và giải thích khi nào một thay đổi tưởng nhỏ vẫn là breaking change ra sao?
Bạn thiết kế lớp trừu tượng cho filesystem và clock để unit test không phụ thuộc trực tiếp thư mục hay thời gian máy chạy như thế nào?
Bạn xác định chiến lược logging của thư viện dùng chung mà không buộc consumer sử dụng một định dạng log cụ thể ra sao?
Bạn cân nhắc có nên phát hành thư viện mạnh về kiểu dữ liệu nhưng phải hỗ trợ cả caller synchronous và asynchronous như thế nào?
Bạn thiết kế các lệnh con, options, arguments và mã thoát cho một công cụ CLI .NET để script bên ngoài có thể sử dụng ổn định như thế nào?
Bạn quyết định nội dung nào ghi ra stdout, stderr và thông tin nào nên đi qua structured log khi công cụ được dùng trong pipeline ra sao?
Bạn xử lý input từ command-line, biến môi trường, file cấu hình và giá trị mặc định theo thứ tự ưu tiên nào để người dùng dự đoán được như thế nào?
Bạn thiết kế thông báo --help, lỗi nhập tham số và ví dụ lệnh để người dùng CLI có thể tự sửa đầu vào sai ra sao?
Bạn phân biệt exit code cho lỗi validation, lỗi mạng tạm thời, lỗi không đủ quyền và lỗi chương trình bất ngờ như thế nào?
Bạn quyết định khi nào dùng Generic Host trong ứng dụng console để tận dụng DI, logging và configuration so với khởi tạo thủ công ra sao?
Một CLI cần đọc hàng triệu dòng từ stdin; bạn tổ chức streaming và giới hạn bộ nhớ thay vì tải toàn bộ nội dung như thế nào?
Bạn thiết kế cơ chế Ctrl+C và yêu cầu hủy để công cụ đang ghi kết quả không làm hỏng tệp đầu ra như thế nào?
Bạn tổ chức ghi file tạm và đổi tên nguyên tử khi CLI tạo báo cáo để tránh để lại output nửa chừng lúc lỗi ra sao?
Bạn xử lý đường dẫn tương đối, ký tự Unicode và phân biệt hoa-thường giữa Windows, Linux và macOS như thế nào?
Một lệnh CLI có tùy chọn dry-run; bạn thiết kế bảo đảm không thay đổi trạng thái thật và vẫn báo những thao tác dự kiến ra sao?
Bạn tránh đưa token, mật khẩu hoặc dữ liệu cá nhân vào lịch sử shell và log CLI bằng cách thay đổi cách nhận bí mật như thế nào?
Bạn thiết kế output JSON của CLI để có phiên bản hợp đồng rõ ràng và không bị trộn lẫn với thông báo tiến độ như thế nào?
Bạn phân biệt async I/O với việc tự tạo thread mới trong .NET khi một CLI gọi nhiều endpoint mạng như thế nào?
Bạn giải thích nguyên nhân deadlock hoặc thread starvation khi gọi .Result hoặc .Wait() trên tác vụ async trong ứng dụng có context phù hợp ra sao?
Bạn tổ chức CancellationToken từ entry point qua service, truy vấn dữ liệu và thao tác file để hủy nhất quán như thế nào?
Bạn thiết kế timeout cho một lời gọi HTTP có thể bị kẹt nhưng vẫn phân biệt timeout với yêu cầu hủy chủ động của người dùng ra sao?
Bạn lựa chọn Task.WhenAll và giới hạn mức đồng thời thế nào để xử lý hàng trăm tác vụ mà không làm quá tải API đích ra sao?
Bạn xử lý tình huống một tác vụ trong nhóm Task.WhenAll thất bại nhưng các tác vụ còn lại đang chạy như thế nào?
Bạn đánh giá khi nào nên dùng IAsyncEnumerable để phát kết quả từng phần thay vì trả toàn bộ danh sách qua Task như thế nào?
Bạn lựa chọn Channel hoặc hàng đợi hữu hạn để tạo backpressure khi producer tạo dữ liệu nhanh hơn consumer như thế nào?
Một ứng dụng CLI ghi dữ liệu ra file bằng nhiều worker; bạn tổ chức thứ tự ghi và bảo đảm dữ liệu không đan xen như thế nào?
Bạn thiết kế retry có backoff cho lỗi I/O tạm thời mà không lặp lại thao tác ghi đã thành công từ góc nhìn máy chủ ra sao?
Bạn nhận diện và xử lý ngoại lệ chưa được quan sát từ các tác vụ fire-and-forget trong CLI như thế nào?
Bạn lựa chọn lock, SemaphoreSlim hoặc cấu trúc concurrent collection dựa trên tài nguyên và đoạn xử lý cần bảo vệ như thế nào?
Bạn giải thích rủi ro của shared mutable state khi dùng Parallel.ForEachAsync và thiết kế giảm tranh chấp dữ liệu ra sao?
Bạn quyết định giới hạn retry và tổng thời gian thực thi một batch job để người vận hành có thể dự đoán kết quả như thế nào?
Bạn phân biệt giá trị, tham chiếu, boxing và allocation khi đo chi phí một vòng lặp xử lý dữ liệu lớn trong .NET như thế nào?
Bạn lựa chọn ArrayPool, Span hoặc Memory cho các buffer tạm trong đường xử lý nóng và đánh giá rủi ro vòng đời dữ liệu ra sao?
Một công cụ đọc file lớn tăng bộ nhớ liên tục; bạn xác định nguyên nhân do giữ tham chiếu, cache hay phân bổ tạm như thế nào?
Bạn giải thích GC generations và Large Object Heap ảnh hưởng đến latency khi xử lý mảng byte kích thước lớn ra sao?
Bạn sử dụng IDisposable hoặc await using để quản lý stream, connection và tài nguyên native thay vì chỉ dựa vào GC như thế nào?
Bạn thiết kế ownership của Stream khi API nhận stream do caller cung cấp để tránh đóng tài nguyên mà caller vẫn cần ra sao?
Bạn xử lý lỗi khi DisposeAsync thất bại sau một thao tác ghi đã thành công và xác định cách báo kết quả như thế nào?
Bạn lựa chọn StringBuilder, thao tác trên Span hoặc nối chuỗi thông thường dựa trên khối lượng dữ liệu và khả năng đo được ra sao?
Bạn giải thích sự khác biệt giữa memory leak do tham chiếu còn sống và tăng heap tạm do GC chưa chạy, dựa trên công cụ đo như thế nào?
Bạn đánh giá khi nào dùng cấu trúc bất biến để đơn giản hóa concurrency dù có chi phí cấp phát cao hơn ra sao?
Bạn thiết kế giải pháp xử lý dữ liệu luồng để tránh tạo một danh sách lớn khi chỉ cần thống kê một lượt như thế nào?
Bạn kiểm tra ảnh hưởng của finalizer, tài nguyên không được dispose và thời gian giải phóng file handle khi chạy CLI liên tục ra sao?
Bạn tổ chức các project unit test, integration test và smoke test cho thư viện và CLI .NET để kiểm tra đúng phạm vi như thế nào?
Bạn thiết kế test một service phụ thuộc HTTP và đồng hồ thời gian bằng fake hoặc mock để không dùng mạng thật như thế nào?
Bạn lựa chọn test double cho filesystem nhằm kiểm tra các nhánh lỗi không đủ quyền, file bị khóa và ổ đĩa đầy ra sao?
Bạn kiểm thử parser tham số CLI với tổ hợp thiếu giá trị, option trùng và ký tự Unicode mà không cần chạy toàn bộ chương trình như thế nào?
Bạn đo độ bao phủ hành vi của API thư viện bằng các test giá trị biên thay vì chỉ kiểm tra tỷ lệ dòng code được chạy ra sao?
Bạn xây test cho CancellationToken khi tác vụ dừng giữa quá trình ghi và cần đảm bảo trạng thái đầu ra nhất quán ra sao?
Bạn xác định cách test một ứng dụng console trong subprocess để kiểm tra mã thoát, stdout và stderr thực tế như thế nào?
Bạn tránh test phụ thuộc thứ tự chạy, thời gian thực hoặc đường dẫn cá nhân khi đưa solution lên CI như thế nào?
Bạn sử dụng test filter, cấu hình build và collection song song ra sao để chạy nhanh mà không có test tranh chấp tài nguyên chung?
Bạn thiết kế benchmark hiệu năng có warmup, dữ liệu đại diện và baseline khi so hai chiến lược xử lý file như thế nào?
Bạn kiểm chứng hành vi của thư viện được multi-target trên từng TFM có hỗ trợ thay vì chỉ chạy test trên framework mới nhất ra sao?
Bạn phân biệt lỗi test do môi trường và lỗi sản phẩm qua log, repro và kiểm chứng trên máy sạch như thế nào?
Bạn phân biệt dotnet build, dotnet pack và dotnet publish về artifact, phụ thuộc và mục đích phát hành như thế nào?
Bạn lựa chọn framework-dependent hay self-contained deployment theo kích thước gói, quyền cài runtime và vòng đời bản vá ra sao?
Bạn xác định RuntimeIdentifier cho Windows, Linux và kiến trúc CPU đích để tránh phát hành binary không chạy được ra sao?
Bạn so sánh portable build với build phụ thuộc RID về khả năng sử dụng tài sản native khi một thư viện có platform-specific dependencies ra sao?
Bạn đánh giá single-file publish theo lợi ích phân phối và các hạn chế khi ứng dụng cần truy cập file nằm cạnh assembly như thế nào?
Bạn kiểm tra rủi ro trimming làm mất các thành phần được gọi qua reflection hoặc serialization như thế nào?
Bạn lập kế hoạch đánh dấu các dependency hoặc API không an toàn với trimming và kiểm chứng trên bản publish thật ra sao?
Bạn quyết định Native AOT có phù hợp cho CLI dựa trên thời gian khởi động, bộ nhớ, kích thước và khả năng reflection như thế nào?
Một công cụ chạy đúng bằng dotnet run nhưng lỗi sau khi publish; bạn kiểm tra khác biệt thư mục làm việc, file nội dung và dependency thế nào?
Bạn xác định cần copy file cấu hình và dữ liệu mẫu vào output hoặc publish folder bằng các metadata project nào?
Bạn chọn chiến lược tạo package thư viện NuGet khác với phân phối một ứng dụng CLI chạy độc lập như thế nào?
Bạn thiết kế cơ chế ghi version, commit và cấu hình build vào artifact để đội hỗ trợ truy vết phiên bản đang chạy ra sao?
Bạn kiểm tra kiến trúc, thư viện native và quyền chạy trên máy Linux trước khi coi bản publish Windows là đa nền tảng như thế nào?
Bạn thiết kế bản phân phối .NET cho môi trường air-gapped, gồm các dependency cần có và cơ chế xác minh nguồn gốc gói ra sao?
Bạn xây pipeline CI theo trình tự restore, build, unit test, package và publish để phát hiện lỗi sớm và tránh phát hành khi test fail như thế nào?
Bạn tổ chức cache NuGet trong CI sao cho tăng tốc nhưng không làm che mất thay đổi lock file hoặc sai nguồn package như thế nào?
Bạn dùng container build hoặc máy runner sạch để phát hiện phụ thuộc môi trường cục bộ mà các kỹ sư vô tình dựa vào như thế nào?
Bạn thiết kế ma trận CI cho nhiều hệ điều hành, kiến trúc và framework đích mà vẫn giới hạn chi phí chạy như thế nào?
Bạn xác định quyền lưu giữ artifact, symbol và log build để đội vận hành chẩn đoán được lỗi phiên bản đã phát hành ra sao?
Bạn tổ chức đường phát hành staging, canary và production cho một CLI được cài trên nhiều máy bằng những nguyên tắc nào?
Bạn xác minh checksum, chữ ký hoặc nguồn package trước khi người dùng cài đặt một công cụ CLI do công ty phát hành như thế nào?
Một bản cập nhật công cụ thay đổi định dạng file đầu ra khiến script của khách hàng lỗi; bạn thiết kế tương thích và kế hoạch rollback như thế nào?
Bạn theo dõi runtime version và thông tin môi trường từ báo cáo lỗi nhưng tránh thu thập thông tin cá nhân không cần thiết ra sao?
Bạn dùng các lệnh chẩn đoán .NET hoặc công cụ profiler để phân biệt CPU cao, allocation lớn, GC pause và thread starvation như thế nào?
Bạn xác định mức structured logging và correlation ID để lần theo lỗi xử lý batch mà không ghi dữ liệu nhạy cảm của đầu vào như thế nào?
Bạn phân tích nguyên nhân một chương trình CLI khởi động rất chậm trên máy người dùng bằng cách tách chi phí runtime, dependency loading và khởi tạo ứng dụng ra sao?
Bạn thiết lập quy trình kiểm tra warning bảo mật và cập nhật SDK, NuGet package khi sản phẩm đã ổn định nhưng vẫn cần vá lỗi ra sao?
Bạn thiết kế runbook xử lý bản publish không chạy được trên máy khách dù đã vượt CI, bao gồm kiểm tra RID, runtime, quyền và thư viện gốc như thế nào?
