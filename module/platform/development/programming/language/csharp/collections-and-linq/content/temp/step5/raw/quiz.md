Cần thêm hàng nghìn phần tử vào cuối và truy cập theo chỉ số thường xuyên; chọn collection nào?
A. LinkedList<T> hỗ trợ mảng động và truy cập index.
B. List<T> hỗ trợ mảng động và truy cập index.
C. HashSet<T> hỗ trợ mảng động và truy cập index.
D. Queue<T> hỗ trợ mảng động và truy cập index.
Đáp án đúng: B

Một bảng chỉ có 12 mức thuế, kích thước không đổi sau khởi tạo; kiểu lưu nào phù hợp?
A. List<T> có độ dài cố định từ lúc tạo.
B. T[] có độ dài cố định từ lúc được tạo.
C. Queue<T> có độ dài cố định từ lúc tạo.
D. Dictionary<T> có độ dài cố định từ lúc tạo.
Đáp án đúng: B

Một API cần kiểm tra nhanh một mã có trong tập mã cấm, không cần thứ tự; dùng gì?
A. List<string> cho thao tác truy cập index.
B. Queue<string> cho thao tác lấy đầu hàng.
C. Stack<string> cho thao tác lấy trên đỉnh.
D. HashSet<string> cho thao tác membership.
Đáp án đúng: D

Tính năng Undo phải lấy thao tác vừa lưu gần nhất đầu tiên; cấu trúc nào phù hợp?
A. Stack<Command> với Push và Pop.
B. Queue<Command> với Enqueue và Dequeue.
C. List<Command> với Add và RemoveAt(0).
D. HashSet<Command> với Add và Remove.
Đáp án đúng: A

HashSet<T>.Add được gọi với phần tử đã tồn tại thì kết quả gì?
A. Trả true và thêm một bản sao mới.
B. Trả false và không tăng số phần tử.
C. Ném ArgumentException vì key trùng.
D. Trả null và xóa phần tử đang có.
Đáp án đúng: B

Dictionary có thể thiếu khóa, cần đọc value an toàn không ném KeyNotFoundException; dùng gì?
A. ContainsValue trả bool và giá trị out.
B. Add trả bool và giá trị out.
C. TryGetValue trả bool và giá trị out.
D. Remove trả bool và giá trị out.
Đáp án đúng: C

Dictionary.Add được gọi với khóa đã tồn tại; hành vi nào đúng?
A. Ghi đè giá trị đang nằm trong map.
B. Ném ArgumentException về key trùng.
C. Bỏ qua lệnh và trả về false.
D. Gộp hai giá trị thành một danh sách.
Đáp án đúng: B

Cần thử thêm key vào Dictionary mà không ghi đè value cũ; dùng gì?
A. Indexer trả false khi key đã có.
B. Add trả false khi key đã có.
C. TryAdd trả false khi key đã có.
D. Clear trả false khi key đã có.
Đáp án đúng: C

Đã biết số item dự kiến của List<T> rất lớn; cách nào giúp tránh tăng capacity nhiều lần?
A. EnsureCapacity hoặc gán Capacity trước.
B. TrimExcess hoặc Sort trước lúc thêm.
C. RemoveRange hoặc BinarySearch trước.
D. Reverse hoặc FindIndex trước lúc thêm.
Đáp án đúng: A

Một API nhận IReadOnlyList<T> rồi kết luận nguồn không thể bị sửa ở nơi khác; điều gì sai?
A. Giao diện chỉ đọc không khiến nguồn bất biến.
B. Giao diện chỉ đọc tự tạo snapshot hoàn chỉnh.
C. Giao diện chỉ đọc khóa nguồn vĩnh viễn.
D. Giao diện chỉ đọc ngăn mọi cập nhật khác.
Đáp án đúng: A

ReadOnlyCollection<T> bọc một List<T>, sau đó list nguồn thêm item; wrapper có thể ra sao?
A. Giữ snapshot cũ không bao giờ đổi.
B. Tự ngừng hoạt động khi list thay đổi.
C. Ném exception khi list nguồn thay đổi.
D. Phản ánh thay đổi của list nguồn.
Đáp án đúng: D

