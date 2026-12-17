Một ứng dụng Angular chạy đúng trong chế độ phát triển nhưng bản build AOT báo lỗi template; bạn phân tích khác biệt giữa biên dịch template và thực thi runtime để khoanh vùng nguyên nhân như thế nào?
Khi một template truyền dữ liệu không khớp kiểu generic của component dùng chung, bạn sử dụng template type checking và kiểu đầu vào thế nào để phát hiện lỗi trước khi chạy?
Một nhóm bật strictTemplates trên dự án cũ và nhận hàng trăm lỗi mới, bạn phân loại lỗi thực, chỗ thiếu annotation và giới hạn của hệ kiểu trước khi sửa như thế nào?
Một directive tự định nghĩa có input bắt buộc nhưng nhiều nơi sử dụng quên truyền, bạn thiết kế hợp đồng input và kiểm tra biên dịch để ngăn hồi quy ra sao?
Khi compiler báo biểu thức template không hợp lệ dù biểu thức TypeScript tương đương vẫn chạy, bạn giải thích sự khác biệt của ngôn ngữ template và cách sửa như thế nào?
Một thư viện Angular được build ở chế độ phục vụ ứng dụng nội bộ rồi đưa lên npm, khiến dự án tiêu thụ dùng phiên bản Angular khác gặp lỗi, bạn kiểm tra chế độ biên dịch thư viện thế nào?
Bạn phân biệt vai trò của TypeScript compiler, Angular compiler và bước bundling khi truy vết một lỗi chỉ xuất hiện trong production build ra sao?
Khi một decorator hoặc metadata của component bị cấu hình sai và chỉ phát hiện lúc build, bạn xác định thông tin Angular compiler cần thu thập từ source như thế nào?
Một ứng dụng import một nhóm component lớn vào standalone component chỉ để dùng một directive, bạn phân tích ảnh hưởng lên dependency graph và bundle ra sao?
Một thay đổi trong file template làm incremental build phải biên dịch lại nhiều thư viện hơn dự kiến, bạn điều tra phạm vi phụ thuộc và cache build như thế nào?
Một nhóm tăng tốc build bằng cache CI nhưng liên tục gặp kết quả cũ sau khi đổi compiler options, bạn thiết kế khóa cache và phép kiểm tái lập build ra sao?
Khi production bundle khác đáng kể giữa hai máy dù dùng cùng commit, bạn đối chiếu lockfile, toolchain, cấu hình build và biến môi trường như thế nào?
Một lỗi runtime chỉ có trong mã được tối ưu hóa, bạn sử dụng source map và thông tin artifact nào để liên kết stack trace với đúng nguồn ban đầu?
Một component không được tree-shake dù không xuất hiện trong route nào, bạn lần theo import có side effect và các điểm re-export trong graph như thế nào?
Một thư viện dùng top-level side effect để tự đăng ký dịch vụ toàn cục và làm tăng initial bundle, bạn đánh giá cách chuyển sang cấu hình tường minh để cải thiện tree shaking ra sao?
Một ứng dụng chỉ cần một hàm utility nhưng import qua barrel của thư viện có nhiều module phụ thuộc, bạn kiểm tra output bundle trước và sau khi đổi import như thế nào?
Khi một component standalone không nhận diện directive đã dùng ở template, bạn phân biệt vấn đề compile-time imports với service provider lúc runtime ra sao?
Một ứng dụng dùng nhiều host directive có input được ánh xạ lại, bạn xác định cách kiểm soát API công khai và tránh va chạm tên input tại thời điểm biên dịch như thế nào?
Một thư viện xuất type TypeScript nhưng không xuất runtime token dùng cho dependency injection, bạn phân tích hai loại phụ thuộc này khi đóng gói và tiêu thụ ra sao?
Khi bản build SSR và bản browser dùng cấu hình khác khiến một provider bị thiếu chỉ ở server, bạn kiểm tra graph biên dịch và bootstrap của hai môi trường như thế nào?
Một ứng dụng lớn bật tối ưu hóa production nhưng chậm ở giai đoạn dựng bundle hơn ở biên dịch template, bạn xác định công cụ đo và cách tách hai pha như thế nào?
Một project chuyển từ NgModule sang cấu trúc standalone theo từng phần nhưng cấu hình bootstrap và provider bị trùng, bạn đánh giá ảnh hưởng lên injector tree và kích thước bundle ra sao?
Khi hai directive trong cùng template có selector giao nhau và cùng xử lý sự kiện host, bạn xác định nguồn hành vi và cách thiết kế API tránh tương tác ngầm như thế nào?
Một nhóm thay đổi cú pháp điều khiển luồng trong template nhưng bản build cũ không tương thích, bạn xác định phiên bản compiler và phạm vi migration cần kiểm tra như thế nào?
Một template sử dụng vòng lặp với khóa nhận dạng không ổn định làm DOM tạo lại liên tục, bạn đánh giá lựa chọn track expression và tác động đến trạng thái phần tử ra sao?
Một thư viện xây component generic cho bảng dữ liệu, nhưng type inference trong template của ứng dụng tiêu thụ yếu, bạn thiết kế input và directive hỗ trợ kiểm tra kiểu như thế nào?
Một nhóm biên dịch thư viện với cấu hình strict hơn ứng dụng tiêu thụ, bạn xác định ranh giới lỗi phải sửa trong thư viện và lỗi phải hướng dẫn phía ứng dụng như thế nào?
Khi output JavaScript chứa nhiều helper hoặc polyfill ngoài dự kiến, bạn kiểm tra target browser, cấu hình TypeScript và bộ xử lý build ra sao?
Một component sử dụng dynamic import nhưng code-splitting không tạo chunk riêng như mong đợi, bạn phân tích đường import tĩnh và khả năng bundler gộp phụ thuộc như thế nào?
Bạn thiết kế phép đo build time, initial JavaScript payload và runtime render trước và sau khi đổi kiến trúc module để tránh tối ưu một chỉ số mà làm xấu chỉ số khác như thế nào?
Một component dùng chiến lược OnPush nhưng giao diện vẫn không cập nhật khi một mảng input bị sửa trực tiếp, bạn xác định vấn đề về danh tính tham chiếu và nguồn kích hoạt cập nhật ra sao?
Khi một signal chứa object được cập nhật bằng cách thay đổi thuộc tính trực tiếp, bạn kiểm tra cơ chế thông báo thay đổi và cách tạo giá trị mới như thế nào?
Một computed signal đọc hai signal theo nhánh điều kiện và kết quả không thay đổi khi nhánh không được đọc cập nhật, bạn giải thích việc theo dõi dependency động thế nào?
Một effect phát request mạng mỗi lần state thay đổi nhưng tự ghi lại signal đang theo dõi và tạo vòng lặp, bạn thiết kế ranh giới tác dụng phụ để tránh lặp vô hạn ra sao?
Một trang dashboard có hàng chục computed phụ thuộc cùng một dữ liệu thô, bạn phân tích cách tính lại, memoization và chi phí render bằng phép đo nào?
Một signal trong service được dùng bởi nhiều component OnPush nhưng một vùng giao diện cập nhật muộn, bạn truy vết phạm vi đọc signal và sự kiện đánh dấu kiểm tra như thế nào?
Khi một component OnPush nhận object đầu vào không đổi nhưng nội dung bên trong được mutation từ service cũ, bạn chọn chiến lược immutable update hoặc chuyển đổi state ra sao?
Một ứng dụng trộn Observable, signal và biến mutable trong cùng component, bạn đặt quy ước nguồn sự thật và quyền cập nhật để tránh trạng thái bất đồng bộ như thế nào?
Một luồng RxJS phát dữ liệu liên tục và được chuyển sang signal cho giao diện, bạn đánh giá thời điểm subscribe, giá trị khởi tạo và cleanup theo lifecycle như thế nào?
Khi nhiều instance component cùng gọi một Observable cold khiến API bị truy vấn lặp, bạn phân tích cách chia sẻ kết quả và giới hạn vòng đời cache ra sao?
Một component dùng AsyncPipe nhưng một subscription thủ công trong service vẫn giữ tham chiếu đến component đã bị hủy, bạn thiết kế thu hồi subscription và kiểm chứng leak như thế nào?
Một ứng dụng bỏ Zone.js để triển khai chế độ zoneless nhưng một widget cũ chỉ cập nhật nhờ callback timer, bạn xác định điểm cần thông báo thay đổi tường minh như thế nào?
Bạn phân biệt sự kiện làm Angular kiểm tra component với thao tác DOM thực sự thay đổi khi phân tích một ứng dụng change detection tốn CPU như thế nào?
Một component dùng ChangeDetectorRef.markForCheck nhưng nhóm khác cho rằng nó tương đương detectChanges, bạn xây trường hợp quan sát để làm rõ phạm vi và thời điểm cập nhật ra sao?
Một bảng dữ liệu tách change detector để giảm chi phí nhưng quên gắn lại khi người dùng mở bảng, bạn thiết kế vòng đời detach và reattach an toàn như thế nào?
Khi dùng event handler bên trong cây component OnPush, một phần giao diện ngoài nhánh đó cũng được kiểm tra, bạn xác định quy tắc đánh dấu và ranh giới cây cần đo ra sao?
Một thư viện biểu đồ bên thứ ba thay đổi DOM trực tiếp mà không đi qua Angular, bạn đánh giá phương án đồng bộ dữ liệu và thao tác thay đổi bên ngoài cơ chế rendering như thế nào?
Một ứng dụng nhận hàng trăm sự kiện chuột mỗi giây, bạn cân nhắc coalescing, scheduling và cập nhật state theo tần suất nào để giữ độ mượt như thế nào?
Một form lớn có nhiều validator bất đồng bộ làm mỗi lần gõ gây chuỗi render và request, bạn đo nguồn kích hoạt và áp dụng chiến lược debounce, cache hoặc chia component ra sao?
Một pure pipe tính dữ liệu định dạng nhưng kết quả không đổi khi nội dung array bị mutation, bạn phân biệt cache theo đầu vào với nhu cầu bất biến của dữ liệu như thế nào?
Một impure pipe lọc danh sách lớn trong template khiến CPU tăng theo mỗi chu kỳ, bạn thiết kế lại dữ liệu dẫn xuất và đo lợi ích ra sao?
Một getter trong template thực hiện sắp xếp hàng nghìn bản ghi, bạn giải thích vì sao số lần được gọi không bằng số lần người dùng thay đổi dữ liệu và sửa thế nào?
Một template dùng hàm tạo object mới để truyền input mỗi lần kiểm tra, khiến component con OnPush cập nhật thường xuyên, bạn xác định cách ổn định tham chiếu ra sao?
Một component có @Input theo thời gian và computed signal từ state nội bộ, bạn tổ chức đồng bộ hai nguồn mà không tạo effect lan truyền vòng kín như thế nào?
Khi một dialog bị đóng nhưng callback từ timer hoặc Observable vẫn thay đổi state, bạn thiết kế cancellation và kiểm tra vòng đời component ra sao?
Một ứng dụng sử dụng service singleton giữ dữ liệu trạng thái route trước, khiến route mới hiển thị dữ liệu cũ chớp nhoáng, bạn tổ chức reset state theo navigation ra sao?
Một effect tạo listener trình duyệt theo một giá trị signal thay đổi, bạn thiết kế cleanup cho listener cũ để không nhân đôi xử lý sự kiện như thế nào?
Khi state được cập nhật từ callback chạy ngoài Angular zone trong ứng dụng còn dùng Zone.js, bạn kiểm tra lịch update và lựa chọn vùng thực thi hợp lý như thế nào?
Một danh sách dùng @for với track là chỉ số phần tử, nhưng khi chèn lên đầu thì input và focus chuyển sang hàng sai, bạn chọn khóa ổn định thế nào?
Một ứng dụng dùng @if ẩn hiện vùng nhập liệu nhưng mất trạng thái cục bộ mỗi khi điều kiện đổi, bạn phân biệt hủy và tái tạo view với ẩn CSS như thế nào?
Một danh sách realtime thêm hàng mỗi giây, bạn đo số DOM node bị tạo lại để kiểm chứng biểu thức track trong vòng lặp có hiệu quả như thế nào?
Khi một component có content projection cho template phức tạp, bạn giải thích chủ thể sở hữu state và trách nhiệm change detection của nội dung được project ra sao?
Một overlay tạo component động ngoài cây DOM của trang nhưng vẫn cần được destroy khi navigation, bạn tổ chức injector, view và lifecycle của component động như thế nào?
Một component lấy kích thước phần tử ngay trong giai đoạn khởi tạo và thu được 0 trên một số thiết bị, bạn xác định thời điểm DOM đã render và cơ chế đo an toàn ra sao?
Khi một widget tự thay innerHTML của vùng Angular quản lý, hydration và các lần render sau xảy ra lỗi, bạn thiết kế ranh giới sở hữu DOM thế nào?
Một thư viện UI đọc window ngay khi file module được import, khiến ứng dụng SSR lỗi trước khi render, bạn xác định thời điểm và nơi đặt thao tác phụ thuộc trình duyệt ra sao?
Một component render nội dung ngôn ngữ khác khi locale thay đổi, nhưng các giá trị format nằm trong cache dùng chung, bạn thiết kế khóa cache và vòng đời cập nhật như thế nào?
Một trang có hàng chục nghìn hàng dữ liệu nhưng chỉ vài chục hàng nhìn thấy, bạn kết hợp virtual scrolling với OnPush và đo số node DOM thực tế như thế nào?
Một biểu đồ cập nhật vị trí tooltip theo mỗi lần di chuột làm layout thrashing, bạn tổ chức đọc kích thước và ghi style theo nhịp render như thế nào?
Một bảng có nhiều cell dùng component con và sự kiện liên tiếp khiến frame time tăng, bạn xác định chi phí tạo view, kiểm tra và paint trong Profiler ra sao?
Một widget độc lập muốn chạy với server rendering và browser rendering, bạn định nghĩa API kết xuất không phụ thuộc trực tiếp document hoặc window như thế nào?
Một trang cần hiển thị cùng dữ liệu ở hai outlet khác nhau nhưng mỗi outlet tạo cây component riêng, bạn tổ chức chia sẻ state mà không ghép chặt hai cây view như thế nào?
Một dự án sử dụng lazy route nhưng chunk chức năng vẫn nằm trong initial bundle, bạn truy vết import tĩnh và phạm vi dependency của route như thế nào?
Khi một trang có widget biểu đồ nặng chỉ xuất hiện sau khi người dùng cuộn xuống, bạn lựa chọn route lazy loading hay @defer theo ranh giới nào?
Một route được tải bằng loadComponent nhưng import service kéo theo một thư viện đồ họa lớn, bạn xác định đâu là phụ thuộc eager và cách tách nó ra sao?
Một ứng dụng dùng router preloading cho tất cả route, khiến mạng di động tải nhiều chunk khi người dùng chỉ xem trang đầu, bạn thiết kế chiến lược preload theo xác suất sử dụng như thế nào?
Khi một route có nhiều resolver API chạy trước khi giao diện xuất hiện, bạn đo thời gian chờ navigation và xác định dữ liệu nào phải chặn render như thế nào?
Một người dùng chuyển route nhanh khiến response của route cũ đến sau response route mới, bạn thiết kế hủy request và kiểm soát dữ liệu bị ghi đè như thế nào?
Một ứng dụng lazy load route quản trị nhưng một component ngoài route import thẳng biểu đồ quản trị, bạn kiểm tra nguyên nhân code split không còn tác dụng như thế nào?
Khi một route bị bảo vệ bởi guard dùng thông tin xác thực tải chậm, bạn thiết kế loading state và tránh việc dữ liệu route nhạy cảm được render trước quyết định như thế nào?
Một màn hình có tab dữ liệu chưa mở nhưng app tải toàn bộ thư viện editor ngay từ đầu, bạn xây ranh giới tải trì hoãn theo tương tác và đo payload tiết kiệm ra sao?
Một block @defer kích hoạt theo viewport nhưng phần tử nằm trong container cuộn riêng, bạn kiểm tra trigger thực tế và điều kiện hiển thị như thế nào?
Bạn thiết kế các trạng thái placeholder, loading và error của @defer thế nào để không gây nhảy layout khi nội dung lớn được tải sau?
Một vùng @defer chỉ nên tải khi người dùng chủ động bấm nhưng thiết bị còn đang preload code trong nền, bạn phân biệt prefetch với thời điểm render ra sao?
Một widget dùng @defer nhưng thư viện phụ thuộc của nó cũng được import ở component cha, bạn kiểm tra chunk và điều chỉnh ranh giới phụ thuộc như thế nào?
Khi phần @defer xuất hiện quá gần fold và tải muộn gây LCP tăng, bạn cân nhắc trigger, prefetch và ưu tiên tài nguyên theo phép đo nào?
Một ứng dụng có ba widget @defer cùng xuất hiện khi cuộn nhanh gây nhiều request và CPU burst, bạn thiết kế tải theo ưu tiên và giới hạn đồng thời ra sao?
Một vùng nội dung deferred cần dữ liệu lấy từ API và mã JavaScript riêng, bạn phân biệt chiến lược preload dữ liệu và tải code như thế nào để giảm thời gian chờ?
Một đường truyền chậm làm chunk @defer tải thất bại nhưng ứng dụng vẫn online ở route chính, bạn thiết kế trạng thái retry và phản hồi lỗi cho người dùng ra sao?
Một ứng dụng có feature flag bật tắt route dùng chung giữa nhiều tenant, bạn tổ chức dynamic routes và lazy chunks để không tải tính năng bị tắt như thế nào?
Một route đã được lazy load nhưng navigation quay lại vẫn tạo toàn bộ component và gọi lại API, bạn đánh giá router reuse, caching và quyền sở hữu state như thế nào?
Khi ứng dụng chạy trên thiết bị dung lượng thấp, preloading làm tăng bộ nhớ dù giảm độ trễ chuyển trang, bạn chọn ngưỡng và đo tài nguyên như thế nào?
Một thay đổi làm số chunk nhỏ tăng mạnh nhưng tổng byte tải giảm, bạn so sánh lợi ích tải trì hoãn với chi phí request và parse trên mạng thực ra sao?
Một thư viện dùng chung chứa cả chart, form và calendar trong một entry point, bạn thiết kế secondary entry point để route chỉ kéo đúng phần cần dùng như thế nào?
Khi người dùng truy cập route sâu trực tiếp từ URL, ứng dụng mất thời gian tải khác với điều hướng từ trang đầu, bạn thiết kế phép đo hai đường khởi chạy như thế nào?
Một trang có route lazy nhưng CSS và font cần cho route bị tải muộn, bạn xử lý chuỗi phụ thuộc tài nguyên để tránh giật hình khi điều hướng ra sao?
Một tính năng nặng chỉ dùng cho desktop được dựng trong component chung cho mọi thiết bị, bạn xác định giải pháp hoãn tải mà không tạo hai nguồn logic trùng lặp ra sao?
Một ứng dụng Angular dùng SSR nhưng một component truy cập localStorage lúc khởi tạo, bạn thiết kế đường thực thi server và browser an toàn thế nào?
Một service singleton trên server giữ thông tin người dùng từ request trước, bạn xác định phạm vi DI và nguy cơ rò dữ liệu giữa các request như thế nào?
Một trang SSR render nội dung mặc định trong khi browser lấy trạng thái xác thực và hiển thị nội dung khác ngay khi hydrate, bạn điều tra nguyên nhân DOM mismatch như thế nào?
Một component dùng thời gian hiện tại trong template làm HTML server và HTML browser không khớp, bạn thiết kế cách đồng bộ dữ liệu khởi tạo trước hydration ra sao?
Một danh sách render bằng random ID trên server nhưng browser tạo lại ID mới, bạn xác định chiến lược định danh ổn định để giữ ánh xạ node như thế nào?
Một bản SSR bị chậm vì nhiều lời gọi API thực hiện tuần tự, bạn phân tích dependency và thứ tự request trước khi chuyển dữ liệu cho browser như thế nào?
Khi server đã tải dữ liệu route nhưng browser lại gửi đúng request đó ngay sau hydration, bạn thiết kế chuyển dữ liệu và điều kiện tái sử dụng kết quả ra sao?
Một response SSR có dữ liệu cá nhân nhưng được CDN cache công khai, bạn xác định chính sách cache, vary key và giới hạn lưu nội dung theo người dùng như thế nào?
Một component sử dụng thư viện biểu đồ chỉ hỗ trợ DOM của trình duyệt, bạn đánh giá phương án trì hoãn kết xuất client và tác động đến SSR/hydration ra sao?
Một widget có thể bỏ qua hydration vì third-party tự quản lý DOM, bạn xác định lợi ích, giới hạn và rủi ro phải render lại toàn bộ subtree như thế nào?
Khi server và browser dùng locale hoặc timezone khác nhau, một bảng ngày giờ xuất hiện khác text sau hydration, bạn thiết kế dữ liệu và định dạng nhất quán ra sao?
Một build SSR hoạt động trên Node nhưng lỗi khi triển khai sang môi trường edge giới hạn API, bạn kiểm tra dependency và khả năng tương thích runtime như thế nào?
Một ứng dụng render SSR xong nhưng server chờ một tác vụ bất đồng bộ không kết thúc, bạn xác định nguyên nhân trạng thái ổn định và timeout ra sao?
Một thư viện khởi tạo interval vô hạn trong quá trình bootstrap SSR, bạn đánh giá ảnh hưởng đến thời điểm hoàn tất render và vòng đời cleanup như thế nào?
Một trang chứa ảnh lớn được SSR đúng HTML nhưng LCP vẫn chậm trên điện thoại, bạn kiểm tra ưu tiên ảnh, nguồn kích thước và tiến trình tải tài nguyên như thế nào?
Khi HTML SSR trả nhanh nhưng JavaScript client mất nhiều giây để hydrate, bạn đo TTFB, FCP, LCP và độ trễ tương tác để phân định bottleneck ra sao?
Một ứng dụng dùng incremental hydration cho các vùng ít quan trọng, bạn xác định ranh giới và trigger theo mức ưu tiên tương tác như thế nào?
Một nút trong vùng chưa hydrate được người dùng bấm sớm, bạn phân tích cách event replay và thứ tự khởi tạo ảnh hưởng đến tính đúng của thao tác ra sao?
Một cấu trúc @defer chạy trên server với nội dung khác phần được tải ở browser, bạn xác định điều kiện nào để hai phía không tạo markup mâu thuẫn như thế nào?
Một component đọc chiều rộng màn hình để quyết định @if nhánh layout ngay trong render server, bạn thiết kế giao diện đáp ứng mà không phụ thuộc viewport lúc SSR như thế nào?
Một trang SSR có script bên ngoài chèn banner vào giữa cây DOM Angular trước hydration, bạn phát hiện và xử lý thay đổi cấu trúc node như thế nào?
Một nhóm tối ưu HTML đầu tiên bằng cách loại comment node, nhưng hydration bắt đầu lỗi ở vùng cấu trúc phức tạp, bạn xác định yếu tố markup phải được bảo toàn ra sao?
Một component có input khởi tạo bất đồng bộ khác nhau trên server và client, bạn xác định thời điểm tạo DOM và dữ liệu cần ổn định trước hydration như thế nào?
Một ứng dụng có route tĩnh và route phụ thuộc dữ liệu tức thời, bạn quyết định trang nào dùng prerender, SSR hoặc client rendering dựa trên yêu cầu cập nhật ra sao?
Một dự án triển khai SSR và static rendering chung, nhưng build pipeline xuất HTML lỗi thời cho một số route, bạn xác định ranh giới tái tạo nội dung và invalidation thế nào?
Khi release mới thay đổi asset hash nhưng CDN còn cache HTML SSR từ bản cũ, bạn thiết kế quy tắc phát hành và cache invalidation tránh trộn hai phiên bản như thế nào?
Một ứng dụng SSR có nhiều request đồng thời khiến tăng memory theo lượng phiên, bạn đo per-request allocations và lifecycle của provider nào để tìm leak ra sao?
Một trang SSR dùng dữ liệu nhận từ cookie để cá nhân hóa nhưng client gọi API ở origin khác, bạn phân định quyền truy cập và chính sách truyền trạng thái bảo mật ra sao?
Một trang có cấu hình CSP chặn script do Angular hoặc thư viện thêm vào lúc hydration, bạn kiểm tra policy và cơ chế nonce tương thích như thế nào?
Một ứng dụng báo hydration mismatch chỉ trên một trình duyệt và khi tiện ích mở rộng được bật, bạn thiết kế phép thử phân biệt lỗi ứng dụng với DOM bị sửa bên ngoài ra sao?
Một biểu đồ render placeholder trên server nhưng xóa toàn bộ placeholder khi client bắt đầu, bạn đo CLS và thay bằng vùng giữ kích thước như thế nào?
Một route SSR chuyển ngôn ngữ trước khi hydrate, khiến HTML phía server và state client thuộc hai locale, bạn xác định chuỗi dữ liệu khởi tạo nào cần nhất quán ra sao?
Một team dựa vào HTML SSR để đáp ứng SEO nhưng phần nội dung chính chỉ xuất hiện sau client fetch, bạn đánh giá mức dữ liệu đã render trên server như thế nào?
Một ứng dụng cần bảo đảm tính năng quan trọng dùng được khi JavaScript tải chậm, bạn thiết kế mức progressive enhancement phù hợp với SSR và giới hạn tương tác như thế nào?
Khi một route dùng SSR hoạt động trong phát triển nhưng thất bại sau minify production, bạn thu thập log, source map và metadata để khoanh vùng server bundle ra sao?
Một thư viện xử lý ảnh chỉ dùng API browser nhưng được import bởi route SSR qua barrel dùng chung, bạn tách import hoặc tạo adapter theo môi trường như thế nào?
Bạn thiết kế ma trận kiểm thử render server, hydration, điều hướng client và tải lại trực tiếp URL để phát hiện lỗi chỉ xuất hiện trên một đường vào như thế nào?
Một trang sử dụng nhiều component có dữ liệu server cache khác tuổi dữ liệu client, bạn lựa chọn quy tắc làm mới sau hydration mà không nhấp nháy nội dung như thế nào?
Một dự án muốn triển khai streaming SSR nhưng một số thành phần phụ thuộc dữ liệu muộn, bạn đánh giá tác động lên thời điểm gửi HTML và trải nghiệm tải từng vùng như thế nào?
Một dashboard Angular đạt FPS cao nhưng thao tác lọc có độ trễ rõ rệt, bạn đo INP, long tasks và phân tách thời gian xử lý logic với vẽ lại giao diện như thế nào?
Khi initial bundle tăng 300 KB sau một tính năng mới, bạn dùng build stats và phân tích dependency để xác định thư viện nào bị kéo vào đường tải ban đầu ra sao?
Một ứng dụng có LCP kém chỉ trên mạng chậm nhưng thời gian xử lý JavaScript tương đương, bạn phân tích waterfall tài nguyên và thứ tự tải như thế nào?
Một màn hình có hàng nghìn component cùng nhận signal toàn cục, bạn đo số component cập nhật và tìm cách chia nhỏ phạm vi phụ thuộc như thế nào?
Khi change detection chiếm nhiều CPU nhưng số thay đổi DOM thấp, bạn dùng Angular DevTools profiler để xác định các component bị kiểm tra lặp ra sao?
Một component bảng dữ liệu tạo mới toàn bộ row mỗi khi sort, bạn đo DOM churn và lựa chọn track key trước khi tối ưu thuật toán sắp xếp như thế nào?
Một trang có số lượng node DOM tăng sau mỗi lần mở dialog, bạn phân tích lifecycle overlay và cách đo memory leak sau đóng mở lặp như thế nào?
Một ứng dụng bị leak subscription chỉ sau hàng giờ điều hướng, bạn thiết kế bài soak route và snapshot heap để tìm đường tham chiếu còn giữ component như thế nào?
Một service giữ cache vô hạn theo mọi tham số truy vấn làm heap lớn dần, bạn xác định giới hạn, thời gian sống và chính sách invalidation như thế nào?
Khi một đợt render nặng làm main thread chặn tương tác, bạn phân tích tác vụ có thể chia lô, deferred hoặc chuyển ra Web Worker như thế nào?
Một mô hình tính toán có thể đưa sang Web Worker nhưng phải gửi đối tượng lớn qua structured clone, bạn đo chi phí truyền dữ liệu và lợi ích ròng như thế nào?
Một bảng có tính năng lọc và sắp xếp ở client khiến nhiều vòng tính toán khi gõ, bạn cân nhắc cache, debounce và giữ UI phản hồi như thế nào?
Một thư viện UI thêm nhiều mutation observer và event listener nhưng không dọn sau khi destroy, bạn dùng heap snapshot và performance timeline để truy lỗi ra sao?
Một ứng dụng render chart SVG với hàng chục nghìn điểm gây CPU và memory cao, bạn đánh giá lựa chọn giảm dữ liệu, canvas và phân tách rendering như thế nào?
Một cảnh báo hiệu năng cho thấy layout shift chỉ xuất hiện khi font tùy chỉnh tải xong, bạn đo CLS và cấu hình preload/font fallback ra sao?
Một bộ ảnh lớn tải cùng initial HTML làm nghẽn băng thông trước JavaScript quan trọng, bạn chọn lazy image loading và ưu tiên ảnh theo vùng nhìn thấy thế nào?
Một trang sử dụng third-party script đồng bộ làm TBT tăng mạnh, bạn phân tích thời điểm tải, nhu cầu tính năng và cách cô lập tác dụng phụ ra sao?
Một tính năng dùng animation trên nhiều phần tử khiến GPU compositing và paint tăng, bạn xác định thuộc tính CSS nào cần đo và giới hạn chuyển động thế nào?
Một ứng dụng chạy ổn trên desktop nhưng chậm ở điện thoại RAM thấp, bạn lập bộ phép đo CPU, memory, network và thermal theo thiết bị đích như thế nào?
Một tối ưu giảm JS bundle nhưng tăng số request HTTP và thời gian compile script trên máy yếu, bạn đánh giá tác động theo phân khúc thiết bị như thế nào?
Bạn thiết kế budget cho size, LCP, INP, CLS và JavaScript execution time trong CI như thế nào để phát hiện regression mà không gây báo động giả do hạ tầng?
Một nhóm chỉ đo lighthouse ở local rồi kết luận hiệu năng production đã cải thiện, bạn bổ sung field telemetry theo route, thiết bị và mạng như thế nào?
Một feature flag được bật cho một nhóm khách nhỏ nhưng làm tăng p95 render time, bạn thiết kế so sánh theo phiên bản và phân khúc mà bảo vệ riêng tư ra sao?
Một ứng dụng có tốc độ render tốt nhưng thời gian tải dữ liệu API lâu, bạn phân định chỉ số backend, mạng và client rendering trong báo cáo hiệu năng như thế nào?
Một trang có animation mượt khi mới vào nhưng giật sau 20 phút sử dụng, bạn thiết kế phép đo dài hạn để phát hiện leak, GC hoặc cache tăng vô hạn ra sao?
Một dự án muốn phát hành thư viện component Angular cho nhiều ứng dụng và nhiều phiên bản Angular được hỗ trợ, bạn xác định ranh giới API ổn định và ma trận tương thích như thế nào?
Khi xây Angular library để xuất bản npm, bạn phân biệt build ứng dụng và partial compilation của thư viện theo mục tiêu tương thích consumer ra sao?
Một thư viện dùng Angular Package Format nhưng package.json khai báo entry point không nhất quán, bạn kiểm tra kết quả import, metadata và đầu ra đóng gói như thế nào?
Một nhóm muốn tách thư viện UI thành core, form controls và data table, bạn xác định primary và secondary entry points để giảm phụ thuộc tải thừa như thế nào?
Một thư viện xuất trực tiếp component từ đường dẫn src/internal, khiến consumer phụ thuộc file nội bộ, bạn tổ chức public API và kiểm soát deep import như thế nào?
Một bản cập nhật thư viện đổi tên input của component dùng chung trong 30 ứng dụng, bạn xác định đây là thay đổi phá vỡ tương thích và kế hoạch migration ra sao?
Một thư viện yêu cầu Angular và RxJS phiên bản phù hợp nhưng khai báo chúng thành dependencies thông thường, bạn kiểm tra peer dependency và rủi ro nhiều bản runtime như thế nào?
Một package library chứa CSS global không namespace và làm thay đổi style của ứng dụng tiêu thụ, bạn thiết kế phạm vi style, token và theme contract như thế nào?
Một thư viện theme phải hỗ trợ cả ứng dụng SSR và client-only, bạn tránh thao tác trực tiếp lên document trong lúc import và kiểm tra hai môi trường ra sao?
Một thư viện khai báo service bằng provider ở nhiều component, khiến một dữ liệu chia sẻ bị tách thành nhiều instance, bạn xác định phạm vi DI trong consumer như thế nào?
Một library component có nhiều yêu cầu cấu hình nhưng thiết lập mặc định khác nhau giữa ứng dụng, bạn thiết kế injection token hoặc provider factory có API rõ ràng ra sao?
Một thư viện được dùng trong ứng dụng zoneless nhưng component chỉ cập nhật khi Zone.js phát hiện callback, bạn kiểm thử tính tương thích change detection như thế nào?
Một thư viện có component OnPush nhưng truyền object mutable qua nhiều lớp, bạn xác định quy tắc input và state contract giúp consumer sử dụng an toàn như thế nào?
Một thư viện có nhiều directive và pipe nhỏ nhưng tree shaking không loại được phần không dùng, bạn kiểm tra re-export, side effect và ranh giới entry point ra sao?
Một nhóm publish thư viện bằng build thủ công nên package chứa artifact từ nhánh khác, bạn thiết kế pipeline gắn phiên bản, commit, checksum và nguồn phát hành như thế nào?
Một library sử dụng asset icon và font riêng nhưng đường dẫn chỉ chạy trong workspace tác giả, bạn thiết kế cách đóng gói và tiêu thụ asset ở nhiều ứng dụng như thế nào?
Một thư viện có giao diện công khai được mô tả bằng type nhưng không giữ tính tương thích runtime khi nâng cấp, bạn thiết kế kiểm thử hợp đồng ở cả compile time và browser như thế nào?
Một nhóm muốn sửa component thư viện mà không nâng major version, bạn xác định tiêu chí semver dựa trên API, hành vi và cách áp dụng theme như thế nào?
Một thư viện chứa phương thức đã deprecated nhiều kỳ nhưng còn được dùng rộng rãi, bạn lên lịch cảnh báo, chuyển đổi và thời điểm bỏ API như thế nào?
Một nhóm muốn cung cấp Angular schematics để thêm provider và style vào ứng dụng tiêu thụ, bạn kiểm tra phép biến đổi có an toàn khi chạy lại nhiều lần như thế nào?
Một gói thư viện có script build hỗ trợ một phiên bản Node duy nhất nhưng consumer CI dùng phiên bản khác, bạn phân định yêu cầu môi trường build và runtime như thế nào?
Một thư viện có API đọc localStorage, nhưng không phải mọi consumer đều chạy ở browser, bạn thiết kế adapter hoặc tùy chọn lưu state có thể thay thế như thế nào?
Một ứng dụng dùng phiên bản thư viện nội bộ mới nhưng bản SSR vẫn dùng bản cũ do cache, bạn xác định cách đồng bộ artifact và chặn phiên bản lệch như thế nào?
Khi một thư viện thêm entry point cho tính năng thử nghiệm, bạn quản lý trạng thái experimental, thay đổi API và tài liệu sử dụng cho consumer ra sao?
Một thư viện cần hỗ trợ hai phiên bản Angular kề nhau nhưng template compiler chấp nhận cú pháp mới mà phiên bản cũ không hỗ trợ, bạn chọn nền tương thích và cách kiểm thử ra sao?
Một monorepo Angular có hàng chục ứng dụng cùng dùng các thư viện nhưng mỗi nhóm nâng cấp riêng, bạn dựng bản đồ phụ thuộc để xác định thứ tự nâng cấp như thế nào?
Một nhóm định nâng nhiều phiên bản Angular trong một lần nhưng Node, TypeScript và thư viện UI có ràng buộc khác nhau, bạn lập ma trận tương thích trước khi cập nhật ra sao?
Một workspace cũ có cả NgModule lẫn standalone component, bạn đánh giá lộ trình migration tuần tự và cách kiểm chứng dependency injection sau mỗi bước như thế nào?
Khi chạy ng update làm thay đổi nhiều file ngoài dự kiến, bạn chia review thành phần tự động biến đổi và phần phải kiểm chứng hành vi thủ công như thế nào?
Một codemod chuyển template sang cú pháp điều khiển luồng mới nhưng làm sai track expression của danh sách, bạn xây kiểm tra DOM identity và tương tác người dùng như thế nào?
Một dự án Angular lớn có test pass trước nâng cấp nhưng build SSR thất bại sau khi cập nhật một package, bạn phân tích dependency graph và điều kiện chạy hai build như thế nào?
Một nhóm thay phiên bản Angular CDK và giao diện overlay thay đổi vị trí trên mobile, bạn thiết kế bộ kiểm thử hình ảnh và tương tác để phát hiện regression ra sao?
Một ứng dụng dùng thư viện chưa tương thích với Angular mới nhưng chỉ một route cần tính năng đó, bạn đánh giá khả năng cô lập dependency hoặc trì hoãn nâng cấp route như thế nào?
Một workspace có nhiều package cần nâng peer dependency cùng lúc và npm tạo nhiều phiên bản trùng, bạn phân tích lockfile và phương án thống nhất phiên bản như thế nào?
Một nhóm migration muốn bỏ Zone.js ngay sau khi nâng Angular nhưng nhiều component dùng timer và service cũ, bạn thiết kế checklist zoneless và phép thử cập nhật giao diện như thế nào?
Một nhóm bật chế độ strict template sau nâng Angular và thấy lỗi liên quan null trong hàng trăm component, bạn tổ chức ưu tiên sửa theo hành vi runtime có nguy cơ cao ra sao?
Một ứng dụng SSR muốn bật hydration sau nâng cấp, nhưng nhiều component thao tác DOM trực tiếp, bạn đánh giá khả năng áp dụng theo phạm vi và điều kiện chặn release như thế nào?
Khi đổi builder hoặc cấu hình bundling làm lazy chunks thay đổi, bạn so sánh initial bundle, dynamic imports và bản đồ tải trên nhiều route như thế nào?
Một dự án Angular có hai nhóm cùng chỉnh routing trong lúc migration khiến deep link hỏng, bạn thiết kế kiểm thử navigation trực tiếp và chuyển route để bảo vệ hợp đồng URL ra sao?
Một ứng dụng microfrontend có nhiều runtime Angular khác phiên bản trên cùng trang, bạn đánh giá giới hạn chia sẻ framework và rủi ro tương thích như thế nào?
Một nhóm tính di chuyển mọi ứng dụng sang phiên bản mới cùng ngày, nhưng có sản phẩm phát hành hàng tuần và sản phẩm phát hành hàng quý, bạn xây phương án rollout giảm rủi ro như thế nào?
Một migration làm thời gian khởi động tốt hơn nhưng tăng CPU mỗi lần nhập liệu, bạn thiết kế benchmark trước sau với cùng thiết bị và dữ liệu như thế nào?
Khi thay package UI đồng loạt, CSS token mới phá giao diện của một số ứng dụng mà unit test không phát hiện, bạn tổ chức visual regression và tập màn hình đại diện ra sao?
Một monorepo dùng nhiều tsconfig khác nhau khiến template type checking không đồng nhất, bạn xác định chiến lược cấu hình chuẩn và ngoại lệ có thời hạn như thế nào?
Một nhóm bỏ API Angular deprecated nhưng không biết còn ứng dụng nào sử dụng qua thư viện, bạn tìm điểm sử dụng trong graph code và thiết lập tiêu chí hoàn thành migration ra sao?
Một dự án nâng Angular cùng lúc với thay đổi backend API nên khó quy lỗi, bạn tổ chức batch thay đổi, feature flags và phép so sánh có kiểm soát như thế nào?
Khi CI build tất cả ứng dụng mất nhiều giờ sau migration, bạn tối ưu incremental builds và cache mà vẫn bảo đảm không bỏ sót ảnh hưởng từ thư viện chia sẻ ra sao?
Một bản cập nhật Angular phát hành thành công cho nhóm canary nhưng lỗi chỉ xuất hiện trên trình duyệt cũ, bạn lựa chọn ma trận hỗ trợ và tín hiệu theo dõi cho các đợt sau như thế nào?
Một nhóm cần rollback bản ứng dụng sau khi thay đổi format state lưu trong browser, bạn xác định khả năng đọc dữ liệu mới của bản cũ và kế hoạch tương thích như thế nào?
Một dự án đã nâng compiler và render pipeline nhưng tài liệu đóng góp chưa cập nhật, bạn thiết kế bộ quy ước về template, state, test và build để các nhóm phát triển nhất quán như thế nào?
Một bản release có green tests nhưng trên production SSR trả lỗi khi tải tăng, bạn xây release gate bao gồm tải server, hydration và tài nguyên browser như thế nào?
Một team nâng thư viện dùng chung cho toàn monorepo nhưng một consumer vẫn build bằng cấu hình cũ và sinh lỗi runtime, bạn xác định test matrix consumer và điều kiện phát hành thư viện ra sao?
Một workspace muốn chuyển từ rendering hoàn toàn trên client sang SSR theo từng route, bạn lập lộ trình từ khả năng tương thích package, dữ liệu đầu vào đến quan sát hiệu năng như thế nào?
Một dự án Angular advanced có các mục tiêu cải thiện compilation, initial load, hydration và runtime, bạn chọn bộ chỉ số chuẩn và phép thử lặp để chứng minh mỗi thay đổi thực sự hữu ích như thế nào?
