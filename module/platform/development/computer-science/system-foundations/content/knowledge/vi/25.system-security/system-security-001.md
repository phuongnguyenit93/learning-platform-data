# Mô hình đe dọa, tài sản cần bảo vệ và ranh giới tin cậy

Một hệ thống máy tính có thể chứa dữ liệu quan trọng, chạy các dịch vụ thiết yếu và kết nối với nhiều thiết bị hoặc mạng khác nhau. Mỗi kết nối, tài khoản, tiến trình, thành phần phần mềm và vùng lưu trữ đều có thể trở thành nơi phát sinh rủi ro. Muốn bảo vệ hệ thống có hiệu quả, trước hết cần trả lời ba câu hỏi: **điều gì cần được bảo vệ, ai hoặc điều gì có thể gây hại, và tại những điểm nào hệ thống chuyển từ một miền kiểm soát sang miền khác?**

Ba câu hỏi này là trọng tâm của mô hình đe dọa (*threat modeling*). Mô hình đe dọa mô tả tài sản, tác nhân, luồng dữ liệu, ranh giới tin cậy, các tình huống tấn công có thể xảy ra và biện pháp giảm thiểu tương ứng. Nó giúp nhóm phát triển và vận hành xem xét bảo mật ngay từ thiết kế, thay vì chỉ tìm lỗi sau khi hệ thống đã được triển khai.

Trong phạm vi nền tảng hệ thống máy tính, mô hình đe dọa kết nối nhiều kiến thức: quyền của tiến trình và nhân hệ điều hành, không gian địa chỉ và bộ nhớ, giao thức mạng, xác thực, lưu trữ, ảo hóa, container và hệ phân tán. Một ranh giới bảo vệ có thể nằm giữa người dùng và dịch vụ mạng, giữa tiến trình người dùng và nhân, giữa hai máy ảo, hoặc giữa hai khách hàng cùng sử dụng một dịch vụ nhiều người thuê (*multi-tenant*).

## 1. Mô hình đe dọa là gì?

**Mô hình đe dọa** là cách mô tả có cấu trúc những gì có thể bị tấn công trong một hệ thống, những điều kiện khiến cuộc tấn công có thể xảy ra, hậu quả đối với tài sản và cách giảm thiểu rủi ro. Mô hình này là một bản phân tích phục vụ quyết định kỹ thuật; nó không phải lời cam kết rằng mọi cuộc tấn công đều đã được biết hoặc hệ thống chắc chắn an toàn.

Một mô hình đe dọa hữu ích thường trả lời:

- Hệ thống và chức năng nào nằm trong phạm vi phân tích?
- Tài sản nào có giá trị, ai sở hữu và ai được phép sử dụng?
- Những tác nhân nào có thể tương tác với hệ thống, với năng lực và quyền hạn nào?
- Dữ liệu đi qua các thành phần nào và được xử lý ở đâu?
- Những ranh giới tin cậy nào được vượt qua?
- Các mối đe dọa có thể ảnh hưởng đến tính bí mật, toàn vẹn, khả dụng hoặc thuộc tính bảo mật nào khác?
- Biện pháp kiểm soát nào giảm rủi ro, và phần rủi ro còn lại được chấp nhận hay cần xử lý tiếp?

Mô hình đe dọa có thể được lập ở nhiều mức. Ở mức kiến trúc, nhóm xem xét các dịch vụ, mạng, vùng lưu trữ và ranh giới quyền hạn. Ở mức thành phần, nhóm phân tích một tiến trình, thư viện, API hoặc thiết bị. Ở mức vận hành, nhóm xem xét tài khoản quản trị, cập nhật phần mềm, sao lưu, giám sát và quy trình ứng phó sự cố.

Mô hình cần tương xứng với phạm vi và mức độ quan trọng của hệ thống. Một chương trình dòng lệnh chạy cục bộ có thể chỉ cần sơ đồ tiến trình, quyền truy cập tệp và nguồn đầu vào. Một nền tảng phân tán có dữ liệu nhạy cảm cần mô tả thêm danh tính dịch vụ, giao tiếp liên mạng, phân quyền giữa khách hàng, kho bí mật, quy trình triển khai và các phụ thuộc bên ngoài.

### Phân biệt tài sản, mối đe dọa, điểm yếu và rủi ro

Các thuật ngữ sau thường xuất hiện cùng nhau nhưng mô tả những khía cạnh khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tài sản (*asset*) | Dữ liệu, năng lực hoặc thành phần có giá trị cần bảo vệ. | Cơ sở dữ liệu khách hàng, khóa ký, dịch vụ xác thực, máy chủ. |
| Tác nhân đe dọa (*threat actor*) | Cá nhân hoặc tổ chức có khả năng và mục tiêu tác động đến hệ thống. | Kẻ tấn công bên ngoài, nhân viên nội bộ lạm quyền, kẻ tấn công sử dụng tài khoản dịch vụ bị chiếm. |
| Mối đe dọa (*threat*) | Tình huống hoặc hành động có thể gây ảnh hưởng xấu đến tài sản. | Đọc dữ liệu trái phép, sửa bản ghi, làm cạn tài nguyên. |
| Điểm yếu (*vulnerability*) | Lỗi hoặc thiếu sót có thể bị khai thác. | Kiểm tra quyền truy cập thiếu, cấu hình mặc định yếu, thư viện lỗi thời. |
| Biện pháp kiểm soát (*control*) | Cơ chế ngăn ngừa, phát hiện hoặc giảm tác động của mối đe dọa. | Phân quyền, mã hóa, giới hạn tốc độ, nhật ký kiểm toán. |
| Rủi ro (*risk*) | Khả năng xảy ra và hậu quả của một tình huống bất lợi trong bối cảnh cụ thể. | Tài khoản bị chiếm có thể dẫn đến lộ dữ liệu của nhiều khách hàng. |

