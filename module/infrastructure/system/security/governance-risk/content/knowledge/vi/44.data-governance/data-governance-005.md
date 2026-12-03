# Data lifecycle

Dữ liệu được tạo ra, tiếp nhận, sử dụng, chia sẻ, lưu trữ, lưu giữ và cuối cùng được xóa hoặc hủy. Trong mỗi giai đoạn, dữ liệu có thể thay đổi về giá trị, mức độ nhạy cảm, người được phép truy cập và nghĩa vụ phải đáp ứng. Một bản ghi khách hàng có thể bắt đầu từ biểu mẫu đăng ký, được xác minh trong hệ thống nghiệp vụ, chuyển sang kho phân tích, đưa vào bản sao lưu, lưu trữ theo thời hạn và được xóa khi không còn mục đích hoặc căn cứ lưu giữ.

**Data lifecycle (vòng đời dữ liệu)** là toàn bộ các giai đoạn mà dữ liệu trải qua từ khi được tạo hoặc thu thập đến khi được hủy, bao gồm các hoạt động quản trị, bảo vệ và kiểm soát trong suốt quá trình đó. Data lifecycle giúp tổ chức xác định dữ liệu được tạo vì mục đích gì, ai chịu trách nhiệm, dữ liệu đi qua đâu, được bảo vệ và sử dụng thế nào, cần lưu bao lâu và khi nào phải xóa.

Trong module SECURITY_GOVERNANCE_RISK, quản trị vòng đời dữ liệu kết nối phân loại tài sản, đánh giá rủi ro, quyền truy cập, bảo vệ dữ liệu, nghĩa vụ tuân thủ, quản lý nhà cung cấp và bằng chứng kiểm toán. Dữ liệu cần được quản trị từ đầu đến cuối để bảo đảm tính bảo mật, toàn vẹn, sẵn sàng, chất lượng và khả năng giải trình.

## 1. Data lifecycle là gì?

Data lifecycle mô tả hành trình của dữ liệu qua các giai đoạn và các quyết định quản trị tương ứng. Một mô hình phổ biến gồm:

1. **Tạo hoặc thu thập:** dữ liệu được tạo bởi hệ thống, người dùng, thiết bị hoặc tiếp nhận từ nguồn bên ngoài.
2. **Tiếp nhận và chuẩn hóa:** dữ liệu được kiểm tra, xác thực, gắn metadata và đưa vào hệ thống quản lý.
3. **Phân loại và quản trị:** xác định chủ sở hữu, mục đích, độ nhạy cảm, chất lượng và yêu cầu áp dụng.
4. **Sử dụng và xử lý:** dữ liệu được truy cập, cập nhật, phân tích hoặc dùng để cung cấp dịch vụ.
5. **Chia sẻ và truyền:** dữ liệu được trao đổi giữa hệ thống, đơn vị, khách hàng hoặc nhà cung cấp.
6. **Lưu trữ và bảo vệ:** dữ liệu được lưu ở môi trường phù hợp với quyền truy cập, mã hóa, sao lưu và giám sát.
7. **Lưu giữ và lưu trữ dài hạn:** dữ liệu được giữ trong thời gian cần thiết cho hoạt động, pháp lý, hợp đồng hoặc mục đích lưu trữ.
8. **Xóa hoặc hủy:** dữ liệu được loại bỏ an toàn khi hết mục đích và không còn nghĩa vụ phải giữ.

Các giai đoạn này không phải lúc nào cũng diễn ra theo một đường thẳng. Dữ liệu có thể được sao chép, kết hợp, chuyển đổi, khôi phục hoặc tái sử dụng. Một bản ghi có thể đồng thời tồn tại trong hệ thống giao dịch, kho dữ liệu, bản sao lưu và kho lưu trữ. Vì vậy, quản trị vòng đời cần theo dõi cả bản chính, bản sao, luồng dữ liệu và các bên xử lý liên quan.

## 2. Vì sao phải quản trị vòng đời dữ liệu?

Khi dữ liệu được quản lý riêng lẻ theo từng hệ thống, tổ chức dễ mất dấu nguồn gốc, bản sao, mục đích sử dụng và trách nhiệm. Dữ liệu có thể bị giữ quá lâu, xóa quá sớm, chia sẻ sai đối tượng hoặc tiếp tục được dùng sau khi mục đích ban đầu kết thúc.

Quản trị data lifecycle giúp:

- **Bảo vệ dữ liệu:** áp dụng kiểm soát phù hợp với độ nhạy cảm trong từng giai đoạn.
- **Giảm rủi ro truy cập và rò rỉ:** xác định ai được truy cập, sử dụng, xuất hoặc chia sẻ dữ liệu.
- **Duy trì chất lượng và toàn vẹn:** kiểm tra dữ liệu đầu vào, thay đổi, đối soát và nguồn gốc.
- **Đáp ứng nghĩa vụ:** thực hiện yêu cầu về mục đích, lưu giữ, quyền truy cập, chuyển giao, thông báo và xóa dữ liệu khi áp dụng.
- **Hạn chế lưu giữ không cần thiết:** giảm dữ liệu dư thừa, chi phí lưu trữ và phạm vi ảnh hưởng khi xảy ra sự cố.
- **Hỗ trợ phục hồi:** xác định bản sao lưu, thời hạn, thứ tự khôi phục và tính nhất quán dữ liệu.
- **Tăng khả năng truy xuất:** biết dữ liệu đến từ đâu, đã đi qua hệ thống nào và được ai xử lý.
- **Làm rõ trách nhiệm:** gắn chủ sở hữu dữ liệu, steward, custodian và người sử dụng với từng hoạt động.
- **Hỗ trợ kiểm toán và quyết định:** cung cấp bằng chứng về việc dữ liệu được quản trị theo chính sách.

Quản trị vòng đời không chỉ là quản lý nơi lưu trữ. Tổ chức cần kiểm soát mục đích tạo dữ liệu, cách sử dụng, việc chia sẻ, thời hạn lưu giữ và cách kết thúc vòng đời.

## 3. Các nguyên tắc quản trị vòng đời dữ liệu

Một chương trình data lifecycle nên dựa trên các nguyên tắc nhất quán:

### 3.1. Mục đích rõ ràng và giới hạn sử dụng

Mỗi nhóm dữ liệu cần có mục đích thu thập và sử dụng được xác định. Việc sử dụng cho mục đích mới cần được đánh giá về tính phù hợp, quyền truy cập, chất lượng, quyền riêng tư và nghĩa vụ liên quan.

### 3.2. Thu thập tối thiểu

Chỉ thu thập dữ liệu cần thiết cho mục đích đã xác định. Thu thập dư thừa làm tăng chi phí, rủi ro lộ lọt và nghĩa vụ quản lý trong suốt thời gian lưu giữ.

### 3.3. Phân loại theo mức độ nhạy cảm

Dữ liệu cần được phân loại để quyết định yêu cầu bảo vệ, truy cập, chia sẻ, mã hóa, lưu giữ và hủy. Phân loại cần xét nội dung, mục đích, chủ thể liên quan và hậu quả nếu bị lộ hoặc sai lệch.

### 3.4. Trách nhiệm xuyên suốt