List được chuyển thành array qua ToArray rồi List thêm item; array mới ra sao?
A. Không tự tăng theo List đã thay đổi.
B. Tự tăng kích thước cùng List ban đầu.
C. Trở thành view trực tiếp trên List cũ.
D. Không còn đọc được khi List bị sửa.
Đáp án đúng: A

Hai Customer khác object nhưng cùng ID được thêm HashSet; điều gì quyết định coi chúng trùng?
A. EqualityComparer<T> cho so sánh và hash.
B. Comparer<T> cho thứ tự sắp xếp key.
C. ToString() luôn tạo khóa của HashSet.
D. ReferenceEquals luôn thay mọi comparer.
Đáp án đúng: A

Một Dictionary có key mutable được sửa trường dùng trong GetHashCode; hậu quả nào dễ gặp?
A. Map tự cập nhật bucket khi key đổi.
B. Map luôn quét toàn bộ khóa để tìm.
C. Lookup có thể không tìm được key cũ.
D. Key tự thành immutable khi thêm.
Đáp án đúng: C

Dùng foreach duyệt List<T> và gọi Add trong chính lượt duyệt; điều gì thường xảy ra?
A. Enumerator tự duyệt item vừa được thêm.
B. Enumerator báo collection bị sửa đổi.
C. Enumerator dùng snapshot của list ban đầu.
D. Enumerator chuyển sang indexer an toàn.
Đáp án đúng: B

Hàm dùng yield return trả IEnumerable<T> nhưng caller chưa foreach; trạng thái nào đúng?
A. Mọi giá trị yield đã được tính hết.
B. Dữ liệu đã được tự động đưa vào array.
C. Iterator luôn chạy ngay khi gọi hàm.
D. Thân iterator chưa chạy đến các yield.
Đáp án đúng: D

Một iterator thực hiện yield break khi nhận tín hiệu dừng; tác dụng gì?
A. Bỏ item hiện tại rồi tiếp tục item sau.
B. Thêm một item null trước khi kết thúc.
C. Ném exception cho các consumer.
D. Kết thúc lượt duyệt tại vị trí hiện tại.
Đáp án đúng: D

Hàm yield tạo số ngẫu nhiên mỗi lần duyệt, caller foreach hai lượt; điều gì đáng chú ý?
A. Lượt hai luôn đọc cache của lượt đầu.
B. Hai lượt có thể tạo dữ liệu khác nhau.
C. IEnumerable chỉ cho phép một lần foreach.
D. Dữ liệu luôn bất biến từ khi khai báo.
Đáp án đúng: B

Hàm iterator mở file trong using và yield từng dòng, caller ngừng foreach giữa chừng; cần điều gì?
A. Enumerator tự flush file sau mỗi yield.
B. Enumerator được Dispose để đóng stream.
C. Enumerator chỉ đóng khi gọi ToArray.
D. Enumerator phải đọc hết file mới đóng.
Đáp án đúng: B

Một API chỉ cần đọc lần lượt item, không sửa hoặc truy cập index; tham số nào linh hoạt nhất?
A. List<T> nhận mọi nguồn hỗ trợ foreach.
B. T[] nhận mọi nguồn hỗ trợ foreach.
C. IEnumerable<T> nhận nhiều nguồn duyệt.
D. Dictionary<T> nhận mọi nguồn duyệt.
Đáp án đúng: C

IReadOnlyCollection<T> có đặc tính nào thêm so với IEnumerable<T>?
A. Cung cấp Add ngay trong giao diện.
B. Cung cấp Count ngay trong giao diện.
C. Cung cấp Sort ngay trong giao diện.
D. Cung cấp FindIndex trong giao diện.
Đáp án đúng: B

Một API nhận IEnumerable<T> rồi dùng chỉ số để đọc item thứ 500; điều gì cần lưu ý?
A. IEnumerable luôn có indexer nhanh.
B. IEnumerable luôn là array liên tục.
C. IEnumerable luôn là List<T> thực.
D. IEnumerable không cam kết có indexer.
Đáp án đúng: D

List được truyền dưới kiểu IEnumerable rồi thêm item vào List trước foreach; kết quả có thể thế nào?
A. Lượt duyệt có thể thấy phần tử mới.
B. Ép kiểu đã tạo bản sao List ban đầu.
C. IEnumerable khóa List chống cập nhật.
D. Lượt duyệt luôn bỏ mọi item mới.
Đáp án đúng: A