Một mối đe dọa không đồng nghĩa với một lỗ hổng. Ví dụ, truy cập trái phép vào cơ sở dữ liệu là một mối đe dọa; việc dịch vụ không kiểm tra quyền sở hữu bản ghi là một điểm yếu có thể khiến mối đe dọa thành hiện thực. Rủi ro phụ thuộc vào khả năng khai thác, mức độ phơi bày, giá trị tài sản, biện pháp đang có và hậu quả nếu sự cố xảy ra.

Tương tự, tác nhân đe dọa không nhất thiết là một con người có chủ ý xấu. Phần mềm độc hại, thiết bị bị chiếm quyền, tài khoản bị lộ hoặc một hệ thống phụ thuộc bị xâm nhập đều có thể tạo ra hành vi đe dọa. Lỗi vận hành và sự cố môi trường cũng có thể gây hậu quả giống một cuộc tấn công, dù không có tác nhân cố ý.

## 2. Xác định tài sản cần bảo vệ

Không thể thiết kế biện pháp bảo vệ hợp lý nếu chưa biết điều gì có giá trị. Tài sản không chỉ là dữ liệu. Nó còn gồm dịch vụ, thiết bị, danh tính, khóa mật mã, cấu hình, năng lực tính toán và khả năng khôi phục hệ thống.

### Các nhóm tài sản

| Nhóm | Ví dụ | Hậu quả nếu bị xâm phạm |
|---|---|---|
| Dữ liệu | Hồ sơ cá nhân, thông tin xác thực, mã nguồn, bản sao lưu. | Lộ thông tin, bị sửa sai, mất khả năng khôi phục. |
| Danh tính và thông tin xác thực | Mật khẩu, token, chứng thư, khóa riêng, tài khoản dịch vụ. | Kẻ khác giả mạo người dùng hoặc thành phần hệ thống. |
| Dịch vụ và chức năng | Đăng nhập, thanh toán, DNS, lưu trữ, API. | Dịch vụ ngừng hoạt động hoặc trả kết quả sai. |
| Hạ tầng tính toán | Máy chủ, thiết bị mạng, máy ảo, bộ xử lý, thiết bị đầu cuối. | Chiếm quyền điều khiển, gián đoạn hoặc sử dụng tài nguyên trái phép. |
| Phần mềm và cấu hình | Hệ điều hành, thư viện, image container, pipeline triển khai. | Thực thi mã ngoài ý muốn, duy trì cấu hình không an toàn. |
| Nhật ký và bằng chứng | Nhật ký xác thực, sự kiện hệ thống, dấu vết giao dịch. | Không phát hiện được sự cố hoặc không thể điều tra đáng tin cậy. |
| Năng lực vận hành | Quy trình khôi phục, quyền quản trị, kiến thức vận hành. | Thời gian gián đoạn kéo dài hoặc thao tác sai gây thiệt hại. |

### Đánh giá giá trị và mức độ nhạy cảm

Với mỗi tài sản, cần xác định:

- **Chủ sở hữu:** Ai chịu trách nhiệm về mục đích sử dụng và quyết định bảo vệ tài sản?
- **Người sử dụng:** Ai hoặc thành phần nào cần truy cập tài sản để thực hiện công việc?
- **Phân loại:** Dữ liệu công khai, nội bộ, bí mật hay thuộc nhóm cần bảo vệ đặc biệt?
- **Vị trí:** Tài sản nằm trong bộ nhớ, thiết bị đầu cuối, máy chủ, cache, bản sao lưu hay dịch vụ bên ngoài?
- **Vòng đời:** Tài sản được tạo, truyền, sử dụng, lưu trữ, chia sẻ, sao lưu và hủy như thế nào?
- **Hậu quả:** Điều gì xảy ra nếu tài sản bị đọc, sửa, xóa, giả mạo hoặc không thể truy cập?

Phân loại dữ liệu nên phản ánh tác động thực tế. Một bản ghi công khai có thể không cần giữ bí mật, nhưng vẫn cần tính toàn vẹn nếu nó được dùng để điều khiển thiết bị. Một tệp cấu hình tưởng như không nhạy cảm có thể chứa địa chỉ nội bộ, tên dịch vụ hoặc thông tin giúp kẻ tấn công hiểu cấu trúc hệ thống. Bản sao lưu cũng là tài sản quan trọng vì thường chứa lượng dữ liệu lớn và có thể tồn tại lâu hơn dữ liệu đang hoạt động.

### Các thuộc tính bảo mật

Bộ ba **CIA** là nền tảng để mô tả mục tiêu bảo vệ:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ biện pháp |
|---|---|---|
| Bí mật (*Confidentiality*) | Ai được phép xem dữ liệu? | Kiểm soát truy cập, mã hóa, phân tách tenant. |
| Toàn vẹn (*Integrity*) | Ai được phép thay đổi dữ liệu và làm sao phát hiện thay đổi trái phép? | Phân quyền ghi, kiểm tra tính hợp lệ, chữ ký hoặc mã xác thực thông điệp (MAC), nhật ký. |
| Khả dụng (*Availability*) | Người dùng hợp lệ có thể sử dụng dịch vụ khi cần không? | Dự phòng, sao lưu, giới hạn tài nguyên, chống quá tải, khôi phục. |

Ba thuộc tính này không bao quát mọi yêu cầu. Hệ thống còn có thể cần:

- **Xác thực (*authentication*):** xác minh danh tính của người dùng, thiết bị hoặc dịch vụ.
- **Ủy quyền (*authorization*):** quyết định danh tính đã xác thực được phép làm gì trên tài nguyên nào.
- **Trách nhiệm giải trình (*accountability*):** ghi nhận đủ thông tin để quy một hành động cho danh tính hoặc thành phần chịu trách nhiệm.
- **Tính xác thực (*authenticity*):** xác minh dữ liệu hoặc thông điệp đến từ nguồn được kỳ vọng và chưa bị giả mạo.
- **Tính riêng tư (*privacy*):** kiểm soát việc thu thập, sử dụng, chia sẻ và lưu giữ dữ liệu liên quan đến con người.