Mỗi tập dữ liệu quan trọng cần có chủ sở hữu và người quản lý dữ liệu. Trách nhiệm phải được duy trì khi dữ liệu chuyển giữa đơn vị, hệ thống hoặc nhà cung cấp.

### 3.5. Bảo vệ theo rủi ro

Kiểm soát cần phù hợp với mức độ trọng yếu, độ nhạy cảm, luồng xử lý và mối đe dọa. Dữ liệu công khai, dữ liệu nội bộ, dữ liệu nhạy cảm và dữ liệu mật không cần cùng một mức bảo vệ.

### 3.6. Lưu giữ có thời hạn

Dữ liệu chỉ được giữ trong thời gian cần thiết cho mục đích, nghĩa vụ hoặc căn cứ lưu giữ hợp lệ. Thời hạn cần được xác định theo nhóm dữ liệu và sự kiện bắt đầu tính thời hạn.

### 3.7. Có thể truy xuất và chứng minh

Tổ chức cần duy trì metadata, lineage, nhật ký và bằng chứng để giải thích dữ liệu được tạo, thay đổi, truy cập, chia sẻ và hủy như thế nào.

## 4. Phân biệt data lifecycle với data governance và data management

Ba khái niệm có liên quan nhưng có phạm vi khác nhau.

| Khái niệm | Trọng tâm | Câu hỏi chính |
|---|---|---|
| Data lifecycle | Các giai đoạn dữ liệu trải qua từ tạo đến hủy | Dữ liệu đang ở giai đoạn nào và cần kiểm soát gì? |
| Data governance | Quyền quyết định, chính sách, tiêu chuẩn, vai trò và giám sát dữ liệu | Ai đặt quy tắc, ai chịu trách nhiệm và ai giám sát? |
| Data management | Hoạt động và công nghệ để thu thập, lưu trữ, tích hợp, bảo vệ và sử dụng dữ liệu | Dữ liệu được vận hành và xử lý bằng cách nào? |
| Data quality management | Đảm bảo dữ liệu phù hợp mục đích sử dụng | Dữ liệu có chính xác, đầy đủ, nhất quán và kịp thời không? |
| Records management | Quản lý hồ sơ có giá trị nghiệp vụ/pháp lý theo thời hạn và quy tắc lưu giữ | Hồ sơ nào phải giữ, bao lâu và hủy theo cách nào? |

Data governance đặt ra quy tắc và trách nhiệm; data management triển khai hoạt động và công nghệ; data lifecycle cung cấp góc nhìn xuyên suốt để xác định quy tắc và kiểm soát cần áp dụng ở từng giai đoạn. Records management là một phần quan trọng khi dữ liệu trở thành hồ sơ cần được lưu giữ, bảo toàn hoặc hủy theo yêu cầu.

## 5. Nhận diện dữ liệu và xây dựng danh mục

Không thể quản trị vòng đời nếu tổ chức không biết mình đang có những loại dữ liệu nào, ở đâu và ai chịu trách nhiệm. Bước đầu tiên là nhận diện tập dữ liệu, nguồn, hệ thống, bản sao và luồng xử lý.

### 5.1. Đơn vị quản lý dữ liệu

Tổ chức có thể quản lý dữ liệu theo các cấp:

- **Data element:** trường dữ liệu đơn lẻ, như mã khách hàng hoặc ngày sinh.
- **Data record:** bản ghi liên quan đến một đối tượng hoặc giao dịch.
- **Dataset:** tập hợp dữ liệu có cấu trúc hoặc mục đích chung.
- **Database/data store:** hệ thống hoặc kho lưu trữ dữ liệu.
- **Data domain:** lĩnh vực nghiệp vụ như khách hàng, nhân sự, tài chính hoặc sản phẩm.
- **Data product:** tập dữ liệu được quản lý và cung cấp cho người dùng hoặc hệ thống khác.

Việc chọn cấp độ phụ thuộc mục tiêu quản trị. Danh mục cần đủ chi tiết để phân loại, gán chủ sở hữu và xác định kiểm soát, nhưng không nhất thiết liệt kê từng bản ghi riêng lẻ.

### 5.2. Nguồn nhận diện

Nguồn thông tin có thể gồm danh mục hệ thống, CMDB, data catalog, sơ đồ kiến trúc, data flow map, hợp đồng, danh sách nhà cung cấp, quy trình nghiệp vụ, kho dữ liệu, nền tảng phân tích và kết quả quét dữ liệu.

Nên kết hợp xác nhận từ đơn vị nghiệp vụ với phát hiện kỹ thuật. Danh sách do một phòng ban cung cấp có thể bỏ sót bản sao, file chia sẻ, ứng dụng SaaS hoặc dữ liệu được xuất ra thiết bị đầu cuối.

### 5.3. Trường thông tin trong Data Inventory

| Trường | Mô tả |
|---|---|
| Data ID | Mã định danh tập dữ liệu |
| Tên và mô tả | Tên, nội dung và mục đích chính |
| Data domain | Lĩnh vực nghiệp vụ |
| Data owner | Chủ sở hữu chịu trách nhiệm |
| Data steward | Người quản lý định nghĩa, chất lượng và metadata |
| System/custodian | Hệ thống hoặc đơn vị lưu trữ/vận hành |
| Data source | Nguồn tạo hoặc tiếp nhận |
| Classification | Mức phân loại và độ nhạy cảm |
| Data subjects | Nhóm cá nhân hoặc tổ chức có dữ liệu liên quan |
| Purpose/legal basis | Mục đích và căn cứ xử lý nếu áp dụng |
| Location/flow | Nơi lưu, xử lý, sao lưu và nơi có thể truy cập |
| Retention | Thời hạn lưu giữ và sự kiện bắt đầu tính hạn |
| Sharing/recipient | Đơn vị, hệ thống hoặc nhà cung cấp nhận dữ liệu |
| Lifecycle status | Trạng thái hoạt động, lưu trữ, hạn chế hoặc chờ hủy |
| Last reviewed | Ngày và người xác minh gần nhất |

## 6. Phân loại dữ liệu và yêu cầu bảo vệ

Phân loại dữ liệu là cơ sở để áp dụng kiểm soát xuyên suốt vòng đời. Tổ chức cần định nghĩa các mức phân loại, tiêu chí và yêu cầu xử lý tương ứng.

Một mô hình minh họa:

| Mức phân loại | Đặc điểm | Ví dụ | Kiểm soát điển hình |
|---|---|---|---|
| Công khai | Được phép công bố rộng rãi | Nội dung website đã duyệt | Kiểm soát tính chính xác, phê duyệt công bố |
| Nội bộ | Dành cho hoạt động nội bộ, không công khai | Quy trình, tài liệu vận hành thông thường | Xác thực người dùng, chia sẻ trong tổ chức |
| Nhạy cảm | Lộ lọt có thể gây thiệt hại đáng kể hoặc ảnh hưởng quyền cá nhân | Dữ liệu khách hàng, thông tin nhân sự, hồ sơ giao dịch | Quyền tối thiểu, mã hóa, logging, hạn chế xuất/chia sẻ |
| Mật/trọng yếu | Lộ lọt hoặc sai lệch có thể gây tác động nghiêm trọng | Bí mật kinh doanh, khóa mật mã, dữ liệu chiến lược | Kiểm soát truy cập chặt, phân tách nhiệm vụ, giám sát tăng cường, bảo vệ bản sao |

