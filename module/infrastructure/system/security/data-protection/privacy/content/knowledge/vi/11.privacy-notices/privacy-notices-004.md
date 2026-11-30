# Bên nhận dữ liệu và hoạt động chia sẻ

> **Chương:** Thông báo quyền riêng tư  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Nhận diện những bên có thể tiếp nhận dữ liệu cá nhân, mô tả rõ dữ liệu được chia sẻ cho ai, với mục đích gì và trong điều kiện nào; biến thông tin trong thông báo quyền riêng tư thành những luồng chia sẻ, hợp đồng và kiểm soát kỹ thuật có thể kiểm chứng.

Khi đặt một đơn hàng, khách hàng cung cấp tên, số điện thoại, địa chỉ và thông tin giao dịch cho cửa hàng. Cửa hàng có thể dùng đơn vị vận chuyển, nền tảng thanh toán, nhà cung cấp hạ tầng và dịch vụ gửi email. Ngoài ra, trang web có thể tích hợp công cụ phân tích hoặc SDK quảng cáo tự động gửi sự kiện cho một công ty khác. Câu hỏi của khách hàng rất cụ thể: **Dữ liệu của tôi được đưa cho những ai và họ có thể làm gì với dữ liệu đó?**

Nếu thông báo chỉ viết “Chúng tôi có thể chia sẻ thông tin với những đối tác đáng tin cậy để cải thiện dịch vụ”, người đọc khó biết bên nhận nào cần thiết để giao đơn, bên nào phân tích hành vi, liệu có chuyển tiếp cho nhà thầu phụ và điều gì xảy ra nếu khách từ chối một mục đích tùy chọn. Ngược lại, một thông báo dài liệt kê mọi công nghệ nhưng không giải thích **mục đích, nhóm dữ liệu và vai trò** cũng chưa chắc minh bạch.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, bài học này liên kết việc mô tả bên nhận và chia sẻ dữ liệu với **xác định mục đích, tối thiểu hóa thu thập và chia sẻ, Privacy by Design, lựa chọn và quyền của chủ thể dữ liệu, quản lý nhà cung cấp, lưu giữ, xóa và đánh giá tác động quyền riêng tư**.

> **Giới hạn pháp lý:** Thuật ngữ “bên nhận”, “bên kiểm soát”, “bên xử lý” và “bên thứ ba”, cũng như nội dung thông báo bắt buộc, quyền được biết bên nhận và điều kiện chuyển dữ liệu có thể khác nhau theo hệ thống pháp luật. Bài dùng một số thuật ngữ quen thuộc trong các khung bảo vệ dữ liệu, trong đó có GDPR, để hướng dẫn tư duy. **Không mặc định GDPR áp dụng tại Việt Nam hoặc một mẫu thông báo có thể đáp ứng mọi quốc gia.** Khi triển khai, cần đối chiếu pháp luật áp dụng, hoạt động thực tế, chính sách tổ chức và đánh giá của đầu mối pháp lý/quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bên nhận dữ liệu**, **bên xử lý theo chỉ dẫn**, **bên kiểm soát độc lập**, **bên cùng kiểm soát** và **nhà thầu phụ** theo hoạt động cụ thể.
2. Nhận diện hoạt động **chia sẻ, cung cấp quyền truy cập, chuyển tiếp, công khai hoặc để lộ dữ liệu cho bên khác**, kể cả qua API, SDK, SaaS, tệp xuất và quy trình thủ công.
3. Lập được ma trận **loại dữ liệu – nguồn – mục đích – bên nhận – cơ sở/điều kiện xử lý – vị trí – thời hạn lưu – quyền**.
4. Soạn được đoạn thông báo dễ hiểu về **nhóm bên nhận và từng mục đích chia sẻ**, tránh mô tả quá rộng hoặc gây hiểu nhầm.
5. Xác định thời điểm cần thông báo, rà soát hoặc cập nhật khi thêm nhà cung cấp, mục đích, loại dữ liệu hay luồng chuyển dữ liệu.
6. Thiết kế kiểm soát kỹ thuật và quy trình để dữ liệu **chỉ đến đúng bên nhận được phép và chỉ gồm trường cần thiết**.
7. Sử dụng bản đồ bên nhận để hỗ trợ yêu cầu của chủ thể dữ liệu, xóa dữ liệu, đánh giá tác động và ứng phó sự cố chia sẻ sai.

## 2. Hiểu đúng “bên nhận dữ liệu”

### 2.1. Bên nhận là ai?

Theo nghĩa thực hành, **bên nhận dữ liệu (data recipient)** là cá nhân, tổ chức, hệ thống hoặc đơn vị được cung cấp dữ liệu cá nhân hoặc có khả năng truy cập dữ liệu trong một hoạt động cụ thể. Bên nhận có thể:

- Được gửi dữ liệu trực tiếp qua API hoặc tệp.
- Nhận quyền truy cập vào một hệ thống hoặc dashboard.
- Nhận một sự kiện qua hàng đợi, webhook hoặc SDK.
- Truy cập dữ liệu khi cung cấp dịch vụ hạ tầng, hỗ trợ kỹ thuật hoặc vận hành.
- Nhận thông tin do người dùng hoặc tổ chức chủ động công khai.

Trong pháp luật cụ thể, định nghĩa “recipient” có thể bao gồm cả các bên với vai trò khác nhau và có ngoại lệ nhất định. Vì vậy, **không đồng nhất “bên nhận” với “bên thứ ba” hoặc “bên xử lý”**.

### 2.2. Phân biệt các vai trò thường gặp

| Vai trò | Tiêu chí xem xét | Ví dụ để phân tích | Lưu ý |
| --- | --- | --- | --- |
| **Bên kiểm soát dữ liệu (controller)** | Quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý theo khung luật liên quan | Cửa hàng quyết định thu thông tin để bán và giao sản phẩm | Vai trò gắn với hoạt động, không chỉ tên tổ chức |
| **Bên xử lý (processor)** | Xử lý dữ liệu thay mặt và theo chỉ dẫn phù hợp của controller | Nhà cung cấp vận hành một hệ thống lưu trữ theo chỉ dẫn | Cần kiểm tra hành vi thực tế và phạm vi dịch vụ |
| **Bên kiểm soát độc lập** | Tự quyết định mục đích/phương tiện thiết yếu cho hoạt động của mình | Một đối tác dùng dữ liệu cho mục đích riêng theo điều kiện hợp lệ | Có thể có nghĩa vụ minh bạch, quyền và căn cứ riêng |
| **Các bên cùng kiểm soát (joint controllers)** | Cùng quyết định mục đích và phương tiện thiết yếu của một hoạt động | Hai tổ chức cùng xác định mục đích chương trình và cách xử lý dữ liệu | Không suy chỉ từ việc hai bên hợp tác |
| **Nhà xử lý phụ (subprocessor)** | Thực hiện một phần xử lý theo chuỗi chỉ dẫn thông qua processor | Đơn vị hạ tầng được processor sử dụng để lưu dữ liệu | Phải kiểm tra điều kiện sử dụng và chuỗi nghĩa vụ |
| **Bên nhận** | Được công bố/cung cấp dữ liệu hoặc có quyền truy cập trong hoạt động | Đơn vị giao hàng nhận trường cần giao; nền tảng phân tích nhận sự kiện | Đây là góc nhìn “ai nhận”; vai trò pháp lý cần xác định thêm |

Ví dụ, một đơn vị vận chuyển có thể thực hiện nhiều công đoạn theo các điều kiện khác nhau và có thể có những nghĩa vụ hoặc quyết định độc lập. Không nên tự động gắn nhãn “processor” cho **mọi đơn vị vận chuyển**, hoặc gọi **mọi nhà cung cấp cloud** là bên kiểm soát độc lập.

### 2.3. Nhân viên nội bộ có phải “bên nhận” không?

Một nhân viên được cấp quyền đọc hồ sơ khách hàng trong cùng tổ chức không nhất thiết là một “bên nhận” độc lập theo định nghĩa pháp luật đang xét. Tuy nhiên, quyền truy cập nội bộ vẫn phải được quản lý: **ai truy cập, vì sao, với phạm vi nào và có chuyển dữ liệu sang mục đích khác không**.

Thông báo quyền riêng tư có thể mô tả **nhóm bộ phận hoặc người được phép xử lý** khi cần cho tính minh bạch, nhưng không nên thay việc phân tích vai trò pháp lý bằng một danh sách mọi nhân viên. Phân biệt rõ **đối tượng cần được công bố theo luật** và **đối tượng cần được kiểm soát trong hệ thống**.

### 2.4. “Bên thứ ba”, “đối tác” và “nhà cung cấp” không đủ chính xác

Các từ “đối tác” hoặc “nhà cung cấp” phản ánh quan hệ thương mại, không tự cho biết một tổ chức nhận dữ liệu cho mục đích nào. Hai đối tác cùng được gọi là “dịch vụ công nghệ” có thể rất khác nhau:

- Một bên gửi email xác nhận đơn theo chỉ dẫn.
- Một bên phân tích hành vi người dùng và dùng dữ liệu để cung cấp báo cáo.
- Một bên quảng cáo có thể kết hợp các tín hiệu theo các điều kiện riêng.

Mô tả thông báo cần giúp người liên quan **phân biệt bản chất xử lý và phạm vi bên nhận**, không giấu các mục đích khác nhau dưới cùng một danh xưng rộng.

## 3. Chia sẻ dữ liệu không chỉ là gửi tệp

### 3.1. Những hình thức chia sẻ thường gặp

