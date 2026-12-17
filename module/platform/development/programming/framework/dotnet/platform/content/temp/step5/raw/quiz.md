Câu 1. Một developer thêm dự án thư viện vào file solution, nhưng project CLI vẫn không gọi được kiểu của thư viện. Việc thêm vào solution thực sự mang lại điều gì?
A. Tổ chức project trong solution, chưa tạo tham chiếu mã.
B. Tạo ProjectReference ngầm cho mọi project cùng solution.
C. Đồng bộ tự động assembly name cho các dự án con.
D. Nạp các namespace của thư viện vào mọi file C#.
Đáp án đúng: A

Câu 2. Project CLI cần biên dịch trực tiếp cùng thư viện nội bộ trong repository. Loại tham chiếu MSBuild nào phù hợp?
A. Dùng PackageReference trỏ vào file csproj nguồn.
B. Dùng Reference tới tên solution đang chứa thư viện.
C. Dùng ProjectReference trỏ tới project thư viện.
D. Dùng Content Include tới thư mục build của thư viện.
Đáp án đúng: C

Câu 3. Hai máy phát triển cài nhiều phiên bản .NET SDK và ra kết quả build khác nhau. Tệp nào kiểm soát quy tắc chọn SDK cho lệnh dotnet?
A. Dùng global.json để chọn SDK và roll-forward.
B. Dùng runtimeconfig.json để chọn SDK cho build.
C. Dùng NuGet.Config để chọn phiên bản C# compiler.
D. Dùng launchSettings.json để khóa SDK trong CI.
Đáp án đúng: A

Câu 4. Project có TargetFramework là net8.0 nhưng máy dùng SDK mới hơn để build. Thuộc tính này chủ yếu xác định điều gì?
A. Chính xác bản SDK được nạp cho mọi lệnh dotnet.
B. Bộ API và framework đích của assembly được biên dịch.
C. Hệ điều hành bắt buộc phải chạy file xuất bản.
D. Phiên bản toàn bộ công cụ MSBuild trên máy build.
Đáp án đúng: B

Câu 5. Một thư viện cần build ra hai assembly cho các framework đích khác nhau từ cùng mã nguồn. Thuộc tính nào nên dùng?
A. TargetFramework với nhiều tên TFM ngăn bằng dấu phẩy.
B. TargetFrameworks với nhiều TFM phân tách bằng dấu chấm phẩy.
C. RuntimeIdentifier với nhiều phiên bản của .NET runtime.
D. OutputType với nhiều loại assembly của cùng project.
Đáp án đúng: B

Câu 6. Một project .NET dùng trực tiếp API chỉ có trên Windows và cần hiện yêu cầu nền tảng ở mức TFM. Chọn cách khai báo nào?
A. Chỉ dùng RuntimeIdentifier mà không đổi TFM của project.
B. Chỉ đổi AssemblyName để đánh dấu môi trường Windows.
C. Dùng TFM dạng net8.0-windows cho đích Windows.
D. Dùng netstandard2.0 để bật tất cả Windows API.
Đáp án đúng: C

Câu 7. Một thư viện phải được dùng bởi .NET hiện đại và ứng dụng .NET Framework đời cũ còn tương thích .NET Standard 2.0. Đích thư viện nào hữu ích?
A. Nhắm netstandard2.0 để mở rộng tập consumer.
B. Nhắm net8.0 để ứng dụng .NET Framework cũ nạp được.
C. Nhắm net8.0-windows để mọi runtime .NET đều dùng.
D. Nhắm win-x64 làm TargetFramework của thư viện.
Đáp án đúng: A

Câu 8. Một project .NET cần tạo ứng dụng CLI có entry point thay vì chỉ assembly thư viện. Thuộc tính project nào liên quan trực tiếp?
A. OutputType là Exe để tạo assembly có thể chạy.
B. IsPackable là true để tạo điểm vào chương trình.
C. GenerateDocumentationFile để khai báo hàm Main.
D. Nullable là enable để sinh executable launcher.
Đáp án đúng: A

