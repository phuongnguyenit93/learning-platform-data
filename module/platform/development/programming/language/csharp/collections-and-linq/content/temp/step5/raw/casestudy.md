Một dịch vụ tra cứu hồ sơ khách hàng từ danh sách 80.000 phần tử bằng List<T>.Find cho mỗi request; thời gian phản hồi tăng theo kích thước dữ liệu dù khóa khách hàng là duy nhất và ít khi cập nhật.
Một hệ thống đặt dữ liệu sản phẩm trong Dictionary<int, Product> để tra cứu nhanh, nhưng một số mã sản phẩm bị nhập trùng khiến thao tác Add ném exception và quá trình import dừng giữa chừng.
Một nhóm dùng đối tượng Customer có trường mã khách hàng có thể sửa làm khóa Dictionary; sau khi cập nhật mã, chương trình không tìm lại được entry cũ mặc dù khi duyệt vẫn nhìn thấy object đó.
Một API tra cứu tên đăng nhập phải không phân biệt chữ hoa chữ thường, nhưng Dictionary<string, User> đang sử dụng bộ so sánh mặc định và tạo ra hai tài khoản logic trùng nhau.
Một báo cáo dùng HashSet<string> để loại bỏ các mã đơn lặp, sau đó hiển thị theo thứ tự nhận từ API; kết quả thay đổi thứ tự giữa các lần chạy vì không có hợp đồng bảo toàn thứ tự.
Một queue xử lý thông báo được dùng cho cả khách VIP và thường; việc luôn lấy phần tử đầu theo FIFO làm yêu cầu khẩn bị chờ phía sau hàng nghìn công việc không quan trọng.
Một ứng dụng dùng PriorityQueue<Job, int> với mức ưu tiên số lớn nghĩa là gấp hơn, nhưng hàng đợi lấy công việc có priority số nhỏ trước khiến tác vụ cấp thấp luôn được xử lý đầu tiên.
Một hệ thống giữ danh sách điểm thưởng trong SortedSet<CustomerScore> với comparer chỉ so sánh điểm; hai khách có cùng điểm bị xem là một phần tử và báo cáo mất bản ghi.
Một màn hình phải liên tục thêm, xóa và liệt kê đơn theo thời gian; nhóm chuyển sang SortedDictionary nhưng chưa đo chi phí duy trì thứ tự so với Dictionary cộng bước sắp xếp khi cần.
Một worker dùng foreach duyệt Dictionary trong khi callback xử lý mỗi entry có thể thêm phần tử mới; việc thay đổi collection khi enumerate làm batch thất bại với exception giữa chừng.
Một dịch vụ xây List<T> từ hàng triệu dòng rồi liên tục thêm phần tử, memory profiler cho thấy những lần tăng Capacity lớn gây allocation và copy dữ liệu tại các mốc tăng trưởng.
Một lập trình viên xóa từng khách hàng hết hạn khỏi List bằng RemoveAt trong vòng lặp tiến, nhưng sau mỗi lần xóa index bị dịch khiến một số khách liên tiếp không được xóa.
Một ứng dụng xử lý nhiều lệnh chèn/xóa giữa danh sách và chọn LinkedList<T>, nhưng mỗi thao tác vẫn gọi Find theo giá trị nên phần lớn thời gian tiêu tốn ở tìm kiếm node trước khi cập nhật.
Một module duyệt cây thư mục dùng Stack<T> để xử lý theo chiều sâu, trong khi yêu cầu mới là kiểm tra đường dẫn ngắn nhất theo số cạnh; trình tự xử lý không còn phù hợp với mục tiêu nghiệp vụ.
Một thư viện xử lý khung dữ liệu có kích thước cố định nhưng cấp List<byte> mới cho từng frame; độ trễ GC tăng dù quy mô và số phần tử của mỗi frame đều đã được biết trước.
Một API công khai danh sách nhân viên qua ReadOnlyCollection<T>, nhưng phần mã nội bộ vẫn thay đổi List<T> gốc; client giữ reference thấy nội dung thay đổi dù không được cấp quyền chỉnh sửa.
Một component nhận IReadOnlyList<Order> và cho rằng mọi phần tử bên trong đều bất biến; service khác sửa thuộc tính của cùng Order object khiến báo cáo đã dựng thay đổi ngoài dự kiến.
Một ứng dụng lưu nhiều phiên bản cấu hình bằng ImmutableArray<T> để các thread cùng đọc; cách cập nhật từng phần tử trong vòng lặp tạo nhiều bản sao và phát sinh chi phí cấp phát lớn.
Một dịch vụ cấu hình dùng ImmutableDictionary để publish snapshot cho request đang chạy, nhưng nơi cập nhật tạo lại toàn bộ collection liên tục dù chỉ thay đổi một khóa nhỏ.
Một job multi-thread dùng ConcurrentDictionary.GetOrAdd để tạo kết nối ngoài, nhưng factory có side effect mở socket; trong lúc cạnh tranh nhiều factory có thể chạy dù chỉ một giá trị được giữ lại.
Một nhóm lưu List<Invoice> làm value trong ConcurrentDictionary; nhiều worker cùng thay đổi List theo khóa mà không có khóa bổ sung, khiến cấu trúc danh sách hỏng dù bản thân dictionary thread-safe.
Một công cụ tối ưu dùng CollectionsMarshal lấy tham chiếu trực tiếp vào value trong Dictionary; sau khi một thread chèn khóa làm resize, reference được giữ lại không còn an toàn để sử dụng.
Một dịch vụ so sánh mã kỹ thuật bằng StringComparer.CurrentCultureIgnoreCase, nhưng thay đổi culture của máy chủ làm một số chuỗi định danh có kết quả trùng khác nhau giữa các môi trường.
Một bộ lọc cache dùng kiểu khóa tùy biến với GetHashCode trả hằng số cho mọi instance; chức năng vẫn đúng nhưng thời gian tra cứu Dictionary tăng mạnh khi cache chứa nhiều khóa.
Một struct được dùng làm khóa HashSet nhưng chỉ override Equals mà không có GetHashCode nhất quán; những object được coi là bằng nhau vẫn có thể nằm ở các bucket khác nhau.
Một record dùng làm khóa Dictionary chứa tham chiếu đến một danh sách mã hàng có thể bị sửa; các lần so sánh equality sau cập nhật không còn phản ánh khái niệm khóa bất biến mà nhóm giả định.
Một pipeline chuyển danh sách nhân sự thành ToDictionary theo email, nhưng dữ liệu nguồn có nhiều nhân viên dùng chung email; phép materialize ném exception thay vì tạo bản đồ với chính sách chọn bản ghi.
Một ứng dụng duy trì bảng giá có hàng nghìn thao tác chèn ngẫu nhiên mỗi giây và chọn SortedList<TKey,TValue>; chi phí dịch chuyển mảng tăng cao dù phép tra cứu riêng lẻ vẫn nhanh.
Một service cần lưu nhóm sản phẩm theo danh mục và tra cứu lại nhiều lần; mỗi lần đọc đều chạy GroupBy rồi tìm nhóm, khiến việc tính nhóm lặp đi lặp lại mà chưa cân nhắc ToLookup.
Một ứng dụng xây bảng mã quốc gia một lần lúc startup rồi chỉ đọc hàng triệu lần; nhóm cân nhắc FrozenDictionary nhưng chưa tách rõ chi phí build ban đầu với hiệu năng tra cứu sau đó.
Một dịch vụ parse thông điệp thuê byte array qua ArrayPool<byte>.Shared và đưa Memory<byte> của buffer vào task chạy sau; buffer được trả về pool quá sớm và có thể bị request khác ghi đè.
Một helper dùng Span<byte> tới stackalloc trong xử lý gói tin, nhưng một callback bất đồng bộ cần giữ vùng nhớ sau khi hàm kết thúc; vòng đời stack không đáp ứng yêu cầu sử dụng kéo dài.
Một endpoint tạo bản sao danh sách đơn bằng ToArray để tránh dữ liệu bị đổi khi trả response; nhóm lại giả định các Order object bên trong cũng được deep copy nên sai khi thuộc tính bị sửa.
Một hệ thống dùng HashSet<Product> nhưng Product không định nghĩa equality theo mã nghiệp vụ; hai object khác reference có cùng mã vẫn được tính thành hai sản phẩm khác nhau.
Một bảng điều khiển lấy snapshot cấu hình bằng cách truyền List<T> cho UI rồi clear danh sách ở worker; UI nhận rỗng bất ngờ vì hai bên chia sẻ một đối tượng collection thay vì bản sao độc lập.
Một báo cáo đơn hàng dùng Where để lọc trạng thái Completed nhưng điều kiện còn đọc biến selectedRegion có thể thay đổi sau khi tạo query; số đơn hiển thị không khớp với bộ lọc tại thời điểm người dùng bấm tìm kiếm.
Một màn hình chọn khách dùng Select để tạo DTO nhưng bên trong projection gọi dịch vụ lấy mức ưu đãi qua HTTP; mỗi lần vẽ bảng phát sinh hàng trăm lời gọi mạng dù query đầu vào chỉ duyệt danh sách trong bộ nhớ.
Một hệ thống lưu mỗi đơn hàng một danh sách OrderLine và dùng Select để lấy các danh sách con; phía UI mong một danh sách phẳng nhưng nhận tập collection lồng nhau khiến tổng số dòng bị tính sai.
Một dashboard dùng SelectMany để gộp sản phẩm từ nhiều đơn và cần giữ mã đơn gốc để giải thích doanh thu; projection hiện chỉ trả sản phẩm khiến kết quả không truy vết được quan hệ cha.
Một API kiểm tra xem tài khoản có đơn chưa thanh toán bằng Count() > 0 trên tập dữ liệu lớn; profiler ghi nhận việc đếm mọi phần tử dù nghiệp vụ chỉ cần biết có ít nhất một phần tử phù hợp.
Một hệ thống dùng First để lấy đơn đầu tiên trong ngày nhưng khi không có đơn hợp lệ thì phát sinh InvalidOperationException và làm thất bại cả bản tổng hợp báo cáo.
Một dịch vụ tìm người dùng theo email bằng SingleOrDefault, trong khi dữ liệu cũ có email trùng; truy vấn ném exception và che khuất thực tế có nhiều kết quả cần được xử lý theo quy tắc nghiệp vụ.
Một trang tìm sản phẩm dùng Last trên enumerable được sinh từ file log streaming; để tìm bản ghi cuối phải duyệt toàn nguồn và thời gian xử lý tăng ngoài dự báo khi file lớn dần.
Một nhóm kiểm tra tất cả giao dịch đều đã đối soát bằng All, nhưng khi danh sách giao dịch rỗng kết quả là true; báo cáo lại diễn giải thành đã có dữ liệu và mọi giao dịch đều hợp lệ.
Một bộ lọc sản phẩm áp dụng Distinct lên object Product nhưng chưa có comparer theo SKU; hai sản phẩm có cùng mã từ hai nguồn vẫn xuất hiện cả hai trong danh sách khách hàng.
Một báo cáo so sánh hai tập khách hàng bằng Except nhưng mã khách có khác biệt chữ hoa chữ thường; kết quả hiện danh sách khách thiếu dù chính sách định danh không phân biệt case.
Một endpoint muốn tìm mặt hàng nằm trong cả hai chương trình khuyến mại bằng Intersect, nhưng nguồn thứ hai có object mới được map lại; equality dựa trên reference khiến tập giao sai nghiệp vụ.
Một hệ thống xếp hạng nhân viên theo phòng ban rồi theo doanh thu nhưng gọi OrderBy lần thứ hai; sắp xếp chính trước đó bị thay thế và bảng không còn nhóm đúng theo phòng ban.
Một ứng dụng dùng OrderBy với hàm tính khóa rất đắt, rồi gọi cùng query cho hai biểu đồ; chi phí tính key và sắp xếp tăng gấp đôi dù nguồn dữ liệu không thay đổi.
Một danh sách sự kiện có timestamp trùng nhau và dùng OrderByDescending để tạo trang; khi trang được tính ở nơi khác với dữ liệu mới chèn, kết quả phân trang bị lặp hoặc thiếu do thiếu khóa thứ tự ổn định.
Một dịch vụ dùng Take(20) trước Where để lấy 20 đơn hợp lệ mới nhất; kết quả đôi lúc chỉ có vài đơn vì thao tác giới hạn áp lên dữ liệu chưa được lọc.
Một bảng kiểm tra tồn kho dùng Skip và Take sau truy vấn không có thứ tự rõ ràng; cùng tham số page trả các mặt hàng khác nhau giữa lần chạy và làm người dùng khó đối chiếu.
Một API tạo trang dữ liệu dùng Skip(page * size) trong kiểu int; khi page lấy từ tham số lớn, phép nhân có thể tràn số và dẫn đến hành vi cắt dữ liệu ngoài dự kiến.
Một pipeline gọi Reverse lên một iterator chỉ sinh phần tử khi được yêu cầu; để đảo thứ tự phải lưu toàn bộ nguồn và bộ nhớ tăng mạnh khi tập log có hàng triệu dòng.
Một báo cáo dùng Append để thêm bản ghi tổng kết nhưng sau đó không gán query được trả về; nguồn IEnumerable ban đầu không đổi và dòng tổng kết không xuất hiện trong kết quả cuối.
Một nhóm nối hai danh sách email bằng Concat rồi tin rằng các địa chỉ trùng đã được loại; email khách nhận nhiều thông báo vì phép nối dữ liệu không thực hiện phép hợp tập hợp.
Một dịch vụ dùng Join giữa orders và customers theo customerId nhưng có đơn tham chiếu khách đã bị xóa; những đơn này biến mất khỏi báo cáo dù nghiệp vụ muốn giữ lại và đánh dấu thiếu dữ liệu.
Một đội triển khai left join bằng GroupJoin rồi DefaultIfEmpty, nhưng projection truy cập customer.Name mà không xét trường hợp không có đối tượng; báo cáo ném lỗi ở đơn hàng mồ côi.
Một hệ thống join hai bộ mã sản phẩm, một bên string viết hoa còn bên kia viết thường; join theo so sánh mặc định bỏ mất nhiều cặp mà nhóm nhập liệu cho là trùng mã.
Một công cụ đối soát join các giao dịch theo mã tham chiếu không duy nhất; một mã có hai bản ghi mỗi phía làm kết quả nhân số dòng và tổng tiền bị tính nhiều lần.
Một báo cáo dùng GroupBy theo tháng tạo từ DateTime của giao dịch, nhưng múi giờ nguồn khác nhau; cùng giao dịch có thể được xếp vào tháng khác với tháng kế toán mong muốn.
Một nhóm GroupBy theo object Department mà không định nghĩa equality phù hợp; nhân viên thuộc các object phòng ban khác reference vẫn tạo thành nhiều nhóm cùng tên.
Một API trả IEnumerable<IGrouping<TKey,T>> cho caller sau khi đóng database context cấp dữ liệu; tới lúc serializer duyệt nhóm, nguồn chưa được materialize và truy vấn phụ thuộc context đã hết vòng đời.
Một dịch vụ truy cập nhiều lần từng nhóm khách hàng qua GroupBy rồi tìm bằng key; mỗi lần tạo lại nhóm từ danh sách gốc khiến thời gian tổng hợp tăng theo số lần truy vấn.
Một bảng tra cứu nhóm được xây bằng ToLookup ngay khi nhận dữ liệu, nhưng dữ liệu chỉ cần trong một nhánh hiếm; chi phí đọc và cấp phát xảy ra cả khi tính năng không được sử dụng.
Một báo cáo tính tổng doanh thu bằng Sum trên kiểu int của số tiền tính theo đơn vị nhỏ; khi tập dữ liệu quá lớn, phép cộng vượt miền biểu diễn và báo cáo thất bại thay vì ra số mong đợi.
Một service tính Average điểm đánh giá từ tập dữ liệu rỗng trong một số ngày; truy vấn ném lỗi còn màn hình đã giả định mọi ngày đều có giá trị trung bình.
Một pipeline Aggregate không có giá trị seed trên nguồn có thể rỗng; khi không có dòng giao dịch, toàn bộ batch fail dù có thể xác định kết quả trung tính theo nghiệp vụ.
Một ứng dụng dùng Zip để ghép hai danh sách mã hàng và số lượng từ hai hệ thống; danh sách lệch số phần tử nhưng kết quả chỉ có độ dài tập ngắn hơn, làm mất các bản ghi không được ghép.
Một dashboard tính số lượng đơn theo trạng thái bằng GroupBy và Count, nhưng nhóm cần trả cả trạng thái chưa có đơn; kết quả không tạo nhóm rỗng nên biểu đồ thiếu một hạng mục cố định.
Một ứng dụng ASP.NET Core trả IQueryable<Order> từ repository rồi đóng DbContext khi phương thức kết thúc; controller chỉ enumerate ở bước serialize response và phát sinh lỗi truy vấn trên context đã dispose.
Một endpoint xây truy vấn IQueryable qua Where nhưng gọi AsEnumerable trước khi lọc theo tenant; điều kiện bảo mật sau đó chạy ở bộ nhớ ứng dụng thay vì database và hàng triệu bản ghi được tải không cần thiết.
Một nhóm truyền IQueryable từ Entity Framework vào hàm nhận IEnumerable<Order>; logic sau đó gọi một extension method của LINQ to Objects khiến phần xử lý không còn được dịch thành SQL như người viết tưởng.
Một báo cáo dùng AsQueryable trên một List<Customer> đã tải sẵn và kỳ vọng query được đẩy xuống SQL; dữ liệu vẫn được lọc trong process, gây tiêu thụ RAM cao khi danh sách lớn.
Một API truy vấn sản phẩm qua IQueryable và gọi helper C# tùy biến trong Where; provider không thể dịch helper sang SQL và query thất bại tại runtime dù cú pháp LINQ hợp lệ.
Một đội đưa phương thức chuẩn hóa chuỗi tự viết vào projection Select của IQueryable; kết quả khác nhau khi provider có thể xử lý một phần ở client nhưng không thể dịch phép xử lý đó trong predicate.
Một ứng dụng dùng Func<Order, bool> tạo điều kiện động cho IQueryable; thay vì expression tree dùng cho dịch SQL, delegate buộc hệ thống chuyển sang xử lý in-memory trong một đoạn pipeline.
Một nhóm muốn ghép nhiều điều kiện lọc từ màn hình báo cáo thành Expression<Func<Product, bool>>, nhưng dùng Invoke của expression khác khiến provider báo không hỗ trợ dịch dạng biểu thức tạo ra.
Một bộ xử lý truyền IEnumerable từ iterator yield return vào hai hàm Count và ToList; nguồn được duyệt hai lần và mỗi lần đều parse lại file cấu hình tốn thời gian.
Một ứng dụng tạo IQueryable rồi chạy CountAsync trước ToListAsync để trả tổng số dòng và trang dữ liệu; server phải thực hiện hai truy vấn SQL, còn nhóm chưa dự tính chi phí hoặc sai khác khi dữ liệu thay đổi giữa hai truy vấn.
Một endpoint dùng IQueryable.OrderBy với một comparer C# tùy chỉnh dành cho tên vùng; database provider không thể dịch comparer này, làm truy vấn báo lỗi khi chạy production.
Một thư viện generic cung cấp cả overload cho IEnumerable<T> và IQueryable<T>; cùng một phương thức Where trong chuỗi truy vấn có thể chọn cơ chế thực thi khác nhau theo kiểu tĩnh của biến.
Một dịch vụ gọi ToList quá sớm ngay sau đọc bảng Orders rồi mới Where theo customerId và ngày; hàng trăm nghìn đơn được đưa về ứng dụng dù cuối cùng chỉ cần vài chục đơn.
Một báo cáo cần lọc theo trạng thái từ IQueryable và sau đó thực thi join với danh sách local nhỏ; phép trộn nguồn SQL và nguồn trong bộ nhớ làm người viết khó dự đoán nơi phép kết nối diễn ra.
Một query dùng Contains trên một danh sách hàng chục nghìn ID đã lấy từ API; biểu thức SQL tương ứng có thể có quá nhiều tham số hoặc kế hoạch truy vấn nặng bất thường.
Một ứng dụng truy vấn người dùng bằng StringComparison.OrdinalIgnoreCase trong Where của IQueryable; cách so sánh này chạy tốt với List nhưng không được provider dịch giống như LINQ to Objects.
Một báo cáo EF Core dùng DateTime.Now trong điều kiện lọc và so ngày giao dịch, nhưng timezone của database và server khác nhau làm kết quả lọc không nhất quán với quy ước nghiệp vụ.
Một endpoint sử dụng Regex.IsMatch trong truy vấn IQueryable nhằm lọc tên sản phẩm; cùng điều kiện chạy trên IEnumerable nhưng provider SQL hiện tại không hỗ trợ biểu thức tương ứng.
Một service tạo query với nhiều Include để lấy đơn và tất cả dòng hàng, khuyến mại, sự kiện; dữ liệu join tạo tích Descartes lớn và bộ nhớ tăng nhanh dù chỉ cần bảng tóm tắt.
Một API tải đơn hàng rồi trong Select đọc mỗi đơn một quan hệ lazy-loaded; hàng trăm câu lệnh SQL nhỏ được thực hiện khi enumerate danh sách, làm độ trễ tăng theo số đơn.
Một dashboard dùng projection Select trên IQueryable để chỉ lấy ID và tổng tiền, nhưng repository trước đó đã materialize entity đầy đủ; việc thu hẹp trường trả về đến quá muộn để giảm dữ liệu truyền từ database.
Một query lấy tất cả đơn hàng và gọi Distinct trên đối tượng entity, trong khi mục tiêu là danh sách customerId duy nhất; kết quả SQL hoặc in-memory không phản ánh chính xác yêu cầu nghiệp vụ.
Một báo cáo dùng GroupBy theo một hàm C# tính phân hạng khách hàng; nhà cung cấp SQL không dịch được phần tính nhóm, khiến query không chạy dù cùng mã hoạt động với IEnumerable.
Một endpoint nhóm giao dịch theo tài khoản bằng GroupBy trên IQueryable và muốn trả toàn bộ IGrouping cho client; provider chỉ hỗ trợ một số hình dạng tổng hợp, nên kết quả hoặc chi phí materialization khác mong đợi.
Một báo cáo dùng Sum trên cột decimal trong database nhưng một giai đoạn trước đó gọi AsEnumerable và chuyển sang LINQ to Objects; CPU của API tăng mạnh và giới hạn bộ nhớ trở thành điểm nghẽn.
Một ứng dụng dùng Skip/Take trên IQueryable trước OrderBy; các trang có kết quả không ổn định do tập dữ liệu database không bảo đảm thứ tự khi không có ORDER BY phù hợp.
Một hệ thống tìm kiếm phân trang bằng offset sâu trên bảng hàng triệu bản ghi; database phải bỏ qua rất nhiều dòng và API bị chậm dù kích thước trang cuối chỉ có 20 bản ghi.
Một ứng dụng lấy danh sách theo ngày đã sắp xếp nhưng có nhiều giao dịch cùng timestamp; khi chuyển trang bằng keyset chưa bao gồm khóa định danh phụ, một số bản ghi bị bỏ qua.
Một API lấy kết quả truy vấn bất đồng bộ bằng ToListAsync rồi trên controller dùng LINQ đồng bộ để lọc thêm theo role; dữ liệu nhạy cảm không cần thiết đã đi qua ranh giới ứng dụng.
Một repository cho phép caller nối thêm Where vào IQueryable tự do, nhưng trả về source có filter tenant ẩn; một nhánh sử dụng IgnoreQueryFilters khiến dữ liệu tenant khác có thể được đưa vào báo cáo.
Một service lấy dữ liệu giao dịch từ database trong một transaction rồi trả IEnumerable được tạo bằng yield; mã gọi duyệt sau khi transaction đóng, khiến truy cập dữ liệu phụ bị lỗi hoặc thiếu tính nhất quán.
Một nhóm gắn ToArray vào cuối mọi bước Select và Where trong IQueryable, tạo nhiều tập kết quả trung gian; profile cho thấy allocation lớn dù bản query có thể kết hợp thành một lần chạy.
Một ứng dụng muốn tận dụng AsNoTracking cho báo cáo chỉ đọc nhưng một xử lý phía sau lại sửa entity vừa tải và kỳ vọng SaveChanges ghi nhận; dữ liệu không được lưu như nhóm tưởng.
Một module xuất danh sách hàng triệu giao dịch qua IQueryable.ToListAsync trước khi ghi CSV; bộ nhớ process tăng đột biến vì tất cả entity phải nằm trong RAM thay vì được đọc theo luồng.
Một service dùng IQueryable<Order> làm dữ liệu đầu vào cho API công khai và gọi ToQueryString để log SQL; khi một nhánh thay nguồn thành IEnumerable đã materialize, logging và hành vi lọc thay đổi khó quan sát.
Một endpoint tạo query Where từ List<Order> và lưu vào biến IEnumerable<Order>, sau đó danh sách nguồn được cập nhật trước khi foreach; kết quả truy vấn chứa các đơn mới mà nhóm tưởng không thuộc snapshot ban đầu.
Một nhóm tạo Select trên một iterator đọc file CSV, sau đó chỉ dùng biến query mà không enumerate; log không xuất hiện và nhóm nhầm rằng phần đọc file đã chạy khi khai báo LINQ.
Một service đặt hàm log bên trong predicate của Where, rồi debug thấy log chạy thêm mỗi lần Count hoặc ToList; nhóm chưa thống nhất việc query được thực thi lại trên mỗi lần enumerate.
Một báo cáo tính số lượng bằng Count rồi ghi dữ liệu qua foreach trên một IEnumerable lấy từ HTTP paging; nguồn có side effect nên request mạng được gửi lại, tăng chi phí và có thể thấy dữ liệu khác.
Một thư viện cung cấp IEnumerable lấy từng dòng từ file stream nhưng đóng stream ngay sau khi return query; khi consumer bắt đầu enumerate, việc đọc dữ liệu thất bại vì tài nguyên đã hết vòng đời.
Một controller xây query từ DbContext rồi trả IEnumerable để serializer duyệt về sau; khi scope của context kết thúc sớm, việc serialize gặp ObjectDisposedException ở môi trường production.
Một module dùng iterator yield return để tải từng trang dữ liệu từ dịch vụ ngoài; khi caller gọi First, những request trang sau không được gửi nhưng cleanup tài nguyên cần bảo đảm khi enumeration dừng sớm.
Một bộ xử lý file tạo iterator yield return với khối finally đóng file, nhưng caller tự lấy IEnumerator rồi không Dispose khi hủy giữa chừng; file descriptor không được thu hồi đúng thời điểm.
Một chương trình gọi ToList trên dữ liệu streaming vô hạn để dễ thao tác bằng index; bộ nhớ tăng không giới hạn vì bước materialization không thể hoàn tất với nguồn không có điểm kết thúc.
Một pipeline dùng OrderBy trên IEnumerable của stream sự kiện; dù caller chỉ Take(10), bước sắp xếp phải đọc và lưu toàn bộ nguồn trước khi trả phần tử đầu tiên.
Một hệ thống cần đếm 1.000 mã đơn khác nhau trên luồng dữ liệu nhưng dùng Distinct().ToList() cho hàng triệu phần tử; bộ nhớ sử dụng tăng vì phải giữ tập kết quả duy nhất hoàn chỉnh.
Một ứng dụng gọi GroupBy trên nguồn dữ liệu theo yêu cầu rồi dùng First ở nhóm đầu; để xây các nhóm, việc đọc nguồn có thể tiêu tốn nhiều tài nguyên hơn số phần tử cuối cùng được hiển thị.
Một dịch vụ dùng Reverse trên iterator có thể duyệt một lần từ socket; bước đảo chiều làm phải đọc hết nguồn trước khi trả dữ liệu, phá vỡ yêu cầu phản hồi sớm của màn hình.
Một UI lấy dữ liệu từ iterator chỉ cho phép một lượt duyệt rồi chuyển cùng IEnumerable tới hai component; component đầu tiêu thụ nguồn, component sau nhận kết quả rỗng hoặc lỗi trạng thái.
Một đội cài IEnumerable<T> bằng iterator tự viết có state mutable ở cấp object và trả chính nó mỗi lần GetEnumerator; hai foreach lồng nhau can thiệp vị trí duyệt làm dữ liệu bị bỏ qua.
Một chương trình sử dụng Select với closure bắt biến i trong một vòng lặp xây các điều kiện lọc; khi enumerate sau vòng lặp, mọi query thấy giá trị i cuối thay vì giá trị tại thời điểm tạo.
Một bộ lọc nhận danh sách khu vực mutable từ giao diện và dùng Contains trong predicate deferred; danh sách được thay đổi trong lúc duyệt khiến các bản ghi đầu và cuối áp dụng bộ quy tắc khác nhau.
Một service dùng IEnumerable có callback tạo record mới mỗi khi enumerate; so sánh kết quả giữa Any và ToArray sau đó cho số lượng khác nhau vì nguồn không có tính repeatable.
Một endpoint tổng hợp giao dịch tính Count, Sum và Average bằng ba lần duyệt trên một sequence đắt tiền; thời gian tăng tuyến tính theo số phép tổng hợp dù cùng nguồn dữ liệu được parse lặp.
Một chương trình gọi ElementAt trên IEnumerable không hỗ trợ truy cập ngẫu nhiên trong vòng lặp theo index; số lần duyệt từ đầu tăng nhiều khiến thuật toán trở thành bậc hai.
Một thư viện lấy Count của một IEnumerable được truyền từ API nhưng không biết nó có ICollection hay không; thời gian chạy biến động mạnh giữa List và iterator truy xuất database.
Một API dùng TryGetNonEnumeratedCount để tối ưu thống kê nhưng khi nguồn không công bố count, logic fallback vẫn phải enumerate qua file lớn; dashboard giả định đếm luôn là thao tác hằng số.
Một tiến trình xây query rồi gọi ToHashSet để kiểm tra membership nhanh, nhưng tập nguồn thay đổi sau đó; kết quả kiểm tra phản ánh snapshot cũ và cần được định nghĩa rõ vòng đời.
Một module gọi ToDictionary để truy vấn theo mã rồi tiếp tục lọc các bản ghi mới vào List gốc; bảng tra cứu không được cập nhật và trả dữ liệu cũ mặc dù collection nguồn đã thay.
Một worker chuyển IEnumerable thành ToArray trước khi gửi queue nhằm tách vòng đời nguồn; memory spike xuất hiện khi mỗi message có hàng trăm nghìn đối tượng tham chiếu lớn.
Một hệ thống chạy một query deferred trên list bị thay đổi đồng thời từ thread khác; enumeration ném InvalidOperationException hoặc nhìn thấy state không nhất quán dù từng cập nhật riêng lẻ hợp lệ.
Một service giữ IEnumerator trong singleton để tránh tạo lại iterator, nhưng hai request đồng thời cùng gọi MoveNext; trạng thái duyệt bị race và mỗi request có thể nhận dữ liệu của request khác.
Một ứng dụng dùng foreach trên một IEnumerable mà GetEnumerator mở kết nối database mỗi lần; việc gọi ToList thêm lần nữa mở thêm kết nối và không khớp ngân sách pool hiện có.
Một module lấy SelectMany trên nested IEnumerable mà từng tập con là HTTP stream chỉ dùng một lần; retry sau lỗi khiến dữ liệu nguồn không thể được enumerate lại từ đầu.
Một API kiểm tra kết quả query có dữ liệu bằng Any trước khi ghi CSV, nhưng sau đó lại duyệt nguồn streaming lần hai; bản ghi đầu bị tiêu thụ hoặc nguồn không hỗ trợ lần đọc tiếp theo.
Một công cụ log sử dụng string.Join trên IEnumerable đã deferred và gọi lại cùng query để gửi response; nguồn bị enumerate hai lần, trong đó lần log có side effect cập nhật bộ đếm.
Một báo cáo định dùng Lazy<IEnumerable<Order>> để cache kết quả, nhưng đối tượng Lazy chỉ lưu query deferred chứ không materialize; các lần foreach vẫn thực thi lại phần lấy dữ liệu.
Một thư viện exposing IEnumerable từ vùng dữ liệu tạm trong phương thức using, và caller chỉ gọi GetEnumerator sau khi scope kết thúc; exception xảy ra xa vị trí tạo nguồn.
Một dịch vụ duyệt file lớn với yield return và logic lọc có thể ném exception ở giữa; báo cáo đã xuất một phần dữ liệu nhưng phần cuối bị bỏ và không có dấu hiệu tính đầy đủ kết quả.
Một hệ thống dùng LINQ Aggregate để dựng chuỗi XML bằng nối string lặp cho mỗi record; độ trễ và allocation tăng rất nhanh khi xuất hàng chục nghìn phần tử vì chuỗi bất biến được cấp phát nhiều lần.
Một API cần kiểm tra mã sản phẩm có trong danh sách 100.000 mã ở mỗi request và dùng List.Contains lặp lại hàng nghìn lần; profiler cho thấy phần lớn CPU tiêu tốn cho tìm kiếm tuyến tính thay vì nghiệp vụ chính.
Một dashboard dùng LINQ Where rồi ToList trong mỗi lần thay đổi bộ lọc trên danh sách vài triệu dòng; GC ghi nhận nhiều allocation dù chỉ một vùng nhỏ của kết quả được vẽ ở màn hình.
Một ứng dụng xây cùng báo cáo bằng nhiều chuỗi Select và Where nhưng gọi ToArray giữa từng bước; số collection trung gian và peak memory tăng mạnh dù phép xử lý chỉ cần một lượt duyệt.
Một pipeline đọc dữ liệu với LINQ rồi gọi OrderBy trước Take(50), trong khi nguồn có hàng triệu record; thời gian đạt kết quả đầu tiên tăng vì phải xử lý lượng dữ liệu lớn hơn số dòng xuất ra.
Một nhóm tăng tốc báo cáo bằng AsParallel trên Enumerable có callback ghi file chung; thứ tự và nội dung file thay đổi giữa lần chạy vì callback có side effect và không được phối hợp.
Một job dùng PLINQ để tính tổng hàng triệu số thực, nhưng kết quả có sai khác rất nhỏ giữa các lượt do thứ tự phép cộng thay đổi khi chia partition cho nhiều core.
Một service thêm AsOrdered vào toàn bộ pipeline PLINQ để giữ thứ tự đầu vào; overhead phối hợp các partition tăng và lợi ích song song gần như biến mất trên tập dữ liệu nhỏ.
Một ứng dụng dùng AsParallel cho mỗi truy vấn LINQ trên danh sách vài chục phần tử; chi phí lên lịch và kết hợp kết quả cao hơn thời gian thực hiện tuần tự trong benchmark.
Một batch ETL dùng PLINQ kết hợp ToDictionary nhưng phép chiếu tạo khóa trùng ở một số partition; lỗi xuất hiện khi materialize và dữ liệu trung gian đã bị tạo ra nhiều lần trước đó.
Một service gọi Parallel.ForEach để cập nhật cùng List kết quả rồi dùng LINQ tổng hợp sau đó; các lần ghi không đồng bộ khiến phần tử bị mất hoặc trạng thái bộ nhớ không nhất quán.
Một báo cáo sử dụng comparer tùy biến trong Distinct và GroupBy với chuẩn hóa chuỗi đắt tiền; comparer được gọi nhiều lần khiến tổng thời gian lớn hơn nhiều so với phép lọc dữ liệu gốc.
Một hệ thống chuyển tất cả tiền tệ từ decimal sang double trong Select để tăng tốc, nhưng Sum và Average của báo cáo có sai số khiến tổng tiền không đối chiếu khớp hóa đơn lưu trong cơ sở dữ liệu.
Một API dùng GroupBy theo múi giờ người dùng nhưng trước đó đã lọc theo ngày ở UTC; các giao dịch sát ranh giới ngày không thuộc khoảng dữ liệu người dùng mong đợi dù phép nhóm hiển thị đúng.
Một bảng điều khiển ghép danh sách nhân viên và lịch chấm công bằng Join trong bộ nhớ, nhưng một khóa có hàng chục nghìn dòng lịch sử; kích thước kết quả kết nối tăng đột biến khi nhóm mới được thêm.
Một hệ thống cần hiển thị khách hàng kể cả khi chưa có đơn, nhưng Join mặc định chỉ trả các khách có khóa khớp; số lượng khách hiển thị thấp hơn danh sách CRM và gây sai quyết định kinh doanh.
Một bộ lọc quyền truy cập áp dụng Where trên dữ liệu sau khi tạo DTO chứa thông tin lương; tuy response cuối chỉ có nhân viên được phép, dữ liệu không cần thiết đã bị lấy từ nguồn và xử lý trong bộ nhớ.
Một ứng dụng kiểm tra mã định danh theo OrdinalIgnoreCase trong HashSet nhưng thực hiện Join khác bằng equality mặc định; cùng một cặp bản ghi được coi là trùng ở bước này và không khớp ở bước khác.
Một nhóm dùng MaxBy để chọn giao dịch lớn nhất trong ngày, nhưng khi hai giao dịch có cùng giá trị tối đa, báo cáo chọn một bản ghi mà không có quy tắc phụ để giải thích tính quyết định.
Một API kết hợp nguồn đơn hàng từ hai database rồi muốn dùng một IQueryable.Join thống nhất; mỗi nguồn có provider và kết nối riêng nên hệ thống không thể tự động dịch toàn bộ phép join thành một câu SQL.
Một hệ thống phân tích gọi Queryable.Where trên nguồn có expression tree chứa method từ thư viện ngoài, nhưng môi trường test dùng LINQ to Objects nên pass trong khi provider production từ chối dịch.
Một báo cáo EF Core có phép so sánh nullable trong biểu thức Where và kỳ vọng logic ba giá trị giống hệt C#; kết quả SQL trên các cột null làm số dòng khác test trên List<T>.
Một API dùng EF Core GroupBy và Count trên dữ liệu lớn nhưng thử tối ưu bằng ToList trước khi nhóm; database không còn thực hiện phần aggregate và ứng dụng nhận hàng triệu dòng thô.
Một chức năng tìm kiếm sắp xếp theo chuỗi chịu ảnh hưởng collation của SQL Server, trong khi kiểm thử local dùng StringComparer.Ordinal; thứ tự hiển thị thay đổi giữa môi trường dù mã LINQ giống nhau.
Một nhóm dùng EF Core Contains cho tập mã hàng lớn rồi đo latency từ controller; log SQL cho thấy thời gian compile plan và truyền parameter chiếm phần lớn dù phép xử lý LINQ trong C# rất ngắn.
Một endpoint xuất hóa đơn gọi AsAsyncEnumerable để đọc kết quả theo luồng nhưng giữ một transaction mở trong nhiều phút khi client tải chậm; connection pool và thời gian giữ khóa tăng.
Một job dùng await foreach trên IAsyncEnumerable lấy từng trang rồi lưu tất cả vào List để sort sau cùng; dù nguồn được stream, mức dùng bộ nhớ cuối vẫn tỷ lệ với tổng số bản ghi.
Một dịch vụ chia dữ liệu thành Chunk(500) để gửi batch nhưng producer giữ IEnumerable tạo từ file đã dispose; lỗi chỉ xuất hiện khi consumer bắt đầu duyệt chunk đầu tiên.
Một ứng dụng kiểm tra nguồn bằng SequenceEqual để phát hiện thay đổi giữa hai snapshot, nhưng thứ tự phần tử thay đổi dù tập bản ghi không đổi nên báo có cập nhật không tồn tại.
Một hệ thống muốn biết tập SKU có bằng nhau không kể thứ tự, nhưng so sánh hai list bằng SequenceEqual; kết quả khác nhau khi hai nhà cung cấp gửi cùng các SKU theo thứ tự khác.
Một API định dùng Max và Min trên query được lọc không có bản ghi; một nhánh ném exception, nhánh khác trả nullable, trong khi hợp đồng response không định nghĩa dữ liệu trống.
Một trang phân tích sử dụng DistinctBy trên IEnumerable dữ liệu đã tải, trong khi báo cáo production cần chạy trực tiếp từ IQueryable; provider không hỗ trợ dạng biểu thức tương ứng ở phiên bản đang dùng.
Một nhóm benchmark LINQ bằng cách chạy query deferred mà không enumerate và kết luận thời gian rất thấp; phép lọc, sắp xếp và chi phí cấp phát thực sự chưa được đưa vào số đo.
Một ứng dụng dùng BenchmarkDotNet để so sánh truy vấn nhưng case này lấy List đã materialize, case kia truy vấn IQueryable qua database; hai phép đo khác ranh giới I/O và không thể suy ra lựa chọn cấu trúc dữ liệu.
Một backend dùng ToList ở ranh giới tầng truy vấn để tránh duyệt lặp, nhưng danh sách được giữ trong memory cache không có chính sách hết hạn; bộ nhớ tăng theo số tổ hợp bộ lọc mà người dùng từng yêu cầu.
Một dịch vụ tổng hợp báo cáo chạy Count, GroupBy và Sum trên dữ liệu từ một API bên ngoài có thể thay đổi theo thời gian; các lần enumerate độc lập tạo số liệu không khớp trong cùng một bản báo cáo.
