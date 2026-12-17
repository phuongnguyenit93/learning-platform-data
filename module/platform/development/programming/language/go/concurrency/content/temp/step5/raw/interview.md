Bạn giải thích cách Go phân biệt đồng thời với song song và điều kiện phần cứng hoặc runtime nào ảnh hưởng đến hai khái niệm này như thế nào?
Một dịch vụ khởi tạo hàng nghìn goroutine để xử lý yêu cầu, bạn đánh giá chi phí stack, scheduling và tài nguyên kèm theo trước khi quyết định quy mô ra sao?
Bạn phân tích vai trò của goroutine, luồng hệ điều hành và bộ lập lịch Go khi một tác vụ phải chờ I/O như thế nào?
Khi cấu hình GOMAXPROCS, bạn dự đoán ảnh hưởng đến khả năng chạy song song của mã Go và những giới hạn không được tham số này giải quyết ra sao?
Một nhóm tăng GOMAXPROCS nhưng thông lượng không cải thiện, bạn thiết kế phép đo để phân biệt nghẽn CPU, I/O, lock contention và giới hạn dịch vụ ngoài như thế nào?
Bạn giải thích tại sao tạo goroutine không đồng nghĩa với bảo đảm nó được chạy trước câu lệnh tiếp theo trong goroutine gọi như thế nào?
Một hàm main kết thúc khi các goroutine con chưa ghi xong kết quả, bạn thiết kế cách chờ hoàn tất mà không phụ thuộc vào sleep như thế nào?
Khi khởi tạo goroutine trong vòng lặp, bạn kiểm tra cách capture biến và khác biệt theo phiên bản ngôn ngữ Go của module như thế nào?
Một goroutine giữ tham chiếu đến dữ liệu lớn qua closure lâu hơn cần thiết, bạn đánh giá ảnh hưởng đến vòng đời bộ nhớ và cách thu hẹp phạm vi capture ra sao?
Bạn lựa chọn goroutine cho tác vụ ngắn so với gọi hàm đồng bộ khi chi phí điều phối lớn hơn lợi ích đồng thời như thế nào?
Một hàm trả về nhưng goroutine được tạo bên trong vẫn chờ sự kiện không bao giờ đến, bạn xác định trách nhiệm quản lý vòng đời tác vụ như thế nào?
Bạn phân tích rủi ro dùng goroutine làm fire-and-forget cho các thao tác phải bảo đảm hoàn tất như ghi dữ liệu nghiệp vụ ra sao?
Một worker gọi hàm chặn vô hạn, bạn phân biệt việc hủy context với khả năng thực sự ngắt hàm khi thư viện không hỗ trợ cancellation như thế nào?
Bạn lựa chọn cách giới hạn số goroutine hoạt động khi tốc độ nhận request cao hơn khả năng xử lý thực tế như thế nào?
Một ứng dụng có goroutine liên tục polling trạng thái, bạn chuyển thành cơ chế báo hiệu hoặc chờ sự kiện để giảm CPU rảnh như thế nào?
Bạn đánh giá khi nào runtime.Gosched có thể hữu ích trong chẩn đoán và vì sao nó không thay thế được giao thức đồng bộ đúng như thế nào?
Một lập trình viên dựa vào thứ tự in log từ hai goroutine để kết luận thứ tự dữ liệu, bạn phân tích giới hạn của quan sát này như thế nào?
Bạn mô tả cách phát hiện goroutine leak khi số lượng goroutine tăng đều sau mỗi lượt yêu cầu nhưng số lượng yêu cầu đang chạy không tăng ra sao?
Một tác vụ tạo goroutine rồi trả về channel kết quả cho caller, bạn thiết kế hợp đồng ownership và cancellation để không bị kẹt nếu caller bỏ đọc như thế nào?
Bạn xác định cách tách tác vụ cần chạy đồng thời độc lập khỏi chuỗi thao tác có dependency bắt buộc phải thực hiện theo thứ tự như thế nào?
Bạn giải thích khác biệt giữa unbuffered channel và buffered channel trong điều kiện gửi, nhận và đồng bộ giữa goroutine như thế nào?
Một goroutine gửi vào channel không có người nhận, bạn mô tả trạng thái chặn và các cách phát hiện nguyên nhân khi hệ thống treo như thế nào?
Một consumer nhận dữ liệu từ channel đã đóng, bạn phân biệt giá trị zero và cờ ok của phép nhận hai kết quả như thế nào?
Bạn thiết kế giao thức ai được quyền đóng channel khi có nhiều producer cùng gửi vào một luồng dữ liệu như thế nào?
Một worker đóng channel kết quả trong khi các worker khác vẫn có thể gửi, bạn phân tích nguyên nhân panic và thiết kế điểm đóng tập trung ra sao?
Bạn giải thích vì sao đóng channel đã đóng hoặc gửi vào channel đã đóng không phải cách hợp lệ để thông báo hoàn tất như thế nào?
Một producer cần thông báo rằng không còn phần tử nào nữa, bạn phân biệt đóng channel với gửi một giá trị sentinel theo yêu cầu dữ liệu ra sao?
Bạn chọn hướng truyền dữ liệu qua channel hay bảo vệ state chung bằng mutex khi xây dựng một bộ đếm cập nhật tốc độ cao như thế nào?
Một channel được tạo mà không truyền capacity cho make, bạn giải thích ảnh hưởng của rendezvous giữa sender và receiver ra sao?
Bạn thiết kế buffered channel cỡ nhỏ để tách tốc độ producer và consumer, đồng thời xác định khi nào bộ đệm chỉ che giấu quá tải như thế nào?
Một pipeline có consumer chậm hơn producer liên tục, bạn dự đoán biến động độ dài hàng đợi, latency và áp lực bộ nhớ như thế nào?
Bạn dùng len và cap trên buffered channel để quan sát tồn đọng, đồng thời giải thích giới hạn của các giá trị đó đối với quyết định đồng bộ như thế nào?
Một goroutine nhận channel ở trạng thái nil, bạn giải thích hành vi chặn và cách nil channel được dùng có chủ đích trong select ra sao?
Bạn phân biệt channel chỉ gửi và channel chỉ nhận trong chữ ký hàm để ngăn misuse ở thời điểm biên dịch như thế nào?
Một API trả channel chỉ nhận cho caller, bạn phân tích cách biểu đạt quyền đóng và quyền gửi so với việc trả channel hai chiều ra sao?
Một ứng dụng cần broadcast tín hiệu dừng đến nhiều goroutine, bạn đánh giá ưu điểm và giới hạn của việc đóng channel dùng làm tín hiệu ra sao?
Bạn giải thích vì sao mỗi phần tử gửi trong channel có thể mang struct gồm dữ liệu và lỗi thay vì bắt consumer đọc hai channel riêng như thế nào?
Một goroutine gửi đồng thời dữ liệu vào channel A rồi lỗi vào channel B, bạn xác định nguy cơ deadlock khi caller chỉ nhận một kênh như thế nào?
Bạn thiết kế fan-out nhiều worker nhận từ một channel đầu vào và đánh giá việc phân phối công việc không bảo đảm công bằng tuyệt đối như thế nào?
Một hệ thống yêu cầu mọi subscriber đều nhận mọi sự kiện, bạn giải thích vì sao nhiều consumer cùng nhận từ một channel không tự tạo broadcast như thế nào?
Bạn lựa chọn fan-in để gộp kết quả từ nhiều channel nguồn và xác định thời điểm đóng channel hợp nhất an toàn ra sao?
Một pipeline sử dụng range trên channel, bạn chỉ ra điều kiện làm vòng lặp kết thúc và cách tránh kẹt khi producer không đóng kênh như thế nào?
Một producer chỉ muốn dừng khi consumer hủy, bạn dùng select giữa nhánh gửi và tín hiệu cancellation để ngăn goroutine leak như thế nào?
Một hàm trả channel và khởi động goroutine bên trong, bạn xác định cách chuyển trách nhiệm kết thúc và đóng channel sang đúng thành phần như thế nào?
Một pipeline gồm ba giai đoạn chuyển đổi, bạn thiết kế giao thức đóng kênh sao cho downstream không đọc dữ liệu chưa hoàn tất như thế nào?
Một giai đoạn pipeline phát hiện lỗi và ngừng nhận, bạn xử lý upstream đang bị chặn khi gửi để tránh rò goroutine ra sao?
Bạn phân tích sự khác biệt giữa channel như hàng đợi dữ liệu và channel chỉ phát tín hiệu trong thiết kế giao thức đồng thời như thế nào?
Một channel truyền con trỏ đến object mutable, bạn đánh giá quyền sở hữu sau khi gửi và nguy cơ chia sẻ cùng vùng nhớ không đồng bộ như thế nào?
Bạn giải thích tại sao channel chỉ đồng bộ các thao tác có quan hệ phù hợp chứ không làm mọi truy cập vào dữ liệu bên ngoài trở nên an toàn như thế nào?
Một consumer cần giữ nguyên thứ tự xử lý theo thứ tự công việc đến, bạn thiết kế pipeline khi nhiều worker hoàn tất ở thời điểm khác nhau như thế nào?
Bạn lựa chọn cơ chế ACK và retry cho tác vụ nhận qua channel khi worker có thể thất bại sau khi nhận nhưng trước khi xử lý xong như thế nào?
Một producer muốn tránh mất kết quả mà consumer có thể biến mất, bạn xây dựng cách xác nhận đã tiêu thụ hoặc lưu bền vững thay vì chỉ dựa vào send thành công như thế nào?
Bạn so sánh giao thức request-response bằng channel riêng cho từng yêu cầu với việc dùng shared result channel và request ID như thế nào?
Một hệ thống vừa có tín hiệu kết thúc vừa có payload cuối cùng, bạn xác định thứ tự send và close để consumer phân biệt dữ liệu với trạng thái hoàn tất ra sao?
Bạn phân tích cách select lựa chọn trong nhiều nhánh giao tiếp đã sẵn sàng và giới hạn khi kỳ vọng thứ tự ưu tiên cố định như thế nào?
Một vòng lặp select có nhánh default luôn sẵn sàng, bạn đánh giá tác động đến busy loop và mức sử dụng CPU như thế nào?
Bạn lựa chọn select không có default để goroutine ngủ khi không có công việc, thay vì tự polling theo nhịp nhỏ, như thế nào?
Một nhánh select đọc từ channel đã đóng luôn sẵn sàng, bạn giải thích vì sao nó có thể làm vòng lặp xử lý vô hạn nếu không vô hiệu nhánh ra sao?
Bạn sử dụng phép gán nil cho một channel đã đóng trong select để bỏ nhánh đó khỏi những lần chọn sau như thế nào?
Một consumer cần nhận từ hai channel cho đến khi cả hai đều đóng, bạn thiết kế trạng thái từng kênh để bảo đảm không mất dữ liệu như thế nào?
Bạn phân biệt select trên channel timeout với context deadline khi tác vụ cần truyền cancellation qua nhiều tầng gọi như thế nào?
Một tác vụ chờ dữ liệu nhưng cũng phải thoát khi context bị hủy, bạn xây dựng select sao cho không có nhánh chặn ngoài ý muốn như thế nào?
Bạn phân tích cách đánh giá biểu thức channel và giá trị send khi đi vào select, kể cả trường hợp nhánh chưa được chọn, như thế nào?
Một vòng lặp select có hai channel luôn sẵn sàng, bạn giải thích vì sao không nên dựa vào giả định mỗi kênh được chọn luân phiên như thế nào?
Bạn muốn ưu tiên tín hiệu hủy trước công việc mới, bạn thiết kế hai bước kiểm tra mà vẫn nhận thức được race giữa các lần select ra sao?
Một hệ thống xử lý request cần timeout riêng cho từng job, bạn thiết kế quản lý timer để giảm cấp phát không cần thiết như thế nào?
Một goroutine tạo time.Ticker để đánh nhịp lấy mẫu, bạn xác định vị trí Stop và điều kiện kết thúc vòng lặp như thế nào?
Một tác vụ định kỳ nhận tick chậm hơn chu kỳ cấu hình, bạn đánh giá khả năng bỏ qua tick và ảnh hưởng đến số lần thực hiện thực tế ra sao?
Bạn phân biệt time.NewTimer với time.After khi cần reset hoặc dừng bộ đếm thời gian qua nhiều vòng lặp như thế nào?
Một ứng dụng dùng timer Reset trong vòng lặp, bạn kiểm tra quy ước của phiên bản Go đang dùng và trạng thái timer trước khi tái sử dụng như thế nào?
Một select gồm cả tín hiệu hủy và kết quả sẵn sàng, bạn xây dựng hợp đồng rõ về trường hợp cả hai cùng đến thay vì giả định cancellation luôn thắng ra sao?
Một worker nhận dữ liệu qua select nhưng channel lỗi được đóng, bạn xác định cách kết thúc hoặc loại nhánh lỗi để tránh vòng lặp nóng như thế nào?
Một producer sử dụng default để bỏ qua dữ liệu khi channel đầy, bạn thiết kế cơ chế đếm số lần drop và chính sách chấp nhận mất dữ liệu ra sao?
Bạn so sánh chờ block khi queue đầy với bỏ yêu cầu mới trong select default về latency, độ tin cậy và áp lực upstream như thế nào?
Một hệ thống muốn multiplex dữ liệu và lệnh điều khiển trên nhiều channel, bạn xác định điều kiện tránh starvation cho cả hai loại thông điệp như thế nào?
Bạn giải thích khái niệm data race trong Go khi hai goroutine truy cập cùng một vị trí nhớ và ít nhất một bên ghi mà thiếu đồng bộ ra sao?
Một bộ đếm dùng phép tăng thông thường từ nhiều goroutine, bạn thiết kế test và cách bảo vệ để tránh lost update như thế nào?
Bạn phân biệt data race với race condition về logic dù toàn bộ truy cập bộ nhớ đã được bảo vệ bằng mutex như thế nào?
Một chương trình không báo lỗi khi chạy bình thường nhưng go test -race phát hiện truy cập cạnh tranh, bạn tổ chức triage và test tái hiện như thế nào?
Bạn giải thích giới hạn của race detector khi nó chỉ quan sát các đường chạy được thực thi và không thể chứng minh chương trình hoàn toàn không race như thế nào?
Một map được đọc và ghi đồng thời từ nhiều goroutine, bạn lựa chọn mutex, RWMutex, sync.Map hoặc mô hình ownership theo yêu cầu nào?
Một service giữ cấu hình trong map chung và chỉ ghi một lần lúc khởi động, bạn phân tích cách xuất bản dữ liệu an toàn trước khi worker đọc như thế nào?
Bạn sử dụng sync.Mutex để bảo vệ một invariant gồm nhiều field thay vì chỉ khóa riêng từng phép gán như thế nào?
Một goroutine gọi Lock rồi return sớm khi gặp lỗi, bạn tổ chức Unlock để không tạo deadlock và vẫn giữ critical section ngắn như thế nào?
Một hàm đang giữ mutex lại gọi hàm khác có thể lấy cùng mutex, bạn phân tích deadlock vì mutex Go không có tính reentrant như thế nào?
Bạn thiết kế thứ tự lấy nhiều mutex thống nhất giữa các goroutine để hạn chế deadlock do lock-order inversion như thế nào?
Bạn lựa chọn sync.RWMutex thay cho Mutex khi lượng đọc nhiều hơn ghi và cân nhắc overhead thực tế qua benchmark như thế nào?
Một đoạn mã giữ RLock rồi cố chuyển thành Lock mà không nhả khóa, bạn giải thích nguy cơ và phương án nâng cấp quyền ghi an toàn ra sao?
Bạn phân biệt bảo vệ truy cập bằng mutex với chỉ dùng atomic cho một cờ trạng thái hoặc counter độc lập như thế nào?
Một bộ đếm cần cập nhật bằng atomic.Int64, bạn diễn giải yêu cầu tất cả đường đọc ghi cùng tuân thủ giao thức atomic như thế nào?
Bạn sử dụng compare-and-swap để cập nhật trạng thái theo phiên bản và giải thích vòng lặp retry khi gặp tranh chấp như thế nào?
Một cache dùng atomic.Pointer trỏ tới cấu hình bất biến, bạn thiết kế bước xây dựng cấu hình mới rồi publish pointer sao cho reader không thấy object đang sửa như thế nào?
Bạn phân tích vì sao đọc nhiều field atomically riêng lẻ không đủ để bảo đảm snapshot nhất quán của cả một cấu trúc như thế nào?
Bạn lựa chọn sync.Once để chỉ khởi tạo tài nguyên một lần giữa các goroutine và xác định cách xử lý khi hàm khởi tạo panic như thế nào?
Một callback trong sync.Once gọi ngược lại cùng đối tượng Once, bạn giải thích nguyên nhân deadlock và hướng tổ chức lại dependency như thế nào?
Bạn so sánh sync.Once với khởi tạo package-level khi việc chuẩn bị tài nguyên có thể thất bại và cần báo lỗi ra sao?
Một worker cần chờ điều kiện được bảo vệ bằng mutex, bạn sử dụng sync.Cond và vòng lặp kiểm tra điều kiện để tránh wakeup không đáp ứng yêu cầu như thế nào?
Bạn phân biệt Signal và Broadcast của sync.Cond khi số lượng goroutine chờ thay đổi trạng thái lớn như thế nào?
Một chương trình dùng sync.WaitGroup để đợi tác vụ, bạn xác định thứ tự Add, khởi chạy và Done sao cho không tạo misuse ra sao?
Một worker quên gọi Done khi gặp lỗi, bạn xây dựng hàm bao trách nhiệm và cleanup để tránh Wait bị kẹt như thế nào?
Bạn phân tích tại sao tái sử dụng WaitGroup cho một đợt tác vụ mới cần phối hợp cẩn thận với lần Wait trước như thế nào?
Một goroutine gọi Wait trong khi một goroutine khác Add tác vụ mới, bạn xem xét điều kiện sử dụng an toàn khi bộ đếm có thể bằng 0 như thế nào?
Bạn phân biệt WaitGroup chỉ dùng để chờ với cơ chế truyền lỗi và cancellation giữa những tác vụ phụ thuộc nhau như thế nào?
Một nhóm sử dụng sync.Pool cho buffer tạm, bạn giải thích vì sao object trong pool có thể bị runtime loại bỏ và không thể coi pool là nơi lưu trạng thái bền vững như thế nào?
Bạn thiết kế quy tắc làm sạch dữ liệu nhạy cảm và reset buffer khi trả về sync.Pool để tránh lộ dữ liệu giữa các request như thế nào?
Bạn lựa chọn channel-based ownership so với mutex-protected shared state khi nhiều goroutine cùng cập nhật một mô hình đơn giản như thế nào?
Bạn giải thích quan hệ happens-before mà thao tác send và receive qua channel có thể tạo ra trong Go memory model như thế nào?
Một goroutine ghi biến rồi đóng channel thông báo sẵn sàng, bạn phân tích điều kiện để goroutine nhận từ channel đó nhìn thấy dữ liệu đã ghi ra sao?
Bạn phân biệt điều kiện đồng bộ giữa send và receive trên channel có buffer với unbuffered channel, và giới hạn khi suy luận thứ tự ghi bộ nhớ như thế nào?
Một chương trình dựa vào sleep để kỳ vọng goroutine khác đã ghi biến, bạn giải thích vì sao thời gian trôi qua không tạo quan hệ happens-before như thế nào?
Bạn giải thích vì sao một phép đọc biến thường ngoài mutex không trở nên an toàn chỉ vì nhánh ghi đã dùng mutex như thế nào?
Một dữ liệu được đọc sau WaitGroup.Wait hoàn tất, bạn phân tích điều kiện bảo đảm thao tác Done đã công bố kết quả trong mô hình bộ nhớ như thế nào?
Bạn lựa chọn cách đo contention bằng mutex profile hoặc block profile để phân biệt thời gian chờ khóa với thời gian xử lý CPU ra sao?
Một biến được đọc mà không đồng bộ để làm cờ dừng, bạn phân tích nguy cơ tối ưu compiler hoặc cache làm goroutine không quan sát được thay đổi ra sao?
Bạn thiết kế giao thức chuyển giao quyền sở hữu buffer giữa hai goroutine để tránh đọc ghi đồng thời sau khi gửi con trỏ như thế nào?
Bạn giải thích cách tạo context gốc bằng context.Background và dùng context.TODO khi chưa quyết định nguồn quản lý vòng đời như thế nào?
Một request HTTP tạo goroutine con xử lý tài nguyên, bạn thiết kế cách chuyển context từ request đến mọi lời gọi I/O và worker phụ thuộc như thế nào?
Bạn phân biệt WithCancel, WithTimeout và WithDeadline dựa trên tác nhân kết thúc, thời hạn và nhu cầu kiểm soát từ caller như thế nào?
Một hàm nhận context nhưng tạo context.Background mới cho truy vấn downstream, bạn giải thích vì sao cancellation và deadline từ caller bị mất như thế nào?
Bạn xác định vị trí đặt context.Context làm tham số hàm và lý do không nên lưu context như state dài hạn trong struct thông thường ra sao?
Một tác vụ bị hủy bằng cancel function nhưng goroutine không thoát, bạn kiểm tra các điểm select hoặc lời gọi chặn có hỗ trợ Done như thế nào?
Bạn phân biệt ctx.Err và lỗi cụ thể từ thao tác I/O khi cần xác định timeout, hủy chủ động hoặc lỗi hệ thống ra sao?
Bạn sử dụng context.Cause khi cần ghi lại nguyên nhân hủy bổ sung mà vẫn giữ tín hiệu Done đến các tầng nhận context như thế nào?
Một tác vụ con có deadline ngắn hơn context cha, bạn phân tích thời điểm kết thúc nào chi phối và cách bảo toàn thời hạn từ upstream như thế nào?
Bạn thiết kế timeout theo ngân sách tổng của request để các lần retry không vượt quá SLA đã hứa như thế nào?
Một chương trình gọi context.WithTimeout liên tục nhưng không gọi cancel, bạn phân tích việc giải phóng tài nguyên liên quan timer và ngắt quan hệ cha-con như thế nào?
Bạn sử dụng context.Value để truyền metadata phạm vi request và lựa chọn kiểu key tránh va chạm giữa package như thế nào?
Một thư viện muốn dùng context.Value để truyền tham số cấu hình bắt buộc, bạn đánh giá vì sao nên dùng tham số hàm rõ ràng thay cho giá trị context ra sao?
Bạn tổ chức hủy cùng lúc các goroutine con khi một nhánh của pipeline thất bại và bảo đảm caller nhận được lỗi gốc như thế nào?
Một worker gọi API ngoài không tôn trọng context, bạn đánh giá giới hạn của việc wrap lời gọi trong goroutine riêng và rủi ro goroutine bị giữ lại ra sao?
Bạn thiết kế đường xử lý dừng khi nhận Done để worker có thể bỏ qua phần việc chưa bắt đầu mà vẫn trả lại tài nguyên đúng như thế nào?
Một hàm nhận context đã bị hủy trước khi thực thi, bạn xác định hành vi trả về sớm và phân biệt với hành vi đã thực hiện một phần side effect ra sao?
Bạn phân biệt hủy tác vụ và rollback transaction khi một goroutine đã ghi thành công ra hệ thống ngoài trước thời điểm ctx.Done đóng ra sao?
Một API chia sẻ context cho cả request và tác vụ nền phải tồn tại lâu hơn request, bạn lựa chọn ranh giới lifecycle và truyền metadata phù hợp như thế nào?
Bạn đánh giá khi nào dùng context.WithoutCancel cho tác vụ tách khỏi lifecycle nguồn và trách nhiệm đặt deadline mới để tránh leak như thế nào?
Một luồng xử lý sử dụng context.AfterFunc để dọn dẹp khi bị hủy, bạn thiết kế cách phối hợp với nhánh hoàn tất bình thường nhằm tránh cleanup hai lần ra sao?
Bạn phân tích vì sao cancel function không phải cơ chế chờ mọi goroutine đã thực sự kết thúc và cần bổ sung tín hiệu hoàn tất như thế nào?
Một handler mở kết nối database rồi truyền context cho truy vấn, bạn tổ chức thời hạn kết nối và truy vấn sao cho không bỏ qua giới hạn của request như thế nào?
Một ứng dụng tạo nhiều context timeout cho mỗi bước nhỏ của cùng request, bạn xác định cách tránh lãng phí timer và nhầm thứ tự deadline ra sao?
Một vòng lặp backoff dùng time.Sleep giữa các lần thử, bạn sửa cách chờ để có thể dừng nhanh ngay khi context bị hủy như thế nào?
Bạn thiết kế API xử lý theo batch trả về một phần kết quả khi timeout và biểu đạt tính hoàn chỉnh của dữ liệu cho caller như thế nào?
Một hệ thống fan-out đến nhiều dịch vụ, bạn truyền một context chung và kiểm soát deadline từng nhánh mà không làm gián đoạn những nhánh độc lập như thế nào?
Bạn phân biệt context gắn với vòng đời công việc và channel gắn với kết quả khi tổ chức API xử lý đồng thời ra sao?
Một server nhận rất nhiều yêu cầu mỗi giây, bạn thiết kế worker pool với queue hữu hạn để giới hạn số tác vụ đang xử lý như thế nào?
Bạn quyết định kích thước worker pool theo tính chất CPU-bound hoặc I/O-bound và bằng chứng đo thông lượng, latency, memory nào?
Một pipeline dùng semaphore làm buffered channel, bạn thiết kế quy tắc acquire và release để không rò permit khi panic, lỗi hoặc hủy như thế nào?
Bạn phân biệt giới hạn concurrency và giới hạn rate khi một dịch vụ bên ngoài cho phép tối đa số kết nối và số yêu cầu mỗi giây như thế nào?
Một API gọi dịch vụ ngoài cần bảo đảm cùng lúc không quá N lời gọi đang chạy, bạn thiết kế cơ chế cấp permit tôn trọng context như thế nào?
Một hàng đợi công việc đầy liên tục, bạn lựa chọn block producer, trả lỗi quá tải hoặc drop theo yêu cầu độ tin cậy của từng loại công việc ra sao?
Bạn xác định tín hiệu saturation từ queue length, thời gian chờ, worker utilization và tỷ lệ lỗi để cảnh báo hệ thống quá tải như thế nào?
Một worker pool nhận thêm yêu cầu ngay cả khi client đã hủy, bạn thiết kế bước kiểm tra trước khi enqueue và trước khi thực thi như thế nào?
Một hệ thống khởi chạy goroutine riêng cho mỗi phần tử của tệp hàng triệu dòng, bạn thiết kế bounded parallelism và phân mảnh batch để kiểm soát bộ nhớ như thế nào?
Bạn phân biệt backpressure từ downstream với việc tăng buffer size và phân tích tác động của hai lựa chọn lên latency đuôi ra sao?
Một producer nhận dữ liệu từ network nhanh hơn consumer ghi xuống đĩa, bạn thiết kế flow control để không tăng bộ nhớ không giới hạn như thế nào?
Một hệ thống áp dụng token bucket để giới hạn tốc độ, bạn xác định cách tính burst size, refill rate và hành vi khi không còn token ra sao?
Bạn phân tích sự khác biệt giữa giới hạn tải theo mỗi request, mỗi tenant và toàn tiến trình khi nhiều nhóm khách hàng dùng chung worker pool như thế nào?
Một pool có nhiều job lâu và job ngắn, bạn đánh giá head-of-line blocking và chính sách phân hàng ưu tiên hoặc tách pool ra sao?
Bạn lựa chọn timeout cho thời gian chờ queue và thời gian thực thi riêng biệt để không vượt tổng ngân sách của công việc như thế nào?
Một hệ thống retry công việc thất bại làm tăng tải vào dịch vụ đang suy giảm, bạn thiết kế backoff, jitter và giới hạn retry như thế nào?
Bạn giải thích vì sao retry một thao tác có side effect cần cơ chế idempotency để tránh thực hiện nghiệp vụ lặp khi timeout không xác nhận được kết quả như thế nào?
Một consumer xử lý message theo lô rồi chỉ xác nhận sau khi tất cả hoàn thành, bạn thiết kế chính sách xử lý thành công một phần để không gây mất dữ liệu như thế nào?
Một goroutine chờ permit nhưng context bị hủy, bạn thiết kế select hoặc primitive acquire để không sử dụng permit sau khi công việc không còn cần thiết như thế nào?
Bạn đánh giá khi nào nên dùng sync.WaitGroup cùng semaphore so với worker pool cố định khi số lượng công việc lớn như thế nào?
Một hệ thống muốn giảm tải chủ động khi latency p99 tăng, bạn xác định tiêu chí load shedding và cách trả tín hiệu quá tải cho upstream như thế nào?
Bạn mô tả các bước đóng một dịch vụ Go từ dừng nhận yêu cầu mới, báo hủy, chờ công việc đang chạy đến giải phóng tài nguyên như thế nào?
Một service nhận SIGTERM trong lúc có nhiều worker xử lý yêu cầu, bạn thiết kế luồng graceful shutdown có deadline cụ thể như thế nào?
Bạn sử dụng signal.NotifyContext để tạo context dừng dịch vụ và xác định khi nào gọi stop để giải phóng đăng ký tín hiệu ra sao?
Một worker loop nhận từ channel công việc và có channel thông báo shutdown, bạn xác định điều kiện kết thúc khi còn item trong queue như thế nào?
Bạn phân biệt drain queue đến hết với hủy ngay công việc còn chờ theo yêu cầu giao hàng dữ liệu và thời hạn shutdown ra sao?
Một chương trình đóng input channel khi dừng nhưng producer vẫn đang gửi, bạn thiết kế cơ chế dừng producer trước rồi mới close channel như thế nào?
Bạn xác định thứ tự shutdown của producer, worker và consumer để không gửi vào kênh đã đóng và không bỏ dở result chưa nhận như thế nào?
Một HTTP server dùng Shutdown với context có deadline, bạn phân tích điều gì xảy ra với request đang chạy và kết nối đã được chấp nhận như thế nào?
Một background worker cần flush buffer trước khi thoát, bạn thiết kế thời hạn flush và xử lý khi hệ điều hành buộc kết thúc tiến trình như thế nào?
Bạn phân biệt gọi cancel với chờ WaitGroup và giải thích vì sao cần cả hai khi bảo đảm không còn worker đang chạy như thế nào?
Một service phải đóng kết nối database sau khi goroutine đang dùng nó hoàn thành, bạn thiết kế dependency order của shutdown như thế nào?
Một tác vụ shutdown gọi chính phương thức Stop nhiều lần từ các đường lỗi, bạn thiết kế tính idempotent để tránh panic đóng channel hai lần ra sao?
Bạn thiết kế hàm Close trên một thành phần có worker nền sao cho caller biết đã đóng hoàn tất và có thể nhận lỗi dọn dẹp như thế nào?
Một hệ thống gặp panic trong một goroutine con nhưng main vẫn tiếp tục chạy, bạn phân tích cách panic không được bắt sẽ ảnh hưởng đến cả tiến trình và chiến lược xử lý ra sao?
Một worker cần recover panic để ghi log rồi tiếp tục xử lý công việc khác, bạn đánh giá điều kiện có thể khôi phục an toàn và nguy cơ che giấu invariant bị phá vỡ như thế nào?
Bạn xác định cách tổng hợp nhiều lỗi khi shutdown nhiều thành phần để không làm mất lỗi quan trọng nhưng vẫn cố giải phóng các tài nguyên khác ra sao?
Một container gửi SIGTERM rồi SIGKILL sau thời hạn grace period, bạn thiết kế deadline thực tế cho drain và cleanup ngắn hơn giới hạn bên ngoài như thế nào?
Một worker gửi kết quả tới channel không có consumer sau khi cancellation, bạn thiết kế đường thoát để shutdown không bị treo như thế nào?
Một dịch vụ định kỳ tạo goroutine với ticker nhưng chỉ dừng vòng lặp chính, bạn kiểm tra mọi goroutine con và timer đã được dọn sạch như thế nào?
Một hệ thống cần restart worker gặp lỗi, bạn thiết kế supervision, backoff và giới hạn số lần restart để tránh vòng lặp lỗi liên tục như thế nào?
Bạn viết unit test cho pipeline có nhiều goroutine mà không dựa vào time.Sleep cố định để bảo đảm các thời điểm điều khiển được như thế nào?
Một bài test channel thỉnh thoảng treo trên CI nhưng chạy được ở máy cá nhân, bạn thiết kế timeout và log trạng thái để chẩn đoán deadlock như thế nào?
Bạn tổ chức chạy go test -race cho những đường thao tác state chung và giải thích cách mở rộng coverage để phát hiện lỗi cạnh tranh ra sao?
Một bài test mock clock để kiểm tra timeout và retry, bạn thiết kế dependency thời gian sao cho không cần chờ thời gian thật trong kiểm thử như thế nào?
Bạn phân tích cách thử cancellation đúng thời điểm producer đang gửi hoặc worker đang chờ permit để phát hiện goroutine leak như thế nào?
Một hệ thống có kết quả xử lý không ổn định theo thứ tự goroutine, bạn thiết kế assertion dựa trên invariant thay vì thứ tự log như thế nào?
Bạn dùng runtime.NumGoroutine và goroutine stack dump để hỗ trợ điều tra leak, đồng thời phân tích giới hạn khi dùng số lượng goroutine làm bằng chứng duy nhất như thế nào?
Một worker pool bị giảm thông lượng khi tăng worker, bạn lựa chọn benchmark và profiler để xác định contention, GC pressure hoặc giới hạn I/O ra sao?
Bạn phân biệt CPU profiling, heap profiling, block profiling và mutex profiling khi một dịch vụ Go xử lý đồng thời chậm bất thường như thế nào?
Bạn dùng go tool trace để quan sát scheduling, network blocking và goroutine activity, đồng thời hình thành giả thuyết nghẽn hệ thống như thế nào?
Một bài benchmark đồng thời chạy tốt với dữ liệu nhỏ nhưng xấu khi tải thật, bạn xác định cách tái hiện kích thước queue, deadline và phân bố thời gian tác vụ như thế nào?
Bạn thiết kế metrics cho worker pool gồm active workers, queue depth, wait time, cancellation count và processing latency để phát hiện vấn đề gì?
Một dịch vụ ngừng hoạt động do deadlock, bạn giải thích cách đọc goroutine dump để tìm các lời gọi send, receive, Lock và Wait đang chặn như thế nào?
Bạn tổ chức test chạy nhiều lần với lịch trình khác nhau để tìm lỗi phụ thuộc timing mà không coi thử lặp là chứng minh chắc chắn đúng như thế nào?
Một nhóm dùng sleep dài để che race condition trong test, bạn thay bằng barrier hoặc channel signaling để tạo quan hệ đồng bộ tường minh như thế nào?
Bạn xây dựng bảng kiểm thử khi channel đóng sớm, context hủy đồng thời với kết quả, và queue đầy để xác minh không panic hoặc leak như thế nào?
Một thư viện có API Start và Stop chạy goroutine nền, bạn xây dựng test idempotency và đảm bảo Stop chờ đến khi worker thoát thực sự như thế nào?
Bạn phân tích cách stress test tải cao cho hệ thống Go phải đo cả throughput lẫn p95, p99 latency thay vì chỉ đo tổng số yêu cầu như thế nào?
Một yêu cầu bị hủy nhưng goroutine vẫn tồn tại trong dump, bạn lần theo dependency đang chặn và thiết kế dấu hiệu ownership rõ ràng trong log như thế nào?
Một nhóm muốn thêm channel, mutex hoặc atomic để sửa lỗi, bạn lập checklist đánh giá happens-before, ownership, cancellation và khả năng kiểm thử cho giải pháp như thế nào?
Khi review một dịch vụ Go nhiều goroutine, bạn lần lượt kiểm tra giới hạn tải, vòng đời kênh, bảo vệ state, deadline và graceful shutdown để phát hiện rủi ro nào?