Câu 9. Lệnh dotnet restore được chạy trên project có PackageReference. Artifact nào thể hiện đồ thị dependency đã được resolve cho build?
A. packages.lock.json luôn được sinh dù chưa bật lock.
B. project.assets.json trong thư mục obj của project.
C. runtimeconfig.json là đồ thị dependency build.
D. Directory.Build.targets chứa mọi phiên bản package.
Đáp án đúng: B

Câu 10. Một project chỉ khai báo package A nhưng restore cũng tải package B theo yêu cầu của A. Lý do nào phù hợp?
A. MSBuild tự quét mọi DLL trên máy rồi thêm vào project.
B. NuGet đưa dependency bắc cầu vào đồ thị resolve.
C. Compiler chọn package B theo namespace xuất hiện.
D. Runtime tự thêm PackageReference vào file csproj.
Đáp án đúng: B

Câu 11. CI cần từ chối việc đồ thị phiên bản package bị thay đổi ngoài ý muốn so với lock file đã commit. Cách nào phù hợp?
A. Chỉ build với cờ no-incremental cho mỗi lần chạy.
B. Chỉ xóa thư mục bin trước khi chạy dotnet restore.
C. Dùng packages.lock.json và restore ở locked mode.
D. Dùng launchSettings.json để khóa phiên bản NuGet.
Đáp án đúng: C

Câu 12. Nhiều project cùng solution dùng một package với cùng version. Cách quản lý version tập trung nào được NuGet hỗ trợ?
A. Directory.Build.targets khai báo tất cả runtime pack.
B. Directory.Packages.props khai báo PackageVersion.
C. global.json liệt kê phiên bản mọi NuGet package.
D. NuGet.Config chép phiên bản vào từng ProjectReference.
Đáp án đúng: B

Câu 13. Một nhóm dùng cả feed nội bộ và nuget.org, muốn hạn chế package nội bộ bị lấy nhầm từ feed khác. Cơ chế nào phù hợp?
A. Package Source Mapping giới hạn nguồn theo tên package.
B. NuGetAudit tự khóa toàn bộ nguồn feed công khai.
C. RuntimeIdentifier chọn feed theo kiến trúc CPU.
D. ProjectReference tự xác minh nguồn gói NuGet.
Đáp án đúng: A

Câu 14. Project thư viện tham chiếu analyzer chỉ cần khi build, không muốn tự động lan sang consumer như dependency thông thường. Metadata nào hữu ích?
A. CopyLocalLockFileAssemblies=true cho mọi package.
B. GeneratePackageOnBuild=false trong project thư viện.
C. RuntimeFrameworkVersion được đặt bằng phiên bản analyzer.
D. PrivateAssets=all trên PackageReference của analyzer.
Đáp án đúng: D

Câu 15. Một project dùng floating version cho NuGet package và hai lần restore cách nhau vài tháng chọn phiên bản khác. Vấn đề là gì?
A. Tập phiên bản được phép có thể resolve khác theo thời điểm.
B. Floating version luôn gỡ mọi dependency bắc cầu của gói.
C. NuGet chỉ chấp nhận phiên bản cài sẵn trong hệ thống.
D. MSBuild tự chuyển mọi package thành project reference.
Đáp án đúng: A

Câu 16. Nhóm tạo thư viện dùng chung và muốn xuất bản thành file .nupkg thay vì ứng dụng chạy. Lệnh nào phù hợp?
A. dotnet publish tự tạo gói NuGet cho mọi thư viện.
B. dotnet run xuất gói NuGet khi project là classlib.
C. dotnet pack tạo gói NuGet theo cấu hình project.
D. dotnet test đóng gói assembly sau khi chạy kiểm thử.
Đáp án đúng: C

Câu 17. Nhiều project cần chung cấu hình Nullable và TreatWarningsAsErrors. Tệp MSBuild nào phù hợp để khai báo property chung ở cây thư mục?
A. Directory.Packages.props để thay toàn bộ property build.
B. NuGet.Config để đổi ngữ nghĩa của compiler C#.
C. launchSettings.json để cấu hình property khi publish.
D. Directory.Build.props để chia sẻ property trong cây dự án.
Đáp án đúng: D