Một API trả iterator đọc file nhưng file đóng trước lúc caller duyệt; nguy cơ nào?
A. Iterator tự giữ file mở tới khi GC.
B. IEnumerable đã đọc hết file khi trả.
C. Iterator tự mở lại file bị đóng.
D. Duyệt muộn có thể gặp nguồn đã đóng.
Đáp án đúng: D

Code gọi Count và foreach trên iterator có side effect gửi request; điều gì cần kiểm tra?
A. Count luôn chỉ đọc property Count sẵn.
B. foreach dùng lại dữ liệu Count cache.
C. Count tự biến iterator thành array.
D. Có thể có hai lượt duyệt và request lặp.
Đáp án đúng: D

Chỉ cần lấy 10 item đầu phù hợp từ nguồn lớn; pipeline nào có thể dừng đọc sớm?
A. Where(predicate).Take(10) trên nguồn tuần tự.
B. OrderBy(key).Take(10) luôn dừng ở 10.
C. GroupBy(key).Take(10) luôn dừng ở 10.
D. ToList().Take(10) chỉ đọc 10 item.
Đáp án đúng: A

Muốn chuyển danh sách User thành dãy tên tương ứng; dùng gì?
A. Where chiếu user thành tên người dùng.
B. Select chiếu user thành tên người dùng.
C. Distinct chiếu user thành tên người dùng.
D. Skip chiếu user thành tên người dùng.
Đáp án đúng: B

Một Order có nhiều OrderLine, cần dãy phẳng toàn bộ OrderLine; dùng gì?
A. Select giữ một dãy con cho mỗi order.
B. GroupBy gom line thành nhóm theo order.
C. SelectMany trải phẳng các dãy con.
D. Join ghép hai dãy theo khóa dữ liệu.
Đáp án đúng: C

Cần sắp xếp đơn hàng theo ngày giảm dần bằng khóa chính; dùng gì?
A. ThenByDescending theo ngày đơn.
B. Reverse theo ngày đơn khi chưa sort.
C. SkipWhile theo ngày đơn được chọn.
D. OrderByDescending theo ngày đơn.
Đáp án đúng: D

Muốn sắp nhân viên theo phòng ban rồi theo tên trong mỗi phòng; toán tử thứ hai là gì?
A. OrderBy thêm khóa sắp xếp thứ cấp.
B. ThenBy thêm khóa sắp xếp thứ cấp.
C. Reverse thêm khóa sắp xếp thứ cấp.
D. Distinct thêm khóa sắp xếp thứ cấp.
Đáp án đúng: B

Đã dùng OrderBy(Dept) rồi thêm OrderBy(Name) trên cùng query; hành vi nào đúng?
A. OrderBy sau giữ Dept là khóa chính.
B. OrderBy sau thiết lập khóa chính mới.
C. OrderBy sau hoạt động như ThenBy.
D. OrderBy sau chỉ đổi dữ liệu trong Dept.
Đáp án đúng: B

Muốn tạo mỗi Customer kèm một nhóm tất cả Order của họ; dùng gì?
A. GroupJoin tạo nhóm theo khóa nối.
B. Join luôn tạo đúng một order cho key.
C. Zip tạo nhóm theo khóa nối.
D. Intersect tạo nhóm theo khóa nối.
Đáp án đúng: A

Có hai dãy, muốn ghép từng cặp theo vị trí đến hết dãy ngắn hơn; dùng gì?
A. Join ghép item cùng vị trí.
B. Zip ghép item cùng vị trí.
C. Union ghép item cùng vị trí.
D. SelectMany ghép item cùng vị trí.
Đáp án đúng: B

Muốn nối hai dãy và vẫn giữ mọi item bị trùng; dùng gì?
A. Union nối hai dãy và giữ item trùng.
B. Intersect nối hai dãy và giữ item trùng.
C. Except nối hai dãy và giữ item trùng.
D. Concat nối hai dãy và giữ item trùng.
Đáp án đúng: D

Cần hợp các giá trị từ hai dãy và loại trùng theo equality; dùng gì?
A. Concat kết hợp hai tập phần tử.
B. Zip kết hợp hai tập phần tử.
C. Union kết hợp hai tập phần tử.
D. Join kết hợp hai tập phần tử.
Đáp án đúng: C

