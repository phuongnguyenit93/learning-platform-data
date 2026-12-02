# Định danh trực tuyến và dấu vết số

> **Chương:** Dữ liệu cá nhân  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Hiểu các loại định danh trên web, ứng dụng di động và hệ thống phía máy chủ; cách chúng tạo ra dấu vết số, được liên kết thành hồ sơ cá nhân và phải được bảo vệ trong toàn bộ vòng đời dữ liệu.

Khi một người truy cập trang web, ứng dụng có thể ghi nhận thiết bị, thời gian, trang đã mở, thao tác và một mã phiên. Một bản ghi đơn lẻ có thể chỉ trông như dữ liệu kỹ thuật. Nhưng khi nhiều bản ghi được nối qua cookie, tài khoản, địa chỉ IP hoặc mã quảng cáo, chúng có thể kể lại hành vi của một người: họ đọc gì, tìm kiếm gì, mua gì, đến đâu và hoạt động vào thời điểm nào.

Vì vậy, **định danh trực tuyến** không chỉ là tên đăng nhập hoặc địa chỉ email. Nó còn bao gồm những giá trị giúp **nhận ra, phân biệt, theo dõi hoặc liên kết** các lần tương tác trong môi trường số. **Dấu vết số** là tập hợp thông tin được tạo ra hoặc để lại qua các tương tác đó, dù người dùng chủ động cung cấp hay hệ thống tự ghi nhận.

Bài học thuộc mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, đặt việc hiểu định danh và dấu vết số trong mục tiêu rộng hơn: xác định mục đích xử lý dữ liệu cá nhân, hạn chế thu thập, thông báo minh bạch, thiết kế theo Privacy by Design, quản lý chia sẻ và lưu giữ, hỗ trợ quyền của chủ thể dữ liệu, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **danh tính**, **định danh trực tuyến**, **thuộc tính**, **dấu vết số chủ động** và **dấu vết số thụ động**.
2. Nhận diện những định danh thường gặp ở web, thiết bị di động, API, nhật ký hệ thống và công cụ phân tích.
3. Giải thích vì sao dữ liệu không có họ tên vẫn có thể liên quan đến một cá nhân; phân biệt **giả danh** với **ẩn danh**.
4. Mô tả cách các bản ghi được liên kết theo phiên, theo thiết bị, theo tài khoản hoặc giữa nhiều bên nhận dữ liệu.
5. Đánh giá rủi ro từ việc theo dõi, lập hồ sơ hành vi, tái nhận diện, chia sẻ dữ liệu và lưu giữ quá lâu.
6. Đề xuất biện pháp Privacy by Design để kiểm soát định danh và dấu vết số trong một tính năng cụ thể.

## 2. Những khái niệm nền tảng

### 2.1. Danh tính, định danh và thuộc tính

**Danh tính** là tập hợp đặc điểm giúp xác định một người trong một bối cảnh. **Định danh (identifier)** là giá trị dùng để tham chiếu, phân biệt hoặc nhận ra một đối tượng; đối tượng có thể là người, tài khoản, trình duyệt, thiết bị hoặc phiên làm việc. **Thuộc tính (attribute)** mô tả đặc điểm của đối tượng, chẳng hạn ngôn ngữ ứng dụng, nhóm tuổi, khu vực, loại thiết bị hay loại sản phẩm đã xem.

Một định danh có thể không nói ra tên người dùng nhưng vẫn đủ để gắn các sự kiện với cùng một hồ sơ. Ngược lại, một thuộc tính như “khu vực sinh sống” có thể trở thành yếu tố nhận diện khi kết hợp cùng những thuộc tính hiếm khác.

Ví dụ:

- **Email cá nhân:** thường vừa phục vụ liên lạc, vừa có thể trực tiếp nhận diện một người.
- **Mã tài khoản:** không chứa họ tên nhưng có thể liên kết với hồ sơ đăng ký.
- **Session ID:** phân biệt một phiên đăng nhập; có thể liên kết nhiều thao tác trong phiên, và trong một số cơ chế còn là thông tin xác thực nhạy cảm.
- **Địa chỉ IP:** tham gia định tuyến kết nối và xuất hiện trong log; không tự động tương ứng một-một với một người.
- **Mã định danh ứng dụng hoặc cookie:** có thể giúp nhận ra cùng một trình duyệt hay bản cài ứng dụng trong một khoảng thời gian.
- **Dữ liệu vị trí, lịch sử xem sản phẩm:** thường là thuộc tính hoặc sự kiện, nhưng khi đủ chi tiết vẫn có thể giúp nhận diện một cá nhân.

**Điểm cần nhớ:** Không kết luận “không phải dữ liệu cá nhân” chỉ vì một trường không chứa tên. Cần đánh giá cả khả năng nhận diện trực tiếp, nhận diện gián tiếp và việc kết hợp với dữ liệu khác trong bối cảnh thực tế.

### 2.2. Dấu vết số chủ động và thụ động

| Loại | Cách hình thành | Ví dụ | Lưu ý quyền riêng tư |
| --- | --- | --- | --- |
| **Chủ động** | Người dùng chủ ý nhập, đăng tải hoặc thực hiện thao tác có thể quan sát | Điền biểu mẫu, bình luận, đánh giá sản phẩm, công khai hồ sơ, đánh dấu yêu thích | Chủ động tạo thông tin không có nghĩa là cho phép mọi cách tái sử dụng hay mọi thời hạn lưu |
| **Thụ động** | Hệ thống ghi nhận trong quá trình dùng dịch vụ, đôi khi người dùng ít nhận ra | IP trong access log, thời điểm mở ứng dụng, sự kiện cuộn trang, cookie, telemetry, dữ liệu lỗi | Cần xem xét tính minh bạch, mục đích và mức cần thiết của từng luồng thu thập |
| **Được suy luận** | Do tổ chức hoặc thuật toán kết hợp thông tin để tạo ra nhận định mới | Phân nhóm sở thích, dự đoán nhu cầu, đánh giá nguy cơ rời bỏ, ước đoán nơi ở | Có thể ảnh hưởng đáng kể đến người dùng dù họ chưa từng trực tiếp khai báo nhận định đó |

