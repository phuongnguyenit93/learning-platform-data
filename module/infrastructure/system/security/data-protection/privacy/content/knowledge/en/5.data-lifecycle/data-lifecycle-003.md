# Truyền nhận và tiếp nhận dữ liệu

> **Chương:** Vòng đời dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Thiết kế, vận hành và kiểm soát việc **gửi, chuyển, nhận và đưa dữ liệu cá nhân vào hệ thống** theo đúng mục đích, phạm vi cần thiết, yêu cầu bảo mật và quyền riêng tư trong toàn bộ vòng đời xử lý.

Khi một người nhập số điện thoại và địa chỉ vào biểu mẫu mua hàng, dữ liệu có thể đi từ trình duyệt tới máy chủ, qua hàng đợi, vào cơ sở dữ liệu, được chuyển tiếp cho đơn vị vận chuyển và xuất hiện trong nhật ký của nhiều hệ thống. Dữ liệu không chỉ cần an toàn **khi nằm trong cơ sở dữ liệu**. Mỗi lần dữ liệu đi qua một ranh giới hệ thống hoặc đến một bên nhận mới đều tạo ra quyết định về **mục đích, quyền truy cập, dữ liệu tối thiểu, bảo mật, lưu giữ và trách nhiệm**.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, bài học này đặt hoạt động truyền nhận và tiếp nhận dữ liệu vào chuỗi bảo vệ quyền riêng tư: xác định mục đích xử lý, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư. Mục tiêu là có thể trả lời một cách kiểm chứng được: **dữ liệu nào đã đi từ đâu đến đâu, vì sao được gửi, ai nhận, ai được dùng và điều gì xảy ra sau khi tiếp nhận**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **truyền dữ liệu**, **tiếp nhận/nhập dữ liệu**, **chia sẻ dữ liệu**, **đồng bộ dữ liệu** và **chuyển dữ liệu giữa các bên** trong ngữ cảnh quyền riêng tư.
2. Lập sơ đồ luồng dữ liệu, chỉ ra điểm bắt đầu, điểm kết thúc, các vùng tin cậy, bên kiểm soát và bên xử lý tham gia.
3. Xác định những câu hỏi bắt buộc trước khi nhận dữ liệu cá nhân: mục đích, nguồn, căn cứ xử lý phù hợp, thông báo, phạm vi trường dữ liệu và thời hạn lưu.
4. Thiết kế các kiểm soát kỹ thuật cho API, webhook, tệp nhập, hàng đợi, SDK và kết nối nhà cung cấp.
5. Nhận diện sự cố thường gặp như truyền sai người nhận, gửi thừa trường, lộ dữ liệu trong log, tiếp nhận dữ liệu không có nguồn gốc rõ ràng hoặc truyền lặp.
6. Đưa yêu cầu hỗ trợ quyền của chủ thể dữ liệu, xóa và đánh giá tác động vào **giai đoạn thiết kế luồng truyền nhận**, thay vì xử lý bổ sung sau khi dữ liệu đã lan rộng.

## 2. Truyền nhận và tiếp nhận dữ liệu là gì?

### 2.1. Phân biệt các hoạt động

**Truyền dữ liệu (data transmission)** là gửi hoặc vận chuyển thông tin từ một điểm đến một điểm khác, ví dụ trình duyệt gửi biểu mẫu cho API, hệ thống gửi sự kiện vào hàng đợi, dịch vụ thanh toán gửi webhook hoặc nhân viên chuyển tệp cho đối tác.

**Tiếp nhận dữ liệu (data intake/ingestion)** là quá trình hệ thống hoặc tổ chức nhận dữ liệu và quyết định cách xử lý tiếp theo: xác định nguồn, kiểm tra quyền nhận, xác thực cấu trúc, lọc trường không cần, phân loại, gán mục đích, lưu hoặc từ chối. Việc mạng nhận được một gói tin **không đồng nghĩa dữ liệu đã được chấp nhận hợp lệ** để lưu hoặc sử dụng.

**Chia sẻ hoặc cung cấp dữ liệu (data sharing/disclosure)** đề cập đến việc dữ liệu được làm cho một chủ thể, hệ thống hoặc tổ chức khác có thể tiếp cận hay sử dụng. Đây là khía cạnh về **phạm vi người nhận và trách nhiệm xử lý**, ngay cả khi kỹ thuật chỉ là gửi một API request.

**Đồng bộ dữ liệu (data synchronization)** là cập nhật, đối chiếu trạng thái giữa nhiều hệ thống hoặc bản sao, thường diễn ra lặp lại. Điều này làm xuất hiện các vấn đề riêng như xung đột phiên bản, dữ liệu bị xóa nhưng được tạo lại, lặp giao dịch hoặc dữ liệu cũ tiếp tục được sử dụng.

| Hoạt động | Ví dụ | Câu hỏi quyền riêng tư then chốt |
| --- | --- | --- |
| Truyền | Gửi địa chỉ nhận hàng từ ứng dụng đến API | Kênh có bảo vệ không? Có đưa trường không cần thiết vào request, URL hoặc log không? |
| Tiếp nhận | API nhận hồ sơ và ghi vào hệ thống đơn hàng | Có đúng nguồn, mục đích, cấu trúc, quyền tiếp nhận và phạm vi dữ liệu không? |
| Chia sẻ | Cửa hàng chuyển số điện thoại cho đơn vị giao hàng | Bên nhận là ai, cần trường nào, được sử dụng vào việc gì và trong bao lâu? |
| Đồng bộ | CRM đồng bộ thông tin khách sang dịch vụ hỗ trợ | Có giữ được cập nhật, giới hạn mục đích và yêu cầu xóa ở các bản sao không? |
| Nhập hàng loạt | Nhân viên tải CSV khách hàng vào công cụ chăm sóc | Có xác minh nguồn, phạm vi cho phép, bản ghi lỗi và thời hạn xóa tệp tải lên không? |

Một hoạt động có thể thuộc nhiều nhóm đồng thời. Ví dụ, webhook từ đối tác là **truyền** ở phía gửi, **tiếp nhận** ở phía nhận và có thể là **chia sẻ** giữa các tổ chức.

### 2.2. Vì sao đây là điểm rủi ro cao?

Truyền nhận tạo ra **ranh giới tin cậy (trust boundary)**: dữ liệu đi từ một vùng có quy tắc truy cập và quản trị nhất định sang vùng khác. Khi đi qua ranh giới, cần kiểm tra cả bảo mật kỹ thuật lẫn quyền được xử lý dữ liệu.

Rủi ro điển hình gồm:

- Gửi dữ liệu đến **sai người nhận**, sai môi trường hoặc nhầm tài khoản nhà cung cấp.
- Truyền **quá nhiều trường**, bao gồm định danh, vị trí, token hoặc nội dung biểu mẫu không phục vụ mục đích.
- Bên nhận tiếp tục dùng dữ liệu cho **mục đích riêng** chưa được xem xét.
- Dữ liệu đi qua kênh chưa được bảo vệ đầy đủ, bị giả mạo, sửa đổi hoặc phát lại.
- Dữ liệu cá nhân được ghi vào **URL, access log, trace, queue lỗi, dashboard** hoặc hệ thống giám sát.
- Dữ liệu đến từ nguồn không rõ ràng, không có bằng chứng về mục đích hoặc điều kiện thu thập.
- Dữ liệu đã xóa được đồng bộ ngược từ bản sao cũ.

Một kết nối được mã hóa vẫn có thể truyền sai dữ liệu tới **đúng máy chủ nhưng sai mục đích**. Vì vậy **an toàn đường truyền** và **phù hợp quyền riêng tư** là hai yêu cầu cần đánh giá đồng thời.

## 3. Bản đồ luồng dữ liệu và ranh giới trách nhiệm

Trước khi thiết kế endpoint hoặc tích hợp nhà cung cấp, hãy vẽ **luồng dữ liệu thực tế**. Sơ đồ cần thể hiện nơi dữ liệu phát sinh, cách chuyển, vị trí tạm giữ, hệ thống tiếp nhận, các bản sao và các bên có khả năng truy cập.

### 3.1. Luồng minh họa của đơn hàng

~~~mermaid
flowchart TD
    A[Khách hàng nhập thông tin nhận hàng] --> B[Ứng dụng web hoặc mobile]
    B --> C[API tiếp nhận đơn hàng]
    C --> D{Kiểm tra nguồn, quyền, cấu trúc và trường cần thiết}
    D -- Không đạt --> E[Từ chối hoặc cách ly theo chính sách]
    D -- Đạt --> F[Cơ sở dữ liệu đơn hàng]
    F --> G[Bộ xử lý tạo yêu cầu giao hàng]
    G --> H[Chỉ gửi trường cần thiết cho đối tác vận chuyển]
    H --> I[Đối tác giao hàng]
    I --> J[Webhook cập nhật trạng thái]
    J --> K[Điểm tiếp nhận webhook đã xác thực]
    K --> F
    C -. Số liệu vận hành tối thiểu .-> L[Log và giám sát có giới hạn truy cập, hạn lưu]
    K -. Số liệu vận hành tối thiểu .-> L
~~~

Đây là sơ đồ tham khảo. Khi triển khai, phải bổ sung các luồng thật từ CDN, proxy, WAF, gateway, công cụ giám sát, hàng đợi, bộ nhớ đệm và nhà cung cấp SDK nếu chúng có thể nhận dữ liệu cá nhân.

### 3.2. Bảng mô tả tối thiểu cho từng luồng

| Trường thông tin | Cần ghi nhận |
| --- | --- |
| **Nguồn gửi** | Ứng dụng, hệ thống, tổ chức, bộ phận hoặc người dùng nào tạo dữ liệu? |
| **Đầu nhận** | Endpoint, hệ thống, bên nhận và môi trường nào tiếp nhận? |
| **Mục đích** | Vì sao phải gửi; hoạt động nghiệp vụ nào cần dữ liệu đó? |
| **Loại dữ liệu** | Danh sách trường; loại định danh; mức độ nhạy cảm; có token, thông tin tài chính hoặc vị trí không? |
| **Vai trò các bên** | Ai quyết định mục đích và phương tiện thiết yếu; ai xử lý theo chỉ dẫn; có bên nhận độc lập không? |
| **Điều kiện xử lý** | Cơ sở xử lý phù hợp, thông báo, lựa chọn và ràng buộc với nguồn dữ liệu theo pháp luật áp dụng |
| **Kiểm soát truyền/nhận** | Xác thực, phân quyền, mã hóa, kiểm tra tính toàn vẹn, schema và hạn chế trường |
| **Dữ liệu sau nhận** | Được lưu ở đâu, vào bảng nào, ai được truy cập, có tạo bản sao hoặc chuyển tiếp không? |
| **Thời gian lưu** | Hạn lưu của bản ghi chính, tệp tạm, hàng đợi, log, bản sao lưu và bên nhận |
| **Quyền và sự cố** | Cách truy vết, sửa, hạn chế, xóa, điều tra sự cố và phối hợp với các bên |

**Phân vai theo từng hoạt động:** Một nhà cung cấp có thể xử lý dữ liệu theo chỉ dẫn của bên kiểm soát trong một luồng, nhưng có vai trò khác khi tự quyết định một mục đích xử lý độc lập. Không suy vai trò chỉ từ tên hợp đồng hoặc vị trí máy chủ.

## 4. Điều kiện cần xác định trước khi gửi hoặc tiếp nhận

### 4.1. Mục đích rõ ràng và phạm vi đủ dùng

Trước khi một hệ thống chấp nhận thêm trường dữ liệu, hãy hỏi:

1. Trường này phục vụ **chức năng hoặc nghĩa vụ cụ thể** nào?
2. Có thể thực hiện chức năng bằng **ít dữ liệu hơn**, độ chính xác thấp hơn hoặc dữ liệu tổng hợp không?
3. Ai cần truy cập trường này ở hệ thống gửi và hệ thống nhận?
4. Dữ liệu có bị tái sử dụng cho mục đích khác sau khi nhận không?
5. Khi nào dữ liệu không còn cần thiết, và có thể xóa từ những bản sao nào?

Ví dụ, dịch vụ giao hàng cần tên người nhận, địa chỉ và thông tin liên hệ phù hợp để giao đơn. Việc mặc định gửi **toàn bộ lịch sử mua hàng**, ngày sinh hoặc ID quảng cáo cho đối tác vận chuyển thường khó chứng minh là cần thiết cho mục đích này.

### 4.2. Xác minh nguồn gốc và quyền được nhận

Không nên coi mọi dữ liệu được đưa đến API hoặc thư mục upload là “dữ liệu đã được phép dùng”. Cần xem:

- Dữ liệu đến từ **chủ thể dữ liệu**, nhân viên, đối tác hay bộ dữ liệu nhập từ bên thứ ba?
- Ai chịu trách nhiệm về việc thu thập trước đó, thông báo và điều kiện chuyển dữ liệu?
- Phạm vi tiếp nhận có nằm trong mục đích được xác định và được phép theo quy định áp dụng không?
- Có giới hạn đối với dữ liệu của trẻ em, dữ liệu nhạy cảm, dữ liệu thuộc quan hệ lao động hoặc dữ liệu từ khu vực tài phán khác không?
- Nguồn có thể chứng minh hợp đồng, chỉ dẫn xử lý hoặc điều kiện chia sẻ mà mình khẳng định không?

**Tính hợp lệ của nguồn dữ liệu** không được suy từ việc đối tác đã ký một thỏa thuận chung hoặc nói “dữ liệu của chúng tôi”. Nếu nguồn và điều kiện xử lý chưa rõ, cần **tạm dừng nhập vào mục đích sản xuất** và chuyển cho đầu mối phụ trách để làm rõ; không chuyển tiếp tùy tiện.