Không nên nhầm xác thực với ủy quyền. Một người dùng có thể đăng nhập thành công nhưng vẫn không có quyền đọc hồ sơ của người khác. Tương tự, mã hóa dữ liệu giúp bảo vệ nội dung khi không có khóa phù hợp, nhưng không tự quyết định ai được phép dùng ứng dụng để xem dữ liệu sau khi ứng dụng đã giải mã.

## 3. Tác nhân và năng lực của đối phương

Mô hình đe dọa cần mô tả tác nhân theo năng lực và quyền truy cập, không chỉ gắn nhãn chung như “hacker”. Các câu hỏi thực tế gồm: tác nhân có thể kết nối từ đâu, có tài khoản hợp lệ hay không, có quyền vật lý với thiết bị không, có thể kiểm soát một thành phần phụ thuộc không, và có thể duy trì truy cập trong bao lâu?

Một số nhóm tác nhân thường gặp:

- **Người dùng bên ngoài:** có thể gửi yêu cầu qua giao diện công khai, API hoặc giao thức mạng.
- **Người dùng nội bộ:** có tài khoản hợp lệ nhưng có thể vô tình hoặc cố ý truy cập vượt phạm vi công việc.
- **Quản trị viên hoặc nhà vận hành:** có quyền cao, nên sai sót hoặc tài khoản bị chiếm có thể gây ảnh hưởng rộng.
- **Tài khoản dịch vụ:** tiến trình tự động dùng thông tin xác thực để gọi API, đọc kho dữ liệu hoặc triển khai phần mềm.
- **Thiết bị hoặc máy chủ bị xâm nhập:** có thể gửi yêu cầu độc hại từ một vị trí vốn được hệ thống tin cậy.
- **Nhà cung cấp hoặc phụ thuộc bên thứ ba:** phần mềm, thư viện, dịch vụ định danh, dịch vụ lưu trữ hoặc pipeline của họ có thể trở thành đường xâm nhập gián tiếp.

Năng lực của tác nhân có thể thay đổi theo tình huống. Một người không có tài khoản có thể chỉ truy cập được giao diện công khai. Nếu đánh cắp được token, họ có thể hành động với quyền của tài khoản đó. Nếu chiếm được một tiến trình đang chạy trên máy chủ, họ có thể tiếp cận tài nguyên mà tiến trình được phép dùng. Nếu chiếm quyền nhân hệ điều hành, họ có thể vượt qua nhiều cơ chế cách ly ở cấp tiến trình.

Do đó, mô hình nên ghi rõ **giả định về đối phương**. Ví dụ: “Tác nhân có thể gửi yêu cầu Internet tùy ý nhưng chưa có thông tin xác thực”; hoặc “Tác nhân đã chiếm một tài khoản người dùng thông thường trên một máy chủ nhưng chưa có quyền quản trị”. Những giả định này giúp giới hạn phân tích và chỉ ra khi nào mô hình cần được cập nhật.

## 4. Bề mặt tấn công và luồng dữ liệu

**Bề mặt tấn công** (*attack surface*) là tập hợp các điểm mà qua đó tác nhân có thể tương tác với hệ thống hoặc ảnh hưởng đến hệ thống. Bề mặt này gồm giao diện mạng, cổng dịch vụ, API, tệp đầu vào, thiết bị ngoại vi, tài khoản, giao diện quản trị, thư viện, cấu hình và quy trình triển khai.

Một điểm vào không nhất thiết là một cổng mạng. Tệp được tải lên, gói cập nhật, USB, lệnh gọi hệ thống, thông điệp trong hàng đợi hoặc một bản sao lưu được khôi phục đều có thể đưa dữ liệu hoặc trạng thái không đáng tin vào hệ thống.

### Theo dấu dữ liệu qua hệ thống

Khi mô tả luồng dữ liệu, cần chỉ ra:

1. Dữ liệu hoặc yêu cầu bắt đầu từ đâu.
2. Thành phần nào tiếp nhận và xác thực nó.
3. Dữ liệu được biến đổi hoặc kiểm tra ở những bước nào.
4. Thành phần nào có quyền đọc, ghi hoặc chuyển tiếp dữ liệu.
5. Dữ liệu được lưu ở đâu và được giữ trong bao lâu.
6. Phản hồi hoặc dữ liệu kết quả đi qua những thành phần nào trước khi đến người nhận.

Sơ đồ luồng dữ liệu (*Data Flow Diagram — DFD*) giúp nhóm nhìn thấy các thành phần, kho dữ liệu, luồng truyền và ranh giới tin cậy. Một sơ đồ không cần mô tả mọi chi tiết triển khai; nó cần đủ chính xác để xác định nơi dữ liệu đi vào, nơi quyền hạn thay đổi và nơi có thể phát sinh rủi ro.

~~~mermaid
flowchart LR
    subgraph EXT["Miền bên ngoài"]
      U["Người dùng / thiết bị"]
      IDP["Nhà cung cấp danh tính"]
    end
    subgraph EDGE["Vùng biên dịch vụ"]
      G["Cổng API / bộ cân bằng tải"]
    end
    subgraph APP["Vùng ứng dụng"]
      A["Dịch vụ ứng dụng"]
      Q["Hàng đợi công việc"]
      W["Tiến trình nền"]
      A --> Q
      Q --> W
    end
    subgraph DATA["Vùng dữ liệu"]
      DB[("Cơ sở dữ liệu")]
      OBJ[("Kho đối tượng")]
      LOG[("Kho nhật ký")]
    end
    U -->|Đăng nhập| IDP
    IDP -->|Token| U
    U -->|HTTPS + token| G
    G -->|Yêu cầu đã định tuyến| A
    A -->|Truy vấn có phân quyền| DB
    A -->|Đọc / ghi tệp| OBJ
    W -->|Đọc tệp cần quét| OBJ
    W -->|Cập nhật trạng thái| DB
    A -->|Sự kiện kiểm toán| LOG
    W -->|Kết quả xử lý| LOG
    style EXT stroke-dasharray: 5 5
    style EDGE stroke-dasharray: 5 5
    style APP stroke-dasharray: 5 5
    style DATA stroke-dasharray: 5 5