Tên mức phân loại có thể khác giữa các tổ chức. Điều quan trọng là tiêu chí và yêu cầu xử lý phải rõ. Dữ liệu có thể được phân loại lại khi nội dung, mục đích, mức độ nhạy cảm hoặc bối cảnh thay đổi.

### 6.1. Phân loại theo nội dung và ngữ cảnh

Không nên chỉ dựa vào tên tệp hoặc hệ thống. Một bảng tính có thể chứa dữ liệu công khai ở một sheet và dữ liệu cá nhân ở sheet khác. Một log vận hành có thể chứa định danh người dùng hoặc token. Việc phân loại cần xét cả nội dung, metadata, khả năng liên kết với nguồn khác và hậu quả khi tiết lộ.

### 6.2. Xử lý dữ liệu cá nhân và dữ liệu nhạy cảm

Khi dữ liệu liên quan đến cá nhân, cần xác định vai trò xử lý, mục đích, phạm vi, quyền truy cập, thời hạn lưu giữ, yêu cầu thông báo và các nghĩa vụ theo quy định áp dụng. Việc mã hóa hoặc giả danh dữ liệu không tự động loại bỏ mọi nghĩa vụ; cần xác định liệu dữ liệu còn có thể liên kết hoặc tái nhận diện hay không.

## 7. Tạo và thu thập dữ liệu

Giai đoạn tạo/thu thập đặt nền tảng cho chất lượng, quyền riêng tư và tính hợp lệ của các giai đoạn sau. Sai sót ở đầu vào có thể lan sang nhiều hệ thống nếu không được phát hiện.

Các hoạt động cần quản lý:

- Xác định mục đích và trường dữ liệu cần thu thập.
- Xác định nguồn, quyền tạo dữ liệu và trách nhiệm xác nhận.
- Kiểm tra căn cứ thu thập và thông tin cần cung cấp cho chủ thể dữ liệu khi áp dụng.
- Kiểm tra định dạng, miền giá trị, trường bắt buộc và tính hợp lệ.
- Gắn mã định danh, metadata, thời điểm và nguồn.
- Phát hiện dữ liệu trùng, thiếu hoặc không nhất quán.
- Kiểm soát dữ liệu nhập từ thiết bị, API, nhà cung cấp hoặc file thủ công.
- Ngăn thu thập vượt mục đích hoặc vượt phạm vi được phép.

Ví dụ, khi tiếp nhận hồ sơ khách hàng qua API, hệ thống cần xác thực nguồn gửi, kiểm tra schema, xác minh định dạng và giới hạn kích thước, phát hiện bản ghi trùng, ghi log tiếp nhận và đưa dữ liệu không hợp lệ vào vùng cách ly để xử lý. Không nên đưa trực tiếp dữ liệu chưa kiểm tra vào hệ thống nghiệp vụ trọng yếu.

### 7.1. Kiểm soát nguồn dữ liệu

Với dữ liệu bên ngoài, cần xác định nhà cung cấp, quyền sử dụng, độ tin cậy, tần suất cập nhật, chất lượng và điều kiện hợp đồng. Dữ liệu tải từ nguồn công khai cũng có thể có điều kiện bản quyền, giới hạn sử dụng hoặc rủi ro chứa nội dung độc hại.

## 8. Tiếp nhận, chuẩn hóa và tích hợp

Sau khi tạo hoặc thu thập, dữ liệu thường được chuyển vào nền tảng lưu trữ hoặc xử lý. Giai đoạn này cần bảo đảm dữ liệu được kiểm tra, gắn metadata và đưa vào đúng vùng.

Các kiểm soát có thể gồm:

- Xác thực hệ thống nguồn và kênh truyền.
- Kiểm tra schema, kiểu dữ liệu, mã hóa ký tự và định dạng ngày giờ.
- Kiểm tra trường bắt buộc, giá trị hợp lệ và quy tắc nghiệp vụ.
- Chuẩn hóa mã tham chiếu, đơn vị đo, định dạng và quy ước đặt tên.
- Phát hiện bản ghi trùng hoặc xung đột định danh.
- Ghi nhận lineage từ nguồn đến hệ thống đích.
- Kiểm soát tài khoản dịch vụ, secret và quyền ghi dữ liệu.
- Ghi log số lượng bản ghi nhận, lỗi, loại bỏ và xử lý lại.

Khi tích hợp dữ liệu từ nhiều nguồn, cần xác định nguồn dữ liệu chuẩn cho từng trường hoặc domain. Nếu có xung đột, quy tắc ưu tiên và quy trình giải quyết phải được tài liệu hóa.

## 9. Sử dụng và xử lý dữ liệu

Ở giai đoạn sử dụng, dữ liệu có thể được xem, sửa, phân tích, kết hợp, xuất hoặc dùng để ra quyết định. Tổ chức cần bảo đảm việc sử dụng phù hợp mục đích, vai trò và mức phân loại.

Các kiểm soát quan trọng:

### 9.1. Kiểm soát truy cập

Áp dụng quyền tối thiểu, kiểm soát theo vai trò hoặc thuộc tính, xác thực mạnh và rà soát quyền định kỳ. Quyền truy cập cần được thu hồi khi nhân sự đổi vai trò hoặc kết thúc quan hệ lao động. Truy cập đặc quyền cần được giám sát và ghi nhận.

### 9.2. Kiểm soát mục đích

Người dùng chỉ được sử dụng dữ liệu cho mục đích được phép. Nếu muốn tái sử dụng dữ liệu cho phân tích, huấn luyện mô hình, tiếp thị hoặc chia sẻ với bên khác, cần đánh giá mục đích, căn cứ, thông báo, quyền và nghĩa vụ áp dụng.

### 9.3. Kiểm soát thay đổi

Thay đổi dữ liệu trọng yếu cần có xác thực, phân quyền, validation, lịch sử và khả năng truy nguyên. Với dữ liệu giao dịch hoặc hồ sơ quan trọng, cần tránh chỉnh sửa không có dấu vết.

### 9.4. Kiểm soát môi trường

Không dùng dữ liệu sản xuất nhạy cảm trong môi trường phát triển/kiểm thử nếu chưa có căn cứ và biện pháp phù hợp. Có thể sử dụng dữ liệu tổng hợp, giả lập hoặc đã che/giả danh theo yêu cầu.

### 9.5. Kiểm soát xuất dữ liệu

Xuất dữ liệu ra file, email, thiết bị hoặc dịch vụ bên ngoài cần có quyền, mục đích, kênh truyền và biện pháp bảo vệ phù hợp. Ghi nhận khi xuất dữ liệu trọng yếu và giới hạn thời gian truy cập khi chia sẻ.

## 10. Chia sẻ, truyền và trao đổi dữ liệu

Dữ liệu có thể được chia sẻ nội bộ, với khách hàng, đối tác, nhà cung cấp hoặc cơ quan có thẩm quyền. Mỗi luồng chia sẻ cần được xác định mục đích, loại dữ liệu, bên nhận, trách nhiệm và điều kiện bảo vệ.

