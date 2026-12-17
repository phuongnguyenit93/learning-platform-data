Một ứng dụng Angular bật AOT trong bản build production; template của component thường được xử lý ở giai đoạn nào?
A. Biên dịch template thành mã tại lúc build
B. Biên dịch lại sau khi trình duyệt nhận HTML
C. Biên dịch khi người dùng điều hướng lần đầu
D. Biên dịch mỗi khi change detection chạy lại
Đáp án đúng: A

Một template truyền chuỗi vào input được khai báo kiểu number; cấu hình nào giúp bắt lỗi kiểu này sớm khi build?
A. Bật sourceMap trong Angular compiler options
B. Bật optimization trong Angular compiler options
C. Bật preserveWhitespaces trong compiler options
D. Bật strictTemplates để kiểm tra kiểu template
Đáp án đúng: D

Khi thư viện Angular có template và được phân phối tới nhiều ứng dụng dùng phiên bản Angular tương thích, dạng biên dịch nào thích hợp?
A. Dùng partial compilation để ứng dụng liên kết tiếp
B. Dùng full compilation để bỏ liên kết phía ứng dụng
C. Dùng JIT compilation trong trình duyệt người dùng
D. Dùng TypeScript output rồi bỏ bước Angular compiler
Đáp án đúng: A

Một component có phần template tĩnh lặp lại hàng nghìn lần; Ivy AOT cải thiện hiệu quả nhờ cơ chế nào?
A. Đọc lại và parse template ở mỗi lần render
B. Nhân bản toàn bộ DOM mỗi lần dữ liệu đổi
C. Tạo các chỉ thị template ở bước biên dịch
D. Nạp template HTML mới từ mạng ở mỗi tick
Đáp án đúng: C

Một component Angular khai báo count = signal(0) trong TypeScript; cách nào đọc giá trị count tại template?
A. Đọc count.value như đối tượng dữ liệu
B. Gọi count() để đọc giá trị của signal
C. Gọi count.get() như phương thức accessor
D. Đọc count.current để nhận trạng thái mới
Đáp án đúng: B

Một signal derivedTotal phụ thuộc price và quantity, cả hai đều là signal; cách tạo giá trị suy diễn có cache nào phù hợp?
A. Dùng effect để gán kết quả vào biến thường
B. Dùng computed theo dõi dependency và cache
C. Dùng setInterval để tính theo chu kỳ cố định
D. Dùng untracked để bỏ phụ thuộc khi tính
Đáp án đúng: B

Một nhóm dùng effect để liên tục sao chép dữ liệu từ signal A sang signal B dù B chỉ là phép tính thuần; cách tổ chức nào đúng hơn?
A. Dùng effect lồng nhau để cập nhật nhanh hơn
B. Dùng setTimeout để đồng bộ B sau mỗi tick
C. Dùng BehaviorSubject thay mọi biểu thức thuần
D. Dùng computed cho trạng thái suy diễn từ A
Đáp án đúng: D

Component OnPush nhận một object từ cha, cha thay object bằng tham chiếu mới; thay đổi nào thường giúp view con được kiểm tra?
A. Angular bỏ toàn bộ lịch kiểm tra của component
B. Angular cần tải lại toàn bộ module đã biên dịch
C. Angular nhận input reference mới của component
D. Angular bắt buộc gọi detectChanges từ component cha
Đáp án đúng: C

Trong component OnPush, cha sửa thuộc tính của object hiện có nhưng giữ nguyên tham chiếu, không có tác nhân đánh dấu khác; rủi ro nào xuất hiện?
A. View chắc chắn rerender vì object bị sửa tại chỗ
B. View có thể không đổi khi input vẫn cùng ref
C. View luôn chạy lại mỗi frame do cơ chế OnPush
D. View tự đổi trạng thái khi GC thu hồi object
Đáp án đúng: B

Một thư viện UI có component OnPush cần báo Angular kiểm tra trong lượt change detection tiếp theo; API nào phù hợp nhất?
A. Gọi ChangeDetectorRef.markForCheck để đánh dấu
B. Gọi ChangeDetectorRef.detach để ngắt khỏi cây
C. Gọi ApplicationRef.destroy để dọn ứng dụng
D. Gọi ChangeDetectorRef.checkNoChanges để kết xuất
Đáp án đúng: A

