# Cấu hình loại sự kiện, lưu giữ và dữ liệu chi tiết

Sự kiện trong Keycloak giúp trả lời những câu hỏi như: ai đăng nhập thất bại, client nào gặp lỗi, tài khoản nào vừa đổi thông tin xác thực và quản trị viên nào đã sửa cấu hình phân quyền. Để các câu trả lời đáng tin cậy, cần chủ động cấu hình **thu thập sự kiện nào**, **lưu ở đâu và bao lâu**, **giữ những dữ liệu chi tiết nào**.

Bật mọi loại sự kiện và mọi dữ liệu chi tiết không tự tạo ra một hệ thống kiểm toán tốt. Nó có thể làm cơ sở dữ liệu tăng nhanh, đưa dữ liệu cá nhân vào nhiều nơi và tạo ra quá nhiều tín hiệu khó sử dụng. Ngược lại, thu thập quá ít có thể khiến đội vận hành không đủ bằng chứng điều tra một sự cố tài khoản hoặc thay đổi quyền.

Bài này trình bày cách thiết kế cấu hình sự kiện cho Keycloak dùng chung giữa nhiều ứng dụng và tenant, không phụ thuộc công nghệ lập trình của các ứng dụng đó.

## 1. Phân biệt các nguồn quan sát

### 1.1. User events và admin events

**User events** phản ánh các hoạt động trong vòng đời xác thực và tài khoản, bao gồm hoạt động từ người dùng và một số luồng do client thực hiện. Tùy phiên bản và luồng được sử dụng, chúng có thể bao gồm đăng nhập, lỗi đăng nhập, đăng xuất, đăng ký, đổi thông tin xác thực hoặc các thao tác liên quan đến token.

**Admin events** phản ánh các thao tác quản trị đi qua những đường quản trị được hỗ trợ, chẳng hạn tạo client, sửa realm, thay đổi người dùng hoặc xóa một tài nguyên. Chủ thể quản trị có thể là người vận hành hoặc một client tự động hóa có quyền quản trị.

Hai nhóm này có cấu hình và mục đích khác nhau. Không nên dùng user events để suy đoán đầy đủ lịch sử sửa cấu hình, cũng không dùng admin events để thay thế toàn bộ lịch sử xác thực.

| Nhóm | Ví dụ câu hỏi | Dữ liệu thường cần |
|---|---|---|
| User events | Tại sao người dùng không đăng nhập được? | Thời gian, realm, loại sự kiện, kết quả/lỗi, client, định danh người dùng nếu xác định được |
| User events | Client nào đang gặp lỗi luồng token? | Loại sự kiện, client, lỗi, tần suất và chi tiết phù hợp |
| Admin events | Ai đã sửa role hoặc client? | Thời gian, chủ thể quản trị, thao tác, loại tài nguyên, đường dẫn tài nguyên và lỗi nếu có |
| Admin events | Thay đổi đã gửi có nội dung gì? | Dữ liệu representation nếu được bật và có trong sự kiện |

Tên loại sự kiện và nội dung từng trường phụ thuộc vào phiên bản, tính năng và luồng cụ thể. Cần kiểm tra bằng sự kiện được tạo thật trên bản triển khai đang sử dụng.

### 1.2. Events khác log, metrics và dữ liệu truy cập proxy

- **Events** phục vụ theo dõi các hành động nghiệp vụ hoặc quản trị mà Keycloak phát sinh.
- **Log** phản ánh thêm lỗi kỹ thuật, khởi động, kết nối cơ sở dữ liệu, phụ thuộc ngoài và chẩn đoán.
- **Metrics** biểu diễn số lượng, độ trễ, tài nguyên và các chỉ số tổng hợp theo khả năng được bật.
- **Log của proxy hoặc cân bằng tải** cho thấy yêu cầu mạng ở lớp phía trước Keycloak.