Trước khi chia sẻ, cần xem xét:

1. Bên nhận có được phép nhận dữ liệu không?
2. Mục đích và phạm vi sử dụng đã được xác định chưa?
3. Có căn cứ pháp lý hoặc hợp đồng phù hợp không?
4. Có cần giảm thiểu, che hoặc giả danh dữ liệu không?
5. Kênh truyền có xác thực và mã hóa không?
6. Có giới hạn truy cập, tải xuống, chuyển tiếp và thời hạn chia sẻ không?
7. Có điều kiện về vị trí xử lý, chuyển dữ liệu xuyên biên giới hoặc nhà cung cấp phụ không?
8. Có yêu cầu lưu log, xác nhận nhận hoặc thông báo khi xảy ra sự cố không?
9. Khi kết thúc mục đích, bên nhận phải trả hoặc xóa dữ liệu như thế nào?

Một thỏa thuận chia sẻ dữ liệu nên xác định các bên, mục đích, loại dữ liệu, quyền và trách nhiệm, biện pháp bảo mật, thời hạn, xử lý sự cố, bên xử lý phụ, quyền kiểm tra và cách kết thúc chia sẻ.

## 11. Lưu trữ và bảo vệ dữ liệu

Lưu trữ dữ liệu cần đáp ứng yêu cầu về bảo mật, toàn vẹn, sẵn sàng, khả năng mở rộng và thời hạn. Nơi lưu trữ có thể là cơ sở dữ liệu, file store, data lake, nền tảng cloud, thiết bị đầu cuối, kho lưu trữ hoặc hệ thống của nhà cung cấp.

### 11.1. Chọn nơi lưu trữ phù hợp

Quyết định nơi lưu cần xét:

- Mức phân loại và độ nhạy cảm.
- Mục đích và thời gian cần truy cập.
- Yêu cầu hiệu năng, tính sẵn sàng và khôi phục.
- Vị trí lưu trữ, xử lý và truy cập từ xa.
- Khả năng mã hóa, quản lý khóa và kiểm soát quyền.
- Phụ thuộc nhà cung cấp và khả năng xuất dữ liệu.
- Nghĩa vụ lưu giữ, chuyển dữ liệu và quyền kiểm toán.
- Chi phí và rủi ro tập trung.

### 11.2. Kiểm soát bảo vệ

Các kiểm soát thường gồm mã hóa khi lưu và truyền, quản lý khóa, quyền tối thiểu, phân vùng mạng, giám sát, chống mã độc, quản lý cấu hình, sao lưu và bảo vệ log. Với dữ liệu trọng yếu, cần phân tách môi trường, quyền quản trị và bản sao lưu.

### 11.3. Sao lưu và khôi phục

Backup là một bản sao phục vụ khôi phục, không thay thế chính sách retention hoặc lưu trữ dài hạn. Cần xác định tần suất, phạm vi, thời gian lưu bản sao, tính độc lập, khả năng chống sửa/xóa và quy trình kiểm thử restore.

RTO và RPO cần phù hợp với mức trọng yếu dịch vụ. Kiểm thử khôi phục cần xác minh không chỉ việc hệ thống khởi động mà cả tính toàn vẹn, tính nhất quán và khả năng sử dụng dữ liệu.

## 12. Lưu giữ dữ liệu và quản lý hồ sơ

Retention là khoảng thời gian dữ liệu được giữ theo mục đích nghiệp vụ, nghĩa vụ pháp lý/hợp đồng hoặc quyết định quản lý hợp lệ. Tổ chức cần xác định thời hạn theo loại dữ liệu và sự kiện bắt đầu tính hạn.

### 12.1. Xác định thời hạn lưu giữ

Các yếu tố cần xem xét:

- Mục đích nghiệp vụ còn cần dữ liệu hay không.
- Nghĩa vụ pháp lý, quy định chuyên ngành và hợp đồng.
- Yêu cầu giải quyết tranh chấp, điều tra hoặc kiểm toán.
- Quyền của chủ thể dữ liệu và yêu cầu xóa khi áp dụng.
- Rủi ro bảo mật và quyền riêng tư khi giữ dữ liệu lâu.
- Khả năng tổng hợp, ẩn danh hoặc lưu hồ sơ tối thiểu thay vì dữ liệu gốc.
- Khả năng kỹ thuật để xóa bản sao và dữ liệu dẫn xuất.

Không nên chọn một thời hạn chung cho mọi dữ liệu. Hồ sơ giao dịch, log bảo mật, dữ liệu khách hàng, dữ liệu nhân sự và dữ liệu phân tích có thể có mục đích và nghĩa vụ khác nhau.

### 12.2. Retention schedule

Retention schedule là lịch lưu giữ xác định nhóm dữ liệu/hồ sơ, căn cứ, thời hạn, sự kiện bắt đầu tính hạn, chủ sở hữu và cách xử lý khi hết hạn.

| Nhóm dữ liệu | Căn cứ/thời hạn | Sự kiện bắt đầu tính hạn | Cách xử lý khi hết hạn |
|---|---|---|---|
| Hồ sơ khách hàng | Theo mục đích dịch vụ, nghĩa vụ và hợp đồng áp dụng | Kết thúc quan hệ hoặc sự kiện được quy định | Xóa, ẩn danh hoặc lưu phần hồ sơ bắt buộc |
| Hồ sơ nhân sự | Theo nghĩa vụ lao động, kế toán và chính sách | Kết thúc quan hệ lao động hoặc kỳ hồ sơ | Xóa hoặc lưu theo nhóm hồ sơ còn nghĩa vụ |
| Log an toàn thông tin | Theo nhu cầu giám sát, điều tra và yêu cầu áp dụng | Thời điểm log được tạo | Hủy an toàn hoặc chuyển lưu trữ theo chính sách |
| Hồ sơ giao dịch | Theo yêu cầu nghiệp vụ, pháp lý và hợp đồng | Ngày giao dịch hoặc đóng hồ sơ | Lưu trữ dài hạn hoặc hủy theo căn cứ |
| Bản sao lưu | Theo mục tiêu khôi phục và chính sách backup | Ngày tạo bản sao | Hết vòng đời, xóa/ghi đè an toàn theo cơ chế lưu trữ |

Bảng trên chỉ là ví dụ phân nhóm; thời hạn cụ thể phải được xác định theo nghĩa vụ và chính sách của tổ chức.

### 12.3. Legal hold

Legal hold là cơ chế tạm dừng việc xóa hoặc hủy một số dữ liệu/hồ sơ do có điều tra, tranh chấp, yêu cầu pháp lý hoặc chỉ đạo có thẩm quyền. Khi legal hold được kích hoạt, cần xác định phạm vi, hệ thống, chủ sở hữu, thời gian, người phê duyệt và cơ chế thông báo đến các bên vận hành.

Legal hold cần được rà soát và giải phóng khi căn cứ giữ không còn. Không nên tiếp tục giữ vô thời hạn chỉ vì trước đây từng có yêu cầu hold. Việc giải phóng phải có phê duyệt và ghi nhận.

## 13. Lưu trữ dài hạn và bảo toàn khả năng sử dụng

