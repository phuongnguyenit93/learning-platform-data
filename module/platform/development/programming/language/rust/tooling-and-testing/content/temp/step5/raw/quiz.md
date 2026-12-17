Một nhóm bắt đầu thư viện Rust tái sử dụng cho nhiều ứng dụng và cần Cargo tạo sẵn cấu trúc lib.rs thay vì main.rs. Lệnh nào phù hợp?
A. cargo new math_utils --bin để sinh mục tiêu thư viện
B. cargo new math_utils --lib để tạo package thư viện
C. cargo build math_utils --lib để tạo package từ đầu
D. cargo test math_utils --lib để khởi tạo cấu trúc crate
Đáp án đúng: B

Một dự án Rust đã có thư mục và file nguồn, nhóm muốn thêm cấu hình Cargo tại chính thư mục đó mà không tạo thư mục con. Lệnh nào nên dùng?
A. cargo new . --package để tạo lại package mới tại đây
B. cargo add . --local để đăng ký source trong package
C. cargo build --init để sinh manifest khi biên dịch
D. cargo init để khởi tạo package trong thư mục hiện tại
Đáp án đúng: D

Sau khi nâng dependency trong Cargo.toml, hai máy nhận các bản transitive khác nhau vì không chia sẻ trạng thái giải phiên bản. File nào lưu bộ phiên bản đã resolve?
A. Cargo.lock ghi phiên bản cụ thể trong đồ thị phụ thuộc
B. rust-toolchain.toml ghi phiên bản cụ thể của mọi crate
C. .cargo/config.toml ghi toàn bộ dependency đã tải về
D. src/lib.rs ghi phiên bản resolved bằng thuộc tính crate
Đáp án đúng: A

Một lập trình viên muốn kiểm tra lỗi kiểu của workspace nhanh hơn trước khi tạo executable và chạy thử. Lệnh nào phù hợp với mục tiêu đó?
A. cargo run để kiểm tra kiểu mà không tạo chương trình
B. cargo package để kiểm tra kiểu bằng tạo archive crate
C. cargo check để phân tích mà không link binary hoàn chỉnh
D. cargo publish để kiểm tra kiểu trước khi tạo executable
Đáp án đúng: C

Một module Rust có helper nội bộ chỉ muốn kiểm thử từ cùng file nguồn mà không export ra API công khai. Cấu trúc test nào phù hợp?
A. Đặt test trong Cargo.lock để dùng lại môi trường build
B. Đặt test ở examples/ để tự có quyền vào mọi hàm private
C. Đặt mod tests dưới #[cfg(test)] trong module nguồn
D. Đặt test vào build.rs để chạy khi kiểm tra nội bộ crate
Đáp án đúng: C

Một crate cần kiểm thử API giống cách ứng dụng bên ngoài sử dụng, không được dựa vào hàm private của thư viện. Nên đặt test ở đâu?
A. Trong thư mục tests/ để tạo integration test crate riêng
B. Trong file build.rs để Cargo gọi trước bước compile
C. Trong thư mục target/ để tái sử dụng binary đã biên dịch
D. Trong Cargo.lock để Cargo quyết định thứ tự test chạy
Đáp án đúng: A

Tài liệu API chứa ví dụ Rust bên trong code fence và nhóm muốn đảm bảo ví dụ vẫn biên dịch, hoạt động khi CI chạy test. Cách nào thích hợp?
A. Dùng cargo test --doc để chạy các doctest của thư viện
B. Dùng cargo clean để buộc rustdoc tạo lại ví dụ đã chạy
C. Dùng cargo tree để tìm những ví dụ gọi dependency
D. Dùng cargo fmt để chạy code block trong phần mô tả API
Đáp án đúng: A

Bộ test có hàng trăm tên hàm; nhóm chỉ muốn chạy những bài kiểm thử có tên chứa cụm parser để tái hiện bug. Lệnh nào đáp ứng?
A. cargo check parser để lọc test theo tên rồi chạy
B. cargo test parser để lọc tên các bài kiểm thử
C. cargo build parser để chạy riêng test liên quan
D. cargo fmt parser để thực thi test với tên phù hợp
Đáp án đúng: B

Một repository gồm ba crate độc lập cần có chung nơi điều phối build và test nhưng vẫn giữ manifest riêng từng crate. Cấu hình nào phù hợp?
A. Khai báo [workspace] và members trong Cargo.toml gốc
B. Ghép tất cả module vào một file src/main.rs của repo
C. Dùng [profile.release] làm danh sách đường dẫn crate
D. Ghi các crate vào Cargo.lock thay cho workspace members
Đáp án đúng: A

