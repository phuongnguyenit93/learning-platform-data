# Dữ liệu định danh trực tiếp

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **dữ liệu định danh trực tiếp** là gì và vì sao việc nhận diện phụ thuộc vào ngữ cảnh xử lý.
2. Phân biệt dữ liệu định danh trực tiếp với dữ liệu định danh gián tiếp, dữ liệu bút danh hóa và dữ liệu đã ẩn danh một cách phù hợp.
3. Nhận diện các trường thông tin có thể xác định một cá nhân trong biểu mẫu, cơ sở dữ liệu, API, log, báo cáo và hệ thống của đối tác.
4. Áp dụng nguyên tắc giới hạn mục đích, tối thiểu hóa thu thập, minh bạch, quản lý chia sẻ, lưu giữ, xóa và thực hiện quyền của chủ thể dữ liệu.
5. Đề xuất các biện pháp **Privacy by Design** và bảo vệ kỹ thuật đối với dữ liệu có khả năng nhận diện trực tiếp.

> **Thông điệp chính:** Dữ liệu định danh trực tiếp là thông tin cho phép nhận ra hoặc xác định một người cụ thể mà không cần, hoặc chỉ cần rất ít, thông tin bổ trợ trong bối cảnh sử dụng. Vì có thể liên kết hành vi, hồ sơ và giao dịch với một con người, loại dữ liệu này phải được xử lý đúng mục đích, với phạm vi và thời gian cần thiết, cùng biện pháp bảo vệ phù hợp.

## 2. Dữ liệu định danh trực tiếp là gì?

### 2.1. Khái niệm thực hành

**Dữ liệu định danh trực tiếp (direct identifier)** là dữ liệu có thể trực tiếp xác định, chỉ ra hoặc liên hệ đến một cá nhân cụ thể trong một ngữ cảnh xác định. Thông tin đó có thể là một số định danh do cơ quan hoặc tổ chức cấp, một thông tin liên hệ gắn với cá nhân hoặc một đặc điểm giúp nhận diện người đó.

Ví dụ, trong hệ thống quản lý khách hàng, số định danh cá nhân có thể chỉ đến một người cụ thể. Trong hệ thống đăng nhập, địa chỉ email đã xác minh và được liên kết với đúng một tài khoản có thể cho phép nhân viên có quyền xác định chủ tài khoản thông qua hồ sơ. Trong một danh sách thành viên nhỏ, họ tên đầy đủ kèm ngữ cảnh cũng có thể đủ để nhận ra một người.

Khái niệm **“trực tiếp” cần được đánh giá trong bối cảnh**. Không nên áp dụng một danh sách cứng cho mọi tổ chức, quốc gia hoặc bộ dữ liệu:

- Họ tên có thể đủ để xác định một người trong danh sách lớp gồm 20 học viên, nhưng không phân biệt chắc chắn hai người cùng tên trong một thành phố.
- Một mã khách hàng có thể không có ý nghĩa đối với người ngoài, nhưng lại trực tiếp gọi ra hồ sơ cá nhân đối với nhân viên có quyền truy cập hệ thống tra cứu.
- Một địa chỉ email có thể là địa chỉ cá nhân, địa chỉ dùng chung cho gia đình hoặc hộp thư chung của doanh nghiệp. Cần xem nó thực tế liên kết với cá nhân nào và có thể nhận diện bằng cách nào.
- Một hình ảnh rõ mặt có thể đủ nhận ra người trong hoàn cảnh cụ thể; hình ảnh quay từ phía sau hoặc ở độ phân giải thấp có thể không đủ nếu đứng riêng lẻ.

**Đừng đánh đồng “định danh trực tiếp” với “định danh duy nhất trong mọi tình huống”.** Khả năng nhận ra một người có thể dựa vào thông tin, quyền tra cứu và những dữ liệu sẵn có đối với người xử lý.

### 2.2. Dữ liệu định danh trực tiếp thuộc phạm vi bảo vệ quyền riêng tư như thế nào?

Dữ liệu định danh trực tiếp thường là một dạng **dữ liệu cá nhân**, vì có thể gắn hoạt động xử lý với cá nhân xác định hoặc có thể xác định. Nhưng không phải mọi dữ liệu cá nhân đều là định danh trực tiếp: lịch sử tìm kiếm, vị trí, hành vi truy cập hoặc tổ hợp các thuộc tính có thể chỉ nhận diện người khi được kết hợp với dữ liệu khác.

Trong phạm vi bảo vệ quyền riêng tư (privacy), vấn đề không chỉ là giữ bí mật tên hoặc số định danh. Tổ chức cần xem xét **vì sao có dữ liệu đó, dùng để làm gì, ai được xem, có gửi sang hệ thống khác không, lưu trong bao lâu và người có dữ liệu có thể thực hiện các quyền liên quan thế nào**. Đây là các quyết định cần được đưa vào thiết kế sản phẩm và quy trình ngay từ đầu.

## 3. Nhận diện các nhóm dữ liệu định danh trực tiếp

