Một dịch vụ C++ mở tệp cấu hình bằng API C rồi ném exception khi kiểm tra nội dung; nhánh lỗi không gọi fclose khiến số descriptor tăng sau nhiều lần khởi tạo thất bại.
Một lớp quản lý socket gọi close trong destructor nhưng vẫn cho phép copy mặc định; hai instance cùng sở hữu một socket và lần hủy thứ hai có thể đóng nhầm descriptor mới đã được hệ điều hành tái sử dụng.
Một component lưu raw pointer tới buffer cấp phát bằng new[] và destructor dùng delete thay vì delete[]; bản debug đôi khi chạy ổn nhưng bản tối ưu phát sinh hỏng heap khi giải phóng.
Một dịch vụ xử lý ảnh cấp phát bộ nhớ trong constructor rồi gặp lỗi khi khởi tạo bộ giải mã; destructor của object chưa dựng xong không được gọi, làm vùng nhớ đã cấp phát bị thất thoát.
Một thư viện ghi log giữ khóa mutex bằng lock() và unlock() thủ công; exception từ formatter khiến khóa không được nhả và các luồng khác chờ vĩnh viễn ở request tiếp theo.
Một đội thay thao tác khóa thủ công bằng lock_guard nhưng trả về tham chiếu đến dữ liệu được bảo vệ; sau khi RAII guard bị hủy, caller tiếp tục sử dụng tham chiếu ngoài critical section.
Một lớp sở hữu file descriptor và buffer heap cùng lúc; constructor đầu thành công nhưng bước mở file tiếp theo thất bại, khiến nhóm khó xác định tài nguyên nào phải được thu hồi khi xây dựng dở.
Một phương thức cập nhật nhiều cấu trúc dữ liệu trước khi gọi thao tác có thể ném exception; một phần state đã thay đổi khiến đối tượng còn sống nhưng vi phạm invariant ban đầu.
Một destructor cố ghi dữ liệu cuối ra mạng rồi ném exception nếu thất bại; khi destructor chạy trong stack unwinding từ exception khác, chương trình có nguy cơ bị terminate ngoài dự kiến.
Một lớp có virtual method nhưng destructor base không virtual, trong khi client xóa derived object qua base pointer; tài nguyên chỉ có ở lớp derived không được thu hồi một cách xác định.
Một thư viện plugin trả object đa hình qua API nhà máy và client tự dùng delete; object được tạo bởi một runtime hoặc allocator khác, tạo rủi ro không khớp phương pháp cấp phát và giải phóng.
Một công cụ mạng dùng RAII guard để đóng connection, nhưng muốn giữ connection qua callback bất đồng bộ; guard bị hủy khi hàm trả, còn callback chạy sau vẫn dùng handle đã đóng.
Một parser lưu std::string_view đến chuỗi tạm sinh bởi hàm chuẩn hóa đường dẫn; khi parser lưu view vào cấu trúc lâu dài, dữ liệu ký tự không còn thuộc vùng nhớ hợp lệ.
Một lớp giữ tham chiếu tới config object được tạo trong một phạm vi request; lớp được lưu toàn cục để dùng lại, nên request tiếp theo truy cập config đã bị hủy.
Một container giữ pointer tới phần tử của std::vector, sau đó push_back gây reallocation; các pointer cũ được truyền vào pipeline xử lý và tạo lỗi đọc sai không ổn định.
Một UI engine lưu iterator của std::unordered_map để truy cập entity, rồi chèn thêm hàng nghìn entity khiến bảng băm rehash; iterator giữ lại không còn hợp lệ dù khóa ban đầu vẫn tồn tại.
Một ứng dụng đọc file vào vector và tạo std::span tới vùng nhớ bên trong; sau khi vector bị gán sang một buffer khác hoặc bị hủy, span vẫn được một worker sử dụng.
Một lớp cache trả const char* từ c_str() của std::string nằm trong map; khi xóa hoặc sửa phần tử map, client vẫn giữ con trỏ cũ để tạo phản hồi mạng.
Một hệ thống xử lý yêu cầu có scope guard gọi rollback khi thoát sớm, nhưng nhánh commit không đánh dấu giao dịch đã hoàn tất; destructor thực hiện rollback sau khi commit thành công.
Một API mở nhiều tệp trong vòng lặp và đưa raw handles vào vector; lỗi đọc giữa chừng bỏ qua các handle đã mở khiến giới hạn descriptor bị đạt dưới tải.
Một ứng dụng dùng unique_ptr để sở hữu FILE* nhưng giữ default deleter delete; khi destructor chạy, tài nguyên không được đóng bằng thủ tục tương ứng của thư viện C.
Một đội viết custom deleter cho đối tượng kết nối database nhưng deleter tham chiếu tới connection pool cục bộ; khi pool hết vòng đời trước con trỏ, cleanup gọi vào đối tượng đã bị hủy.
Một thư viện GUI có destructor xóa window trên thread worker; API giao diện chỉ cho phép giải phóng ở UI thread nên shutdown đôi lúc treo hoặc gây crash khi nhiều window đóng.
Một component C++ sở hữu hai mutex và acquire theo thứ tự khác nhau trong các phương thức; dù mỗi mutex được gói RAII, hai thread vẫn deadlock khi giữ một khóa và chờ khóa còn lại.
Một chương trình dùng static object để ghi log trong destructor lúc thoát, nhưng logger global đã bị hủy trước đó; thứ tự destruction giữa các translation unit không được kiểm soát.
Một lớp RAII đóng tài nguyên có destructor gọi callback người dùng; callback giữ lại this để xử lý về sau, trong khi đối tượng đang ở giai đoạn hủy và không còn trạng thái hợp lệ.
Một API trả reference đến thành viên của object cục bộ được tạo trong factory; compiler cảnh báo hoặc tối ưu hóa khiến caller đọc dữ liệu không xác định sau khi hàm kết thúc.
Một thư viện định nghĩa copy constructor chỉ sao chép raw pointer của buffer sở hữu, rồi destructor của cả bản gốc và bản sao đều giải phóng cùng địa chỉ bộ nhớ.
Một component dùng placement new để dựng object trong vùng nhớ tự quản lý nhưng gọi delete lên địa chỉ đó; cách phá hủy object không khớp với cách cấp phát storage ban đầu.
Một công cụ benchmark tạo object qua placement new nhiều lần trên cùng storage nhưng không gọi destructor của object trước; tài nguyên nội bộ của các instance bị rò rỉ theo số vòng chạy.
Một hệ thống quản lý tài nguyên sử dụng mã handle có giá trị 0 cũng có thể hợp lệ; RAII wrapper giả định 0 luôn là invalid handle và bỏ sót bước giải phóng trong một số trường hợp.
Một thư viện đóng gói thư viện ngoài có hàm free_buffer riêng, nhưng client dùng std::free trên vùng nhớ do thư viện cấp phát; lỗi chỉ xảy ra ở môi trường dùng allocator khác.
Một API lưu đối tượng tự quản lý bộ nhớ với destructor có thể gọi reentrant callback; callback truy cập cache đang bị dọn dẹp làm giải phóng lặp và mất nhất quán cấu trúc.
Một chương trình xử lý batch ném exception sau khi cập nhật một tập tài nguyên, trong khi cleanup có nhiều nhánh throw tiếp; nhóm chưa xác định đảm bảo basic và strong exception safety cho thao tác.
Một ứng dụng có vòng đời engine, subsystem và worker pool phụ thuộc nhau; destructor của engine giải phóng buffer trước khi worker dừng, khiến tác vụ chưa hoàn tất truy cập bộ nhớ đã được thu hồi.
Một lớp ResourceManager trả raw pointer trỏ đến object được sở hữu bằng unique_ptr; caller tự gọi delete vì hiểu nhầm quyền sở hữu và lần hủy manager sau đó tiếp tục giải phóng object.
Một API nhận unique_ptr<Session> theo giá trị để chuyển quyền sở hữu, nhưng client vẫn sử dụng con trỏ cũ sau std::move mà không kiểm tra trạng thái moved-from của handle.
Một container std::vector<std::unique_ptr<Node>> bị sao chép khi tạo snapshot; chương trình không biên dịch vì object sở hữu độc quyền không hỗ trợ copy theo cách container đang yêu cầu.
Một hàm factory trả std::unique_ptr<Base> nhưng được xây từ new Derived qua custom deleter chuyên biệt; chuyển đổi kiểu làm mất khả năng dùng deleter phù hợp trong signature mà client dự kiến.
Một đối tượng được cấp phát bằng make_unique nhưng API C cần nhận raw pointer và giữ lại sau lời gọi; khi unique_ptr rời scope, thư viện C tiếp tục dùng vùng nhớ đã bị giải phóng.
Một giao diện tích hợp API C cho phép callback giải phóng user_data; client truyền get() từ unique_ptr rồi cả callback và unique_ptr cùng nghĩ mình có quyền xóa vùng nhớ.
Một helper dùng unique_ptr.release() để chuyển resource vào hệ thống khác nhưng hàm nhận resource báo lỗi trước khi tiếp quản; không còn owner nào giải phóng tài nguyên trên đường lỗi.
Một component gọi unique_ptr.reset(ptr) với chính địa chỉ đang được pointer sở hữu; deleter xóa object rồi pointer tiếp tục lưu địa chỉ vừa bị xóa, tạo truy cập không hợp lệ.
Một container giữ unique_ptr tới object chưa hoàn chỉnh tại header, nhưng destructor mặc định sinh inline ở nơi type chưa hoàn chỉnh; client gặp lỗi compile về sizeof incomplete type.
Một thư viện nhúng plugin quản lý tài nguyên hệ điều hành bằng unique_ptr với deleter chứa trạng thái; khi chuyển sang deleter function pointer có thể null, destructor hoạt động sai ở một số cấu hình.
Một hệ thống tạo shared_ptr từ cùng raw pointer hai lần tại hai module khác nhau; mỗi shared_ptr có control block riêng và cả hai đều xóa cùng object khi reference count về không.
Một service truyền shared_ptr vào mọi callback mà không rõ nhu cầu giữ ownership; hàng nghìn nhiệm vụ trong queue nắm giữ kết nối lâu sau khi request đã hoàn tất và làm cạn pool.
Một object cache dùng shared_ptr với custom deleter đẩy resource về pool; pool được hủy trước shared_ptr cuối cùng, khiến deleter sử dụng context không còn tồn tại ở shutdown.
Một lớp Session dùng enable_shared_from_this và gọi shared_from_this ngay trong constructor; object chưa thuộc quyền quản lý của shared_ptr hợp lệ tại thời điểm lời gọi.
Một entity dùng shared_from_this khi được tạo trên stack trong test, nhưng production luôn tạo bằng make_shared; cùng logic hoạt động ở production lại ném bad_weak_ptr trong test.
Một callback giữ shared_ptr tới widget và widget lưu callback đó làm member; reference cycle xuất hiện dù màn hình đã đóng và destructor của widget không bao giờ được gọi.
Một cây đối tượng dùng shared_ptr cả ở cạnh parent và child để thuận tiện truy cập hai chiều; đóng tab không giải phóng bất kỳ node nào vì các liên kết cha–con giữ reference count lẫn nhau.
Một hệ thống message bus lưu subscriber bằng shared_ptr và subscriber giữ lại bus; sau khi stop, chương trình vẫn giữ hàng nghìn handler và lượng bộ nhớ tăng theo số lần kết nối lại.
Một cấu trúc graph lưu shared_ptr ở mọi cạnh, gồm cạnh ngược; chỉ vài cạnh chu trình đủ giữ nguyên cả graph sau khi root bị reset, mặc dù giao diện đã xóa dữ liệu.
Một API truyền weak_ptr tới task queue rồi gọi lock() để lấy shared_ptr; task chỉ kiểm tra expired() ở thời điểm đăng ký nên khi thực thi muộn vẫn dereference con trỏ không còn sở hữu.
Một dịch vụ giữ weak_ptr tới connection và lock trong callback; khi đối tượng hết vòng đời, nhánh xử lý coi đó là lỗi mạng có thể retry vô hạn, dẫn đến queue không được dọn.
Một thread đọc weak_ptr.expired() rồi truy cập raw pointer lấy trước đó; lifetime có thể thay đổi giữa hai thao tác nên kiểm tra không bảo đảm đối tượng còn sống khi sử dụng.
Một dự án dùng use_count() để quyết định chỉ một thread được sửa object; số lượng owner thay đổi đồng thời và code dựa vào con số không tạo được cơ chế đồng bộ dữ liệu.
Một nhóm giả định shared_ptr bảo đảm an toàn khi nhiều thread cùng sửa các trường của object, nên bỏ mutex; shared ownership đúng nhưng race condition vẫn xảy ra ở dữ liệu bên trong.
Một thư viện trả shared_ptr với aliasing constructor trỏ đến field của object chủ; khi reset shared_ptr gốc, field vẫn sống qua alias, gây hiểu nhầm rằng object lớn đã được giải phóng.
Một lớp cache tạo shared_ptr alias đến phần tử của vector thuộc object chủ, rồi vector được resize và relocate; alias còn giữ owner sống nhưng địa chỉ phần tử đã mất tính hợp lệ.
Một API trả shared_ptr<const Config> để khách đọc an toàn, nhưng writer vẫn giữ mutable pointer đến cùng object và cập nhật nó không đồng bộ, khiến snapshot không nhất quán giữa threads.
Một hệ thống đăng ký callback dùng weak_ptr để tránh giữ widget sống, nhưng lambda lại capture this bằng raw pointer cùng lúc; khi widget bị hủy, callback vẫn truy cập field cũ.
Một thư viện dùng make_shared để tiết kiệm allocation và lưu weak_ptr trong registry lâu dài; vùng bộ nhớ cho cả object/control block chưa trả về allocator dù object đã bị destroy.
Một dịch vụ tái tạo rất nhiều shared_ptr từ raw pointer của object do thư viện khác sở hữu; reference counting bị hiểu nhầm thành ownership trong khi object thực tế do module khác giải phóng.
Một hàm tạo shared_ptr trỏ vào object đặt trên stack với default deleter; khi tham chiếu cuối bị hủy, chương trình cố delete vùng nhớ không được cấp phát bằng new.
Một plugin quản lý object qua shared_ptr nhưng callback do plugin cung cấp giữ thêm một shared_ptr tới chính plugin; unload thất bại vì vòng ownership chưa có chính sách cắt liên kết.
Một bộ quản lý asset lưu shared_ptr<Texture> trong map và UI giữ weak_ptr; khi asset được evict, UI không xử lý lock() trả rỗng và vẫn cố truy cập texture trong frame tiếp theo.
Một chương trình dùng atomic shared_ptr để publish state mới, nhưng reader giữ raw reference sau khi thả bản shared_ptr snapshot; dữ liệu bị thay thế và object cũ bị giải phóng trước khi reader kết thúc.
Một API cung cấp tham số shared_ptr<T> theo giá trị cho hàm chỉ đọc một field; số lượng increment/decrement reference count tăng mạnh trên hot path và nhóm chưa xác định nơi thật sự cần sở hữu.
Một lớp Buffer tự quản lý mảng động có destructor và copy constructor, nhưng không định nghĩa copy assignment; thao tác gán giữa hai Buffer dùng phép gán member mặc định và khiến hai object trỏ chung một vùng nhớ.
Một đối tượng quản lý file descriptor được sao chép qua copy constructor mặc định trong hàm trả kết quả; hai instance cùng đóng một descriptor khi lần lượt rời scope và tạo lỗi khó tái hiện.
Một lớp sở hữu bộ nhớ triển khai move constructor bằng cách sao chép địa chỉ nhưng quên đặt pointer của source thành null; cả hai destructor sau đó cố giải phóng cùng allocation.
Một lớp có move assignment trực tiếp delete buffer hiện tại rồi chuyển pointer từ source; khi object được gán move cho chính nó, dữ liệu bị xóa và member giữ địa chỉ không còn hợp lệ.
Một team viết move constructor có thể ném khi cấp phát metadata bổ sung, khiến std::vector chọn sao chép phần tử khi tăng dung lượng và hiệu năng khác dự kiến.
Một lớp khai báo destructor riêng chỉ để ghi log nhưng không khai báo move operations; sau khi đặt trong vector các phần tử lớn, chương trình sao chép dữ liệu nhiều hơn vì move không được sinh như nhóm dự đoán.
Một thư viện có class chứa std::unique_ptr và khai báo copy constructor mặc định; khi code client cố sao chép object, lỗi compile xuất hiện ở member vì ownership chưa có ngữ nghĩa clone.
Một lớp tài nguyên triển khai copy bằng deep copy, nhưng copy assignment xóa dữ liệu hiện hữu trước khi sao chép dữ liệu nguồn; khi cấp phát mới ném exception, đích bị mất dữ liệu ban đầu.
Một API dùng copy-and-swap cho object có nhiều tài nguyên, nhưng swap được định nghĩa có khả năng ném giữa chừng; khi gán thất bại, cả hai object giữ trạng thái không nhất quán.
Một lớp có move constructor đánh dấu noexcept nhưng thân vẫn gọi một hàm có thể ném khi gặp lỗi I/O; chương trình terminate thay vì cho caller bắt exception như dự kiến.
Một component chuyển std::string sang queue bằng std::move rồi tiếp tục kiểm tra nội dung chuỗi cũ để quyết định gửi thông báo; hành vi sau move chỉ được bảo đảm ở trạng thái hợp lệ nhưng giá trị không xác định cụ thể.
Một hàm nhận std::unique_ptr theo giá trị để tiếp quản ownership nhưng đường kiểm tra lỗi chỉ log rồi trả về; caller mong con trỏ còn dùng được sau lời gọi dù ownership đã chuyển.
Một cấu trúc Packet được return by value từ factory, nhóm đếm số lần move bằng log và phát hiện compiler không gọi move constructor do copy elision; bài test phụ thuộc log đó trở nên sai.
Một API dùng std::move trên object local ở câu lệnh return và làm cản trở một số tối ưu NRVO; benchmark thấy số lần move tăng mà lợi ích thực tế không rõ.
Một lớp có thành viên const std::vector lớn, move constructor mặc định không thể move thành viên const theo kỳ vọng; quá trình tạo object mới vẫn sao chép dữ liệu.
Một đối tượng quản lý socket dùng move assignment nhưng quên đóng socket đang được đối tượng đích sở hữu; mỗi lần gán move để thay kết nối làm rò rỉ một descriptor cũ.
Một bộ đệm được giữ bởi vector<Buffer> với move constructor không noexcept và copy bị xóa; khi vector phải reallocate, ứng dụng có bảo đảm exception safety khác so với kiểu copyable.
Một lớp Resource có destructor gọi release và move assignment chuyển giao handle, nhưng không cập nhật cờ owning của nguồn; object đã move tiếp tục release handle ở cuối scope.
Một nhà phát triển dùng std::forward<T> trong hàm thông thường nhận const T&, làm callback được chọn overload khác mong đợi khi truyền lvalue và rvalue qua wrapper.
Một hàm generic nhận forwarding reference rồi lưu std::forward<T>(value) trong field tham chiếu; khi caller truyền temporary, field tồn tại lâu hơn object gốc và trở thành dangling reference.
Một đội thêm constructor forwarding cho lớp StringOwner nhưng chưa loại trừ chính StringOwner khỏi template; overload chuyển tiếp được chọn thay copy constructor cho một số trường hợp lvalue.
Một class lưu unique_ptr và tổ chức operator= bằng cách đổi chỗ hai instance; trong trường hợp custom deleter không hỗ trợ swap phù hợp, khả năng move của lớp bị ảnh hưởng không ngờ.
Một API callback nhận std::function với lambda capture unique_ptr bằng move; wrapper yêu cầu callable copyable nên hàm không thể biên dịch dù closure tự nó có thể di chuyển.
Một pipeline xử lý sự kiện giữ move-only callable trong queue, nhưng worker sao chép task trước khi chạy để giảm thời gian giữ mutex; việc sao chép không hợp lệ với callable sở hữu tài nguyên độc quyền.
Một thư viện C++20 áp dụng std::move_if_noexcept cho kiểu có copy đắt tiền; hệ thống chứng kiến spike CPU vì move constructor không được khai báo noexcept dù về thực tế không ném.
Một lớp tự viết destructor và move constructor nhưng quên move assignment; trong vector và optional, một số thao tác khởi tạo biên dịch còn thay thế giá trị thất bại vì phép gán move bị xóa.
Một service giữ vector<unique_ptr<Connection>> và muốn sao chép toàn bộ pool cho thread mới; không có hợp đồng rõ về shared access hoặc clone nên đoạn code bị compiler từ chối.
Một bộ quản lý tệp dùng state enum để biểu diễn mở, đóng và moved-from; khi move nhiều lần liên tục, cờ trạng thái và handle không đồng bộ làm destructor đóng sai đối tượng.
Một lớp GPUBuffer có move constructor chỉ chuyển địa chỉ CPU mà quên GPU handle; kết thúc scope cả hai object tưởng sở hữu cùng vùng GPU hoặc bỏ sót giải phóng vùng đã chuyển.
Một hàm nhận object bằng const& để lưu lại nhưng caller truyền temporary có move-only payload; code tạo tham chiếu tạm trong phạm vi hàm rồi lưu raw pointer và dùng sau khi temporary bị hủy.
Một lớp sử dụng std::exchange để chuyển handle và reset source về invalid; một nhánh cập nhật trạng thái phụ vẫn đọc source sau move để lấy metadata không còn đáng tin cậy.
Một service gọi std::move lên optional<T> rồi cho rằng optional nguồn đã rỗng; kiểm tra has_value vẫn có thể true, khiến code logic thực hiện cleanup trùng cho payload đã move.
Một API dùng vector::emplace_back để tạo phần tử từ factory trả về temporary, nhưng đo hiệu năng cho thấy tạo object trung gian và move thay vì xây dựng trực tiếp từ các tham số.
Một kiểu move-only có constructor chuyển quyền nhưng vẫn giữ con trỏ back-reference từ object nguồn; sau move, callback của hệ thống phụ vẫn trỏ tới địa chỉ instance trước đó và đọc state đã chuyển.
Một lớp quản lý transaction triển khai destructor rollback mặc định và move constructor chuyển handle, nhưng object nguồn vẫn giữ cờ chưa commit; khi ra khỏi scope, rollback nguồn chạy lên giao dịch đã chuyển cho đích.
Một thư viện cấp phát mảng object bằng malloc rồi truy cập field có constructor phức tạp; vùng storage đã có nhưng vòng đời các C++ object chưa được bắt đầu hợp lệ.
Một chương trình dùng new để tạo object trong shared library và dùng free ở executable; phương thức giải phóng khác cơ chế cấp phát gây hỏng heap chỉ trên một số bản runtime.
Một ứng dụng cấp phát bộ nhớ aligned bằng hàm riêng cho SIMD nhưng giải phóng qua delete thông thường; profiler báo lỗi allocator mismatch sau khi nâng compiler.
Một lớp chứa dữ liệu căn chỉnh 64 byte được tạo bằng custom memory pool không tôn trọng alignment; các lệnh SIMD load yêu cầu căn chỉnh có thể fault trên một số CPU.
Một thư viện generic dùng placement new để dựng object vào storage đã cấp phát, nhưng thay object mà không cân nhắc destructor hoặc quy tắc lifetime; test với object có tài nguyên nội bộ bắt đầu rò rỉ.
Một memory pool tái sử dụng slot từng giữ object kiểu A để dựng object kiểu B; raw pointer đến A còn được một hệ thống telemetry giữ lại và dùng sau khi slot đổi loại.
Một service dùng arena allocator cho toàn bộ request rồi trả std::string_view vào response object được serialize sau khi arena reset; response đọc vùng memory đã bị tái sử dụng.
Một ứng dụng tạo std::pmr::vector bằng monotonic_buffer_resource cục bộ rồi trả vector ra khỏi hàm; tài nguyên cấp phát bị hủy trước khi vector kết thúc vòng đời.
Một hệ thống xây std::pmr::string từ pool của một phiên làm việc, sau đó move string sang queue sống lâu hơn session; allocator trong string đích vẫn phụ thuộc pool đã bị hủy.
Một API dùng polymorphic_allocator với một memory_resource không đồng bộ từ nhiều worker; khi hai thread cấp phát cùng lúc, cấu trúc nội bộ bị race dù container riêng rẽ.
Một memory pool quản lý block theo size class nhưng path cấp phát object lớn bypass pool; thống kê dùng bộ đếm pool nên báo không rò rỉ dù tổng RSS tăng đều.
Một team thiết kế pool trả block về freelist khi object bị destroy, nhưng một callback giữ raw pointer và dùng block sau khi allocator giao cho object khác; lỗi hiển thị như dữ liệu của request khác.
Một ứng dụng sử dụng monotonic_buffer_resource cho workload liên tục nhưng không có điểm reset hay release theo batch; bộ nhớ cứ tăng vì tài nguyên chỉ thu hồi đồng loạt khi resource kết thúc.
Một service cấp phát rất nhiều object nhỏ bằng new/delete mỗi request, CPU profiler cho thấy allocator contention; nhóm đang đánh giá có nên dùng object pool và ranh giới vòng đời pool.
Một container dùng custom allocator nhưng move giữa hai container có allocator không tương thích; thao tác dự kiến chỉ chuyển pointer lại phải cấp phát và move từng phần tử.
Một thư viện dùng allocator_traits để construct object và một nhánh cleanup gọi destructor hai lần trên phần tử đã hủy; AddressSanitizer chỉ báo ở kiểu có heap field.
Một ứng dụng phân bổ vector kích thước cực lớn từ số lượng bản ghi do client gửi, khiến bad_alloc ném trước khi kiểm tra ngưỡng an toàn của thao tác nghiệp vụ.
Một parser cấp phát size bằng cách nhân count với sizeof(Item) trong kiểu nguyên nhỏ; integer overflow tạo buffer nhỏ hơn dữ liệu sẽ ghi và dẫn đến memory corruption.
Một hệ thống cố giải phóng vùng nhớ bằng pointer nằm giữa allocation do client API cung cấp, thay vì địa chỉ base được allocator trả về; heap manager từ chối hoặc báo lỗi.
Một thư viện có quy ước tạo buffer qua C API và trả cả pointer lẫn length; client ghi thêm ký tự kết thúc NUL ngoài length được cấp, gây tràn bộ nhớ một byte.
Một chương trình dùng realloc cho mảng C++ object có constructor/destructor không trivial; thao tác di dời bitwise phá invariant của object, khác với việc move constructor từng phần tử.
Một bộ cấp phát dữ liệu dùng memset để đặt toàn bộ object C++ về zero sau khi khởi tạo; các member như std::vector và vtable bị phá cấu trúc và destructor lỗi khi giải phóng.
Một class tự quản lý bộ nhớ sử dụng memcpy để sao chép toàn bộ object chứa unique_ptr; hai bản có cùng địa chỉ sở hữu và có thể bị double free ở cuối vòng đời.
Một ứng dụng dùng mmap để ánh xạ tệp làm vùng nhớ dữ liệu, rồi gọi munmap trong khi các view và iterator vẫn tham chiếu tới địa chỉ đã ánh xạ.
Một bộ đọc file qua memory mapping giữ pointer giữa hai lần remap; lần map mới có thể trả địa chỉ khác, khiến pointer cũ trở thành dangling dù offset logic không đổi.
Một dịch vụ Windows trao con trỏ được cấp phát bằng COM allocator sang module dùng delete; bộ nhớ bị giải phóng sai họ API và lỗi chỉ xuất hiện khi chuyển qua bản build tối ưu.
Một plugin cung cấp destroy_object riêng nhưng ứng dụng chủ tự delete object đã lấy từ plugin; sau khi unload, destructor hoặc allocator trong module plugin không còn hợp lệ.
Một API nhận ownership của một raw buffer nhưng không nói rõ dùng delete[], free hay hàm release riêng; hai nhóm tích hợp mỗi bên giả định cách giải phóng khác nhau và liên tục gặp lỗi heap.
Một thư viện cấp phát packet buffer từ ring-buffer cố định nhưng trả raw pointer cho consumer dài hạn; khi ring quấn vòng, producer ghi đè dữ liệu consumer còn đang đọc.
Một chương trình nhúng dùng placement new trên storage tĩnh cho nhiều loại message, nhưng thiếu kiểm soát số lượng object đang sống trong vùng; constructor mới ghi đè object trước chưa được hủy.
Một dịch vụ đặt một std::pmr::monotonic_buffer_resource trong stack của request và truyền resource pointer vào object cache toàn cục; đối tượng cache tiếp tục dùng resource sau khi request kết thúc.
Một bộ nhớ được khóa bằng mlock để giữ dữ liệu nhạy cảm trong RAM, nhưng cleanup chỉ free và bỏ qua quy trình xóa bí mật, khiến dữ liệu vẫn còn ở các vùng heap đã trả về.
Một hệ thống C++ thao tác dữ liệu bí mật trong std::string nhiều bản sao; dù một instance được làm sạch, các bản copy hoặc buffer cũ sau reallocation vẫn có thể chứa thông tin nhạy cảm.
Một ứng dụng cấp phát GPU staging buffer theo giao dịch và giải phóng ngay sau khi submit lệnh bất đồng bộ; thiết bị vẫn đang đọc vùng nhớ khi owner phía CPU đã kết thúc vòng đời.
Một pool sử dụng thread-local cache để giảm contention nhưng không có chính sách thu hồi sau spike traffic; tổng bộ nhớ giữ lại tăng theo số thread từng hoạt động dù tải đã giảm.
Một ứng dụng game chạy ổn sau khi mở màn chơi nhưng RSS tăng sau mỗi lần quay về menu; các object đã rời cây scene vẫn được giữ trong registry callback và không xuất hiện ở danh sách UI.
Một dịch vụ chạy ASan trong CI và báo heap-use-after-free tại callback bất đồng bộ; stack trace của lần truy cập và lần free thuộc hai thread, còn nhóm chỉ thử lại theo đường đồng bộ.
Một test có double-free chỉ phát sinh khi vector tăng kích thước; sanitizer chỉ ra hai destructor cùng giải phóng allocation, nhưng lớp wrapper chưa công bố rõ copy/move ownership.
Một thư viện đọc packet theo length từ header và tạo std::span tương ứng, nhưng header không đáng tin được dùng trực tiếp; sanitizer báo heap-buffer-overflow khi length lớn hơn vùng nhớ thực.
Một chương trình dùng std::string_view trỏ tới kết quả tạm của hàm format; UndefinedBehaviorSanitizer không luôn tìm thấy lỗi, còn AddressSanitizer chỉ báo trong một số đường sử dụng.
Một service dùng valgrind và thấy bộ nhớ still reachable khi shutdown, nhưng đội phát triển coi mọi byte còn được giữ là leak; nhóm cần phân biệt cache có owner với tài nguyên không còn đường giải phóng.
Một ứng dụng đo heap profile theo allocation site thấy số byte live tăng đều tại các lời gọi make_shared; dữ liệu profiling chưa phân biệt object còn được business cache giữ hay reference cycle.
Một thư viện xây dựng cây AST có vòng parent-child bằng shared_ptr và leak sanitizer báo nhiều object không giải phóng; nhóm thiếu đường truy owner nào còn giữ các node khi parsing xong.
Một bug chỉ tái hiện trong bản Release có LTO và optimization, còn Debug chạy ổn; raw pointer trỏ vào phần tử container bị invalidated nhưng layout bộ nhớ debug vô tình che lỗi.
Một nhóm phát hiện invalid free sau khi trao buffer giữa DLL và host; log chỉ ghi địa chỉ bị free, chưa lưu thông tin nguồn allocator và ranh giới ownership giữa hai module.
Một pipeline xử lý video giữ queue frame bằng shared_ptr; số frame chờ tăng khi consumer chậm, bộ nhớ tăng không giới hạn dù không có leak theo định nghĩa tài nguyên mất owner.
Một hệ thống truyền raw pointer tới buffer qua lock-free queue, producer tái sử dụng slot quá sớm; consumer đôi lúc đọc dữ liệu của một request mới trên địa chỉ cũ.
Một cấu trúc lock-free stack tái sử dụng node đã pop trong allocator và xuất hiện ABA problem; so sánh địa chỉ thành công dù nội dung node đã được hủy và tái cấp phát.
Một chương trình dùng hazard pointer protocol nhưng rút đăng ký hazard trước khi đọc hết payload; thread khác reclaim node đúng theo metadata và gây use-after-free ở reader.
Một implementation dùng epoch-based reclamation nhưng có một thread giữ epoch quá lâu khi chờ I/O; các node đã retired chưa thể reclaim và memory footprint tăng nhiều giờ.
Một dịch vụ dùng custom allocator đa luồng với freelist không được bảo vệ; dưới load test dữ liệu freelist bị corruption dù mỗi thread chỉ truy cập object riêng của nó.
Một hệ thống giảm overhead bằng cách chia sẻ mutable object từ object pool cho nhiều request; pool trả về object trước khi callback cuối hoàn tất và request mới ghi đè dữ liệu request cũ.
Một thread khởi chạy detached task capture tham chiếu tới local vector; parent function kết thúc trước khi detached task sử dụng vector và crash xuất hiện không ổn định.
Một worker giữ pointer tới object được quản lý bởi main thread; shutdown gọi delete trước khi join worker, khiến task đang chạy sử dụng thành viên của object sau khi destructor hoàn tất.
Một ứng dụng có atomic<bool> đánh dấu object đã đóng nhưng vẫn trả raw pointer cho thread khác; cờ đóng không tự gia hạn lifetime và thread đọc pointer ngay sau lúc owner hủy object.
Một chương trình sử dụng mutex để bảo vệ map nhưng trả iterator ra bên ngoài sau khi nhả khóa; thread khác erase phần tử khiến iterator invalid trong lúc caller vẫn sử dụng.
Một pipeline cố tối ưu bằng reference tới vùng trong deque và sau đó xóa element ở giữa; các reference/iterator có quy tắc invalidation khác vector, gây lỗi trong cơ chế cache vị trí.
Một hệ thống đặt view vào string sau thao tác reserve để giảm copy; khi append làm vượt capacity, view không được cập nhật và parser đọc dữ liệu từ buffer cũ.
Một ứng dụng dùng pointer arithmetic trên vùng cấp phát từ new[] và lưu pointer one-past-end như phần tử hợp lệ; khi dereference ở đường hiếm, sanitizer phát hiện out-of-bounds.
Một bộ đọc file chuyển con trỏ void* từ API C sang kiểu struct C++ không kiểm tra alignment và vòng đời; trên một kiến trúc khác, phép đọc field gây lỗi căn chỉnh.
Một đội dùng placement new tái tạo object trên cùng địa chỉ rồi giữ pointer cũ cho object mới; do quy tắc lifetime và transparent replacement, một số cách dùng pointer không còn hợp lệ.
Một thư viện xây dựng hệ thống event với callback lambda capture reference đến object trong std::vector; sau khi vector reallocate, callback vẫn giữ reference đến object cũ.
Một service theo dõi đồ thị object và phát hiện số lượng object sống không giảm sau request; destructor log đầy đủ nhưng vẫn có buffer tăng do một resource phụ không được ghi nhận trong thống kê.
Một chương trình xử lý file lớn phát sinh out-of-memory dù tổng dữ liệu logic nhỏ; profiler cho thấy fragmentation do allocation nhiều kích thước và pool không trả lại page đã không còn sử dụng.
Một team thêm AddressSanitizer vào build test nhưng không chạy các nhánh stress đa luồng; lỗi race ownership chỉ xuất hiện khi workload song song, cần bổ sung công cụ và kịch bản phù hợp.
Một ứng dụng có leak chỉ khi exception xảy ra trong phần cập nhật cache, còn happy path luôn giải phóng đủ; bộ test không tiêm lỗi cấp phát hoặc throw ở các bước giữa thao tác.
Một nhóm đo số object destructor được gọi và kết luận không leak, nhưng chương trình vẫn giữ các handle hệ điều hành chưa đóng đúng; test chưa kiểm đếm các loại tài nguyên ngoài heap.
Một hệ thống báo cáo leak detector ở shutdown nhưng một số singleton vẫn giữ bộ nhớ cố ý đến khi process kết thúc; nhóm chưa phân biệt tài nguyên còn reachable theo chính sách với leak mất chủ sở hữu.
Một thư viện đồ họa có chu kỳ load/unload plugin liên tục; sau mỗi chu kỳ số allocation live tăng dù object chính đã hủy, cho thấy callback registry và custom deleter của plugin cần được truy dấu.
Một đội nâng cấp toolchain C++ và bật sanitizer trong pipeline, nhưng một số thư viện bên thứ ba không được instrument; báo cáo chẩn đoán bỏ sót nguồn truy cập bộ nhớ và nhóm cần giới hạn kết luận từ các test hiện tại.