Nhiều crate trong workspace cùng dùng một phiên bản serde và nhóm muốn quản lý khai báo dependency thống nhất ở cấp workspace. Cách nào phù hợp?
A. Chỉ đặt serde vào root [package] để mọi member tự thấy
B. Đặt serde vào Cargo.lock rồi bỏ mọi khai báo trong member
C. Dùng [workspace.dependencies] và member với workspace = true
D. Khai báo serde ở [profile.dev] để các member cùng kế thừa
Đáp án đúng: C

Một package Cargo chứa src/lib.rs và src/bin/tool.rs, nhóm cần hiểu cách Cargo tổ chức đầu ra của hai tệp. Nhận định nào đúng?
A. Một package có thể chứa một library crate và binary crate
B. Hai file luôn là hai package độc lập với hai lockfile
C. Cargo gộp hai file thành một crate duy nhất không có target
D. src/bin/tool.rs chỉ có hiệu lực nếu khai báo workspace mới
Đáp án đúng: A

Một workspace có nhiều package, nhóm chỉ muốn chạy test cho package tên parser_core mà không chạy toàn bộ workspace. Lệnh nào phù hợp?
A. cargo test --target parser_core để chọn package
B. cargo test --feature parser_core để chọn package
C. cargo test --profile parser_core để chọn package
D. cargo test -p parser_core để chọn package cụ thể
Đáp án đúng: D

Hai dependency cùng kích hoạt các feature khác nhau của một crate dùng chung và một thành viên mong feature này tự tắt feature kia. Thiết kế nào đúng?
A. Các feature trong Cargo chỉ được bật bởi crate gốc
B. Feature được tự động tách riêng ở từng lời gọi hàm
C. Mọi feature của dependency sẽ loại trừ lẫn nhau
D. Feature thường được hợp nhất; cần thiết kế tính cộng dồn
Đáp án đúng: D

Một thư viện chỉ dùng crate nén dữ liệu khi người dùng bật tính năng compression, không muốn dependency đó trong bản build mặc định. Cấu hình nào phù hợp?
A. Luôn thêm crate vào dependencies rồi bỏ import khi không dùng
B. Đặt dependency optional và kích hoạt qua feature tương ứng
C. Chuyển crate nén vào build-dependencies cho mọi cấu hình
D. Đặt crate nén trong dev-dependencies để runtime tự bật
Đáp án đúng: B

Một module Rust muốn chỉ biên dịch code liên quan đến tính năng metrics khi Cargo feature metrics được bật. Attribute nào phù hợp?
A. #[test(feature = "metrics")] để chỉ bật code ở thời gian chạy
B. #[doc(feature = "metrics")] để đổi tập lệnh được biên dịch
C. #[derive(feature = "metrics")] để sinh code tự động từ manifest
D. #[cfg(feature = "metrics")] để điều kiện hóa code khi compile
Đáp án đúng: D

Nhóm CI muốn kiểm tra code được bao bởi nhiều Cargo feature trong một package thay vì chỉ kiểm thử cấu hình mặc định. Lệnh nào hữu ích?
A. cargo test --all-features để bật các feature khi chạy test
B. cargo test --no-default-features để bật mọi feature tùy chọn
C. cargo test --features none để kích hoạt mọi nhánh cấu hình
D. cargo test --offline để bật tất cả các feature của crate
Đáp án đúng: A

Một tính năng serde bất ngờ được bật qua dependency bắc cầu dù manifest package chính không khai báo trực tiếp. Công cụ nào giúp truy vết nguồn kích hoạt?
A. cargo tree -e features để xem feature trong đồ thị phụ thuộc
B. cargo fmt --check để xem feature đã dùng trong code
C. cargo clean -p serde để liệt kê feature qua build cache
D. cargo doc --open để hiển thị mọi feature từ manifest
Đáp án đúng: A

Dự án cam kết build lặp lại từ Cargo.lock và muốn CI thất bại nếu Cargo cần chỉnh lockfile khi chạy build. Tùy chọn nào phù hợp?
A. cargo build --offline để buộc lockfile không thay đổi
B. cargo build --release để buộc dependency giữ nguyên bản
C. cargo build --all-targets để bỏ cập nhật bản dependency
D. cargo build --locked để yêu cầu lockfile không đổi
Đáp án đúng: D

Một manifest ghi phiên bản dependency là "1.2.3" theo yêu cầu Cargo mặc định, và nhóm nghĩ chỉ duy nhất 1.2.3 được chọn. Nhận định nào đúng?
A. Chỉ bản 1.2.3 hợp lệ vì version không có ký hiệu
B. Mặc định tương đương yêu cầu tương thích ^1.2.3
C. Mọi bản 2.x đều hợp lệ nếu không xuất hiện API mới
D. Cargo chỉ đọc Cargo.lock nên version trong manifest vô hiệu
Đáp án đúng: B