Một cuộc tấn công bị proxy chặn có thể không tạo user event trong Keycloak. Một lỗi trước khi luồng xác thực xác định được tài khoản có thể không có user ID. Một lần gọi API ứng dụng bằng token đã phát hành cũng không nhất thiết quay lại Keycloak để tạo sự kiện mới.

Do đó, không mô tả sự kiện Keycloak như một bản ghi đầy đủ của mọi hành động xảy ra trong toàn hệ thống.

## 2. Hiểu các đường đi của sự kiện

Một mô hình khái niệm hữu ích:

```text
Hoạt động xác thực hoặc quản trị
                 │
                 ▼
       Keycloak phát sinh sự kiện
                 │
        ┌────────┴─────────┐
        ▼                  ▼
Lưu sự kiện nội bộ    Event listener đã cấu hình
        │                  │
        ▼                  ▼
Tra cứu quản trị      Log hoặc hệ thống tiếp nhận khác
                           │
                           ▼
                    Pipeline phân tích/SIEM
```

Các nhánh này có điều kiện hoạt động và độ tin cậy riêng. Cấu hình lưu sự kiện nội bộ và cấu hình listener không phải cùng một công tắc. Danh sách loại sự kiện được lưu nội bộ không được mặc định là bộ lọc cho mọi listener hoặc hệ thống thu thập bên ngoài.

Ví dụ, việc giảm các loại sự kiện lưu trong cơ sở dữ liệu chưa chắc giảm được lượng log ở một listener đang xuất chúng. Ngược lại, thấy sự kiện trong log không chứng minh nó có thể truy vấn trong kho sự kiện nội bộ.

Cần xác minh từng nhánh bằng thực nghiệm:

1. Hoạt động thử nghiệm có tạo sự kiện không?
2. Sự kiện có được lưu nội bộ theo chính sách không?
3. Listener nào nhận nó và xuất ra đâu?
4. Pipeline có nhận đủ, gán đúng realm và giữ đúng trường không?
5. Dữ liệu ở từng nơi được xóa theo chính sách nào?

Với listener hoặc kho sự kiện tùy chỉnh, phải đọc hợp đồng vận hành của thành phần đó: hành vi khi lỗi, retry, chống trùng, giới hạn hàng đợi và tác động đến xử lý yêu cầu. Không mặc định mọi thành phần đều cung cấp giao nhận đúng một lần hoặc không ảnh hưởng luồng đăng nhập.

## 3. Chọn loại sự kiện theo câu hỏi cần trả lời

### 3.1. Bắt đầu từ use case

Một chính sách thu thập có thể bắt đầu bằng bảng sau:

| Nhu cầu | Nhóm sự kiện cần đánh giá | Tác động cần cân nhắc |
|---|---|---|
| Phát hiện thử sai tài khoản | Đăng nhập lỗi và các trạng thái liên quan | Nhiều dữ liệu khi bị tấn công, có thể chứa tên được nhập |
| Điều tra đăng nhập bất thường | Đăng nhập thành công cùng ngữ cảnh phù hợp | Lượng lớn và liên quan dữ liệu cá nhân |
| Theo dõi vòng đời tài khoản | Đăng ký, đổi thông tin xác thực, thao tác xác minh hoặc khôi phục được hỗ trợ | Không phải mọi loại thay đổi đều có cùng tên sự kiện |
| Theo dõi client và token | Hoạt động client, đổi code, refresh theo luồng đang dùng | Có thể phát sinh rất nhiều ở client có tần suất refresh cao |
| Kiểm toán cấu hình và quyền | Admin events cho các thao tác quản trị | Cần bảo vệ dữ liệu chi tiết và quyền truy cập |
| Chẩn đoán phiên/đăng xuất | Sự kiện đăng xuất và luồng phiên liên quan | Không thay thế kiểm tra token tại ứng dụng |

Các tên như `LOGIN`, `LOGIN_ERROR` hoặc `LOGOUT` là ví dụ về loại sự kiện có thể gặp. Danh sách thực tế phải lấy từ phiên bản đang triển khai và kiểm chứng với luồng đang dùng; không sao chép một danh sách từ môi trường khác rồi coi là đầy đủ.

