Câu 1: Một component nhận object hồ sơ từ state, sửa trực tiếp profile.name rồi gọi setProfile(profile) nhưng giao diện không đổi; cách sửa nào phù hợp?
A. Chỉ thêm key vào thẻ chứa tên người dùng
B. Gọi setProfile với cùng reference object đã sửa
C. Tạo object mới từ state cũ rồi gọi setProfile
D. Gọi useMemo để ép React render toàn trang
Đáp án đúng: C

Câu 2: Một nút tăng số lượng hai lần trong cùng handler dùng setCount(count + 1) hai lần nhưng chỉ tăng một; nên đổi ra sao?
A. Gọi setCount rồi đọc count ngay lập tức
B. Dùng hai lần setCount(count) trong handler
C. Dùng useRef thay cho toàn bộ state của bộ đếm
D. Dùng hai lần setCount(prev => prev + 1)
Đáp án đúng: D

Câu 3: Khi danh sách sản phẩm được sắp xếp lại, dùng index làm key khiến ô nhập liệu gắn sai hàng; nên chọn key nào?
A. Dùng Math.random() khi tạo từng row
B. Dùng ID ổn định gắn với từng sản phẩm
C. Dùng vị trí của sản phẩm trong mảng mới
D. Dùng timestamp ở lần render gần nhất
Đáp án đúng: B

Câu 4: Một developer đặt useState bên trong if theo quyền người dùng, rồi gặp lỗi thứ tự hooks khi đổi quyền; cách tổ chức đúng là gì?
A. Gọi hooks ở top level, đặt điều kiện ở logic sau
B. Gọi hook trong callback của nút thay đổi quyền
C. Chỉ gọi hook khi điều kiện quyền hiện tại là true
D. Đặt hook trong vòng lặp của các role hiện có
Đáp án đúng: A

Câu 5: Một component cần subscribe WebSocket roomId và hủy kết nối khi room đổi; vị trí triển khai nào hợp lý?
A. Dùng useEffect với roomId và hàm cleanup
B. Mở kết nối trong useMemo không có cleanup
C. Mở kết nối trong thân component mỗi lần render
D. Chỉ tạo kết nối trong hàm render của danh sách
Đáp án đúng: A

Câu 6: Giá sau chiết khấu phụ thuộc price và discount đã có trong state; cách tính nào tránh state dư và lệch dữ liệu?
A. Lưu total ở state riêng, đồng bộ bằng nhiều effect
B. Tính derived value từ price và discount khi render
C. Ghi trực tiếp vào DOM từ sự kiện thay đổi giá
D. Đổi total thành ref và không đồng bộ với render
Đáp án đúng: B

Câu 7: Một timer ID cần giữ qua các render nhưng không được hiển thị; dùng cơ chế nào?
A. Đưa ID vào prop truyền cho tất cả child nodes
B. Đặt ID trong biến cục bộ của thân component
C. Lưu ID trong useRef để không kích hoạt rerender
D. Lưu ID trong useState để mỗi thay đổi rerender
Đáp án đúng: C

Câu 8: Một phép biến đổi 50.000 bản ghi tốn CPU, chỉ phụ thuộc vào list và filter; tối ưu có điều kiện nào?
A. Dùng useRef rồi cập nhật trực tiếp DOM danh sách
B. Dùng useCallback để lưu kết quả mảng đã lọc
C. Dùng useMemo với dependencies list và filter
D. Dùng useEffect để luôn tính lại sau mọi render
Đáp án đúng: C

Câu 9: Một button con dùng React.memo nhưng vẫn rerender khi parent tạo callback mới mỗi lần; khi tối ưu thật sự cần thiết, nên thử gì?
A. Ổn định callback bằng useCallback đúng dependencies
B. Gọi setState ở button mỗi khi parent rerender
C. Đưa toàn bộ callback vào useEffect của parent
D. Đổi key button thành random ở mỗi lần render
Đáp án đúng: A

Câu 10: Hai màn hình dùng cùng component Editor nhưng khi đổi documentId vẫn giữ draft của tài liệu cũ; cách reset theo định danh nào?
A. Đặt key theo số lần render của component cha
B. Chuyển draft sang biến module dùng chung mọi file
C. Đặt key cho Editor theo documentId hiện tại
D. Giữ cùng key và tăng số biến state trong Editor
Đáp án đúng: C