Việc phân loại chủ động/thụ động mô tả **nguồn phát sinh**, không tự quyết định tính hợp pháp hoặc mức rủi ro. Một sự kiện bấm nút do người dùng chủ động tạo ra vẫn có thể bị hệ thống thu thập và chia sẻ theo cách họ không biết.

### 2.3. Ba đặc tính làm định danh có giá trị theo dõi

Để đánh giá một định danh, nên trả lời ba câu hỏi:

1. **Khả năng phân biệt (uniqueness):** Giá trị giúp tách một người, một tài khoản hoặc thiết bị khỏi bao nhiêu đối tượng khác? Một giá trị càng hiếm, khả năng liên kết càng đáng chú ý.
2. **Tính bền vững (persistence):** Giá trị tồn tại trong một yêu cầu, một phiên, nhiều tuần hay nhiều năm? Định danh dài hạn thường thuận lợi cho việc dựng lịch sử hành vi.
3. **Khả năng liên kết (linkability):** Có thể dùng giá trị đó, hoặc bảng ánh xạ liên quan, để nối sự kiện qua thời gian, thiết bị, dịch vụ hoặc nhà cung cấp hay không?

Một định danh không cần duy nhất toàn cầu mới có thể xâm phạm quyền riêng tư. Ví dụ, mã chỉ phân biệt trong một ứng dụng vẫn có thể liên kết nhiều năm tương tác của cùng một tài khoản.

## 3. Các định danh trực tuyến thường gặp

### 3.1. Định danh tài khoản và xác thực

| Loại | Vai trò phổ biến | Rủi ro và lưu ý |
| --- | --- | --- |
| Username, email, số điện thoại | Đăng ký, đăng nhập, liên lạc và khôi phục tài khoản | Dễ liên kết dữ liệu giữa các nguồn; dễ bị dùng cho lừa đảo khi lộ |
| User ID nội bộ | Tra cứu hồ sơ, phân quyền, liên kết đơn hàng và sự kiện | Dù không có tên, người quản trị hoặc hệ thống khác có thể ánh xạ trở lại cá nhân |
| Session ID và access token | Giữ trạng thái phiên, xác thực yêu cầu | Có thể là bí mật bảo mật; không đưa vào URL, log, công cụ phân tích hoặc báo cáo |
| Mã khách hàng, mã hội viên | Kết nối giao dịch và quyền lợi thành viên | Có thể trở thành định danh theo dõi dài hạn nếu chia sẻ ngoài mục đích ban đầu |

**Không trộn lẫn định danh và quyền truy cập.** Biết một User ID không được tự động cho phép xem hồ sơ tương ứng. API phải kiểm tra người gọi có quyền với từng tài nguyên; token phải được quản lý như thông tin nhạy cảm. Rủi ro an ninh có thể chuyển thành rủi ro quyền riêng tư nếu kẻ khác đọc hoặc suy ra lịch sử người dùng.

### 3.2. Cookie và lưu trữ trong trình duyệt

**Cookie** là dữ liệu nhỏ mà máy chủ hoặc mã chạy trong trình duyệt có thể dùng để duy trì trạng thái, tùy cơ chế và giới hạn của trình duyệt. Cookie có thể phục vụ phiên đăng nhập, lựa chọn ngôn ngữ, giỏ hàng, đo lường hoặc nhận diện lặp lại. Ngoài cookie còn có các hình thức lưu trạng thái như local storage; chúng có thuộc tính kỹ thuật và kiểm soát truy cập khác nhau.

- **Cookie bên thứ nhất (first-party)** thường gắn với ngữ cảnh trang/dịch vụ mà người dùng đang truy cập. Nó vẫn có thể dùng để theo dõi hành vi trong dịch vụ đó.
- **Cookie bên thứ ba (third-party)** xuất hiện trong ngữ cảnh mà tài nguyên từ miền khác được nhúng hoặc gọi. Khả năng lưu và truy cập cookie loại này phụ thuộc vào chính sách trình duyệt, thiết lập người dùng và cơ chế phân vùng/chặn theo dõi.
- **Cookie phiên** thường gắn với một phiên sử dụng; **cookie bền vững** có thời gian tồn tại được cấu hình. Thời gian sống kỹ thuật không đồng nghĩa dữ liệu liên quan ở máy chủ cũng được xóa cùng lúc.

Không nên kết luận “bên thứ nhất là an toàn về riêng tư” hoặc “đã chặn cookie bên thứ ba là không thể theo dõi”. Phân tích phía máy chủ, mã tài khoản, dữ liệu truyền trong yêu cầu và các cơ chế nhận diện khác vẫn có thể tạo dấu vết.

### 3.3. Địa chỉ IP và thông tin kết nối

Địa chỉ IP thường hiện diện khi thiết bị kết nối đến dịch vụ và có thể được ghi trong log mạng, proxy, máy chủ ứng dụng hoặc hệ thống chống lạm dụng. Nhưng IP **không phải giấy tờ nhận dạng cá nhân**: nhiều người có thể dùng chung IP công cộng qua NAT, IP có thể thay đổi, và VPN/proxy có thể che địa chỉ mạng gốc. Ngược lại, IP kết hợp với thời điểm, tài khoản và các dữ liệu khác có thể giúp xác định hoặc phân biệt một cá nhân trong bối cảnh cụ thể.

Thông tin liên quan còn có: user-agent, múi giờ, loại kết nối, thông tin TLS ở mức có thể quan sát, đường dẫn yêu cầu, referrer, mã lỗi và dấu thời gian. Từng trường có thể phục vụ vận hành nhưng cũng tạo ra khả năng liên kết.

### 3.4. Định danh trên thiết bị di động