### 3.2. Sự kiện lỗi và sự kiện thành công bổ sung cho nhau

Chỉ lưu lỗi giúp giảm dung lượng nhưng bỏ mất ngữ cảnh quan trọng. Ví dụ, nhiều lần đăng nhập lỗi rồi một lần thành công từ một nguồn bất thường có thể đáng chú ý hơn một chuỗi lỗi đơn lẻ.

Chỉ lưu thành công lại làm mất khả năng phân tích thử sai và nguyên nhân người dùng bị gián đoạn. Một chính sách phù hợp thường giữ đủ hai phía cho các luồng quan trọng, rồi kiểm soát dung lượng bằng thời hạn lưu, cách phân tầng và lựa chọn dữ liệu.

Không tự động coi một mã lỗi là bằng chứng tài khoản bị tấn công. Người dùng nhập sai, client cấu hình sai và thay đổi ở IdP ngoài có thể tạo ra các dấu hiệu tương tự. Cần kết hợp sự kiện với ngữ cảnh và dữ liệu khác.

### 3.3. Lưu ý với luồng máy đến máy

Các client tự động có thể tạo sự kiện khác với luồng người dùng trên trình duyệt. Nếu chỉ chạy thử một tài khoản người dùng, chính sách thu thập có thể bỏ sót toàn bộ lỗi ở dịch vụ tự động.

Hãy tạo hoạt động đại diện cho từng kiểu client đang dùng: lấy token bằng phương thức được cho phép, lỗi xác thực client và refresh nếu có. Ghi lại loại sự kiện quan sát được thay vì suy đoán mọi hoạt động đều mang loại đăng nhập thông thường.

## 4. Cấu hình lưu user events

Tên và vị trí điều khiển trong giao diện quản trị có thể thay đổi theo phiên bản. Về mặt quy trình, cần thực hiện và kiểm tra các quyết định sau cho từng realm:

1. Bật hay tắt việc lưu user events nội bộ.
2. Chọn các loại sự kiện cần lưu.
3. Đặt thời hạn lưu nếu cơ chế lưu hỗ trợ và chính sách yêu cầu.
4. Cấu hình các event listener cần thiết.
5. Lưu thay đổi, đọc lại cấu hình và tạo sự kiện thử nghiệm.

Khi dùng giao diện quản trị hoặc Admin REST API, tài khoản thực hiện cần đủ quyền cho phạm vi được giao. Không cấp quyền quản trị toàn nền tảng chỉ để một công cụ đọc sự kiện của một realm nếu có thể phân quyền phù hợp hơn.

### 4.1. Không suy ra trạng thái từ một công tắc

Một số nguyên nhân khiến không thấy sự kiện:

- Lưu nội bộ chưa bật.
- Loại sự kiện thử nghiệm không nằm trong danh sách được lưu.
- Đang xem sai realm, bộ lọc thời gian hoặc bộ lọc client/người dùng.
- Thời hạn lưu ngắn hơn khoảng thời gian đang truy vấn.
- Hoạt động chưa đi đến nơi phát sinh sự kiện mong đợi.
- Kho sự kiện hoặc phần mở rộng có lỗi.
- Tài khoản truy vấn không có quyền phù hợp.

Kiểm tra lần lượt các điều kiện này trước khi mở rộng thu thập toàn bộ dữ liệu. Tăng mức chi tiết không giải quyết được việc đang truy vấn sai realm.

### 4.2. Ghi nhận phạm vi của bộ lọc

Tài liệu cấu hình nội bộ nên nêu rõ:

```text
Danh sách loại sự kiện A:
  áp dụng cho lưu user events nội bộ của realm X.

Listener B:
  có bộ lọc và định tuyến riêng được kiểm tra tại pipeline B.

Admin events:
  dùng cấu hình quản trị riêng, không suy ra từ danh sách A.
```

