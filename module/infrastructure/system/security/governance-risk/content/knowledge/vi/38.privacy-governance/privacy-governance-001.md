# Privacy risk

## Mở đầu: quyền riêng tư là một phần của quản trị rủi ro

Một doanh nghiệp triển khai nền tảng chăm sóc khách hàng mới. Để rút ngắn thời gian hỗ trợ, hệ thống ghi lại nội dung trao đổi, thông tin liên hệ, lịch sử giao dịch và một số dữ liệu định danh. Nhóm sản phẩm muốn dùng dữ liệu này để huấn luyện mô hình phân loại yêu cầu; nhà cung cấp nền tảng cũng đề xuất lưu bản sao nhật ký tại môi trường của họ để hỗ trợ xử lý lỗi. Mỗi đề xuất có thể mang lại lợi ích vận hành, nhưng nếu tổ chức không xác định rõ mục đích, phạm vi dữ liệu, quyền truy cập, thời hạn lưu, vai trò của nhà cung cấp và cách thông báo cho khách hàng, việc xử lý dữ liệu có thể tạo ra rủi ro quyền riêng tư.

**Privacy risk (rủi ro quyền riêng tư)** là khả năng việc thu thập, sử dụng, lưu trữ, chia sẻ, kết hợp, suy luận hoặc xóa dữ liệu liên quan đến một cá nhân gây ảnh hưởng bất lợi đến quyền, lợi ích, sự an toàn hoặc khả năng kiểm soát thông tin của cá nhân đó. Rủi ro có thể phát sinh từ việc xử lý dữ liệu không phù hợp, thiếu minh bạch, sử dụng sai mục đích, truy cập trái phép, tiết lộ, sai lệch, lưu giữ quá lâu hoặc không đáp ứng yêu cầu của cá nhân.

Trong module **SECURITY_GOVERNANCE_RISK**, quản trị privacy risk là một phần của quản trị rủi ro an toàn thông tin. Tổ chức cần nhận diện dữ liệu và hoạt động xử lý, hiểu mục đích và bối cảnh, đánh giá tác động đến cá nhân, lựa chọn biện pháp kiểm soát, xác định người chịu trách nhiệm và lưu bằng chứng. Cách tiếp cận này giúp kết nối quyền riêng tư với risk appetite, chính sách, kiểm soát, quản lý nhà cung cấp, xử lý sự cố và quyết định chấp nhận rủi ro.

Privacy risk có liên hệ chặt chẽ với an toàn thông tin nhưng không hoàn toàn trùng nhau. Một sự cố bảo mật có thể gây ảnh hưởng quyền riêng tư, nhưng việc xử lý dữ liệu hợp lệ về mặt bảo mật vẫn có thể tạo rủi ro nếu mục đích không phù hợp, thu thập quá mức hoặc thiếu minh bạch. Ngược lại, một hoạt động xử lý có thể tuân thủ quy trình nội bộ nhưng vẫn cần đánh giá xem dữ liệu có được bảo vệ khỏi truy cập, thay đổi hoặc mất mát hay không.

## 1. Privacy risk là gì?

Privacy risk là rủi ro đối với cá nhân phát sinh từ cách dữ liệu liên quan đến họ được xử lý và từ những hệ quả có thể xảy ra khi dữ liệu được sử dụng, tiết lộ, kết hợp hoặc suy luận. Tác động có thể xảy ra ngay cả khi không có hành vi tấn công hoặc sự cố kỹ thuật.

Ví dụ:

- Một ứng dụng thu thập vị trí liên tục dù chức năng chính chỉ cần vị trí tại thời điểm người dùng yêu cầu dịch vụ.
- Nhân viên có thể xem hồ sơ khách hàng không thuộc nhiệm vụ của mình.
- Dữ liệu hỗ trợ khách hàng được dùng để quảng cáo mà cá nhân chưa được thông tin phù hợp.
- Hồ sơ cũ tiếp tục được lưu sau khi mục đích xử lý đã kết thúc.
- Một nhà cung cấp phụ sử dụng dữ liệu nhận được cho mục đích riêng.
- Kết quả phân loại tự động dựa trên dữ liệu sai khiến cá nhân bị từ chối dịch vụ.
- Bản ghi đã được loại tên nhưng vẫn có thể nhận diện cá nhân khi kết hợp với dữ liệu khác.
- Một cá nhân không thể thực hiện quyền truy cập, sửa hoặc xóa dữ liệu theo quy trình áp dụng.

### 1.1. Dữ liệu cá nhân và hoạt động xử lý

**Dữ liệu cá nhân** là thông tin liên quan đến một cá nhân đã được nhận diện hoặc có thể được nhận diện trực tiếp hay gián tiếp. Phạm vi và định nghĩa pháp lý cụ thể có thể khác nhau theo khu vực pháp lý và loại hoạt động.

**Xử lý dữ liệu (data processing)** có thể bao gồm:

- Thu thập từ cá nhân, thiết bị, đối tác hoặc nguồn công khai.
- Ghi nhận, phân loại, sắp xếp và lưu trữ.
- Truy cập, xem, sử dụng hoặc phân tích.
- Kết hợp với nguồn dữ liệu khác.
- Chia sẻ, truyền, công bố hoặc cung cấp cho bên thứ ba.
- Suy luận, lập hồ sơ hoặc đưa ra quyết định tự động.
- Sao lưu, lưu trữ, ẩn danh, xóa hoặc tiêu hủy.

Đánh giá quyền riêng tư cần xem toàn bộ vòng đời xử lý, kể cả dữ liệu được tạo ra từ dữ liệu ban đầu như điểm số, hồ sơ hành vi, phân nhóm hoặc kết quả dự đoán.

### 1.2. Chủ thể dữ liệu và các bên tham gia

**Chủ thể dữ liệu (data subject)** là cá nhân mà dữ liệu liên quan đến. Tùy mô hình hoạt động, các bên tham gia xử lý có thể gồm:

- **Controller / bên kiểm soát dữ liệu:** xác định mục đích và phương tiện xử lý theo định nghĩa của luật áp dụng.
- **Processor / bên xử lý dữ liệu:** xử lý dữ liệu thay mặt bên kiểm soát theo chỉ dẫn và thỏa thuận.
- **Joint controllers / các bên đồng kiểm soát:** cùng xác định mục đích hoặc phương tiện xử lý trong trường hợp luật áp dụng có quy định.
- **Subprocessor / bên xử lý phụ:** nhà cung cấp được processor sử dụng để thực hiện một phần hoạt động xử lý.
- **Recipient / bên nhận:** tổ chức hoặc cá nhân nhận dữ liệu theo một cơ sở và mục đích được xác định.

Tên gọi hợp đồng không tự quyết định vai trò pháp lý. Vai trò thực tế cần được xác định theo hoạt động, quyền quyết định và quy định áp dụng. Một tổ chức có thể là controller trong một hoạt động và là processor trong hoạt động khác.

### 1.3. Privacy risk khác với information security risk

| Khía cạnh | Privacy risk | Information security risk |
| --- | --- | --- |
| Trọng tâm | Quyền, lợi ích và khả năng kiểm soát dữ liệu của cá nhân | Tính bí mật, toàn vẹn và sẵn sàng của thông tin/hệ thống |
| Nguyên nhân | Thu thập quá mức, sai mục đích, thiếu minh bạch, suy luận không phù hợp, truy cập trái phép | Tấn công, lỗi cấu hình, mất thiết bị, phá hoại, lỗi vận hành |
| Tác động | Phân biệt đối xử, mất quyền kiểm soát, tổn hại tài chính, danh tiếng hoặc an toàn cá nhân | Rò rỉ, sửa đổi, mất dữ liệu, gián đoạn dịch vụ |
| Biện pháp | Tối thiểu hóa dữ liệu, giới hạn mục đích, minh bạch, quyền cá nhân, quản trị vòng đời | IAM, mã hóa, logging, backup, hardening, incident response |
| Quan hệ | Có thể phát sinh khi dữ liệu được xử lý hợp lệ về mặt kỹ thuật nhưng không phù hợp quyền riêng tư | Có thể ảnh hưởng dữ liệu cá nhân và tạo privacy risk |

Hai nhóm rủi ro cần được đánh giá phối hợp. Mã hóa có thể giảm nguy cơ tiết lộ dữ liệu khi thiết bị bị mất, nhưng không giải quyết việc thu thập dữ liệu quá mức hoặc sử dụng dữ liệu sai mục đích.

