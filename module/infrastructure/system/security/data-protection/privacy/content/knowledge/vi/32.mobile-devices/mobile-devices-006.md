# Fingerprint thiết bị

## 1. Fingerprint thiết bị là gì và vì sao cần quan tâm?

Một ứng dụng tài chính phát hiện hàng chục lần đăng nhập thất bại từ cùng một nhóm đặc điểm thiết bị, trong khi địa chỉ IP liên tục thay đổi. Nhóm an ninh muốn nhận biết dấu hiệu tấn công để yêu cầu xác minh bổ sung. Ở tình huống khác, một mạng quảng cáo kết hợp các đặc điểm như phiên bản hệ điều hành, múi giờ, thông số hiển thị và thông tin kết nối để suy đoán rằng nhiều phiên truy cập thuộc về cùng một thiết bị, dù người dùng đã xóa cookie hoặc từ chối theo dõi.

Hai tình huống đều có thể liên quan đến **device fingerprinting (lấy dấu vân tay thiết bị)**, nhưng mục đích, mức độ xâm nhập và cách xử lý quyền riêng tư rất khác nhau.

**Fingerprint thiết bị** là tập hợp đặc điểm kỹ thuật hoặc tín hiệu hành vi được quan sát từ thiết bị và môi trường hoạt động, sau đó được kết hợp để **phân biệt, liên kết hoặc ước lượng khả năng hai lần tương tác đến từ cùng một thiết bị**. Dấu vân tay không nhất thiết là mã định danh được hệ điều hành cấp; nó có thể là kết quả tính toán hoặc mô hình xác suất từ nhiều tín hiệu riêng lẻ.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề này thuộc chương **Ứng dụng di động và thiết bị** và cần được nhìn trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, thời gian lưu, xóa dữ liệu, đáp ứng quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích fingerprint là gì, hình thành từ những tín hiệu nào và khác gì với cookie, installation ID hoặc cơ chế chứng thực tính toàn vẹn thiết bị.
- Phân biệt fingerprint có khả năng liên kết bền vững với tín hiệu đánh giá rủi ro ngắn hạn.
- Nhận diện nguy cơ theo dõi xuyên ứng dụng, tái nhận diện, suy luận hành vi và kết luận nhầm về danh tính.
- Thiết kế biện pháp chống gian lận hoặc bảo vệ tài khoản bằng lượng dữ liệu thiết bị tối thiểu cần thiết.
- Xây dựng quy tắc thu thập, kiểm soát nhà cung cấp SDK, lưu giữ, xóa, phân quyền và kiểm thử tuân thủ.

## 2. Fingerprint được tạo từ những tín hiệu nào?

Không có một danh sách bất biến áp dụng cho mọi thiết bị, nền tảng hoặc phiên bản hệ điều hành. Hệ thống có thể quan sát trực tiếp một số tín hiệu, suy ra thông tin từ request, hoặc nhận kết quả phân loại đã tổng hợp từ dịch vụ khác.

| Nhóm tín hiệu | Ví dụ | Lợi ích có thể có | Rủi ro riêng tư và độ tin cậy |
| --- | --- | --- | --- |
| Thông tin nền tảng | Họ hệ điều hành, phiên bản ứng dụng, loại thiết bị | Phát hiện môi trường không được hỗ trợ, lỗi tương thích | Khi kết hợp với tín hiệu khác có thể giúp phân biệt người dùng; thay đổi sau cập nhật |
| Môi trường hiển thị và ngôn ngữ | Kích thước màn hình, ngôn ngữ, múi giờ, cấu hình giao diện | Chẩn đoán giao diện, phân tích lỗi | Tổ hợp đặc điểm có thể khá hiếm; có thể thay đổi theo nơi ở, cài đặt hoặc thiết bị |
| Thông tin mạng | Địa chỉ IP mà máy chủ nhìn thấy, loại kết nối, dấu hiệu proxy | Đánh giá nguy cơ đăng nhập, phát hiện lưu lượng bất thường | IP có thể thay đổi, được chia sẻ, phản ánh vị trí gần đúng hoặc mạng cơ quan |
| Thuộc tính ứng dụng | Phiên bản ứng dụng, trạng thái bản cài đặt, cấu hình runtime | Phát hiện phiên bản lỗi hoặc rủi ro kỹ thuật | Có thể liên kết phiên nếu lưu lâu hoặc gắn với tài khoản |
| Khả năng và trạng thái thiết bị | Đặc điểm phần cứng/phần mềm mà API cho phép truy cập | Phát hiện bất thường trong môi trường chạy | Khả năng truy cập phụ thuộc hệ điều hành, quyền và chính sách nền tảng; không được cố vượt giới hạn |
| Tín hiệu hành vi | Nhịp thao tác, bất thường tương tác, dấu hiệu tự động hóa | Hỗ trợ phát hiện bot hoặc hành vi bất thường | Dễ dẫn tới phân tích hành vi sâu và suy luận nhạy cảm; có sai số |
| Định danh được cấp hoặc tạo | App instance ID, advertising ID khi được phép | Liên kết trong phạm vi được phép, đo hoạt động theo mục đích | Định danh bền vững dễ cho phép theo dõi; cần phân biệt với fingerprint suy ra từ đặc điểm |

Một fingerprint thường không cần mọi nhóm tín hiệu trên. Càng nhiều thành phần có khả năng phân biệt cao, nguy cơ nhận diện/lần theo một người qua nhiều phiên càng tăng. Bản thân mỗi trường có vẻ thông thường, nhưng tổ hợp của chúng có thể trở thành thông tin có thể liên kết tới cá nhân.

### 2.1. Thu thập chủ động và thụ động

**Thu thập thụ động (passive)** là khi bên nhận quan sát các đặc điểm vốn hiện diện trong quá trình kết nối hoặc xử lý request, chẳng hạn địa chỉ IP phía máy chủ hoặc loại client. **Thu thập chủ động (active)** là khi ứng dụng/SDK thực hiện lời gọi bổ sung để lấy các thuộc tính, đo trạng thái runtime hoặc quan sát hành vi nhằm tăng khả năng phân biệt.

Phân loại này mô tả **cách lấy dữ liệu**, không quyết định tính hợp pháp. Thu thập thụ động vẫn có thể phục vụ tracking; thu thập chủ động không mặc nhiên sai nếu có mục đích, căn cứ và cơ chế kiểm soát phù hợp. Phải xét **mục đích, mức độ nhận diện, mức độ cần thiết và quyền lựa chọn của người dùng**.

### 2.2. Ứng dụng native, mobile web và WebView