Một pipeline chỉ muốn xác nhận Rust code đã đúng quy tắc định dạng mà không tự sửa file trong CI. Lệnh nào phù hợp?
A. cargo clean --all để xóa các file định dạng cũ
B. cargo fmt --all -- --check để kiểm tra định dạng
C. cargo doc --all để kiểm tra layout của code nguồn
D. cargo check --fmt để kiểm tra định dạng không ghi
Đáp án đúng: B

Nhóm muốn Clippy phát hiện cảnh báo trên các target và feature trong quá trình CI, đồng thời xem cảnh báo là lỗi. Cách gọi nào phù hợp?
A. cargo fmt --all-targets -- -D warnings để chạy lint
B. cargo build --all-features -- -D warnings để chạy Clippy
C. cargo clippy --all-targets --all-features -- -D warnings
D. cargo test --doc --all-features để kiểm tra lint Clippy
Đáp án đúng: C

Một thư viện cần tạo tài liệu rustdoc cho package hiện tại mà không xây tài liệu của toàn bộ dependency. Lệnh nào phù hợp?
A. cargo check --doc để chỉ tạo tài liệu crate chính
B. cargo tree --no-deps để xuất HTML của source chính
C. cargo test --doc để xây tất cả trang tài liệu HTML
D. cargo doc --no-deps để tạo docs mà bỏ qua dependency
Đáp án đúng: D

Một project đặt ví dụ chạy độc lập trong examples/convert.rs; nhóm muốn chạy ví dụ đó mà không sửa mục tiêu binary chính. Lệnh nào đúng?
A. cargo run --example convert để chạy example target
B. cargo test --example convert để chạy ứng dụng ví dụ
C. cargo doc --example convert để thực thi example source
D. cargo check --example convert để chạy example target
Đáp án đúng: A

Một test có println để in dữ liệu tái hiện lỗi nhưng lệnh cargo test mặc định không hiện stdout của bài test thành công. Cách chạy nào hữu ích?
A. cargo test --verbose để luôn hiện stdout test
B. cargo fmt -- --nocapture để chạy và xem log test
C. cargo test -- --nocapture để không ẩn đầu ra
D. cargo build --test-output để in stdout test
Đáp án đúng: C

Một unit test cần mở tệp và dùng toán tử ? để truyền lỗi lên test harness thay vì unwrap ở từng bước. Chữ ký test nào phù hợp?
A. Hàm test trả Option<()> để ? tự in mọi lỗi I/O
B. Hàm test trả Result<(), E> với E hỗ trợ Debug
C. Hàm test trả bool và ? tự đổi Err thành false
D. Hàm test trả String và ? tự gói lỗi thành chuỗi
Đáp án đúng: B

Một unit test xác nhận parser phải panic với thông báo chứa invalid header khi nhận input lỗi. Cấu hình nào hợp lý nhất?
A. #[ignore] để chỉ kiểm tra message khi chạy thủ công
B. #[cfg(test)] để xác nhận toàn bộ panic message
C. #[allow(unused)] để kiểm tra panic của parser
D. #[should_panic(expected = "invalid header")] cho test
Đáp án đúng: D

Một nhóm có bài test kết nối thiết bị chỉ phù hợp khi chạy tại lab, nhưng muốn giữ nó trong code và chỉ bật theo yêu cầu. Cách nào phù hợp?
A. #[should_panic] và chạy cargo test mặc định
B. #[ignore] và chạy cargo test -- --ignored khi cần
C. #[inline(always)] và chạy cargo test ở chế độ release
D. #[no_mangle] và chạy cargo test --all-targets khi cần
Đáp án đúng: B

Một thư viện chỉ cần crate tạo dữ liệu giả trong unit và integration tests, không nên đưa crate đó thành dependency production. Mục nào phù hợp?
A. [build-dependencies] dùng cho mã library ở runtime
B. [profile.test] khai báo phiên bản crate giả dữ liệu
C. [dev-dependencies] dành cho công cụ phục vụ kiểm thử
D. [workspace] để thêm dependency chỉ trong build release
Đáp án đúng: C

Một package dùng build.rs để tạo file từ schema trước khi compile, và chính build script cần crate hỗ trợ parse schema. Nơi khai báo dependency nào đúng?
A. [dev-dependencies] vì build.rs được chạy trước mỗi test
B. [profile.dev] vì script dùng cho quá trình chuẩn bị
C. [build-dependencies] vì crate được dùng trong build.rs
D. [dependencies] vì build.rs là một phần runtime binary
Đáp án đúng: C

Một CLI Rust chạy tốt ở Debug nhưng nhóm muốn đo binary đã biên dịch với profile tối ưu mặc định dành cho phát hành. Lệnh nào phù hợp?
A. cargo run --offline để buộc dùng release profile
B. cargo build --locked để tự bật toàn bộ tối ưu release
C. cargo check --release để sinh binary chạy benchmark
D. cargo build --release để tạo binary theo release profile
Đáp án đúng: D