| Hình thức | Ví dụ | Điểm cần kiểm tra |
| --- | --- | --- |
| **API hoặc webhook** | Gửi thông tin giao hàng, nhận cập nhật trạng thái | Endpoint, bên sở hữu, danh sách trường, xác thực, log và mục đích |
| **SDK/tracker** | App gửi sự kiện sử dụng cho nền tảng phân tích hoặc quảng cáo | Payload thực tế, metadata tự thu, thời điểm tải SDK, lựa chọn người dùng |
| **SaaS/cloud** | CRM, hỗ trợ khách hàng, lưu trữ, xử lý thanh toán | Vai trò, quyền truy cập, vị trí xử lý, nhà xử lý phụ và điều kiện dùng tiếp |
| **Hàng đợi và sự kiện** | Event bus phát sự kiện cho nhiều consumer | Ai được subscribe, dữ liệu ở message, thời hạn giữ và replay |
| **Tệp xuất/batch** | CSV gửi cho nhà cung cấp dịch vụ hoặc phòng ban | Nguồn, danh sách người nhận, trường thừa, thời hạn xóa tệp |
| **Quyền truy cập trực tiếp** | Tài khoản đối tác xem dashboard hoặc kho dữ liệu | Quyền được cấp, mục đích, lịch sử truy cập và khả năng tải xuống |
| **Email hoặc liên kết chia sẻ** | Nhân viên gửi danh sách khách cho nhà cung cấp | Đúng người nhận, quyền liên kết, mã hóa, tồn đọng bản sao |
| **Công khai** | Người dùng bật hồ sơ công khai hoặc bảng thành tích | Phạm vi người xem, thời hạn, khả năng tìm kiếm và chia sẻ lại |
| **Yêu cầu từ cơ quan có thẩm quyền** | Cung cấp hồ sơ theo một yêu cầu hợp lệ | Kiểm tra thẩm quyền, phạm vi, cơ sở và nghĩa vụ thông báo/ngoại lệ |

Một luồng có thể tồn tại mà **không có file xuất hoặc dữ liệu lưu lâu dài**. Ví dụ SDK truy cập thông tin thiết bị và gửi yêu cầu đến máy chủ bên ngoài vẫn là hoạt động cần kiểm kê.

### 3.2. “Chỉ xem” vẫn là một dạng được tiếp cận dữ liệu

Nếu nhà cung cấp được cấp quyền chỉ đọc vào dashboard khách hàng, cần xem quyền đó có cho phép họ nhìn, truy vấn, chụp, tải xuống hoặc kết hợp thông tin hay không. Không thể coi “không được gửi file” là “không có chia sẻ”.

Ngược lại, việc một hệ thống có kết nối mạng đến nhà cung cấp không nhất thiết chứng minh mọi dữ liệu cá nhân đều đã được chia sẻ. Phải kiểm tra **thông tin thực sự truy cập hoặc truyền đi** và cả phạm vi có thể truy cập theo cấu hình.

### 3.3. Chia sẻ cho mục đích ban đầu khác chia sẻ tiếp

Ví dụ: cửa hàng chuyển địa chỉ cho đơn vị vận chuyển để giao một đơn. Đó là mục đích khác với:

- Đơn vị vận chuyển dùng địa chỉ khách để tự tạo danh sách quảng cáo.
- Một bên phân tích kết hợp địa chỉ với định danh từ nhiều dịch vụ.
- Nhà cung cấp chuyển dữ liệu cho công ty khác để huấn luyện mô hình.

Mỗi hoạt động sử dụng hoặc chuyển tiếp cần được xác định **mục đích, vai trò các bên và điều kiện xử lý** riêng. Không nên mặc định rằng quyền nhận để hoàn thành một công việc cũng cho phép mọi mục đích tiếp theo.

## 4. Vì sao cần thông báo về bên nhận và chia sẻ?

### 4.1. Người liên quan cần hiểu điều gì?

Thông tin minh bạch về bên nhận giúp cá nhân:

1. Biết **dữ liệu có rời khỏi tổ chức mà họ đang tương tác hay không**.
2. Hiểu những bên nhận hoặc **nhóm bên nhận** liên quan đến từng mục đích.
3. Đánh giá dữ liệu nào được gửi, liệu có quá mức cần thiết hay không.
4. Hiểu điều kiện lựa chọn hoặc quyền liên quan đến hoạt động chia sẻ.
5. Biết ai có thể cần phối hợp khi họ yêu cầu truy cập, chỉnh sửa, xóa hoặc hạn chế dữ liệu.
6. Hiểu những yếu tố quan trọng của hoạt động chuyển dữ liệu sang khu vực xử lý khác khi luật yêu cầu.

Thông báo là công cụ **giải thích sự thật về xử lý dữ liệu**, không phải một giấy phép rộng cho tổ chức tự do sử dụng hay bán dữ liệu chỉ vì đã viết một câu “có thể chia sẻ”.

### 4.2. Ví dụ góc nhìn của người dùng

Nếu cửa hàng nói: “Chúng tôi chia sẻ tên, địa chỉ và số điện thoại cần thiết cho đơn vị vận chuyển để giao hàng”, người dùng có thể liên hệ điều đó với đơn hàng đã đặt.

Nếu cửa hàng nói: “Chúng tôi cũng gửi sự kiện xem sản phẩm và định danh thiết bị cho nhà cung cấp quảng cáo nhằm cá nhân hóa thông điệp, theo điều kiện xử lý và lựa chọn áp dụng”, người dùng thấy đây là **mục đích khác**.

Sự khác biệt này quan trọng cả khi hai luồng dùng cùng một hạ tầng truyền dữ liệu và cùng được thực hiện qua một SDK hoặc API.

### 4.3. Bên nhận có thể là nhóm hay phải nêu tên?

Một số khung pháp luật cho phép trong những ngữ cảnh nhất định thông báo **bên nhận hoặc nhóm bên nhận**. Ví dụ, GDPR có các nghĩa vụ liên quan đến người nhận/nhóm người nhận trong thông tin cung cấp cho chủ thể dữ liệu; quyền truy cập cụ thể có thể đặt ra yêu cầu khác so với nội dung của thông báo ban đầu.

Vì vậy:

- Không có một quy tắc chung rằng **chỉ ghi “đối tác” là đủ**.
- Cũng không thể khẳng định **luôn phải công bố tên từng công ty trong mọi thông báo** ở mọi quốc gia.
- Cần xem nội dung bắt buộc, mức cụ thể, quy trình yêu cầu quyền, ngoại lệ và khả năng thực hiện nghĩa vụ theo luật áp dụng.

Ngay khi luật cho phép nhóm bên nhận, nhóm đó vẫn phải **đủ rõ để cá nhân hiểu chức năng và phạm vi tiếp cận**. Những nhóm như “đơn vị vận chuyển cho đơn hàng”, “nhà cung cấp gửi email giao dịch” hoặc “nhà cung cấp đo lường quảng cáo theo mục đích đã nêu” hữu ích hơn “các đối tác đáng tin cậy” không có giải thích.

## 5. Những thành phần cần cân nhắc trong đoạn thông báo về chia sẻ

Một đoạn thông báo tốt nên gắn với các thông tin của hoạt động thật:

| Thành phần | Câu hỏi thiết kế | Ví dụ minh họa |
| --- | --- | --- |
| **Mục đích** | Bên nhận dùng dữ liệu để hoàn thành công việc gì? | Giao đơn, xử lý thanh toán, gửi thông báo, phân tích quảng cáo |
| **Bên nhận/nhóm bên nhận** | Ai được tiếp cận, dưới vai trò gì? | Đơn vị vận chuyển được chọn cho đơn hàng |
| **Loại dữ liệu** | Những trường hoặc nhóm dữ liệu nào được chia sẻ? | Mã đơn, tên người nhận, địa chỉ, kênh liên hệ cần thiết |
| **Điều kiện/cơ sở xử lý** | Hoạt động dựa trên căn cứ nào và có quyền lựa chọn nào? | Đánh giá theo dịch vụ, mục đích và luật áp dụng |
| **Phạm vi sử dụng** | Bên nhận chỉ dùng cho việc được giao hay có mục đích riêng? | Chỉ để xử lý yêu cầu giao hàng trong phạm vi xác định |
| **Chuyển tiếp** | Có nhà xử lý phụ hoặc bên tiếp nhận khác không? | Nhà cung cấp hạ tầng phục vụ dịch vụ của bên nhận |
| **Nơi xử lý/chuyển quốc tế** | Có chuyển hoặc truy cập từ khu vực khác không? | Địa điểm/khu vực xử lý được xác minh |
| **Lưu giữ và xóa** | Bên nhận giữ bao lâu; ai yêu cầu xóa? | Theo lịch được phê duyệt và nghĩa vụ liên quan |
| **Quyền và liên hệ** | Cá nhân có thể tìm hiểu hoặc yêu cầu ở đâu? | Kênh yêu cầu quyền của chủ thể dữ liệu |
| **Thời điểm thông báo** | Thông tin có được cung cấp đúng lúc theo luật? | Tại thu thập, trước chia sẻ mới khi cần, hoặc theo điều kiện luật định |

Không phải mọi thông tin đều bắt buộc phải nằm trong **cùng một câu hoặc cùng một màn hình**. Có thể sử dụng bố cục nhiều lớp, liên kết chi tiết hoặc bảng nhóm bên nhận, miễn không giấu nội dung quan trọng và đáp ứng các yêu cầu bắt buộc có liên quan.

### 5.1. Nói đúng “dữ liệu nào”

“Chia sẻ thông tin tài khoản” quá rộng nếu đối tác chỉ nhận tên người nhận và mã đơn. Ngược lại, “chỉ chia sẻ email” có thể sai nếu SDK đồng thời nhận IP, device ID, URL và các sự kiện hành vi.

Nên kiểm tra cả:

- Dữ liệu **do ứng dụng chủ động truyền** trong payload.
- **Metadata** có thể phát sinh khi gửi request, như địa chỉ IP, thông tin thiết bị và thời điểm.
- Dữ liệu **do nhà cung cấp tự thu** qua SDK, cookie hoặc truy cập trực tiếp.
- Dữ liệu **dẫn xuất** được tạo từ việc kết hợp hoặc phân tích.

Không suy ra dữ liệu đã được ẩn danh chỉ vì bỏ tên hoặc chuyển định danh thành mã. Nếu có thể liên kết mã với cá nhân trong bối cảnh thực tế, việc xử lý vẫn có thể thuộc phạm vi bảo vệ dữ liệu cá nhân.

### 5.2. Nói đúng “ai nhận”

Một thông báo có thể dùng nhóm bên nhận, nhưng catalog nội bộ cần biết **đầu nhận thực tế**: tên dịch vụ, tổ chức, chức năng, phiên bản hợp đồng và hệ thống liên quan. Nếu người liên quan yêu cầu thông tin chi tiết mà pháp luật có quy định, tổ chức cần có khả năng truy vết để trả lời chính xác.

Khi đổi nhà cung cấp, cần kiểm tra xem thông báo nhóm bên nhận hiện hành còn phản ánh đúng hoạt động hay không và liệu có phát sinh điều kiện cập nhật hay thông báo thêm.

### 5.3. Nói đúng “để làm gì”

Mục đích cần **cụ thể**. Chẳng hạn:

- “Đơn vị giao hàng nhận thông tin liên hệ và địa chỉ để thực hiện giao đơn đã đặt.”
- “Nhà cung cấp gửi email giao dịch nhận địa chỉ email và nội dung thông báo cần thiết để gửi xác nhận đơn.”
- “Nền tảng phân tích nhận các sự kiện sử dụng được mô tả để đo hiệu quả của tính năng.”

Một câu như “Chúng tôi sử dụng thông tin để cung cấp và cải thiện mọi dịch vụ hiện tại hoặc tương lai” không tự giải thích mục đích của từng luồng chia sẻ và không tự làm hợp lệ việc sử dụng tiếp.

## 6. Lập bản đồ bên nhận từ các luồng dữ liệu thực tế

Thông báo không nên chỉ được viết bởi một nhóm nội dung rồi bỏ qua kiến trúc kỹ thuật. Muốn diễn đạt đúng, phải **khám phá hệ thống và kiểm tra bên nhận có thật**.

### 6.1. Sơ đồ mẫu cho hành trình đặt hàng

~~~mermaid
flowchart TD
    A[Khách hàng cung cấp dữ liệu cho cửa hàng] --> B[Ứng dụng và API đơn hàng]
    B --> C[(Kho đơn hàng)]
    B --> D[Nhà cung cấp xử lý thanh toán]
    C --> E[Thông tin tối thiểu cho đơn vị vận chuyển]
    C --> F[Dịch vụ email giao dịch]
    B -. Sự kiện đo lường theo điều kiện áp dụng .-> G[Nền tảng phân tích]
    B -. Sự kiện quảng cáo nếu được phép .-> H[Nhà cung cấp quảng cáo]
    C -. Sao lưu phục hồi .-> I[Hạ tầng lưu trữ và backup]
    E --> J[Phản hồi trạng thái giao hàng]
    J --> B
~~~

Các mũi tên **nét đứt** minh họa luồng có thể phát sinh theo mục đích/điều kiện riêng, không phải mặc định được phép hoạt động. Sơ đồ này cũng **không khẳng định** tất cả nền tảng thanh toán hoặc nhà cung cấp hạ tầng đều nhận cùng dữ liệu; phải xác minh payload, quyền truy cập và cấu hình thật.

### 6.2. Ma trận nguồn – dữ liệu – bên nhận – mục đích

| Nguồn gửi | Bên nhận/nhóm | Dữ liệu cần đối chiếu | Mục đích dự kiến | Kiểm tra minh bạch |
| --- | --- | --- | --- | --- |
| Checkout | Hệ thống thanh toán | Mã giao dịch, số tiền, thông tin thanh toán theo tích hợp | Xử lý giao dịch | Bên nhận, vai trò, loại dữ liệu, điều kiện xử lý |
| Order service | Đơn vị vận chuyển | Mã đơn, địa chỉ và liên hệ cần thiết | Giao hàng | Giới hạn trường, bên nhận thực tế, lưu/xóa |
| Hệ thống thông báo | Nhà cung cấp email giao dịch | Email, trạng thái đơn phù hợp | Gửi xác nhận và cập nhật giao dịch | Tách email giao dịch khỏi tiếp thị |
| Web/app | Công cụ đo hiệu năng | Sự kiện lỗi hoặc metadata theo thiết kế | Vận hành/đo lường | Kiểm tra SDK và dữ liệu thực tế, cơ sở tương ứng |
| Web/app | Nền tảng quảng cáo | Định danh/sự kiện theo cơ chế được phê duyệt | Cá nhân hóa hoặc đo quảng cáo | Mục đích độc lập, lựa chọn và điều kiện chia sẻ |
| CRM | Nhà cung cấp hỗ trợ | Thông tin cần giải quyết yêu cầu hỗ trợ | Xử lý yêu cầu khách hàng | Chỉ truy cập hồ sơ liên quan; giới hạn hỗ trợ |
| Cơ sở dữ liệu | Hạ tầng backup | Bản sao dữ liệu được bảo vệ | Phục hồi và duy trì dịch vụ | Quyền, vị trí xử lý, lịch lưu, việc khôi phục |

Sơ đồ và bảng phản ánh **các ví dụ cần khảo sát**, không phải hoạt động mặc nhiên của mọi cửa hàng. Những hàng chưa kiểm chứng phải ghi trạng thái **chưa xác minh**, không đưa vào thông báo như sự thật đã được xác nhận.

### 6.3. Những đích thường bị bỏ sót

- CDN, reverse proxy, WAF và hệ thống đo lỗi có thể nhận URL, IP, header hoặc một phần request.
- SDK phân tích và quảng cáo có thể tự gửi thông tin thiết bị ngay lúc khởi tạo.
- Kho log/trace có thể giữ payload hoặc token nếu chưa được cấu hình giảm dữ liệu.
- Nhà cung cấp hỗ trợ có thể có quyền xem bản ghi qua tài khoản quản trị.
- Hàng đợi, dead-letter queue, tác vụ xuất CSV và thư mục chia sẻ có thể lưu bản sao.
- Đối tác có thể sử dụng **subprocessor** hoặc mở quyền truy cập vận hành từ khu vực khác.
- Nhân viên có thể gửi báo cáo thủ công qua email ngoài luồng tích hợp chính.

Cần đối chiếu tài liệu thiết kế, cấu hình API/SDK, danh sách nhà cung cấp, hợp đồng, quyền IAM, lịch export, phỏng vấn người vận hành và **lưu lượng đã kiểm tra trong môi trường được phép**. Không lấy một lần quét không thấy kết nối làm bằng chứng tuyệt đối rằng không có chia sẻ.

## 7. Mẫu thông báo: từ mơ hồ đến cụ thể

### 7.1. Cách viết quá chung

> “Chúng tôi có thể chia sẻ dữ liệu cá nhân của bạn cho các đối tác kinh doanh, đơn vị liên quan và nhà cung cấp đáng tin cậy nhằm phục vụ hoạt động kinh doanh, cải thiện dịch vụ và những mục đích khác.”

**Vấn đề:** Người đọc không biết nhóm bên nhận có chức năng gì, loại dữ liệu được chia sẻ, những mục đích nào độc lập, có công cụ quảng cáo hay không và làm sao thực hiện quyền liên quan.

### 7.2. Mẫu cấu trúc rõ hơn

> **Chia sẻ thông tin khi thực hiện đơn hàng:** Khi bạn đặt hàng, chúng tôi cung cấp cho đơn vị giao hàng được chọn những thông tin cần để giao đơn, chẳng hạn mã tham chiếu, tên người nhận, địa chỉ giao và cách liên hệ phù hợp. Các nhà cung cấp hỗ trợ thanh toán và gửi thông báo giao dịch có thể nhận thông tin cần thiết cho từng dịch vụ.  
>
> **Công cụ phân tích và quảng cáo:** Nếu chúng tôi sử dụng những công cụ này, thông báo riêng sẽ mô tả mục đích, nhóm dữ liệu hoặc sự kiện, bên nhận hoặc nhóm bên nhận, các lựa chọn và điều kiện xử lý tương ứng. Những hoạt động đòi hỏi sự đồng ý trước sẽ không được kích hoạt trước khi có lựa chọn hợp lệ.  
>
> **Quyền của bạn:** Bạn có thể xem thông tin về hoạt động xử lý và gửi yêu cầu theo kênh được cung cấp trong thông báo quyền riêng tư. Phạm vi quyền, điều kiện và ngoại lệ phụ thuộc pháp luật áp dụng.

Đây là **mẫu diễn đạt để học**, không phải chính sách đã được phê duyệt. Không nên dùng nguyên văn nếu tổ chức không thực sự có cơ chế chia sẻ, căn cứ, quyền hoặc kênh tương ứng. Ví dụ, nếu một nền tảng quảng cáo hoạt động ở chế độ khác sự đồng ý, phải trình bày đúng cơ sở/điều kiện xử lý thực tế thay vì mặc định tất cả đều dùng consent.

### 7.3. Bảng nhóm bên nhận trong thông báo

Một cách trình bày khác:

| Nhóm bên nhận | Mục đích chia sẻ | Nhóm dữ liệu | Ghi chú quyền riêng tư |
| --- | --- | --- | --- |
| Đơn vị vận chuyển | Giao đơn theo lựa chọn của khách | Mã đơn, thông tin nhận hàng cần thiết | Chỉ khi phát sinh hoạt động giao |
| Đơn vị thanh toán | Hoàn tất giao dịch | Thông tin giao dịch và thanh toán theo tích hợp | Mô tả vai trò và xử lý độc lập nếu có |
| Nhà cung cấp hạ tầng | Lưu trữ, sao lưu, duy trì dịch vụ | Dữ liệu được xử lý trong hạ tầng theo phạm vi dịch vụ | Kiểm soát quyền truy cập và nhà xử lý phụ |
| Dịch vụ hỗ trợ khách hàng | Giải quyết yêu cầu của khách | Hồ sơ cần thiết cho yêu cầu cụ thể | Giới hạn truy cập theo vụ việc |
| Dịch vụ đo lường/phân tích | Đánh giá chỉ số hoặc hoạt động được mô tả | Sự kiện/metadata đã giảm theo mục đích | Kiểm tra nguồn thu thực tế và cơ sở xử lý |
| Đối tác quảng cáo, nếu có | Phân phối/đo quảng cáo theo mục đích riêng | Dữ liệu và định danh được mô tả cụ thể | Cần đánh giá riêng điều kiện và lựa chọn áp dụng |

Bảng nên **đi cùng** các phần khác của thông báo: mục đích, căn cứ, lưu giữ, quyền, chuyển dữ liệu và cách liên hệ. Không nên coi cột “nhóm dữ liệu” là đủ thay thế mọi yêu cầu thông tin khác của luật.

## 8. Thời điểm và vị trí công bố thông tin

### 8.1. Thông báo tại điểm thu thập

Khi một cá nhân nhập địa chỉ để giao hàng, một mô tả ngắn ngay tại bước giao có thể giúp họ hiểu rằng thông tin sẽ được chuyển tới đơn vị vận chuyển. Chính sách chi tiết có thể bổ sung nhóm bên nhận và các thông tin phải công bố.

Đối với những hoạt động khác như quảng cáo, chia sẻ hành vi hoặc đưa dữ liệu tới nhà cung cấp bên ngoài, cần xem **thời điểm được yêu cầu cung cấp thông tin hoặc thu sự đồng ý/thiết lập lựa chọn** theo luật áp dụng.

Thông báo sau khi luồng bắt đầu có thể không giải quyết được vấn đề nếu luật yêu cầu công bố hoặc đáp ứng điều kiện trước khi xử lý.

### 8.2. Dữ liệu được nhận gián tiếp

Không phải mọi tổ chức đều thu thông tin trực tiếp từ chủ thể dữ liệu. Ví dụ, đơn vị cung cấp dịch vụ có thể nhận hồ sơ từ đối tác, nhà tuyển dụng hoặc khách hàng doanh nghiệp. Cần xác định:

- Ai là bên kiểm soát đối với hoạt động nhận và sử dụng?
- Nguồn dữ liệu từ đâu, và người liên quan đã được cung cấp những thông tin gì?
- Ai chịu trách nhiệm thông báo bổ sung và khi nào?
- Có quy định về ngoại lệ hoặc cách thực hiện nghĩa vụ khi dữ liệu đến từ bên khác không?

Không thể bỏ qua yêu cầu minh bạch chỉ với lời giải thích “dữ liệu do đối tác gửi”. Trách nhiệm và thời hạn thông báo **cần xét theo vai trò và luật áp dụng**, không suy từ cách dữ liệu đi vào hệ thống.

### 8.3. Thông báo nhiều lớp

Một luồng trình bày có thể gồm:

1. **Thông tin ngắn tại thời điểm liên quan:** “Địa chỉ này sẽ được cung cấp cho đơn vị giao đơn của bạn”.
2. **Bảng nhóm bên nhận:** Mục đích, loại dữ liệu và chức năng bên nhận.
3. **Chi tiết theo yêu cầu:** Thông tin bổ sung về nhà cung cấp, chuyển dữ liệu, thời hạn, quyền và liên hệ phù hợp.

Nhiều lớp giúp người dùng đọc được, nhưng **không nên biến thông tin quan trọng thành nội dung khó tìm**, không có liên kết hoạt động hoặc chỉ được hiển thị sau khi xử lý đã bắt đầu.

### 8.4. Ngôn ngữ phù hợp và khả năng tiếp cận

Thông báo cần sử dụng từ dễ hiểu với nhóm người dùng thực tế, bố cục và điều hướng nhất quán, văn bản có thể đọc bằng công nghệ hỗ trợ và lựa chọn được nêu rõ ở vị trí liên quan.

Một bản chính sách dài, nhiều thuật ngữ pháp lý hoặc kỹ thuật không tự bảo đảm thông tin minh bạch. Hãy kiểm thử xem người dùng có thể trả lời: **“Ai nhận dữ liệu của tôi cho việc gì?”** sau khi xem giao diện hay không.

## 9. Chia sẻ dữ liệu nội bộ, liên công ty và công khai

### 9.1. Giữa các bộ phận nội bộ

Nhóm hỗ trợ có thể cần xem trạng thái đơn; nhóm vận chuyển cần địa chỉ; nhóm kế toán cần chứng từ giao dịch. Không có lý do mặc định để mọi bộ phận thấy toàn bộ hồ sơ cá nhân.

Về quản trị, cần xác định **mục đích truy cập theo vai trò, quyền phân cấp và giới hạn xuất dữ liệu**. Về thông báo, mức mô tả bộ phận và hoạt động phụ thuộc nghĩa vụ pháp lý và tính minh bạch trong bối cảnh, không nhất thiết liệt kê từng người dùng nội bộ.

### 9.2. Giữa các công ty trong cùng tập đoàn

“Cùng tập đoàn” không tự đồng nghĩa “cùng một controller” hoặc “không có chia sẻ”. Nếu nhiều pháp nhân tham gia, cần đánh giá vai trò, mục đích và điều kiện chuyển dữ liệu giữa họ.

Ví dụ, công ty A xử lý đơn cho khách hàng của mình còn công ty B muốn dùng lịch sử mua để quảng cáo cho sản phẩm khác. Đây có thể là mục đích và bên nhận khác dù cùng nhóm sở hữu; phải được phân tích và thông tin phù hợp.

### 9.3. Người dùng chủ động công khai dữ liệu

Một mạng xã hội hoặc nền tảng học tập có thể cho người dùng đăng hồ sơ, bình luận hoặc kết quả công khai. Điều đó cần được mô tả:

- Ai có thể xem: nhóm lớp, người có liên kết, toàn bộ Internet?
- Dữ liệu có được lập chỉ mục tìm kiếm hoặc chia sẻ lại không?
- Khi đổi từ công khai sang riêng tư, hệ thống thực thi ra sao?
- Có thông tin về người khác được đưa vào nội dung mà không có cơ sở phù hợp không?

**Người dùng tự đăng không đồng nghĩa tổ chức được phép làm dữ liệu công khai cho mọi mục đích khác**, và cũng không bảo đảm có thể xóa hoàn toàn mọi bản sao do người khác đã lưu. Cần minh bạch về giới hạn kỹ thuật và nghĩa vụ theo luật.

## 10. Chia sẻ tiếp và chuỗi nhà cung cấp

### 10.1. Vì sao cần nhìn xa hơn bên nhận trực tiếp?

Ví dụ: cửa hàng sử dụng CRM A. CRM A dùng nhà cung cấp hạ tầng B và dịch vụ hỗ trợ C. Khi xử lý dữ liệu qua chuỗi đó, cần hiểu:

- Vai trò của từng tổ chức và quan hệ chỉ dẫn xử lý.
- Bên nào có thể truy cập dữ liệu và vì mục đích gì.
- Có quyền dùng dữ liệu cho mục đích riêng hay không.
- Có ràng buộc về bảo mật, nhà xử lý phụ, thay đổi chuỗi nhà cung cấp, lưu giữ và xóa không.
- Nơi dữ liệu được lưu hoặc truy cập quản trị.

Không phải mọi nhà xử lý phụ đều phải được liệt kê tên trong mọi thông báo theo mọi luật, nhưng **tổ chức vẫn cần kiểm soát chuỗi xử lý** và cung cấp những thông tin phù hợp với nghĩa vụ áp dụng.

### 10.2. Kiểm tra mục đích sử dụng riêng của bên nhận

Các câu hỏi quan trọng trước khi chia sẻ:

1. Bên nhận dùng dữ liệu **chỉ để thực hiện nhiệm vụ được giao** hay còn dùng để cải thiện dịch vụ riêng, huấn luyện mô hình, quảng cáo hoặc tạo dữ liệu tổng hợp?
2. Những hoạt động riêng đó có dựa trên căn cứ pháp lý và thông báo phù hợp không?
3. Các nhóm dữ liệu có thể được giảm, tách hoặc không gửi không?
4. Tổ chức có thể biết và kiểm soát việc bên nhận chuyển tiếp cho người khác không?
5. Có cơ chế thực hiện quyền, xử lý sự cố và xóa dữ liệu khi chấm dứt hợp tác không?

Từ ngữ trong hợp đồng như “đối tác có thể sử dụng dữ liệu để nâng cao dịch vụ” **không tự làm mọi hoạt động sử dụng lại phù hợp**. Cần làm rõ hành vi thực tế và điều kiện pháp lý tương ứng.

### 10.3. Đánh giá định kỳ nhà cung cấp

Bản đồ bên nhận cần có owner, bản thông báo liên quan, contract, danh sách hệ thống, hình thức truy cập, phạm vi dữ liệu và thời điểm xác minh. Khi nhà cung cấp đổi kiến trúc hoặc thêm subprocessor, cần xem ảnh hưởng đến thông báo, quyền và biện pháp bảo vệ.