Câu 18. Một dự án cần chạy custom target sau các target build được import bởi SDK. Nơi nào phù hợp cho logic MSBuild cuối quá trình import?
A. Directory.Build.props thay thế hoàn toàn targets của SDK.
B. packages.lock.json chứa target sẽ chạy sau build.
C. runtimeconfig.json kích hoạt custom target của MSBuild.
D. Directory.Build.targets cho target tùy chỉnh được import muộn.
Đáp án đúng: D

Câu 19. Project muốn chọn DefineConstants khác nhau giữa Debug và Release. Cơ chế nào phù hợp trong file MSBuild?
A. PropertyGroup có Condition theo Configuration.
B. ItemGroup không điều kiện cho mọi build configuration.
C. TargetFrameworks thay cho giá trị của DefineConstants.
D. RuntimeIdentifier chỉ định giá trị biểu tượng tiền xử lý.
Đáp án đúng: A

Câu 20. Một pipeline phát hành cần build với cấu hình Release thay vì mặc định. Lệnh nào thể hiện rõ cấu hình đó?
A. dotnet restore -c Release để sinh binary Release.
B. dotnet run -f Release để chọn cấu hình phát hành.
C. dotnet build -c Release để chọn configuration.
D. dotnet clean -p Release để biên dịch lại Release.
Đáp án đúng: C

Câu 21. Custom MSBuild target xử lý tệp đầu vào rất lớn nhưng luôn chạy lại kể cả khi đầu ra không đổi. Cơ chế nào hỗ trợ incremental build?
A. Chỉ đặt DependsOnTargets trỏ tới target mặc định.
B. Khai báo Inputs và Outputs phù hợp trên Target.
C. Chỉ đặt Condition=true cho mọi lần chạy target.
D. Chỉ thêm Message task để xem log của target.
Đáp án đúng: B

Câu 22. Sau khi restore thành công, CI muốn build mà không restore lại các dependency. Tùy chọn nào phù hợp?
A. dotnet build --no-restore khi assets đã sẵn sàng.
B. dotnet build --no-build để vẫn biên dịch source mới.
C. dotnet restore --no-build để sinh assembly mới.
D. dotnet test --no-restore để thay hoàn toàn bước build.
Đáp án đúng: A

Câu 23. Sau khi build, nhóm thấy assembly cuối trong bin còn project.assets.json nằm trong obj. Sự phân chia nào đúng?
A. bin chứa đồ thị NuGet, obj chứa file phát hành.
B. bin chứa output, obj chứa dữ liệu trung gian.
C. bin giữ source code, obj giữ duy nhất log runtime.
D. bin giữ lockfile, obj giữ chỉ file cấu hình CLI.
Đáp án đúng: B

Câu 24. Một lỗi build chỉ xuất hiện trên CI, nhóm cần ghi lại quá trình evaluate properties và execute targets để điều tra. Loại artifact nào hữu ích?
A. OpenAPI document phát sinh từ REST service.
B. runtimeconfig.dev.json của ứng dụng đang chạy.
C. NuGet cache dump thay cho mọi log của build.
D. MSBuild binary log tạo bằng tham số -bl.
Đáp án đúng: D

Câu 25. Ứng dụng CLI cần nhận đường dẫn tệp từ tham số dòng lệnh và báo lỗi khi thiếu. Đường truyền dữ liệu nào phù hợp?
A. Đọc mọi tham số từ AssemblyName đã biên dịch.
B. Đọc đường dẫn từ TargetFramework của project.
C. Đọc args từ entry point rồi xác thực tham số.
D. Đọc dòng lệnh từ NuGet.Config của máy build.
Đáp án đúng: C

Câu 26. Một CLI gặp input sai từ người dùng và cần tích hợp vào script tự động. Hành vi nào giúp script phát hiện thất bại?
A. In lỗi ra stdout rồi luôn kết thúc với mã 0.
B. Chỉ hiện MessageBox và chờ người dùng nhấn OK.
C. Chỉ ghi log nội bộ, không đổi mã thoát tiến trình.
D. Ghi lý do ra stderr và trả exit code khác 0.
Đáp án đúng: D