- **Ứng dụng native:** có thể sử dụng API của hệ điều hành, thư viện SDK và tín hiệu do server quan sát. Hệ điều hành đặt giới hạn khác nhau cho từng thông tin; quyền truy cập phải theo chính sách nền tảng và mục đích sử dụng.
- **Mobile web:** trình duyệt quản lý các API, cookie, storage và giới hạn truy cập; không nên suy đoán rằng dữ liệu không lưu cookie là không theo dõi được.
- **WebView:** phần web nhúng trong ứng dụng tạo thêm ranh giới giữa mã web, mã native và JavaScript bridge. Tích hợp kém có thể cho bên thứ ba nhận dữ liệu hoặc quyền không cần thiết.

Nhà phát triển không nên tự suy luận rằng thiết bị di động chỉ có một ứng dụng, một người sử dụng hoặc một địa chỉ mạng ổn định. Thiết bị được chia sẻ trong gia đình, dùng nhiều hồ sơ, được đổi chủ, cài lại ứng dụng hoặc thay đổi mạng là các tình huống thực tế cần đưa vào mô hình rủi ro.

## 3. Fingerprint hoạt động như thế nào?

Một hệ thống fingerprint thường thực hiện một hoặc nhiều công đoạn:

1. **Thu thập:** nhận các tín hiệu từ app, SDK hoặc request.
2. **Chuẩn hóa:** đưa tín hiệu về định dạng so sánh được, ví dụ nhóm phiên bản thay vì giữ mọi chi tiết.
3. **Kết hợp:** tạo mô tả thiết bị, điểm tương đồng hoặc mã đại diện.
4. **So khớp:** so với phiên tương tác trước để ước lượng cùng hay khác môi trường.
5. **Ra quyết định:** xác định có yêu cầu bước xác minh bổ sung, cảnh báo hoặc ghi nhận sự kiện hay không.
6. **Lưu và kết thúc vòng đời:** xóa tín hiệu, mã đại diện và hồ sơ liên kết khi hết mục đích hoặc theo yêu cầu hợp lệ.

~~~mermaid
flowchart TD
    A[Ứng dụng hoặc yêu cầu mạng] --> B[Chỉ thu tín hiệu có mục đích]
    B --> C[Chuẩn hóa và giảm độ chi tiết]
    C --> D[Đánh giá rủi ro hoặc so khớp trong phạm vi cho phép]
    D --> E{Quyết định nghiệp vụ?}
    E -->|Rủi ro thấp| F[Tiếp tục thao tác]
    E -->|Cần kiểm tra| G[Xác minh bổ sung phù hợp]
    D --> H[Giới hạn quyền xem và thời gian lưu]
    H --> I[Xóa dữ liệu theo chính sách]
~~~

### 3.1. Dấu vân tay không phải danh tính chắc chắn

Một mô hình so khớp có thể trả ra điểm tương đồng 0,87 giữa hai phiên. Điểm này **không chứng minh** hai phiên thuộc cùng một người hay thậm chí chắc chắn cùng một thiết bị. Nhiều thiết bị có cấu hình giống nhau; một thiết bị có thể đổi cấu hình sau cập nhật; IP và đặc điểm môi trường có thể bị chia sẻ hoặc biến động.

Các loại sai số:

| Loại | Diễn giải | Hệ quả |
| --- | --- | --- |
| **False positive** | Hai thiết bị khác nhau bị kết luận là một | Có thể khóa nhầm tài khoản, gắn sai lịch sử hành vi, từ chối giao dịch hợp lệ |
| **False negative** | Một thiết bị bị nhận thành nhiều thiết bị | Bỏ sót chuỗi tấn công hoặc tăng yêu cầu xác minh không cần thiết |
| **Fingerprint drift** | Dấu vân tay thay đổi theo thời gian | Dữ liệu cũ trở nên kém đáng tin, kéo theo việc thu thêm tín hiệu để “bù” |
| **Shared-device ambiguity** | Nhiều người dùng chung thiết bị | Liên kết nhầm hoạt động và thông tin riêng tư giữa các cá nhân |

Vì vậy, đặc biệt với quyết định ảnh hưởng quyền lợi như khóa tài khoản hoặc từ chối giao dịch, fingerprint nên là **một tín hiệu trong mô hình rủi ro**, có ngưỡng, kiểm thử sai số và cơ chế xác minh/giải quyết nhầm lẫn phù hợp.

### 3.2. Tính ổn định và khả năng phân biệt phải được đánh đổi

Một tín hiệu quá phổ biến như “đang dùng một họ hệ điều hành” ít có khả năng phân biệt, nhưng có thể đủ để kiểm tra tương thích. Tổ hợp rất chi tiết có thể tăng khả năng liên kết các phiên nhưng cũng khiến người dùng khó thoát khỏi việc theo dõi. Đây là lý do cần hỏi **có thật sự cần nhận diện cùng thiết bị qua nhiều phiên không** trước khi thu thập các đặc điểm có độ phân biệt cao.

Fingerprint có thể là **deterministic** nếu thuật toán tạo cùng một mã từ cùng tập đầu vào, hoặc **probabilistic** nếu hệ thống ước lượng sự tương đồng dù vài tín hiệu thay đổi. Cả hai đều có sai số hoặc nguy cơ theo dõi; thuật ngữ deterministic không đồng nghĩa “xác định đúng người”.

## 4. Phân biệt fingerprint với những cơ chế gần giống

| Cơ chế | Nó là gì? | Có thể hỗ trợ gì? | Ranh giới quan trọng |
| --- | --- | --- | --- |
| **Session ID** | Mã gắn một phiên hoạt động | Xác thực phiên và bảo vệ tương tác | Không nên dùng làm mã theo dõi dài hạn qua các phiên |
| **Installation ID** | Mã ngẫu nhiên riêng cho một bản cài đặt/app | Vận hành, chống gian lận có giới hạn nếu cần | Có thể thay đổi khi cài lại; vẫn là dữ liệu có thể liên kết và cần chính sách lưu/xóa |
| **Advertising ID** | Định danh quảng cáo trong phạm vi hệ điều hành cho phép | Đo quảng cáo khi đáp ứng lựa chọn/chính sách | Có thể bị giới hạn, đặt lại hoặc không khả dụng; không được tìm cách tái tạo khi người dùng hạn chế theo dõi |
| **Account ID** | Định danh tài khoản do dịch vụ quản lý | Đăng nhập, phân quyền, xử lý nghiệp vụ | Một tài khoản có thể dùng nhiều thiết bị; không phải ID phần cứng |
| **Device fingerprint** | Mẫu kết hợp đặc điểm để phân biệt/liên kết thiết bị | Tín hiệu rủi ro, hoặc theo dõi tùy thiết kế | Có thể liên kết dù không có cookie/ID được cấp; rủi ro tái nhận diện |
| **Device/app attestation** | Bằng chứng do cơ chế nền tảng hỗ trợ về tính toàn vẹn của app hoặc môi trường | Phát hiện một số hình thức sửa đổi, tự động hóa hoặc giả mạo môi trường | Không khẳng định danh tính người dùng, không bảo đảm thiết bị hoàn toàn an toàn |
| **Địa chỉ IP** | Địa chỉ mạng máy chủ quan sát | Chống lạm dụng, chẩn đoán kết nối | Có thể chia sẻ/thay đổi, không phải định danh người hay thiết bị ổn định |

