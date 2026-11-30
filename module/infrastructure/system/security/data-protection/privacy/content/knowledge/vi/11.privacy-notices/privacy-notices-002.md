# Thông tin cần có trong một thông báo

Trong chương **Thông báo quyền riêng tư** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một thông báo hiệu quả không chỉ nêu câu “chúng tôi coi trọng quyền riêng tư”. Nó cần giúp một người hiểu **ai đang xử lý dữ liệu cá nhân của họ, dữ liệu nào được thu hoặc tạo, vì sao và bằng cách nào dữ liệu được sử dụng, dữ liệu có đi tới đâu, được giữ bao lâu và người đó có thể thực hiện những quyền hoặc lựa chọn nào**.

Ví dụ, nền tảng học tập có thể thu email khi mở tài khoản, ghi sự kiện hoàn thành bài, tạo chỉ số tiến độ và sử dụng dịch vụ email ngoài tổ chức để gửi thông báo. Nếu thông báo chỉ viết “chúng tôi thu tên và email để cung cấp dịch vụ”, người học sẽ không hiểu hết việc theo dõi tiến độ, tạo dữ liệu mới hay chia sẻ cho nhà cung cấp. Ngược lại, một văn bản liệt kê mọi công nghệ, điều khoản và thuật ngữ mà không giải thích mục đích cũng chưa thực sự minh bạch.

Bài này hướng dẫn cách **xác định, cấu trúc, diễn đạt và kiểm chứng những thông tin cần có trong một thông báo quyền riêng tư** theo cách tiếp cận Privacy by Design. Các mục được nêu là **khung rà soát thực hành**, không phải một danh sách điều khoản pháp lý bắt buộc giống hệt nhau trong mọi quốc gia. Nội dung cụ thể, thời điểm thông báo, mức chi tiết, căn cứ và quyền phải được đối chiếu với pháp luật áp dụng, loại hoạt động xử lý và các chủ thể liên quan.

> **Nguyên tắc:** Thông báo phải mô tả **đúng hoạt động thực tế**, ở mức người đọc có thể hiểu và đưa ra quyết định phù hợp. Một câu chữ chuẩn mực không thể thay thế việc giảm thu thập, phân quyền, quản lý chia sẻ, giới hạn lưu giữ và thực thi quyền của chủ thể dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **privacy notice** là gì và phân biệt với chính sách nội bộ, điều khoản dịch vụ, hợp đồng xử lý dữ liệu và biểu mẫu consent.
2. Nhận diện các nhóm thông tin quan trọng cần cân nhắc: **bên chịu trách nhiệm, thông tin liên hệ, loại dữ liệu, nguồn, mục đích, căn cứ xử lý, người nhận, thời hạn lưu giữ, quyền và lựa chọn**.
3. Biết cách diễn đạt những hoạt động dễ bị bỏ sót như **theo dõi tự động, dữ liệu suy diễn, phân tích hành vi, quyết định tự động, chia sẻ với nhà cung cấp và xử lý ở khu vực khác**.
4. Viết thông báo dễ đọc theo **mô hình nhiều lớp**, hiển thị thông tin phù hợp tại đúng điểm thu thập và cung cấp bản giải thích đầy đủ để tra cứu.
5. Dùng **data inventory**, **data flow map** và **data lineage** để đối chiếu giữa văn bản thông báo và luồng xử lý thực tế.
6. Phân biệt việc thông báo với **xin đồng ý**, và thiết kế cách giải thích lựa chọn, từ chối, rút lại hoặc thực hiện quyền khi áp dụng.
7. Tổ chức quản lý phiên bản, cập nhật thông báo khi thay đổi mục đích, bên nhận, dữ liệu và thời hạn lưu giữ.
8. Kiểm tra chất lượng thông báo bằng tình huống người dùng, danh sách kiểm tra và bằng chứng vận hành.

## 2. Thông báo quyền riêng tư là gì?

**Thông báo quyền riêng tư** (privacy notice) là thông tin tổ chức cung cấp cho cá nhân về hoạt động xử lý dữ liệu cá nhân có liên quan đến họ. Mục đích là làm cho việc xử lý **minh bạch**, để người đọc hiểu được bối cảnh, biết cách kiểm soát thông tin của mình và liên hệ với đơn vị có trách nhiệm.

Một thông báo có thể được đặt ở:

- Màn hình đăng ký tài khoản hoặc điền biểu mẫu.
- Màn hình sử dụng tính năng cần thu loại dữ liệu bổ sung.
- Trang giải thích quyền riêng tư tập trung của sản phẩm.
- Thông báo cho người dùng trước hoặc khi triển khai mục đích mới, tùy điều kiện áp dụng.
- Tài liệu dành cho học viên, nhân viên, phụ huynh, người hướng dẫn hoặc một nhóm chủ thể dữ liệu cụ thể.
- Kênh thích hợp khi dữ liệu được nhận **gián tiếp từ nguồn khác**, tùy yêu cầu về thời điểm và cách thông báo.

### 2.1. Phân biệt những tài liệu thường bị nhầm

| Tài liệu/cơ chế | Chức năng chính | Không nên nhầm với |
| --- | --- | --- |
| **Privacy notice** | Giải thích hoạt động xử lý dữ liệu cho chủ thể dữ liệu. | Bằng chứng người dùng đã đồng ý với tất cả hoạt động. |
| **Privacy policy nội bộ** | Hướng dẫn nhân viên và hệ thống xử lý dữ liệu theo quy tắc của tổ chức. | Thông tin đã được truyền đạt cho từng người liên quan. |
| **Điều khoản sử dụng** | Điều chỉnh quyền, nghĩa vụ khi sử dụng dịch vụ. | Sự đồng ý hợp lệ cho mọi mục đích xử lý cá nhân. |
| **Consent/biểu mẫu lựa chọn** | Ghi nhận lựa chọn cho một hoạt động cụ thể khi consent là cơ sở phù hợp. | Toàn bộ nội dung minh bạch cần cung cấp. |
| **Hợp đồng với nhà cung cấp** | Xác lập vai trò, chỉ dẫn và trách nhiệm giữa các tổ chức. | Thông báo rõ ràng dành cho chủ thể dữ liệu. |
| **Bản đánh giá tác động** | Phân tích mức cần thiết, tác động và biện pháp giảm thiểu rủi ro. | Văn bản công khai có thể đọc trực tiếp bởi người dùng. |
| **Hướng dẫn quyền** | Chỉ dẫn cách gửi và theo dõi yêu cầu về dữ liệu. | Thông báo đầy đủ về mục đích, nguồn và luồng xử lý. |

Một tổ chức có thể dùng tiêu đề “Chính sách quyền riêng tư” cho văn bản công khai hướng đến người dùng. **Điều quan trọng là chức năng và nội dung thực tế**, không phải chỉ tên tài liệu.

### 2.2. Minh bạch không đồng nghĩa xin consent

Thông báo có thể cần được cung cấp **kể cả khi một hoạt động không dựa trên sự đồng ý**. Ngược lại, một hộp chọn “Tôi đồng ý” không đủ nếu người dùng không hiểu dữ liệu và mục đích liên quan.

Ví dụ, việc ghi trạng thái hoàn thành bài có thể cần được giải thích cho người học theo nghĩa vụ minh bạch, trong khi cơ sở xử lý của hoạt động phải được xác định riêng theo luật áp dụng. Nếu nền tảng muốn gửi bản tin quảng cáo tùy chọn, cần đánh giá điều kiện lựa chọn hoặc consent riêng.

**Không dùng câu “Bằng việc tiếp tục sử dụng, bạn đồng ý mọi hoạt động được mô tả” như một phương án thay thế việc xác định cơ sở và quyền của từng mục đích.**

## 3. Bắt đầu từ luồng dữ liệu thực tế, không bắt đầu từ mẫu văn bản

Một lỗi phổ biến là tải về một mẫu thông báo, thay tên công ty và công bố mà không đối chiếu sản phẩm đang làm gì. Cách đó dễ bỏ sót SDK, công cụ phân tích, dữ liệu suy diễn và nhà cung cấp mới.

Quy trình chuẩn bị nên bắt đầu bằng:

1. **Kiểm kê chủ thể dữ liệu:** học viên, phụ huynh/người đại diện, giảng viên, người liên hệ hỗ trợ, khách truy cập.
2. **Kiểm kê nguồn và loại dữ liệu:** biểu mẫu, sự kiện quan sát, API đối tác, tệp nhập, log, thông tin tính toán/suy diễn.
3. **Xác định mục đích cụ thể:** đăng nhập, hiển thị tiến độ, cấp chứng chỉ, bảo mật, hỗ trợ, thông báo, phân tích tùy chọn.
4. **Xác định căn cứ xử lý cho từng hoạt động** theo khung pháp lý áp dụng.
5. **Vẽ data flow map:** hệ thống thu, kho nguồn, job, báo cáo, SDK, cache, bản xuất và bên nhận.
6. **Xác định lưu giữ, quyền và lựa chọn:** thời hạn hoặc tiêu chí giữ, đường đính chính/xóa, hạn chế và các ngoại lệ.
7. **Chỉ sau đó viết thông báo:** diễn đạt đúng những kết quả đã được xác minh, đánh dấu khoảng trống phải làm rõ.