Ứng dụng di động có thể sử dụng mã cài đặt ứng dụng, mã phiên, push token, mã tài khoản hoặc những mã do hệ điều hành cung cấp theo chính sách từng nền tảng. Một số hệ sinh thái có cơ chế định danh phục vụ quảng cáo kèm quyền kiểm soát của người dùng và hạn chế truy cập. Khả năng có được, làm mới hoặc sử dụng các mã này thay đổi theo hệ điều hành, phiên bản và cấu hình.

**Push token** phục vụ gửi thông báo nhưng cũng có thể trở thành điểm liên kết nếu được giữ hoặc chia sẻ sai mục đích. Quyền truy cập vị trí, danh bạ, ảnh hoặc cảm biến phải được xem xét riêng theo nhu cầu thực sự của tính năng.

### 3.5. Fingerprinting: nhận diện từ tổ hợp dấu hiệu

**Device/browser fingerprinting** là kỹ thuật dùng nhiều đặc điểm quan sát được từ trình duyệt, thiết bị hoặc kết nối để tạo ra dấu hiệu nhận diện tương đối. Ví dụ có thể gồm ngôn ngữ, múi giờ, độ phân giải, loại trình duyệt và các đặc điểm môi trường khác.

Fingerprint thường mang tính **xác suất**: không bảo đảm định danh duy nhất, có thể thay đổi khi cập nhật hoặc thay thiết bị, và hai người có thể có dấu hiệu gần giống nhau. Tuy nhiên, khi kết hợp với tài khoản, IP và lịch sử phiên, nó có thể hỗ trợ nhận diện lặp lại mà không cần cookie bền vững.

Một số kỹ thuật phòng chống gian lận sử dụng tín hiệu thiết bị; việc có mục đích an ninh không tự động cho phép giữ hoặc sử dụng mọi tín hiệu cho mục đích quảng cáo. Cần đánh giá mục đích, mức cần thiết, tính minh bạch, thời hạn lưu và việc chia sẻ.

### 3.6. Định danh trong URL, log và công cụ phân tích

Dấu vết số có thể được truyền đi ngoài ý muốn qua các trường ít được chú ý:

- **Tham số truy vấn của URL:** mã người dùng, email, số đơn hoặc mã truy cập nếu ứng dụng thiết kế không cẩn thận.
- **Referrer:** có thể tiết lộ một phần địa chỉ trang trước đó cho bên nhận tài nguyên, tùy chính sách referrer và trình duyệt.
- **Analytics event:** chứa tên hành động, thời gian, mã phiên, thuộc tính thiết bị và các trường do SDK tự thu thập.
- **Log và trace:** ghi đường dẫn, header, thông tin lỗi hoặc payload; dễ bị sao chép sang công cụ giám sát và cảnh báo.
- **Tệp xuất và sao lưu:** lưu bản sao dấu vết sau khi dữ liệu gốc đã hết hạn hoặc người dùng yêu cầu xóa.

Nhãn “metadata” hay “telemetry” **không làm mất tính chất dữ liệu cá nhân** nếu thông tin đó có thể nhận diện hoặc liên kết tới một người.

## 4. Dấu vết số được tạo và liên kết như thế nào?

### 4.1. Luồng minh họa của một lượt truy cập

~~~mermaid
flowchart TD
    A[Người dùng mở website hoặc ứng dụng] --> B[Trình duyệt hoặc ứng dụng]
    B --> C[Máy chủ của dịch vụ]
    B --> D[SDK hoặc tài nguyên bên thứ ba nếu được tích hợp]
    C --> E[Nhật ký vận hành và bảo mật]
    C --> F[Dữ liệu tài khoản và nghiệp vụ]
    C --> G[Sự kiện đo lường phía máy chủ]
    D --> H[Nền tảng bên nhận]
    E --> I[Hạn lưu và kiểm soát truy cập]
    F --> I
    G --> I
    H --> J[Quy định chia sẻ, bên nhận và xóa]
~~~

Sơ đồ biểu diễn **những luồng có thể có**, không khẳng định mọi ứng dụng đều gửi dữ liệu cho bên thứ ba. Số lượng luồng thực tế phải được xác minh qua thiết kế, cấu hình SDK, lưu lượng mạng, log và danh sách bên nhận.

Trong một lượt truy cập, dịch vụ có thể ghi thời điểm, IP và đường dẫn để vận hành; một công cụ phân tích có thể nhận sự kiện “xem sản phẩm”; một cookie hoặc mã phiên có thể gắn nhiều sự kiện; sau đăng nhập, lịch sử đó có thể liên kết với tài khoản. Quyết định **khi nào liên kết và liên kết đến mức nào** ảnh hưởng trực tiếp đến quyền riêng tư.

### 4.2. Liên kết xác định và liên kết xác suất

**Liên kết xác định (deterministic matching)** dựa trên khóa hoặc quan hệ đã biết, chẳng hạn một User ID gắn với nhiều giao dịch, hoặc một tài khoản đăng nhập trên hai thiết bị. Nó có thể rất chính xác trong phạm vi dữ liệu có sẵn nhưng vẫn cần kiểm soát quyền và mục đích.

**Liên kết xác suất (probabilistic matching)** dự đoán hai dấu vết có thể thuộc cùng một người dựa trên nhiều tín hiệu, chẳng hạn thời gian, thiết bị, IP và hành vi. Kết quả có khả năng sai và cần đánh giá nguy cơ gắn nhầm hồ sơ.

Ví dụ, nhiều người ở một quán cà phê có thể dùng cùng IP công cộng. Nếu hệ thống coi IP là “một người duy nhất”, các hành vi của nhiều khách có thể bị ghép sai vào một hồ sơ. Ngược lại, một người đăng nhập cùng tài khoản trên điện thoại và máy tính có thể được nối lịch sử giữa hai thiết bị rất dễ dàng.

### 4.3. Tình huống: từ lượt xem sản phẩm đến hồ sơ cá nhân