Không nên trộn các khái niệm để tạo ra một mã theo dõi không thể đặt lại. Ví dụ, khi advertising ID không khả dụng hoặc người dùng rút lại lựa chọn tracking, việc ghép thêm hàng chục tín hiệu thành fingerprint ổn định để tiếp tục phân biệt họ có thể đi ngược mục đích của lựa chọn quyền riêng tư và chính sách nền tảng.

### 4.1. Hash không tự biến fingerprint thành dữ liệu vô danh

Giả sử hệ thống ghép các đặc điểm thiết bị thành chuỗi, rồi tính SHA-256 và lưu giá trị hash. Nếu cùng đầu vào luôn tạo cùng hash, hệ thống vẫn có thể nối các phiên lại với nhau. Hơn nữa, nếu không gian đầu vào nhỏ hoặc đoán được, hash có thể bị thử lại. Hash không tự xóa khả năng liên kết hoặc suy luận.

Một cơ chế HMAC với khóa bí mật, phân tách theo mục đích và thời hạn xoay vòng có thể giảm một số nguy cơ so với hash công khai, nhưng **không tự tạo tính ẩn danh**. Mã còn liên kết được vẫn cần bảo vệ như dữ liệu cá nhân trong ngữ cảnh thích hợp. Không nên dùng mã hash thay cho đánh giá mục đích, căn cứ và yêu cầu quyền riêng tư.

## 5. Mục đích sử dụng quyết định kiến trúc

### 5.1. Chống gian lận và bảo vệ tài khoản

Một hệ thống có thể muốn biết liệu đăng nhập có diễn ra trong môi trường đáng ngờ, chẳng hạn thiết bị không đạt kiểm tra toàn vẹn, có lưu lượng tự động hóa hoặc vừa thay đổi đột ngột so với phiên hợp lệ trước đó. Mục tiêu thường là **đánh giá nguy cơ cho một giao dịch**, thay vì xây dựng lịch sử định danh thiết bị không giới hạn.

Các phương án nên xét từ ít xâm nhập đến nhiều hơn:

1. Quy tắc rate limit, phát hiện bất thường tại máy chủ và bảo vệ tài khoản theo phiên.
2. Xác thực tăng cường, passkey hoặc cơ chế xác minh giao dịch phù hợp.
3. Tín hiệu **app/device attestation** do nền tảng hỗ trợ để kiểm tra môi trường, không cố tạo mã định danh bền vững.
4. Chỉ khi vẫn thiếu khả năng phát hiện rủi ro, đánh giá nhu cầu thu thập một tập đặc điểm thiết bị có phạm vi và thời hạn rõ.

Cần kiểm thử tỷ lệ phát hiện, tỷ lệ nhầm, tác động tới người dùng và cách xử lý khi môi trường không hỗ trợ attestation. **Thất bại của phép kiểm tra rủi ro không nên mặc định được diễn giải thành hành vi gian lận** nếu chưa có bằng chứng và quy trình nghiệp vụ phù hợp.

### 5.2. Analytics sản phẩm

Nếu mục tiêu là biết số lần mở màn hình hoặc tỷ lệ hoàn thành đăng ký, các bộ đếm tổng hợp theo nhóm hoặc sự kiện giới hạn có thể đủ. Không nhất thiết phải gắn dấu vân tay ổn định để theo dõi mỗi người qua nhiều lần cài app.

Nếu cần liên kết tạm thời các bước trong một phiên, ưu tiên phạm vi liên kết ngắn, dễ kết thúc và không sử dụng lại cho quảng cáo hoặc mục đích ngoài dự kiến. Mọi sự kiện nên theo danh sách cho phép, tránh sao chép nội dung biểu mẫu, token, dữ liệu sức khỏe hoặc tin nhắn riêng tư.

### 5.3. Quảng cáo và theo dõi xuyên ứng dụng

Một fingerprint có khả năng nhận diện cùng thiết bị trên nhiều ứng dụng hoặc website có thể tạo hồ sơ hành vi vượt mong đợi của người dùng. Việc này có nguy cơ lớn hơn nhiều so với đếm tổng số lỗi ứng dụng. Không sử dụng lý do “chống gian lận” chung chung để thu thập một fingerprint rồi chia sẻ cho mạng quảng cáo hoặc kết hợp với dữ liệu ở các mục đích khác.

| Mục đích | Câu hỏi thiết kế | Lựa chọn dữ liệu cần cân nhắc |
| --- | --- | --- |
| An ninh đăng nhập | Có dấu hiệu rủi ro tại lần đăng nhập này không? | Điểm rủi ro ngắn hạn và chứng thực môi trường, hạn chế mã bền vững |
| Phát hiện bot | Tương tác này có bất thường không? | Tín hiệu tốc độ, rate limit, xác minh bổ sung |
| Chẩn đoán lỗi | Lỗi có gắn với phiên bản/loại môi trường nào? | Phiên bản ứng dụng, nhóm OS, loại lỗi, thống kê tổng hợp |
| Analytics hành trình | Người dùng thường dừng ở bước nào? | Sự kiện theo bước, chỉ số tổng hợp hoặc phiên ngắn hạn |
| Cá nhân hóa | Có thật cần nhớ sở thích theo người dùng không? | Lựa chọn chủ động và định danh tài khoản trong phạm vi cho phép |
| Quảng cáo đa ứng dụng | Có căn cứ và quyền lựa chọn thích hợp để liên kết qua ngữ cảnh không? | Đánh giá riêng; không tái tạo định danh thay thế khi bị hạn chế |

## 6. Các rủi ro quyền riêng tư đặc trưng

### 6.1. Theo dõi khó nhận biết

Cookie và định danh do nền tảng cấp có thể được quản lý hoặc đặt lại theo một số cơ chế. Fingerprinting từ các đặc điểm rời rạc có thể khó phát hiện và khó kiểm soát hơn đối với người dùng. Sự khó nhận biết khiến yêu cầu về minh bạch, giới hạn mục đích và lựa chọn phù hợp càng quan trọng.

