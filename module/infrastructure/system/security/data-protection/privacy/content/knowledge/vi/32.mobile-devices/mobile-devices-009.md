# Mất thiết bị và rủi ro dữ liệu

Một điện thoại bị bỏ quên trên xe, máy tính bảng của nhân viên bị đánh cắp hoặc thiết bị làm việc bị thất lạc có thể khiến dữ liệu cá nhân rơi vào tay người không được phép. Ngay cả khi cơ sở dữ liệu trên máy chủ được bảo vệ tốt, thiết bị di động vẫn có thể giữ phiên đăng nhập, dữ liệu đã tải để dùng ngoại tuyến, ảnh, tài liệu, bản xem trước thông báo và khóa truy cập. Một lần mất thiết bị vì thế có thể dẫn đến truy cập trái phép, lộ thông tin của nhiều người hoặc tiếp tục phát sinh giao dịch dưới danh nghĩa chủ thiết bị.

Bài học **“Mất thiết bị và rủi ro dữ liệu”** thuộc chương **Ứng dụng di động và thiết bị** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là áp dụng **Privacy by Design** trên toàn bộ vòng đời dữ liệu cá nhân: thu thập tối thiểu, xác định mục đích, giới hạn lưu trữ trên thiết bị, bảo vệ khi sử dụng và khi mất kiểm soát, thông báo minh bạch, tiếp nhận yêu cầu của chủ thể dữ liệu, chia sẻ đúng quyền và đánh giá tác động quyền riêng tư khi cần.

Sau bài học, người học có thể:

- Nhận diện những con đường làm lộ dữ liệu khi thiết bị **bị mất, bị lấy trộm hoặc rơi vào tay người khác**, kể cả khi thiết bị đang khóa.
- Phân biệt các rủi ro liên quan đến dữ liệu lưu cục bộ, phiên đăng nhập, thông báo, bản sao lưu và đồng bộ tài khoản.
- Thiết kế các lớp bảo vệ ở **hệ điều hành, ứng dụng, máy chủ và quy trình vận hành**.
- Giải thích giới hạn của khóa màn hình, mã hóa, sinh trắc học, xóa từ xa và thu hồi phiên.
- Xây dựng kịch bản xử lý sự cố, kiểm thử và đánh giá tác động đối với dữ liệu cá nhân khi mất thiết bị.

## 1. Mất thiết bị là một sự kiện bảo mật và quyền riêng tư như thế nào?

**Mất thiết bị** là việc chủ sở hữu hoặc đơn vị quản lý không còn kiểm soát được thiết bị vật lý. Mất không đồng nghĩa chắc chắn đã bị truy cập dữ liệu, nhưng tạo ra một **tình huống đe dọa cần đánh giá**. Mức độ nghiêm trọng phụ thuộc trạng thái thiết bị, dữ liệu hiện diện, cơ chế bảo vệ, khả năng truy cập tài khoản và thời gian kể từ lúc mất.

| Tình huống | Khả năng tiếp cận của người nhặt/kẻ trộm | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Thiết bị bị khóa, có mã khóa mạnh và mã hóa đúng cấu hình | Có thể khó đọc dữ liệu đã được bảo vệ khi khóa; vẫn có những đường thông tin khác | Bản xem trước thông báo, khả năng đoán mã, bản sao dữ liệu ngoài thiết bị, tài khoản đồng bộ |
| Thiết bị bị mất khi đang mở khóa | Có thể dùng ứng dụng và phiên hiện hành ngay | Đọc dữ liệu, thực hiện thao tác, xuất bản ghi, thay đổi cài đặt bảo mật |
| Thiết bị dùng mã khóa yếu hoặc cho nhiều người dùng chung | Người khác có thể biết hoặc đoán thông tin mở khóa | Truy cập dữ liệu cục bộ, tài khoản đang đăng nhập, xác thực trong ứng dụng |
| Thiết bị mất nhưng đang ngoại tuyến | Không nhận được lệnh khóa/xóa từ xa cho đến khi kết nối trở lại, tùy khả năng hệ thống | Dữ liệu offline và token còn trên thiết bị, không thể xác nhận đã xóa |
| Thiết bị do tổ chức quản lý (managed device) | Có thể áp dụng chính sách, khóa, thu hồi quyền và xóa theo công cụ quản lý | Phạm vi quản lý thực tế, thời điểm lệnh có hiệu lực, quyền riêng tư của người dùng |
| Thiết bị cá nhân dùng cho công việc (BYOD) | Tổ chức có thể chỉ kiểm soát dữ liệu công việc hoặc tài khoản trong ứng dụng | Trộn dữ liệu cá nhân và dữ liệu công việc; rủi ro xóa nhầm dữ liệu cá nhân |
| Thiết bị bị bán/cho tặng mà chưa xóa dữ liệu đúng cách | Người nhận mới có thời gian dài để kiểm tra dữ liệu còn sót lại | Ứng dụng chưa đăng xuất, tệp tải, thẻ nhớ, backup và tài khoản đồng bộ |

Mức độ an toàn của thiết bị bị khóa không thể kết luận chỉ bằng biểu tượng ổ khóa. Chẳng hạn, một điện thoại có mã hóa nhưng được lấy mất **khi đang mở khóa** có tình huống rủi ro khác với thiết bị đã tắt nguồn và dùng mã khóa mạnh. Chính sách quản lý thiết bị cũng có thể khác nhau giữa phiên bản hệ điều hành và cách cấu hình.

### Phân biệt ba dạng tác động

1. **Lộ tính bí mật (confidentiality):** người lạ xem địa chỉ, nội dung giao dịch, hồ sơ sức khỏe, ảnh cá nhân hoặc dữ liệu người dùng khác.
2. **Sai lệch tính toàn vẹn (integrity):** người lạ sửa địa chỉ giao hàng, thay đổi thông tin tài khoản hoặc tạo yêu cầu giả.
3. **Gián đoạn tính sẵn sàng (availability):** người dùng không thể truy cập dịch vụ, không có dữ liệu để hoàn thành công việc hoặc bị khóa khỏi tài khoản.

Trong bài này, trọng tâm là **quyền riêng tư và dữ liệu cá nhân**, nhưng hai loại tác động còn lại giúp đánh giá đầy đủ hậu quả.

## 2. Những dữ liệu nào có thể nằm lại trên thiết bị?

Một ứng dụng di động không chỉ “hiển thị dữ liệu từ API”. Nó có thể giữ nhiều bản sao dưới các hình thức mà đội phát triển ít chú ý.