Cần các ID trong dãy A mà không nằm trong dãy B; dùng gì?
A. Except trả hiệu của tập A trừ B.
B. Intersect trả hiệu của tập A trừ B.
C. Union trả hiệu của tập A trừ B.
D. Concat trả hiệu của tập A trừ B.
Đáp án đúng: A

Một dãy có bản ghi trùng theo equality, cần giữ giá trị duy nhất; dùng gì?
A. Reverse loại item trùng nhau.
B. Distinct loại item trùng nhau.
C. SkipWhile loại item trùng nhau.
D. SelectMany loại item trùng nhau.
Đáp án đúng: B

Gọi All(predicate) với dãy hoàn toàn rỗng; kết quả nào đúng?
A. Trả true vì không có item vi phạm.
B. Trả false vì không có item nào.
C. Ném exception do không có item đầu.
D. Trả default(T) của item trong dãy.
Đáp án đúng: A

Cần đúng một Customer phù hợp và phải báo lỗi nếu có hai kết quả; dùng gì?
A. First yêu cầu đúng một phần tử.
B. Single yêu cầu đúng một phần tử.
C. Last yêu cầu đúng một phần tử.
D. ElementAt yêu cầu đúng một phần tử.
Đáp án đúng: B

Cần phần tử đầu thỏa predicate và ném lỗi nếu không tìm thấy; dùng gì?
A. FirstOrDefault trả item hoặc ném lỗi.
B. SingleOrDefault trả item hoặc ném lỗi.
C. First trả item đầu hoặc ném lỗi.
D. DefaultIfEmpty trả item hoặc ném lỗi.
Đáp án đúng: C

Muốn tính tổng trường Price của các OrderLine; toán tử nào rõ mục đích?
A. Count cộng giá trị được chọn.
B. Sum cộng giá trị được chọn.
C. Average cộng giá trị được chọn.
D. Max cộng giá trị được chọn.
Đáp án đúng: B

Muốn gộp các record vào một accumulator qua hàm tùy chỉnh; dùng gì?
A. GroupBy kết hợp theo accumulator.
B. SelectMany kết hợp theo accumulator.
C. OrderBy kết hợp theo accumulator.
D. Aggregate kết hợp theo accumulator.
Đáp án đúng: D

Cần tra CustomerId tương ứng nhiều Order và truy vấn nhóm nhiều lần; chọn gì?
A. ToDictionary tạo key tương ứng nhiều value.
B. ToHashSet tạo key tương ứng nhiều value.
C. ToLookup tạo key tương ứng nhiều value.
D. ToArray tạo key tương ứng nhiều value.
Đáp án đúng: C

Tạo biến q = list.Where(predicate) nhưng chưa duyệt; trạng thái nào đúng?
A. Bộ lọc đã tính xong ngay lúc gán.
B. Bộ lọc tự lưu vào dictionary.
C. Bộ lọc đợi tới lượt duyệt để tính.
D. Bộ lọc đã tự truy vấn database.
Đáp án đúng: C

Gọi ToList trên query rồi sửa dữ liệu nguồn; danh sách kết quả có đặc tính gì?
A. Tự thêm item theo dữ liệu nguồn thay đổi.
B. Là view trỏ trực tiếp vào list nguồn.
C. Tự chạy lại predicate khi mỗi lần đọc.
D. Giữ tập phần tử được lấy lúc materialize.
Đáp án đúng: D

Cần buộc pipeline Where.Select thành array ngay; gọi gì?
A. ToArray materialize khi được gọi.
B. AsEnumerable materialize khi được gọi.
C. AsQueryable materialize khi được gọi.
D. Cast<T> materialize khi được gọi.
Đáp án đúng: A

Một query đã lọc bằng Where được gọi Count(); điều gì thường xảy ra?
A. Count chỉ đọc thuộc tính Count của List gốc.
B. Count luôn bỏ qua predicate của Where.
C. Count luôn lấy dữ liệu từ cache trước.
D. Count buộc đánh giá để lấy số kết quả.
Đáp án đúng: D