Câu 11: Một hàm khởi tạo state rất tốn chi phí nhưng kết quả chỉ cần khi mount; nên dùng cú pháp nào?
A. Gọi hàm khởi tạo trong JSX để giữ kết quả
B. Đặt hàm vào dependency list của useEffect
C. Gọi hàm đó rồi truyền kết quả vào mọi useState
D. Truyền hàm khởi tạo vào useState để gọi lazy
Đáp án đúng: D

Câu 12: Một component gắn listener resize trong effect và đổi route nhiều lần, số callback tăng liên tục; cần bổ sung gì?
A. Cleanup gỡ đúng listener đã đăng ký trong effect
B. Đổi useEffect thành useState mà giữ listener
C. Đặt listener vào JSX để React tự bỏ đăng ký
D. Gọi thêm listener mới khi component unmount
Đáp án đúng: A

Câu 13: Một nút xuất báo cáo đang khai báo onClick={downloadReport(id)} và tự chạy khi render; cách gắn handler phù hợp?
A. Dùng onClick={setTimeout(downloadReport(id))}
B. Dùng onClick={useEffect(downloadReport(id))}
C. Dùng onClick={downloadReport(id)} như cũ
D. Dùng onClick={() => downloadReport(id)}
Đáp án đúng: D

Câu 14: Trong StrictMode lúc phát triển, effect ghi log thấy setup, cleanup rồi setup lại; diễn giải nào đúng?
A. React kiểm tra cleanup bằng chu kỳ thử trong dev
B. Effect chạy lại vì toàn bộ state đã bị xóa
C. React bỏ qua dependency array trong production
D. Production luôn gọi mọi effect hai lần liên tục
Đáp án đúng: A

Câu 15: Một component cần hiển thị nhiều phần tử ngang hàng nhưng không muốn thêm thẻ div làm hỏng layout; cách nào đúng?
A. Bọc bằng một input có thuộc tính hidden
B. Trả mảng phần tử không dùng key trong list
C. Bọc các phần tử bằng thẻ div vô hình
D. Bọc các phần tử bằng React Fragment
Đáp án đúng: D

Câu 16: Một nút trong card có handler riêng, click nút đồng thời kích hoạt handler ở card cha; muốn chặn nổi bọt thì làm gì?
A. Xóa dependency của useEffect ở component cha
B. Đổi handler nút thành onMouseEnter của card
C. Gọi event.preventDefault() trong handler nút
D. Gọi event.stopPropagation() trong handler nút
Đáp án đúng: D

Câu 17: Hai component FilterPanel và ResultsTable cần dùng cùng bộ lọc và cập nhật đồng bộ; cách chia sẻ state nào phù hợp?
A. Đưa state lên parent chung rồi truyền props xuống
B. Đọc giá trị từ DOM của FilterPanel khi cần hiển thị
C. Đặt useState riêng trong mỗi component rồi tự đồng bộ
D. Lưu bộ lọc trong biến cục bộ của file ResultsTable
Đáp án đúng: A

Câu 18: Theme của ứng dụng được dùng ở nhiều cấp cây component và ít thay đổi; nên cân nhắc giải pháp nào?
A. Đọc theme từ DOM mỗi khi component render lại
B. Truyền theme qua từng prop của mọi component
C. Cung cấp theme qua Context ở phạm vi thích hợp
D. Gán theme vào biến toàn cục và ép reload trang
Đáp án đúng: C

Câu 19: Một Context cung cấp cả theme và con trỏ chuột thay đổi liên tục; các consumer chỉ dùng theme vẫn rerender; nên làm gì?
A. Thêm nhiều state trong cùng một provider object
B. Đặt tất cả consumer vào một component lớn hơn
C. Tách theme và vị trí chuột thành hai Context
D. Truyền lại mọi giá trị context bằng JSON stringify
Đáp án đúng: C

Câu 20: Logic giỏ hàng có hành động thêm, xóa và áp voucher với nhiều quy tắc chuyển trạng thái; giải pháp nào giúp gom logic?
A. Dùng useReducer với action và reducer thuần
B. Dùng useMemo để trực tiếp sửa giỏ hàng trong render
C. Gọi useRef để thay toàn bộ quy tắc xử lý state
D. Đưa mọi thay đổi vào từng input onBlur riêng
Đáp án đúng: A

Câu 21: Một form đăng ký cần phản ánh giá trị username ngay khi người dùng nhập; cách nào là controlled input?
A. Chỉ khai báo defaultValue và không lưu state
B. Truyền value cố định và không có onChange handler
C. Chỉ đọc document.querySelector khi render giao diện
D. Kết hợp value từ state và onChange cập nhật state
Đáp án đúng: D

