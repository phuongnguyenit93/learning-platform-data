Khi bắt đầu một ứng dụng Vue có nhiều màn hình và nhóm phát triển, bạn xác định ranh giới giữa component, composable, Pinia store và lớp gọi API theo trách nhiệm nào?
Một dự án Vue đặt router, form, truy vấn mạng và xử lý nghiệp vụ trong cùng một file component rất dài; bạn phân tích cách chia theo tính năng và các tiêu chí kiểm chứng sau khi tách như thế nào?
Khi xây trang danh sách đơn hàng và trang chi tiết có nhiều thành phần chung, bạn quyết định tái sử dụng component trình bày hay composable xử lý dữ liệu dựa trên tiêu chí nào?
Một nhóm tạo composable dùng chung nhưng composable lại phụ thuộc tên route và cấu trúc store của một màn hình; bạn thiết kế giao diện tham số và đầu ra để giảm ghép chặt ra sao?
Một ứng dụng cần cùng logic đặt lịch trên mobile browser và desktop nhưng hai bố cục rất khác nhau; bạn tách quy tắc nghiệp vụ khỏi các component responsive như thế nào?
Khi nhiều tính năng dùng cùng một HTTP client nhưng có cơ chế retry khác nhau, bạn tổ chức tầng API adapter và trách nhiệm của từng tính năng như thế nào?
Một codebase Vue vừa dùng Options API vừa dùng Composition API trong cùng dự án, bạn đặt quy ước phát triển và lộ trình chuyển đổi mà không làm hỏng component cũ ra sao?
Khi một component dùng script setup nhưng team lại cố truy cập mọi biến của nó từ parent qua component ref, bạn thiết kế public interface và hạn chế phụ thuộc nội bộ thế nào?
Một nhóm import thẳng implementation của feature khác thay vì qua public entry point, khiến refactor kéo theo nhiều thay đổi; bạn thiết kế ranh giới module và đường import ra sao?
Một trang báo cáo có năm widget cùng dùng bộ lọc toàn trang nhưng mỗi widget gọi API theo cách khác nhau; bạn tổ chức nguồn bộ lọc và cơ chế đồng bộ của widget như thế nào?
Khi chuyển một component lớn thành các component con, bạn dùng quyền sở hữu state và sự kiện để quyết định chỗ nào nên truyền props, emit hoặc sử dụng store như thế nào?
Một thư viện component nội bộ nhận cả object API response thô làm prop và phải biết nhiều chi tiết backend; bạn xây lớp chuyển đổi dữ liệu trước khi truyền vào component ra sao?
Một ứng dụng Vue cần thay đổi locale và theme ở runtime, nhưng một số component chỉ đọc cấu hình khi mounted; bạn thiết kế khả năng phản ứng với cấu hình dùng chung như thế nào?
Một nhóm quản lý feature flag trong biến toàn cục và một số màn hình hiển thị tính năng đã bị tắt sau khi refresh; bạn tổ chức nơi lưu và quyền cập nhật flag như thế nào?
Khi dữ liệu một feature phải được chia sẻ với một trang khác nhưng không cần dùng trên toàn app, bạn đánh giá phạm vi store, composable và provider như thế nào?
Một dự án Vue sử dụng nhiều plugin của bên thứ ba, nhưng việc khởi tạo plugin tại import time khiến unit test khó cô lập; bạn tổ chức bootstrap và dependency injection như thế nào?
Một màn hình yêu cầu khởi tạo dữ liệu bất đồng bộ trước khi có thể tương tác, bạn phân biệt thời điểm bootstrap ứng dụng với thời điểm tải dữ liệu của route như thế nào?
Khi Vue app có nhiều entry point cho cổng quản trị và trang khách hàng, bạn cân nhắc chia build, chia store và tái sử dụng component theo yêu cầu vận hành nào?
Một nhóm dùng trực tiếp biến môi trường từ frontend để giữ bí mật API key, bạn đánh giá ranh giới cấu hình public của bundle và phương án giữ secret đúng nơi ra sao?
Một ứng dụng Vue có nhiều tenant và cấu hình khác nhau theo domain, bạn tổ chức việc nạp cấu hình trước khi render và cô lập cache theo tenant như thế nào?
Một dự án muốn vừa chạy client-only vừa hỗ trợ SSR sau này, bạn xác định những phụ thuộc vào window, document và browser storage cần được cô lập từ đầu như thế nào?
Khi phát hành một component library bên trong monorepo, bạn phân biệt mã nguồn dùng nội bộ với API component ổn định cho ứng dụng tiêu thụ ra sao?
Một nhóm tăng tốc bằng cách đưa logic nghiệp vụ vào directive tùy chỉnh, khiến khó kiểm thử và tái sử dụng; bạn xác định trường hợp nào nên là directive và trường hợp nào nên là composable như thế nào?
Khi cần quản lý loading, empty, error và data cho nhiều tính năng, bạn xây quy ước chung nhưng vẫn giữ trạng thái đặc thù của từng màn hình như thế nào?
Một dự án cần bàn giao cho nhóm mới, bạn xác định tài liệu kiến trúc Vue nào giúp truy được đường từ route qua store, API, component và kiểm thử ra sao?
Một component khai báo ref chứa object rồi sửa thuộc tính bên trong nhưng một watcher không chạy như mong đợi; bạn giải thích cách theo dõi dependency và lựa chọn nguồn reactive phù hợp như thế nào?
Khi một biến reactive được destructure vào biến cục bộ và giao diện ngừng cập nhật, bạn phân tích nguyên nhân mất liên kết reactive và cách biểu diễn lại như thế nào?
Một composable trả về object reactive cho nhiều component nhưng một component thay toàn bộ object bằng đối tượng mới; bạn xác định ranh giới danh tính reactive và cập nhật an toàn ra sao?
Một component cần hiển thị tổng tiền tính từ danh sách đơn hàng nhưng lưu tổng trong ref rồi cập nhật bằng watch, bạn đánh giá cách dùng computed thay cho state trùng lặp như thế nào?
Một computed getter vô tình sửa reactive state mà nó đọc, khiến kết quả thay đổi khó dự đoán; bạn xác định yêu cầu tính thuần khiết và cách tách tác dụng phụ như thế nào?
Khi một computed giá trị lớn phụ thuộc danh sách ít thay đổi, bạn giải thích lợi ích của cache theo dependency và cách đo tác động thực tế so với method ra sao?
Một watcher thực hiện request mạng mỗi lần người dùng nhập ký tự tìm kiếm, gây nhiều request chồng lấn; bạn thiết kế debounce, cleanup và xử lý kết quả đến muộn như thế nào?
Một watchEffect tự động thu thập dependency nhưng thay đổi logic bất đồng bộ khiến dependency sau await không được theo dõi; bạn lựa chọn watch hay watchEffect và tổ chức phần đọc giá trị ra sao?
Khi một watcher cần chạy ngay để nạp dữ liệu ban đầu và tiếp tục chạy khi bộ lọc đổi, bạn phân biệt các tùy chọn khởi chạy với quyền kiểm soát điều kiện gọi như thế nào?
Một ứng dụng có watcher chạy trước khi DOM cập nhật và đo kích thước phần tử cũ, bạn chọn thời điểm flush và cách quan sát DOM sau render như thế nào?
Một component chỉ cần chạy side effect khi một nested field đổi nhưng deep watcher lại theo dõi object rất lớn, bạn thiết kế nguồn theo dõi hẹp và phép đo hiệu năng như thế nào?
Khi một reactive array được sort trực tiếp trong computed làm thứ tự danh sách nguồn bị thay đổi, bạn xác định cách tính danh sách dẫn xuất mà không mutation như thế nào?
Một component cập nhật ref trong một vòng lặp rồi đọc DOM ngay giữa các lần cập nhật, bạn giải thích cơ chế batching và khi nào cần nextTick ra sao?
Một ứng dụng nhận dữ liệu từ SDK bên ngoài có object phức tạp không nên bị Vue proxy hóa, bạn đánh giá markRaw hoặc shallowRef theo yêu cầu dữ liệu như thế nào?
Một store có dữ liệu bản đồ khổng lồ nhưng UI chỉ cần biết khi toàn bộ snapshot thay thế, bạn chọn shallow reactivity và quy tắc cập nhật ra sao?
Một component dùng toRefs để chia sẻ thuộc tính reactive cho composable nhưng tên thuộc tính có thể chưa tồn tại lúc khởi tạo, bạn xác định cách giữ liên kết phản ứng theo schema ra sao?
Một ứng dụng dùng composable đăng ký event listener khi component mount nhưng quên cleanup khi component unmount, bạn tổ chức onMounted, onUnmounted và ranh giới effect scope như thế nào?
Khi một composable có thể được gọi ngoài setup của component, bạn xác định giả định lifecycle nào còn hợp lệ và cần cung cấp cơ chế dispose thủ công ra sao?
Một nhóm tạo watcher trong callback bất đồng bộ sau khi component mount, khiến watcher không tự bị thu hồi như họ nghĩ; bạn truy vết chủ sở hữu watcher và cleanup như thế nào?
Một component dùng nhiều ref cho cùng một trạng thái nghiệp vụ và liên tục đồng bộ chúng qua watch, bạn phân tích cách chọn một nguồn sự thật để tránh vòng phản hồi như thế nào?
Một màn hình có biểu thức tính toán nặng trong template được thực thi lại khi state không liên quan đổi, bạn quyết định chuyển sang computed hoặc tách component dựa trên phép đo nào?
Một developer đổi trực tiếp thuộc tính của prop object từ component con và thấy parent bị ảnh hưởng, bạn giải thích dữ liệu một chiều và thiết kế sự kiện cập nhật như thế nào?
Một component dùng v-model cho input tùy chỉnh nhưng cha nhận giá trị chậm hoặc sai tên event, bạn kiểm tra hợp đồng modelValue và update event ra sao?
Một form có nhiều trường v-model khác nhau trong component con, bạn tổ chức các model và event rõ ràng để tránh nhầm trường dữ liệu như thế nào?
Một component nhận props là object cài đặt và tự thêm giá trị mặc định bằng mutation lên prop, bạn lựa chọn cách tạo dữ liệu nội bộ hoặc giá trị dẫn xuất như thế nào?
Một nhóm dùng provide/inject để truyền dữ liệu qua nhiều tầng, nhưng provider không nằm đúng ancestor của consumer, bạn xác định cách kiểm chứng phạm vi và fallback ra sao?
Một composable chứa dữ liệu mutable ở phạm vi module khiến hai instance component dùng chung state ngoài ý muốn, bạn phân biệt state mỗi lần gọi với state chia sẻ có chủ đích như thế nào?
Một component dùng template ref để gọi API imperative của thư viện biểu đồ nhưng ref còn null trong setup, bạn xác định thời điểm DOM hoặc component instance đã sẵn sàng ra sao?
Một danh sách render bằng v-for và dùng index làm key, khi reorder các dòng có input lại hiển thị sai draft; bạn xác định cách tạo key ổn định gắn với thực thể dữ liệu như thế nào?
Một nhóm dùng v-if để ẩn form nhưng muốn giữ dữ liệu chưa lưu, bạn phân biệt v-if, v-show và cách lưu state ngoài subtree như thế nào?
Một danh sách sử dụng v-for cùng v-if sai cấp khiến logic lọc và key khó đoán, bạn tổ chức dữ liệu dẫn xuất và vị trí directive như thế nào?
Một component lồng nhiều slot cho header, actions và body nhưng consumer không biết slot nhận dữ liệu gì, bạn thiết kế scoped slot contract và tài liệu như thế nào?
Một trang sử dụng Teleport để đặt modal ra ngoài container, nhưng quyền mở modal vẫn thuộc một feature cụ thể; bạn phân biệt vị trí DOM và cây component cho props, events, context như thế nào?
Một form trong modal Teleport có vấn đề quản lý focus khi mở và đóng, bạn thiết kế thao tác focus, khôi phục vị trí và kiểm thử bàn phím như thế nào?
Một component được bọc KeepAlive để giữ state qua chuyển route, nhưng các polling request tiếp tục chạy khi màn không hoạt động; bạn dùng activated và deactivated để quản lý tài nguyên như thế nào?
Một component được giữ trong KeepAlive nhưng phải refresh dữ liệu khi trở lại sau nhiều phút, bạn xác định điều kiện stale và chính sách làm mới như thế nào?
Một nhóm sử dụng Suspense cho component async nhưng người dùng chỉ thấy fallback vô thời hạn khi request thất bại, bạn thiết kế error handling và trạng thái tương tác như thế nào?
Một danh sách chuyển phần tử động với TransitionGroup nhưng key không ổn định, khiến animation và state nhập liệu sai; bạn kiểm tra danh tính và điều kiện chuyển như thế nào?
Một màn hình có quá nhiều transition khiến render bị chậm trên điện thoại yếu, bạn đánh giá thuộc tính animation và phạm vi hiệu ứng theo phép đo nào?
Một directive tự viết thêm event listener vào DOM node nhưng bỏ qua trước khi node bị unmount, bạn đặt cleanup ở lifecycle hook tương ứng như thế nào?
Một component truyền thuộc tính aria-label và disabled qua wrapper nhưng không đến button thực, bạn kiểm tra fallthrough attributes và ngữ nghĩa accessibility như thế nào?
Một component dùng defineExpose để cho cha gọi hành vi imperative, nhưng consumer bắt đầu sửa state nội bộ trực tiếp; bạn xác định bề mặt API nào nên công khai ra sao?
Một màn hình cần hỗ trợ chỉnh kích thước text của hệ điều hành nhưng layout chỉ chuẩn ở một độ rộng, bạn tổ chức CSS responsive và component props như thế nào?
Một phần tử v-html chứa dữ liệu từ người dùng chưa được làm sạch, bạn giải thích ranh giới tin cậy và chính sách xử lý HTML trước khi render như thế nào?
Một ứng dụng dùng dynamic component để chuyển các chế độ hiển thị, nhưng state của tab bị reset không theo ý muốn; bạn lựa chọn identity, KeepAlive và scope lưu dữ liệu ra sao?
Một component có quá nhiều watchers chỉ để phản ánh sự thay đổi props vào local state, bạn quyết định giá trị nào cần state cục bộ thật sự và giá trị nào chỉ nên đọc trực tiếp như thế nào?
Một ứng dụng có menu, dashboard và trang chi tiết, bạn xác định cách xây cây route Vue Router để layout dùng chung nhưng mỗi màn vẫn có ranh giới dữ liệu rõ ràng như thế nào?
Một người dùng mở deep link tới trang đơn hàng khi chưa đăng nhập, bạn thiết kế navigation guard giữ đích ban đầu và quay lại sau đăng nhập như thế nào?
Một route chi tiết đọc orderId từ route params nhưng người dùng chuyển nhanh giữa hai ID trên cùng component instance; bạn tổ chức theo dõi params và làm mới dữ liệu như thế nào?
Một ứng dụng lưu filter trong query string nhưng component lại có local state độc lập, khiến Back trên trình duyệt không phục hồi bộ lọc; bạn xác định nguồn sự thật cho filter như thế nào?
Một route guard kiểm tra vai trò trong Pinia nhưng store chưa tải xong profile, gây chuyển hướng nhầm sang trang cấm; bạn thiết kế trạng thái khởi tạo và điều kiện chờ như thế nào?
Một trang cần kiểm tra quyền theo đối tượng bằng API và guard thực hiện hai request cùng lúc do navigation liên tiếp; bạn xử lý hủy navigation cũ và kết quả đến muộn như thế nào?
Một ứng dụng khai báo các route lồng nhau nhưng trang con không hiển thị dù URL khớp, bạn phân tích quan hệ giữa route record, router-view và layout component như thế nào?
Một dự án muốn chia bundle theo màn hình, nhưng route đã lazy load vẫn kéo thư viện biểu đồ vào chunk ban đầu; bạn lần theo import tĩnh và ranh giới dependency như thế nào?
Một trang sử dụng dynamic import cho route admin nhưng thông tin liên quan đến admin vẫn có trong store tải lúc startup, bạn kiểm tra tác động đến code splitting và payload ra sao?
Một nhóm dùng router.push để điều hướng sau khi save nhưng không xử lý kết quả navigation bị chặn do form chưa lưu, bạn thiết kế phản hồi cho người dùng như thế nào?
Một màn form cần chặn rời trang khi có draft chưa lưu, bạn phân biệt navigation guard trong ứng dụng với sự kiện đóng tab trình duyệt như thế nào?
Một tính năng sử dụng redirect để đổi URL cũ sang route mới nhưng vẫn phải giữ query parameters và hash, bạn thiết kế khả năng tương thích liên kết cũ như thế nào?
Một trang báo cáo có các tab ở route con nhưng chuyển tab làm mất bộ lọc đang chọn, bạn xác định dữ liệu nào đặt ở parent route và dữ liệu nào nằm trong URL như thế nào?
Một ứng dụng có nhiều tenant và người dùng đổi tenant khi đang ở route chi tiết, bạn quản lý quyền, route params và cache để tránh lộ dữ liệu tenant cũ như thế nào?
Một route hỗ trợ tên người dùng dạng Unicode hoặc ký tự đặc biệt, nhưng URL được ghép chuỗi thủ công dẫn đến lỗi encode, bạn sử dụng route location và params có kiểm soát như thế nào?
Một ứng dụng phục vụ dưới subpath của domain nhưng router đang giả định base là root, khiến refresh URL sâu trả 404; bạn đối chiếu cấu hình router history và web server như thế nào?
Một sản phẩm hỗ trợ cả hash history và HTML5 history trong các môi trường triển khai khác nhau, bạn lựa chọn chế độ theo ràng buộc hosting và trải nghiệm URL như thế nào?
Một người dùng chuyển trang xong nhưng vị trí cuộn không về đầu hoặc không phục hồi khi Back, bạn xác định cách dùng scrollBehavior và dữ liệu lưu vị trí như thế nào?
Một màn có nhiều route name nhưng developer điều hướng bằng path string, khiến đổi đường dẫn làm lỗi nhiều nơi; bạn đặt quy tắc tên route và sử dụng params như thế nào?
Một ứng dụng thêm route động sau khi người dùng đăng nhập nhưng router vẫn giữ dữ liệu route cũ khi đổi tài khoản; bạn thiết kế vòng đời đăng ký và loại bỏ route động ra sao?
Một trang dữ liệu dùng per-route metadata cho quyền, nhưng một route con bỏ qua quyền từ parent; bạn xây quy tắc tổng hợp và kiểm tra authorization như thế nào?
Một route guard dựa vào cookie ở client để cho phép truy cập dữ liệu, trong khi backend không kiểm tra quyền; bạn phân biệt bảo vệ UI với authorization tại server như thế nào?
Một màn báo cáo chuyển trang khi filter thay đổi, nhưng mỗi thao tác gõ lại thêm một entry vào browser history; bạn xác định lúc nào dùng push so với replace như thế nào?
Một ứng dụng có transition giữa các route và key router-view được xây theo fullPath, làm mọi thay đổi query reset form không cần thiết; bạn điều chỉnh danh tính component như thế nào?
Một trang dùng route params để truy vấn dữ liệu nhưng không xử lý ID không tồn tại, dẫn tới spinner vĩnh viễn; bạn xác định trạng thái not-found và điều hướng lỗi như thế nào?
Một luồng xác thực qua OAuth đưa người dùng quay lại callback route, nhưng callback có thể được mở hai lần; bạn tổ chức xác minh state và navigation idempotent như thế nào?
Một ứng dụng microfrontend sử dụng hai router instance cho những vùng giao diện khác nhau, gây tranh chấp lịch sử URL; bạn xác định quyền sở hữu navigation và ranh giới integration như thế nào?
Một người dùng reload trực tiếp route sâu trên CDN rồi thấy trang lỗi dù điều hướng từ trang chủ hoạt động; bạn thiết kế quy trình kiểm thử direct URL và server fallback như thế nào?
Một hệ thống có route public dùng SSR và route private chỉ nên render sau xác thực, bạn xác định chính sách routing và kiểm soát dữ liệu ở cả server và client như thế nào?
Một nhóm đổi định dạng URL cho danh sách sản phẩm nhưng có nhiều liên kết được gửi qua email, bạn lập chiến lược redirect, đo mức sử dụng URL cũ và ngừng hỗ trợ như thế nào?
Một Pinia store chứa thông tin phiên đăng nhập, nhiều màn đều đọc, nhưng logout chỉ xóa token mà không xóa dữ liệu cá nhân trong store; bạn thiết kế reset state và cache theo người dùng như thế nào?
Một cửa hàng dùng Pinia để lưu giỏ hàng nhưng mỗi component vẫn giữ một danh sách riêng, làm tổng tiền không đồng nhất; bạn xác định nguồn sự thật và quy tắc update như thế nào?
Một store có getter tính tổng từ danh sách sản phẩm và action tự lưu tổng tính lại, gây lệch dữ liệu sau mutation; bạn quyết định dữ liệu nào chỉ nên là derived state như thế nào?
Một action Pinia gọi API chậm và người dùng chuyển tenant trước khi kết quả đến; bạn ngăn kết quả của tenant cũ ghi vào store hiện tại bằng cơ chế nào?
Một ứng dụng tạo Pinia store trước khi thiết lập Pinia instance cho app, gây lỗi trong module bên ngoài component; bạn xác định thời điểm truy cập store và chiến lược truyền dependency như thế nào?
Một store chứa dữ liệu được server render nhưng được dùng chung qua nhiều request SSR, dẫn tới rò dữ liệu giữa người dùng; bạn thiết kế Pinia instance theo request như thế nào?
Một Pinia store cần lưu selectedFilters lâu dài nhưng session token không nên lưu trong localStorage thường, bạn phân loại state persist và nguồn giữ bí mật như thế nào?
Một nhóm sử dụng store subscriptions để ghi nháp nhưng không dọn listener khi feature đóng, khiến cùng thay đổi được ghi nhiều lần; bạn kiểm tra vòng đời subscription như thế nào?
Một store có nhiều action bất đồng bộ cùng thay status và error, nhưng một request thành công ghi đè lỗi của request mới hơn; bạn mô hình hóa request state theo khóa thao tác như thế nào?
Một màn dữ liệu lớn dùng trực tiếp cả store trong template, khiến thay một flag nhỏ cũng render nhiều phần không liên quan; bạn tổ chức select dữ liệu và chia component như thế nào?
Một nhóm destructure state Pinia trực tiếp từ store rồi thấy giá trị không còn reactive, bạn giải thích lựa chọn storeToRefs và cách lấy action tương ứng như thế nào?
Một store dùng plugin persistence lưu cả object lớn sau mỗi thay đổi ký tự, làm giao diện bị chậm; bạn thiết kế debounce, phân vùng lưu và giới hạn dung lượng như thế nào?
Một ứng dụng vừa lưu bộ lọc trong router query vừa lưu trong Pinia, nhưng hai nguồn mâu thuẫn khi mở deep link; bạn xác định bên nào có quyền quyết định và cách đồng bộ như thế nào?
Một Pinia action gọi action khác rồi throw lỗi, nhưng component vẫn hiển thị toast thành công vì bắt lỗi ở tầng sai; bạn xây quy tắc truyền lỗi và phản hồi UI như thế nào?
Một nhóm dùng store toàn cục cho trạng thái mở dialog chỉ tồn tại trên một trang, khiến dialog mở lại sau navigation; bạn đặt ranh giới local state với shared state như thế nào?
Một dự án có hai ứng dụng Vue dùng chung package store, nhưng mỗi app cần cấu hình API base URL khác nhau; bạn thiết kế khởi tạo dependency mà không chia sẻ singleton nhầm như thế nào?
Một store cần thực hiện optimistic update danh sách khi người dùng đổi trạng thái đơn, nhưng server trả lỗi; bạn xác định rollback, snapshot và chống đảo ngược update mới hơn như thế nào?
Một ứng dụng lưu quyền truy cập trong Pinia từ lúc login nhưng quyền bị thu hồi trong phiên, bạn xác định thời điểm revalidation và quy tắc chặn thao tác trên backend như thế nào?
Một đội dùng devtools thấy mutation vào store xảy ra từ component không mong đợi, bạn thiết kế quy ước action và truy vết đường cập nhật state như thế nào?
Một Pinia store chứa Map đối tượng phức tạp nhận từ SDK bên ngoài và serialization SSR không phù hợp, bạn xác định kiểu dữ liệu nên được lưu và cách khôi phục như thế nào?
Một component mở đồng thời hai bản ghi để chỉnh sửa, nhưng store chỉ có trường currentRecord làm hai form ghi đè nhau; bạn thiết kế state theo ID hoặc phiên làm việc như thế nào?
Một giỏ hàng cần giữ dữ liệu qua lần reload nhưng xóa khi khách hàng chuyển tài khoản, bạn thiết kế khóa lưu trữ và chiến lược migration giữa các phiên như thế nào?
Một ứng dụng có nhiều tab browser cùng sửa cài đặt và Pinia chỉ biết dữ liệu ở tab hiện tại; bạn xác định ranh giới đồng bộ cross-tab và xử lý thay đổi ngoài app như thế nào?
Một nhóm muốn tái sử dụng store trong unit test nhưng state của test trước vẫn còn, bạn thiết kế active Pinia mới và reset fixture cho từng bài kiểm thử ra sao?
Một service lưu cache dữ liệu sản phẩm trong Pinia không có hạn dùng, khiến màn chi tiết hiển thị giá cũ sau nhiều giờ; bạn thiết kế TTL, invalidation và chính sách refresh như thế nào?
Một form Vue dùng v-model cho trường số nhưng payload API nhận string và phép tính bị sai, bạn xác định conversion, validation và kiểu dữ liệu ở ranh giới biểu mẫu như thế nào?
Một biểu mẫu có nhiều trường phụ thuộc nhau, nhưng mỗi trường validate độc lập nên các trường hợp tổng không hợp lệ không được phát hiện; bạn thiết kế validation liên trường như thế nào?
Một màn nhập liệu dùng debounce trước khi cập nhật v-model, khiến người dùng bấm Lưu ngay sau khi gõ và mất ký tự cuối; bạn phân biệt draft UI và thời điểm commit dữ liệu như thế nào?
Một form dùng component Input tùy chỉnh nhưng component không phát update:modelValue khi nhập, khiến parent không nhận giá trị mới; bạn xác định hợp đồng của controlled component như thế nào?
Một màn chỉnh sửa hồ sơ nhận dữ liệu API muộn sau khi người dùng đã nhập draft, rồi ghi đè toàn bộ form; bạn thiết kế trạng thái initializing, dirty và chính sách hợp nhất như thế nào?
Một form có checkbox đồng ý điều khoản nhưng backend vẫn nhận false dù giao diện hiển thị đã chọn, bạn kiểm tra kiểu dữ liệu, props và event v-model như thế nào?
Một màn tạo đơn có danh sách dòng hàng và cần báo lỗi đúng dòng khi số lượng không hợp lệ; bạn tổ chức identity, schema validation và biểu diễn lỗi như thế nào?
Một form động thêm bớt nhiều trường có key theo index, khiến thông báo lỗi của dòng bị gắn sang dòng khác khi xóa; bạn quyết định khóa nhận dạng và cấu trúc lỗi theo field như thế nào?
Một biểu mẫu lưu nháp trong localStorage chứa dữ liệu cá nhân, nhưng cùng trình duyệt có nhiều tài khoản sử dụng; bạn xác định phạm vi lưu, thời gian sống và giới hạn bảo mật như thế nào?
Một màn đăng ký nhận lỗi validation từ server theo mã field khác với tên field trong form, bạn thiết kế lớp ánh xạ lỗi và thông báo nhất quán ra sao?
Một ứng dụng cần ngăn submit trùng khi mạng chậm, nhưng vô hiệu hóa button phía UI chưa đủ vì client retry; bạn thiết kế xử lý trạng thái submitting và idempotency ở API như thế nào?
Một form sử dụng computed setter để biến đổi giữa đơn vị hiển thị và đơn vị lưu, nhưng việc làm tròn gây dao động khi gõ; bạn tổ chức draft dạng text và chuyển đổi lúc xác nhận như thế nào?
Một biểu mẫu đổi mật khẩu có ba trường và cần thông báo lỗi riêng, nhưng component dùng cùng một error string; bạn thiết kế mô hình errors, touched và submit status như thế nào?
Một trường upload ảnh trả File của browser, nhưng app cố serialize nó vào JSON nên request sai; bạn chọn parser, FormData và cách theo dõi tiến trình upload như thế nào?
Một màn nhập địa chỉ cần gợi ý từ API, nhưng mỗi lần gõ đều gửi request và kết quả cũ đè kết quả mới; bạn xây luồng debounce và hủy request ra sao?
Một ứng dụng có form dài, khi rời route người dùng quên lưu; bạn kết hợp route leave guard, trạng thái dirty và thao tác xác nhận như thế nào?
Một form dùng placeholder làm nhãn nên người dùng screen reader không biết ý nghĩa trường sau khi nhập; bạn lựa chọn label, error association và focus management như thế nào?
Một trang nhiều bước cho phép Back để sửa thông tin, nhưng mỗi bước unmount khiến draft cũ bị xóa; bạn chọn nơi lưu draft và cơ chế validation từng bước ra sao?
Một hệ thống biểu mẫu cần đồng thời hỗ trợ bàn phím, chạm và tự động điền trình duyệt; bạn kiểm tra semantic input, autocomplete và sự kiện submit như thế nào?
Một màn biểu mẫu có field chỉ xuất hiện theo loại khách hàng, nhưng khi ẩn field app vẫn gửi giá trị cũ; bạn xác định quy tắc giữ, xóa hoặc bỏ qua dữ liệu không còn áp dụng như thế nào?
Một form chỉnh sửa hồ sơ nhận response thành công nhưng sau đó không đồng bộ store, khiến phần header vẫn hiện tên cũ; bạn tổ chức cập nhật cache và điều hướng sau save như thế nào?
Một ứng dụng quản lý nhiều biểu mẫu cùng loại ở các tab khác nhau, nhưng composable form dùng singleton reactive object; bạn tạo state độc lập theo instance như thế nào?
Một dự án muốn dùng thư viện validation của bên thứ ba cho mọi form, nhưng các lỗi nghiệp vụ đặc thù nằm ở backend; bạn phân chia trách nhiệm kiểm tra ở client và server như thế nào?
Một API trả lỗi validation cho field chưa hiện trên form, bạn thiết kế trải nghiệm thông báo lỗi tổng quát mà vẫn giữ thông tin có thể xử lý như thế nào?
Một màn lưu thành công nhưng người dùng Back về danh sách cũ không thấy bản ghi mới, bạn thiết kế cơ chế invalidation hoặc cập nhật local cache sau mutation như thế nào?
Một ứng dụng Vue gọi API từ onMounted nhưng khi route params đổi và component được tái sử dụng, dữ liệu không làm mới; bạn xác định phụ thuộc reactive và cơ chế refetch như thế nào?
Một component dùng watch để gọi API mỗi khi bộ lọc thay đổi, nhưng kết quả request cũ về sau request mới; bạn thiết kế AbortController hoặc cleanup để tránh race như thế nào?
Một HTTP client dùng interceptor gắn token nhưng lại gửi token đến mọi hostname, kể cả dịch vụ bên thứ ba; bạn xác định phạm vi client và quy tắc đưa credential như thế nào?
Một app nhận response 401 đồng thời từ nhiều request và mỗi interceptor tự refresh token, gây nhiều lần refresh song song; bạn thiết kế phối hợp hàng đợi và cách xử lý refresh thất bại ra sao?
Một endpoint cập nhật đơn hàng trả 200 nhưng body mang business error không được xử lý, bạn thiết kế kiểu kết quả và phân biệt lỗi HTTP, nghiệp vụ và mạng như thế nào?
Một ứng dụng gọi API cần timestamp UTC nhưng component tự parse chuỗi theo timezone thiết bị, khiến lịch bị lệch; bạn chọn chuẩn dữ liệu thời gian và tầng chuyển đổi như thế nào?
Một trang danh sách tải nhiều trang khi cuộn, nhưng item bị lặp khi server thêm bản ghi mới; bạn lựa chọn cursor, stable ID và cơ chế hợp nhất dữ liệu như thế nào?
Một ứng dụng hiển thị dữ liệu API cũ trong khi đang refresh để tránh spinner nhấp nháy, bạn thiết kế trạng thái stale, loading và error rõ ràng như thế nào?
Một component gọi API trong setup theo cách phụ thuộc window, khiến cùng component lỗi khi SSR; bạn tổ chức tầng data-fetching hoạt động trên server và browser như thế nào?
Một app dùng WebSocket để cập nhật giá nhưng mỗi lần đổi route lại mở thêm một kết nối; bạn xác định lifecycle kết nối chia sẻ và subscription cho từng màn hình như thế nào?
Một API trả JSON lớn và component xử lý tất cả trên main thread, khiến thao tác người dùng bị chậm; bạn đo nút thắt và quyết định phân trang hoặc tính toán nền như thế nào?
Một hệ thống tải file từ API mà token hết hạn giữa chừng, bạn thiết kế retry an toàn, tiến độ tải và trạng thái lỗi cho người dùng ra sao?
Một ứng dụng ghi toàn bộ response body vào console để debug nhưng có dữ liệu nhạy cảm, bạn xác định quy tắc logging và redaction theo môi trường như thế nào?
Một composable useFetch dùng chung bị gọi từ ba component cùng tham số, khiến API bị truy vấn ba lần; bạn đánh giá cache theo key và cơ chế deduplicate request như thế nào?
Một app dùng cache kết quả API nhưng không phân biệt tenant, khiến chuyển tổ chức vẫn thấy dữ liệu cũ; bạn thiết kế khóa cache và vòng đời xóa dữ liệu như thế nào?
Một endpoint cho cập nhật trạng thái qua POST bị retry sau timeout dù server đã lưu, khiến thao tác bị thực hiện hai lần; bạn xử lý idempotency và xác nhận kết quả như thế nào?
Một ứng dụng chạy offline tạm thời và lưu một số thay đổi form, nhưng khi mạng hồi phục server đã có bản cập nhật mới hơn; bạn thiết kế version check và xử lý xung đột như thế nào?
Một ứng dụng dùng polling để cập nhật báo cáo mỗi vài giây nhưng tab đã được ẩn vẫn gửi request, bạn điều chỉnh polling theo visibility và nhu cầu dữ liệu như thế nào?
Một trang tải nhiều tài nguyên có phụ thuộc lẫn nhau nhưng mọi request đều chạy tuần tự, bạn vẽ dependency graph và quyết định phần nào có thể chạy song song như thế nào?
Một app gọi API nhiều lần trong lúc người dùng nhập nhanh, bạn thiết kế giới hạn concurrency, debounce và thông báo khi server rate-limit như thế nào?
Một ứng dụng sau khi logout vẫn còn WebSocket nhận thông báo từ phiên cũ, bạn kiểm tra cleanup, xác thực kết nối và trạng thái cửa sổ đang mở như thế nào?
Một service API được gọi ở cả event handler và watcher, làm request trùng khi người dùng bấm Lọc; bạn xác định một điểm sở hữu hành vi gọi request như thế nào?
Một hệ thống web có cookie xác thực nhưng component không nhận biết chính sách CSRF khi gửi POST; bạn đặt ranh giới xử lý xác thực và bảo vệ request như thế nào?
Một ứng dụng cần chạy khi mạng chập chờn, nhưng mọi request lỗi đều tự chuyển sang trang đăng nhập; bạn phân loại unauthorized, network timeout và server error như thế nào?
Một team muốn tạo một composable cho API request chung nhưng mỗi feature có quy tắc retry khác nhau; bạn thiết kế khả năng mở rộng mà không tạo một helper có quá nhiều cờ như thế nào?
Một trang cập nhật optimistic UI rồi có lỗi mạng, nhưng người dùng đã thao tác tiếp trên dữ liệu mới; bạn thiết kế rollback sao cho không ghi đè thao tác mới hơn như thế nào?
Một ứng dụng SSR render dữ liệu sản phẩm phía server rồi client lại fetch cùng dữ liệu khi mount, gây tải trùng và nhấp nháy; bạn thiết kế truyền và tái sử dụng dữ liệu ban đầu như thế nào?
Một component Vue render ngày giờ theo timezone của server và client, khiến text khác nhau lúc hydrate; bạn xác định nguồn dữ liệu và cách định dạng nhất quán giữa hai môi trường như thế nào?
Một SSR app dùng biến module để lưu user hiện tại, khiến request sau đôi lúc nhận dữ liệu của request trước; bạn thiết kế state và Pinia instance theo request như thế nào?
Một component dùng Math.random để sinh ID trong lúc render nên HTML server và client khác nhau; bạn xác định cách tạo identifier ổn định để tránh hydration mismatch như thế nào?
Một trang SSR có điều kiện v-if phụ thuộc kích thước window và server không biết viewport, gây cấu trúc DOM khác; bạn lựa chọn CSS responsive hoặc client-only rendering như thế nào?
Một thư viện biểu đồ đọc document tại import time khiến server bundle lỗi trước khi render route; bạn tổ chức dynamic import và ranh giới chạy trong browser ra sao?
Một app SSR tải dữ liệu từ API có cookie người dùng nhưng gọi bằng HTTP client mặc định không chuyển request context, gây hiển thị dữ liệu sai; bạn xử lý request-bound credentials như thế nào?
Một SSR page được CDN cache mà có thông tin giỏ hàng cá nhân, bạn thiết kế chính sách private cache, vary và quyền lưu response như thế nào?
Một component render markup hợp lệ trên browser nhưng tạo HTML lồng thẻ không hợp lệ, trình duyệt tự sửa DOM trước khi hydrate; bạn kiểm tra cấu trúc HTML và nguồn mismatch như thế nào?
Một trang SSR có third-party script chèn banner vào DOM trước hydration, khiến Vue không khớp node; bạn xác định ranh giới DOM mà Vue sở hữu và cách tích hợp script như thế nào?
Một layout SSR dùng localStorage trong setup để đọc theme, server không có API đó; bạn thiết kế theme khởi tạo an toàn và xử lý khác biệt giữa server với client như thế nào?
Một ứng dụng có route tĩnh có thể prerender và route phụ thuộc phiên đăng nhập cần SSR theo request, bạn quyết định chiến lược render cho từng nhóm route như thế nào?
Một response server trả HTML rất nhanh nhưng hydrate chậm trên điện thoại yếu, bạn đo chi phí JavaScript tải, parse và hydrate theo chuỗi nào?
Một component có nhiều watcher được khởi tạo khi hydrate và chạy request mạng trước khi người dùng tương tác, bạn kiểm tra tác dụng phụ và điều kiện khởi tạo như thế nào?
Một app SSR render form theo locale khác với browser khi người dùng đã đổi ngôn ngữ, khiến giá trị placeholder và validation message khác; bạn đồng bộ locale trước hydration như thế nào?
Một ứng dụng hiển thị placeholder SSR cho dữ liệu nặng rồi thay bằng component thật ở browser làm layout shift, bạn chọn kích thước khung và chiến lược chuyển đổi ra sao?
Một trang sản phẩm dùng SSR cho SEO nhưng nội dung chính vẫn chỉ tải sau client mounted, bạn kiểm tra HTML trả từ server và mục tiêu SEO thực sự như thế nào?
Một team muốn serialize toàn bộ Pinia state vào HTML SSR cho dễ hydrate, nhưng state có token và thông tin nội bộ; bạn xác định phần dữ liệu nào được phép truyền cho client như thế nào?
Một app SSR có lỗi XSS khi nhúng JSON state vào script mà không escape phù hợp, bạn thiết kế serialization an toàn và kiểm tra dữ liệu không tin cậy như thế nào?
Một ứng dụng có nhiều request SSR đồng thời và CPU tăng, bạn phân biệt thời gian render Vue, truy vấn API và thời gian serialize payload như thế nào?
Một server-rendered route có middleware xác thực nhưng một route con vẫn trả HTML cá nhân khi chưa đăng nhập, bạn kiểm tra guard phía server và quyền backend như thế nào?
Một app cần streaming SSR cho phần header trước khi widget chậm hoàn thành, bạn xác định tác động đến fallback, dữ liệu bất đồng bộ và tiến độ gửi HTML như thế nào?
Một ứng dụng dùng lazy-hydration cho widget ít quan trọng, nhưng người dùng bấm khi widget chưa hydrate, bạn thiết kế trạng thái tương tác và tiêu chí kích hoạt như thế nào?
Một dự án triển khai SSR sau reverse proxy có base URL khác môi trường dev, khiến asset link và route lỗi; bạn kiểm tra URL generation và cấu hình deployment như thế nào?
Một team đo LCP tốt hơn sau SSR nhưng INP kém đi, bạn thiết kế benchmark vừa xem kết xuất đầu tiên vừa xem độ trễ tương tác như thế nào?
Một component có state khởi tạo từ ngày hiện tại và hydration chỉ lỗi gần nửa đêm, bạn thiết kế phép thử ranh giới thời gian và dữ liệu khởi tạo như thế nào?
Một ứng dụng bị hydration warning chỉ trên một số trình duyệt có extension chèn DOM, bạn tạo phép thử phân biệt lỗi ứng dụng và biến đổi DOM ngoài ý muốn như thế nào?
Một app SSR cần fallback khi API chậm, nhưng hiện chờ vô hạn khiến thời gian phản hồi server tăng; bạn thiết kế timeout, error boundary và trạng thái suy giảm như thế nào?
Một trang thay đổi từ client-only sang SSR nhưng plugin Pinia persistence vẫn đọc localStorage ngay khi import; bạn xây lớp adapter và thời điểm khôi phục state như thế nào?
Một bản triển khai mới trả HTML từ version A nhưng CDN còn JS chunk version B, gây hydration mismatch; bạn thiết kế phát hành asset có hash và quy tắc cache invalidation như thế nào?
Một trang có hàng nghìn dòng render bằng v-for khiến first paint chậm, bạn đánh giá virtual scrolling, phân trang và số DOM node trước khi tối ưu như thế nào?
Một dashboard có nhiều computed đọc cùng một danh sách lớn và CPU tăng khi dữ liệu cập nhật, bạn dùng Vue Devtools hoặc browser profiler để xác định tính toán nào thực sự tốn thời gian như thế nào?
Một component có watcher deep trên object lớn và mỗi lần chỉnh một trường nhỏ đều chạy xử lý phức tạp, bạn thu hẹp dependency và đo lợi ích ra sao?
Một danh sách có key không ổn định làm DOM node tạo lại khi sắp xếp, bạn kiểm tra ảnh hưởng tới focus, animation và thời gian render như thế nào?
Một trang sử dụng thư viện biểu đồ vẽ lại toàn bộ khi filter thay đổi một phần, bạn đánh giá cách cập nhật incremental và giao diện dữ liệu cho chart như thế nào?
Một app tải image gốc vài megabyte để hiển thị avatar nhỏ, bạn thiết kế kích thước ảnh, cache trình duyệt và lazy loading dựa trên vùng nhìn thấy như thế nào?
Một ứng dụng có transition CSS trên thuộc tính kích thước khiến layout phải tính lại mỗi frame, bạn xác định điểm nghẽn bằng Performance panel và thay đổi hiệu ứng ra sao?
Một màn quản trị dùng hàng trăm component lồng nhau và các props liên tục tạo object mới, bạn đo thời gian render và cân nhắc phân tách component trước khi memo hóa như thế nào?
Một trang vẽ bản đồ nhận sự kiện kéo liên tục và cập nhật Pinia mỗi pixel, khiến nhiều component khác phải tính lại; bạn đặt tần suất cập nhật và ranh giới state như thế nào?
Một ứng dụng tải tất cả feature ở route đầu dù người dùng chỉ xem trang chủ, bạn phân tích Vite bundle và thiết kế dynamic imports theo route hoặc component như thế nào?
Một thư viện UI lớn được import từ barrel có side effects khiến tree shaking không loại được component không dùng, bạn truy vết import graph và kiểm tra bundle như thế nào?
Một ứng dụng có thời gian tải JavaScript chậm trên mạng 3G dù render nhanh sau khi tải xong, bạn xác định budget initial payload và thứ tự ưu tiên request như thế nào?
Một trang có quá nhiều event listener do directive tạo mà không cleanup sau navigation, bạn dùng heap snapshot và phép thử mở đóng lặp để phát hiện leak như thế nào?
Một app chạy ổn trong vài phút nhưng sau một giờ điều hướng bộ nhớ tăng liên tục, bạn thiết kế soak test và phân biệt cache hợp lệ với đối tượng bị giữ tham chiếu như thế nào?
Một màn hình có nhiều polling timer và người dùng chuyển tab trình duyệt nhưng CPU vẫn cao, bạn thiết kế lifecycle theo visibility và chính sách dừng công việc ra sao?
Một danh sách cập nhật nhanh làm người dùng thấy UI lag, bạn phân biệt chi phí nhận dữ liệu, computed, virtual DOM patch và browser paint bằng phép đo nào?
Một team dùng v-memo để giảm render nhưng dependency được khai báo thiếu nên nội dung cũ không đổi; bạn xác định bằng chứng và điều kiện an toàn khi tối ưu như thế nào?
Một ứng dụng dùng v-once cho vùng hiển thị có dữ liệu thay đổi sau login, khiến tên người dùng không cập nhật; bạn đánh giá ranh giới nội dung bất biến và dynamic state như thế nào?
Một trang có nhiều component KeepAlive nhưng cache không giới hạn khiến bộ nhớ tăng sau mỗi route mới, bạn thiết kế danh sách include/exclude, giới hạn và chính sách giữ state như thế nào?
Một form lớn có validation chạy sau mỗi lần gõ và làm chậm input, bạn đo tác động của validation đồng bộ so với async và chọn chiến lược debounce ra sao?
Một ứng dụng chuyển dữ liệu JSON lớn thành reactive object toàn phần dù hầu hết chỉ được đọc, bạn đánh giá shallow reactivity và quyền thay thế snapshot như thế nào?
Một team thấy FPS cao nhưng thao tác click vẫn chậm trên thiết bị yếu, bạn chọn chỉ số độ trễ tương tác và long task để đánh giá trải nghiệm như thế nào?
Một dự án muốn giảm bundle nhưng một gói polyfill được thêm vào vì cấu hình target browser quá cũ, bạn xác định tập trình duyệt hỗ trợ và kiểm tra tính năng thực tế ra sao?
Một app web hiển thị chart mượt trên desktop nhưng kém trên điện thoại RAM thấp, bạn thiết kế ma trận thử CPU, RAM và điều kiện nhiệt độ để kết luận tối ưu như thế nào?
Một nhóm chỉ đo lighthouse trên máy local nên tưởng bản release đã nhanh, bạn kết hợp dữ liệu phòng thí nghiệm và telemetry người dùng theo route như thế nào?
Một release làm tăng p95 thời gian chuyển route nhưng giảm kích thước chunk, bạn xác định nút thắt tải dữ liệu, render và thời điểm navigation theo trace như thế nào?
Một ứng dụng có component dùng nhiều CSS scoped nhưng style trùng nhau giữa hàng trăm component làm stylesheet lớn, bạn đánh giá tái sử dụng token và chi phí thay đổi giao diện như thế nào?
Một team muốn đặt ngân sách hiệu năng cho Vue app, bạn chọn các ngưỡng LCP, INP, CLS, bundle size và thời gian xử lý phù hợp để chặn hồi quy trong CI ra sao?
Một componente nhận API data và hiển thị loading, empty, error, success nhưng bài test chỉ xác minh success, bạn thiết kế bộ test theo góc nhìn người dùng cho mọi trạng thái như thế nào?
Một composable gọi API có race condition khi bộ lọc đổi nhanh, bạn dựng fake timers và mock network để chứng minh response cũ không được áp dụng như thế nào?
Một Pinia store có dữ liệu phiên người dùng nhưng test trước để lại state cho test sau, bạn tổ chức active Pinia mới và reset dữ liệu trong từng case như thế nào?
Một route guard được kiểm thử bằng cách gọi hàm trực tiếp nhưng không qua quá trình navigation thật, bạn thiết kế integration test về redirect, history và quyền truy cập như thế nào?
Một form dùng v-model và event submit nhưng unit test thay trực tiếp biến ref thay vì nhập qua input, bạn đánh giá ưu và nhược điểm của cách kiểm thử theo hành vi người dùng như thế nào?
Một component dùng Teleport để mở modal nhưng test không tìm thấy nó trong wrapper mặc định, bạn kiểm tra vị trí DOM và cách cleanup sau bài test như thế nào?
Một component phát emit với payload không đúng schema nhưng test chỉ kiểm tra số lần emit, bạn xác định các assertion cần bổ sung để bảo vệ hợp đồng event như thế nào?
Một Vue Router test chuyển từ tài khoản A sang B nhưng màn chi tiết còn cache dữ liệu A, bạn xây test chống lộ dữ liệu qua route và store như thế nào?
Một app SSR có hydration mismatch trên dữ liệu thời gian nhưng snapshot component ở client vẫn pass, bạn bổ sung phép thử render HTML server rồi hydrate thật như thế nào?
Một team test Pinia action bằng cách mock mọi hàm nội bộ và bỏ qua HTTP mapping, bạn phân chia unit test và integration test ở ranh giới API adapter như thế nào?
Một dự án sử dụng Vue Test Utils để thử slot có scoped props, nhưng chỉ so HTML tĩnh và không thay giá trị prop; bạn thiết kế kiểm thử sự phản ứng của slot ra sao?
Một component thêm window event listener trong onMounted nhưng sau khi unmount test không kiểm tra listener đã hủy, bạn tạo phép thử vòng đời và rò rỉ subscription như thế nào?
Một list có checkbox và dùng index key, test chỉ so text sau reorder nên không phát hiện checkbox lệch, bạn kiểm tra state gắn với thực thể qua thao tác sắp xếp như thế nào?
Một ứng dụng có route lazy và build production mới gặp lỗi chunk không tải được, bạn phân định kiểm thử unit component, E2E browser và kiểm tra asset deploy như thế nào?
Một form có trường upload file và parser multipart nhưng test chỉ mock request JSON, bạn bổ sung kịch bản tệp lớn, hủy upload và lỗi định dạng như thế nào?
Một màn hình nhận WebSocket event khi đã unmount làm mutation vào state cũ, bạn thiết kế test đóng màn và phát event muộn để xác minh cleanup như thế nào?
Một nhóm dùng E2E test đăng nhập trước mọi ca nhưng test chạy song song làm trùng phiên và dữ liệu, bạn thiết kế tài khoản, fixture và cleanup độc lập như thế nào?
Một trang dữ liệu có phân trang cursor và nhiều filter, nhưng test chỉ xem trang đầu, bạn tạo dataset có item trùng thời điểm và kiểm tra điều hướng nhiều trang như thế nào?
Một feature Vue cần truy cập bằng bàn phím và screen reader nhưng test dựa vào class name CSS, bạn chọn role, label và kiểm tra focus management như thế nào?
Một ứng dụng có trường nhập tiếng Việt có dấu và sử dụng IME, nhưng validation gọi trong mỗi sự kiện input làm gián đoạn gõ; bạn thiết kế phép thử composition events như thế nào?
Một dự án có golden screenshot test chạy khác nhau giữa Chrome và Firefox vì font render, bạn xác định môi trường chuẩn và phạm vi kiểm chứng hình ảnh như thế nào?
Một Vue component dùng third-party chart canvas, unit test không có khả năng render canvas đầy đủ; bạn xác định phần logic kiểm bằng mock và phần cần thử trình duyệt thật như thế nào?
Một team nâng phiên bản Vue Router nhưng bài test chỉ chạy một vài route phổ biến, bạn chọn ma trận route guard, deep link, history và redirect để kiểm tra hồi quy như thế nào?
Một nhóm kiểm tra Pinia persistence với localStorage giả lập nhưng bỏ qua trường hợp storage đầy hoặc bị vô hiệu hóa, bạn thiết kế fallback và phép thử lỗi như thế nào?
Một ứng dụng đổi schema API làm field mới có thể null nhưng test fixture cũ luôn có đầy đủ giá trị, bạn mở rộng bộ dữ liệu biên và kiểm tra lỗi component như thế nào?
Một nhóm muốn giảm thời gian suite E2E bằng cách mock API mọi nơi, bạn xác định những luồng nào phải kiểm tra hợp đồng thực giữa Vue app và backend như thế nào?
Một ứng dụng có lỗi chỉ xuất hiện sau nhiều lần mở modal, bạn thiết kế stress test vòng lặp để kiểm tra DOM node, event listener và memory sử dụng như thế nào?
Một team cần đưa feature mới qua canary release nhưng test pass chưa đủ, bạn xác định tín hiệu lỗi, độ trễ và tỉ lệ thất bại cần theo dõi sau triển khai như thế nào?
Một dự án có nhiều môi trường dev, staging và production, nhưng biến VITE_ chứa URL không đúng lúc build, bạn phân biệt cấu hình được nhúng vào bundle và cấu hình runtime như thế nào?
Một Vue app deploy trên CDN nhưng build mới trỏ tới asset hash chưa upload xong, khiến người dùng tải trang trắng, bạn thiết kế thứ tự upload và chuyển phiên bản an toàn ra sao?
Một dự án dùng Vite cho development và production build, nhưng một alias import chỉ hoạt động trong IDE, bạn đối chiếu tsconfig, Vite resolve và test build như thế nào?
Một ứng dụng được deploy dưới /portal/ nhưng asset URL và router base vẫn trỏ về root, bạn xác định các cấu hình build và web server phải nhất quán ra sao?
Một SPA hoạt động khi điều hướng nội bộ nhưng refresh deep link trên Nginx trả 404, bạn cấu hình fallback route và phân biệt request file tĩnh với route frontend như thế nào?
Một site kết hợp SPA và SSR dùng reverse proxy, nhưng trang SSR cache công khai lại chứa dữ liệu phiên đăng nhập, bạn xác định quy tắc cache và bảo vệ response như thế nào?
Một công ty đưa Vue application lên container, nhưng image chứa cả toolchain development và secret build, bạn tổ chức multi-stage build và kiểm tra nội dung artifact như thế nào?
Một team deploy frontend tới nhiều vùng địa lý nhưng dùng API endpoint được nhúng cứng trong JavaScript, bạn xác định cách chọn endpoint theo môi trường và giới hạn bảo mật như thế nào?
Một ứng dụng dùng service worker cache tài nguyên offline nhưng sau triển khai người dùng vẫn thấy giao diện cũ, bạn thiết kế chính sách versioning và cập nhật cache như thế nào?
Một release đổi tên chunk và người dùng mở tab lâu rồi chuyển route lazy, browser nhận lỗi tải chunk cũ; bạn xử lý version skew và đường phục hồi UX như thế nào?
Một dự án cần triển khai CSP nghiêm ngặt nhưng có plugin tự chèn inline script vào HTML, bạn phân tích cách tương thích chính sách và kiểm chứng bảo mật như thế nào?
Một app Vue load public config từ file JSON khi startup nhưng CDN cache quá lâu, khiến bản mới dùng cấu hình cũ; bạn thiết kế versioning và giới hạn TTL như thế nào?
Một ứng dụng sử dụng Sentry hoặc công cụ theo dõi lỗi nhưng source map được phát tán công khai không theo chính sách, bạn xác định cách upload symbol và bảo vệ thông tin nguồn như thế nào?
Một team cần gắn build version và commit vào telemetry mà không làm rò secret, bạn thiết kế metadata build và liên kết lỗi tới artifact đã phát hành như thế nào?
Một ứng dụng có nhiều entry point như trang quản trị và cổng khách hàng, bạn quyết định đóng gói chung hay chia artifact theo phân quyền, tần suất deploy và dependency như thế nào?
Một app có plugin Vue được đăng ký qua import tĩnh nhưng chỉ vài route sử dụng, bạn đánh giá side effect và cơ hội code-splitting mà không thay đổi hành vi như thế nào?
Một nhóm định thay thư viện validation biểu mẫu trong một đợt nâng cấp lớn, bạn lập chiến lược kiểm thử hợp đồng form và rollout từng tính năng ra sao?
Một dự án nâng Vue cùng lúc với Pinia, Router và Vite nên lỗi khó quy nguyên nhân, bạn lập kế hoạch nâng phiên bản, test matrix và điểm rollback như thế nào?
Một build Vite thành công trên macOS nhưng thất bại Linux do chữ hoa chữ thường của import path, bạn xây quy tắc kiểm tra cross-platform và CI như thế nào?
Một Vue app dùng Node phiên bản khác nhau giữa developer và CI làm output bundle khác nhau, bạn thiết kế khóa toolchain, lockfile và build reproducibility như thế nào?
Một ứng dụng chạy SSR trên Node nhưng định chuyển sang edge runtime giới hạn API, bạn kiểm tra dependencies và đường thực thi có dùng Node built-ins như thế nào?
Một team muốn chặn deploy nếu bundle tăng quá mức nhưng có nhiều chunk lazy mới không ảnh hưởng initial load, bạn xác định budget phù hợp với entry, route và thiết bị như thế nào?
Một dự án có API v1 và v2 đồng thời, nhưng frontend build mới chỉ biết v2 và rollout backend chưa đồng bộ, bạn thiết kế khả năng tương thích chéo phiên bản như thế nào?
Một hệ thống dùng feature flags bật route mới trước khi mọi client nhận chunk tương ứng, gây trang trắng ở một số phiên bản, bạn xác định điều kiện kích hoạt theo build capability như thế nào?
Một app có lỗi trên production nhưng không thể tái hiện local do cấu hình browser và cache, bạn thiết kế bộ metadata, log và kịch bản tái tạo mà không ghi dữ liệu cá nhân như thế nào?
Một công ty định chuyển Vue SPA sang SSR từng phần để cải thiện SEO, bạn lựa chọn các route ưu tiên và bộ chỉ số trước sau để đánh giá cải thiện thực tế như thế nào?
Một ứng dụng có contract OpenAPI được sinh từ backend nhưng frontend TypeScript client vẫn được chỉnh tay, bạn thiết kế quy trình sinh client, kiểm tra compatibility và release theo môi trường như thế nào?
Một feature có dữ liệu cache trong Pinia nhưng sau deploy API thay đổi trường bắt buộc, bạn xác định migration hoặc invalidation state tồn tại từ phiên trước như thế nào?
Một đội vận hành yêu cầu hỗ trợ rollback frontend mà không mất dữ liệu draft do bản mới lưu theo schema khác, bạn thiết kế phiên bản lưu nháp và compatibility của bản cũ như thế nào?
Một ứng dụng Vue lớn phải bàn giao, bạn xác định hồ sơ về route tree, Pinia store, composables, biểu mẫu, API, SSR, pipeline build và quy trình rollback cần cập nhật ra sao?
Một team muốn đặt tiêu chí hoàn thành cho một feature Vue có route bảo vệ, form, API và SSR, bạn xác định bộ test và các chỉ số release gate nào bảo đảm cả tính đúng lẫn trải nghiệm như thế nào?