## 2. Vì sao tổ chức cần quản trị privacy risk?

**Bảo vệ cá nhân.** Mục tiêu quan trọng nhất là hạn chế những ảnh hưởng bất lợi mà hoạt động xử lý dữ liệu có thể gây ra cho con người.

**Duy trì niềm tin.** Cá nhân cần hiểu dữ liệu nào được sử dụng, vì sao, bởi ai và có lựa chọn hoặc quyền nào.

**Hỗ trợ tuân thủ.** Quản trị có hệ thống giúp tổ chức xác định nghĩa vụ áp dụng, bằng chứng và trách nhiệm.

**Giảm tổn thất và gián đoạn.** Sự cố quyền riêng tư có thể dẫn đến khiếu nại, điều tra, chi phí khắc phục, tranh chấp và mất quan hệ khách hàng.

**Hỗ trợ thiết kế sản phẩm có trách nhiệm.** Xem xét quyền riêng tư từ đầu giúp phát hiện yêu cầu dữ liệu không cần thiết trước khi chúng trở thành phụ thuộc kỹ thuật hoặc hợp đồng.

**Quản lý bên thứ ba.** Dữ liệu thường đi qua nhiều nhà cung cấp, nền tảng và đối tác. Quản trị privacy risk giúp làm rõ mục đích, quyền, nghĩa vụ và luồng dữ liệu.

**Cải thiện quyết định kinh doanh.** Đánh giá có cấu trúc giúp cân nhắc lợi ích của hoạt động xử lý với tác động đến cá nhân và chi phí kiểm soát.

Quản trị quyền riêng tư không chỉ là công việc của pháp chế hoặc một chức năng chuyên trách. Chủ sở hữu sản phẩm, dữ liệu, quy trình, công nghệ, an toàn thông tin, mua sắm và lãnh đạo đều có trách nhiệm trong phạm vi của mình.

## 3. Nguyên tắc nền tảng của quản trị quyền riêng tư

Các nguyên tắc dưới đây là nền tảng thực hành phổ biến. Cách diễn đạt, điều kiện và nghĩa vụ pháp lý cụ thể phải được đối chiếu với luật và quy định áp dụng cho tổ chức.

### 3.1. Mục đích xác định (purpose specification)

Tổ chức cần xác định lý do xử lý dữ liệu trước khi thu thập hoặc sử dụng. Mục đích cần cụ thể, dễ hiểu và phù hợp với hoạt động thực tế.

Ví dụ, “cải thiện dịch vụ” quá rộng nếu không giải thích dữ liệu nào được dùng, để cải thiện khía cạnh nào và trong bối cảnh nào. Có thể xác định rõ hơn: “phân tích thời gian xử lý yêu cầu hỗ trợ để điều chỉnh lịch trực, sử dụng dữ liệu đã loại bỏ định danh khi có thể”.

### 3.2. Giới hạn mục đích (purpose limitation)

Dữ liệu được thu thập cho một mục đích không nên tự động được dùng cho mục đích mới không tương thích. Khi có mục đích mới, cần đánh giá cơ sở xử lý, tính tương thích, mức độ cần thiết, thông tin cung cấp cho cá nhân và yêu cầu chấp thuận hoặc thông báo theo luật áp dụng.

### 3.3. Tối thiểu hóa dữ liệu (data minimization)

Chỉ thu thập và sử dụng dữ liệu cần thiết cho mục đích đã xác định. Không nên thu thập “để phòng khi cần” nếu chưa có mục đích, căn cứ và thời hạn phù hợp.

Ví dụ, một dịch vụ đặt lịch có thể chỉ cần tên, thông tin liên hệ và khung giờ. Việc yêu cầu thông tin nghề nghiệp, danh bạ hoặc vị trí liên tục cần có lý do riêng và đánh giá sự cần thiết.

### 3.4. Minh bạch và thông báo (transparency)

Thông tin cung cấp cho cá nhân cần rõ ràng, dễ tiếp cận và phản ánh đúng hoạt động xử lý. Nội dung thường cần giải thích mục đích, loại dữ liệu, bên nhận, thời hạn lưu, quyền của cá nhân và kênh liên hệ theo yêu cầu áp dụng.

Thông báo không nên chỉ tồn tại trong tài liệu pháp lý dài mà người dùng khó tìm thấy. Cần cân nhắc cách trình bày phù hợp với thời điểm thu thập và bối cảnh sử dụng.

### 3.5. Chính xác (accuracy)

Dữ liệu cần được duy trì chính xác và cập nhật ở mức phù hợp với mục đích. Dữ liệu sai có thể dẫn đến quyết định bất công, từ chối dịch vụ hoặc liên hệ nhầm người.

### 3.6. Giới hạn lưu giữ (storage limitation)

Dữ liệu không nên được lưu lâu hơn thời gian cần thiết cho mục đích và nghĩa vụ hợp lệ. Tổ chức cần quy định thời hạn, điều kiện lưu trữ, cơ chế xóa hoặc ẩn danh và xử lý bản sao lưu.

### 3.7. Bảo mật và toàn vẹn

Dữ liệu cần được bảo vệ khỏi truy cập, tiết lộ, thay đổi, mất mát hoặc phá hủy trái phép. Biện pháp cần phù hợp với mức độ nhạy cảm, quy mô, bối cảnh và tác động có thể xảy ra.

### 3.8. Trách nhiệm giải trình (accountability)

Tổ chức cần có khả năng chứng minh quyết định và hoạt động xử lý được quản lý phù hợp. Điều này đòi hỏi vai trò, chính sách, hồ sơ, đánh giá, bằng chứng và cơ chế giám sát.

## 4. Nhận diện dữ liệu và hoạt động xử lý

Không thể đánh giá privacy risk nếu tổ chức không biết dữ liệu nào đang được xử lý, đi qua đâu, ai truy cập và được giữ trong bao lâu.

### 4.1. Lập danh mục dữ liệu

Danh mục có thể ghi nhận:

- Nhóm cá nhân liên quan: khách hàng, nhân viên, người dùng, ứng viên, đối tác hoặc khách truy cập.
- Loại dữ liệu: định danh, liên hệ, giao dịch, vị trí, hành vi, thiết bị hoặc dữ liệu suy luận.
- Mức độ nhạy cảm theo luật và chính sách nội bộ.
- Nguồn thu thập và cách thu thập.
- Mục đích và cơ sở xử lý.
- Hệ thống, ứng dụng và kho lưu trữ.
- Người dùng nội bộ và bên nhận.
- Nhà cung cấp, processor và subprocessor.
- Địa điểm lưu trữ và luồng chuyển dữ liệu.
- Thời hạn lưu, cơ chế xóa và bản sao lưu.
- Quyền của cá nhân và quy trình đáp ứng yêu cầu.

### 4.2. Lập bản đồ luồng dữ liệu (data flow mapping)

Một sơ đồ luồng dữ liệu có thể thể hiện:

~~~text
Data subject
   |
   v
Collection channel
   |
   v
Business application
   |             \
   v              v
Primary storage   Analytics platform
   |              |
   v              v
Authorized users  Derived profile / report
   |
   v
Processor / service provider
   |
   v
Retention, deletion or anonymization
~~~

Sơ đồ cần thể hiện dữ liệu nào được chuyển, mục đích, phương thức truyền, người nhận, địa điểm, biện pháp bảo vệ và điều kiện xóa. Cần bao gồm cả luồng phụ như log, bản sao lưu, môi trường kiểm thử, hỗ trợ từ xa và công cụ phân tích.

### 4.3. Xác định dữ liệu suy luận và dữ liệu kết hợp

Rủi ro quyền riêng tư không chỉ nằm trong trường dữ liệu ban đầu. Một mô hình có thể suy luận sức khỏe, sở thích, khả năng tài chính hoặc hành vi từ nhiều dữ liệu tưởng như ít nhạy cảm. Dữ liệu đã loại tên vẫn có thể nhận diện cá nhân khi kết hợp với nguồn khác.

Do đó, cần đánh giá:

- Các thuộc tính hoặc hồ sơ được tạo ra từ dữ liệu.
- Khả năng liên kết với nguồn khác.
- Nhóm cá nhân có thể bị suy luận.
- Mục đích sử dụng kết quả suy luận.
- Khả năng cá nhân hiểu hoặc phản đối việc sử dụng.
- Rủi ro sai lệch hoặc phân biệt đối xử.