| Nhóm | Ví dụ | Điều cần lưu ý |
| --- | --- | --- |
| **Định danh do cơ quan có thẩm quyền cấp** | Số căn cước, hộ chiếu, số giấy phép lái xe | Thường có giá trị liên kết hồ sơ cao; không nên thu thập bản chụp hoặc số đầy đủ chỉ vì thuận tiện |
| **Thông tin liên hệ gắn với một người** | Email cá nhân, số điện thoại cá nhân | Có thể là công cụ tìm kiếm hồ sơ, liên hệ hoặc đăng nhập; khả năng nhận diện phụ thuộc vào việc sử dụng và liên kết thực tế |
| **Thông tin nhận diện bằng tên** | Họ tên, tên đầy đủ đi cùng tổ chức/chức danh | Tên không luôn duy nhất; kết hợp bối cảnh thường làm tăng khả năng xác định |
| **Định danh khách hàng/người dùng** | Mã thành viên, mã bệnh nhân, mã nhân viên, `user_id` có thể tra cứu | Có thể trực tiếp nhận diện trong hệ thống có bảng liên kết dù người ngoài không hiểu mã |
| **Đặc điểm nhận diện trực quan/âm thanh** | Ảnh chân dung rõ mặt, giọng nói có thể nhận ra người | Phụ thuộc chất lượng, ngữ cảnh và khả năng đối chiếu; thông tin sinh trắc học dùng để nhận dạng có thể cần bảo vệ đặc biệt |
| **Thông tin giao dịch đã gắn rõ người nhận/chủ sở hữu** | Mã hồ sơ đặt khám tra trực tiếp ra họ tên, hóa đơn có tên và số liên hệ | Một mã đơn hàng không phải lúc nào cũng tự định danh, nhưng người có quyền tra cứu có thể xác định chủ hồ sơ |

**Một số trường hợp cần đánh giá kỹ trước khi gắn nhãn “trực tiếp”:** địa chỉ nhà, biển số xe, địa chỉ IP, cookie, mã thiết bị, vị trí GPS, ngày sinh, nghề nghiệp, tổ hợp tuổi–giới–khu vực. Chúng có thể là dữ liệu cá nhân và có thể nhận diện trực tiếp hoặc gián tiếp tùy bối cảnh; không nên mặc định rằng tất cả luôn định danh trực tiếp, cũng không nên mặc định rằng chúng vô hại.

### 3.1. Ví dụ theo khả năng nhận diện

| Giá trị dữ liệu | Đánh giá theo bối cảnh | Cách xử lý phù hợp |
| --- | --- | --- |
| Số căn cước của một cá nhân | Thông thường là định danh trực tiếp, có độ liên kết cao | Chỉ thu khi có nhu cầu và căn cứ phù hợp; hạn chế lưu bản đầy đủ và quyền truy cập |
| `nguyen.a@example.test` gắn với một tài khoản xác minh danh tính | Có thể là định danh trực tiếp trong hệ thống tài khoản | Kiểm soát sử dụng làm khóa tra cứu, tránh lộ qua thông báo lỗi, log và URL |
| “Nguyễn Văn A” trong cơ sở dữ liệu hàng triệu khách hàng | Có thể chưa đủ để xác định một người duy nhất | Vẫn bảo vệ như dữ liệu cá nhân; tránh suy đoán định danh chỉ từ tên |
| `customer_8492` có bảng ánh xạ nội bộ ra chủ tài khoản | Có khả năng nhận diện trực tiếp đối với người/hệ thống được phép tra cứu | Bảo vệ bảng ánh xạ, phân quyền và hạn chế lan truyền mã sang hệ thống khác |
| “Tuổi 31, ở quận X” | Thường không trực tiếp xác định người khi đứng riêng | Đánh giá khả năng kết hợp với dữ liệu khác; giảm chi tiết nếu chỉ cần báo cáo thống kê |
| Mã ngẫu nhiên không có bảng liên kết và không thể truy ngược hợp lý | Có thể giảm mạnh khả năng nhận diện | Cần đánh giá khả năng tái nhận diện, liên kết qua lịch sử sự kiện và dữ liệu phụ trợ trước khi coi là ẩn danh |

### 3.2. Dữ liệu định danh trực tiếp có đồng nghĩa với dữ liệu nhạy cảm không?

**Không.** “Định danh trực tiếp” mô tả **khả năng xác định ai là người có dữ liệu**; “nhạy cảm” mô tả **tính chất dữ liệu và mức độ tác động khi bị xử lý sai**. Hai thuộc tính này có thể giao nhau nhưng không trùng nhau.

Chẳng hạn, email cá nhân thường có thể nhận diện người nhưng không phải lúc nào cũng được phân loại là dữ liệu nhạy cảm theo mọi hệ thống pháp luật. Ngược lại, tình trạng sức khỏe hoặc niềm tin tôn giáo có thể đặc biệt nhạy cảm dù ghi dưới một mã hồ sơ chưa hiển thị tên. Số định danh chính thức và dữ liệu sinh trắc học dùng để nhận dạng có thể chịu yêu cầu nghiêm ngặt riêng tùy pháp luật áp dụng.

Khi đánh giá một trường dữ liệu, nên xem xét riêng hai câu hỏi: **(1) có thể xác định người không? (2) nếu dữ liệu bị tiết lộ, dùng sai mục đích hoặc kết hợp với thông tin khác thì ảnh hưởng đến họ lớn đến đâu?**

## 4. Phân biệt với định danh gián tiếp, bút danh hóa và ẩn danh hóa

### 4.1. Định danh trực tiếp và định danh gián tiếp

**Định danh gián tiếp** xảy ra khi thông tin không đủ để chỉ ra một người nếu đứng riêng, nhưng có thể xác định người đó thông qua việc kết hợp với các nguồn hoặc thuộc tính khác. Ví dụ: một chuỗi lượt truy cập, lịch sử di chuyển thường xuyên vào ban đêm và thời gian làm việc có thể dần làm lộ một người cụ thể ngay cả khi không lưu họ tên.

| Tiêu chí | Định danh trực tiếp | Định danh gián tiếp |
| --- | --- | --- |
| Cách nhận diện | Dữ liệu hoặc phép tra cứu đơn giản trong bối cảnh liên quan chỉ ra cá nhân | Cần liên kết, suy luận hoặc kết hợp nguồn dữ liệu khác |
| Ví dụ điển hình | Số giấy tờ định danh; email gắn một tài khoản đã xác minh | Tổ hợp hành vi, khu vực sinh sống, lịch trình, thiết bị và thời gian |
| Rủi ro | Dễ gắn hành động/hồ sơ với người, dễ tra cứu và nối dữ liệu | Có thể tái nhận diện từ dữ liệu tưởng như không định danh |
| Kiểm soát ưu tiên | Giảm số trường định danh, giảm người có quyền, tách bảng ánh xạ | Giảm độ chi tiết, giới hạn khả năng nối dữ liệu, đánh giá tái nhận diện |