Câu 22: Một form tìm kiếm đơn giản không cần đồng bộ ký tự với giao diện trong lúc gõ; cách nào có thể đọc giá trị khi submit?
A. Gán value vào state rồi bỏ onChange hoàn toàn
B. Đặt giá trị vào biến module cập nhật khi gõ
C. Dùng useEffect để đọc DOM trong mọi lần render
D. Dùng uncontrolled input với ref hoặc FormData
Đáp án đúng: D

Câu 23: Bấm nút lưu trong thẻ form khiến trình duyệt reload và mất dữ liệu draft; handler submit nên làm gì?
A. Gọi stopPropagation để luôn ngăn tải lại trang
B. Bỏ hoàn toàn thuộc tính name của các input
C. Gọi preventDefault rồi xử lý gửi dữ liệu hợp lệ
D. Đặt useMemo bao quanh action của form submit
Đáp án đúng: C

Câu 24: Người dùng gõ username nhanh và API kiểm tra trùng trả phản hồi cũ sau phản hồi mới; cần bảo vệ tình huống nào?
A. Luôn ưu tiên response trả về trước để giảm delay
B. Chỉ kiểm tra trùng lúc component được mount lần đầu
C. Chỉ áp dụng kết quả của yêu cầu kiểm tra mới nhất
D. Luôn giữ kết quả của mọi lần gõ trong cùng field
Đáp án đúng: C

Câu 25: Form nhận lỗi từ server nhưng chỉ hiện banner chung; cách hiển thị nào hỗ trợ người dùng sửa trường sai?
A. Gắn thông báo lỗi với field tương ứng và hướng dẫn rõ
B. Chỉ xóa toàn bộ dữ liệu form rồi yêu cầu nhập lại
C. Chỉ đổi màu viền đỏ của toàn bộ thẻ form bên ngoài
D. Chỉ ghi lỗi vào console của trình duyệt người dùng
Đáp án đúng: A

Câu 26: Sau khi lưu hồ sơ, API trả 409 do dữ liệu đã được sửa ở tab khác; form nên xử lý ra sao?
A. Cập nhật màn hình thành dữ liệu mới mà không báo
B. Xóa draft và hiển thị thành công trước khi reload
C. Giữ draft và cho người dùng xử lý xung đột
D. Thử POST liên tục đến khi server cho phép ghi đè
Đáp án đúng: C

Câu 27: Ứng dụng cập nhật trạng thái like ngay khi người dùng bấm, nhưng API từ chối thao tác; hướng nào đảm bảo tính nhất quán?
A. Rollback hoặc reconcile theo kết quả cuối từ server
B. Tự sửa trực tiếp số like trong DOM mà không đổi state
C. Luôn giữ số like đã tăng bất kể phản hồi backend
D. Xóa hết cache và giữ UI ở trạng thái loading mãi
Đáp án đúng: A

Câu 28: Một nút thanh toán bị nhấn hai lần khi request đầu chưa trả; biện pháp UI nào hữu ích nhưng chưa đủ cho tính đúng đắn?
A. Chỉ dùng React.memo cho nút để không rerender
B. Chỉ đổi màu nút và để gửi hai request bình thường
C. Chỉ ẩn nút sau khi cả hai response hoàn tất
D. Khóa nút lúc gửi, kết hợp idempotency phía server
Đáp án đúng: D

Câu 29: Khi tổ chức source code cho ứng dụng React lớn với các module Orders và Customers, nguyên tắc nào giúp dễ bảo trì?
A. Chỉ chia thư mục theo phần mở rộng của từng file
B. Đặt mọi API call vào cùng file giao diện App.jsx
C. Đưa toàn bộ thành phần dùng riêng vào thư mục global
D. Nhóm source theo từng tính năng Orders và Customers
Đáp án đúng: D

Câu 30: Một custom hook useOrderList được gọi ở hai component khác nhau, mỗi nơi có useState riêng; điều nào đúng?
A. Mỗi lần gọi hook có state riêng nếu không dùng store
B. Custom hook chỉ được dùng một lần trên một trang
C. Mọi lần gọi custom hook tự động chia sẻ cùng state
D. Dữ liệu state của hook luôn được đồng bộ qua DOM
Đáp án đúng: A

