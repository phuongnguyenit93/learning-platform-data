Một dịch vụ Go tạo goroutine cho mỗi HTTP request để gửi email, nhưng request kết thúc trước khi tác vụ hoàn thành và khi shutdown các email đang gửi bị bỏ dở không có ghi nhận.
Một worker đọc dữ liệu từ socket trong goroutine riêng, còn hàm điều phối đã trả về khi client ngắt; goroutine vẫn chờ Read vô thời hạn và số goroutine sống tăng theo số lần lỗi.
Một endpoint tạo goroutine để cập nhật cache mà không giới hạn số lượng, lưu lượng đột biến khiến hàng chục nghìn goroutine chờ tài nguyên và ứng dụng bị thiếu bộ nhớ.
Một chương trình gọi go với hàm xử lý có side effect rồi kết thúc main ngay khi enqueue; các goroutine còn lại không kịp ghi dữ liệu dù quá trình tạo goroutine không báo lỗi.
Một hệ thống tạo goroutine làm việc với con trỏ tới object request rồi trả object về pool để tái sử dụng, khiến task nền đọc được dữ liệu thuộc request sau trong một số lần chạy.
Một dịch vụ khởi động goroutine giữ reference tới cấu hình phiên hiện tại, nhưng cấu hình bị cập nhật tại chỗ theo yêu cầu của người quản trị và task đọc trạng thái trộn giữa hai phiên bản.
Một bộ xử lý tệp tạo goroutine cho mỗi phần dữ liệu rất nhỏ, chi phí lập lịch và đồng bộ kết quả vượt thời gian tính toán nên bản song song chậm hơn chương trình tuần tự.
Một worker pool nhận task từ hàng đợi nhưng không có cơ chế báo đã xử lý xong; hàm main đóng output file ngay khi producer hoàn thành, làm một phần kết quả chưa kịp ghi.
Một dịch vụ tạo goroutine để gọi API ngoài và chỉ chờ kết quả nhanh nhất, các goroutine thua cuộc vẫn giữ connection vì không có giao thức kết thúc khi kết quả đã đủ.
Một hệ thống chạy goroutine định kỳ mỗi lần nhận yêu cầu kiểm tra sức khỏe, nhưng mỗi goroutine chờ timer riêng và không dừng khi người dùng tắt tính năng theo dõi.
Một chương trình ghi log bất đồng bộ qua goroutine nhưng khi buffer log đầy, các goroutine xử lý nghiệp vụ bị chặn và p99 latency tăng trong giờ cao điểm.
Một API chuyển callback vào goroutine mới và callback đọc map chung, trong lúc một goroutine khác ghi map; bản tối ưu phát hiện lỗi concurrent map read and map write.
Một module dùng goroutine để làm mới token truy cập nhưng không đồng bộ việc ghi token, khiến request đang gửi dùng token đã hết hạn dù goroutine làm mới đã báo thành công.
Một hệ thống cho phép dừng worker nhưng goroutine bên trong sử dụng vòng lặp vô hạn không kiểm tra trạng thái dừng, khiến lần deploy phải kill process để kết thúc.
Một ứng dụng khởi tạo listener và accept connection trong goroutine nhưng khi Listen báo lỗi, luồng chính vẫn chờ một tín hiệu sẽ không bao giờ được phát.
Một thư viện đóng socket trong goroutine cleanup đồng thời worker khác vẫn đang ghi, dẫn đến các request nhận lỗi connection closed mà không có quy tắc xác định khi nào công việc bị hủy.
Một luồng xử lý tính toán sử dụng một biến accumulator ở ngoài closure và nhiều goroutine cùng cộng, khiến tổng cuối nhỏ hơn số dữ liệu thực dù từng nhánh tính đúng.
Một service lưu pointer tới struct dùng chung cho tất cả goroutine xử lý, nhưng từng goroutine cập nhật một field tạm trước khi gọi API nên payload gửi đi thỉnh thoảng chứa ID sai.
Một đội dùng nhiều goroutine đọc cùng một immutable snapshot, nhưng một hàm helper lazy-init trường cache trên snapshot khi được gọi lần đầu nên xuất hiện tranh chấp dữ liệu hiếm.
Một bộ phân tích dữ liệu chạy goroutine với closure tham chiếu đến biến lặp trong module biên dịch theo ngữ nghĩa Go cũ, làm nhiều task xử lý cùng một item cuối.
Một codebase nâng phiên bản Go và thay đổi hành vi capture biến lặp theo module version, khiến test concurrency trước đây phụ thuộc lỗi cũ cho kết quả khác sau nâng cấp.
Một worker giữ con trỏ tới phần tử trong slice rồi goroutine khác append khiến backing array thay đổi; một nhánh tiếp tục ghi vào vùng dữ liệu cũ không còn là slice hiện tại.
Một chương trình tách dữ liệu thành các chunk và giao cho goroutine, nhưng producer tái sử dụng cùng buffer trước khi worker hoàn thành nên checksum được tính trên dữ liệu đã đổi.
Một bộ xử lý ảnh cho goroutine ghi từng hàng riêng trong một mảng kết quả, nhưng phép tính offset của hai vùng chồng lấn nên race chỉ xuất hiện ở ảnh có số cột lẻ.
Một hệ thống chạy nhiều goroutine in kết quả ra stdout và giả định thứ tự in sẽ bằng thứ tự task được khởi tạo; báo cáo thay đổi dòng giữa các lần thực thi.
Một dịch vụ cần xử lý thao tác theo đúng thứ tự cho từng tài khoản nhưng dispatch ngẫu nhiên vào nhiều goroutine, khiến thao tác hoàn tiền được thực hiện trước thao tác ghi nợ.
Một ứng dụng dùng goroutine để cập nhật giao diện terminal đồng thời, các dòng trạng thái bị lẫn nhau khi hai task ghi lên cùng vị trí con trỏ mà không có điều phối.
Một thư viện tạo goroutine riêng để theo dõi timeout nhưng không dừng timer khi tác vụ chính kết thúc sớm, gây tăng số timer sống và wakeup không cần thiết.
Một chương trình dùng time.After trong vòng select lặp nhanh để áp timeout, nhiều bộ hẹn giờ được tạo trong lúc không nhận dữ liệu làm tăng allocation và hoạt động GC.
Một chương trình chạy công việc định kỳ với ticker nhưng không quản lý vòng đời của goroutine nhận tick; khi tắt chức năng, background loop vẫn giữ reference tới service.
Một bộ lập lịch cố tạo chính xác số goroutine bằng NumCPU nhưng chạy trong container có CPU quota thấp hơn CPU hiển thị, khiến scheduler liên tục throttle và độ trễ tăng.
Một ứng dụng xử lý đồng thời hàng trăm request bằng một goroutine riêng cho mỗi bước I/O, nhưng downstream chỉ cho phép một số nhỏ connection và timeout hàng loạt khi đỉnh tải.
Một hàm gọi wg.Add sau khi đã bắt đầu goroutine và đồng thời main gọi wg.Wait, khiến luồng chờ có thể kết thúc trước khi công việc mới được tính vào nhóm.
Một worker xử lý task rồi ném panic trước khi gọi wg.Done thủ công; nhóm chờ WaitGroup không bao giờ giải phóng và tiến trình kẹt trong giai đoạn shutdown.
Một chương trình dùng chung WaitGroup cho nhiều lô công việc và bắt đầu lô tiếp theo trong khi Wait của lô trước chưa hoàn tất, khiến việc đếm nhiệm vụ không còn rõ ràng.
Một nhóm gọi wg.Done hai lần trong cùng một nhánh lỗi khi một task bị retry, làm bộ đếm WaitGroup âm và chương trình panic dưới tải cao.
Một service khởi tạo WaitGroup trong một struct rồi vô tình copy struct sau lần sử dụng đầu tiên; bộ đếm chờ ở bản copy không phản ánh các goroutine đang chạy.
Một tác vụ con tạo thêm goroutine và tăng WaitGroup sau khi hàm cha đã gọi Done, trong lúc luồng điều phối có thể bắt đầu Wait và cho rằng toàn bộ nhóm đã xong.
Một API chờ kết quả từ nhiều goroutine nhưng một goroutine không bao giờ gửi tín hiệu khi gặp lỗi xác thực, khiến hệ thống đợi đủ số kết quả dù một nhánh đã thoát.
Một worker dừng khi task lỗi nhưng goroutine điều phối vẫn tiếp tục gửi thêm công việc vào hàng đợi không có consumer, làm cả request bị treo khi chờ enqueue.
Một service tạo goroutine gọi callback bên ngoài và cho callback đóng channel kết quả, nhưng callback có thể đến trễ sau shutdown khiến chương trình panic do gửi vào channel đã đóng.
Một chương trình muốn dừng mọi goroutine sau khi một trong nhiều bước quan trọng thất bại, nhưng goroutine đang chờ thao tác I/O không biết về kết quả lỗi của nhánh khác.
Một thư viện expose một hàm trả ngay sau khi tạo goroutine nội bộ, nhưng hợp đồng API không nêu ai sở hữu công việc và ai chịu trách nhiệm chờ hoặc hủy trước khi hủy resource.
Một hệ thống có hàng nghìn goroutine đang chờ khóa trong giờ cao điểm, đội vận hành chỉ nhìn CPU thấp nên nghĩ rằng ứng dụng đang rảnh dù các request không tiến triển.
Một pipeline startup bắt đầu nhiều goroutine nền trước khi kiểm tra cấu hình; khi khởi tạo nửa chừng thất bại, những goroutine đã chạy vẫn giữ file descriptor và kết nối mở.
Một producer gửi kết quả vào channel không buffer nhưng consumer đã trả về sau khi gặp lỗi, khiến goroutine producer bị chặn mãi tại phép gửi dù hàm xử lý chính đã kết thúc.
Một ứng dụng chuyển channel công việc từ không buffer sang buffer lớn để giảm thời gian chờ, nhưng các worker vẫn chậm và số task tồn đọng tăng âm thầm cho tới khi tràn RAM.
Một thư viện cho consumer tự đóng channel kết quả khi không cần đọc nữa, trong khi producer vẫn có thể gửi dữ liệu; một đợt race giữa đóng và gửi tạo panic send on closed channel.
Một service có ba producer dùng chung channel nhưng từng producer đều defer close khi xong; producer hoàn tất đầu tiên đóng channel trước hai producer còn lại và gây panic.
Một worker dùng vòng for range để nhận dữ liệu từ channel nhưng producer ngừng gửi mà không đóng channel, khiến worker không thoát sau khi hoàn tất lô công việc.
Một consumer đọc từ channel đã đóng bằng cú pháp nhận một giá trị rồi xử lý như dữ liệu thật; phần tử zero value bị ghi vào database như một sự kiện hợp lệ.
Một hệ thống nhận thông điệp kiểu struct có giá trị zero hợp lệ, nhưng logic không dùng trạng thái ok khi đọc channel; lúc shutdown không phân biệt channel đóng với bản ghi thực.
Một pipeline gửi pointer qua channel và đóng channel sau khi producer xong, nhưng object pointer vẫn được producer sửa sau phép gửi nên consumer đọc thấy dữ liệu thay đổi.
Một ứng dụng dùng channel chỉ làm tín hiệu shutdown nhưng lại gửi một giá trị vào channel không buffer; khi không có receiver đang đợi, thao tác dừng bị treo vô thời hạn.
Một module dùng channel thông báo hoàn tất cho nhiều worker nhưng chỉ gửi một phần tử, khiến đúng một worker nhận tín hiệu còn các worker khác tiếp tục chờ.
Một dịch vụ dùng close(done) để phát tín hiệu dừng nhưng một nhánh shutdown khác cũng đóng cùng channel, dẫn đến panic khi hai sự kiện shutdown xảy ra sát nhau.
Một API expose channel hai chiều cho nhiều caller thay vì chỉ receive-only; một caller không liên quan có thể gửi thêm hoặc đóng channel khiến producer nội bộ bị lỗi.
Một chương trình đổi biến channel thành nil để vô hiệu nhánh select sau khi nguồn đã kết thúc, nhưng vô tình đặt nil cho kênh duy nhất và goroutine chờ mãi.
Một worker đặt channel nhận giá trị bằng nil do một đường init thất bại; phép nhận từ channel đó không bao giờ hoàn tất trong khi không có log nào báo lỗi.
Một ứng dụng chọn select có nhánh default để không bị block, nhưng vòng lặp không có work vẫn chạy liên tục và sử dụng gần hết một lõi CPU.
Một dịch vụ có select chờ cả channel work và channel stop; khi work luôn sẵn sàng, nhóm giả định nhánh stop được ưu tiên nhưng thời gian dừng dao động theo lịch chọn.
Một chương trình xử lý item theo thứ tự ưu tiên bằng hai nhánh select cho queue cao và thấp, nhưng khi cả hai sẵn sàng việc chọn không bảo đảm queue ưu tiên cao thắng.
Một bộ xử lý dùng select với time.After ở mỗi vòng lặp để đặt timeout, tạo nhiều timer và allocation khi thông điệp đến dày đặc, làm GC tăng khi tải cao.
Một worker tái sử dụng time.Timer nhưng gọi Reset khi timer vẫn đang hoạt động mà không thống nhất giao thức xử lý sự kiện timeout, dẫn đến hành vi khó dự đoán theo phiên bản Go.
Một ứng dụng dùng ticker để poll channel bên ngoài nhưng khi kết thúc vòng select không dừng ticker, khiến nhiều ticker còn tồn tại và tiếp tục tạo wakeup sau khi chức năng đóng.
Một service chờ kết quả từ hai channel và lấy phản hồi đầu tiên bằng select, nhưng channel còn lại không được hủy và goroutine gửi vào channel đó bị block sau khi hàm trả về.
Một pipeline có bước đầu phát hiện input không hợp lệ rồi trả về sớm, nhưng bước sau vẫn gửi tất cả item qua channel không còn consumer và bị rò rỉ goroutine.
Một chương trình fan-in đọc hai nguồn vào một channel kết quả, nhưng đóng channel ngay khi nguồn thứ nhất xong thay vì chờ tất cả nguồn, gây panic từ nguồn thứ hai.
Một nhóm triển khai fan-out để tăng số consumer trên một channel công việc, nhưng một số task mất dữ liệu vì worker đọc ra rồi thất bại trước khi ghi nhận đã hoàn tất.
Một dịch vụ cần phát cùng sự kiện cho tất cả subscriber nhưng dùng một channel chung cho nhiều receiver, nên mỗi sự kiện chỉ tới một subscriber bất kỳ.
Một service tạo một channel riêng cho mỗi subscriber nhưng không áp dung lượng hàng đợi; subscriber chậm kéo dài khiến goroutine phát sự kiện bị chặn và làm chậm toàn hệ thống.
Một thư viện dùng channel buffer kích thước một để lưu tín hiệu trạng thái mới nhất, nhưng producer viết nhiều tín hiệu và nhánh gửi chặn khiến cả vòng cập nhật cấu hình bị kẹt.
Một chương trình đếm số message cần xử lý bằng len(channel) rồi chờ đủ số đó, nhưng producer vẫn đang thêm item nên snapshot độ dài không phản ánh lượng công việc còn lại.
Một nhóm dùng cap(channel) như số worker đang chạy, khiến dashboard báo mức song song bằng capacity dù nhiều worker idle và backlog thay đổi theo thời gian.
Một API nhận channel kết quả do caller tạo nhưng bên trong tự close khi hoàn tất, trong khi caller còn chia sẻ channel đó cho một producer khác nên lifetime bị vi phạm.
Một dịch vụ truyền error qua channel không buffer ở nhánh thất bại; caller đã hủy chờ và return nên goroutine gửi lỗi bị treo, làm số goroutine tăng theo số lỗi.
Một pipeline gửi cả data và error trên hai channel, nhưng caller chỉ đọc channel data trong nhánh bình thường nên worker báo lỗi trên error channel bị chặn trước khi đóng data.
Một worker đợi đồng thời result, error và cancellation trong select, nhưng nhánh nhận error trả về mà không drain hoặc hủy các tác vụ khác vẫn đang gửi result.
Một hệ thống sử dụng channel có buffer rất lớn để che độ trễ downstream, nhưng khi service restart mọi event chưa xử lý trong RAM biến mất dù producer đã nhận tín hiệu gửi thành công.
Một service truyền một struct lớn qua channel giá trị nhiều lần, gây copy payload lớn cho từng thông điệp; đội vận hành thấy allocation và thông lượng giảm sau khi tăng kích thước message.
Một thư viện chọn gửi pointer thay struct lớn qua channel, nhưng producer trả object về sync.Pool ngay sau phép gửi và consumer đọc dữ liệu đã được tái sử dụng.
Một chương trình dùng select với nhánh case gửi channel và nhánh context.Done, nhưng tạo message có side effect trước khi chọn nên tác vụ hủy vẫn phát sinh ghi ngoài ý muốn.
Một producer viết vào buffered channel thành công rồi giả định consumer đã xử lý dữ liệu bền vững, nhưng quá trình bị kill trước khi consumer đọc khiến sự kiện thất lạc.
Một pipeline cần đóng channel theo thứ tự nhưng consumer hủy sớm và producer cố gắng đóng lần thứ hai khi hoàn tất, gây panic hiếm trong giai đoạn shutdown.
Một module chuyển channel nhận thông báo sang receive-only cho caller, nhưng caller giữ một channel nội bộ hai chiều khác và có thể đóng không đúng quyền sở hữu.
Một ứng dụng triển khai request-response bằng channel riêng cho từng request, nhưng nếu timeout xảy ra trước khi worker trả kết quả thì channel không có người đọc và worker bị block.
Một service dùng select với nhánh default để bỏ dữ liệu khi queue đầy, nhưng không ghi metric số event mất nên kết quả thống kê thấp hơn thực tế mà không có cảnh báo.
Một worker chuyển tiếp message qua ba tầng channel có buffer, nhưng tầng cuối dừng hoạt động khiến tầng giữa đầy rồi tầng đầu block và không có cách hủy đồng loạt.
Một nhóm dùng vòng select để xử lý nhiều loại tín hiệu nhưng sau khi một channel đóng, nhánh nhận đó luôn sẵn sàng và chiếm các lần chọn tiếp theo khiến log tăng liên tục.
Một ứng dụng dùng channel của loại interface cho mọi thông điệp, nhưng một producer gửi typed nil pointer; consumer so sánh interface với nil và xử lý sai trạng thái rỗng.
Một ứng dụng Go duy trì map phiên đăng nhập được nhiều handler đọc và ghi trực tiếp, khi tải tăng xuất hiện lỗi concurrent map writes và đôi khi dữ liệu phiên không nhất quán.
Một dịch vụ bảo vệ ghi vào map bằng mutex nhưng đường kiểm tra tồn tại vẫn đọc không khóa; race detector báo lỗi khi thao tác thêm hoặc xóa khóa xảy ra đồng thời.
Một hệ thống dùng mutex để khóa mỗi lần đọc hoặc ghi riêng lẻ, nhưng nghiệp vụ chuyển tiền cần đọc số dư rồi ghi số mới nên hai request vẫn làm mất cập nhật của nhau.
Một worker giữ mutex khi gọi HTTP API ngoài để làm giàu dữ liệu, khiến mọi request cần cùng bộ nhớ đệm đứng chờ khi upstream chậm dù CPU vẫn nhàn rỗi.
Một hàm khóa mutex rồi trả về sớm trong nhánh kiểm tra input lỗi mà không unlock, làm request tiếp theo treo vô hạn sau đúng lần input sai đầu tiên.
Một chương trình gọi một helper cũng Lock cùng mutex không hỗ trợ đệ quy khi helper được gọi dưới critical section, khiến goroutine tự deadlock trên đường xử lý lỗi.
Một ứng dụng dùng hai mutex cho cache và database nhưng các hàm cập nhật lấy khóa theo thứ tự khác nhau, dẫn tới deadlock chỉ khi hai request giao nhau đúng thời điểm.
Một thư viện trả pointer tới entry của map sau khi thả mutex, consumer tiếp tục đọc entry trong khi một worker khác có thể thay hoặc xóa trạng thái liên quan.
Một hệ thống dùng RWMutex cho cấu hình đọc nhiều, nhưng một hàm đang giữ RLock lại gọi Lock để ghi cache khi miss, gây treo khi đồng thời có nhiều reader.
Một service chuyển từ Mutex sang RWMutex để tăng throughput, nhưng công việc ghi không được đo riêng nên việc chờ writer ở đỉnh tải chỉ lộ qua p99 latency.
Một API mở rộng phạm vi RLock để bao cả thời gian serialize JSON lớn, khiến yêu cầu cập nhật cấu hình phải chờ lâu hơn nhiều so với lúc chỉ đọc field cần thiết.
Một module copy struct chứa sync.Mutex vào slice sau khi struct đã được sử dụng, làm hai bản sao bảo vệ cùng pointer dữ liệu bằng hai mutex khác nhau.
Một cache tạo value có mutex riêng nhưng copy value qua phép gán trước khi thêm vào container, khiến lock trong các bản sao không còn bảo vệ cùng object logic.
Một dịch vụ dùng sync.Once để khởi tạo client, nhưng hàm khởi tạo bị panic do tệp cấu hình hỏng; lần gọi sau không tự chạy lại hàm như nhóm kỳ vọng.
Một component dùng sync.Once cho kết nối database nhưng lần init đầu trả lỗi tạm thời, mọi request tiếp theo tiếp tục thấy client chưa hợp lệ và không có cơ chế retry.
Một ứng dụng muốn reload cấu hình mỗi lần nhận tín hiệu nhưng dùng một sync.Once xuyên suốt vòng đời process, khiến các lần reload sau bị bỏ qua dù file đã thay đổi.
Một module sử dụng sync.Cond để chờ queue có phần tử nhưng gọi Wait một lần rồi pop ngay, không kiểm tra lại điều kiện sau khi bị đánh thức nên đôi khi đọc queue rỗng.
Một producer phát Signal cho sync.Cond trước khi consumer thực sự bắt đầu chờ, trong khi consumer không bảo vệ và kiểm tra predicate thống nhất, dẫn tới lost wakeup.
Một hàng đợi có hàng trăm consumer gọi Broadcast trên mọi lần thêm một item, khiến tất cả goroutine thức, tranh mutex rồi lại ngủ và thông lượng giảm mạnh.
Một ứng dụng thay đổi trạng thái queue ngoài vùng khóa của sync.Cond, còn waiter đọc trạng thái dưới khóa; race detector báo tranh chấp dù luôn có Signal tương ứng.
Một nhóm dùng sync.Cond cho tín hiệu dừng nhưng predicate chỉ kiểm tra queue có dữ liệu; khi queue rỗng và shutdown được phát, nhiều waiter lại tiếp tục chờ.
Một thư viện gọi Wait trên sync.Cond khi chưa giữ Locker gắn với Cond, gây panic chỉ ở nhánh timeout nơi quy trình lấy khóa bị bỏ qua.
Một hệ thống lưu bộ đếm request thường trong biến int và tăng từ nhiều goroutine, nên thống kê cuối nhỏ hơn số request thực dù không có lỗi biên dịch.
Một nhóm đổi bộ đếm sang atomic.AddInt64 nhưng vẫn cập nhật các trường chi tiết không khóa; dashboard đôi khi thấy tổng hợp không bằng chi tiết giữa các category.
Một trạng thái gồm hai atomic fields được cập nhật theo thứ tự nhưng reader cần snapshot nhất quán, nên có lúc reader thấy thế hệ mới của field thứ nhất và thế hệ cũ của field thứ hai.
Một hệ thống dùng atomic flag để báo cache đã sẵn sàng nhưng producer tiếp tục sửa map sau khi bật flag, khiến reader và writer truy cập dữ liệu cùng lúc.
Một thư viện dùng atomic.Value chứa các phiên bản cấu hình với kiểu concrete khác nhau sau mỗi lần reload, khiến thao tác Store ở lần reload đặc biệt bị panic.
Một module dùng atomic.Pointer để xuất bản pointer tới struct rồi tiếp tục mutate chính struct đó, làm việc đọc pointer an toàn nhưng nội dung vẫn bị race.
Một worker thay object hiện tại bằng atomic pointer, nhưng object cũ có file handle được đóng ngay trong khi consumer đã nắm pointer cũ và vẫn đọc file.
Một ứng dụng dùng CompareAndSwap một lần để chỉ định goroutine thực hiện cleanup, nhưng nhánh thất bại không chờ cleanup hoàn thành rồi tiếp tục dùng resource đã bắt đầu đóng.
Một hệ thống tính tồn kho bằng Load rồi Store trên atomic counter riêng rẽ, nhiều request đồng thời đọc cùng giá trị cũ và ghi đè cập nhật của nhau.
Một thư viện dùng atomic counter cho ID rồi ánh xạ các ID vào map dùng chung không khóa, khiến tính duy nhất của số đếm không ngăn được lỗi map concurrent access.
Một ứng dụng dùng unsafe pointer để ép kiểu vùng byte thành struct chia sẻ, compiler và CPU có thể quan sát layout không phù hợp alignment và sinh dữ liệu sai dưới tải.
Một chương trình cấp object trong sync.Pool và giả định nó sẽ còn ở pool cho lần mượn tiếp theo, nhưng runtime có thể loại bỏ object giữa các chu kỳ GC.
Một worker trả buffer vào sync.Pool ngay khi enqueue pointer cho consumer, khiến producer khác mượn và ghi đè buffer trước khi consumer xử lý xong.
Một cache lấy object từ sync.Pool nhưng không reset field owner ID và token trước khi tái sử dụng, làm log request sau chứa thông tin của request trước.
Một nhóm dùng sync.Map cho mọi loại truy cập vì nghĩ nó luôn nhanh hơn map và mutex, nhưng workload cập nhật cùng key liên tục tạo contention và allocation lớn.
Một service lưu pointer đến slice bên trong sync.Map nhưng các goroutine sửa slice in-place không đồng bộ, dù thao tác Load/Store của map được bảo vệ.
Một thư viện gọi LoadOrStore để tạo kết nối nếu chưa có, nhưng tạo connection với side effect trước lời gọi nên hai request vẫn mở thừa hai kết nối dù chỉ một bản được lưu.
Một worker đọc biến cấu hình thông thường ngay sau khi một goroutine khác ghi và đóng channel done, nhưng một đường code khác đọc trước khi nhận tín hiệu đóng nên vẫn xuất hiện data race.
Một ứng dụng gửi pointer qua channel và tin phép gửi đã đảm bảo toàn bộ vòng đời an toàn, nhưng sender tiếp tục mutate object sau khi gửi trong khi receiver đang đọc.
Một service dùng một biến bool thông thường để báo hoàn tất và kiểm tra trong vòng busy loop, bản build tối ưu có lúc không quan sát được thay đổi từ goroutine khác.
Một thư viện sử dụng time.Sleep để chờ cho goroutine ghi map xong rồi mới đọc, test qua ở máy nhanh nhưng không tạo quan hệ happens-before khi tải thay đổi.
Một hệ thống dùng atomic chỉ cho một flag trạng thái nhưng vẫn cần đồng bộ chuỗi thay đổi nhiều field, nên snapshot cấu hình được publish thiếu nhất quán giữa các goroutine.
Một nhóm thêm nhiều mutex nhỏ để giảm contention nhưng các nghiệp vụ cần lấy hai khóa với thứ tự khác nhau, khiến độ trễ và rủi ro deadlock tăng dù microbenchmark cải thiện.
Một HTTP handler nhận context từ request nhưng helper truy vấn database lại dùng context.Background, khiến truy vấn tiếp tục chạy và giữ connection sau khi người dùng ngắt kết nối.
Một dịch vụ tạo context.WithTimeout cho từng request nhưng quên gọi cancel ở đường thành công, làm tài nguyên timer và quan hệ hủy được giữ không cần thiết cho tới hết deadline.
Một chương trình tạo nhiều goroutine con từ cùng một request nhưng chỉ truyền context cho bước đầu, các lời gọi RPC ở bước sau không bị hủy khi request đã hết hạn.
Một API đặt deadline riêng dài hơn deadline của request cha rồi kỳ vọng có thêm thời gian hoàn tất; tác vụ vẫn bị hủy sớm theo deadline kế thừa của parent context.
Một service truyền context.TODO qua nhiều tầng vì chưa thiết kế chính sách timeout, khiến công việc không có deadline rõ ràng và tồn đọng khi upstream mất phản hồi.
Một chương trình dùng context.WithValue để lưu một object cấu hình mutable dùng chung qua nhiều request, làm dữ liệu bị race khi goroutine cập nhật object sau khi bắt đầu xử lý.
Một nhóm đưa toàn bộ payload lớn vào context value cho tiện truyền qua các helper, khiến mỗi tác vụ bất đồng bộ giữ thêm reference tới dữ liệu không cần thiết và memory footprint tăng.
Một worker xử lý event đã nhận từ hàng đợi, nhận tín hiệu ctx.Done giữa lúc ghi database rồi trả lỗi hủy như thể chưa có thao tác nào được commit.
Một thư viện gọi ctx.Err sau khi thao tác I/O báo lỗi, nhưng luôn trả context.Canceled dù nguyên nhân thực là timeout của upstream hoặc lỗi kết nối cần phân loại riêng.
Một hệ thống tạo context.WithCancelCause để mô tả nguyên nhân hủy, nhưng các lớp chỉ kiểm tra ctx.Err nên thông tin lỗi điều phối gốc không được ghi vào trace cuối.
Một fan-out gồm nhiều goroutine cùng truy vấn các service, một nhánh báo lỗi quan trọng nhưng những nhánh khác không nhận tín hiệu hủy và vẫn tiêu thụ connection.
Một ứng dụng dùng errgroup.WithContext để chạy nhiều tác vụ, nhưng code không gọi Wait trước khi đóng resource dùng chung khiến các goroutine còn chạy bị use-after-close.
Một nhóm dùng errgroup có giới hạn concurrency nhưng tạo goroutine phụ không thuộc group bên trong từng task, khiến số công việc thực tế vượt xa giới hạn đã thiết lập.
Một job nhận tín hiệu hủy nhưng nhánh cleanup của worker vẫn gửi kết quả vào channel không có receiver, làm shutdown treo ngay sau khi context đã canceled.
Một service dùng signal.NotifyContext để dừng khi nhận SIGTERM, nhưng một số background goroutine tiếp tục chờ channel không lắng nghe Done nên tiến trình không kết thúc đúng hạn.
Một chương trình dùng cùng một context đã hủy cho lần retry mới của job, khiến lần thử lại thất bại ngay lập tức mặc dù dịch vụ bên ngoài đã phục hồi.
Một hệ thống dùng context.WithoutCancel cho công việc audit sau response, nhưng quên đặt deadline và cơ chế ownership riêng nên audit goroutine có thể sống vô hạn.
Một consumer nhận ctx.Done và thoát ngay dù queue vẫn còn các sự kiện phải xử lý bền vững, khiến những message đã được producer xác nhận enqueue không được xử lý.
Một dịch vụ đặt timeout ở từng tầng độc lập bằng toàn bộ mức SLA, khiến request đi qua năm tầng có thể tiêu tốn nhiều lần thời gian cho phép trước khi trả lỗi.
Một job xử lý nhiều tenant dùng chung semaphore toàn cục, tenant có tải lớn chiếm hầu hết permit khiến tenant nhỏ bị chờ rất lâu dù tổng throughput cao.
Một chương trình giới hạn worker bằng buffered channel làm semaphore nhưng nhánh xử lý panic không trả token, sau nhiều lỗi hệ thống mất hết permit và ngừng nhận việc.
Một producer lấy permit trước khi xếp việc nhưng sau khi task bị hủy vẫn giữ token đến cuối timeout, khiến hệ thống thiếu capacity mặc dù task không còn chạy.
Một API áp giới hạn số goroutine nhưng không giới hạn số item trong queue chờ, đỉnh lưu lượng gây RAM tăng liên tục dù worker concurrency luôn ổn định.
Một worker pool cố tăng số worker để giải quyết backlog nhưng downstream chỉ cho phép ít kết nối; số timeout và retry tăng mà số tác vụ xử lý thành công lại giảm.
Một dịch vụ retry request bằng nhiều goroutine cùng lúc khi upstream trả 429, khiến giới hạn tốc độ ở phía đối tác bị vượt xa trong lúc sự cố kéo dài.
Một API dùng một hàng đợi ưu tiên chung cho tất cả job, công việc ưu tiên cao liên tục tới làm công việc ưu tiên thấp bị starvation dù không có deadlock.
Một hệ thống nhận dữ liệu cảm biến cần ưu tiên tính mới nhưng lại block producer khi buffer đầy, khiến mẫu mới bị đến trễ và dashboard tiếp tục hiển thị các mẫu quá cũ.
Một pipeline batch có nhiều bước xử lý với queue riêng, nhưng dashboard chỉ giám sát queue đầu nên nghẽn tại bước xuất file chỉ được phát hiện khi mọi queue đã đầy.
Một web service trả HTTP 202 ngay sau khi gửi job vào channel trong bộ nhớ, nhưng container restart làm mất job chưa chạy và không có cách khôi phục cho client.
Một consumer xử lý event rồi commit giao dịch thành công nhưng bị kill trước khi đánh dấu đã nhận; producer gửi lại cùng event và hệ thống tạo bản ghi trùng.
Một nhóm định nghĩa graceful shutdown là đóng listener HTTP nhưng không chờ các worker ghi dữ liệu ra kho lưu trữ, khiến các task cuối bị cắt ngang khi deploy.
Một service đóng database pool trước khi chờ goroutine đang thực thi hoàn tất, làm những request đang được drain báo lỗi tài nguyên đã đóng dù không quá hạn.
Một chương trình gọi close trên output channel khi nhận stop nhưng các worker vẫn có thể gửi vào channel, khiến panic chỉ xuất hiện khi SIGTERM trùng với xử lý cuối.
Một ứng dụng lưu tài nguyên chung trong singleton và tạo lại worker pool khi reload cấu hình, nhưng worker của pool cũ vẫn sống và cùng ghi trạng thái với pool mới.
Một đội dùng số lượng goroutine hiện tại làm chỉ số sức khỏe duy nhất, nhưng số goroutine không tăng dù hàng trăm request đang bị khóa ở downstream và p99 tăng mạnh.
Một ứng dụng phát hiện tăng goroutine count theo thời gian nhưng chỉ lấy heap profile, chưa thu goroutine stack để thấy nhiều task đang chờ gửi vào cùng channel.
Một sự cố production cho thấy tất cả goroutine chờ vô thời hạn, nhưng nhóm không lưu goroutine dump hay trạng thái channel nên khó xác định chu trình chờ và nguồn blocked.
Một đội dùng go test -race và thấy data race ở cache thống kê, nhưng test vẫn qua chức năng; nhóm chưa đánh giá ảnh hưởng của race đối với dữ liệu sản xuất.
Một chương trình chạy unit test đồng thời bằng cách thêm time.Sleep để chờ task xong, khiến suite flaky trên CI bận dù logic có thể kiểm tra bằng tín hiệu hoàn tất rõ ràng.
Một nhóm kiểm thử channel với một producer và một consumer nhưng production có nhiều producer cùng ghi, khiến lỗi đóng channel và mất thứ tự chỉ xuất hiện sau khi scale.
Một service bị chậm nhưng CPU thấp, team chỉ nhìn CPU profile mà không quan sát block profile và mutex contention để nhận diện thời gian goroutine chờ khóa.
Một chương trình thu trace trong vài phút xảy ra nghẽn, nhưng không gắn nhãn request nên các khoảng block và wakeup của goroutine không thể ghép với luồng nghiệp vụ.
Một nhóm benchmark worker pool trên máy nhàn và chọn số worker cao, nhưng production chạy dưới CPU quota và giới hạn băng thông nên throughput giảm và latency p99 tăng.
Một hệ thống có quy trình failover chuyển queue sang instance khác, nhưng task chưa hoàn tất và task đang xử lý không có trạng thái bền vững nên kết quả bị thiếu hoặc nhân đôi.
Một thư viện xây API khởi tạo goroutine và trả channel kết quả, nhưng không mô tả điều kiện đóng channel, giới hạn buffer và quyền hủy nên các ứng dụng tích hợp dùng sai vòng đời.