**Không dùng fingerprint để lách quyền riêng tư**: nếu người dùng từ chối hoặc nền tảng hạn chế tracking, không tái lập cùng khả năng liên kết bằng tập tín hiệu khác rồi đổi tên thành “analytics kỹ thuật”.

### 6.2. Liên kết dữ liệu qua bối cảnh

Một SDK hoạt động ở nhiều ứng dụng có thể nhìn thấy nhiều bộ tín hiệu tương tự nhau. Khi SDK còn nhận event, thông tin tài khoản, quảng cáo hoặc vị trí, khả năng liên kết hành vi giữa các dịch vụ tăng lên. Việc một nhà cung cấp đặt domain hoặc cookie “first-party” không bảo đảm dữ liệu chỉ được sử dụng bởi doanh nghiệp đang vận hành ứng dụng.

### 6.3. Suy luận dữ liệu nhạy cảm

Tín hiệu vị trí gần đúng, thời điểm sử dụng, kiểu tương tác hoặc mối liên hệ giữa nhiều ứng dụng có thể dẫn đến suy luận về hoàn cảnh cá nhân. Ngay cả khi không thu thập trực tiếp thông tin thuộc nhóm nhạy cảm, kết quả phân tích có thể mang tính nhạy cảm tùy ngữ cảnh.

### 6.4. Phân biệt đối xử và sai số

Thiết bị cũ, môi trường hỗ trợ tiếp cận, mạng công cộng, VPN hoặc thiết bị chia sẻ có thể bị hệ thống đánh giá là khác thường. Nếu chỉ dựa vào fingerprint để từ chối dịch vụ, người dùng hợp lệ có thể gặp bất lợi. Cần đánh giá sai số trên nhóm thiết bị và hoàn cảnh sử dụng đa dạng, có đường xác minh thay thế và cơ chế xử lý khiếu nại.

### 6.5. Rò rỉ dữ liệu thô và khả năng tái nhận diện

Một pipeline fingerprint thường liên quan đến app, SDK, API, log, kho phân tích và dịch vụ chống gian lận. Nếu mỗi tầng lưu đầy đủ tín hiệu lâu dài, phạm vi dữ liệu bị lộ khi xảy ra sự cố có thể lớn hơn giá trị nghiệp vụ cần thiết. Hạn chế lưu nguyên tín hiệu, hạn chế xuất hàng loạt và áp cùng chính sách với các kho phụ là biện pháp thiết yếu.

## 7. Mô hình Privacy by Design cho thiết bị di động

Một quy trình thiết kế nên đi từ **câu hỏi nghiệp vụ → dữ liệu tối thiểu → cơ chế xử lý → quyền và vòng đời**, thay vì từ danh sách API có thể gọi.

| Quyết định | Câu hỏi cần trả lời | Ví dụ thực thi |
| --- | --- | --- |
| Xác định mục đích | Cần chống gian lận, chẩn đoán lỗi hay đo quảng cáo? | Tách các pipeline và chính sách |
| Tối thiểu hóa | Có cần nhận biết lại cùng thiết bị hay chỉ cần điểm rủi ro lúc này? | Ưu tiên tín hiệu thô xử lý tạm thời và điểm phân loại ngắn hạn |
| Độ chi tiết | Cần đúng model/phiên bản hay chỉ nhóm OS? | Dùng nhóm thiết bị, nhóm phiên bản, giảm độ phân biệt |
| Thời hạn | Bao lâu là đủ để điều tra hoặc thống kê? | TTL rõ và kiểm tra xóa trên kho phụ |
| Phạm vi | Có liên kết giữa ứng dụng, dịch vụ, tài khoản hoặc mục đích không? | Phân tách dữ liệu theo dịch vụ, tenant và mục đích |
| Quyền truy cập | Ai có thể xem tín hiệu thô, fingerprint hoặc điểm rủi ro? | Phân quyền theo trường, tách vai trò vận hành và điều tra |
| Minh bạch | Người dùng có biết nhóm dữ liệu và mục đích xử lý không? | Thông báo ngắn trong sản phẩm và chính sách chi tiết |
| Quyền người dùng | Làm thế nào nhận, đánh giá và thực hiện yêu cầu hợp lệ? | Cơ chế truy vấn, hạn chế, xóa/giải quyết ngoại lệ |
| Đánh giá tác động | Có thể theo dõi chéo bối cảnh, suy luận hoặc quyết định bất lợi không? | Đánh giá rủi ro và chọn biện pháp ít xâm nhập hơn |

Nếu có thể đạt mục tiêu mà **không tạo fingerprint**, đó là một lựa chọn kiến trúc hợp lệ. Một hệ thống chống gian lận có thể sử dụng sự kiện đăng nhập, giới hạn tốc độ và xác minh bổ sung; hệ thống phân tích có thể dùng bộ đếm thay vì hồ sơ thiết bị.

## 8. Thiết kế kiến trúc chống gian lận theo hướng giảm dữ liệu

Giả sử ứng dụng cần nhận biết lần đăng nhập có rủi ro cao. Phương án có thể dùng tín hiệu ngắn hạn và thông tin được kiểm tra tại server:

~~~mermaid
flowchart TD
    A[Mobile app gửi yêu cầu đăng nhập] --> B[API xác thực và giới hạn tốc độ]
    B --> C[Kiểm tra dữ liệu an ninh tối thiểu]
    C --> D[Kiểm tra attestation khi phù hợp]
    D --> E[Đánh giá rủi ro trong phiên]
    E --> F{Mức rủi ro?}
    F -->|Thấp| G[Cho phép theo quy trình]
    F -->|Cần xác minh| H[Xác minh bổ sung / hỗ trợ]
    F -->|Bất thường nghiêm trọng| I[Xử lý theo chính sách an ninh]
    E --> J[Nhật ký quyết định tối thiểu]
    J --> K[Lưu có giới hạn và xóa đúng hạn]
~~~

Tại điểm đánh giá rủi ro, không nhất thiết tạo một mã fingerprint ổn định. Ví dụ hệ thống có thể sử dụng:

- Số lần đăng nhập thất bại gần đây đối với tài khoản hoặc điểm cuối;
- Kết quả kiểm tra tính toàn vẹn ứng dụng khi có và cần thiết;
- Mức bất thường của phiên đăng nhập, được phân loại theo nhóm và không lưu lịch sử hành vi chi tiết;
- Thông tin thời điểm đăng nhập và trạng thái xác thực;
- Các dấu hiệu vận hành mà máy chủ đã có, được xử lý theo thời hạn an ninh được phê duyệt.