| Vị trí / cơ chế | Ví dụ thông tin tồn tại | Hướng kiểm soát |
| --- | --- | --- |
| Database và tệp cục bộ | Danh sách khách hàng, lịch sử đơn hàng, địa chỉ, dữ liệu biểu mẫu chưa gửi | Chỉ lưu trường cần thiết, giới hạn thời hạn, mã hóa phù hợp và xóa khi hết mục đích |
| Bộ nhớ đệm và dữ liệu ngoại tuyến | Ảnh hồ sơ, nội dung tài liệu, danh sách giao hàng, bản đồ tác nghiệp | Giới hạn độ chi tiết, thời gian sử dụng ngoại tuyến và khả năng xem sau khi thu hồi quyền |
| Dữ liệu xác thực | Refresh token, cookie phiên, khóa ứng dụng, thông tin đăng nhập lưu sẵn | Lưu trong cơ chế bảo vệ bí mật của nền tảng, ràng buộc quyền, có thể thu hồi ở máy chủ |
| Thông báo đẩy và nội dung trên màn hình khóa | OTP, tên khách, nội dung tin nhắn, lịch hẹn, trạng thái giao dịch | Không đưa thông tin nhạy cảm vào thông báo hiển thị khi khóa; cấu hình mức xem trước |
| Bộ nhớ tạm/clipboard và cơ chế chia sẻ | Số tài khoản, nội dung ghi chú, hình ảnh hoặc đường dẫn | Tránh tự sao chép PII; hạn chế chức năng chia sẻ và thời gian tồn tại khi phù hợp |
| Ảnh chụp ứng dụng và màn hình đa nhiệm | Trang chứa thông tin cá nhân còn hiện ở app switcher | Che nội dung nhạy cảm khi ứng dụng vào nền, kiểm tra hành vi hệ điều hành |
| Log, crash report và analytics | User ID, email, URL có token, request/response chứa PII | Giảm dữ liệu ở nguồn, không ghi bí mật vào log hay gửi cho bên thứ ba không cần thiết |
| Tệp được xuất hoặc tải xuống | PDF hồ sơ, CSV khách hàng, ảnh giấy tờ, hóa đơn | Kiểm soát quyền tải, vị trí lưu, thời hạn và việc chia sẻ ra ngoài ứng dụng |
| Sao lưu và đồng bộ | Bản sao dữ liệu ứng dụng, ảnh, tệp hoặc cấu hình trên dịch vụ đám mây | Xác định dữ liệu nào được đưa vào backup, cơ chế mã hóa và khả năng khôi phục |
| Thẻ nhớ và vùng lưu dùng chung | Tệp lưu ngoài vùng riêng của ứng dụng | Tránh đặt dữ liệu nhạy cảm trong vùng có thể bị nhiều ứng dụng hoặc người dùng đọc |

**Dữ liệu tạm vẫn là dữ liệu cần bảo vệ.** Việc một tệp chỉ tồn tại trong cache vài giờ không có nghĩa tệp đó không thể bị truy cập khi điện thoại mất. Cần xem cả bản sao do hệ điều hành, thư viện bên thứ ba và các chức năng chia sẻ tạo ra.

### Hỏi đúng câu hỏi về dữ liệu

- Người dùng hoặc nhân viên có cần **mang dữ liệu ở mức bản ghi** ra khỏi máy chủ không, hay chỉ cần xem tại thời điểm kết nối?
- Nếu mất điện thoại **ngay sau khi đồng bộ**, có bao nhiêu người khác có dữ liệu nằm trong thiết bị đó?
- Có trường nào không cần hiển thị khi offline, chẳng hạn số giấy tờ, ghi chú nội bộ hoặc địa chỉ chính xác?
- Dữ liệu ở bản xuất hay vùng lưu dùng chung có còn được bảo vệ bởi cơ chế đăng xuất của ứng dụng không?
- Khi người dùng yêu cầu xóa dữ liệu, bản sao cục bộ và bản sao đồng bộ có được xử lý theo phạm vi áp dụng không?

## 3. Mô hình đe dọa theo trạng thái thiết bị

Không có một “chế độ mất máy” nào áp dụng cho mọi trường hợp. Nên đánh giá ít nhất các yếu tố:

1. **Trạng thái khóa:** thiết bị khóa, mở khóa, vừa khởi động lại hay đã mở khóa ít nhất một lần.
2. **Khả năng truy cập tài khoản:** ứng dụng có bắt buộc xác thực lại với thao tác nhạy cảm không, phiên còn sống bao lâu, có refresh token không?
3. **Kết nối:** đang online, offline hay chỉ kết nối ngắn; có thể nhận lệnh quản lý không?
4. **Quy mô dữ liệu:** một cá nhân, một nhóm khách hàng hay toàn bộ dữ liệu công việc được cache?
5. **Vai trò chủ thiết bị:** tài khoản khách hàng, nhân viên giao hàng, bác sĩ, hỗ trợ khách hàng, quản trị viên.
6. **Bảo vệ phần cứng/phần mềm:** phiên bản hệ điều hành được cập nhật, cơ chế khóa, mã hóa, bảo vệ khóa, cấu hình quản lý thiết bị.
7. **Người có khả năng truy cập:** người nhặt tình cờ, người biết mã khóa, người có động cơ gian lận hoặc đồng nghiệp từng dùng thiết bị.

Ví dụ, một điện thoại của nhân viên hỗ trợ có **mật khẩu mở máy mạnh** vẫn có thể gây ảnh hưởng lớn nếu ứng dụng đang mở, đã tải về hàng nghìn bản ghi khách hàng và không yêu cầu xác thực lại trước khi xuất danh sách. Ngược lại, ứng dụng không cache PII, không có phiên còn hiệu lực và chỉ hiển thị thông báo chung có phạm vi rủi ro nhỏ hơn.

**Đừng coi sinh trắc học là phép màu:** dấu vân tay hoặc nhận diện khuôn mặt thường là một cơ chế mở khóa/gating tiện dụng dựa trên bảo vệ của hệ điều hành. Chúng không tự mã hóa mọi tệp của ứng dụng hay bảo đảm người có thiết bị không thể truy cập dữ liệu nếu ứng dụng đã mở.

## 4. Privacy by Design: giảm dữ liệu trước khi bảo vệ dữ liệu

