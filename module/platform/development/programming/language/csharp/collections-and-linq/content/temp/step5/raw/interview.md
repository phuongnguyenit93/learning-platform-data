Khi chọn cấu trúc dữ liệu cho một ứng dụng C#, bạn phân biệt yêu cầu truy cập theo chỉ số, tra cứu theo khóa, kiểm tra phần tử tồn tại và duy trì thứ tự như thế nào?
Một hệ thống liên tục thêm bản ghi và thường truy cập bằng index, bạn phân tích trade-off giữa List<T> và mảng T[] về dung lượng và khả năng mở rộng ra sao?
Một service giữ List<Customer> và cần tìm theo ID hàng nghìn lần mỗi giây, bạn đánh giá khi nào xây Dictionary<TKey,TValue> có lợi hơn quét tuần tự như thế nào?
Một chương trình thêm phần tử vào giữa List<T> rất thường xuyên, bạn đánh giá chi phí dịch chuyển và trường hợp LinkedList<T> thực sự phù hợp như thế nào?
Một ứng dụng chọn LinkedList<T> vì nghĩ mọi thao tác chèn đều là O(1), bạn chỉ ra chi phí phải tìm được node trước khi chèn như thế nào?
Một List<T> có Count nhỏ nhưng Capacity lớn sau khi xóa hàng triệu mục, bạn đánh giá các lựa chọn thu hồi bộ nhớ và tác động của việc co dung lượng như thế nào?
Một mảng được chia sẻ giữa hai component và một bên sửa giá trị, bạn giải thích tham chiếu, tính mutable và lựa chọn sao chép để cô lập dữ liệu như thế nào?
Một lớp trả trực tiếp List<T> nội bộ qua public property, khiến consumer có thể xóa dữ liệu tùy ý, bạn thiết kế API chỉ đọc và kiểm soát mutation như thế nào?
Một ứng dụng đưa IReadOnlyList<T> ra public API nhưng object nguồn vẫn có thể đổi ở nơi khác, bạn phân biệt giao diện chỉ đọc với tính bất biến của dữ liệu như thế nào?
Một danh sách cấu hình phải được chia sẻ giữa nhiều thread mà không đổi sau khởi tạo, bạn đánh giá array, immutable collections và chi phí tạo phiên bản mới như thế nào?
Một ứng dụng xử lý tập mã khách hàng có nhiều giá trị trùng và chỉ cần membership test, bạn chọn HashSet<T> thay cho List<T> dựa trên tiêu chí nào?
Một hệ thống cần lấy mã hàng duy nhất và hiển thị theo thứ tự tăng dần, bạn so sánh HashSet<T> kết hợp sort với SortedSet<T> theo mẫu truy cập như thế nào?
Một bộ dữ liệu có nhiều giao dịch cùng khóa nhưng chỉ lưu được một value mỗi key trong Dictionary, bạn chọn cách biểu diễn quan hệ một-nhiều như thế nào?
Một nhóm dùng Dictionary<string,User> để tìm tài khoản nhưng key có thể viết hoa hoặc viết thường khác nhau, bạn quyết định IEqualityComparer<string> và chính sách chuẩn hóa ra sao?
Một Dictionary sử dụng đối tượng mutable làm khóa và thuộc tính góp vào GetHashCode thay đổi sau khi thêm, bạn phân tích vì sao tra cứu có thể thất bại như thế nào?
Một struct được dùng làm key trong HashSet nhưng định nghĩa Equals và GetHashCode không nhất quán, bạn kiểm tra hợp đồng equality và phân bố hash như thế nào?
Một tập đối tượng có equality theo ID nghiệp vụ nhưng record equality mặc định theo nhiều field, bạn quyết định custom comparer hoặc key projection như thế nào?
Một nhóm tin Dictionary<T,U> bảo đảm thứ tự thêm phần tử trong mọi môi trường, bạn đánh giá rủi ro phụ thuộc implementation detail và cách bảo đảm thứ tự rõ ràng như thế nào?
Một ứng dụng phải luôn lấy bản ghi nhỏ nhất theo ưu tiên và thêm phần tử thường xuyên, bạn so sánh PriorityQueue với List<T> được sắp xếp liên tục như thế nào?
Một hàng đợi tác vụ có thứ tự FIFO, bạn phân biệt Queue<T> với Stack<T> trong việc thiết kế thứ tự thực thi và các thao tác liên quan như thế nào?
Một bộ phân tích cú pháp cần kiểm tra các dấu ngoặc lồng nhau, bạn chọn Stack<T> và giải thích invariant của cấu trúc dữ liệu như thế nào?
Một API nhận IEnumerable<T> thay vì List<T>, bạn giải thích lợi ích trừu tượng hóa nguồn dữ liệu và những khả năng không thể giả định ở caller như thế nào?
Một hàm cần truy cập index nhiều lần và biết số phần tử trước, bạn phân biệt IEnumerable<T>, IReadOnlyCollection<T> và IReadOnlyList<T> để đặt yêu cầu tối thiểu như thế nào?
Một thuật toán nhận ICollection<T> vì cần thêm và xóa phần tử, nhưng caller lại muốn truyền tập chỉ đọc, bạn thiết kế ranh giới API phù hợp như thế nào?
Một ứng dụng nhiều luồng ghi vào List<T> dùng chung và đôi khi gặp lỗi hoặc mất dữ liệu, bạn phân tích nhu cầu đồng bộ và lựa chọn collection concurrent như thế nào?
Một bộ đếm lượt truy cập nhiều thread dùng Dictionary thông thường cùng lock lớn, bạn đánh giá khả năng dùng ConcurrentDictionary và những lưu ý với update delegate như thế nào?
Một ConcurrentDictionary.GetOrAdd nhận valueFactory có side effect, bạn giải thích vì sao factory có thể được gọi nhiều lần dù chỉ một giá trị được lưu như thế nào?
Một producer-consumer pipeline cần chặn producer khi queue đầy, bạn so sánh ConcurrentQueue với Channel có bounded capacity và backpressure như thế nào?
Một nhóm dùng BlockingCollection trong ứng dụng mới nhưng còn yêu cầu async và cancellation, bạn đánh giá các lựa chọn phối hợp hàng đợi và luồng tiêu thụ như thế nào?
Một chương trình giữ nhiều tập dữ liệu nhỏ và tạo HashSet cho từng tập, bạn đo bộ nhớ overhead so với linear search trên List khi kích thước nhỏ như thế nào?
Một hệ thống tra cứu khóa theo khoảng giá trị, bạn phân biệt Dictionary, SortedDictionary và SortedList theo thứ tự, chi phí chèn và mật độ cập nhật như thế nào?
Một thư viện nhận custom comparer cho SortedSet, bạn giải thích vì sao việc comparer coi hai phần tử bằng nhau có thể làm một phần tử không được thêm như thế nào?
Một chương trình dùng string làm khóa trong Dictionary và tạo nhiều chuỗi trung gian để tra cứu, bạn đề xuất cách đo allocation trước khi tối ưu như thế nào?
Một API cần lưu dữ liệu phân cấp dạng cây nhưng nhóm ép mọi node vào Dictionary toàn cục, bạn đánh giá yêu cầu duyệt, tìm cha và cập nhật cấu trúc như thế nào?
Một cấu trúc dữ liệu cần chèn ở cả hai đầu và đọc theo thứ tự, bạn đánh giá chi phí của List, LinkedList và giải pháp deque tương ứng như thế nào?
Một chương trình xuất báo cáo cần snapshot của collection trong lúc thread khác cập nhật, bạn thiết kế cơ chế sao chép, lock hoặc immutable snapshot để đảm bảo nhất quán như thế nào?
Một developer gọi foreach trên Dictionary và thay đổi chính dictionary trong vòng lặp, bạn phân tích quy tắc enumerator invalidation và cách tổ chức mutation an toàn như thế nào?
Một ứng dụng dùng foreach trên List<T> nhưng muốn xóa các phần tử đạt điều kiện, bạn chọn RemoveAll hoặc duyệt ngược theo index và phân tích chi phí như thế nào?
Một bộ nhớ đệm cần tự động loại phần tử quá hạn theo truy cập, bạn đánh giá vì sao chỉ dùng Dictionary không đủ và cần thêm cấu trúc hoặc chính sách eviction nào?
Một ứng dụng thường cần lấy top-k điểm số cao nhất trong hàng triệu bản ghi, bạn phân tích heap, sort toàn bộ và giới hạn k để chọn cấu trúc như thế nào?
Một module dùng Span<T> để xử lý vùng nhớ tạm mà không cấp phát, bạn giải thích giới hạn lifetime và khả năng lưu trữ Span trong object thông thường như thế nào?
Một hàm trả ArraySegment<T> hoặc Memory<T> để tránh copy, bạn xác định hợp đồng về ownership và khả năng nguồn bị thay đổi sau khi trả ra như thế nào?
Một API trả IReadOnlyDictionary<TKey,TValue> nhưng caller vẫn có thể giữ tham chiếu đến dictionary gốc và sửa, bạn diễn đạt kỳ vọng snapshot như thế nào?
Một nhóm xây hệ thống lookup từ cấu hình không đổi sau startup, bạn cân nhắc immutable dictionary và frozen collections theo thời điểm tạo và số lần đọc như thế nào?
Một hệ thống cần merge hai dictionary có khóa trùng, bạn thiết kế chính sách ưu tiên giá trị hoặc báo lỗi thay vì dựa vào Add mặc định như thế nào?
Một lớp sử dụng equality comparer khác khi tạo HashSet và khi gọi Distinct, bạn giải thích vì sao kết quả unique có thể không nhất quán như thế nào?
Một ứng dụng chuyển từ List sang HashSet để tăng tốc membership nhưng lại cần cho phép các phần tử trùng có ý nghĩa nghiệp vụ, bạn phân tích trade-off correctness như thế nào?
Một nhóm chỉ đo độ phức tạp Big-O mà chưa đo kích thước thực tế, bạn thiết kế benchmark để so sánh cấu trúc dữ liệu trên tải điển hình như thế nào?
Khi đọc một biểu thức LINQ sử dụng Where và Select trên List<T>, bạn mô tả thứ tự xử lý từng phần tử và thời điểm kết quả được sinh ra như thế nào?
Một developer cho rằng khai báo query LINQ đã ngay lập tức lọc toàn bộ dữ liệu, bạn giải thích deferred execution của Where theo các thao tác cụ thể như thế nào?
Một chương trình tạo truy vấn Where rồi thêm phần tử vào List trước khi foreach, bạn dự đoán kết quả và phân tích vì sao dữ liệu nguồn mới ảnh hưởng thế nào?
Một truy vấn LINQ được enumerate hai lần và predicate có ghi log, bạn giải thích số lần predicate chạy và hệ quả của side effects như thế nào?
Một hàm nhận IEnumerable<Order> và gọi Count rồi foreach để xử lý, bạn phân tích khả năng nguồn bị duyệt nhiều lần và cách tránh như thế nào?
Một API nhận enumerable chỉ cho phép duyệt một lần từ stream, nhưng consumer gọi Any trước rồi lại foreach, bạn xây hợp đồng enumeration để tránh mất dữ liệu như thế nào?
Một nhóm thêm ToList ở giữa pipeline LINQ chỉ để debug, bạn xác định điểm materialization và ảnh hưởng tới bộ nhớ, thời điểm lỗi và giá trị dữ liệu như thế nào?
Một query Where().Select() được dùng bởi ToArray rồi ToList, bạn so sánh mục đích, cách lưu kết quả và chi phí cấp phát theo yêu cầu nào?
Một ứng dụng kiểm tra có phần tử thỏa điều kiện bằng Count(predicate) > 0, bạn giải thích khi nào Any(predicate) có thể dừng sớm và tiết kiệm chi phí như thế nào?
Một chương trình cần khẳng định mọi phần tử đều hợp lệ và đang dùng !Any(x => !Valid(x)), bạn so sánh với All về short-circuit và tính dễ đọc như thế nào?
Một truy vấn dùng First, FirstOrDefault, Single và SingleOrDefault trong các tình huống khác nhau, bạn xác định ý nghĩa về số phần tử và lỗi cần phân biệt như thế nào?
Một API dùng FirstOrDefault để tìm user nhưng default value bị coi là user hợp lệ, bạn tổ chức kiểm tra nullability hoặc sentinel như thế nào?
Một truy vấn dùng ElementAt trên một IEnumerable không hỗ trợ index trực tiếp, bạn phân tích số lần duyệt và tính phù hợp của contract dữ liệu như thế nào?
Một nhóm dùng Skip(n).Take(m) trên enumerable tính toán đắt đỏ, bạn phân tích số phần tử có thể phải đi qua trước khi tạo trang kết quả như thế nào?
Một pipeline gọi OrderBy trước Take(10), bạn phân biệt deferred execution với chi phí sắp xếp/buffering có thể phát sinh khi enumerate như thế nào?
Một ứng dụng sắp xếp theo tên rồi theo ngày bằng hai lời gọi OrderBy liên tiếp, bạn giải thích khác biệt với OrderBy rồi ThenBy về ưu tiên khóa sắp xếp như thế nào?
Một truy vấn dùng ThenBy với comparer phụ thuộc locale, bạn xác định tính ổn định của kết quả và khả năng tái lập giữa các môi trường như thế nào?
Một developer nghĩ OrderBy thực thi ngay khi được gọi, bạn mô tả điểm thực thi và loại công việc phải hoàn tất trước khi có phần tử kết quả đầu tiên như thế nào?
Một nguồn dữ liệu rất lớn nhưng truy vấn dùng Reverse, bạn phân tích nhu cầu buffering và khác biệt với duyệt ngược trên collection có index như thế nào?
Một truy vấn lấy Distinct từ danh sách object, bạn đánh giá equality comparer và chi phí cấu trúc hỗ trợ loại trùng trong quá trình enumerate như thế nào?
Một pipeline dùng DistinctBy theo customer ID nhưng cần giữ bản ghi mới nhất của mỗi khách, bạn thiết kế thứ tự chọn bản ghi và tính xác định như thế nào?
Một danh sách có các sản phẩm trùng mã nhưng giá khác nhau, bạn giải thích vì sao Distinct không tự giải quyết quy tắc chọn sản phẩm nào và phải biểu đạt nghiệp vụ như thế nào?
Một truy vấn có Where trước Select nhưng predicate lại phụ thuộc kết quả projection, bạn đánh giá khi nào thay đổi thứ tự toán tử vừa đúng logic vừa giảm chi phí như thế nào?
Một Select projection tạo object mới cho mỗi dòng trong một nguồn hàng triệu phần tử, bạn phân tích allocation và khi nào tránh materialize tất cả object như thế nào?
Một SelectMany được dùng để trải phẳng danh sách đơn hàng và dòng hàng, bạn giải thích số phần tử kết quả và cách giữ quan hệ parent-child trong projection như thế nào?
Một developer dùng Select thay vì SelectMany rồi nhận IEnumerable<IEnumerable<T>>, bạn xác định khi nào cần dữ liệu lồng nhau và khi nào cần flatten như thế nào?
Một danh sách cần loại bỏ giao dịch không hợp lệ trước khi tính tổng, bạn tổ chức Where và Sum để thể hiện điều kiện và tránh overflow như thế nào?
Một truy vấn dùng Sum trên kiểu int có thể vượt phạm vi, bạn lựa chọn kiểu tổng hợp, kiểm tra dữ liệu và chính sách overflow như thế nào?
Một tập số thập phân tài chính được tổng hợp bằng double, bạn đánh giá sai số biểu diễn và lựa chọn decimal trong LINQ như thế nào?
Một phép gọi Average trên sequence rỗng dẫn đến hành vi không mong muốn, bạn xác định cách biểu diễn không có dữ liệu và xử lý kết quả theo kiểu nullable như thế nào?
Một báo cáo cần Min/Max theo nhóm nhưng có nhóm rỗng, bạn thiết kế quy tắc mặc định và bảo đảm truy vấn không che lỗi dữ liệu như thế nào?
Một truy vấn dùng Aggregate cho phép tính không kết hợp và thứ tự nguồn thay đổi, bạn phân tích vì sao kết quả có thể khác và cách đặt invariant về thứ tự như thế nào?
Một nhóm dùng Aggregate để nối hàng nghìn chuỗi qua phép cộng, bạn đánh giá chi phí cấp phát và giải pháp phù hợp hơn như thế nào?
Một bộ lọc kết hợp nhiều điều kiện với && và || trong lambda, bạn giải thích short-circuit và tính đúng của dấu ngoặc trong predicate như thế nào?
Một truy vấn Where gọi API bên ngoài từ predicate, bạn đánh giá side effects, số lần enumerate và giới hạn của việc đưa I/O vào LINQ như thế nào?
Một chuỗi LINQ có nhiều phép toán nhưng không có terminal enumeration, bạn hướng dẫn cách debug xem phần nào thực sự đã chạy như thế nào?
Một ứng dụng sử dụng ToDictionary sau projection nhưng source có hai key trùng, bạn xác định hành vi lỗi và cách chọn chiến lược xử lý trùng như thế nào?
Một truy vấn chuyển dữ liệu sang ToLookup để truy vấn một key có nhiều values, bạn so sánh hợp đồng và thời điểm materialization với ToDictionary như thế nào?
Một module cần tạo HashSet từ một nguồn có thể lặp, bạn phân tích sự khác nhau giữa ToHashSet và Distinct().ToList() về mục tiêu sử dụng như thế nào?
Một ứng dụng phân trang kết quả tìm kiếm nhưng không có thứ tự sắp xếp cố định, bạn xác định vì sao Skip/Take có thể trả item lặp hoặc thiếu như thế nào?
Một truy vấn có Select sau Take nhưng projection rất nặng, bạn xác định yêu cầu nghiệp vụ nào cho phép giảm số projection thực thi như thế nào?
Một báo cáo cần lấy đúng ba khoản chi lớn nhất theo tháng, bạn tổ chức GroupBy, OrderByDescending và Take theo từng nhóm ra sao?
Một ứng dụng muốn tìm vị trí phần tử đầu tiên thỏa điều kiện trong một danh sách, bạn so sánh FindIndex với LINQ projection theo index và chi phí như thế nào?
Một pipeline dùng Concat để ghép hai nguồn nhưng người dùng nghĩ kết quả là tập hợp không trùng, bạn phân biệt Concat, Union và Distinct như thế nào?
Một hệ thống cần tìm các mã xuất hiện ở cả hai danh sách, bạn so sánh Intersect với join và lựa chọn comparer để giữ đúng ngữ nghĩa như thế nào?
Một service cần lấy các ID tồn tại trong nguồn A nhưng không có ở B, bạn phân tích Except và tác động của equality theo ID nghiệp vụ như thế nào?
Một truy vấn cần so hai danh sách theo đúng thứ tự, bạn phân biệt SequenceEqual với so sánh tập hợp và ảnh hưởng của comparer như thế nào?
Một developer dùng Zip để ghép hai sequence dài ngắn khác nhau, bạn giải thích phạm vi phần tử kết quả và cách phát hiện dữ liệu thiếu như thế nào?
Một chương trình chia stream sự kiện thành các lô bằng Chunk, bạn đánh giá kích thước lô, bộ nhớ tạm và vấn đề partial final chunk như thế nào?
Một nguồn log rất dài được lọc bằng TakeWhile, bạn xác định thời điểm dừng và khác biệt với Where cho các bản ghi phía sau điểm dừng như thế nào?
Một query dùng SkipWhile để bỏ header dữ liệu, nhưng điều kiện lặp xuất hiện lại sau này, bạn phân tích tác động tới các bản ghi sau khi đã bắt đầu yield như thế nào?
Một hàm dùng DefaultIfEmpty để thêm placeholder khi sequence rỗng, bạn phân biệt giá trị mặc định theo T và dữ liệu nghiệp vụ cần chọn rõ ràng như thế nào?
Một ứng dụng đang tạo List<T> từ deferred query rồi nguồn bị sửa giữa việc tính và duyệt, bạn phân tích snapshot semantics và thời điểm lấy dữ liệu như thế nào?
Một LINQ pipeline ghép nhiều iterator có side effects, bạn xác định cách tái cấu trúc thành các bước thuần khiết để kết quả dễ dự đoán như thế nào?
Một developer viết extension method cho IEnumerable<T> rồi giả định Count là O(1), bạn xác định điều kiện nào có thể tận dụng thông tin collection và khi nào phải duyệt như thế nào?
Một service cần báo cáo từng bản ghi lỗi thay vì throw ở phần tử đầu tiên trong Select, bạn thiết kế projection của kết quả thành công/thất bại như thế nào?
Một pipeline dùng select với index nhưng nguồn được sắp xếp lại giữa hai lần enumerate, bạn giải thích vì sao index không phải định danh ổn định của phần tử như thế nào?
Một báo cáo cần phân nhóm đơn hàng theo khách hàng và tính tổng tiền, bạn tổ chức GroupBy, Select và aggregate sao cho phản ánh đúng đơn vị nghiệp vụ như thế nào?
Một chương trình GroupBy trên IEnumerable rất lớn nhưng chỉ cần tổng từng nhóm, bạn đánh giá chi phí lưu từng nhóm và khả năng dùng dictionary aggregate một lượt như thế nào?
Một nhóm dùng GroupBy với key là object mutable, bạn giải thích tác động của equality và thay đổi key trong quá trình sử dụng grouping như thế nào?
Một truy vấn nhóm sản phẩm theo category nhưng category có null, bạn xác định chính sách nhóm null và cách biểu diễn nhãn trong báo cáo như thế nào?
Một ứng dụng cần nhóm theo cả khu vực và tháng, bạn lựa chọn composite key bằng anonymous type, tuple hoặc record và phân tích equality như thế nào?
Một chương trình đang GroupBy string theo comparer mặc định nhưng báo cáo muốn không phân biệt hoa thường, bạn xác định comparer nhất quán với nghiệp vụ như thế nào?
Một truy vấn GroupBy tạo nhiều nhóm nhưng người dùng cần thứ tự nhóm theo tổng doanh thu, bạn mô tả bước sắp xếp nhóm và phần tử trong nhóm như thế nào?
Một báo cáo cần đếm số khách hàng duy nhất theo tỉnh thay vì đếm số đơn hàng, bạn kết hợp GroupBy và Distinct theo customer ID như thế nào?
Một danh sách đơn hàng có các dòng trùng giá trị tiền nhưng không phải cùng giao dịch, bạn giải thích vì sao Distinct theo giá trước Sum sẽ làm sai nghiệp vụ như thế nào?
Một module cần tổng hợp các bản ghi theo ngày nhưng timestamp có timezone khác nhau, bạn xác định bước chuẩn hóa thời gian trước khi GroupBy như thế nào?
Một API trả dữ liệu chi tiết theo từng giao dịch và nhóm cần vẽ histogram, bạn chọn cách binning và biểu diễn grouping để tránh tạo quá nhiều nhóm như thế nào?
Một ứng dụng cần tìm khách hàng chưa phát sinh đơn hàng, bạn mô tả cách tạo left outer join trong LINQ bằng GroupJoin và DefaultIfEmpty như thế nào?
Một developer dùng Join giữa customers và orders rồi mất toàn bộ khách hàng không có đơn, bạn giải thích inner join semantics và yêu cầu bảo toàn bản ghi như thế nào?
Một truy vấn Join có nhiều đối tượng cùng khóa ở cả hai bên, bạn phân tích số dòng kết quả theo quan hệ nhiều-nhiều và rủi ro nhân bản số liệu như thế nào?
Một báo cáo ghép sản phẩm với danh sách tags rồi Sum giá sản phẩm, bạn xác định vì sao join làm tăng số dòng và cách tránh double counting như thế nào?
Một hệ thống cần join hai nguồn trong bộ nhớ với nhiều bản ghi, bạn so sánh nested loops với Enumerable.Join và tác động của hash lookup như thế nào?
Một ứng dụng so sánh hai mã khách hàng theo comparer không phân biệt hoa thường, bạn kiểm tra lựa chọn comparer trong Join và tính nhất quán với Dictionary như thế nào?
Một developer join bằng khóa anonymous type có các trường cùng tên nhưng khác thứ tự hoặc kiểu, bạn xác định điều kiện hai key selector phải tương thích như thế nào?
Một báo cáo muốn lấy toàn bộ dòng hàng của từng đơn hàng trong object parent, bạn phân biệt GroupJoin trả nhóm con với SelectMany làm phẳng dữ liệu như thế nào?
Một truy vấn có hai bảng và điều kiện lọc theo quyền tenant, bạn xác định bộ lọc nào phải áp dụng trước khi join để tránh đưa dữ liệu ngoài quyền vào kết quả như thế nào?
Một ứng dụng kết hợp List khách hàng local với Queryable đơn hàng từ database, bạn phân tích rủi ro kéo toàn bộ dữ liệu về memory trước khi join như thế nào?
Một báo cáo tính tổng sản phẩm theo từng kho sau khi nối với bảng ảnh sản phẩm, bạn tìm cách tách aggregation khỏi quan hệ một-nhiều để tránh số lượng sai như thế nào?
Một module cần kết hợp dữ liệu đến từ hai API bất đồng bộ chứ không phải hai collection local, bạn quyết định nơi join, snapshot và xử lý dữ liệu thiếu như thế nào?
Một truy vấn cần liên hệ bản ghi theo khoảng thời gian thay vì khóa bằng nhau, bạn phân tích vì sao Join mặc định không trực tiếp biểu diễn range join như thế nào?
Một ứng dụng xử lý bảng ánh xạ nhiều-nhiều và cần trả danh sách ID duy nhất theo user, bạn xây join và distinct sao cho không che lỗi mapping như thế nào?
Một nhóm kiểm thử Join chỉ bằng dữ liệu mỗi key có một hàng, bạn bổ sung trường hợp duplicate keys, missing keys và null như thế nào?
Một ứng dụng xuất báo cáo theo nhóm, nhưng GroupJoin giữ toàn bộ child groups trong memory, bạn cân nhắc streaming và chuyển aggregation về nguồn dữ liệu như thế nào?
Một pipeline cần kiểm tra chuỗi thay đổi theo nhóm nhưng lại GroupBy trước rồi xử lý, bạn xác định tác động của GroupBy tới thứ tự và ngữ nghĩa thời gian như thế nào?
Một báo cáo muốn lấy trạng thái mới nhất của từng đơn hàng, bạn xác định thứ tự theo timestamp và tie-breaker thay vì chỉ First sau GroupBy như thế nào?
Một bảng thống kê cần percentiles cho các nhóm lớn nhưng LINQ không có phép tổng hợp percentile tiêu chuẩn cho mọi provider, bạn chọn lớp xử lý và giới hạn chi phí như thế nào?
Một API trả một tập dữ liệu nhiều cấp và developer dùng nhiều SelectMany lồng nhau, bạn đánh giá khả năng dữ liệu bị nhân lên và cách kiểm tra cardinality như thế nào?
Một hệ thống ghi nhận doanh thu bằng decimal và có giao dịch hoàn tiền, bạn thiết kế grouping/aggregation bảo toàn dấu và quy tắc làm tròn như thế nào?
Khi một phương thức nhận IEnumerable<T>, bạn xác định những lời hứa tối thiểu về khả năng duyệt mà không giả định query có thể chạy nhiều lần như thế nào?
Một ứng dụng truyền IQueryable<T> từ tầng repository lên UI, bạn phân tích nguy cơ rò abstraction của provider và thời điểm thực thi không kiểm soát như thế nào?
Một team chuyển một query từ IQueryable<T> sang IEnumerable<T> giữa pipeline bằng AsEnumerable, bạn giải thích ranh giới chọn overload của Enumerable và Queryable như thế nào?
Một service gọi AsQueryable trên một List<T> rồi cho rằng truy vấn sẽ được dịch thành SQL, bạn phân biệt LINQ to Objects với provider-backed IQueryable như thế nào?
Một API xây biểu thức lambda cho Where trên IQueryable, bạn giải thích sự khác nhau giữa Func<T,bool> và Expression<Func<T,bool>> ở khả năng dịch truy vấn như thế nào?
Một developer truyền một phương thức C# tùy ý vào Where trên database IQueryable rồi nhận lỗi không thể dịch, bạn thiết kế biểu thức provider hỗ trợ hoặc ranh giới xử lý client ra sao?
Một ứng dụng dùng ToList trước Where trên IQueryable, bạn phân tích vì sao việc chuyển bộ lọc sang memory thay đổi chi phí mạng và bộ nhớ như thế nào?
Một repository trả IQueryable còn DbContext bị Dispose trước khi caller enumerate, bạn xác định điểm lifetime không khớp và cách thiết kế materialization boundary như thế nào?
Một phương thức tạo IQueryable rồi bỏ qua kết quả sau khi thoát request scope, bạn xác định cách kiểm tra truy vấn thật sự được thực thi khi nào như thế nào?
Một team thêm Include cho tất cả quan hệ vào query nhưng chỉ cần hai field, bạn so sánh Select projection với eager loading toàn bộ entity như thế nào?
Một API dùng Select lấy DTO từ IQueryable nhưng helper method trong projection có logic không dịch được, bạn xác định phần nào có thể thực thi server/client và cách kiểm chứng như thế nào?
Một ứng dụng gọi OrderBy trên IQueryable theo cột đã có index, bạn phân biệt chi phí sắp xếp ở database với Enumerable.OrderBy trong memory như thế nào?
Một trang báo cáo dùng GroupBy trên IQueryable và nhận SQL khác mong đợi, bạn kiểm tra khả năng dịch GroupBy theo provider/phiên bản và dạng projection như thế nào?
Một hệ thống dùng ToDictionary trên IQueryable và kỳ vọng provider thực hiện toàn bộ phép tạo dictionary trong SQL, bạn giải thích ranh giới materialization như thế nào?
Một API dùng Any trên IQueryable với filter trong database, bạn phân tích cơ hội dùng existence query thay vì chuyển toàn bộ hàng về client như thế nào?
Một ứng dụng dùng Count trên IQueryable sau Include không cần thiết, bạn xem xét cấu trúc expression và SQL sinh ra trước khi đánh giá chi phí như thế nào?
Một service trả IQueryable từ nhiều phương thức nối tiếp, khiến caller có thể bổ sung Where tùy ý, bạn thiết kế contract để giới hạn projection và quyền truy cập như thế nào?
Một ứng dụng có hai provider LINQ khác nhau cho database và search engine, bạn xác định vì sao cùng biểu thức C# có thể không được hỗ trợ giống nhau như thế nào?
Một project thay đổi provider và phát hiện StringComparison overload không được dịch, bạn tổ chức bộ kiểm thử translation compatibility như thế nào?
Một API dùng Regex.IsMatch trong Where trên IQueryable rồi lỗi runtime, bạn đánh giá các phép toán tương đương mà provider có thể dịch và cách chọn ranh giới client ra sao?
Một truy vấn gọi AsEnumerable quá sớm rồi Skip/Take phía sau, bạn tính toán lượng dữ liệu có thể bị đọc và nơi pagination thật sự xảy ra như thế nào?
Một team đưa mọi truy vấn ra IQueryable để trì hoãn xử lý nhưng log lỗi phát sinh rất xa điểm xây query, bạn cân nhắc materialization boundary rõ ràng như thế nào?
Một phương thức nhận IEnumerable<T> nhưng có lúc caller truyền IQueryable<T> đã được upcast, bạn phân tích hệ quả của static type tới overload resolution của LINQ extension methods như thế nào?
Một thư viện nhận Expression<Func<T,bool>> để tạo query linh hoạt nhưng người gọi cần thực thi trên List<T>, bạn thiết kế khả năng compile expression và giới hạn chi phí như thế nào?
Một API cho phép ghép nhiều dynamic filters bằng expression trees, bạn xác định cách giữ parameter scope và tránh Invoke expression không được provider dịch như thế nào?
Một module cần logging SQL sinh từ IQueryable nhưng không muốn chạy truy vấn hai lần, bạn phân biệt inspect expression/query text với thực thi kết quả như thế nào?
Một ứng dụng dùng AsNoTracking cho danh sách read-only, bạn giải thích trade-off giữa tracking, identity resolution và chi phí memory khi truy vấn nhiều entity như thế nào?
Một endpoint load đơn và customer nhưng serializer truy cập navigation property của từng đơn, gây N+1 queries, bạn chọn projection hoặc eager loading và đo query count như thế nào?
Một báo cáo dùng Include cho nhiều collection khiến số dòng SQL bùng nổ do Cartesian product, bạn đánh giá split query và cấu trúc projection như thế nào?
Một ứng dụng phân trang dữ liệu có Include collections và nhiều bản ghi cùng sort key, bạn xác định yêu cầu ordering unique khi dùng split queries hoặc paging như thế nào?
Một truy vấn LINQ cần dịch date grouping sang timezone doanh nghiệp, bạn xác định phép chuyển đổi nên xử lý ở provider hay sau materialization như thế nào?
Một API dùng string functions trong Where và hiệu năng giảm vì không tận dụng index, bạn kiểm tra SQL dịch ra và execution plan trước khi đổi C# như thế nào?
Một ứng dụng dùng Contains trên danh sách ID rất lớn trong IQueryable, bạn đánh giá cách provider dịch tập ID và giới hạn tham số truy vấn như thế nào?
Một endpoint xây predicate theo dữ liệu từ người dùng, bạn bảo đảm filter tenant do server kiểm soát không bị lược bỏ khi ghép expression như thế nào?
Một nhóm dùng LINQ dynamic sorting bằng string từ client, bạn xác định danh sách field cho phép và cách kiểm tra đầu vào trước khi tạo expression như thế nào?
Một API đọc dữ liệu mới ngay sau SaveChanges nhưng query chạy trên read replica chậm đồng bộ, bạn phân biệt logic LINQ với mức nhất quán của nguồn dữ liệu như thế nào?
Một team mong IQueryable luôn bất biến nhưng DbContext có tracking và thay đổi state, bạn xác định tác động của context lifetime lên materialized entities như thế nào?
Một ứng dụng gọi ToListAsync trên IQueryable nhưng sau đó đổi sang AsEnumerable và không thể dùng overload async như trước, bạn phân tích ranh giới provider async như thế nào?
Một endpoint trả IAsyncEnumerable<T> từ truy vấn database, bạn xác định ai sở hữu DbContext và thời gian sống của kết nối trong lúc stream response như thế nào?
Một service nhận IQueryable nhưng bị enumerate trong background task sau khi request kết thúc, bạn xác định cách chuyển thành dữ liệu sở hữu hoặc tạo scope thực thi mới như thế nào?
Một query database dùng SingleAsync để xác minh ID duy nhất, bạn đánh giá lỗi multiple matches và yêu cầu unique constraint trong dữ liệu như thế nào?
Một ứng dụng thêm ToList ở nhiều tầng nhằm tránh deferred execution, bạn tìm điểm materialization thích hợp nhất theo quyền sở hữu dữ liệu và chi phí như thế nào?
Một controller trả IEnumerable<T> được xây bằng yield return nhưng nguồn đã bị Dispose, bạn phân tích thời điểm phần thân iterator bắt đầu chạy và cách giữ tài nguyên như thế nào?
Một iterator method dùng yield return và block finally để giải phóng stream, bạn giải thích khi nào enumerator được Dispose nếu consumer dừng duyệt sớm như thế nào?
Một hàm iterator được gọi để tạo IEnumerable nhưng tham số input không hợp lệ, bạn xác định vì sao lỗi có thể chỉ xuất hiện khi MoveNext và cách kiểm tra sớm như thế nào?
Một nguồn IEnumerable được tạo bởi đọc file từng dòng, nhưng gọi Count rồi foreach gây đọc file hai lượt, bạn đánh giá tính chính xác khi nội dung file đổi giữa hai lượt như thế nào?
Một enumerable có side effect xóa khỏi queue sau mỗi lần yield, nhưng consumer thử enumerate lại, bạn phân tích vì sao không thể coi mọi IEnumerable là collection có thể lặp lại như thế nào?
Một báo cáo gọi ToArray trên một nguồn quá lớn, khiến peak memory tăng, bạn xác định cách chuyển sang xử lý streaming hoặc phân lô như thế nào?
Một API cần duyệt dữ liệu nhiều lần cho các phép tính độc lập, bạn thiết kế lúc nào chụp snapshot một lần thay vì lặp lại query nguồn như thế nào?
Một hệ thống log một deferred query rồi enumerate query để trả response, khiến cùng predicate được chạy lại khi logging đếm item, bạn xác định chỗ nào cần lưu kết quả như thế nào?
Một pipeline dùng GroupBy trên iterator đọc file và mong xuất nhóm đầu tiên ngay lập tức, bạn phân tích giới hạn streaming của grouping trong LINQ to Objects như thế nào?
Một truy vấn dùng OrderBy trên luồng vô hạn các event, bạn giải thích vì sao sort toàn bộ không thể hoàn tất để phát kết quả và lựa chọn windowed processing như thế nào?
Một nguồn IAsyncEnumerable<T> phát sinh dữ liệu theo mạng, bạn phân biệt await foreach với foreach trên IEnumerable theo nhịp tiêu thụ và I/O như thế nào?
Một API xử lý IAsyncEnumerable với CancellationToken nhưng consumer ngắt kết nối, bạn thiết kế lan truyền cancellation và cleanup nguồn như thế nào?
Một async iterator mở StreamReader và yield dữ liệu từng batch, bạn xác định cách bảo đảm giải phóng stream khi consumer break sớm như thế nào?
Một team chuyển dữ liệu từ IAsyncEnumerable sang List bằng cách tích lũy tất cả rồi mới render, bạn đánh giá lợi ích và chi phí đánh mất streaming như thế nào?
Một pipeline async trả task cho từng item rồi gọi Task.WhenAll trên triệu item, bạn xác định rủi ro allocation và giới hạn concurrency thay thế như thế nào?
Một phép chiếu LINQ dùng async lambda trả Task<Result>, nhưng developer nghĩ Enumerable.Select tự await, bạn phân biệt tập task với kết quả đã hoàn thành như thế nào?
Một ứng dụng xử lý hàng trăm tệp song song và muốn giữ thứ tự output, bạn xác định chiến lược buffering và ordering với tác vụ bất đồng bộ như thế nào?
Một enumerable đọc dữ liệu từ socket khi foreach, nhưng code gọi ToList sau khi socket đã đóng, bạn thiết kế ownership và thời điểm enumerate như thế nào?
Một API streaming dữ liệu nhiều trang gặp lỗi ở trang cuối sau khi đã gửi một phần response, bạn xác định cách xử lý partial success và hợp đồng client như thế nào?
Một service dùng lazy LINQ query trong cache nhưng nguồn có thể biến mất, bạn quyết định cache query recipe hay cache materialized snapshot theo tiêu chí nào?
Một pipeline có nhiều Select/Where nhưng thời gian thực thi chậm, bạn phân biệt chi phí enumerator composition với chi phí predicate/projection để tối ưu như thế nào?
Một công cụ benchmark dùng Stopwatch cho khai báo query mà không enumerate, bạn thiết kế phép đo bao trọn execution và materialization như thế nào?
Một truy vấn được đo lần đầu chậm vì JIT hoặc compilation provider, bạn tách cold-start và steady-state latency để so sánh như thế nào?
Một ứng dụng sử dụng LINQ trong vòng lặp cực nóng, bạn đánh giá allocation của closure, delegate và enumerator trước khi chuyển sang for loop như thế nào?
Một lambda trong LINQ capture biến từ scope ngoài, bạn phân tích khi nào closure được cấp phát và giá trị biến được đọc lúc enumerate như thế nào?
Một vòng lặp tạo nhiều deferred queries capture biến có thể thay đổi, bạn thiết kế test để phát hiện sai kết quả do closure và thời điểm enumeration như thế nào?
Một API nhận predicate Func<T,bool> và lưu nó để chạy sau, bạn xác định lifetime của những object được capture và nguy cơ leak như thế nào?
Một collection lớn được sắp xếp nhiều lần theo cùng khóa trong các nhánh LINQ, bạn đánh giá khi nào tiền tính key hoặc cache thứ tự có lợi như thế nào?
Một báo cáo cần join dữ liệu lớn từ hai nguồn khác nơi lưu, bạn tính chi phí di chuyển dữ liệu, materialization và khả năng pushdown xuống source như thế nào?
Một query Where trước Join có thể giảm số phần tử tham gia, bạn phân tích điều kiện logic cho phép predicate pushdown mà vẫn giữ semantics như thế nào?
Một nhóm thấy query LINQ ngắn hơn nên tin luôn nhanh hơn for loop, bạn thiết kế benchmark công bằng trên cùng dataset, kiểu dữ liệu và kết quả như thế nào?
Một pipeline Distinct sử dụng comparer phức tạp và tốn CPU, bạn xác định cách profile GetHashCode/Equals và giảm chi phí tạo key như thế nào?
Một hệ thống truyền một IEnumerable qua ba tầng, tầng nào cũng gọi ToList, bạn tìm bản đồ các điểm materialize và cách loại copy thừa như thế nào?
Một app cần trả vài chục item nhưng API lấy hàng triệu dòng rồi lọc bằng Enumerable.Where, bạn xác định điều kiện để đưa filter, sort và Take xuống database như thế nào?
Một ứng dụng truy vấn chỉ để lấy ba cột nhưng đang materialize toàn bộ entity lớn, bạn thiết kế projection và đo allocation/SQL payload như thế nào?
Một luồng dữ liệu có thể vô hạn nhưng nhà phát triển gọi Last hoặc Count mà không đặt điều kiện dừng, bạn xác định contract giới hạn dữ liệu trước khi dùng toán tử như thế nào?
Một chức năng autocomplete gọi LINQ trên danh sách lớn mỗi lần gõ, bạn đánh giá indexing, debounce, cache và độ trễ trải nghiệm như thế nào?
Một endpoint sử dụng Skip cho trang thứ một triệu trên SQL database, bạn phân tích chi phí offset và khi nào chuyển sang keyset pagination như thế nào?
Một API cần trả trang dữ liệu có kết quả ổn định trong lúc nhiều record được chèn, bạn xác định ordering tie-breaker và consistency model như thế nào?
Một truy vấn nhóm dữ liệu có kết quả đúng nhưng sử dụng nhiều bộ nhớ, bạn xác định số nhóm, cardinality key và chi phí lookup trước khi đổi cấu trúc như thế nào?
Một service C# chạy trong container RAM thấp và dùng nhiều ToList cho các query trung gian, bạn thiết kế giới hạn memory budget và stress test như thế nào?
Một bài test dựa vào thứ tự phần tử khi enumerate HashSet rồi thất bại trên runtime mới, bạn xác định cách thay đổi assertion và biểu diễn thứ tự có chủ đích như thế nào?
Một truy vấn LINQ trên nullable reference types nhận dữ liệu thiếu field, bạn xác định chính sách null filtering, grouping và project DTO an toàn như thế nào?
Một query có thể throw khi gọi property trên phần tử null, nhưng lỗi chỉ xuất hiện khi enumerate, bạn tổ chức test và nơi bắt exception phù hợp như thế nào?
Một API chuyển đổi object sang DTO rồi dùng Distinct, nhưng DTO không có equality theo khóa nghiệp vụ, bạn đánh giá custom comparer hoặc DistinctBy như thế nào?
Một đội chuyển từ Enumerable.Join sang Queryable.Join và nhận kết quả SQL khác với test local về xử lý null, bạn kiểm tra semantic khác biệt giữa C# và database ra sao?
Một chương trình sắp xếp chuỗi theo culture mặc định trong memory nhưng database có collation khác, bạn thiết kế test cross-provider về ordering như thế nào?
Một truy vấn dùng ToLower trong key selector để join không phân biệt hoa thường, bạn cân nhắc collation, indexing và normalization thay vì biến đổi mọi dòng như thế nào?
Một API yêu cầu số lượng bản ghi chính xác, nhưng query Count và page data được chạy ở hai thời điểm khác nhau, bạn xác định mức nhất quán cần thiết như thế nào?
Một ứng dụng tính tổng tiền theo từng người dùng nhưng dữ liệu nguồn được cập nhật giữa hai lượt enumerate, bạn thiết kế snapshot hoặc transaction boundary như thế nào?
Một nhóm dùng IQueryable kéo dài tới tầng presentation và bug chỉ xuất hiện khi view render, bạn tổ chức logging và trách nhiệm query execution ở tầng nào?
Một repository muốn ngăn SQL queries không kiểm soát bằng cách trả DTO đã materialized, bạn đánh giá đánh đổi giữa tính linh hoạt và khả năng dự đoán tài nguyên như thế nào?
Một hệ thống có hàng nghìn bản ghi trùng khóa nhưng ToDictionary throw khi chạy production, bạn thiết kế dữ liệu kiểm thử và chiến lược xử lý duplicate dựa trên nghiệp vụ như thế nào?
Một báo cáo dùng GroupBy nhưng số tổng khác query SQL viết tay, bạn kiểm tra filter, join cardinality, null semantics và phép làm tròn theo thứ tự nào?
Một API truy vấn người dùng theo danh sách ID với Contains nhưng tài khoản ngoài tenant cũng có ID trong danh sách, bạn thiết kế filter quyền trước projection như thế nào?
Một hệ thống xuất CSV từ IAsyncEnumerable và client hủy giữa chừng, bạn xác định cách đóng nguồn, ghi log partial output và không giữ kết nối như thế nào?
Một dự án có nhiều LINQ queries lồng nhau gây N+1 với database, bạn thiết kế kiểm thử giới hạn số SQL commands và bộ fixture nhiều quan hệ như thế nào?
Một nhóm tối ưu LINQ bằng cách thêm AsParallel vào mọi query trên List, bạn phân tích chi phí phối hợp, thứ tự và side effects trước khi dùng PLINQ như thế nào?
Một pipeline PLINQ tính tổng bằng phép toán không kết hợp chính xác trên floating point, bạn đánh giá tính xác định của kết quả và chiến lược sai số như thế nào?
Một chương trình sử dụng AsParallel để gọi một service không thread-safe từ Select, bạn kiểm tra ranh giới an toàn đồng thời và cơ chế giới hạn mức song song như thế nào?
Một API xuất dữ liệu cần giữ đúng thứ tự đầu vào nhưng dùng PLINQ, bạn phân biệt AsOrdered và chi phí bảo toàn ordering như thế nào?
Một hệ thống xử lý hàng triệu bản ghi với LINQ và thường xuyên chịu GC pause, bạn thiết kế phép đo allocation, retained heap, query duration và throughput như thế nào?
Một team muốn refactor một truy vấn LINQ dài khó đọc thành các bước được đặt tên, bạn giữ deferred execution và bảo đảm không thêm materialization vô ý như thế nào?
Một thư viện cung cấp extension methods trên IEnumerable và IQueryable có cùng tên, bạn thiết kế API để caller hiểu rõ ranh giới execution provider như thế nào?
Một code review thấy lambda predicate có side effects như cập nhật bộ đếm hoặc sửa collection nguồn, bạn xác định cách viết lại để truy vấn thuần khiết và dễ kiểm thử như thế nào?
Một dự án muốn cache truy vấn LINQ nhưng đầu vào là IQueryable phụ thuộc DbContext đã hết lifetime, bạn xác định nên cache expression specification hay dữ liệu materialized như thế nào?
Một ứng dụng có query được dùng lại trong nhiều request nhưng các filter người dùng khác nhau, bạn đánh giá cách cache an toàn không trộn dữ liệu giữa user/tenant như thế nào?
Một team muốn cung cấp một thư viện LINQ helpers cho nhiều dự án, bạn xác định yêu cầu về comparer, nullability, deferred execution, cancellation và side effects phải tài liệu hóa như thế nào?
Một ứng dụng C# chuẩn bị bàn giao có nhiều lỗi hiệu năng LINQ, bạn thiết kế checklist review gồm collection choice, query provider, materialization, repeated enumeration và query plan như thế nào?
Một bộ test hiện chỉ xác minh giá trị cuối của truy vấn mà chưa kiểm tra số lần duyệt hay thời điểm thực thi, bạn bổ sung kiểm thử bằng counting enumerable và nguồn có side effect như thế nào?
Một dịch vụ dữ liệu cần chứng minh thay đổi LINQ không làm đổi kết quả ở các trường hợp null, duplicate, empty, ordering và concurrent updates, bạn xây ma trận regression test như thế nào?
Một endpoint đọc dữ liệu có SLA chặt, bạn xác định những điểm cần đo từ expression construction, database time, streaming, materialization đến serialization như thế nào?
Một nhóm dự định chuyển các truy vấn từ LINQ to Objects sang Entity Framework Core, bạn lập kế hoạch đối chiếu các toán tử, comparer và phương thức không dịch được như thế nào?
Một ứng dụng dùng chung cùng truy vấn cho dữ liệu trong memory và IQueryable provider, bạn đánh giá khả năng dùng expression thuần và bộ thử tương thích giữa hai kiểu nguồn như thế nào?
Một thư viện cần hỗ trợ xử lý danh sách nhỏ nhanh và nguồn dữ liệu truy vấn lớn hiệu quả, bạn thiết kế API overload hoặc abstraction để tránh vô tình materialize toàn bộ dữ liệu như thế nào?
