Câu 1: Trong Vue 3 Composition API, khi đọc ref số trong mã JavaScript cần thao tác nào?
A. Truy cập giá trị qua thuộc tính .value
B. Đọc thuộc tính .current trên ref
C. Gọi phương thức .get() của ref
D. Truy cập trực tiếp đối tượng ref
Đáp án đúng: A

Câu 2: Khi dùng reactive cho một object Vue 3, cơ chế phản ứng dựa vào điều gì?
A. Một event bus theo dõi tất cả field
B. Một getter riêng cho từng component
C. Một bản sao object được tạo mỗi lần
D. Proxy theo dõi thao tác trên object
Đáp án đúng: D

Câu 3: Vì sao destructure thuộc tính nguyên thủy từ reactive có thể mất tính phản ứng?
A. Proxy sẽ bị hủy khi destructure
B. Biến tách ra luôn thành computed ref
C. Thuộc tính bị chuyển sang readonly
D. Biến tách ra không còn đi qua proxy
Đáp án đúng: D

Câu 4: Khi dependency không đổi, computed trong Vue xử lý lần đọc kế tiếp ra sao?
A. Luôn tính lại mỗi lần template render
B. Chỉ tính lại sau thao tác nextTick
C. Tái sử dụng kết quả đã được cache
D. Không cho đọc khi chưa có watcher
Đáp án đúng: C

Câu 5: Khi muốn chạy hiệu ứng phụ dựa trên một nguồn cụ thể, watch hỗ trợ điều gì?
A. Chỉ định rõ nguồn để theo dõi đổi
B. Tự theo dõi mọi ref trong setup
C. Tự hủy tất cả component phụ thuộc
D. Tự gom mọi dependency trong template
Đáp án đúng: A

Câu 6: Tùy chọn immediate của watch làm thay đổi hành vi khởi chạy thế nào?
A. Đợi người dùng kích hoạt sự kiện
B. Chỉ chạy khi component bị unmount
C. Chạy callback ngay lúc thiết lập watch
D. Chạy callback sau lần đổi thứ hai
Đáp án đúng: C

Câu 7: Watcher cần đọc DOM đã cập nhật sau thay đổi state; tùy chọn flush nào phù hợp?
A. Dùng flush sync để chạy trước render
B. Dùng flush post để chạy sau cập nhật
C. Dùng flush pre để bỏ qua DOM cập nhật
D. Dùng flush idle để chờ không tương tác
Đáp án đúng: B

Câu 8: Trong Vue, nextTick giải quyết nhu cầu nào sau khi đổi state phản ứng?
A. Chờ vòng đời của component kết thúc
B. Chờ computed cập nhật đồng bộ xong
C. Chờ cập nhật DOM được Vue hoàn tất
D. Chờ mọi request API đã được gửi xong
Đáp án đúng: C

Câu 9: Nếu cần gắn thư viện DOM chỉ khi component đã xuất hiện, hook nào phù hợp?
A. Dùng onUnmounted để tạo DOM mới
B. Dùng onBeforeMount để đo DOM thật
C. Dùng onMounted khi DOM đã gắn
D. Dùng onUpdated để đăng ký lần đầu
Đáp án đúng: C

Câu 10: Component đăng ký listener của window lúc mount; khi rời trang cần làm gì?
A. Gỡ listener bằng hook onUnmounted
B. Giữ listener cho đến khi reload tab
C. Dùng watchEffect để nhân listener
D. Chuyển listener sang biến toàn cục
Đáp án đúng: A

Câu 11: Khi dùng shallowRef chứa object, chỉnh sửa field lồng sâu mặc định có gì khác?
A. Tự tạo reactive proxy cho field sâu
B. Không tự kích hoạt update do field sâu
C. Mọi field sâu đều trở thành computed
D. Luôn cập nhật template theo mọi field
Đáp án đúng: B

Câu 12: Khi muốn ngăn component con sửa object nhận được qua service, readonly hỗ trợ gì?
A. Sao chép object thành instance mới
B. Tạo proxy chặn việc gán qua proxy
C. Đóng băng vĩnh viễn mọi nguồn dữ liệu
D. Xóa mọi method khỏi object đầu vào
Đáp án đúng: B

Câu 13: Một block UI tốn chi phí mount và hiếm khi được hiển thị; v-if tác động gì?
A. Giữ nhánh luôn có mặt rồi ẩn CSS
B. Chỉ thay thuộc tính opacity của node
C. Luôn tạo nhánh khi component mount
D. Tạo hoặc hủy nhánh theo điều kiện
Đáp án đúng: D