Nguồn rất lớn có record lỗi gần đầu, chỉ cần biết có lỗi; ưu điểm nào của Any?
A. Phải duyệt hết dữ liệu để biết tổng lỗi.
B. Tạo List chứa toàn bộ record phù hợp.
C. Có thể dừng ngay ở item phù hợp đầu.
D. Chỉ chạy khi nguồn đã được sắp xếp.
Đáp án đúng: C

Một iterator đọc file, app gọi Count rồi ToList; rủi ro nào?
A. ToList luôn dùng kết quả Count đã cache.
B. Count tạo List để ToList dùng lại.
C. Có thể duyệt lại và đọc file lần nữa.
D. Count chỉ chạy một lần cho mọi iterator.
Đáp án đúng: C

Một Select chứa LogAndMap(x) nhưng chưa có lượt duyệt, log chưa xuất hiện; tại sao?
A. Selector luôn chạy ngay lúc tạo query.
B. Selector chỉ chạy trong constructor.
C. Selector không thể phát sinh side effect.
D. Selector thường chạy khi được enumerate.
Đáp án đúng: D

Predicate trong Where đọc biến threshold, biến đổi trước foreach; điều gì có thể xảy ra?
A. Giữ bản sao threshold cũ lúc dựng query.
B. Query bị hủy khi threshold thay đổi.
C. Threshold tự trở thành const.
D. Dùng giá trị threshold mới lúc duyệt.
Đáp án đúng: D

OrderBy được gọi trước Take(5) trên dãy rất lớn, nhưng vẫn phải đọc hết nguồn; vì sao?
A. Sắp xếp cần quan sát toàn bộ dữ liệu.
B. Take buộc luôn duyệt hết trước khi cắt.
C. Where buộc phải sort mọi nguồn trước.
D. Skip tự quyết định giới hạn các phần tử.
Đáp án đúng: A

Gọi ToDictionary từ Where rồi nguồn được thêm record; dictionary kết quả ra sao?
A. Tiếp tục tính lazy khi thêm record.
B. Không tự nhận record mới sau materialize.
C. Tự chèn key từ nguồn khi truy vấn.
D. Giữ iterator để nhận thêm record.
Đáp án đúng: B

Một query gọi ToList trước rồi mới Where trên tập một triệu record; điểm yếu nào?
A. Vật hóa tập lớn trước khi lọc trên client.
B. Where sau ToList vẫn được dịch sang SQL.
C. ToList tự động bỏ các record không hợp lệ.
D. Where chuyển danh sách thành IQueryable.
Đáp án đúng: A

Repository trả IQueryable dùng DbContext đã Dispose trước lượt duyệt; nguy cơ nào?
A. IQueryable đã luôn cache mọi record khi trả.
B. Dispose không ảnh hưởng query chưa thực thi.
C. Provider cần context còn sống khi thực thi.
D. Query tự mở context mới khi duyệt.
Đáp án đúng: C

IQueryable<Order> được gọi Count rồi ToList, mỗi lời gọi do provider thực thi; hệ quả gì?
A. Có thể có hai lần thực thi truy vấn remote.
B. Count luôn cache dữ liệu cho ToList.
C. ToList chỉ đọc dữ liệu mà Count lưu.
D. Provider cấm đếm trước khi ToList.
Đáp án đúng: A

Query IQueryable dùng Skip và Take nhưng không có OrderBy; nguy cơ nào?
A. Skip tự sắp theo primary key của mọi DB.
B. Trang dữ liệu không có thứ tự ổn định.
C. Take giữ ổn định ID qua mọi request.
D. Provider tự sắp theo thứ tự thêm.
Đáp án đúng: B

Cần kiểm tra membership của 100.000 ID liên tục; chọn cấu trúc nào thường hiệu quả?
A. HashSet<int> cho lookup trung bình nhanh.
B. List<int> cho lookup trung bình O(1).
C. Queue<int> cho lookup trung bình O(1).
D. LinkedList<int> cho lookup theo hash.
Đáp án đúng: A

Một API gọi ToList trước khi lọc theo quyền user; nguy cơ hiệu năng nào?
A. Nạp nhiều bản ghi không cần vào memory.
B. Bộ lọc luôn chạy ở server sau ToList.
C. ToList tự đảm bảo phân quyền theo user.
D. ToList tự loại bỏ chi phí materialize.
Đáp án đúng: A