Template dùng Observable kết quả tìm kiếm và async pipe; khi Observable phát giá trị mới, async pipe đóng góp điều gì?
A. Đổi Observable thành Promise rồi ngừng theo dõi
B. Thực hiện subscribe mà không tự hủy đăng ký
C. Cập nhật giá trị và đánh dấu view cần kiểm tra
D. Tự gọi API tải lại toàn bộ trang khi phát giá trị
Đáp án đúng: C

Một danh sách @for được sắp xếp lại liên tục và mỗi mục có trạng thái UI riêng; lựa chọn nào giúp tái sử dụng DOM ổn định?
A. Dùng track theo index dù vị trí luôn đổi
B. Dùng track theo định danh item ổn định
C. Bỏ biểu thức track và tạo mọi node mới
D. Dùng track theo chuỗi ngẫu nhiên mỗi render
Đáp án đúng: B

Pure pipe nhận một mảng rồi mảng bị push thêm phần tử nhưng tham chiếu không đổi; vì sao kết quả pipe có thể chưa cập nhật?
A. Pure pipe chỉ chạy một lần trong mọi ứng dụng
B. Pure pipe luôn chạy lại theo mỗi sự kiện DOM
C. Pure pipe bỏ qua việc sửa mảng giữ nguyên ref
D. Pure pipe bỏ qua hoàn toàn input là kiểu array
Đáp án đúng: C

Khi dùng change detection không phụ thuộc Zone.js, một giá trị signal đọc trong template thay đổi; điều gì giúp Angular lên lịch cập nhật?
A. Bản vá timer của Zone.js chạy ngầm dù đã gỡ
B. Toàn bộ DOM được quét lại bằng MutationObserver
C. Trình duyệt tự gọi tick cho mọi component định kỳ
D. Signal trong template thông báo lúc đổi giá trị
Đáp án đúng: D

Một thư viện biểu đồ phát hàng trăm sự kiện pointermove mỗi giây nhưng chỉ cần cập nhật Angular thỉnh thoảng; cách làm nào giảm kiểm tra thừa?
A. Xử lý ngoài Angular, chỉ vào lại khi cập nhật
B. Gọi detectChanges trên gốc cây cho từng sự kiện
C. Thêm setTimeout cho mọi sự kiện theo con trỏ
D. Bật cấu hình kiểm tra tất cả component liên tục
Đáp án đúng: A

Ứng dụng có route báo cáo dùng độc lập một standalone component dung lượng lớn; nên khai báo route để chỉ tải code khi truy cập như thế nào?
A. Dùng component import tĩnh trong cấu hình route
B. Dùng providers để tải module khi người dùng nhấn
C. Dùng redirectTo trỏ tới tên file của component
D. Dùng loadComponent với dynamic import của màn
Đáp án đúng: D

Một ứng dụng bật preloading cho những route lazy sau khi tải ban đầu; đánh đổi thường thấy là gì?
A. Đợi tới lần điều hướng mới tải mọi chunk route
B. Bỏ mọi chi phí mạng bằng cách gộp chunk trống
C. Chỉ precompile template khi lần điều hướng xảy ra
D. Chuyển tải mạng sang sớm để điều hướng sau nhanh
Đáp án đúng: D

Khối biểu đồ nặng chỉ nên render khi người dùng cuộn tới vùng chứa; cú pháp Angular nào mô tả ý định này?
A. Dùng @if hiển thị nội dung ngay từ lúc dựng
B. Dùng @for theo viewport để tải component
C. Dùng @defer (on viewport) với placeholder
D. Dùng @switch khi DOM có phần tử tương ứng
Đáp án đúng: C

Một khối @defer muốn tải code lúc trình duyệt rảnh nhưng chỉ hiển thị sau tương tác; tổ hợp trigger nào phù hợp?
A. Prefetch on interaction, render on idle
B. Prefetch on idle, render on interaction
C. Prefetch on hover, render on immediate
D. Prefetch on timer, render on idle
Đáp án đúng: B

Một component dùng trong @defer nhưng cũng được tham chiếu trực tiếp bên ngoài khối đó; tác động nào đáng chú ý?
A. Dependency chắc chắn vẫn tách thành chunk lazy
B. Dependency được tải từ CDN thay vì bundle
C. Dependency bị Angular loại hoàn toàn lúc build
D. Dependency có thể bị đưa vào bundle eager
Đáp án đúng: D