Câu 14: Với phần UI đổi trạng thái hiện ẩn rất thường xuyên, v-show thường hoạt động ra sao?
A. Giữ node và đổi thuộc tính display
B. Tạo route mới khi điều kiện thay đổi
C. Đưa node sang Portal khi bị ẩn
D. Hủy rồi tạo lại component mỗi lần
Đáp án đúng: A

Câu 15: Vì sao cần key ổn định khi render các item bằng v-for và sắp xếp lại?
A. Giữ state theo danh tính item
B. Tự gộp item có dữ liệu giống nhau
C. Ngăn mọi item được phép di chuyển
D. Bắt buộc mọi item phải tạo lại mới
Đáp án đúng: A

Câu 16: Khi hiển thị HTML do người dùng nhập bằng v-html, nguy cơ chính là gì?
A. Vue luôn chuyển HTML thành văn bản thô
B. Chèn nội dung độc hại nếu thiếu làm sạch
C. Bộ lọc của router tự bị vô hiệu hóa
D. Nội dung HTML tự vượt qua CSP hiện có
Đáp án đúng: B

Câu 17: Với ô nhập dùng v-model.trim, thay đổi nào được áp dụng cho giá trị chuỗi?
A. Cắt mọi dấu cách ở giữa từ
B. Chuyển toàn bộ ký tự thành chữ thường
C. Loại khoảng trắng ở hai đầu giá trị
D. Chỉ nhận chữ không có khoảng trắng
Đáp án đúng: C

Câu 18: Muốn binding thuộc tính HTML có tên được tính động, cú pháp Vue cần gì?
A. Dùng v-once để khóa tên thuộc tính
B. Dùng v-for với khóa thuộc tính thay đổi
C. Dùng v-show với tên thuộc tính động
D. Dùng v-bind với đối số động hợp lệ
Đáp án đúng: D

Câu 19: Khi component con nhận props từ component cha, chính sách sửa props nào đúng?
A. Sửa props rồi gọi emit để đồng bộ
B. Không sửa trực tiếp props do cha quản lý
C. Đặt lại toàn bộ props khi mount
D. Sửa props qua DOM để cập nhật cha
Đáp án đúng: B

Câu 20: Component con muốn báo thay đổi cho cha theo luồng một chiều, nên dùng gì?
A. Gọi router.push để truyền giá trị
B. Dùng provide để thay props của cha
C. Phát event qua emit đã khai báo
D. Gán trực tiếp vào state private của cha
Đáp án đúng: C

Câu 21: Component tùy biến hỗ trợ v-model tên mặc định trong Vue 3.4+, cách tiếp cận nào phù hợp?
A. Sử dụng defineModel trong script setup
B. Sử dụng defineSlots thay cho emit
C. Sử dụng defineProps để sửa prop trực tiếp
D. Sử dụng defineExpose làm nguồn binding
Đáp án đúng: A

Câu 22: Một bảng do component cha truyền slot nhận dữ liệu từng hàng từ component con; giải pháp nào phù hợp?
A. Dùng props để truyền ngược mọi field
B. Dùng teleport để chuyển dữ liệu hàng
C. Dùng router params để truyền dữ liệu
D. Dùng scoped slot nhận dữ liệu item
Đáp án đúng: D

Câu 23: Cần chia sẻ config biểu mẫu cho hậu duệ sâu nhiều cấp mà không truyền props qua mỗi lớp, dùng gì?
A. Dùng v-show để giữ config chung
B. Dùng nextTick sau từng lần render
C. Dùng onUpdated ở mọi tầng component
D. Dùng provide và inject trong cây
Đáp án đúng: D

Câu 24: Khi cha dùng template ref để gọi method riêng của con dùng script setup, con cần gì?
A. Gắn method vào thuộc tính HTML
B. Chuyển mọi method sang global store
C. Khai báo public API bằng defineExpose
D. Đăng ký method ở Vue Router
Đáp án đúng: C

Câu 25: Khi chuyển tab và muốn giữ state của component không còn hiển thị, thành phần nào phù hợp?
A. KeepAlive giữ state khi đổi tab
B. Dùng Teleport bọc tất cả các tab
C. Transition giữ component sau khi ẩn
D. Dùng Suspense chỉ để giữ DOM
Đáp án đúng: A

Câu 26: Một hộp thoại cần hiển thị trong node bên ngoài layout cha để tránh bị cắt, dùng gì?
A. Dùng v-if để chuyển phần tử ra body
B. Dùng Teleport tới vùng DOM đích
C. Dùng slot để chuyển node sang body
D. Dùng KeepAlive để đổi parent DOM
Đáp án đúng: B