~~~

Sơ đồ chỉ là ví dụ khái quát. Trong một triển khai thực tế, mỗi vùng có thể gồm nhiều máy chủ, subnet, tiến trình, dịch vụ quản lý khóa và hệ thống giám sát. Các đường kết nối cũng cần thể hiện giao thức, loại dữ liệu, danh tính dùng để kết nối và hướng truyền nếu những yếu tố đó ảnh hưởng đến bảo mật.

## 5. Ranh giới tin cậy

**Ranh giới tin cậy** (*trust boundary*) là vị trí mà dữ liệu, yêu cầu hoặc quyền điều khiển đi qua giữa hai miền có giả định bảo mật khác nhau. Khi vượt qua ranh giới, hệ thống cần xem xét lại danh tính, quyền hạn, tính hợp lệ của dữ liệu và mức độ tin cậy có thể đặt vào nguồn gửi.

Ranh giới tin cậy không chỉ là tường lửa hoặc ranh giới giữa hai mạng. Nó có thể xuất hiện:

- Giữa người dùng và ứng dụng.
- Giữa Internet và mạng nội bộ.
- Giữa tiến trình người dùng và nhân hệ điều hành.
- Giữa hai tiến trình chạy với danh tính hoặc quyền khác nhau.
- Giữa máy ảo và hypervisor.
- Giữa container và nhân máy chủ dùng chung.
- Giữa hai khách hàng trong một dịch vụ nhiều người thuê.
- Giữa dịch vụ nội bộ và nhà cung cấp bên ngoài.
- Giữa môi trường phát triển, kiểm thử và sản xuất.

### Ranh giới quyền trong hệ điều hành

CPU và hệ điều hành cung cấp các cơ chế phân tách quyền. Ở chế độ người dùng, tiến trình thường không được trực tiếp thực hiện các thao tác đặc quyền hoặc truy cập tùy ý vào bộ nhớ của tiến trình khác. Khi cần dịch vụ hệ thống, tiến trình gọi system call để chuyển quyền điều khiển vào nhân theo giao diện được định nghĩa.

Ranh giới user mode/kernel mode là ranh giới bảo mật quan trọng. Nhân cần kiểm tra tham số, con trỏ, quyền truy cập và trạng thái của yêu cầu trước khi thao tác trên tài nguyên đặc quyền. Nếu nhân xử lý dữ liệu đầu vào không an toàn hoặc có lỗi quản lý bộ nhớ, kẻ tấn công có thể tìm cách vượt qua sự cách ly giữa tiến trình và nhân.

Tương tự, quyền truy cập tệp được quyết định bởi danh tính, nhóm, quyền sở hữu, ACL hoặc cơ chế kiểm soát khác của hệ điều hành. Một dịch vụ chạy với quyền quá cao có thể biến lỗi trong dịch vụ thành sự cố ảnh hưởng đến toàn máy. Chạy dịch vụ với tài khoản riêng và quyền tối thiểu giúp giới hạn phạm vi tác động.

### Ranh giới mạng và dịch vụ

Một kết nối đi qua mạng nội bộ không tự động đáng tin. Thiết bị nội bộ có thể bị chiếm quyền, tài khoản có thể bị đánh cắp và cấu hình mạng có thể thay đổi. Vì vậy, mỗi dịch vụ cần xác thực danh tính đối tác và kiểm tra quyền trên từng thao tác quan trọng.

TLS bảo vệ kênh truyền khỏi nghe lén và sửa đổi trên đường truyền khi được cấu hình và xác minh chứng thư đúng cách. Tuy nhiên, TLS không thay thế xác thực người dùng, phân quyền ở API hoặc kiểm tra dữ liệu đầu vào. Một yêu cầu được mã hóa vẫn có thể đến từ tài khoản không có quyền thực hiện thao tác đó.

### Ranh giới ảo hóa và container

Máy ảo thường có hệ điều hành khách riêng và được hypervisor quản lý tài nguyên phần cứng ảo. Ranh giới giữa máy ảo và hypervisor là một lớp cách ly quan trọng; lỗi trong hypervisor hoặc cấu hình chia sẻ thiết bị có thể làm suy yếu lớp cách ly này.

Container thường dùng chung nhân hệ điều hành của máy chủ. Namespace cung cấp góc nhìn tài nguyên được tách biệt; cgroup giới hạn và quản lý mức sử dụng tài nguyên. Các cơ chế này hữu ích nhưng không tương đương với việc mỗi container có một nhân độc lập. Một lỗi nhân có thể ảnh hưởng đến nhiều container trên cùng máy chủ. Vì vậy, cần thận trọng với container chạy đặc quyền, mount thư mục nhạy cảm, socket điều khiển container runtime và quyền truy cập thiết bị.

### Ranh giới giữa các tenant

Trong hệ thống nhiều người thuê, nhiều khách hàng dùng chung ứng dụng, cơ sở dữ liệu hoặc hạ tầng. Ranh giới tin cậy nằm giữa dữ liệu và quyền của từng tenant. Mọi truy vấn, thao tác lưu trữ, cache, hàng đợi và tác vụ nền đều cần giữ đúng ngữ cảnh tenant.