Archiving là việc chuyển dữ liệu hoặc hồ sơ ít được sử dụng sang môi trường lưu trữ dài hạn để đáp ứng nhu cầu tham chiếu, pháp lý hoặc lịch sử. Archiving khác backup: backup phục vụ khôi phục sau lỗi/sự cố, còn archive phục vụ lưu giữ và truy xuất trong thời gian dài.

Khi thiết kế lưu trữ dài hạn, cần xem xét:

- Định dạng có thể đọc được trong suốt thời hạn lưu không?
- Có lưu metadata, schema, từ điển dữ liệu và ngữ cảnh cần thiết không?
- Có kiểm tra tính toàn vẹn định kỳ không?
- Có bảo vệ khỏi sửa đổi, truy cập trái phép và mất mát không?
- Có quy trình chuyển đổi định dạng khi công nghệ cũ hết hỗ trợ không?
- Có thể tìm kiếm, truy xuất và cung cấp dữ liệu đúng thời hạn không?
- Có quản lý quyền truy cập và audit trail không?
- Thời hạn và chi phí lưu trữ có phù hợp không?

Khi chuyển định dạng hoặc nền tảng, cần lưu lịch sử chuyển đổi, công cụ, phiên bản, kết quả xác minh và liên kết với bản gốc. Việc chuyển đổi không được làm mất ý nghĩa hoặc cấu trúc dữ liệu cần thiết.

## 14. Xóa và hủy dữ liệu an toàn

Khi dữ liệu hết mục đích và không còn nghĩa vụ lưu giữ, tổ chức cần xóa hoặc hủy theo phương pháp phù hợp. Xóa một liên kết hoặc ẩn dữ liệu trên giao diện không nhất thiết loại bỏ dữ liệu khỏi cơ sở dữ liệu, bản sao, cache, log hoặc hệ thống nhà cung cấp.

### 14.1. Các phương pháp xử lý

- **Logical deletion:** đánh dấu hoặc xóa bản ghi trong ứng dụng; cần xác định dữ liệu còn tồn tại trong tầng lưu trữ hay không.
- **Secure overwrite:** ghi đè dữ liệu trên phương tiện phù hợp; hiệu quả phụ thuộc loại thiết bị và công nghệ lưu trữ.
- **Cryptographic erasure:** hủy khóa mã hóa để dữ liệu đã mã hóa không còn khả năng giải mã, nếu kiến trúc và quản lý khóa đáp ứng điều kiện.
- **Media sanitization/destruction:** làm sạch hoặc phá hủy phương tiện lưu trữ theo mức độ nhạy cảm và tiêu chuẩn áp dụng.
- **Anonymization:** biến đổi dữ liệu để không còn khả năng nhận diện cá nhân theo tiêu chí và bối cảnh phù hợp.
- **Pseudonymization:** thay thế định danh trực tiếp bằng mã; dữ liệu vẫn có thể liên kết lại nếu còn thông tin bổ sung nên không đồng nghĩa với ẩn danh.

### 14.2. Quy trình xóa dữ liệu

1. Xác định dữ liệu, chủ sở hữu, mục đích và vị trí lưu.
2. Kiểm tra retention schedule, legal hold và nghĩa vụ còn hiệu lực.
3. Xác định bản chính, bản sao, bản xuất, cache, bản sao lưu và bên nhận.
4. Phê duyệt yêu cầu xóa theo thẩm quyền.
5. Thực hiện xóa/hủy bằng phương pháp phù hợp từng phương tiện.
6. Gửi yêu cầu cho nhà cung cấp hoặc bên xử lý phụ khi cần.
7. Xác minh kết quả trong phạm vi có thể kiểm tra.
8. Lưu bằng chứng, thời điểm, người thực hiện và ngoại lệ.
9. Cập nhật Data Inventory và trạng thái vòng đời.

### 14.3. Xóa dữ liệu trong bản sao lưu

Một số hệ thống backup không hỗ trợ xóa chọn lọc từng bản ghi. Khi đó, tổ chức cần có chính sách về vòng đời bản sao, hạn chế truy cập, xử lý yêu cầu khôi phục và xóa dữ liệu sau khi restore. Không nên khẳng định dữ liệu đã được xóa hoàn toàn nếu vẫn tồn tại trong backup còn hiệu lực; cần ghi rõ thời hạn bản sao hết vòng đời và biện pháp ngăn tái xuất hiện khi khôi phục.

## 15. Metadata, data lineage và truy xuất nguồn gốc

Metadata mô tả dữ liệu: tên, định nghĩa, nguồn, chủ sở hữu, định dạng, phân loại, thời điểm, chất lượng, quan hệ và cách sử dụng. Data lineage mô tả dữ liệu đi từ nguồn qua các bước biến đổi đến hệ thống hoặc báo cáo đích.

### 15.1. Giá trị của metadata

Metadata giúp:

- Tìm kiếm và hiểu dữ liệu.
- Xác định chủ sở hữu và người quản lý.
- Áp dụng phân loại, quyền truy cập và retention.
- Phân tích chất lượng và định nghĩa dữ liệu.
- Hiểu nguồn, phiên bản và ngữ cảnh.
- Hỗ trợ tuân thủ, kiểm toán và xử lý yêu cầu dữ liệu.

### 15.2. Data lineage

Ví dụ dữ liệu doanh thu có thể đi từ hệ thống bán hàng, qua bước chuẩn hóa, tích hợp vào kho dữ liệu, kết hợp với dữ liệu hoàn tiền rồi được dùng trong báo cáo quản trị. Lineage cần cho biết nguồn, phép biến đổi, thời điểm, hệ thống trung gian và báo cáo đích.

Lineage hữu ích khi:

- Xác định báo cáo nào bị ảnh hưởng khi nguồn dữ liệu sai.
- Truy tìm dữ liệu cá nhân đã được chia sẻ đến đâu.
- Kiểm tra tính toàn vẹn của dữ liệu sau biến đổi.
- Đánh giá tác động của thay đổi schema hoặc hệ thống nguồn.
- Hỗ trợ giải trình cách tạo ra số liệu hoặc quyết định.

Không phải tổ chức nào cũng cần lineage tự động đến từng trường. Mức chi tiết nên dựa trên rủi ro, yêu cầu kiểm toán và mức độ trọng yếu của dữ liệu.

## 16. Chất lượng dữ liệu trong suốt vòng đời

Chất lượng dữ liệu cần được quản lý từ lúc tạo đến khi sử dụng và lưu trữ. Dữ liệu chính xác tại thời điểm thu thập có thể trở nên lỗi thời; dữ liệu được sao chép nhiều lần có thể phát sinh sai lệch.

Các chiều chất lượng phổ biến:

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| Accuracy | Giá trị phản ánh đúng thực tế | Đối chiếu dữ liệu khách hàng với nguồn xác minh |
| Completeness | Có đủ trường/bản ghi cần thiết | Kiểm tra trường bắt buộc và số lượng bản ghi |
| Consistency | Không mâu thuẫn giữa hệ thống hoặc bản ghi | Đối chiếu mã khách hàng giữa CRM và billing |
| Timeliness | Dữ liệu được cập nhật đúng thời điểm | Kiểm tra độ trễ đồng bộ |
| Validity | Giá trị tuân theo định dạng và quy tắc | Kiểm tra email, ngày, mã và miền giá trị |
| Uniqueness | Không có bản ghi trùng ngoài quy tắc cho phép | Phát hiện định danh trùng |
| Integrity | Quan hệ và cấu trúc dữ liệu được duy trì | Kiểm tra khóa ngoại, checksum hoặc ràng buộc |