Câu 27: Một component tải dữ liệu bất đồng bộ trong setup cần fallback trong khi chờ; nhóm cân nhắc gì?
A. Dùng Transition thay cho mọi await
B. Dùng Teleport giữ chỗ cho dữ liệu
C. Dùng v-once để chặn mọi cập nhật
D. Dùng Suspense quản lý nhánh fallback
Đáp án đúng: D

Câu 28: Khi một modal chứa component nặng ít được mở, cách tải thành phần nào phù hợp?
A. Dùng provide để tải code lúc build
B. Dùng watchSyncEffect để tải module
C. Dùng static import tại entry component
D. Dùng defineAsyncComponent để tải trễ
Đáp án đúng: D

Câu 29: Trong Vue Router, component nào là vị trí render nội dung của route hiện hành?
A. RouterView hiển thị component route
B. RouterLink xác định vùng render route
C. Navigation guard dựng vùng hiển thị
D. RouterLink xuất component trực tiếp
Đáp án đúng: A

Câu 30: Khi route /users/:id đổi từ ID này sang ID khác và dùng lại component, xử lý nào cần thiết?
A. Chỉ sửa query string cho route
B. Chỉ xử lý ở mounted lần đầu của trang
C. Theo dõi param hoặc dùng update guard
D. Bắt buộc reload toàn bộ trang để cập nhật
Đáp án đúng: C

Câu 31: Một trang lọc sản phẩm muốn giữ điều kiện khi người dùng chia sẻ URL; nơi lưu nào hợp lý?
A. Dùng query parameters trong URL
B. Dùng biến cục bộ của component list
C. Dùng state của button đang bấm
D. Dùng ref không ghi ra địa chỉ
Đáp án đúng: A

Câu 32: Với route cần kiểm tra đăng nhập trước điều hướng, vị trí nào phù hợp?
A. Chỉ ẩn RouterLink ở thanh điều hướng
B. Guard chặn truy cập trước điều hướng
C. Chỉ kiểm tra trong computed của menu
D. Watch trong component sau khi vẽ xong
Đáp án đúng: B

Câu 33: Vì sao thông tin requiresAuth trong route meta không tự bảo vệ API?
A. Meta ép mọi store trở thành readonly
B. Meta không thay kiểm quyền phía server
C. Meta tự mã hóa mọi dữ liệu đã tải
D. Meta ngăn trực tiếp request HTTP ngoài app
Đáp án đúng: B

Câu 34: Muốn chia nhỏ bundle theo trang khi khai báo route component, cách nào phù hợp?
A. Dùng dynamic import cho component route
B. Import mọi trang tĩnh vào entry bundle
C. Dùng computed để tạo component route
D. Dùng watch để tải CSS trước HTML
Đáp án đúng: A

Câu 35: Khi dùng createWebHistory cho SPA trên static host, yêu cầu phía host là gì?
A. Trả 404 cho mọi route không có file
B. Tự thêm dấu thăng trước mọi URL
C. Redirect mọi URL phụ tới trang lỗi
D. Fallback đường dẫn hợp lệ về index.html
Đáp án đúng: D

Câu 36: Một ứng dụng cần trang 404 cho các URL không khớp route; nên khai báo gì?
A. Một alias cho route gốc duy nhất
B. Một catch-all route đặt theo matcher
C. Một guard trong từng input form
D. Một state mặc định trong Pinia
Đáp án đúng: B

Câu 37: Trong Pinia, defineStore thường mô tả những phần nào của store?
A. Routes, templates và server middleware
B. State, getters và actions của store
C. Models, database tables và migrations
D. Styles, directives và transitions
Đáp án đúng: B

Câu 38: Khi destructure state hoặc getter từ Pinia mà muốn giữ phản ứng, dùng gì?
A. Dùng markRaw cho mọi field store
B. Dùng object spread lấy field của store
C. Dùng toRaw trước khi destructure
D. Dùng storeToRefs với store instance
Đáp án đúng: D

Câu 39: Trong Pinia, actions xử lý gọi API bất đồng bộ theo cách nào?
A. Action async và được phép sửa state
B. Không thể gọi từ component khác
C. Chỉ được viết dưới dạng getter đồng bộ
D. Phải thực thi bên trong RouterView
Đáp án đúng: A

Câu 40: Getters trong Pinia thích hợp nhất để biểu diễn loại dữ liệu nào?
A. Giá trị suy ra từ state hiện hành
B. Mọi thao tác ghi dữ liệu qua REST
C. Hàm cập nhật quyền trên database
D. Tất cả listener gắn vào window
Đáp án đúng: A