Chỉ kiểm tra quyền ở giao diện người dùng là chưa đủ. Máy chủ phải xác minh quyền ở nơi thực hiện thao tác. Nếu API nhận tenant_id từ yêu cầu nhưng không đối chiếu với danh tính đã xác thực, người dùng có thể thay đổi định danh để thử truy cập dữ liệu của tenant khác. Các khóa cache, tên đối tượng lưu trữ và thông điệp hàng đợi cũng cần tránh trộn dữ liệu giữa các tenant.

## 6. Mối đe dọa thường gặp: STRIDE

STRIDE là một cách phân loại mối đe dọa thường dùng trong mô hình hóa hệ thống. Sáu nhóm giúp nhóm phân tích đặt câu hỏi có hệ thống tại từng thành phần và luồng dữ liệu.

| Nhóm | Ý nghĩa | Câu hỏi phân tích | Ví dụ |
|---|---|---|---|
| Spoofing — Giả mạo | Giả danh người dùng, thiết bị hoặc dịch vụ khác. | Làm sao xác minh nguồn gửi và danh tính? | Kẻ tấn công dùng token bị đánh cắp để giả làm tài khoản hợp lệ. |
| Tampering — Sửa đổi trái phép | Thay đổi dữ liệu hoặc mã mà không được phép. | Dữ liệu có được kiểm tra tính toàn vẹn và quyền ghi không? | Sửa tham số giao dịch hoặc thay image triển khai. |
| Repudiation — Chối bỏ hành động | Hành động xảy ra nhưng thiếu bằng chứng đủ tin cậy để xác định nguồn. | Nhật ký có ghi danh tính, thời điểm và kết quả không? | Người dùng phủ nhận đã thay đổi cấu hình nhưng hệ thống không lưu nhật ký kiểm toán. |
| Information Disclosure — Tiết lộ thông tin | Dữ liệu được lộ cho bên không có quyền. | Dữ liệu có thể bị đọc qua API, log, cache hoặc bản sao lưu không? | API trả về hồ sơ của tenant khác. |
| Denial of Service — Từ chối dịch vụ | Làm giảm hoặc mất khả năng cung cấp dịch vụ. | Tài nguyên có thể bị tiêu thụ không giới hạn không? | Gửi yêu cầu đắt đỏ để làm cạn CPU, bộ nhớ hoặc kết nối. |
| Elevation of Privilege — Leo thang đặc quyền | Có được quyền cao hơn mức được cấp. | Có đường nào vượt qua kiểm tra quyền hoặc ranh giới cách ly không? | Tiến trình người dùng khai thác lỗi để thực thi mã với quyền nhân. |

STRIDE là khung gợi ý, không phải danh sách đầy đủ mọi rủi ro. Một mối đe dọa có thể thuộc nhiều nhóm. Ví dụ, chiếm tài khoản quản trị có thể bắt đầu bằng giả mạo, sau đó dẫn đến tiết lộ dữ liệu, sửa cấu hình và từ chối dịch vụ.

### Dùng STRIDE theo thành phần

Với mỗi thành phần trong sơ đồ, hãy xem nhóm STRIDE nào phù hợp:

- **Tiến trình xác thực:** giả mạo danh tính, sửa đổi phiên, tiết lộ token, từ chối dịch vụ do yêu cầu đăng nhập quá mức.
- **API:** giả mạo yêu cầu, sửa tham số, truy cập dữ liệu ngoài quyền, lạm dụng tài nguyên, leo thang quyền qua lỗi ủy quyền.
- **Cơ sở dữ liệu:** truy cập trái phép, sửa hoặc xóa dữ liệu, lộ bản sao lưu, thiếu nhật ký truy vấn đặc quyền.
- **Hệ thống cập nhật:** gói cập nhật giả, sửa nội dung gói, chối bỏ nguồn phát hành, cài mã độc với quyền cao.
- **Máy chủ và hệ điều hành:** khai thác lỗi dịch vụ, leo thang đặc quyền, chiếm tài nguyên, sửa nhật ký hoặc cấu hình.

Với mỗi luồng dữ liệu, hãy xem nguồn gửi có thể bị giả mạo không, nội dung có thể bị thay đổi không, bên nhận có xác minh dữ liệu không và kênh truyền có được bảo vệ phù hợp không.

## 7. Đánh giá rủi ro và ưu tiên xử lý

Không phải mọi mối đe dọa đều có mức độ quan trọng như nhau. Nhóm cần đánh giá khả năng xảy ra, hậu quả và các điều kiện làm tăng hoặc giảm rủi ro để ưu tiên xử lý.

Một cách đánh giá định tính đơn giản là xem xét:

- **Khả năng xảy ra:** tác nhân có thể tiếp cận điểm vào không, cần năng lực gì, điểm yếu có dễ khai thác không, và có biện pháp kiểm soát hiện hữu nào?
- **Mức độ tác động:** dữ liệu nào bị ảnh hưởng, bao nhiêu người dùng hoặc dịch vụ bị ảnh hưởng, có gây gián đoạn dài hay hậu quả pháp lý không?
- **Phạm vi ảnh hưởng:** sự cố giới hạn trong một tiến trình, một máy, một tenant hay lan sang toàn hệ thống?
- **Khả năng phát hiện và khôi phục:** hệ thống có phát hiện kịp thời, cô lập được và phục hồi dữ liệu hoặc dịch vụ không?

Có thể dùng ma trận xác suất và tác động để phân loại mức ưu tiên:

| Khả năng xảy ra / Tác động | Thấp | Trung bình | Cao |
|---|---:|---:|---:|
| Thấp | Thấp | Thấp | Trung bình |
| Trung bình | Thấp | Trung bình | Cao |
| Cao | Trung bình | Cao | Rất cao |

Ma trận này là công cụ trao đổi và sắp xếp ưu tiên, không phải phép đo chính xác. Nếu dùng thang điểm số, cần định nghĩa rõ ý nghĩa của từng mức và tránh coi phép nhân các điểm thứ bậc là xác suất toán học. Với hệ thống quan trọng, tổ chức có thể dùng phương pháp phân tích rủi ro chính thức hơn, có tiêu chí và người chịu trách nhiệm rõ ràng.