Câu 31: Một khu vực cần dùng giỏ hàng qua nhiều route, nhưng provider đặt bên trong trang Cart nên mất state khi chuyển route; cần thay đổi gì?
A. Tạo lại provider trong mỗi lần render của Header
B. Đưa provider xuống sâu hơn từng dòng của Cart
C. Đặt key ngẫu nhiên cho provider mỗi lần điều hướng
D. Đưa provider lên ancestor tồn tại giữa các route
Đáp án đúng: D

Câu 32: Một danh sách được lọc từ products và searchTerm trong cùng component; vì sao không nên chép filteredProducts vào state riêng theo mỗi prop?
A. State lọc tự động trở thành readonly nên không cập nhật
B. Tránh state bản sao, suy ra từ nguồn và bộ lọc
C. React không cho phép lưu mảng trong useState thông thường
D. Các danh sách lọc phải lưu vào sessionStorage mới render
Đáp án đúng: B

Câu 33: Một menu điều hướng dùng thẻ a thông thường giữa các trang nội bộ, làm tải lại toàn bộ SPA; với React Router nên chọn gì?
A. Dùng button kèm window.location.reload()
B. Dùng anchor với target=_blank cho mọi route
C. Dùng Link cho navigation trong ứng dụng
D. Dùng effect đổi địa chỉ sau từng render
Đáp án đúng: C

Câu 34: Trang chi tiết /orders/123 cần đọc ID đơn hàng từ đường dẫn; hook React Router nào thích hợp?
A. Đọc trạng thái toàn cục qua useContext()
B. Đọc tham số định tuyến qua useParams()
C. Đọc giá trị trường nhập qua useRef()
D. Đọc tiêu đề trang thông qua useId()
Đáp án đúng: B

Câu 35: Bộ lọc sản phẩm cần chia sẻ được qua URL và giữ khi refresh; đặt state ở đâu?
A. Giữ bộ lọc riêng trong state không lưu lại
B. Đồng bộ bộ lọc với query string của URL
C. Đưa bộ lọc vào biến JS dùng chung module
D. Đặt bộ lọc trong CSS custom properties
Đáp án đúng: B

Câu 36: Một trang Settings có các tuyến con Profile và Security cần hiện trong khung giao diện chung; thành phần nào chứa nội dung route con?
A. Dùng Outlet tại layout route cấp cha
B. Dùng Fragment để tự tìm URL con tương ứng
C. Dùng Suspense để đọc path của trình duyệt
D. Dùng Portal để thay thế toàn bộ cây Router
Đáp án đúng: A

Câu 37: Sau khi gửi form thành công, ứng dụng cần chuyển về trang danh sách kèm thông báo; cách điều hướng chủ động nào phù hợp?
A. Gọi Link() như một hàm ngay trong hàm render
B. Gọi navigate() sau khi lưu thành công
C. Đổi location bằng effect chạy trên mỗi render
D. Gán key mới cho Router khi người dùng submit
Đáp án đúng: B

Câu 38: Một trang ẩn nút Delete khi người dùng không phải quản trị; điều gì vẫn bắt buộc ở API xóa?
A. Chỉ cần bảo vệ route trước khi tải component
B. Chỉ cần ẩn nút nên endpoint được coi là an toàn
C. Chỉ cần lưu role trong localStorage của browser
D. Phải kiểm quyền tại server với tài nguyên yêu cầu
Đáp án đúng: D

Câu 39: Module báo cáo ít sử dụng làm main bundle lớn dù người dùng không mở route; cách chia code nào hợp lý?
A. Dùng useMemo quanh mọi component của báo cáo
B. Dùng import động cho component của route nặng
C. Đặt dữ liệu báo cáo vào cùng context global
D. Import tĩnh cả module báo cáo trong App root
Đáp án đúng: B

Câu 40: Một component được tải qua React.lazy nhưng người dùng thấy màn hình trống lúc chunk chưa về; nên bổ sung gì?
A. Thêm key ngẫu nhiên cho root của toàn ứng dụng
B. Đổi mọi event handler thành callback bất đồng bộ
C. Thêm useReducer vào từng component bên trong
D. Đặt Suspense fallback quanh vùng tải trì hoãn
Đáp án đúng: D

Câu 41: Một trang dùng dữ liệu từ API có thể chưa tải, trả lỗi hoặc trả mảng rỗng; giao diện nên phân biệt thế nào?
A. Chỉ hiện thông báo lỗi khi dữ liệu chưa khởi tạo
B. Mặc định render bản ghi giả nếu API còn đang tải
C. Chỉ hiện spinner cả khi API trả mảng rỗng thành công
D. Phân biệt loading, error, empty và content
Đáp án đúng: D