Mô tả này giúp tránh tình trạng người vận hành tắt một loại sự kiện trong kho nội bộ rồi tưởng nó đã biến mất khỏi log hoặc SIEM.

## 5. Cấu hình admin events và representation

### 5.1. Bản ghi quản trị cần đủ ngữ cảnh

Một admin event thường giúp xác định thao tác, tài nguyên, thời gian và ngữ cảnh của chủ thể quản trị. Ví dụ, sự kiện có thể cho biết có thao tác cập nhật trên một client hoặc người dùng trong realm.

Tuy nhiên, một bản ghi thao tác không nhất thiết là một bản diff đầy đủ giữa trạng thái trước và sau. Để biết chính xác cấu hình đã thay đổi như thế nào, có thể cần kết hợp:

- Representation được ghi lại nếu được bật và có sẵn.
- Phiên bản cấu hình được quản lý bên ngoài.
- Hồ sơ thay đổi đã duyệt.
- Kiểm tra trạng thái hiện tại và dữ liệu kiểm toán liên quan.

Không diễn giải “có một admin event” thành “đã có ảnh đầy đủ trước và sau của tài nguyên”.

### 5.2. Ý nghĩa và rủi ro của Include Representation

Tùy phiên bản, giao diện có tùy chọn tương tự **Include Representation** để kèm biểu diễn dữ liệu liên quan đến thao tác quản trị. Đây có thể là nguồn bằng chứng hữu ích, nhưng cũng mở rộng phạm vi dữ liệu nhạy cảm được lưu.

Representation có thể chứa hồ sơ người dùng, thuộc tính nội bộ, chi tiết cấu hình client hoặc các dữ liệu khác tùy thao tác. Một số giá trị có thể được che, bỏ qua hoặc không tồn tại trong sự kiện; không được coi đó là một bảo đảm chung rằng mọi bí mật luôn được loại bỏ.

Trước khi bật trong production:

1. Tạo các thao tác đại diện trên môi trường thử nghiệm bằng dữ liệu giả.
2. Xem chính xác trường nào xuất hiện ở kho nội bộ và từng đích xuất.
3. Đánh giá thông tin cá nhân, thuộc tính nhạy cảm và dữ liệu cấu hình.
4. Xác định quyền đọc, thời hạn lưu và nơi cần loại bỏ hoặc che dữ liệu.
5. Chấp nhận quyết định dựa trên nhu cầu kiểm toán cụ thể.

Không nhập secret thật vào một ca kiểm thử chỉ để xem nó có bị ghi ra không. Dùng giá trị giả có dấu nhận diện và kiểm tra trong môi trường được kiểm soát.

### 5.3. Thu thập thêm trong khoảng điều tra

Nếu cần bật dữ liệu chi tiết tạm thời, ghi rõ realm, thời gian bắt đầu/kết thúc, người chịu trách nhiệm và đích lưu. Sau khi hết thời hạn, xác nhận cấu hình đã được trả về và dữ liệu đã thu thập được quản lý theo chính sách.

Nếu công tắc áp dụng rộng cho admin events của realm, không mô tả nó như một bộ lọc chi tiết theo từng trường. Khi sản phẩm không cung cấp mức lọc mong muốn, cần đánh giá cách giảm dữ liệu ở nguồn, đích xuất hoặc lớp quản lý phù hợp, đồng thời thừa nhận dữ liệu đã từng tồn tại ở bước nào.

## 6. Thiết kế thời hạn lưu

### 6.1. Chọn thời hạn từ nhu cầu điều tra và trách nhiệm dữ liệu

Thời hạn lưu cần cân bằng:

- Khoảng thời gian thường phát hiện sự cố.
- Nhu cầu hỗ trợ người dùng và đối chiếu thay đổi.
- Yêu cầu kiểm toán hoặc hợp đồng áp dụng.
- Mức nhạy cảm của dữ liệu.
- Dung lượng, chi phí và tác động lên cơ sở dữ liệu.
- Khả năng xóa dữ liệu và chính sách bảo vệ thông tin cá nhân.