Câu 41: Nếu yêu cầu Pinia state tồn tại sau reload trình duyệt, cần lưu ý điều gì?
A. Store tự lưu vào cookie phiên ngầm định
B. Store luôn ghi sang database trên server
C. Store tự ghi vào localStorage mặc định
D. Cần chiến lược persistence riêng rõ ràng
Đáp án đúng: D

Câu 42: Trong Vue SSR dùng Pinia, ứng dụng cần tránh rủi ro nào về vòng đời store?
A. Tránh chia sẻ state giữa các request
B. Action sử dụng await với promise
C. Mỗi request tự tạo cùng khóa định danh
D. Getter chạy lại khi state cập nhật
Đáp án đúng: A

Câu 43: Khi dùng form submit trên Vue SPA và không muốn reload trang, thao tác nào phù hợp?
A. Dùng @click.capture ở thẻ form
B. Dùng v-show trên nút gửi biểu mẫu
C. Dùng @submit.prevent với handler
D. Dùng @submit.capture trong form
Đáp án đúng: C

Câu 44: Một biểu mẫu kiểm tra email tại trình duyệt trước khi gửi lên API; cần xác minh điều gì?
A. Router guard tự xử lý validation form
B. Pinia có thể thay cho mọi kiểm tra server
C. Server cũng phải kiểm tra dữ liệu đầu vào
D. Client validation đủ cho mọi request ngoài
Đáp án đúng: C

Câu 45: Khi gắn thông báo lỗi với TextBox tự tạo, kỹ thuật nào tăng khả năng tiếp cận?
A. Đưa lỗi vào console của trình duyệt
B. Liên kết label và lỗi qua ARIA
C. Dùng màu đỏ mà không thêm thông báo
D. Ẩn toàn bộ label khi có lỗi trường
Đáp án đúng: B

Câu 46: Nút Lưu bị bấm lặp khi request mạng chưa xong và tạo hai bản ghi; cách nào phù hợp?
A. Chỉ xóa nội dung form sau khi bấm
B. Chỉ thêm animation khi đang xử lý
C. Tăng thời gian chờ giữa hai lần click
D. Khóa submit và chống trùng tại API
Đáp án đúng: D

Câu 47: Khi v-model.number nhận chuỗi không thể đổi thành số, điều gì cần lưu ý?
A. Tự động loại toàn bộ ký tự nhập sai
B. Tự từ chối sự kiện input của form
C. Luôn nhận số 0 thay cho mọi chuỗi sai
D. Vẫn cần validation vì có thể còn chuỗi
Đáp án đúng: D

Câu 48: Khi fetch trả HTTP 422, vì sao chỉ catch exception chưa đủ để hiện lỗi?
A. Router guard sẽ nhận lỗi thay fetch
B. Phải kiểm tra response.ok hoặc status
C. Fetch luôn ném exception cho mọi mã 4xx
D. Promise chỉ giải quyết khi HTTP 200
Đáp án đúng: B

Câu 49: Khi người dùng rời trang lúc đang tải dữ liệu, cách nào hủy fetch phù hợp?
A. Dùng AbortController truyền signal cho fetch
B. Gọi nextTick để ngắt kết nối mạng
C. Đổi reactive state sang readonly
D. Gọi watchEffect mà không cleanup
Đáp án đúng: A

Câu 50: Hai lượt tìm kiếm API trả kết quả lệch thứ tự; nên tránh ghi đè như thế nào?
A. Hủy request cũ hoặc kiểm tra phiên mới
B. Chỉ lọc kết quả theo độ dài chuỗi
C. Chỉ gọi thêm nextTick sau response
D. Luôn ưu tiên request được tạo đầu tiên
Đáp án đúng: A

Câu 51: Ứng dụng dùng cookie phiên cho yêu cầu thay đổi dữ liệu; cần bổ sung kiểm soát gì?
A. Chỉ đặt Content-Type cho request
B. Chỉ giấu nút submit trong template Vue
C. Lưu quyền vào localStorage của trình duyệt
D. Xác thực và bảo vệ CSRF ở phía server
Đáp án đúng: D

Câu 52: Một secret API được đặt trong biến môi trường VITE_ rồi import vào mã client; nguy cơ nào xảy ra?
A. Giá trị luôn chỉ tồn tại ở server runtime
B. Giá trị chỉ hiện trong dev server
C. Có thể lộ giá trị trong client bundle
D. Giá trị tự bị xóa khi ứng dụng build
Đáp án đúng: C