1. Một người chưa đăng nhập mở trang bán hàng; ứng dụng sinh mã phiên ngẫu nhiên và ghi ba lượt xem sản phẩm.
2. Người đó đăng nhập và mua hàng. Hệ thống liên kết phiên với User ID để thực hiện giao dịch.
3. Nếu mọi sự kiện cũ được lưu kèm User ID lâu dài, một chuỗi hành vi trước khi đăng nhập nay được gắn vào tài khoản cụ thể.
4. Nếu User ID hoặc định danh có thể liên kết được gửi thêm cho đối tác quảng cáo, phạm vi người có khả năng dựng hồ sơ có thể tiếp tục mở rộng.

Điều đáng quan tâm không chỉ là **từng trường đã thu thập**, mà là **sự thay đổi khả năng nhận diện sau mỗi lần liên kết**. Cần xác định rõ việc liên kết có thực sự cần cho mục đích đã nêu, có được thông báo phù hợp và được kiểm soát hay không.

### 4.4. Liên kết nhiều nguồn có thể tạo suy luận nhạy cảm

Một tập hợp trang đã xem, truy vấn tìm kiếm, thời gian và vị trí có thể hỗ trợ suy luận về sức khỏe, tài chính, mối quan hệ hoặc thói quen sinh hoạt, dù không có trường nào được đặt tên là “sức khỏe” hay “đời sống riêng tư”.

Việc suy luận không phải lúc nào cũng đúng. Chính tính không chắc chắn đó cũng gây hại nếu tổ chức sử dụng suy luận để đưa ra quyết định có tác động đến cá nhân mà không có kiểm tra, cơ chế phản hồi hoặc giải thích phù hợp.

## 5. Dữ liệu giả danh, ẩn danh và rủi ro tái nhận diện

### 5.1. Giả danh không đồng nghĩa ẩn danh

**Giả danh (pseudonymization)** là thay một định danh trực tiếp bằng mã khác, đồng thời giữ khả năng liên kết hoặc nhận diện lại qua thông tin bổ sung. Ví dụ, lưu User ID dưới dạng mã ngẫu nhiên nhưng hệ thống khác vẫn giữ bảng ánh xạ mã ↔ tài khoản. Biện pháp này có thể giảm rủi ro nếu bảng ánh xạ được bảo vệ và tách quyền, nhưng dữ liệu vẫn có thể là dữ liệu cá nhân.

**Ẩn danh (anonymization)** hướng đến việc không còn khả năng nhận diện cá nhân một cách thực tế trong bối cảnh liên quan. Việc xóa tên, cắt email, mã hóa, băm hoặc gom nhóm chưa tự chứng minh dữ liệu đã được ẩn danh. Phải đánh giá khả năng liên kết lại bằng nguồn dữ liệu phụ, thuộc tính hiếm, truy vấn lặp và công nghệ sẵn có.

### 5.2. Vì sao băm định danh chưa đủ?

Giả sử tổ chức thay email bằng giá trị băm cố định trong bảng phân tích. Nếu cùng một email luôn tạo cùng một giá trị, hệ thống vẫn có thể liên kết tất cả sự kiện của người đó. Với tập đầu vào dễ đoán như email hoặc số điện thoại, một bên có thể thử các giá trị dự đoán để tìm quan hệ, tùy cách băm và biện pháp bảo vệ.

HMAC với khóa bí mật được quản lý tốt có thể làm khó việc dò từ điển hơn so với băm trần, nhưng **vẫn duy trì khả năng liên kết** trong phạm vi khóa và không tự tạo dữ liệu ẩn danh. Mỗi cách triển khai cần đánh giá theo mục đích, độ bền định danh, quyền truy cập và vòng đời khóa.

### 5.3. Các yếu tố quyết định nguy cơ tái nhận diện

| Câu hỏi | Ví dụ cần kiểm tra |
| --- | --- |
| Có thuộc tính hiếm hoặc tổ hợp duy nhất không? | Một lịch sử vị trí với các điểm rất cụ thể |
| Dữ liệu có nối được qua nhiều lần truy cập không? | Mã phiên ổn định trong nhiều tháng |
| Có bảng ánh xạ hoặc hệ thống khác giữ định danh gốc không? | User ID liên kết trực tiếp với CRM |
| Có nguồn công khai hoặc dữ liệu đối tác hỗ trợ đối chiếu không? | Lịch làm việc, bài đăng mạng xã hội, giao dịch |
| Có thể suy ra thông tin từ các nhóm quá nhỏ không? | Báo cáo tổng hợp chỉ có một hoặc hai cá nhân |
| Quyền truy cập và khả năng tải xuất có bị giới hạn không? | Dashboard cho phép lọc và xuất từng dòng |

Đánh giá nguy cơ tái nhận diện phải được lặp lại khi dữ liệu mới được kết hợp hoặc công nghệ, phạm vi người nhận thay đổi.

## 6. Rủi ro quyền riêng tư từ dấu vết số

| Rủi ro | Tình huống minh họa | Tác động có thể xảy ra |
| --- | --- | --- |
| **Theo dõi kéo dài** | Một mã trình duyệt được dùng trong nhiều năm | Lộ lịch sử sở thích, nhịp sinh hoạt, hành vi |
| **Liên kết ngoài kỳ vọng** | Dữ liệu trước đăng nhập nối với hồ sơ đã xác thực | Người dùng bị nhận diện từ những hoạt động tưởng là riêng biệt |
| **Chia sẻ thiếu minh bạch** | SDK gửi thông tin sử dụng đến nhiều bên nhận | Mất kiểm soát mục đích và phạm vi xử lý tiếp theo |
| **Tái nhận diện** | Tập dữ liệu đã bỏ tên được ghép với vị trí và thời điểm | Khả năng xác định người trong tập dữ liệu được cho là ẩn danh |
| **Lập hồ sơ và suy luận sai** | Hệ thống suy đoán sở thích hoặc tình trạng cá nhân từ lịch sử truy cập | Phân biệt đối xử, quyết định bất lợi hoặc gán nhầm hồ sơ |
| **Tiết lộ qua log, URL hoặc báo cáo** | Email/mã phiên nằm trong log hoặc liên kết được chia sẻ | Lộ dữ liệu, lạm dụng phiên, rủi ro lừa đảo |
| **Lưu giữ không giới hạn** | Bản ghi telemetry, bản sao lưu và tệp xuất tồn tại lâu | Mở rộng phạm vi tác động nếu sau này bị truy cập trái phép |
| **Khó thực hiện quyền dữ liệu** | Không biết dấu vết nào gắn với người yêu cầu xóa | Không tìm, sửa, hạn chế hoặc xóa được dữ liệu phù hợp |