Một trang tin tức sử dụng Angular SSR; lợi ích ban đầu của HTML do server tạo là gì khi so với chỉ render ở client?
A. Có toàn bộ handler tương tác trước khi tải JS
B. Không cần API server để lấy dữ liệu động nữa
C. Không cần gửi CSS và asset cho trình duyệt
D. Có nội dung HTML trước khi JS client thực thi
Đáp án đúng: D

Ứng dụng đã SSR ra HTML và bật hydration; Angular phía client nên xử lý DOM ban đầu theo hướng nào?
A. Xóa toàn bộ DOM và dựng lại từ đầu
B. Tái dùng DOM server render và gắn tương tác
C. Giữ HTML bất biến và tắt tương tác của client
D. Chỉ tải ảnh rồi bỏ qua vòng đời component
Đáp án đúng: B

Một component tự chèn node vào DOM bằng thư viện ngoài trước khi hydrate khiến cấu trúc lệch HTML server; vấn đề nào có thể xảy ra?
A. Lỗi type checking của TypeScript khi server compile
B. Lỗi peer dependency chỉ xuất hiện lúc npm install
C. Hydration mismatch vì DOM không giống cấu trúc kỳ vọng
D. Lỗi route preloading do thiếu chunk JavaScript
Đáp án đúng: C

Một widget bên thứ ba không tương thích hydration nhưng phần còn lại của trang vẫn hydrate tốt; phương án tạm thời nào khoanh vùng phù hợp?
A. Tắt toàn bộ SSR tại root của ứng dụng Angular
B. Đặt ngSkipHydration trên host component widget
C. Đổi widget thành standalone directive bắt buộc
D. Đánh dấu ChangeDetectionStrategy.Default cho widget
Đáp án đúng: B

Một component SSR cần truy cập localStorage chỉ có trên trình duyệt; cách tổ chức nào tránh lỗi khi render trên server?
A. Chỉ chạy mã browser sau khi kiểm tra platform
B. Đọc localStorage trong constructor ở mọi môi trường
C. Dùng window toàn cục ở server nếu có polyfill
D. Chạy mọi thao tác DOM trong provider khi SSR
Đáp án đúng: A

Dữ liệu GET được HttpClient tải lúc SSR rồi ngay khi hydrate client lại gửi cùng GET; cơ chế nào có thể hạn chế yêu cầu lặp?
A. Dùng route preloading để cache mọi phản hồi API
B. Dùng HTTP transfer cache cho phản hồi server
C. Dùng pure pipe để lưu phản hồi của mọi request
D. Dùng ngSkipHydration trên toàn bộ trang dữ liệu
Đáp án đúng: B

Một người dùng nhấn nút khi HTML SSR đã hiển thị nhưng JS chưa hydrate xong; tính năng nào hỗ trợ giữ lại tương tác sớm nếu đã bật?
A. OnPush tự thực thi handler ngay trên HTML tĩnh
B. AsyncPipe gửi sự kiện click về server SSR
C. Event replay giữ click đến khi hydrate xong
D. Preloading route biến click thành request GET
Đáp án đúng: C

Ứng dụng SSR lưu cache HTML dùng chung giữa người dùng đăng nhập khác nhau; rủi ro cần xử lý đầu tiên là gì?
A. Cache key có thể làm số lượng entry tăng nhanh
B. TTL dài khiến cùng user thấy nội dung cũ
C. Cache CDN có thể bị vô hiệu hóa bởi cookie
D. Dữ liệu cá nhân có thể bị phục vụ nhầm người
Đáp án đúng: D

Màn hình chậm khi nhập liệu, nhóm muốn biết component nào chạy change detection quá nhiều; công cụ nào hữu ích nhất?
A. Angular DevTools Profiler xem chu kỳ render
B. Angular CLI ng generate xem template skeleton
C. TypeScript tsc --noEmit xem kích thước DOM
D. Package-lock xem cây phiên bản phụ thuộc
Đáp án đúng: A

Một trang có TBT cao và cần phân biệt tải mạng với JavaScript chặn main thread; bộ công cụ nào phù hợp để điều tra?
A. Angular Router ghi tên route được kích hoạt
B. Angular i18n xuất danh sách chuỗi dịch thuật
C. Angular Forms xuất giá trị mọi form control
D. Chrome Performance xem long task và network
Đáp án đúng: D