Không lấy một con số phổ biến trên Internet làm chính sách mặc định cho mọi realm. Realm thử nghiệm, realm khách hàng và realm quản trị có thể có nhu cầu khác nhau.

Một mô hình minh họa:

| Tầng | Mục đích | Thời hạn ví dụ |
|---|---|---:|
| Kho sự kiện nội bộ | Tra cứu vận hành gần thời điểm xảy ra | 14 ngày |
| Hệ thống phân tích tập trung | Tìm kiếm và tương quan sự cố | 90 ngày |
| Kho lưu trữ được bảo vệ | Phục vụ nhu cầu kiểm toán đã xác định | Theo chính sách tổ chức |

Đây là ví dụ thiết kế, không phải giá trị mặc định hay yêu cầu bắt buộc của Keycloak.

### 6.2. Kiểm tra đơn vị và phạm vi của expiration

Nếu một trường cấu hình nhận số giây, 14 ngày tương ứng:

```text
14 × 24 × 60 × 60 = 1.209.600 giây
```

Không nhập giá trị ngày vào trường nhận giây. Cũng không suy đoán ý nghĩa của giá trị rỗng hoặc `0`: phải xác nhận theo phiên bản và cơ chế lưu đang dùng trước khi áp dụng.

Cần kiểm tra chính sách expiration thực tế áp dụng thế nào với user events và admin events, đặc biệt nếu đang dùng kho sự kiện tùy chỉnh. Không mặc định một trường thời hạn sẽ tự động điều khiển mọi nhóm sự kiện và mọi đích lưu bên ngoài.

### 6.3. Hết hạn logic khác xóa tức thì

Cơ chế dọn dữ liệu có thể chạy theo chu kỳ và phụ thuộc triển khai. Một mốc expiration không nhất thiết có nghĩa mọi bản ghi quá hạn bị xóa ngay đúng giây đó.

Trong môi trường thử nghiệm, hãy kiểm tra:

- Sự kiện còn truy vấn được trước khi hết hạn.
- Sau thời hạn và một khoảng dọn dẹp hợp lý theo cơ chế vận hành, bản ghi được xử lý đúng chính sách.
- Việc dọn dẹp không gây tải bất thường hoặc lỗi kéo dài.
- Đích log/SIEM/kho lưu trữ có chính sách riêng đang hoạt động.

Nếu cần bảo đảm xóa trong một khoảng thời gian cụ thể, phải đo và vận hành quy trình đáp ứng khoảng đó; không chỉ dựa vào nhãn trong giao diện.

### 6.4. Sao lưu và bản xuất cũng nằm trong vòng đời dữ liệu

Xóa sự kiện ở kho đang chạy không tự xóa nó khỏi bản sao cơ sở dữ liệu, log đã chuyển đi, tệp xuất hoặc báo cáo điều tra. Chính sách lưu giữ phải mô tả các bản sao này.

Khi khôi phục cơ sở dữ liệu, các sự kiện cũ có thể xuất hiện trở lại tùy nội dung bản sao. Quy trình phục hồi cần áp dụng lại chính sách lưu và quyền truy cập, đồng thời tránh diễn giải dữ liệu lịch sử vừa phục hồi là hoạt động mới vừa xảy ra.

## 7. Ước lượng dung lượng trước khi bật rộng

Một ước lượng đơn giản cho kho sự kiện:

```text
Dung lượng thô ≈ số sự kiện mỗi ngày
                × số byte trung bình mỗi sự kiện
                × số ngày lưu
```

Ví dụ, 500.000 sự kiện/ngày, trung bình 800 byte và lưu 14 ngày:

```text
500.000 × 800 × 14 = 5.600.000.000 byte dữ liệu thô
```

Con số này chưa bao gồm chỉ mục, overhead cơ sở dữ liệu, replication, nhật ký giao dịch và sao lưu. Representation có thể làm kích thước thay đổi đáng kể theo loại tài nguyên.