Mức rủi ro phụ thuộc vào loại thông tin, người có thể truy cập, thời gian, quy mô, khả năng liên kết, nhóm người bị ảnh hưởng và bối cảnh sử dụng. Một dữ liệu phục vụ chống gian lận có thể có mục đích chính đáng nhưng vẫn cần giới hạn sử dụng và thời hạn lưu.

## 7. Bảo vệ định danh theo toàn bộ vòng đời dữ liệu

### 7.1. Trước khi thu thập: xác định nhu cầu thực tế

Mỗi định danh nên được gắn với một **mục đích rõ ràng và cần thiết**. Một số câu hỏi thiết kế:

- Tính năng này cần nhận diện **một cá nhân**, **một phiên** hay chỉ cần **tổng số lượt**?
- Có thể dùng số liệu tổng hợp thay vì lưu lịch sử cấp người dùng không?
- Có thể lưu khu vực gần đúng thay vì vị trí chính xác không?
- Có cần định danh tồn tại qua nhiều phiên hay chỉ trong thời gian xử lý yêu cầu?
- Có thể tách dữ liệu vận hành/bảo mật khỏi dữ liệu phân tích hoặc quảng cáo không?

Ví dụ, để đo số lượt bấm một nút mỗi ngày, số đếm tổng hợp có thể đủ. Việc tạo ID bền vững cho từng người chỉ để tăng bộ đếm thường mở rộng khả năng theo dõi mà mục đích ban đầu không cần.

### 7.2. Khi thu thập: kiểm soát từ giao diện đến SDK

Thiết kế thông báo cần phản ánh những gì hệ thống thực sự thu thập và dùng vào mục đích gì. Tránh một mô tả quá rộng như “để cải thiện trải nghiệm” nếu dữ liệu được dùng cho nhiều mục đích khác biệt.

Khi triển khai:

1. Kiểm kê trường dữ liệu tự thu thập bởi trình duyệt, SDK, proxy, máy chủ và bên thứ ba.
2. Tách mục đích thiết yếu như xác thực/ổn định dịch vụ khỏi mục đích tùy chọn như một số hoạt động đo lường hoặc quảng cáo, theo quy định và cơ sở xử lý áp dụng.
3. Cho phép người dùng quản lý lựa chọn phù hợp và bảo đảm lựa chọn có tác dụng trong luồng kỹ thuật thực tế.
4. Hạn chế việc tự động ghi full URL, chuỗi truy vấn, referrer, header chứa bí mật, dữ liệu biểu mẫu hoặc vị trí chính xác.
5. Kiểm tra lưu lượng gửi đi từ ứng dụng trong những trạng thái khác nhau, bao gồm trước đăng nhập, sau đăng nhập và khi người dùng từ chối xử lý tùy chọn.

Không có một công thức “mọi cookie đều phải xin đồng ý” đúng cho mọi nơi và mọi mục đích. Nghĩa vụ cụ thể cần được xác định theo quy định có hiệu lực, loại cookie/công nghệ, mục đích và cơ sở xử lý liên quan.

### 7.3. Khi lưu trữ và sử dụng: giới hạn liên kết

- Phân quyền truy cập theo nhiệm vụ; không cho mọi nhóm phân tích truy vấn bảng nối ID với hồ sơ gốc.
- Mã hóa phù hợp khi truyền và lưu, quản lý khóa và bảo vệ token.
- Tách danh mục định danh trực tiếp khỏi bảng phân tích khi làm vậy giảm rủi ro; quản lý chặt khóa ánh xạ.
- Hạn chế truy vấn từng dòng, xuất dữ liệu thô và phân tích các nhóm quá nhỏ.
- Rà soát việc nối dữ liệu giữa các mục đích; có thể cần đánh giá và thông báo bổ sung khi mục đích thay đổi.
- Ghi lại người truy cập, lý do, thời điểm và hành động liên quan trong phạm vi cần thiết; bản thân audit log cũng phải được bảo vệ và đặt hạn lưu.

Việc thay User ID bằng mã băm cố định mà tất cả nhóm đều nhìn thấy có thể chỉ đổi tên trường chứ không làm giảm khả năng theo dõi. Cần kiểm soát cả **độ bền của khóa liên kết** lẫn **quyền nối dữ liệu**.

### 7.4. Khi chia sẻ: xem dữ liệu thực sự đi đâu

Một dịch vụ web có thể gửi dữ liệu cho CDN, công cụ phân tích, nền tảng gửi email, đơn vị xử lý thanh toán hoặc nhà cung cấp hỗ trợ. Mỗi bên nhận cần được xem xét theo công việc thực hiện và trường dữ liệu cần thiết:

| Câu hỏi khi chia sẻ | Cách kiểm chứng |
| --- | --- |
| Bên nhận là ai và giữ vai trò gì? | Danh sách nhà cung cấp, hợp đồng và trách nhiệm xử lý |
| Mục đích chia sẻ là gì? | Bản đồ luồng dữ liệu và mô tả mục đích |
| Có gửi ID bền vững hoặc dữ liệu nhận diện không cần thiết không? | Kiểm tra request, payload, metadata và cấu hình SDK |
| Bên nhận được giữ hoặc chuyển tiếp trong bao lâu? | Điều khoản lưu giữ, xử lý tiếp và yêu cầu xóa |
| Người dùng được thông tin và có lựa chọn nào? | Nội dung thông báo và hành vi tương ứng trên sản phẩm |
| Có thể thu hồi hoặc xử lý yêu cầu của cá nhân sau khi chia sẻ không? | Quy trình gửi yêu cầu, xác nhận và dấu vết xử lý |