Một dự án muốn các máy dev và CI tự chọn đúng phiên bản Rust cùng các component đã được quy định trong repository. File nào phù hợp?
A. Cargo.lock để pin rustc, rustfmt và cargo-clippy
B. rust-toolchain.toml để khai báo toolchain và component
C. build.rs để tải bản rustc đúng vào mỗi lần compile
D. src/lib.rs để dùng thuộc tính crate chọn toolchain
Đáp án đúng: B

Một thư viện công bố minimum supported Rust version nhưng CI chỉ chạy nightly mới nhất, khiến mã mới không còn build trên MSRV. Cách kiểm soát nào phù hợp?
A. Chỉ chạy bản nightly vì nó kiểm tra tính tương thích cũ
B. Bỏ trường rust-version khỏi manifest khi phát hành crate
C. Luôn bật mọi feature để compiler tự chọn phiên bản cũ
D. Thử build/test trên MSRV đã công bố cùng toolchain mới
Đáp án đúng: D

Một crate cần thư viện native riêng cho Windows nhưng không muốn dependency đó trở thành bắt buộc trên Linux. Cách khai báo nào phù hợp?
A. Đặt crate Windows trong [workspace] của toàn repository
B. Đặt crate Windows trong [dev-dependencies] mọi nền tảng
C. Đặt crate Windows trong [profile.release] của mọi build
D. Dùng [target.'cfg(windows)'.dependencies] trong manifest
Đáp án đúng: D

Một workspace có nhiều package và nhóm CI muốn chạy test cho tất cả member thay vì chỉ default members tại thư mục hiện tại. Lệnh nào rõ ý định?
A. cargo test --package all để chọn toàn bộ workspace
B. cargo test --workspace để chạy test các member
C. cargo test --all-features để chọn toàn bộ package
D. cargo test --all-targets để thêm mọi workspace member
Đáp án đúng: B

Một thư viện sắp phát hành lên registry và nhóm cần kiểm tra bước đóng gói, xác minh package mà không thực sự upload. Lệnh nào phù hợp?
A. cargo publish --offline để kiểm tra mà không đăng ký bản
B. cargo clean --release để xác nhận package đã sẵn sàng
C. cargo publish --dry-run để mô phỏng bước publish
D. cargo add --dry-run để kiểm tra mọi tệp của crate
Đáp án đúng: C

Một package Rust có nhiều file trong repository và nhóm muốn xem danh sách chính xác những file sẽ được đóng gói phát hành. Lệnh nào phù hợp?
A. cargo package --list để liệt kê file trong package
B. cargo tree --all-targets để liệt kê nội dung archive
C. cargo doc --list để xem các file đưa vào registry
D. cargo test --list để liệt kê file sẽ được xuất bản
Đáp án đúng: A

Một crate trong workspace chỉ dùng nội bộ và không được phép vô tình đăng lên registry khi có người chạy lệnh phát hành. Cấu hình nào cần có?
A. Khai báo publish = false trong mục [package] của crate
B. Khai báo private = true trong mục [profile.release]
C. Khai báo upload = false trong mục [workspace.package]
D. Khai báo locked = true trong mục [dependencies] của crate
Đáp án đúng: A

Một nhóm đánh giá nguồn mở trước phát hành và cần phát hiện dependency có lỗ hổng đã công bố hoặc vi phạm giấy phép; chỉ chạy cargo test vẫn xanh. Hướng nào hợp lý?
A. Chỉ chạy cargo fmt vì nó bao gồm kiểm tra bảo mật crate
B. Chỉ chạy cargo clean vì cache cũ có thể mang lỗ hổng
C. Bổ sung công cụ audit/advisory và rà chính sách license
D. Chỉ chạy cargo doc vì rustdoc tự kiểm tra license phụ thuộc
Đáp án đúng: C

Một công cụ nội bộ cần lấy danh sách package, target và dependency trong workspace dưới dạng dữ liệu máy đọc được thay vì phân tích output text. Lệnh nào hữu ích?
A. cargo fmt --message-format=json để xuất metadata crate
B. cargo metadata --format-version 1 để xuất JSON metadata
C. cargo build --message-format=short để xuất danh sách lock
D. cargo clean --message-format=json để xuất graph dependency
Đáp án đúng: B

Một dự án cần CI nhất quán về compile, style, lint và test trước khi tạo artifact phát hành, thay vì chỉ kiểm tra binary có build được. Pipeline nào phù hợp?
A. Chạy cargo clean, cargo update rồi publish ngay lập tức
B. Chạy cargo run nhiều lần rồi bỏ qua lint và tests
C. Chạy fmt --check, clippy, test và build artifact đã pin
D. Chạy cargo package --list rồi coi mọi kiểm tra đã đạt
Đáp án đúng: C
