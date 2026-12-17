Một nhóm khởi tạo kho Rust mới bằng cargo init nhưng muốn vừa có thư viện tái sử dụng vừa có CLI, khiến mọi logic đang nằm trong main.rs; bạn sẽ tổ chức package, library target và binary target như thế nào?
Một crate có hai công cụ dòng lệnh trong cùng package nhưng CI chỉ tạo ra một binary khi chạy cargo build; bạn sẽ xác định cấu trúc src/bin và cấu hình target nào để xây dựng đúng sản phẩm?
Một developer đặt unit test trong src/main.rs rồi muốn các integration test dùng lại hàm xử lý chính, nhưng không thể import binary crate như library; bạn sẽ điều chỉnh ranh giới mã nguồn ra sao?
Một package muốn có nhiều ví dụ chạy được cho người dùng nhưng lại đưa các file ví dụ vào src/bin, khiến artifact phát hành bị lẫn; bạn sẽ dùng examples của Cargo và xác định phạm vi build thế nào?
Một repository có package tên dùng dấu gạch ngang nhưng module Rust lại được import bằng dấu gạch dưới, khiến nhân viên mới bối rối; bạn sẽ giải thích sự khác biệt giữa package name và crate name ra sao?
Một ứng dụng muốn đặt lệnh thường dùng như test, lint và report trong các Cargo alias, nhưng mỗi máy có cấu hình khác nhau; bạn sẽ thiết kế nguồn cấu hình chung và thứ tự ưu tiên như thế nào?
Một thư viện có Cargo.toml với thông tin edition, version và rust-version nhưng pipeline chỉ pin compiler mới nhất, khiến người dùng cũ gặp lỗi; bạn sẽ tổ chức kiểm tra metadata và MSRV ra sao?
Một nhóm dự định đổi edition Rust của crate để sử dụng cú pháp mới, nhưng lo client phải đổi edition theo để tiếp tục import; bạn sẽ phân tích ranh giới tương thích giữa các crate thế nào?
Một repository có nhiều module con được quản lý riêng, nhưng chạy cargo test từ root lại không tìm thấy manifest phù hợp; bạn sẽ xác định cấu trúc package và vị trí workspace manifest ra sao?
Một crate có file build.rs ở root nhưng đội ngũ cho rằng đây là binary người dùng có thể chạy trực tiếp, gây nhầm bước build; bạn sẽ phân biệt build script, build target và runtime như thế nào?
Một thư viện Rust cần tải thêm file dữ liệu tại runtime, nhưng cargo package bỏ qua vì file nằm ngoài phạm vi package; bạn sẽ xác định nội dung đóng gói và đường dẫn tài nguyên ra sao?
Một ứng dụng dùng env! để đọc biến cấu hình ở thời gian biên dịch, nhưng CI không đặt biến đó và build lỗi dù runtime sẽ có; bạn sẽ phân biệt biến tại compile time với runtime như thế nào?
Một crate phụ thuộc vào feature nightly thông qua cú pháp không ổn định và cargo build trên stable thất bại, trong khi máy tác giả chạy đúng; bạn sẽ kiểm tra chính sách toolchain của dự án ra sao?
Một nhóm lưu toàn bộ source generated trong thư mục target rồi commit vào Git, khiến diff rất lớn và build không tái lập; bạn sẽ xác định vai trò target directory và các artifact nên theo dõi như thế nào?
Một CLI dùng cargo run nhưng quên truyền tham số sau dấu phân tách nên flag bị Cargo hiểu là tùy chọn của chính nó; bạn sẽ thiết kế hướng dẫn chạy và test CLI như thế nào?
Một thư viện khai báo phiên bản dependency bằng khoảng semver và gặp thay đổi hành vi sau khi giải graph mới trên máy khác; bạn sẽ kiểm tra ràng buộc trong Cargo.toml và Cargo.lock ra sao?
Một nhóm commit Cargo.lock của binary nhưng đồng nghiệp cho rằng lockfile không có giá trị vì Cargo.toml đã ghi version; bạn sẽ giải thích vai trò khóa phụ thuộc trong quy trình tái lập như thế nào?
Một crate thư viện được publish kèm Cargo.lock trong repository nhưng người dùng downstream vẫn resolve dependency theo graph của họ; bạn sẽ phân biệt lockfile của thư viện và ứng dụng ra sao?
Một package định pin mọi dependency bằng version chính xác để tránh thay đổi, nhưng nhóm khó nhận được bản vá và tương thích với hệ sinh thái; bạn sẽ đánh giá trade-off của exact requirement thế nào?
Một crate phụ thuộc vào package có tên khác với tên import mong muốn, khiến code dùng alias không compile khi thiếu khai báo package trong dependency; bạn sẽ tổ chức đổi tên dependency ra sao?
Một dự án dùng dependency git theo branch đang di chuyển, làm hai build ở thời điểm khác nhau có thể sử dụng revision khác khi cập nhật lockfile; bạn sẽ kiểm tra nguồn và commit nào được chọn như thế nào?
Một thư viện dùng dependency path tới thư mục trên laptop của tác giả, khiến người dùng tải crate từ registry không xây dựng được; bạn sẽ thiết kế cấu hình path và nguồn public thay thế ra sao?
Một nhóm muốn thử bản sửa dependency trong fork mà không thay đổi mã import ở từng crate con, nhưng sửa phiên bản trong nhiều manifest gây xung đột; bạn sẽ dùng cơ chế patch của Cargo như thế nào?
Một repo dùng patch.crates-io để thay dependency bằng bản local, nhưng CI vẫn build phiên bản registry do lockfile hoặc feature khác; bạn sẽ kiểm tra graph dependency hiệu lực bằng công cụ gì như thế nào?
Một ứng dụng chứa hai phiên bản của cùng crate lớn và binary phình to, dù Cargo đã build thành công; bạn sẽ dùng cargo tree để tìm nguyên nhân phiên bản phân kỳ và lựa chọn hợp nhất ra sao?
Một API trả kiểu dữ liệu của dependency nhưng crate chỉ khai báo dependency nội bộ và sau lần nâng version gây vỡ source downstream; bạn sẽ đánh giá việc lộ kiểu dependency trong public API ra sao?
Một dự án có dependency tùy chọn chỉ dùng trong plugin, nhưng sau khi thêm dependency đó vào Cargo.toml thì build mặc định thay đổi ngoài ý muốn; bạn sẽ thiết kế optional dependency và feature như thế nào?
Một crate sử dụng dependency riêng cho test và benchmark, nhưng vô tình để trong dependencies làm bản phát hành kéo theo gói không cần thiết; bạn sẽ phân biệt dev-dependencies và dependencies ra sao?
Một build script dùng crate phân tích metadata nhưng package đặt nó trong dependency runtime, dẫn tới phân phối thừa; bạn sẽ sử dụng build-dependencies và đánh giá phân tách host thế nào?
Một nhóm thêm dependency có native binding và gặp lỗi linker trên Windows dù bước biên dịch Rust qua, khiến họ gán lỗi cho Rust compiler; bạn sẽ xác định nguồn thư viện native và cách kiểm tra ra sao?
Một package dùng dependency theo target-specific section nhưng CI chỉ thử Linux, khiến build Windows không thấy dependency phù hợp; bạn sẽ kiểm tra biểu thức cfg và ma trận target ra sao?
Một thư viện dùng phiên bản dependency có yanked release trong Cargo.lock cũ, còn cài đặt mới không chọn phiên bản đó; bạn sẽ đánh giá khả năng tái lập và kế hoạch nâng cấp như thế nào?
Một job CI phải chạy không có mạng nhưng Cargo muốn tải crate chưa có trong cache, khiến lệnh --offline thất bại; bạn sẽ chuẩn bị dependency cache và thử chế độ offline ra sao?
Một hệ thống muốn cấm Cargo tự thay Cargo.lock trong CI, nhưng build hiện cập nhật lockfile âm thầm và vượt qua kiểm thử; bạn sẽ sử dụng --locked và xác nhận tính tái lập như thế nào?
Một bản phát hành cần bảo đảm cả lockfile lẫn truy cập mạng không thay đổi kết quả, nhưng nhóm đang dùng --offline một cách tùy tiện; bạn sẽ phân biệt --offline, --locked và --frozen ra sao?
Một tổ chức dùng alternate registry cho crate nội bộ nhưng package công khai vô tình phụ thuộc vào registry private, khiến downstream không cài được; bạn sẽ kiểm tra nguồn dependency và chính sách publish ra sao?
Một máy phát triển dùng Cargo credentials riêng, nhưng đồng nghiệp đã commit token vào .cargo/config.toml để tiện publish; bạn sẽ tổ chức lưu secret và quyền truy cập registry thế nào?
Một thư viện có nhiều bản dependency gián tiếp nên việc rà lỗ hổng chỉ dựa vào những dòng dependencies trực tiếp bỏ sót rủi ro; bạn sẽ kết hợp cargo tree và công cụ kiểm toán bên ngoài ra sao?
Một nhóm muốn vendor toàn bộ dependency cho bản build trong mạng kín, nhưng chỉ sao chép source crate mà không bổ sung cấu hình source replacement; bạn sẽ tổ chức cargo vendor và kiểm tra như thế nào?
Một ứng dụng dùng cargo update không giới hạn và vô tình nâng dependency lên bản có API không tương thích với MSRV, dù Cargo.toml không đổi; bạn sẽ kiểm soát nâng version và kiểm thử ra sao?
Một tổ chức có nhiều gói phụ thuộc chung và muốn biết dependency nào được kéo vào bởi nhiều nhánh, nhưng grep Cargo.toml không thấy đường dẫn gián tiếp; bạn sẽ khai thác đồ thị Cargo thế nào?
Một workspace 20 crate có chung repo nhưng mỗi crate sao chép version và license, khiến metadata lệch giữa các lần phát hành; bạn sẽ thiết kế kế thừa package metadata từ workspace ra sao?
Một workspace khai báo members quá rộng và vô tình kéo cả thư mục thử nghiệm vào mọi lần cargo test --workspace; bạn sẽ phân tích glob members, exclude và default-members như thế nào?
Một kho chứa virtual manifest ở root và một crate con phải dùng phiên bản dependency từ workspace, nhưng khai báo kế thừa chưa đúng khiến Cargo báo lỗi; bạn sẽ tổ chức dependencies.workspace ra sao?
Một nhóm chạy cargo build từ root và ngạc nhiên vì chỉ vài package được build thay vì tất cả, mặc dù các crate đều nằm trong members; bạn sẽ giải thích lựa chọn default members như thế nào?
Một lệnh cargo test -p parser chạy đạt nhưng cargo test --workspace thất bại vì một crate hỗ trợ có feature khác, khiến nhóm nghĩ test runner sai; bạn sẽ xác định graph và phạm vi package ra sao?
Một workspace có các crate Rust edition khác nhau, nhưng một số dependency chia sẻ feature theo cách khó dự đoán; bạn sẽ xem resolver trong workspace và mối quan hệ edition như thế nào?
Một monorepo dùng resolver version cũ và nhận thấy feature của build-dependency ảnh hưởng dependency runtime không mong muốn; bạn sẽ kiểm tra cách hợp nhất feature giữa các dependency như thế nào?
Một dự án có crate dùng phiên bản Rust mới nhưng workspace vẫn hỗ trợ MSRV cũ, khiến việc thêm một dependency mới làm build cũ thất bại; bạn sẽ thiết kế CI theo từng package như thế nào?
Một workspace định tách crate utility thành package publish độc lập nhưng đường import chỉ hoạt động với path dependency trong repo; bạn sẽ kiểm tra tarball độc lập và metadata nào ra sao?
Một nhóm muốn chỉ kiểm thử các crate thay đổi trên CI, nhưng sửa một crate nền làm các crate phụ thuộc không chạy test và phát sinh hồi quy; bạn sẽ lập kế hoạch theo dependency graph thế nào?
Một repository có một crate ví dụ không được publish và một crate thư viện công khai, nhưng lệnh publish hàng loạt cố công bố cả hai; bạn sẽ kiểm tra publish = false và whitelist như thế nào?
Một workspace dùng build script để tạo mã nguồn chia sẻ giữa nhiều crate, nhưng chạy song song làm hai script cùng ghi vào một file cố định; bạn sẽ cô lập OUT_DIR và phụ thuộc giữa các bước ra sao?
Một nhóm muốn một lần chạy cargo fmt định dạng mọi crate trong workspace, nhưng cấu hình format của vài package bị lệch; bạn sẽ thiết kế chính sách rustfmt và kiểm tra CI như thế nào?
Một workspace dùng các nhóm profile build khác nhau cho thư viện nền và executable, nhưng developer sửa profile trong manifest con không có hiệu lực; bạn sẽ xác định vị trí profile được áp dụng thế nào?
Một ứng dụng có nhiều package trong workspace và muốn dùng chung alias cho clippy/test/doc, nhưng alias ở máy developer khác cấu hình CI; bạn sẽ quản lý .cargo/config.toml nào như thế nào?
Một dự án thử một số feature trong một crate nhưng package thứ hai phụ thuộc cùng crate với feature khác, khiến kết quả build thay đổi; bạn sẽ giải thích tính cộng dồn của feature như thế nào?
Một package có feature mặc định bật backend native nên build trong container không có thư viện hệ thống thất bại; bạn sẽ thiết kế default-features và bản build tối thiểu như thế nào?
Một thư viện có feature A và B đáng lẽ loại trừ nhau, nhưng Cargo kích hoạt cả hai khi hai dependency khác nhau yêu cầu mỗi feature; bạn sẽ thiết kế kiểm tra xung đột ra sao?
Một crate có feature mở thêm một public API, nhưng CI chỉ chạy cargo test mặc định nên không thấy API hỏng khi bật feature đó; bạn sẽ xây ma trận cấu hình nào để phát hiện lỗi ra sao?
Một nhóm dùng cargo test --all-features rồi kết luận package ổn trong mọi tình huống, dù hai feature chỉ hợp lệ riêng lẻ; bạn sẽ thiết kế kiểm thử tổ hợp feature có ý nghĩa như thế nào?
Một dependency chỉ cần feature serde khi ghi JSON, nhưng crate kích hoạt feature qua một nhánh dependency khác và binary tăng kích thước; bạn sẽ truy vết feature bằng cargo tree như thế nào?
Một thư viện muốn giấu dependency tùy chọn sau tên feature riêng, nhưng feature tự động sinh từ optional dependency làm lộ chi tiết kỹ thuật; bạn sẽ dùng cơ chế dep: để tổ chức ra sao?
Một workspace có cùng một dependency được khai báo trong nhiều package và nhóm muốn mỗi package tự tắt feature đã bật ở package khác; bạn sẽ phân tích phạm vi feature unification như thế nào?
Một tính năng mới chỉ hỗ trợ Windows nhưng feature được bật trên mọi OS, khiến import API Windows không được cfg đúng và build Linux lỗi; bạn sẽ phối hợp cfg target và feature như thế nào?
Một package định đổi default feature khi nâng minor version và nhiều người dùng build lại thấy hành vi runtime khác, dù không đổi mã; bạn sẽ đánh giá tác động tương thích của feature mặc định ra sao?
Một plugin backend tùy chọn muốn chọn provider tại runtime, nhưng crate đang dùng cfg(feature) để loại mã ngay khi compile; bạn sẽ phân biệt chọn tính năng lúc build và lúc chạy thế nào?
Một thư viện dùng feature để thay đổi kiểu trả về của phương thức public, khiến client compile thành công với default nhưng hỏng khi tắt feature; bạn sẽ thiết kế hợp đồng API qua các cấu hình ra sao?
Một crate có optional dependencies tạo chu trình trong graph feature sau refactor, khiến Cargo báo lỗi khó đọc; bạn sẽ xây cách kiểm tra mô hình phụ thuộc trước khi thay đổi như thế nào?
Một đội muốn giảm thời gian build release, nhưng chỉ biết sửa opt-level mà không đo thời gian và size output; bạn sẽ thiết kế benchmark cho các profile Cargo như thế nào?
Một ứng dụng được build ở profile dev rồi gửi cho khách hàng, khiến performance khác xa kết quả benchmark trên profile release; bạn sẽ phân biệt cấu hình tối ưu hóa của các profile ra sao?
Một binary production có kích thước lớn và nhóm muốn bật LTO cùng strip debug info, nhưng cần giữ khả năng phân tích crash; bạn sẽ đánh giá trade-off và cách phát hành symbol thế nào?
Một crate xử lý hàng triệu bản ghi muốn thay codegen-units để cải thiện runtime, nhưng tổng thời gian build tăng mạnh; bạn sẽ xây phép đo để chọn cấu hình release như thế nào?
Một service muốn thu nhỏ binary bằng panic = abort, nhưng một đoạn code đang dựa vào cơ chế unwind để phục hồi; bạn sẽ đánh giá hợp đồng panic và ảnh hưởng tới ứng dụng ra sao?
Một thư viện muốn dùng tùy chỉnh RUSTFLAGS trong CI nhưng developer chạy local lại ra binary khác, khiến lỗi khó tái hiện; bạn sẽ ghi nhận compile flags và điều kiện build như thế nào?
Một ứng dụng gọi thư viện C trong build.rs để tạo binding, nhưng máy CI không có compiler native và bước Rust compile chưa bắt đầu đã lỗi; bạn sẽ xác định phụ thuộc host toolchain ra sao?
Một build script đọc file schema để sinh mã, nhưng thay file không kích hoạt Cargo chạy lại script, khiến output bị cũ; bạn sẽ sử dụng rerun-if-changed và xác minh dependency ra sao?
Một build script in dòng không đúng định dạng chỉ thị cargo: khiến biến môi trường build không được truyền như dự kiến; bạn sẽ kiểm tra output protocol của build script thế nào?
Một crate sinh mã vào thư mục source ở bước build, làm hai build song song ghi đè và Git luôn dirty; bạn sẽ tổ chức file sinh trong OUT_DIR và quản lý tái lập ra sao?
Một gói dùng proc-macro xây ở host nhưng mã thư viện cần chạy trên target khác, khiến nhóm cố liên kết binary proc-macro cho target đích; bạn sẽ phân biệt host và target compilation như thế nào?
Một chương trình build trên laptop x64 và muốn cross-compile cho aarch64 Linux, nhưng cargo build --target đã chạy xong Rust code rồi linker thất bại; bạn sẽ kiểm tra target toolchain và linker nào?
Một ứng dụng phụ thuộc vào OpenSSL hệ thống, nhưng cross-compile sang kiến trúc khác liên kết nhầm thư viện native của host; bạn sẽ xác định pkg-config, sysroot và target dependencies ra sao?
Một container build binary Rust tĩnh để chạy trong image rất nhỏ, nhưng target musl và các native dependency làm kết quả khác với mong đợi; bạn sẽ đánh giá link strategy và khả năng chạy ra sao?
Một dự án dùng module cfg(windows) nhưng CI chỉ compile Linux, khiến syntax lỗi ở nhánh Windows không được phát hiện; bạn sẽ tổ chức cargo check theo target trên runner phù hợp thế nào?
Một nhóm muốn chạy cargo check trước cargo build để tiết kiệm thời gian, nhưng cho rằng check đảm bảo cả liên kết native đều thành công; bạn sẽ giải thích phạm vi kiểm tra của cargo check ra sao?
Một workspace có hàng trăm dependencies và thời gian rebuild kéo dài dù chỉ đổi một comment, khiến developer nghi ngờ incremental compilation; bạn sẽ đo cache và điều kiện invalidation thế nào?
Một gói công khai chứa file lớn không cần thiết làm thời gian tải qua registry chậm, dù build chỉ dùng vài source file; bạn sẽ kiểm tra nội dung bằng cargo package --list thế nào?
Một ứng dụng muốn tái lập build của một commit cũ nhưng máy chỉ cài compiler mới, khiến kết quả tối ưu hóa khác; bạn sẽ quản lý rust-toolchain.toml và công cụ nào như thế nào?
Một crate sử dụng bản nightly mới nhất để chạy build nhưng nhóm muốn có CI stable cho public release, khiến các flags thử nghiệm đi vào bản phát hành; bạn sẽ thiết kế chính sách toolchain như thế nào?
Một đội tạo file target/.../release để gửi khách, nhưng bản build thực hiện không có --release và lấy nhầm artifact cũ; bạn sẽ kiểm chứng đường build và metadata phiên bản ra sao?
Một test viết trong module nguồn dùng #[cfg(test)] và truy cập được chi tiết private, nhưng integration test trong tests/ không thể đọc chúng; bạn sẽ xác định phạm vi visibility và test ra sao?
Một integration test cần dùng public API của crate cùng một dữ liệu mẫu trong tests/, nhưng tác giả nghĩ test có thể truy cập mọi function private; bạn sẽ thiết kế điểm quan sát và fixture như thế nào?
Một crate có binary target nhưng test integration cần thực thi CLI thực tế với arguments, exit code và stdout; bạn sẽ tổ chức kiểm thử executable và tránh phụ thuộc đường dẫn build thế nào?
Một nhóm muốn dùng test trả Result để truyền lỗi thay vì panic, nhưng chỉ kiểm tra rằng process thoát 0 chứ không kiểm chứng dữ liệu; bạn sẽ thiết kế assertion có giá trị như thế nào?
Một bộ test dùng #[should_panic] cho một parser và vô tình chấp nhận panic từ lỗi không liên quan, khiến test báo xanh sai; bạn sẽ thiết kế kiểm tra loại panic và đường lỗi đúng ra sao?
Một số test truy cập API thật của đối tác nên developer muốn bỏ qua trong cargo test thường ngày nhưng CI nightly vẫn chạy; bạn sẽ tổ chức ignored tests và cấu hình môi trường như thế nào?
Một test trong Rust phụ thuộc vào thứ tự của HashMap, nên chạy đúng trên một máy nhưng fail khi seed thay đổi; bạn sẽ viết assertion theo đặc tính dữ liệu nào như thế nào?
Một suite chạy test song song dùng chung file tạm có tên cố định, khiến bản build CI thường xuyên thất bại ngẫu nhiên; bạn sẽ thiết kế phân tách dữ liệu và quản lý tài nguyên như thế nào?
Một chương trình test tạo dữ liệu thử trong thư mục hiện tại rồi không dọn dẹp khi panic, khiến lần chạy sau thất bại; bạn sẽ chọn fixture RAII hoặc thư mục tạm ra sao?
Một thư viện có test sử dụng biến môi trường process-global và chạy đồng thời, khiến test ảnh hưởng lẫn nhau; bạn sẽ đánh giá giới hạn của env và chính sách isolation thế nào?
Một nhóm chạy cargo test với filter tên nhưng nghĩ nó vẫn chạy toàn bộ suite, nên PR bỏ sót một số module; bạn sẽ xác nhận phạm vi test bằng báo cáo và cú pháp nào như thế nào?
Một test in thông tin gỡ lỗi nhưng Cargo mặc định giữ output khi test thành công, khiến developer tưởng phần log chưa chạy; bạn sẽ hướng dẫn xem output mà không làm nhiễu CI ra sao?
Một đợt kiểm thử bị treo do deadlock và pipeline không bao giờ kết thúc, dù từng test riêng lẻ nhanh; bạn sẽ thiết kế timeout ngoài process và chiến lược cô lập lỗi ra sao?
Một thư viện async dùng runtime ngoài cho các test bất đồng bộ, nhưng đội ngũ giả định #[test] tự hiểu async fn ở mọi cấu hình; bạn sẽ thiết kế runner và feature phụ thuộc như thế nào?
Một project có function trả iterator phức tạp và muốn bảo đảm các lỗi compile do dùng sai lifetime không bị tái xuất hiện; bạn sẽ thiết kế kiểm thử compile-fail bằng công cụ phù hợp ra sao?
Một tác giả dùng doctest cho ví dụ public API nhưng code snippet phụ thuộc file chỉ có trong repository, khiến người dùng chạy tài liệu độc lập thất bại; bạn sẽ thiết kế ví dụ tài liệu ra sao?
Một crate muốn kiểm tra logic với nhiều dữ liệu ngẫu nhiên và các invariant, nhưng test thông thường chỉ có ba fixture cố định; bạn sẽ áp dụng property-based testing và tái hiện seed như thế nào?
Một parser xử lý đầu vào không tin cậy và nhóm muốn chạy fuzzing liên tục, nhưng cargo test mặc định không cung cấp fuzz engine đầy đủ; bạn sẽ tích hợp công cụ fuzz và corpus thế nào?
Một fuzz campaign tìm được input gây panic nhưng khi sửa code nhóm xóa ngay file gây lỗi, khiến khả năng hồi quy bị mất; bạn sẽ thiết kế lưu corpus và regression tests như thế nào?
Một dự án muốn so benchmark release theo commit nhưng viết #[bench] trên stable và bị compiler từ chối, khiến cả pipeline dừng; bạn sẽ chọn công cụ benchmark phù hợp như thế nào?
Một benchmark giải mã dữ liệu tạo fixture ngay trong vòng đo, khiến số liệu phản ánh cả cấp phát và setup thay vì thuật toán; bạn sẽ xác định phần đo và sử dụng black_box ra sao?
Một nhóm so benchmark ở hai máy CI khác cấu hình CPU rồi kết luận bản vá nhanh hơn, khiến kết quả không thể tái lập; bạn sẽ thiết kế baseline và môi trường đo như thế nào?
Một bộ test có nhiều branch nhưng tỷ lệ coverage cao vẫn không phát hiện sai logic về trạng thái lỗi, khiến nhóm coi coverage là chất lượng tuyệt đối; bạn sẽ đặt mục tiêu kiểm thử nào?
Một nhóm muốn đo code coverage trong Rust bằng cargo test mà quên rằng công cụ báo cáo có thể cần thành phần bổ sung, khiến CI không tạo artifact; bạn sẽ thiết kế pipeline coverage ra sao?
Một thư viện dùng unsafe trong cấu trúc dữ liệu và chỉ test behavior thông thường, nhưng vẫn có nguy cơ vi phạm aliasing; bạn sẽ tích hợp Miri và xác định phạm vi kết luận như thế nào?
Một module có data race hiếm khi chạy nhiều thread, khiến kiểm thử lặp lại vẫn không phát hiện; bạn sẽ đánh giá kiểm thử đồng thời, model checking và tooling phù hợp như thế nào?
Một crate công khai macro derive nhưng test chỉ chạy macro trong chính crate, khiến import từ downstream package tạo lỗi đường dẫn; bạn sẽ thiết kế compile tests từ crate khách ra sao?
Một procedural macro cần báo diagnostic khi input thiếu attribute, nhưng test hiện chỉ kiểm tra macro sinh code cho input hợp lệ; bạn sẽ viết negative cases và kiểm thử thông báo ra sao?
Một workspace có test rất chậm chỉ ở feature đầy đủ, nhưng CI dùng default feature nên chỉ mất vài giây và bỏ sót lỗi; bạn sẽ xây ma trận test theo cấu hình nào như thế nào?
Một bản nâng compiler khiến một số cảnh báo mới xuất hiện, và team dùng -D warnings làm pipeline thất bại dù binary vẫn chạy; bạn sẽ quản lý lint policy và migration ra sao?
Một dự án chạy cargo fmt trên máy developer nhưng CI dùng rustfmt khác phiên bản nên tạo diff không ổn định; bạn sẽ cố định toolchain và tiêu chuẩn định dạng thế nào?
Một team dùng cargo clippy để phát hiện đoạn mã kém hiệu quả nhưng lại chạy trên manifest khác với package phát hành, khiến cảnh báo không liên quan; bạn sẽ thiết kế phạm vi lệnh như thế nào?
Một lệnh clippy --fix tự động thay source rồi làm thay đổi hành vi ở một trường hợp biên, khiến nhóm tưởng mọi gợi ý đều an toàn; bạn sẽ thiết kế bước review và regression tests ra sao?
Một thư viện có các public items thiếu tài liệu, nhưng lệnh cargo doc vẫn thành công và đội ngũ nghĩ API đã được mô tả đầy đủ; bạn sẽ định nghĩa kiểm tra chất lượng rustdoc như thế nào?
Một crate sử dụng liên kết nội bộ trong doc comment và đổi tên module khiến link bị hỏng dù code compile, làm tài liệu khó dùng; bạn sẽ kiểm tra broken intra-doc links như thế nào?
Một thư viện chỉ tạo tài liệu khi bật feature enterprise, nhưng trang docs mặc định không hiển thị những API tương ứng; bạn sẽ quản lý doc(cfg) và build docs đa feature như thế nào?
Một ví dụ tài liệu sử dụng method đang được feature gate, khiến doctest chạy mặc định thất bại dù bản docs đầy đủ đúng; bạn sẽ xác định điều kiện biên dịch cho ví dụ thế nào?
Một crate có README trích dẫn từ các đoạn tài liệu cũ nhưng API đã đổi, khiến người dùng copy ví dụ và không compile; bạn sẽ tổ chức kiểm tra tính thực thi của ví dụ như thế nào?
Một thư viện public có nhiều lỗi compile do misuse, nhưng thông báo hiện không chỉ rõ generic bounds cần thiết; bạn sẽ thử nghiệm API từ góc nhìn người dùng và cải thiện chẩn đoán ra sao?
Một package nhúng file test fixture bằng include_str! và khi publish lên registry thiếu file đó, khiến cargo package không đạt; bạn sẽ kiểm tra nội dung package và phụ thuộc compile time như thế nào?
Một đội chỉ chạy cargo doc và cargo clippy trên Linux, nhưng API dùng cfg khác trên Windows tạo thiếu tài liệu hoặc lint sai; bạn sẽ xây kiểm tra đa target thế nào?
Một thư viện Rust nhận thay đổi từ PR ngoài tổ chức, nhưng CI chạy lệnh publish sử dụng token registry ngay cùng job kiểm thử, tạo rủi ro lộ secret; bạn sẽ chia quyền pipeline như thế nào?
Một ứng dụng có Rust MSRV là phiên bản cũ nhưng CI chỉ dùng stable mới nhất, nên cập nhật dependency có cú pháp mới đi vào sản phẩm; bạn sẽ kiểm chứng MSRV và dependency graph ra sao?
Một workspace có crate hỗ trợ wasm32 và Linux, nhưng CI chỉ build x86_64-unknown-linux-gnu, khiến lỗi target-specific bị bỏ sót; bạn sẽ thiết kế matrix và smoke tests thế nào?
Một đội muốn cache Cargo registry, git sources và target directory trên CI, nhưng dùng chung key cho mọi OS/compiler khiến artifact cũ gây lỗi; bạn sẽ thiết kế cache key và invalidation ra sao?
Một pipeline dùng cargo build --release và cargo test nhưng không chạy rustfmt hoặc clippy, khiến mã được merge dù vi phạm chất lượng thống nhất; bạn sẽ tổ chức các gate kiểm tra thế nào?
Một lần build CI thất bại do registry tạm thời không truy cập được, nhưng nhóm muốn retry vô hạn và coi mọi lỗi Cargo là lỗi mạng; bạn sẽ phân loại lỗi hạ tầng và lỗi mã nguồn ra sao?
Một dự án chạy nhiều job test trên shared runner nhưng cargo target directory được dùng chung không có giới hạn dung lượng, khiến build lâu và đầy ổ; bạn sẽ quản lý cache và cleanup ra sao?
Một nhóm dùng cargo test --workspace --all-features và một feature tùy chọn đòi thư viện native chỉ có ở Linux, khiến CI Windows fail; bạn sẽ thiết kế kiểm tra feature theo target ra sao?
Một monorepo có nhiều crate nhưng chỉ một crate thay đổi, và nhóm muốn giảm chi phí kiểm thử mà không bỏ qua các crate phụ thuộc trực tiếp và gián tiếp; bạn sẽ tính phạm vi affected ra sao?
Một ứng dụng Rust chạy qua nhiều kiến trúc CPU nhưng chỉ benchmark trên một máy x64, khiến tối ưu vector hóa làm ARM chậm hơn; bạn sẽ thiết kế performance validation đa target như thế nào?
Một build dùng RUSTFLAGS không được ghi trong artifact manifest, khiến binary production không thể tái lập từ cùng commit; bạn sẽ thu thập metadata build và provenance nào như thế nào?
Một tổ chức định dùng cargo audit để quét advisory nhưng nhóm cho rằng đây là một phần bắt buộc của Cargo mặc định, khiến runner thiếu lệnh; bạn sẽ quản lý tool bên ngoài và version ra sao?
Một dự án cần kiểm tra license của toàn bộ dependency trước khi publish, nhưng chỉ grep license trong các crate trực tiếp; bạn sẽ tổ chức kiểm soát dependency transitive và ngoại lệ thế nào?
Một ứng dụng có dependency tải từ Git và muốn phát hành binary có provenance rõ ràng, nhưng checksum manifest không lưu revision được resolve; bạn sẽ ghi nhận nguồn và commit chính xác ra sao?
Một thư viện thử crate từ registry bằng cargo add, nhưng PR tự động nâng version không chạy integration test với crate người dùng; bạn sẽ thiết kế canary consumer test như thế nào?
Một dự án dùng toolchain nightly cho sanitizer và Miri, nhưng pipeline vẫn mong tất cả bước chạy trên stable không tùy điều kiện; bạn sẽ phân loại runner và cấp độ kiểm chứng ra sao?
Một tổ chức muốn giới hạn thời gian CI khi nhiều feature combination tăng bùng nổ, nhưng chỉ chạy all-features có thể bỏ qua lỗi cấu hình; bạn sẽ ưu tiên các tổ hợp rủi ro như thế nào?
Một thư viện có dependency native cần thiết lập pkg-config trên runner, nhưng job build Linux mới không có package hệ thống nên fail; bạn sẽ mô tả và kiểm tra bootstrap environment ra sao?
Một team muốn phát hành crate lên crates.io nhưng chưa điền license, description và repository trong Cargo.toml, khiến người dùng khó đánh giá chất lượng gói; bạn sẽ chuẩn bị metadata nào?
Một crate có nhiều file sinh tự động và dữ liệu thử, nhưng cargo package mặc định đưa vào cả phần không cần thiết khiến tarball phình to; bạn sẽ dùng include/exclude và kiểm tra tarball ra sao?
Một tác giả dùng cargo publish ngay trên branch làm việc chưa commit và quên kiểm tra package được đóng gói, khiến bản phát hành thiếu README; bạn sẽ thiết kế các bước kiểm tra trước publish như thế nào?
Một thư viện muốn phát hành bản mới nhưng chưa chạy cargo publish --dry-run trong môi trường không có path dependency nội bộ, khiến package không build khi tải từ registry; bạn sẽ kiểm chứng thế nào?
Một phiên bản crate bị lỗi nghiêm trọng sau khi publish, nhưng nhóm muốn thay nội dung cùng version trên registry để sửa nhanh; bạn sẽ giải thích chính sách bất biến và kế hoạch khắc phục ra sao?
Một team phát hiện bản phát hành đã publish không an toàn và muốn ngăn resolver mới chọn version đó, nhưng không muốn xóa history; bạn sẽ đánh giá cargo yank và tác động tới lockfile cũ ra sao?
Một thư viện muốn phát hành 2.0 vì thay đổi public trait, nhưng release note chỉ nói sửa hiệu năng và client gặp breaking change; bạn sẽ thiết kế rà soát semver trước tag như thế nào?
Một maintainer thêm field vào public struct được khởi tạo bằng struct literal trong downstream, rồi định tăng patch version vì chỉ thêm dữ liệu; bạn sẽ kiểm tra tương thích source thế nào?
Một crate công khai enum và thêm variant mới, làm client dùng exhaustive match bị lỗi sau cập nhật, khiến team tranh luận đây có phải thay đổi nhỏ; bạn sẽ đánh giá hợp đồng enum ra sao?
Một maintainer thêm blanket impl Trait cho nhiều kiểu và không chạy test trên các crate downstream, khiến dự án khách bị conflicting impl; bạn sẽ thiết kế semver compatibility tests thế nào?
Một thư viện đổi default features để giảm binary size nhưng làm public API không còn khả dụng với client đang dùng default, khiến bản minor gây hồi quy; bạn sẽ phân loại thay đổi này ra sao?
Một release crate mới yêu cầu phiên bản Rust mới hơn mà không nêu trong changelog, khiến hệ thống có MSRV cũ không nâng được; bạn sẽ đánh giá chính sách MSRV trong versioning thế nào?
Một ứng dụng muốn công bố crate workspace theo thứ tự phụ thuộc, nhưng crate B được publish trước A mới và registry không resolve được; bạn sẽ thiết kế quy trình release đa package ra sao?
Một package dùng workspace.dependencies nhưng bản tarball độc lập không mang theo virtual workspace manifest, khiến team sợ package không thể tự build; bạn sẽ kiểm tra Cargo rewrite metadata khi đóng gói thế nào?
Một đội nâng major version của một crate dependency nhưng quên cập nhật import và version range của các crate sibling trong workspace; bạn sẽ xây kế hoạch migration graph như thế nào?
Một thư viện muốn có changelog rõ tác động theo từng feature và target, nhưng mọi PR đều ghi thay đổi ở một file tự do khó kiểm chứng; bạn sẽ tổ chức changeset và review ra sao?
Một package muốn chỉ phát hành từ tag đã vượt qua toàn bộ test nhưng pipeline phát hành build lại source không cùng commit, khiến artifact không đối chiếu được; bạn sẽ bảo đảm tính toàn vẹn quy trình ra sao?
Một nhóm dùng API token publish dài hạn trên máy cá nhân và trong CI, nhưng muốn giảm quyền và thời gian tồn tại bí mật; bạn sẽ thiết kế cấp phát credential và quy trình thu hồi ra sao?
Một thư viện muốn tạo tài liệu trên docs.rs cho feature tùy chọn nhưng cấu hình hiện chỉ hiển thị API mặc định, khiến người dùng không thấy chức năng mới; bạn sẽ quản lý metadata docs.rs thế nào?
Một crate có ví dụ dùng network trong doctest và docs.rs build thất bại ở môi trường hạn chế, trong khi chạy local thành công; bạn sẽ tách ví dụ minh họa và test phụ thuộc mạng ra sao?
Một bản phát hành crate chạy đạt unit test nhưng binary consumer trên Windows lại lỗi linker, khiến nhóm chỉ có Linux test không đủ; bạn sẽ xây bước cài và build trong dự án sạch thế nào?
Một nhóm muốn đo chất lượng quy trình release bằng thời gian khắc phục sự cố, tỷ lệ rollback và số phiên bản lỗi, nhưng chỉ có log CI thô; bạn sẽ tổ chức metric và postmortem ra sao?
Một đội chuyển crate từ edition cũ lên edition mới đồng thời nâng nhiều dependency, khiến lỗi khó quy nguyên nhân; bạn sẽ chia migration thành các bước và xác nhận tương thích thế nào?
Một tổ chức phải duy trì crate cũ nhiều năm với compiler và dependency lỗi thời, trong khi bảo mật yêu cầu nâng thường xuyên; bạn sẽ thiết kế nhánh hỗ trợ và chính sách deprecation ra sao?