Câu 27. CLI cần await một lệnh I/O trong entry point và muốn trả mã kết thúc cho shell. Chữ ký Main nào phù hợp?
A. async Task<int> Main với giá trị trả về từ xử lý.
B. async void Main để runtime tự lấy exit code.
C. IAsyncEnumerable<int> Main với luồng mã trạng thái.
D. ValueTask<string> Main để shell đọc chuỗi kết quả.
Đáp án đúng: A

Câu 28. Một ứng dụng console cần DI, logging và cấu hình từ nhiều nguồn theo vòng đời thống nhất. Cơ chế nào có thể dùng?
A. MVC ControllerFactory mặc định của ASP.NET Core.
B. NuGet restore graph thay thế cho service container.
C. MSBuild target chạy thay mọi dịch vụ trong process.
D. Generic Host và đăng ký các hosted services cần thiết.
Đáp án đúng: D

Câu 29. Ứng dụng CLI dài hạn nhận Ctrl+C khi đang ghi dữ liệu và cần kết thúc có kiểm soát. Cách xử lý nào phù hợp?
A. Bỏ qua tín hiệu hủy đến khi hệ điều hành kill.
B. Chỉ thay Environment.ExitCode rồi tiếp tục ghi.
C. Tắt mọi ngoại lệ để tiến trình thoát ngay lập tức.
D. Truyền CancellationToken và giải phóng tài nguyên.
Đáp án đúng: D

Câu 30. Ứng dụng đọc cùng một khóa cấu hình từ JSON, biến môi trường và dòng lệnh. Quy tắc nào cần được kiểm tra để hiểu giá trị cuối?
A. Tất cả provider luôn cộng chuỗi các giá trị trùng.
B. File JSON luôn ưu tiên tuyệt đối dù thứ tự khác.
C. Provider được thêm sau có thể ghi đè giá trị trước.
D. Environment variables tự bỏ qua mọi khóa đã có.
Đáp án đúng: C

Câu 31. CLI nạp các cấu hình cấu trúc phức tạp và muốn phát hiện thiếu giá trị trước khi chạy nghiệp vụ. Cách nào phù hợp?
A. Chỉ kiểm tra chuỗi cấu hình ở lúc process thoát.
B. Chỉ đặt mặc định mọi trường thành null không báo.
C. Chỉ kiểm tra tên tệp có đuôi json là đủ.
D. Bind cấu hình vào options và validate khi startup.
Đáp án đúng: D

Câu 32. Developer muốn truyền tham số --input tới ứng dụng khi gọi dotnet run mà không để CLI dotnet nhận nhầm. Cú pháp nào phù hợp?
A. dotnet run -c --input path để chuyển mọi tham số.
B. dotnet restore --input path rồi mới chạy ứng dụng.
C. dotnet publish -- --input path để truyền lúc thực thi.
D. dotnet run -- --input path dùng dấu phân tách.
Đáp án đúng: D

Câu 33. Một solution có project unit test và project thư viện. Lệnh nào dùng để chạy các bài test đã đăng ký?
A. dotnet pack chạy test trước mỗi lần đóng gói.
B. dotnet publish thực thi test trong assembly chạy.
C. dotnet test gọi test runner trên test project.
D. dotnet restore tự chạy test nếu có framework.
Đáp án đúng: C

Câu 34. Unit test cần truy cập public API của class library trong cùng repository. Loại tham chiếu nào hợp lý cho test project?
A. ProjectReference tới project thư viện được kiểm thử.
B. Content Include tới thư mục obj của project thư viện.
C. ProjectReference trỏ tới file .sln thay cho thư viện.
D. RuntimeIdentifier trỏ tới tên assembly đang kiểm thử.
Đáp án đúng: A

Câu 35. CLI đọc tệp đi kèm bản phát hành nhưng script có thể chạy từ thư mục làm việc bất kỳ. Mốc đường dẫn nào phù hợp?
A. Directory.GetCurrentDirectory luôn là thư mục binary.
B. AppContext.BaseDirectory làm gốc cho tệp triển khai.
C. SolutionDir tự có ở mọi tiến trình đã publish.
D. MSBuildProjectDirectory tự được truyền vào runtime.
Đáp án đúng: B