### 3.1. Đối chiếu một luồng học tập minh họa

~~~mermaid
flowchart LR
    U["Học viên"] -->|"Đăng ký, hoàn thành bài"| WEB["Ứng dụng"]
    WEB -->|"Dữ liệu cần thiết"| API["API học tập"]
    API --> DB[("Kho tài khoản, tiến độ")]
    DB -->|"Tính toán"| REPORT[("Kho báo cáo")]
    DB -->|"Sao lưu"| BACKUP[("Kho phục hồi")]
    API -->|"Thông báo cần gửi"| MAIL["Nhà cung cấp email"]
    WEB -->|"Sự kiện nếu được phép"| ANALYTICS["Công cụ phân tích tùy chọn"]
    U -->|"Yêu cầu dữ liệu"| RIGHTS["Cổng hỗ trợ quyền"]
    RIGHTS --> DB
    RIGHTS --> REPORT
~~~

Từ sơ đồ, người viết thông báo phải hỏi: email được dùng để làm gì? Tiến độ có được chia cho người hướng dẫn không? Công cụ phân tích nào thực sự hoạt động? Bên nhận email giữ dữ liệu ra sao? Dữ liệu nào phát sinh từ tính toán? Khi người học yêu cầu sửa/xóa, hệ thống nào chịu tác động?

Một đường truyền xuất hiện trên sơ đồ **không tự xác nhận nó hợp lệ**. Nếu luồng chưa được đánh giá, nhóm cần xử lý trước khi công bố một mô tả như thể hoạt động đã được phép.

## 4. Nhóm thông tin thứ nhất: Ai chịu trách nhiệm xử lý?

Một người đọc cần biết **tổ chức hoặc các tổ chức nào liên quan đến việc quyết định và thực hiện xử lý dữ liệu của họ**, và cách liên hệ phù hợp.

Thông tin nên xem xét:

- Tên chính thức của tổ chức chịu trách nhiệm cho mục đích đang mô tả.
- Thông tin định danh hoặc địa chỉ liên hệ được yêu cầu theo khung pháp lý áp dụng.
- Kênh liên hệ chuyên trách về quyền riêng tư hoặc thực hiện quyền.
- Thông tin của đại diện, đầu mối phụ trách bảo vệ dữ liệu hoặc người liên hệ bắt buộc nếu pháp luật yêu cầu và tổ chức đã xác định.
- Cách phân biệt vai trò khi **nhiều tổ chức cùng tham gia xử lý** hoặc có đơn vị cung cấp dịch vụ.

### 4.1. Đừng chỉ ghi tên sản phẩm

“Tên ứng dụng học tập X” có thể không phải là pháp nhân hoặc chủ thể chịu trách nhiệm. Nếu người dùng gửi yêu cầu quyền, họ cần biết **đầu mối nào có thể nhận và xử lý yêu cầu**.

Ví dụ cách diễn đạt có chỗ cần điền:

> “Đơn vị chịu trách nhiệm đối với hoạt động được mô tả là [tên pháp nhân đã xác minh]. Bạn có thể liên hệ về dữ liệu cá nhân qua [kênh chính thức đã được xác nhận].”

**Không công bố dấu ngoặc chờ điền** hoặc địa chỉ tưởng tượng. Chủ sở hữu nội dung phải xác minh thông tin và đưa ra kênh nhận yêu cầu có người xử lý thật.

### 4.2. Khi có nhiều tổ chức

Một nền tảng có thể do đơn vị A vận hành, trường học B quyết định một số mục đích xử lý dữ liệu học sinh và nhà cung cấp C xử lý dữ liệu để gửi email. Vai trò và nghĩa vụ phải được đánh giá **cho từng hoạt động**, không tự suy từ tên hệ thống hoặc hợp đồng.

Văn bản phải tránh gây hiểu nhầm rằng A luôn quyết định mọi mục đích hoặc C được tự sử dụng dữ liệu cho tất cả hoạt động. Những phân định cần thiết theo luật áp dụng phải được trình bày rõ ở mức phù hợp với người dùng.

## 5. Nhóm thông tin thứ hai: Dữ liệu cá nhân nào được xử lý?

Cần mô tả **loại dữ liệu** bằng ngôn ngữ người đọc hiểu, với ví dụ minh họa trung thực. Không cần đưa toàn bộ tên cột kỹ thuật vào thông báo chung, nhưng cũng không nên gộp mọi thông tin thành “dữ liệu sử dụng dịch vụ” quá mơ hồ.

### 5.1. Phân nhóm theo nguồn và cách hình thành

| Nhóm dữ liệu | Ví dụ trong nền tảng học tập | Điều cần giải thích |
| --- | --- | --- |
| **Người dùng cung cấp** | Email, tên hiển thị, câu trả lời, nội dung liên hệ hỗ trợ. | Những trường cần thiết hoặc tùy chọn, dùng vào mục đích gì. |
| **Quan sát tự động** | Thời điểm đăng nhập, hoàn thành bài, trạng thái phiên, sự kiện tương tác cần thiết. | Những gì hệ thống ghi ngoài nội dung người dùng tự nhập. |
| **Dữ liệu nhận từ nguồn khác** | Danh sách học viên từ trường, dữ liệu xác thực từ dịch vụ liên kết. | Nguồn hoặc nhóm nguồn, loại dữ liệu và cách dùng. |
| **Tính toán/phái sinh** | Tỷ lệ hoàn thành, tổng số bài còn lại, thống kê học tập. | Giá trị mới hình thành từ dữ liệu nguồn và mục đích sử dụng. |
| **Suy diễn/hồ sơ** | Điểm gợi ý cần hỗ trợ, nhóm quan tâm nội dung, đánh giá mô hình. | Cách dùng, tính không chắc chắn, hệ quả và người nhận quan trọng. |
| **Dữ liệu vận hành/bảo mật** | Nhật ký lỗi được giới hạn, lịch sử xác thực, sự kiện phòng chống lạm dụng. | Mục đích bảo vệ dịch vụ, phạm vi thu và lưu giữ phù hợp. |
| **Chứng cứ yêu cầu quyền** | Tài liệu xác minh phù hợp, trạng thái yêu cầu, lịch sử phản hồi. | Vì sao cần, ai xem, giữ bao lâu và tránh thu quá mức. |

**Dữ liệu được tạo ra bởi hệ thống vẫn có thể là dữ liệu cá nhân** nếu liên quan đến người nhận diện được. Một nhãn “có khả năng cần hỗ trợ” không biến thành dữ liệu phi cá nhân chỉ vì nó do mô hình dự đoán thay vì do học viên nhập.

### 5.2. Nêu dữ liệu nhạy cảm đúng mức

Nếu hệ thống xử lý các nhóm dữ liệu được pháp luật coi là nhạy cảm hoặc cần bảo vệ đặc biệt, cần đánh giá yêu cầu mô tả, điều kiện và biện pháp tương ứng.

Không nên tự ghi “chúng tôi không bao giờ xử lý dữ liệu nhạy cảm” khi công cụ hỗ trợ cho phép người dùng gửi tệp hoặc nội dung tự do có thể chứa dữ liệu như vậy. Thay vào đó, cần kiểm tra sản phẩm thực tế, đặt giới hạn thu thập và hướng dẫn người dùng không gửi thông tin không cần thiết.

### 5.3. Không biến thông báo thành danh mục quá rộng

Một văn bản liệt kê “họ tên, địa chỉ, khuôn mặt, vị trí, sinh trắc học, thiết bị và mọi dữ liệu khác” trong khi sản phẩm chỉ cần email và tiến độ **không thể thay thế việc xác định nhu cầu thật**. Việc kể thật nhiều loại dữ liệu có thể khiến người dùng hiểu sai phạm vi xử lý hoặc che sự thiếu kiểm soát.

Bất kỳ nhóm dữ liệu nào được nêu trong thông báo nên có nguồn, mục đích và trạng thái triển khai **có thể kiểm chứng**.

## 6. Nhóm thông tin thứ ba: Dữ liệu đến từ đâu?

Một người dùng có thể biết mình đã nhập email nhưng không biết ứng dụng ghi sự kiện học, nhận thông tin từ trường liên kết hoặc tạo hồ sơ suy diễn. Vì thế, cần giải thích **nguồn trực tiếp và gián tiếp** ở mức phù hợp.

Các câu hỏi:

1. Dữ liệu được chính người dùng cung cấp khi nào?
2. Dữ liệu được tự động ghi khi dùng dịch vụ, qua thiết bị hoặc SDK nào?
3. Có nhận từ trường, đối tác, nền tảng xác thực hoặc nguồn công khai không?
4. Có kết hợp nhiều nguồn để tạo thuộc tính mới không?
5. Nếu người dùng không trực tiếp cung cấp, họ được biết cách nào và vào thời điểm nào?

**Dữ liệu công khai không tự động được dùng cho mọi mục đích.** Việc nhận dữ liệu từ đối tác cũng không chuyển hết trách nhiệm minh bạch sang đối tác. Cần xác định vai trò, nghĩa vụ thông báo và ngoại lệ theo luật áp dụng.