### Ví dụ về một mục rủi ro

| Trường | Nội dung minh họa |
|---|---|
| Tài sản | Hồ sơ khách hàng trong cơ sở dữ liệu. |
| Mối đe dọa | Người dùng tenant A đọc hồ sơ của tenant B. |
| Điểm yếu | API lấy tenant_id từ tham số yêu cầu mà không ràng buộc với danh tính đã xác thực. |
| Điều kiện | Người dùng có tài khoản hợp lệ và có thể sửa tham số yêu cầu. |
| Tác động | Tiết lộ dữ liệu giữa các khách hàng, ảnh hưởng đến quyền riêng tư và uy tín dịch vụ. |
| Kiểm soát | Lấy tenant từ ngữ cảnh danh tính đã xác thực; kiểm tra quyền ở tầng dịch vụ và truy vấn; kiểm thử truy cập chéo tenant; ghi nhật ký truy cập nhạy cảm. |
| Rủi ro còn lại | Cần đánh giá thêm các đường truy cập qua cache, tác vụ nền và công cụ quản trị. |

Một mô hình tốt ghi lại cả biện pháp dự kiến lẫn rủi ro còn lại. Việc “đã có mã hóa” hoặc “đã có tường lửa” không đủ để kết luận rủi ro đã được xử lý; cần xác định biện pháp đó bảo vệ tài sản nào, trước mối đe dọa nào và có được triển khai đúng ở mọi đường truy cập liên quan không.

## 8. Chọn biện pháp bảo vệ theo ranh giới

Biện pháp kiểm soát nên gắn với tài sản, mối đe dọa và điểm chuyển tiếp cụ thể. Một số nguyên tắc thiết kế thường dùng:

### Quyền tối thiểu

Mỗi người dùng, tiến trình và dịch vụ chỉ nhận quyền cần thiết để hoàn thành nhiệm vụ. Tài khoản dịch vụ đọc báo cáo không nên có quyền thay đổi cấu hình hệ thống. Tiến trình xử lý tệp tải lên không nên chạy với quyền quản trị nếu không có yêu cầu đặc biệt.

Quyền tối thiểu làm giảm phạm vi thiệt hại khi tài khoản hoặc thành phần bị chiếm. Cần xem xét cả quyền tạm thời, quyền của nhóm, quyền trên thư mục, token có thời hạn và quyền mà công cụ triển khai cấp cho tiến trình.

### Kiểm tra mọi lần truy cập quan trọng

Quyền cần được kiểm tra tại điểm thực hiện thao tác, không chỉ ở giao diện. Mỗi yêu cầu đọc, ghi, xóa hoặc thay đổi cấu hình cần được ràng buộc với danh tính, tài nguyên và hành động được phép. Không nên dựa vào việc “yêu cầu đến từ mạng nội bộ” hoặc “người dùng đã đăng nhập từ trước” để bỏ qua kiểm tra.

### Mặc định từ chối

Khi chưa có quy tắc cho phép rõ ràng, hệ thống nên từ chối thao tác. Cấu hình mới không nên tự mở quyền rộng; endpoint quản trị không nên được công khai nếu chưa có nhu cầu; lỗi xác thực hoặc kiểm tra quyền không nên biến thành cho phép truy cập.

### Phòng thủ nhiều lớp

Không một biện pháp đơn lẻ nào bảo vệ được toàn bộ hệ thống. Kiểm soát truy cập, phân đoạn mạng, mã hóa, cập nhật, giám sát, sao lưu và ứng phó sự cố cần hỗ trợ lẫn nhau. Nếu một lớp bị vượt qua, các lớp khác vẫn có thể hạn chế tác động hoặc giúp phát hiện sự cố.

### Giảm bề mặt tấn công

Tắt dịch vụ không dùng, bỏ endpoint thử nghiệm, loại bỏ tài khoản mặc định, thu hẹp cổng mạng và giảm quyền của tiến trình. Mỗi thành phần được thêm vào đều tạo thêm mã, cấu hình, phụ thuộc và điểm cần bảo trì.

### Tách biệt nhiệm vụ và vùng ảnh hưởng

Tách tài khoản quản trị khỏi tài khoản sử dụng hằng ngày; tách môi trường phát triển khỏi môi trường sản xuất; tách dữ liệu khách hàng; và giới hạn quyền giữa các dịch vụ. Khi một thành phần gặp sự cố, sự phân tách giúp ngăn sự cố lan rộng.

### Thiết kế có khả năng quan sát và khôi phục

Ghi nhận sự kiện bảo mật đủ để điều tra, nhưng không đưa mật khẩu, token hoặc dữ liệu nhạy cảm không cần thiết vào log. Giới hạn tốc độ, đặt ngưỡng tài nguyên, sao lưu và diễn tập khôi phục để hệ thống có thể tiếp tục hoặc phục hồi sau sự cố.

## 9. Ví dụ thực hành: dịch vụ nhận tệp tải lên

Giả sử một dịch vụ cho phép người dùng đăng nhập, tải tệp lên và chia sẻ tệp với thành viên trong cùng một nhóm. Tệp được lưu trong kho đối tượng; một tiến trình nền quét nội dung và tạo bản xem trước.

### Bước 1: Xác định tài sản và mục tiêu

- Tệp do người dùng tải lên cần giữ bí mật và toàn vẹn theo quyền chia sẻ.
- Thông tin xác thực và token cần được bảo vệ khỏi việc đánh cắp.
- Dữ liệu thành viên và cấu hình chia sẻ cần tránh bị sửa trái phép.
- Dịch vụ tải tệp và tiến trình quét cần khả dụng, không bị làm cạn tài nguyên.
- Nhật ký cần đủ để xác định ai tải lên, chia sẻ hoặc xóa tệp.