### 4.4. Kiểm tra tính đầy đủ của danh mục

Danh mục có thể được đối chiếu với kiến trúc hệ thống, danh mục ứng dụng, hợp đồng, sơ đồ quy trình, tài khoản dịch vụ, kho dữ liệu, danh sách nhà cung cấp và báo cáo chi phí nền tảng. Phỏng vấn chủ sở hữu là cần thiết nhưng không nên là nguồn duy nhất.

## 5. Nhận diện kịch bản privacy risk

Một kịch bản rủi ro tốt mô tả nguyên nhân, hoạt động xử lý hoặc sự kiện, dữ liệu và tác động có thể xảy ra đối với cá nhân.

### 5.1. Cấu trúc kịch bản

Có thể dùng cấu trúc:

> Do [nguyên nhân hoặc điều kiện], [hoạt động xử lý hoặc sự kiện] có thể dẫn đến [tác động đối với cá nhân], ảnh hưởng đến [quyền, lợi ích hoặc mục tiêu liên quan].

Ví dụ:

> Do ứng dụng thu thập vị trí liên tục mà không cần cho chức năng đặt lịch, dữ liệu vị trí chi tiết có thể bị sử dụng ngoài mục đích ban đầu, làm lộ thói quen di chuyển và ảnh hưởng đến sự an toàn hoặc quyền riêng tư của người dùng.

### 5.2. Nhóm kịch bản thường gặp

| Nhóm | Kịch bản | Tác động có thể xảy ra |
| --- | --- | --- |
| Thu thập quá mức | Thu thập trường dữ liệu không cần thiết | Mất kiểm soát thông tin và tăng hậu quả nếu bị lộ |
| Sai mục đích | Dùng dữ liệu cho mục đích mới không phù hợp | Cá nhân bị theo dõi hoặc đánh giá ngoài kỳ vọng |
| Thiếu minh bạch | Thông báo không đầy đủ hoặc khó hiểu | Cá nhân không biết dữ liệu được sử dụng thế nào |
| Truy cập trái phép | Nhân viên hoặc bên ngoài xem dữ liệu ngoài nhiệm vụ | Tiết lộ thông tin hoặc xâm phạm đời tư |
| Chia sẻ sai | Dữ liệu gửi nhầm hoặc chia sẻ cho bên không phù hợp | Mất kiểm soát và nguy cơ sử dụng tiếp |
| Sai lệch dữ liệu | Dữ liệu cũ hoặc không chính xác được dùng ra quyết định | Cá nhân bị đánh giá hoặc đối xử không công bằng |
| Suy luận không phù hợp | Kết hợp dữ liệu để tạo hồ sơ nhạy cảm | Phân loại, loại trừ hoặc phân biệt đối xử |
| Lưu giữ quá lâu | Dữ liệu còn tồn tại sau khi mục đích kết thúc | Tăng khả năng sử dụng sai hoặc bị lộ |
| Xóa không đầy đủ | Bản sao hoặc dữ liệu dẫn xuất vẫn tồn tại | Yêu cầu xóa không được thực hiện đầy đủ |
| Bên thứ ba | Processor hoặc subprocessor dùng dữ liệu ngoài chỉ dẫn | Mất kiểm soát, tiết lộ hoặc xử lý không phù hợp |
| Chuyển dữ liệu | Dữ liệu đi đến khu vực pháp lý hoặc bên nhận mới | Nghĩa vụ và mức bảo vệ có thể thay đổi |
| Tự động hóa | Quyết định ảnh hưởng cá nhân dựa trên mô hình thiếu kiểm soát | Kết quả sai lệch, thiếu giải thích hoặc khó khiếu nại |

### 5.3. Xem xét toàn bộ vòng đời

Rủi ro có thể xuất hiện ở bất kỳ giai đoạn nào:

1. Thiết kế mục đích và lựa chọn dữ liệu.
2. Thu thập và thông báo.
3. Truyền, nhập và xác thực dữ liệu.
4. Lưu trữ, truy cập và sử dụng.
5. Phân tích, kết hợp và suy luận.
6. Chia sẻ và xử lý bởi bên thứ ba.
7. Lưu trữ dài hạn, sao lưu và khôi phục.
8. Trả lời yêu cầu của cá nhân.
9. Xóa, ẩn danh hoặc kết thúc xử lý.

Đánh giá chỉ tại thời điểm thu thập có thể bỏ qua rủi ro trong phân tích, chia sẻ, sao lưu và xóa.

## 6. Đánh giá tác động đến cá nhân

Privacy risk cần đặt cá nhân ở trung tâm của phân tích. Tổ chức không nên chỉ đo tổn thất tài chính hoặc ảnh hưởng danh tiếng của chính mình.

### 6.1. Các dạng tác động

- **Tài chính:** gian lận, chiếm đoạt tài khoản, tổn thất hoặc chi phí khắc phục.
- **Danh tính:** mạo danh, liên kết hồ sơ hoặc sử dụng thông tin để giả danh.
- **Phân biệt đối xử:** bị đối xử bất lợi do suy luận hoặc phân loại dữ liệu.
- **Quyền tự chủ:** mất khả năng lựa chọn hoặc kiểm soát cách dữ liệu được sử dụng.
- **Tổn hại danh tiếng:** thông tin cá nhân bị tiết lộ trong bối cảnh gây bất lợi.
- **Tâm lý:** lo lắng, căng thẳng hoặc cảm giác bị theo dõi.
- **An toàn cá nhân:** lộ vị trí, lịch trình hoặc thông tin có thể làm tăng nguy cơ bị quấy rối.
- **Quyền tiếp cận dịch vụ:** bị từ chối, hạn chế hoặc xử lý sai do dữ liệu không chính xác.
- **Mất cơ hội:** ảnh hưởng đến tuyển dụng, tín dụng, giáo dục hoặc dịch vụ khác.
- **Tổn hại tập thể:** ảnh hưởng đến một nhóm dễ bị tổn thương hoặc cộng đồng.

Một tác động có thể khó đảo ngược ngay cả khi tổ chức đã xóa dữ liệu khỏi hệ thống. Ví dụ, thông tin đã được người khác sao chép hoặc sử dụng để đưa ra quyết định có thể tiếp tục ảnh hưởng đến cá nhân.

### 6.2. Các yếu tố làm tăng mức độ tác động

- Loại dữ liệu và mức nhạy cảm.
- Quy mô cá nhân bị ảnh hưởng.
- Khả năng nhận diện trực tiếp hoặc gián tiếp.
- Bối cảnh và kỳ vọng hợp lý của cá nhân.
- Mức độ dễ bị tổn thương hoặc phụ thuộc vào dịch vụ.
- Thời gian dữ liệu bị lộ hoặc sử dụng sai.
- Khả năng liên kết với dữ liệu khác.
- Mức độ tự động hóa và ảnh hưởng của quyết định.
- Khả năng đảo ngược và khắc phục.
- Phạm vi địa lý và nhóm cá nhân liên quan.

### 6.3. Xem xét xác suất và mức độ nghiêm trọng

Một mô hình định tính có thể đánh giá:

| Mức | Khả năng xảy ra | Mức độ tác động đến cá nhân |
| --- | --- | --- |
| 1 - Rất thấp | Hiếm, có nhiều điều kiện ngăn chặn | Ảnh hưởng nhỏ, dễ khắc phục |
| 2 - Thấp | Ít khả năng trong điều kiện hiện tại | Ảnh hưởng giới hạn, ít kéo dài |
| 3 - Trung bình | Có thể xảy ra khi có sai lệch hoặc thay đổi | Ảnh hưởng đáng kể đến một số cá nhân |
| 4 - Cao | Có khả năng xảy ra hoặc có dấu hiệu lặp lại | Ảnh hưởng nghiêm trọng, khó khắc phục hoặc kéo dài |
| 5 - Rất cao | Rất có khả năng hoặc đã có điều kiện thuận lợi rõ | Có thể gây tổn hại nghiêm trọng đến quyền, lợi ích hoặc an toàn |

Có thể dùng phép nhân điểm để hỗ trợ sàng lọc:

\[
\text{Privacy risk score} = \text{Likelihood} \times \text{Severity}
\]

Điểm số không thay thế phân tích bối cảnh. Một kịch bản có xác suất thấp nhưng có thể gây hậu quả rất nghiêm trọng vẫn cần được xem xét ưu tiên. Cần mô tả giả định, nhóm cá nhân, dữ liệu và giới hạn của đánh giá.