### 6.1. Nguồn trực tiếp và gián tiếp có thể yêu cầu cách thông báo khác nhau

Các khung pháp luật có thể quy định khác nhau về **thời điểm và nội dung thông báo** khi dữ liệu được lấy trực tiếp từ cá nhân hoặc không trực tiếp từ họ. Khi thiết kế, không nên mặc định việc công bố trang chính sách công khai sau khi đã nhập hàng loạt dữ liệu là đủ.

Ví dụ, một trường chuyển danh sách học viên sang nền tảng để tạo tài khoản. Cần biết ai quyết định việc xử lý, ai có nghĩa vụ cung cấp thông tin, lúc nào, bằng kênh nào và liệu người học có thể biết nguồn dữ liệu đó hay không.

## 7. Nhóm thông tin thứ tư: Mục đích và cơ sở xử lý

**Mục đích** trả lời “để làm gì”; **cơ sở xử lý** trả lời “điều kiện/căn cứ nào cho phép xử lý theo khung pháp lý áp dụng”. Hai nội dung liên quan nhưng không đồng nhất.

### 7.1. Trình bày mục đích cụ thể

Mục đích nên gắn với chức năng và kết quả thực tế. Ví dụ:

- Tạo tài khoản, xác thực và quản lý phiên truy cập.
- Ghi trạng thái hoàn thành để hiển thị tiến độ, xét điều kiện cấp chứng chỉ.
- Tiếp nhận, giải quyết yêu cầu hỗ trợ và sửa thông tin sai.
- Phát hiện truy cập trái phép, bảo vệ tính toàn vẹn hệ thống.
- Gửi thông báo liên quan đến khóa học.
- Gửi bản tin về khóa học mới nếu được phép trong phạm vi lựa chọn thích hợp.
- Phân tích một số sự kiện để cải tiến tính năng hoặc gợi ý nội dung, khi đã đáp ứng điều kiện xử lý tương ứng.

Không nên dùng duy nhất câu “cải thiện trải nghiệm người dùng” để bao trùm đăng nhập, tiếp thị, lập hồ sơ hành vi, chia sẻ với đối tác và quyết định tự động.

### 7.2. Gắn mục đích với loại dữ liệu và nhóm người nhận

| Mục đích minh họa | Dữ liệu có thể liên quan | Hệ thống/bên nhận có thể liên quan |
| --- | --- | --- |
| Xác thực và vận hành tài khoản | Mã tài khoản, email/thuộc tính xác thực cần thiết. | Dịch vụ xác thực, hỗ trợ khi đủ quyền. |
| Hiển thị tiến độ | Mã học viên, mã bài, trạng thái hoàn thành, chỉ số tính toán. | Học viên, dịch vụ tiến độ, người hướng dẫn được phân quyền khi phù hợp. |
| Bảo mật và phòng chống lạm dụng | Sự kiện đăng nhập, mã lỗi, tín hiệu bảo mật cần thiết. | Nhóm bảo mật và nhà cung cấp vận hành có quyền liên quan. |
| Bản tin tự chọn | Email, trạng thái lựa chọn, nội dung đăng ký. | Dịch vụ gửi thông báo theo phạm vi được đánh giá. |
| Gợi ý học liệu | Sự kiện học tập phù hợp, chỉ số hoặc kết quả mô hình. | Hệ thống gợi ý, người dùng/đơn vị hỗ trợ theo mục đích và quyền. |

Bảng là **ví dụ phân tích**, không phải tuyên bố rằng một hệ thống cụ thể đang xử lý những loại dữ liệu đó, hoặc cơ sở xử lý đã được xác nhận.

### 7.3. Không gán mọi mục đích cho consent

Một số hoạt động có thể dựa trên consent khi phù hợp; những hoạt động khác có thể chịu căn cứ và điều kiện khác theo pháp luật. Thông báo cần phản ánh kết quả đánh giá thực tế, tránh tuyên bố “mọi xử lý đều dựa trên sự đồng ý” hoặc “đã dùng dịch vụ thì không cần quyền lựa chọn nào”.

Khi **consent** được sử dụng, cần cung cấp thông tin đủ để người dùng hiểu phạm vi, cách đồng ý/từ chối hoặc rút lại theo luật áp dụng. Nhưng văn bản thông báo **không thay thế cơ chế ghi nhận và thực thi consent**.

### 7.4. Hậu quả khi không cung cấp thông tin

Nếu quy định áp dụng đòi hỏi, hoặc để minh bạch có ý nghĩa, nên giải thích **dữ liệu nào cần để cung cấp tính năng hoặc đáp ứng yêu cầu**, dữ liệu nào không bắt buộc, và điều gì xảy ra nếu cá nhân không cung cấp.

Ví dụ:

- Nếu không cung cấp thông tin liên hệ cần cho việc tạo tài khoản theo thiết kế được đánh giá, một số chức năng đăng nhập có thể không hoạt động.
- Nếu không bật nhận bản tin tùy chọn, người dùng vẫn có thể sử dụng phần học tập không phụ thuộc bản tin theo phạm vi hợp lệ.
- Nếu không cho phép một chức năng dùng camera tùy chọn, chức năng đó có thể không hoạt động, nhưng không nên tự khẳng định mọi dịch vụ đều phải bị khóa.

Hậu quả phải mô tả **đúng chức năng và điều kiện**, không dùng lời đe dọa hoặc gây hiểu sai để thúc đẩy đồng ý.

## 8. Nhóm thông tin thứ năm: Hoạt động xử lý, dữ liệu tạo ra và quyết định tự động

Một thông báo chỉ nêu “dữ liệu được thu” sẽ thiếu thông tin nếu tổ chức còn **tính toán, kết hợp, phân loại và suy diễn**.

### 8.1. Diễn đạt hành vi xử lý bằng kết quả người dùng nhận ra

Thay vì “chúng tôi sử dụng các kỹ thuật analytics và machine learning”, hãy giải thích:

> “Chúng tôi tính số bài học đã hoàn thành để hiển thị tiến độ. Nếu chức năng gợi ý hỗ trợ được triển khai theo điều kiện xử lý đã xác định, hệ thống có thể sử dụng một số dấu hiệu học tập để đề xuất tài liệu hoặc lời mời hỗ trợ.”

Nếu có điểm dự đoán, cần làm rõ **mục đích sử dụng, ai có quyền nhìn thấy, hệ quả quan trọng và những quyền hoặc cơ chế xem xét** theo quy định áp dụng. Tránh biến một dự đoán không chắc chắn thành mô tả chắc chắn về cá nhân.

### 8.2. Lập hồ sơ và quyết định tự động

Cần phân biệt:

- **Tổng hợp:** đếm số bài hoàn thành hoặc tạo thống kê theo khóa.
- **Lập hồ sơ (profiling):** xử lý dữ liệu để đánh giá hoặc dự đoán một số khía cạnh liên quan đến cá nhân.
- **Gợi ý hỗ trợ:** hệ thống đưa ra thông tin và con người vẫn lựa chọn có sử dụng hay không.
- **Quyết định tự động:** hệ thống tự xác định một kết quả; mức ảnh hưởng và yêu cầu minh bạch/quyền có thể khác nhau.

Ví dụ, một hệ thống chỉ **gợi ý tài liệu bổ trợ** khác với hệ thống tự động **từ chối cấp học bổng** theo điểm hành vi. Trường hợp có hệ quả đáng kể có thể phải cung cấp giải thích và cơ chế quyền bổ sung theo luật áp dụng; cần đánh giá trước khi triển khai.

### 8.3. Không công bố thông tin kỹ thuật gây rủi ro bảo mật

Minh bạch không nhất thiết yêu cầu công khai bí mật hệ thống, khóa bảo mật hoặc quy tắc phát hiện tấn công chi tiết. Mục tiêu là giúp cá nhân hiểu **loại dữ liệu, mục đích, tác động và quyền liên quan** mà không tiết lộ thông tin có thể làm suy yếu biện pháp bảo vệ.

## 9. Nhóm thông tin thứ sáu: Ai nhận và tiếp cận dữ liệu?

Không nên chỉ ghi “chúng tôi có thể chia sẻ dữ liệu với đối tác tin cậy”. Người đọc cần hiểu **nhóm bên nhận nào, mục đích nhận và những bảo vệ hoặc điều kiện liên quan** ở mức pháp luật áp dụng yêu cầu.

### 9.1. Phân biệt người nhận nội bộ, nhà cung cấp và bên độc lập

- **Người/nhóm nội bộ:** nhân viên hỗ trợ, người hướng dẫn được phân quyền, nhóm bảo mật theo nhiệm vụ.
- **Nhà cung cấp xử lý dịch vụ:** email, lưu trữ, hỗ trợ khách hàng, phân tích; phải làm rõ vai trò pháp lý dựa trên hoạt động và hợp đồng.
- **Tổ chức khác nhận dữ liệu cho mục đích riêng:** có thể cần đánh giá mục đích, căn cứ, quyền và điều kiện chia sẻ riêng.
- **Cơ quan có thẩm quyền:** khi có yêu cầu hoặc nghĩa vụ hợp lệ, tùy phạm vi và luật áp dụng.
- **Cá nhân được đại diện hoặc người được ủy quyền:** chỉ trong phạm vi có căn cứ hợp lệ; quan hệ thân thuộc hoặc chức danh không mặc nhiên cấp quyền nhận dữ liệu.