Không nên lấy toàn bộ danh sách ứng dụng đã cài, thông tin cảm biến liên tục, danh bạ hoặc đặc điểm phần cứng có độ nhận diện cao chỉ để giải quyết bài toán đếm số lần đăng nhập thất bại. Những nguồn dữ liệu đó còn có giới hạn kỹ thuật, quyền truy cập và nghĩa vụ riêng tùy nền tảng.

### 8.1. Ví dụ định dạng dữ liệu thay cho fingerprint bền vững

~~~json
{
  "eventType": "login_risk_assessment",
  "accountRef": "acct-42",
  "sessionRef": "session-short-lived",
  "appVersionGroup": "3.x",
  "platformGroup": "android",
  "integrityVerdict": "passed",
  "recentFailureBucket": "2-5",
  "decision": "step_up",
  "decisionReasonCode": "RECENT_FAILURES",
  "policyVersion": "risk-policy-2026-01"
}
~~~

Đây là **ví dụ mô hình dữ liệu**, không phải hợp đồng API chuẩn. accountRef, sessionRef và dữ liệu rủi ro vẫn có thể liên kết tới cá nhân. Không đồng nhất việc giảm độ chi tiết với ẩn danh hóa hoàn toàn. Trường lý do nên là mã được kiểm soát, không chứa nội dung tự do có thể lộ dữ liệu nhạy cảm.

### 8.2. Ví dụ TypeScript: chính sách nhận tín hiệu tối thiểu

Ví dụ dưới đây chỉ minh họa một bước kiểm tra và tính mức cần xác minh. Nó không tạo fingerprint, không duy trì định danh thiết bị và không cho phép client tự quyết định mức rủi ro.

~~~ts
type PlatformGroup = "ios" | "android" | "other";
type IntegrityVerdict = "passed" | "failed" | "unavailable";

type ClientContext = {
  platformGroup?: unknown;
  appVersionGroup?: unknown;
};

type TrustedServerSignals = {
  integrityVerdict: IntegrityVerdict; // Đã được server xác minh
  recentFailureCount: number;        // Đếm bởi server trong cửa sổ ngắn
};

type RiskDecision = {
  action: "allow" | "step_up";
  reasonCode: "NONE" | "INTEGRITY" | "RECENT_FAILURES";
};

const allowedPlatforms = new Set<PlatformGroup>([
  "ios", "android", "other"
]);

function parseClientContext(raw: unknown): {
  platformGroup: PlatformGroup;
  appVersionGroup: string;
} {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Invalid client context");
  }
  const data = raw as ClientContext;
  if (
    typeof data.platformGroup !== "string" ||
    !allowedPlatforms.has(data.platformGroup as PlatformGroup) ||
    typeof data.appVersionGroup !== "string" ||
    !/^[0-9]{1,2}\.x$/.test(data.appVersionGroup)
  ) {
    throw new Error("Unsupported client context");
  }
  return {
    platformGroup: data.platformGroup as PlatformGroup,
    appVersionGroup: data.appVersionGroup
  };
}

function decideLoginRisk(
  client: ReturnType<typeof parseClientContext>,
  server: TrustedServerSignals
): RiskDecision {
  // Client context được dùng phục vụ tương thích/đo chất lượng,
  // không coi là bằng chứng danh tính hoặc thiết bị đáng tin.
  void client;
  if (server.integrityVerdict === "failed") {
    return { action: "step_up", reasonCode: "INTEGRITY" };
  }
  if (server.recentFailureCount >= 5) {
    return { action: "step_up", reasonCode: "RECENT_FAILURES" };
  }
  return { action: "allow", reasonCode: "NONE" };
}
~~~

Để triển khai thật, server phải xác minh chứng thực theo cơ chế nền tảng và ràng buộc với request/phiên phù hợp, bảo vệ chống replay, giới hạn tốc độ, quản lý lỗi, xử lý trường hợp không hỗ trợ và bảo vệ quyền của người dùng hợp lệ. Quyết định step-up là bước xác minh bổ sung; không nên tự động đồng nhất mọi trường hợp không có attestation với thiết bị gian lận. Việc client khai báo nhóm nền tảng không phải bằng chứng xác minh danh tính.

Trong thực tế, lưu trữ bộ đếm đăng nhập có thể yêu cầu khóa liên kết theo tài khoản hoặc ngữ cảnh. Khóa đó cũng phải có mục đích, giới hạn thời gian và phân quyền; ví dụ trên chỉ mô tả đánh giá sau khi đã có tín hiệu đáng tin từ server.

## 9. Attestation có thay thế fingerprint không?

Các cơ chế attestation của nền tảng có thể giúp ứng dụng đánh giá một số thuộc tính về tính toàn vẹn của ứng dụng, khóa mật mã hoặc môi trường thiết bị. Chẳng hạn, hệ sinh thái Android và iOS có các cơ chế hỗ trợ xác minh tính toàn vẹn hoặc chứng thực ứng dụng. Tính năng, yêu cầu tích hợp và chính sách sử dụng thay đổi theo phiên bản nền tảng, vì vậy tài liệu kỹ thuật hiện hành của nhà cung cấp là nguồn cần kiểm tra khi triển khai.

**Attestation không tương đương fingerprint**:

- Mục tiêu chính là cung cấp **bằng chứng hoặc đánh giá tính toàn vẹn** cho một request/ngữ cảnh.
- Nó không có nghĩa người dùng đã được xác định danh tính.
- Kết quả hợp lệ không bảo đảm không có gian lận; kết quả thiếu hoặc thất bại không chứng minh người dùng xấu.
- Nếu nhà phát triển chuyển attestation thành một hệ thống định danh lâu dài, họ vẫn phải đánh giá tác động riêng tư của dữ liệu liên kết đó.

Khi nhu cầu chỉ là đánh giá tính toàn vẹn, hãy cân nhắc sử dụng kết quả cần thiết cho quyết định theo phiên, thay vì thu gom thêm dấu hiệu phần cứng để tạo fingerprint bền vững.

## 10. Phạm vi quyền, SDK và dữ liệu chia sẻ

### 10.1. SDK có thể tạo luồng dữ liệu ngoài dự kiến

Ứng dụng di động thường tích hợp SDK cho analytics, chống gian lận, quảng cáo, crash reporting và thông báo. Một SDK có thể tự thu thập thuộc tính thiết bị hoặc gửi request ngay khi khởi tạo, dù mã ứng dụng chưa gọi hàm track rõ ràng.

Những câu hỏi nên đặt cho mỗi SDK:

1. SDK thu thập chính xác trường nào, ở thời điểm nào và thông qua API nào?
2. Dữ liệu được gửi tới domain, tổ chức hoặc nhà thầu phụ nào?
3. SDK có tạo ID bền vững hoặc phối hợp tín hiệu để nhận diện lại phiên không?
4. Dữ liệu được sử dụng chỉ theo chỉ dẫn của đơn vị vận hành hay cho mục đích riêng/các khách hàng khác?
5. Nếu hoạt động cần lựa chọn hoặc đồng ý, SDK có thể trì hoãn **toàn bộ** thu thập trước khi người dùng đưa ra lựa chọn không?
6. Khi người dùng rút lại, SDK có thực sự dừng gửi dữ liệu; dữ liệu cũ được xử lý theo quy trình nào?
7. Có cơ chế hạn chế thu thập, giới hạn lưu, xóa và phối hợp xử lý yêu cầu về dữ liệu cá nhân không?

Với SDK chạy trong process của app, việc chỉ bỏ một màn hình hoặc tắt một nút không đủ để chứng minh thu thập đã ngừng. Cần xác minh request và dữ liệu thực tế trên môi trường kiểm thử.

### 10.2. Quyền của hệ điều hành không phải giấy phép dùng dữ liệu vô hạn

Ứng dụng được cấp quyền truy cập một khả năng thiết bị không có nghĩa có thể dùng dữ liệu đó cho mọi mục đích. Ví dụ, quyền cần thiết để thực hiện một tính năng định vị không tự động cho phép đưa lịch sử vị trí vào hệ thống fingerprint hoặc chia sẻ với mạng quảng cáo.

Ngược lại, một số thông tin có thể quan sát mà không bật popup cấp quyền vẫn có thể là dữ liệu cá nhân. Cần xem cả cơ sở xử lý, minh bạch, lựa chọn của người dùng và chính sách cửa hàng ứng dụng/hệ điều hành. Không dùng cơ chế vượt rào hoặc định danh phần cứng bị hạn chế để thay thế định danh người dùng đã chọn không cung cấp.

## 11. Đồng ý, minh bạch và giới hạn mục đích

Không có một kết luận pháp lý áp dụng cho mọi quốc gia rằng “chống gian lận luôn được miễn đồng ý” hay “mọi fingerprint đều bắt buộc xin đồng ý”. Nghĩa vụ thực tế phụ thuộc vào mục đích, dữ liệu, khả năng theo dõi, truy cập/lưu thông tin trên thiết bị, vai trò các bên, luật và chính sách nền tảng áp dụng.

Trong thiết kế, cần:

- **Xác định mục đích cụ thể:** bảo vệ đăng nhập, chống gian lận giao dịch, chẩn đoán lỗi, đo hành vi hay quảng cáo là các mục đích khác nhau.
- **Xác định căn cứ xử lý phù hợp:** phối hợp với đơn vị bảo vệ dữ liệu và pháp chế khi cần; ghi lại lý do thu thập từng nhóm tín hiệu.
- **Thông báo dễ hiểu:** mô tả nhóm dữ liệu thiết bị, mục đích, các bên nhận, nguyên tắc lưu giữ, lựa chọn khả dụng và quyền của chủ thể dữ liệu.
- **Tách chức năng:** không dùng fingerprint chống gian lận để quảng cáo hoặc profiling sản phẩm chỉ vì dữ liệu đã có sẵn.
- **Thực thi lựa chọn:** khi cần đồng ý, không kích hoạt thu thập trước khi có đồng ý hợp lệ; tôn trọng từ chối/rút lại tại cả SDK, API và pipeline phía server.
- **Đánh giá yêu cầu của người dùng:** khi có yêu cầu truy cập, phản đối, hạn chế hoặc xóa hợp lệ, xác định dữ liệu đang giữ, căn cứ tiếp tục lưu và trách nhiệm phối hợp với nhà cung cấp.

Đối với các quyết định có ảnh hưởng lớn tới người dùng, cần có cơ chế giải thích phù hợp về lý do yêu cầu xác minh bổ sung, đường hỗ trợ và cách sửa kết luận nhầm mà không làm lộ thuật toán phát hiện gian lận ở mức cho phép bị lạm dụng.

## 12. Lưu giữ, xoay vòng và xóa dữ liệu fingerprint

Retention phải được thiết kế ngay từ lúc chọn tín hiệu. Không nên lưu dài hạn các dữ liệu thô chỉ để “có thể phân tích sau”. Tùy mục đích, hệ thống có thể chỉ cần điểm rủi ro ngắn hạn hoặc bản tổng hợp theo phiên, thay vì lịch sử từng đặc điểm trong nhiều tháng.

| Loại dữ liệu | Mục đích ví dụ | Cách xử lý nên cân nhắc |
| --- | --- | --- |
| Tín hiệu thô phát sinh khi xác minh | Tính kết quả đánh giá cho request | Xử lý trong bộ nhớ, tránh ghi log, xóa khi không còn cần |
| Điểm rủi ro theo phiên | Quyết định xác minh bổ sung | Hạn ngắn gắn với phiên hoặc kỳ xử lý sự cố đã phê duyệt |
| Kết quả attestation | Kiểm tra tính toàn vẹn tại thời điểm nhất định | Chỉ giữ thuộc tính/nhãn thực sự cần; tránh tái sử dụng làm ID lâu dài |
| Mã định danh trong phạm vi ứng dụng | Liên kết phục vụ mục đích hợp lệ | Dễ đặt lại/kết thúc, phân tách mục đích, không chia sẻ xuyên ứng dụng ngoài phạm vi |
| Audit sự kiện an ninh | Giải trình thao tác và điều tra | Giữ mã sự kiện, kết quả, thời điểm; áp chính sách retention riêng |
| Bản tổng hợp thống kê | Theo dõi xu hướng lỗi và gian lận | Kiểm tra nguy cơ tái nhận diện của nhóm nhỏ, xóa khi hết mục đích |

Nếu tổ chức chọn thời hạn cụ thể như 24 giờ cho tín hiệu phiên hoặc 30 ngày cho bản ghi rủi ro, đó phải là **quyết định có cơ sở trong chính sách**. Các mốc trên không phải thời hạn bắt buộc hay mặc định cho mọi tổ chức. Một log liên quan điều tra hoặc nghĩa vụ lưu giữ có thể có hạn khác, nhưng ngoại lệ cần phạm vi hẹp, căn cứ và quy trình rà soát.

### 12.1. Xóa phải bao phủ toàn bộ bản sao

Khi đến hạn hoặc có yêu cầu xóa hợp lệ, cần xem xét:

- Kho dữ liệu chính, cache, index tìm kiếm và bản ghi phân tích;
- Dữ liệu ở hệ thống vendor/SDK, nhà thầu phụ và bản xuất;
- Log API, hệ thống giám sát, crash reporting và dữ liệu gỡ lỗi;
- Kho sao lưu và khả năng dữ liệu xuất hiện trở lại khi restore;
- Mã liên kết giữa fingerprint, account, session, giao dịch hoặc mục đích xử lý khác.