### 6.4. Tách tác động đến cá nhân và tác động đến tổ chức

| Tác động đến cá nhân | Tác động đến tổ chức |
| --- | --- |
| Mất quyền kiểm soát dữ liệu | Khiếu nại và mất niềm tin |
| Thiệt hại tài chính hoặc danh tính | Chi phí điều tra và khắc phục |
| Bị phân biệt đối xử hoặc loại trừ | Điều tra, chế tài hoặc tranh chấp |
| Lộ thông tin riêng tư | Gián đoạn hoạt động và hợp đồng |
| Ảnh hưởng an toàn hoặc tâm lý | Thiệt hại danh tiếng và doanh thu |

Đánh giá cần xem cả hai nhóm, nhưng không được để lợi ích kinh doanh làm lu mờ tác động đến cá nhân.

## 7. Đánh giá privacy risk theo quy trình

Một quy trình có cấu trúc giúp tổ chức đưa quyền riêng tư vào quyết định trước khi hoạt động xử lý bắt đầu và tiếp tục theo dõi trong suốt vòng đời.

### 7.1. Bước 1 — Xác định bối cảnh và mục đích

Ghi nhận:

- Hoạt động, sản phẩm hoặc quy trình dự kiến.
- Mục đích xử lý và lợi ích dự kiến.
- Nhóm cá nhân liên quan.
- Đơn vị và bên tham gia.
- Khu vực pháp lý và nghĩa vụ có thể áp dụng.
- Thời điểm triển khai và thay đổi dự kiến.

Mục đích không rõ là tín hiệu cần dừng để làm rõ trước khi tiếp tục đánh giá.

### 7.2. Bước 2 — Lập bản đồ dữ liệu

Xác định dữ liệu, nguồn, trường dữ liệu, hệ thống, người truy cập, bên nhận, luồng truyền, thời hạn lưu và cơ chế xóa. Cần kiểm tra cả dữ liệu dẫn xuất, log, bản sao và môi trường thử nghiệm.

### 7.3. Bước 3 — Xác định cơ sở và điều kiện xử lý

Đối chiếu hoạt động với cơ sở xử lý, nghĩa vụ thông báo, điều kiện chấp thuận hoặc cơ chế khác theo luật áp dụng. Xác định liệu mục đích mới có tương thích với mục đích ban đầu hay cần đánh giá và thông tin bổ sung.

Không nên mặc định rằng có một mẫu thông báo hoặc một lần đồng ý là đủ cho mọi hoạt động xử lý. Yêu cầu phụ thuộc vào bối cảnh, vai trò và quy định liên quan.

### 7.4. Bước 4 — Nhận diện kịch bản và tác động

Với từng luồng xử lý, xác định:

- Điều gì có thể sai hoặc bị sử dụng sai?
- Ai có thể bị ảnh hưởng?
- Dữ liệu nào và bao nhiêu cá nhân liên quan?
- Tác động trực tiếp và gián tiếp là gì?
- Tác động có thể kéo dài hoặc khó đảo ngược không?
- Có nhóm cá nhân cần mức bảo vệ bổ sung không?

### 7.5. Bước 5 — Đánh giá kiểm soát hiện có

Kiểm tra biện pháp hiện có về:

- Tối thiểu hóa dữ liệu và giới hạn mục đích.
- Thông báo và quản lý lựa chọn của cá nhân.
- Phân quyền và xác thực.
- Mã hóa, ghi nhật ký và giám sát.
- Tính chính xác và quy trình sửa dữ liệu.
- Thời hạn lưu, xóa và xử lý bản sao.
- Hợp đồng, chỉ dẫn và giám sát processor.
- Tiếp nhận yêu cầu của cá nhân.
- Phát hiện, báo cáo và xử lý sự cố.

Đánh giá dựa trên thiết kế, phạm vi triển khai và bằng chứng vận hành; không chỉ dựa vào việc kiểm soát được ghi trong chính sách.

### 7.6. Bước 6 — Xác định residual privacy risk

Đánh giá phần rủi ro còn lại sau các biện pháp kiểm soát. Cần nêu:

- Kịch bản và tác động còn tồn tại.
- Mức khả năng và mức độ nghiêm trọng.
- Giả định và giới hạn.
- Nhóm cá nhân còn phơi nhiễm.
- Kiểm soát chưa triển khai hoặc chưa được xác minh.
- Điều kiện khiến rủi ro tăng trở lại.

### 7.7. Bước 7 — Chọn phương án xử lý

Các phương án có thể gồm:

- Tránh xử lý dữ liệu hoặc dừng tính năng không cần thiết.
- Giảm dữ liệu và thu hẹp mục đích.
- Thiết kế lại luồng hoặc kiến trúc.
- Áp dụng biện pháp kỹ thuật và tổ chức.
- Chuyển một phần hoạt động cho bên có năng lực phù hợp, đồng thời quản lý trách nhiệm.
- Chấp nhận residual risk theo đúng thẩm quyền khi được phép và có căn cứ.

Chuyển hoạt động cho nhà cung cấp không tự động chuyển toàn bộ trách nhiệm pháp lý hoặc quản trị của tổ chức.

### 7.8. Bước 8 — Phê duyệt và theo dõi

Ghi người phê duyệt, điều kiện, owner, ngày đến hạn, chỉ số và trigger đánh giá lại. Đánh giá cần được cập nhật khi mục đích, loại dữ liệu, nhà cung cấp, công nghệ hoặc quy mô thay đổi.

## 8. Privacy Impact Assessment và DPIA

Privacy Impact Assessment (PIA) và Data Protection Impact Assessment (DPIA) là các cách tiếp cận có cấu trúc để nhận diện và đánh giá tác động của hoạt động xử lý dữ liệu. Tên gọi, điều kiện bắt buộc, nội dung và thủ tục cụ thể phụ thuộc vào khu vực pháp lý và chính sách tổ chức.

### 8.1. PIA

PIA thường được dùng như một phương pháp đánh giá tác động quyền riêng tư trong thiết kế hoặc thay đổi hoạt động xử lý. Nó giúp xác định:

- Mục đích và lợi ích xử lý.
- Loại dữ liệu và nhóm cá nhân.
- Tính cần thiết và tương xứng.
- Luồng dữ liệu và bên tham gia.
- Rủi ro đối với cá nhân.
- Biện pháp giảm thiểu và trách nhiệm.

Tổ chức có thể sử dụng PIA như một quy trình nội bộ cho nhiều loại dự án, kể cả khi luật không yêu cầu một DPIA chính thức.

### 8.2. DPIA

DPIA là đánh giá tác động bảo vệ dữ liệu được một số khu vực pháp lý quy định cho những hoạt động xử lý có khả năng tạo rủi ro cao đối với quyền và tự do của cá nhân. Điều kiện bắt buộc, nội dung và yêu cầu tham vấn cần được xác định theo luật áp dụng.

Các yếu tố thường cần xem xét khi sàng lọc:

- Xử lý dữ liệu nhạy cảm hoặc dữ liệu có thể gây hậu quả nghiêm trọng.
- Theo dõi có hệ thống hoặc quy mô lớn.
- Kết hợp nhiều nguồn dữ liệu.
- Đưa ra quyết định tự động có ảnh hưởng đáng kể.
- Xử lý dữ liệu của nhóm dễ bị tổn thương.
- Công nghệ hoặc phương thức xử lý mới có mức độ không chắc chắn cao.
- Hoạt động có thể hạn chế quyền hoặc cơ hội của cá nhân.

Danh sách này là dấu hiệu để xem xét, không thay thế tiêu chí pháp lý. Không phải mọi yếu tố đều tự động làm phát sinh nghĩa vụ DPIA ở mọi nơi.

### 8.3. PIA/DPIA không phải thủ tục ký duyệt hình thức

Đánh giá cần được thực hiện đủ sớm để có thể thay đổi thiết kế. Nếu dự án đã triển khai hoàn toàn, phương án giảm thiểu có thể tốn kém hoặc không còn khả thi.

Một PIA/DPIA hữu ích cần:

- Mô tả hoạt động xử lý thực tế.
- Đánh giá tính cần thiết và tương xứng.
- Phân tích tác động đến cá nhân.
- Xác định biện pháp và owner.
- Ghi residual risk và quyết định.
- Lưu tham vấn hoặc ý kiến liên quan khi cần.
- Có cơ chế xem xét lại sau thay đổi.