Câu 42: Người dùng chuyển khỏi trang Product trước khi fetch hoàn tất; cần ngăn tác vụ không còn cần thiết và dọn effect thế nào?
A. Ghi response vào DOM dù trang đã bị unmount
B. Dùng setTimeout để chờ cho request kết thúc
C. Sử dụng AbortController để hủy fetch phù hợp
D. Đổi thành useMemo nhưng giữ request đang chạy
Đáp án đúng: C

Câu 43: Người dùng gõ bộ lọc A rồi B, nhưng response A về sau B và ghi đè bảng; hướng kiểm soát nào đúng?
A. Giữ request đầu làm dữ liệu ưu tiên của bảng
B. Gọi lại render trong response A để sửa dữ liệu
C. Bỏ kết quả cũ bằng request ID hoặc abort
D. Áp dụng mọi response theo thứ tự chúng về
Đáp án đúng: C

Câu 44: Ứng dụng dùng cache server-state cho danh sách orders và chuyển tenant, nhưng key chỉ là orders; cần thay đổi gì?
A. Đưa tenant và filter vào khóa truy vấn cache
B. Thêm key của component theo thời gian hiện tại
C. Xóa tenant khỏi mọi request để cache dễ tái dùng
D. Giữ nguyên key và chỉ đổi chữ trên giao diện
Đáp án đúng: A

Câu 45: Sau khi cập nhật đơn hàng thành công, trang danh sách giữ dữ liệu cache cũ; với thư viện query cache nên làm gì?
A. Chỉ gọi React.memo trên component OrdersList
B. Invalidate hoặc cập nhật cache liên quan tới đơn
C. Đặt staleTime thành vô hạn cho tất cả query
D. Chỉ xóa thuộc tính key trên các dòng trong list
Đáp án đúng: B

Câu 46: Một query cache có staleTime dài, API đổi dữ liệu ở server nhưng UI chưa tự refetch; staleTime có ý nghĩa gì?
A. Thời gian khóa UI ngay cả khi request đã xong
B. Thời gian đợi để render JSX sau một event
C. Dữ liệu được xem còn mới trước khi stale
D. Thời hạn bắt buộc xóa mọi dữ liệu khỏi bộ nhớ
Đáp án đúng: C

Câu 47: Khi client đổi từ page 1 sang page 2, query cache vẫn trả dữ liệu trang đầu vì key không chứa page; cần làm gì?
A. Đưa page hoặc cursor vào query key tương ứng
B. Dùng key ngẫu nhiên cho mỗi dòng dữ liệu hiển thị
C. Dùng cùng key và ép response luôn thành empty
D. Chỉ đổi tiêu đề hiển thị thành trang thứ hai
Đáp án đúng: A

Câu 48: Một component lỗi khi render làm hỏng một phần dashboard; muốn hiển thị giao diện dự phòng trong vùng đó, cơ chế nào hữu ích?
A. Đổi component thành async function trực tiếp
B. Dùng Error Boundary quanh vùng dễ lỗi render
C. Dùng useEffect bắt mọi exception của browser
D. Chỉ dùng try/catch trong handler nhấn nút
Đáp án đúng: B

Câu 49: Một input email hiển thị nhãn bằng thẻ span nhưng screen reader không công bố tên trường; cách khắc phục nào phù hợp?
A. Đổi span thành thẻ strong để tô đậm
B. Đặt title lên phần tử cha rồi giữ span
C. Đặt placeholder thay nhãn mà không có label
D. Gắn label với input bằng htmlFor và id
Đáp án đúng: D

Câu 50: Một card dùng div có onClick để mở chi tiết, nhưng không thể kích hoạt bằng bàn phím; cách thiết kế nào nên ưu tiên?
A. Dùng button hoặc link đúng ngữ nghĩa
B. Chỉ thêm hiệu ứng hover cho div khi rê chuột
C. Thêm cursor:pointer lên div để hiện bàn tay
D. Chỉ gắn tabIndex vào div mà không hỗ trợ key
Đáp án đúng: A

Câu 51: Một modal có form dài mở ra nhưng focus vẫn ở nút phía dưới nền, khiến người dùng bàn phím bị lạc; cơ chế nào cần có?
A. Đặt autoFocus lên mọi input của modal cùng lúc
B. Chỉ tăng z-index để che tất cả phần tử bên dưới
C. Tắt mọi keyboard event bằng listener ở document
D. Giữ focus trong modal, trả lại khi đóng
Đáp án đúng: D