**Một định danh có thể thay đổi cách phân loại khi ngữ cảnh thay đổi.** Ví dụ mã thiết bị ban đầu chỉ là chuỗi kỹ thuật; nếu hệ thống có bảng `device_id → user_id → số điện thoại`, mã đó có thể dễ dàng xác định chủ tài khoản đối với người có quyền tra cứu.

### 4.2. Bút danh hóa (pseudonymization)

Bút danh hóa là việc thay thông tin nhận diện trực tiếp bằng một mã hoặc tên thay thế, trong khi thông tin bổ trợ để liên kết lại được giữ tách biệt với biện pháp bảo vệ phù hợp.

Ví dụ, nhóm nghiên cứu nhận dữ liệu `participant_id = "P-2048"` và chỉ bộ phận được ủy quyền mới truy cập bảng ánh xạ từ `P-2048` sang danh tính. Cách thiết kế này giảm số người nhìn thấy định danh trực tiếp, nhưng dữ liệu vẫn có thể liên hệ trở lại với người. Vì vậy, **bút danh hóa thường không loại dữ liệu khỏi phạm vi bảo vệ dữ liệu cá nhân**.

Một `user_id` hoặc UUID thay email cũng **không tự động** là bút danh hóa an toàn nếu mọi hệ thống đều biết cách tra UUID ra danh tính, hoặc UUID được sử dụng ổn định ở nhiều ngữ cảnh khiến việc nối hành vi rất dễ dàng.

### 4.3. Ẩn danh hóa (anonymization)

Ẩn danh hóa hướng đến việc làm cho cá nhân không còn có thể được xác định bằng những phương tiện có khả năng được sử dụng một cách hợp lý trong bối cảnh liên quan. Để đánh giá, phải xem xét dữ liệu phụ trợ, khả năng liên kết và tái nhận diện, không chỉ việc xóa cột `name`.

**Ví dụ:** Báo cáo “2.420 lượt đăng ký trong tháng” không kèm định danh hoặc dữ liệu mức bản ghi có thể phù hợp với mục đích thống kê mà ít rủi ro hơn. Tuy nhiên, bảng “số người đăng ký theo từng phút, từng địa điểm rất nhỏ” có thể làm lộ cá nhân khi mỗi ô chỉ chứa một người. Dữ liệu tổng hợp vẫn cần đánh giá mức độ chi tiết.

### 4.4. Mã hóa, băm và che hiển thị giải quyết vấn đề nào?

| Biện pháp | Có tác dụng gì? | Không nên hiểu nhầm |
| --- | --- | --- |
| **Mã hóa** | Hạn chế người không có khóa đọc dữ liệu khi truyền/lưu | Dữ liệu không mất tính cá nhân nếu vẫn giải mã, sử dụng hoặc liên kết được |
| **Băm (hash)** | Biến giá trị thành dấu vết để đối chiếu hoặc lưu mật khẩu theo kỹ thuật phù hợp | Băm email/số điện thoại theo cách xác định có thể bị đoán hoặc đối chiếu từ danh sách phổ biến; không mặc nhiên là ẩn danh |
| **Che hiển thị (masking)** | Giảm thông tin lộ trên màn hình, báo cáo, phiếu in | Dữ liệu gốc vẫn tồn tại ở phía sau; người có quyền khác hoặc log có thể vẫn thấy đầy đủ |
| **Token hóa** | Thay định danh bằng token và quản lý bảng ánh xạ tại nơi riêng | Nếu có thể tra token ra người thì vẫn tồn tại khả năng nhận diện và cần kiểm soát |
| **Xóa dữ liệu không cần thiết** | Loại bỏ nguồn phát sinh rủi ro về nhận diện và mục đích xử lý | Cần xem xét bản sao lưu, log, kho phân tích và hệ thống bên nhận |

## 5. Vì sao dữ liệu định danh trực tiếp cần được quan tâm đặc biệt?

Một định danh trực tiếp có thể trở thành **điểm nối** giữa nhiều tập thông tin. Ví dụ số điện thoại được dùng làm trường tra cứu cho hồ sơ mua hàng, lịch sử hỗ trợ, chiến dịch quảng cáo và hồ sơ giao hàng. Dù mỗi hệ thống lưu dữ liệu ở nơi khác nhau, việc dùng chung số điện thoại giúp liên kết toàn bộ hành vi với một người.

Các rủi ro thường gặp gồm:

1. **Đánh cắp danh tính hoặc mạo danh:** Số giấy tờ, thông tin liên hệ và dữ liệu liên kết có thể bị lợi dụng trong kịch bản lừa đảo hoặc chiếm tài khoản.
2. **Quấy rối và liên hệ ngoài mong muốn:** Lộ email, số điện thoại hoặc địa chỉ có thể dẫn đến thư rác, gọi điện quấy rối hoặc các hành vi gây phiền nhiễu khác.
3. **Liên kết hồ sơ ngoài mục đích:** Cùng một định danh xuất hiện ở các dịch vụ khác nhau có thể tạo ra hồ sơ chi tiết về cuộc sống cá nhân.
4. **Tiết lộ quan hệ hoặc thông tin nhạy cảm:** Việc gắn tên, số điện thoại với hồ sơ y tế, tài chính hoặc tình huống cá nhân có thể gây tổn hại vượt xa việc lộ một thông tin liên hệ đơn lẻ.
5. **Tra cứu vượt quyền hoặc suy luận thông tin:** API tìm kiếm theo email hoặc số điện thoại có thể vô tình tiết lộ liệu một người có tài khoản, đã sử dụng dịch vụ hoặc thuộc nhóm người dùng đặc thù hay không.
6. **Khó xóa triệt để:** Định danh thường được sao chép sang log, bảng xuất, hệ thống hỗ trợ, công cụ phân tích và đối tác, khiến việc quản lý thời hạn lưu và yêu cầu xóa phức tạp hơn.