### 8.4. Phân biệt privacy risk assessment và DPIA

Privacy risk assessment có thể là hoạt động quản trị thường xuyên ở cấp quy trình, hệ thống hoặc tổ chức. DPIA là một hình thức đánh giá cụ thể có thể được yêu cầu trong một số điều kiện pháp lý. Một privacy risk assessment có thể cung cấp đầu vào cho DPIA, nhưng không nên mặc định rằng mọi đánh giá nội bộ đều đáp ứng đầy đủ yêu cầu của DPIA.

## 9. Biện pháp kiểm soát privacy risk

Biện pháp cần được chọn theo kịch bản và tác động, kết hợp thiết kế quy trình, kiểm soát tổ chức và biện pháp kỹ thuật.

### 9.1. Privacy by design và privacy by default

**Privacy by design** đưa yêu cầu quyền riêng tư vào thiết kế hệ thống, sản phẩm và quy trình ngay từ đầu. **Privacy by default** hướng đến cấu hình mặc định chỉ xử lý lượng dữ liệu cần thiết cho mục đích đã xác định, trong phạm vi phù hợp.

Ví dụ:

- Tính năng vị trí chỉ hoạt động khi cần cho chức năng người dùng yêu cầu.
- Chia sẻ hồ sơ mặc định ở chế độ riêng tư.
- Dữ liệu kiểm thử được tạo giả hoặc ẩn danh.
- Thời hạn lưu được cấu hình thay vì lưu vô thời hạn.
- Quyền truy cập theo vai trò và mục đích công việc.
- Trường dữ liệu không cần thiết được loại khỏi biểu mẫu.

### 9.2. Tối thiểu hóa dữ liệu

Các cách thực hiện:

- Loại bỏ trường dữ liệu không cần thiết.
- Giảm độ chính xác hoặc độ chi tiết khi mục đích cho phép.
- Thu thập theo sự kiện thay vì liên tục.
- Dùng dữ liệu tổng hợp hoặc giả lập cho kiểm thử.
- Giới hạn nhóm người dùng và phạm vi truy cập.
- Tách dữ liệu định danh khỏi dữ liệu phân tích khi phù hợp.

### 9.3. Ẩn danh và giả danh

**Pseudonymization (giả danh hóa)** thay thế định danh trực tiếp bằng mã hoặc giá trị khác; dữ liệu vẫn có thể liên kết lại với cá nhân nếu có thông tin bổ sung. **Anonymization (ẩn danh hóa)** hướng đến làm cho cá nhân không còn có thể được nhận diện bằng các phương tiện có thể sử dụng hợp lý trong bối cảnh áp dụng.

Không nên coi việc xóa tên hoặc thay mã là ẩn danh hoàn toàn. Cần đánh giá khả năng tái nhận diện, dữ liệu phụ trợ, quy mô nhóm, tính duy nhất và khả năng liên kết.

### 9.4. Quản lý truy cập và bảo mật

- Phân quyền theo vai trò và nhu cầu.
- Xác thực mạnh với quyền nhạy cảm.
- Tách quyền quản trị và quyền nghiệp vụ.
- Mã hóa khi truyền và lưu trữ phù hợp.
- Ghi nhật ký truy cập và thay đổi.
- Rà soát quyền định kỳ và khi thay đổi vai trò.
- Giới hạn xuất dữ liệu và chia sẻ.
- Kiểm soát truy cập hỗ trợ từ xa của nhà cung cấp.

### 9.5. Quản lý chính xác và quyền của cá nhân

- Xác định nguồn dữ liệu có thẩm quyền.
- Cho phép sửa dữ liệu sai theo quy trình.
- Xử lý yêu cầu truy cập, xóa hoặc phản đối theo luật áp dụng.
- Xác minh danh tính người yêu cầu ở mức phù hợp.
- Ghi nhận thời hạn, kết quả và trường hợp không thể đáp ứng.
- Đồng bộ thay đổi với bên nhận hoặc hệ thống liên quan khi cần.

### 9.6. Giới hạn lưu giữ và xóa

- Xác định thời hạn theo mục đích và nghĩa vụ.
- Tự động hóa lịch xóa khi có thể.
- Xác định dữ liệu trong bản sao lưu và kho lưu trữ.
- Quản lý legal hold hoặc yêu cầu bảo toàn.
- Xác minh xóa trên hệ thống chính và các bản sao theo chính sách.
- Lưu bằng chứng xóa ở mức cần thiết, tránh giữ lại dữ liệu không cần.

## 10. Quản trị bên thứ ba và luồng dữ liệu

Nhà cung cấp có thể xử lý dữ liệu cho lưu trữ, phân tích, chăm sóc khách hàng, gửi thông báo, xác thực, hỗ trợ kỹ thuật hoặc vận hành hạ tầng. Mỗi bên tham gia làm tăng độ phức tạp và có thể tạo điểm mất kiểm soát.

### 10.1. Đánh giá trước khi sử dụng

Trước khi lựa chọn nhà cung cấp, cần xem:

- Dữ liệu nào sẽ được chia sẻ và vì sao.
- Vai trò và chỉ dẫn xử lý của các bên.
- Địa điểm xử lý và lưu trữ.
- Subprocessor và quyền thay đổi nhà thầu phụ.
- Biện pháp bảo mật và quyền truy cập.
- Cơ chế hỗ trợ quyền của cá nhân.
- Thông báo và hỗ trợ khi có sự cố.
- Thời hạn lưu, hoàn trả và xóa dữ liệu.
- Quyền kiểm tra, đánh giá và nhận bằng chứng.
- Khả năng chấm dứt và chuyển dữ liệu khi kết thúc dịch vụ.

### 10.2. Điều khoản và chỉ dẫn xử lý

Thỏa thuận cần làm rõ mục đích, phạm vi, loại dữ liệu, nhóm cá nhân, thời hạn, nghĩa vụ bảo mật, hỗ trợ quyền cá nhân, xử lý sự cố, subprocessor, kiểm toán và xóa/hoàn trả dữ liệu theo yêu cầu áp dụng.

Điều khoản chung như “nhà cung cấp tuân thủ mọi quy định” thường chưa đủ để quản lý một luồng xử lý cụ thể. Cần mô tả trách nhiệm và cách chứng minh.

### 10.3. Giám sát trong thời gian hợp tác

- Rà soát quyền truy cập của nhân sự nhà cung cấp.
- Kiểm tra thay đổi subprocessor và địa điểm.
- Đánh giá báo cáo bảo đảm và ngoại lệ.
- Theo dõi sự cố, khiếu nại và hành động khắc phục.
- Kiểm tra việc xóa hoặc hoàn trả dữ liệu khi kết thúc.
- Xác minh quyền truy cập đã bị thu hồi.

### 10.4. Chuyển dữ liệu xuyên biên giới

Khi dữ liệu được truy cập, lưu trữ hoặc chuyển đến khu vực pháp lý khác, cần xác định luật áp dụng, vai trò các bên, cơ chế chuyển dữ liệu, biện pháp bảo vệ và nghĩa vụ thông báo hoặc đánh giá. Không nên mặc định vị trí máy chủ là yếu tố duy nhất; quyền truy cập hỗ trợ từ xa và subprocessor cũng có thể tạo luồng dữ liệu.

## 11. Quản lý yêu cầu và quyền của cá nhân

Tùy luật áp dụng, cá nhân có thể có quyền truy cập, sửa, xóa, hạn chế, phản đối, chuyển dữ liệu hoặc rút lại sự đồng ý. Phạm vi, điều kiện và ngoại lệ không giống nhau ở mọi khu vực pháp lý.

### 11.1. Quy trình tiếp nhận

Một quy trình có thể gồm:

1. Nhận yêu cầu qua kênh được công bố.
2. Xác minh danh tính và thẩm quyền của người yêu cầu.
3. Xác định dữ liệu, hệ thống và đơn vị liên quan.
4. Kiểm tra phạm vi quyền và ngoại lệ pháp lý.
5. Giao nhiệm vụ cho data owner hoặc hệ thống.
6. Thu thập, sửa, xóa hoặc xử lý theo yêu cầu hợp lệ.
7. Kiểm tra bên nhận và bản sao liên quan khi cần.
8. Phản hồi trong thời hạn áp dụng.
9. Lưu bằng chứng và lý do nếu không thể đáp ứng toàn bộ.