List có Contains được gọi hàng nghìn lần, cân nhắc tạo HashSet một lần; nên cân nhắc gì?
A. Chi phí sắp xếp Queue trước khi duyệt.
B. Chi phí đổi List sang IQueryable.
C. Chi phí tạo span ở từng lần đọc.
D. Chi phí tạo set với số lần tra cứu lặp.
Đáp án đúng: D

Một iterator file cần duyệt sáu lần, mỗi lượt thực hiện I/O; đánh đổi nào cần xét?
A. Luôn thêm GroupBy cho mỗi lần duyệt.
B. Luôn đổi Count thành All khi xử lý.
C. Materialize một lần nếu bộ nhớ cho phép.
D. Giữ lazy dù nguồn có I/O đắt đỏ.
Đáp án đúng: C

Pipeline dùng OrderBy thêm hai lần thay cho ThenBy các khóa phụ; hậu quả nào?
A. Các OrderBy luôn giống ThenBy.
B. OrderBy lặp được cache miễn phí.
C. Có thể sort lại và thay thứ tự chính.
D. OrderBy không bao giờ làm đổi thứ tự.
Đáp án đúng: C

DistinctBy(x => x.Email) với email khác hoa/thường; yếu tố nào quyết định trùng?
A. ToList tự đổi mọi Email thành chữ thường.
B. OrderBy tự gộp email không phân biệt.
C. SkipWhile tự chuẩn hóa khóa.
D. Comparer của key quyết định equality.
Đáp án đúng: D

Một bộ lọc chỉ cần biết có item hợp lệ trên nguồn I/O đắt, đang dùng Count()>0; so với gì?
A. All có thể dừng khi gặp item đầu tiên.
B. Average có thể dừng khi gặp item đầu tiên.
C. Any có thể dừng khi gặp item đầu tiên.
D. Sum có thể dừng khi gặp item đầu tiên.
Đáp án đúng: C

Một dãy cha có nhiều dãy con lớn, sau SelectMany kết quả phình rất nhiều; cần tính gì?
A. Số đầu ra là tổng kích thước các dãy con.
B. Số đầu ra luôn bằng số item của dãy cha.
C. SelectMany tự bỏ phần tử trùng giữa dãy.
D. SelectMany chỉ lấy item đầu mỗi dãy con.
Đáp án đúng: A

Cần tra nhóm Orders theo CustomerId và mỗi key có nhiều item, cấu trúc kết quả nào?
A. ToDictionary hỗ trợ một key với nhiều value.
B. ToHashSet hỗ trợ một key với nhiều value.
C. ToLookup hỗ trợ một key với nhiều value.
D. ToArray hỗ trợ một key với nhiều value.
Đáp án đúng: C

Một nhóm chỉ đo thời gian gán q = source.Where(...); phần lớn chi phí có thể bị bỏ ở đâu?
A. Ở việc đặt tên biến trong debugger.
B. Ở compiler kiểm tra generic tại runtime.
C. Ở lượt duyệt thực tế để tính kết quả.
D. Ở lúc khai báo kiểu source trong code.
Đáp án đúng: C

Code gọi ToArray rồi ToList trên cùng dữ liệu nhưng chỉ giữ kết quả list; vấn đề nào?
A. ToArray chỉ tạo một view không tốn bộ nhớ.
B. ToList luôn dùng cùng array không sao chép.
C. ToArray luôn phát thêm SQL dù nguồn là List.
D. Có bản sao và cấp phát trung gian không cần.
Đáp án đúng: D

Lọc username không phân biệt hoa/thường nhưng các bước sử dụng comparer khác nhau; rủi ro nào?
A. Quy tắc tương đương giữa các bước bị lệch.
B. HashSet tự dùng comparer của truy vấn LINQ.
C. ToDictionary tự đọc comparer từ Where.
D. Select tự chọn comparer theo hệ điều hành.
Đáp án đúng: A

Chỉ cần biết khách có ít nhất một Order, nhưng hệ thống nhóm toàn bộ đơn rồi Count; hướng nào đáng so?
A. OrderBy để sắp xếp mọi Order trước.
B. Any theo điều kiện tồn tại đơn hàng.
C. Concat để nhân đôi danh sách Order.
D. ToArray trước mọi phép kiểm tra.
Đáp án đúng: B