Mỗi chiều cần định nghĩa tiêu chí, ngưỡng, nguồn đo, chủ sở hữu và quy trình xử lý lỗi. Không nên chỉ đo chất lượng một lần khi nhập dữ liệu; cần giám sát khi dữ liệu được biến đổi, đồng bộ và sử dụng.

## 17. Quản trị dữ liệu trên cloud và với nhà cung cấp

Khi dữ liệu được lưu hoặc xử lý bởi bên thứ ba, tổ chức vẫn cần hiểu vòng đời và trách nhiệm của mình. Thuê ngoài hạ tầng không đồng nghĩa chuyển giao toàn bộ trách nhiệm quản trị dữ liệu.

Các vấn đề cần xem xét:

- Phân định trách nhiệm giữa tổ chức và nhà cung cấp.
- Vị trí lưu trữ, xử lý, backup, DR và truy cập hỗ trợ.
- Quyền quản trị, tài khoản dịch vụ và bên xử lý phụ.
- Mã hóa, quản lý khóa và quyền truy cập dữ liệu.
- Logging, giám sát và cung cấp bằng chứng.
- Retention, legal hold, xuất/trả và xóa dữ liệu khi kết thúc dịch vụ.
- Khả năng di chuyển dữ liệu và tránh lock-in.
- Quyền kiểm toán, báo cáo assurance và thông báo sự cố.
- Xác minh xóa dữ liệu tại nhà cung cấp và các bên phụ.

Hợp đồng nên quy định dữ liệu nào được xử lý, mục đích, quyền sử dụng, vị trí, biện pháp bảo vệ, bên phụ, thời hạn, hỗ trợ sự cố, quyền kiểm tra và cách kết thúc. Cần xác minh các điều khoản được thực hiện bằng bằng chứng và hoạt động giám sát.

## 18. Quy trình quản trị vòng đời dữ liệu tổng thể

Một quy trình thực tiễn có thể tổ chức thành các bước sau:

### Bước 1: Nhận diện và đăng ký dữ liệu

Xác định dataset, nguồn, hệ thống, chủ sở hữu, mục đích và luồng xử lý. Đưa vào Data Inventory hoặc Data Catalog.

### Bước 2: Xác định mục đích và căn cứ

Làm rõ vì sao dữ liệu được tạo/thu thập, ai được sử dụng, căn cứ xử lý và giới hạn sử dụng khi áp dụng.

### Bước 3: Phân loại và đánh giá rủi ro

Xác định độ nhạy cảm, tính trọng yếu, tác động nếu lộ/sai/mất và yêu cầu bảo vệ tương ứng.

### Bước 4: Xác định trách nhiệm và tiêu chuẩn

Gán Data Owner, Steward, Custodian, người sử dụng và người phê duyệt. Xác định metadata, chất lượng, quyền và retention.

### Bước 5: Thiết kế tiếp nhận và lưu trữ

Xác định nguồn, schema, validation, vị trí, mã hóa, backup, logging và phân quyền.

### Bước 6: Quản lý sử dụng và chia sẻ

Kiểm soát mục đích, quyền truy cập, thay đổi, xuất dữ liệu, tích hợp và chia sẻ bên ngoài.

### Bước 7: Giám sát chất lượng và bảo mật

Theo dõi chất lượng, quyền, luồng dữ liệu, bất thường, ngoại lệ và sự cố. Cập nhật lineage khi hệ thống thay đổi.

### Bước 8: Rà soát retention và archive

Xác định dữ liệu còn cần cho hoạt động hoặc nghĩa vụ nào; chuyển archive nếu phù hợp; áp dụng legal hold khi có căn cứ.

### Bước 9: Xóa hoặc hủy khi hết hạn

Kiểm tra điều kiện, xóa bản chính và các bản sao trong phạm vi có thể, phối hợp nhà cung cấp và lưu bằng chứng.

### Bước 10: Rà soát và cải tiến

Đánh giá sự cố, vi phạm, yêu cầu mới, thay đổi công nghệ và chỉ số. Cập nhật chính sách, danh mục và kiểm soát.

```text
Tạo/thu thập
    ↓
Tiếp nhận và chuẩn hóa
    ↓
Phân loại, gán chủ sở hữu, metadata
    ↓
Sử dụng và chia sẻ có kiểm soát
    ↓
Lưu trữ, bảo vệ, sao lưu
    ↓
Rà soát mục đích và retention
    ↓
Archive nếu còn cần lưu
    ↓
Xóa/hủy an toàn khi đủ điều kiện
    ↓
Lưu bằng chứng và cập nhật inventory
```

## 19. Vai trò và trách nhiệm

Quản trị vòng đời dữ liệu cần phân biệt trách nhiệm nghiệp vụ, quản lý định nghĩa/chất lượng và vận hành kỹ thuật.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Data Owner | Chịu trách nhiệm nghiệp vụ về dữ liệu, mục đích, phân loại, quyền và quyết định sử dụng/chia sẻ |
| Data Steward | Duy trì định nghĩa, metadata, chất lượng, quy tắc và xử lý vấn đề dữ liệu |
| Data Custodian/IT Operations | Vận hành nền tảng lưu trữ, backup, quyền kỹ thuật, logging và bảo vệ hạ tầng |
| Data Producer | Tạo hoặc cung cấp dữ liệu, tuân thủ schema và yêu cầu chất lượng |
| Data Consumer | Sử dụng dữ liệu theo mục đích, quyền và tiêu chuẩn được phép |
| Privacy/Legal/Compliance | Tư vấn nghĩa vụ, mục đích, retention, chia sẻ và xử lý dữ liệu cá nhân |
| Information Security | Xác định kiểm soát bảo mật, phân loại, giám sát và ứng phó sự cố |
| Records Manager | Quản lý lịch lưu giữ, hồ sơ, legal hold và hủy theo chính sách |
| Vendor Manager | Theo dõi trách nhiệm và bằng chứng từ nhà cung cấp xử lý dữ liệu |
| Internal Audit | Đánh giá độc lập về quản trị, rủi ro và hiệu lực kiểm soát |
| Lãnh đạo/cơ quan quản trị | Phê duyệt chính sách, nguồn lực, khẩu vị và giám sát vấn đề trọng yếu |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng cần xem xét xung đột lợi ích và phân tách nhiệm vụ đối với dữ liệu trọng yếu. Data Owner không nhất thiết trực tiếp quản trị cơ sở dữ liệu; Custodian không tự quyết định mục đích nghiệp vụ sử dụng dữ liệu.

## 20. Bằng chứng và hồ sơ quản trị vòng đời

Để chứng minh dữ liệu được quản trị theo chính sách, tổ chức cần duy trì bằng chứng ở các giai đoạn.

