Khi một dự án C# được biên dịch thành assembly .NET, bạn mô tả vai trò của mã IL, metadata và CLR trước khi phương thức đầu tiên được thực thi như thế nào?
Một developer thấy file DLL .NET không chứa trực tiếp mã máy của hệ điều hành đang chạy, bạn giải thích cách CLR nạp assembly và tạo mã thực thi phù hợp như thế nào?
Khi cùng một assembly C# chạy trên x64 và ARM64, bạn xác định phần công việc nào đã hoàn thành lúc build và phần nào phụ thuộc kiến trúc lúc runtime như thế nào?
Một nhóm muốn phân tích một lời gọi hàm C# thành các lệnh IL, bạn lựa chọn công cụ và cách đối chiếu với source, metadata và phương thức thực thi như thế nào?
Khi một generic method được gọi lần đầu với nhiều kiểu khác nhau, bạn phân tích khả năng chia sẻ mã JIT và các trường hợp cần mã chuyên biệt theo kiểu như thế nào?
Một ứng dụng khởi động chậm nhưng chạy nhanh sau vài giây, bạn phân biệt chi phí nạp assembly, JIT compilation, khởi tạo static và xử lý nghiệp vụ như thế nào?
Khi tiered compilation được bật, bạn giải thích mục tiêu của các tầng mã máy và vì sao benchmark lúc khởi động có thể khác lúc tải ổn định như thế nào?
Một hot method được gọi hàng triệu lần nhưng CPU vẫn cao, bạn điều tra tác động của tiered JIT, dynamic PGO và khả năng tối ưu dựa trên tần suất kiểu như thế nào?
Một nhóm so sánh tốc độ hai phiên bản code bằng vòng lặp rất ngắn, bạn xác định cách warm up, chống loại bỏ kết quả và cô lập tác động của JIT như thế nào?
Khi một lời gọi interface có nhiều implementation tại runtime, bạn phân tích các cơ hội và hạn chế của devirtualization hoặc inlining do JIT thực hiện như thế nào?
Một method ngắn được gọi nhiều lần và developer kỳ vọng luôn được inline, bạn xác định những điều kiện runtime và kích thước mã nào có thể ảnh hưởng quyết định của JIT như thế nào?
Một ứng dụng chuyển từ Debug sang Release và thời gian xử lý thay đổi mạnh, bạn phân biệt tối ưu compiler, JIT, debugger và cấu hình runtime bằng phép đo nào?
Khi dùng ReadyToRun để giảm thời gian khởi động, bạn giải thích quan hệ giữa mã đã biên dịch trước và phần JIT có thể vẫn thực hiện ở runtime như thế nào?
Một nhóm chuẩn bị phát hành Native AOT nhưng ứng dụng phụ thuộc vào reflection động và runtime code generation, bạn xác định những hành vi cần kiểm chứng trước khi chuyển đổi như thế nào?
Một thư viện dùng Expression.Compile để tạo delegate tại runtime, bạn phân tích đường thực thi và giới hạn trong môi trường không hỗ trợ dynamic code như thế nào?
Khi một tiến trình .NET chạy nhiều module dùng những version dependency khác nhau, bạn mô tả vai trò của AssemblyLoadContext và các ranh giới nạp assembly như thế nào?
Một plugin .NET được unload nhưng bộ nhớ của assembly không giảm, bạn truy tìm các reference còn giữ collectible AssemblyLoadContext như thế nào?
Một chương trình gọi reflection GetMethods nhiều lần trong hot path, bạn đánh giá cách cache metadata và so sánh với delegate được tạo sẵn như thế nào?
Một project dùng reflection để tìm kiểu theo tên và gặp MissingMethodException sau nâng cấp package, bạn phân biệt lỗi metadata, binding và nạp mã thực thi như thế nào?
Khi CLR gặp một kiểu có static constructor, bạn giải thích thời điểm khởi tạo kiểu và những giả định không nên dựa vào thứ tự truy cập ngẫu nhiên như thế nào?
Một class khai báo static field initializer nhưng không có static constructor tường minh, bạn phân tích tác động của beforefieldinit đối với thời điểm khởi tạo như thế nào?
Một generic class có static field, bạn dự đoán sự độc lập của field đó giữa các closed constructed types và thiết kế test như thế nào?
Một static constructor ném exception trong lúc khởi tạo, bạn mô tả cách lỗi ảnh hưởng những lần sử dụng kiểu về sau trong cùng ngữ cảnh thực thi như thế nào?
Một ứng dụng sử dụng module initializer để đăng ký handler nhưng có side effect làm khởi động chậm, bạn xác định phần trách nhiệm cần chuyển sang khởi tạo có chủ đích như thế nào?
Một developer cho rằng JIT biên dịch toàn bộ ứng dụng trong một lần khi tiến trình bắt đầu, bạn thiết kế phép đo để phân biệt lazy compilation và các thành phần precompiled như thế nào?
Một chương trình dùng generic constraints để gọi phương thức trên T mà không biết T là struct hay class, bạn phân tích IL và lựa chọn dispatch có thể ảnh hưởng boxing như thế nào?
Một lớp triển khai interface và được gọi qua interface reference, bạn xác định khi nào JIT có thể biết concrete type và khi nào phải dùng dispatch động như thế nào?
Một method chứa nhiều nhánh xử lý nhưng chỉ một nhánh được gọi thường xuyên, bạn đánh giá tác động của profile-guided optimizations và trade-off code size như thế nào?
Một nhóm muốn thay thế mọi method call bằng mã inline thủ công để tăng tốc, bạn chỉ ra cách kiểm chứng giả định và những tối ưu runtime có thể đã thực hiện như thế nào?
Một ứng dụng dùng P/Invoke để gọi thư viện native, bạn giải thích đường chuyển từ managed code sang unmanaged code và chi phí marshaling cần tính như thế nào?
Khi một lời gọi P/Invoke thất bại chỉ trên Linux ARM, bạn phân biệt lỗi kiến trúc thư viện native, calling convention và quá trình nạp assembly như thế nào?
Một nhóm muốn đo độ trễ tạo delegate từ method group so với gọi trực tiếp, bạn xác định cách tránh nhầm chi phí khởi tạo delegate với chi phí invoke như thế nào?
Một ứng dụng chạy được ở runtime mới nhưng assembly được build cho framework cũ, bạn giải thích vai trò của target framework, runtime compatibility và versioned API như thế nào?
Một phương thức C# dùng try/catch trong hot path nhưng hiếm khi throw, bạn đánh giá chi phí đi qua nhánh bình thường so với chi phí thực sự ném exception như thế nào?
Một service dùng exception để điều khiển luồng dữ liệu không hợp lệ hàng nghìn lần mỗi giây, bạn xác định bằng chứng về chi phí stack trace và phương án báo lỗi thông thường như thế nào?
Một nhóm quan sát cùng đoạn mã C# nhưng native assembly JIT khác nhau giữa hai phiên bản .NET, bạn thiết kế phép so sánh đúng với cấu hình tiering và CPU như thế nào?
Khi profiler cho thấy thời gian nằm ở runtime helpers thay vì method nghiệp vụ, bạn xác định cách truy từ stack mẫu về boxing, allocation hay generic dispatch như thế nào?
Một chương trình có nhiều async methods nhưng developer kỳ vọng await tương đương lời gọi đồng bộ không có overhead, bạn mô tả compiler-generated state machine và điều kiện suspend như thế nào?
Một async method hoàn tất đồng bộ rất thường xuyên, bạn đánh giá chi phí Task, state machine và lựa chọn ValueTask dựa trên hợp đồng sử dụng như thế nào?
Một thư viện trả ValueTask từ API công khai và consumer await hai lần, bạn giải thích giới hạn sử dụng của ValueTask tùy nguồn kết quả như thế nào?
Một iterator C# dùng yield return nhưng code khởi tạo lại nguồn dữ liệu mỗi lần foreach, bạn liên hệ state machine được compiler sinh với deferred execution như thế nào?
Khi một method generic sử dụng dynamic để gọi phép toán, bạn phân tích sự khác biệt giữa binding của dynamic và overload resolution tại compile time như thế nào?
Một ứng dụng dùng mã unsafe để bỏ bounds checking trên mảng, bạn đánh giá điều kiện runtime vốn đã loại bỏ kiểm tra biên và cách chứng minh lợi ích an toàn như thế nào?
Một developer cho rằng mọi biến kiểu struct đều nằm trên stack, bạn giải thích vì sao vị trí lưu giá trị phụ thuộc ngữ cảnh, trường của object và quyết định tối ưu như thế nào?
Một class có field kiểu struct lớn, bạn mô tả dữ liệu struct được lưu như một phần của instance class và những hệ quả đối với locality như thế nào?
Một mảng chứa một triệu struct có các trường số, bạn so sánh bố trí dữ liệu và số lần cấp phát với mảng chứa một triệu class instances như thế nào?
Một lớp chứa một field object tham chiếu tới string, bạn phân biệt dữ liệu được giữ trong field tham chiếu và object string nằm trong managed heap như thế nào?
Một biến local kiểu reference trỏ tới object heap, bạn phân tích sự khác nhau giữa lifetime của biến local và lifetime của object theo GC roots như thế nào?
Một ứng dụng có nhiều class rất nhỏ được cấp phát riêng lẻ, bạn đánh giá overhead của object header, alignment và chi phí thu gom theo profiling như thế nào?
Khi một object class có nhiều field cùng kiểu nhưng được khai báo theo thứ tự khác, bạn giải thích vì sao không nên giả định layout managed chính xác từ thứ tự source như thế nào?
Một struct dùng StructLayout.Sequential để tương tác native API, bạn xác định vai trò alignment, packing và loại field trong việc tính kích thước như thế nào?
Một struct khai báo StructLayout.Explicit và các FieldOffset chồng lấn, bạn đánh giá rủi ro type safety và tương thích marshaling khi có reference fields như thế nào?
Một developer dùng Marshal.SizeOf để suy ra kích thước managed object trên heap, bạn giải thích vì sao kích thước marshaled representation không luôn tương đương như thế nào?
Một chương trình đọc byte từ thiết bị và ép thẳng sang struct, bạn xác định yêu cầu endianness, alignment, padding và layout trước khi dùng dữ liệu như thế nào?
Một API truyền struct chứa bool và char qua P/Invoke, bạn phân tích vì sao kích thước biểu diễn unmanaged có thể khác các giả định từ C# như thế nào?
Một nhóm chuyển một class DTO sang struct để giảm allocations, bạn cân nhắc chi phí sao chép, kích thước object và semantics của reference identity như thế nào?
Một ứng dụng chứa struct rất lớn trong List<T> và thường đọc phần tử theo giá trị, bạn xác định nơi phát sinh bản sao và lựa chọn API giảm copying như thế nào?
Một struct chỉ có vài field bất biến được dùng làm key dictionary, bạn so sánh record struct, readonly struct và equality semantics theo yêu cầu nào?
Một struct không ghi đè Equals hoặc GetHashCode được dùng trong HashSet hàng triệu lần, bạn đo chi phí so sánh và cân nhắc cách xây equality chuyên biệt như thế nào?
Một ứng dụng dùng struct mutable làm key rồi sửa key sau khi thêm vào Dictionary, bạn giải thích vấn đề equality/hash contract và cách tránh thiết kế không ổn định như thế nào?
Một class trả struct qua property và caller sửa một field của giá trị nhận được, bạn giải thích semantics trả bản sao và cách tổ chức mutation hợp lệ như thế nào?
Một phương thức nhận struct bằng value rồi sửa dữ liệu, bạn xác định vì sao object của caller không đổi và khi nào nên dùng ref parameter như thế nào?
Một array access trả element có thể ghi trực tiếp còn List<T> indexer trả value, bạn phân tích khác biệt của API khi làm việc với mutable struct như thế nào?
Một ứng dụng cần lưu giá trị decimal với số lượng lớn trong mảng, bạn so sánh chi phí locality và sao chép so với object wrapper chứa decimal như thế nào?
Một trường nullable value type được kiểm tra HasValue rồi truy cập Value, bạn giải thích representation và những rủi ro khi dùng giá trị không có như thế nào?
Một chương trình phân biệt nullable value type với nullable reference annotations, bạn giải thích phần nào ảnh hưởng runtime representation và phần nào là kiểm tra tĩnh như thế nào?
Một class có field array và mỗi element là reference, bạn xác định số object liên quan, chi phí cấp phát và khả năng chia sẻ object giữa các phần tử như thế nào?
Một chuỗi được nối bằng toán tử + trong vòng lặp dài, bạn phân tích string immutability và allocation pattern trước khi chuyển sang StringBuilder như thế nào?
Một chương trình sử dụng string interning để giảm trùng dữ liệu nhưng tập chuỗi người dùng rất lớn và thay đổi liên tục, bạn đánh giá rủi ro giữ bộ nhớ và phạm vi áp dụng như thế nào?
Một method trả về substring liên tục khi parse log, bạn đo chi phí tạo chuỗi mới và lựa chọn biểu diễn view không sở hữu dữ liệu như thế nào?
Một nhóm dùng closure capture object lớn trong một delegate giữ lâu, bạn xác định các GC roots và khả năng giữ cả object graph ngoài ý muốn như thế nào?
Một method khai báo lambda capture biến local trong vòng lặp và được gọi rất thường xuyên, bạn phân tích khi nào compiler tạo closure object và chi phí allocation như thế nào?
Một ứng dụng dùng delegate multicast gắn event nhưng quên unsubscribe, bạn phân tích quan hệ tham chiếu giữa publisher và subscriber khiến GC không giải phóng như thế nào?
Một class có finalizer giữ tài nguyên native nhưng đồng thời chứa nhiều managed references, bạn phân tích tác động của finalization lên lifetime và thu gom như thế nào?
Một chương trình cần xử lý giá trị immutable lớn mà vẫn thường cập nhật một vài trường, bạn đánh giá trade-off của copy toàn bộ struct so với reference-based representation như thế nào?
Một ứng dụng dùng object pool cho loại chứa state mutable nhưng quên reset, bạn phân tích rủi ro chia sẻ dữ liệu cũ và quy tắc đưa object về pool như thế nào?
Một profiler thấy nhiều object cùng kích thước nhưng không rõ nguồn cấp phát, bạn tổ chức phép đo allocation stack và loại object theo type như thế nào?
Một phương thức nhận object rồi kiểm tra is int trước khi dùng, bạn giải thích khi nào boxing xảy ra ở call site và khi nào unboxing xảy ra trong method như thế nào?
Một struct triển khai interface và được lưu vào biến có kiểu interface, bạn phân tích boxing và lifetime của bản sao boxed như thế nào?
Một ứng dụng gọi phương thức interface trên generic parameter T có constraint phù hợp, bạn đánh giá cơ chế constrained dispatch giúp tránh boxing trong trường hợp nào như thế nào?
Một đoạn code chuyển int sang object rồi ép lại về int, bạn mô tả quá trình boxing/unboxing và vì sao ép kiểu số khác trực tiếp từ box không hợp lệ như thế nào?
Một nhóm dùng ArrayList cho dữ liệu số nguyên và so với List<int>, bạn phân tích số lần boxing, cast và chi phí cấp phát như thế nào?
Một API nhận params object[] và được gọi nhiều lần với các giá trị kiểu struct, bạn đánh giá allocation của mảng tham số và boxing phần tử như thế nào?
Một hệ thống ghi log với structured logging nhưng vô tình chuyển mọi giá trị sang object trước khi ghi, bạn thiết kế benchmark để tìm boxing từ đường đi log như thế nào?
Một enum được truyền qua API nhận object và được lưu vào dictionary, bạn phân tích các điểm boxing có thể xảy ra và lựa chọn generic API như thế nào?
Một generic collection có comparer không phù hợp làm phát sinh boxing khi so sánh value types, bạn đánh giá vai trò của EqualityComparer<T>.Default như thế nào?
Một struct dùng override ToString nhưng bị đưa vào API format nhận object, bạn phân biệt boxing ở argument conversion với thao tác format nội bộ như thế nào?
Một struct không override Equals và được so sánh qua phương thức nhận object, bạn phân tích khả năng boxing và cách chọn IEquatable<T> cho hot path như thế nào?
Một ứng dụng dùng foreach qua non-generic IEnumerable trên collection struct, bạn xác định khi nào phần tử được boxing và khi nào generic enumerator tránh được như thế nào?
Một developer dùng dynamic để thực hiện phép toán trên value types và thấy allocation tăng, bạn phân tích các điểm chuyển đổi kiểu và runtime binder cần kiểm chứng như thế nào?
Một chương trình cần truyền struct lớn qua nhiều hàm, bạn so sánh pass-by-value, in và ref theo số bản sao, quyền sửa và giới hạn API như thế nào?
Một readonly struct có nhiều field được truyền bằng in tới thuật toán, bạn đánh giá khi nào compiler có thể tránh copy và khi nào vẫn có defensive copy như thế nào?
Một struct mutable được truyền bằng in rồi gọi property không được đánh dấu readonly, bạn phân tích nguy cơ defensive copy và cách cải thiện declaration như thế nào?
Một method readonly trong struct được gọi qua in parameter, bạn giải thích cách biểu đạt cam kết không sửa state và tác động tới bản sao phòng vệ như thế nào?
Một API nhận in đối tượng struct rất nhỏ trong hot path, bạn đo rủi ro gián tiếp hóa truy cập so với pass-by-value trước khi quyết định tối ưu như thế nào?
Một hàm xử lý nhiều phần tử cần trả về tham chiếu tới một item trong mảng, bạn giải thích cách dùng ref return và hợp đồng lifetime của backing array như thế nào?
Một caller nhận ref local từ ref-returning method rồi ghi giá trị mới, bạn xác định ranh giới mutation của nguồn dữ liệu và cách kiểm soát public API như thế nào?
Một ref readonly return được cung cấp để tránh copy struct lớn nhưng không cho caller sửa, bạn thiết kế signature và tình huống dùng phù hợp như thế nào?
Một API xuất ref tới field của object, bạn đánh giá các giới hạn truy cập, concurrent mutations và tác động tới encapsulation như thế nào?
Một struct có field readonly được truy cập qua defensive copy nhiều lần, bạn xác định cách đo chi phí và xem xét chuyển thành readonly struct như thế nào?
Một phương thức nhận out parameter nhưng caller không thể đọc giá trị trước khi method gán, bạn phân biệt out với ref về yêu cầu definite assignment như thế nào?
Một method cần swap hai biến kiểu struct lớn bằng ref, bạn xác định điểm cho phép truyền biến nào và cách tránh aliasing bất ngờ khi cả hai tham số trỏ cùng nơi như thế nào?
Một API lấy ref tới element của Dictionary bằng CollectionsMarshal.GetValueRefOrAddDefault, bạn đánh giá rủi ro khi dictionary bị thay đổi cấu trúc trong lúc ref còn được dùng như thế nào?
Một chương trình dùng CollectionsMarshal.AsSpan trên List<T> để cập nhật element trực tiếp, bạn giải thích nguy cơ khi List thay đổi Count hoặc Capacity làm span mất hiệu lực như thế nào?
Một struct được copy vào local bằng var rồi sửa local, nhưng developer mong thay đổi phần tử của array nguồn, bạn phân tích value semantics và ref local thay thế như thế nào?
Một library trả ref tới element trong memory pool và caller giữ lâu sau khi buffer được trả pool, bạn xác định lifetime contract cần cấm điều gì như thế nào?
Một object C# quản lý dữ liệu nhị phân qua struct và reference fields, bạn đánh giá liệu loại đó có thể được biểu diễn liên tục như unmanaged T trong bộ nhớ như thế nào?
Một generic method có constraint unmanaged và định làm việc trực tiếp trên byte representation, bạn phân biệt unmanaged với blittable khi tương tác native như thế nào?
Một method nhận struct có field reference nhưng developer dùng sizeof trong unsafe context, bạn đánh giá các giới hạn loại dữ liệu và cách tính kích thước cho đúng như thế nào?
Một chương trình truyền dữ liệu native qua fixed buffer với con trỏ, bạn xác định phạm vi pinning và rủi ro escape khỏi fixed statement như thế nào?
Một ứng dụng bị lỗi khi chuyển từ x64 sang ARM64 do giả định IntPtr luôn dài tám byte, bạn xác định cách đọc kích thước pointer theo process architecture như thế nào?
Một service dành phần lớn CPU cho allocation và GC, bạn mô tả sự khác nhau giữa tạo object managed và thực sự thu gom object khi nó không còn reachable như thế nào?
Khi GC phân loại object theo generations, bạn giải thích lý do thiết kế generational collection và tác động của object sống lâu qua nhiều đợt GC như thế nào?
Một batch tạo hàng triệu object tạm thời nhưng tổng lượng retained heap vẫn nhỏ, bạn phân biệt allocation throughput, gen0 frequency và memory leak như thế nào?
Một dịch vụ giữ cache lớn trong static dictionary và bộ nhớ không giảm sau mỗi request, bạn xác định các GC roots giữ object và chính sách eviction như thế nào?
Một object đã không còn được dùng theo logic nhưng vẫn được tham chiếu bởi một singleton, bạn giải thích vì sao GC không thể giải phóng nó như thế nào?
Một ứng dụng có event publisher sống lâu và các subscriber ngắn hạn, bạn xây quy trình chẩn đoán reference chain trong heap dump như thế nào?
Một nhóm gọi GC.Collect sau mỗi request để tránh thiếu bộ nhớ, bạn phân tích chi phí pause và vì sao ép full collection thường không giải quyết root retention như thế nào?
Một service bị pause dài không thường xuyên, bạn phân biệt thời gian chạy GC, suspension của managed threads và các yếu tố gây pause khác như thế nào?
Một chương trình cấu hình Server GC trên máy chủ nhiều CPU nhưng chạy trong container giới hạn tài nguyên, bạn xác định các chỉ số cần đo để chọn GC mode như thế nào?
Một ứng dụng desktop cần độ trễ tương tác thấp trong khi xử lý dữ liệu nền, bạn đánh giá chế độ GC, allocation rate và tác động đến frame latency như thế nào?
Một ứng dụng tạo nhiều mảng byte lớn liên tục, bạn giải thích vai trò của Large Object Heap và nguyên nhân fragmentation có thể tăng như thế nào?
Một nhóm dùng ArrayPool<byte> để tránh cấp phát mảng lớn, bạn xác định quy tắc Rent/Return và rủi ro giữ dữ liệu nhạy cảm trong buffer tái sử dụng như thế nào?
Một tác vụ giữ buffer đã thuê từ ArrayPool cho callback bất đồng bộ, nhưng buffer bị Return trước khi callback hoàn tất, bạn phân tích lỗi ownership và cách đảm bảo thời điểm trả như thế nào?
Một API nhận Memory<byte> từ buffer pool và trả kết quả xử lý sau, bạn xác định ai sở hữu bộ nhớ và khi nào consumer được phép giữ slice như thế nào?
Một chương trình dùng weak reference để cache object, bạn phân biệt khả năng truy cập đối tượng tạm thời với cam kết giữ nó sống đến lúc sử dụng như thế nào?
Một ứng dụng dùng ConditionalWeakTable để gắn metadata với key object, bạn giải thích mục tiêu lifetime và cách kiểm tra key không bị giữ sống chỉ vì metadata như thế nào?
Một object có finalizer để giải phóng socket nhưng người dùng giả định destructor sẽ chạy ngay khi hết scope, bạn phân biệt finalization với IDisposable và scope-based cleanup như thế nào?
Một lớp giữ file handle qua SafeHandle và implement IDisposable, bạn thiết kế thứ tự cleanup an toàn trong cả nhánh Dispose rõ ràng và nhánh cuối cùng do runtime thu gom như thế nào?
Một service quản lý kết nối native nhưng finalizer có thể chạy sau khi tiến trình đang tắt, bạn xác định giới hạn phụ thuộc vào thứ tự finalization như thế nào?
Một object có finalizer và đã gọi Dispose thành công, bạn giải thích mục đích của GC.SuppressFinalize và điều kiện cần dùng nó như thế nào?
Một class có Dispose gọi lại nhiều lần từ nhiều nơi, bạn thiết kế tính idempotent và bảo vệ khỏi dùng resource đã giải phóng như thế nào?
Một async resource cần thực hiện I/O trong quá trình đóng, bạn đánh giá khi nào chọn IAsyncDisposable và cách sử dụng await using như thế nào?
Một application server giữ stream lâu nhưng không Dispose trong một nhánh exception, bạn tổ chức using/try-finally để giải phóng tài nguyên không chờ GC như thế nào?
Một chương trình dùng MemoryStream trong loop nhưng không Dispose, bạn phân biệt chi phí managed buffer retention và việc giải phóng tài nguyên native theo loại stream như thế nào?
Một dịch vụ liên tục tạo mảng và chuỗi rồi đẩy vào queue không có người tiêu thụ, bạn phân biệt leak do logical backlog với GC không hoạt động như thế nào?
Một object lớn vừa được giải phóng reference nhưng số đo RSS không giảm ngay, bạn giải thích khác biệt giữa retained managed heap, committed memory và memory trả hệ điều hành như thế nào?
Một ứng dụng có MemoryCache được giới hạn theo thời gian nhưng không giới hạn kích thước, bạn đo retained bytes và thiết kế chính sách size limit như thế nào?
Một hệ thống tạo nhiều pinned objects trong thời gian dài, bạn phân tích tác động lên GC compaction và vì sao nên giới hạn thời gian pin như thế nào?
Một dịch vụ dùng GCHandleType.Pinned để giữ buffer cho native code, bạn xác định thời điểm Free và nguy cơ khi native callback đến sau như thế nào?
Một object chứa địa chỉ managed buffer được truyền tới C library chạy nền sau khi fixed block kết thúc, bạn thiết kế lifetime và pinning phù hợp như thế nào?
Một ứng dụng cần nhiều buffer pinned lâu dài, bạn đánh giá mục tiêu của Pinned Object Heap và các ràng buộc so với pin tùy tiện trên heap như thế nào?
Một nhóm dùng GC.TryStartNoGCRegion để tối ưu giai đoạn nhạy trễ, bạn xác định điều kiện ngân sách cấp phát và cách xử lý khi giả định không GC không giữ được như thế nào?
Một service thỉnh thoảng có full GC khi memory load cao, bạn đánh giá tỷ lệ promotion, retained heap và giới hạn bộ nhớ process bằng những metrics nào?
Một chương trình dùng nhiều finalizable objects và throughput giảm, bạn phân tích vì sao finalization có thể kéo dài lifetime và tạo áp lực thu gom như thế nào?
Một ứng dụng có GC root là ThreadStatic field tồn tại lâu theo worker thread, bạn xác định tác động của thread pool và chiến lược xóa tham chiếu như thế nào?
Một thư viện sử dụng AsyncLocal để giữ context request nhưng vô tình giữ graph lớn qua nhiều task, bạn xác định nơi lưu context và cách tránh retention như thế nào?
Một ứng dụng tạo nhiều task chờ vô hạn và closure của task giữ buffer lớn, bạn phân tích đường giữ object và cách thiết kế cancellation/timeout như thế nào?
Một chương trình dùng timer đăng ký callback capture service đã ngừng dùng, bạn xác định cơ chế Dispose timer và chuỗi GC roots như thế nào?
Một hệ thống kết nối native dùng callback giữ GCHandle tới managed delegate, bạn xác định cách chống delegate bị thu gom sớm và cách giải phóng handle như thế nào?
Một ứng dụng có nhiều mảng ở LOH nhưng chỉ dùng một phần nhỏ dữ liệu, bạn đánh giá phân vùng kích thước buffer và chiến lược pooling như thế nào?
Một nhóm cố di chuyển object giữa generations bằng cách gán null liên tục, bạn giải thích vì sao generation promotion không được điều khiển trực tiếp bởi code theo cách đó như thế nào?
Một dịch vụ giữ object trong stack local lâu hơn cần thiết do method xử lý dài, bạn xác định ảnh hưởng của JIT liveness và cách đo thực tế bằng GC dump như thế nào?
Một ứng dụng cần đo allocation của một request riêng nhưng hệ thống chạy nhiều thread, bạn phân biệt metrics theo thread với metrics toàn tiến trình như thế nào?
Một bộ benchmark chỉ nhìn GC.CollectionCount rồi kết luận không có allocation, bạn bổ sung chỉ số allocated bytes và retained heap để phân tích như thế nào?
Một ứng dụng có total allocations tăng sau refactor nhưng gen2 heap giữ nguyên, bạn đánh giá tác động đến CPU và latency thay vì chỉ nhìn retained memory như thế nào?
Một chương trình có finalizer dùng để ghi log và ném exception khi hệ thống logging đã đóng, bạn thiết kế cleanup an toàn tránh gây bất ổn tiến trình như thế nào?
Một service cần chống leak qua native memory không được GC theo dõi trực tiếp, bạn xác định cách ghi nhận pressure và quản lý Dispose của unmanaged allocations như thế nào?
Một nhóm nhận thấy nhiều thread tranh chấp trong quá trình cấp phát, bạn phân biệt vấn đề allocator, GC pauses và locking nghiệp vụ qua trace như thế nào?
Một ứng dụng có static caches giữa các lần chạy test trong cùng process, khiến test sau giữ dữ liệu và memory tăng, bạn thiết kế reset hooks và test isolation như thế nào?
Một developer dùng Span<byte> để xử lý gói dữ liệu nhưng cho rằng span sở hữu buffer, bạn giải thích sự khác nhau giữa view, backing storage và hợp đồng lifetime như thế nào?
Một parser tạo ReadOnlySpan<char> từ string rồi lấy Slice, bạn xác định vì sao slice không tạo chuỗi mới và khi nào cần sao chép để lưu lâu dài như thế nào?
Một API nhận Span<T> để sửa trực tiếp các phần tử và caller truyền array, bạn xác định thay đổi nào phản ánh về mảng nguồn và cách diễn đạt quyền mutation như thế nào?
Một method cần chỉ đọc dữ liệu nhị phân từ cả stack buffer và array, bạn so sánh Span<byte> với ReadOnlySpan<byte> theo contract và nguồn đầu vào như thế nào?
Một hàm trả Span<byte> trỏ vào vùng stackalloc được tạo bên trong hàm, bạn xác định lý do ref-safety rules phải ngăn slice đó thoát khỏi scope như thế nào?
Một developer muốn lưu Span<T> vào field của class để dùng sau, bạn giải thích ràng buộc byref-like type và lựa chọn Memory<T> hoặc buffer ownership như thế nào?
Một thư viện cần giữ bộ nhớ qua await, bạn phân biệt khả năng sử dụng Span<T> trong đoạn không vượt qua suspension point với Memory<T> cho trạng thái lưu lâu như thế nào?
Một asynchronous API nhận ReadOnlyMemory<byte> rồi ghi dữ liệu sau khi await, bạn xác định hợp đồng caller phải giữ backing buffer không bị tái sử dụng trong bao lâu như thế nào?
Một chương trình dùng Memory<T>.Span để lấy view ngắn hạn, bạn tổ chức thời điểm truy cập để không giữ Span qua những điểm bất đồng bộ không hợp lệ như thế nào?
Một API có nhiều overload byte[], Span<byte> và ReadOnlySpan<byte>, bạn thiết kế tập overload đáp ứng tính tiện dụng mà tránh copy hoặc ambiguity như thế nào?
Một parser xử lý dòng ASCII từ buffer mạng bằng Slice nhưng nhầm end index với length, bạn thiết kế phép thử biên và điều kiện kiểm tra phạm vi như thế nào?
Một chương trình dùng stackalloc cho buffer kích thước phụ thuộc dữ liệu người dùng, bạn phân tích nguy cơ stack exhaustion và tiêu chí chuyển sang pool hoặc heap như thế nào?
Một method dùng stackalloc nhỏ để format dữ liệu rồi fallback sang ArrayPool khi không đủ, bạn xác định quy tắc giới hạn kích thước và dọn buffer ở mọi nhánh như thế nào?
Một thư viện dùng MemoryMarshal.Cast<byte,int> để xử lý dữ liệu nhị phân, bạn đánh giá alignment, endianness và độ dài byte trước khi diễn giải như thế nào?
Một protocol reader cần đọc số nguyên theo big-endian từ ReadOnlySpan<byte>, bạn xác định vì sao nên dùng BinaryPrimitives thay vì giả định thứ tự byte của CPU như thế nào?
Một chương trình dùng MemoryMarshal.AsBytes trên Span<T> nhưng T chứa reference fields, bạn xác định các hạn chế về kiểu và cách giữ type safety như thế nào?
Một API chuyển một object thành ref byte để serialize trực tiếp bộ nhớ managed, bạn phân tích padding, layout và dữ liệu không được bảo đảm ổn định như thế nào?
Một thư viện muốn viết serializer zero-copy với Span<T>, bạn phân biệt việc tránh intermediate allocations với nhu cầu copy khi kết quả phải sở hữu dữ liệu lâu dài như thế nào?
Một parser CSV tạo substrings cho từng field và allocation tăng, bạn thiết kế đọc bằng ReadOnlySpan<char> nhưng xử lý trường chứa escape và quoted delimiters như thế nào?
Một hệ thống xử lý UTF-8 từ socket, bạn đánh giá lợi ích của thao tác trên bytes với spans so với chuyển sớm thành string như thế nào?
Một công cụ parse number từ ReadOnlySpan<char> bằng TryParse, bạn so sánh chi phí với Substring rồi Parse và cách đo kết quả trong benchmark như thế nào?
Một thư viện trả ReadOnlyMemory<char> trỏ vào buffer tạm vừa được trả ArrayPool, bạn phân tích vì sao kiểu dữ liệu hợp lệ về mặt C# vẫn có thể vi phạm lifetime contract như thế nào?
Một class lưu Memory<byte> của caller nhưng caller tiếp tục sửa array, bạn xác định quy tắc aliasing và cần copy ở boundary nào như thế nào?
Một vùng Memory<byte> được chia thành nhiều slices cho các task chạy song song, bạn đánh giá điều kiện an toàn khi các slices chồng lấn và cùng được ghi như thế nào?
Một API dùng IMemoryOwner<byte> từ MemoryPool nhưng một consumer quên Dispose owner, bạn phân tích ownership và cách buộc giải phóng bằng scope như thế nào?
Một consumer gọi Dispose trên IMemoryOwner trước khi phần dữ liệu được gửi hết ra mạng, bạn xác định trách nhiệm của caller và tín hiệu completion thích hợp như thế nào?
Một custom MemoryManager<T> cung cấp Memory<T> trỏ tới vùng native, bạn xác định hợp đồng Pin, Unpin, Dispose và giới hạn truy cập sau release như thế nào?
Một service dùng ReadOnlySequence<byte> để xử lý gói dữ liệu phân đoạn, bạn giải thích vì sao không thể luôn giả định dữ liệu nằm trong một Span liên tục như thế nào?
Một parser dùng SequenceReader<byte> trên ReadOnlySequence nhiều segment, bạn tổ chức xử lý delimiter cắt qua biên segment mà không gom toàn bộ dữ liệu như thế nào?
Một API có khả năng trả ArraySegment<byte> hoặc Memory<byte>, bạn so sánh API surface, vùng nhớ hỗ trợ và khả năng truyền sang asynchronous code như thế nào?
Một hàm trả ref tới phần tử trong array nhưng array có thể bị thay bằng instance khác, bạn xác định lifetime của ref và các thao tác quản lý buffer không an toàn như thế nào?
Một C# library khai báo ref struct chứa Span<byte>, bạn giải thích giới hạn lưu trữ trên managed heap và thiết kế API để không làm span escape như thế nào?
Một method truyền ref struct qua interface hoặc generic API, bạn xác định sự phụ thuộc của quy tắc ngôn ngữ theo phiên bản C# và cách bảo toàn ref safety như thế nào?
Một consumer muốn dùng ref struct qua lambda capture, bạn phân tích những giới hạn của closure trên heap và các cách tổ chức hàm xử lý thay thế như thế nào?
Một hàm generic cần tránh sao chép struct lớn nhưng không nên cho phép sửa đối số, bạn đánh giá in T, readonly ref và cách khai báo constrained API như thế nào?
Một ref local được lấy từ collection rồi sử dụng sau khi collection thay đổi capacity, bạn xác định điều kiện invalidation và test phát hiện lỗi như thế nào?
Một API public cung cấp ref return để tránh copy nhưng caller có thể sửa dữ liệu phá invariant, bạn thiết kế phiên bản readonly và ranh giới dữ liệu nào như thế nào?
Một class xử lý packet có buffer thuộc ArrayPool và expose Span để caller ghi, bạn xác định ai chịu trách nhiệm Return và cách ngăn dùng span khi object đã Dispose như thế nào?
Một chương trình dùng Unsafe.Add để đi qua buffer và bỏ checks, bạn thiết kế bằng chứng an toàn bounds và benchmark trước khi chấp nhận unsafe code như thế nào?
Một thư viện trộn unsafe pointers với GC-managed arrays và nhận pointer một lần để dùng lâu dài, bạn xác định lựa chọn pin, copy sang native memory hoặc API callback đồng bộ như thế nào?
Một team tối ưu bằng cách đổi mọi method nhận byte[] sang Span<byte> nhưng ứng dụng cần lưu input cho retry, bạn phân biệt API xử lý đồng bộ với API cần ownership bền vững như thế nào?
Một bộ xử lý đa luồng trả buffer thuê vào pool khi vẫn còn ref tới element trong task khác, bạn phân tích nguy cơ dữ liệu bị ghi đè và cách đồng bộ lifetime như thế nào?
Một ứng dụng có dữ liệu nhạy cảm được xử lý bằng pooled byte buffers, bạn xác định chính sách xóa buffer, thời điểm Return và giới hạn không bảo đảm của clearArray như thế nào?
Một chương trình cần giữ sự nhất quán khi đọc nhiều field qua ref tới struct shared, bạn phân tích vì sao ref không tự bảo đảm atomicity hoặc thread safety như thế nào?
Một thư viện sử dụng Volatile.Read trên một reference để đồng bộ giữa các thread, bạn phân biệt visibility, ordering và bảo vệ các dữ liệu mutable được trỏ tới như thế nào?
Một ứng dụng bị race khi dùng Interlocked để thay reference đến object nhưng các trường object vẫn được sửa song song, bạn xác định ranh giới an toàn của atomic reference replacement như thế nào?
Một benchmark cho thấy Span parsing nhanh hơn Substring parsing trên file nhỏ, bạn thiết kế phép đo với input đa dạng, tỷ lệ lỗi và kích thước lớn để tránh kết luận thiên lệch như thế nào?
Một bộ xử lý chuỗi dùng ReadOnlySpan<char> nhưng làm dữ liệu bị đọc sau khi nguồn string không còn được tham chiếu ở tầng gọi, bạn phân tích cơ chế giữ object sống của managed byref và quy tắc scope như thế nào?
Một runtime profiler cho thấy thời gian ở JIT helpers liên quan tới array allocation, bạn xác định nguồn tạo buffer từ LINQ, parsing và serialization trong call stacks như thế nào?
Một nhóm dùng BenchmarkDotNet để so sánh truyền struct bằng value và in, bạn cấu hình input size, runtime, tiering và kiểm tra code generation như thế nào?
Một developer đo allocation bằng GC.GetAllocatedBytesForCurrentThread nhưng method chạy qua nhiều task, bạn xác định giới hạn số đo theo thread và lựa chọn kiểm tra phù hợp như thế nào?
Một ứng dụng có CPU time tăng nhưng memory usage không tăng sau refactor, bạn kết hợp traces, GC metrics và allocation profiles để tìm nguyên nhân như thế nào?
Một service có độ trễ p99 tăng sau khi chuyển class sang struct, bạn kiểm tra defensive copies, array layout và cache locality qua phép đo nào?
Một bản build có JIT khác giữa môi trường local và production, bạn thu thập phiên bản runtime, CPU architecture và các cấu hình tiered compilation nào để tái hiện như thế nào?
Một ứng dụng bị GC pressure trong bước serialize API response, bạn thiết kế cách đo allocations theo request và đánh giá reuse buffers hoặc streaming như thế nào?
Một nhóm chỉ dựa vào tổng lượng bộ nhớ của process để kết luận leak managed heap, bạn phân tách managed heap, native allocations, stack và memory-mapped regions như thế nào?
Một tiến trình có Gen2 collections tăng sau khi bổ sung cache, bạn kiểm tra object survival, promotion và giới hạn cache bằng metric nào?
Một microbenchmark ghi nhận tốc độ rất cao nhưng JIT đã tối ưu bỏ toàn bộ phép tính, bạn thiết kế cách tiêu thụ kết quả để phép đo còn ý nghĩa như thế nào?
Một vòng benchmark luôn chạy trên dữ liệu đầu vào giống nhau, bạn đánh giá tác động của branch prediction, CPU cache và PGO đến kết quả như thế nào?
Một thư viện dùng custom pooling và benchmark nhanh hơn ở máy phát triển, bạn xác định cách đo contention và fragmentation khi nhiều thread cùng sử dụng như thế nào?
Một API tối ưu tốc độ bằng unsafe code nhưng chưa có unit test về buffer rỗng hoặc cắt sát ranh giới, bạn thiết kế bộ test bounds, fuzzing và sanitization như thế nào?
Một service chạy trên container ít RAM cần giới hạn cấp phát trong một request, bạn thiết kế budget cho pooled buffers, buffer growth và fallback khi nguồn dữ liệu quá lớn như thế nào?
Một ứng dụng phản hồi chậm ngẫu nhiên và nhóm cho rằng GC là nguyên nhân, bạn dùng dotnet-counters, dotnet-trace hoặc công cụ phù hợp để đối chiếu timestamp như thế nào?
Một ứng dụng giữ nhiều đối tượng sau khi logout nhưng heap dump không chỉ rõ ai đang giữ, bạn phân tích đường đi từ GC roots và listener hoặc closure như thế nào?
Một chương trình dùng rất nhiều object finalizable có native handle, bạn thiết kế load test để so sánh xử lý Dispose đúng và phụ thuộc finalizer như thế nào?
Một dự án muốn nâng runtime .NET và thay đổi implementation Span-based đồng thời, bạn xây phép đo và regression suite để tách tác động của từng thay đổi như thế nào?
Một library public cung cấp Span<T> overload mới để giảm allocation, bạn xác định cách giữ tương thích binary/source và viết test với array, string, stackalloc như thế nào?
Một codebase có nhiều tối ưu ref và unsafe nhưng developer mới khó chứng minh an toàn, bạn xác định tiêu chuẩn review về owner, bounds, lifetime, mutability và API contract như thế nào?
Một nhóm cần bàn giao thư viện hiệu năng cao, bạn xây tài liệu về CLR/JIT giả định, GC behavior, memory ownership, pooled buffers và các benchmark có thể tái lập như thế nào?