Câu 36. Một thư viện mở FileStream cần chắc chắn handle được đóng ngay cả khi xử lý ném exception. Cách viết nào phù hợp?
A. Dùng using để gọi Dispose khi rời scope.
B. Chỉ trông chờ finalizer chạy ngay khi lỗi.
C. Chỉ đặt stream=null khi vào catch exception.
D. Chỉ gọi GC.Collect ngay sau khi kết thúc đọc.
Đáp án đúng: A

Câu 37. Một thành phần hỗ trợ IAsyncDisposable và giải phóng tài nguyên qua I/O bất đồng bộ. Cú pháp nào thích hợp?
A. using thông thường luôn await DisposeAsync ngầm.
B. await using để thực thi DisposeAsync khi rời scope.
C. try/finally không thể xử lý bất đồng bộ khi dispose.
D. GC.Collect là cơ chế duy nhất cho tài nguyên async.
Đáp án đúng: B

Câu 38. CLI giữ nhiều đối tượng .NET sống và gọi GC.Collect mỗi giây để bảo đảm giải phóng socket. Vấn đề cốt lõi nào cần nhận diện?
A. GC.Collect luôn đóng mọi socket ngay tức thời.
B. Dispose chỉ quản lý bộ nhớ managed không có I/O.
C. GC quản lý bộ nhớ managed, không thay cho Dispose.
D. Socket sẽ tự mất khi biến tham chiếu bị gán null.
Đáp án đúng: C

Câu 39. Một tác vụ tạo nhiều mảng byte lớn rồi bỏ ngay, khiến tần suất thu gom rác tăng. Cách giảm áp lực allocation nào có thể áp dụng?
A. Tăng số lần GC.Collect ở mọi vòng lặp xử lý.
B. Chuyển mọi mảng byte sang chuỗi string immutable.
C. Bật stack trace cho từng allocation ở production.
D. Tái sử dụng buffer phù hợp thay vì cấp phát liên tục.
Đáp án đúng: D

Câu 40. Một bộ xử lý gói tin dùng ArrayPool<byte>.Shared.Rent nhiều lần nhưng không bao giờ trả buffer sau khi xử lý. Việc nào cần sửa?
A. Return buffer khi xong trong đường kết thúc an toàn.
B. Gọi GC.Collect để tự trả bộ nhớ về ArrayPool.
C. Tạo pool mới cho mỗi request xử lý gói tin.
D. Chuyển toàn bộ buffer sang static readonly array.
Đáp án đúng: A

Câu 41. Một ứng dụng đăng ký event handler của đối tượng sống lâu vào đối tượng ngắn hạn, rồi đối tượng ngắn hạn vẫn bị giữ trong bộ nhớ. Cơ chế nào nên xem lại?
A. GC luôn tự loại mọi event handler sau mỗi callback.
B. Phải tăng kích thước stack khi dùng delegate C#.
C. Subscription có thể giữ tham chiếu, cần unsubscribe.
D. Chỉ cần đổi event thành property có cùng kiểu.
Đáp án đúng: C

Câu 42. Dịch vụ .NET có mức cấp phát và GC time tăng, nhóm muốn xem counters theo thời gian thực trước khi lấy dump. Công cụ nào phù hợp?
A. dotnet-dump để thay thế mọi metric thời gian thực.
B. dotnet pack để đo allocation của process.
C. NuGet verify để xem GC heap đang hoạt động.
D. dotnet-counters để quan sát số liệu runtime.
Đáp án đúng: D

Câu 43. Nhóm cần trace hoạt động runtime trong vài phút khi xuất hiện độ trễ hiếm, thay vì chỉ xem bộ đếm tổng hợp. Công cụ nào phù hợp?
A. dotnet-counters để xuất toàn bộ heap object.
B. dotnet-trace để thu các sự kiện theo thời gian.
C. dotnet clean để sinh timeline của thread.
D. dotnet restore để lưu stack trace lỗi runtime.
Đáp án đúng: B