### 11.2. Các điểm kiểm soát

- Có kênh tiếp nhận dễ tìm và dễ sử dụng.
- Có quy tắc xác minh danh tính phù hợp.
- Có khả năng tìm dữ liệu qua nhiều hệ thống.
- Có người chịu trách nhiệm và SLA.
- Có quy trình xử lý trường hợp phức tạp hoặc tranh chấp.
- Có kiểm tra việc cập nhật các bên nhận khi cần.
- Có lưu lịch sử yêu cầu và kết quả.

### 11.3. Tránh tạo thêm rủi ro khi xác minh

Việc xác minh danh tính không nên yêu cầu thu thập thêm dữ liệu quá mức. Cần dùng phương pháp phù hợp với độ nhạy cảm và nguy cơ giả mạo, đồng thời tránh gửi dữ liệu cá nhân đến sai người trong quá trình phản hồi.

## 12. Privacy incident và vi phạm dữ liệu cá nhân

Privacy incident là sự kiện có thể ảnh hưởng đến quyền riêng tư hoặc cách dữ liệu cá nhân được xử lý. Một số sự kiện có thể đồng thời là sự cố an toàn thông tin hoặc vi phạm dữ liệu cá nhân theo định nghĩa pháp lý áp dụng.

Ví dụ:

- Gửi nhầm bảng dữ liệu cho người nhận không phù hợp.
- Tài khoản bị chiếm đoạt và truy cập hồ sơ cá nhân.
- Thiết bị chứa dữ liệu bị mất.
- Dữ liệu bị công khai do cấu hình sai.
- Nhà cung cấp sử dụng dữ liệu ngoài chỉ dẫn.
- Xóa dữ liệu không đầy đủ sau khi kết thúc mục đích.
- Mô hình tự động sử dụng dữ liệu sai và gây ảnh hưởng đến cá nhân.

### 12.1. Quy trình xử lý

1. Tiếp nhận và ghi nhận sự kiện.
2. Bảo toàn bằng chứng và giới hạn truy cập tiếp tục.
3. Xác định dữ liệu, cá nhân, hệ thống và bên nhận liên quan.
4. Đánh giá khả năng nhận diện, phạm vi và tác động đến cá nhân.
5. Phối hợp privacy, security, legal, business và nhà cung cấp.
6. Xác định nghĩa vụ thông báo cho cá nhân hoặc cơ quan có thẩm quyền theo luật áp dụng.
7. Thực hiện biện pháp giảm thiểu và hỗ trợ cá nhân khi cần.
8. Điều tra nguyên nhân, khắc phục và kiểm tra lại.
9. Cập nhật risk register, finding và bài học.

### 12.2. Phân biệt sự kiện bảo mật và vi phạm dữ liệu

Không phải mọi cảnh báo bảo mật đều là vi phạm dữ liệu cá nhân. Ngược lại, việc xử lý dữ liệu sai mục đích có thể tạo privacy incident dù không có truy cập trái phép. Tổ chức cần đánh giá theo định nghĩa và nghĩa vụ pháp lý, không chỉ dựa vào phân loại của công cụ an ninh mạng.

### 12.3. Thời hạn thông báo

Thời hạn và điều kiện thông báo có thể khác nhau theo luật, loại dữ liệu, vai trò và mức độ sự cố. Cần có đầu mối pháp chế/privacy xác định nghĩa vụ và mốc thời gian áp dụng. Không nên dùng một thời hạn chung cho mọi sự kiện hoặc chờ kết thúc toàn bộ điều tra mới xem xét nghĩa vụ thông báo.

## 13. Quản trị dữ liệu trong phân tích và AI

Hoạt động phân tích, lập hồ sơ và sử dụng AI có thể tạo ra rủi ro quyền riêng tư mới do dữ liệu được kết hợp, suy luận hoặc sử dụng để đưa ra quyết định.

### 13.1. Đánh giá mục đích và dữ liệu đầu vào

- Dữ liệu có cần thiết cho chức năng không?
- Có thể dùng dữ liệu tổng hợp, giả lập hoặc ít chi tiết hơn không?
- Mục đích huấn luyện có tương thích với mục đích thu thập không?
- Dữ liệu có chứa thông tin nhạy cảm hoặc thuộc nhóm hạn chế không?
- Có dữ liệu từ bên thứ ba hoặc nguồn không rõ quyền sử dụng không?
- Có thể loại bỏ định danh trước khi phân tích không?

### 13.2. Đánh giá đầu ra và suy luận

- Mô hình có thể suy luận thông tin cá nhân nhạy cảm không?
- Kết quả có được dùng để xếp hạng hoặc quyết định về cá nhân không?
- Có nguy cơ thiên lệch hoặc phân biệt đối xử không?
- Cá nhân có thể biết hoặc yêu cầu xem xét quyết định không?
- Kết quả có thể được giải thích và sửa khi dữ liệu sai không?
- Có thể tái nhận diện từ đầu ra hoặc dữ liệu tổng hợp không?

### 13.3. Kiểm soát cần cân nhắc

- Phân tách môi trường huấn luyện và vận hành.
- Giới hạn dữ liệu đầu vào và thời gian lưu.
- Kiểm soát quyền truy cập và xuất dữ liệu.
- Kiểm tra dữ liệu và kết quả mô hình.
- Theo dõi hành vi suy luận và nguy cơ tái nhận diện.
- Ghi nhận mục đích, phiên bản mô hình và quyết định sử dụng.
- Cơ chế xem xét của con người khi phù hợp.
- Đánh giá lại khi thay đổi dữ liệu, mô hình hoặc mục đích.

## 14. Tích hợp privacy governance vào hệ thống quản trị

Quản trị quyền riêng tư cần được tích hợp với các quy trình GRC để không trở thành một bộ hồ sơ tách biệt.

### 14.1. Chính sách và tiêu chuẩn

Chính sách quyền riêng tư cần xác định nguyên tắc, phạm vi, vai trò, trách nhiệm, cơ chế phê duyệt, quản lý dữ liệu, yêu cầu bên thứ ba, xử lý sự cố và giám sát. Tiêu chuẩn hoặc quy trình có thể mô tả chi tiết cách lập danh mục, đánh giá tác động, đáp ứng quyền cá nhân và lưu bằng chứng.

### 14.2. Risk register

Privacy risk nên được ghi nhận với:

- Risk ID và mô tả kịch bản.
- Hoạt động xử lý và nhóm cá nhân.
- Loại dữ liệu và mục đích.
- Tác động đến cá nhân và tổ chức.
- Inherent risk và residual risk.
- Kiểm soát, owner và bằng chứng.
- Phương án xử lý, thời hạn và quyết định.
- Trigger và lịch đánh giá lại.

### 14.3. Control register

Kiểm soát quyền riêng tư cần có mục tiêu, phạm vi, tần suất, owner, người thực hiện, tiêu chí hiệu lực và evidence reference. Ví dụ: kiểm soát rà soát mục đích xử lý trước khi ra mắt tính năng mới cần có hồ sơ đánh giá, quyết định và bằng chứng xử lý điều kiện.

### 14.4. Third-party risk management

Đánh giá nhà cung cấp cần đưa vào dữ liệu cá nhân, vai trò xử lý, địa điểm, subprocessor, quyền truy cập, sự cố, hỗ trợ quyền cá nhân và kết thúc hợp đồng.

### 14.5. Change management và project governance

Thay đổi mục đích, trường dữ liệu, tích hợp, mô hình AI, nhà cung cấp hoặc địa điểm xử lý cần kích hoạt đánh giá lại privacy risk. Cần có cổng kiểm tra quyền riêng tư trong vòng đời dự án, từ ý tưởng đến triển khai và vận hành.