Đừng chỉ cập nhật một danh sách “vendor approved” rồi giả định mọi kết nối đang gửi đúng dữ liệu. **Danh sách được phê duyệt và payload thực tế phải khớp nhau.**

## 11. Chuyển dữ liệu qua biên giới

### 11.1. Địa điểm lưu dữ liệu không phải toàn bộ câu chuyện

Một dịch vụ có thể lưu dữ liệu ở một khu vực nhưng đội hỗ trợ tại nơi khác truy cập từ xa, có bản sao backup ở vùng khác hoặc sử dụng nhà xử lý phụ ở quốc gia thứ ba.

Khi rà soát, cần hỏi:

- Dữ liệu được lưu hoặc xử lý ở đâu?
- Có truy cập quản trị, hỗ trợ kỹ thuật hoặc phân tích từ nơi khác không?
- Có bản sao, log, queue hoặc backup sang vùng khác không?
- Vai trò bên gửi và bên nhận, các điều kiện chuyển và cơ chế bảo vệ áp dụng là gì?
- Những thông tin về chuyển quốc tế mà pháp luật yêu cầu có được thông báo đúng không?

### 11.2. Không đồng nhất “có chuyển” với “được phép chuyển”

Việc ghi trong thông báo “dữ liệu có thể được chuyển ra nước ngoài” **không tự hoàn thành mọi điều kiện pháp lý về chuyển dữ liệu**. Tùy luật có thể cần đánh giá, cơ chế bảo vệ, thủ tục hoặc nghĩa vụ khác. Ngược lại, không thể kết luận mọi hoạt động chuyển dữ liệu xuyên biên giới đều bị cấm.

Thông báo phải phản ánh **đường đi thực tế**; việc đáp ứng điều kiện chuyển dữ liệu là một dòng công việc liên quan nhưng không được thay thế bằng một câu văn chung chung.

### 11.3. Cập nhật khi nơi xử lý thay đổi

Chuyển nhà cung cấp, thêm vùng lưu trữ, thay đổi truy cập từ xa hoặc thay công cụ phân tích có thể tạo ra nghĩa vụ xem xét lại. Cần có bước kiểm tra vị trí và phạm vi xử lý trong quy trình quản lý thay đổi, trước khi hệ thống tự động gửi dữ liệu.

## 12. Giới hạn chia sẻ bằng Privacy by Design

Viết thông báo chính xác là cần thiết nhưng **không đủ**. Hệ thống phải thực thi đúng phạm vi chia sẻ đã xác định và được phép.

### 12.1. Chia sẻ tối thiểu

Trước mỗi API hoặc tệp export, hỏi:

1. Bên nhận có cần dữ liệu cá nhân ở mức định danh này không?
2. Có thể chuyển **mã tham chiếu**, trạng thái hoặc dữ liệu tổng hợp thay cho hồ sơ đầy đủ không?
3. Có thể giảm mức chi tiết địa chỉ, thời gian hoặc vị trí không?
4. Bên nhận có cần truy cập liên tục hay chỉ trong khoảng thời gian thực hiện một tác vụ?
5. Hệ thống có tự gửi trường mới khi schema nội bộ thay đổi không?

Ví dụ, với webhook cập nhật vận chuyển, hệ thống nội bộ có thể chỉ cần **mã sự kiện, mã tham chiếu đơn và trạng thái giao hàng**, không cần nhận lại toàn bộ hồ sơ người nhận.

### 12.2. Một số kiểm soát cụ thể

| Biện pháp | Tác dụng | Cần kiểm thử |
| --- | --- | --- |
| **Allowlist trường** | Chỉ gửi dữ liệu đã phê duyệt cho từng mục đích/bên nhận | Thêm trường nội bộ không làm payload đối tác tự mở rộng |
| **Phân quyền dịch vụ** | Giới hạn hệ thống được truy cập và tài nguyên cụ thể | Token/role của đối tác không đọc dữ liệu khách khác |
| **Xác thực và bảo vệ kênh** | Ngăn truy cập trái phép, giả mạo hoặc sửa đổi khi truyền | TLS, kiểm tra chứng chỉ, xác thực endpoint, chống replay khi phù hợp |
| **Kiểm soát SDK** | Hạn chế sự kiện và metadata tự động gửi | Request trước/sau lựa chọn, sau khi rút lại và sau cập nhật SDK |
| **Giới hạn export** | Ngăn tải hoặc gửi danh sách khách lớn ngoài nhu cầu | Quyền, hạn mức, phê duyệt, nhãn và thời hạn liên kết |
| **Ngăn dữ liệu trong log** | Giảm bản sao ngoài luồng chính | Không chứa token, nội dung nhạy cảm hoặc payload toàn phần |
| **Retention theo bên nhận** | Không giữ quá mục đích hoặc nghĩa vụ | Log, cache, queue, backup, dữ liệu của nhà cung cấp |
| **Audit và cảnh báo** | Phát hiện chia sẻ ngoài danh mục | Đích mới, tăng trường/số lượng, quyền mới |

### 12.3. Ví dụ TypeScript: không gửi cả hồ sơ khách

~~~ts
type CustomerProfile = {
  customerId: string;
  email: string;
  phone?: string;
  deliveryAddress?: string;
  birthDate?: string;
  loyaltyScore?: number;
  browsingHistory?: string[];
};

type DeliveryDisclosure = {
  orderReference: string;
  recipientPhone: string;
  deliveryAddress: string;
};

function prepareDeliveryDisclosure(
  orderReference: string,
  customer: CustomerProfile
): DeliveryDisclosure | null {
  if (!customer.phone || !customer.deliveryAddress) {
    return null;
  }
  // Tạo đối tượng mới theo allowlist thay vì gửi trực tiếp CustomerProfile.
  return {
    orderReference,
    recipientPhone: customer.phone,
    deliveryAddress: customer.deliveryAddress
  };
}

// Chỉ gọi API của đối tác đã được phê duyệt, sau khi
// kiểm tra đơn hàng, phương thức giao và điều kiện xử lý.
// Không ghi payload thô vào log và không gắn thêm dữ liệu
// quảng cáo hoặc lịch sử mua vào request.
~~~

Đây chỉ là ví dụ kỹ thuật về **tối thiểu hóa khi chia sẻ**, không phải bộ mã hoàn chỉnh hoặc kết luận ba trường đó luôn cần cho mọi dịch vụ vận chuyển. Hệ thống thực tế phải xác thực đơn hàng, phân quyền người gọi, bảo vệ kết nối, xác minh bên nhận, kiểm tra trường theo từng phương thức giao và xử lý lỗi an toàn.

### 12.4. “Không bán dữ liệu” không có nghĩa “không chia sẻ”

Một tổ chức có thể không bán dữ liệu nhưng vẫn sử dụng SaaS, chia sẻ qua SDK, công khai một số thông tin hoặc cung cấp quyền truy cập cho nhà cung cấp. Nếu thông báo ghi “chúng tôi không chia sẻ dữ liệu với bên nào” trong khi có các luồng đó, cần xem lại tính chính xác.

Ngược lại, thuật ngữ “bán” hoặc “chia sẻ” có **định nghĩa pháp lý đặc thù ở một số khu vực**; không nên tự coi hai khái niệm này giống nhau trong mọi bối cảnh. Thông báo cần diễn đạt theo luật và thực tế, không dùng thông điệp tiếp thị để thay cho kiểm kê bên nhận.

## 13. Mẫu dữ liệu quản trị bên nhận

Để nội dung thông báo có thể được cập nhật, nên duy trì một danh mục cấu trúc cho từng **hoạt động cung cấp dữ liệu**. Không cần ghi thông tin định danh thật của khách hàng vào catalog đó.

### 13.1. Các trường nên có