Câu 52: Sau khi gửi form, lỗi xuất hiện bằng React state nhưng người dùng screen reader không nghe thông báo; cách nào hỗ trợ?
A. Ghi thông báo lỗi trong console của trình duyệt
B. Đặt vùng thông báo với aria-live phù hợp
C. Đặt hidden cho toàn bộ nội dung thông báo lỗi
D. Chỉ đổi background màu đỏ của form khi lỗi
Đáp án đúng: B

Câu 53: Một trường số điện thoại báo định dạng sai dưới input, nhưng thông báo không nối với trường khi dùng screen reader; nên làm gì?
A. Đặt lỗi trong tooltip chỉ mở khi rê chuột
B. Chỉ tô viền đỏ input mà không nêu nội dung lỗi
C. Chỉ thêm class invalid vào phần tử bao ngoài
D. Liên kết thông báo lỗi bằng aria-describedby
Đáp án đúng: D

Câu 54: Nút chỉ có icon hình thùng rác và không có chữ hiển thị; cần cung cấp gì để screen reader xác định hành động?
A. Đặt accessible name như aria-label rõ nghĩa
B. Thêm key ngẫu nhiên để giữ tên nút ổn định
C. Chỉ đặt aria-hidden=true cho icon và cả nút
D. Thêm màu đỏ cho icon để mô tả hành động
Đáp án đúng: A

Câu 55: Ứng dụng dùng React Router chuyển trang mà focus vẫn ở link của trang trước; cần tính thêm hành vi nào?
A. Đưa focus tới tiêu đề trang mới khi điều hướng
B. Chỉ đổi màu navigation item theo đường dẫn mới
C. Tự động hủy focus bằng cách reload toàn bộ SPA
D. Giữ focus tại link cũ dù phần tử đã bị xóa
Đáp án đúng: A

Câu 56: Một ảnh trang trí đặt cạnh tiêu đề đã có nội dung tương đương; alt nào tránh lặp lời đọc không cần thiết?
A. Đặt alt bằng tiêu đề và đoạn mô tả dài hơn
B. Đặt alt bằng mọi từ khóa SEO của toàn trang
C. Đặt alt là đường dẫn file ảnh để dễ tìm
D. Dùng alt rỗng cho ảnh thuần trang trí
Đáp án đúng: D

Câu 57: Một dropdown tự viết dùng div và xử lý mouse click nhưng không hỗ trợ phím mũi tên; cần cân nhắc gì?
A. Chỉ đổi thành ul nhưng giữ tất cả hành vi chuột
B. Tăng kích thước vùng click rồi bỏ qua bàn phím
C. Dùng select native hoặc hỗ trợ đầy đủ phím
D. Dùng role=button cho mọi option trong danh sách
Đáp án đúng: C

Câu 58: Một nút Accordion mở đóng nội dung bằng state nhưng screen reader không biết trạng thái hiện tại; thuộc tính nào cần cập nhật?
A. Đồng bộ aria-hidden với số lần click trước
B. Chỉ thêm data-testid để mô tả panel hiện tại
C. Cập nhật aria-expanded theo trạng thái mở
D. Chỉ đổi màu nút khi panel được mở rộng
Đáp án đúng: C

Câu 59: Một bảng doanh thu có dòng header nhưng các thẻ cell đều là td; cấu trúc nào giúp công bố tiêu đề cột?
A. Dùng div và text đậm cho mọi ô tiêu đề
B. Dùng th và scope thích hợp cho ô tiêu đề
C. Dùng caption thay toàn bộ ô tiêu đề trong bảng
D. Chỉ thêm CSS font-weight cho dòng đầu
Đáp án đúng: B

Câu 60: Một bài test kiểm tra button Save chỉ bằng cách đọc state nội bộ của component; cách tiếp cận nào bền hơn với refactor?
A. Tương tác như user rồi kiểm tra UI thay đổi
B. Đọc tất cả hook state trước và sau mỗi render
C. Mock mọi hàm nội bộ rồi bỏ kiểm tra giao diện
D. Kiểm tra snapshot JSX mà không thực hiện click
Đáp án đúng: A

Câu 61: Test dùng getByTestId để tìm nút Submit, sau khi đổi markup vẫn pass dù mất tên truy cập; query nào có ý nghĩa hơn?
A. getByText('Submit') trên phần tử cha bất kỳ
B. getByRole('button', {name: 'Submit'})
C. getByTestId('submit-button') giữ nguyên như cũ
D. document.querySelector('div') để chọn nút
Đáp án đúng: B