Một đơn vị có thể tham gia nhiều hoạt động với vai trò khác nhau. Không suy ra vai trò pháp lý chỉ vì họ được gọi là “vendor” hay “đối tác”.

### 9.2. Mức cụ thể phù hợp

Tùy yêu cầu áp dụng, thông báo có thể cần tên bên nhận cụ thể hoặc nhóm bên nhận đủ rõ. Dù ở mức nào, nhóm phụ trách phải biết **danh sách thực tế** của các hệ thống và đối tác để không hứa mơ hồ hay công bố thiếu.

Ví dụ:

> “Chúng tôi sử dụng đơn vị cung cấp dịch vụ gửi email để chuyển các thông báo được mô tả. Đơn vị này nhận địa chỉ email và nội dung cần gửi trong phạm vi đã đánh giá.”

Chỉ công bố câu trên nếu phù hợp cấu hình, hợp đồng và luồng dữ liệu thật. Nếu nhà cung cấp còn nhận định danh theo dõi, nhật ký hoặc dữ liệu khác, cần xem xét việc mô tả và giảm thu thập.

## 10. Nhóm thông tin thứ bảy: Xử lý hoặc chuyển dữ liệu qua khu vực khác

Một số hoạt động có thể khiến dữ liệu được lưu hoặc truy cập từ nhiều quốc gia/khu vực. Cần rà soát:

1. Dữ liệu lưu tại những khu vực nào, ai có quyền truy cập từ xa?
2. Có nhà cung cấp, dịch vụ phụ trợ hoặc nhân viên ở khu vực khác không?
3. Nhóm dữ liệu nào được chuyển hoặc truy cập?
4. Các cơ chế và điều kiện chuyển giao được yêu cầu theo luật áp dụng là gì?
5. Người dùng cần được cung cấp thông tin gì về chuyển giao hoặc biện pháp bảo vệ?
6. Có thay đổi khi nhà cung cấp chuyển vùng dữ liệu hay bổ sung bên xử lý tiếp theo không?

**Chuyển giao qua biên giới và ranh giới tin cậy kỹ thuật là hai khái niệm khác nhau.** Không tự khẳng định “dữ liệu luôn ở trong nước” nếu có truy cập từ xa, dịch vụ quản trị hoặc bản sao thuộc khu vực khác mà chưa kiểm tra.

Khi chưa xác minh được vùng xử lý thực tế, phải ghi đó là **khoảng trống trong quản trị**, xử lý trước khi đưa ra lời khẳng định trong thông báo.

## 11. Nhóm thông tin thứ tám: Dữ liệu được giữ bao lâu?

Một thông báo hữu ích nên giải thích **thời hạn lưu giữ hoặc tiêu chí xác định thời hạn**, theo yêu cầu áp dụng. Câu “chúng tôi lưu dữ liệu chừng nào còn cần thiết” quá chung chung nếu người đọc không hiểu những yếu tố quyết định.

### 11.1. Lưu giữ theo loại dữ liệu và mục đích

| Loại dữ liệu | Nguyên tắc lưu giữ nên mô tả | Điểm cần kiểm tra |
| --- | --- | --- |
| Tài khoản và thông tin liên hệ | Trong giai đoạn cần vận hành tài khoản và xử lý nghĩa vụ liên quan theo điều kiện áp dụng. | Trạng thái tài khoản, nghĩa vụ giữ, hồ sơ còn phụ thuộc. |
| Tiến độ và chứng chỉ | Theo nhu cầu cung cấp, đối soát và các yêu cầu giữ hợp lệ. | Có cần giữ trạng thái chi tiết mãi mãi không? |
| Dữ liệu phân tích tùy chọn | Theo mục đích phân tích đã xác định và điều kiện xử lý. | Có thể dùng thống kê tổng hợp và giữ sự kiện thô ngắn hơn không? |
| Log bảo mật | Trong khoảng cần phòng ngừa, phát hiện và điều tra phù hợp. | Có chứa payload cá nhân quá mức không? |
| Yêu cầu quyền và bằng chứng consent | Đủ để xử lý/giải trình trong phạm vi hợp lệ. | Không lưu giấy tờ hoặc lịch sử lựa chọn vô hạn nếu không có nhu cầu. |
| Bản xuất, cache, backup | Theo chức năng, lịch giữ và khả năng phục hồi được phê duyệt. | Dữ liệu đã xóa có tái xuất hiện sau khôi phục không? |

Bảng không ấn định số ngày hoặc năm vì **thời hạn phải được xác định từ hoạt động, nghĩa vụ và quy định cụ thể**. Nếu đã có lịch giữ được phê duyệt, người viết nên diễn giải một cách đủ rõ, tránh thay bằng những con số đoán.

### 11.2. Khi dữ liệu được xóa hoặc ẩn danh

Có thể giải thích ở mức phù hợp:

- Khi nào hồ sơ bị xóa hoặc hết hạn theo lịch.
- Trường hợp nào dữ liệu phải được giữ tiếp vì nghĩa vụ/ngoại lệ hợp lệ.
- Khi nào dữ liệu được biến đổi để không còn liên kết đến cá nhân, nếu có cơ sở chứng minh ẩn danh thực chất.
- Bản sao lưu hoặc hệ thống nhận có cơ chế xử lý phù hợp và giới hạn ra sao.

**Bút danh hóa không mặc nhiên là ẩn danh hóa.** Thay email bằng mã vẫn có thể là dữ liệu cá nhân nếu có thể liên kết mã với người.

## 12. Nhóm thông tin thứ chín: Quyền và lựa chọn của chủ thể dữ liệu

Thông báo phải giúp người đọc biết **những quyền nào có thể áp dụng trong bối cảnh xử lý** và **làm sao thực hiện**, không chỉ viết “bạn có đầy đủ quyền theo pháp luật”.

Những nhóm quyền có thể cần xem xét theo từng khung pháp lý gồm:

- Tiếp cận hoặc nhận thông tin về dữ liệu đang được xử lý.
- Yêu cầu sửa dữ liệu không chính xác.
- Yêu cầu xóa hoặc hạn chế xử lý trong các điều kiện áp dụng.
- Phản đối một số hoạt động xử lý.
- Thay đổi hoặc rút lại sự đồng ý khi đó là căn cứ được sử dụng.
- Quyền liên quan đến tính di chuyển dữ liệu hoặc quyết định tự động trong trường hợp được quy định.
- Khiếu nại hoặc tìm kiếm cơ chế giải quyết theo cơ quan/thẩm quyền áp dụng.

**Không nên hứa vô điều kiện:** “Bạn có quyền xóa tất cả thông tin ngay lập tức”, nếu có nghĩa vụ giữ hoặc ngoại lệ hợp lệ. Ngược lại, cũng không nên vô hiệu hóa các quyền bằng câu chung “chúng tôi quyết định cuối cùng trong mọi trường hợp”.

### 12.1. Kênh thực hiện quyền

Thông báo nên chỉ rõ:

1. Kênh tiếp nhận: cổng tài khoản, địa chỉ liên hệ chính thức hoặc hình thức phù hợp.
2. Dữ liệu cần thiết để xác minh đúng người yêu cầu, tránh thu giấy tờ quá mức.
3. Cách xử lý yêu cầu của **người đại diện/người được ủy quyền** khi có căn cứ phù hợp.
4. Cách xác định phạm vi, ngoại lệ và phản hồi.
5. Cơ chế theo dõi hoặc liên hệ khi có thắc mắc.
6. Thời hạn xử lý và thủ tục khi pháp luật yêu cầu phải thông báo.

**Địa chỉ liên hệ phải vận hành thật.** Một email không có người đọc hoặc liên kết dẫn tới trang lỗi làm mất giá trị thực tế của thông báo.

### 12.2. Quyền đối với dữ liệu phát sinh

Yêu cầu xem, sửa hoặc xóa có thể liên quan đến dữ liệu nguồn và kết quả tính toán/suy diễn, tùy luật và điều kiện xử lý. Nếu bản dự đoán “có thể bỏ học” được tính từ sự kiện sai, việc sửa nguồn mà không xem xét kết quả còn lưu có thể khiến xử lý tiếp theo thiếu chính xác.

Thông báo không nhất thiết giải thích từng thuật toán, nhưng cần phản ánh loại xử lý và quyền liên quan một cách trung thực.

## 13. Nhóm thông tin thứ mười: Consent và các lựa chọn tùy chọn

Thông báo nên phân biệt **mục đích phải thực hiện để cung cấp dịch vụ trong điều kiện đã được đánh giá** với các hoạt động **tùy chọn** mà người dùng có quyền lựa chọn theo pháp luật áp dụng.

Ví dụ:

- Bản tin về khóa học mới có thể có công tắc nhận/từ chối và đường thay đổi lựa chọn.
- Một hệ thống gợi ý có thể cần cách giải thích việc dùng dữ liệu học, lựa chọn hoặc quyền phù hợp.
- Hệ thống tiếp thị hoặc SDK theo dõi cần đánh giá riêng cơ sở xử lý, lựa chọn và điều kiện sử dụng thiết bị nếu áp dụng.

Khi consent là cơ sở phù hợp, cần cung cấp thông tin về **mục đích được đồng ý**, cách rút lại hoặc thay đổi và hậu quả liên quan. Consent không phải nội dung được suy ra chỉ từ việc người dùng đã mở trang thông báo.

### 13.1. Thông báo và trạng thái lựa chọn phải khớp nhau

Nếu thông báo nói người dùng có thể tắt phân tích tùy chọn, nhưng SDK vẫn ghi sự kiện sau khi tắt, vấn đề **không được giải quyết bằng sửa câu chữ**. Phải sửa luồng xử lý hoặc đưa thông tin và lựa chọn về đúng hoạt động đã đánh giá.

Nên kiểm thử các trạng thái: chưa lựa chọn, từ chối, đồng ý, thay đổi, rút lại và khôi phục hệ thống, bảo đảm dữ liệu chỉ được xử lý trong phạm vi và thời điểm hợp lệ.

## 14. Thông tin bổ sung tùy bối cảnh

Không phải mọi hoạt động đều cần cùng một số đoạn văn. Tùy loại dữ liệu, người liên quan và luật áp dụng, thông báo có thể cần nội dung bổ sung.

### 14.1. Trẻ em và người cần được bảo vệ đặc biệt

Ngôn ngữ nên phù hợp với khả năng hiểu của đối tượng. Khi có vai trò cha mẹ/người giám hộ hoặc người đại diện, cần giải thích rõ **ai được thực hiện lựa chọn hay quyền, theo căn cứ nào** và cách xác minh phù hợp.

Không tự đặt một ngưỡng tuổi chung cho tất cả quốc gia. Quan hệ gia đình, việc thanh toán học phí hoặc quyền quản trị tài khoản **không tự động mở quyền xem toàn bộ dữ liệu của trẻ**.

### 14.2. Thông tin cá nhân được người khác cung cấp

Nếu tổ chức nhận hồ sơ của học viên từ trường, phụ huynh hoặc đối tác, cần làm rõ nguồn và trách nhiệm thông báo theo khung pháp lý áp dụng. Không mặc định một người gửi dữ liệu thay người khác có quyền chấp nhận mọi mục đích xử lý.

### 14.3. Cookie và công nghệ trên thiết bị

Nếu website hoặc ứng dụng sử dụng cookie, SDK, pixel, local storage hoặc công nghệ liên quan, cần giải thích **mục đích, loại thông tin, bên nhận và lựa chọn** ở mức phù hợp. Một số khung pháp lý có quy định riêng về truy cập hoặc lưu thông tin trên thiết bị, không hoàn toàn đồng nhất với cơ sở xử lý dữ liệu cá nhân.

Một SDK có tên “thống kê” không tự chứng minh mọi hoạt động của nó là thiết yếu hoặc không cần lựa chọn. Cần đối chiếu cấu hình thực tế.

### 14.4. Quyết định có tác động đáng kể

Nếu dữ liệu được dùng để quyết định tự động về quyền truy cập, cơ hội hoặc lợi ích quan trọng, có thể phát sinh nghĩa vụ giải thích và quyền bổ sung. Người dùng cần hiểu **bản chất và hệ quả quan trọng của cách dùng dữ liệu**, không chỉ biết tổ chức “ứng dụng trí tuệ nhân tạo”.

### 14.5. Biện pháp bảo mật

Có thể mô tả những loại bảo vệ ở mức hợp lý như phân quyền, kênh truyền an toàn, kiểm soát nhà cung cấp hoặc quy trình xử lý sự cố. Không nên công bố bí mật kỹ thuật có thể giúp tấn công, cũng không hứa “an toàn tuyệt đối”, “không bao giờ bị lộ” hay “mã hóa 100% mọi dữ liệu” nếu không thể chứng minh.

## 15. Thiết kế thông báo nhiều lớp

Một thông báo vừa **đủ nội dung** vừa **dễ dùng** có thể tổ chức theo nhiều lớp, thay vì dồn mọi thông tin vào một trang dài.

### 15.1. Lớp 1: Thông tin ngắn tại điểm thu thập

Khi người dùng nhập email để đăng ký:

> “Chúng tôi sử dụng email để tạo và bảo vệ tài khoản học tập, gửi những thông báo liên quan đến việc học theo phạm vi áp dụng. Xem cách chúng tôi xử lý dữ liệu và các quyền của bạn tại Thông báo quyền riêng tư.”

Thông tin này phải được điều chỉnh theo hoạt động thực tế. Nếu hệ thống cũng dùng email cho mục đích quảng cáo hoặc chuyển tới nhà cung cấp, cần mô tả đầy đủ ở lớp phù hợp và áp dụng các lựa chọn/điều kiện riêng khi cần.

### 15.2. Lớp 2: Thông tin theo tính năng

Khi người dùng bật chức năng gợi ý:

> “Tính năng này sử dụng một số thông tin về tiến độ và chủ đề bạn đã học để đề xuất nội dung liên quan. Nếu có phân tích hành vi hoặc dữ liệu suy diễn khác, chúng tôi giải thích loại dữ liệu, mục đích, thời hạn và lựa chọn tại phần chi tiết của tính năng.”

Không sử dụng đoạn mẫu nếu chức năng thực tế chia sẻ dữ liệu với đối tác hoặc có hậu quả khác mà đoạn này chưa phản ánh.

### 15.3. Lớp 3: Bản đầy đủ có cấu trúc

Bản đầy đủ nên dùng tiêu đề dễ tìm: **Ai xử lý? Dữ liệu gì? Vì sao? Từ đâu? Chia sẻ với ai? Giữ bao lâu? Quyền và lựa chọn? Liên hệ bằng cách nào?** Các trường hợp riêng như cookie, trẻ em hoặc dữ liệu suy diễn có thể là mục phụ hay đường dẫn cụ thể.

### 15.4. Lớp 4: Chi tiết bổ trợ có thể tra cứu

Có thể cung cấp danh sách nhà cung cấp, giải thích loại cookie, lịch giữ theo danh mục, hướng dẫn thực hiện quyền hoặc bản ghi thay đổi khi cần. Nhưng **không được dùng lớp bổ trợ để giấu thông tin quan trọng cần hiển thị kịp thời**.

### 15.5. Sơ đồ hiển thị theo thời điểm

~~~mermaid
flowchart TD
    A["Người dùng mở hoặc sử dụng tính năng"] --> B{"Có điểm thu hoặc xử lý cần giải thích?"}
    B -- "Có" --> C["Thông báo ngắn đúng ngữ cảnh"]
    C --> D["Dẫn tới thông tin đầy đủ dễ truy cập"]
    B -- "Không" --> D
    D --> E{"Có lựa chọn/consent áp dụng?"}
    E -- "Có" --> F["Cơ chế lựa chọn rõ, không gây ép buộc"]
    E -- "Không" --> G["Tiếp tục theo điều kiện xử lý đã đánh giá"]
    F --> H["Ghi và áp dụng lựa chọn"]
    G --> I["Hoạt động xử lý đúng phạm vi"]
    H --> I
    I --> J["Quyền, liên hệ, lưu giữ và cập nhật thông báo"]
~~~

Mô hình trên là cách thiết kế trải nghiệm; các yêu cầu về thời điểm, căn cứ và cách thông báo phải được xác định theo từng hoạt động và luật áp dụng.

## 16. Mẫu thông báo minh họa cho nền tảng học tập

**Toàn bộ phần dưới là bài tập soạn thảo, không phải văn bản pháp lý đã được phê duyệt.** Những dấu ngoặc vuông đánh dấu thông tin **bắt buộc xác minh và thay thế** trước khi sử dụng. Nếu một hoạt động thực tế không diễn ra, phải xóa mô tả tương ứng; nếu có hoạt động khác, cần bổ sung thông tin đầy đủ và điều kiện xử lý.

### 16.1. Khung văn bản minh họa