### 7.5. Khi lưu giữ và xóa: kiểm kê mọi bản sao

Định danh và dấu vết số có thể tồn tại ở cơ sở dữ liệu giao dịch, bảng phân tích, dữ liệu lưu đệm, hàng đợi, hệ thống log, bản sao lưu, kho dữ liệu dùng chung, tệp xuất và các nhà cung cấp.

Do đó, cần thiết lập hạn lưu theo **mục đích và loại dữ liệu**, thay vì một giá trị mặc định vô thời hạn. Khi không còn mục đích hoặc có yêu cầu hợp lệ, thực hiện xóa, giảm chi tiết hoặc ẩn danh khi phù hợp với nghĩa vụ áp dụng.

Với các bản sao lưu không hỗ trợ xóa từng bản ghi ngay lập tức, cần có chu kỳ loại bỏ, giới hạn truy cập, kế hoạch xử lý sau khôi phục và cách ghi nhận tiến độ. Không được hứa dữ liệu đã biến mất khỏi mọi nơi khi thực tế chưa có cơ sở xác minh.

## 8. Ví dụ kỹ thuật: đo lường mà không tạo ID theo dõi không cần thiết

Giả sử nhóm sản phẩm cần thống kê số lần hoàn tất thanh toán trên web và di động theo ngày. Việc gửi email, User ID, IP, mã phiên, toàn bộ URL hay nội dung giỏ hàng cho hệ thống số liệu không phải là điều kiện cần để tính tổng số lượt.

### 8.1. Thiết kế sự kiện tối thiểu

~~~ts
// Mô hình minh họa cho số liệu tổng hợp.
// Các tên sự kiện và trường được phép là danh sách cố định.
type MetricName = "checkout_completed" | "checkout_failed";
type Platform = "web" | "mobile";

type AggregateMetric = {
  event: MetricName;
  day: string; // YYYY-MM-DD theo múi giờ báo cáo đã thống nhất
  platform: Platform;
};

function makeMetric(
  event: MetricName,
  platform: Platform,
  day: string
): AggregateMetric {
  return { event, platform, day };
}

// Hệ thống nhận sự kiện, cộng số đếm theo ngày và nền tảng.
// Không thêm email, userId, sessionId, token, full URL, referrer
// hoặc chi tiết đơn hàng vào dữ liệu số liệu được lưu.
~~~

Ví dụ trên chỉ giới hạn **payload ứng dụng**. Dịch vụ nhận sự kiện vẫn có thể thấy IP, timestamp chi tiết hoặc các header ở tầng mạng; SDK có thể tự thêm trường. Vì vậy cần thiết kế cả phía nhận, nhật ký hạ tầng, thời gian lưu, quyền truy cập và hành vi thực tế của các bên cung cấp dịch vụ.

Nếu chỉ cần số đếm, có thể tổng hợp tại máy chủ và giữ tổng theo ngày. Nếu nghiệp vụ thực sự cần đối soát giao dịch, hãy tách dữ liệu nghiệp vụ đó khỏi dữ liệu đo lường và xác định chính sách truy cập/lưu giữ riêng.

### 8.2. Ví dụ tránh lộ thông tin qua URL và log

Một đường dẫn dạng:

~~~text
https://shop.example/confirm?email=lan@example.test&session_token=SECRET
~~~

có nguy cơ để lộ email và token qua lịch sử trình duyệt, log truy cập, ảnh chụp màn hình, bản ghi giám sát hoặc luồng referrer trong những điều kiện nhất định. Giải pháp nên bắt đầu từ **không đưa bí mật và định danh không cần thiết vào URL**. Có thể dùng mã một lần có phạm vi và hạn dùng phù hợp, hoặc giữ trạng thái ở phiên đã xác thực, kết hợp kiểm soát quyền ở máy chủ.

Đối với thống kê đường dẫn, có thể dùng **tên route đã định nghĩa sẵn** (ví dụ: trang xác nhận đơn hàng) thay cho bản sao URL đầy đủ. Nếu log cần phục vụ điều tra sự cố, hãy xây dựng danh sách trường được phép, che hoặc loại bỏ dữ liệu nhạy cảm, giới hạn quyền đọc và đặt hạn lưu phù hợp. Không coi thao tác che giao diện dashboard là tương đương với việc dữ liệu gốc không còn tồn tại.

## 9. Privacy by Design và đánh giá tác động

### 9.1. Privacy by Design cho hệ thống sử dụng định danh

**Privacy by Design** nghĩa là đưa quyền riêng tư thành yêu cầu thiết kế ngay từ lúc tạo tính năng và tiếp tục kiểm soát khi thay đổi mục đích, công nghệ hoặc đối tác. Với định danh trực tuyến, cần đặc biệt tập trung vào:

- **Mặc định thu thập ít:** chỉ tạo ID bền vững khi có nhu cầu rõ ràng.
- **Giới hạn mục đích:** không tự động dùng ID đăng nhập cho quảng cáo hoặc nối mọi bộ dữ liệu với nhau.
- **Giới hạn thời gian:** phiên, cookie, bảng sự kiện, log và bản sao được đặt hạn lưu độc lập và hợp lý.
- **Giảm khả năng liên kết:** tách dữ liệu theo mục đích, giảm độ chi tiết, sử dụng tổng hợp/giả danh với kiểm soát phù hợp.
- **Minh bạch và lựa chọn:** thông tin dễ hiểu và cơ chế kiểm soát phản ánh chính xác dữ liệu được xử lý.
- **Quyền của cá nhân:** có khả năng tìm và xử lý các định danh, dấu vết liên quan khi yêu cầu được xác thực và hợp lệ.
- **Kiểm chứng liên tục:** thử nghiệm luồng mạng, SDK, log, truy vấn phân tích và công cụ xuất dữ liệu sau mỗi thay đổi đáng kể.

