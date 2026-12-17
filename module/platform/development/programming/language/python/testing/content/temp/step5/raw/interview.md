Khi một hàm Python vừa tính toán dữ liệu vừa gọi API ngoài, bạn sẽ xác định ranh giới giữa unit test và integration test như thế nào để phép thử vẫn nhanh nhưng phản ánh đúng rủi ro nghiệp vụ?
Bạn sẽ lựa chọn các trường hợp bình thường, biên, đầu vào không hợp lệ và ngoại lệ cho một hàm tính chiết khấu nhiều ngưỡng như thế nào để phát hiện lỗi mà bộ ví dụ điển hình bỏ sót?
Nếu một dự án Python không có test và liên tục phát sinh lỗi hồi quy khi sửa code, bạn sẽ đánh giá phần nào cần viết characterization test trước khi refactor và dựa trên tiêu chí nào?
Khi người quản lý chỉ đo chất lượng bằng số lượng test case, bạn sẽ giải thích khác biệt giữa số lượng phép thử, độ tin cậy của oracle và mức độ bao phủ rủi ro nghiệp vụ như thế nào?
Bạn sẽ tổ chức mô hình test pyramid cho một dịch vụ Python có logic miền, cơ sở dữ liệu, HTTP API và giao diện quản trị để tránh cả kiểm thử trùng lặp lẫn điểm mù như thế nào?
Khi một test chỉ assert rằng hàm không ném ngoại lệ, bạn sẽ kiểm tra chất lượng assertion và thiết kế phép thử phát hiện kết quả sai nhưng vẫn trả về thành công như thế nào?
Bạn sẽ phân biệt regression test và kiểm thử đặc tính mới trong quá trình sửa bug dữ liệu làm tròn, và làm thế nào chứng minh test thực sự thất bại trước bản sửa?
Bạn sẽ đặt tên, chia module và bố trí thư mục test Python thế nào để người mới tìm được trách nhiệm từng test mà không phụ thuộc chi tiết triển khai dễ thay đổi?
Một dự án dùng unittest.TestCase và pytest cùng lúc có thể tổ chức chạy chung ra sao, và những giới hạn nào của fixture injection cần lưu ý khi kế thừa unittest.TestCase?
Bạn sẽ so sánh setUp, tearDown, setUpClass và addCleanup của unittest trong việc quản lý tài nguyên tạm thời, nhất là khi bước thiết lập bị lỗi giữa chừng, như thế nào?
Khi một unittest dùng subTest để thử nhiều tổ hợp đầu vào, bạn sẽ cân nhắc lợi ích chẩn đoán lỗi so với việc chuyển sang pytest.mark.parametrize theo tiêu chí nào?
Bạn sẽ giải thích cách unittest discovery tìm module, tên class và tên method test, đồng thời xử lý tình huống các file thử nghiệm tồn tại nhưng không được phát hiện ra sao?
Với pytest, bạn sẽ xác định quy tắc discovery cho tên file, function, class và cấu hình python_files khi một kho mã dùng quy ước tên riêng như thế nào?
Một bộ pytest có các assertion trên dictionary lồng nhau; bạn sẽ khai thác assertion rewriting và thông điệp thất bại để việc điều tra sai lệch trở nên cụ thể như thế nào?
Khi một phép thử bị skip do thiếu dịch vụ ngoài, bạn sẽ chọn pytest.skip, skipif hay xfail và mô tả điều kiện loại trừ để không che giấu lỗi sản phẩm như thế nào?
Bạn sẽ dùng strict xfail trong pytest ở trường hợp nào để tránh tình trạng bug đã được sửa nhưng phép thử vẫn bị xem là thất bại kỳ vọng?
Một thư viện chạy nhiều phiên bản Python và hệ điều hành; bạn sẽ phân loại marker và chọn tập test bằng pytest -m như thế nào để CI chạy đúng phần cần thiết?
Khi test cần capture cảnh báo DeprecationWarning, bạn sẽ sử dụng cơ chế kiểm tra warning và cấu hình filterwarnings thế nào để không tắt các cảnh báo ngoài ý muốn?
Một phép thử đôi khi dùng dữ liệu random và thất bại khó tái hiện; bạn sẽ kiểm soát seed, ghi lại input và thông tin môi trường ra sao để hỗ trợ tái lập sự cố?
Khi pytest -q chạy thành công trên máy phát triển nhưng CI gặp ImportError, bạn sẽ điều tra import path, package layout, môi trường cài đặt và chế độ import của pytest như thế nào?
Bạn sẽ quyết định đặt fixture trong test module, conftest.py hay plugin pytest riêng dựa trên phạm vi tái sử dụng và khả năng hiểu phụ thuộc ngầm như thế nào?
Một fixture pytest khởi tạo đối tượng tốn kém và đang được gọi cho từng test; bạn sẽ cân nhắc scope function, class, module, package và session ra sao để tránh chia sẻ trạng thái bẩn?
Nếu hai test chạy riêng đều đạt nhưng khi chạy cùng nhau lại ảnh hưởng dữ liệu fixture scope session, bạn sẽ truy nguyên mutation và thiết kế lại ranh giới cô lập như thế nào?
Bạn sẽ sử dụng fixture phụ thuộc fixture khác để dựng client API có token xác thực, database và cấu hình môi trường ra sao mà không biến dependency graph thành một mạng khó theo dõi?
Một fixture pytest dùng yield để cấp phát tài nguyên rồi teardown; bạn sẽ phân tích điều gì xảy ra với cleanup khi một dependency trước yield phát exception như thế nào?
Bạn sẽ dùng request.addfinalizer trong trường hợp nào và so sánh độ an toàn của finalizer với cleanup sau yield khi một bước setup có thể thất bại như thế nào?
Khi nhiều test cần các bản dữ liệu mẫu khác nhau nhưng chỉ có một fixture chung, bạn sẽ cân nhắc fixture factory thay vì một fixture có quá nhiều tham số ra sao?
Bạn sẽ giải thích khác biệt giữa fixture autouse và fixture được yêu cầu tường minh, và khi nào autouse trở thành nguồn gây side effect khó nhìn thấy trong test?
Khi một fixture cần đọc tên test marker để cấu hình dữ liệu theo từng trường hợp, bạn sẽ dùng request fixture thế nào mà vẫn giữ phép thử dễ hiểu và dễ bảo trì?
Một nhóm gặp lỗi fixture not found chỉ khi chạy test từ thư mục con; bạn sẽ kiểm tra cấu trúc conftest.py, vùng nhìn thấy fixture và rootdir như thế nào?
Bạn sẽ thiết kế fixture tmp_path để mỗi test thao tác file và thư mục độc lập, đồng thời kiểm tra cleanup và encoding khi chạy trên Windows lẫn Linux như thế nào?
Bạn sẽ kiểm tra đầu ra stdout, stderr, exit code của một hàm CLI Python bằng capsys hoặc capfd như thế nào, đặc biệt khi code bên dưới ghi ra file descriptor?
Một test cần khẳng định log chứa correlation ID và mức severity thích hợp; bạn sẽ dùng caplog thế nào để tránh so sánh toàn bộ chuỗi log quá mong manh?
Khi test tạm sửa biến môi trường và sys.path, bạn sẽ chọn monkeypatch.setenv, monkeypatch.setattr hay monkeypatch.syspath_prepend sao cho trạng thái được phục hồi sau test như thế nào?
Bạn sẽ dùng pytest.mark.parametrize để kiểm tra ma trận đầu vào hợp lệ và không hợp lệ mà mỗi trường hợp vẫn có id dễ đọc trong báo cáo thất bại như thế nào?
Một test tham số hóa nhận danh sách mutable rồi hàm được kiểm thử sửa ngay danh sách đó; bạn sẽ nhận diện nguy cơ chia sẻ object giữa các param case và cô lập dữ liệu ra sao?
Bạn sẽ giải thích indirect parametrization của pytest hoạt động thế nào và khi nào nên tạo fixture theo tham số thay vì khởi tạo tài nguyên ngoài ngay lúc collection?
Khi dùng pytest_generate_tests để tạo cases động, bạn sẽ giới hạn số tổ hợp và đảm bảo tính ổn định của test IDs giữa các lần chạy như thế nào?
Bạn sẽ kiểm tra exception bằng pytest.raises hoặc assertRaises sao cho không chỉ đúng loại lỗi mà còn xác thực thuộc tính hoặc thông điệp mang ý nghĩa nghiệp vụ như thế nào?
Một test dùng assert gần đúng cho số thực và thời gian; bạn sẽ chọn dung sai tương đối, tuyệt đối hoặc so sánh theo miền ứng dụng như thế nào để tránh cả false positive lẫn false negative?
Bạn sẽ phân biệt mock, stub, fake và spy trong một ứng dụng Python và giải thích loại test double nào phù hợp với hành vi cần quan sát ở từng tầng như thế nào?
Khi dùng unittest.mock.patch cho một dependency được import bằng from package import function, bạn sẽ xác định nơi patch dựa trên vị trí lookup của code đang kiểm thử như thế nào?
Một test patch module nguồn nhưng code đang test vẫn gọi object thật từ tên đã import trước; bạn sẽ giải thích vì sao và xác định đúng patch target bằng cách nào?
Bạn sẽ chọn Mock, MagicMock và AsyncMock như thế nào cho các dependency có phương thức đồng bộ, magic methods và coroutine để tránh mock đi qua nhánh sai?
Một mock tạo ra bất kỳ attribute nào theo yêu cầu khiến test vẫn đạt dù production đổi tên API; bạn sẽ dùng spec, spec_set hay autospec để phát hiện sai hợp đồng như thế nào?
Bạn sẽ dùng side_effect để mô phỏng một chuỗi kết quả rồi phát exception ở lần gọi cuối như thế nào, và khi nào cần kiểm tra call_args_list thay cho chỉ assert_called_once?
Khi một service gọi hai dependency theo thứ tự có ý nghĩa giao dịch, bạn sẽ kiểm tra thứ tự call và dữ liệu truyền vào mà không ràng buộc cả chi tiết triển khai không quan trọng ra sao?
Một hàm cần patch thời gian, UUID và dữ liệu random để chạy ổn định; bạn sẽ chọn injection hay patch từng API và cân nhắc nguy cơ mock che giấu hợp đồng như thế nào?
Bạn sẽ kiểm tra context manager được trả về từ mock của open() hoặc thư viện file thế nào để xác nhận đúng dữ liệu được ghi và tài nguyên đã được đóng?
Một test API giả lập response bằng Mock nhưng kết quả thực tế cần mô phỏng timeout và HTTP error; bạn sẽ phân tách lỗi vận chuyển, lỗi giao thức và lỗi payload khi tạo fake ra sao?
Bạn sẽ lựa chọn monkeypatch, unittest.mock.patch hay dependency injection khi một service Python có client mạng và repository, xét tới khả năng refactor cùng tính cô lập, như thế nào?
Khi dùng mock để xác thực quá nhiều phương thức nội bộ, test bị vỡ dù hành vi công khai vẫn đúng; bạn sẽ nhận diện over-mocking và chuyển sang assert kết quả quan sát được ra sao?
Một test mock async function nhưng quên await coroutine trả về; bạn sẽ xác minh mock đã được awaited bằng assert_awaited và phân biệt call với await như thế nào?
Bạn sẽ phân biệt patch.object trên instance với patch trên class khi method hoặc property được tra cứu qua descriptor, và kiểm tra ảnh hưởng tới các instance khác ra sao?
Khi một client có retry theo backoff, bạn sẽ kiểm thử giới hạn số lần thử, điều kiện dừng và hành vi cuối cùng như thế nào mà không sleep thật trong mỗi test?
Bạn sẽ giả lập lỗi nhất thời rồi hồi phục của API thanh toán mà vẫn xác nhận tính idempotent của thao tác nghiệp vụ, thay vì chỉ đếm số lần gọi mock, như thế nào?
Nếu test double của repository trả dữ liệu lý tưởng khác với schema thực tế ở production, bạn sẽ bổ sung contract test nào để ngăn sai khác này tồn tại lâu dài?
Bạn sẽ xác định lúc nào Hypothesis mang lại giá trị hơn pytest.mark.parametrize, nhất là với parser, bộ sắp xếp và chuyển đổi dữ liệu có không gian đầu vào lớn, như thế nào?
Một hàm chuẩn hóa chuỗi Unicode có nhiều tình huống biên, bạn sẽ xây chiến lược sinh dữ liệu Hypothesis để bao gồm chuỗi rỗng, dấu tổ hợp và ký tự đặc biệt ra sao?
Bạn sẽ định nghĩa invariant cho hàm encode/decode dữ liệu nhị phân bằng property-based testing thế nào để xác định trường hợp round-trip cần đúng và trường hợp ngoại lệ hợp lệ?
Khi Hypothesis tìm được một counterexample nhỏ sau quá trình shrinking, bạn sẽ phân tích nó và đưa thành regression test cố định mà không mất lợi ích sinh dữ liệu như thế nào?
Bạn sẽ kiểm soát sự khác biệt giữa example database, max_examples, deadline và seed của Hypothesis khi một lỗi chỉ xuất hiện trên CI như thế nào?
Một chiến lược Hypothesis dùng assume() để loại phần lớn dữ liệu, khiến test báo health check; bạn sẽ thiết kế lại generators để tạo dữ liệu hợp lệ hiệu quả hơn thế nào?
Bạn sẽ dùng st.builds, st.one_of và chiến lược composite như thế nào để sinh object có nhiều trường phụ thuộc nhau mà vẫn đủ đa dạng để tìm lỗi?
Khi cần sinh danh sách không trùng mã định danh hoặc dictionary có quan hệ ràng buộc giữa key và value, bạn sẽ mô hình hóa chiến lược Hypothesis thế nào thay vì lọc dữ liệu hàng loạt?
Bạn sẽ kiểm thử hàm có nhiều bước thao tác trạng thái bằng RuleBasedStateMachine của Hypothesis thế nào và xác định invariant giữa các bước ra sao?
Một bài property-based test dùng thời gian hiện tại và API ngoài, dẫn đến dữ liệu phản ví dụ không tái lập; bạn sẽ cô lập nguồn không xác định và chuẩn bị môi trường kiểm thử như thế nào?
Bạn sẽ phân biệt ví dụ khai báo bằng @example với test case thông thường và những tình huống nào nên giữ ví dụ cố định để bảo vệ hành vi đã từng lỗi?
Khi một property thất bại chỉ trên CPython một phiên bản cụ thể, bạn sẽ thu thập môi trường, cấu hình Hypothesis và dữ liệu shrinking thế nào để phân biệt bug thư viện với khác biệt runtime?
Một hàm async được gắn pytest.mark.asyncio trong dự án có nhiều event loop fixture, bạn sẽ thiết kế phạm vi vòng đời loop và tài nguyên async sao cho tránh lỗi gắn với loop khác như thế nào?
Bạn sẽ xác minh coroutine đã được await và tạo kết quả dự kiến bằng pytest-asyncio, thay vì chỉ assert một coroutine object truthy, như thế nào?
Một ứng dụng chạy nhiều coroutine đồng thời và tổng số dư đôi lúc sai do race, bạn sẽ tạo kiểm thử có điều phối điểm đồng bộ để tái hiện interleaving quan trọng ra sao?
Bạn sẽ dùng asyncio.Event, asyncio.Queue hoặc barrier phù hợp trong test để điều khiển thứ tự các task mà không dựa vào sleep theo thời gian cố định như thế nào?
Một coroutine có timeout và nhánh hủy bằng CancelledError, bạn sẽ kiểm tra cleanup khi bị cancel và phân biệt hành vi cancel với lỗi mạng thông thường như thế nào?
Khi task nền vẫn còn chạy sau khi test async kết thúc và làm test kế tiếp thất bại, bạn sẽ phát hiện task leakage và tổ chức teardown để không bỏ sót exception như thế nào?
Một ứng dụng dùng asyncio.TaskGroup để chạy tác vụ song song, bạn sẽ thử nhiều task cùng lỗi và xem nhóm ngoại lệ được lan truyền hoặc xử lý như thế nào?
Bạn sẽ kiểm thử AsyncMock được inject vào service để khẳng định số lần await, thứ tự gọi và tình huống coroutine ném exception mà không thực thi I/O thật như thế nào?
Khi dùng httpx.AsyncClient để kiểm thử một ứng dụng ASGI, bạn sẽ tổ chức lifespan startup/shutdown và kết nối DB giả lập thế nào để không nhầm client với máy chủ thực?
Một endpoint stream phản hồi từng phần dữ liệu, bạn sẽ kiểm thử việc consumer đọc dở rồi đóng kết nối, đồng thời xác nhận tài nguyên phía server được giải phóng ra sao?
Bạn sẽ kiểm thử những nhánh đồng bộ và bất đồng bộ cùng chia sẻ cache hoặc connection pool như thế nào để nhận diện giả định sai về thread safety hoặc event loop?
Khi test async đôi lúc thất bại do timeout trên runner tải cao, bạn sẽ phân biệt độ trễ chấp nhận được với deadlock và loại bỏ sự phụ thuộc vào thời gian cứng ra sao?
Một repository dùng SQLite in-memory ở test nhưng PostgreSQL thật trong production; bạn sẽ quyết định phần kiểm thử nào cần chạy trên đúng hệ DB đích để phát hiện sai khác SQL như thế nào?
Bạn sẽ dựng fixture database theo transaction và rollback sau từng test như thế nào để giữ các ca kiểm thử cô lập nhưng vẫn kiểm tra commit/rollback nghiệp vụ thực tế?
Một phép thử lưu bản ghi đi qua nhiều connection và transaction riêng, bạn sẽ đánh giá giới hạn của chiến lược rollback fixture và lựa chọn cleanup khác như thế nào?
Khi test chạy song song trên pytest-xdist mà dùng chung schema và sequence của DB, bạn sẽ phân tách dữ liệu, tên database hoặc khóa tài nguyên để tránh xung đột ra sao?
Bạn sẽ kiểm tra một migration thêm cột không nullable trên dữ liệu cũ, bao gồm khả năng rollback và tương thích ngược giữa phiên bản ứng dụng mới/cũ, như thế nào?
Một service phụ thuộc Redis và message broker, bạn sẽ lựa chọn fake in-memory hay dịch vụ thực trong test integration để xác minh semantics TTL, thứ tự sự kiện và retry ra sao?
Khi fixture khởi tạo container DB quá chậm, bạn sẽ tối ưu vòng đời container và seed dữ liệu sao cho CI vẫn đáng tin và không làm test phụ thuộc thứ tự chạy như thế nào?
Một API FastAPI hoặc Flask có middleware xác thực, bạn sẽ thiết kế test về quyền truy cập, status code, header và payload sao cho phân biệt lỗi xác thực với lỗi validation như thế nào?
Bạn sẽ kiểm thử JSON schema và dữ liệu trả về của API theo contract mà không khiến mọi lần đổi thứ tự trường hoặc định dạng vô hại làm test vỡ ra sao?
Một request HTTP tới service giả lập trả 429 kèm Retry-After, bạn sẽ kiểm tra retry/backoff, giới hạn thử lại và không gửi lại thao tác không idempotent như thế nào?
Khi test API thay thế dependency injection bằng stub, bạn sẽ bảo đảm override được dọn sau test và không ảnh hưởng request hoặc test tiếp theo như thế nào?
Một endpoint nhận multipart upload có giới hạn kích thước và định dạng file, bạn sẽ xây test cho payload rỗng, file sai MIME, dữ liệu quá lớn và lỗi đọc stream như thế nào?
Bạn sẽ kiểm tra một API có pagination và cursor để xác nhận không lặp hoặc mất bản ghi khi dữ liệu thay đổi trong lúc duyệt nhiều trang như thế nào?
Khi một service đẩy event vào hàng đợi sau khi commit DB, bạn sẽ thiết kế integration test xác minh thứ tự bền vững, tình huống rollback và khả năng gửi lại như thế nào?
Một HTTP client nội bộ có timeout khác nhau cho connect/read/write, bạn sẽ dùng mock transport hoặc server test để mô phỏng từng loại lỗi và kiểm tra phân loại chúng ra sao?
Bạn sẽ thiết kế kiểm thử contract giữa hai microservice Python độc lập nhằm phát hiện schema không tương thích trước khi triển khai mà không phải dựng toàn bộ hệ thống như thế nào?
Khi test REST API phụ thuộc token hết hạn và thời gian server, bạn sẽ tiêm đồng hồ cố định và xây bộ test refresh/revoke token để không bị lệch múi giờ ra sao?
Một ứng dụng CLI viết bằng argparse hoặc Click có nhiều lệnh và tùy chọn, bạn sẽ kiểm tra help, parse lỗi và exit code với CliRunner hoặc subprocess theo tiêu chí nào?
Bạn sẽ kiểm thử lệnh CLI đọc stdin, ghi stdout/stderr và tạo file kết quả thế nào để xác minh tương tác thực tế mà không để dữ liệu tạm rò sang ca kiểm thử khác?
Một CLI Python gọi sys.exit trong đường lỗi; bạn sẽ xác minh mã thoát và thông điệp cho người dùng thế nào mà không khiến toàn bộ phiên chạy test bị dừng?
Khi kiểm thử một trình duyệt bằng Playwright, bạn sẽ thiết kế locator theo role, label hoặc test id để ổn định hơn các CSS selector gắn chặt với cấu trúc DOM như thế nào?
Một luồng UI gồm đăng nhập, tạo đơn và xác nhận trạng thái qua API có thể trễ, bạn sẽ dùng auto-wait và assertion retry của Playwright như thế nào thay vì sleep cố định?
Bạn sẽ kiểm thử nhiều tab, popup và download trong Playwright với context độc lập như thế nào để kết quả không bị phụ thuộc phiên đăng nhập hoặc file tải từ test khác?
Một trang dùng iframe và Shadow DOM, bạn sẽ quyết định chiến lược locator, chờ sự kiện và kiểm tra các phần tử bị che hoặc mất khả năng tương tác ra sao?
Khi Selenium gặp stale element reference sau khi React hoặc Vue rerender danh sách, bạn sẽ sử dụng explicit wait và tìm lại element để test phản ánh hành vi người dùng như thế nào?
Bạn sẽ so sánh implicit wait, explicit wait và polling của Selenium trong việc phát hiện loading state để tránh cả timeout giả và tăng thời gian chạy bộ test như thế nào?
Một luồng thanh toán chạy trên nhiều kích thước viewport và trình duyệt, bạn sẽ phân bổ phép thử cross-browser như thế nào để tối ưu chi phí nhưng vẫn phát hiện sai khác hiển thị/chức năng?
Một test trình duyệt thất bại trong CI mà không tái hiện trên máy phát triển, bạn sẽ thu thập trace, video, screenshot, console log và network log để xác định nguyên nhân nào trước?
Bạn sẽ xây test khả năng truy cập bàn phím và nhãn ARIA ở form phức tạp như thế nào, và giải thích giới hạn của phép kiểm tra accessibility tự động so với đánh giá thủ công ra sao?
Khi test screenshot bị thay đổi bởi font, DPI hoặc animation, bạn sẽ kiểm soát môi trường và khoanh vùng so sánh ảnh để giảm false positive mà vẫn phát hiện regression hữu ích như thế nào?
Bạn sẽ quyết định lúc nào cần mock route network trong Playwright và lúc nào nên giữ backend test thực để tránh hành trình UI chỉ chứng minh các giả lập hoạt động như thế nào?
Một hệ thống có CAPTCHA, OTP hoặc dịch vụ thanh toán ngoài, bạn sẽ thiết kế chế độ kiểm thử được hỗ trợ chính thức để xác nhận workflow mà không phụ thuộc dịch vụ production như thế nào?
Khi độ bao phủ dòng cao nhưng lỗi ở nhánh exception liên tục lọt production, bạn sẽ dùng branch coverage và phân tích nhánh chưa chạy để đặt mục tiêu kiểm thử hợp lý như thế nào?
Bạn sẽ cấu hình coverage.py với pytest-cov để gom báo cáo từ subprocess, worker song song và nhiều job CI mà không vô tình ghi đè dữ liệu bao phủ như thế nào?
Một module có tỷ lệ coverage thấp vì mã generated, adapter hạ tầng và nhánh khó kích hoạt, bạn sẽ quyết định các quy tắc omit/pragma no cover nào có thể chấp nhận được như thế nào?
Bạn sẽ dùng mutation testing để đánh giá sức mạnh assertion trong bộ unit test và xử lý những mutant sống sót do test yếu hoặc logic tương đương như thế nào?
Một nhóm báo cáo rằng test suite 100% pass nhưng nhiều test đã bị xfail hoặc skip trong thời gian dài, bạn sẽ phân tích số lượng, nguyên nhân và chính sách hết hạn như thế nào?
Khi một test ngẫu nhiên thất bại một lần trong 100 lượt CI, bạn sẽ thiết lập quy trình thu thập seed, thứ tự chạy, log và phép lặp để xác minh flakiness ra sao?
Bạn sẽ phân biệt test flaky do phụ thuộc thời gian, dữ liệu chia sẻ, chạy song song, I/O ngoài và race condition bằng một phương án điều tra có kiểm soát như thế nào?
Một test cần chạy lại vài lần để qua CI nhưng cả nhóm muốn bật pytest-rerunfailures ngay, bạn sẽ đặt nguyên tắc retry/quarantine sao cho không che mất lỗi thật như thế nào?
Bạn sẽ cân nhắc random order và chạy test độc lập theo từng shard để phát hiện phụ thuộc thứ tự, cũng như xử lý fixture dùng trạng thái process-wide ra sao?
Khi chuyển bộ pytest sang pytest-xdist để chạy song song, bạn sẽ nhận diện fixture không an toàn, cổng mạng cố định, file output chung và ranh giới cấp tài nguyên như thế nào?
Bạn sẽ xác định tập smoke test, pull request test, nightly integration test và end-to-end test theo ngân sách thời gian chạy và mức độ rủi ro thay đổi của code ra sao?
Một pull request sửa business rule nhưng CI chỉ chạy test theo đường dẫn file đã thay đổi, bạn sẽ đánh giá rủi ro bỏ sót ảnh hưởng gián tiếp và thiết kế bộ test bắt buộc như thế nào?
Bạn sẽ dùng matrix CI theo phiên bản Python, hệ điều hành và dependency quan trọng như thế nào để phân biệt lỗi compatibility với test failure ngẫu nhiên?
Khi một test cần bí mật API token trong CI, bạn sẽ quản lý secret và log sao cho vẫn kiểm tra luồng xác thực mà không rò rỉ giá trị nhạy cảm qua artifact như thế nào?
Một pipeline chạy pytest trên máy cá nhân nhưng khác nhau vì dependency và timezone, bạn sẽ khóa môi trường, thiết lập locale và kiểm soát dữ liệu kiểm thử ở CI ra sao?
Bạn sẽ tổ chức báo cáo JUnit XML, coverage report và artifact log/trace trong CI như thế nào để người sửa lỗi xác định ngay test, môi trường và bước thất bại?
Khi chạy test ở nhiều worker tạo ra log lẫn nhau, bạn sẽ thiết lập correlation ID, tên test và output riêng từng worker để dựng lại thứ tự sự kiện như thế nào?
Bạn sẽ thiết kế các quality gate về số test thất bại, coverage tối thiểu, thời gian chạy và tỷ lệ flaky test thế nào để gate phản ánh chất lượng chứ không khuyến khích lách chỉ số?
Sau một sự cố production do race giữa ghi DB và phát event, bạn sẽ biến bài học thành test ở cấp nào, lưu dữ liệu tái lập và ngăn lặp lại lỗi trong quy trình CI như thế nào?