> **Thông báo quyền riêng tư — [tên sản phẩm]**
>
> **Đơn vị chịu trách nhiệm và liên hệ:** [tên pháp nhân], [địa chỉ/kênh liên hệ chính thức], [đầu mối bảo vệ dữ liệu nếu áp dụng].
>
> **Dữ liệu chúng tôi xử lý:** Thông tin tài khoản mà bạn cung cấp, dữ liệu về bài học và trạng thái hoàn thành, thông tin vận hành/bảo mật cần thiết, các thông tin bạn gửi khi yêu cầu hỗ trợ, và các chỉ số được tính từ tiến độ. [Mô tả chính xác dữ liệu tự động thu, suy diễn, nhận từ bên thứ ba nếu có.]
>
> **Mục đích:** Tạo và bảo vệ tài khoản; cung cấp tính năng học tập và chứng chỉ; giải quyết yêu cầu hỗ trợ; bảo vệ hệ thống. [Nêu rõ các mục đích phân tích, gợi ý, tiếp thị hoặc chia sẻ khác nếu có và đã được đánh giá.]
>
> **Cơ sở/điều kiện xử lý:** [Liệt kê kết quả đánh giá cho từng nhóm mục đích theo pháp luật áp dụng; giải thích điều kiện đồng ý hoặc lựa chọn khi phù hợp.]
>
> **Nguồn dữ liệu:** Thông tin từ bạn, hoạt động trong dịch vụ và [nguồn khác đã xác minh nếu có]. Chúng tôi có thể tính các chỉ số tiến độ từ trạng thái hoàn thành. [Nêu hoạt động suy diễn/ra quyết định nếu có.]
>
> **Người nhận:** Những người có nhiệm vụ được phân quyền và [các nhóm nhà cung cấp/bên nhận thực tế cần công bố]. [Mô tả việc chia sẻ cho đơn vị khác và điều kiện áp dụng nếu có.]
>
> **Lưu giữ:** [Thời hạn hoặc tiêu chí giữ theo loại dữ liệu và mục đích; cách xử lý xóa, bản sao, nghĩa vụ giữ và ngoại lệ khi áp dụng.]
>
> **Quyền và lựa chọn:** Bạn có thể tìm hiểu các quyền áp dụng, gửi yêu cầu xem/sửa/xóa hoặc những yêu cầu khác qua [kênh thực tế]. Nếu hoạt động dựa trên sự đồng ý, [cách thay đổi/rút lại theo điều kiện áp dụng]. [Nêu cơ chế khiếu nại/giám sát nếu bắt buộc.]
>
> **Chuyển dữ liệu và bảo vệ:** [Thông tin về nơi xử lý, chuyển giao, bên nhận và các bảo vệ cần thông báo theo quy định; không tự khẳng định thông tin chưa xác minh.]
>
> **Thay đổi:** [Ngày hiệu lực, phiên bản, cách thông báo thay đổi đáng kể và cách truy cập bản hiện tại.]

### 16.2. Vì sao đây chỉ là khung?

Một mẫu không thể xác định hộ tổ chức:

- Tên pháp nhân, vai trò pháp lý và địa chỉ liên hệ đúng.
- Có những trường dữ liệu và sự kiện SDK nào thực sự được thu.
- Hoạt động nào dựa trên consent hay căn cứ xử lý khác.
- Có nhà cung cấp, bên nhận hoặc chuyển giao qua khu vực nào.
- Thời hạn giữ và ngoại lệ được phép.
- Các quyền, thời hạn và quy trình cụ thể theo nơi áp dụng.

**Không thay mọi chỗ trống bằng “theo quy định pháp luật”** rồi coi văn bản đã đầy đủ. Những thông tin có thể được trình bày cụ thể cần được xác minh từ người sở hữu quy trình và hệ thống.

## 17. Bảng truy vết: Từ hoạt động xử lý đến nội dung thông báo

Một cách để tránh lệch giữa vận hành và văn bản là lập **ma trận truy vết** nối luồng dữ liệu, mục đích, trách nhiệm và đoạn thông báo.

| ID hoạt động | Loại dữ liệu | Mục đích | Điểm xử lý/người nhận | Đoạn cần có trong thông báo | Cách kiểm chứng |
| --- | --- | --- | --- | --- | --- |
| P01 — Đăng ký | Email, mã tài khoản. | Tạo và bảo vệ tài khoản. | API xác thực, kho tài khoản. | Ai xử lý, dữ liệu, mục đích, điều kiện và lưu giữ. | Biểu mẫu, schema API, chủ sở hữu nghiệp vụ. |
| P02 — Tiến độ | Trạng thái bài, tỷ lệ tính toán. | Theo dõi học và cấp chứng chỉ. | Dịch vụ tiến độ, kho báo cáo. | Dữ liệu tự động thu và tạo ra, quyền xem/sửa. | Event schema, job, trang báo cáo. |
| P03 — Hỗ trợ | Nội dung yêu cầu, trạng thái xử lý. | Giải quyết thắc mắc. | Công cụ hỗ trợ, nhân viên được quyền. | Dữ liệu trong trao đổi, người nhận, lịch giữ. | Cấu hình ticket và quyền truy cập. |
| P04 — Email | Email, nội dung thông báo. | Gửi thông tin được phép. | Nhà cung cấp email. | Nhóm bên nhận, mục đích, lựa chọn và thời hạn. | Cấu hình tích hợp, hợp đồng, thử nghiệm luồng. |
| P05 — Phân tích tùy chọn | Sự kiện và định danh theo phạm vi thực tế. | Phân tích/gợi ý đã được xem xét. | SDK, dịch vụ phân tích. | Dữ liệu quan sát, mục đích, lựa chọn, kết quả mới. | Kiểm thử trước/sau lựa chọn và kiểm tra bên nhận. |
| P06 — Sao lưu | Bản sao thông tin nghiệp vụ. | Khôi phục hệ thống. | Kho backup. | Tiêu chí lưu giữ và xử lý bản sao ở mức cần thiết. | Lifecycle policy, kiểm thử phục hồi. |

Ma trận cần được **điều chỉnh theo hệ thống thật**. Một dòng chỉ nên đánh dấu “đã xác minh” khi có bằng chứng phù hợp; những phần chưa rõ không được biến thành tuyên bố dứt khoát trong thông báo.

### 17.1. Metadata quản lý nguồn nội dung

~~~yaml
notice_section:
  id: progress_data_purpose
  audience:
    - learner
  processing_activity_ids:
    - P02
  content_topic:
    - observed_completion_events
    - derived_progress_metrics
    - learning_progress_purpose
    - correction_and_access_rights
  source_evidence:
    - verified_progress_data_inventory
    - verified_progress_data_flow_map
    - approved_purpose_assessment
  accountable_owner: assigned_learning_product_owner
  legal_privacy_review: required
  notice_version: draft_v1
  verified_at: null
  change_triggers:
    - new_event_field
    - new_inferred_profile
    - new_recipient
    - changed_retention
    - changed_processing_purpose
~~~

Đây chỉ là **mô hình metadata minh họa**, không phải phê duyệt. Các giá trị như required và null phải được giải quyết theo quy trình trước khi công bố.

## 18. Chất lượng cách viết và khả năng tiếp cận

Thông báo chỉ hữu ích nếu người đọc **tìm thấy, hiểu được và dùng được**.

### 18.1. Sáu nguyên tắc biên tập

1. **Dùng lời cụ thể:** “ghi trạng thái hoàn thành bài để hiển thị tiến độ” tốt hơn “xử lý dữ liệu để tối ưu hóa giải pháp”.
2. **Giải thích thuật ngữ:** nếu dùng “profiling”, “bút danh hóa”, “bên xử lý”, hãy có giải thích ngắn phù hợp.
3. **Chia nhóm thông tin:** tiêu đề, bảng, đoạn ngắn và đường dẫn rõ giúp tìm câu trả lời.
4. **Nêu ngoại lệ trung thực:** không hứa xóa tức thì mọi dữ liệu khi có nghĩa vụ giữ hợp lệ; giải thích điều kiện liên quan.
5. **Tránh ngôn ngữ thổi phồng:** “bảo mật tuyệt đối”, “không chia sẻ với ai” khi đang dùng nhà cung cấp bên ngoài là tuyên bố cần kiểm tra nghiêm ngặt.
6. **Đảm bảo nhất quán:** trang đăng ký, trung tâm quyền riêng tư, email và thông báo đầy đủ không được mô tả mâu thuẫn.

### 18.2. Đọc được trên thiết bị và với công nghệ hỗ trợ

Văn bản nên hỗ trợ màn hình nhỏ, điều hướng bằng bàn phím, trình đọc màn hình, chữ dễ đọc, độ tương phản và ngôn ngữ phù hợp với người sử dụng. Đừng hiển thị phần giải thích quan trọng chỉ bằng tooltip không thể truy cập hoặc đường dẫn khó nhìn thấy.

Với trẻ em hoặc nhóm chủ thể có nhu cầu tiếp cận đặc biệt, cần xem cách diễn đạt và kênh liên lạc tương ứng, không suy rằng một văn bản pháp lý dài bằng tiếng chuyên môn là đủ.

### 18.3. Tránh “mệt mỏi vì thông báo”

Hiển thị một popup quá dài mỗi khi mở trang có thể khiến người dùng bấm bỏ qua mà không hiểu. Mô hình nhiều lớp cho phép **thông tin ngắn tại điểm quan trọng, bản đầy đủ dễ tìm và lựa chọn tách biệt khi cần**. Tuy nhiên, giảm phiền nhiễu không được biến thành giấu thông tin hoặc bỏ qua yêu cầu hiển thị tại thời điểm thích hợp.

## 19. Thời điểm cung cấp và cách cập nhật thông báo

Không nên coi thông báo là một tệp được xuất bản một lần rồi giữ mãi. Nó phải thay đổi khi hoạt động xử lý thay đổi.

### 19.1. Chọn thời điểm thích hợp

Cần xem xét:

- Trước hoặc tại điểm thu dữ liệu trực tiếp khi yêu cầu áp dụng.
- Khi sử dụng chức năng mới thu loại dữ liệu hoặc tạo kết quả mới.
- Khi dữ liệu được nhận gián tiếp từ nguồn khác và phát sinh nghĩa vụ thông báo.
- Khi mở rộng mục đích, bên nhận, chia sẻ hoặc quyết định dựa trên dữ liệu.
- Khi thay đổi đáng kể đến quyền hoặc khả năng lựa chọn.
- Khi quy định áp dụng yêu cầu thông tin, cách truyền đạt hoặc thời điểm cụ thể.

Không tự đưa ra một số ngày thông báo chung cho mọi quốc gia. Những thời điểm và ngoại lệ cụ thể phải được kiểm tra theo luật áp dụng.

### 19.2. Kích hoạt rà soát khi có thay đổi

| Thay đổi | Cần rà soát nội dung nào? |
| --- | --- |
| Thêm trường biểu mẫu hoặc event SDK | Nhóm dữ liệu, nguồn, mục đích, tính tối thiểu và minh bạch tại điểm thu. |
| Dùng dữ liệu cho mục đích mới | Mục đích, căn cứ, lựa chọn, hệ quả, thời hạn và quyền. |
| Thêm mô hình suy diễn | Dữ liệu đầu vào, kết quả, người sử dụng và rủi ro. |
| Thay nhà cung cấp | Người nhận, vai trò, khu vực xử lý, hợp đồng, bảo vệ, lịch giữ. |
| Tăng thời gian lưu | Mục đích còn cần, tiêu chí lưu giữ và nội dung thông báo. |
| Tạo luồng chia sẻ mới | Nhóm bên nhận, loại dữ liệu, điều kiện và quyền. |
| Thay đổi cơ chế yêu cầu quyền | Kênh liên hệ, hướng dẫn, phạm vi và cách phản hồi. |
| Thay đổi luật/điều kiện áp dụng | Thông tin bắt buộc, thủ tục và quyền cần phản ánh. |

### 19.3. Quản lý phiên bản và bằng chứng công bố

Cần lưu ở mức phù hợp:

- Phiên bản, ngày áp dụng và ngôn ngữ của thông báo.
- Nội dung tại thời điểm một lựa chọn có liên quan được ghi nhận, nếu cần để chứng minh.
- Nguồn bằng chứng nghiệp vụ/kỹ thuật và người phê duyệt phiên bản.
- Lịch sử thay đổi có ý nghĩa và cách người dùng nhận biết thay đổi.
- Cách đảm bảo nội dung cũ không tiếp tục hiển thị nhầm.
- Kế hoạch kiểm tra sau khi phát hành: liên kết, quyền, luồng dữ liệu và trạng thái consent.

**Không tự suy rằng một thay đổi thông báo đồng nghĩa người dùng đã đồng ý với mục đích mới.** Nếu hoạt động mới cần lựa chọn hoặc điều kiện mới, phải xử lý riêng trước khi thực hiện.

## 20. Quy trình kiểm thử thông báo trước khi công bố

Một thông báo có thể đạt về mặt câu chữ nhưng vẫn sai nếu người phụ trách chưa kiểm tra luồng thực tế. Nên có quy trình gồm **đọc hiểu, kiểm chứng kỹ thuật và rà soát điều kiện xử lý**.

### 20.1. Kiểm tra từ góc nhìn người đọc

Cho một người chưa tham gia thiết kế trả lời:

1. Ai đang xử lý dữ liệu của tôi và tôi liên hệ ai?
2. Hệ thống biết những gì về tôi ngoài dữ liệu tôi nhập?
3. Mục đích nào bắt buộc cho chức năng tôi dùng, mục đích nào có lựa chọn?
4. Hệ thống có tạo kết quả hoặc đánh giá gì về tôi không?
5. Ai khác có thể nhận dữ liệu và để làm gì?
6. Dữ liệu được giữ theo tiêu chí nào?
7. Tôi có thể yêu cầu xem, sửa, xóa hoặc thay đổi lựa chọn bằng cách nào?
8. Nếu tôi không cung cấp một trường hoặc từ chối tùy chọn, điều gì xảy ra?

Nếu người đọc không thể trả lời dù đã xem thông báo, cần cải thiện cấu trúc, độ rõ hoặc thông tin.

### 20.2. Kiểm tra kỹ thuật

- Xác minh schema biểu mẫu, API và SDK so với nhóm dữ liệu được thông báo.
- Đối chiếu đường dữ liệu tới kho phân tích, báo cáo, log, bản xuất, nhà cung cấp.
- Kiểm tra quyền truy cập và khả năng chia sẻ thực tế.
- Kiểm tra lịch lưu giữ và khả năng dọn dữ liệu qua kho, cache và backup.
- Thử kịch bản chưa đồng ý/từ chối/rút lại khi hoạt động dùng consent.
- Thử gửi yêu cầu quyền qua kênh công bố và xác định có người nhận.
- Kiểm tra thông tin về dữ liệu suy diễn và quyết định tự động nếu có.
- Kiểm tra bản hiển thị trên web/mobile và các ngôn ngữ.

### 20.3. Đánh giá pháp lý/quyền riêng tư

Người có trách nhiệm cần xác nhận:

- Khung pháp luật, địa bàn và nhóm chủ thể nào liên quan.
- Các nội dung bắt buộc, ngoại lệ, thời điểm và cách thông báo.
- Cơ sở xử lý theo mục đích và quyền liên quan.
- Nghĩa vụ với trẻ em, dữ liệu nhạy cảm, dữ liệu gián tiếp, hồ sơ hành vi và chuyển giao.
- Hoạt động có cần PIA/DPIA hoặc đánh giá bổ sung không.
- Mô tả về lưu giữ, bên nhận và quyền có chính xác với kết quả đánh giá không.

Không nên coi checklist học tập là **ý kiến pháp lý** hoặc mặc định đáp ứng mọi nghĩa vụ chỉ vì đã điền đầy đủ các ô.

## 21. Những lỗi thường gặp và cách khắc phục

| Sai sót | Hệ quả | Cách làm tốt hơn |
| --- | --- | --- |
| **Mở đầu chỉ bằng “chúng tôi coi trọng quyền riêng tư”.** | Người đọc không biết tổ chức xử lý dữ liệu gì. | Nêu loại dữ liệu, mục đích, người nhận và quyền có thể hiểu được. |
| **Sao chép mẫu của tổ chức khác.** | Văn bản nói về hoạt động không có hoặc bỏ sót luồng thật. | Viết từ inventory, data flow và chủ sở hữu xử lý. |
| **Đồng nhất thông báo với consent.** | Có thể hiểu sai quyền lựa chọn và cơ sở xử lý. | Tách thông tin minh bạch, căn cứ và cơ chế consent. |
| **Liệt kê “mọi dữ liệu cho mọi mục đích”.** | Không rõ phạm vi và tính cần thiết. | Dùng bảng mục đích–loại dữ liệu–hành động cụ thể. |
| **Chỉ mô tả thông tin người dùng nhập.** | Bỏ sót sự kiện, SDK, log, dữ liệu suy diễn. | Kiểm kê cả thu thập tự động và dữ liệu tạo ra. |
| **Gọi chung tất cả bên nhận là “đối tác”.** | Người dùng không biết dữ liệu đi tới ai và vì sao. | Phân loại người nhận và mô tả đủ rõ theo nghĩa vụ áp dụng. |
| **Khẳng định không chuyển dữ liệu ra ngoài khi chưa kiểm tra.** | Thông tin sai về vùng xử lý và nhà cung cấp. | Đối chiếu vị trí lưu, quyền truy cập từ xa, bên phụ trợ. |
| **Nói “lưu mãi cho tới khi cần”.** | Không rõ tiêu chí giữ và xóa. | Gắn mục đích với thời hạn/tiêu chí đã được phê duyệt. |
| **Hứa mọi yêu cầu xóa sẽ được đáp ứng vô điều kiện.** | Có thể mâu thuẫn nghĩa vụ giữ hoặc giới hạn quyền. | Giải thích quyền, điều kiện và ngoại lệ phù hợp. |
| **Đường liên hệ không hoạt động.** | Người dùng khó thực hiện quyền. | Kiểm tra kênh, người phụ trách, biểu mẫu và phản hồi. |
| **Thông báo bị ẩn trong footer khó tìm.** | Người dùng không gặp thông tin tại điểm thu cần thiết. | Bổ sung thông báo ngữ cảnh và liên kết nổi bật. |
| **SDK thay đổi nhưng thông báo không đổi.** | Hoạt động thật lệch văn bản. | Gắn duyệt thay đổi kỹ thuật với duyệt notice. |
| **Không phân biệt nguồn trực tiếp và gián tiếp.** | Người dùng không biết dữ liệu đến từ đối tác. | Rà soát nguồn và nghĩa vụ thông báo tương ứng. |
| **Hứa an toàn tuyệt đối.** | Tạo ấn tượng không thực tế về bảo vệ. | Mô tả biện pháp phù hợp và hạn chế tuyên bố quá mức. |

## 22. Tình huống thực hành

### Tình huống A — Thông báo chỉ liệt kê tên và email

Ứng dụng ghi sự kiện đăng nhập, tiến độ, tần suất xem bài và điểm gợi ý hỗ trợ. Thông báo lại ghi “chúng tôi chỉ xử lý tên và email bạn cung cấp”.

