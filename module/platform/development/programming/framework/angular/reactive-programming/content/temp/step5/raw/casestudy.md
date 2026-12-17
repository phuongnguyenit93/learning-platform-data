Trong trang giỏ hàng Angular, tổng tiền được tính bằng computed Signal từ danh sách sản phẩm, nhưng component sửa trực tiếp số lượng trong một phần tử mảng và giao diện vẫn hiện tổng cũ cho đến lần tương tác khác.
Một dashboard dùng Writable Signal giữ object bộ lọc gồm tháng và chi nhánh; mã cập nhật thuộc tính chi nhánh trên cùng object rồi gọi set với tham chiếu cũ, khiến các ô thống kê phụ thuộc không cập nhật.
Trang danh sách công việc nhận một mảng từ API và lưu trong Signal; khi thêm công việc, service dùng push trên mảng hiện có và bảng đếm ở component khác không phản ánh phần tử mới.
Component báo cáo dùng computed để lấy tỷ lệ hoàn thành từ hai Signal số lượng, nhưng một nguồn dữ liệu còn là biến thường ngoài Signal khiến tỷ lệ không đổi khi giá trị nguồn đó bị chỉnh.
Trang sản phẩm có computed Signal chỉ đọc ưu đãi khi cờ bật khuyến mại là true; sau khi tắt và bật lại, nhóm phát hiện tập phụ thuộc của computed thay đổi theo nhánh được thực thi.
Một computed Signal tính danh sách đơn hàng đã lọc, nhưng template gọi thêm một hàm sắp xếp có tác dụng sửa mảng nguồn làm thứ tự hiển thị đổi bất thường giữa hai lần kiểm tra.
Ứng dụng dùng effect để ghi lại mỗi lần Signal bộ lọc thay đổi, nhưng trong effect lại cập nhật chính Signal bộ lọc khiến nhật ký có nhiều lượt chạy liên tiếp không mong muốn.
Một effect đồng bộ giá trị Signal tìm kiếm vào localStorage, song khi dữ liệu người dùng thay đổi nhanh, nhóm thấy trạng thái lưu trên trình duyệt không khớp thao tác cuối cùng trước khi rời trang.
Trang hồ sơ tạo effect để đăng ký sự kiện từ dịch vụ ngoài mỗi khi Signal userId đổi, nhưng không dọn đăng ký cũ nên cùng một thông báo xuất hiện nhiều lần khi chuyển tài khoản.
Component bảng giá dùng computed để tính giá sau giảm từ Signals và đồng thời gửi yêu cầu mạng trong biểu thức computed, khiến một lần render lặp có thể sinh thêm yêu cầu ngoài ý muốn.
Hai component cùng inject dịch vụ lưu Writable Signal nhưng service được khai báo trong providers của mỗi component; chỉnh bộ lọc một bên không làm bên kia thay đổi dù thiết kế yêu cầu cùng nguồn dữ liệu.
Ứng dụng đặt Signal trạng thái đăng nhập trong service cấp ứng dụng, nhưng khi mở một tab thành phần mới vẫn khởi tạo state đăng nhập riêng, làm hai vùng giao diện đưa ra quyền truy cập khác nhau.
Một component dùng chiến lược OnPush hiển thị giá trị Signal trong template; nhóm thử cập nhật Signal từ một callback bất đồng bộ và cần xác định lúc nào component được đánh dấu để cập nhật.
Parent truyền giá trị được lấy từ Signal sang child bằng input thông thường, còn child giữ một bản sao vào biến cục bộ chỉ ở lúc khởi tạo khiến dữ liệu child bị cũ khi parent đổi bộ lọc.
Một bảng nhập đơn hàng có ba Signal độc lập cho đơn giá, số lượng và mã giảm giá; computed hiển thị tổng trước khi cả ba dữ liệu đầu kỳ được tải xong, tạo giá trị tạm thời khó phân biệt.
Form chọn địa bàn cập nhật một Signal chứa danh sách tỉnh mới, nhưng Signal lựa chọn huyện vẫn giữ huyện thuộc tỉnh cũ khiến API tìm kiếm nhận bộ lọc không còn hợp lệ.
Ứng dụng dùng một Signal dạng array để chứa hàng nghìn bản ghi, nhưng mỗi lần một bản ghi đổi trạng thái đều sao chép cả danh sách khiến các phép tính derived chiếm thời gian rõ rệt.
Trang thống kê tạo Signal với hàm so sánh tùy chỉnh bỏ qua trường thời điểm cập nhật; thay đổi thời điểm mới không kích hoạt các biểu đồ dù người dùng đang xem dữ liệu theo thời gian.
Một computed Signal được khai báo để xây bảng phân tích lớn, nhưng không có template hay effect nào đọc nó trong các lần tải màn đầu; log nhóm phát hiện phép tính không hề thực thi.
Team thay một hàm xử lý dữ liệu gọi trực tiếp từ template thành computed Signal, nhưng kết quả phụ thuộc cả một nguồn Observable chưa được chuyển vào graph phản ứng nên chỉ cập nhật từng phần.
Trang thông báo chuyển Observable từ WebSocket thành Signal cho template, nhưng trước khi nhận sự kiện đầu tiên giao diện truy cập một trường trên giá trị chưa khởi tạo và phát sinh lỗi runtime.
Một Observable dùng để tạo Signal chỉ phát sau khi HTTP trả về, trong khi code tạo Signal giả định nguồn sẽ phát đồng bộ ngay khi subscribe, làm khởi tạo component thất bại ở môi trường mạng chậm.
Service cấp ứng dụng chuyển luồng dữ liệu thời gian thực thành Signal, nhưng subscription sống dài hơn từng trang; sau khi rời màn, kết nối nền vẫn giữ CPU và mạng hoạt động.
Một Writable Signal chứa giá trị tìm kiếm được chuyển thành Observable để gọi API, nhưng chuỗi thay đổi nhanh được gom theo nhịp ổn định của Signal khiến log số lần phát không bằng số lần set được gọi liên tiếp.
Ứng dụng có Signal trạng thái người dùng đang chọn và Observable về quyền hạn, nhưng computed chỉ đọc Signal lựa chọn mà không phản ứng với quyền hạn mới được trả về sau một lúc.
Parent có input Signal chứa cấu hình màn hình, nhưng khi người dùng chuyển giữa hai cấu hình giống nhau về tham chiếu, child không thực hiện lại xử lý phụ thuộc như nhóm dự đoán.
Một component dùng effect để đọc dữ liệu DOM trước khi lượt render cập nhật xong, khiến kích thước phần tử thu được là của trạng thái trước mỗi khi danh sách được mở rộng.
Trang chủ dùng Signal ghi nhận số thông báo chưa đọc và nhiều effect khác nhau cùng cập nhật bộ đếm từ các nguồn riêng, khiến giá trị đôi khi giảm rồi tăng trở lại trong một lần đồng bộ.
Một người dùng chỉnh giỏ hàng trên hai component dùng chung Signal; tác vụ bất đồng bộ lưu dữ liệu trả về trạng thái cũ và ghi đè số lượng vừa được chỉnh ở component còn lại.
Trang quản trị sử dụng Signal cho state đồng bộ và Observable cho việc tải dữ liệu, nhưng khi đóng modal lúc yêu cầu đang chạy, callback hoàn tất vẫn cập nhật một nhánh giao diện đã không còn hiện.
Thanh tìm kiếm khách hàng gọi HTTP mỗi khi người dùng nhập ký tự, nhưng phản hồi của từ khóa cũ đến sau từ khóa mới và ghi đè danh sách phù hợp trên giao diện Angular.
Form tự lưu bản nháp sau mỗi lần sửa; hai yêu cầu lưu liên tiếp được gửi song song và phản hồi của bản nháp cũ đến muộn khiến server giữ phiên bản lỗi thời.
Người dùng nhấn nút thanh toán nhiều lần trong lúc yêu cầu trước chưa hoàn thành, làm backend tạo các lệnh thanh toán trùng dù giao diện chỉ muốn chấp nhận một thao tác đang xử lý.
Một màn hình tải ảnh đại diện cho nhiều người dùng cùng lúc, nhưng mỗi lần danh sách thay đổi logic hiện tại hủy toàn bộ tác vụ trước dù các ảnh độc lập vẫn cần hoàn thành.
Component gọi API trong callback của mỗi lần đổi route param rồi subscribe mới mà không hủy luồng trước, khiến dữ liệu của hồ sơ vừa rời vẫn hiển thị khi chuyển sang hồ sơ tiếp theo.
Form tìm kiếm dùng debounceTime để giảm số lần gửi yêu cầu nhưng không lọc giá trị lặp, nên người dùng nhập rồi xóa về chuỗi cũ vẫn kích hoạt các lần truy vấn giống hệt.
Luồng giá trị bộ lọc phát object mới với nội dung giống nhau, nhưng distinctUntilChanged mặc định vẫn cho đi qua khiến ứng dụng gọi lại API với bộ tham số không thay đổi.
Dashboard dùng combineLatest cho trạng thái quyền truy cập và số dư tài khoản, nhưng biểu đồ trống mãi vì một nguồn không phát giá trị ban đầu khi trang mới mở.
Trang báo cáo dùng forkJoin để chờ tải thống kê từ hai API, nhưng một nguồn được thay bằng stream WebSocket không bao giờ complete khiến báo cáo không nhận dữ liệu.
Ứng dụng ghi log hành động click kèm thông tin người dùng hiện tại, nhưng combineLatest làm log bị phát lại mỗi lần tài khoản cập nhật dù không có lượt click mới.
Người dùng nhập hai tham số ngày bắt đầu và kết thúc, song nhóm dùng zip để kết hợp chúng nên các thay đổi đến không đều tạo ra những cặp ngày đã cũ.
Một BehaviorSubject lưu trạng thái lựa chọn hiện tại cho component mới mở, nhưng giá trị khởi tạo tạm được xem là lựa chọn hợp lệ và gây một lần truy vấn sai ngay lúc subscribe.
Service dùng Subject thông thường để phát thông báo đăng nhập hoàn tất trước khi màn hình xác nhận subscribe, vì vậy trang xác nhận không bao giờ thấy sự kiện đã xảy ra.
Luồng lịch sử thông báo được lưu qua ReplaySubject không giới hạn kích thước, làm các component mới phải xử lý lại hàng nghìn sự kiện cũ và dung lượng bộ nhớ tăng dần.
Hai component cùng subscribe Observable HTTP trả về từ một phương thức service, khiến cùng endpoint nhận hai yêu cầu mạng mặc dù cả hai vùng giao diện chỉ cần cùng kết quả.
Service cache dữ liệu bằng shareReplay nhưng vẫn giữ một nguồn polling hoạt động dù không còn component nào sử dụng, gây các yêu cầu mạng nền sau khi rời trang.
Một RxJS stream của ô tìm kiếm phát lỗi từ một request HTTP rồi kết thúc hoàn toàn, khiến người dùng sửa từ khóa sau đó cũng không kích hoạt tìm kiếm mới.
Trong pipeline switchMap, catchError được đặt ngoài cùng nên lỗi của một truy vấn kết thúc cả luồng valueChanges thay vì chỉ thông báo lỗi của lần truy vấn đó.
Yêu cầu ghi đơn hàng được retry tự động sau lỗi kết nối, nhưng server đã nhận lần ghi đầu trước khi phản hồi bị mất, dẫn tới một đơn hàng được ghi nhiều lần.
Trang thống kê khởi tạo interval để làm mới số liệu sau mỗi 30 giây; chuyển đi rồi quay lại trang nhiều lần khiến số request mỗi chu kỳ tăng theo số lần vào trang.
Một component Angular đăng ký stream trong ngOnInit và tự lưu Subscription, nhưng khi component bị hủy một nhánh luồng vẫn giữ closure tham chiếu tới form và làm rò bộ nhớ.
Template dùng AsyncPipe để hiển thị Observable nhưng một handler khác cũng subscribe cùng nguồn lạnh, làm API chạy lại mỗi lần trang khởi tạo dù không cần hai bản dữ liệu.
Form tìm kiếm sử dụng valueChanges và mong có dữ liệu ngay khi component render, nhưng stream chỉ phát sau khi người dùng chỉnh một trường nên nút lọc ban đầu không được cập nhật.
Thanh cuộn bảng có hàng trăm sự kiện mỗi giây; một pipeline tạo yêu cầu đo layout trên mỗi sự kiện khiến trình duyệt nghẽn mặc dù người dùng chỉ cần cập nhật theo nhịp chậm.
Trang tải thêm danh sách bằng mergeMap với các nút phân trang, nhưng phản hồi trang 3 về trước trang 2 và mã hiện tại nối dữ liệu theo thứ tự hoàn tất.
Ứng dụng dùng scan cộng số lượng từng sản phẩm được chọn, nhưng sự kiện làm mới giỏ hàng gửi lại số lượng tuyệt đối và bộ cộng dồn biến nó thành thay đổi tăng thêm.
Một Observable kết nối nguồn sự kiện thời gian thực khi subscribe, nhưng hàm khởi tạo không cung cấp cơ chế teardown nên hủy subscription vẫn để listener ngoài trình duyệt hoạt động.
Trong một chuỗi tải dữ liệu, finalize luôn tắt cờ loading khi một yêu cầu bị hủy; yêu cầu mới đã bắt đầu trước đó nên spinner đôi khi biến mất giữa lúc đang tải.
Dashboard dùng tap để gửi sự kiện đo thao tác, nhưng nguồn được subscribe từ hai nhánh giao diện nên một thao tác người dùng sinh hai bản ghi đo lường.
Một luồng upload ảnh sử dụng mergeMap không giới hạn số yêu cầu đồng thời, khiến điện thoại mở quá nhiều kết nối và một số tác vụ thất bại khi người dùng chọn hàng trăm ảnh.
Trang chi tiết khách hàng theo route param đã tải hồ sơ A, nhưng người dùng điều hướng ngay sang hồ sơ B khi request A chưa xong; nội dung A vẫn có thể xuất hiện trên URL của B.
Form chọn tỉnh tải danh sách huyện khi provinceId thay đổi, nhưng lựa chọn huyện cũ chưa được đặt lại khiến submit gửi cặp mã địa bàn không tương ứng.
Component chuyển Observable lấy quyền người dùng sang Signal, nhưng template đọc trạng thái quyền trước khi HTTP phát dữ liệu đầu tiên và tạm hiện chức năng chỉ dành cho quản trị viên.
Trang tìm kiếm chuyển Signal keyword thành Observable rồi ghép với dữ liệu từ router, nhưng cập nhật nhiều Signal trong một lượt xử lý khiến nhóm đếm số phát khác kỳ vọng.
Một helper dùng takeUntilDestroyed trong hàm được gọi sau sự kiện click thay vì trong injection context, khiến trang gặp lỗi khi tạo subscription dù component vẫn đang tồn tại.
Trang điều khiển có hai nhánh *ngIf cùng dùng một HTTP Observable với AsyncPipe; khi bật cả hai nhánh, server ghi nhận hai lượt tải dữ liệu cho cùng màn hình.
Form đăng ký có async validator kiểm tra tên đăng nhập, nhưng phản hồi của tên cũ đến muộn làm trường tên mới đang nhập bị gắn trạng thái không hợp lệ.
Một FormControl có valueChanges dùng để chuẩn hóa số điện thoại bằng setValue ngay trong callback, tạo vòng sự kiện lặp và làm ô nhập bị giật khi người dùng gõ.
Trang sửa hồ sơ dùng patchValue để đổ dữ liệu API vào Reactive Form, nhưng các subscription trên valueChanges hiểu đó là thao tác người dùng và gọi API lưu bản nháp ngay khi mở form.
Một FormArray thêm nhiều dòng mặt hàng sau khi dữ liệu server tải xong, nhưng logic tổng tiền chỉ đăng ký vào các control có sẵn khi component khởi tạo nên bỏ qua dòng mới.
Form ngày bắt đầu và ngày kết thúc cần hợp lệ theo cặp, nhưng trạng thái lỗi chỉ được tính riêng từng control khiến cả hai đều xanh trong khi khoảng ngày bị đảo ngược.
Người dùng chuyển tab trong giao diện và một HTTP Observable được unsubscribe; màn hình khác vẫn hiện kết quả ghi cũ vì side effect phía server đã hoàn thành trước khi tín hiệu hủy đến.
Ứng dụng lưu thao tác chỉnh sửa offline rồi đồng bộ khi có mạng, nhưng trạng thái phản hồi từ server ghi đè những chỉnh sửa mới hơn đang chờ trong hàng đợi cục bộ.
Service dùng shareReplay cache dữ liệu tài khoản nhưng không phân biệt người đăng nhập hiện tại; sau khi logout rồi login tài khoản khác, dữ liệu của tài khoản trước còn xuất hiện trong giao diện.
Ứng dụng Angular có render phía máy chủ nhưng một effect truy cập localStorage ngay lúc khởi tạo, khiến bản SSR lỗi dù ứng dụng chạy bình thường trong trình duyệt.
Trang có SSR và hydration nhận bộ lọc mặc định trên server, nhưng client lập tức khôi phục bộ lọc khác từ storage trước khi hydrate, tạo nội dung ban đầu không khớp.
Một kết nối WebSocket gặp lỗi mạng rồi tự kết nối lại, nhưng listener của kết nối cũ không được giải phóng nên một sự kiện cập nhật tồn kho bị áp dụng hai lần.
Trang giám sát realtime được mở đóng qua router nhiều lần; mỗi lượt mở tạo subscription đến cùng Subject và việc đóng màn không hủy luồng khiến số lượng callback xử lý tăng dần.
Dashboard thiết lập polling mỗi 10 giây nhưng vẫn chạy liên tục khi tab trình duyệt bị ẩn hoặc người dùng rời màn phân tích, gây tải API lớn mà không còn người xem dữ liệu.
Component OnPush subscribe trực tiếp một Observable trong class và chỉ gán giá trị vào trường thường; phản hồi mạng đã về nhưng template không phản ánh dữ liệu mới ở một số luồng sự kiện.
Ứng dụng đang chuyển sang cấu hình Angular không dùng Zone.js, nhưng nhiều callback từ thư viện ngoài vẫn cập nhật biến thường thay vì nguồn trạng thái được theo dõi và giao diện có lúc không đổi.
Hai sự kiện thêm và xóa item được phát sát nhau từ các component con, nhưng một luồng RxJS xử lý bất đồng bộ theo thứ tự hoàn tất khiến trạng thái cuối không theo thứ tự thao tác.
Component con phát sự kiện đổi bộ lọc lên parent, còn parent lại đồng bộ input mới xuống child, tạo chuỗi cập nhật lặp dù người dùng chỉ chọn một giá trị.
Một API trả về trạng thái tải thành công, lỗi và dữ liệu rỗng, nhưng service gộp các trường hợp này thành giá trị null khiến giao diện không biết khi nào cần hiện spinner hay thông báo không có kết quả.
Trang giao dịch ghép dữ liệu đơn hàng và số dư từ hai Observable, nhưng một Observable chưa từng phát nên màn hình không hiện dữ liệu mặc dù đơn hàng đã tải đầy đủ.
Observable dùng để tạo Signal trong component có thể phát lỗi HTTP sau khi Signal đã có dữ liệu cũ; lần đọc Signal tiếp theo ném lỗi và làm hỏng luồng hiển thị thông tin.
Người dùng xóa nhanh hai bản ghi trong bảng và giao diện cập nhật lạc quan, nhưng một request thất bại làm thao tác hoàn tác dùng snapshot cũ khôi phục cả bản ghi vừa xóa thành công.
Một stream danh sách dữ liệu phát mảng mới sau mỗi lần lấy từ API dù nội dung không thay đổi; component tiếp tục tính toán đồ thị nặng và render lại mỗi chu kỳ polling.
Trang dashboard ghép query params với trạng thái form, nhưng quy tắc chuẩn hóa ngày ở hai nguồn khác nhau làm URL thay đổi liên tục giữa hai định dạng của cùng một khoảng thời gian.
Một modal mở luồng nhận thông báo từ thư viện thứ ba bên ngoài Angular, nhưng khi modal đóng code chỉ ẩn DOM mà không kết thúc listener, khiến callback vẫn ghi vào trạng thái của modal cũ.
Ứng dụng quản lý đơn hàng dùng NgRx reducer cập nhật trực tiếp thuộc tính status trên một object trong state, nhưng component đọc bằng selector không hiển thị trạng thái mới dù DevTools ghi nhận action đã dispatch.
Effect tải danh sách sản phẩm được khởi tạo ở hai feature module cùng lúc; mỗi action loadProducts dẫn đến hai request HTTP và hai action success cho cùng một lượt mở trang.
Trang chi tiết giao dịch dispatch action bắt đầu tải nhưng khi API trả lỗi, effect không phát action lỗi nên cờ loading trong store giữ true và spinner không biến mất.
Người dùng chọn sản phẩm A rồi B rất nhanh, hai effect tải chi tiết hoàn thành ngược thứ tự; action success của A ghi dữ liệu cũ vào phần chi tiết đang hiển thị B.
Thanh tìm kiếm sản phẩm dispatch action mỗi lần đổi keyword, nhưng effect vẫn xử lý tất cả request cũ nên phản hồi của keyword đầu có thể ghi đè kết quả keyword mới.
Trang soạn đơn hàng gửi nhiều action lưu nháp trong thời gian ngắn, nhưng effect phát yêu cầu song song và server lưu bản nháp cũ sau khi bản nháp mới đã được ghi.
Nút xác nhận đặt hàng dispatch nhiều action từ các lượt click liên tiếp; effect hiện tại tạo nhiều yêu cầu có cùng nội dung trong khi nghiệp vụ chỉ muốn một yêu cầu đang xử lý.
Màn hình tải file đính kèm cho nhiều đơn hàng độc lập, nhưng effect chỉ giữ kết quả của request cuối và hủy những request trước khiến nhiều file không bao giờ tải xong.
Selector NgRx tính tổng giá trị giỏ hàng từ danh sách sản phẩm và giá giảm, nhưng sau mỗi action cập nhật trạng thái giao diện đều tính lại cả nghìn dòng dù dữ liệu giỏ không đổi.
Reducer dùng cách sửa phần tử trong mảng rồi trả về state mới với cùng tham chiếu mảng, khiến selector memoized không tính lại danh sách đã lọc khi một mặt hàng đổi trạng thái.
NgRx Entity Adapter quản lý danh sách sản phẩm theo id, nhưng API gửi lại cùng sản phẩm với một id dạng chuỗi ở nơi này và dạng số ở nơi khác, khiến bảng xuất hiện hai dòng giống nhau.
Danh sách NgRx Entity được hiển thị theo thứ tự tên, nhưng sau khi thêm sản phẩm mới vị trí hiển thị không theo bảng chữ cái vì logic sắp xếp đã thay ở UI mà state chưa nhất quán.
Một feature state được đăng ký với key khác key mà selector đang đọc, khiến trang báo cáo luôn nhận trạng thái undefined dù các action tải dữ liệu vẫn đến reducer.
Hai route cùng dùng danh sách sản phẩm trong store nhưng mỗi route cần bộ lọc riêng; action thay bộ lọc ở route A làm danh sách ở route B đổi ngoài ý muốn.
Ứng dụng lưu trạng thái người dùng trong NgRx toàn cục, nhưng sau logout dữ liệu tài khoản trước vẫn có thể được đọc từ selector khi một màn khác đăng nhập.
Trang chi tiết mặt hàng dùng optimistic update và reducer cập nhật ngay tên mới; khi request của mặt hàng A thất bại, thao tác rollback dùng snapshot toàn bộ list làm mất cả chỉnh sửa thành công ở mặt hàng B.
Một NgRx effect có catchError không trả action lỗi theo từng lần request; sau lỗi mạng đầu tiên, effect không còn xử lý các action tải dữ liệu được dispatch sau đó.
Ứng dụng dùng một effect để ghi analytics mỗi khi action thay đổi bộ lọc được dispatch, nhưng effect cũng tự dispatch lại action lọc để chuẩn hóa dữ liệu khiến số lượt ghi đo lường tăng không đúng.
Người dùng mở hai bảng chi tiết đồng thời; cả hai dispatch action loadDetail và dùng cùng trường selectedDetail trong store nên response của bảng này có thể xuất hiện trong bảng kia.
Action trả kết quả tìm kiếm chỉ chứa dữ liệu mà không có requestId hay query tương ứng; reducer không phân biệt được success đến từ truy vấn hiện tại hay một truy vấn đã hủy.
Người dùng đang xem hồ sơ khách hàng rồi điều hướng đi khi effect tải vẫn chạy; request hoàn tất và ghi state chọn hồ sơ vào store, khiến lần quay lại có chớp dữ liệu cũ.
NgRx DevTools không thể xuất nhập snapshot state một cách ổn định sau khi đội phát triển đưa Date, Map và instance class có phương thức vào state của một feature.
Một effect phát action có payload là cùng object tham chiếu với form đang chỉnh, nhưng mã form thay đổi payload sau khi dispatch khiến nhật ký action và dữ liệu reducer không khớp.
Ứng dụng dùng NgRx Signal Store cho một wizard nhiều bước, nhưng các phương thức cập nhật state được gọi từ hai bước khác nhau và bước sau ghi đè những trường đã sửa ở bước trước.
Một component lấy tổng số đơn qua selector rồi chuyển thành Signal để dùng trong template, nhưng cùng nguồn còn được subscribe thủ công nên cùng lúc tồn tại hai logic tính tổng khác nhau.
Effect gọi API tải thông tin tài khoản ngay khi action login success được nhận, nhưng một action logout xảy ra trước khi phản hồi về và thông tin tài khoản cũ vẫn bị ghi lại vào store.
Dữ liệu tồn kho được đồng bộ từ WebSocket qua action cập nhật từng sản phẩm, nhưng server gửi nhiều bản tin cùng mã sản phẩm không theo thứ tự phiên bản khiến số lượng tồn bị lùi.
Trang danh sách cho phép phân trang và lọc trong NgRx, nhưng cache state chỉ dùng số trang làm khóa nên kết quả của từ khóa trước được phục hồi khi chuyển sang từ khóa mới cùng số trang.
NgRx selector được truyền tham số động từ input mỗi lần change detection, làm hệ thống tạo nhiều selector tương đương và các phần bộ nhớ cache không được tái sử dụng.
Hai thao tác thay đổi vai trò người dùng từ các màn hình khác nhau cùng phát action thành công, nhưng reducer không lưu revision nên vai trò cũ có thể ghi đè cập nhật mới khi API trả về ngược thứ tự.
Nhóm kiểm thử luồng tìm kiếm RxJS dùng marble test với các ký tự nhập cách nhau vài mili giây, nhưng kỳ vọng số request không xét cửa sổ debounce nên test chỉ thất bại khi chạy theo virtual time.
Một kiểm thử dùng TestScheduler cho switchMap có hai request trả về ngược thứ tự, nhưng chỉ kiểm tra giá trị cuối mà không xác nhận subscription cũ đã bị hủy khi input mới xuất hiện.
Nhóm thử autosave bằng concatMap nhưng mock HTTP hoàn tất ngay lập tức, khiến kiểm thử không phát hiện trường hợp request đầu kéo dài và các bản nháp mới phải xếp hàng chờ.
Kiểm thử nút gửi biểu mẫu dùng exhaustMap chỉ bấm một lần rồi kiểm tra action success, vì vậy không phát hiện trường hợp người dùng nhấn liên tiếp trong thời gian request đang chờ.
Một marble test của combineLatest có một nguồn phát muộn, nhưng bảng kỳ vọng lại cho kết quả ngay từ thời điểm nguồn đầu tiên phát nên kết quả không trùng hành vi thực tế.
Ứng dụng có stream dùng shareReplay để chia sẻ HTTP nhưng kiểm thử chỉ tạo một subscriber, khiến việc request bị nhân đôi khi hai component cùng subscribe không được phát hiện.
Trong kiểm thử Component sử dụng Signal và computed, đội chỉ sửa trực tiếp thuộc tính của object bên trong Signal rồi mong DOM tự cập nhật, làm kết quả test không phản ánh cơ chế theo dõi tham chiếu.
Test một component OnPush dùng Signal hiển thị số lượng sản phẩm; assertion đọc DOM ngay sau set state mà không kích hoạt hoặc chờ chu kỳ kiểm tra thích hợp nên kết quả chập chờn.
Kiểm thử Observable chuyển sang Signal chỉ thiết lập giá trị mock phát sau 100 ms, nhưng fixture render ngay và giả định Signal đã có dữ liệu nên xảy ra lỗi ở trạng thái khởi tạo.
Một effect đăng ký tài nguyên ngoài khi component hoạt động, nhưng bộ kiểm thử chỉ kiểm tra thông báo được nhận trước khi destroy và bỏ qua số listener còn tồn tại sau khi fixture bị hủy.
Unit test cho NgRx reducer chỉ so nội dung state kết quả với object mong muốn mà không kiểm tra tham chiếu, vì vậy không bắt được lỗi reducer sửa trực tiếp collection đầu vào.
Kiểm thử selector tính tổng doanh thu tạo input state mới hoàn toàn ở mỗi lượt chạy, không phát hiện selector gọi lại phép tổng hợp nặng dù một action UI không thay đổi dữ liệu liên quan.
Effect tải khách hàng có nhánh success và failure nhưng bộ test chỉ mock HTTP thành công; khi backend trả lỗi 500, action bắt lỗi không được phát và spinner vẫn bật trong ứng dụng thật.
Một NgRx effect kiểm tra quyền rồi tải dữ liệu theo action điều hướng, nhưng unit test không phát trường hợp logout đến giữa yêu cầu, nên response cũ vẫn có thể làm lộ dữ liệu phiên trước.
Test optimistic update của NgRx chỉ kiểm tra lần cập nhật thành công, bỏ qua kịch bản hai chỉnh sửa diễn ra trước khi lần đầu thất bại và rollback gây mất thay đổi đã được xác nhận.
HTTP unit test của màn tìm kiếm dùng mock backend trả kết quả đúng thứ tự request, nhưng lỗi production chỉ xuất hiện khi response của truy vấn cũ về sau truy vấn mới.
Nhóm kiểm thử Angular HttpClient mock hai yêu cầu đồng thời nhưng không xác minh request cũ đã bị cancel khi người dùng đổi route, nên component vẫn có nguy cơ áp dụng dữ liệu sai.
Một bài kiểm thử dùng fakeAsync và tick chỉ mô phỏng timer debounce, nhưng Observable còn chứa Promise và thao tác HTTP giả nên assertion được chạy trước một số chuyển trạng thái bất đồng bộ.
Test cho Reactive Form tự lưu không phát việc patchValue đổ dữ liệu từ API, khiến luồng valueChanges vô tình gửi request ghi dữ liệu ngay khi trang khởi tạo mà không được kiểm tra.
Màn chọn địa bàn có hai cấp tỉnh và huyện, nhưng kiểm thử chỉ đổi tỉnh một lần; khi liên tục chọn ba tỉnh trước khi API trả về, danh sách huyện không còn ứng với tỉnh cuối cùng.
Trong kiểm thử chuyển trạng thái tải dữ liệu, nhóm chỉ có hai trạng thái loading và success, khiến trường hợp API trả danh sách rỗng bị coi nhầm là lỗi hoặc tiếp tục tải vô hạn.
Một test điều hướng vào ra cùng một route chỉ thực hiện một lần và không quan sát số subscription đang sống, nên rò rỉ listener WebSocket chỉ xuất hiện sau hàng chục lần chuyển trang.
Dashboard realtime nhận hàng nghìn event mỗi phút, nhưng kiểm thử hiệu năng chỉ bơm vài event đơn lẻ nên không phát hiện selector tính lại toàn bộ biểu đồ sau mỗi action nhỏ.
Kiểm thử một SignalStore qua các bước wizard chỉ gửi action tuần tự như người dùng bình thường, nên không tái hiện được trường hợp một phản hồi bất đồng bộ của bước trước ghi đè thông tin ở bước sau.
Người dùng logout trong lúc request làm mới token còn pending; kiểm thử chỉ xác nhận màn login hiện ra mà không kiểm tra các callback muộn có ghi lại token hoặc quyền đã hết hiệu lực.
Ứng dụng dùng polling và WebSocket cho cùng bảng số liệu, nhưng test chỉ mock một nguồn mỗi lần khiến hai cập nhật trùng thời điểm có thể nhân đôi số lượng tồn kho trong thực tế.
Trang hồ sơ đọc cấu hình SSR rồi khôi phục lựa chọn từ localStorage trên client; kiểm thử browser-only không phát hiện nội dung render ban đầu không khớp khi hydration.
Thành phần xử lý thông báo sử dụng Subject cho sự kiện tức thời và BehaviorSubject cho trạng thái hiện tại, nhưng test giả lập mọi subscription trước khi phát nên không kiểm tra hành vi người dùng mở trang muộn.
Trong test pipeline RxJS có retry và backoff, bộ phát mock chỉ trả thành công ở lần đầu, bỏ sót nhánh nhiều lỗi liên tiếp có thể làm request bị lặp quá mức khi backend ngừng hoạt động.
Một kịch bản kiểm thử tích hợp đăng nhập, đổi bộ lọc, chuyển route và quay lại được mô phỏng với kết nối mạng ổn định, nhưng production thường mất mạng giữa chừng và state cuối khác kỳ vọng dù từng unit test riêng đều đạt.