Ẩn một fingerprint khỏi giao diện không đồng nghĩa xóa. Việc xóa ID ở một bảng cũng chưa đủ nếu điểm rủi ro, sự kiện chi tiết và bản sao vẫn có thể nối ngược về cùng người. Cần có cơ chế đối soát việc xóa theo phạm vi, và chứng cứ xóa không nên chứa lại dữ liệu thô.

### 12.2. Xoay khóa và rút ngắn khả năng liên kết

Nếu có lý do hợp lệ để dùng pseudonymous token, thiết kế nên cân nhắc giới hạn token theo ứng dụng/mục đích, không để một khóa chung liên kết mọi dịch vụ, có TTL và quy trình xoay khóa. Tuy nhiên, việc xoay token không xóa dữ liệu cũ hoặc các mối liên kết đã hình thành ở hệ thống downstream. Phải kết hợp với hạn lưu, phân quyền và quy trình xóa.

## 13. Phân quyền và bảo vệ hệ thống xử lý fingerprint

Không phải mọi kỹ sư, nhân viên hỗ trợ hoặc hệ thống phân tích đều cần xem tập tín hiệu thô. Có thể tổ chức quyền theo cấp:

| Vai trò | Dữ liệu có thể cần | Dữ liệu không nên mặc định nhận |
| --- | --- | --- |
| Dịch vụ ra quyết định an ninh | Tín hiệu tối thiểu trong phiên, kết quả rủi ro | Toàn bộ lịch sử tương tác đa ứng dụng |
| Nhân viên hỗ trợ | Kết quả yêu cầu xác minh và mã lý do phù hợp | Fingerprint chi tiết, đặc điểm thiết bị có thể nhận diện |
| Nhóm điều tra được ủy quyền | Dữ liệu có phạm vi, thời gian và vụ việc xác định | Truy cập không hạn chế vào mọi thiết bị/mọi khách hàng |
| Nhóm sản phẩm | Báo cáo đã tổng hợp và nhóm thống kê đủ lớn | ID thiết bị hoặc hành trình cá nhân nếu không cần |
| Nhà cung cấp dịch vụ | Chỉ dữ liệu được xác định theo hợp đồng và mục đích | Dữ liệu dùng cho profiling, kết hợp chéo bối cảnh trái phạm vi |

Mọi API đọc, truy vấn, xuất dữ liệu và event stream cần kiểm tra quyền theo đối tượng, mục đích và trường dữ liệu. Dữ liệu nhạy cảm cần mã hóa khi truyền/lưu, kiểm soát truy cập, theo dõi truy vấn hàng loạt và hạn chế log giá trị thô.

Đặc biệt, audit log nên ghi **ai đã truy cập tập tín hiệu nào, vào lúc nào, theo mã vụ việc hoặc mục đích gì, kết quả ra sao**, nhưng không sao chép fingerprint chi tiết hoặc dữ liệu nhận diện vào chính log.

## 14. Đánh giá tác động quyền riêng tư

Với hoạt động fingerprint có thể liên kết bền vững, theo dõi giữa các dịch vụ, xử lý dữ liệu quy mô lớn hoặc hỗ trợ quyết định ảnh hưởng đáng kể tới người dùng, cần cân nhắc đánh giá tác động quyền riêng tư theo điều kiện áp dụng.

Một bản đánh giá thực tế nên trả lời:

1. **Sự cần thiết:** có cách đạt mục tiêu bằng session, attestation, rate limit, xác minh giao dịch hoặc số liệu tổng hợp không?
2. **Tính tương xứng:** lợi ích đo được có tương xứng với mức độ liên kết cá nhân và thu thập tín hiệu không?
3. **Khả năng nhận diện:** tín hiệu nào làm tăng entropy, có thể kết hợp với tài khoản, dữ liệu mạng, quảng cáo hay vị trí không?
4. **Các bên tham gia:** SDK/vendor nào có quyền truy cập; họ có dùng dữ liệu cho mục đích riêng hoặc kết hợp chéo khách hàng không?
5. **Quyền và sự lựa chọn:** người dùng được thông báo gì, có thể từ chối/rút lại trong những trường hợp nào, yêu cầu của họ được giải quyết thế nào?
6. **Tác động khi sai:** ai có thể bị đánh giá nhầm, từ chối dịch vụ, bị theo dõi quá mức hoặc bị suy luận thông tin nhạy cảm?
7. **Vòng đời:** dữ liệu thô và dữ liệu dẫn xuất ở đâu, trong bao lâu, xóa/khôi phục/đối soát thế nào?
8. **Biện pháp giảm rủi ro:** giảm trường, giảm độ chi tiết, giới hạn mục đích, phân quyền, kiểm thử sai số, giám sát bất thường, kiểm toán bên cung cấp.

Việc triển khai SDK mới hoặc bật tính năng thu thập tự động là một thay đổi đáng xem xét lại, vì nó có thể mở rộng luồng dữ liệu mà đội sản phẩm trước đó chưa thu thập.

## 15. Tình huống thực hành

### Tình huống A: bảo vệ đăng nhập của ứng dụng ngân hàng

**Mục tiêu:** giảm tấn công tự động và chiếm đoạt tài khoản khi người dùng đăng nhập từ môi trường mới.

**Thiết kế ban đầu:** SDK thu thập nhiều thuộc tính thiết bị, tạo fingerprint bền vững, gửi cho nhà cung cấp ngoài và lưu cùng tài khoản không có thời hạn rõ. Khi fingerprint không khớp, hệ thống khóa tài khoản ngay.

**Vấn đề:** dữ liệu có thể bị liên kết lâu dài; thay thiết bị hoặc cập nhật phần mềm gây sai số; quyền riêng tư của người dùng và các bên nhận chưa được làm rõ. Khóa tài khoản chỉ từ một tín hiệu có thể gây hại cho người dùng hợp lệ.

**Thiết kế cải tiến:**

1. Ghi rõ sự kiện cần ngăn chặn và chỉ số đo hiệu quả: số vụ chiếm đoạt tài khoản được ngăn, tỷ lệ yêu cầu xác minh bổ sung nhầm và tỷ lệ xử lý thành công.
2. Ưu tiên rate limit, phát hiện bất thường theo phiên/tài khoản và attestation khi phù hợp.
3. Nếu cần thêm tín hiệu thiết bị, chỉ thu tập nhỏ có mục đích, không tạo mã ổn định xuyên ứng dụng và giới hạn lưu tín hiệu thô.
4. Dùng đánh giá rủi ro để **yêu cầu xác minh bổ sung**, không khẳng định fingerprint không khớp đồng nghĩa gian lận.
5. Phân quyền dữ liệu, kiểm tra bên nhận, có cơ chế người dùng được hỗ trợ khi đánh giá nhầm.
6. Theo dõi sai số theo nhóm thiết bị, phiên bản ứng dụng, tình trạng mạng và người dùng chia sẻ thiết bị.
7. Thiết lập lịch xóa và rà soát lại khi phát sinh tính năng, nhà cung cấp hoặc nghĩa vụ mới.