**Câu hỏi:** Thông tin nào cần rà soát?

**Gợi ý:** Phải mô tả cả dữ liệu quan sát tự động, chỉ số/phân tích và kết quả suy diễn liên quan đến người học; giải thích mục đích, người nhận, lịch giữ và các quyền/điều kiện. Đồng thời đánh giá có nên giảm việc thu dữ liệu thay vì đơn thuần bổ sung văn bản.

### Tình huống B — Dữ liệu học viên từ một trường liên kết

Trường đối tác gửi danh sách học viên để nền tảng tạo tài khoản, nhưng học viên chưa từng thấy trang đăng ký của nền tảng.

**Câu hỏi:** Có thể chỉ dựa vào trang thông báo đặt ở footer không?

**Gợi ý:** Cần xác định vai trò các bên và nghĩa vụ thông báo đối với dữ liệu nhận gián tiếp theo khung áp dụng, gồm nguồn, mục đích, thời điểm và kênh. Không tự cho rằng một trang ít được nhìn thấy đã hoàn tất trách nhiệm.

### Tình huống C — Gửi dữ liệu sang nhà cung cấp mới

Nhóm tiếp thị tích hợp một dịch vụ phân tích bên ngoài, gửi email và các sự kiện học tập; thông báo hiện tại chỉ mô tả nhà cung cấp email để gửi thông báo khóa học.

**Câu hỏi:** Có thể cập nhật một câu “chúng tôi chia sẻ cho đối tác” rồi bật tích hợp không?

**Gợi ý:** Không đủ. Cần đánh giá **mục đích mới, loại dữ liệu, bên nhận, cơ sở xử lý, lựa chọn, bảo mật, vị trí và lưu giữ**, rồi cập nhật thông báo phù hợp và kiểm chứng điều kiện trước khi triển khai. Có thể cần giảm dữ liệu hoặc không triển khai.

### Tình huống D — Hứa xóa ngay nhưng hệ thống có backup

Trang quyền riêng tư hứa “xóa ngay mọi bản sao dữ liệu khi người dùng bấm xóa”, trong khi bản sao lưu phục hồi có lịch giữ riêng và các bản xuất chưa kiểm kê.

**Câu hỏi:** Vấn đề là kỹ thuật hay nội dung?

**Gợi ý:** Cả hai. Cần xác minh phạm vi và khả năng xóa theo quyền, nghĩa vụ và kiến trúc; xử lý đường xóa/bản sao, lịch giữ và quy trình phục hồi; sửa lời hứa để trung thực với chính sách đã được đánh giá. Không chỉ đổi câu chữ để che khoảng trống kỹ thuật.

### Tình huống E — Consent được gộp với thông báo

Người dùng phải bấm “Tôi đồng ý mọi xử lý nêu trong chính sách” để vào trang xem chứng chỉ, bao gồm nhận quảng cáo đối tác không cần cho chứng chỉ.

**Câu hỏi:** Có thể coi đó là minh bạch và consent đầy đủ không?

**Gợi ý:** Không nên. Phải tách thông báo khỏi lựa chọn, đánh giá cơ sở và điều kiện của từng mục đích, tránh gộp hoạt động tùy chọn với chức năng thiết yếu, kiểm tra tính tự nguyện và cách thực thi từ chối/rút lại.

### Tình huống F — Hệ thống tạo nhãn ảnh hưởng quyền lợi

Dữ liệu tiến độ được dùng để gắn nhãn “khả năng hoàn thành thấp”, sau đó nhãn tự động làm giảm quyền truy cập vào chương trình học. Thông báo chỉ ghi “chúng tôi dùng dữ liệu để cải thiện trải nghiệm”.

**Câu hỏi:** Thông báo và hệ thống thiếu gì?

**Gợi ý:** Cần đánh giá mục đích và mức tác động đáng kể, độ tin cậy, công bằng, điều kiện áp dụng cho quyết định tự động, minh bạch về bản chất/hệ quả, quyền liên quan và biện pháp giảm thiểu. Nếu không đáp ứng điều kiện, phải sửa hoặc dừng cách xử lý; không thể chỉ thêm một câu chung.

### Tình huống G — Thay đổi thông báo nhưng chưa thông báo người dùng

Một bản cập nhật chính sách bổ sung mục đích tạo hồ sơ quảng cáo, có hiệu lực ngay, nhưng người dùng chỉ thấy thay đổi nếu tự tìm bản văn mới.

**Câu hỏi:** Đã đủ điều kiện triển khai mục đích mới chưa?

**Gợi ý:** Chưa thể kết luận. Cần đánh giá tính tương thích, cơ sở xử lý, thông báo kịp thời, lựa chọn/consent khi cần và các điều kiện chia sẻ. Việc đăng phiên bản mới không tự tạo sự chấp thuận cho mục đích mới.

## 23. Danh sách kiểm tra trước khi công bố

Dùng checklist này sau khi đã có data inventory và bản đồ luồng tương ứng:

- [ ] Đã xác định **tổ chức chịu trách nhiệm**, thông tin liên hệ và vai trò các bên theo hoạt động.
- [ ] Mô tả các nhóm chủ thể dữ liệu và loại dữ liệu được **cung cấp, quan sát, nhận từ nguồn khác, tính toán hoặc suy diễn**.
- [ ] Có thông tin nguồn trực tiếp/gián tiếp và cách cung cấp thông báo phù hợp.
- [ ] Mỗi mục đích quan trọng được diễn đạt cụ thể, gắn với loại dữ liệu và bên nhận.
- [ ] Cơ sở/điều kiện xử lý đã được đánh giá theo luật áp dụng, không mặc định mọi mục đích dựa trên consent.
- [ ] Những mục đích tùy chọn có mô tả lựa chọn, thay đổi hoặc rút lại khi cần.
- [ ] Thông báo nêu các hoạt động lập hồ sơ hoặc quyết định tự động có liên quan và những hệ quả/quyền quan trọng.
- [ ] Đã rà soát người nhận nội bộ, nhà cung cấp, đối tác và chia sẻ cho bên thứ ba.
- [ ] Đã xác minh vị trí xử lý/chuyển giao và điều kiện cần được thông báo nếu áp dụng.
- [ ] Có thời hạn hoặc tiêu chí lưu giữ phù hợp cho các nhóm dữ liệu; không hứa điều chưa được kiểm chứng.
- [ ] Quyền của chủ thể được giải thích theo **điều kiện, ngoại lệ và kênh thực hiện** phù hợp.
- [ ] Kênh liên hệ và cách xác minh yêu cầu quyền được kiểm tra hoạt động thật.
- [ ] Xem xét riêng trẻ em, người đại diện, dữ liệu nhạy cảm, cookie/SDK và các tình huống có tác động lớn.
- [ ] Có phần thông tin ngắn đúng ngữ cảnh và bản đầy đủ dễ tìm, dễ đọc, hỗ trợ tiếp cận.
- [ ] Đã đối chiếu từng tuyên bố với data flow, schema, cấu hình, hợp đồng hoặc chủ sở hữu.
- [ ] Các khoảng trống “chưa xác minh” đã được xử lý trước khi công bố như một sự thật.
- [ ] Có phiên bản, ngày áp dụng, chủ sở hữu, quy trình phê duyệt và cơ chế cập nhật khi mục đích hoặc hệ thống đổi.
- [ ] Đã kiểm tra trải nghiệm người dùng, thông báo trên mobile/web và những ngôn ngữ cần hỗ trợ.
- [ ] Đã đánh giá PIA/DPIA hoặc rà soát quyền riêng tư chuyên sâu nếu quy mô, rủi ro và luật áp dụng yêu cầu.
- [ ] Sau phát hành, có điểm kiểm tra bảo đảm hệ thống **tiếp tục xử lý đúng điều đã thông báo**.

## 24. Tổng kết

Thông báo quyền riêng tư cần giúp một người trả lời được: **ai xử lý dữ liệu của tôi; dữ liệu gì đến từ đâu; vì mục đích gì và theo điều kiện nào; được biến đổi thành gì; ai nhận; được giữ bao lâu; tôi có quyền/lựa chọn gì và liên hệ bằng cách nào**.

Những thông tin về người nhận, xử lý ở khu vực khác, quyết định tự động, trẻ em, cookie/SDK, hậu quả khi không cung cấp dữ liệu và cách thay đổi mục đích cần được đánh giá theo hoàn cảnh cụ thể. **Không phải mọi khung pháp lý yêu cầu đúng cùng một bộ mục**, nhưng sự minh bạch phải có đủ cơ sở thực tế để người đọc hiểu hoạt động liên quan.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, thông báo là một phần của **Privacy by Design**, gắn với việc xác định mục đích, giảm thu thập, thiết kế lựa chọn, bảo vệ luồng chia sẻ, quản lý lưu giữ/xóa và thực hiện quyền chủ thể. **Một thông báo tốt không chỉ được viết rõ; nó được xây dựng từ dữ liệu và quy trình đã kiểm chứng, được cập nhật đúng lúc và được chính hệ thống thực thi trung thực.**