Không phải mọi tình huống đều có mức rủi ro như nhau. Cần xét **loại dữ liệu, quy mô, độ chính xác, khả năng liên kết, mục đích, đối tượng truy cập và tác động đối với người được nhận diện**.

## 6. Nhận diện dữ liệu định danh trực tiếp trong một hệ thống thật

### 6.1. Đừng chỉ nhìn bảng `users`

Định danh trực tiếp có thể tồn tại ở nhiều vị trí ngoài cơ sở dữ liệu hồ sơ:

| Vị trí | Ví dụ thường gặp | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Biểu mẫu đăng ký | Tên, email, số điện thoại | Trường nào bắt buộc? Có thật sự cần xác minh tất cả không? |
| Bảng khách hàng và đơn hàng | `user_id`, địa chỉ người nhận, số liên hệ | Bảng nào có thể tra từ mã đến người? Quyền truy cập có phù hợp không? |
| API và URL | `/users/{email}`, tham số `phone`, payload hồ sơ | Có vô tình lộ qua lịch sử truy cập, nhật ký proxy hoặc liên kết được chia sẻ không? |
| Log và công cụ theo dõi lỗi | Header, query string, nội dung request, chi tiết lỗi | Có ghi cả email, token truy cập hay bản chụp giấy tờ không? |
| Kho phân tích và báo cáo | Email hoặc số điện thoại làm khóa nối dữ liệu | Có thể dùng mã tách biệt hoặc số liệu tổng hợp không? |
| Hệ thống hỗ trợ khách hàng | Lịch sử liên hệ, file đính kèm, ảnh giấy tờ | Nhân viên có cần xem toàn bộ dữ liệu và trong bao lâu không? |
| Sao lưu và tệp xuất | CSV khách hàng, bản sao snapshot | Có quy trình kiểm soát truy cập, hết hạn và xóa phù hợp không? |
| Đối tác xử lý | Đơn vị giao hàng, thanh toán, email/SMS | Đã giới hạn đúng trường dữ liệu và mục đích chưa? |

### 6.2. Lập bản đồ luồng dữ liệu

Giả sử một ứng dụng giao hàng cần tên, số liên hệ và địa chỉ để giao đơn. Luồng dữ liệu tối giản có thể được biểu diễn như sau:

```mermaid
flowchart LR
    A[Khách hàng nhập thông tin] --> B[Ứng dụng đặt hàng]
    B --> C[Cơ sở dữ liệu đơn hàng]
    C --> D[Đơn vị vận chuyển]
    C --> E[Chăm sóc khách hàng]
    C --> F[Báo cáo tổng hợp]
    C -. Hết thời hạn lưu .-> G[Xóa hoặc xử lý theo chính sách]
```

Đối với từng mũi tên, hãy ghi lại **trường dữ liệu nào được chuyển, mục đích, ai nhận, căn cứ xử lý thích hợp, thời gian lưu, cách bảo vệ và ai chịu trách nhiệm**. Chẳng hạn, báo cáo tỷ lệ giao hàng thành công thường không cần tên và số điện thoại của từng người; đầu ra tổng hợp có thể đáp ứng yêu cầu phân tích.

### 6.3. Mẫu sổ kiểm kê trường định danh

| Thuộc tính cần ghi | Ví dụ cho trường `recipient_phone` |
| --- | --- |
| Loại và mức độ nhận diện | Số liên hệ người nhận; có thể nhận diện/liên hệ trực tiếp trong ngữ cảnh đơn hàng |
| Mục đích | Hỗ trợ tài xế liên hệ người nhận khi giao hàng |
| Nơi thu thập | Biểu mẫu địa chỉ giao hàng |
| Căn cứ xử lý | Được đánh giá theo giao dịch và quy định áp dụng |
| Hệ thống/bên nhận | Dịch vụ đơn hàng và đơn vị vận chuyển phụ trách đơn |
| Người được truy cập | Người xử lý đơn có nhu cầu công việc; truy cập theo vai trò |
| Thời hạn lưu | Theo chính sách gắn với hoàn thành đơn và nghĩa vụ liên quan |
| Xóa/chỉnh sửa | Có quy trình đối chiếu bản sao và bên nhận theo trường hợp áp dụng |
| Người chịu trách nhiệm | Chủ sở hữu nghiệp vụ và đơn vị vận hành dữ liệu |

Mẫu trên minh họa các câu hỏi cần quản trị. Thời hạn giữ, căn cứ xử lý và trách nhiệm cụ thể phải được xác định cho sản phẩm và khu vực pháp lý liên quan; không suy ra một thời hạn mặc định cho mọi số điện thoại.

## 7. Privacy by Design: Giảm định danh ngay từ đầu

### 7.1. Xác định mục đích trước khi chọn trường dữ liệu

Đừng bắt đầu với câu hỏi “có thể lấy thêm dữ liệu nào?”. Hãy bắt đầu bằng **“tính năng cần hoàn thành công việc gì và mức dữ liệu ít nhất đủ để làm việc đó?”**.