Biện pháp đầu tiên là **không đưa lên thiết bị những trường mà ứng dụng không thật sự cần**. Mã hóa, MDM và xóa từ xa hữu ích nhưng đều có điều kiện và giới hạn.

| Quyết định thiết kế | Cách triển khai | Giá trị khi mất thiết bị |
| --- | --- | --- |
| **Không tải toàn bộ dữ liệu** | Phân trang, truy vấn theo tác vụ và vai trò, giới hạn số bản ghi | Giảm số chủ thể bị ảnh hưởng nếu thiết bị bị truy cập |
| **Chỉ lấy trường cần thiết** | API trả tên viết tắt hoặc mã tham chiếu thay cho hồ sơ đầy đủ | Giảm mức nhạy cảm của dữ liệu cache |
| **Giới hạn làm việc ngoại tuyến** | Chỉ đồng bộ các công việc được phân công, có thời hạn sử dụng | Ngăn một máy chứa lịch sử không giới hạn |
| **Mặc định che thông tin** | Ẩn số điện thoại hoặc giấy tờ; chỉ tiết lộ khi có quyền và tác vụ phù hợp | Hạn chế lộ từ màn hình, thông báo và ảnh chụp |
| **Giảm thời gian lưu** | Xóa cache sau khi hoàn tất công việc, hết phiên hoặc hết hạn | Giảm cửa sổ phơi lộ dữ liệu |
| **Phân tách dữ liệu** | Vùng dữ liệu công việc có chính sách quản lý riêng; không tự sao chép sang ứng dụng cá nhân | Tăng khả năng thu hồi và xóa dữ liệu công việc |
| **Giới hạn quyền xuất** | Không cho tải hàng loạt nếu chỉ cần xem từng nhiệm vụ | Giảm tệp PII nằm ngoài ứng dụng |

**Ví dụ:** ứng dụng giao hàng cho tài xế chỉ cần danh sách điểm giao trong ca hiện tại. Nếu ứng dụng đồng bộ toàn bộ lịch sử giao hàng 12 tháng với tên, số điện thoại và địa chỉ, đó là rủi ro được tạo ra từ thiết kế dữ liệu, dù có khóa màn hình.

## 5. Bảo vệ ở bốn lớp

~~~mermaid
flowchart TB
    A[Thiết bị và hệ điều hành<br/>Khóa màn hình, mã hóa, cập nhật] --> B[Ứng dụng<br/>Lưu tối thiểu, mã hóa phù hợp, che hiển thị]
    B --> C[Máy chủ và phiên<br/>Phân quyền, xác thực lại, thu hồi token]
    C --> D[Quy trình vận hành<br/>Phát hiện mất, hỗ trợ, thu hồi quyền, thông báo]
    D --> E[Đối soát và học từ sự cố<br/>Kiểm thử, cải thiện chính sách]
~~~

### 5.1. Thiết bị và hệ điều hành

- Yêu cầu cấu hình khóa màn hình phù hợp với mức độ nhạy cảm: mã đủ mạnh, tự khóa khi không dùng và hạn chế các cơ chế mở khóa không phù hợp rủi ro.
- Sử dụng cơ chế **mã hóa thiết bị** được nền tảng hỗ trợ, kết hợp cập nhật bảo mật thường xuyên và kiểm tra cấu hình thực tế.
- Với thiết bị được quản lý, có thể dùng **Mobile Device Management (MDM)** hoặc quản lý ứng dụng để áp dụng chính sách, kiểm kê thiết bị, thu hồi quyền và xử lý mất máy.
- Khi cho phép dùng thiết bị cá nhân, xác định rõ phạm vi quyền quản lý và loại dữ liệu công việc được lưu, tránh áp đặt quyền kiểm soát không cần thiết lên dữ liệu cá nhân của nhân viên.

**Giới hạn:** mã hóa toàn bộ thiết bị giúp chống một số kiểu đọc trộm khi thiết bị bị khóa và khóa được bảo vệ. Nếu người khác mở khóa thành công hoặc lấy máy khi ứng dụng đang mở, dữ liệu có thể được ứng dụng giải mã và hiển thị bình thường.

### 5.2. Ứng dụng và dữ liệu lưu cục bộ

- Lưu token/bí mật vào **cơ chế lưu khóa và thông tin xác thực do hệ điều hành cung cấp** (ví dụ Keychain trên iOS hoặc Android Keystore kết hợp cơ chế lưu trữ thích hợp), thay vì nhúng trong mã hoặc ghi vào tệp cấu hình thông thường.
- Chọn khả năng truy cập khóa và dữ liệu khi thiết bị khóa phù hợp với nhu cầu hoạt động nền; tránh tạo quyền giải mã rộng hơn nhu cầu.
- Xem xét **mã hóa dữ liệu ở cấp ứng dụng** cho bộ dữ liệu nhạy cảm lưu ngoại tuyến; khóa không được lưu cạnh bản mã dưới dạng có thể đọc dễ dàng.
- Xóa cache khi không còn mục đích; bảo vệ thư mục riêng của ứng dụng; kiểm soát tệp xuất, vùng lưu chia sẻ, clipboard và ảnh chụp trong màn hình đa nhiệm.
- Không để PII trong log debug, crash report, analytics hoặc URL; rà soát thư viện và SDK bên thứ ba.
- Thiết kế màn hình thông báo chỉ có nội dung tối thiểu trên màn hình khóa; nội dung chi tiết được mở sau xác thực.

**Lưu ý:** Keychain, Keystore hoặc mã hóa cục bộ bảo vệ loại dữ liệu và khóa trong những điều kiện cụ thể; chúng **không tự đảm bảo mọi nội dung cache đã được mã hóa**, không thay thế phân quyền máy chủ, và không miễn việc đánh giá backup.

### 5.3. Máy chủ và quản lý phiên

- Cấp **quyền tối thiểu** theo vai trò và tác vụ; mỗi lần tải dữ liệu phải kiểm tra quyền phía server.
- Quản lý phiên theo thiết bị khi phù hợp để người dùng có thể xem và **đăng xuất thiết bị bị mất** mà không nhất thiết đăng xuất mọi thiết bị khác.
- Cho phép thu hồi refresh token, quyền truy cập của thiết bị và các phiên liên quan; áp dụng xác thực lại cho thao tác có độ nhạy cảm cao.
- Sử dụng thời hạn access token hợp lý, cơ chế kiểm tra trạng thái phiên/denylist hoặc introspection khi yêu cầu **thu hồi gần như ngay lập tức**.
- Ghi nhận hoạt động xác thực và truy cập bất thường với dữ liệu log tối thiểu; tránh thu thêm dữ liệu cá nhân không cần thiết.
- Bảo đảm mất kết nối không khiến ứng dụng tiếp tục được **tải dữ liệu mới** vô thời hạn chỉ vì đang giữ một token cũ.

