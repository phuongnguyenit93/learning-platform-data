Khi cần tăng signal count dựa vào giá trị hiện tại, phương pháp nào đúng?
A. Gọi count.mutate(v => v + 1) để tính giá trị mới
B. Gọi count.set(v => v + 1) để tự đọc giá trị cũ
C. Gọi count.update(v => v + 1) để tính giá trị kế tiếp
D. Gọi count.subscribe(v => v + 1) để ghi giá trị mới
Đáp án đúng: C

Trong Angular Signals, computed() phù hợp nhất với trường hợp nào?
A. Thay thế EventEmitter để phát sự kiện từ component
B. Dẫn xuất giá trị chỉ đọc từ các signal phụ thuộc
C. Ghi trực tiếp dữ liệu bất kỳ vào signal nguồn khác
D. Thực hiện HTTP request rồi tự lưu state toàn cục
Đáp án đúng: B

Một computed đọc price() chỉ khi enabled() là true; khi enabled() là false, price thay đổi sẽ ảnh hưởng gì?
A. Làm computed chuyển thành writable để nhận giá mới
B. Vẫn buộc computed chạy lại vì mọi signal đều là nguồn
C. Khiến effect được tạo tự động để cập nhật price
D. Không, vì price chưa là phụ thuộc ở nhánh hiện tại
Đáp án đúng: D

Một effect ghi log khi userId() thay đổi nhưng chỉ cần đọc theme() để bổ sung thông tin, nên làm gì?
A. Gọi theme.set() để loại nó khỏi dependency graph
B. Đọc theme bằng untracked() để không thêm phụ thuộc
C. Đọc theme trong computed() để bắt thêm phụ thuộc
D. Chuyển theme thành BehaviorSubject để tự hết theo dõi
Đáp án đúng: B

Ứng dụng cần đồng bộ màu theme hiện tại với thư viện biểu đồ không dùng Signals; lựa chọn nào phù hợp?
A. Dùng selectSignal để gọi API biểu đồ trong selector
B. Dùng reducer NgRx để truy cập trực tiếp DOM biểu đồ
C. Dùng effect theo theme để gọi API cập nhật biểu đồ
D. Dùng computed theo theme để ghi dữ liệu vào biểu đồ
Đáp án đúng: C

Một effect tạo timer khi accountId() thay đổi và timer cũ vẫn chạy sau thay đổi; cách xử lý nào phù hợp?
A. Đặt timer trong computed để Angular hủy tự động
B. Đặt timer trong template để hết hiệu lực khi render
C. Dùng signal.update để tự đóng timer khi có thay đổi
D. Đăng ký onCleanup để hủy timer trước lần chạy mới
Đáp án đúng: D

Component OnPush hiển thị count() trong template; khi signal được set sang giá trị mới, Angular xử lý thế nào?
A. Component được đánh dấu để kiểm tra giao diện
B. Đòi gọi detectChanges sau mọi lần cập nhật signal
C. Bỏ qua component vì OnPush chỉ nhận thay đổi Input
D. Tự thay OnPush thành chiến lược kiểm tra mặc định
Đáp án đúng: A

Một signal chứa mảng tasks được sửa bằng tasks().push(item) nhưng view không đổi; nguyên nhân chính nào đúng?
A. Đột biến mảng không tạo lần ghi signal báo thay đổi
B. Template OnPush không thể đọc giá trị kiểu array
C. computed() tự bỏ qua toàn bộ thay đổi của collection
D. Mảng trong signal luôn được Angular đóng băng sâu
Đáp án đúng: A

Một writable signal đang chứa số 5 và được set(5) lần nữa; mặc định điều gì xảy ra?
A. Effect đồng bộ được chạy ngay trong lệnh set()
B. Mọi computed phụ thuộc được tính lại ngay bất kể giá trị
C. Giá trị tương đương nên không phát thay đổi phụ thuộc
D. Signal tự tăng phiên bản dù giá trị không đổi
Đáp án đúng: C

Một Observable HTTP có thể chưa phát giá trị khi khởi tạo toSignal(); cần xử lý trạng thái đầu ra thế nào?
A. Chỉ dùng toSignal khi nguồn là Subject không phát
B. Cung cấp initialValue hoặc xử lý giá trị chưa có
C. Bắt buộc truyền requireSync:true cho HTTP bất đồng bộ
D. Tự giả định toSignal luôn chờ HTTP phát xong
Đáp án đúng: B

