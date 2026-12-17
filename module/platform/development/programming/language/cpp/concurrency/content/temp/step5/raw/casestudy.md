Một ứng dụng C++ tạo std::thread để ghi log nhưng thoát khỏi scope khi thread còn joinable; chương trình bị terminate chỉ trên nhánh ném ngoại lệ.
Một dịch vụ tạo thread mới cho từng kết nối mạng, khi đạt hàng nghìn kết nối thì chi phí stack và chuyển ngữ cảnh vượt thời gian xử lý thực tế.
Một lambda chạy trên worker bắt tham chiếu tới biến cục bộ của hàm gọi rồi được detach; worker đọc dữ liệu sau khi stack frame đã kết thúc.
Một controller giữ handle std::thread nhưng không có kế hoạch join hay detach trong destructor; tiến trình dừng đột ngột khi người dùng đóng màn hình sớm.
Một ứng dụng detach worker để shutdown nhanh nhưng worker vẫn truy cập database pool và logger đã bị hủy khi chương trình kết thúc.
Một worker ném exception vượt khỏi hàm entry của std::thread, khiến toàn bộ tiến trình bị terminate dù caller dùng try/catch quanh việc tạo thread.
Một chương trình move đối tượng chứa thread handle sang vector, nhưng đường cleanup cũ vẫn gọi join lên handle đã được chuyển và phát sinh lỗi trạng thái.
Một callback chạy trên worker gọi join lên chính thread hiện tại trong nhánh retry; ứng dụng bị kẹt hoặc ném lỗi chỉ khi tín hiệu lỗi xuất hiện.
Một dịch vụ C++20 dùng std::jthread nhưng worker không quan sát stop token, khiến destructor chờ vô hạn trong lúc shutdown khi kết nối mạng ngừng phản hồi.
Một CLI dùng jthread đọc socket blocking, nhưng người dùng bấm Ctrl+C chỉ đặt stop request và không đánh thức hoạt động I/O đang bị chặn.
Một hàng đợi chạy callback trên thread pool nhưng owner đã bị hủy trước khi task được lấy ra, tạo use-after-free chỉ khi backlog tăng nhanh.
Một worker giữ pointer tới phần tử trong std::vector; khi thread chính thêm phần tử khiến vector tái cấp phát, callback dùng địa chỉ đã mất hiệu lực.
Một đối tượng đặt lambda bắt this vào hàng đợi bất đồng bộ rồi được giải phóng ngay sau enqueue, làm lỗi crash phụ thuộc tốc độ thực thi của worker.
Một ứng dụng lấy std::thread::hardware_concurrency làm số worker tuyệt đối, nhưng môi trường máy ảo và container không phản ánh chính xác CPU quota khả dụng.
Một pipeline xử lý ảnh tách mỗi pixel thành task riêng, khiến chi phí tạo task, enqueue và đồng bộ vượt quá thời gian tính toán từng pixel.
Một pool hỗn hợp chạy cả tác vụ CPU nặng và gọi I/O blocking; khi hệ thống tải file đồng loạt, các tác vụ phản hồi nhanh bị đói worker.
Một component tạo nhiều thread nhưng chỉ giữ handle của thread cuối; khi shutdown vẫn còn những thao tác ghi chưa được join hoặc xác nhận hoàn tất.
Một API nhận functor chạy sau trên worker nhưng chỉ lưu tham chiếu tới object caller, trong khi tài liệu không nêu yêu cầu vòng đời của object.
Một thread pool dùng thread_local để cache dữ liệu theo người dùng; thread được tái sử dụng cho phiên khác khiến nội dung cache của phiên cũ còn tồn tại.
Một thread_local object có destructor gọi singleton logger, nhưng thứ tự phá hủy lúc kết thúc tiến trình làm logger không còn hợp lệ khi thread kết thúc.
Một bộ điều phối gửi stop request cho thread cha nhưng các task con không nhận tín hiệu này, vẫn tiêu thụ CPU sau khi người dùng hủy toàn bộ công việc.
Một callback ghi lại địa chỉ của object worker trước khi object bị move, rồi tiếp tục dùng địa chỉ cũ để truy cập trạng thái xử lý của công việc mới.
Một ứng dụng cập nhật UI model từ hai worker mà không có cơ chế đồng bộ hoặc dispatch lên UI thread; giao diện đôi khi hiển thị trạng thái kết hợp không nhất quán.
Một chương trình nhiều thread gọi push_back trên cùng std::vector không khóa; heap corruption chỉ tái hiện khi dữ liệu lớn và lịch chạy hai thread trùng nhau.
Một worker đặt biến bool hoàn tất còn thread giám sát đọc liên tục không khóa; bản Release đôi khi lặp vô hạn dù tác vụ phía worker đã kết thúc.
Một cache dùng std::unordered_map chung cho reader và writer; reader giữ iterator khi writer cập nhật cấu trúc map và nhận dữ liệu sai hoặc crash.
Một đối tượng có ba field được producer cập nhật lần lượt, consumer đọc không đồng bộ và đôi khi thấy các field thuộc hai phiên bản khác nhau.
Một hàng đợi bảo vệ pop bằng mutex nhưng kiểm tra empty ở ngoài critical section; dưới tải cao hai consumer cùng tin rằng có phần tử cuối.
Một thư viện dùng volatile cho cờ giao tiếp giữa các core và coi đó là thay thế cho atomic hoặc mutex; lỗi chỉ xuất hiện ở mức compiler optimization cao.
Một chương trình gọi size của vector trong lúc thread khác thêm phần tử, tin rằng thao tác đọc kích thước không thể gây data race với push_back.
Một API trả reference tới object bảo vệ bằng mutex rồi nhả khóa trước khi caller dùng reference; object có thể bị worker khác chỉnh sửa trong khoảng đó.
Một hệ thống quản lý cây dữ liệu trong memory cho nhiều reader đọc song song, nhưng writer xóa node khiến một reader đang duyệt dereference pointer đã free.
Một logger tăng biến đếm thông thường từ nhiều thread, dẫn đến dashboard báo số dòng log thấp hơn số record thực mặc dù mỗi lần ghi đều thành công.
Một cache cho phép tạo giá trị thiếu trong nhánh đọc; nhiều thread cùng gặp cache miss rồi insert vào unordered_map đang được dùng chung không khóa.
Một service cho phép cập nhật object cấu hình đang được nhiều worker đọc; một request nhận kết hợp giữa host mới và token cũ của cùng cấu hình.
Một thuật toán cộng kết quả song song vào biến accumulator toàn cục không khóa, khiến tổng bị thiếu dù mỗi task đã tính đúng phần riêng của mình.
Một API trả pointer tới buffer nội bộ tĩnh, các thread gọi gần nhau làm dữ liệu trả về bị ghi đè trước khi caller kịp sao chép nội dung.
Một thread giữ pointer tới memory-mapped region trong khi thread quản lý đóng mapping; lỗi bus xảy ra khi reader tiếp tục truy cập địa chỉ cũ.
Một nhóm khóa riêng từng getter của ba field nhưng phép tính nghiệp vụ yêu cầu snapshot nhất quán; consumer vẫn đọc ra ba phiên bản trạng thái khác nhau.
Một ứng dụng dùng mutex bảo vệ danh sách nhưng gọi callback của plugin ngay dưới khóa; plugin quay lại cùng API và làm hệ thống bị self-deadlock.
Một thư viện có hai mutex cho cache và database, một luồng lấy khóa cache trước trong khi luồng khác lấy database trước; deadlock chỉ xuất hiện khi tải cao.
Một module dùng lock_guard rồi gọi helper cũng lấy cùng mutex không recursive; đường lỗi mới thêm khiến request bị khóa khi callback gọi ngược lại.
Một nhóm chuyển sang recursive_mutex để tránh tự khóa nhưng callback cùng thread có thể thấy object đang được sửa dở dang và phá vỡ invariant dữ liệu.
Một dịch vụ giữ mutex bảo vệ trạng thái đơn hàng trong khi gọi HTTP API ngoài; khi mạng chậm toàn bộ worker khác phải đợi dù logic cập nhật rất ngắn.
Một ứng dụng dùng shared_mutex để cho nhiều reader chạy đồng thời, nhưng writer thường phải chờ lâu khi các request đọc liên tục vào cùng một cache.
Một hàm tra cứu giữ shared_lock rồi muốn nâng lên exclusive lock để thêm kết quả thiếu; hai thread đọc cùng lúc khiến cả hai không thể tiến triển.
Một thư viện gọi callback do user đăng ký ngay trong khi đang giữ mutex nội bộ; callback chờ future của tác vụ khác cần chính mutex đó để hoàn thành.
Hai giao dịch chuyển tiền cần khóa hai tài khoản nhưng lấy mutex theo thứ tự tài khoản nguồn rồi đích; hai giao dịch ngược chiều làm deadlock.
Một routine cần khóa đồng thời ba mutex và đang lấy qua nhiều lock_guard lồng nhau; đường gọi mới đảo thứ tự hai khóa và gây deadlock hiếm.
Một hàm tạo unique_lock ở chế độ defer_lock, nhưng nhánh validate mới được thêm truy cập dữ liệu dùng chung trước khi thực sự gọi lock.
Một queue dùng một mutex chung cho enqueue và chạy callback công việc, khiến producer bị chặn trong toàn bộ thời gian worker xử lý tác vụ chậm.
Một cache phân khóa theo bucket để giảm contention, nhưng bước rehash đổi cấu trúc cả bảng không có giao thức khóa chung với các reader đang truy cập.
Một đối tượng có nhiều field được bảo vệ bởi mutex nhưng hàm copy tự viết chỉ khóa từng field riêng, làm snapshot copy chứa trạng thái bị thay đổi giữa chừng.
Một thư viện chuyển object đang được worker tham chiếu sang vị trí mới dù object chứa mutex; các reference cũ tiếp tục được dùng với vùng nhớ không còn hợp lệ.
Một chương trình liên tục gọi try_lock trong vòng lặp bận khi không lấy được khóa, CPU tăng tối đa nhưng throughput và độ công bằng giảm đáng kể.
Một service dùng lock_guard quanh biến đếm rồi chờ future.get khi vẫn giữ khóa, trong lúc producer của future phải lấy cùng khóa để đặt kết quả.
Một luồng xử lý lấy hai mutex thủ công rồi ném exception giữa chừng; một nhánh cleanup bỏ quên unlock khiến các request tiếp theo kẹt sau lỗi.
Một hệ thống có quy tắc thứ tự khóa trong tài liệu nhưng chức năng quản trị vừa thêm chưa tuân theo; deadlock chỉ xảy ra khi request admin trùng luồng đồng bộ.
Một logger định dạng chuỗi và ghi ổ đĩa trong lúc giữ mutex toàn cục; khi filesystem chậm, tất cả worker khác bị chặn dù log của họ rất nhỏ.
Một nhóm giảm số lần tranh khóa bằng nhiều mutex nhỏ nhưng p99 latency lại tăng vì một nghiệp vụ cần đi qua nhiều critical sections với thứ tự khác nhau.
Một hàng đợi producer-consumer dùng condition_variable, nhưng producer kiểm tra capacity rồi nhả mutex trước khi push nên nhiều producer vượt giới hạn.
Một consumer dùng condition_variable.wait không kèm predicate; một wakeup giả làm worker lấy dữ liệu từ queue đang rỗng và phát sinh lỗi.
Một producer notify_one trước khi consumer vào wait, nhưng consumer không kiểm tra queue đã có task; công việc tồn tại mà worker vẫn ngủ vô thời hạn.
Một hệ thống đặt cờ shutdown rồi notify_all, nhưng predicate chờ chỉ kiểm tra queue có dữ liệu; worker thức rồi ngủ lại và tiến trình không dừng.
Một worker chờ condition_variable theo predicate đọc biến được writer thay đổi ngoài vùng đồng bộ phù hợp; ThreadSanitizer báo data race dưới stress.
Một chương trình có bốn consumer và enqueue nhiều task trong một đợt nhưng chỉ phát một notify_one; ba consumer khác ngủ dù backlog đang tăng.
Một queue rỗng phát notify_all mỗi khi có đúng một task, khiến hàng chục thread thức, tranh mutex rồi lại ngủ, gây chi phí lập lịch lớn.
Một ứng dụng dùng wait_for mỗi lần thức và đặt lại cùng khoảng timeout, khiến wakeup giả kéo dài tổng thời gian chờ vượt xa deadline nghiệp vụ.
Một owner hủy condition_variable và mutex khi nhận tín hiệu đóng, nhưng hai consumer vẫn đang bị blocked trong wait và chưa hoàn tất shutdown.
Một worker lấy reference tới phần tử queue trong vùng khóa rồi thả khóa trước khi sử dụng; consumer khác đã pop phần tử đó và hủy vùng nhớ.
Một hàng đợi chia sẻ cho hai loại task, nhưng predicate của worker chỉ kiểm tra loại thứ nhất; task loại thứ hai bị bỏ đói dù notification vẫn tới.
Một worker phải chờ cả data-ready hoặc stop, nhưng code chỉ kiểm tra flag data-ready còn stop được cập nhật ở một nơi không tuân theo cùng giao thức.
Một producer đợi điều kiện queue có chỗ, nhưng nhánh consumer pop cuối cùng quên notify; queue đã trống mà producer vẫn ngủ sau khi từng bị đầy.
Một nhóm muốn dừng thread đang wait trên condition_variable bằng stop request nhưng không có cơ chế làm waiter thức để kiểm tra trạng thái hủy.
Một dịch vụ nhận task sau khi đã công bố trạng thái shutdown, trong khi worker chỉ drain những task đã có trước tín hiệu; các task cuối bị thất lạc.
Một job tracker báo batch hoàn tất khi atomic running_count về không, nhưng cờ kết thúc và notification không phản ánh thời điểm mọi task thật sự đã cleanup.
Một worker truyền kết quả bằng std::promise nhưng khi hàm xử lý ném exception thì không gọi set_exception; caller chỉ nhận broken promise khi future.get.
Một thao tác có callback thành công và callback timeout đều thử set_value trên cùng promise; khi chúng chạy gần nhau, một callback phát sinh future_error.
Một caller dùng std::future.get hai lần để phục vụ hai consumer nhưng shared state đã được tiêu thụ sau lần get đầu và consumer thứ hai không có kết quả.
Một service phát cùng kết quả cấu hình đến nhiều worker nhưng chỉ truyền một future đơn lẻ, khiến quyền đọc kết quả không tương thích với nhiều consumer.
Một API trả future từ std::async và caller bỏ ngay biến tạm; destructor của future chặn request đến khi công việc thực sự hoàn tất.
Một nhóm gọi std::async không chỉ rõ launch policy và mong tác vụ chạy trên thread mới ngay, nhưng một phiên bản trì hoãn chạy tới lúc wait hoặc get.
Một hệ thống ghi lỗi task vào log rồi thoát callback mà không đặt lỗi vào promise; worker giám sát thiếu ngữ cảnh dù dữ liệu đã không được xử lý.
Một request dùng future.wait_for để giới hạn thời gian nhưng sau timeout vẫn gọi get không điều kiện, khiến request tiếp tục chặn quá giới hạn.
Một scheduler enqueue packaged_task rồi shutdown khi queue chưa được xử lý; future của caller báo broken promise dù task chưa bao giờ chạy.
Một pipeline chờ future theo thứ tự input, nhưng một task chậm ở đầu chặn không cho xử lý các kết quả phía sau đã hoàn tất từ lâu.
Một pool cố định đang chạy toàn task cha chờ future của task con cũng xếp vào pool đó; không còn worker rảnh để chạy các task cần thiết.
Một service giữ hàng nghìn future chứa kết quả lớn sau khi worker xong vì danh sách kết quả không được tiêu thụ hoặc giải phóng đúng thời điểm.
Một module dùng nhiều std::async để chạy những tác vụ rất nhỏ, chi phí lịch chạy và đồng bộ khiến bản song song chậm hơn bản tuần tự.
Một worker tăng atomic counter cho số request đã xử lý và nhóm coi mọi trường dữ liệu bên cạnh cũng được bảo vệ, nhưng data race vẫn xuất hiện ở payload riêng.
Một thread ghi nhiều field trong object rồi đặt cờ ready bằng atomic relaxed, consumer thấy cờ mới nhưng đôi khi nhận các field chưa được công bố nhất quán.
Một nhóm sử dụng atomic store release và load acquire cho cờ kết quả, nhưng consumer đọc dữ liệu trước khi quan sát cờ đồng bộ nên vẫn bị race.
Một producer dùng atomic generation number để phát hành snapshot nhưng reader chỉ đọc số phiên bản ở đầu, bỏ qua việc writer có thể đổi dữ liệu giữa lúc đọc.
Một hệ thống dùng fetch_add relaxed để thống kê số lượng đúng, nhưng developer giả định thao tác này đồng thời bảo đảm thứ tự quan sát của object khác.
Một worker dùng atomic bool relaxed cho tín hiệu dừng nhưng các biến trạng thái thông thường vẫn được ghi ở thread khác không đồng bộ; ThreadSanitizer báo race.
Một ứng dụng dùng seq_cst trên mọi atomic để an toàn, nhưng profiling cho thấy các core tranh cùng cache line và đội chưa đánh giá chi phí ordering riêng biệt.
Một object có hai atomic fields biểu diễn một giao dịch, consumer yêu cầu đọc chúng như một snapshot nguyên tử nhưng đôi khi thấy giá trị mới ở field thứ nhất và cũ ở field thứ hai.
Một hàm dùng compare_exchange_weak đúng một lần để chiếm quyền khởi tạo, nhưng đôi khi thất bại dù giá trị mong đợi chưa bị thread khác thay đổi.
Một loop dùng compare_exchange_strong nhưng biến expected không phản ánh lần thử thất bại theo ý đồ; khi nhiều thread tranh cùng trạng thái, retry kéo dài bất thường.
Một cache công bố object mới bằng atomic pointer exchange rồi free ngay object cũ, trong khi reader có thể đang sử dụng pointer cũ lấy trước đó.
Một stack lock-free pop node bằng CAS, nhưng thread khác đã lấy node ra rồi đưa lại cùng địa chỉ; CAS chấp nhận trạng thái không còn đúng về mặt logic.
Một queue lock-free free node ngay sau khi unlink, nhưng reader khác đang nhìn trường next của node đã bị giải phóng, gây use-after-free hiếm.
Một cấu hình dùng atomic shared_ptr để phát hành object bất biến cho worker, nhưng một thread vẫn sửa in-place các trường trong object đã công bố.
Một developer sử dụng atomic_ref trên field struct, trong khi thread khác vẫn truy cập field này bằng phép đọc ghi thường; hệ thống báo data race dù một nhánh đã atomic.
Một thư viện dùng atomic_ref cho trường có alignment cụ thể nhưng struct được đóng gói packed, chỉ một kiến trúc máy chủ tạo lỗi truy cập bộ nhớ.
Một worker sử dụng atomic wait/notify để nhận state mới, nhưng producer chỉ notify mà không đổi giá trị atomic nên worker không hoàn tất giai đoạn chờ.
Một ứng dụng dùng atomic_flag làm spinlock quanh lời gọi mạng blocking, CPU tiêu thụ tối đa khi thread đang giữ khóa bị hệ điều hành tạm dừng.
Một thread đặt atomic finished thành true rồi tiếp tục truy cập field cuối cùng, trong khi thread giám sát thấy finished và hủy object owner quá sớm.
Một cache triển khai double-checked locking nhưng pointer ở lần kiểm tra đầu là biến thường không đồng bộ; race xuất hiện trước khi đi vào vùng có mutex.
Một thư viện dùng std::call_once để init registry nhưng initializer có thể ném exception; nhiều thread thử lại liên tục và khởi động bị chậm ngoài ý muốn.
Một ứng dụng dùng local static cho singleton thread-safe, nhưng destructor singleton lại gọi đối tượng logging đã bị giải phóng trong giai đoạn shutdown.
Một thread chính truyền cấu hình cho worker trước khi start rồi tiếp tục thay đổi cấu hình sau start mà không đồng bộ; một số worker dùng cấu hình lai giữa hai lần chỉnh.
Một thuật toán đặt atomic fence khi publish buffer nhưng biến được consumer theo dõi không tạo quan hệ đồng bộ cần thiết; lỗi chỉ xuất hiện trên CPU khác máy dev.
Một producer ghi payload rồi tăng atomic generation với release; consumer load acquire nhưng giữ reference tới dữ liệu trong khi producer tiếp tục sửa payload tại chỗ.
Một nhóm thử tối ưu bằng memory_order_consume cho đồ thị pointer nhưng chưa xác định hỗ trợ và ngữ nghĩa thực tế của compiler trên các nền tảng phát hành.
Một service bảo vệ dữ liệu bằng cờ atomic ready dù có hai writer cùng cập nhật payload; hai writer vẫn có thể ghi đồng thời vào các field không atomic.
Một worker nhận ready flag bằng acquire rồi dùng pointer được publish, nhưng owner kết thúc lifetime vùng nhớ ngay sau khi publish trong một callback khác.
Một hệ thống dùng enum trạng thái atomic để chuyển giữa running, stopping và stopped, nhưng một nhánh cleanup bỏ qua trạng thái trung gian khi worker còn tham chiếu tài nguyên.
Một thư viện triển khai sequence lock với version number atomic nhưng reader sao chép object C++ đang bị writer sửa mà không có bảo vệ dữ liệu phù hợp.
Một object dùng reference counter atomic để quyết định delete, nhưng thread khác vẫn có thể tăng counter từ raw pointer sau khi owner cuối đã release.
Một cấu trúc sử dụng hazard pointer để trì hoãn reclaim node, nhưng một nhánh retire chưa nhìn thấy hazard đang hoạt động và free vùng nhớ quá sớm.
Một ring buffer thiết kế cho một producer và một consumer được tái sử dụng với nhiều producer mà không chỉnh protocol; hai producer cùng cập nhật index và mất event.
Một vòng buffer SPSC thay đổi capacity trong lúc chạy, nhưng thread tiêu thụ vẫn giữ pointer tới vùng backing cũ dù các chỉ số head/tail đã atomic.
Một queue nhiều consumer công bố chỉ số tail trước khi producer viết xong nội dung slot, khiến consumer thấy slot đã có phần tử nhưng dữ liệu chưa sẵn sàng.
Một CAS retry loop dưới tranh chấp cao thất bại hàng nghìn lần dù không deadlock; latency tăng mạnh và các thread không nhận cơ hội tiến triển công bằng.
Một đội gọi thuật toán là lock-free rồi giả định mọi thread không thể starvation, nhưng dưới tải một worker gần như không bao giờ hoàn thành thao tác.
Một struct đặt nhiều atomic counters của các worker kề nhau trên một cache line, các biến độc lập vẫn khiến throughput giảm rõ rệt do false sharing.
Một ứng dụng đo độ nhanh của atomic counter trên một thread rồi chọn thay mọi mutex; khi chạy trên nhiều core, cache coherence gây contention lớn hơn dự kiến.
Một service dùng atomic snapshot cho tổng giao dịch ở nhiều field, nhưng dashboard đọc các counter riêng và có lúc tổng các phần không bằng tổng chung.
Một worker giữ std::shared_ptr copy của object cùng các worker khác, nhưng callback lại chỉ giữ raw pointer và tiếp tục sử dụng sau khi mọi owner đã giải phóng.
Một thư viện đặt callback trên thread nền dùng con trỏ tới object được quản lý bằng unique_ptr ở main thread; nhánh error giải phóng object trước callback hoàn tất.
Một module cập nhật map rồi cấp pointer vào entry cho caller, nhưng thread khác xóa entry sau khi mutex nhả; pointer không còn sở hữu vòng đời độc lập.
Một nhóm dùng mutex để bảo vệ quá trình publish pointer nhưng reader truy cập pointer không lấy mutex; việc writer dùng khóa không bảo vệ được đường đọc.
Một service đang chạy nhiều reader trên shared_mutex nhưng sau khi thả shared_lock vẫn gọi phương thức trên reference tới dữ liệu có thể bị writer xóa.
Một hệ thống có cờ atomic chỉ ra dữ liệu đã sẵn sàng và condition_variable để đánh thức worker, nhưng thay đổi predicate và thông báo không theo một giao thức chung.
Một chương trình dùng lock-free queue nhưng cho mỗi phần tử chứa pointer tới stack buffer của producer; queue đồng bộ đúng nhưng dữ liệu mất hiệu lực trước khi consumer đọc.
Một dịch vụ có nhiều thread đọc cấu trúc immutable sau publish, nhưng một hàm lazy-init trường cache mutable vẫn chạy không đồng bộ ở lần đọc đầu tiên.
Một thread pool dùng một queue toàn cục có mutex, chạy nhanh trên bốn core nhưng giảm throughput khi mở rộng lên ba mươi hai core vì thời gian chờ khóa tăng.
Một ứng dụng chia mỗi tác vụ tính toán thành hàng nghìn phần cực nhỏ để tăng song song, nhưng chi phí enqueue và tổng hợp kết quả lớn hơn công việc thực.
Một chương trình tính tổng song song nhưng mỗi phần tử cần lấy mutex để cộng vào accumulator chung; bản nhiều thread chậm hơn phiên bản tuần tự.
Một đội chia dữ liệu thành các khối kích thước không đều; một worker xử lý phần lớn phần tử trong khi các worker khác rảnh từ sớm, khiến CPU sử dụng thấp.
Một ứng dụng dùng std::execution::par để biến đổi mảng, callback cập nhật một cache shared; kết quả chỉ sai trên runtime thật sự thực thi nhiều callback đồng thời.
Một phép biến đổi với parallel unsequenced policy gọi vào hàm có thao tác đồng bộ không phù hợp khi chạy không tuần tự, gây lỗi trên bản vectorized của compiler.
Một chương trình dùng thuật toán song song cho dữ liệu phụ thuộc thứ tự, nhưng callback dựa vào việc được gọi từ trái sang phải giống vòng lặp tuần tự.
Một phép reduce cộng số thực chuyển sang thực thi song song, kết quả khác vài chữ số thập phân so với chạy tuần tự khi thứ tự nhóm phép cộng thay đổi.
Một ứng dụng phân loại sản phẩm trong parallel for_each và chèn kết quả vào unordered_map chung không khóa; chạy tuần tự đúng nhưng khi tăng core thì dữ liệu bị mất.
Một hệ thống dùng chung worker pool cho các phép tính CPU nặng và gọi I/O chặn; khi nhiều file được tải, các request nhẹ bị xếp hàng dù CPU còn rảnh.
Một scheduler dùng work stealing nhưng mỗi task giả định luôn được chạy trên cùng thread để đọc thread_local cache; sau khi bị đánh cắp, tác vụ dùng cache sai.
Một ứng dụng trên máy chủ nhiều socket NUMA cấp vùng nhớ ở một node nhưng phân tác vụ đọc sang node khác; throughput thấp dù thread count bằng số core.
Một pipeline xử lý đồ họa tiếp tục tăng số worker khi CPU chưa đầy, nhưng băng thông bộ nhớ hoặc tài nguyên GPU đã chạm ngưỡng và latency tăng.
Một đội thay mutex bằng atomics cho biến đếm, nhưng thời gian đáp ứng không giảm vì phần tốn chi phí thực tế là truy cập cache line chung và ghi log.
Một hàng đợi không giới hạn nhận công việc nhanh hơn worker có thể tiêu thụ, RAM tăng cho đến khi tiến trình bị kill dù không tìm thấy memory leak.
Một producer chờ bounded queue có chỗ nhưng đang giữ một mutex mà consumer phải lấy để hoàn tất task; khi queue đầy thì toàn bộ pipeline deadlock.
Một pipeline ba tầng có queue riêng ở mỗi stage, stage cuối xử lý chậm trong khi chỉ stage đầu được đo; backlog tích tụ ở các tầng giữa trước khi cảnh báo.
Một hệ thống cần mỗi task chỉ commit một lần, nhưng worker bị dừng sau khi ghi dữ liệu trước khi báo đã hoàn tất; scheduler phát lại task khi restart.
Một thread pool ưu tiên liên tục nhận task quan trọng, khiến task ưu tiên thấp không bao giờ chạy dù trung bình throughput và CPU utilization vẫn cao.
Một worker duy nhất của task queue chờ future của task vừa enqueue vào chính queue, khiến toàn bộ scheduler đứng yên dù không có mutex nào bị giữ.
Một dịch vụ xử lý request cần hai khóa và một promise, nhưng nhánh timeout chỉ nhả khóa mà không đặt kết quả hay exception; caller đợi future mãi.
Một pipeline đệ quy tạo task con rồi chờ kết quả trong pool cố định; mọi worker đều chạy task cha đang chờ nên không còn chỗ thực thi task con.
Một API hỗ trợ hủy công việc bằng stop token nhưng hai caller cùng chờ một task chia sẻ; một caller hủy làm caller còn lại mất kết quả cần thiết.
Một worker thực hiện thao tác có side effect rồi nhận stop request trước khi trả kết quả; caller không biết thay đổi đã commit và có nguy cơ retry trùng.
Một service giải phóng tài nguyên chia sẻ trước khi tất cả worker dừng xong, AddressSanitizer phát hiện use-after-free chỉ ở một số lần shutdown.
Một chương trình đợi condition_variable để biết toàn bộ worker đã đóng, nhưng worker phát tín hiệu hoàn tất trước khi release resource và destructor dọn mutex quá sớm.
Một bộ kiểm thử chạy stress hàng nghìn lần không lỗi, nhưng ThreadSanitizer báo data race giữa cập nhật metrics và đọc metrics trong một luồng ghi log.
Một đội chạy ThreadSanitizer và AddressSanitizer trong các pipeline tách biệt, nhưng lỗi lifetime chỉ xuất hiện khi instrumentation không làm thay đổi lịch chạy.
Một hệ thống thu stack trace một thread lúc deadlock nhưng không lưu thông tin lock ownership hoặc chờ theo thread khác, khiến không xác định được chu trình chờ.
Một stress test producer-consumer dùng sleep ngẫu nhiên nhưng chỉ đo runtime chứ không kiểm tra tính đầy đủ và duy nhất của item; việc mất dữ liệu không bị phát hiện.
Một nhóm viết unit test bằng sleep cố định để chờ worker xong; test thường qua local nhưng bị flaky trên CI bận vì thời gian chờ không gắn với điều kiện hoàn tất.
Một test về future chỉ kiểm tra đường thành công, không thử nhánh worker throw hoặc promise bị hủy; lỗi shutdown production không được test tái hiện.
Một chương trình có race trong khoảng rất hẹp giữa đọc pointer và free, nhưng thêm printf làm thay đổi timing; lỗi biến mất ngay khi bật chẩn đoán.
Một đội thêm log vào từng thao tác lock/unlock để tìm contention, nhưng logger cũng sử dụng cùng mutex khiến trace ảnh hưởng đến lịch thực thi được đo.
Một service thấy p99 latency tăng sau khi đổi shared_mutex, nhưng metric chỉ đo thời gian giữ khóa mà không ghi nhận thời gian phải đợi trước khi lấy khóa.
Một microbenchmark so atomic counter với mutex trên một thread và kết luận mutex đủ nhanh; khi nhiều core cùng cập nhật, chi phí cache coherence làm kết quả đảo ngược.
Một nhóm chọn lock-free spin loop từ benchmark trên máy nhàn, nhưng production có CPU quota và oversubscription khiến thread spin làm nghẽn scheduler.
Một request có deadline end-to-end nhưng từng tầng lại dùng timeout riêng bằng toàn bộ khoảng thời gian; tổng thời gian chờ qua nhiều tầng vượt SLA.
Một worker pool được yêu cầu dừng khi deploy nhưng một task đang chờ I/O không thể hủy, làm thời gian graceful shutdown vượt giới hạn của process manager.
Một ứng dụng xử lý nhiều file song song và gom các future nhưng không gọi get cho tất cả; một file xử lý thất bại mà báo cáo tổng vẫn ghi thành công.
Một hệ thống thay cache chung bằng các bản thread_local để giảm khóa, nhưng cấu hình cập nhật không được truyền tới worker đang sống; kết quả lệch giữa các thread.
Một thư viện gọi callback từ thread bất kỳ nhưng không mô tả thread affinity, ứng dụng UI truy cập trực tiếp widget trong callback và crash ngoài main thread.
Một queue sự kiện dùng nhiều consumer nhưng thứ tự xử lý phải được giữ theo từng tài khoản; khi dispatch song song, giao dịch sau được áp trước giao dịch trước.
Một chương trình chuyển từ một process nhiều thread sang nhiều process để tăng ổn định, nhưng vẫn dùng mutex nội bộ để bảo vệ file chung; các process ghi đè lẫn nhau.
Một service trong container có CPU quota thấp hơn số CPU mà hardware_concurrency báo, tạo quá nhiều worker và liên tục bị throttling dưới tải.
Một nhóm cache kết quả ở nhiều thread và dùng atomic generation để báo cấu hình mới, nhưng thread đọc chỉ nhìn generation sau khi đã lấy pointer dữ liệu cũ.
Một API C++ nhận reference đến dữ liệu caller để xử lý bất đồng bộ nhưng không mô tả thời điểm worker ngừng dùng, khiến caller hủy buffer khi hàm đã trả về.
Một đội thiết kế queue không khóa cho bản firmware nhiều core, nhưng chưa xác định quy tắc phục hồi khi worker crash giữa lúc cập nhật head và payload của slot.
Một ứng dụng dùng std::barrier để đồng bộ nhiều bước mô phỏng nhưng một worker rời vòng lặp sớm khi gặp lỗi; những worker khác tiếp tục chờ phase không bao giờ hoàn tất.
Một chương trình dùng std::latch để chờ tất cả tác vụ startup, nhưng một nhánh worker ném exception trước khi count_down; thread điều phối chờ mãi dù lỗi đã được ghi log.
Một bộ xử lý dữ liệu dùng std::counting_semaphore để giới hạn số tác vụ I/O, nhưng nhánh exception không release permit khiến throughput giảm dần theo các lần thất bại.
Một scheduler dùng binary_semaphore để báo đã có task nhưng queue nhận nhiều task trong một đợt; consumer nhầm semaphore với số lượng item và bỏ sót công việc tồn đọng.
Một dịch vụ nhận SIGTERM trong khi nhiều worker đang chờ khóa và hàng đợi đầy; quy trình shutdown chưa định nghĩa thứ tự ngừng producer, drain queue và đóng resource.