Câu 53: Trong SSR, đoạn truy cập window trực tiếp trong setup có thể lỗi vì sao?
A. Pinia yêu cầu window cho mọi store
B. Router bắt buộc thực thi trong iframe
C. Vue tự chặn onMounted trên mọi thiết bị
D. Server không có đối tượng window
Đáp án đúng: D

Câu 54: Khi SSR HTML có Date.now() khác giá trị render đầu ở client, hậu quả nào dễ gặp?
A. Hydration mismatch giữa HTML và client
B. Fetch tự chạy lại cùng request trên server
C. Pinia tự xóa mọi dữ liệu server gửi
D. Vue Router đổi đường dẫn về trang gốc
Đáp án đúng: A

Câu 55: Ứng dụng SSR đặt state người dùng vào biến module singleton, rủi ro nào nổi bật?
A. Tất cả computed mất cache sau mount
B. Watcher không thể chạy trong môi trường Node
C. Rò state qua các request người dùng
D. Router chỉ hỗ trợ hash history
Đáp án đúng: C

Câu 56: Khi client hydrate dữ liệu server đã nạp, cách xử lý nào tránh UI nhấp nháy không cần thiết?
A. Đồng bộ state đầu từ payload server
B. Bỏ toàn bộ dữ liệu SSR khi client mở
C. Luôn gọi API lại trong setup client
D. Tạo state ngẫu nhiên mới trước hydrate
Đáp án đúng: A

Câu 57: Trong SSR, onMounted phù hợp để chạy hoạt động nào mà server không thực hiện?
A. Đọc cookie để xác thực server request
B. Khởi tạo DOM-only library ở browser
C. Tạo HTML ban đầu cho mọi server request
D. Khởi động mọi database connection trên server
Đáp án đúng: B

Câu 58: Khi kiểm thử Vue component có nhiều interaction, Vue Test Utils mount giúp làm gì?
A. Kiểm tra API thật khi mount component
B. Render DOM nhưng không chạy event handler
C. Mount component để kiểm DOM và event
D. Kiểm tra history của mọi route
Đáp án đúng: C

Câu 59: Sau khi setValue trong Vue Test Utils, vì sao test nên chờ tick trước assert?
A. Chờ đồng bộ API hiện hành
B. Chờ mọi navigation của router
C. Đợi cập nhật phản ứng và DOM hoàn tất
D. Chờ tất cả Promise đang treo
Đáp án đúng: C

Câu 60: Khi muốn test component cha cô lập hành vi của các component con nặng, cách nào phù hợp?
A. Dùng mount toàn bộ cây component thật
B. Dùng shallowMount hoặc stub component con
C. Dùng mount toàn bộ app production
D. Chạy E2E trên domain sản xuất thật
Đáp án đúng: B

Câu 61: Khi unit test một component lấy state từ Pinia, cần tránh phụ thuộc gì?
A. Dùng chung store đã bị test trước sửa
B. Dùng store test tách biệt cho từng ca
C. Đọc trực tiếp state của người dùng thật
D. Chỉ kiểm tra lỗi qua build output
Đáp án đúng: B

Câu 62: Một luồng đăng nhập đi qua route guard và redirect; phép kiểm thử nào bao phủ tốt nhất?
A. Chỉ unit test hàm validate mật khẩu
B. Chỉ unit test handler nút đăng nhập
C. Chạy E2E với phiên chưa và đã đăng nhập
D. Chỉ snapshot component đăng nhập
Đáp án đúng: C

Câu 63: Để giảm kích thước JavaScript tải lần đầu, Vite/Vue hỗ trợ cách nào?
A. Prefetch mọi route khi khởi động
B. Nối mọi module vào entry đầu tiên
C. Đổi route sang static eager import
D. Tách code bằng dynamic import theo route
Đáp án đúng: D

Câu 64: Sau khi deploy Vue SPA dùng history mode, refresh URL con bị 404; cần kiểm tra gì?
A. Khai báo mọi URL con thành file HTML
B. Tắt RouterView trong trang chính
C. Cấu hình fallback route phía web server
D. Đặt mọi component vào localStorage
Đáp án đúng: C

Câu 65: Ứng dụng Vue chạy dưới thư mục /portal/ thay vì domain gốc; cần rà soát điều gì?
A. Chỉ cấu hình redirect sau login
B. Vite base path và history base của router
C. Chỉ cấu hình proxy trong dev server
D. Chỉ đổi tên package trong manifest
Đáp án đúng: B
