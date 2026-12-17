Một đội Python thêm các hàm kiểm tra trong tệp helpers.py nhưng chạy pytest chỉ báo thu thập được 0 test; các chức năng vẫn hoạt động thủ công nên lỗi đặt tên và khám phá test bị phát hiện muộn trên CI.
Một dự án có test đăng nhập chỉ dùng print để xác nhận thông báo lỗi; khi chức năng xác thực bắt đầu trả kết quả sai, pytest vẫn đánh dấu bài kiểm thử thành công vì không có điều kiện nào bị kiểm tra.
Một hàm tính phí vận chuyển đã có bài test với đơn hàng thông thường, nhưng không có trường hợp tổng tiền đúng bằng ngưỡng miễn phí; phiên bản mới bị sai dấu so sánh ở ranh giới mà bộ test không phát hiện.
Bộ test tính thuế truyền cùng một dữ liệu đầu vào qua nhiều hàm kiểm tra gần giống nhau; khi quy định thay đổi, tác giả chỉnh một test nhưng bỏ sót các biến thể và kết quả giữa các môi trường không nhất quán.
Một bài kiểm thử dùng pytest.mark.parametrize với nhiều giá trị giống nhau nhưng không đặt ID dễ nhận diện; khi chỉ một trường hợp lỗi trên CI, thông báo tham số mặc định không đủ giúp nhóm xác định bản ghi nghiệp vụ.
Một nhóm đánh dấu test tích hợp bằng marker tự định nghĩa, nhưng pipeline chỉ chạy tập unit test và không phát hiện bài test đánh dấu sai; thay đổi schema API bị đưa lên môi trường staging mà không được kiểm thử.
Một chức năng chỉ tồn tại trên Linux được kiểm tra chung với test chạy trên Windows; pipeline kiểm thử đa nền tảng liên tục báo lỗi dù ứng dụng không quảng bá tính năng đó ở Windows.
Một test cho lỗi đã biết được đánh dấu xfail để không chặn triển khai; sau khi lỗi được sửa, test bất ngờ thành công nhưng nhóm vẫn không nhận ra marker đã không còn phản ánh trạng thái thực tế.
Một dự án dùng pytest để chạy test của class kế thừa unittest.TestCase; thành viên mới thêm tham số fixture trực tiếp vào phương thức test và gặp lỗi khi thu thập hoặc gọi test.
Một hàm xử lý giá trị thập phân trả kết quả sai ở một input cụ thể; thông báo assert chỉ hiện hai số dài mà không cung cấp ngữ cảnh về đơn hàng, khiến kỹ sư khó xác định lý do thất bại.
Bộ kiểm thử chạy nhanh khi chọn một file riêng, nhưng cả suite lại thất bại do test khác thay đổi biến môi trường ở mức process và không hoàn tác thay đổi sau khi chạy.
Một test chỉ chạy đúng khi có thư mục làm việc là gốc repository; trên CI lệnh pytest được gọi từ một thư mục khác nên đường dẫn tương đối tới dữ liệu thử bị lỗi.
Một dự án chuyển từ unittest sang pytest nhưng vẫn dựa trên setUpClass để dựng dữ liệu; một exception trong setup làm test của cả class bị bỏ qua và kết quả lỗi không còn xuất hiện ở bước assertion.
Trong unittest.TestCase, một bài test ghi file vào thư mục dùng chung rồi cleanup ở cuối hàm; khi assertion thất bại giữa chừng, file không được xóa và bài test tiếp theo đọc nhầm dữ liệu.
Một lớp unittest.TestCase tạo socket trong setUp rồi chỉ đóng trong test method khi thành công; test kết thúc bằng exception khiến port còn bị giữ và lần chạy tiếp theo báo địa chỉ đã sử dụng.
Một bộ kiểm thử assertRaises chỉ kiểm tra có ValueError, nhưng thay đổi mới tạo thông điệp lỗi sai và không chứa mã bản ghi; hành vi mà người dùng phụ thuộc bị thay đổi nhưng test vẫn qua.
Một test dùng subTest để kiểm nhiều cấu hình, nhưng ghi trạng thái của từng cấu hình vào biến thuộc tính dùng chung; cấu hình sau nhận kết quả dư từ cấu hình trước mà không được khởi tạo lại.
Một ứng dụng có nhiều test kế thừa từ cùng lớp cơ sở unittest; thứ tự chạy khác giữa máy phát triển và CI làm lộ một test dựa vào giá trị mutable ở cấp class.
Fixture pytest scope=session mở kết nối tới một database thử và lưu cache cho tất cả test; khi một test ghi thay đổi chưa khôi phục, các test tiếp theo nhận dữ liệu khác với giả định của chúng.
Một fixture tạo tệp tạm bằng đường dẫn cố định trong thư mục dự án; hai tiến trình pytest-xdist chạy đồng thời cùng ghi file khiến báo cáo kiểm thử bị hỏng ngẫu nhiên.
Một fixture sử dụng yield để cung cấp client rồi đóng kết nối sau khi test xong; khi nhiều fixture phụ thuộc nhau, tài nguyên bị giải phóng theo thứ tự khác nhóm dự kiến và xuất hiện lỗi ở bước teardown.
Một fixture autouse bật chế độ giả lập thời gian cho toàn bộ suite; một số test đo timeout thực tế không còn chạy đúng nhưng không có chỉ dấu rõ ràng rằng thời gian đã bị thay đổi.
Một fixture được thiết kế scope=module nhưng phụ thuộc vào fixture scope=function; pytest dừng với lỗi phạm vi ngay khi setup, mặc dù từng fixture chạy riêng vẫn đúng.
Một nhóm dùng cùng đối tượng dict cấu hình làm tham số cho các test parametrized; một test sửa giá trị trong dict khiến trường hợp sau nhận đầu vào không còn nguyên trạng.
Một factory fixture tạo người dùng với email cố định rồi gọi API tạo tài khoản nhiều lần; môi trường có constraint unique bắt đầu báo lỗi ở lần gọi sau dù từng test chạy riêng đều thành công.
Một bộ test chụp dữ liệu fixture thành một bản snapshot lớn; khi thêm một trường không liên quan tới nghiệp vụ, hàng trăm snapshot cùng thay đổi và reviewer không biết khác biệt nào cần chú ý.
Một test thay os.getenv bằng monkeypatch để giả lập khóa API không tồn tại; sau khi code đổi sang đọc biến môi trường ngay lúc import, bản giả lập không còn tác dụng dù test vẫn sửa đúng tên biến.
Một test dùng monkeypatch để thay hàm tạo dữ liệu ngẫu nhiên nhưng áp dụng sau khi module đích đã tạo đối tượng ở top-level; giá trị trong đối tượng đó không phản ánh lần patch như kỳ vọng.
Một kiểm thử dịch vụ email patch hàm gửi ở module khai báo gốc, còn module nghiệp vụ đã import trực tiếp hàm này; email thật vẫn được gửi từ test vì điểm tra cứu đang nằm ở module khác.
Một test tạo MagicMock cho repository và gõ sai tên phương thức; mock vẫn nhận lời gọi mà không báo lỗi, trong khi đối tượng repository thật không có phương thức đó.
Một thư viện thay đổi chữ ký hàm gửi thông báo từ hai tham số thành ba; test vẫn chạy với mock không giới hạn signature nhưng production gặp TypeError khi gọi client thật.
Một client trả dữ liệu trang đầu rồi ném lỗi ở trang tiếp theo; test dùng side_effect của mock nhưng chỉ xem số lần gọi, không kiểm tra kết quả đã ghi dở ở lần thử đầu.
Một function async dùng await gọi gateway nhưng test thay gateway bằng Mock thông thường; pytest báo không thể await kết quả, mặc dù test từng dùng cùng mock cho phiên bản sync trước đó.
Một coroutine được kiểm thử bằng AsyncMock nhưng tác giả chỉ assert_called_once, không kiểm chứng việc await; code production có thể bỏ quên await trong khi bài test vẫn báo thành công.
Một client HTTP giả lập luôn trả status 200 và body hợp lệ; bản production bắt đầu nhận timeout, 429 và JSON lỗi nhưng bộ test không phát hiện đường xử lý retry và báo lỗi sai.
Một test chạy với datetime.now cố định bằng patch nhưng một module dùng from datetime import datetime; test thay tên ở sai module và kết quả phụ thuộc thời gian máy chạy.
Một thuật toán phân chia ngẫu nhiên cho khách hàng có thể trả đầu ra khác nhau mỗi lần; bài test so toàn bộ mảng kết quả với một mảng cố định mà không kiểm soát nguồn randomness.
Một bộ test tạo file bằng tempfile nhưng quên đóng descriptor và xóa đường dẫn; chạy một test đơn lẻ không sao, còn cả suite liên tục làm đầy thư mục tạm trong CI.
Một test xác minh log bằng caplog nhưng logger mới được cấu hình tại thời điểm import và dùng handler riêng; thông báo lỗi không xuất hiện trong bản ghi mà fixture thu được.
Bộ kiểm thử chỉ có ba ví dụ cho hàm chuẩn hóa chuỗi, không bao gồm dấu tổ hợp Unicode hoặc đầu vào rỗng; lỗi biến đổi ký tự xuất hiện trong dữ liệu người dùng thật mà không có test hồi quy.
Nhóm bổ sung Hypothesis để sinh số nguyên cho hàm chia phần thưởng; chiến lược chỉ chọn số dương nên không phát hiện lỗi với 0 và số âm từng gây sự cố ở production.
Một property-based test kiểm tra encode rồi decode dữ liệu phải nhận lại giá trị ban đầu; một trường hợp chứa ký tự đặc biệt làm Hypothesis tìm ra sai lệch mà danh sách ví dụ viết tay không có.
Một test Hypothesis sinh text dài không giới hạn cho parser; một ví dụ lớn khiến thời gian chạy vượt ngân sách CI và bị đánh dấu flaky dù các ví dụ nhỏ đều qua.
Một property test dùng dữ liệu từ đồng hồ và API thật bên trong hàm kiểm tra; cùng một input được Hypothesis chạy lại nhiều lần nhưng nhận kết quả khác, khiến quá trình thu nhỏ phản ví dụ không ổn định.
Một cấu trúc dữ liệu có nhiều trường phụ thuộc nhau nhưng Hypothesis tạo các trường độc lập; phần lớn ví dụ bị ứng dụng từ chối trước khi đi đến nhánh xử lý cần kiểm tra.
Một test Hypothesis phát hiện lỗi và lưu một phản ví dụ trong cơ sở dữ liệu ví dụ cục bộ; trên máy CI sạch không còn dữ liệu đó nên nhóm không thể tái hiện lỗi đã thấy trước đó.
Một thử nghiệm Hypothesis tạo danh sách có phần tử trùng, chuỗi rỗng và số lớn; bài test chỉ so độ dài output nên bỏ lọt trường hợp dữ liệu bị tráo thứ tự dù số lượng vẫn đúng.
Một bài kiểm thử bất biến của stack dùng Hypothesis stateful testing, thực hiện chuỗi push và pop; lỗi chỉ xuất hiện sau nhiều thao tác liên tiếp nên các unit test một bước không phát hiện.
Một nhóm muốn kiểm tra sắp xếp luôn giữ đủ phần tử, nhưng property test lại dùng set để so kết quả; dữ liệu có phần tử trùng khiến lỗi mất bản ghi không bị phát hiện.
Bộ kiểm thử Hypothesis tạo đối tượng chứa datetime với các timezone khác nhau; hàm tính hạn thanh toán trả kết quả sai ở ranh giới ngày nhưng các ví dụ chỉ dùng UTC không bộc lộ lỗi.
Một bài test có nhiều giả định filter quá chặt trong Hypothesis và liên tục bị cảnh báo quá nhiều ví dụ bị loại; thời gian CI tăng nhưng vùng dữ liệu hữu ích vẫn được thăm dò rất ít.
Một pipeline sử dụng Hypothesis với số lượng ví dụ khác nhau giữa laptop và CI; lỗi hiếm chỉ xuất hiện ở job nightly, trong khi bản chạy PR lại bị xem là đủ mức đảm bảo.
Một hàm async được gọi từ test sync mà không có cơ chế chạy event loop; assertion kiểm tra coroutine object thay vì kết quả nghiệp vụ và phát cảnh báo coroutine was never awaited.
Một bài kiểm thử pytest-asyncio dùng fixture async để mở kết nối, nhưng cấu hình event loop và phạm vi fixture không tương thích; test chạy riêng qua còn chạy cả module phát sinh lỗi vòng lặp đã đóng.
Một test gọi hai coroutine cập nhật cùng tài khoản nhưng luôn await tuần tự; production chạy đồng thời mới lộ lost update và test hiện tại không bao giờ tạo được interleaving gây lỗi.
Một test dịch vụ async gọi task qua asyncio.create_task mà không chờ hoặc hủy nó; khi test xong, job còn pending và làm ảnh hưởng đến event loop của test tiếp theo.
Một hàm tải dữ liệu có timeout và retry, test dùng asyncio.sleep thực thời gian; cả suite chạy chậm và ngẫu nhiên thất bại trên runner có CPU quá tải.
Một task async đang nhận cancellation qua asyncio.CancelledError; đoạn cleanup nuốt exception rồi tiếp tục công việc nên test hủy job vẫn thấy ghi dữ liệu vào database.
Một client async gọi nhiều endpoint với asyncio.gather; một request thất bại và các request khác còn chạy, nhưng test giả định mọi task đều dừng ngay khi có lỗi đầu tiên.
Một async generator đọc lần lượt nhiều trang dữ liệu; test chỉ đọc trang đầu mà không đóng iterator, khiến connection pool giữ tài nguyên và test sau bị hết kết nối.
Một ứng dụng xử lý hàng đợi dùng semaphore giới hạn số job async; test chỉ kiểm số kết quả cuối mà không đo số job chạy cùng lúc nên thay đổi gần đây vượt giới hạn kết nối cho phép.
Một test chạy socket server giả lập trên port cố định; khi hai job CI chạy song song cùng host, một job không bind được port và bị gắn nhãn flaky.
Một ứng dụng ASGI có lifespan khởi tạo connection pool lúc startup; test gọi endpoint bằng transport nội bộ nhưng không kích hoạt lifespan, dẫn tới biến trạng thái chưa khởi tạo và kết quả khác server thật.
Bộ kiểm thử REST của một dịch vụ Python chỉ dùng mock DB trả danh sách trống; sau khi thay schema response, ứng dụng trả trường nhạy cảm trong tình huống có dữ liệu nhưng test không phát hiện.
Một endpoint PUT cập nhật tài nguyên trả HTTP 200 dù người dùng không có quyền; test chỉ kiểm body hợp lệ và bỏ qua status cùng quyền sở hữu thực tế của tài nguyên.
Một API nhận payload JSON có trường thừa và kiểu số sai; test dùng dữ liệu hợp lệ duy nhất nên validation layer bị thay đổi mà hợp đồng lỗi với client không được kiểm chứng.
Một endpoint POST dùng idempotency key để ngăn tạo đơn trùng; test chỉ gửi request một lần, còn khi client retry sau timeout thì hệ thống tạo hai đơn hàng thực tế.
Bài test tích hợp gọi dịch vụ thanh toán sandbox qua Internet; mỗi lần sandbox bảo trì hoặc trả 429, pipeline thất bại dù mã ứng dụng không có thay đổi.
Một webhook được thử bằng payload đúng thứ tự trường và timestamp hiện tại; khi đối tác gửi lại cùng sự kiện hoặc đổi thứ tự trường JSON, logic xác minh chữ ký và chống trùng phát sinh lỗi.
Một service xử lý upload file chia thành nhiều chunk; test dùng file rất nhỏ nên không phát hiện việc giới hạn kích thước và kết nối bị ngắt làm để lại file dở dang.
Một hệ thống gửi email khi đơn hàng commit, nhưng test giả lập repository chỉ trả thành công; trường hợp transaction rollback vẫn phát email vì sự kiện nền được xếp hàng quá sớm không được kiểm chứng.
Một bài test SQLAlchemy dùng transaction cho từng test nhưng hàm nghiệp vụ gọi commit trên session riêng; dữ liệu vẫn ở database sau teardown và các test sau nhận thêm hàng ngoài ý muốn.
Một ứng dụng được kiểm thử trên SQLite in-memory, nhưng triển khai với PostgreSQL; query dựa vào cách so sánh chuỗi và kiểu boolean khác nhau khiến bài test pass nhưng báo cáo thật sai.
Một migration thêm cột NOT NULL và giá trị mặc định; test chỉ chạy database mới tạo từ schema cuối, không kiểm tra quá trình nâng schema từ bản cũ có dữ liệu thật.
Một mô hình ORM đặt quan hệ lazy-loading, nhưng test chỉ truy cập thuộc tính khi session còn mở; ở endpoint thật, response serializer truy cập sau khi session đóng và gây lỗi.
Một test tạo bản ghi users với email giống nhau rồi chạy pytest-xdist; hai worker chia sẻ database thử chung và liên tục va chạm unique constraint trong các lần chạy song song.
Một nhóm thay fixtures dữ liệu database tĩnh bằng factory tạo ngẫu nhiên; khi lỗi xuất hiện, log chỉ in ID do database sinh và nhóm không tái tạo được đầu vào liên quan.
Một bài kiểm thử kiểm tra transaction chuyển tiền giữa hai tài khoản nhưng chỉ xem số dư nguồn; lỗi khiến số dư đích không tăng vẫn lọt qua dù tổng tiền của hệ thống bị sai.
Một service đọc dữ liệu theo timezone mặc định của máy test; CI chạy trong UTC còn laptop ở Asia/Ho_Chi_Minh khiến truy vấn giao dịch theo ngày có số bản ghi khác nhau.
Một test kiểm tra khóa ngoại của database sau khi xóa khách hàng, nhưng môi trường SQLite test không bật cơ chế ràng buộc tương ứng; production từ chối thao tác mà test coi là hợp lệ.
Một bộ kiểm thử API dùng chung một singleton client có cookie đăng nhập; test dành cho người dùng thường vô tình thừa hưởng cookie admin từ trường hợp trước và vượt qua bước phân quyền.
Một CLI Python đọc stdin rồi ghi kết quả JSON vào stdout, nhưng test chỉ gọi trực tiếp hàm xử lý dữ liệu; bản phát hành thêm log vào stdout làm hỏng pipe của người dùng mà test không phát hiện.
Một CLI sử dụng argparse có cờ --dry-run và --output, test không bao giờ khởi chạy entry point thật; chạy bằng subprocess mới phát hiện --dry-run vẫn ghi đè file đích.
Một bài test CLI dùng đường dẫn tương đối tới thư mục dữ liệu thử; khi chạy từ thư mục tạm của packaging job, lệnh không tìm thấy tệp dù toàn bộ unit test qua.
Một công cụ chuyển đổi văn bản ghi tiếng Việt có dấu ra file UTF-8; bài test chỉ dùng ASCII nên sau khi đổi locale của runner, kết quả có ký tự lỗi mà không được phát hiện.
Một CLI trả mã thoát 0 ngay cả khi import dữ liệu thiếu trường bắt buộc; test chỉ xem thông điệp stderr và không kiểm tra return code nên job cron coi tác vụ lỗi là thành công.
Một chương trình chạy tác vụ con bằng subprocess và chờ vô hạn; test không có timeout nên pipeline treo khi công cụ bên ngoài không phản hồi trong lúc chạy.
Một ứng dụng CLI hỗ trợ đọc cấu hình từ biến môi trường và cờ dòng lệnh; test sửa os.environ trực tiếp nhưng không khôi phục khiến những test chạy sau nhận cấu hình ngoài dự kiến.
Một công cụ tạo tệp báo cáo rồi đổi tên vào đường dẫn đích; test chỉ kiểm nội dung cuối, không tạo tình huống thiếu quyền ghi hoặc hết dung lượng nên để lọt đường xử lý làm mất tệp cũ.
Một lệnh Python dùng importlib.resources để đọc template đóng gói; test chạy từ source tree vẫn qua nhưng bản wheel cài từ artifact sạch bị thiếu template.
Một bộ kiểm thử hành trình đặt phòng dùng Selenium tìm nút theo class CSS sinh tự động; sau khi frontend rebuild, class thay đổi và test liên tục báo không thấy nút dù luồng người dùng vẫn hoạt động.
Một bài Playwright test đăng nhập rồi chờ cứng hai giây trước khi kiểm dashboard; trên máy CI chậm, request hoàn tất sau mốc này làm test flaky dù ứng dụng phản hồi đúng.
Hai bài Playwright test dùng chung browser context đã đăng nhập; bài thứ nhất đổi ngôn ngữ giao diện và bài thứ hai thất bại khi tìm nhãn tiếng Việt như trạng thái mặc định.
Một luồng checkout mở popup thanh toán bên thứ ba; test chỉ kiểm cửa sổ chính nên bỏ lỡ bước xác nhận trong popup và báo thành công trước khi giao dịch kết thúc.
Một website đặt form thanh toán trong iframe; bài Selenium test tìm trực tiếp input từ document chính rồi báo không có phần tử khi chạy trên staging.
Một bài Playwright kiểm tra file tải về từ trang báo cáo, nhưng test chỉ nhấn nút Download và không xác minh nội dung hoặc tên file; bản ứng dụng xuất tệp rỗng vẫn vượt kiểm thử.
Một luồng upload ảnh trong trình duyệt có kiểm tra định dạng và dung lượng; test chỉ chọn ảnh hợp lệ rất nhỏ nên bản triển khai mới chấp nhận tệp quá lớn mà không hiện thông báo lỗi.
Một bài Selenium dùng lẫn implicit wait và explicit wait trên cùng màn hình; khi phần tử biến mất rồi xuất hiện, thời gian timeout thực tế khó dự đoán và CI đôi khi chờ lâu bất thường.
Một trang SPA nạp kết quả tìm kiếm bất đồng bộ; test dùng locator lấy phần tử đầu tiên trước khi danh sách cập nhật và vô tình nhấn vào kết quả cũ khi mạng phản hồi chậm.
Một ứng dụng cần hỗ trợ Chromium, Firefox và WebKit nhưng bộ Playwright chỉ chạy Chromium; một thay đổi CSS làm nút xác nhận không bấm được ở WebKit mà pipeline không phát hiện.
Một form đăng ký yêu cầu tên có dấu và mã vùng quốc tế; các bài test trình duyệt dùng một dữ liệu cố định nên validation lỗi với dấu cách hoặc ký tự Unicode không xuất hiện trong báo cáo.
Một trang dùng tên truy cập accessible role cho nút Save, nhưng test chọn phần tử bằng vị trí thứ ba trong DOM; sau khi thêm banner quảng cáo, test bấm nhầm nút mà không có lỗi tìm selector.
Một hành trình đổi mật khẩu bị lỗi sau khi ứng dụng redirect qua nhiều trang; báo cáo CI chỉ ghi assertion cuối cùng mà không giữ screenshot, trace hoặc log network để xác định bước hỏng.
Một test End-to-End gọi dịch vụ xác thực thật và dữ liệu OTP có hạn sử dụng; test chạy nhiều lần trong giờ cao điểm bị hết hạn mã, gây kết quả không ổn định dù tính năng không đổi.
Một bộ E2E kiểm tra quyền người dùng sau logout nhưng browser vẫn giữ localStorage và service worker cache từ test trước; một số lần chạy cho phép thấy dữ liệu của phiên cũ trên màn hình.
Một suite có vài test browser chạy bằng headless và headful với viewport khác nhau; một menu responsive ẩn nút trên viewport nhỏ làm lựa chọn selector sai mà test không ghi lại kích thước hiển thị.
Một nhóm đặt mục tiêu coverage 90% và đạt được nhờ test gọi nhiều hàm nhưng không assert kết quả; một nhánh tính phí bị đảo dấu vẫn được triển khai mà báo cáo coverage không đổi.
Một hàm xác thực có các nhánh cho quyền admin, editor và viewer nhưng báo cáo chỉ xem line coverage; test không đi qua tổ hợp điều kiện đặc biệt khiến lỗ hổng phân quyền lọt qua.
Một pipeline chạy coverage trên nhiều phiên bản Python bằng nhiều job và ghi đè cùng một file dữ liệu; báo cáo hợp nhất chỉ phản ánh job chạy cuối nên nhóm đánh giá sai độ bao phủ.
Một dự án đặt mọi test end-to-end trong job PR bắt buộc, khiến mỗi lần sửa một dòng code phải chờ toàn bộ browser suite hàng chục phút và nhóm bắt đầu bỏ qua test để kịp phát hành.
Một test phụ thuộc thứ tự thực thi do fixture khởi tạo user ở file khác; bật chế độ chạy song song làm test thất bại ngẫu nhiên mặc dù chạy tuần tự trên máy cá nhân luôn xanh.
Một bài test có flaky retry tự động tới ba lần và thường thành công ở lần cuối; dashboard chỉ báo xanh nên nhóm không thấy tỷ lệ thất bại ở lần thử đầu tăng dần qua nhiều bản build.
Một suite dùng cache pip và kết quả build trên runner CI nhưng không khóa phiên bản dependency; khi package ngoài cập nhật, cùng commit đột nhiên lỗi dù không có thay đổi source.
Một nhóm chạy pytest với cờ fail-fast để tiết kiệm thời gian; khi lỗi đầu tiên là sự cố tạm thời của dịch vụ ngoài, báo cáo không cho biết các test độc lập khác cũng đã hỏng.
Một bộ kiểm thử chạy trên Linux nhưng dự án phát hành cả Windows; lỗi phân biệt chữ hoa trong đường dẫn và dấu phân cách tệp chỉ xuất hiện sau khi người dùng Windows cài bản phát hành.
Một lần chạy CI bị hỏng giữa bước khởi tạo database test và bước browser E2E; script cleanup không được gọi khiến container và volume test tồn tại, làm các lần chạy sau hết dung lượng.
Một test kiểm tra tốc độ hàm bằng ngưỡng thời gian tuyệt đối trên máy CI dùng chung; khi runner bị tải cao, test bị đánh dấu thất bại dù lượng công việc và thuật toán không đổi.
Một lỗi race hiếm khi chỉ xảy ra với vài chục request đồng thời nhưng suite hiện chỉ gửi từng request tuần tự; bài kiểm thử xanh không phản ánh khả năng xử lý tải thực của service.
Một nhóm có hàng nghìn test nhưng các trường hợp hồi quy gây sự cố production được mô tả trong ticket chứ chưa thành test; sau mỗi lần refactor, lỗi cũ quay lại mà CI vẫn báo thành công.
Một dịch vụ ASGI duy trì WebSocket để gửi tiến độ xử lý; test chỉ xác nhận kết nối ban đầu và không mô phỏng client rời trang, nên task vẫn gửi sự kiện và giữ tài nguyên sau khi người dùng ngắt kết nối.