### Bước 2: Xác định tác nhân và giả định

- Người dùng hợp lệ có thể gửi tệp và yêu cầu chia sẻ.
- Người dùng độc hại có thể gửi tệp không hợp lệ, kích thước lớn hoặc nội dung được tạo có chủ đích.
- Tài khoản có thể bị đánh cắp.
- Một thư viện phân tích tệp có thể có lỗi.
- Tiến trình quét có thể bị khai thác nếu xử lý định dạng không an toàn.

Giả định trong ví dụ: dịch vụ có xác thực người dùng, nhưng không giả định mọi tệp đã tải lên đều an toàn. Tiến trình quét được xem là thành phần có thể gặp lỗi và cần được giới hạn quyền.

### Bước 3: Xác định ranh giới tin cậy

Các ranh giới quan trọng gồm:

1. Trình duyệt hoặc thiết bị người dùng đi vào cổng dịch vụ.
2. Cổng dịch vụ chuyển yêu cầu đến ứng dụng sau khi xác thực và kiểm tra ban đầu.
3. Ứng dụng ghi tệp vào kho đối tượng và tạo công việc trong hàng đợi.
4. Tiến trình nền đọc tệp chưa được tin cậy để quét và tạo bản xem trước.
5. Kết quả quét được chuyển về dịch vụ để quyết định tệp có thể được chia sẻ hay không.

### Bước 4: Liệt kê mối đe dọa

| Tình huống | Nhóm STRIDE | Tác động có thể xảy ra |
|---|---|---|
| Người dùng sửa mã định danh tệp để đọc tệp của người khác. | Information Disclosure, Elevation of Privilege | Lộ tệp ngoài quyền chia sẻ. |
| Tệp được tạo để kích hoạt lỗi trong thư viện quét. | Elevation of Privilege, Denial of Service | Tiến trình quét bị chiếm hoặc dừng hoạt động. |
| Gửi liên tục tệp rất lớn hoặc yêu cầu tạo bản xem trước tốn tài nguyên. | Denial of Service | Cạn dung lượng, CPU, bộ nhớ hoặc hàng đợi. |
| Token chia sẻ bị đánh cắp. | Spoofing | Người khác truy cập bằng quyền của người có token. |
| Nhật ký không ghi lại người tạo liên kết chia sẻ. | Repudiation | Khó điều tra việc chia sẻ trái phép. |

### Bước 5: Chọn biện pháp kiểm soát

- Kiểm tra quyền sở hữu và quyền chia sẻ ở máy chủ cho mọi thao tác đọc, tải xuống, đổi tên và xóa tệp.
- Dùng định danh tệp khó đoán chỉ như một lớp hỗ trợ; không coi việc khó đoán mã định danh là cơ chế ủy quyền.
- Giới hạn kích thước, loại tệp, thời gian xử lý, số công việc đồng thời và dung lượng theo người dùng.
- Đưa tệp chưa tin cậy vào vùng lưu trữ cách ly; chỉ công bố sau khi quy trình kiểm tra đạt yêu cầu.
- Chạy tiến trình quét với tài khoản riêng, quyền tối thiểu, giới hạn tài nguyên và quyền truy cập chỉ vào vùng cần thiết.
- Cập nhật thư viện phân tích tệp; theo dõi lỗi và cô lập tiến trình khi xử lý thất bại.
- Bảo vệ token chia sẻ bằng thời hạn, phạm vi quyền và khả năng thu hồi phù hợp.
- Ghi nhật ký danh tính, hành động, đối tượng, thời điểm và kết quả; tránh ghi nội dung tệp hoặc bí mật xác thực vào log.
- Sao lưu dữ liệu và kiểm tra khả năng khôi phục.

### Bước 6: Kiểm chứng

Nhóm phát triển cần kiểm thử cả trường hợp hợp lệ lẫn trường hợp vượt ranh giới:

- Người dùng A không thể đọc hoặc xóa tệp riêng của người dùng B.
- Token hết hạn hoặc bị thu hồi không còn cấp quyền truy cập.
- Tệp vượt giới hạn bị từ chối trước khi tiêu thụ tài nguyên quá mức.
- Tiến trình quét không thể đọc thư mục hệ thống hoặc dữ liệu của dịch vụ khác.
- Khi tiến trình quét dừng bất thường, tệp vẫn ở trạng thái cách ly và không tự động được công bố.
- Nhật ký cho phép truy vết ai đã chia sẻ hoặc thu hồi quyền truy cập.

Ví dụ này cho thấy mô hình đe dọa không dừng ở việc liệt kê “có thể bị tấn công”. Mỗi tình huống cần liên kết với tài sản, đường đi, ranh giới, biện pháp kiểm soát và cách kiểm chứng.

## 10. Mô hình đe dọa trong vòng đời hệ thống

Mô hình đe dọa cần được cập nhật khi kiến trúc hoặc môi trường thay đổi. Một mô hình được lập một lần rồi bỏ quên có thể nhanh chóng mất giá trị.

Các thời điểm nên xem xét lại:

- Khi thêm API, giao thức, loại dữ liệu hoặc nhóm người dùng mới.
- Khi chuyển dịch vụ lên cloud, thay đổi nhà cung cấp hoặc kết nối hệ thống bên thứ ba.
- Khi đưa container, máy ảo, hàng đợi hoặc kho dữ liệu mới vào kiến trúc.
- Khi thay đổi cơ chế xác thực, phân quyền, quản lý khóa hoặc triển khai.
- Khi phát hiện lỗ hổng, xảy ra sự cố hoặc có thay đổi đáng kể về tác nhân đe dọa.
- Khi kết quả kiểm thử cho thấy giả định ban đầu không còn đúng.