| Trường quản trị | Ý nghĩa |
| --- | --- |
| \`flow_id\` | ID riêng của luồng chia sẻ |
| \`purpose\` | Mục đích nghiệp vụ cụ thể |
| \`source_system\` | Hệ thống gửi |
| \`recipient_name\` / \`recipient_category\` | Bên nhận thực tế và nhóm mô tả trong thông báo |
| \`recipient_role\` | Phân tích vai trò của bên nhận trong hoạt động |
| \`data_categories\` / \`allowed_fields\` | Nhóm hoặc trường dữ liệu thực sự được chuyển |
| \`transfer_method\` | API, SDK, tệp, quyền truy cập, webhook |
| \`processing_conditions\` | Cơ sở và những điều kiện xử lý phải đáp ứng |
| \`purpose_notice_reference\` | Phiên bản thông báo liên quan đến mục đích/luồng |
| \`locations\` | Vị trí xử lý/lưu trữ/truy cập đã xác minh |
| \`onward_recipients\` | Nhà xử lý phụ hoặc luồng chia sẻ tiếp được biết |
| \`retention\` / \`deletion\` | Lịch giữ và cơ chế xóa theo từng bên |
| \`rights_contact\` | Đầu mối phối hợp yêu cầu của cá nhân |
| \`evidence\` | Tham chiếu hợp đồng, schema, cấu hình hoặc kết quả kiểm tra |
| \`owner\`, \`last_verified\`, \`status\` | Người duy trì, thời điểm và độ tin cậy |

### 13.2. YAML minh họa

~~~yaml
flow_id: "fulfillment-to-carrier"
purpose: "Giao đơn hàng đến địa điểm khách chọn"
source_system: "order-service"
recipient_name: "Nhà vận chuyển được phê duyệt theo đơn"
recipient_category: "Đơn vị vận chuyển"
recipient_role: "Cần xác định theo hoạt động và pháp luật áp dụng"
transfer_method: "HTTPS API"
data_origin: "Thông tin khách cung cấp khi đặt giao hàng"
allowed_fields:
  - "orderReference"
  - "recipientName"
  - "recipientPhone"
  - "deliveryAddress"
excluded_fields:
  - "birthDate"
  - "loyaltyScore"
  - "browsingHistory"
processing_conditions: "Theo hồ sơ mục đích và cơ sở xử lý đã phê duyệt"
purpose_notice_reference: "Phần giao nhận trong thông báo phiên bản hiện hành"
processing_locations: "Chưa xác minh trong ví dụ"
onward_recipients: "Kiểm tra nhà xử lý phụ nếu có"
retention: "Theo lịch lưu và nghĩa vụ được phê duyệt"
deletion: "Theo quy trình phối hợp với bên nhận"
rights_contact: "Đầu mối quyền riêng tư của đơn vị vận hành"
evidence:
  - "Data contract/API schema được kiểm soát"
  - "Kết quả kiểm thử payload thực tế"
owner: "Nhóm vận hành đơn hàng"
status: "illustrative_not_verified"
last_verified: "Chưa xác minh kỹ thuật"
~~~

Đây là **mẫu học tập**, không phải dữ liệu thực và không thể dùng nguyên văn để chứng minh tuân thủ. Cần thay bằng bên nhận, vai trò, hồ sơ xử lý, vị trí và kết quả xác minh của hệ thống thật. Trường \`status\` trong **mẫu catalog bên trong bài học** chỉ mô tả tình trạng minh họa của luồng, hoàn toàn khác trạng thái hoàn thành của tệp bài học.

## 14. Đồng bộ thông báo với hiện trạng hệ thống

### 14.1. Các nguồn bằng chứng

Không chỉ hỏi “ai đang được ghi tên trong hợp đồng?”. Cần đối chiếu:

- Danh sách nhà cung cấp và hồ sơ quản lý vendor.
- API schema, service account, endpoint và cấu hình webhook.
- Danh sách SDK, script bên thứ ba, thẻ theo dõi và cấu hình cookie.
- Cấu hình event bus, consumer, ETL, export và công cụ phân tích.
- Vai trò IAM, quyền dashboard, nhóm người dùng hỗ trợ.
- Vùng lưu trữ, backup và danh sách subprocessor được khai báo.
- Luồng thủ công qua tệp, email hoặc liên kết chia sẻ.
- Lưu lượng mạng trong môi trường được phép và sự kiện mẫu **được giảm dữ liệu**.

Tài liệu chính sách có thể đã lỗi thời hoặc dùng những mô tả quá rộng, trong khi hệ thống thực tế thay đổi sau một lần cập nhật SDK. Ngược lại, một nhà cung cấp có trong hợp đồng chưa chắc đang nhận dữ liệu ở mọi môi trường. Hãy phân biệt **khả năng truy cập, luồng dự kiến và luồng đã xác minh**.

### 14.2. Gắn phiên bản thông báo với thay đổi kỹ thuật

Khi thêm, đổi hoặc xóa một bên nhận, cần làm rõ:

1. Mục đích có thay đổi hoặc xuất hiện mục đích mới không?
2. Nhóm dữ liệu hoặc mức chi tiết có thay đổi không?
3. Bên nhận có vai trò độc lập, quyền dùng tiếp hoặc nhà xử lý phụ mới không?
4. Địa điểm xử lý và điều kiện chuyển có thay đổi không?
5. Việc thay đổi có làm phát sinh nghĩa vụ thông báo, lựa chọn mới hoặc PIA/DPIA không?
6. Hạn lưu, quyền của cá nhân và quy trình xóa có thay đổi không?
7. Cần cập nhật thông báo ở đâu, từ thời điểm nào, và cơ chế phát hành kỹ thuật có chặn luồng khi chưa được phê duyệt không?

Một thông báo không nên liệt kê bên nhận **chưa được xác minh** như một khẳng định chắc chắn. Khi thông tin còn thiếu, ghi rõ trong hồ sơ nội bộ và xác định ai phải bổ sung trước khi phát hành.

### 14.3. Quy trình thay đổi tổng thể

~~~mermaid
flowchart TD
    A[Đề xuất thêm hoặc thay đổi luồng chia sẻ] --> B[Xác định mục đích và dữ liệu tối thiểu]
    B --> C[Phân tích bên nhận, vai trò và xử lý tiếp]
    C --> D[Đánh giá điều kiện pháp lý, hợp đồng và rủi ro]
    D --> E[Đối chiếu thông báo và quyền/lựa chọn]
    E --> F{Đã đáp ứng điều kiện liên quan?}
    F -- Chưa --> G[Điều chỉnh hoặc dừng đề xuất]
    F -- Rồi --> H[Phê duyệt data contract và cấu hình]
    H --> I[Kiểm thử payload và quyền truy cập]
    I --> J[Cập nhật catalog, thông báo và ngày xác minh]
    J --> K[Theo dõi sau phát hành và rà soát thay đổi]
~~~

Sơ đồ minh họa quy trình quản trị. Các bước thông báo hoặc đánh giá bắt buộc phải được sắp xếp **đúng thời điểm theo luật áp dụng**, không mặc định mọi thay đổi chỉ cần công bố sau khi đã triển khai.

## 15. Bên nhận và quyền của chủ thể dữ liệu

### 15.1. Quyền được biết về việc chia sẻ

Trong các khung pháp luật có quyền được thông tin và quyền truy cập, chủ thể dữ liệu có thể được biết hoặc yêu cầu thông tin về **bên nhận hoặc nhóm bên nhận** theo điều kiện tương ứng. Nội dung và mức độ cụ thể có thể khác giữa thông báo chung với phản hồi yêu cầu truy cập.

Tổ chức cần có khả năng trả lời:

- Những hoạt động xử lý nào liên quan đến người yêu cầu?
- Những loại dữ liệu cá nhân nào được cung cấp?
- Bên nhận nào hoặc nhóm bên nhận nào có liên quan, trong phạm vi luật yêu cầu?
- Mục đích, thời gian và điều kiện xử lý tương ứng là gì?
- Có dữ liệu được nhận gián tiếp hoặc chuyển đến khu vực khác không?

Để phản hồi chính xác, không nên chỉ dựa vào một câu trong chính sách; phải tra cứu được **danh mục luồng và bằng chứng áp dụng cho từng hồ sơ khi cần**.

### 15.2. Quyền đính chính, xóa, hạn chế và rút lại lựa chọn

Khi một cá nhân có yêu cầu hợp lệ, tổ chức cần xác định **bên nhận nào đã nhận dữ liệu liên quan**, và liệu có nghĩa vụ thông báo hoặc phối hợp với những bên đó hay không.

Ví dụ, khách sửa địa chỉ khi đơn chưa giao. Hệ thống có thể cần cập nhật thông tin cho đơn vị vận chuyển trong phạm vi nghiệp vụ. Khi cá nhân rút lại sự đồng ý cho một mục đích tiếp thị, luồng sang nhà cung cấp tương ứng có thể cần dừng và dữ liệu đã chia sẻ phải được xử lý theo điều kiện áp dụng.

Không được mặc định mọi yêu cầu xóa đều tuyệt đối hoặc mọi bản sao đã chuyển đều có thể xóa tức thì. Có thể tồn tại nghĩa vụ lưu chứng từ, giới hạn kỹ thuật ở backup, hoặc các trường hợp ngoại lệ theo luật. Cần minh bạch **những gì đã thực hiện, chưa thực hiện và lý do hợp lệ**.

### 15.3. Truy vết mà không tạo thêm kho dữ liệu quá mức

Để biết dữ liệu của một người đã đến bên nào, có thể cần metadata về:

- Mã luồng và bên nhận tương ứng.
- Loại dữ liệu đã chuyển.
- Mốc thời gian hoặc sự kiện nghiệp vụ liên quan.
- Trạng thái yêu cầu xử lý quyền.

Không nhất thiết giữ **bản sao toàn bộ payload cá nhân** trong nhật ký chia sẻ nếu chỉ cần ID tham chiếu và các thông tin kiểm toán tối thiểu. Hồ sơ kiểm toán cũng cần quyền truy cập, thời hạn và bảo vệ phù hợp.

## 16. Ứng phó sự cố chia sẻ sai bên nhận

### 16.1. Tình huống tín hiệu cảnh báo

- Danh sách khách được gửi nhầm email bên ngoài.
- Nhân viên chia sẻ tệp bằng liên kết “bất kỳ ai có liên kết” quá rộng.
- Tích hợp API gửi cả ngày sinh, token và lịch sử mua cho đơn vị vận chuyển.
- SDK bắt đầu gửi định danh trước khi đủ điều kiện xử lý.
- Nhà cung cấp cấp quyền cho người hoặc subprocessor chưa được đánh giá.
- Dữ liệu từ môi trường production bị sao chép sang thử nghiệm ngoài phạm vi kiểm soát.

Một hoạt động chia sẻ không phù hợp không phải lúc nào cũng có cùng mức độ rủi ro. Cần điều tra thực tế **dữ liệu gì, đã tới đâu, ai có khả năng truy cập, đã có truy cập chưa và hậu quả có thể là gì**.

### 16.2. Quy trình phản ứng

1. **Khoanh vùng:** Xác định luồng, đích, dữ liệu, thời điểm và hệ thống liên quan.
2. **Ngăn tiếp diễn:** Tạm dừng export/SDK/API có vấn đề, thu hồi liên kết/quyền hoặc khóa bí mật bị ảnh hưởng khi cần.
3. **Bảo toàn bằng chứng:** Lưu cấu hình, ID request, bằng chứng truy cập và dấu vết cần thiết; không xóa log bừa bãi.
4. **Đánh giá ảnh hưởng:** Nhóm dữ liệu, số người, mức nhạy cảm, khả năng truy cập/khai thác và rủi ro thực tế.
5. **Phối hợp:** An ninh, pháp chế/quyền riêng tư, chủ nghiệp vụ, bên nhận và bộ phận ứng phó sự cố.
6. **Xem nghĩa vụ thông báo:** Xác định điều kiện, đối tượng, thời hạn theo pháp luật và hợp đồng áp dụng; không tự áp một mốc chung.
7. **Khắc phục:** Giảm trường, sửa phân quyền, rà soát hợp đồng, xử lý bản sao và kiểm thử chống tái diễn.
8. **Cập nhật quản trị:** Sửa bản đồ bên nhận và thông báo nếu chúng không phản ánh thực tế; ghi bài học cải tiến.

Phân biệt **“có khả năng bị xem”** với **“có bằng chứng đã xem hoặc tải xuống”**. Thiếu log không chứng minh chắc chắn không có truy cập; phải mô tả mức độ chắc chắn của bằng chứng.

## 17. Đánh giá tác động quyền riêng tư của hoạt động chia sẻ

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** trong các khung luật có cơ chế tương ứng có thể cần xem xét khi dự kiến chia sẻ dữ liệu theo cách có rủi ro đáng kể đối với cá nhân.

### 17.1. Những dấu hiệu nên xem xét sâu

| Tình huống chia sẻ | Câu hỏi đánh giá |
| --- | --- |
| Chuyển dữ liệu nhạy cảm cho nhiều bên | Có thể giảm người nhận, phạm vi trường hoặc dùng phương án khác không? |
| Chia sẻ vị trí/hành vi chi tiết | Có thể suy luận thói quen, sức khỏe hoặc quan hệ riêng tư không? |
| Bên nhận kết hợp nhiều nguồn | Có tạo hồ sơ mới ngoài kỳ vọng hoặc ảnh hưởng lớn đến cá nhân không? |
| Bên nhận dùng dữ liệu để huấn luyện mô hình | Mục đích, nguồn, loại dữ liệu, khả năng ghi nhớ/suy luận và cơ sở xử lý là gì? |
| Chia sẻ dữ liệu trẻ em hoặc nhóm dễ bị tổn thương | Biện pháp bảo vệ, quyền và thông tin có phù hợp bối cảnh không? |
| Chuyển qua nhiều khu vực tài phán | Có nghĩa vụ bổ sung và rủi ro thực thi quyền khác nhau không? |
| Cung cấp quyền truy cập rộng tới data warehouse | Ai có thể đọc, kết hợp hoặc export dữ liệu; có giám sát không? |
| Không rõ nhà xử lý phụ hoặc retention | Có thể giải trình và thực hiện yêu cầu xóa hoặc sự cố không? |

Hồ sơ đánh giá nên chỉ ra **mục đích chia sẻ, dữ liệu, vai trò bên nhận, mức cần thiết, điều kiện xử lý, nguồn gốc, khả năng sử dụng tiếp, tác động, phương án giảm dữ liệu và biện pháp bảo vệ**. Điều kiện bắt buộc lập PIA/DPIA và nội dung cụ thể tùy pháp luật áp dụng.

### 17.2. Đánh giá cả mức minh bạch

Một hoạt động có thể được bảo vệ kỹ thuật tốt nhưng thông báo khiến người dùng hiểu sai rằng dữ liệu không đến bên ngoài. Ngược lại, một câu thông báo rõ không thay thế việc giới hạn quyền hoặc kiểm soát tính cần thiết. Đánh giá phải xem **cả lời mô tả và cách dữ liệu thực tế di chuyển**.

## 18. Tình huống thực hành

### Tình huống A — Đối tác vận chuyển nhận toàn bộ hồ sơ khách

Cửa hàng gửi đối tượng \`CustomerProfile\` cho đơn vị giao hàng, gồm địa chỉ, điện thoại, ngày sinh, điểm thưởng và lịch sử mua. Thông báo chỉ nói “chia sẻ thông tin cần thiết để giao hàng”.

**Phân tích:**

- Bên nhận có thật, nhưng dữ liệu được gửi **vượt phạm vi có thể cần cho giao đơn**.
- Thông báo không phản ánh đúng việc chuyển các trường dư thừa.
- Rủi ro tăng ở cả quyền riêng tư, quyền truy cập, lưu giữ và xử lý sự cố.

**Hướng xử lý:** Xây data contract theo phương thức giao; chỉ gửi trường thực sự cần; rà soát dữ liệu dư đã chuyển và cách xử lý tại đối tác; cập nhật catalog/kiểm thử. Không chọn “sửa thông báo để hợp thức hóa tất cả trường” thay cho việc giảm dữ liệu.

**Bài học:** Tính minh bạch và tối thiểu hóa phải đi cùng nhau; nêu một mục đích hợp lý không cho phép gửi dữ liệu không cần thiết.

### Tình huống B — Công cụ phân tích mới được thêm bằng script

Nhóm marketing thêm một SDK phân tích qua công cụ quản lý tag. SDK gửi IP, device ID, URL và sự kiện xem sản phẩm đến một nhà cung cấp chưa có trong catalog. Chính sách vẫn chỉ ghi “chúng tôi dùng công cụ nội bộ để đo lường”.

**Phân tích:** Bên nhận và đường đi dữ liệu đã thay đổi; từ “nội bộ” có thể gây hiểu sai. Cần kiểm tra payload thực tế, mục đích đo lường, vai trò bên nhận, cơ sở xử lý và điều kiện chọn tham gia/từ chối khi áp dụng.

**Hướng xử lý:** Tạm dừng hoặc giới hạn luồng cho tới khi được đánh giá; kiểm kê script/SDK, kiểm thử lưu lượng, cập nhật bản đồ bên nhận và nội dung thông báo phù hợp; thiết lập review trước khi thêm tag mới.

**Bài học:** Thay đổi công cụ kỹ thuật có thể tạo **bên nhận mới** dù không sửa mã backend.

### Tình huống C — Nhà cung cấp SaaS dùng subprocessor tại khu vực khác

Một CRM xử lý thông tin khách hàng theo hợp đồng. Nhà cung cấp thông báo sẽ chuyển một phần hạ tầng và hoạt động hỗ trợ sang một khu vực khác, đồng thời thêm nhà xử lý phụ.

**Phân tích:** Cần đánh giá **vai trò thực tế, dữ liệu và quyền truy cập của bên mới, vị trí xử lý, điều kiện sử dụng subprocessor, quyền, hạn lưu và nghĩa vụ về chuyển dữ liệu**. Không tự suy rằng chỉ đổi máy chủ nên không ảnh hưởng gì tới thông báo.

**Hướng xử lý:** Rà soát thỏa thuận, dữ liệu thật, cơ chế bảo vệ và điều kiện pháp lý; cập nhật catalog, thông báo và thủ tục liên quan theo yêu cầu; bảo đảm vẫn phối hợp được khi cá nhân yêu cầu quyền hoặc khi có sự cố.

**Bài học:** Thông tin về bên nhận phải được quản lý theo **chuỗi xử lý**, không chỉ nhà cung cấp đầu tiên.

### Tình huống D — Người dùng hỏi ai đã nhận dữ liệu của mình

Một khách hàng yêu cầu biết những bên nào đã nhận dữ liệu cá nhân. Nhân viên hỗ trợ chỉ gửi đường dẫn chính sách, trong đó nêu chung “các đối tác đáng tin cậy”; không ai có danh sách bên nhận thực tế của giao dịch.

**Phân tích:** Đường dẫn chính sách có thể không đủ để đáp ứng một yêu cầu quyền cụ thể, tùy nghĩa vụ pháp luật áp dụng. Nếu không có catalog và khả năng truy vết, tổ chức khó phản hồi chính xác, đặc biệt khi người dùng yêu cầu thông tin chi tiết.

**Hướng xử lý:** Xác minh yêu cầu theo mức cần thiết; rà soát danh mục luồng, dữ liệu thực tế và bên nhận liên quan; xác định phạm vi nghĩa vụ, ngoại lệ và thời hạn theo luật; trả lời có căn cứ, đồng thời khắc phục việc thiếu truy vết.

**Bài học:** Thông báo minh bạch cần được hỗ trợ bởi **khả năng chứng minh và truy xuất thông tin bên nhận**.

### Tình huống E — Tệp khách hàng bị gửi nhầm địa chỉ email

Một nhân viên xuất danh sách khách hàng phục vụ xử lý hỗ trợ và gửi nhầm cho địa chỉ email ngoài tổ chức. Tệp có tên, số điện thoại và mô tả yêu cầu. Nhóm vận hành cho rằng dữ liệu “đã mã hóa đường truyền” nên không có vấn đề.

**Phân tích:** Mã hóa trong truyền dẫn không đảm bảo **đúng người nhận**. Phải xác định tệp có thể được mở không, người nhận có truy cập hay tải xuống không, phạm vi ảnh hưởng và nghĩa vụ ứng phó.

**Hướng xử lý:** Ngăn phát tán, liên hệ theo quy trình an toàn với người nhận, thu hồi liên kết/quyền nếu có thể, bảo toàn bằng chứng, đánh giá tác động và điều kiện thông báo; bổ sung kiểm soát export và xác minh người nhận.

**Bài học:** Chia sẻ sai bên nhận là rủi ro quyền riêng tư ngay cả khi nền tảng email vận hành đúng.

### Tình huống F — Công khai tiến độ học ngoài kỳ vọng

Một nền tảng học tập hiển thị bảng thành tích mặc định công khai tên thật và tiến độ hoàn thành khóa học cho mọi người truy cập. Thông báo quyền riêng tư chỉ mô tả lưu tiến độ “để hỗ trợ học tập”.

**Phân tích:** Việc lưu tiến độ phục vụ học tập khác với **công khai cho mọi người**. Cần xác định mục đích chia sẻ công khai, phạm vi người xem, mặc định bảo vệ quyền riêng tư, điều kiện xử lý và khả năng thay đổi.

**Hướng xử lý:** Kiểm tra có thể dùng tên hiển thị hoặc kết quả tổng hợp không; đánh giá mặc định riêng tư và lựa chọn phù hợp; giải thích rõ khi người dùng bật chia sẻ, cùng giới hạn khả năng truy xuất và lưu giữ.

**Bài học:** “Bên nhận” có thể là **công chúng**, không nhất thiết là một nhà cung cấp có hợp đồng.

## 19. Bảng kiểm cho thông báo bên nhận và chia sẻ

| Câu hỏi rà soát | Bằng chứng/kết quả mong đợi |
| --- | --- |
| Có danh mục bên nhận thực tế và nhóm bên nhận phù hợp không? | Catalog với owner, vai trò, hệ thống và trạng thái xác minh |
| Mỗi luồng có mục đích rõ và cụ thể không? | Ma trận mục đích – dữ liệu – bên nhận |
| Những trường nào được gửi thực tế? | Data contract, API schema và kiểm tra payload |
| Có SDK, script, tag hoặc tracker ngoài danh mục không? | Kiểm tra tài nguyên tải và lưu lượng ở web/mobile |
| Có chia sẻ qua export, email, dashboard và quyền truy cập trực tiếp không? | Khảo sát vận hành, quyền và lịch tác vụ |
| Có phân biệt controller, processor, bên kiểm soát độc lập và subprocessor không? | Phân tích theo hoạt động/hợp đồng thực tế |
| Bên nhận có mục đích dùng tiếp hoặc chuyển cho người khác không? | Điều khoản, cấu hình và bằng chứng sử dụng thực tế |
| Có chuyển hoặc truy cập từ khu vực tài phán khác không? | Sơ đồ vị trí xử lý và đánh giá điều kiện chuyển |
| Thông báo giải thích đủ nhóm bên nhận và mục đích theo luật áp dụng không? | Bản thông báo hiện hành được rà soát |
| Loại dữ liệu trong thông báo có khớp với dữ liệu gửi đi không? | So sánh thông báo với contract và traffic |
| Lựa chọn/nghĩa vụ thông báo có được thực thi đúng thời điểm không? | Kiểm thử trước/sau lựa chọn và quy trình phát hành |
| Có hạn chế trường và quyền nhận không? | Allowlist, IAM, giới hạn export, kiểm thử phân quyền |
| Có thời hạn lưu và cơ chế xóa ở từng bên không? | Retention schedule, hợp đồng và quy trình xác nhận |
| Có hỗ trợ yêu cầu cá nhân về bên nhận và quyền liên quan không? | Quy trình tra cứu và phản hồi yêu cầu quyền |
| Có xử lý được sự cố gửi sai người nhận không? | Runbook, đầu mối và kết quả diễn tập |
| Có thay đổi mới về vendor, SDK, mục đích hoặc vị trí xử lý không? | Quy trình kiểm soát thay đổi và phiên bản thông báo |
| Hoạt động rủi ro cao có được sàng lọc PIA/DPIA không? | Hồ sơ đánh giá và người phê duyệt |

## 20. Những nhầm lẫn cần tránh

**“Chỉ chia sẻ khi gửi tệp.”** Sai. API, SDK, quyền truy cập dashboard, công khai, webhook và nhiều phương thức khác cũng có thể cung cấp dữ liệu cho bên nhận.

**“Mọi bên nhận đều là processor.”** Sai. Vai trò phải xác định theo mục đích, phương tiện xử lý thực tế và quy định áp dụng.

**“Chỉ cần ghi ‘đối tác đáng tin cậy’.”** Cách viết quá chung thường không giúp người đọc hiểu ai nhận và để làm gì; phải đối chiếu mức cụ thể mà luật yêu cầu.

**“Muốn minh bạch thì cứ liệt kê tất cả tên nhà cung cấp, không cần mục đích.”** Danh sách tên không thay thế giải thích loại dữ liệu, mục đích, điều kiện và quyền liên quan.

**“Không bán dữ liệu nghĩa là không chia sẻ.”** Chia sẻ có thể xảy ra không kèm tiền, ví dụ qua dịch vụ vận chuyển, SaaS hoặc phân tích.

**“Dữ liệu đã mã hóa nên bên nhận không cần được thông báo.”** Mã hóa giúp bảo mật nhưng không thay thế nghĩa vụ minh bạch hoặc đánh giá việc cung cấp dữ liệu cho bên khác.

**“Nhà cung cấp cloud ở nước ngoài nghĩa là mọi dữ liệu đương nhiên đã đến một quốc gia duy nhất.”** Phải kiểm tra hạ tầng, bản sao, truy cập từ xa và nhà xử lý phụ thực tế.

**“Có hợp đồng với vendor nên vendor có thể dùng dữ liệu vào mọi mục đích.”** Không. Hợp đồng không tự làm hợp lệ mọi hoạt động sử dụng tiếp.

**“Bỏ họ tên là ẩn danh, không cần thông báo chia sẻ.”** Dữ liệu có thể vẫn nhận diện lại bằng ID, IP, vị trí, hành vi hoặc bảng ánh xạ.

**“Thông báo đăng ở website là đủ, không cần đối chiếu dữ liệu thực tế.”** Nếu hệ thống đã đổi SDK hoặc gửi thêm trường, thông báo có thể không còn đúng.

**“Người dùng đã đồng ý nhận bản tin nên có thể chuyển cho nhà quảng cáo.”** Sự đồng ý/lựa chọn phải được xem theo **mục đích, phạm vi và điều kiện áp dụng**, không tự mở rộng sang bên nhận khác.

**“Chỉ cần xóa ở cơ sở dữ liệu gốc khi có yêu cầu.”** Bản sao của bên nhận, log, dữ liệu dẫn xuất và chuỗi nhà cung cấp có thể cần xử lý theo nghĩa vụ liên quan.

**“Gửi nhầm qua kết nối HTTPS thì vẫn an toàn.”** Kênh mã hóa không ngăn được sai đích; cần ứng phó theo phạm vi dữ liệu và khả năng truy cập thực tế.

## 21. Câu hỏi tự kiểm tra

1. Cửa hàng gửi địa chỉ cho hãng vận chuyển và sự kiện xem sản phẩm cho công cụ quảng cáo. Vì sao hai bên nhận cần được mô tả theo mục đích khác nhau?
2. Một công ty chỉ ghi “đối tác và bên liên kết” trong thông báo. Những thông tin nào cần thu thập để cải thiện tính minh bạch?
3. Nếu một SaaS có nhà xử lý phụ ở khu vực khác, những thông tin và điều kiện nào cần được rà soát?
4. Người dùng yêu cầu biết bên nào đã nhận thông tin của mình. Vì sao chỉ có tên nhóm bên nhận trong chính sách có thể chưa đủ cho quy trình phản hồi?
5. Một SDK gửi device ID, IP và URL trong khi thông báo chỉ nói “thu dữ liệu tổng hợp”. Cần kiểm chứng và xử lý chênh lệch đó như thế nào?
6. Dữ liệu tiến độ học được mặc định công khai. Ai là bên có thể tiếp cận và điều đó khác gì với lưu riêng trong tài khoản?
7. Vì sao “không bán dữ liệu” không đồng nghĩa “không có chia sẻ”?
8. Khi nhà cung cấp thêm một trường vào payload webhook, những hệ thống quản trị, kỹ thuật và thông báo nào cần được kiểm tra?
9. Nếu nhân viên gửi nhầm tệp khách hàng cho bên ngoài, mã hóa đường truyền có giải quyết được nguy cơ sai bên nhận không?
10. Nếu bên nhận đề xuất sử dụng dữ liệu đã nhận để huấn luyện mô hình riêng, phải phân tích lại những yếu tố nào?

**Gợi ý phân tích:** Luôn lần lượt xác định **nguồn dữ liệu → mục đích ban đầu → bên nhận cụ thể → loại trường được cung cấp → vai trò và xử lý tiếp → điều kiện pháp lý → minh bạch và quyền → thời hạn lưu/xóa → bằng chứng kiểm chứng**. Hãy phân biệt luồng đã xác minh với luồng chỉ mới được đề xuất.

## Kết luận

**Bên nhận dữ liệu và hoạt động chia sẻ** là phần không thể thiếu của một thông báo quyền riêng tư trung thực và dễ hiểu. Người liên quan cần biết dữ liệu cá nhân của mình có thể đến những bên hoặc nhóm bên nhận nào, để phục vụ **mục đích cụ thể nào**, trong phạm vi xử lý ra sao và có những quyền hay lựa chọn liên quan nào.

Thông báo đúng không được hình thành chỉ bằng câu chữ. Nó phải dựa trên **bản đồ luồng dữ liệu thực tế, phân tích vai trò bên nhận, kiểm soát dữ liệu tối thiểu, hợp đồng và chuỗi nhà cung cấp, đánh giá chuyển dữ liệu, thời hạn lưu, cơ chế xóa, hỗ trợ quyền của chủ thể dữ liệu và quy trình rà soát thay đổi**. Khi nội dung công bố được đồng bộ với API, SDK, quyền truy cập và hoạt động vận hành, **Privacy by Design** giúp bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, kể cả sau khi thông tin đã rời khỏi hệ thống thu thập ban đầu.