Một **JWT access token tự chứa** thường tiếp tục được API chấp nhận đến khi hết hạn nếu máy chủ chỉ xác minh chữ ký và thời hạn mà không kiểm tra trạng thái phiên. Xóa refresh token chỉ chặn việc lấy token mới; không mặc nhiên vô hiệu hóa mọi access token đã cấp. Vì vậy, cơ chế thu hồi cần được thiết kế và kiểm thử theo thời gian tác dụng mong muốn.

### 5.4. Quy trình con người và vận hành

- Đặt kênh báo mất đơn giản, hoạt động ngay cả khi người dùng không còn thiết bị để xác thực bằng phương thức thông thường.
- Có thủ tục xác minh danh tính bằng cách khác trước khi thay đổi quyền truy cập, tránh để người mạo danh yêu cầu xóa máy hoặc chiếm tài khoản.
- Xác định người ra quyết định, công cụ được phép sử dụng, thời điểm chuyển sự cố sang bộ phận bảo mật/quyền riêng tư và cách lưu bằng chứng tối thiểu.
- Phân biệt **thiết bị thất lạc**, **nghi bị truy cập trái phép**, và **đã xác nhận rò rỉ dữ liệu**. Mỗi mức có cách xử lý và nghĩa vụ đánh giá khác nhau.

## 6. Những đường lộ thường bị bỏ qua

### 6.1. Thông báo trên màn hình khóa

Một thông báo “Kết quả xét nghiệm đã có” có thể ít chi tiết hơn thông báo chứa họ tên, chẩn đoán và nội dung kết quả. Tương tự, OTP hiển thị ở màn hình khóa có thể bị người khác đọc khi cầm máy. Nên dùng thông báo tổng quát và yêu cầu mở ứng dụng sau xác thực để đọc chi tiết khi dữ liệu nhạy cảm.

### 6.2. Ứng dụng đã mở và màn hình đa nhiệm

Một trang chứa số giấy tờ hoặc bản ghi bệnh nhân có thể còn xuất hiện trong ảnh xem trước khi chuyển ứng dụng. Cần kiểm tra hành vi che màn hình khi ứng dụng đi vào nền, tính phù hợp của việc vô hiệu hóa ảnh chụp màn hình ở những nơi nền tảng hỗ trợ, và giới hạn hiển thị của các công cụ quản lý thiết bị. Không được dựa duy nhất vào biện pháp chống screenshot vì chụp ảnh bằng thiết bị khác vẫn có thể xảy ra.

### 6.3. Tệp tải xuống, chia sẻ và ứng dụng bên thứ ba

Một bản PDF đã được xuất khỏi ứng dụng có thể tồn tại trong thư mục tải xuống hoặc dịch vụ đồng bộ mà cơ chế “đăng xuất ứng dụng” không còn kiểm soát. Phải cân nhắc thiết kế xuất dữ liệu, xác nhận của người dùng, cảnh báo về nơi chia sẻ, hạn dùng đường tải và quyền truy cập vào tệp. Đối với nghiệp vụ nhạy cảm, có thể hạn chế hoặc kiểm soát việc xuất ngay từ đầu.

### 6.4. Đồng bộ đám mây và sao lưu

Xóa dữ liệu khỏi điện thoại chưa chắc đã xóa bản sao trong cloud backup, email, ứng dụng tệp hoặc kho lưu trữ của doanh nghiệp. Cần biết **ai quản lý từng bản sao**, thời hạn, quyền khôi phục và cơ chế xóa theo chính sách. Không hứa rằng xóa từ xa sẽ xóa mọi dữ liệu đã được sao chép ra ngoài phạm vi quản lý.

### 6.5. Token, khóa và kênh khôi phục tài khoản

Nếu thiết bị nhận được email và SMS dùng để đặt lại mật khẩu, người giữ máy đã mở khóa có thể lợi dụng các kênh đó. Biện pháp ứng phó có thể bao gồm thu hồi phiên email, thay đổi yếu tố xác thực, kiểm tra thiết bị tin cậy và phương thức khôi phục. Cần đánh giá cả tài khoản liên quan, không chỉ một ứng dụng kinh doanh.

### 6.6. Dữ liệu giả danh và định danh ổn định

Một mã đơn hàng hoặc mã khách hàng thay cho tên vẫn có thể liên kết đến hồ sơ gốc. Kết hợp danh sách địa điểm giao, lịch sử di chuyển và thời gian có thể làm lộ thói quen hoặc nhận dạng cá nhân. Dữ liệu được giả danh cần được bảo vệ theo bối cảnh liên kết thực tế.

## 7. Ứng phó khi có báo cáo mất thiết bị

Quy trình nên bắt đầu từ **giảm khả năng truy cập mới** và đánh giá phạm vi dữ liệu đã nằm trên máy, đồng thời ghi lại các bước cần thiết để điều tra.

~~~mermaid
flowchart TD
    A[Nhận báo mất thiết bị] --> B[Xác minh người báo và định danh thiết bị]
    B --> C[Thu hồi phiên, token và quyền theo rủi ro]
    C --> D{Có giải pháp quản lý thiết bị không?}
    D -- Có --> E[Khóa hoặc xóa dữ liệu được quản lý theo chính sách]
    D -- Không --> F[Hướng dẫn người dùng khóa tài khoản và tính năng tìm thiết bị]
    E --> G[Đánh giá dữ liệu và dấu hiệu truy cập]
    F --> G
    G --> H{Có nguy cơ ảnh hưởng dữ liệu cá nhân?}
    H -- Có --> I[Chuyển quy trình ứng phó và đánh giá nghĩa vụ riêng tư]
    H -- Chưa rõ --> J[Tiếp tục xác minh và giám sát có giới hạn]
    I --> K[Khắc phục, thông báo khi cần và rà soát lại]
    J --> K
~~~

### 7.1. Các bước tác nghiệp