| Nhu cầu thực tế | Cách thu thập có thể vượt mức | Lựa chọn ít dữ liệu hơn |
| --- | --- | --- |
| Gửi thông báo xác nhận đăng ký | Bắt buộc cả email, số điện thoại và địa chỉ nhà | Chọn một kênh liên hệ phù hợp với dịch vụ |
| Hiển thị tên người tham gia trong nhóm | Yêu cầu họ tên pháp lý và giấy tờ định danh | Cho phép tên hiển thị nếu không cần xác minh danh tính pháp lý |
| Thống kê số người sử dụng tính năng | Xuất email và số điện thoại vào sự kiện phân tích | Dùng sự kiện tổng hợp hoặc mã tách biệt có giới hạn liên kết |
| Đối soát đơn giao hàng | Gửi toàn bộ hồ sơ khách hàng cho nhà vận chuyển | Chỉ gửi thông tin người nhận và đơn cần giao |
| Chống tạo tài khoản lạm dụng | Thu thập nhiều loại giấy tờ ngay khi đăng ký | Đánh giá giải pháp kiểm soát ít xâm lấn hơn trước khi đòi giấy tờ |

Khi có nhu cầu xác minh độ tuổi, tư cách hoặc quyền lợi, hãy đánh giá liệu có thể nhận **kết quả xác minh cần thiết** thay cho việc lưu toàn bộ bản chụp giấy tờ hay không. Việc giảm dữ liệu gốc thường giảm cả rủi ro lưu trữ và trách nhiệm quản lý lâu dài.

### 7.2. Giới hạn mục đích và tránh dùng chung định danh không cần thiết

Một số điện thoại được cung cấp để liên hệ giao hàng không mặc nhiên phù hợp cho quảng cáo, xây hồ sơ hành vi hoặc chia sẻ với một đối tác khác. Mỗi mục đích mới cần được xem xét tính phù hợp, căn cứ xử lý, thông báo và các lựa chọn/quyền của chủ thể dữ liệu theo quy định áp dụng.

Với các hệ thống lớn, nên cân nhắc tách định danh theo miền nghiệp vụ. Ví dụ, dịch vụ phân tích có thể chỉ cần `analytics_subject_id` được cấp riêng thay vì nhận số điện thoại hoặc `customer_id` dùng chung toàn công ty. Cần bảo vệ bảng ánh xạ và tránh để mã riêng trở thành khóa nối xuyên mọi sản phẩm.

### 7.3. Minh bạch và trao quyền kiểm soát

Thông báo quyền riêng tư cần giải thích bằng ngôn ngữ rõ ràng loại định danh được thu thập, mục đích, bên nhận/nhóm bên nhận, thời hạn hoặc tiêu chí lưu giữ, cùng cách thực hiện các quyền theo quy định áp dụng. Thông báo nên được cung cấp ở thời điểm phù hợp với việc thu thập hoặc sử dụng, đặc biệt khi có mục đích mới.

Không phải mọi trường hợp xử lý đều dựa trên đồng ý. Tổ chức phải xác định căn cứ phù hợp với hoạt động thực tế và luật áp dụng; **nếu cần sự đồng ý**, phải có cơ chế thu thập, ghi nhận và quản lý sự đồng ý theo yêu cầu tương ứng. Không nên dùng một lựa chọn chung mơ hồ cho mọi mục đích.

## 8. Biện pháp bảo vệ dữ liệu định danh trực tiếp

### 8.1. Giới hạn quyền truy cập và khả năng tra cứu

Nguyên tắc **quyền tối thiểu** yêu cầu chỉ cấp quyền xem hoặc xử lý định danh cho những vai trò thực sự cần. Ví dụ nhân viên hỗ trợ có thể cần xác minh một phần số liên hệ để tìm đúng đơn hàng, nhưng nhân viên phân tích tỷ lệ hoàn thành đơn không cần tải danh sách đầy đủ tên và số điện thoại.

Các biện pháp thực hành gồm:

- Phân quyền theo vai trò và phạm vi công việc; xác minh quyền trên máy chủ cho mọi API và bản ghi.
- Hạn chế chức năng tìm kiếm hàng loạt bằng email, số điện thoại hoặc giấy tờ; kiểm soát tải xuất và truy vấn diện rộng.
- Che bớt định danh trên giao diện khi không cần hiển thị đầy đủ, đồng thời bảo vệ dữ liệu gốc ở tầng lưu trữ.
- Ghi nhật ký truy cập phù hợp để truy vết, tránh đưa lại chính định danh hoặc nội dung nhạy cảm không cần thiết vào nhật ký.
- Định kỳ rà soát quyền của nhân viên, tài khoản dịch vụ, đối tác và tài khoản không còn sử dụng.

### 8.2. Mã hóa và tách dữ liệu

Sử dụng bảo vệ đường truyền và lưu trữ phù hợp, quản lý khóa an toàn, sao lưu có kiểm soát, tránh chứa dữ liệu thật trong môi trường thử nghiệm nếu không cần. Khi sử dụng token hóa hoặc bút danh hóa, cần phân tách nơi chứa bảng ánh xạ và quyền được giải mã/tra cứu.

Trong thiết kế API và cơ sở dữ liệu, có thể tách **thông tin định danh** khỏi **dữ liệu nghiệp vụ hoặc phân tích** nhằm giảm số hệ thống phải xử lý thông tin nhận diện trực tiếp. Tuy nhiên, nếu một mã vẫn có thể nối lại với danh tính hoặc theo dõi ổn định một người, các biện pháp bảo vệ dữ liệu cá nhân vẫn cần được áp dụng.

### 8.3. Ví dụ API giảm dữ liệu gửi sang dịch vụ phân tích

Giả sử giao dịch có dữ liệu nội bộ:

```json
{
  "order_id": "ORD-2048",
  "customer_id": "C-1357",
  "recipient_name": "Nguyen An",
  "recipient_phone": "+84000000000",
  "delivery_status": "completed",
  "completed_date": "2026-11-30"
}
```