Câu 62: Một thông báo Saved chỉ xuất hiện sau khi API trả thành công; RTL test dùng getByText ngay sau click nên chập chờn; chọn cách nào?
A. Chỉ tăng timeout cố định rồi đọc DOM ngay lập tức
B. Đọc state của hook trước khi click submit
C. Dùng findByRole hoặc waitFor cho cập nhật async
D. Đổi mọi kiểm thử thành snapshot tĩnh của form
Đáp án đúng: C

Câu 63: Một màn hình Orders gọi API và hiển thị danh sách; muốn test từ thao tác UI đến response giả mà không phụ thuộc backend thật, nên dùng gì?
A. Chỉ trả về một mảng cứng bên trong JSX test
B. Mock tầng network bằng MSW theo các tình huống
C. Thay trực tiếp mọi setState của component khi test
D. Chạy test trên database production cho sát thực tế
Đáp án đúng: B

Câu 64: Một luồng đăng nhập, chuyển route và gửi form phải hoạt động bằng bàn phím và từ API giả; lớp test nào phù hợp để kiểm chứng toàn luồng?
A. Chỉ kiểm tra component có tên bắt đầu bằng Form
B. Dùng e2e browser để kiểm tra tương tác thật
C. Chỉ test hàm format ngày riêng biệt với unit test
D. Chỉ đo tỷ lệ dòng code được phủ mà không chạy UI
Đáp án đúng: B

Câu 65: Trang dashboard chậm sau một lần thêm biểu đồ, nhưng nhóm chỉ nhìn số lần render từ console; công cụ nào đo được component tốn thời gian?
A. Dùng CSS inspector để đo màu của biểu đồ
B. Dùng tab Network chỉ xem kích thước file HTML
C. Dùng React Profiler đo thời gian render và commit
D. Dùng server access log để đếm số lần deploy
Đáp án đúng: C

Câu 66: Một bảng có 30.000 hàng gây lag khi cuộn dù truy vấn API nhanh; cách tối ưu đầu tiên nào phù hợp?
A. Đặt key ngẫu nhiên để thay toàn bộ các hàng
B. Dùng virtualization chỉ render hàng trong viewport
C. Bọc toàn bộ bảng bằng một React.memo duy nhất
D. Tăng số hàng DOM để trình duyệt cache chúng
Đáp án đúng: B

Câu 67: Một component được bọc React.memo nhưng dùng props object thay tham chiếu mỗi lần, profiler không cho thấy cải thiện; điều nên kiểm tra là gì?
A. Tên thuộc tính className trong DOM có đổi không
B. Độ ổn định props và chi phí render thực tế
C. Độ dài tên file component và thư mục import
D. Thứ tự các import CSS tại entry point ứng dụng
Đáp án đúng: B

Câu 68: Khi gõ ô tìm kiếm, cập nhật danh sách quá nặng làm input bị chậm, còn việc gõ cần ưu tiên; kỹ thuật nào hữu ích?
A. Gọi flushSync cho mọi lần nhập ký tự liên tiếp
B. Chuyển cập nhật text input thành transition chậm
C. Đánh dấu cập nhật danh sách là transition không khẩn
D. Đổi input thành contentEditable không quản lý
Đáp án đúng: C

Câu 69: Một danh sách lọc lớn dùng query từ controlled input, người dùng muốn thấy ký tự ngay dù danh sách chậm; cơ chế nào có thể áp dụng?
A. Dùng useRef thay query state để ngừng hiển thị chữ
B. Dùng useEffect không dependencies để lọc mọi frame
C. Dùng useId tạo key mới cho toàn bộ danh sách
D. Dùng useDeferredValue cho giá trị lọc tốn render
Đáp án đúng: D

Câu 70: Ảnh hero nằm trong viewport đầu còn hàng trăm ảnh sản phẩm ở dưới màn hình; chiến lược tải nào hợp lý?
A. Lazy load cả ảnh hero và mọi ảnh trong viewport
B. Chặn hiển thị hero cho tới khi tải hết các ảnh
C. Ưu tiên ảnh hero, lazy load ảnh dưới màn hình
D. Nạp sẵn mọi ảnh trước khi hiển thị bất kỳ chữ
Đáp án đúng: C