1. **Tiếp nhận và xác minh:** ghi thời điểm mất được báo cáo, loại máy, trạng thái khóa dự kiến, tài khoản/ứng dụng dùng, thông tin liên hệ thay thế; không yêu cầu người báo gửi mật khẩu, OTP hay dữ liệu cá nhân thừa.
2. **Ngăn truy cập tiếp theo:** vô hiệu hóa phiên và refresh token gắn với thiết bị, kiểm tra quyền trên các dịch vụ liên quan; buộc xác thực lại khi thích hợp. Có thể tạm khóa chức năng nhạy cảm nếu mức rủi ro cao.
3. **Bảo vệ tài khoản và kênh khôi phục:** đổi thông tin xác thực có nguy cơ bị lộ, kiểm tra phiên email và thiết bị tin cậy; hướng dẫn dùng các tính năng tìm/khóa thiết bị của nền tảng khi hợp lệ.
4. **Cân nhắc khóa/xóa từ xa:** thực hiện theo quyền quản trị, loại thiết bị, chính sách BYOD, ý kiến người có thẩm quyền và rủi ro. Ghi trạng thái yêu cầu: đã gửi, đã nhận, đã thực thi hoặc chưa thể xác minh.
5. **Kiểm kê dữ liệu có thể bị ảnh hưởng:** loại dữ liệu, lượng bản ghi, thời gian đồng bộ cuối, dữ liệu có thể xem offline, bản xuất và thông báo hiển thị.
6. **Kiểm tra dấu hiệu truy cập:** xem đăng nhập, hoạt động API, tải dữ liệu và thao tác bất thường trong phạm vi log có quyền; phân biệt hành vi người dùng bình thường với chỉ dấu đáng ngờ.
7. **Đánh giá trách nhiệm quyền riêng tư:** phối hợp bộ phận phụ trách xử lý sự cố để đánh giá mức độ ảnh hưởng, thông báo cho các bên liên quan hoặc cơ quan có thẩm quyền khi quy định áp dụng yêu cầu.
8. **Khôi phục công việc an toàn:** cấp thiết bị mới hoặc phương thức truy cập thay thế, xác minh danh tính, cung cấp phiên mới và rà soát quyền trước khi cấp lại dữ liệu.
9. **Theo dõi và cải tiến:** kiểm tra quyền bị thu hồi đã thực sự có hiệu lực, đánh giá lỗi phát hiện và cập nhật chính sách đồng bộ, lưu cache, đào tạo người dùng.

**Không đợi chắc chắn có kẻ xấu truy cập rồi mới thu hồi phiên** khi báo mất đáng tin cậy và nguy cơ cao. Đồng thời, không tuyên bố mọi trường hợp mất thiết bị đều là vi phạm dữ liệu đã xác nhận; phải đánh giá bằng chứng và tác động thực tế.

## 8. Xóa từ xa: hữu ích nhưng có giới hạn

**Remote wipe** là chức năng gửi lệnh xóa dữ liệu hoặc đặt lại thiết bị qua nền tảng quản lý. Kết quả phụ thuộc hệ điều hành, công cụ quản lý, kết nối và quyền đã được cấp. Một thiết bị offline có thể chưa nhận lệnh; một thiết bị đã được sao chép dữ liệu trước đó không thể lấy lại bản sao bằng lệnh xóa sau này.

| Biện pháp | Có thể giải quyết | Giới hạn |
| --- | --- | --- |
| Khóa thiết bị từ xa | Giảm khả năng tiếp tục sử dụng trong điều kiện lệnh được áp dụng | Không bảo đảm có hiệu lực khi máy offline hoặc đã bị truy cập trước đó |
| Xóa toàn bộ thiết bị | Loại bỏ dữ liệu trên thiết bị được quản lý theo khả năng nền tảng | Có thể ảnh hưởng dữ liệu cá nhân, không xóa dữ liệu đã xuất/cloud backup |
| Xóa vùng quản lý công việc | Thu hồi dữ liệu công việc trên thiết bị BYOD trong phạm vi giải pháp hỗ trợ | Không kiểm soát bản sao ngoài vùng quản lý hoặc ảnh đã chụp |
| Thu hồi phiên/tài khoản tại máy chủ | Chặn hoặc giới hạn truy cập dịch vụ sau khi lệnh có hiệu lực | Dữ liệu đã tải về vẫn tồn tại; access token tự chứa có thể còn hiệu lực nếu không kiểm tra thu hồi |
| Xóa cache ứng dụng khi kết nối lại | Giảm bản sao cục bộ sau khi ứng dụng thực thi lệnh | Không thể bảo đảm trước lúc kết nối và không thay thế mã hóa lưu trữ |

### BYOD và quyền riêng tư của nhân viên

Với **Bring Your Own Device**, tổ chức cần nói rõ từ trước về phạm vi quản lý: dữ liệu nào được kiểm soát, có thể xóa gì, ai có quyền ra lệnh và ảnh hưởng đến dữ liệu cá nhân. Nếu công cụ hỗ trợ xóa **vùng công việc** mà không đụng tới ảnh, danh bạ hay ứng dụng riêng, nên cân nhắc phương án ít xâm phạm hơn tương ứng với rủi ro. Quyền xóa toàn bộ máy không nên được mặc định chỉ vì thiết bị từng đăng nhập ứng dụng công ty.

### Đừng nhầm “đã gửi lệnh” với “đã xóa”

Một hệ thống quản lý có thể báo trạng thái “lệnh đã gửi” ngay khi nhận yêu cầu, nhưng chưa xác nhận máy đã tiếp nhận và xử lý. Bằng chứng vận hành cần phân biệt **yêu cầu**, **thực thi** và **khả năng kiểm chứng**, đồng thời cập nhật đánh giá rủi ro cho khoảng thời gian không liên lạc được với thiết bị.

## 9. Thiết kế thu hồi phiên và truy cập theo thiết bị

Một cách giúp giảm rủi ro là gắn phiên truy cập với một **định danh phiên/thiết bị do máy chủ quản lý**, bảo vệ thông tin này như dữ liệu có thể liên kết, và cho phép vô hiệu hóa truy cập liên quan khi mất máy.

Ví dụ về luồng xử lý ở mức khái niệm:

~~~text
Người dùng báo mất điện thoại
        |
        v
Xác minh danh tính bằng phương thức khác
        |
        v
Đánh dấu device-session = REVOKED trên máy chủ
        |
        +--> Không cấp refresh/access token mới cho phiên này
        |
        +--> API kiểm tra trạng thái phiên khi xử lý yêu cầu nhạy cảm
        |
        +--> Thu hồi token/thiết bị liên quan theo khả năng hệ thống
        |
        v