| Giai đoạn | Bằng chứng có thể lưu |
|---|---|
| Tạo/thu thập | Biểu mẫu, nguồn, căn cứ, consent/notice khi áp dụng, log tiếp nhận |
| Phân loại | Data inventory, nhãn, quyết định phân loại, chủ sở hữu |
| Tiếp nhận/tích hợp | Schema, validation report, lineage, log lỗi và đối soát |
| Sử dụng | Ma trận quyền, phê duyệt truy cập, log, lịch sử thay đổi |
| Chia sẻ | Thỏa thuận, phê duyệt, danh sách bên nhận, log truyền và xác nhận |
| Lưu trữ | Cấu hình mã hóa, backup, quyền, log, kết quả restore test |
| Retention/archive | Retention schedule, hồ sơ archive, legal hold, truy xuất mẫu |
| Xóa/hủy | Yêu cầu, phê duyệt, log xóa, xác nhận nhà cung cấp, chứng nhận hủy |

Hồ sơ cần có mã tham chiếu, thời gian, nguồn, người thực hiện, phạm vi, kết quả và vị trí lưu. Với dữ liệu nhạy cảm, cần hạn chế bản sao bằng chứng và che thông tin không cần thiết khi chia sẻ.

## 21. Chỉ số theo dõi data lifecycle

Chỉ số giúp đánh giá dữ liệu có được nhận diện, bảo vệ, sử dụng và kết thúc đúng cách hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ dataset có Data Owner | Mức độ rõ trách nhiệm | Chủ sở hữu cần được xác nhận và còn hiệu lực |
| Tỷ lệ dữ liệu được phân loại | Mức độ bao phủ phân loại | Cần kiểm tra tính đúng của nhãn, không chỉ số lượng |
| Tỷ lệ dataset có metadata/lineage | Khả năng hiểu nguồn và luồng | Xác định mức chi tiết phù hợp rủi ro |
| Tỷ lệ kiểm soát truy cập được rà soát | Mức độ kiểm tra quyền | Theo dõi quyền quá hạn và ngoại lệ |
| Số vi phạm retention | Dữ liệu lưu quá hạn hoặc bị xóa sai | Phân loại theo mức độ và nguyên nhân |
| Tỷ lệ yêu cầu xóa hoàn thành đúng hạn | Khả năng thực hiện yêu cầu xóa | Ghi rõ ngoại lệ/legal hold và phạm vi backup |
| Tỷ lệ kiểm thử khôi phục đạt | Khả năng sử dụng backup | Kiểm tra tính toàn vẹn và nhất quán, không chỉ job thành công |
| Số luồng dữ liệu chưa được đăng ký | Khoảng trống về lineage và quản trị | Ưu tiên luồng dữ liệu nhạy cảm và bên thứ ba |
| Sự cố dữ liệu theo giai đoạn | Nhận diện điểm yếu trong lifecycle | Phân loại theo nguyên nhân và tác động |
| Tỷ lệ nhà cung cấp xác nhận xử lý dữ liệu | Mức độ quản lý vòng đời bên ngoài | Cần bằng chứng độc lập phù hợp khi rủi ro cao |

Chỉ số cần có định nghĩa, mẫu số, nguồn, tần suất và người chịu trách nhiệm. Không nên tối ưu tỷ lệ xóa nhanh nếu việc xóa có thể vi phạm legal hold; cũng không nên tối ưu thời gian lưu trữ dài mà bỏ qua nguyên tắc giảm thiểu dữ liệu.

## 22. Ví dụ thực hành: vòng đời dữ liệu khách hàng

Một doanh nghiệp cung cấp nền tảng dịch vụ trực tuyến thu thập thông tin khách hàng khi đăng ký, lưu hồ sơ trong CRM, chuyển một phần dữ liệu sang hệ thống hỗ trợ và nền tảng phân tích, đồng thời sử dụng nhà cung cấp cloud cho lưu trữ và backup.

### 22.1. Tạo và thu thập

Biểu mẫu chỉ yêu cầu các trường cần thiết cho đăng ký và cung cấp dịch vụ. Hệ thống xác thực dữ liệu, ghi nguồn và thời điểm, áp dụng thông báo phù hợp và gắn mã khách hàng. Data Owner xác định mục đích và Data Steward duy trì định nghĩa trường.

### 22.2. Phân loại và lưu trữ

Thông tin định danh và liên hệ được phân loại theo chính sách dữ liệu cá nhân của tổ chức. Dữ liệu được lưu trong CRM với quyền theo vai trò, mã hóa phù hợp, log truy cập và backup theo mức trọng yếu. Bản sao dùng cho phân tích được giảm thiểu hoặc giả danh khi phù hợp.

### 22.3. Sử dụng và chia sẻ

Nhân viên hỗ trợ chỉ truy cập các trường cần thiết. Nhóm phân tích sử dụng tập dữ liệu đã được phê duyệt. Nhà cung cấp cloud và nhà cung cấp phân tích chỉ xử lý trong phạm vi hợp đồng và quyền được cấp. Các luồng được ghi trong Data Flow Map và có người chịu trách nhiệm.

### 22.4. Retention và archive

Khi khách hàng kết thúc dịch vụ, hệ thống xác định dữ liệu nào cần giữ cho nghĩa vụ hợp đồng, kế toán hoặc yêu cầu áp dụng; dữ liệu nào có thể xóa; dữ liệu nào cần tạm giữ do tranh chấp. Các bản ghi được chuyển sang archive nếu cần, với quyền truy cập hạn chế.

### 22.5. Xóa và xác minh

Khi đủ điều kiện, tổ chức tạo yêu cầu xóa, kiểm tra legal hold, xóa dữ liệu trong CRM và hệ thống hỗ trợ, gửi yêu cầu đến nhà cung cấp, xử lý bản sao theo vòng đời backup và lưu bằng chứng. Nếu dữ liệu vẫn còn trong bản backup chưa hết hạn, hồ sơ cần nêu rõ giới hạn, thời điểm bản sao hết vòng đời và cách ngăn dữ liệu được khôi phục trở lại môi trường hoạt động.

### 22.6. Bảng kiểm soát theo giai đoạn

| Giai đoạn | Rủi ro chính | Kiểm soát | Bằng chứng |
|---|---|---|---|
| Thu thập | Thu thập dư thừa hoặc sai mục đích | Data minimization, validation, notice | Form, schema, log, thông tin mục đích |
| Phân loại | Dữ liệu nhạy cảm bị gắn nhãn thấp | Quy tắc phân loại và rà soát | Data catalog, quyết định phân loại |
| Sử dụng | Truy cập hoặc sử dụng ngoài mục đích | IAM, quyền tối thiểu, giám sát | Ma trận quyền, log, phê duyệt |
| Chia sẻ | Bên nhận sử dụng vượt phạm vi | Thỏa thuận, giới hạn truy cập, mã hóa | Hợp đồng, phê duyệt, log truyền |
| Lưu trữ | Mất dữ liệu hoặc lộ dữ liệu | Encryption, backup, monitoring | Cấu hình, log, restore test |
| Lưu giữ | Lưu quá hạn hoặc xóa quá sớm | Retention schedule, legal hold | Lịch lưu, hồ sơ hold, báo cáo rà soát |
| Hủy | Còn bản sao ngoài kiểm soát | Quy trình xóa và xác minh | Log xóa, xác nhận vendor, chứng nhận hủy |