### Tình huống B: SDK analytics nhận diện người dùng sau khi từ chối tracking

**Bối cảnh:** một ứng dụng giải trí cho người dùng từ chối theo dõi quảng cáo. SDK vẫn gộp loại thiết bị, múi giờ, đặc điểm hiển thị và thông số kết nối thành fingerprint để liên kết với các ứng dụng khác.

**Vấn đề:** không có advertising ID không có nghĩa hoạt động này trở thành ẩn danh. Việc tiếp tục liên kết chéo ứng dụng có thể đi ngược lựa chọn của người dùng, chính sách nền tảng và nghĩa vụ pháp lý áp dụng.

**Cách xử lý:** tách riêng analytics sản phẩm và quảng cáo; kiểm kê dữ liệu SDK thực gửi; tắt thu thập cần đồng ý khi chưa được phép; chuyển sang thống kê tổng hợp khi đủ; xác minh rút lại lựa chọn chặn được cả client và server; phối hợp xử lý dữ liệu cũ và kiểm soát vendor.

### Câu hỏi tự đánh giá

1. Một ứng dụng chỉ lưu hash SHA-256 của tổ hợp thuộc tính thiết bị. Có thể kết luận dữ liệu đã ẩn danh không? Vì sao?
2. Một IP và loại điện thoại trùng nhau có đủ để khẳng định hai lần đăng nhập thuộc cùng người không?
3. Nếu mục tiêu chỉ là phát hiện bot tại bước đăng nhập, có cần tạo fingerprint tồn tại hàng năm không?
4. Người dùng rút lại đồng ý quảng cáo, nhưng SDK vẫn tính fingerprint phục vụ liên kết chéo ứng dụng. Điểm nào trong thiết kế cần thay đổi?
5. Nếu hệ thống khôi phục backup khiến fingerprint đã xóa quay lại, chính sách retention đã được thực thi đầy đủ chưa?
6. Vì sao tín hiệu attestation tốt vẫn không chứng minh người đang sử dụng thiết bị là chủ tài khoản?

## 16. Checklist kiểm thử trước khi phát hành

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Mục đích | Mỗi tín hiệu đều có lý do nghiệp vụ rõ và người phê duyệt |
| Tối thiểu hóa | Không thu cảm biến, danh bạ, định danh phần cứng hoặc thuộc tính có độ phân biệt cao khi không cần |
| Phạm vi | Không dùng dữ liệu chống gian lận cho quảng cáo hoặc chia sẻ xuyên ứng dụng ngoài mục đích/căn cứ |
| Thực thi lựa chọn | Khi cần đồng ý, SDK và server không thu/gửi trước khi đồng ý; từ chối và rút lại được tôn trọng |
| API và SDK | Kiểm tra request thật, domain nhận, trường tự động thu thập và luồng nền |
| Độ tin cậy | Có số liệu false positive, false negative, fingerprint drift; quyết định quan trọng có xác minh thay thế |
| Attestation | Server xác minh kết quả, chống replay theo cơ chế phù hợp; không hiểu kết quả như bằng chứng danh tính |
| Hash/token | Không gọi mã hash là vô danh nếu vẫn liên kết được; token có phạm vi và hạn rõ |
| Quyền truy cập | Truy vấn, export, log và dashboard đều giới hạn quyền theo mục đích |
| Retention | Thời hạn cho dữ liệu thô, điểm rủi ro, mã liên kết, log và bản sao được ghi thành chính sách |
| Xóa | Xử lý kho gốc, index, cache, backup, vendor và dữ liệu dẫn xuất trong phạm vi áp dụng |
| Minh bạch | Thông báo nhóm dữ liệu, mục đích, bên nhận và quyền của người dùng dễ hiểu |
| Đánh giá tác động | Có xem xét theo dõi chéo bối cảnh, sai số, dữ liệu nhạy cảm và biện pháp giảm rủi ro |
| Vận hành | Giám sát SDK thay đổi trường thu thập, tỷ lệ yêu cầu xác minh nhầm và tác vụ xóa lỗi |

### Gợi ý kiểm thử có thể tái hiện

1. Cài ứng dụng thử nghiệm trên thiết bị sạch; ghi lại request và dữ liệu SDK ở trạng thái chưa chọn hoặc từ chối hoạt động tracking khi quy định yêu cầu lựa chọn.
2. Thực hiện thao tác đăng nhập hợp lệ, thất bại và xác minh bổ sung; kiểm tra xem chỉ có tín hiệu cần thiết được xử lý và không ghi payload thô vào log.
3. Thay đổi mạng, cập nhật phiên bản ứng dụng hoặc dùng thiết bị có đặc điểm phổ biến; quan sát tỷ lệ cảnh báo nhầm và đường hỗ trợ.
4. Rút lại lựa chọn analytics/quảng cáo; kiểm tra cả request foreground, background, WebView và luồng server-side.
5. Đối soát dữ liệu thử nghiệm đã hết hạn ở kho chính, công cụ phân tích, vendor và quá trình restore backup.
6. Kiểm tra người dùng không có quyền không thể tìm kiếm hay xuất fingerprint thô qua API, dashboard, truy vấn hỗ trợ hoặc log.

## 17. Ghi nhớ

- **Fingerprint là sự kết hợp tín hiệu để liên kết hoặc phân biệt thiết bị; không phải danh tính chắc chắn của một người.**
- **Không có cookie hay chỉ lưu hash không đồng nghĩa dữ liệu đã ẩn danh.** Tổ hợp đặc điểm vẫn có thể theo dõi hoặc tái nhận diện.
- **An ninh thiết bị và quảng cáo là các mục đích khác nhau.** Mọi lần tái sử dụng hoặc chia sẻ dữ liệu đều cần căn cứ và đánh giá riêng.
- **Ưu tiên phương án ít dữ liệu:** rate limit, attestation phù hợp, xác minh bổ sung, tín hiệu ngắn hạn và thống kê tổng hợp có thể đủ cho nhiều mục tiêu.
- **Privacy by Design phải theo toàn bộ vòng đời:** thu thập tối thiểu, minh bạch, tôn trọng lựa chọn, kiểm soát SDK và phân quyền, hạn lưu, xóa và giải quyết quyền của chủ thể dữ liệu.