Khi gọi toSignal() từ service/component trong injection context phù hợp, subscription thường có vòng đời nào?
A. Chỉ bắt đầu sau lần đầu đọc signal trong template
B. Luôn cần tự gọi unsubscribe trên signal trả về
C. Được tạo mỗi lần một computed đọc signal
D. Được tạo ngay và dọn theo context khi bị hủy
Đáp án đúng: D

Một phần thư viện nhận Observable nhưng state hiện là signal; API interop nào thích hợp để đưa thay đổi signal vào RxJS?
A. Dùng toSignal(signalState) tạo Observable tương ứng
B. Dùng shareReplay(signalState) tạo Observable tương ứng
C. Dùng computed(signalState) tạo Observable tương ứng
D. Dùng toObservable(signalState) để tạo luồng RxJS
Đáp án đúng: D

Người dùng gõ nhiều từ khóa tìm kiếm liên tục, cần kết quả mới nhất và hủy yêu cầu cũ; operator nào phù hợp?
A. Dùng switchMap để hủy yêu cầu tìm cũ khi có từ mới
B. Dùng mergeMap để chạy mọi yêu cầu song song
C. Dùng exhaustMap để bỏ từ khóa mới khi đang tải
D. Dùng concatMap để xếp tất cả từ khóa vào hàng đợi
Đáp án đúng: A

Ô tìm kiếm chỉ nên gửi yêu cầu sau khi người dùng ngừng gõ 300 ms; cách nào đúng?
A. Dùng auditTime(300) để hủy mọi lần gõ liên tiếp
B. Dùng debounceTime(300) trên luồng từ khóa nhập
C. Dùng throttleTime(300) để luôn chờ người dùng dừng
D. Dùng sampleTime(300) để chỉ phát lúc ngừng gõ
Đáp án đúng: B

Luồng tìm kiếm phát cùng chuỗi từ khóa hai lần liên tiếp dù không đổi; cách loại sự kiện trùng nào phù hợp?
A. Dùng distinctUntilChanged() trước khi gọi HTTP
B. Dùng retry() trước HTTP để bỏ lần phát giống
C. Dùng takeLast() trước HTTP để khử giá trị trùng
D. Dùng repeat() trước HTTP để loại dữ liệu cũ
Đáp án đúng: A

Người dùng cần gửi tuần tự các thao tác sửa hồ sơ vì thứ tự ghi quan trọng; cách nào phù hợp?
A. Dùng switchMap để hủy lần ghi trước khi ghi mới
B. Dùng exhaustMap để bỏ các lần sửa sau lần đầu
C. Dùng concatMap để ghi tuần tự theo thứ tự phát
D. Dùng mergeMap để ghi song song bất chấp thứ tự
Đáp án đúng: C

Nút Thanh toán có nguy cơ được bấm nhiều lần khi yêu cầu đầu chưa xong; operator nào giúp bỏ lần bấm thêm?
A. Dùng mergeMap để chạy mọi lần bấm đồng thời
B. Dùng switchMap để hủy lần thanh toán trước
C. Dùng concatMap để xếp mọi lần bấm vào hàng đợi
D. Dùng exhaustMap để bỏ click khi yêu cầu còn chạy
Đáp án đúng: D

Ba ảnh độc lập được tải lên và có thể chạy đồng thời với số lượng giới hạn; cách nào phù hợp?
A. Dùng switchMap để chỉ giữ ảnh được chọn sau cùng
B. Dùng mergeMap với giới hạn concurrency cho tải lên
C. Dùng exhaustMap để bỏ hai ảnh khi ảnh đầu đang tải
D. Dùng concatMap để luôn chỉ tải một ảnh tại một thời điểm
Đáp án đúng: B

Cần chờ hai HTTP Observable hoàn tất rồi nhận kết quả cuối của cả hai một lần; cách nào phù hợp?
A. Dùng merge để nhận một cặp kết quả khi hai nguồn xong
B. Dùng combineLatest để phát ngay khi nguồn đầu hoàn tất
C. Dùng forkJoin để tổng hợp khi mọi nguồn hoàn tất
D. Dùng race để chờ cả hai rồi chọn kết quả cuối
Đáp án đúng: C