## 23. Những sai lầm thường gặp

- **Chỉ quản lý dữ liệu trong cơ sở dữ liệu chính:** bỏ sót file xuất, cache, bản sao lưu, log và nhà cung cấp phụ.
- **Không xác định mục đích từ đầu:** dữ liệu được thu thập rồi tái sử dụng mà không đánh giá lại.
- **Phân loại chỉ dựa trên tên hệ thống:** bỏ sót dữ liệu nhạy cảm trong file, log hoặc trường tự do.
- **Không có Data Owner:** không ai chịu trách nhiệm về chất lượng, quyền và thời hạn.
- **Đồng nhất backup với archive:** không xác định đúng mục tiêu và thời hạn của từng loại bản sao.
- **Lưu dữ liệu vô thời hạn:** làm tăng chi phí và rủi ro mà không có căn cứ.
- **Xóa dữ liệu chỉ ở giao diện:** dữ liệu vẫn tồn tại ở bản sao, cache hoặc nhà cung cấp.
- **Không xử lý legal hold:** xóa hồ sơ đang cần bảo toàn hoặc giữ dữ liệu quá lâu sau khi hold được giải phóng.
- **Cho rằng pseudonymization là anonymization:** dữ liệu vẫn có thể được liên kết lại bằng thông tin bổ sung.
- **Không cập nhật lineage:** thay đổi pipeline hoặc nhà cung cấp làm sơ đồ luồng dữ liệu lỗi thời.
- **Không kiểm tra chất lượng sau biến đổi:** dữ liệu sai lan sang báo cáo và quyết định.
- **Không quản lý bản sao trong môi trường thử nghiệm:** dữ liệu sản xuất nhạy cảm bị sử dụng ngoài mục đích.
- **Phụ thuộc hoàn toàn vào nhà cung cấp:** tổ chức không biết dữ liệu được lưu, truy cập, backup và xóa thế nào.
- **Chỉ lưu chính sách mà không có bằng chứng vận hành:** không chứng minh được kiểm soát thực tế.

## 24. Bài tập tự kiểm tra

Một tổ chức cung cấp dịch vụ hỗ trợ khách hàng đang lưu dữ liệu trong CRM, hệ thống ticket, kho phân tích, file xuất của nhân viên và nền tảng cloud. Khi khách hàng kết thúc dịch vụ, một số dữ liệu được xóa khỏi CRM nhưng vẫn còn trong ticket, file chia sẻ và bản sao lưu. Chưa có danh mục dữ liệu đầy đủ hoặc lịch retention thống nhất.

Hãy đề xuất phương án quản trị vòng đời:

1. Xác định các tập dữ liệu và bản sao cần đưa vào Data Inventory.
2. Phân loại dữ liệu và xác định Data Owner, Steward, Custodian.
3. Vẽ luồng dữ liệu giữa CRM, ticket, kho phân tích, file chia sẻ và cloud.
4. Đề xuất mục tiêu và kiểm soát cho giai đoạn sử dụng, chia sẻ và lưu trữ.
5. Xác định các yếu tố cần có trong retention schedule và legal hold.
6. Đề xuất quy trình xóa và cách xác minh các bản sao.
7. Nêu bằng chứng và chỉ số để giám sát hiệu lực.

**Gợi ý trả lời:**

- Data Inventory cần bao gồm dữ liệu CRM, nội dung ticket, file đính kèm, bản xuất, dữ liệu phân tích, log, backup và bản sao tại nhà cung cấp. Ghi nguồn, mục đích, vị trí, phân loại, chủ sở hữu và luồng.
- Data Owner có thể là chủ sở hữu nghiệp vụ khách hàng; Steward quản lý định nghĩa và chất lượng; Custodian vận hành CRM, ticket, kho dữ liệu và cloud.
- Data Flow Map cần chỉ rõ trường dữ liệu, thời điểm chuyển, bên nhận, quyền truy cập và bản sao phát sinh.
- Kiểm soát gồm quyền tối thiểu, hạn chế xuất, mã hóa, logging, kiểm tra chia sẻ, quản lý secret và rà soát quyền định kỳ.
- Retention schedule phải nêu nhóm dữ liệu, căn cứ, thời hạn, sự kiện bắt đầu tính hạn, ngoại lệ và cách xử lý. Legal hold cần phạm vi, người phê duyệt, thời gian và quy trình giải phóng.
- Quy trình xóa cần xác định bản chính, ticket, file, dữ liệu dẫn xuất, cache và bên xử lý phụ; xóa theo phương pháp phù hợp, quản lý backup theo vòng đời và lưu bằng chứng.
- Bằng chứng gồm inventory, data flow, quyền, log, lịch retention, hồ sơ hold, yêu cầu xóa và xác nhận nhà cung cấp. Chỉ số gồm tỷ lệ dataset có owner, tỷ lệ phân loại, số luồng chưa đăng ký, số vi phạm retention và tỷ lệ yêu cầu xóa đúng hạn.

Không nên kết luận dữ liệu đã được xóa hoàn toàn chỉ vì bản ghi trong CRM không còn hiển thị. Cần xác định mọi bản sao trong phạm vi quản lý và ghi rõ giới hạn còn lại, đặc biệt với backup và hệ thống bên thứ ba.

## 25. Kết nối data lifecycle với chu trình quản trị rủi ro

Data lifecycle tạo khung để xác định rủi ro và kiểm soát ở từng giai đoạn dữ liệu. Khi dữ liệu được tạo hoặc tiếp nhận, tổ chức xác định mục đích, nguồn và chất lượng; khi sử dụng và chia sẻ, tổ chức kiểm soát quyền, phạm vi và luồng; khi lưu trữ, tổ chức bảo vệ tính bảo mật, toàn vẹn và sẵn sàng; khi lưu giữ và hủy, tổ chức thực hiện retention, legal hold và disposal có bằng chứng.

```text
Nhận diện dữ liệu và mục đích
             ↓
Phân loại, gán owner và metadata
             ↓
Tạo/tiếp nhận và kiểm tra chất lượng
             ↓
Sử dụng/chia sẻ theo quyền và mục đích
             ↓
Lưu trữ, bảo vệ, backup và giám sát
             ↓
Rà soát retention / legal hold / archive
             ↓
Xóa hoặc hủy an toàn khi đủ điều kiện
             ↓
Lưu bằng chứng và cải tiến kiểm soát
```

Một hệ thống quản trị vòng đời dữ liệu tốt phải trả lời được dữ liệu nào đang tồn tại, vì sao tổ chức cần dữ liệu, ai chịu trách nhiệm, dữ liệu được xử lý và chia sẻ ở đâu, kiểm soát nào đang bảo vệ dữ liệu, thời hạn lưu giữ là bao lâu và bằng chứng nào xác nhận việc xóa hoặc hủy. Khi các thông tin này được duy trì xuyên suốt, tổ chức có thể giảm rủi ro dữ liệu, đáp ứng nghĩa vụ và đưa ra quyết định có căn cứ.