Câu 71: Một thư viện chart nặng chỉ được dùng trên route báo cáo nhưng xuất hiện trong main bundle; cách giải quyết nào hợp lý?
A. Tách route và import chart bằng lazy loading
B. Tăng font-size của biểu đồ để giảm tải JS
C. Đặt toàn bộ chart vào Context dùng chung các trang
D. Đưa thêm chart vào entry để browser cache sớm
Đáp án đúng: A

Câu 72: Ứng dụng có SSR, markup server dùng Date.now() còn lần render đầu client tính lại thời gian; lỗi hydration thường đến từ đâu?
A. React.memo đã được dùng cho component đồng hồ
B. HTML server và render đầu client không nhất quán
C. Router không có đủ số đường dẫn trong menu
D. CSS module không dùng className trên element đó
Đáp án đúng: B

Câu 73: Sau khi logout rồi login tài khoản khác, danh sách đơn hàng cache của user cũ hiện thoáng qua; biện pháp nào bảo vệ dữ liệu?
A. Chỉ thêm React.memo để khóa dữ liệu theo user
B. Ẩn danh sách bằng CSS nhưng giữ response cũ
C. Giữ nguyên cache và chỉ đổi tiêu đề người dùng
D. Xóa hoặc phân tách cache theo danh tính phiên
Đáp án đúng: D

Câu 74: Frontend React cần gọi dịch vụ ngoài bằng API key bí mật, developer muốn đặt key trong biến môi trường build; điều cần lưu ý gì?
A. Build production sẽ tự xóa mọi giá trị key
B. Đổi tên key thành SECRET sẽ tự được mã hóa
C. Biến môi trường frontend luôn chỉ tồn tại ở server
D. Biến nhúng vào bundle client không thể giữ bí mật
Đáp án đúng: D

Câu 75: Ứng dụng nhận HTML mô tả sản phẩm từ người bán và định chèn bằng dangerouslySetInnerHTML; yêu cầu bảo vệ nào thiết yếu?
A. Chỉ dùng React.Fragment để bỏ thẻ script lạ
B. Sanitize HTML đầu vào hoặc ưu tiên render text
C. Chỉ chuyển HTML sang useMemo để giảm render
D. Chỉ thêm CSS overflow:hidden quanh nội dung HTML
Đáp án đúng: B

Câu 76: Một API dùng cookie để xác thực POST sửa hồ sơ, frontend đặt CORS đúng origin; biện pháp bảo vệ nào vẫn cần xem xét?
A. Chỉ lưu userId trong state để kiểm tra submit
B. Chỉ tăng timeout fetch khi xác thực bằng cookie
C. Chống CSRF ở server với các request đổi dữ liệu
D. Chỉ dùng CORS để ngăn mọi form POST bên ngoài
Đáp án đúng: C

Câu 77: SPA hoạt động khi click Link nhưng refresh trực tiếp /orders/123 trả 404 từ web server; cần cấu hình deploy thế nào?
A. Bỏ React Router và chỉ dùng query params nội bộ
B. Fallback các route frontend về index.html
C. Bật cache dài cho mọi response 404 của server
D. Đưa mọi route vào từng tệp HTML được build riêng
Đáp án đúng: B

Câu 78: Sau deploy, người dùng mở tab cũ tải lazy chunk đã bị xóa; chiến lược cache phù hợp nào giảm lỗi phiên bản?
A. Dùng một tên file JS cố định và cache vô thời hạn
B. Giữ asset hash cũ đủ lâu và làm mới HTML hợp lý
C. Chỉ tắt tất cả tính năng lazy loading trên browser
D. Xóa asset cũ ngay rồi cache HTML vô hạn ở CDN
Đáp án đúng: B

Câu 79: Đội chuẩn bị phát hành SPA, pipeline chỉ chạy npm build mà không kiểm tra tương tác; bộ gate nào phù hợp hơn?
A. Kết hợp typecheck, lint, tests và smoke e2e
B. Chỉ kiểm tra server có phản hồi trang index.html
C. Chỉ chạy build rồi bỏ qua cảnh báo accessibility
D. Chỉ đo độ lớn file package.json ở mỗi commit
Đáp án đúng: A

Câu 80: Sau release React mới, người dùng mobile có INP tăng và nhiều lỗi JS nhưng dashboard chỉ xem số lần truy cập; nên bổ sung giám sát gì?
A. Đo Web Vitals và lỗi client theo version, thiết bị
B. Chỉ theo dõi lượng CSS class được dùng trong app
C. Chỉ xem thời gian chạy test unit trên laptop
D. Chỉ lấy số commit merge trong mỗi tuần phát hành
Đáp án đúng: A