Hai bộ lọc Observable cùng thay đổi; cần tính lại danh sách khi bất kỳ bộ lọc đổi sau khi cả hai có giá trị; dùng gì?
A. Dùng combineLatest để theo dõi cả hai nguồn đã phát
B. Dùng zip để phát ngay khi một bộ lọc thay đổi
C. Dùng forkJoin để cập nhật khi mỗi bộ lọc phát giá trị
D. Dùng race để tính lại khi một bộ lọc thay đổi
Đáp án đúng: A

Khi nhấn nút Lưu, cần lấy trạng thái tùy chọn mới nhất nhưng không lưu mỗi lần tùy chọn thay đổi; dùng gì?
A. Dùng combineLatest vì chỉ phát khi luồng nút kích hoạt
B. Dùng merge vì luôn ghép giá trị từ hai luồng vào một
C. Dùng withLatestFrom trên luồng bấm nút với luồng tùy chọn
D. Dùng forkJoin vì chỉ đợi giá trị mới nhất không cần complete
Đáp án đúng: C

Một lần HTTP tìm kiếm bị lỗi nhưng người dùng cần tiếp tục nhập từ khóa và tìm tiếp; nên đặt catchError ở đâu?
A. Đặt catchError ngoài subscription sau khi stream đóng
B. Đặt catchError trong Observable con của switchMap
C. Đặt catchError sau switchMap và trả về EMPTY
D. Đặt catchError trước debounceTime để bắt lỗi HTTP
Đáp án đúng: B

Một component đang subscribe thủ công vào luồng dài hạn; cần tự hủy subscription theo lúc component bị phá hủy bằng gì?
A. Dùng retryWhen() để dọn subscription khi phá hủy
B. Dùng takeUntilDestroyed() gắn với DestroyRef phù hợp
C. Dùng shareReplay(1) để luôn tự hủy cùng component
D. Dùng take(1) để vẫn nhận mọi cập nhật đến khi hủy
Đáp án đúng: B

Template dùng AsyncPipe để hiển thị dữ liệu từ user$; AsyncPipe giải quyết việc gì?
A. Tự retry mọi lỗi HTTP cho đến khi thành công
B. Biến Observable thành Promise được lưu trên server
C. Tự ghi mọi emission vào Store bằng reducer
D. Đăng ký và dọn subscription theo vòng đời view
Đáp án đúng: D

Hai component cùng subscribe một HTTP Observable cold khiến API chạy hai lần; cách chia sẻ kết quả nào phù hợp?
A. Dùng shareReplay với cache phản hồi được kiểm soát
B. Dùng map để sao chép Result cho hai subscription
C. Dùng filter để giữ một request giữa hai component
D. Dùng distinctUntilChanged để HTTP chỉ chạy một lần
Đáp án đúng: A

Một component mới subscribe sau khi trạng thái BehaviorSubject đã đổi sang ready; nhận gì ngay khi subscribe?
A. Chỉ nhận các giá trị phát sau khi subscribe thành công
B. Nhận toàn bộ lịch sử từ giá trị đầu đến ready
C. Nhận giá trị ready hiện tại trước các cập nhật tiếp
D. Không nhận gì cho đến khi gọi complete trên Subject
Đáp án đúng: C

Một tác vụ HTTP đang loading cần tắt cờ khi hoàn tất, lỗi hoặc bị hủy; operator nào phù hợp?
A. Dùng finalize() đặt ở chuỗi xử lý tác vụ đó
B. Dùng map() để tắt cờ sau mọi lỗi của nguồn
C. Dùng filter() để chạy dù bị unsubscribe sớm
D. Dùng take(1) để luôn chạy cleanup khi lỗi
Đáp án đúng: A

Một stream HTTP cần thêm ghi log nhưng giữ nguyên dữ liệu cho các operator phía sau; nên dùng gì?
A. Dùng map để luôn thay dữ liệu bằng một log message
B. Dùng reduce để đợi complete trước khi ghi mỗi log
C. Dùng switchMap để chuyển giá trị thành luồng log
D. Dùng tap để quan sát giá trị mà không biến đổi nó
Đáp án đúng: D

Một stream phát các số 2, 3, 4 và cần hiển thị tổng tích lũy sau từng lần phát; operator nào phù hợp?
A. Dùng scan((sum, n) => sum + n, 0) để cộng dồn
B. Dùng pairwise() để cộng từ đầu qua từng lần phát
C. Dùng combineLatest() để giữ tổng sau từng lần phát
D. Dùng reduce((sum, n) => sum + n, 0) để phát từng tổng
Đáp án đúng: A