Câu 44. Một tiến trình .NET dùng quá nhiều bộ nhớ nhưng không thể tái hiện ngay. Cần chụp và phân tích trạng thái heap ở thời điểm lỗi. Công cụ nào phù hợp?
A. dotnet-trace chỉ tạo gói NuGet kèm symbol.
B. dotnet publish để ghi lại mọi object đang sống.
C. dotnet-counters tự lưu toàn bộ graph object vào disk.
D. dotnet-dump để thu dump hỗ trợ phân tích heap.
Đáp án đúng: D

Câu 45. Máy đích có .NET runtime thích hợp và đội triển khai muốn gói ứng dụng nhỏ hơn mà không kèm runtime. Kiểu phát hành nào phù hợp?
A. Self-contained publish luôn dùng runtime máy đích.
B. Framework-dependent publish dựa vào runtime máy đích.
C. Native AOT publish luôn cần CLR cài riêng trên máy.
D. ReadyToRun chỉ sinh file mã nguồn không biên dịch.
Đáp án đúng: B

Câu 46. Ứng dụng console cần triển khai lên máy không cài sẵn .NET runtime. Lựa chọn publish nào phù hợp?
A. Framework-dependent không cần runtime máy đích.
B. dotnet pack thay thế toàn bộ file ứng dụng chạy.
C. Build Debug là đủ để gói luôn .NET runtime.
D. Self-contained để kèm runtime phù hợp nền tảng.
Đáp án đúng: D

Câu 47. Đội cần tạo file thực thi dùng native assets dành riêng cho Linux x64. Tham số publish nào thể hiện nền tảng đích?
A. Chọn TargetFramework net8.0-windows cho Linux.
B. Chọn OutputType Library và giữ RID mặc định.
C. Chỉ định RuntimeIdentifier là linux-x64.
D. Đặt AssemblyName thành linux-x64 để đổi ABI.
Đáp án đúng: C

Câu 48. Ứng dụng được publish single-file nhưng nhóm mặc định rằng nó là Native AOT và không có CLR. Điểm nào cần sửa?
A. Single-file luôn biên dịch toàn bộ C# sang mã native.
B. Single-file là cách đóng gói, không tự thành AOT.
C. Single-file tự loại mọi phần có reflection trong app.
D. Single-file luôn chạy khi không có runtime trên máy.
Đáp án đúng: B

Câu 49. Nhóm bật trimming để giảm kích thước nhưng một thư viện tìm kiểu qua reflection bị lỗi sau publish. Rủi ro nào cần kiểm tra?
A. Trimmer có thể xóa member được gọi động.
B. Trimmer chỉ xóa whitespace từ source C#.
C. Trimmer tự chuyển code reflection thành mã AOT.
D. Trimmer bảo toàn mọi member vì dùng reflection.
Đáp án đúng: A

Câu 50. Ứng dụng publish Native AOT có lỗi ở thư viện phụ thuộc dynamic code generation. Điều nào cần đánh giá sớm?
A. Chỉ độ dài tên class trong assembly .NET.
B. Chỉ dung lượng file .pdb tạo lúc build.
C. Khả năng tương thích AOT và các API động.
D. Chỉ số lượng unit test không dùng reflection.
Đáp án đúng: C

Câu 51. Nhóm muốn cải thiện thời gian startup bằng code được biên dịch trước, vẫn triển khai ứng dụng .NET bình thường. Tùy chọn nào liên quan?
A. TreatWarningsAsErrors tự tạo mã native.
B. GenerateDocumentationFile tăng tốc JIT runtime.
C. ReadyToRun biên dịch trước một phần mã IL.
D. IsPackable phát sinh ảnh thực thi tối ưu.
Đáp án đúng: C

Câu 52. Thư viện CLI gọi một DLL native dành cho Windows nhưng nhóm publish ứng dụng cho Linux. Kiểm tra nào quyết định khả năng chạy?
A. TargetFramework net8.0 đủ thay mọi DLL native.
B. Native dependency phải có binary phù hợp từng OS/ABI.
C. NuGet luôn tự biên dịch DLL Windows sang Linux.
D. MSBuild dùng Reference sẽ làm native binary đa OS.
Đáp án đúng: B