Ghi nhận kết quả và yêu cầu xác thực lại trên thiết bị thay thế
~~~

### Ví dụ kiểm tra truy cập ở máy chủ

Đoạn mã sau là **Python giả lập logic**, minh họa điều kiện cấp quyền khi đã thu hồi phiên. Nó không phải hệ thống xác thực sẵn dùng trong production:

~~~python
from dataclasses import dataclass


@dataclass
class SessionRecord:
    session_id: str
    subject_id: str
    revoked: bool


def may_read_private_profile(
    authenticated_subject: str,
    session: SessionRecord | None,
    requested_subject: str,
) -> bool:
    if session is None or session.revoked:
        return False
    if session.subject_id != authenticated_subject:
        return False
    return requested_subject == authenticated_subject


def test_lost_device_session_cannot_read_profile():
    lost_session = SessionRecord(
        session_id="session-demo-lost",
        subject_id="user-demo-042",
        revoked=True,
    )
    assert not may_read_private_profile(
        authenticated_subject="user-demo-042",
        session=lost_session,
        requested_subject="user-demo-042",
    )


def test_user_cannot_read_another_person_profile():
    active_session = SessionRecord(
        session_id="session-demo-active",
        subject_id="user-demo-042",
        revoked=False,
    )
    assert not may_read_private_profile(
        authenticated_subject="user-demo-042",
        session=active_session,
        requested_subject="user-demo-099",
    )
~~~

Trong hệ thống thật, **authenticated_subject** phải lấy từ xác thực đáng tin cậy ở máy chủ, **session** phải được tra bằng định danh/token đã kiểm chứng, không nhận tùy ý từ request của ứng dụng khách. Cần kiểm tra hạn token, chữ ký/issuer/audience khi có, trạng thái thu hồi, phân quyền theo đối tượng và xử lý race condition. Ví dụ không bảo vệ dữ liệu đã tải xuống trước đó.

Một quyết định thiết kế quan trọng là **thời gian tối đa trước khi thu hồi có hiệu lực**: với token chỉ được xác thực bằng chữ ký, có thể phải chờ đến khi hết hạn; với hệ thống tra trạng thái phiên ở mỗi yêu cầu, có thể chặn sớm hơn nhưng cần cân nhắc tính sẵn sàng và hiệu năng. Nên xác định mục tiêu theo mức nhạy cảm và kiểm thử thực tế.

## 10. Tình huống thực hành: mất điện thoại của nhân viên giao hàng

Giả sử một ứng dụng giao hàng đồng bộ offline danh sách 80 đơn đang được giao. Mỗi đơn có tên người nhận, số điện thoại, địa chỉ, ghi chú giao hàng và trạng thái. Điện thoại bị mất vào giữa ca, khi màn hình ứng dụng có thể vẫn đang mở. Nhân viên báo mất sau 30 phút.

### Đánh giá sơ bộ

| Câu hỏi | Kết luận cần kiểm chứng |
| --- | --- |
| Những ai có thể bị ảnh hưởng? | Người nhận trong các đơn được lưu cục bộ; không tự suy rộng tới toàn bộ khách hàng |
| Dữ liệu nào có thể lộ? | Tên, số điện thoại, địa chỉ và ghi chú trong danh sách đã đồng bộ |
| Thiết bị có khóa không? | Cần biết trạng thái và khả năng bảo vệ tại thời điểm mất; không suy đoán |
| Phiên truy cập có còn sống? | Kiểm tra refresh token, thời hạn access token và khả năng thu hồi |
| Có thể xóa từ xa không? | Xác minh máy có được quản lý và có kết nối để nhận lệnh không |
| Có bản sao khác không? | Kiểm tra file xuất, ảnh chụp, lưu trữ dùng chung và backup theo phạm vi |
| Có dấu hiệu truy cập sau thời điểm mất? | Đối chiếu audit API/tải dữ liệu, không phụ thuộc duy nhất vào dấu đăng nhập |

### Thao tác ứng phó

Ngay khi đã xác minh thông tin báo mất, đội vận hành nên thu hồi phiên liên quan và tạm dừng quyền xem dữ liệu đơn hàng trên thiết bị đó. Nếu có MDM hoặc vùng dữ liệu công việc được quản lý, áp dụng khóa/xóa theo chính sách và theo dõi xác nhận. Song song, xác định bản ghi nào đã được cache và những thao tác nào có thể xảy ra khi máy offline. Không đưa toàn bộ danh sách 80 khách hàng vào ticket sự cố; chỉ lưu **mã sự cố, số lượng, loại trường và vị trí bằng chứng được kiểm soát**.

### Cải tiến thiết kế

- Đồng bộ **chỉ những đơn trong ca và phạm vi được phân công**; tự giảm dữ liệu sau khi hoàn tất.
- Tách số điện thoại/địa chỉ khỏi lịch sử không còn cần offline; chỉ cho xem chi tiết đúng thời điểm thực hiện tác vụ.
- Giảm hoặc mã hóa thích hợp nội dung cache và bảo vệ khóa khi thiết bị bị khóa.
- Không hiển thị địa chỉ chi tiết trên màn hình khóa và ảnh đa nhiệm.
- Cho phép quản trị thu hồi phiên theo thiết bị; kiểm tra quyền tải lại danh sách tại máy chủ.
- Xác định ngưỡng thời gian offline chấp nhận được, cân bằng yêu cầu vận hành và rủi ro dữ liệu.

Trường hợp này cho thấy **thu hồi tài khoản có thể ngăn việc tải dữ liệu mới, nhưng không xóa được những bản ghi đã nằm trên máy đang offline**. Do đó, tối thiểu hóa và thời hạn lưu trước khi xảy ra sự cố là rất quan trọng.

## 11. Kiểm thử tình huống mất thiết bị