### 4.3. Minh bạch và quyền của chủ thể dữ liệu

Việc nhận dữ liệu từ bên khác không tự loại bỏ nghĩa vụ liên quan đến thông tin minh bạch hoặc quyền của người liên quan. Tùy quy định và vai trò thực tế, cần xác định ai có trách nhiệm cung cấp thông tin về mục đích, nhóm dữ liệu, bên nhận, thời gian lưu, kênh yêu cầu và những quyền liên quan.

Các quyền như được thông tin, truy cập, chỉnh sửa, xóa, hạn chế/phản đối xử lý hoặc rút lại sự đồng ý (trong trường hợp phù hợp) phải được hỗ trợ bằng quy trình có thể truy vết qua hệ thống nhận và những bên được chia sẻ. Điều kiện, ngoại lệ và thời hạn thực hiện phụ thuộc pháp luật áp dụng.

### 4.4. Chuyển dữ liệu giữa tổ chức và khu vực tài phán

Khi dữ liệu được chuyển đến nhà cung cấp, công ty cùng nhóm hoặc trung tâm dữ liệu ở khu vực khác, cần phân biệt:

- **Nơi dữ liệu được lưu và xử lý** thực tế, kể cả bản sao và nơi truy cập quản trị.
- **Vai trò pháp lý** của từng bên trong hoạt động.
- **Điều kiện chuyển và xử lý** theo luật, hợp đồng, quy định ngành và chính sách áp dụng.
- **Khả năng thực hiện quyền, kiểm toán, ứng phó sự cố và xóa** ở bên nhận.

Không có một tiêu chí hoặc giấy tờ duy nhất áp dụng cho mọi trường hợp chuyển dữ liệu xuyên biên giới. Chủ sở hữu luồng cần phối hợp đầu mối pháp chế/quyền riêng tư khi phạm vi pháp lý phức tạp hoặc thay đổi.

## 5. Bảo vệ dữ liệu trên đường truyền

Các biện pháp kỹ thuật giúp bảo vệ **tính bí mật, toàn vẹn và tính xác thực** khi dữ liệu đi qua mạng hoặc được chuyển giữa các hệ thống.

### 5.1. Mã hóa kênh và xác thực điểm cuối

**TLS** bảo vệ kết nối mạng khi được cấu hình và xác minh chứng chỉ đúng cách. Với API chứa dữ liệu cá nhân, nên dùng HTTPS và cấu hình giao thức phù hợp chính sách bảo mật của tổ chức. Đối với các kết nối dịch vụ quan trọng, có thể xem xét **mTLS** để xác thực cả hai đầu hoặc các cơ chế xác thực dịch vụ tương đương.

Cần nhớ:

- TLS bảo vệ dữ liệu **trong một chặng kết nối**. Nếu TLS kết thúc tại gateway, proxy hoặc bộ cân bằng tải, đoạn tiếp theo và nơi tạm ghi dữ liệu vẫn cần được đánh giá riêng.
- Không tắt kiểm tra chứng chỉ chỉ để “hết lỗi kết nối”; việc này có thể phá vỡ xác thực máy chủ.
- Kênh được mã hóa không bảo đảm bên nhận được **phép sử dụng** dữ liệu cho mọi mục đích.
- Tệp gửi qua một kênh bảo mật nhưng đặt ở thư mục công khai sau khi nhận vẫn có thể bị lộ.

### 5.2. Xác thực, phân quyền và hạn chế điểm nhận

Máy chủ cần biết **ai đang gửi** và người gửi **được phép thực hiện thao tác nào**, không chỉ kiểm tra có một token bất kỳ. Những kiểm soát phổ biến:

- Xác thực bằng cơ chế phù hợp (token ngắn hạn, chứng thực dịch vụ, khóa ký hoặc phiên đăng nhập hợp lệ).
- Phân quyền theo **hành động, tài nguyên và người sở hữu tài nguyên**, đặc biệt với API nhận hoặc truy vấn bản ghi của tài khoản khác.
- Tách môi trường development, staging, production và tài khoản tích hợp của từng đối tác.
- Giới hạn phạm vi bí mật; hỗ trợ thay khóa, thu hồi quyền và theo dõi sử dụng.
- Giới hạn kích thước, tần suất, số kết nối và thời gian xử lý để giảm lạm dụng và rủi ro vận hành.

**Không để bí mật trong URL** nếu có thể tránh được: query string thường có thể xuất hiện trong lịch sử trình duyệt, access log, công cụ giám sát hoặc khi được sao chép. Đối với token xác thực, phải bảo vệ cả thông tin trong header và phần log thu thập header.

### 5.3. Toàn vẹn, chống giả mạo và phát lại

Mã hóa đường truyền giúp bảo vệ chặng kết nối, nhưng một luồng webhook hoặc trao đổi sự kiện còn cần xác minh rằng nội dung **đúng do đối tác tin cậy gửi**, **không bị sửa đổi** và **không bị xử lý lặp theo cách gây hại**.

Tùy hệ thống, có thể dùng chữ ký hoặc MAC trên nội dung yêu cầu, xác minh timestamp trong khoảng phù hợp, kiểm tra nonce/event ID và quy tắc chống phát lại. Nên sử dụng thư viện đáng tin cậy và cơ chế quản lý khóa an toàn thay vì tự thiết kế thuật toán ký.

**Lưu ý:** Chữ ký hợp lệ chỉ chứng minh một số thuộc tính của thông điệp theo cơ chế ký. Nó không thay thế việc kiểm tra đối tác có quyền gửi loại dữ liệu ấy, dữ liệu có đúng mục đích hoặc người gửi có quyền tạo giao dịch cho tài khoản liên quan hay không.

### 5.4. Tệp, email và các kênh ngoài API

Việc gửi tệp CSV, spreadsheet hoặc tài liệu qua email, chia sẻ liên kết và SFTP vẫn là hoạt động truyền dữ liệu cá nhân.

- Xác minh **đúng người nhận**, đúng tên miền, đúng môi trường và phạm vi quyền của liên kết chia sẻ.
- Chỉ trích xuất trường cần dùng; không kèm dữ liệu từ các khách hàng khác.
- Chọn kênh được tổ chức cho phép, bảo vệ tệp khi cần, kiểm soát khóa/mật khẩu qua kênh phù hợp.
- Thiết lập thời hạn truy cập và xóa tệp trung gian; xem xét thiết lập tải xuống, sao chép hoặc chia sẻ lại.
- Lưu bằng chứng đã gửi/nhận ở mức cần thiết, tránh chụp hoặc giữ lại toàn bộ nội dung dữ liệu nhạy cảm.

Đặt mật khẩu cho tệp nhưng gửi mật khẩu trong cùng email, hoặc tạo link “bất kỳ ai có link” vô thời hạn, thường làm yếu khả năng kiểm soát.