Để thống kê tổng số đơn giao thành công theo ngày, không cần gửi cả họ tên, số điện thoại hoặc mã khách hàng sang công cụ phân tích. Một sự kiện tối giản có thể là:

```json
{
  "event": "delivery_completed",
  "date": "2026-11-30",
  "count": 1
}
```

Nếu chỉ cần tổng số lượng, tổng hợp tại máy chủ trước khi gửi có thể còn phù hợp hơn. Ví dụ trên minh họa **giảm dữ liệu trong payload**, chưa đủ để bảo đảm toàn bộ luồng không có dữ liệu cá nhân: IP kết nối, cookie, định danh SDK, metadata mạng và log vẫn cần được kiểm tra.

### 8.4. Không đưa định danh vào những nơi dễ lan truyền

**URL, log và thông báo lỗi** là các nguồn rò rỉ không dễ nhận thấy. Ví dụ đường dẫn có dạng `/reset?email=nguyen.a@example.test` có thể xuất hiện trong lịch sử trình duyệt, log máy chủ, công cụ giám sát hoặc đường dẫn được chia sẻ. Cần cân nhắc cơ chế đặt lại tài khoản không tiết lộ thông tin liên hệ qua URL, giảm nội dung log và tránh trả về lỗi cho phép dò xem email nào đã đăng ký.

Tương tự, không dùng số định danh chính thức làm khóa công khai của đường dẫn hoặc làm tên tệp xuất mặc định. **Khó đoán mã không thay cho kiểm tra quyền truy cập**: mọi yêu cầu vẫn phải được xác thực và kiểm tra quyền đối với bản ghi liên quan.

## 9. Quản lý chia sẻ, lưu giữ, xóa và quyền của chủ thể dữ liệu

### 9.1. Chia sẻ cho đối tác chỉ khi cần

Trước khi chuyển định danh sang nhà cung cấp vận chuyển, thanh toán, dịch vụ chăm sóc khách hàng hoặc công cụ phân tích, cần xác định mục đích, các trường thực sự cần, vai trò và trách nhiệm của bên nhận, kiểm soát truy cập, khả năng sử dụng lại, thời hạn lưu, điều kiện chuyển tiếp cho bên khác và quy trình xử lý yêu cầu/sự cố.

Ví dụ đơn vị vận chuyển có thể cần tên người nhận và số liên hệ của **đơn hàng đang xử lý**, nhưng không cần toàn bộ lịch sử mua sắm, ngày sinh hay số giấy tờ của người mua. Mã hóa kênh truyền bảo vệ dữ liệu trong lúc chuyển; **giới hạn phạm vi dữ liệu và mục đích sử dụng** mới giảm rủi ro xử lý vượt mức.

### 9.2. Lưu giữ có thời hạn và chủ sở hữu

Không nên lưu định danh “để sau này có thể cần”. Chính sách cần xác định mục đích, thời hạn hoặc tiêu chí lưu giữ, căn cứ phải giữ khi có nghĩa vụ áp dụng, người chịu trách nhiệm và hành động khi hết hạn.

Một số trường định danh có thể cần được lưu trong thời gian nhất định để hoàn tất giao dịch, giải quyết khiếu nại hoặc đáp ứng nghĩa vụ hợp pháp. Điều đó không đồng nghĩa với việc mọi bộ phận được tiếp tục sử dụng cho mục đích mới hoặc giữ tất cả các bản sao không giới hạn.

### 9.3. Xóa và giảm khả năng nhận diện khi không còn cần thiết

Việc xóa có thể liên quan đến nhiều bản sao: cơ sở dữ liệu chính, chỉ mục tìm kiếm, log, bộ nhớ đệm, kho phân tích, file xuất, sao lưu và hệ thống đối tác. Cần thiết kế luồng hết hạn, xóa hoặc chuyển thành dữ liệu ít định danh hơn phù hợp với mục đích và nghĩa vụ áp dụng.

Đối với bản sao lưu không thể xóa riêng ngay từng bản ghi, cần xác định vòng đời và bảo vệ bản sao, giới hạn khả năng sử dụng, đồng thời có cách ngăn dữ liệu đã bị xóa tái xuất hiện ngoài ý muốn sau khi khôi phục. **Xóa trường khỏi giao diện không đồng nghĩa với việc dữ liệu đã bị xóa trong hệ thống.**

### 9.4. Đáp ứng yêu cầu của cá nhân

Các quy định áp dụng có thể cho cá nhân những quyền như được thông tin, truy cập, chỉnh sửa, yêu cầu xóa, hạn chế xử lý hoặc rút lại đồng ý khi có điều kiện. Cần có quy trình tiếp nhận và kiểm tra phạm vi yêu cầu, tìm dữ liệu tại những nơi liên quan, xác định ngoại lệ hợp lệ, thực hiện và phản hồi đúng thời hạn theo chế độ pháp lý áp dụng.

**Xác minh người yêu cầu là một bài toán cân bằng:** quá ít xác minh có thể khiến dữ liệu bị tiết lộ cho người mạo danh; quá mức xác minh lại khiến tổ chức thu thêm giấy tờ không cần thiết. Nên dùng cách xác thực tương xứng với loại yêu cầu, dữ liệu liên quan và mức rủi ro.

## 10. Tình huống thực hành: Mã định danh chung cho nhiều dịch vụ

Một nền tảng có ba bộ phận: đặt hàng, chăm sóc khách hàng và phân tích hành vi. Ban đầu, mỗi bộ phận nhận trực tiếp email và số điện thoại của khách. Đội phát triển đề xuất dùng **số điện thoại làm khóa chung** trong tất cả hệ thống vì dễ nối dữ liệu. Họ cũng định xuất toàn bộ dữ liệu sang đối tác phân tích để đo tỷ lệ mua lại.