## 15. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Board / governing body | Giám sát định hướng và mức rủi ro quyền riêng tư trọng yếu |
| Executive management | Cung cấp nguồn lực, phê duyệt chính sách và quyết định theo thẩm quyền |
| Privacy officer / DPO nếu áp dụng | Tư vấn, giám sát nghĩa vụ và hỗ trợ đánh giá theo vai trò được giao |
| Business / process owner | Xác định mục đích, quy trình và nhu cầu xử lý dữ liệu |
| Data owner | Quản lý dữ liệu, chất lượng, quyền truy cập và thời hạn |
| Product owner | Đưa yêu cầu quyền riêng tư vào thiết kế và thay đổi sản phẩm |
| CISO / security team | Bảo vệ dữ liệu, giám sát, xử lý sự cố và cung cấp bằng chứng bảo mật |
| Legal / compliance | Xác định nghĩa vụ pháp lý, hợp đồng và yêu cầu thông báo |
| GRC / risk management | Duy trì phương pháp, risk register, theo dõi hành động và báo cáo |
| Procurement / vendor manager | Đánh giá và giám sát nhà cung cấp, điều khoản và subprocessor |
| IT / engineering | Triển khai kiểm soát kỹ thuật, logging, retention và deletion |
| HR | Quản lý dữ liệu nhân sự và quyền truy cập theo vòng đời lao động |
| Internal audit | Đánh giá độc lập về quản trị, kiểm soát và bằng chứng |

Một tổ chức có thể không có chức danh privacy officer hoặc DPO riêng. Khi đó, cần chỉ định rõ người hoặc chức năng chịu trách nhiệm và bảo đảm năng lực, tính độc lập phù hợp với nghĩa vụ áp dụng.

### 15.1. Phân tách trách nhiệm

Người đề xuất mục đích xử lý không nên tự phê duyệt mọi rủi ro liên quan nếu vượt thẩm quyền. Người vận hành hệ thống không tự quyết định nghĩa vụ pháp lý. Người đánh giá độc lập không nên chịu trách nhiệm vận hành kiểm soát mà họ sẽ đánh giá. Ma trận trách nhiệm cần nêu rõ ai đề xuất, ai tư vấn, ai phê duyệt, ai thực hiện và ai giám sát.

## 16. Đo lường và giám sát privacy governance

Chỉ số giúp theo dõi mức độ bao phủ và chất lượng quản trị, nhưng cần tránh biến số lượng thành mục tiêu thay thế cho kết quả bảo vệ cá nhân.

| Chỉ số | Ý nghĩa | Câu hỏi quản trị |
| --- | --- | --- |
| Processing inventory coverage | Tỷ lệ hoạt động xử lý đã được ghi nhận | Có hoạt động nào chưa được đưa vào danh mục? |
| PIA/DPIA completion | Tỷ lệ dự án thuộc phạm vi đã hoàn tất đánh giá | Đánh giá có được thực hiện trước khi triển khai không? |
| High residual privacy risks | Số rủi ro quyền riêng tư còn ở mức cao | Rủi ro nào cần quyết định hoặc nguồn lực? |
| Data retention exceptions | Số trường hợp lưu quá hạn hoặc chưa có thời hạn | Dữ liệu nào cần xử lý? |
| Data subject request timeliness | Tỷ lệ yêu cầu được xử lý đúng hạn áp dụng | Quy trình có đáp ứng được cá nhân không? |
| Privacy incident trend | Xu hướng sự kiện và vi phạm quyền riêng tư | Nguyên nhân nào lặp lại? |
| Third-party assessment coverage | Tỷ lệ nhà cung cấp xử lý dữ liệu được đánh giá | Có bên nào chưa được giám sát? |
| Deletion verification rate | Tỷ lệ yêu cầu xóa có bằng chứng xác minh | Dữ liệu và bản sao có được xử lý không? |
| Privacy training completion | Mức hoàn thành đào tạo theo nhóm vai trò | Nhóm có rủi ro cao đã được đào tạo chưa? |
| Open remediation actions | Số hành động quyền riêng tư đang mở/quá hạn | Chủ sở hữu nào cần hỗ trợ hoặc chuyển cấp? |

Mỗi chỉ số cần định nghĩa, mẫu số, nguồn dữ liệu, kỳ báo cáo, owner và ngưỡng hành động. Ví dụ, tỷ lệ PIA/DPIA hoàn tất cần xác định rõ tập dự án thuộc phạm vi đánh giá; không nên chia cho tổng số dự án nếu nhiều dự án không xử lý dữ liệu cá nhân.

### 16.1. Theo dõi thay đổi

Đánh giá lại khi:

- Có mục đích xử lý mới.
- Thu thập thêm loại dữ liệu hoặc nhóm cá nhân mới.
- Tăng quy mô hoặc thời gian lưu.
- Dùng dữ liệu cho AI, profiling hoặc quyết định tự động.
- Thêm nhà cung cấp hoặc subprocessor.
- Thay đổi địa điểm lưu trữ hoặc quyền truy cập từ xa.
- Xảy ra sự cố, khiếu nại hoặc yêu cầu từ cơ quan có thẩm quyền.
- Thay đổi pháp lý hoặc chính sách.

## 17. Bằng chứng phục vụ quản trị và kiểm toán

Tổ chức cần lưu bằng chứng cho thấy quyền riêng tư được xem xét, quyết định và giám sát trong thực tế.

Các hồ sơ có thể gồm:

- Danh mục hoạt động xử lý và bản đồ luồng dữ liệu.
- Mục đích, cơ sở xử lý và thông báo cho cá nhân.
- Chính sách, tiêu chuẩn và quy trình quyền riêng tư.
- PIA/DPIA, sàng lọc và phê duyệt.
- Risk register, control register và quyết định residual risk.
- Hồ sơ tối thiểu hóa dữ liệu và thiết kế privacy by default.
- Thỏa thuận xử lý dữ liệu và đánh giá nhà cung cấp.
- Hồ sơ yêu cầu của cá nhân và kết quả phản hồi.
- Nhật ký truy cập, thay đổi và chia sẻ dữ liệu.
- Lịch lưu giữ, bằng chứng xóa và kiểm tra bản sao.
- Hồ sơ sự cố, đánh giá tác động và thông báo khi áp dụng.
- Kết quả đào tạo, kiểm tra và hành động khắc phục.
- Báo cáo chỉ số, rà soát quản lý và kiểm toán.

### 17.1. Thuộc tính của bằng chứng

Bằng chứng cần:

- Liên quan trực tiếp đến mục tiêu và kịch bản.
- Có nguồn, thời điểm và phạm vi rõ ràng.
- Đầy đủ và chính xác.
- Có thể xác thực và truy xuất.
- Được bảo vệ khỏi sửa đổi hoặc truy cập trái phép.
- Phản ánh đúng kỳ đánh giá.
- Có owner và lịch sử thay đổi khi cần.

### 17.2. Bảo vệ chính bằng chứng quyền riêng tư

Bằng chứng quyền riêng tư thường chứa dữ liệu cá nhân. Khi lưu hồ sơ đánh giá hoặc kiểm toán, cần giảm dữ liệu định danh không cần thiết, dùng mã tham chiếu, giới hạn quyền truy cập và chỉ giữ nội dung cần chứng minh. Không nên tạo thêm bản sao dữ liệu nhạy cảm chỉ để làm hồ sơ nếu có thể dùng báo cáo đã giảm định danh hoặc bằng chứng hệ thống.

## 18. Tình huống thực tế: đánh giá privacy risk cho nền tảng chăm sóc khách hàng

Một doanh nghiệp muốn triển khai nền tảng chăm sóc khách hàng mới. Nền tảng tiếp nhận thông tin liên hệ, lịch sử giao dịch, nội dung trao đổi và tệp đính kèm. Nhà cung cấp lưu trữ dữ liệu và cung cấp dịch vụ hỗ trợ kỹ thuật. Nhóm sản phẩm đề xuất dùng nội dung trao đổi để phân tích chất lượng và huấn luyện mô hình phân loại yêu cầu.

### 18.1. Xác định mục đích và phạm vi

Nhóm dự án tách các mục đích:

1. Tiếp nhận và xử lý yêu cầu hỗ trợ.
2. Đo thời gian phản hồi và chất lượng dịch vụ.
3. Phát hiện gian lận hoặc lạm dụng nền tảng.
4. Phân tích nội dung để huấn luyện hoặc cải thiện mô hình.

Mỗi mục đích cần được đánh giá riêng về tính cần thiết, cơ sở xử lý, thông tin cung cấp cho cá nhân và dữ liệu cần sử dụng. Không tự động gộp mục đích huấn luyện vào mục đích hỗ trợ khách hàng.

### 18.2. Lập bản đồ dữ liệu

Nhóm xác định dữ liệu liên hệ, mã khách hàng, nội dung trao đổi, tệp đính kèm, nhật ký truy cập, bản ghi phân tích và dữ liệu gửi cho nhà cung cấp. Bản đồ cho thấy nhân viên hỗ trợ, quản trị viên nhà cung cấp và nhóm phân tích có các mức truy cập khác nhau.