Một stream dùng combineLatest với trạng thái phụ chưa phát lần nào nên màn hình chưa có kết quả; cách khởi tạo nào phù hợp?
A. Dùng takeLast cho trạng thái phụ để phát ngay giá trị đầu
B. Dùng startWith cho trạng thái phụ để có giá trị ban đầu
C. Dùng debounceTime cho trạng thái phụ để tự tạo giá trị
D. Dùng skipUntil cho trạng thái phụ để tạo dữ liệu đầu
Đáp án đúng: B

Một Observable từ HttpClient được subscribe hai lần trong hai callback khác nhau; hành vi thông thường là gì?
A. Subscription sau chỉ đọc lại dữ liệu từ subscription trước
B. Mỗi subscription có thể kích hoạt một HTTP request riêng
C. Hai subscription mặc định luôn dùng một response cache chung
D. Mỗi subscribe tự biến HTTP thành hot Observable dùng chung
Đáp án đúng: B

Một component tự giữ một Subject để phát thao tác UI và nhiều listener subscribe; đặc điểm nào đúng?
A. Subject đợi mọi subscriber hoàn tất mới cho phép next
B. Subject không cho subscribe khi có nhiều listener đồng thời
C. Subject lưu toàn bộ lịch sử sự kiện để phát lại cho người đến sau
D. Subject có thể multicast giá trị mới tới nhiều subscriber
Đáp án đúng: D

Trong NgRx Store, Action nên đại diện cho loại thông tin nào?
A. Một bản snapshot mutable của toàn bộ giao diện
B. Kết nối HTTP sống lâu với danh sách dữ liệu hiện tại
C. Hàm trực tiếp sửa thuộc tính của component đang hiển thị
D. Sự kiện đã xảy ra và payload cần cho chuyển trạng thái
Đáp án đúng: D

NgRx reducer cần cập nhật danh sách khi nhận action thành công; nguyên tắc nào phù hợp?
A. Gửi thêm action từ reducer để kích hoạt API liên quan
B. Thực thi HTTP trong reducer rồi cập nhật state sau đó
C. Trả state mới bất biến thay vì sửa trực tiếp state cũ
D. Đổi mảng gốc bằng push và trả lại chính state cũ
Đáp án đúng: C

Một màn hình cần số sản phẩm đang chọn từ Store; selector tạo bằng createSelector giúp gì?
A. Đổi state nguồn bằng thao tác set trực tiếp từ selector
B. Thực hiện HTTP request mỗi khi component đọc selector
C. Dẫn xuất state và memoize khi các đầu vào không đổi
D. Tự lưu số đã chọn lên localStorage khi selector chạy
Đáp án đúng: C

Một action loadProducts được dispatch và cần gọi API rồi dispatch thành công/thất bại; nơi xử lý nào phù hợp?
A. NgRx selector gửi HTTP và trả state mới cho Store
B. NgRx reducer gọi API rồi chờ Promise trước khi trả state
C. NgRx Action creator tự subscribe HTTP khi được gọi
D. NgRx Effect nghe action và gọi API qua Observable
Đáp án đúng: D

Trong NgRx Effects, toán tử nào chọn đúng action type trước khi xử lý sự kiện?
A. Dùng on(loadProducts) bên trong luồng HTTP
B. Dùng computed(loadProducts) để lọc luồng Actions
C. Dùng select(loadProducts) trên stream Actions
D. Dùng ofType(loadProducts) trên stream Actions
Đáp án đúng: D

Sau dispatch một action, thứ tự cập nhật cơ bản trong NgRx là gì?
A. Reducer chạy trước Effects trong cùng lần dispatch
B. Action được phát đến component trước khi reducer nhận
C. Effects chạy xong HTTP trước khi reducer xử lý action
D. Selector ghi state trước rồi reducer mới nhận action
Đáp án đúng: A

Một NgRx Effect bắt lỗi HTTP bằng catchError bên ngoài toàn bộ Actions stream, khiến effect ngừng nghe action mới; nên sửa thế nào?
A. Bỏ nhánh failure để effect tự phát action thành công
B. Bắt lỗi ở stream HTTP bên trong flattening operator
C. Đặt catchError ngoài cùng rồi trả EMPTY cho effect
D. Chuyển bắt lỗi sang reducer để nó nhận HTTP failure
Đáp án đúng: B