**Các vấn đề cần nhận diện:**

1. Số điện thoại có thể trực tiếp xác định hoặc liên hệ một cá nhân trong nhiều ngữ cảnh, đồng thời là khóa nối hành vi từ các hệ thống khác nhau.
2. Không phải chức năng nào cũng cần số điện thoại: phân tích tỷ lệ mua lại có thể dùng mã nội bộ có kiểm soát hoặc dữ liệu tổng hợp.
3. Dùng cùng khóa ở nhiều hệ thống làm tăng phạm vi tác động nếu một cơ sở dữ liệu, log hoặc đối tác bị lộ.
4. Một người có thể đổi số điện thoại; số cũ có thể được cấp lại, và một số có thể dùng chung, nên số điện thoại không phải khóa định danh bất biến đáng tin cậy cho mọi nghiệp vụ.
5. Việc chia sẻ lịch sử hành vi cho đối tác cần được đánh giá riêng về mục đích, căn cứ xử lý, lượng dữ liệu, quyền truy cập và thời hạn lưu.

**Thiết kế được đề xuất:**

| Bộ phận | Dữ liệu thực sự cần | Quyết định giảm rủi ro |
| --- | --- | --- |
| Đặt hàng | Thông tin người nhận và liên hệ của đơn cần giao | Gắn định danh với đúng đơn; giới hạn quyền xem theo vai trò |
| Hỗ trợ khách hàng | Thông tin đủ tìm đúng hồ sơ và giải quyết yêu cầu | Xác thực yêu cầu, che bớt số liên hệ, chỉ hiển thị dữ liệu cần dùng |
| Phân tích tỷ lệ mua lại | Dấu hiệu khách quay lại hoặc số liệu tổng hợp | Sử dụng mã phân tích tách biệt, giới hạn dữ liệu mức cá nhân và thời gian lưu |
| Đối tác phân tích | Chỉ trường thiết yếu cho mục đích đã được rà soát | Hạn chế định danh trực tiếp; thỏa thuận phạm vi, bảo vệ và xóa dữ liệu |

Ví dụ bảng người dùng nội bộ có thể lưu một khóa kỹ thuật `account_id` ổn định và bảng liên hệ riêng, trong khi hệ thống phân tích nhận mã theo ngữ cảnh được tạo có kiểm soát. Cách này giúp giảm việc chuyển thẳng số điện thoại tới mọi bên. Tuy nhiên, mã có thể liên kết trở lại vẫn là dữ liệu có khả năng nhận diện, nên phải quản lý quyền tra cứu và mục đích sử dụng.

**Điểm quyết định:** Có cần nhận diện người ở từng bước để hoàn thành mục đích hay không? Nếu không, hãy cân nhắc tổng hợp, tách định danh hoặc không chuyển trường đó. Nếu cần, giới hạn phạm vi người có quyền, thời gian và khả năng dùng lại.

## 11. Khi nào cần đánh giá tác động quyền riêng tư?

Một thay đổi như thu thập thêm số giấy tờ, triển khai nhận dạng khuôn mặt, dùng định danh chung để liên kết nhiều nguồn, chia sẻ quy mô lớn hoặc xử lý dữ liệu của nhóm người dễ bị tổn thương có thể làm tăng tác động đối với cá nhân. Khi đó cần xem xét thực hiện **đánh giá tác động quyền riêng tư (PIA)** hoặc hình thức đánh giá tương ứng theo chính sách và quy định áp dụng.

Trong quá trình đánh giá, hãy hỏi:

- Vì sao cần định danh trực tiếp? Có thể đạt mục đích bằng dữ liệu ít định danh hơn không?
- Cá nhân có biết và có kỳ vọng hợp lý về cách sử dụng, kết hợp và chia sẻ dữ liệu không?
- Ai có thể liên kết dữ liệu với một người, kể cả qua bảng ánh xạ, log hoặc đối tác?
- Những tác động nào có thể xảy ra nếu định danh bị lộ hoặc được dùng để suy luận hồ sơ cá nhân?
- Có cách giảm số trường, giảm độ chính xác, giới hạn tần suất, phân quyền, thời gian lưu và các bên nhận không?
- Quy trình xử lý yêu cầu của cá nhân, phát hiện sự cố và rà soát sau triển khai đã rõ trách nhiệm chưa?

Không có một quy tắc chung rằng cứ có email hoặc số điện thoại thì mọi hệ thống đều phải lập cùng một loại hồ sơ PIA/DPIA. Nghĩa vụ cụ thể phụ thuộc hoạt động xử lý, mức rủi ro và yêu cầu pháp luật hoặc chính sách áp dụng. Bài học tập trung vào cách nhận diện và giảm tác động trong thiết kế.

## 12. Những hiểu lầm thường gặp

**“Chỉ số căn cước hoặc hộ chiếu mới là dữ liệu định danh trực tiếp.”** Không đúng. Email, số liên hệ, mã hồ sơ có thể tra cứu hoặc hình ảnh rõ mặt cũng có thể xác định cá nhân trong bối cảnh thực tế.

**“Tên không duy nhất nên không cần bảo vệ.”** Không đúng. Tên là dữ liệu liên quan tới cá nhân; trong nhiều bối cảnh, tên kết hợp thông tin khác đủ xác định người. Khả năng không duy nhất không đồng nghĩa không có rủi ro quyền riêng tư.

**“Đổi email thành UUID nghĩa là dữ liệu đã ẩn danh.”** Không đúng. Nếu UUID có bảng ánh xạ hoặc có thể nối với chuỗi hành vi của một cá nhân, dữ liệu vẫn có khả năng nhận diện.