### 18.3. Nhận diện kịch bản

- Nhân viên có thể xem nội dung trao đổi ngoài nhiệm vụ.
- Tệp đính kèm có thể chứa dữ liệu nhạy cảm không cần thiết.
- Nhà cung cấp hỗ trợ từ xa có thể truy cập dữ liệu thật.
- Dữ liệu được dùng để huấn luyện mô hình ngoài mục đích ban đầu.
- Dữ liệu trong log hoặc bản sao lưu không được xóa cùng dữ liệu chính.
- Kết quả phân loại tự động có thể xử lý sai yêu cầu của khách hàng.

### 18.4. Đánh giá tác động

Tác động có thể gồm tiết lộ thông tin riêng tư, mất quyền kiểm soát dữ liệu, phân loại sai hoặc sử dụng thông tin ngoài kỳ vọng. Nhóm đánh giá loại dữ liệu, số cá nhân, khả năng nhận diện, bên nhận và khả năng đảo ngược.

### 18.5. Lựa chọn biện pháp

- Chỉ thu thập trường dữ liệu cần cho xử lý hỗ trợ.
- Cảnh báo người dùng không gửi dữ liệu không cần thiết qua tệp đính kèm.
- Phân quyền theo nhóm ticket và nhiệm vụ.
- Giới hạn truy cập hỗ trợ từ xa, ghi nhật ký và rà soát phiên.
- Xác định mục đích huấn luyện riêng, đánh giá cơ sở xử lý và giảm định danh khi phù hợp.
- Quy định thời hạn lưu cho nội dung trao đổi, log và bản sao.
- Đưa yêu cầu xóa/hoàn trả và subprocessor vào thỏa thuận nhà cung cấp.
- Kiểm tra kết quả mô hình và có cơ chế xem xét khi phân loại sai.

### 18.6. Phê duyệt và theo dõi

Privacy owner phối hợp với sản phẩm, pháp chế, an toàn thông tin và nhà cung cấp để hoàn tất đánh giá. Các điều kiện chưa đáp ứng được ghi thành hành động có owner và hạn. Chỉ đưa chức năng vào hoạt động khi các điều kiện bắt buộc đã được xử lý hoặc quyết định đúng thẩm quyền đã được ghi nhận.

### 18.7. Bằng chứng

- Danh mục dữ liệu và sơ đồ luồng.
- Mô tả mục đích và thông báo.
- Kết quả sàng lọc/PIA/DPIA khi áp dụng.
- Ma trận quyền và báo cáo rà soát.
- Thỏa thuận xử lý dữ liệu.
- Cấu hình retention và kết quả kiểm tra xóa.
- Nhật ký truy cập nhà cung cấp.
- Kết quả kiểm thử mô hình và hồ sơ xử lý sai lệch.
- Quyết định phê duyệt và risk register.

Tình huống cho thấy privacy risk phát sinh từ nhiều quyết định khác nhau trong cùng một sản phẩm. Tách mục đích, luồng dữ liệu và trách nhiệm giúp tổ chức lựa chọn kiểm soát phù hợp cho từng hoạt động.

## 19. Những sai lầm thường gặp

- **Chỉ xem quyền riêng tư là vấn đề pháp lý.** Rủi ro thiết kế và vận hành không được xử lý từ sớm.
- **Chỉ đánh giá bảo mật kỹ thuật.** Hệ thống có thể an toàn nhưng vẫn thu thập hoặc sử dụng dữ liệu không phù hợp.
- **Mục đích quá rộng.** Không thể xác định dữ liệu nào thực sự cần thiết.
- **Thu thập để dành.** Dữ liệu không có nhu cầu rõ ràng làm tăng mức phơi nhiễm.
- **Coi pseudonymization là anonymization.** Khả năng tái nhận diện không được đánh giá.
- **Bỏ qua dữ liệu dẫn xuất.** Hồ sơ suy luận và kết quả mô hình không được đưa vào phạm vi.
- **Không lập bản đồ luồng.** Log, bản sao, môi trường thử nghiệm và nhà thầu phụ bị bỏ sót.
- **Dùng một lần đồng ý cho mọi mục đích.** Cơ sở xử lý và tính tương thích không được xem xét.
- **Không quản lý thời hạn lưu.** Dữ liệu tồn tại lâu hơn mục đích.
- **Tin rằng nhà cung cấp chịu toàn bộ trách nhiệm.** Vai trò và nghĩa vụ của tổ chức không được xác định.
- **Đánh giá sau khi triển khai.** Thiết kế khó thay đổi và chi phí khắc phục tăng.
- **Chỉ đo số lượng PIA/DPIA.** Chất lượng đánh giá và hiệu quả giảm rủi ro không được đo.
- **Không đánh giá tác động đến cá nhân.** Phân tích chỉ tập trung vào tổn thất và danh tiếng của tổ chức.
- **Không cập nhật sau thay đổi.** Rủi ro mới không được đánh giá.
- **Lưu quá nhiều bằng chứng có dữ liệu thật.** Hồ sơ kiểm toán trở thành một nguồn rủi ro quyền riêng tư mới.

## 20. Tự kiểm tra privacy governance

Khi đánh giá một hoạt động xử lý dữ liệu, hãy tự hỏi:

1. Mục đích xử lý có cụ thể, hợp lệ và được phê duyệt không?
2. Nhóm cá nhân và loại dữ liệu có được xác định đầy đủ không?
3. Có dữ liệu suy luận, dữ liệu dẫn xuất hoặc khả năng liên kết nguồn khác không?
4. Luồng dữ liệu, hệ thống, bên nhận và subprocessor có được lập bản đồ không?
5. Cơ sở xử lý, thông báo và điều kiện áp dụng đã được xem xét chưa?
6. Dữ liệu có được tối thiểu hóa theo mục đích không?
7. Tác động đến cá nhân đã được phân tích, kể cả tác động khó đảo ngược chưa?
8. Có cần PIA hoặc DPIA theo luật và chính sách áp dụng không?
9. Kiểm soát truy cập, bảo mật, chính xác và thời hạn lưu có phù hợp không?
10. Có quy trình đáp ứng yêu cầu của cá nhân và xử lý sự cố không?
11. Nhà cung cấp có chỉ dẫn, hợp đồng và cơ chế giám sát phù hợp không?
12. Residual privacy risk có được so sánh với khẩu vị và phê duyệt đúng thẩm quyền không?
13. Có trigger đánh giá lại khi mục đích, dữ liệu, công nghệ hoặc nhà cung cấp thay đổi không?
14. Bằng chứng có thể truy xuất và được bảo vệ khỏi truy cập không phù hợp không?
15. Các chỉ số có phản ánh kết quả bảo vệ cá nhân thay vì chỉ số lượng hồ sơ không?

Nếu câu trả lời chưa rõ, cần ghi nhận khoảng trống, xác định người chịu trách nhiệm và hoàn tất đánh giá trước khi tiếp tục hoạt động có rủi ro đáng kể.

## Kết luận

Privacy risk là khả năng hoạt động xử lý dữ liệu gây ảnh hưởng bất lợi đến quyền, lợi ích, sự an toàn hoặc khả năng kiểm soát thông tin của cá nhân. Rủi ro có thể xuất hiện khi thu thập quá mức, sử dụng sai mục đích, thiếu minh bạch, suy luận không phù hợp, chia sẻ không kiểm soát, lưu giữ quá lâu hoặc không xử lý đúng yêu cầu của cá nhân. Vì vậy, đánh giá cần xem toàn bộ vòng đời dữ liệu và đặt tác động đến cá nhân ở trung tâm.

Quản trị privacy risk bắt đầu bằng việc xác định mục đích, dữ liệu, nhóm cá nhân, luồng xử lý và vai trò các bên; tiếp theo là nhận diện kịch bản, đánh giá khả năng và mức độ tác động, xem xét kiểm soát và xác định residual risk. PIA/DPIA, privacy by design, tối thiểu hóa dữ liệu, quản lý nhà cung cấp, xử lý quyền cá nhân và ứng phó sự cố là những thành phần có thể hỗ trợ giảm rủi ro theo bối cảnh. Khi trách nhiệm, quyết định và bằng chứng được liên kết với risk register và control register, tổ chức có thể giải trình cách dữ liệu được sử dụng, theo dõi thay đổi và cải thiện khả năng bảo vệ cá nhân.
