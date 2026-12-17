Một nhóm mới tạo thư viện Rust bằng Cargo trên máy dùng toolchain cũ, nhưng tệp Cargo.toml được đồng nghiệp đổi sang edition = "2024"; bản build trên CI từ chối edition dù cùng một mã nguồn chạy được trên laptop mới.
Một repository có rust-toolchain.toml ghim stable chung chung và Cargo.lock đã được commit; sau lần cập nhật Rust ở máy build, cùng commit xuất hiện cảnh báo compiler mới và job lint không còn giống kết quả hôm trước.
Một developer chạy rustc trực tiếp trên src/main.rs và gặp lỗi thiếu crate phụ thuộc, còn cargo run trong chính dự án lại thành công; nhóm nhầm rằng hai lệnh biên dịch sử dụng cùng cấu hình package và dependency.
Một dự án có cả lib.rs và main.rs, người học chỉ sửa phần thư viện nhưng kiểm tra bằng cargo run; lỗi ở đường thực thi khác không được phát hiện vì thiếu bước kiểm thử các mục tiêu của package.
Ứng dụng dùng Rust 2021 được chuyển sang Edition 2024 bằng cách sửa chuỗi edition trong Cargo.toml mà không rà lint migration; một đoạn code liên quan phạm vi temporary bắt đầu có khác biệt khó dự đoán.
Một crate nâng lên Edition 2024 có biến và hàm đặt tên gen từ lâu; compiler bắt đầu báo tên định danh xung đột với từ khóa mới dù phần tính toán của chương trình không thay đổi.
Một thư viện Rust dùng khai báo extern "C" hợp lệ trong Edition 2021; khi chuyển sang Edition 2024, đoạn khai báo tương tác thư viện native không còn qua kiểm tra cú pháp vì thiếu yêu cầu an toàn mới.
Một binary trước đây xuất ký hiệu C bằng thuộc tính no_mangle; sau khi đổi sang Edition 2024, compiler yêu cầu đánh dấu thuộc tính liên quan đến ràng buộc an toàn trong giao diện ABI.
Một hàm được khai báo unsafe fn rồi thực hiện thao tác đọc con trỏ thô ngay trong thân hàm; sau khi nâng Edition 2024, bộ lint về thao tác unsafe bên trong hàm unsafe khiến build với deny(warnings) thất bại.
Một module dùng tham chiếu đến static mut để cập nhật bộ đếm chung; sau khi chuyển Edition 2024, mã cũ bị chặn bởi quy tắc nghiêm ngặt hơn dù trước đây chỉ phát ra cảnh báo.
Một hàm dùng if let để mượn dữ liệu từ giá trị tạm, đồng thời giữ một lock guard khác; sau khi nâng Edition 2024, nhóm nhận thấy thời điểm hủy temporary và khóa thay đổi nên test về thứ tự dọn dẹp không còn khớp.
Một hàm trả một biểu thức cuối khối có giá trị tạm chứa destructor ghi log; khi đổi Edition 2024, vị trí chạy Drop so với biến local thay đổi và snapshot log của chương trình thất bại.
Một thư viện trả impl Trait và mượn tham số đầu vào; khi nâng Edition 2024, thay đổi quy tắc capture lifetime của return-position impl Trait làm đường kiểm tra vay mượn khác trước.
Một dự án đặt rust-version thấp trong Cargo.toml nhưng bật Edition 2024; package được xuất bản thành công ở máy tác giả nhưng khách hàng có compiler không hỗ trợ edition này.
Một nhóm vừa chuyển repository sang Edition 2024 nhưng chạy cargo fmt bằng công cụ cũ; bản kiểm tra định dạng trên CI và kết quả định dạng ở máy dev khác nhau vì phiên bản toolchain không thống nhất.
Một lệnh đọc tên người dùng tạo let name bất biến rồi cố gán lại giá trị đã trim vào đúng biến đó; compiler từ chối phép gán dù mục đích chỉ là chuẩn hóa chuỗi nhập.
Một bộ xử lý nhập mã đơn hàng dùng shadowing để biến chuỗi thành số, nhưng phía sau vẫn cố dùng biến mới như chuỗi; lỗi kiểu xuất hiện do cùng tên đã mang kiểu dữ liệu khác.
Một CLI đọc tuổi bằng parse::<u8>() rồi gọi unwrap; khi người dùng nhập số âm hoặc vượt 255, ứng dụng panic thay vì đưa ra thông báo nhập liệu dễ hiểu.
Một module dùng usize để lưu kích thước tệp và ép sang u32 khi ghi metadata; trên bộ dữ liệu lớn, giá trị bị cắt mất bit nhưng unit test chỉ dùng các tệp nhỏ.
Một bộ tính tổng doanh thu lưu trong i32; dữ liệu kiểm thử nhỏ chạy đúng nhưng đợt nhập liệu lớn gây overflow ở bản debug và cho giá trị bất thường ở cấu hình release.
Một đoạn xử lý số dư âm ép i32 sang u32 bằng as rồi ghi vào báo cáo; kết quả nhận số nguyên không dấu rất lớn thay vì một lỗi nghiệp vụ được nhận diện.
Một bộ đếm phân loại đơn hàng dùng số nguyên 0 và 1 làm điều kiện if như mã viết bằng ngôn ngữ khác; Rust báo không khớp kiểu vì biểu thức if đòi bool.
Một ứng dụng kiểm tra số thực so sánh kết quả của phép cộng nhiều giá trị f64 với hằng số dự kiến bằng ==; kiểm thử tại mốc số nhỏ liên tục thất bại dù sai lệch chỉ do biểu diễn nhị phân.
Một chương trình in mã sản phẩm với độ rộng cố định và số 0 ở đầu; khi chuyển từ String sang kiểu số và định dạng lại, những mã có 0 đầu tiên bị mất dù biểu diễn dữ liệu logic không thay đổi.
Một nhóm muốn sửa ký tự thứ ba trong String bằng cách truy cập chuỗi như mảng byte; mã không biên dịch vì Rust không cho phép indexing String trực tiếp theo vị trí.
Một bộ kiểm tra độ dài tên nhận văn bản có emoji và dấu kết hợp; số byte, số Unicode scalar value và số ký tự mà người dùng nhìn thấy không khớp nhau nên giới hạn tên bị áp dụng sai.
Một hàm nhận mảng [u8; 4], nhưng phía gọi truyền mảng tạo từ năm byte; Rust từ chối do kích thước là một phần của kiểu dù người viết tưởng chúng chỉ khác độ dài runtime.
Một tuple lưu mã khách hàng, điểm và trạng thái được destructure vào hai biến; chương trình không biên dịch vì mẫu nhận không khớp số phần tử, trong khi dữ liệu thực tế vẫn có đủ ba trường.
Một CLI lấy giá trị thứ năm của Vec khi danh sách chỉ có hai phần tử; logic đọc dữ liệu chạy tới runtime rồi panic vì truy cập bằng chỉ số nằm ngoài phạm vi.
Một hàm tính thuế dùng if làm biểu thức trả về số nhưng một nhánh trả u32, nhánh còn lại trả String; compiler không cho suy ra kiểu chung của biểu thức.
Một trò chơi lưu trạng thái bằng enum và match, sau khi thêm biến thể Paused thì compiler cảnh báo các nhánh match cũ không còn bao phủ đầy đủ trạng thái.
Một chương trình duyệt danh sách số và dùng match guard với điều kiện ưu tiên, nhưng một số giá trị âm vẫn rơi vào nhánh mặc định không đúng kỳ vọng khi dữ liệu được mở rộng.
Một parser đọc liên tục các phần tử từ Option bằng while let, nhưng ở mỗi vòng lặp lại giữ giá trị cũ trong biến trạng thái; chương trình dừng sớm dù nguồn vẫn còn dữ liệu chưa lấy.
Một vòng for dùng trực tiếp Vec<String> làm nguồn, sau đó mã cố sử dụng lại Vec để in thống kê; compiler từ chối vì vòng lặp đã tiêu thụ quyền sở hữu collection.
Một vòng loop trả kết quả bằng break value trong một nhánh và break không kèm giá trị ở nhánh khác; compiler không thống nhất được kiểu kết quả cho vòng lặp.
Một thuật toán tìm kiếm dùng hai vòng lặp lồng nhau và break ở vòng trong khi phát hiện mục tiêu; vòng ngoài vẫn tiếp tục chạy, khiến chức năng trả về bản ghi không phải lần xuất hiện đầu.
Một nhánh if let kiểm tra Some(String) bằng cách lấy nội dung ra rồi phía sau vẫn muốn dùng nguyên Option<String>; compiler từ chối vì phần tử đã bị chuyển quyền sở hữu.
Một hàm kiểm tra các điều kiện kết hợp phép && với lời gọi có side effect; một nhánh không thực thi hàm thứ hai vì short-circuit, làm log đếm số lần kiểm tra khác dự kiến.
Một parser dùng match để bắt String bằng wildcard _ sau khi thêm nhiều mẫu chi tiết; một nhánh mới được đặt dưới wildcard không thể được chọn và lỗi logic bị che trong lần refactor.
Một hàm chuyển String sang hàm log bằng tham số nhận String, rồi tiếp tục dùng biến nguồn trong lệnh hiển thị; compiler báo use of moved value sau lời gọi hàm.
Một bộ tính tổng dùng biến i32 trong hai phép tính liên tiếp dù đã truyền giá trị cho hàm khác; tác giả nhầm lẫn khi so sánh trường hợp Copy của i32 với move của String.
Một hàm xử lý Vec<String> nhận collection theo giá trị mặc dù chỉ cần đọc độ dài; sau lời gọi, đoạn mã tại caller không thể tiếp tục dùng Vec mà vẫn muốn hiển thị danh sách cũ.
Một ứng dụng nhân bản cả Vec chứa dữ liệu nhiều MB ở mỗi bước xử lý để tránh lỗi ownership; bộ nhớ tăng mạnh trong production dù bước nghiệp vụ chỉ cần đọc danh sách.
Một cấu trúc Box<Record> được chuyển sang worker xử lý rồi phía gọi vẫn muốn truy cập dữ liệu được box; compiler từ chối vì Box cũng có ngữ nghĩa chuyển quyền sở hữu.
Một closure được tạo với move để chạy sau trong một callback, sau đó hàm bao quanh cố sửa String đã capture; quyền sở hữu được chuyển vào closure khiến lời gọi phía sau không hợp lệ.
Một người học cố derive Copy cho struct chứa trường String; biên dịch thất bại dù struct còn lại toàn số nguyên và người học nghĩ Copy chỉ tạo bản sao địa chỉ.
Một struct tự triển khai Drop để ghi log khi hết vòng đời, sau đó được yêu cầu derive Copy; compiler không chấp nhận kiểu vừa có destructor vừa được sao chép ngầm.
Một nhóm chuyển một bộ đệm vào thread bằng closure move rồi cố đọc bộ đệm ở thread gọi; Rust chặn sử dụng sau khi sở hữu đã được chuyển sang closure.
Một hàm định dạng đơn hàng nhận &String nhưng bên sử dụng có &str lấy từ một string literal; API trở nên khó dùng dù hàm chỉ cần nội dung chuỗi để in.
Một hàm lấy tham chiếu &String từ biến String được tạo ngay trong thân hàm và trả về cho caller; compiler không cho tham chiếu thoát ra vì giá trị gốc bị hủy khi hàm kết thúc.
Một API trả &str trỏ vào phần của chuỗi tạm được tạo bằng format!, sau đó caller giữ kết quả; việc thiếu chủ sở hữu sống đủ lâu khiến mã không vượt qua kiểm tra lifetime.
Một đoạn mã giữ &user.name để in sau, đồng thời muốn gán String mới cho user.name trước khi in; borrow checker từ chối sửa trường còn bị mượn bất biến.
Một hàm lấy &mut Vec để thêm phần tử, nhưng trong cùng phạm vi còn một &Vec được dùng ở đoạn cuối; compiler không cho mutable borrow chồng lấp với immutable borrow đang hoạt động.
Một hàm cố tạo hai tham chiếu &mut tới cùng một phần tử Vec để tăng hai bộ đếm; bộ biên dịch chặn hai mutable alias dù chương trình không dùng đa luồng.
Một ứng dụng lấy tham chiếu tới phần tử đầu Vec rồi gọi push để thêm dữ liệu và sau đó in phần tử đã mượn; compiler chặn thao tác vì Vec có thể phải cấp phát lại.
Một người học thấy borrow checker cho phép sửa Vec sau khi tham chiếu chỉ đọc đã được dùng lần cuối, nhưng cùng thao tác lại lỗi khi chuyển lệnh in tham chiếu xuống cuối hàm.
Một hàm tìm phần tử lớn nhất nhận một Vec theo tham chiếu và muốn trả về tham chiếu của phần tử, nhưng lại trả về tham chiếu đến biến tạm phát sinh trong một nhánh.
Một hàm longest nhận hai &str và trả một &str có lifetime phụ thuộc đầu vào; compiler yêu cầu làm rõ quan hệ lifetime vì kết quả có thể trỏ vào một trong hai chuỗi.
Một struct Preview chứa &str của dữ liệu hiển thị, nhưng đối tượng Preview được đưa ra khỏi block trong khi String nguồn được tạo ở block đó; borrow checker từ chối object sống lâu hơn dữ liệu được mượn.
Một lập trình viên thêm ký hiệu lifetime 'static vào kiểu kết quả để mong sửa lỗi borrow, dù giá trị thực lấy từ buffer nhập tạm; compiler vẫn báo không thể coi dữ liệu ngắn hạn là tĩnh.
Một hàm cần xử lý riêng hai nửa không giao nhau của một slice dưới dạng mutable references; cách tự tạo hai vùng qua phép cắt liên tiếp bị compiler xem là các khoản mượn chồng nhau.
Một bộ đọc UTF-8 cắt &str theo một range byte lấy từ chỉ số người dùng nhập; khi chỉ số rơi giữa nhiều byte của một ký tự, chương trình panic dù chỉ số vẫn nhỏ hơn độ dài byte.
Một hàm có &mut Account và muốn chuyển trường account.name dạng String ra ngoài mà không thay thế dữ liệu; compiler từ chối di chuyển trường không Copy qua tham chiếu mượn.
Một hàm dùng Option<String> để giữ thông báo chưa xử lý nhưng cố chuyển String ra khỏi struct bằng cách mượn &mut; việc lấy giá trị hiện tại để lại trạng thái trống chưa được mô hình hóa rõ.
Một chương trình gọi drop lên String sau khi tạo tham chiếu sẽ còn được in ở cuối hàm; compiler báo không thể hủy chủ sở hữu trong khi dữ liệu vẫn còn được mượn.
Một ứng dụng dùng Rc cho đối tượng cấu hình chia sẻ rồi cố gửi Rc đó qua std::thread::spawn; compiler chặn vì khả năng chia sẻ ownership kiểu này không đáp ứng yêu cầu an toàn giữa các thread.
Hai node dùng Rc<RefCell<Node>> và trỏ mạnh vào nhau; sau khi toàn bộ biến ở hàm tạo bị hủy, thông tin debug cho thấy Drop của node không bao giờ được gọi.
Một lớp cấu hình dùng RefCell để sửa dữ liệu qua tham chiếu bất biến; hai lời mượn mutable xảy ra chồng nhau trong runtime làm chương trình panic dù vẫn biên dịch.
Một nhóm đổi Rc sang Arc để dùng cùng cấu trúc từ nhiều thread rồi cho rằng đã có thể sửa Vec bên trong Arc tự do; mã vẫn không có cơ chế đồng bộ thay đổi dữ liệu.
Một ứng dụng giữ MutexGuard khi gọi một hàm tiếp tục khóa chính Mutex; chương trình đôi khi bị treo vì phạm vi giữ khóa lớn hơn người viết nhận ra.
Một hàm nạp dữ liệu lưu Vec với capacity ban đầu 100 nhưng coi capacity bằng số phần tử hợp lệ; khi đọc vec[0] ngay sau with_capacity, ứng dụng panic vì length vẫn bằng 0.
Một job lọc sự kiện gọi Vec::remove(0) hàng trăm nghìn lần và thấy CPU tăng mạnh; nhóm tưởng remove đầu danh sách có chi phí giống pop lấy phần tử cuối.
Một parser dùng Vec::retain để bỏ bản ghi không hợp lệ nhưng closure còn muốn thay đổi chính Vec đang được retain; compiler báo borrow conflict vì tham chiếu mutable chồng nhau.
Một bộ đếm từ dùng HashMap<String, usize>, nhưng với từ khóa đầu tiên hàm get trả None rồi đoạn mã unwrap trực tiếp; chương trình panic ở bản ghi mới chưa từng xuất hiện.
Một bộ đếm dùng map.insert(key, 1) cho mọi lần từ khóa xuất hiện; các từ xuất hiện nhiều lần vẫn chỉ có giá trị 1 vì trạng thái cũ bị thay thế.
Một nhóm lưu kết quả HashMap rồi so thứ tự iterator với snapshot đã ghi từ lần chạy khác; test thất bại không ổn định vì thứ tự duyệt map không được bảo đảm.
Một API báo cáo cần liệt kê điểm sinh viên theo mã tăng dần nhưng dùng HashMap và in trực tiếp các khóa; khách hàng nhận thứ tự khác nhau ở mỗi lần chạy mà không có lỗi dữ liệu.
Một hàm mượn &mut HashMap để thêm bản ghi rồi tiếp tục giữ tham chiếu tới giá trị vừa lấy ra từ map trong một lần insert khác; borrow checker ngăn thay đổi map khi còn khoản mượn cũ.
Một CLI lưu username kiểu String trong HashMap và dùng tham chiếu &str để tra cứu; developer nhân bản mọi query String vì không nhận ra khác biệt giữa sở hữu key và kiểu mượn tra cứu.
Một chương trình xử lý UTF-8 dùng String::len để giới hạn số ký tự tên; tên có dấu vượt giới hạn byte dù số ký tự người dùng nhìn thấy vẫn hợp lệ.
Một hàm xây chuỗi kết quả trong vòng lặp bằng cách clone String ở mỗi bước; chương trình chạy nhanh với dữ liệu ngắn nhưng cấp phát nhiều bộ nhớ khi xuất báo cáo lớn.
Một generator đọc các dòng tệp được viết bằng iterator map, nhưng không có bước tiêu thụ iterator; nhóm ngạc nhiên vì callback biến đổi không hề chạy dù trình biên dịch không báo lỗi.
Một pipeline dùng .filter rồi .enumerate để gắn vị trí dòng gốc cho bản ghi; sau khi lọc, số thứ tự được đánh lại và không còn trùng với số dòng trên tệp đầu vào.
Một hàm biến Vec thành iterator với into_iter rồi muốn dùng lại Vec để in kết quả; compiler từ chối vì ownership đã được tiêu thụ bởi iterator.
Một hàm cập nhật mọi phần tử Vec cần lấy mutable references nhưng vô tình dùng iter để duyệt; compiler từ chối gán vào dữ liệu qua tham chiếu chỉ đọc.
Một pipeline collect kết quả map vào HashMap nhưng khóa từ nguồn có thể trùng; bản ghi xuất hiện sau ghi đè bản trước và tổng số phần tử ít hơn số bản ghi đầu vào.
Một chương trình gom các cặp giá trị bằng collect nhưng không chú thích kiểu collection đích; compiler không suy luận được kiểu do nhiều collection hỗ trợ FromIterator.
Một mô hình đơn hàng dùng ba bool is_paid, is_shipped và is_cancelled, cho phép tạo trạng thái vừa hủy vừa giao; nhiều nhánh xử lý phụ thuộc tổ hợp cờ thiếu kiểm soát.
Một ứng dụng biểu diễn trạng thái thanh toán bằng enum, sau khi thêm trạng thái Refunded thì một nhánh match cũ không còn bao phủ tất cả biến thể và build thất bại.
Một hàm nhận Option<Customer> rồi dùng unwrap vì kỳ vọng dữ liệu luôn có; khi người dùng nhập ID chưa tồn tại, toàn bộ CLI panic thay vì thông báo không tìm thấy.
Một service trả Result<T, E> nhưng caller dùng let _ = để bỏ kết quả ghi tệp; hệ thống tiếp tục thông báo thành công dù ổ đĩa hết chỗ và ghi dữ liệu thất bại.
Một hàm mở tệp rồi parse dữ liệu trả Result, nhưng nhánh cấp trên cần chuyển nhiều loại lỗi về chung một kiểu; khi thêm toán tử ?, compiler báo thiếu phép chuyển đổi lỗi phù hợp.
Một CLI dùng expect cho mọi lỗi nhập, lỗi mạng và lỗi tệp; người dùng nhận panic message giống nhau ở tất cả trường hợp và không biết có thể thử lại hay phải sửa dữ liệu.
Một API dùng String biểu diễn cả mã khách hàng và mã đơn hàng, khiến hàm vô tình nhận nhầm hai loại ID mà compiler vẫn thấy chúng có cùng kiểu.
Một struct Order cần cập nhật một trường bằng struct update syntax nhưng bản sao cũ còn phải dùng trường String không Copy; compiler báo đã chuyển ownership của trường sang bản ghi mới.
Một thư viện định nghĩa trait Display cho kiểu domain và dùng println! với formatter khác; báo cáo lỗi vì formatter yêu cầu Debug mà kiểu đó chỉ triển khai Display.
Một generic function gọi clone trên giá trị T nhưng không khai báo trait bound thích hợp; compiler từ chối do không bảo đảm mọi kiểu T đều có hành vi nhân bản.
Một hàm giữ danh sách đối tượng đa hình qua trait object, nhưng trait có method trả Self và không bị ràng buộc Sized thích hợp; compiler không thể tạo dyn Trait như code dự kiến.
Một module con định nghĩa struct và field chỉ dùng nội bộ, còn main cố khởi tạo struct bằng struct literal từ bên ngoài module; trình biên dịch chặn quyền truy cập dù tên kiểu được đánh dấu pub.
Một dự án tách chức năng thành module con, nhưng path dùng crate:: và super:: bị thay thế không nhất quán khi chuyển file; các test bên trong module tìm không thấy hàm dù mã hàm vẫn tồn tại.
Một bài test gọi hàm private từ integration test nằm trong thư mục tests, nhưng unit test đặt trong module cùng package lại truy cập được; nhóm chưa phân biệt biên giới riêng tư của module với public API của crate.
Một test kiểm tra số âm gây panic bằng should_panic, nhưng một panic khác phát sinh trước điểm cần thử cũng làm test báo thành công và che mất lỗi thật.
Một doc test trong phần mô tả API dùng ví dụ với import đường dẫn cũ; cargo test ở máy sạch thất bại dù các unit test nguồn hiện tại đều xanh.
Một nhóm thay đổi code Rust và chạy cargo check thành công nhưng không chạy test hay thực thi chương trình; lỗi logic ở nhánh ghi tệp vẫn không được phát hiện khi phát hành.
Một tiện ích lưu dữ liệu của mình qua Result nhưng hàm main không xử lý lỗi trả về đúng cách; người dùng thấy exit code thành công dù một bước quan trọng đã thất bại.
Một struct giữ tài nguyên tệp được thiết kế để đóng bằng Drop; trong ca lỗi, nhóm giữ chủ sở hữu trong một collection sống đến khi chương trình kết thúc nên tài nguyên không được nhả ở thời điểm mong muốn.
Một ứng dụng chạy đúng trên máy phát triển nhưng cargo test trên CI dùng các dependency được cập nhật gián tiếp vì không kiểm soát Cargo.lock phù hợp; kết quả và cảnh báo khác nhau giữa hai môi trường.
Một chương trình dùng std::env::set_var trong thư viện đã nâng Edition 2024, nhưng tác giả gọi hàm như thao tác an toàn tuyệt đối trong mã chạy nhiều thread; compiler yêu cầu đánh giá lại ràng buộc an toàn của môi trường tiến trình.
Một bộ báo cáo cần in các khóa đơn hàng theo thứ tự tăng dần, nhưng bản triển khai dùng HashMap trong khi một công cụ tương tự dùng BTreeMap; snapshot thứ tự của hai luồng không khớp dù tập khóa và giá trị tương đương.