**“Băm số điện thoại thì không thể nhận diện người nữa.”** Không đúng trong nhiều cách triển khai. Không gian giá trị có thể bị thử/đối chiếu, đặc biệt khi dùng băm xác định; hơn nữa hệ thống có thể duy trì mối liên kết với người dùng.

**“Chỉ cần bảo vệ dữ liệu ở bảng khách hàng.”** Không đúng. Định danh có thể lan sang log, URL, kho phân tích, file xuất, công cụ hỗ trợ, sao lưu và đối tác.

**“Có mã hóa nên có thể thu thêm bất cứ định danh nào.”** Không đúng. Mã hóa giảm một số rủi ro bảo mật nhưng không thay cho giới hạn mục đích, tính cần thiết, minh bạch, thời hạn lưu và quyền của cá nhân.

**“Định danh trực tiếp lúc nào cũng phải bí mật tuyệt đối.”** Không nhất thiết. Một số dữ liệu có thể được cá nhân chủ động công khai hoặc cần hiển thị hợp lệ. Vấn đề là **ngữ cảnh, mục đích, phạm vi, kỳ vọng và biện pháp bảo vệ thích hợp**, thay vì mặc định mọi trường đều có cùng mức độ hạn chế.

## 13. Checklist cho người xây dựng và vận hành sản phẩm

- [ ] Xác định rõ mọi trường có thể nhận diện trực tiếp, kể cả mã nội bộ có thể tra cứu và những trường nằm ngoài bảng người dùng.
- [ ] Ghi mục đích cụ thể cho từng trường; loại bỏ định danh không cần cho chức năng.
- [ ] Đánh giá căn cứ xử lý, thông báo minh bạch và các quyền của cá nhân theo quy định áp dụng.
- [ ] Kiểm tra khả năng định danh và liên kết khi dữ liệu đi qua API, log, báo cáo, công cụ phân tích và đối tác.
- [ ] Phân quyền tối thiểu, kiểm tra quyền truy cập phía máy chủ, kiểm soát xuất dữ liệu và giám sát phù hợp.
- [ ] Bảo vệ đường truyền, lưu trữ, khóa và bảng ánh xạ; tránh dùng dữ liệu thật cho thử nghiệm nếu không cần.
- [ ] Chỉ chia sẻ những trường cần thiết cho bên nhận đã được rà soát mục đích và trách nhiệm.
- [ ] Có thời hạn lưu và quy trình xóa/giảm định danh, bao gồm việc kiểm soát bản sao và dữ liệu tại bên thứ ba.
- [ ] Thiết kế quy trình tiếp nhận và xác minh các yêu cầu của chủ thể dữ liệu tương xứng với rủi ro.
- [ ] Xem xét đánh giá tác động quyền riêng tư khi mở rộng khả năng nhận diện, kết hợp dữ liệu hoặc tăng mức ảnh hưởng tới cá nhân.

## 14. Câu hỏi tự kiểm tra

1. Trong một ứng dụng, trường `user_id` là UUID và có bảng ánh xạ đến tên, email. Có thể tuyên bố dữ liệu giao dịch gắn `user_id` đã ẩn danh không? Vì sao?
2. Hệ thống báo cáo chỉ cần đếm lượt giao hàng theo ngày. Việc gửi tên người nhận và số điện thoại sang dịch vụ báo cáo tạo thêm rủi ro gì?
3. Nêu ít nhất bốn nơi khác ngoài bảng `users` có thể lưu hoặc làm lộ dữ liệu định danh trực tiếp.
4. Một số điện thoại bị dùng làm khóa chung giữa đơn hàng, hỗ trợ và quảng cáo. Nguyên tắc Privacy by Design nào giúp giảm khả năng nối hồ sơ ngoài mục đích?
5. Tại sao khi cá nhân yêu cầu truy cập hoặc xóa dữ liệu, tổ chức phải xác minh người yêu cầu nhưng cũng nên tránh đòi thêm giấy tờ không cần thiết?

**Gợi ý trả lời:** (1) Không; bảng ánh xạ vẫn cho phép xác định người, và UUID có thể kết nối hành vi. (2) Làm tăng dữ liệu định danh được sao chép, phạm vi người truy cập và nguy cơ dùng sai mục đích. (3) Log, URL, kho phân tích, file xuất, sao lưu, công cụ hỗ trợ, hệ thống đối tác. (4) Tối thiểu hóa, giới hạn mục đích, tách định danh theo ngữ cảnh và quản lý chia sẻ. (5) Cần ngăn tiết lộ dữ liệu cho người mạo danh nhưng xác minh quá mức có thể tạo ra hoạt động thu thập mới không cần thiết.

## 15. Ghi nhớ

- **Dữ liệu định danh trực tiếp** là thông tin có khả năng xác định một người cụ thể trong ngữ cảnh xử lý; tính trực tiếp không nhất thiết có nghĩa là duy nhất trên toàn thế giới.
- **Tên, thông tin liên hệ, số định danh, hình ảnh nhận diện và mã nội bộ có thể tra cứu** đều có thể đóng vai trò định danh trực tiếp, tùy hệ thống và cách sử dụng.
- **Thay tên bằng mã, mã hóa, băm hoặc che hiển thị không tự động làm dữ liệu trở thành ẩn danh.** Hãy đánh giá khả năng liên kết và tái nhận diện thực tế.
- **Bảo vệ quyền riêng tư cần xuyên suốt vòng đời dữ liệu:** xác định mục đích, giảm thu thập, thông báo minh bạch, phân quyền, chia sẻ đúng nhu cầu, lưu có thời hạn, xóa phù hợp và hỗ trợ quyền của chủ thể dữ liệu.
- Trong thiết kế sản phẩm, câu hỏi quan trọng nhất là: **“Có thật sự cần biết người này là ai để hoàn thành mục đích đang xét không?”** Nếu không, hãy ưu tiên cách xử lý ít định danh hơn.