Một hồ sơ mô hình đe dọa nên có phạm vi, sơ đồ kiến trúc, danh sách tài sản, giả định về tác nhân, các ranh giới tin cậy, danh sách mối đe dọa, mức ưu tiên, biện pháp kiểm soát, rủi ro còn lại và người chịu trách nhiệm. Các quyết định chấp nhận rủi ro cần được ghi rõ ai phê duyệt và khi nào phải xem xét lại.

Mô hình đe dọa bổ trợ cho các hoạt động bảo mật khác:

| Hoạt động | Câu hỏi chính | Quan hệ với mô hình đe dọa |
|---|---|---|
| Thiết kế kiến trúc | Thành phần và luồng dữ liệu được tổ chức thế nào? | Cung cấp sơ đồ và ranh giới để phân tích. |
| Đánh giá mã nguồn | Có lỗi triển khai cụ thể nào không? | Kiểm tra điểm yếu trong các đường đã xác định. |
| Kiểm thử bảo mật | Kiểm soát có hoạt động đúng không? | Xác minh các kịch bản đe dọa và biện pháp giảm thiểu. |
| Quản lý lỗ hổng | Điểm yếu nào cần sửa trước? | Liên kết lỗ hổng với tài sản và tác động. |
| Giám sát và ứng phó | Có dấu hiệu tấn công hoặc sự cố không? | Dùng các kịch bản và tài sản quan trọng để xây dựng cảnh báo. |
| Khôi phục sau sự cố | Làm sao phục hồi dịch vụ và dữ liệu? | Ưu tiên tài sản, phụ thuộc và vùng ảnh hưởng. |

## 11. Những sai lầm thường gặp khi lập mô hình

- **Chỉ liệt kê lỗ hổng:** Mô hình cần bắt đầu từ tài sản, luồng dữ liệu, tác nhân và mục tiêu bảo vệ. Danh sách lỗ hổng rời rạc không cho biết rủi ro nào quan trọng nhất.
- **Coi mạng nội bộ là đáng tin tuyệt đối:** Thiết bị nội bộ và tài khoản hợp lệ vẫn có thể bị chiếm. Cần xác minh danh tính và quyền tại điểm sử dụng tài nguyên.
- **Nhầm xác thực với ủy quyền:** Đăng nhập thành công không có nghĩa người dùng được phép truy cập mọi tài nguyên.
- **Bỏ qua dữ liệu ở trạng thái trung gian:** Cache, hàng đợi, log, tệp tạm và bản sao lưu cũng có thể chứa dữ liệu quan trọng.
- **Chỉ vẽ thành phần mà không vẽ luồng:** Không có luồng dữ liệu thì khó thấy nơi dữ liệu không tin cậy đi vào hoặc quyền hạn thay đổi.
- **Xem container như một máy ảo hoàn toàn độc lập:** Container thường dùng chung nhân; cấu hình đặc quyền và quyền mount có thể làm ranh giới suy yếu.
- **Dùng một điểm số như sự thật tuyệt đối:** Xếp hạng rủi ro phụ thuộc giả định và thang đánh giá. Cần ghi rõ cơ sở của đánh giá.
- **Không xác minh biện pháp kiểm soát:** Một chính sách trên tài liệu không chứng minh rằng cấu hình đang chạy đã thực thi chính sách đó.
- **Không cập nhật mô hình:** Thay đổi kiến trúc, phụ thuộc hoặc quyền truy cập có thể tạo ranh giới và mối đe dọa mới.

## 12. Tự kiểm tra mức độ hiểu

Hãy thử phân tích một dịch vụ có API công khai, cơ sở dữ liệu riêng và một tiến trình nền:

1. Những tài sản nào cần bảo vệ? Hãy nêu ít nhất một tài sản dữ liệu, một tài sản danh tính và một tài sản dịch vụ.
2. Phân biệt một tác nhân đe dọa, một mối đe dọa và một điểm yếu trong tình huống tài khoản dịch vụ bị lộ.
3. Vì sao ranh giới giữa tiến trình người dùng và nhân hệ điều hành khác với ranh giới giữa hai subnet?
4. Một yêu cầu HTTPS đã được mã hóa có thể vẫn vi phạm bảo mật theo cách nào?
5. Dùng STRIDE để nêu một tình huống giả mạo, một tình huống tiết lộ thông tin và một tình huống từ chối dịch vụ.
6. Nếu hai tenant dùng chung cache, cần kiểm tra điều gì để ngăn dữ liệu của tenant này xuất hiện trong phản hồi của tenant kia?
7. Vì sao một tiến trình xử lý tệp không nên có quyền quản trị toàn máy?
8. Một biện pháp kiểm soát đã giảm rủi ro như thế nào, và cần kiểm thử gì để xác minh?

Nếu có thể trả lời bằng cách chỉ rõ tài sản, tác nhân, luồng dữ liệu, ranh giới tin cậy, hậu quả và biện pháp kiểm soát, bạn đã có nền tảng để đọc và xây dựng một mô hình đe dọa cơ bản.

## Kết luận

Mô hình đe dọa giúp biến yêu cầu bảo mật chung thành những câu hỏi cụ thể về tài sản, tác nhân, luồng dữ liệu, ranh giới tin cậy và rủi ro. Tài sản cho biết điều gì cần bảo vệ; tác nhân và mối đe dọa mô tả điều gì có thể xảy ra; điểm yếu giải thích vì sao sự cố có thể xảy ra; còn ranh giới tin cậy chỉ ra nơi hệ thống cần xác minh lại danh tính, quyền hạn và dữ liệu.

Khi gắn các yếu tố này với cơ chế của hệ điều hành, mạng, bộ nhớ, ảo hóa, container và hệ phân tán, người thiết kế có thể chọn biện pháp kiểm soát phù hợp với từng lớp. Mô hình cần được kiểm chứng và cập nhật cùng vòng đời hệ thống để hỗ trợ thiết kế, triển khai và vận hành an toàn hơn.