Nhóm muốn chặn bản build production khi bundle vượt ngân sách kích thước; cấu hình Angular CLI nào phục vụ mục tiêu này?
A. Đặt budgets với maximumWarning và maximumError
B. Đặt fileReplacements để thay nội dung môi trường
C. Đặt sourceMap để luôn tối ưu bundle phát hành
D. Đặt serviceWorker để giảm kích thước output
Đáp án đúng: A

Bản build có một chunk lazy quá lớn do kéo theo thư viện đồ thị; cách phân tích nào chỉ ra nguyên nhân?
A. Tăng số component để chia nhỏ file CSS chung
B. Dùng bundle stats tìm thư viện trong chunk
C. Chỉ kiểm memory heap khi trang đang idle
D. Tăng ngưỡng budgets để bỏ cảnh báo từ build
Đáp án đúng: B

Trang sản phẩm có ảnh hero chi phối LCP nhưng tải muộn vì ảnh bị lazy-load; thay đổi nào đáng cân nhắc?
A. Đưa ảnh hero vào cùng lúc với quảng cáo cuối trang
B. Trì hoãn ảnh hero đến khi người dùng cuộn trang
C. Ưu tiên tải ảnh hero và tránh lazy-load nó
D. Chỉ đổi định dạng route URL của trang sản phẩm
Đáp án đúng: C

Một thao tác gõ phím gây INP cao vì handler tính toán đồng bộ quá lâu; hướng tối ưu nào đánh vào nguyên nhân?
A. Giảm long task và tách tính toán khỏi handler
B. Tăng kích thước bundle để bớt tải mạng sau đó
C. Tắt CSS transitions cho mọi thành phần khác
D. Thêm thêm signal effect cho từng lần gõ phím
Đáp án đúng: A

Một placeholder quảng cáo xuất hiện muộn khiến nội dung dưới bị đẩy xuống; thay đổi nào giảm CLS?
A. Đưa quảng cáo vào @defer mà không đặt kích thước
B. Dự trù kích thước vùng quảng cáo trước khi tải
C. Giảm số route lazy mà giữ nguyên layout
D. Chạy change detection nhiều lần trước khi có ảnh
Đáp án đúng: B

Thư viện UI dùng chung nhiều ứng dụng Angular muốn kiểm soát API công khai; thiết kế nào phù hợp?
A. Export mọi file nội bộ để người dùng tự chọn
B. Bắt ứng dụng import từ đường dẫn src sâu
C. Gộp source ứng dụng vào repository thư viện
D. Chỉ export API ổn định trong public-api.ts
Đáp án đúng: D

Thư viện Angular có phụ thuộc vào @angular/core nhưng được dùng bởi nhiều app; nên khai báo framework dependency ra sao khi đóng gói?
A. Luôn bundle một bản @angular/core riêng cho thư viện
B. Chỉ đưa @angular/core vào devDependencies của app
C. Khai báo @angular/core ở peerDependencies phù hợp
D. Chỉ dùng optionalDependencies để thay thế peer
Đáp án đúng: C

Một package thư viện có phần biểu đồ nặng ít được dùng và các component cơ bản nhẹ; cấu trúc nào giúp app chỉ import phần cần?
A. Tách biểu đồ thành secondary entry point
B. Đưa mọi phần vào một entry point bắt buộc
C. Nạp biểu đồ tại module gốc của mọi ứng dụng
D. Chỉ tắt source map để tránh tải code thừa
Đáp án đúng: A

Một monorepo Angular lớn chuẩn bị nâng major version của framework; cách tiến hành nào giảm rủi ro tương thích?
A. Dùng ng update có migrations theo từng phiên bản
B. Sửa trực tiếp package-lock và bỏ mọi migration
C. Nâng Angular core bỏ qua CLI và thư viện liên quan
D. Chỉ cập nhật TypeScript mà giữ mọi API cũ
Đáp án đúng: A

Sau nâng cấp Angular, ứng dụng SSR có cảnh báo hydration và bundle tăng; chiến lược xác minh nào hợp lý nhất?
A. Chỉ chạy unit test hàm thuần của component
B. Chỉ kiểm tra code style mà bỏ bản build release
C. Thử SSR/hydration và so số liệu hiệu năng cũ
D. Chỉ đo tốc độ npm install trên máy dev
Đáp án đúng: C
