Một đội khởi tạo thư viện JavaScript mới và dùng package.json chỉ có tên cùng version, khiến lệnh build của người dùng không tìm được entrypoint; bạn sẽ thiết kế các trường metadata và thử gói ra sao?
Một CLI có lệnh npm run build trên máy phát triển nhưng CI báo thiếu script, dù mã nguồn đã được push đầy đủ; bạn sẽ kiểm tra package.json và ngữ cảnh chạy lệnh như thế nào?
Một ứng dụng dùng ký hiệu dấu mũ cho dependency và xuất hiện hành vi khác sau khi cài trên máy mới, dù source không đổi; bạn sẽ phân biệt dải semver và lockfile thế nào?
Một dự án dùng dấu ngã cho phiên bản thư viện nhưng nhóm nghĩ nó luôn khóa đúng một bản vá, khiến kết quả cập nhật khó dự báo; bạn sẽ giải thích phạm vi nâng cấp phụ thuộc ra sao?
Một pipeline chạy npm install rồi commit lockfile thay đổi ngoài ý muốn, khiến PR chỉ sửa README cũng đổi graph phụ thuộc; bạn sẽ chọn quy trình cài đặt tái lập như thế nào?
Một CI chạy npm ci với package-lock.json không khớp package.json và thất bại ngay trước test; bạn sẽ truy vết nguồn không đồng bộ và quy tắc sửa dữ liệu khóa ra sao?
Một nhóm dùng đồng thời package-lock.json và yarn.lock trong cùng ứng dụng, khiến developer cài bằng hai trình quản lý nhận graph khác nhau; bạn sẽ tổ chức một nguồn sự thật ra sao?
Một thư viện đưa React vào dependencies thay vì peerDependencies, khiến sản phẩm tích hợp có hai bản React khác nhau; bạn sẽ xác định ranh giới dependency do ai sở hữu thế nào?
Một package chỉ dùng công cụ lint ở giai đoạn build nhưng đưa ESLint vào dependencies sản phẩm, làm người dùng tải thêm gói không cần thiết; bạn sẽ phân loại phụ thuộc ra sao?
Một gói dùng module native chỉ chạy trên vài hệ điều hành, khiến việc cài trên nền tảng khác báo lỗi ngoài dự kiến; bạn sẽ đánh giá optionalDependencies và fallback như thế nào?
Một ứng dụng khai báo engines.node nhưng máy developer vẫn chạy bằng phiên bản Node cũ và chỉ hỏng khi gặp API mới; bạn sẽ thực thi chính sách phiên bản runtime ra sao?
Một lỗ hổng được báo trong dependency gián tiếp, nhưng bản vá chưa có ở dependency trực tiếp đang ghim; bạn sẽ cân nhắc update, override và kiểm thử tương thích thế nào?
Một nhóm thấy kết quả npm audit gồm nhiều advisory của công cụ chỉ dùng khi dev, rồi định bỏ qua toàn bộ cảnh báo; bạn sẽ đánh giá mức ảnh hưởng và mức ưu tiên sửa ra sao?
Một package thực thi postinstall để tải binary từ Internet, khiến CI trong mạng hạn chế không thể cài và phát sinh rủi ro chuỗi cung ứng; bạn sẽ kiểm tra lifecycle script thế nào?
Một đội giả định npm install chỉ tải tệp thụ động, nhưng hook cài đặt của dependency có thể chạy mã và đọc biến môi trường; bạn sẽ thiết kế biện pháp giảm quyền và kiểm duyệt ra sao?
Một máy build offline đã có npm cache nhưng vẫn cố truy cập registry khi cài, khiến phát hành bị gián đoạn; bạn sẽ kiểm tra chính sách cache và điều kiện tái lập như thế nào?
Một công ty sử dụng registry proxy nội bộ nhưng package có scope riêng được tải từ nguồn không dự kiến, gây lệch chính sách; bạn sẽ rà .npmrc theo scope và môi trường ra sao?
Một script build lấy token phát hành từ biến môi trường nhưng in toàn bộ cấu hình vào log CI, khiến bí mật có thể xuất hiện trong artifact; bạn sẽ rà luồng truyền secret như thế nào?
Một project có script trong package.json chạy tốt trên Unix nhưng lỗi trên Windows vì cách khai báo biến môi trường khác nhau; bạn sẽ thiết kế quy trình chạy đa nền tảng ra sao?
Một nhóm thêm tệp .npmrc chứa token máy cá nhân vào repository để tiện cài dependency private, khiến token đi theo bản phát hành; bạn sẽ tổ chức thông tin xác thực thế nào?
Một gói dùng file: để trỏ dependency tới thư mục trên máy developer nên hoạt động local nhưng không thể cài từ registry ở máy khách; bạn sẽ sửa hợp đồng phụ thuộc ra sao?
Một dự án nâng phiên bản package manager mà không đồng bộ phiên bản trên CI, khiến cùng lockfile bị đọc hoặc viết khác nhau; bạn sẽ cố định toolchain cài đặt như thế nào?
Một monorepo chuyển sang pnpm nhưng developer vẫn import package không khai báo vì node_modules trước đây đã hoist sẵn; bạn sẽ tìm và sửa ghost dependencies ra sao?
Một workspace pnpm có nhiều project dùng các phiên bản khác nhau của cùng dependency, khiến nhóm tưởng store sẽ lưu bản sao đầy đủ cho mỗi project; bạn sẽ kiểm tra mô hình lưu trữ thế nào?
Một gói pnpm chạy đúng khi dependency được hoist nhưng thất bại với cách bố trí node_modules chặt hơn trên CI; bạn sẽ phân tích tính đúng đắn của khai báo dependency ra sao?
Một team cần chạy test chỉ cho package bị ảnh hưởng và các package phụ thuộc trong monorepo pnpm, thay vì chạy toàn kho; bạn sẽ thiết kế quy tắc lọc công việc như thế nào?
Một monorepo có pnpm-workspace.yaml nhưng package mới không được nhận diện, khiến lệnh quản lý workspace bỏ qua dự án đó; bạn sẽ kiểm tra glob và cấu trúc thư mục ra sao?
Một dự án Yarn dùng Plug'n'Play nên IDE không phân giải import giống khi có node_modules, trong khi build chạy tốt; bạn sẽ kiểm tra cách kết nối editor với resolver thế nào?
Một nhóm chuyển Yarn sang cấu hình nodeLinker khác làm công cụ cũ hoạt động trở lại nhưng mất một số ràng buộc đã có; bạn sẽ đánh giá trade-off về cô lập dependency ra sao?
Một repository định commit cache Yarn để CI không cần tải mạng, nhưng cache phình to và phát hành không tái lập như dự kiến; bạn sẽ kiểm tra chiến lược zero-install ra sao?
Một tổ chức đang dùng npm, pnpm và Yarn cho ba package cùng repo, gây xung đột lệnh và tệp khóa; bạn sẽ lập kế hoạch chuẩn hóa hoặc cô lập các workspace thế nào?
Một developer có Corepack nhưng bản package manager được chọn khác với trường packageManager của dự án, dẫn tới lockfile bị thay; bạn sẽ xác định chuỗi chọn phiên bản công cụ ra sao?
Một workspace dùng giao thức nội bộ để liên kết các package, nhưng gói publish ra registry vẫn chứa đường dẫn phụ thuộc không hợp lệ; bạn sẽ kiểm tra chuyển đổi phiên bản lúc đóng gói thế nào?
Một thư viện chỉ hoạt động khi chạy trong monorepo vì package nội bộ được liên kết tại chỗ, còn người dùng cài độc lập thì import lỗi; bạn sẽ thiết kế thử nghiệm ngoài workspace ra sao?
Hai package trong workspace có import vòng và đồng thời chạy build, khiến thứ tự tạo output không xác định; bạn sẽ xây đồ thị phụ thuộc và rào chắn tác vụ thế nào?
Một lần sửa tệp cấu hình dùng chung làm cache build của vài package vẫn được tái sử dụng dù output đã không còn hợp lệ; bạn sẽ xác định đầu vào của khóa cache ra sao?
Một monorepo có package web và lib cùng dùng source chung, nhưng sửa lib không kích hoạt kiểm thử ứng dụng phụ thuộc; bạn sẽ xây phạm vi chạy test theo đồ thị thế nào?
Một thư viện nội bộ được phát hành cùng hàng chục package khác và team muốn biết package nào cần tăng version sau mỗi PR; bạn sẽ thiết kế quản lý changeset và changelog ra sao?
Một nhóm phát hành các package monorepo theo phiên bản độc lập nhưng một package phụ thuộc nội bộ vẫn tham chiếu version chưa publish; bạn sẽ xác định thứ tự release như thế nào?
Một công ty dùng cache remote cho build monorepo nhưng đôi khi nhận artifact từ cấu hình Node khác, khiến lỗi chỉ xuất hiện trên vài runner; bạn sẽ kiểm tra tính tái lập của cache ra sao?
Một package utility được đánh dấu private trong workspace nhưng pipeline phát hành cố publish cùng các package công khai; bạn sẽ xây danh sách cho phép phát hành và kiểm tra metadata thế nào?
Một monorepo có nhiều package cùng tên trong các thư mục khác nhau, khiến workspace manager chọn hoặc từ chối package không như dự kiến; bạn sẽ kiểm tra danh tính từng package ra sao?
Một dự án chuyển ESLint sang flat config nhưng plugin cũ vẫn dùng định dạng cấu hình khác, khiến quy tắc biến mất sau nâng cấp; bạn sẽ xác định compatibility và phạm vi config thế nào?
Một bộ quy tắc ESLint báo lỗi ở file generated trong khi mã nguồn chính được kiểm tra đúng, khiến mỗi lần build tạo lại hàng trăm cảnh báo; bạn sẽ thiết kế phạm vi ignore ra sao?
Một nhóm vừa bật ESLint stylistic rules vừa dùng Prettier, dẫn đến save file liên tục sửa qua sửa lại cùng một đoạn; bạn sẽ phân chia trách nhiệm lint và format như thế nào?
Một ứng dụng có file browser và script Node trong cùng repo nhưng ESLint báo global sai ở từng loại; bạn sẽ tổ chức cấu hình theo môi trường chạy như thế nào?
Một thư viện JavaScript dùng cú pháp mới nhưng parser ESLint đang đặt phiên bản ngôn ngữ cũ, khiến lint báo lỗi parse dù bundler build thành công; bạn sẽ rà cấu hình parser thế nào?
Một đội bật tự động sửa toàn bộ ESLint trên commit và một số rule làm thay đổi hành vi thay vì chỉ định dạng; bạn sẽ kiểm soát mức độ an toàn của autofix ra sao?
Một monorepo muốn tái sử dụng cấu hình ESLint nhưng không muốn package frontend kéo theo plugin chỉ dùng ở backend; bạn sẽ thiết kế lớp cấu hình chia sẻ thế nào?
Một rule ESLint do công ty tự viết phát hiện cách gọi API cũ nhưng nhầm những hàm có cùng tên ở module khác; bạn sẽ thiết kế nhận diện AST và kiểm thử rule thế nào?
Một PR được format bằng Prettier phiên bản khác CI, khiến nhiều dòng đổi dù không liên quan logic; bạn sẽ cố định formatter và kiểm tra nhất quán trên máy dev ra sao?
Một nhà phát triển tin rằng Prettier sẽ phát hiện lỗi logic trong điều kiện Boolean, nhưng CI chỉ kiểm tra format và bỏ sót lỗi; bạn sẽ kết hợp các lớp kiểm tra chất lượng thế nào?
Một bộ quy tắc lint áp dụng quá nghiêm lên test fixture và file build config, khiến team thêm comment tắt rule bừa bãi; bạn sẽ cấu hình ngoại lệ có kiểm soát thế nào?
Một ứng dụng dùng alias import của Vite nhưng ESLint báo module không tồn tại, còn runtime chạy bình thường; bạn sẽ đồng bộ resolver giữa editor, lint và bundler ra sao?
Một pipeline CI chỉ chạy ESLint trên tệp thay đổi, nhưng sửa cấu hình lint chung khiến lỗi ở các package không sửa bị bỏ sót; bạn sẽ điều chỉnh chiến lược chạy kiểm tra thế nào?
Một test phụ thuộc snapshot bị Prettier cập nhật hàng loạt sau khi nâng formatter, làm review khó phân biệt thay đổi thực; bạn sẽ tách migration định dạng khỏi sửa chức năng ra sao?
Một team dùng plugin ESLint kiểm tra import chưa sử dụng, nhưng bundler loại bỏ mã chết nên họ muốn bỏ toàn bộ cảnh báo; bạn sẽ phân biệt chất lượng source với tối ưu output thế nào?
Một dự án dùng Vite chạy dev rất nhanh nhưng bản production lỗi ở một dependency chỉ import động, khiến nhóm nghĩ dev server và build có cùng đường xử lý; bạn sẽ xác minh khác biệt thế nào?
Một ứng dụng sửa file component mà HMR cập nhật giao diện nhưng trạng thái form bị reset trong một số lần chỉnh sửa; bạn sẽ phân tích ranh giới chấp nhận module nóng ra sao?
Một dự án khai báo biến môi trường cho frontend và vô tình đưa API key bí mật vào bundle, khiến token xuất hiện trong DevTools; bạn sẽ rà quy tắc lộ biến tại build time thế nào?
Một nhóm có .env, .env.production và biến từ CI cùng tên nhưng kết quả build không như mong đợi; bạn sẽ xác định thứ tự ưu tiên và mode đang dùng trong Vite ra sao?
Một ứng dụng Vite được deploy dưới đường dẫn con thay vì gốc domain, khiến URL ảnh và chunk tải về trả 404; bạn sẽ kiểm tra base path và đường tham chiếu asset như thế nào?
Một team đặt tệp cấu hình bí mật trong thư mục public của dự án Vite, khiến file được sao chép nguyên vẹn vào artifact; bạn sẽ đánh giá cách phân loại asset công khai thế nào?
Một ứng dụng dùng import động để nạp trang báo cáo, nhưng sau deploy một chunk cũ không còn tồn tại với tab đang mở; bạn sẽ thiết kế tương thích giữa các phiên bản client ra sao?
Một monorepo có package nội bộ dùng symlink và Vite xử lý trùng instance thư viện trạng thái, khiến hook hoạt động bất thường; bạn sẽ rà dependency deduplication và resolve ra sao?
Một trang import một package CommonJS cũ và Vite dev xử lý được, nhưng bundle production báo lỗi export không tìm thấy; bạn sẽ điều tra bước chuyển đổi và interop như thế nào?
Một ứng dụng Vite sử dụng proxy dev để gọi API nhưng bản production bị CORS, vì team tưởng proxy được đóng gói vào frontend; bạn sẽ phân định cấu hình dev và hạ tầng thật ra sao?
Một cấu hình HMR qua reverse proxy chạy trên HTTPS chỉ cập nhật sau khi refresh, do WebSocket không bắt tay được; bạn sẽ kiểm tra các lớp proxy và thông tin kết nối ra sao?
Một thư viện được dùng trong dev server Vite nhưng thời gian khởi động tăng sau khi thêm dependency lớn; bạn sẽ đánh giá cách tối ưu dependency trong môi trường phát triển như thế nào?
Một cấu hình alias giúp import rút gọn nhưng plugin test và công cụ kiểm tra kiểu không nhận cùng đường dẫn; bạn sẽ thiết kế nguồn cấu hình module resolution như thế nào?
Một giao diện cần tải trước trang có khả năng được mở tiếp theo nhưng hiện prefetch tất cả chunk làm tốn dữ liệu di động; bạn sẽ lựa chọn chiến lược nạp theo hành vi thế nào?
Một dự án cần đóng gói thư viện với Vite nhưng bản output đang gộp luôn React của ứng dụng sử dụng, làm trùng runtime; bạn sẽ xác định external và peer dependency ra sao?
Một thành phần CSS module mang tên class khác sau build khiến test E2E dùng selector class cứng không ổn định; bạn sẽ thiết kế cách truy cập test và kiểm tra CSS output thế nào?
Một plugin Vite biến đổi module ảo nhưng thỉnh thoảng không invalidation khi file cấu hình thay đổi, khiến HMR hiển thị dữ liệu cũ; bạn sẽ truy vết vòng đời plugin thế nào?
Một trang có file SVG nhỏ được inlined thành data URL còn ảnh lớn được phát hành thành asset, khiến CSP của production chặn một phần ảnh; bạn sẽ rà chính sách asset như thế nào?
Một cấu hình sourcemap được bật cho production để dễ chẩn đoán nhưng file map công khai làm lộ đường dẫn source; bạn sẽ thiết kế lưu trữ và truy cập map thế nào?
Một dự án SSR dùng Vite chạy ổn trong browser nhưng lỗi khi code truy cập window từ phần khởi tạo module trên server; bạn sẽ phân định môi trường thực thi của module ra sao?
Một team đo tốc độ dev server rồi chọn bundler cho production mà không so kích thước và hiệu năng file đầu ra; bạn sẽ xây benchmark công bằng giữa dev, build và runtime thế nào?
Một thư viện Rollup chỉ xuất ESM nhưng sản phẩm Node cũ cần CommonJS, dẫn đến lỗi nạp package; bạn sẽ thiết kế các entrypoint và định dạng phát hành như thế nào?
Một gói có import chỉ phục vụ side effect nhưng Rollup loại khỏi output khiến bước đăng ký plugin không chạy; bạn sẽ phân tích tree shaking và hợp đồng side effect thế nào?
Một package dùng cùng utility ở nhiều route nhưng code splitting tạo trùng mã do đường import khác nhau; bạn sẽ rà graph module và cách chia chunk trong Rollup như thế nào?
Một thư viện muốn giữ React, lodash hoặc các peer dependency ngoài bundle, nhưng build lại đóng gói chúng vào output; bạn sẽ thiết kế danh sách external phù hợp ra sao?
Một nhóm xuất cả ESM, CommonJS và bản dùng trực tiếp trong trình duyệt, nhưng global name của thư viện bị thiếu ở bản UMD; bạn sẽ kiểm tra định dạng output và globals ra sao?
Một build Rollup gặp cảnh báo circular dependency sau khi tách module tiện ích, nhưng ứng dụng vẫn chạy; bạn sẽ đánh giá nguy cơ thứ tự khởi tạo và nhu cầu sửa kiến trúc thế nào?
Một gói build library có hàng trăm file output để người dùng tree shake, nhưng một plugin khác chờ single bundle và thất bại; bạn sẽ đánh giá preserveModules và hợp đồng phân phối ra sao?
Một bản build production minify làm lỗi khó định vị dù test source đạt, và sourcemap ghép sai sau nhiều bước transform; bạn sẽ truy vết map từ source đến output như thế nào?
Một ứng dụng webpack cấu hình loader như plugin và build không áp dụng biến đổi JSX, khiến cả nhóm không rõ hook nào xử lý module; bạn sẽ phân biệt loader và plugin thế nào?
Một pipeline webpack có nhiều loader cho CSS nhưng thứ tự áp dụng sai khiến output còn cú pháp chưa được biên dịch; bạn sẽ phân tích chuỗi biến đổi và thứ tự loader ra sao?
Một ứng dụng webpack đang dùng quy tắc tệp ảnh cũ và asset modules mới cùng lúc, khiến một ảnh được phát ra hai lần; bạn sẽ rà quy tắc match và loại resource như thế nào?
Một nhóm bật cache persistent webpack nhưng sửa phiên bản plugin build vẫn dùng output không như dự kiến; bạn sẽ kiểm tra điều kiện invalidation của cache thế nào?
Một ứng dụng có nhiều route nhưng webpack tạo một bundle JS rất lớn, làm first load chậm trên mạng yếu; bạn sẽ thiết kế dynamic import và splitChunks theo mục tiêu ra sao?
Một team cấu hình publicPath cứng theo domain staging, khiến bản production tải chunk từ sai miền; bạn sẽ thiết kế đường dẫn asset theo môi trường deploy như thế nào?
Một trang dùng webpack Module Federation tải remote từ đối tác, nhưng hai ứng dụng dùng phiên bản thư viện UI khác nhau và phát sinh state không nhất quán; bạn sẽ xem shared dependency ra sao?
Một phiên bản remote Module Federation thay API công khai trong lúc host còn cache manifest cũ, khiến chức năng chỉ lỗi trên một số tab; bạn sẽ thiết kế hợp đồng phiên bản thế nào?
Một dự án dùng webpack watch nhưng HMR không thay đổi module sau khi plugin tự ghi file, trong khi build sạch hoạt động; bạn sẽ theo dõi dependency và invalidation như thế nào?
Một nhóm muốn giảm thời gian webpack production build nên bỏ source map và mọi kiểm tra chất lượng, nhưng việc gỡ lỗi hồi quy trở nên khó; bạn sẽ cân bằng tốc độ và khả năng chẩn đoán ra sao?
Một bundle tạo tên file chỉ theo thứ tự build, khiến deploy nhỏ làm mọi asset đổi tên và cache CDN bị mất hiệu quả; bạn sẽ đánh giá content hash và cách tách runtime như thế nào?
Một ứng dụng webpack build cho browser nhưng vô tình import module chỉ có trên Node, khiến runtime báo không tìm thấy API; bạn sẽ xác định target và cách xử lý phụ thuộc theo nền tảng thế nào?
Một đội dùng webpack cùng nhiều plugin minify và nén nhưng tổng kích thước chuyển mạng gần như không giảm; bạn sẽ tách đánh giá size bundle, gzip/brotli và cache ra sao?
Một tool cần biên dịch TypeScript rất nhanh bằng esbuild nhưng CI không phát hiện lỗi kiểu cho đến lúc chạy, khiến nhóm tưởng esbuild là type checker; bạn sẽ phân chia pipeline thế nào?
Một ứng dụng dùng esbuild để bundle thư viện Node nhưng gặp lỗi với package dùng dynamic require theo runtime, dù source không lỗi; bạn sẽ phân tích giới hạn static analysis như thế nào?
Một nhóm dùng esbuild target một trình duyệt cũ nhưng kết quả vẫn chứa API web chưa được hỗ trợ, làm runtime lỗi; bạn sẽ phân biệt transform cú pháp và polyfill thế nào?
Một ứng dụng đổi từ Babel sang SWC để tăng tốc và một số plugin transform tùy biến không còn hoạt động, khiến output khác; bạn sẽ lập ma trận tương thích các phép biến đổi ra sao?
Một dự án dùng Babel preset-env nhưng bundle vẫn chứa cú pháp mới trên thiết bị cũ, vì targets cấu hình khác với browserslist; bạn sẽ xác minh tập trình duyệt mục tiêu thế nào?
Một ứng dụng cần polyfill API mà browser cũ không có, nhưng Babel đã chuyển cú pháp thành công và team tưởng đã đủ; bạn sẽ lựa chọn và kiểm tra cơ chế polyfill ra sao?
Một bước Babel transform tùy biến phụ thuộc thứ tự plugin và làm kết quả JSX không như kỳ vọng khi chuyển sang preset mới; bạn sẽ xác minh thứ tự biến đổi và test đầu ra thế nào?
Một bộ biên dịch SWC xử lý JSX nhanh hơn Babel nhưng sourcemap lại trỏ sai vị trí sau khi qua bundler, khiến production khó debug; bạn sẽ kiểm tra chuỗi map thế nào?
Một thư viện biên dịch cùng source ra ESM và CommonJS, nhưng Babel/SWC biến đổi import khác mong muốn khi bundler chạy tiếp; bạn sẽ phân định các bước transform và bundle ra sao?
Một nhóm dùng esbuild minify cho package công khai nhưng bản minify làm đổi tên class mà người dùng dựa vào lúc reflection; bạn sẽ đánh giá ràng buộc runtime và cấu hình giữ tên thế nào?
Một gói có mã node:fs được đưa qua pipeline transform browser và team tin rằng mọi API Node đều được tự động thay thế; bạn sẽ thiết kế kiểm tra môi trường và dependency ra sao?
Một đội so sánh esbuild, SWC và Babel chỉ dựa vào tốc độ biên dịch một file đơn lẻ, rồi quyết định toolchain toàn dự án; bạn sẽ xác định những tiêu chí chất lượng cần đo thêm thế nào?
Một dự án chuyển Jest sang Vitest nhưng test dùng giả lập module theo cách cũ và chạy sai thứ tự import, khiến mock không được áp dụng; bạn sẽ đánh giá semantics mocking thế nào?
Một bộ unit test chạy trong jsdom thành công nhưng browser thật báo lỗi layout, do test giả định DOM giả lập có cơ chế vẽ đầy đủ; bạn sẽ chọn môi trường kiểm thử phù hợp ra sao?
Một service xử lý utility Node được test bằng Vitest trong môi trường DOM, khiến các global browser vô tình che lỗi dependency server; bạn sẽ chọn môi trường chạy cho từng package thế nào?
Một nhóm dùng Jest với ESM package mới nhưng cấu hình transform và import vẫn theo CommonJS, khiến test lỗi trước khi chạy; bạn sẽ kiểm tra đường xử lý module thế nào?
Một unit test gọi API rồi dùng setTimeout cố định chờ response, khiến CI chậm hoặc flaky khi tải tăng; bạn sẽ thiết kế điểm đồng bộ và điều kiện chờ xác định ra sao?
Một test dùng fake timers để kiểm tra debounce nhưng Promise microtask còn pending, khiến assert sai dù đồng hồ đã tiến đủ thời gian; bạn sẽ kiểm tra các hàng đợi tác vụ thế nào?
Một test thay Date hoặc timer toàn cục nhưng không khôi phục sau mỗi lần chạy, làm suite kế tiếp phụ thuộc thứ tự; bạn sẽ tổ chức teardown và cô lập trạng thái thế nào?
Một bộ test import module chứa singleton cache rồi thay dữ liệu, khiến một test chạy đơn lẻ đạt nhưng chạy cả suite thất bại; bạn sẽ thiết kế reset module hoặc dependency injection ra sao?
Một nhóm dùng snapshot cho component có mã định danh sinh ngẫu nhiên, khiến mỗi PR lại cập nhật hàng trăm dòng snapshot mà ít giá trị; bạn sẽ xác định phạm vi snapshot ổn định thế nào?
Một ứng dụng có test coverage rất cao nhưng lỗi thực tế nằm ở tích hợp giữa router, fetch và session cookie; bạn sẽ xây phân tầng unit, integration và browser E2E ra sao?
Một test mock Fetch chỉ trả status 200 cho mọi request nên không phát hiện việc xử lý 204 và 429 sai ở runtime; bạn sẽ thiết kế dữ liệu phản hồi kiểm thử như thế nào?
Một nhóm dùng vi.mock trong Vitest để thay dependency nhưng sau khi đổi alias của Vite, module thật vẫn được nạp; bạn sẽ truy vết định danh module khi mock ra sao?
Một suite Jest/Vitest chạy song song nhiều worker và cùng ghi một file fixture tạm cố định, khiến lỗi chỉ xảy ra ở CI; bạn sẽ cách ly tài nguyên từng test như thế nào?
Một bài test theo dõi callback bằng spy nhưng quên restore, khiến test sau đọc nhầm call count của test trước; bạn sẽ tổ chức setup và cleanup của mock thế nào?
Một monorepo có cả test Node và test browser, nhưng lệnh test ở root chỉ phát hiện một loại file do cấu hình glob; bạn sẽ thiết kế test project theo package như thế nào?
Một team chạy Vitest watch trên CI và job không kết thúc dù mọi assertion đều đạt, khiến pipeline bị treo; bạn sẽ phân biệt chế độ tương tác và chạy một lần như thế nào?
Một dự án dùng Jest và Vitest đồng thời trong giai đoạn chuyển đổi, nhưng cùng file test được chạy hai lần và coverage bị tính sai; bạn sẽ phân tách phạm vi runner thế nào?
Một lỗi chỉ xuất hiện trên hệ điều hành Windows nhưng test của CI luôn chạy Linux, khiến package phát hành liên tục hồi quy; bạn sẽ thiết kế ma trận test theo Node, OS và kiến trúc ra sao?
Một bài test build package ESM ở local chạy đúng nhưng người dùng CommonJS nhận ERR_REQUIRE_ESM, do pipeline chỉ thử import một đường; bạn sẽ xác định các bài smoke test đóng gói thế nào?
Một thư viện công bố exports map nhiều điều kiện import và require, nhưng bundler của client chọn entrypoint khác Node, gây logic hoặc side effect khác; bạn sẽ kiểm tra conditional exports ra sao?
Một package đặt type module rồi file cấu hình Node cũ vẫn dùng require, khiến lệnh build thất bại trước khi chạy; bạn sẽ thiết kế ranh giới giữa ESM và CommonJS thế nào?
Một thư viện phát hành đồng thời ESM và CJS nhưng singleton trạng thái bị nhân đôi khi ứng dụng nạp cả hai đường; bạn sẽ phân tích rủi ro dual-package và cách tránh thế nào?
Một thư viện đánh dấu sideEffects: false cho toàn package, nhưng một module import CSS và đăng ký custom element bị bundler loại đi; bạn sẽ rà tính chính xác của metadata ra sao?
Một gói import JSON hoặc asset theo cú pháp riêng của bundler rồi phát hành như thư viện dùng trực tiếp trong Node, khiến khách hàng lỗi; bạn sẽ kiểm tra khả năng chạy độc lập với bundler thế nào?
Một package đăng ký trường types đúng nhưng file khai báo không khớp conditional exports của Node và browser, làm editor suy luận kiểu sai; bạn sẽ đồng bộ gói kiểu và runtime thế nào?
Một đội chỉ test source trong monorepo, còn npm pack lại thiếu một số file build vì trường files trong package.json quá hẹp; bạn sẽ kiểm tra nội dung tarball như thế nào?
Một gói build thư viện trong CI nhưng publish lại từ thư mục workspace gốc, khiến registry nhận source thay vì output đã kiểm thử; bạn sẽ tổ chức provenance của artifact ra sao?
Một pipeline lưu npm token vào biến môi trường nhưng chạy test từ pull request không tin cậy cùng quyền publish, gây rủi ro lộ bí mật; bạn sẽ thiết kế phân quyền workflow thế nào?
Một dự án cache node_modules qua nhiều phiên bản Node và nhiều hệ điều hành, khiến native dependency lỗi ngẫu nhiên; bạn sẽ thiết kế khóa cache an toàn ra sao?
Một pipeline pin dependency bằng lockfile nhưng action CI dùng tag trôi và toolchain Node tự động nâng, khiến build vẫn không tái lập; bạn sẽ cố định các đầu vào nào ra sao?
Một nhóm muốn kiểm tra tính toàn vẹn của package được publish, nhưng pipeline chỉ tin kết quả test ở source tree; bạn sẽ xác minh bằng cách cài tarball trong dự án sạch thế nào?
Một bản phát hành library đổi từ bản vá lên major nhưng team vẫn dùng cùng quy trình publish và changelog không báo breaking change; bạn sẽ thiết kế gate semver thế nào?
Một nhóm muốn công bố package kèm bằng chứng nguồn gốc build, nhưng artifact được đóng gói lại bằng tay sau CI; bạn sẽ tổ chức chuỗi artifact và xác thực provenance như thế nào?
Một ứng dụng browser được build bằng Vite nhưng CI không kiểm tra kích thước bundle và bất ngờ tăng gấp đôi khi thêm thư viện biểu đồ; bạn sẽ xây performance budget ra sao?
Một nhóm chỉ so kích thước file JS thô, dù người dùng tải qua nén Brotli và mạng di động, nên đánh giá sai lợi ích code splitting; bạn sẽ tổ chức phép đo bundle size thế nào?
Một bản deploy xóa hết asset cũ ngay khi release mới lên CDN, khiến người dùng đang mở tab lâu ngày gặp lỗi tải chunk; bạn sẽ thiết kế chính sách giữ phiên bản tài nguyên ra sao?
Một dự án build thành công nhưng không có kiểm tra license và package transitive mới chứa điều khoản không phù hợp quy định nội bộ; bạn sẽ đưa kiểm soát compliance vào CI thế nào?
Một plugin Babel hoặc webpack không còn được bảo trì nhưng vẫn chạy trong build cũ, khiến lỗ hổng chuỗi cung ứng không được xử lý; bạn sẽ đánh giá chiến lược thay thế và giảm rủi ro ra sao?
Một repo muốn cập nhật phụ thuộc tự động theo tuần nhưng PR nâng phiên bản tạo hàng nghìn thay đổi lockfile và vượt khả năng review; bạn sẽ tổ chức nhóm cập nhật và kiểm thử ra sao?
Một bản phát hành npm đã bị lỗi nhưng team muốn sửa bằng cách ghi đè cùng version đã publish, khiến downstream không thể nhận bản mới như kỳ vọng; bạn sẽ xây quy trình khắc phục ra sao?
Một pipeline release phát hành thành công package nhưng tag Git được tạo sau đó và trỏ vào commit khác, khiến điều tra provenance khó khăn; bạn sẽ đảm bảo đồng nhất giữa tag và tarball thế nào?