Một component dùng NgRx Store nhưng template cần giá trị dạng Signal, API nào phù hợp?
A. Dùng store.selectSignal(selector) để đọc state dạng signal
B. Dùng createReducer(selector) để đọc state dạng signal
C. Dùng store.dispatch(selector) để nhận state dạng signal
D. Dùng store.select(selector).set() để sửa state dạng signal
Đáp án đúng: A

Một dialog chỉ cần lưu việc đang mở và tab hiện tại, không liên quan phần còn lại của ứng dụng; nên chọn gì?
A. Giữ state cục bộ bằng signal trong component liên quan
B. Biến state tab thành action của reducer toàn ứng dụng
C. Dùng Effect để giữ state đang mở thay cho component
D. Đưa mọi trạng thái dialog vào global NgRx Store ngay
Đáp án đúng: A

Một danh sách entity lớn cần cập nhật từng sản phẩm theo id trong NgRx Store; công cụ nào phù hợp?
A. Dùng effect() để tự biến entity thành state chuẩn hóa
B. Dùng takeUntilDestroyed để phân loại entity theo id
C. Dùng AsyncPipe để chuẩn hóa bản ghi trong reducer
D. Dùng NgRx Entity adapter để quản lý tập entity theo id
Đáp án đúng: D

Một ứng dụng có giỏ hàng hiển thị ở nhiều route và cần phục hồi nhất quán sau điều hướng; cách tổ chức nào phù hợp?
A. Chỉ phát giỏ bằng DOM event mà không lưu state chung
B. Chỉ giữ giỏ trong biến cục bộ của trang sản phẩm
C. Đặt giỏ trong state dùng chung với reducer và selector
D. Đặt giỏ riêng trong từng component rồi tự so sánh
Đáp án đúng: C

Khi kiểm thử một Observable dùng debounceTime và switchMap, kỹ thuật nào giúp điều khiển mốc thời gian giả lập?
A. Chỉ kiểm tra hàm tạo Observable mà không subscribe
B. Chỉ kiểm tra có subscription mà không kiểm kết quả
C. Dùng TestScheduler với marble để kiểm thời gian
D. Dùng setTimeout thực nhiều giây trước mọi kỳ vọng test
Đáp án đúng: C

Khi viết test cho switchMap với hai truy vấn chồng nhau, trường hợp nào phải xác nhận?
A. Mọi yêu cầu được queue và chỉ chạy tuần tự từng cái
B. Kết quả yêu cầu cũ không xuất hiện sau yêu cầu mới
C. Yêu cầu mới bị bỏ qua đến khi yêu cầu cũ hoàn tất
D. Cả hai yêu cầu đều luôn phát kết quả theo thứ tự gọi
Đáp án đúng: B

Một reducer NgRx nhận action addItem và phải được unit test không phụ thuộc API; phép kiểm nào phù hợp?
A. So state đầu vào, action và state được reducer trả về
B. Thay state bằng Subject rồi chờ subscription complete
C. Chạy Effect trước khi kiểm đầu ra của mọi lần reducer
D. Khởi động trình duyệt và gửi HTTP thật để gọi reducer
Đáp án đúng: A

Một màn hình Angular kết hợp bộ lọc signal đồng bộ với danh sách từ HTTP Observable và cần tránh trạng thái rời rạc; hướng nào phù hợp?
A. Subscribe mỗi lần change detection chạy để cập nhật data
B. Chọn ranh giới Signals–RxJS và dẫn xuất state hiển thị
C. Dùng reducer để phát HTTP ngay trong hàm computed signal
D. Tạo effect ghi đè liên tục cả hai nguồn ở mọi component
Đáp án đúng: B

Một form có các trạng thái idle, saving, success, error nhưng khi lưu lại sau lỗi vẫn hiện thông báo lỗi cũ; cách quản lý nào phù hợp?
A. Để nhánh thất bại cập nhật giao diện ở lần lưu tiếp
B. Chỉ dùng debounceTime để tự xóa lỗi trước mọi yêu cầu
C. Đặt saving khi bắt đầu lượt lưu mới, xóa lỗi cũ
D. Đặt mỗi trạng thái vào một boolean độc lập không kiểm tra
Đáp án đúng: C