### 9.2. Quyền của chủ thể dữ liệu cần được hỗ trợ ở cấp hệ thống

Tùy pháp luật áp dụng, người liên quan có thể có quyền được thông tin, truy cập, đính chính, xóa, hạn chế hoặc phản đối xử lý, rút lại sự đồng ý trong trường hợp phù hợp, cũng như những quyền khác. Để thực hiện đúng, tổ chức phải xác định được những dấu vết nào có thể liên kết với một cá nhân.

Đây là một bài toán cân bằng: nếu xóa mọi quan hệ nối ID với tài khoản ngay lập tức mà chưa thiết kế quy trình, việc tìm các bản sao còn lại có thể khó hơn. Ngược lại, lưu bảng ánh xạ mãi mãi chỉ để xử lý các yêu cầu giả định có thể làm tăng rủi ro. Thiết kế nên có **cơ chế tra cứu đủ cần thiết, phân quyền chặt và thời hạn phù hợp**, đồng thời quy định cách xử lý trường hợp dữ liệu đã thực sự ẩn danh và không thể quy về cá nhân.

### 9.3. Khi nào nên đánh giá tác động quyền riêng tư?

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** là cách đánh giá có hệ thống mục đích, sự cần thiết, tính tương xứng, rủi ro đối với cá nhân và biện pháp giảm thiểu. Tên gọi, yêu cầu bắt buộc và tiêu chí kích hoạt tùy hệ thống pháp luật áp dụng.

Các thay đổi đáng cân nhắc đánh giá sâu gồm:

1. Gắn một định danh bền vững để theo dõi hành vi trên quy mô lớn.
2. Liên kết dữ liệu trước và sau đăng nhập hoặc giữa nhiều dịch vụ.
3. Dùng fingerprinting, vị trí chi tiết hoặc suy luận đặc tính nhạy cảm.
4. Chia sẻ dữ liệu hành vi cấp người dùng với nhiều nhà cung cấp.
5. Đưa suy luận hoặc hồ sơ hành vi vào quyết định có tác động đáng kể đến người dùng.

Một bản đánh giá cần xác định tối thiểu: **mục đích**, dữ liệu và định danh được thu thập, nhóm người liên quan, sơ đồ luồng dữ liệu, thời gian lưu, bên nhận, khả năng liên kết, rủi ro gây hại, phương án ít xâm lấn hơn, biện pháp giảm thiểu, rủi ro còn lại và chủ sở hữu quyết định.

### 9.4. Sơ đồ quyết định cho một định danh mới

~~~mermaid
flowchart TD
    A[Đề xuất tạo hoặc thu thập định danh] --> B{Có mục đích cụ thể và hợp lệ?}
    B -- Không --> X[Không thu thập]
    B -- Có --> C{Chỉ cần số liệu tổng hợp hoặc ID ngắn hạn?}
    C -- Có --> D[Chọn phương án ít liên kết hơn]
    C -- Không --> E[Chứng minh nhu cầu ID bền vững]
    D --> F[Kiểm tra minh bạch và cơ sở xử lý]
    E --> F
    F --> G[Giới hạn truy cập, chia sẻ và hạn lưu]
    G --> H[Đánh giá rủi ro và thực hiện kiểm thử]
    H --> I[Giám sát và rà soát khi thay đổi]
~~~

Sơ đồ là hướng dẫn tư duy thiết kế; không thay thế việc đánh giá quy định pháp luật, chính sách nội bộ hoặc mức độ rủi ro của từng loại dữ liệu.

## 10. Hai tình huống thực hành

### Tình huống A — Phân tích lượt truy cập làm lộ mã tài khoản

Một trang thương mại điện tử đưa User ID và email vào sự kiện “xem sản phẩm” để nhóm phân tích thuận tiện kết nối dữ liệu. SDK gửi sự kiện cùng URL đầy đủ tới bên thứ ba. Trang không có lỗi đăng nhập, kết nối được mã hóa và người dùng vẫn mua hàng bình thường.

**Nhận diện vấn đề:**

- ID và email là định danh có thể liên kết, trong khi mục tiêu đếm lượt xem có thể không cần cả hai.
- SDK và URL có thể làm dữ liệu đi đến nhiều hệ thống và thời hạn lưu ngoài tầm quản lý trực tiếp.
- Kết nối mã hóa giúp bảo vệ dữ liệu trên đường truyền nhưng không tự chứng minh mục đích thu thập hoặc chia sẻ là phù hợp.

**Hướng xử lý:**

1. Xác định mục đích đo lường, trường dữ liệu thực sự cần và cơ sở xử lý liên quan.
2. Kiểm tra payload gửi đi và dữ liệu bên nhận đã lưu; loại bỏ ID/email/full URL khỏi các sự kiện không cần định danh.
3. Cân nhắc tổng hợp số liệu hoặc mã ngắn hạn với kiểm soát riêng khi có nhu cầu phân tích phiên.
4. Rà soát thông báo, cấu hình SDK, điều kiện chia sẻ, thời gian lưu và yêu cầu xử lý dữ liệu đã gửi trước đó.
5. Đưa kiểm tra dữ liệu thực tế được gửi vào tiêu chí nghiệm thu và kiểm thử sau cập nhật SDK.

**Bài học:** Mục đích đo lường cần được chuyển thành yêu cầu dữ liệu rõ ràng; tiện lợi cho phân tích không đủ để biện minh thu thập mọi định danh sẵn có.

### Tình huống B — Nối vị trí và mã thiết bị để dự đoán thói quen

Một ứng dụng đề xuất địa điểm lưu tọa độ chính xác cùng mã cài đặt ứng dụng trong nhiều tháng. Nhóm sản phẩm muốn dùng lịch sử này để đoán nhà riêng, nơi làm việc và giờ đi lại thường xuyên, sau đó chia sẻ nhóm phân loại với đối tác tiếp thị.