Các phép thử phải diễn ra trên **thiết bị và tài khoản thử nghiệm được phép sử dụng**. Dùng dữ liệu giả lập/canary, tránh đưa dữ liệu thật vào log thử nghiệm hoặc ép ứng dụng production chạy trong trạng thái không an toàn.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| LOST-01 | Khóa màn hình khi đang mở trang chứa PII | Nội dung nhạy cảm không bị lộ qua thông báo hoặc màn hình khóa |
| LOST-02 | Chuyển ứng dụng vào nền trong lúc xem hồ sơ | Ảnh xem trước trong app switcher được xử lý phù hợp với mức nhạy cảm |
| LOST-03 | Mất kết nối ngay sau khi đồng bộ dữ liệu | Chỉ dữ liệu ngoại tuyến thật sự cần được lưu; giới hạn theo thiết kế |
| LOST-04 | Báo mất và thu hồi phiên khi thiết bị vẫn online | API từ phiên mất quyền bị từ chối theo mục tiêu thời gian thu hồi |
| LOST-05 | Thu hồi khi thiết bị offline rồi kết nối lại | Không thể lấy dữ liệu mới; app xử lý trạng thái thu hồi và cache theo cơ chế đã thiết kế |
| LOST-06 | Token cũ còn hạn sau thu hồi refresh token | API xử lý theo thiết kế thu hồi access token; không mặc định chữ ký JWT tự khiến token mất hiệu lực |
| LOST-07 | Người không có quyền thử mở dữ liệu cục bộ | Dữ liệu được bảo vệ theo cơ chế khóa/mã hóa và không lộ từ vùng lưu dùng chung |
| LOST-08 | Tạo tệp PDF/CSV và đăng xuất ứng dụng | Kiểm tra tệp vẫn tồn tại ở đâu, ai có thể xem; giải pháp xuất và xóa đúng phạm vi |
| LOST-09 | Gửi thông báo chứa sự kiện nhạy cảm | Nội dung hiển thị khi khóa chỉ ở mức tối thiểu |
| LOST-10 | Gửi lệnh xóa từ xa khi máy offline | Hệ thống báo trạng thái lệnh trung thực; không ghi nhận “đã xóa” khi chưa xác minh |
| LOST-11 | Khôi phục tài khoản trên thiết bị mới | Người dùng được xác minh và cấp quyền đúng; thiết bị mất vẫn bị thu hồi |
| LOST-12 | Dùng thiết bị BYOD có vùng công việc | Chỉ dữ liệu thuộc phạm vi quản lý bị xử lý theo chính sách, không tác động dữ liệu cá nhân ngoài thẩm quyền |
| LOST-13 | Ứng dụng phát sinh crash/log khi xử lý dữ liệu | Log, crash reporter và analytics không chứa canary cá nhân hoặc bí mật |
| LOST-14 | Thực hiện yêu cầu xóa dữ liệu của chủ thể | Tìm và xử lý bản sao cục bộ, đồng bộ và kho liên quan theo phạm vi đã công bố |

### Quy trình test end-to-end đề xuất

1. **Chuẩn bị môi trường:** thiết bị thử có cấu hình đại diện cho người dùng; đăng nhập bằng tài khoản test và nạp dữ liệu giả có dấu nhận diện.
2. **Lập bản đồ dữ liệu:** ghi những vị trí có thể sinh bản sao: cache, database, file, notification, log, backup và nguồn bên thứ ba.
3. **Kiểm tra khi khóa/đưa ứng dụng vào nền:** xác nhận độ lộ của thông báo, màn hình đa nhiệm và tài liệu tải xuống.
4. **Giả lập mất thiết bị online/offline:** dùng một thiết bị thử riêng, không phá hỏng thiết bị người dùng; đo thời gian có hiệu lực của thu hồi và tình trạng dữ liệu cache.
5. **Kiểm tra quản trị từ xa:** phân biệt đã gửi lệnh, lệnh đang chờ và đã thực thi; ghi lại sai lệch nếu trạng thái không cập nhật.
6. **Khôi phục hoạt động:** xác minh có thể cấp phiên mới cho người dùng đã xác thực, trong khi phiên trên máy bị mất vẫn không được chấp nhận.
7. **Thu thập bằng chứng tối thiểu:** ghi mã phiên thử, thời điểm, vai trò, phiên bản ứng dụng và kết quả thực tế; tránh chép dữ liệu nhạy cảm vào báo cáo công khai.

**Không dùng một bài test đơn lẻ để tuyên bố “mất máy vẫn an toàn tuyệt đối”.** Kết luận phải giới hạn ở hệ điều hành, phiên bản, cấu hình, loại dữ liệu và các điểm kiểm tra đã được kiểm chứng.

## 12. Quyền riêng tư và trách nhiệm thông báo

Mất thiết bị có thể liên quan đến trách nhiệm **minh bạch, bảo vệ dữ liệu cá nhân, chia sẻ với bên xử lý và quyền của chủ thể dữ liệu**, nhưng nghĩa vụ cụ thể phụ thuộc vào pháp luật, hợp đồng và bối cảnh xử lý. Một tổ chức cần xác định trước quy trình:

- **Đánh giá ảnh hưởng:** dữ liệu loại gì, ai có thể bị ảnh hưởng, có bằng chứng đọc trái phép hay chỉ có khả năng, dữ liệu có bị mã hóa và khóa có bị lộ không?
- **Phối hợp xử lý:** chủ hệ thống, đơn vị bảo mật, bộ phận pháp chế/quyền riêng tư, quản trị thiết bị và đối tác lưu trữ/xử lý dữ liệu.
- **Thông báo khi cần:** xác định điều kiện, thời hạn, nội dung và đối tượng phải được thông báo theo quy định áp dụng; tránh khẳng định mọi lần mất máy đều bắt buộc thông báo như nhau.
- **Giảm tác động cho người dùng:** hỗ trợ thay đổi thông tin xác thực, thu hồi phiên, rà soát giao dịch, điều chỉnh thông báo và các bước tự bảo vệ phù hợp.
- **Quyền của chủ thể dữ liệu:** bảo đảm cơ chế xử lý yêu cầu hợp lệ về truy cập, chỉnh sửa, xóa hoặc quyền khác đối với các bản sao dữ liệu thuộc phạm vi quản lý.
- **Lưu giữ và xóa:** bản ghi điều tra cũng có thể chứa dữ liệu cá nhân; lưu bằng chứng tối thiểu, phân quyền và đặt thời hạn xử lý rõ ràng.

Nếu sự cố có nguy cơ cao với dữ liệu sức khỏe, tài chính, vị trí hoặc dữ liệu của nhóm dễ bị tổn thương, cần cân nhắc đánh giá tác động quyền riêng tư theo tiêu chí và quy trình áp dụng. Đánh giá không chỉ xem số lượng bản ghi mà cả **mức độ nhạy cảm và khả năng gây hại**.

## 13. Chỉ số quản trị và cách cải tiến liên tục

Có thể theo dõi các chỉ số giúp đội sản phẩm đánh giá chính sách bảo vệ thực tế:

| Chỉ số | Ý nghĩa | Hạn chế khi diễn giải |
| --- | --- | --- |
| Tỷ lệ thiết bị có khóa màn hình và cấu hình bảo mật đạt yêu cầu | Độ phủ bảo vệ nền tảng trên thiết bị thuộc phạm vi quản lý | Không đo được dữ liệu đã xuất hoặc phiên bị lộ |
| Tỷ lệ bản ghi PII được đồng bộ ngoại tuyến | Phạm vi dữ liệu có thể bị lộ khi mất máy | Phải xét mức nhạy cảm, thời hạn và số chủ thể |
| Thời gian từ khi báo mất đến thu hồi phiên | Khả năng giảm truy cập mới | Không chứng minh đã xóa dữ liệu offline |
| Tỷ lệ lệnh khóa/xóa được xác nhận thực thi | Mức thành công có thể kiểm chứng của biện pháp từ xa | Cần phân biệt chờ và đã hoàn tất |
| Tỷ lệ ứng dụng đáp ứng yêu cầu che notification/app switcher | Độ phủ kiểm soát thông tin trên màn hình | Không thay thế mã hóa và phân quyền |
| Số sự cố có dữ liệu cache vượt mục đích/thời hạn | Chỉ ra lỗi data minimization và retention | Cần đánh giá theo chức năng, không chỉ đếm sự cố |
| Số thiết bị cũ còn phiên hợp lệ | Rủi ro trong quản lý phiên và vòng đời thiết bị | Phân biệt thiết bị còn được phép hoạt động với thiết bị bỏ quên |

Chỉ thu thập các chỉ số vận hành cần thiết; không nên giám sát vị trí cá nhân hoặc hoạt động riêng tư của nhân viên quá mức chỉ để chứng minh tuân thủ. Tính minh bạch, mục đích và quyền truy cập vào telemetry cũng là một phần của Privacy by Design.

## 14. Bài tập tình huống

**Bài tập A – phân loại rủi ro:** một máy tính bảng tại quầy lễ tân bị thất lạc lúc 18:00. Máy có mã khóa nhưng ứng dụng đặt lịch đang đăng nhập, có cache 300 lịch hẹn và hiển thị tên người đặt trên thông báo. Bộ phận IT gửi lệnh xóa từ xa lúc 18:20; hệ thống chỉ hiển thị “pending”.

Hãy trả lời: (1) Có thể kết luận dữ liệu đã được xóa chưa? (2) Những nguồn dữ liệu nào cần rà soát? (3) Cần làm gì với phiên đăng nhập? (4) Làm sao giảm dữ liệu trên những thiết bị quầy tương tự trong tương lai?

**Gợi ý:** “pending” chưa chứng minh đã xóa; cần thu hồi phiên trên server, kiểm tra dữ liệu offline, thông báo và bản xuất, đối chiếu quyền đã cấp và log truy cập. Cải tiến bằng cache tối thiểu theo ca làm việc, khóa tự động, che thông báo, giới hạn số bản ghi và quyền truy cập theo nhiệm vụ.

**Bài tập B – BYOD:** nhân viên sử dụng điện thoại cá nhân để xem dữ liệu công việc qua một ứng dụng được quản lý. Điện thoại mất nhưng còn nhiều ảnh gia đình và danh bạ riêng. Công cụ quản lý cho phép **xóa vùng công việc** hoặc **xóa toàn bộ thiết bị**.

Hãy chọn biện pháp phù hợp theo chính sách, mô tả yếu tố cần xác minh trước khi thực hiện và giới hạn của giải pháp. **Gợi ý:** đánh giá khả năng xóa vùng công việc, mức rủi ro và quyền đã được thống nhất; ưu tiên biện pháp đủ để bảo vệ dữ liệu công việc với tác động cần thiết thấp nhất lên dữ liệu cá nhân, kết hợp thu hồi phiên. Không hứa đã xóa khi lệnh chưa hoàn tất.

## 15. Danh sách kiểm tra trước khi phát hành ứng dụng di động

- [ ] Có bản đồ dữ liệu được thu thập, lưu trên máy, đồng bộ, sao lưu và chia sẻ; mỗi phần có mục đích rõ ràng.
- [ ] Chỉ đồng bộ trường, bản ghi và thời gian cần thiết; dữ liệu nhạy cảm không bị cache vô thời hạn.
- [ ] Khóa màn hình và mã hóa thiết bị được đánh giá theo rủi ro; ứng dụng có bảo vệ bổ sung khi thích hợp.
- [ ] Token/bí mật dùng cơ chế lưu bảo vệ của nền tảng; không lưu vào log, mã nguồn, vùng lưu dùng chung hoặc tệp xuất.
- [ ] API kiểm tra phân quyền từ máy chủ; phiên trên thiết bị bị mất có thể được thu hồi với mục tiêu thời gian rõ ràng.
- [ ] Đã kiểm tra giới hạn thu hồi access token còn hạn, trường hợp offline và khôi phục sau mất thiết bị.
- [ ] Thông báo, ảnh ứng dụng khi đa nhiệm, clipboard, log, analytics và crash report không làm lộ thông tin vượt mục đích.
- [ ] Dữ liệu được xuất khỏi ứng dụng và bản sao lưu có chủ sở hữu, quyền truy cập, thời hạn lưu/xóa và hướng xử lý riêng.
- [ ] Có quy trình báo mất, xác minh, thu hồi quyền, đánh giá ảnh hưởng, khóa/xóa từ xa và hỗ trợ phục hồi.
- [ ] Với BYOD, phạm vi quản trị, điều kiện xóa và quyền riêng tư của chủ thiết bị được thông báo rõ.
- [ ] Có kiểm thử với thiết bị online/offline, khi khóa/mở, khi ứng dụng vào nền và các trạng thái remote wipe.
- [ ] Đã xác định trách nhiệm xử lý sự cố, quyền của chủ thể dữ liệu, thông báo và đánh giá tác động theo quy định áp dụng.

**Ghi nhớ:** khi mất điện thoại hoặc máy tính bảng, điều quan trọng không chỉ là **thiết bị có được mã hóa hay không**, mà là **dữ liệu nào đã có trên máy, ai có thể xem, phiên còn quyền gì và tổ chức có thể thu hồi quyền nhanh đến đâu**. Tối thiểu hóa dữ liệu từ đầu, bảo vệ theo nhiều lớp và một quy trình ứng phó được kiểm thử giúp hạn chế tác động lên quyền riêng tư ngay cả khi không thể lấy lại thiết bị.