Cần đo phân bố thực tế theo loại sự kiện và realm. Một lượng nhỏ admin event có representation lớn có thể chiếm dung lượng đáng kể. Một đợt tấn công đăng nhập có thể làm tốc độ phát sinh user events tăng mạnh so với ngày bình thường.

Theo dõi tối thiểu tốc độ tăng dữ liệu, dung lượng trống, độ trễ ghi/truy vấn, tác vụ dọn dẹp và độ trễ pipeline. Không dùng lấy mẫu ngẫu nhiên cho bằng chứng kiểm toán bắt buộc rồi vẫn tuyên bố đã có lịch sử đầy đủ.

## 8. Dữ liệu chi tiết: hữu ích đến đâu và nhạy cảm đến đâu?

### 8.1. Một số trường cần diễn giải thận trọng

| Trường/ngữ cảnh | Giá trị sử dụng | Giới hạn hoặc rủi ro |
|---|---|---|
| Thời gian | Dựng trình tự hoạt động | Cần đồng bộ đồng hồ và cách hiển thị múi giờ rõ ràng |
| Realm | Phân vùng điều tra và tenant | Tên hiển thị có thể đổi; cần định danh nhất quán trong pipeline |
| User ID | Gắn hoạt động với tài khoản | Có thể thiếu khi xác thực chưa xác định được người dùng |
| Client ID | Phân tích ứng dụng bị ảnh hưởng | Không luôn đồng nghĩa một người dùng hoặc một host cụ thể |
| Địa chỉ IP | Nhận diện nguồn và mẫu truy cập | Có thể qua proxy/NAT, liên quan dữ liệu cá nhân và cấu hình header tin cậy |
| Error/details | Chẩn đoán nguyên nhân | Có thể chứa dữ liệu đầu vào hoặc giá trị cần giới hạn truy cập |
| Resource path | Xác định tài nguyên quản trị | Có thể lộ định danh nội bộ và quan hệ tài nguyên |
| Representation | Hiểu dữ liệu liên quan thao tác quản trị | Không phải diff đầy đủ; có thể chứa thông tin nhạy cảm |

Địa chỉ IP không phải bằng chứng định danh một người. Nếu Keycloak ở sau proxy, cần cấu hình và kiểm tra cách nhận địa chỉ nguồn từ các proxy được tin cậy; chấp nhận header tùy tiện từ Internet có thể làm dữ liệu điều tra sai.

### 8.2. Tối thiểu hóa dữ liệu ở từng đích

Không phải mọi đội cần cùng mức chi tiết. Một bảng điều khiển vận hành có thể chỉ cần số lỗi theo realm/client; đội điều tra được phân quyền mới cần tra cứu bản ghi chi tiết.

Các biện pháp phù hợp có thể gồm:

- Chỉ phát hành các trường thực sự cần vào từng pipeline.
- Che hoặc thay định danh bằng giá trị phù hợp với mục đích phân tích.
- Hạn chế lưu raw payload trong hệ thống quản lý lỗi.
- Mã hóa dữ liệu truyền và lưu theo mô hình của hệ thống tiếp nhận.
- Áp dụng quyền đọc, xuất và xóa riêng biệt khi cần.
- Ghi nhận việc truy cập vào dữ liệu kiểm toán nhạy cảm.

Định danh đã băm hoặc thay thế vẫn có thể liên kết được về một người tùy cách thực hiện và dữ liệu bổ sung. Không gọi dữ liệu đó là hoàn toàn vô danh chỉ vì không còn email dạng rõ.

### 8.3. Tránh bí mật trong log và bằng chứng

Không đưa mật khẩu, OTP, access token, refresh token, client secret, khóa riêng hoặc liên kết hành động còn hiệu lực vào log chủ đích. Ngoài cấu hình Keycloak, kiểm tra cả proxy, collector và công cụ hỗ trợ để tránh chúng ghi lại request/response nhạy cảm.