## 6. Kiểm soát tại thời điểm tiếp nhận dữ liệu

Một pipeline tiếp nhận tốt cần **từ chối hoặc cô lập dữ liệu không phù hợp** trước khi dữ liệu hòa vào kho dữ liệu chính. Đây là nơi thực thi nguyên tắc Privacy by Design.

### 6.1. Các bước kiểm soát theo thứ tự

| Bước | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| 1. Xác định nguồn | Người gửi, dịch vụ, chữ ký, quyền gửi và môi trường | Chỉ nguồn đã được phê duyệt mới được nộp dữ liệu |
| 2. Giới hạn dữ liệu đầu vào | Kích thước request/tệp, định dạng, loại nội dung, tốc độ | Giảm rủi ro quá tải và tiếp nhận lượng dữ liệu ngoài dự kiến |
| 3. Kiểm tra schema | Trường bắt buộc, kiểu dữ liệu, giá trị hợp lệ, phiên bản schema | Tránh dữ liệu sai định dạng hoặc mơ hồ gây lỗi xử lý |
| 4. Lọc và tối thiểu hóa | Danh sách cho phép trường; từ chối/loại bỏ trường không được phê duyệt | Không vô tình lưu toàn bộ payload đầu vào |
| 5. Kiểm tra quyền và mục đích | Quyền gửi dữ liệu của tài khoản/đối tác, mục đích phù hợp | Không nhập dữ liệu vượt phạm vi cho phép |
| 6. Kiểm tra tính nhất quán | Event ID, idempotency key, thứ tự phiên bản, dấu thời gian | Tránh xử lý lặp, cập nhật ngược và tái tạo dữ liệu cũ |
| 7. Phân loại, gắn chính sách | Loại dữ liệu, phạm vi truy cập, hạn lưu, hệ thống sở hữu | Có quy tắc quản lý ngay từ khi tiếp nhận |
| 8. Lưu có kiểm soát | Kho đúng mục đích, phân quyền, mã hóa phù hợp, audit | Bảo vệ dữ liệu sau khi chấp nhận |
| 9. Xử lý lỗi có giới hạn | Mã lỗi, cách ly/quarantine và thời hạn xóa | Không tạo kho dữ liệu lỗi không ai quản lý |

**Kiểm tra schema không tự giải quyết mọi rủi ro.** Payload có cấu trúc hợp lệ vẫn có thể là dữ liệu thu thập không cần thiết hoặc gửi sai mục đích. Ngược lại, một trường không hợp lệ cũng không nên bị ghi nguyên văn vào thông báo lỗi hay log.

### 6.2. Nguyên tắc cho lỗi và vùng cách ly

Một hệ thống có thể cần giữ một số dữ liệu lỗi để điều tra hoặc sửa nhập liệu. Nhưng “quarantine” không nên là kho chứa mọi dữ liệu bị từ chối vô thời hạn.

Thiết kế cần xác định loại lỗi nào được phép lưu bản ghi gốc, ai được truy cập, có thể thay bằng mã tham chiếu hay metadata không nhạy cảm không, thời gian tự xóa và cách ngăn dữ liệu lỗi bị đưa trở lại sản xuất khi chưa được phê duyệt. Trả phản hồi lỗi **không được tiết lộ** thông tin tài khoản khác hoặc nội dung cá nhân của một bản ghi tồn tại sẵn.

### 6.3. Chống nhận lặp và cập nhật sai phiên bản

Các luồng webhook, hàng đợi và đồng bộ thường có thể chuyển lại thông điệp khi mạng lỗi hoặc hệ thống thử gửi lại. Cần thiết kế **idempotency** để xử lý cùng một sự kiện nhiều lần vẫn có kết quả nghiệp vụ phù hợp.

Ví dụ, đối tác gửi cập nhật “đã giao hàng” hai lần. Nếu hệ thống dùng event ID và kiểm tra trạng thái, hai lần nhận không nên tạo hai khoản thanh toán hoặc hai bản ghi người nhận mới.

Với dữ liệu cá nhân, đồng bộ còn phải xét **xóa và cập nhật**. Một bản ghi cũ trong hàng đợi có thể đến sau yêu cầu xóa; nếu hệ thống chỉ “ghi đè theo dữ liệu đến sau”, dữ liệu đã xóa có nguy cơ xuất hiện trở lại. Cần có phiên bản, mốc thời gian phù hợp, chính sách xử lý bản ghi xóa/tombstone hoặc quy trình đồng bộ bảo đảm trạng thái được tôn trọng.

## 7. Các kiểu luồng truyền nhận phổ biến và kiểm soát tương ứng

### 7.1. API từ web và ứng dụng di động

Ở biên API, cần bảo vệ kết nối, xác thực người dùng/ứng dụng, giới hạn kích thước, kiểm tra quyền theo đối tượng, lọc trường, phân loại dữ liệu và không ghi payload nhạy cảm vào log.

Ví dụ: endpoint cập nhật địa chỉ giao hàng phải kiểm tra **người gọi có quyền sửa địa chỉ của đơn đó**. Việc có ID đơn hàng trong đường dẫn không tự cho phép truy cập.

### 7.2. Webhook từ đối tác

Webhook thường là một luồng **bên ngoài chủ động gửi** tới hệ thống nhận. Cần xác minh thông điệp theo phương thức đối tác hỗ trợ, quản lý khóa, chống phát lại và xử lý trùng, hạn chế trường, theo dõi phiên bản contract, đồng thời kiểm tra dữ liệu chỉ được dùng cho mục đích đã thỏa thuận.

Ví dụ: cập nhật trạng thái giao hàng chỉ cần mã đơn được ánh xạ phù hợp, trạng thái và thời điểm. Không nên mặc định nhận hồ sơ chi tiết tài xế hay danh sách khách hàng khác từ payload mở rộng của đối tác.

### 7.3. Hàng đợi, streaming và sự kiện nội bộ

Một event bus thường làm dữ liệu được sao chép tới nhiều consumer. Vì vậy cần quản lý:

- **Danh sách consumer được phép** và mục đích sử dụng của từng consumer.
- Phân quyền publish/subscribe theo topic, môi trường và loại dữ liệu.
- Schema và phiên bản sự kiện; hạn chế thêm trường cá nhân vào sự kiện dùng rộng.
- Thời hạn lưu, cơ chế replay và dead-letter queue; kiểm soát bản ghi lỗi.
- Bằng chứng xử lý yêu cầu xóa, đặc biệt khi có consumer tạm ngưng hoặc phục hồi từ dữ liệu cũ.