**Nhận diện vấn đề:**

- Dù không có họ tên, chuỗi vị trí có thể rất dễ liên kết với một người hoặc suy ra thông tin riêng tư.
- Suy đoán nhà riêng và nơi làm việc tạo ra thông tin mới có khả năng gây hại.
- Mục đích đề xuất địa điểm gần đây khác với mục đích dựng hồ sơ và chia sẻ tiếp thị; cần đánh giá độc lập.
- Thời hạn lưu nhiều tháng và khả năng chia sẻ làm tăng phạm vi ảnh hưởng nếu bị truy cập hoặc sử dụng sai.

**Hướng xử lý:**

1. Xác định liệu gợi ý địa điểm có thể chạy với vị trí gần đúng, xử lý ngay trên thiết bị hoặc lịch sử ngắn hạn hay không.
2. Xem xét mục đích, tính cần thiết, cơ sở xử lý, nội dung thông báo và lựa chọn phù hợp của người dùng.
3. Đánh giá tác động quyền riêng tư trước khi triển khai chức năng suy luận và chia sẻ mới.
4. Giới hạn khả năng liên kết vị trí với định danh bền vững; quản lý chặt quyền truy cập và dữ liệu dẫn xuất.
5. Xây dựng quy trình xóa lịch sử, suy luận và dữ liệu liên quan ở nhà cung cấp theo nghĩa vụ áp dụng.

**Bài học:** Dấu vết số có thể tạo ra thông tin nhạy cảm từ những sự kiện tưởng như thông thường; tác động quyền riêng tư không giới hạn ở dữ liệu được nhập trực tiếp.

## 11. Bảng kiểm cho nhóm phát triển và vận hành

| Câu hỏi trước khi phát hành | Bằng chứng mong đợi |
| --- | --- |
| Mỗi định danh có mục đích và thời hạn cần thiết không? | Bản đồ trường dữ liệu – mục đích – hạn lưu |
| Có thể thay ID bền vững bằng số đếm, phân nhóm hoặc mã ngắn hạn không? | Phân tích lựa chọn và giải thích phương án |
| Log, URL, referrer và SDK có thể chứa dữ liệu định danh hoặc token không? | Kiểm thử payload và cấu hình ghi log thực tế |
| Có nối dấu vết trước và sau đăng nhập, giữa thiết bị hoặc hệ thống không? | Sơ đồ liên kết và đánh giá mục đích |
| Có bên thứ ba nào nhận hoặc lưu ID, dữ liệu hành vi, vị trí không? | Danh sách bên nhận và thỏa thuận/kiểm soát liên quan |
| Người dùng được thông báo và kiểm soát việc xử lý phù hợp không? | Thông báo, giao diện lựa chọn, hành vi kiểm thử |
| Có bảo vệ bảng ánh xạ định danh, khóa và dữ liệu giả danh không? | Thiết kế phân quyền, mã hóa và lịch kiểm toán |
| Có khả năng tra cứu, xử lý yêu cầu quyền dữ liệu và xóa bản sao không? | Quy trình, chủ sở hữu và kết quả kiểm thử |
| Có rủi ro tái nhận diện, suy luận nhạy cảm hoặc phân nhóm quá nhỏ không? | Đánh giá rủi ro và biện pháp hạn chế |
| Có cần PIA/DPIA hoặc rà soát pháp lý bổ sung không? | Hồ sơ đánh giá, rủi ro còn lại, quyết định chịu trách nhiệm |

## 12. Những nhầm lẫn thường gặp

**“Không có tên nên không phải dữ liệu cá nhân.”** Không đúng trong mọi trường hợp. User ID, cookie, vị trí và tổ hợp thông tin có thể cho phép nhận diện gián tiếp.

**“IP chỉ là thông số mạng, không liên quan đến quyền riêng tư.”** IP không tự xác định duy nhất một người, nhưng có thể trở thành dữ liệu liên quan đến cá nhân khi kết hợp thêm thông tin và bối cảnh.

**“Cookie bên thứ nhất không thể theo dõi người dùng.”** Cookie bên thứ nhất vẫn có thể nối nhiều sự kiện trên cùng dịch vụ; cần xem mục đích và cách sử dụng.

**“Đã băm email thì hoàn toàn ẩn danh.”** Giá trị băm cố định vẫn có thể hỗ trợ liên kết, thậm chí có thể bị đối chiếu nếu đầu vào có thể đoán.

**“Chỉ SDK quảng cáo mới thu thập dấu vết.”** Access log, analytics, crash reporting, hỗ trợ khách hàng và API cũng có thể ghi nhận định danh hoặc hành vi.

**“Xóa cookie là xóa toàn bộ dữ liệu.”** Xóa dữ liệu trên trình duyệt không tự xóa hồ sơ, log, bản sao và dữ liệu đã chuyển đến bên nhận.

**“Có HTTPS nên việc chia sẻ dữ liệu đã bảo đảm quyền riêng tư.”** HTTPS bảo vệ đường truyền nhưng không quyết định mục đích, phạm vi thu thập, thời hạn lưu hay quyền của người liên quan.

## Kết luận

Định danh trực tuyến giúp dịch vụ duy trì phiên, thực hiện nghiệp vụ và bảo vệ tài khoản; đồng thời có thể kết nối nhiều dấu vết thành hồ sơ hành vi về một người. Rủi ro hình thành từ **khả năng liên kết**, **thời gian tồn tại** và **phạm vi chia sẻ** của định danh, kể cả khi từng sự kiện không chứa họ tên.

Bảo vệ quyền riêng tư vì thế cần đi xuyên suốt vòng đời dữ liệu: xác định rõ mục đích, giảm thu thập, thông báo minh bạch, kiểm soát liên kết và bên nhận, đặt hạn lưu, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động khi thay đổi cách theo dõi hoặc suy luận. Privacy by Design có hiệu quả khi các quyết định đó được biến thành cấu hình, kiến trúc, kiểm thử và quy trình vận hành có thể kiểm chứng.
