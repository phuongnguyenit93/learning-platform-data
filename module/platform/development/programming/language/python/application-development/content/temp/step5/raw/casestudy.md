Một công cụ dòng lệnh Python chạy đúng trên máy tác giả nhưng báo thiếu thư viện khi đồng nghiệp dùng python -m để chạy, dù trước đó họ đã cài phụ thuộc bằng pip ở một trình thông dịch khác.
Một dự án có môi trường ảo .venv được tạo bằng một phiên bản Python rồi nhóm nâng cấp trình thông dịch hệ thống, khiến các lệnh trong môi trường cũ không còn hoạt động nhất quán.
Một tiện ích CLI được phát hành với lệnh nhập liệu nhưng người dùng chỉ chạy được bằng cách gọi trực tiếp file .py, do cấu hình entry point trong metadata gói chưa khớp tên module.
Một nhóm phát triển cài dự án ở chế độ editable và thấy các thay đổi mã nguồn có hiệu lực tức thì, nhưng sau khi dựng wheel để phát hành một số file dữ liệu không có trong gói.
Một bản cài đặt ứng dụng chạy được khi dùng requirements trên máy cá nhân nhưng pipeline CI chọn phiên bản dependency khác, khiến hành vi parse cấu hình thay đổi ngoài dự kiến.
Một package khai báo thư viện phục vụ kiểm thử trong nhóm phụ thuộc bắt buộc, làm image triển khai lớn và mang theo công cụ chỉ cần trong giai đoạn phát triển.
Một ứng dụng chỉ khai báo các dependency trực tiếp mà không có chiến lược khóa phụ thuộc bắc cầu, nên hai lần dựng cùng một commit tạo ra hành vi khác nhau sau khi thư viện con phát hành bản mới.
Một thư viện phụ thuộc được nâng phiên bản theo dải cho phép trong pyproject.toml nhưng loại bỏ một API mà ứng dụng đang dùng, khiến quá trình khởi động dịch vụ thất bại sau khi phát hành.
Một script đọc file cấu hình theo đường dẫn tương đối hoạt động khi chạy từ thư mục gốc repository, nhưng thất bại khi được gọi qua cron từ thư mục làm việc khác.
Một tiện ích xử lý hàng loạt cần hỗ trợ các cờ --input, --output và --dry-run, nhưng parser hiện tại vẫn nhận đầu vào trống rồi ghi đè file đầu ra mặc định.
Một người dùng nhập đối số CLI có dấu cách và ký tự Unicode trong tên tệp, nhưng script tự ghép chuỗi command rồi xử lý sai các đối số sau khi chạy qua shell.
Một script hoàn thành xử lý với nhiều bản ghi lỗi nhưng vẫn trả exit code bằng không, khiến bộ điều phối tác vụ và CI coi lần chạy thất bại là thành công.
Một tiện ích sao lưu xử lý hàng nghìn tệp nhưng khi người dùng nhấn Ctrl+C, chương trình dừng giữa lúc ghi file đích và để lại dữ liệu tạm không được dọn dẹp.
Một lệnh CLI dùng print để ghi cả kết quả dữ liệu lẫn thông báo tiến độ ra stdout, khiến người dùng pipe kết quả qua một chương trình khác nhận phải dữ liệu lẫn log.
Một ứng dụng khởi động bằng cấu hình CLI, biến môi trường và file TOML nhưng không xác định thứ tự ưu tiên, khiến cùng lệnh chạy trong CI và trên máy phát triển chọn hai cổng khác nhau.
Một nhóm đưa token kết nối dịch vụ vào file cấu hình được commit cùng mã nguồn, khiến gói phân phối chứa cả thông tin bí mật thay vì lấy thông số lúc triển khai.
Một dịch vụ đọc biến môi trường cho thời gian timeout dưới dạng chuỗi rồi truyền thẳng vào nơi cần số, khiến lỗi kiểu dữ liệu chỉ xuất hiện khi request đầu tiên đến.
Một ứng dụng trên máy phát triển tự nạp biến từ file .env nhưng khi chạy trong container không có bước cấu hình tương ứng, khiến thông tin kết nối cơ sở dữ liệu bị bỏ trống.
Một lệnh xuất báo cáo ghi dấu thời gian theo timezone máy chủ mà không ghi nhận timezone trong dữ liệu, khiến kết quả chạy trên hai máy ở hai múi giờ không thể đối chiếu.
Một ứng dụng Python chỉ cấu hình logging khi chạy trực tiếp file main.py, nên khi được gọi qua entry point hoặc import bởi test runner tất cả log chẩn đoán đều biến mất.
Một CLI có cả chế độ hiển thị tiến độ cho người dùng và chế độ máy đọc JSON, nhưng các thông báo warning được in xen vào stdout làm đầu ra JSON không còn hợp lệ.
Một tiện ích gọi chương trình bên ngoài qua subprocess với tham số được ghép thành chuỗi shell, khiến tên file chứa khoảng trắng không được truyền thành một đối số nguyên vẹn.
Một ứng dụng gọi subprocess để nén dữ liệu nhưng không kiểm tra mã thoát, nên vẫn thông báo sao lưu hoàn tất dù tiến trình nén đã dừng với lỗi.
Một tiến trình Python mở subprocess và đọc stdout nhưng không tiêu thụ stderr đang được pipe, khiến chương trình có thể bị treo khi bộ đệm stderr bị đầy.
Một nhóm đưa nguyên thư mục .venv từ máy phát triển vào image Linux, rồi phát hiện interpreter và các thư viện có phần mở rộng native không tương thích với môi trường đích.
Một package chứa template và file cấu hình mẫu trong source tree nhưng sau khi người dùng cài từ wheel, ứng dụng không tìm thấy tài nguyên vì quy tắc đóng gói chưa bao gồm chúng.
Một nhóm tạo source distribution chạy tốt nhưng wheel của ứng dụng thiếu dependency cần thiết khi cài trên máy sạch, khiến lỗi chỉ xuất hiện sau khi triển khai bản build mới.
Một gói được công bố với tên distribution khác tên package import, làm tài liệu hướng dẫn và thông báo lỗi cài đặt khiến người dùng tìm sai tên module cần sử dụng.
Một ứng dụng được dùng đồng thời như CLI và thư viện, nhưng code khởi động server nằm ở top-level nên bất kỳ chỗ nào import chức năng chung cũng tự mở cổng mạng.
Một công cụ Python chạy được dưới một phiên bản interpreter cũ hơn yêu cầu thực tế ghi trong tài liệu, nhưng lệnh cài đặt không từ chối phiên bản không tương thích và lỗi cú pháp xuất hiện khi chạy.
Một ứng dụng web dùng một kết nối SQLite được tạo ở lúc import module cho mọi request, nhưng khi server xử lý bằng nhiều thread thao tác ghi bắt đầu thất bại vì kết nối không phù hợp với cách chia sẻ hiện tại.
Một dịch vụ đơn hàng dùng SQLite để thử nghiệm rồi chuyển sang nhiều worker ghi dữ liệu đồng thời, khiến một số request nhận lỗi database is locked khi thời gian giao dịch kéo dài.
Một ứng dụng sử dụng SQLAlchemy session như biến toàn cục và tái sử dụng giữa nhiều request, khiến trạng thái đối tượng và giao dịch của người dùng này xuất hiện trong request người dùng khác.
Một luồng lưu đơn hàng thực hiện nhiều phép ghi vào các bảng liên quan nhưng commit từng bước, khiến lỗi ở phép ghi cuối để lại đơn hàng đã tạo mà không có chi tiết mặt hàng.
Một request cập nhật dữ liệu ném exception giữa giao dịch, nhưng code chỉ log lỗi mà không rollback, khiến lần dùng session tiếp theo gặp trạng thái giao dịch không thể tiếp tục.
Một API mở kết nối cơ sở dữ liệu cho mỗi lượt gọi nhưng không đóng ở nhánh lỗi xác thực, khiến connection pool cạn dần sau một đợt lưu lượng nhiều request thất bại.
Một server khởi tạo connection pool trước khi fork các worker, rồi các tiến trình con kế thừa socket kết nối và xuất hiện lỗi giao thức khó tái hiện dưới tải cao.
Một dịch vụ giữ các kết nối trong pool qua nhiều giờ rảnh, nhưng máy chủ cơ sở dữ liệu đóng kết nối quá hạn khiến request đầu tiên sau giờ thấp điểm gặp lỗi kết nối.
Một migration thêm cột email bắt buộc vào bảng khách hàng đã có hàng triệu bản ghi nhưng không cung cấp giá trị cho dữ liệu cũ, khiến quá trình triển khai schema dừng giữa chừng.
Một bản phát hành đổi tên cột địa chỉ trong ORM ngay lập tức, nhưng vẫn có worker từ phiên bản cũ đang xử lý request và truy vấn cột không còn tồn tại trong giai đoạn rolling update.
Một nhóm thay đổi loại dữ liệu trạng thái đơn hàng trong database nhưng không kiểm tra các giá trị lịch sử, khiến một số dòng cũ không thể chuyển đổi khi migration chạy.
Một bảng đơn hàng được truy vấn nhiều lần theo tài khoản và ngày tạo, nhưng chưa có index hỗ trợ mẫu truy vấn thực tế nên latency tăng theo lượng dữ liệu tích lũy.
Một API lấy danh sách đơn hàng bằng ORM rồi truy cập tên khách hàng cho từng dòng, gây thêm hàng trăm truy vấn phụ mặc dù truy vấn danh sách ban đầu rất nhanh.
Một quy trình import dữ liệu dùng một giao dịch rất lớn để ghi hàng triệu hàng, khiến lock kéo dài và khi lỗi ở cuối phải rollback toàn bộ công việc tốn thời gian.
Một API đăng ký kiểm tra email chưa tồn tại rồi mới insert, nhưng hai request đồng thời vượt qua bước kiểm tra và cùng tạo hai tài khoản trùng email.
Một hệ thống tăng số lượng tồn kho bằng cách đọc giá trị hiện tại rồi ghi lại từ hai worker, khiến một lượt cập nhật bị mất dù cả hai request đều trả thành công.
Một chức năng chỉnh sửa tài liệu cho phép người dùng mở cùng bản ghi ở hai thiết bị, nhưng lần lưu sau âm thầm ghi đè nội dung của lần lưu trước do thiếu kiểm tra phiên bản.
Một trang báo cáo chạy hai truy vấn trong cùng thao tác nghiệp vụ nhưng đọc hai ảnh chụp dữ liệu khác nhau khi có giao dịch khác cập nhật, làm tổng không khớp chi tiết đã hiển thị.
Một bộ tìm kiếm sản phẩm xây dựng câu SQL bằng cách ghép trực tiếp chuỗi nhập từ form, khiến giá trị có dấu nháy làm hỏng cú pháp và tạo rủi ro về tính an toàn của truy vấn.
Một API nhận tên cột sắp xếp từ query string rồi ghép trực tiếp vào ORDER BY, khiến dữ liệu đầu vào không được giới hạn theo danh sách trường hợp lệ của hệ thống.
Một ORM object được trả từ tầng truy cập dữ liệu sau khi session đã đóng, nhưng bộ serialize truy cập quan hệ lazy loading nên phát sinh lỗi vì không còn context để tải dữ liệu.
Một dịch vụ ghi toàn bộ database URL vào log mỗi khi khởi tạo pool thất bại, vô tình để lộ tài khoản và mật khẩu trong nhật ký tập trung của môi trường sản xuất.
Một API ghi thành công vào primary database rồi đọc lại từ read replica đang chậm đồng bộ, khiến người dùng vừa lưu hồ sơ lại thấy dữ liệu cũ trong response tiếp theo.
Một hệ thống lưu timestamp không kèm timezone rồi nhiều dịch vụ diễn giải theo giờ địa phương khác nhau, khiến bản ghi giao dịch bị sắp sai thứ tự trong báo cáo.
Một ứng dụng tài chính dùng float cho cột số tiền và cộng nhiều khoản thanh toán nhỏ, dẫn đến sai lệch làm tròn khi đối chiếu với kết quả tính bằng kiểu decimal.
Một giao dịch cập nhật đơn hàng được commit trước khi thông báo được đưa lên queue, nhưng tiến trình chết giữa hai bước khiến dữ liệu đã lưu mà không có tác vụ xử lý tiếp theo.
Một endpoint tạo yêu cầu thanh toán có thể được client gửi lại sau timeout, nhưng thiếu khóa idempotency bền vững trong database nên mỗi lần retry tạo thêm một bản ghi thanh toán.
Một ứng dụng ASGI dùng thư viện truy cập database đồng bộ trong mỗi async endpoint, khiến event loop không thể phục vụ các request khác khi truy vấn kéo dài.
Một bộ test chỉ sử dụng SQLite in-memory trong khi production chạy PostgreSQL, làm các khác biệt về constraint, migration và transaction isolation chỉ xuất hiện sau khi triển khai.
Một worker xử lý giao dịch ghi đồng thời thỉnh thoảng gặp deadlock hoặc serialization failure, nhưng code tự retry không giới hạn và không đánh giá lại tính an toàn của toàn bộ thao tác nghiệp vụ.
Một API web Python nhận yêu cầu tạo khách hàng với trường email bị thiếu, nhưng tầng xử lý vẫn truy cập trực tiếp thuộc tính đó và trả HTTP 500 thay vì một lỗi xác thực dữ liệu đầu vào rõ ràng.
Một endpoint nhận body JSON nhưng không kiểm tra Content-Type, khiến cùng một request gửi từ trình duyệt và từ một client dòng lệnh được phân tích khác nhau hoặc thất bại ngoài dự kiến.
Một API dùng cùng một schema cho yêu cầu tạo và cập nhật một phần tài khoản, khiến PATCH từ chối mọi request không chứa đủ những trường vốn chỉ bắt buộc khi tạo mới.
Một dịch vụ trả HTTP 200 cho cả yêu cầu tạo tài nguyên, dữ liệu không hợp lệ và tình huống không tìm thấy, khiến client phải phân tích chuỗi message mới biết thao tác thành công hay thất bại.
Một API tạo đơn hàng trả thông tin dữ liệu thành công nhưng không cung cấp ID ổn định hoặc URL tài nguyên mới, khiến ứng dụng gọi lại không thể kiểm tra đơn nào vừa được tạo.
Một endpoint liệt kê sản phẩm cho phép page_size tùy ý mà không giới hạn, khiến một request đơn lẻ tạo danh sách quá lớn và tiêu thụ bộ nhớ máy chủ.
Một API phân trang bằng offset trên danh sách liên tục được thêm dữ liệu, khiến người dùng chuyển trang rồi thấy sản phẩm lặp lại hoặc bỏ sót giữa hai lần gọi.
Một chức năng dùng cursor dựa trên thời gian tạo nhưng nhiều bản ghi có cùng timestamp, khiến thuật toán sang trang bỏ qua một phần kết quả ở ranh giới giữa hai trang.
Một endpoint tìm kiếm nhận tham số sort theo tên thuộc tính ORM bất kỳ, làm client có thể yêu cầu sắp xếp theo trường không dành cho công khai và khiến truy vấn rất chậm.
Một API đọc profile sử dụng cùng serializer cho dữ liệu nội bộ và phản hồi công khai, vô tình đưa cả trường bảo mật vốn chỉ dùng cho xử lý phía server vào JSON trả về.
Một dịch vụ xác thực chỉ kiểm tra token có chữ ký hợp lệ mà không kiểm tra thời hạn hoặc phạm vi quyền, khiến một số request không đủ quyền vẫn truy cập được dữ liệu.
Một API xác định chủ sở hữu bản ghi bằng ID nhận từ URL nhưng không đối chiếu với người dùng trong context yêu cầu, khiến người dùng đăng nhập có thể xem nhầm dữ liệu của tài khoản khác.
Một ứng dụng dùng cookie session cho thao tác thay đổi email nhưng không có kiểm tra chống yêu cầu giả mạo từ trang khác, khiến một luồng duyệt web ngoài ứng dụng kích hoạt hành động ngoài dự định.
Một frontend chạy ở domain khác cần gọi API nhưng cấu hình CORS cho phép không nhất quán giữa preflight và request thực, khiến trình duyệt chặn lời gọi trong khi công cụ CLI vẫn chạy được.
Một ứng dụng đặt wildcard cho nguồn CORS đồng thời yêu cầu gửi cookie xác thực, khiến trình duyệt không chấp nhận phản hồi dù API đã trả status thành công.
Một hệ thống đặt khóa phiên mặc định giống nhau ở mọi môi trường và đưa khóa vào repository, khiến cơ chế xác thực cookie không được bảo vệ phù hợp khi phát hành.
Một trang đăng nhập lưu mật khẩu bằng thuật toán băm nhanh dành cho checksum mà không có cơ chế băm mật khẩu chuyên dụng, làm việc xác minh thông tin đăng nhập có rủi ro cao.
Một endpoint login trả thông báo khác nhau giữa tài khoản không tồn tại và mật khẩu sai, vô tình làm lộ thông tin về sự tồn tại của tài khoản người dùng.
Một dịch vụ giới hạn số request dựa trên địa chỉ IP từ header do client tự gửi, nhưng sau khi triển khai sau proxy người dùng dễ dàng nhận diện sai nguồn và quota không chính xác.
Một API báo lỗi của cơ sở dữ liệu bằng cách gửi nguyên thông tin exception và connection string cho client, khiến dữ liệu nội bộ bị lộ ngay trên trang lỗi công khai.
Một ứng dụng nhận tệp tải lên rồi đọc toàn bộ nội dung vào bộ nhớ trước khi kiểm tra kích thước, khiến một request lớn gây tăng RAM đột ngột cho worker.
Một endpoint lưu tệp upload dựa trực tiếp trên tên file do client cung cấp, dẫn tới nguy cơ ghi vào vị trí không mong muốn hoặc ghi đè tài nguyên đã có.
Một API nhận tệp ảnh từ người dùng và tin hoàn toàn vào phần mở rộng .jpg, nhưng dữ liệu thực tế có định dạng khác khiến bộ xử lý sau đó gặp lỗi khi tạo thumbnail.
Một endpoint trả tệp báo cáo từ thư mục riêng nhưng không kiểm tra danh tính và quyền truy cập theo từng báo cáo, khiến đường dẫn tải về được chia sẻ nhầm cho người không có quyền.
Một API dùng ETag và cache cho danh mục công khai nhưng áp dụng cùng cơ chế cache cho thông tin tài khoản riêng, khiến người dùng có nguy cơ nhìn thấy dữ liệu đã lưu từ phiên khác.
Một endpoint thay đổi trạng thái đơn hàng được gọi từ mobile khi mạng chập chờn, nhưng client tự gửi lại sau timeout và server thực hiện nghiệp vụ hai lần vì thiếu cơ chế nhận diện request trùng.
Một ứng dụng phát hành phiên bản mới thay tên và kiểu một trường trong JSON response mà không quản lý tương thích, khiến nhiều client mobile cũ không còn phân tích được dữ liệu.
Một nhóm sinh OpenAPI schema từ model Python nhưng tài liệu tự động không thể hiện đúng các lỗi validation và trạng thái bảo mật, khiến client tích hợp dựa trên hợp đồng không đầy đủ.
Một dịch vụ gọi API bên thứ ba ngay trong request với thời gian chờ mặc định không rõ, khiến request từ người dùng giữ worker quá lâu khi đối tác mạng gặp sự cố.
Một hệ thống có nhiều lớp middleware ghi log và kiểm tra quyền nhưng không truyền request ID nhất quán qua các lớp, khiến một lỗi đơn hàng không thể đối chiếu log giữa API và cơ sở dữ liệu.
Một endpoint xác nhận đăng ký gửi email đồng bộ trước khi trả response, khiến người dùng phải đợi dịch vụ thư gặp sự cố dù thông tin tài khoản đã được lưu thành công.
Một API ghi nhận yêu cầu gửi hóa đơn rồi đưa tác vụ vào queue, nhưng broker tạm thời không kết nối được và ứng dụng vẫn trả thành công mà không lưu trạng thái cần gửi lại.
Một Celery worker hoàn tất ghi dữ liệu rồi chết trước khi broker ghi nhận đã xử lý task, khiến cùng một thông điệp được phát lại và tác vụ chạy lần thứ hai.
Một tác vụ tạo báo cáo tự retry sau lỗi kết nối nhưng mỗi lần thử lại đều thêm một dòng trạng thái mới, khiến cùng một yêu cầu có nhiều kết quả trùng.
Một người dùng chỉnh sửa hồ sơ hai lần liên tiếp và hai tác vụ nền đồng bộ dữ liệu hoàn tất ngược thứ tự, khiến thông tin mới bị ghi đè bằng snapshot cũ.
Một service đưa nguyên ORM object có liên kết tới session vào payload queue, khiến worker khác không thể sử dụng object đó khi session của request đã đóng.
Một tác vụ nền gửi cả tệp vài chục megabyte trực tiếp qua broker thay vì tham chiếu tới nơi lưu dữ liệu, khiến queue tăng dung lượng nhanh và thời gian gửi tác vụ kéo dài.
Một hệ thống dùng chung queue cho tác vụ gửi thông báo vài giây và tác vụ tạo báo cáo hàng giờ, khiến các tác vụ ngắn bị chờ lâu khi queue tích tụ công việc nặng.
Một worker chạy tác vụ tính toán CPU nặng ngay trong cùng process phục vụ request, khiến giao diện có thời gian phản hồi cao dù API không truy vấn mạng.
Một tác vụ gọi dịch vụ bên thứ ba bị giới hạn số yêu cầu mỗi phút nhưng các worker retry đồng loạt sau lỗi tạm thời, khiến hệ thống tiếp tục vượt quota khi đối tác đã hồi phục.
Một công việc tổng hợp dữ liệu theo lịch chạy sai giờ khi triển khai ở máy chủ có timezone khác, làm báo cáo trong một ngày được tạo hai lần và bỏ sót ngày khác.
Một ứng dụng tạo scheduler trong hook khởi động của từng web worker, khiến cùng một tác vụ chạy theo giờ được đăng ký nhiều lần sau khi tăng số worker của server.
Một người dùng yêu cầu hủy tác vụ xuất báo cáo khi task đã chạy gần xong, nhưng giao diện đánh dấu đã hủy trong khi file vẫn được tạo và thông báo hoàn tất vẫn được gửi.
Một tác vụ xử lý nhiều nghìn bản ghi chỉ ghi progress vào bộ nhớ của worker, khiến phần trăm tiến độ biến mất khi dashboard hỏi một worker khác trong cụm triển khai.
Một queue có thông điệp lỗi dữ liệu không thể phục hồi nhưng hệ thống cứ retry không giới hạn, khiến worker dành phần lớn thời gian cho một tác vụ lỗi thay vì xử lý công việc mới.
Một ứng dụng WSGI chạy ổn với endpoint HTTP thông thường nhưng nhóm thêm kênh WebSocket trực tiếp vào cùng worker WSGI và phát hiện giao tiếp hai chiều không hoạt động như thiết kế.
Một dự án ASGI được cấu hình chạy bằng giao diện WSGI trên server sản xuất, khiến lifespan, kết nối lâu dài và xử lý bất đồng bộ không có hợp đồng thực thi như khi kiểm thử local.
Một async endpoint sử dụng time.sleep để chờ tác vụ phụ, khiến event loop bị chặn trong lúc các kết nối khác đang chờ phản hồi từ server.
Một API định nghĩa async def cho thao tác xử lý ảnh tiêu thụ CPU rất lớn, nhưng không tách công việc khỏi event loop nên số request phục vụ đồng thời giảm mạnh.
Một dịch vụ khởi tạo client HTTP bất đồng bộ trong startup hook nhưng không đóng client ở shutdown, khiến các kết nối và tài nguyên nền còn tồn tại sau mỗi lượt chạy test.
Một ứng dụng tạo async client ở thời điểm import module rồi dùng lại từ event loop khác khi chạy test, dẫn tới lỗi tài nguyên gắn với event loop không phù hợp.
Một nhóm tăng số lượng Gunicorn worker để giảm latency nhưng mỗi worker nạp một mô hình dữ liệu lớn vào RAM, khiến container bị hệ điều hành kết thúc do vượt giới hạn bộ nhớ.
Một server bật preloading ứng dụng trước khi fork worker và đồng thời khởi tạo kết nối đến database ở thời điểm import, khiến các tiến trình con dùng tài nguyên không an toàn sau fork.
Một dịch vụ ASGI cung cấp WebSocket cập nhật trạng thái đơn hàng nhưng lưu mapping kết nối trong một dict ở mỗi worker, nên cập nhật từ worker khác không tới được client.
Một reverse proxy chuyển request tới ứng dụng web nhưng không truyền đúng thông tin host công khai, khiến URL tuyệt đối do backend tạo trỏ về hostname nội bộ.
Một website Python chạy sau TLS termination proxy nhưng framework nhận scheme HTTP mà không có cấu hình proxy đáng tin cậy, khiến redirect và cookie bảo mật hoạt động sai.
Một API xử lý request kéo dài có timeout khác nhau giữa proxy, ứng dụng và tác vụ database, khiến client nhận gateway timeout trong khi công việc phía server vẫn tiếp tục ghi dữ liệu.
Một dịch vụ đang xử lý request ghi dữ liệu thì hệ thống gửi tín hiệu dừng trong lúc deploy, nhưng ứng dụng không có quy trình graceful shutdown nên một số transaction và response bị bỏ dở.
Một endpoint trả báo cáo CSV khổng lồ bằng cách dựng toàn bộ chuỗi trong bộ nhớ trước khi gửi, khiến worker hết RAM khi nhiều người cùng tải báo cáo.
Một dự án chạy bằng server phát triển có tính năng reload trên máy lập trình, nhưng bản triển khai sản xuất vẫn dựa vào cách khởi động đó và thiếu thiết lập worker, log và xử lý lỗi kết nối phù hợp.
Một bộ test pytest dùng chung đối tượng cấu hình mutable qua fixture ở phạm vi session, khiến một test thay đổi cài đặt và làm kết quả của test khác phụ thuộc vào thứ tự chạy.
Một bài kiểm thử API gọi trực tiếp dịch vụ email thật ở môi trường staging, khiến mỗi lần chạy test gửi thông báo tới người dùng ngoài ý muốn và thất bại khi mạng bị ngắt.
Một test dùng monkeypatch thay đổi biến môi trường để giả lập cấu hình lỗi nhưng không cô lập trạng thái khởi tạo ứng dụng, khiến test kế tiếp vẫn thấy giá trị đã được cache.
Một nhóm đánh dấu hàm kiểm thử async nhưng quên cấu hình công cụ chạy bất đồng bộ, khiến coroutine test không được thực thi như kỳ vọng dù bộ kiểm thử báo hoàn tất.
Một bộ test ASGI tạo client gắn với vòng đời ứng dụng nhưng không chạy startup và shutdown hook, khiến tài nguyên chỉ được khởi tạo trong lifespan không tồn tại khi kiểm thử endpoint.
Một bài test endpoint tạo tác vụ nền nhận kết quả thành công ngay, nhưng không xác minh task thực sự được enqueue và xử lý theo thông điệp mong đợi trong worker giả lập.
Một nhóm chỉ kiểm thử truy vấn ORM trên schema mới nhất được tạo tự động, khiến lỗi thứ tự migration trên database có dữ liệu lịch sử không được phát hiện.
Một bộ kiểm thử tích hợp dùng mock cho tất cả tương tác với database, nên không phát hiện lỗi unique constraint và transaction isolation vốn chỉ xảy ra với hệ quản trị thật.
Một fixture tạo dữ liệu người dùng trong database chung nhưng không dọn dẹp sau mỗi test, khiến chạy test lần thứ hai bị trùng khóa và làm suite thất bại ngẫu nhiên.
Một chức năng đặt lịch dựa trên datetime.now trong nhiều nhánh nhưng test phụ thuộc giờ máy thật, nên bài test qua thời điểm nửa đêm hoặc đổi múi giờ cho kết quả không ổn định.
Một bộ kiểm thử bộ phân tích đầu vào chỉ chứa vài ví dụ hợp lệ, khiến những chuỗi Unicode, dữ liệu rỗng và giá trị số biên vẫn gây lỗi ở người dùng thực tế.
Một thay đổi API làm trường giá từ số sang chuỗi nhưng bài test phía server chỉ kiểm tra status 200, khiến client cũ bị lỗi dù mọi test backend đều đạt.
Một nhóm kiểm thử chức năng CLI bằng cách import hàm Python nhưng không chạy entry point thực sự của wheel, nên không phát hiện lệnh console bị cấu hình sai sau khi phát hành.
Một bài test lệnh CLI chỉ kiểm tra nội dung stdout mà bỏ qua exit code và stderr, khiến công cụ tích hợp trong pipeline báo thành công dù lệnh đã gặp lỗi.
Một nhóm báo mức độ bao phủ test cao nhưng phần lớn nhánh xử lý timeout, rollback và lỗi dữ liệu đều không được assert, khiến sự cố production vẫn lọt qua quá trình review.
Một test dùng mock HTTP client trả response tức thì cho mọi request, nên logic retry, timeout và hủy không được kiểm chứng với phản hồi chậm hoặc lỗi kết nối.
Một pipeline CI chạy nhiều nhóm test song song cùng thao tác trên một database và một thư mục file tạm có tên cố định, khiến các test phá dữ liệu của nhau khi tải cao.
Một gói wheel được build bằng trình thông dịch phiên bản mới trên CI nhưng thông tin yêu cầu Python công bố quá rộng, khiến người dùng ở phiên bản cũ cài được rồi gặp lỗi cú pháp.
Một bản release ứng dụng được dựng lại từ cùng source commit nhưng tải dependency không cố định từ registry, làm hai artifact khác nhau và khó tái hiện lỗi của một khách hàng.
Một ứng dụng qua bài test ở staging nhưng production có biến môi trường, quyền file và phiên bản database khác, khiến chỉ bản triển khai thật mới báo lỗi khi startup.
Một quy trình xây Docker image truyền khóa truy cập dịch vụ bằng build argument rồi để lại giá trị trong lịch sử lớp image, khiến bí mật có thể xuất hiện ở artifact đã phát hành.
Một container Python chạy bằng tài khoản không có quyền root và không thể ghi vào đường dẫn cache mặc định của thư viện, khiến ứng dụng lỗi ngay khi tạo file tạm.
Một dịch vụ đánh dấu sẵn sàng nhận lưu lượng ngay khi process đã chạy nhưng connection pool và migration chưa được chuẩn bị xong, khiến request đầu tiên trả lỗi dù health check vẫn xanh.
Một hệ thống chỉ có liveness check phụ thuộc trực tiếp vào database nên khi database chậm, orchestrator khởi động lại mọi worker và làm sự cố kết nối nghiêm trọng hơn.
Một bản deploy thực hiện migration xóa cột cũ trước khi toàn bộ web worker được thay thế, khiến các request còn phục vụ bởi bản trước thất bại trong lúc rolling update.
Một nhóm muốn rollback phiên bản ứng dụng sau khi release lỗi nhưng migration mới đã thay đổi dữ liệu không tương thích, khiến binary cũ không còn đọc được schema hiện tại.
Một dịch vụ chỉ theo dõi số lượng request tổng mà không ghi latency theo phân vị và tỷ lệ HTTP 5xx, nên tình trạng người dùng chờ lâu không được cảnh báo kịp thời.
Một ứng dụng dùng request ID ở gateway nhưng không chuyển ID đó sang tác vụ nền và truy vấn database, khiến một thao tác chậm không thể nối được các log trên nhiều thành phần.
Một hệ thống gửi exception cùng toàn bộ tham số yêu cầu đến dịch vụ crash reporting, vô tình lưu lại token và dữ liệu cá nhân của khách hàng trong báo cáo sự cố.
Một pipeline phát hành image với tag latest cho cả staging và production, khiến cùng cấu hình triển khai có thể kéo hai phiên bản khác nhau và không xác định được artifact khi cần rollback.