Sự kiện nghiệp vụ rộng như \`user.updated\` dễ trở thành nơi gửi “cả hồ sơ khách hàng” cho mọi hệ thống. Thường tốt hơn khi xác định sự kiện và các trường **đúng với nhu cầu của người nhận**, thay vì phát tán toàn bộ bản ghi.

### 7.4. Tệp nhập hàng loạt và chuyển giao thủ công

Tệp CSV hoặc bảng tính có nguy cơ chứa cột ẩn, dữ liệu không đúng mẫu, tệp dư từ nguồn khác hoặc mã độc/tệp nguy hiểm. Pipeline nên xác minh nguồn, giới hạn loại tệp, quét theo chính sách, kiểm tra schema, xem mẫu có kiểm soát, phát hiện dữ liệu ngoài phạm vi, log lỗi tối thiểu và xóa tệp gốc sau thời hạn hợp lý.

Ví dụ: nhân viên nhập danh sách khách nhận bản tin từ một đối tác. Dù file có đúng cấu trúc email/tên, vẫn phải làm rõ **điều kiện nhận dữ liệu và sử dụng cho mục đích gửi bản tin**. Một file hợp lệ về định dạng không chứng minh nó hợp lệ về quyền riêng tư.

### 7.5. SDK, công cụ phân tích và telemetry

SDK có thể tự gửi IP, device ID, user-agent, vị trí hoặc thuộc tính phiên theo cấu hình mặc định. Việc tích hợp SDK là một **luồng truyền dữ liệu thực tế**, cần được kiểm kê như các API do nhóm tự viết.

Kiểm tra traffic ở những thời điểm trước đăng nhập, sau đăng nhập, khi người dùng từ chối xử lý tùy chọn và sau khi thay đổi phiên bản SDK. Đối chiếu payload thực tế với mục đích, thông báo, cơ sở xử lý và hợp đồng nhà cung cấp. Hạn chế gửi token, email, số điện thoại, URL đầy đủ hoặc dữ liệu biểu mẫu khi không cần.

## 8. Ví dụ kỹ thuật: contract tiếp nhận dữ liệu tối thiểu

Giả sử cửa hàng tiếp nhận webhook cập nhật trạng thái vận chuyển. Mục đích là cập nhật đơn hàng đã tồn tại, nên hệ thống chỉ cần khóa tham chiếu đơn, ID sự kiện, thời điểm và trạng thái hợp lệ. Không cần để đối tác gửi toàn bộ địa chỉ, số điện thoại hoặc lịch sử mua hàng trong thông điệp cập nhật.

### 8.1. Mô tả contract và kiểm soát

~~~yaml
flow: "shipping_status_webhook"
purpose: "Cập nhật trạng thái giao đơn hàng đã có"
sender: "Đối tác giao hàng đã được phê duyệt"
receiver: "API tiếp nhận trạng thái giao hàng"
data_fields_allowed:
  - "eventId"
  - "orderRef"
  - "status"
  - "occurredAt"
data_fields_rejected:
  - "customerEmail"
  - "customerPhone"
  - "fullAddress"
technical_controls:
  - "HTTPS và xác minh bên gửi bằng cơ chế được phê duyệt"
  - "Xác minh chữ ký thông điệp và chống replay nếu giao thức hỗ trợ"
  - "Giới hạn kích thước request"
  - "Kiểm tra quyền của đối tác với orderRef"
  - "Kiểm tra schema, giá trị hợp lệ và idempotency"
  - "Không ghi raw payload vào log thông thường"
retention: "Theo lịch lưu giữ được phê duyệt cho trạng thái đơn và log"
subject_rights: "Liên kết yêu cầu dữ liệu với hồ sơ đơn hàng"
review_trigger:
  - "Bổ sung trường dữ liệu"
  - "Thay đổi mục đích"
  - "Thay đổi đối tác hoặc nơi xử lý"
~~~

Contract trên là **ví dụ thiết kế**, không phải cấu hình có thể tự kích hoạt an ninh. Cơ chế xác minh chữ ký, phân quyền và hạn lưu cần được triển khai và kiểm thử ở hệ thống thật.

### 8.2. Ví dụ TypeScript cho allowlist tại điểm tiếp nhận

~~~ts
// Ví dụ minh họa ở lớp ứng dụng, sau khi đã có
// các middleware xác thực nguồn gửi, chống replay,
// giới hạn request và bảo vệ kết nối.

type Status = "created" | "in_transit" | "delivered" | "failed";
type ShippingEvent = {
  eventId: string;
  orderRef: string;
  status: Status;
  occurredAt: string;
};

const statuses = new Set<Status>([
  "created", "in_transit", "delivered", "failed"
]);
const allowedKeys = new Set([
  "eventId", "orderRef", "status", "occurredAt"
]);

function parseShippingEvent(input: unknown): ShippingEvent | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return null;
  }
  const x = input as Record<string, unknown>;

  // Chặn trường phát sinh ngoài hợp đồng thay vì âm thầm lưu chúng.
  if (Object.keys(x).some(key => !allowedKeys.has(key))) {
    return null;
  }
  if (typeof x.eventId !== "string" || x.eventId.length < 1 ||
      typeof x.orderRef !== "string" || x.orderRef.length < 1 ||
      typeof x.status !== "string" ||
      !statuses.has(x.status as Status) ||
      typeof x.occurredAt !== "string" ||
      !Number.isFinite(Date.parse(x.occurredAt))) {
    return null;
  }

  return {
    eventId: x.eventId,
    orderRef: x.orderRef,
    status: x.status as Status,
    occurredAt: x.occurredAt
  };
}

// Tiếp theo phải kiểm tra orderRef thuộc phạm vi đối tác được phép,
// xác nhận eventId chưa được xử lý và cập nhật trạng thái đúng phiên bản.
// Ghi log mã lỗi/ID tương quan phù hợp, tránh ghi toàn bộ payload.
~~~

Đoạn mã chỉ minh họa **lọc trường và kiểm tra kiểu cơ bản**. Hệ thống sản xuất còn cần giới hạn độ dài và định dạng từng trường, xác minh timestamp theo contract, xác thực thông điệp dựa trên nội dung gốc, phân quyền đối tác, idempotency, kiểm soát trạng thái nghiệp vụ, bảo vệ lỗi và kiểm thử theo các kịch bản tấn công.

### 8.3. Những gì không nên đưa vào nhật ký tiếp nhận

~~~text
Không nên:
  "Webhook invalid: " + JSON.stringify(rawRequestBody)
  "Auth failed for token=" + suppliedToken
  "Validation failed for email=" + submittedEmail

Có thể phù hợp hơn:
  event="shipping_webhook_rejected"
  reason="schema_invalid"
  correlationId="<mã truy vết ngẫu nhiên, không chứa dữ liệu cá nhân>"
  senderId="<mã đối tác đã phân quyền>"
~~~

Ngay cả log đã giảm nội dung vẫn có thể là dữ liệu cá nhân hoặc giúp liên kết hành vi trong một số ngữ cảnh. Cần đặt hạn lưu, quyền truy cập, bảo vệ log và xem xét việc mã đối tác/correlation ID có thể được liên kết ngược hay không.

## 9. Quyền riêng tư sau khi dữ liệu đã được tiếp nhận

### 9.1. Không được dùng vượt mục đích chỉ vì hệ thống đã có dữ liệu

Một khi dữ liệu đã vào kho, nhiều nhóm có thể muốn tái sử dụng cho phân tích, quảng cáo, mô hình học máy hoặc phát triển sản phẩm. Controller và các bên có vai trò tương ứng cần đánh giá mục đích mới, tính cần thiết, cơ sở xử lý, thông báo, điều kiện chia sẻ và rủi ro cho người liên quan trước khi mở rộng xử lý.

Ví dụ, API nhận địa chỉ để giao hàng không đồng nghĩa nhóm phân tích được phép gửi địa chỉ chính xác cho nền tảng quảng cáo. Giới hạn mục đích phải được phản ánh trong **phân quyền, cách tổ chức dữ liệu và chính sách sử dụng**, không chỉ trong tài liệu.

### 9.2. Hạn lưu và xóa dữ liệu qua nhiều bản sao

Sau tiếp nhận, dữ liệu có thể tồn tại trong:

- Cơ sở dữ liệu chính, bảng tạm, cache và chỉ mục tìm kiếm.
- Hàng đợi, retry queue, dead-letter queue và kho sự kiện.
- Access log, trace, công cụ theo dõi lỗi và dashboard.
- Tệp export, bản sao phân tích, backup và dữ liệu của nhà cung cấp.

**Xóa một bản ghi trong bảng chính không đồng nghĩa xóa toàn bộ dấu vết đã truyền.** Phải thiết kế mốc hết hạn, cơ chế xóa/chặn phục hồi, trách nhiệm bên nhận và bằng chứng xử lý theo nghĩa vụ áp dụng. Đối với backup không cho phép xóa theo từng bản ghi ngay lập tức, cần có lịch loại bỏ, hạn chế truy cập và cơ chế áp dụng lại yêu cầu xóa sau khôi phục, trong phạm vi yêu cầu pháp lý.

### 9.3. Truy vết để đáp ứng yêu cầu của chủ thể dữ liệu

Để hỗ trợ một yêu cầu truy cập, chỉnh sửa hoặc xóa hợp lệ, hệ thống cần trả lời được:

1. Dữ liệu có liên quan đang nằm ở đâu và gắn với những mã định danh nào?
2. Dữ liệu xuất phát từ nguồn nào, được chia sẻ tới những bên nào?
3. Bên nào cần xác minh yêu cầu, ai có quyền quyết định ngoại lệ hoặc nghĩa vụ lưu giữ?
4. Những hệ thống, bản sao và nhà cung cấp nào cần nhận yêu cầu thực hiện?
5. Làm sao xác minh đã thực hiện mà không lưu thêm dữ liệu cá nhân không cần thiết?

Đây là lý do bản đồ luồng dữ liệu và hợp đồng tiếp nhận cần có **chủ sở hữu, đầu mối và cơ chế truy vết**. Không nên dựa vào việc nhân viên nhớ thủ công mọi hệ thống đã nhận dữ liệu.

## 10. Privacy by Design tại điểm truyền và tiếp nhận

### 10.1. Từ yêu cầu nghiệp vụ sang biện pháp kỹ thuật

| Nguyên tắc quyền riêng tư | Quyết định thiết kế có thể kiểm chứng |
| --- | --- |
| Giới hạn mục đích | Mỗi luồng có tên, chủ sở hữu và mục đích; thay mục đích phải được đánh giá |
| Tối thiểu hóa dữ liệu | Schema dùng allowlist; event chỉ gồm trường cần thiết; không nhận các thuộc tính “để dành” |
| Minh bạch | Danh sách các luồng và bên nhận khớp với nội dung thông báo và trải nghiệm thực tế |
| Giới hạn truy cập | Người gửi và consumer có quyền đúng với hoạt động; không cấp quyền toàn bộ theo mặc định |
| Bảo mật | TLS phù hợp, xác thực/ủy quyền, bảo vệ bí mật và kiểm tra tính toàn vẹn |
| Giới hạn thời gian | Retention áp dụng cho dữ liệu chính, log, tệp tạm, queue, backup và bên nhận |
| Trách nhiệm giải trình | Có lịch sử thay đổi contract, phê duyệt luồng và kiểm thử dữ liệu thực tế |
| Quyền của chủ thể dữ liệu | Có cơ chế tìm dữ liệu, cập nhật/xóa phù hợp và phối hợp bên nhận |

### 10.2. Thay đổi schema cũng là thay đổi quyền riêng tư

Giả sử một đội kỹ thuật thêm trường \`dateOfBirth\` vào sự kiện \`customer.updated\` dùng chung. Dù chỉ là thay đổi nhỏ về mã nguồn, tất cả hệ thống subscribe có thể bắt đầu nhận ngày sinh. Vì vậy review API/event schema cần có:

- Lý do nghiệp vụ cho trường mới.
- Danh sách consumer hiện tại và quyền truy cập.
- Phân loại dữ liệu và ảnh hưởng đến chủ thể dữ liệu.
- Thay đổi trong thông báo, hợp đồng, cơ sở xử lý hoặc thời hạn lưu nếu có.
- Kiểm thử xác nhận trường không xuất hiện ở những bên nhận không cần thiết.

Quy trình đánh giá phải bao gồm cả **trường do SDK hoặc thư viện tự thêm**, không chỉ những trường lập trình viên chủ động khai báo.

### 10.3. Khi nào cần PIA/DPIA?

**Privacy Impact Assessment (PIA)** và, trong các khung pháp luật tương ứng, **Data Protection Impact Assessment (DPIA)** giúp đánh giá mục đích, mức cần thiết, tính tương xứng và rủi ro cho cá nhân trước khi triển khai hoạt động xử lý có mức rủi ro đáng kể.

Những trường hợp đáng cân nhắc đánh giá sâu gồm: nhận dữ liệu nhạy cảm, liên kết nhiều nguồn nhằm lập hồ sơ, chia sẻ hành vi chi tiết cho nhiều đối tác, theo dõi trên quy mô lớn, chuyển dữ liệu phức tạp giữa các khu vực tài phán hoặc dùng dữ liệu để đưa ra quyết định tự động có ảnh hưởng lớn.

Hồ sơ đánh giá nên có sơ đồ dữ liệu, vai trò các bên, nguồn và mục đích xử lý, cơ sở và thông báo tương ứng, dữ liệu tối thiểu, khả năng liên kết, rủi ro gây hại, phương án giảm thiểu, rủi ro còn lại, người quyết định và thời điểm rà soát. **Việc phải thực hiện PIA/DPIA và yêu cầu cụ thể phụ thuộc pháp luật áp dụng.**

## 11. Ứng phó sự cố ở luồng gửi/nhận

### 11.1. Ví dụ tín hiệu sự cố

- Tệp chứa dữ liệu khách hàng bị gửi nhầm đến email ngoài danh sách được phép.
- API gửi toàn bộ hồ sơ cho một đối tác chỉ cần mã đơn và trạng thái.
- Access log hoặc lỗi ứng dụng chứa token, email, địa chỉ hay nội dung biểu mẫu.
- Webhook nhận dữ liệu từ nguồn không được phê duyệt hoặc xử lý sự kiện phát lại.
- Bảng dữ liệu cũ được đồng bộ trở lại sau khi có yêu cầu xóa.
- SDK tiếp tục gửi dữ liệu sang bên thứ ba dù người dùng đã thay đổi lựa chọn liên quan.

### 11.2. Quy trình phản ứng có thể áp dụng

1. **Ghi nhận và phân loại:** Luồng nào, bên gửi/nhận nào, trường dữ liệu gì, thời điểm phát hiện và sự thật nào đã xác nhận?
2. **Ngăn việc tiếp tục phát tán:** Tạm dừng luồng lỗi, thu hồi quyền/liên kết, điều chỉnh cấu hình SDK, giới hạn consumer hoặc khóa truy cập bị ảnh hưởng khi cần.
3. **Bảo toàn chứng cứ:** Lưu dấu vết cấu hình, bản ghi quyền, thời điểm, ID thông điệp và bằng chứng truy cập ở phạm vi cần thiết; không làm mất log để “dọn sạch”.
4. **Đánh giá ảnh hưởng:** Có bao nhiêu người, dữ liệu nhạy cảm tới mức nào, bên nào có khả năng đọc, đã truy cập hay trích xuất chưa, tác động có thể xảy ra?
5. **Phối hợp trách nhiệm:** Liên hệ an ninh thông tin, đầu mối quyền riêng tư, pháp chế, nghiệp vụ và bên nhận; đánh giá nghĩa vụ thông báo và hỗ trợ cá nhân theo luật/hợp đồng áp dụng.
6. **Khắc phục nguyên nhân:** Sửa schema, quyền, quy trình phê duyệt, xóa bản sao không cần thiết, bổ sung kiểm thử và theo dõi hiệu quả.

Phân biệt **“dữ liệu có thể bị truy cập”**, **“đã có truy cập”** và **“đã xác nhận bị tải hoặc sử dụng”**. Thiếu log truy cập không chứng minh chắc chắn không ai đọc dữ liệu. Thời hạn báo cáo và ngưỡng thông báo cần xác định theo pháp luật, loại dữ liệu và hoàn cảnh cụ thể; không áp dụng một mốc chung cho mọi sự cố.

## 12. Tình huống thực hành

### Tình huống A — Dịch vụ giao hàng nhận dư dữ liệu khách hàng

Đội tích hợp xây dựng API gửi thông tin đơn hàng cho đơn vị vận chuyển. Để tiết kiệm công sức mapping, nhóm gửi nguyên đối tượng \`CustomerProfile\` gồm tên, số điện thoại, địa chỉ, ngày sinh, điểm thưởng và lịch sử mua hàng. Đối tác chỉ cần liên hệ và giao đơn.

**Phân tích:**

- Mục đích giao hàng không chứng minh được nhu cầu truyền tất cả trường.
- Dữ liệu dư làm tăng số nơi lưu và rủi ro nếu nhà cung cấp bị sự cố.
- Việc sử dụng HTTPS chỉ bảo vệ một phần đường truyền; không giải quyết vấn đề gửi dữ liệu thừa.

**Hướng xử lý:**

1. Xác định contract riêng cho giao hàng gồm các trường thật sự cần theo nghiệp vụ.
2. Dùng mapping theo allowlist, kiểm thử payload đầu ra và yêu cầu API từ chối trường không được phê duyệt khi phù hợp.
3. Rà soát dữ liệu dư đã chuyển, hạn lưu và khả năng phối hợp xử lý tại bên nhận.
4. Cập nhật bản đồ luồng, điều kiện chia sẻ, kiểm thử và giám sát thay đổi schema.

**Bài học:** Controller và bên tham gia phải kiểm soát dữ liệu ngay ở biên chia sẻ; không đưa toàn bộ object nội bộ ra ngoài chỉ vì thao tác lập trình thuận tiện.

### Tình huống B — Nhận tệp email từ đối tác để gửi bản tin

Một đối tác gửi CSV chứa 50.000 email và nói rằng các địa chỉ này “đã đồng ý nhận tin”. Hệ thống marketing có thể nhập tệp ngay, nhưng chưa rõ người liên quan được thông báo về bên nhận và mục đích gửi bản tin cụ thể hay chưa.

**Phân tích:**

- File có đúng cấu trúc không có nghĩa nguồn và điều kiện sử dụng đã được xác minh.
- Tiếp nhận và lưu tệp trước khi đánh giá có thể tạo ra một kho dữ liệu cá nhân không có mục đích được xác nhận.
- Cần xác định vai trò các bên, cơ sở xử lý, điều kiện chia sẻ và khả năng đáp ứng quyền của cá nhân.

**Hướng xử lý:**

1. Tạm dừng nhập vào chiến dịch sản xuất; bảo vệ tệp tạm và giới hạn người truy cập trong thời gian xác minh.
2. Yêu cầu thông tin chứng minh nguồn, mục đích, điều kiện xử lý, phạm vi được chia sẻ và những ràng buộc liên quan.
3. Phối hợp đầu mối phụ trách quyết định có thể tiếp nhận hay phải xóa/trả lại tệp.
4. Nếu được phép xử lý, chỉ nhập trường cần thiết, gắn hạn lưu và cơ chế quản lý lựa chọn/yêu cầu của người liên quan.

**Bài học:** Tính hợp lệ của việc **được nhận và được sử dụng** quan trọng không kém khả năng đọc một tệp CSV.

### Tình huống C — Xóa dữ liệu nhưng queue cũ tạo lại hồ sơ

Người dùng gửi yêu cầu xóa hợp lệ. Hệ thống tài khoản xóa bản ghi và phát sự kiện \`account.deleted\`. Tuy nhiên một consumer đã ngừng hoạt động, sau đó khởi động lại và phát lại sự kiện \`account.updated\` cũ, khiến hồ sơ xuất hiện trở lại ở hệ thống hỗ trợ khách hàng.

**Phân tích:**

- Đây là lỗi **nhất quán vòng đời**, không chỉ lỗi lưu trữ.
- Hàng đợi và cơ chế retry là một phần của phạm vi cần kiểm soát khi xóa dữ liệu.
- Một luồng đồng bộ chỉ dựa vào thời điểm nhận có thể đảo ngược quyết định xóa mới hơn.

**Hướng xử lý:**

1. Khoanh vùng consumer và dừng xử lý lại các sự kiện có thể tái tạo hồ sơ.
2. Thiết kế kiểm tra phiên bản hoặc trạng thái xóa được ưu tiên, cùng quy tắc replay phù hợp.
3. Kiểm tra những bản sao đã nhận lại dữ liệu, xử lý xóa và xác minh kết quả.
4. Thêm kịch bản kiểm thử consumer offline, retry, out-of-order và khôi phục từ backup.

**Bài học:** Quyền xóa chỉ được hỗ trợ hiệu quả nếu cả hệ thống **truyền, nhận, đồng bộ và khôi phục** cùng tôn trọng trạng thái dữ liệu.

### Tình huống D — Công cụ đo lường ghi nguyên URL chứa mã cá nhân

Một ứng dụng đưa email và mã phiên vào query string của đường dẫn xác nhận. Proxy ghi lại toàn bộ URL, công cụ phân tích nhận referrer và một dashboard vận hành được nhiều nhóm truy cập.

**Phân tích:**

- Dữ liệu cá nhân và bí mật đã lan sang các hệ thống ngoài nơi lưu chính.
- Mã hóa HTTPS không ngăn chính các hệ thống hợp lệ ghi lại URL sau khi kết nối được giải mã.
- Phải đánh giá cả mục đích của log và phạm vi đối tác nhận telemetry.

**Hướng xử lý:** Ngừng đưa bí mật và định danh không cần thiết vào URL, dùng cơ chế quản lý phiên an toàn, hạn chế log theo route/allowlist, rà soát các bản sao đã ghi, quyền truy cập và hạn lưu; kiểm thử lại bằng lưu lượng thực tế.

**Bài học:** Điểm nhận không chỉ là API nghiệp vụ; proxy, analytics, trace và hệ thống báo lỗi cũng có thể đang **tiếp nhận dữ liệu cá nhân**.

## 13. Bảng kiểm trước khi triển khai luồng truyền nhận mới

| Câu hỏi cần trả lời | Bằng chứng kiểm tra |
| --- | --- |
| Luồng có mục đích cụ thể và chủ sở hữu rõ ràng không? | Bản đồ luồng, tài liệu nghiệp vụ, quyết định phê duyệt |
| Nguồn dữ liệu và điều kiện sử dụng đã được xác minh chưa? | Hồ sơ nguồn, cơ sở xử lý và ràng buộc liên quan |
| Đã xác định đúng bên kiểm soát, bên xử lý và bên nhận chưa? | Bản đồ vai trò, hợp đồng hoặc chỉ dẫn thích hợp |
| Mỗi trường có thật sự cần; có dữ liệu nhạy cảm hoặc token không? | Data contract và kết quả review danh sách trường |
| Người dùng được thông báo và có lựa chọn phù hợp không? | Nội dung thông báo, luồng giao diện và kết quả kiểm thử |
| Kênh truyền có bảo vệ và xác thực đầu cuối phù hợp không? | Cấu hình TLS, chứng thực dịch vụ và kiểm tra quyền |
| Bên nhận có schema, allowlist và cơ chế chặn dữ liệu dư không? | Kiểm thử với trường ngoài contract và đầu vào lỗi |
| Có kiểm soát giả mạo, phát lại, trùng hoặc out-of-order không? | Kết quả kiểm thử webhook, queue và đồng bộ |
| Log, URL, trace, SDK và vùng lỗi có làm rò rỉ dữ liệu không? | Kiểm tra payload thực tế và chính sách redaction |
| Có kiểm soát quyền truy cập, mục đích dùng tiếp và bên nhận khác không? | Danh sách consumer, quyền truy cập và thay đổi schema |
| Đã có hạn lưu cho dữ liệu chính, queue, tệp tạm, log và backup chưa? | Lịch retention và cơ chế xóa được kiểm chứng |
| Có cơ chế hỗ trợ quyền cá nhân và ngăn dữ liệu bị tái tạo sau xóa không? | Quy trình tra cứu/xóa, kiểm thử replay và restore |
| Có cần đánh giá tác động hoặc xem xét chuyển dữ liệu đặc biệt không? | Hồ sơ PIA/DPIA hoặc quyết định rà soát có căn cứ |
| Khi sự cố xảy ra, ai khoanh vùng và phối hợp thông báo? | Runbook, đầu mối, bài diễn tập và quy trình điều tra |

## 14. Những nhầm lẫn cần tránh

**“Đã dùng HTTPS nên việc truyền dữ liệu đáp ứng mọi yêu cầu quyền riêng tư.”** HTTPS bảo vệ một phần đường truyền. Mục đích, bên nhận, trường dữ liệu, cách lưu và quyền của cá nhân vẫn phải được kiểm soát.

**“Dữ liệu được gửi đến API nghĩa là có thể nhập ngay.”** Cần kiểm tra nguồn, quyền gửi, cấu trúc, phạm vi được phép và mục đích trước khi chấp nhận.

**“Bên nhận là đối tác đã ký hợp đồng nên có thể gửi toàn bộ hồ sơ.”** Hợp đồng không thay thế yêu cầu giới hạn dữ liệu theo mục đích và kiểm tra vai trò/phạm vi xử lý.

**“Schema hợp lệ là dữ liệu đã phù hợp về mặt quyền riêng tư.”** Schema chỉ xác minh định dạng hoặc một số quy tắc nghiệp vụ; không quyết định điều kiện thu thập hoặc chia sẻ.

**“Chỉ database mới cần retention.”** Hàng đợi, log, tệp tạm, analytics, bản sao lưu và hệ thống đối tác cũng cần được quản lý vòng đời.

**“Ẩn trường trong giao diện dashboard nghĩa là dữ liệu chưa từng được ghi nhận.”** Dữ liệu có thể vẫn có trong raw log hoặc công cụ bên nhận; phải kiểm tra nguồn và bản sao thực tế.

**“Xóa bản ghi gốc là đủ.”** Event cũ, cơ chế đồng bộ, backup hoặc consumer chưa hoạt động có thể đưa dữ liệu trở lại nếu không có thiết kế chống tái tạo.

**“Không có log tải dữ liệu chứng tỏ dữ liệu không bị truy cập.”** Log có thể thiếu hoặc không ghi đủ; cần tách bằng chứng xác nhận và giả định.

## Kết luận

**Truyền nhận và tiếp nhận dữ liệu** là những điểm chuyển giao quan trọng trong vòng đời dữ liệu cá nhân. Bảo vệ dữ liệu tại đây không dừng ở mã hóa kết nối: tổ chức phải xác minh **nguồn, mục đích, quyền được gửi/nhận, danh sách trường cần thiết, trách nhiệm của bên nhận và cách dữ liệu được sử dụng sau tiếp nhận**.

Một luồng được thiết kế tốt có **contract rõ ràng, xác thực và phân quyền phù hợp, kiểm tra dữ liệu đầu vào, giới hạn chia sẻ, kiểm soát log và bản sao, thời hạn lưu, cơ chế xóa và truy vết quyền của chủ thể dữ liệu**. Khi những yêu cầu đó được thực thi từ thiết kế đến vận hành, Privacy by Design trở thành kiểm soát có thể đo và kiểm chứng trong từng lần dữ liệu cá nhân đi từ hệ thống này sang hệ thống khác.