Khi cần lưu bằng chứng, dùng bản trích đã che dữ liệu và tham chiếu tới bản gốc trong kho có quyền truy cập phù hợp. Che dữ liệu ở giao diện báo cáo không xóa giá trị đã lưu tại nguồn.

## 9. Ví dụ chính sách sự kiện cho một realm

Mẫu sau là tài liệu chính sách do tổ chức tự định nghĩa, không phải tệp cấu hình có thể nhập trực tiếp vào Keycloak:

```yaml
event_policy:
  realm_reference: workforce
  owner: identity-operations
  user_events:
    internal_storage: enabled
    selection_basis:
      - login-success-and-failure
      - credential-lifecycle
      - critical-client-token-operations
    retention_days: 14
  admin_events:
    internal_storage: enabled
    representation: disabled-by-default
    temporary_detail_requires:
      - defined-purpose
      - named-owner
      - end-time
      - sensitive-data-review
  external_pipeline:
    destination_reference: approved-security-pipeline
    filtering_policy_reference: iam-events-filter-policy
    retention_policy_reference: security-retention-policy
  access:
    detailed_readers: approved-investigators
    aggregate_readers: service-operations
  verification:
    - generate-representative-events
    - confirm-internal-and-external-delivery
    - inspect-sensitive-fields-with-synthetic-data
    - verify-expiration-and-cleanup
```

Để triển khai chính sách này, cần ánh xạ các nhóm khái niệm sang tên sự kiện và trường cấu hình thực tế của phiên bản Keycloak. Giữ chính sách và bằng chứng triển khai có thể đối chiếu được, tránh tình trạng tài liệu ghi 14 ngày nhưng cấu hình hiệu lực lại khác.

## 10. Quy trình kiểm chứng sau cấu hình

### Bước 1: đọc lại cấu hình hiệu lực

Kiểm tra đúng realm, trạng thái lưu user/admin events, danh sách loại được lưu, thời hạn và listener. Nếu dùng tự động hóa, xác minh kết quả đọc lại thay vì chỉ dựa vào mã thành công của thao tác cập nhật.

### Bước 2: tạo sự kiện tổng hợp đại diện

Trong môi trường phù hợp, tạo:

- Đăng nhập thành công và thất bại bằng tài khoản kiểm thử.
- Một thao tác vòng đời thông tin xác thực được chọn.
- Một hoạt động hợp lệ và một lỗi của client đại diện.
- Một thay đổi quản trị trên tài nguyên thử nghiệm.
- Một thay đổi có representation bằng dữ liệu giả nếu cần kiểm tra tùy chọn này.

Không tạo thay đổi quyền nguy hiểm hoặc thử sai hàng loạt vào tài khoản production chỉ để kiểm tra pipeline.

### Bước 3: đối chiếu từng đích

Ghi thời gian và định danh kiểm thử, rồi tìm sự kiện trong kho nội bộ, log và đích tập trung theo phạm vi đã cấu hình. Xác minh đúng realm, client, loại, lỗi và các trường quan trọng.

Một hành động có thể phát sinh nhiều sự kiện, và một pipeline có thể giao nhận trùng. Không mặc định “một thao tác bằng một bản ghi” khi thiết kế đối soát. Hãy xác định tập sự kiện kỳ vọng cho từng kịch bản và cách nhận diện trùng phù hợp.

### Bước 4: kiểm tra dữ liệu không mong muốn

Tìm các dấu nhận diện dữ liệu giả trong representation và details. Kiểm tra cả tài liệu log đã được collector xử lý, vì trường có thể được đổi tên, nhân bản hoặc đẩy sang một đích phụ.

### Bước 5: thử thời hạn lưu và quyền truy cập

Kiểm tra expiration trong môi trường thử nghiệm với thời hạn phù hợp, rồi trả về cấu hình chuẩn. Dùng tài khoản có quyền hạn chế để chứng minh người ngoài phạm vi không đọc hoặc xuất được dữ liệu chi tiết.

