Một nhóm phát triển .NET có các máy cài nhiều SDK khác nhau, khiến cùng một solution build được trên máy A nhưng báo SDK không phù hợp trên máy B; nhóm cần xác định cách khóa lựa chọn SDK và kiểm chứng môi trường như thế nào?
Một dự án dòng lệnh mới được tạo bằng SDK hiện hành nhưng máy chủ triển khai chỉ cài runtime LTS cũ; nhóm cần phân biệt phiên bản SDK dùng để build với framework đích cần chạy như thế nào?
Một ứng dụng target net8.0 chạy được khi dùng lệnh dotnet run trên máy lập trình nhưng thất bại với thông báo thiếu runtime tại máy khách; nhóm cần kiểm tra runtime inventory và chế độ phân phối ra sao?
Một thư viện phải phục vụ ứng dụng .NET 8 và .NET Framework cũ, nhưng nhóm dự định chỉ target net8.0; nhóm cần xác định tập API chung và phương án đa target như thế nào?
Một ứng dụng được nâng target framework nhưng một package vẫn dùng API đã bị thay đổi hành vi ở phiên bản runtime mới; nhóm cần xây ma trận tương thích và thử hồi quy như thế nào?
Hai thư viện trong solution target các TFM khác nhau, và ứng dụng tham chiếu project không tìm thấy asset tương thích; nhóm cần kiểm tra project reference và lựa chọn target framework nào?
Một máy CI dùng global.json chỉ định SDK đã hết support, còn máy lập trình tự lấy bản mới nhất; nhóm cần cân bằng khả năng tái lập build với lịch bảo trì SDK ra sao?
Một dự án có global.json ở thư mục cha và một global.json khác trong thư mục con, dẫn đến SDK được chọn khác nhau theo vị trí gọi lệnh; nhóm cần phân tích nguyên tắc tìm file cấu hình và hướng dẫn thao tác như thế nào?
Một solution phải build trên Windows x64 và Linux arm64 nhưng script luôn dùng runtime identifier win-x64; nhóm cần xác định chỗ nào sử dụng TFM và chỗ nào sử dụng RID ra sao?
Một chương trình dòng lệnh dùng API chỉ có trên Windows nhưng vẫn khai báo TFM chung, khiến bản Linux build thành công rồi lỗi khi chạy; nhóm cần tổ chức cảnh báo tương thích nền tảng và test runtime như thế nào?
Một pipeline tự động nâng patch SDK mà không đổi mã, song binary hash thay đổi và benchmark lệch nhẹ; nhóm cần quản lý toolchain và bằng chứng khác biệt như thế nào?
Một ứng dụng công ty cần cập nhật từ runtime gần hết vòng đời hỗ trợ, trong khi có thư viện native không có bản cho nền tảng mới; nhóm cần xác định các chốt quyết định nâng cấp ra sao?
Một project chứa code C# mới không được compiler cũ nhận diện dù target runtime hỗ trợ tính năng tương ứng; nhóm cần tách vấn đề phiên bản ngôn ngữ, SDK và runtime như thế nào?
Một thư viện chuẩn hóa JSON chạy trên nhiều phiên bản .NET nhưng output thay đổi cách format số ở runtime mới; nhóm cần thiết kế phép thử hợp đồng liên phiên bản như thế nào?
Một nhóm chọn target framework cao nhất cho thư viện dùng chung, khiến ứng dụng desktop chưa nâng framework không thể tham chiếu; nhóm cần lập quyết định về mức tương thích tối thiểu như thế nào?
Một bộ công cụ nội bộ phải chạy trong môi trường air-gapped với SDK cài sẵn từ trước, nhưng script tạo project lại cần tải workload qua mạng; nhóm cần lập danh sách phụ thuộc build offline như thế nào?
Một container sử dụng image SDK mới để build nhưng image runtime khác phiên bản và hệ nền, khiến khi chạy không nạp được thư viện; nhóm cần kiểm tra tính tương thích giữa build stage và runtime stage ra sao?
Một dự án đa target bật tính năng chỉ có ở một TFM nhưng không đặt điều kiện biên dịch đúng, khiến bản target còn lại build thất bại; nhóm cần tổ chức mã nguồn và kiểm thử từng target như thế nào?
Một solution có hơn 50 project nằm trong các thư mục con và developer thường build nhầm file dự án thay vì toàn bộ solution; nhóm cần quy ước cấu trúc solution và lệnh build ra sao?
Một dự án dùng project reference giữa hai thư viện nhưng một developer đổi thành đường dẫn tới DLL đã build, khiến kết quả phụ thuộc trạng thái thư mục bin cũ; nhóm cần khôi phục đồ thị phụ thuộc build như thế nào?
Một solution chứa ứng dụng CLI, thư viện miền nghiệp vụ và thư viện truy cập dữ liệu, nhưng CLI bị tham chiếu ngược bởi tầng dùng chung; nhóm cần thiết kế chiều phụ thuộc project như thế nào?
Một nhóm tách solution quá lớn thành nhiều solution nhỏ, nhưng mỗi solution sử dụng phiên bản thư viện nội bộ khác nhau; nhóm cần xác định ranh giới phát hành và cách đồng bộ phiên bản ra sao?
Một dự án có nhiều project trùng tên AssemblyName dù khác thư mục, khiến output của một project ghi đè DLL project khác; nhóm cần kiểm soát danh tính assembly và output path như thế nào?
Một solution sử dụng project reference theo đường dẫn tương đối, sau khi đổi vị trí project thì CI báo lỗi không tìm thấy project; nhóm cần thiết lập quy trình tái cấu trúc và kiểm tra tham chiếu ra sao?
Một đội phát triển dùng solution filter để build nhanh một nhóm project nhưng không biết dependency nào vẫn phải được build; nhóm cần đánh giá các giới hạn của filter và phép thử full solution như thế nào?
Một ứng dụng command-line có các plugin lưu ở project riêng và chỉ được nạp động bằng tên, khiến linker hoặc công cụ đóng gói không nhận ra dependency; nhóm cần xác định hợp đồng nạp plugin và chiến lược publish ra sao?
Một thư viện cần chia sẻ giữa ứng dụng dòng lệnh và bộ chạy tác vụ nền nhưng trong code chứa cả logic xử lý args; nhóm cần tách giao diện nghiệp vụ khỏi host thế nào để có thể tái sử dụng?
Một nhóm thêm nhiều project test vào solution nhưng script release build tất cả rồi đóng gói nhầm test artifact; nhóm cần phân loại project và chọn danh sách publish như thế nào?
Một solution có thư viện A phụ thuộc B, B phụ thuộc C, nhưng nhóm lỡ thêm C phụ thuộc A; nhóm cần truy nguyên vòng phụ thuộc và thay đổi ranh giới kiến trúc ra sao?
Một dự án dùng shared project để chia sẻ source giữa ứng dụng và thư viện, nhưng thay đổi conditional compilation gây hành vi khác nhau; nhóm cần cân nhắc shared source so với library artifact như thế nào?
Một ứng dụng có nhiều cấu hình môi trường nhưng nhóm đưa connection string vào một csproj dùng chung, làm lộ bí mật trong repository; nhóm cần phân định cấu hình build và cấu hình runtime như thế nào?
Một solution được build đồng thời nhiều project, nhưng một bước sinh file dùng chung không an toàn khi chạy song song; nhóm cần xác định ownership của generated files và phụ thuộc target như thế nào?
Một đội tạo nhiều thư viện nhỏ nhưng tất cả đặt OutputPath vào một thư mục chung, khiến incremental build bị ảnh hưởng bởi file trùng; nhóm cần xác định chính sách output isolation ra sao?
Một ứng dụng CLI có phần chức năng tùy chọn dùng assembly khác, nhưng lệnh publish không đóng gói assembly đó vì chỉ nạp qua reflection; nhóm cần quản lý tham chiếu và kiểm chứng manifest phân phối như thế nào?
Một bản SDK-style project được chuyển từ cấu trúc cũ nhưng có các file Compile được khai báo cả tự động và thủ công, dẫn đến lỗi duplicate item; nhóm cần phân tích default items và MSBuild evaluation ra sao?
Một nhóm viết chung AssemblyInfo và vẫn bật auto-generation trong SDK-style project, khiến compile báo trùng assembly attributes; nhóm cần xác định nguồn sinh metadata và quy tắc sở hữu như thế nào?
Một project đặt TargetFrameworks cho nhiều phiên bản runtime, nhưng một custom target chỉ chạy khi build target đầu tiên; nhóm cần xác định thời điểm evaluation và vòng build cho từng TFM như thế nào?
Một team dùng Directory.Build.props để định nghĩa nullable, warnings và package metadata, nhưng dự án con ghi đè giá trị không rõ chủ đích; nhóm cần thiết kế cấu trúc thuộc tính tập trung với ngoại lệ có kiểm soát ra sao?
Một solution có Directory.Build.props ở hai cấp thư mục, khiến một project không tự kế thừa cấu hình từ cấp trên như nhóm nghĩ; nhóm cần kiểm tra thứ tự import và điểm cấu hình thực tế như thế nào?
Một nhóm thêm custom MSBuild target để sao chép file dữ liệu nhưng target chạy trước khi file được tạo, khiến bản publish thiếu tài nguyên; nhóm cần xác định BeforeTargets, AfterTargets và phụ thuộc ra sao?
Một project dùng Exec gọi script shell trên Windows, nhưng lệnh này thất bại trên Linux do khác cú pháp và đường dẫn; nhóm cần thiết kế bước build có thể chạy chéo hệ điều hành như thế nào?
Một custom target chạy ở mọi lần build dù đầu vào không đổi, làm CI chậm thêm năm phút; nhóm cần khai báo Inputs/Outputs và xác nhận incremental build như thế nào?
Một nhóm dùng Condition dựa trên Configuration để đưa file debug vào package, nhưng biến Configuration không có giá trị như mong đợi khi dotnet pack; nhóm cần truy vết properties tại thời điểm target chạy ra sao?
Một developer chỉnh giá trị PropertyGroup qua tham số dòng lệnh nhưng file props khác vẫn ghi đè khi build, nhóm cần xác định precedence của property và global property như thế nào?
Một dự án xử lý code generation bằng MSBuild Task tự viết nhưng task ghi file vào source tree, gây xung đột giữa build debug và release; nhóm cần thiết kế đường sinh và cleanup như thế nào?
Một package NuGet thêm buildTransitive targets làm ứng dụng tiêu thụ đột nhiên sao chép file ngoài dự kiến; nhóm cần lần theo nguồn import và kiểm soát side effect của package như thế nào?
Một CI báo lỗi compile nhưng log mặc định không cho biết target nào sinh source sai, nhóm cần thu thập binlog và phân tích MSBuild diagnostic output ra sao?
Một script build gọi dotnet build cho từng project theo thứ tự tự chọn, dẫn đến restore và compile lặp; nhóm cần xác định cách dùng graph build và cache hiệu quả ra sao?
Một nhóm bật TreatWarningsAsErrors trong release nhưng có package bên ngoài phát warning mà nhóm không kiểm soát; nhóm cần đặt chính sách warning và ngoại lệ có lý do như thế nào?
Một thư viện dùng analyzers để chặn API nguy hiểm nhưng project test cần một số ngoại lệ, nhóm cần quản lý editorconfig và severity theo phạm vi như thế nào?
Một project build ở local với Debug rồi publish trên CI với Release nhưng một custom property giữ giá trị của Debug, nhóm cần kiểm tra nguồn cấu hình và test artifact ra sao?
Một solution sử dụng SourceLink nhưng phát hành symbol package thiếu commit metadata, khiến debugger không mở đúng source; nhóm cần kiểm tra liên kết PDB, repository và build info như thế nào?
Một project tự sinh version từ ngày build, khiến cùng commit xuất binary khác nhau vào mỗi lần chạy; nhóm cần xác định tiêu chí deterministic build và cơ chế versioning phù hợp ra sao?
Một bản phát hành xuất hiện file cấu hình khác nhau trên Windows và Linux vì một tác vụ build dựa vào thứ tự liệt kê thư mục; nhóm cần kiểm tra các nguồn không xác định trong quy trình build ra sao?
Một project muốn tự sinh mã từ schema nhưng schema đặt trong một NuGet package không có trong restore offline; nhóm cần tổ chức bước restore và lưu artifacts trước code generation như thế nào?
Một bản phát hành bị lỗi do custom target xóa thư mục output của project khác trong lúc parallel build; nhóm cần phân tích vùng ghi và thứ tự target theo phụ thuộc ra sao?
Một thư viện .NET được build thành nhiều file trong nupkg nhưng nuspec và package metadata không khớp assembly version; nhóm cần xác định cơ chế sinh package thống nhất như thế nào?
Một solution có package A tham chiếu package B phiên bản cũ, còn ứng dụng thêm B phiên bản mới, khiến compile hoặc runtime chọn asset không như mong muốn; nhóm cần truy NuGet dependency graph ra sao?
Một team đặt phiên bản package trong từng csproj, sau ba tháng các project cùng giải pháp dùng bốn phiên bản Newtonsoft.Json; nhóm cần xây quản trị phiên bản tập trung như thế nào?
Một nhóm đưa Directory.Packages.props vào repository nhưng một project không bật hoặc không dùng đúng central package management, khiến restore khác các project còn lại; nhóm cần kiểm tra configuration như thế nào?
Một package thay đổi public API ở phiên bản mới, nhưng NuGet restore tự lấy bản đó do khoảng phiên bản khai báo quá rộng; nhóm cần xác định chính sách pin và thử nghiệm nâng cấp ra sao?
Một dự án dùng packages.lock.json nhưng CI vẫn tự cập nhật kết quả restore khi dependencies thay đổi; nhóm cần bật chế độ restore locked và quản lý cập nhật lockfile như thế nào?
Một nhóm commit mỗi csproj mà quên file lock chung, làm build offline không tái lập, nhóm cần xác định tập file nguồn của dependency resolution như thế nào?
Một máy phát triển lấy NuGet package từ feed nội bộ, còn CI ưu tiên feed công khai và nhận package trùng ID; nhóm cần xây chính sách nguồn package và tránh dependency confusion như thế nào?
Một gói nội bộ được cập nhật nội dung nhưng giữ nguyên số phiên bản, làm một số developer dùng bản từ cache cũ; nhóm cần thiết lập nguyên tắc immutable package và cách truy vết hash ra sao?
Một ứng dụng cần tải package trong môi trường không có Internet, nhưng restore yêu cầu package transitively từ nuget.org; nhóm cần chuẩn bị feed offline và kiểm chứng đủ phụ thuộc ra sao?
Một dependency bị cảnh báo lỗ hổng bảo mật nhưng nâng bản mới có thể phá tương thích; nhóm cần đánh giá mức độ phơi nhiễm, remediation và test hồi quy ra sao?
Một team dùng gói NuGet có license không phù hợp chính sách thương mại của công ty, nhưng pipeline chỉ kiểm tra build pass; nhóm cần bổ sung kiểm tra nguồn gốc, license và phê duyệt ra sao?
Một bản NuGet package chỉ hỗ trợ netstandard2.0, trong khi ứng dụng .NET mới yêu cầu tính năng runtime đặc thù, nhóm cần đánh giá asset TFM và khả năng sử dụng API ra sao?
Một project có package chứa native library chỉ hỗ trợ win-x64, nhưng dotnet restore trên Linux vẫn thành công; nhóm cần kiểm tra assets theo RID và test load native dependency ra sao?
Một package có cả dependencies và analyzers, nhưng consumer chỉ cần analyzer khi build mà không muốn kéo runtime assembly; nhóm cần xác định cấu trúc package và loại asset như thế nào?
Một thư viện nội bộ sử dụng transitive dependencies nhưng đội consumer không biết vì sao ứng dụng có thêm package nặng, nhóm cần phân tích dự án gốc và cách giới hạn bề mặt phụ thuộc ra sao?
Một project nâng package logging lên bản mới nhưng các package cùng họ ở bản cũ gây xung đột runtime; nhóm cần kiểm tra toàn bộ hệ phiên bản phụ thuộc như thế nào?
Một package có assets buildTransitive làm thay đổi compiler option ở consumer, khiến test tại package source pass nhưng consumer fail; nhóm cần dựng test tiêu thụ gói thật như thế nào?
Một repository đa nền tảng dùng NuGet.Config chứa thông tin feed nội bộ nhưng developer muốn commit API key vào đó; nhóm cần xác định cách quản lý credential riêng theo môi trường ra sao?
Một pipeline pack thư viện thành công nhưng publish nupkg hai lần cùng version, khiến lần thứ hai bị registry từ chối; nhóm cần thiết kế versioning và tính bất biến của bản phát hành như thế nào?
Một dependency bị xóa khỏi feed sau khi đã phát hành, khiến ứng dụng không thể restore lại một commit cũ; nhóm cần đặt chiến lược lưu trữ packages và khả năng truy xuất build lịch sử ra sao?
Một package đưa API mới vào minor release nhưng phá cấu trúc binary đối với một plugin cũ, nhóm cần kiểm tra tương thích compile-time và runtime ở consumer như thế nào?
Một dự án yêu cầu chứng minh không dùng package không xác minh, nhóm cần thiết kế kiểm tra hash, chữ ký gói, provenance và danh mục phụ thuộc ra sao?
Một CLI sử dụng top-level statements, nhưng sau khi thêm mã startup phức tạp nhóm không thể kiểm soát rõ exit code và xử lý exception; nhóm cần thiết kế ranh giới entry point và luồng kết thúc như thế nào?
Một tiện ích dòng lệnh nhận tham số file đầu vào, thư mục đầu ra và cờ dry-run nhưng hiện tự phân tích mảng args theo thứ tự cố định; nhóm cần xác định hợp đồng đối số và kiểm tra lỗi nhập như thế nào?
Một CLI trả mã thoát 0 ngay cả khi xử lý một nửa dữ liệu thất bại, khiến scheduler hiểu nhầm tác vụ thành công; nhóm cần xây quy tắc exit code theo loại lỗi như thế nào?
Một ứng dụng dòng lệnh in cả dữ liệu kết quả và log chẩn đoán ra stdout, khiến công cụ Unix khác không parse được output; nhóm cần phân tách stdout, stderr và mức log như thế nào?
Một CLI nhận đường dẫn chứa khoảng trắng từ hệ thống tự động nhưng script gọi chương trình không quote đúng, làm file không được mở; nhóm cần thiết kế và thử nghiệm cách truyền argument giữa shell như thế nào?
Một công cụ .NET xử lý file theo thư mục làm việc hiện tại, nhưng khi chạy qua scheduler thư mục khác dẫn đến báo thiếu tài nguyên; nhóm cần xác định quy tắc base path và đường dẫn cấu hình ra sao?
Một CLI chạy trên Windows nhưng thất bại trên Linux vì phân biệt chữ hoa/thường tên file và dấu phân cách path; nhóm cần thiết kế kiểm thử tính di động của thao tác đường dẫn như thế nào?
Một ứng dụng dòng lệnh đọc tệp lớn bằng File.ReadAllBytes rồi ngốn hết RAM trên máy cấu hình thấp; nhóm cần chuyển chiến lược đọc và đo bộ nhớ đỉnh như thế nào?
Một CLI đồng bộ dữ liệu hỗ trợ Ctrl+C nhưng bị đóng ngay giữa lúc ghi file kết quả, làm file bị hỏng; nhóm cần kết hợp cancellation, ghi tệp tạm và thay thế nguyên tử như thế nào?
Một công cụ nhận JSON đầu vào có trường mới mà phiên bản cũ không hiểu, nhưng vẫn âm thầm bỏ qua dữ liệu quan trọng; nhóm cần xác định hợp đồng serialization và xử lý trường lạ như thế nào?
Một tiện ích xuất CSV chạy được trên máy dùng ngôn ngữ Anh nhưng dấu thập phân và format ngày thay đổi ở máy dùng thiết lập khác; nhóm cần thống nhất CultureInfo và định dạng dữ liệu máy đọc như thế nào?
Một CLI dùng ký tự Unicode có dấu trong đường dẫn và output, nhưng khi chạy trong terminal mã hóa cũ hiển thị lỗi; nhóm cần xác định encoding của file, console và cách thử đa hệ điều hành ra sao?
Một bộ công cụ chuyển đổi dữ liệu có nhiều bước, nhưng chỉ log thời điểm hoàn tất mà không ghi bước nào bị lỗi; nhóm cần tổ chức structured logging và correlation cho từng phiên chạy ra sao?
Một CLI có tùy chọn --verbose nhưng mặc định in stack trace chứa thông tin nhạy cảm khi gặp lỗi; nhóm cần thiết kế chính sách lỗi thân thiện và thông tin debug tùy mức như thế nào?
Một tác vụ command-line cần xử lý nhiều file song song, nhưng mọi task ghi vào cùng một output file gây race condition; nhóm cần tổ chức phân vùng công việc và cơ chế ghi kết quả an toàn ra sao?
Một CLI dùng async/await để gọi HTTP API nhưng cuối chương trình kết thúc trước khi các task nền hoàn thành; nhóm cần xác định cách chờ, tổng hợp lỗi và hủy công việc như thế nào?
Một công cụ backup viết dữ liệu ra file nhưng dùng FileStream không được dispose khi có exception, khiến Windows giữ lock tệp; nhóm cần thiết kế quản lý tài nguyên và kiểm thử nhánh lỗi như thế nào?
Một ứng dụng dòng lệnh gọi thư viện native qua P/Invoke nhưng không giải phóng handle khi xử lý thất bại; nhóm cần xác định ownership của handle và sử dụng SafeHandle như thế nào?
Một chương trình xử lý hàng triệu dòng dữ liệu tạo string tạm trong vòng lặp, khiến GC pause tăng và throughput giảm; nhóm cần đo allocation trước khi chọn cách tối ưu như thế nào?
Một CLI gọi nhiều API bên ngoài cùng lúc và bị rate limit, nhưng hiện retry vô hạn làm tác vụ không bao giờ kết thúc; nhóm cần đặt chính sách timeout, backoff và giới hạn concurrency ra sao?
Một command cần hỗ trợ chế độ tương tác và chế độ chạy trong CI, nhưng ứng dụng luôn chờ nhập từ console khiến job bị treo; nhóm cần xác định cách phát hiện môi trường không tương tác như thế nào?
Một ứng dụng CLI cần giữ tương thích hợp đồng output giữa các phiên bản, nhưng bản mới thêm dòng thông tin chào mừng trước JSON; nhóm cần thiết kế phiên bản hóa và kiểm thử stdout như thế nào?
Một tiện ích dùng file cấu hình mặc định, biến môi trường và cờ lệnh, nhưng các nguồn đặt giá trị mâu thuẫn; nhóm cần xác định thứ tự ưu tiên và cách hiển thị cấu hình đã áp dụng an toàn như thế nào?
Một công cụ phân tích log có quyền đọc dữ liệu nhạy cảm và được chạy bằng tài khoản CI có quyền rộng, nhóm cần xác định tối thiểu quyền filesystem và bảo vệ secret như thế nào?
Một ứng dụng CLI chạy rất lâu và cần lưu checkpoint để tiếp tục khi bị kill, nhưng checkpoint có thể chưa khớp file kết quả; nhóm cần thiết kế khôi phục idempotent và xác minh tính nhất quán như thế nào?
Một nhóm đóng gói logic kiểm tra cấu hình thành thư viện .NET dùng cho nhiều CLI, nhưng public API trả về exception nội bộ không ổn định; nhóm cần thiết kế hợp đồng lỗi ổn định như thế nào?
Một thư viện tiện ích được phát hành cho nhiều consumer nhưng các class hỗ trợ nội bộ vô tình được public, khiến khó thay đổi về sau; nhóm cần xác định public surface và quy tắc review API như thế nào?
Một thư viện có method đồng bộ nhận dữ liệu lớn và được một ứng dụng dùng trong tác vụ async, làm thread pool bị nghẽn; nhóm cần quyết định khi nào cung cấp API bất đồng bộ như thế nào?
Một public method nhận CancellationToken nhưng implementation không truyền token đến tác vụ I/O, khiến consumer không hủy được; nhóm cần kiểm tra hợp đồng cancellation xuyên tầng như thế nào?
Một thư viện thực hiện IAsyncDisposable cho kết nối nhưng consumer chỉ dùng using đồng bộ, khiến cleanup không hoàn tất; nhóm cần xác định mẫu sử dụng và test release tài nguyên như thế nào?
Một thư viện expose IEnumerable nhưng bên trong truy cập database sau khi context đã dispose, gây lỗi khi consumer enumerate muộn; nhóm cần quyết định vòng đời dữ liệu được trả ra như thế nào?
Một package đổi một method public thành overload có tham số tùy chọn, khiến một số binary consumer cũ lỗi khi chạy; nhóm cần kiểm tra tương thích source so với binary như thế nào?
Một thư viện được multi-target cho netstandard và net8, nhưng chỉ có tests chạy cho target mới; nhóm cần tổ chức kiểm thử mọi TFM và hành vi chỉ có ở một target ra sao?
Một thư viện có API xử lý đường dẫn dựa vào Environment.NewLine và Path.DirectorySeparatorChar, nhưng tests chỉ chạy Windows; nhóm cần xây test cases đa hệ điều hành như thế nào?
Một library muốn hỗ trợ nullable annotations, nhưng việc bật nullable làm nhiều public signatures thay đổi cảnh báo ở consumer; nhóm cần xác định quy trình nâng compatibility và semantic versioning ra sao?
Một ứng dụng nạp plugin theo interface thư viện nhưng mỗi plugin mang theo một phiên bản assembly interface khác nhau, dẫn đến lỗi ép kiểu; nhóm cần đánh giá AssemblyLoadContext và ranh giới loại dùng chung như thế nào?
Một thư viện dùng reflection để tìm handler nhưng khi publish với trimming một số handler biến mất; nhóm cần đánh giá root metadata, annotation và đường nạp plugin ra sao?
Một package ghi file cấu hình bên cạnh DLL, nhưng consumer dùng single-file publish nên đường dẫn không tồn tại như giả định; nhóm cần sửa quy tắc đặt tài nguyên và hướng dẫn phân phối như thế nào?
Một thư viện dùng ResourceManager đọc thông báo đa ngôn ngữ, nhưng khi đóng gói NuGet file satellite assembly của locale khác bị thiếu; nhóm cần kiểm tra manifest và thử các culture như thế nào?
Một package dùng tài nguyên nhúng EmbeddedResource trong assembly, nhưng sau rename namespace tên resource thay đổi và đọc thất bại; nhóm cần xác minh tên logic và thiết kế test phân phối như thế nào?
Một thư viện xử lý hình ảnh dựa vào một thư viện native có bản x64 nhưng chưa có arm64, khiến project build pass trên mọi RID nhưng chạy fail trên ARM; nhóm cần xác định danh sách nền tảng được hỗ trợ ra sao?
Một thư viện được đóng gói có XML documentation nhưng file .xml không được đưa vào nupkg, khiến IntelliSense ở consumer thiếu nội dung; nhóm cần kiểm tra quá trình pack và metadata ra sao?
Một team phát hành package mới mà không kèm symbol hoặc SourceLink, khiến lỗi ở consumer không thể debug đến dòng nguồn; nhóm cần thiết kế gói phát hành phục vụ chẩn đoán như thế nào?
Một thư viện muốn giảm allocation bằng Span<T> và Memory<T>, nhưng một số consumer cần giữ dữ liệu sau khi phương thức kết thúc; nhóm cần làm rõ quyền sở hữu bộ nhớ và vòng đời buffer như thế nào?
Một package chứa phụ thuộc optional nặng nhưng luôn tự động kéo về cho mọi consumer, nhóm cần đánh giá chia package hoặc API mở rộng để giảm footprint như thế nào?
Một library dùng bản cache static không có giới hạn, sau nhiều ngày CLI chạy liên tục heap tăng; nhóm cần xác định chính sách eviction và thử nghiệm tải dài hạn như thế nào?
Một ứng dụng dòng lệnh đọc dữ liệu theo encoding UTF-8, nhưng có file BOM và file lỗi ký tự từ hệ thống cũ; nhóm cần xây hợp đồng nhập dữ liệu và phân biệt lỗi giải mã như thế nào?
Một chương trình chạy đúng unit test với file nhỏ nhưng thiếu bộ nhớ khi nhập file 10 GB, nhóm cần xây kịch bản stress về buffer và backpressure như thế nào?
Một CLI chạy task song song để tăng throughput nhưng số file handle mở tăng theo batch và vượt giới hạn Linux; nhóm cần đo tài nguyên OS và giới hạn số tác vụ như thế nào?
Một dịch vụ library giữ MemoryStream trong static cache và không giới hạn số mục, khiến Gen 2 GC tăng; nhóm cần phân tích heap snapshot và xử lý lifecycle của stream ra sao?
Một ứng dụng dùng ArrayPool<byte> để tránh cấp phát nhưng trả buffer về pool trước khi tác vụ async kết thúc, làm dữ liệu bị ghi đè; nhóm cần thiết kế kiểm thử ownership và concurrency như thế nào?
Một CLI có nhiều thread cùng ghi vào cùng StreamWriter, khiến các dòng output bị xen kẽ; nhóm cần chọn cơ chế đồng bộ hoặc kênh ghi tập trung như thế nào?
Một chương trình xử lý file gặp IOException tại dòng cuối nhưng đã ghi 99% output và vẫn trả exit code 0; nhóm cần thiết kế transaction output và trường hợp partial failure như thế nào?
Một bộ công cụ tạo báo cáo dùng DateTime.Now để đặt tên file và đôi lúc tạo trùng tên khi chạy song song; nhóm cần thiết kế định danh file và kiểm thử race condition ra sao?
Một thư viện parse timestamp dùng thời gian cục bộ làm dữ liệu đổi ý nghĩa khi chuyển qua daylight-saving time; nhóm cần chọn biểu diễn timestamp và test tại ranh giới thời gian như thế nào?
Một CLI xử lý tệp trong thư mục người dùng nhưng follow symbolic link trỏ ra ngoài thư mục được phép; nhóm cần đặt ranh giới path và kiểm tra link trước khi ghi như thế nào?
Một công cụ nhận đường dẫn output từ tham số mà ghi đè trực tiếp file gốc, khiến dữ liệu mất khi chuyển đổi lỗi; nhóm cần xây cơ chế backup và write-then-rename như thế nào?
Một library dùng lock để bảo vệ cache nhưng callback bên trong lock gọi lại cùng service ở luồng khác, khiến hệ thống treo; nhóm cần đánh giá reentrancy và thời gian giữ khóa như thế nào?
Một ứng dụng .NET tạo nhiều Task.Run cho các công việc vốn chỉ chờ I/O, khiến số task tăng mạnh nhưng không tăng throughput; nhóm cần đo concurrency và lập lịch I/O như thế nào?
Một chương trình chạy ổn trên laptop nhưng chậm trên container có giới hạn CPU, nhóm cần đo thread pool, GC và mức sử dụng processor thực được cấp như thế nào?
Một bộ test kiểm tra logic đường dẫn bằng ổ C: cứng nên thất bại trên Linux, nhóm cần thiết kế fixture bằng temporary directory và cleanup như thế nào?
Một test dùng network service thật không được cô lập, khiến CI fail do DNS hoặc TLS ngoài kiểm soát; nhóm cần tách unit test và integration test có dependency ra sao?
Một library nhận IDisposable qua dependency injection nhưng code tự Dispose object do caller sở hữu, khiến bước sau fail; nhóm cần xác định ownership contract và test lifecycle như thế nào?
Một ứng dụng CLI chạy đúng với admin nhưng không thể ghi thư mục cấu hình khi chạy bằng user thường, nhóm cần xây phép kiểm quyền và thư mục dữ liệu người dùng ra sao?
Một dự án dùng xUnit/NUnit/MSTest cho test logic nhưng cần kiểm tra công cụ dòng lệnh xuất đúng exit code; nhóm cần bổ sung test khởi chạy process thật như thế nào?
Một test gọi hàm nội bộ của CLI và pass nhưng bản phát hành bị lỗi vì entry point parse sai arguments; nhóm cần xác định phạm vi test end-to-end và dữ liệu shell ra sao?
Một thư viện thay đổi định dạng JSON output nhưng test chỉ so kiểu object sau deserialize, khiến thay đổi thứ tự hoặc tên field không được phát hiện; nhóm cần xác định hợp đồng output cần kiểm chứng như thế nào?
Một nhóm dùng snapshot test với output chứa timestamp ngẫu nhiên, làm test luôn đổi giữa các lần chạy; nhóm cần kiểm soát clock và dữ liệu không xác định ra sao?
Một unit test ghi file vào một đường dẫn cố định, khi CI chạy parallel các test ghi đè kết quả của nhau; nhóm cần thiết kế dữ liệu và tài nguyên cô lập cho từng test như thế nào?
Một project test dùng mock filesystem và luôn pass, nhưng ứng dụng fail trên case-sensitive filesystem; nhóm cần thiết kế integration test chạy trên nền tảng thật ra sao?
Một CLI hỗ trợ tín hiệu hủy Ctrl+C, nhưng test tự gọi cancellation token thay vì gửi tín hiệu process; nhóm cần kiểm tra tác động end-to-end lên file output và exit code như thế nào?
Một package có nhiều TFM, nhưng CI test command chỉ chạy target đầu tiên và không báo lỗi; nhóm cần xác định build matrix và cách chứng minh coverage từng framework như thế nào?
Một ứng dụng tiêu thụ library NuGet nội bộ sau khi pack, nhưng nhóm test chỉ tham chiếu project source nên không phát hiện file thiếu trong nupkg; nhóm cần thử consumer project sạch như thế nào?
Một nhóm thêm analyzer warnings vào project và bật TreatWarningsAsErrors, nhưng pipeline test vẫn dùng cấu hình không bật điều kiện đó; nhóm cần kiểm soát CI configuration như thế nào?
Một bộ test cần đo tốc độ xử lý 100 MB dữ liệu, nhưng CI có tốc độ máy biến động khiến flaky; nhóm cần tách functional assertions với performance benchmark như thế nào?
Một ứng dụng CLI thay đổi locale, rồi test kế tiếp trong cùng process bị ảnh hưởng, nhóm cần kiểm soát global culture và cô lập test như thế nào?
Một dự án cần thử memory leak sau 10.000 lần parse nhưng unit test kiểm tra một lần rồi thoát; nhóm cần thiết kế soak test và chỉ số tăng trưởng bộ nhớ như thế nào?
Một test tương tác nhiều assembly động và không unload được plugin sau test, khiến các test sau dùng code phiên bản cũ; nhóm cần kiểm tra AssemblyLoadContext và vòng đời tham chiếu ra sao?
Một nhóm sử dụng random input để tìm parser crash nhưng không lưu seed hoặc dữ liệu gây lỗi, nhóm cần thiết kế replay và gắn bug case vào bộ hồi quy như thế nào?
Một CLI gửi request tới API ngoài và thỉnh thoảng bị HTTP 429, nhưng test không giả lập lỗi tạm thời; nhóm cần xây fault injection cho timeout, retry và cancellation ra sao?
Một ứng dụng phân phối dưới dạng framework-dependent deployment nhưng khách hàng không có runtime, nhóm cần lựa chọn chế độ publish và nội dung tài liệu cài đặt như thế nào?
Một bản self-contained publish cho win-x64 chạy tốt trên PC Intel nhưng khách hàng dùng Linux arm64; nhóm cần đánh giá RID và ma trận artifact cần xuất bản ra sao?
Một ứng dụng CLI được publish dạng single-file nhưng vẫn đọc config file từ vị trí cạnh assembly theo quy tắc cũ, khiến runtime không tìm thấy file; nhóm cần xác định cách tìm đường dẫn tài nguyên như thế nào?
Một bản publish được bật trimming để giảm kích thước nhưng serializer dựa reflection bị loại metadata, làm chương trình lỗi với loại dữ liệu hiếm; nhóm cần đánh giá cảnh báo trim và test sau publish ra sao?
Một chương trình được thử nghiệm Native AOT để giảm thời gian khởi động, nhưng plugin động và reflection hiện hành không hoạt động như trước; nhóm cần xác định phạm vi tương thích trước khi chuyển đổi như thế nào?
Một CLI chạy nhanh khi dùng dotnet run nhưng bản publish Release lại có thời gian khởi động khác, nhóm cần thiết kế benchmark so sánh cold-start và warm-start như thế nào?
Một ứng dụng dùng ReadyToRun giúp khởi động nhanh hơn nhưng gói publish lớn đáng kể, nhóm cần đánh giá trade-off theo thiết bị đích và cách phân phối như thế nào?
Một chương trình có file .pdb và .deps.json từ bản Debug vô tình được đóng gói cùng bản phát hành, nhóm cần thiết kế kiểm tra nội dung publish và quy tắc phân phối ra sao?
Một bản phát hành làm thay đổi GC mode và tăng mức dùng RAM trên máy ít bộ nhớ, nhóm cần đánh giá cấu hình runtime và kiểm thử tải trên thiết bị đích như thế nào?
Một ứng dụng có phụ thuộc native và cần chạy trong Linux container với libc khác nhau, nhưng build không lỗi; nhóm cần kiểm tra khả năng tương thích native và base image ra sao?
Một container image dùng SDK đầy đủ làm môi trường chạy, khiến artifact lớn và chứa công cụ không cần thiết; nhóm cần thiết kế multi-stage build và nguyên tắc tối thiểu hóa attack surface như thế nào?
Một công cụ định kỳ chạy bằng cron trên Linux, nhưng environment và working directory khác khi chạy thủ công; nhóm cần thiết kế cấu hình vận hành và log chẩn đoán ra sao?
Một ứng dụng CLI cần phân phối cho người dùng không có quyền quản trị và không cài SDK, nhóm cần xác định cách đóng gói, cấp quyền thực thi và hỗ trợ cập nhật như thế nào?
Một ứng dụng chạy như Windows scheduled task nhưng bản Linux chạy qua systemd timer có cách truyền environment khác, nhóm cần xây phép thử cấu hình và exit-code contract chéo nền tảng như thế nào?
Một công cụ dòng lệnh được publish dưới dạng global .NET tool cho nội bộ, nhưng install tự lấy phiên bản mới nhất làm pipeline thay đổi kết quả; nhóm cần xác định cách pin phiên bản và feed nội bộ ra sao?
Một global tool đóng gói với package ID cũ nhưng command name mới, khiến script tự động gọi sai lệnh sau cập nhật; nhóm cần thiết kế hợp đồng tên công cụ và lộ trình tương thích như thế nào?
Một thư viện NuGet được publish thành công nhưng assembly chỉ có ở target framework mới, khiến ứng dụng tiêu thụ target cũ restore được rồi fail build; nhóm cần kiểm tra cấu trúc lib của package như thế nào?
Một pipeline release gửi symbol package lên public feed dù project chứa thông tin nội bộ cần bảo mật, nhóm cần xác định loại symbol, provenance và mức công bố ra sao?
Một dự án phát hành các artifact cho nhiều RID nhưng không lưu manifest mapping giữa version, hash và nền tảng, khiến bộ phận triển khai chọn nhầm file; nhóm cần thiết kế release inventory và kiểm tra checksum ra sao?
Một bản publish sử dụng biến môi trường chỉ có ở CI nên ứng dụng chạy được trong pipeline nhưng fail ở máy khách, nhóm cần thiết kế smoke test artifact trong môi trường sạch như thế nào?
Một chương trình dòng lệnh cần update mà không mất cấu hình người dùng, nhưng installer hiện xóa toàn bộ thư mục ứng dụng khi thay phiên bản; nhóm cần phân tách dữ liệu bền vững khỏi binary như thế nào?
Một bản phát hành Linux mất bit executable trên file chạy chính khi nén và giải nén, khiến người dùng phải chạy qua dotnet thủ công; nhóm cần kiểm tra quyền file và dạng archive như thế nào?
Một công cụ có native binary phải được ký hoặc xác minh nguồn trước khi chạy trong doanh nghiệp, nhóm cần tổ chức phát hành checksum, chữ ký và lịch sử build ra sao?
Một nhóm dự định xây một file cho mọi nền tảng nhưng ứng dụng có dependency native và tham số RID riêng; nhóm cần thiết kế phân phối theo hệ điều hành và kiến trúc như thế nào?
Một package đang được dùng rộng nhưng chuẩn bị đổi TFM tối thiểu ở major version tiếp theo, nhóm cần thu thập dữ liệu consumer và lập kế hoạch thông báo breaking change như thế nào?
Một dự án cần giữ một bản .NET CLI hỗ trợ khách hàng trong ba năm, trong khi SDK và runtime cũ có lịch hết vòng đời, nhóm cần lập chính sách security patch và rebuild như thế nào?
Một bản release nhiều package được phát hành thành từng bước, khiến consumer tạm thời dùng hai phiên bản không tương thích; nhóm cần xác định thứ tự publish, version range và kiểm tra tổ hợp như thế nào?
Một repository dùng CI chạy Windows và Linux nhưng chỉ bước publish Windows được ký và kiểm tra checksum, nhóm cần thống nhất release gate xuyên nền tảng như thế nào?
Một đội chuyển từ build thủ công sang CI nhưng không có bản đồ phục hồi nếu một package mới gây lỗi, nhóm cần xây quy tắc giữ artifact cũ và kế hoạch rollback ra sao?
Một lần cập nhật NuGet package gây tăng kích thước bản phát hành và thời gian khởi động trên Linux, nhóm cần dùng bằng chứng dependency, publish output và benchmark để quyết định giữ hay rollback như thế nào?
Một đội phát hiện bản build từ cùng commit ở hai môi trường có kết quả khác nhưng không lưu SDK version hoặc MSBuild binlog, nhóm cần định nghĩa bộ metadata truy vết và phương pháp kiểm chứng khả năng tái lập như thế nào?
Một thư viện dùng reflection để quét plugin ở runtime và hoạt động trên Windows, nhưng trong container Linux một số assembly có tên sai chữ hoa/thường; nhóm cần thiết kế phép thử phân phối đa nền tảng như thế nào?
Một công cụ CLI cần hỗ trợ cả môi trường chạy có mạng và offline, nhưng bước startup đang kiểm tra NuGet source dù ứng dụng không cần restore lúc chạy; nhóm cần tách dependency build-time khỏi runtime như thế nào?
Một nhóm muốn đặt SLA cho công cụ batch .NET chạy hằng đêm nhưng chỉ báo thành công khi process exit code bằng 0, nhóm cần bổ sung kiểm tra đầy đủ dữ liệu output, tài nguyên và log ra sao?
Một tổ chức đã có solution, thư viện và các công cụ dòng lệnh nhưng thiếu quy chuẩn SDK, NuGet, MSBuild, test matrix và cách phân phối, nhóm cần xây checklist phát hành đầu cuối đảm bảo có thể tái tạo và hỗ trợ lâu dài như thế nào?