### Bước 6: kiểm tra trạng thái lỗi

Theo cách có kiểm soát, kiểm tra mất đích tiếp nhận hoặc lỗi collector để biết cảnh báo xuất hiện ở đâu, có mất dữ liệu hay không, có retry/trùng lặp hay không và có ảnh hưởng đến xử lý yêu cầu không. Ghi rõ giới hạn thay vì mặc định pipeline luôn đủ dữ liệu.

## 11. Quản lý nhiều realm và tenant

Cấu hình sự kiện cần được quản lý theo từng realm có liên quan; không giả định thiết lập ở một realm tự áp dụng cho toàn bộ các realm khác. Khi tạo realm mới, đưa chính sách sự kiện vào bước chuẩn bị và kiểm tra trước khi phục vụ.

Trong pipeline tập trung:

- Giữ định danh realm và môi trường đủ để tránh trộn dữ liệu.
- Không để người quản trị tenant xem sự kiện của tenant khác ngoài quyền được giao.
- Theo dõi realm chưa có dữ liệu như một trạng thái cần giải thích, không mặc định là không có hoạt động.
- Kiểm tra sai lệch giữa cấu hình chuẩn và cấu hình thực tế.
- Theo dõi việc thay đổi cấu hình ghi sự kiện bằng nguồn kiểm toán phù hợp.

Dữ liệu kiểm toán lưu cùng môi trường mà người quản trị có thể kiểm soát hoàn toàn có giới hạn về tính độc lập. Với yêu cầu điều tra cao, cần đánh giá một đích lưu được bảo vệ và phân quyền độc lập, cùng bằng chứng về trạng thái pipeline. Không tuyên bố log không thể sửa chỉ vì nó nằm ở hệ thống khác.

## 12. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách kiểm tra và sửa |
|---|---|---|
| Chỉ bật listener rồi tưởng đã lưu nội bộ | Không tra cứu được qua kho sự kiện | Kiểm tra riêng trạng thái lưu và từng đích |
| Dùng danh sách lưu nội bộ như bộ lọc chung | Log/SIEM vẫn nhận dữ liệu ngoài dự kiến | Xác minh phạm vi từng bộ lọc |
| Không lưu đủ loại sự kiện của luồng thực tế | Mất bằng chứng với client hoặc MFA quan trọng | Tạo ca thử cho từng luồng đại diện |
| Bật representation không đánh giá nội dung | Dữ liệu cá nhân hoặc cấu hình nhạy cảm bị phát tán | Kiểm tra bằng dữ liệu giả, giảm phạm vi và quyền đọc |
| Nhập sai đơn vị expiration | Lưu quá ngắn hoặc quá dài | Xác nhận đơn vị và đọc lại cấu hình |
| Chỉ đặt thời hạn ở Keycloak | Bản sao bên ngoài tồn tại lâu hơn dự kiến | Lập vòng đời cho mọi đích và bản sao |
| Không kiểm tra dọn dẹp | Dữ liệu tăng liên tục hoặc còn quá hạn | Đo hành vi xóa và giám sát tác vụ |
| Địa chỉ nguồn phụ thuộc header không tin cậy | Kết luận điều tra sai | Kiểm tra chuỗi proxy và nguồn header được chấp nhận |
| Xóa dữ liệu khi đang có sự cố mà không theo quy trình | Mất bằng chứng cần thiết | Phối hợp bảo toàn, lưu giữ và quyền truy cập theo quy trình điều tra |

Một cấu hình sự kiện tốt phải có thể giải thích bằng mục đích và chứng minh bằng dữ liệu thật được tạo có kiểm soát. Khi loại sự kiện, thời hạn lưu và mức chi tiết được quản lý cùng nhau, Keycloak cung cấp tín hiệu hữu ích cho vận hành và điều tra mà không biến kho sự kiện thành nơi lưu dữ liệu nhạy cảm không có giới hạn.