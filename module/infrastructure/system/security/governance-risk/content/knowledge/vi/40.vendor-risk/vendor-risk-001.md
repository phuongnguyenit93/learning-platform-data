# Vendor risk assessment

Tổ chức thường sử dụng nhà cung cấp để vận hành hạ tầng đám mây, lưu trữ dữ liệu, phát triển phần mềm, xử lý thanh toán, hỗ trợ khách hàng hoặc cung cấp dịch vụ chuyên môn. Việc thuê ngoài giúp tiếp cận năng lực và công nghệ nhanh hơn, nhưng cũng tạo ra sự phụ thuộc và những con đường rủi ro mới. Một nhà cung cấp có thể truy cập dữ liệu nhạy cảm, kết nối vào mạng nội bộ, xử lý hoạt động quan trọng hoặc phụ thuộc tiếp vào các nhà cung cấp phụ. Nếu tổ chức không hiểu và quản lý những quan hệ này, sự cố ở bên ngoài có thể ảnh hưởng trực tiếp đến hoạt động, khách hàng và nghĩa vụ của chính tổ chức.

**Vendor risk assessment (đánh giá rủi ro nhà cung cấp)** là quá trình nhận diện, phân tích và đánh giá rủi ro phát sinh từ việc lựa chọn, sử dụng, thay đổi hoặc chấm dứt quan hệ với nhà cung cấp. Đánh giá xem xét mức độ quan trọng của dịch vụ, dữ liệu và quyền truy cập, khả năng kiểm soát của nhà cung cấp, sự phụ thuộc, các bên thứ tư và hậu quả nếu dịch vụ bị xâm phạm hoặc gián đoạn.

Đánh giá rủi ro nhà cung cấp là một phần của quản trị rủi ro bên thứ ba (third-party risk management). Hoạt động này không dừng ở bảng câu hỏi trước khi ký hợp đồng. Tổ chức cần đánh giá theo vòng đời quan hệ, từ xác định nhu cầu, thẩm định trước khi lựa chọn, ký kết, triển khai, giám sát định kỳ, quản lý thay đổi đến gia hạn hoặc chấm dứt. Mức độ thẩm định và giám sát phải tương xứng với rủi ro của dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và phạm vi của vendor risk assessment trong quản trị rủi ro an toàn thông tin.
- Xác định dịch vụ, dữ liệu, quyền truy cập, phụ thuộc và mức độ quan trọng của nhà cung cấp.
- Phân loại nhà cung cấp theo mức rủi ro và lựa chọn mức thẩm định phù hợp.
- Đánh giá rủi ro vốn có, kiểm soát của nhà cung cấp và rủi ro còn lại.
- Thu thập, kiểm tra và diễn giải bằng chứng thẩm định.
- Xác định yêu cầu bảo mật, quyền kiểm tra, thông báo sự cố và trách nhiệm trong hợp đồng.
- Thiết lập kế hoạch xử lý, giám sát liên tục và đánh giá lại khi có thay đổi.
- Quản lý rủi ro nhà cung cấp phụ, sự phụ thuộc và kế hoạch thoát dịch vụ.

## 1. Khái niệm và phạm vi rủi ro nhà cung cấp

Nhà cung cấp (vendor hoặc supplier) là tổ chức hoặc cá nhân cung cấp sản phẩm, dịch vụ, nền tảng, nhân lực hoặc năng lực mà tổ chức sử dụng. Trong bối cảnh an toàn thông tin, khái niệm bên thứ ba (third party) có thể rộng hơn nhà cung cấp trực tiếp, bao gồm đối tác, nhà thầu phụ, đơn vị xử lý dữ liệu, nền tảng trung gian và các bên tham gia chuỗi cung ứng.

Rủi ro nhà cung cấp là rủi ro có thể ảnh hưởng đến mục tiêu của tổ chức do quan hệ với bên ngoài. Rủi ro có thể xuất hiện từ:

- Nhà cung cấp không bảo vệ dữ liệu hoặc hệ thống theo yêu cầu.
- Dịch vụ ngừng hoạt động, suy giảm hiệu năng hoặc không khôi phục đúng hạn.
- Nhân sự nhà cung cấp truy cập vượt phạm vi hoặc lạm dụng quyền.
- Nhà cung cấp bị tấn công và trở thành đường xâm nhập vào tổ chức.
- Dữ liệu được xử lý ở địa điểm hoặc bởi bên phụ không được phê duyệt.
- Thay đổi sản phẩm, cấu hình, nhân sự hoặc mô hình kinh doanh mà tổ chức không được thông báo kịp thời.
- Nhà cung cấp mất khả năng tài chính, chấm dứt hoạt động hoặc không còn hỗ trợ dịch vụ.
- Hợp đồng không phân định rõ trách nhiệm, thời hạn thông báo hoặc quyền kiểm tra.

### 1.1. Các nhóm rủi ro thường gặp

| Nhóm rủi ro | Mô tả | Ví dụ |
|---|---|---|
| Bảo mật dữ liệu | Dữ liệu bị tiết lộ hoặc truy cập trái phép | Nhà cung cấp hỗ trợ có thể tải dữ liệu khách hàng ngoài phạm vi cần thiết |
| Toàn vẹn dữ liệu | Dữ liệu bị sửa đổi, xóa hoặc xử lý sai | Dịch vụ tích hợp ghi sai trạng thái giao dịch |
| Sẵn sàng dịch vụ | Dịch vụ không đáp ứng hoặc gián đoạn | Nền tảng đám mây gặp sự cố ảnh hưởng ứng dụng quan trọng |
| Truy cập và danh tính | Tài khoản hoặc quyền của bên thứ ba không được quản lý phù hợp | Tài khoản hỗ trợ vẫn hoạt động sau khi hợp đồng kết thúc |
| Chuỗi cung ứng | Rủi ro phát sinh từ nhà cung cấp phụ hoặc thành phần bên ngoài | Dịch vụ gửi thông báo sử dụng một nhà cung cấp hạ tầng khác |
| Pháp lý và hợp đồng | Không đáp ứng nghĩa vụ hoặc cam kết | Không thông báo sự cố trong thời hạn hợp đồng |
| Vận hành và năng lực | Nhà cung cấp thiếu nhân lực, quy trình hoặc năng lực phục hồi | Không có đội ngũ hỗ trợ trong thời gian cần thiết |
| Tài chính và liên tục | Nhà cung cấp mất khả năng duy trì dịch vụ | Nhà cung cấp ngừng kinh doanh đột ngột |
| Danh tiếng và đạo đức | Hành vi của nhà cung cấp ảnh hưởng uy tín hoặc mục tiêu tổ chức | Vi phạm quyền riêng tư hoặc hành vi kinh doanh không phù hợp |
| Chiến lược và khóa chặt | Khó thay thế hoặc di chuyển khỏi dịch vụ | Dữ liệu dùng định dạng độc quyền, chi phí chuyển đổi cao |

Một sự kiện có thể thuộc nhiều nhóm. Ví dụ, sự cố bảo mật tại nhà cung cấp đám mây có thể gây rò rỉ dữ liệu, gián đoạn dịch vụ, nghĩa vụ thông báo và tổn thất danh tiếng.

### 1.2. Nhà cung cấp trực tiếp và chuỗi cung ứng

Nhà cung cấp trực tiếp có thể thuê bên khác để lưu trữ, hỗ trợ, giám sát hoặc xử lý dữ liệu. Những bên này thường được gọi là nhà cung cấp phụ (subcontractor), nhà xử lý phụ (subprocessor) hoặc bên thứ tư tùy quan hệ và ngữ cảnh.

Tổ chức cần hiểu các phụ thuộc có ý nghĩa đối với dịch vụ của mình. Không phải lúc nào cũng cần lập danh sách mọi nhà cung cấp trong toàn bộ chuỗi, nhưng cần biết các bên có thể truy cập dữ liệu quan trọng, vận hành thành phần thiết yếu hoặc làm thay đổi đáng kể mức rủi ro. Hợp đồng và cơ chế thông báo cần giúp tổ chức nhận biết khi nhà cung cấp thay đổi bên phụ.

### 1.3. Ranh giới trách nhiệm

Thuê ngoài một hoạt động không đồng nghĩa tổ chức chuyển giao toàn bộ trách nhiệm quản trị rủi ro. Nhà cung cấp chịu trách nhiệm thực hiện các nghĩa vụ đã cam kết trong phạm vi của họ; tổ chức vẫn cần xác định dữ liệu nào được chia sẻ, mục đích sử dụng, quyền truy cập, yêu cầu giám sát và cách xử lý khi dịch vụ gặp sự cố.

Ví dụ, nhà cung cấp đám mây có thể chịu trách nhiệm bảo vệ hạ tầng vật lý, nhưng khách hàng vẫn phải cấu hình quyền truy cập, bảo vệ thông tin xác thực và kiểm soát dữ liệu trong môi trường của mình. Phân chia trách nhiệm phụ thuộc loại dịch vụ, kiến trúc và hợp đồng.

## 2. Vòng đời quản trị rủi ro nhà cung cấp

Đánh giá rủi ro cần được thực hiện xuyên suốt vòng đời quan hệ. Một lần thẩm định trước khi ký hợp đồng không thể bao quát các thay đổi xảy ra trong nhiều năm sử dụng.

1. **Xác định nhu cầu:** làm rõ dịch vụ cần mua, mục tiêu, dữ liệu và hệ thống liên quan.
2. **Phân loại ban đầu:** xác định mức độ quan trọng và rủi ro sơ bộ để quyết định mức thẩm định.
3. **Thẩm định trước lựa chọn:** thu thập thông tin, bằng chứng và đánh giá năng lực kiểm soát của nhà cung cấp.
4. **Quyết định và phê duyệt:** xem xét rủi ro còn lại, phương án xử lý và thẩm quyền chấp nhận.
5. **Ký kết và triển khai:** đưa yêu cầu bảo mật, trách nhiệm và cơ chế giám sát vào hợp đồng và thiết kế tích hợp.
6. **Giám sát trong thời gian sử dụng:** theo dõi chỉ số, sự cố, báo cáo đảm bảo, thay đổi và hành động khắc phục.
7. **Đánh giá lại:** thực hiện theo chu kỳ hoặc khi có sự kiện làm thay đổi rủi ro.
8. **Gia hạn, thay đổi hoặc chấm dứt:** đánh giá lại nhu cầu, điều khoản, khả năng chuyển đổi, thu hồi quyền và xử lý dữ liệu.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Xác định nhu cầu dịch vụ"] --> B["Phân loại nhà cung cấp"]
    B --> C["Thẩm định và đánh giá rủi ro"]
    C --> D{"Rủi ro có thể quản lý?"}
    D -->|Không| E["Từ chối hoặc chọn phương án khác"]
    D -->|Có| F["Phê duyệt và ký hợp đồng"]
    F --> G["Triển khai và cấp quyền"]
    G --> H["Giám sát liên tục"]
    H --> I{"Có thay đổi hoặc sự cố?"}
    I -->|Có| J["Đánh giá lại và xử lý"]
    J --> H
    I -->|Không| K["Rà soát định kỳ / gia hạn"]
    K --> H
    H --> L["Chấm dứt và thoát dịch vụ"]
</CodeBlock>

Mỗi giai đoạn cần có đầu ra và người chịu trách nhiệm. Ví dụ, không nên cho phép nhà cung cấp truy cập dữ liệu thật trước khi hoàn thành phê duyệt và các kiểm soát triển khai bắt buộc, trừ khi có ngoại lệ được quản lý đúng thẩm quyền.

## 3. Xác định mức độ quan trọng và phân loại nhà cung cấp

Không phải mọi nhà cung cấp đều cần cùng mức thẩm định. Dịch vụ cung cấp văn phòng phẩm thường có rủi ro an toàn thông tin thấp hơn dịch vụ lưu trữ hồ sơ khách hàng hoặc vận hành hệ thống thanh toán. Phân loại giúp sử dụng nguồn lực phù hợp và tập trung vào quan hệ có thể gây tác động lớn.

### 3.1. Các yếu tố phân loại

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Mức độ quan trọng của dịch vụ | Nếu dịch vụ ngừng, quy trình nào bị dừng hoặc suy giảm? |
| Loại dữ liệu | Nhà cung cấp có xử lý dữ liệu cá nhân, dữ liệu nhạy cảm, bí mật kinh doanh hoặc dữ liệu quan trọng không? |
| Quyền truy cập | Nhà cung cấp có truy cập mạng nội bộ, tài khoản đặc quyền, mã nguồn hoặc môi trường sản xuất không? |
| Khối lượng và phạm vi | Bao nhiêu bản ghi, người dùng, hệ thống hoặc đơn vị bị ảnh hưởng? |
| Thời gian gián đoạn có thể chịu | Tổ chức có thể hoạt động bao lâu nếu dịch vụ không sẵn sàng? |
| Khả năng thay thế | Có nhà cung cấp khác hoặc phương án nội bộ khả thi không? |
| Mức phụ thuộc | Dịch vụ có phải điểm lỗi đơn lẻ hoặc phụ thuộc vào một nền tảng khác không? |
| Nghĩa vụ và cam kết | Có yêu cầu pháp lý, hợp đồng, giấy phép hoặc khách hàng liên quan không? |
| Chuỗi cung ứng | Có bên phụ nào truy cập dữ liệu hoặc vận hành thành phần thiết yếu không? |
| Lịch sử và dấu hiệu rủi ro | Có sự cố, phát hiện, tranh chấp hoặc vấn đề tài chính đáng chú ý không? |

### 3.2. Phân nhóm theo mức rủi ro

Một cách đơn giản là chia thành ba mức:

| Mức | Đặc điểm thường gặp | Mức thẩm định |
|---|---|---|
| Cao / trọng yếu | Xử lý dữ liệu nhạy cảm, truy cập hệ thống quan trọng, hỗ trợ dịch vụ thiết yếu hoặc khó thay thế | Thẩm định sâu, rà soát chuyên môn, điều khoản chặt chẽ và giám sát thường xuyên |
| Trung bình | Có xử lý dữ liệu hoặc cung cấp dịch vụ hỗ trợ quan trọng nhưng phạm vi và quyền truy cập hạn chế | Bảng hỏi có trọng tâm, bằng chứng chính và rà soát định kỳ |
| Thấp | Không xử lý dữ liệu quan trọng, không có quyền truy cập hệ thống và dễ thay thế | Kiểm tra cơ bản, điều khoản tiêu chuẩn và rà soát khi thay đổi |

Ngưỡng phân loại cần được tổ chức định nghĩa. Một nhà cung cấp có thể được xếp mức cao dù chỉ xử lý lượng dữ liệu nhỏ nếu dữ liệu đặc biệt nhạy cảm hoặc dịch vụ là điểm phụ thuộc thiết yếu.

### 3.3. Không chỉ dựa vào điểm tổng

Điểm tổng hợp giúp sắp xếp nhưng có thể che khuất một yếu tố nghiêm trọng. Ví dụ, một nhà cung cấp có điểm trung bình thấp nhưng có quyền quản trị trực tiếp môi trường sản xuất. Tổ chức cần có tiêu chí nâng mức hoặc điều kiện bắt buộc để tránh việc điểm trung bình làm giảm đánh giá một rủi ro trọng yếu.

Hồ sơ phân loại nên ghi yếu tố, dữ liệu đầu vào, lý do, người xác nhận và ngày rà soát. Nếu thông tin chưa đầy đủ, trạng thái cần được đánh dấu chưa xác minh và mức thẩm định ban đầu nên thận trọng.

## 4. Đánh giá rủi ro vốn có

Rủi ro vốn có (inherent risk) là mức rủi ro trước khi tính đến hiệu lực của các kiểm soát được áp dụng. Trong đánh giá nhà cung cấp, cần xem xét bản chất dịch vụ và mức độ phơi nhiễm mà quan hệ đó tạo ra.

### 4.1. Xác định dịch vụ và luồng dữ liệu

Trước khi gửi bảng hỏi, tổ chức cần hiểu:

- Nhà cung cấp cung cấp sản phẩm hoặc dịch vụ gì?
- Dịch vụ hỗ trợ quy trình và mục tiêu nào?
- Dữ liệu nào được thu thập, lưu, truyền, truy cập hoặc xóa?
- Dữ liệu được xử lý ở đâu và bởi những bên nào?
- Nhà cung cấp cần loại tài khoản hoặc quyền truy cập nào?
- Có kết nối từ nhà cung cấp vào hệ thống của tổ chức không?
- Dịch vụ có tích hợp với hệ thống hoặc nhà cung cấp khác không?
- Nếu dịch vụ bị gián đoạn, quy trình nào chịu ảnh hưởng và trong bao lâu?

Sơ đồ luồng dữ liệu và sơ đồ tích hợp giúp xác định ranh giới trách nhiệm. Nếu nhà cung cấp chỉ nói “dữ liệu được lưu an toàn” mà không làm rõ vị trí, quyền truy cập và bên phụ, tổ chức chưa có đủ thông tin để đánh giá.

### 4.2. Xây dựng kịch bản rủi ro

Kịch bản nên nêu điều kiện hoặc nguyên nhân, sự kiện có thể xảy ra và hệ quả đối với mục tiêu.

Ví dụ:

> Do tài khoản hỗ trợ của nhà cung cấp có quyền truy cập rộng và chưa được giới hạn theo thời gian, tài khoản có thể bị lạm dụng hoặc bị chiếm đoạt để truy cập dữ liệu khách hàng, dẫn đến tiết lộ thông tin, nghĩa vụ thông báo và ảnh hưởng niềm tin của khách hàng.

Một số kịch bản khác:

- Nhà cung cấp ngừng dịch vụ do sự cố hạ tầng, làm gián đoạn quy trình kinh doanh.
- Bên phụ của nhà cung cấp bị xâm phạm và làm lộ dữ liệu được xử lý trong chuỗi cung ứng.
- Nhà cung cấp triển khai thay đổi mà không thông báo, làm phát sinh điểm yếu hoặc ảnh hưởng tính toàn vẹn.
- Nhà cung cấp không thể cung cấp dữ liệu ở định dạng có thể di chuyển, khiến tổ chức bị khóa chặt.
- Nhà cung cấp không đáp ứng thời hạn thông báo hoặc hỗ trợ ứng phó theo cam kết.

### 4.3. Đánh giá khả năng và tác động

Đánh giá khả năng xảy ra có thể xem xét mức phơi nhiễm, mức trưởng thành kiểm soát dự kiến, lịch sử sự cố, mức độ phức tạp, quyền truy cập và phụ thuộc. Đánh giá tác động cần xem:

- Tính bảo mật, toàn vẹn và sẵn sàng của dữ liệu.
- Khả năng duy trì dịch vụ và quy trình quan trọng.
- Tác động đến khách hàng, nhân viên và đối tác.
- Nghĩa vụ pháp lý, quản lý và hợp đồng.
- Chi phí khắc phục, gián đoạn và chuyển đổi nhà cung cấp.
- Danh tiếng và niềm tin.

Không nên chấm điểm chính xác khi thiếu dữ liệu. Hãy ghi rõ giả định, mức độ không chắc chắn và thông tin cần bổ sung.

## 5. Thẩm định kiểm soát của nhà cung cấp

Thẩm định (due diligence) là quá trình thu thập và đánh giá thông tin trước khi lựa chọn hoặc tiếp tục sử dụng nhà cung cấp. Mục tiêu là xác định nhà cung cấp có năng lực và kiểm soát phù hợp với mức rủi ro hay không.

### 5.1. Các lĩnh vực thẩm định

| Lĩnh vực | Nội dung cần xem xét |
|---|---|
| Quản trị an toàn thông tin | Chính sách, vai trò, quản lý rủi ro, giám sát của lãnh đạo |
| Quản lý nhân sự | Sàng lọc phù hợp, cam kết bảo mật, đào tạo và thu hồi quyền |
| Danh tính và truy cập | Xác thực mạnh, quyền tối thiểu, tài khoản đặc quyền và rà soát |
| Bảo vệ dữ liệu | Phân loại, mã hóa, quản lý khóa, lưu giữ, xóa và chia sẻ |
| An ninh hạ tầng | Cấu hình, phân đoạn, bảo vệ thiết bị, quản lý lỗ hổng và bản vá |
| Phát triển phần mềm | Kiểm soát mã nguồn, kiểm thử bảo mật, quản lý bí mật và phát hành |
| Giám sát và ứng phó | Nhật ký, cảnh báo, điều tra, thông báo và phối hợp sự cố |
| Liên tục kinh doanh | Sao lưu, khôi phục, dự phòng, diễn tập và năng lực phục hồi |
| Nhà cung cấp phụ | Thẩm định, phê duyệt, giám sát và thông báo thay đổi |
| Tuân thủ và kiểm toán | Chứng nhận, báo cáo đảm bảo, phát hiện và hành động khắc phục |
| Tài chính và vận hành | Khả năng duy trì dịch vụ, nhân lực, hỗ trợ và kế hoạch thoát |

### 5.2. Sử dụng bảng hỏi thẩm định

Bảng hỏi giúp chuẩn hóa việc thu thập thông tin nhưng không nên chỉ dùng câu trả lời Có/Không. Câu hỏi cần yêu cầu mô tả phạm vi, cách vận hành và bằng chứng.

Ví dụ:

| Câu hỏi | Bằng chứng hoặc thông tin cần yêu cầu |
|---|---|
| Tài khoản đặc quyền được quản lý thế nào? | Quy trình cấp quyền, xác thực, nhật ký và kết quả rà soát |
| Dữ liệu của khách hàng được mã hóa ở đâu? | Phạm vi mã hóa khi truyền/lưu, cách quản lý khóa và ngoại lệ |
| Sự cố được thông báo ra sao? | Quy trình, đầu mối, mốc thời gian và ví dụ diễn tập hoặc hồ sơ đã ẩn thông tin |
| Dịch vụ được khôi phục thế nào? | Mục tiêu phục hồi, kết quả thử nghiệm và giới hạn |
| Nhà cung cấp phụ được quản lý ra sao? | Danh sách bên phụ liên quan, tiêu chí thẩm định và cơ chế thông báo |
| Phát hiện kiểm toán được xử lý thế nào? | Báo cáo, kế hoạch khắc phục, chủ sở hữu và trạng thái |

Nhà cung cấp có thể trả lời rằng họ tuân thủ một tiêu chuẩn hoặc có chứng nhận. Cần kiểm tra phạm vi chứng nhận, pháp nhân, dịch vụ, địa điểm, kỳ hiệu lực và các ngoại lệ. Chứng nhận của một bộ phận không tự động bao phủ mọi dịch vụ mà tổ chức mua.

### 5.3. Bằng chứng thẩm định

Bằng chứng có thể gồm:

- Chứng nhận hoặc báo cáo đánh giá độc lập.
- Chính sách và quy trình có liên quan.
- Sơ đồ kiến trúc, luồng dữ liệu và danh sách địa điểm xử lý.
- Mô tả kiểm soát truy cập, mã hóa, nhật ký và quản lý lỗ hổng.
- Kết quả thử khôi phục và diễn tập liên tục kinh doanh.
- Hồ sơ quản lý nhà cung cấp phụ.
- Báo cáo sự cố và hành động khắc phục đã được phép chia sẻ.
- Điều khoản hợp đồng và phụ lục bảo mật.

Đánh giá độ tin cậy của bằng chứng theo nguồn, phạm vi, thời gian, tính đầy đủ và khả năng xác minh. Bản trình bày do nhà cung cấp tự lập có thể hữu ích để hiểu mô hình, nhưng không tương đương báo cáo độc lập. Báo cáo độc lập cũng cần được đọc kỹ về kỳ đánh giá, phạm vi, ngoại lệ và ý kiến của đơn vị đánh giá.

### 5.4. Phỏng vấn và xác minh

Với nhà cung cấp có rủi ro cao, có thể cần phỏng vấn chuyên gia, yêu cầu giải thích phát hiện, xem trình diễn kiểm soát hoặc thực hiện đánh giá tại chỗ/đánh giá từ xa theo quyền hợp đồng. Cần chuẩn bị mục tiêu và phạm vi, tránh yêu cầu dữ liệu nhạy cảm không cần thiết.

Nếu không thể tiếp cận bằng chứng do hạn chế hợp đồng hoặc bảo mật, cần ghi nhận giới hạn và đánh giá ảnh hưởng. Không nên mặc định rằng nhà cung cấp có kiểm soát tốt chỉ vì họ không thể chia sẻ tài liệu.

## 6. Đánh giá hiệu lực kiểm soát và rủi ro còn lại

Sau khi xem xét kiểm soát, tổ chức đánh giá rủi ro còn lại (residual risk). Đây là mức rủi ro vẫn tồn tại sau khi tính đến các kiểm soát được triển khai và có hiệu lực.

### 6.1. Phân biệt cam kết, thiết kế và vận hành

- **Cam kết:** nhà cung cấp tuyên bố sẽ thực hiện một biện pháp trong chính sách hoặc hợp đồng.
- **Thiết kế:** biện pháp được mô tả đủ để xử lý rủi ro trong phạm vi dự kiến.
- **Triển khai:** biện pháp đã được đưa vào hệ thống và hoạt động.
- **Vận hành:** có bằng chứng cho thấy biện pháp được thực hiện nhất quán trong kỳ.
- **Hiệu lực:** kết quả cho thấy biện pháp đạt mục tiêu và giảm rủi ro như kỳ vọng.

Ví dụ, nhà cung cấp tuyên bố sao lưu hằng ngày là một thông tin về thiết kế. Báo cáo tác vụ cho thấy công việc đã chạy là bằng chứng vận hành một phần. Kết quả thử khôi phục dữ liệu trong phạm vi và thời gian mục tiêu cung cấp bằng chứng mạnh hơn về khả năng phục hồi.

### 6.2. Đánh giá rủi ro còn lại

Để đánh giá, cần:

1. Xác định kịch bản rủi ro vốn có.
2. Liệt kê kiểm soát liên quan và phạm vi áp dụng.
3. Đánh giá chất lượng bằng chứng cho từng kiểm soát.
4. Xác định khoảng trống, ngoại lệ và phụ thuộc.
5. Ước lượng mức rủi ro sau kiểm soát theo phương pháp của tổ chức.
6. So sánh với khẩu vị, ngưỡng và thẩm quyền chấp nhận.
7. Xác định hành động xử lý hoặc điều kiện giám sát.

Không nên giảm điểm rủi ro chỉ dựa trên số lượng kiểm soát. Cần xem các biện pháp có xử lý đúng nguyên nhân hoặc hệ quả, có độc lập với nhau không và có được kiểm tra hay không.

### 6.3. Ví dụ bảng đánh giá

| Kịch bản | Kiểm soát được xem xét | Khoảng trống | Rủi ro còn lại và hành động |
|---|---|---|---|
| Tài khoản hỗ trợ bị lạm dụng | MFA, quyền giới hạn, phê duyệt phiên, nhật ký | Chưa có xác nhận thời hạn thu hồi quyền | Giới hạn thời gian truy cập, yêu cầu nhật ký và xác minh thu hồi |
| Dịch vụ ngừng hoạt động | Sao lưu, dự phòng, kế hoạch khôi phục | Chưa có kết quả thử nghiệm gần đây | Yêu cầu diễn tập và báo cáo kết quả |
| Dữ liệu được chuyển cho bên phụ không rõ | Điều khoản hợp đồng, danh sách bên phụ | Danh sách chưa đầy đủ | Yêu cầu công bố bên phụ và cơ chế thông báo thay đổi |

### 6.4. Quyết định xử lý

Tùy mức rủi ro còn lại, tổ chức có thể:

- Chấp nhận nhà cung cấp và giám sát theo kế hoạch.
- Yêu cầu nhà cung cấp khắc phục trước khi triển khai.
- Bổ sung kiểm soát nội bộ để giảm phụ thuộc hoặc giới hạn quyền.
- Thay đổi phạm vi dữ liệu hoặc dịch vụ.
- Đàm phán điều khoản hoặc quyền kiểm tra bổ sung.
- Chọn nhà cung cấp khác hoặc tự thực hiện dịch vụ.
- Từ chối hoặc chấm dứt quan hệ nếu rủi ro không thể quản lý.

Quyết định chấp nhận phải do người có thẩm quyền thực hiện, có căn cứ, phạm vi, thời hạn và điều kiện. Nếu rủi ro vượt khẩu vị hoặc liên quan nghĩa vụ bắt buộc, cần chuyển cấp hoặc chọn phương án phù hợp.

## 7. Yêu cầu bảo mật trong hợp đồng

Hợp đồng là cơ chế quan trọng để chuyển kết quả thẩm định thành nghĩa vụ có thể thực thi. Điều khoản cần phù hợp loại dịch vụ, dữ liệu, quyền truy cập, mức rủi ro và luật áp dụng.

### 7.1. Các chủ đề cần xem xét

| Chủ đề | Nội dung có thể quy định |
|---|---|
| Phạm vi dịch vụ | Dịch vụ, hệ thống, dữ liệu, địa điểm và giới hạn sử dụng |
| Bảo mật thông tin | Nghĩa vụ bảo mật, mục đích xử lý và giới hạn tiết lộ |
| Quyền truy cập | Nhân sự được phép, xác thực, quyền tối thiểu và thu hồi |
| Bảo vệ dữ liệu | Mã hóa, quản lý khóa, lưu giữ, xóa và trả dữ liệu |
| Nhà cung cấp phụ | Điều kiện sử dụng, thẩm định, thông báo và trách nhiệm |
| Sự cố | Thời hạn, kênh, nội dung thông báo và phối hợp ứng phó |
| Kiểm toán và đảm bảo | Quyền nhận báo cáo, kiểm tra, đánh giá hoặc yêu cầu khắc phục |
| Liên tục kinh doanh | Mục tiêu phục hồi, sao lưu, diễn tập và phương án dự phòng |
| Quản lý thay đổi | Thông báo thay đổi quan trọng về dịch vụ, kiến trúc hoặc địa điểm |
| SLA và hỗ trợ | Mức dịch vụ, thời gian phản hồi, thời gian khắc phục và cơ chế leo thang |
| Trách nhiệm và bồi thường | Phân định trách nhiệm, giới hạn và cơ chế xử lý theo thỏa thuận |
| Chấm dứt và thoát | Hỗ trợ chuyển đổi, trả/xóa dữ liệu, thu hồi quyền và xác nhận hoàn tất |

### 7.2. Điều khoản thông báo sự cố

Điều khoản nên làm rõ loại sự cố phải thông báo, thời điểm bắt đầu tính thời hạn, đầu mối, kênh liên lạc, thông tin tối thiểu và nghĩa vụ cập nhật. Không nên chỉ ghi “thông báo kịp thời” nếu tổ chức cần thời hạn và quy trình cụ thể.

Nhà cung cấp có thể chưa biết toàn bộ phạm vi sự cố khi thông báo ban đầu. Hợp đồng có thể quy định thông tin sơ bộ và cập nhật tiếp theo, tùy yêu cầu pháp lý và thỏa thuận. Tổ chức cần kiểm tra rằng thời hạn hợp đồng không mâu thuẫn với nghĩa vụ trực tiếp của mình.

### 7.3. Quyền kiểm toán và báo cáo đảm bảo

Quyền kiểm toán cần xác định phạm vi, thông báo, bảo mật, cách tiếp cận và xử lý phát hiện. Với dịch vụ dùng chung, nhà cung cấp có thể cung cấp báo cáo đánh giá độc lập thay cho việc cho từng khách hàng kiểm tra trực tiếp. Tổ chức cần đánh giá báo cáo có bao phủ đúng dịch vụ, pháp nhân, địa điểm, kỳ và kiểm soát liên quan không.

Nếu hợp đồng không cho phép kiểm tra trực tiếp, cần có phương án đảm bảo thay thế đủ tin cậy hoặc ghi nhận giới hạn và đánh giá lại rủi ro.

## 8. Quản lý nhà cung cấp phụ và chuỗi cung ứng

Nhà cung cấp phụ có thể xử lý dữ liệu, vận hành thành phần hoặc cung cấp dịch vụ thiết yếu. Việc không biết các bên này có thể làm tổ chức đánh giá thiếu phạm vi và không nhận được thông báo khi chuỗi cung ứng thay đổi.

### 8.1. Thông tin cần xác định

- Danh sách nhà cung cấp phụ có liên quan đến dịch vụ.
- Vai trò và phần dịch vụ do từng bên thực hiện.
- Dữ liệu hoặc hệ thống mà họ có thể truy cập.
- Địa điểm xử lý hoặc lưu trữ.
- Mức độ quan trọng và khả năng thay thế.
- Kiểm soát và cơ chế thẩm định của nhà cung cấp chính.
- Cách thông báo khi thêm, thay hoặc chấm dứt nhà cung cấp phụ.

### 8.2. Phân bổ trách nhiệm

Nhà cung cấp chính thường chịu trách nhiệm theo hợp đồng về phần dịch vụ thuê phụ, nhưng tổ chức vẫn cần hiểu rủi ro và cơ chế giám sát. Cần làm rõ liệu nghĩa vụ bảo mật, thông báo sự cố, quyền kiểm tra và yêu cầu xóa dữ liệu có được chuyển tiếp phù hợp đến nhà cung cấp phụ hay không.

Không nên mặc định một chứng nhận của nhà cung cấp chính bao phủ toàn bộ chuỗi. Cần xác định phạm vi báo cáo, các bên phụ và những ngoại lệ liên quan.

### 8.3. Thay đổi nhà cung cấp phụ

Nếu nhà cung cấp thay đổi bên phụ, tổ chức cần đánh giá liệu thay đổi có làm đổi địa điểm dữ liệu, quyền truy cập, rủi ro pháp lý, kiến trúc hoặc khả năng phục hồi. Cơ chế hợp đồng nên quy định cách thông báo, thời gian phản đối hoặc yêu cầu đánh giá lại theo thỏa thuận và luật áp dụng.

## 9. Giám sát nhà cung cấp trong thời gian sử dụng

Rủi ro thay đổi trong suốt quan hệ. Nhà cung cấp có thể mua lại công ty khác, thay đổi hạ tầng, phát sinh sự cố, thay đổi nhân sự chủ chốt hoặc suy giảm năng lực. Vì vậy, cần kế hoạch giám sát tương xứng với mức rủi ro.

### 9.1. Nội dung giám sát

- Mức dịch vụ, thời gian sẵn sàng và thời gian xử lý sự cố.
- Sự cố bảo mật, thông báo và hành động khắc phục.
- Thay đổi về kiến trúc, địa điểm, dữ liệu và nhà cung cấp phụ.
- Tình trạng chứng nhận và báo cáo đánh giá độc lập.
- Phát hiện kiểm toán còn mở và thời hạn xử lý.
- Quyền truy cập của nhân sự nhà cung cấp.
- Kết quả sao lưu, khôi phục và diễn tập liên tục.
- Tình trạng tài chính, năng lực hỗ trợ và thay đổi sở hữu khi có liên quan.
- Việc thực hiện nghĩa vụ hợp đồng và yêu cầu tuân thủ.

### 9.2. Tần suất đánh giá lại

Tần suất nên dựa trên mức rủi ro và mức độ thay đổi. Ví dụ:

| Mức nhà cung cấp | Hoạt động giám sát minh họa |
|---|---|
| Cao / trọng yếu | Theo dõi chỉ số thường xuyên, rà soát bằng chứng theo quý hoặc chu kỳ phù hợp, đánh giá toàn diện hằng năm và khi có sự kiện |
| Trung bình | Rà soát theo chu kỳ định kỳ, kiểm tra báo cáo và thay đổi quan trọng |
| Thấp | Rà soát cơ bản theo chu kỳ dài hơn hoặc khi có thay đổi |

Đây là ví dụ về cách thiết kế lịch, không phải tần suất bắt buộc cho mọi tổ chức. Cần điều chỉnh theo hợp đồng, quy định, mức rủi ro và khả năng tiếp cận bằng chứng.

### 9.3. Chỉ số theo dõi

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ hành động khắc phục đúng hạn | Khả năng xử lý phát hiện | Cần kiểm tra chất lượng đóng hành động |
| Số sự cố liên quan dịch vụ | Xu hướng sự cố | Phải xét mức độ và phạm vi, không chỉ số lượng |
| Mức sẵn sàng dịch vụ | Khả năng cung cấp dịch vụ theo cam kết | Xác định cách tính và loại trừ trong SLA |
| Thời gian thông báo sự cố | Khả năng phối hợp và đáp ứng cam kết | Xác định mốc bắt đầu và mốc nhận thông báo |
| Tỷ lệ quyền truy cập được rà soát | Mức độ bao phủ rà soát | Kiểm tra danh sách tổng thể có đầy đủ không |
| Số thay đổi nhà cung cấp phụ chưa đánh giá | Rủi ro chuỗi cung ứng tồn đọng | Cần xác định mức quan trọng của từng thay đổi |
| Tình trạng báo cáo đảm bảo | Mức cập nhật của bằng chứng | Xem phạm vi, kỳ, ngoại lệ và ý kiến kiểm toán |

Chỉ số cần có nguồn, định nghĩa, ngưỡng, chủ sở hữu và hành động khi vượt ngưỡng. Một nhà cung cấp đạt SLA về thời gian hoạt động vẫn có thể có rủi ro bảo mật dữ liệu; không nên dùng một chỉ số dịch vụ để đại diện toàn bộ rủi ro.

### 9.4. Sự kiện kích hoạt đánh giá lại

Đánh giá lại ngay hoặc theo quy trình tăng cường khi:

- Xảy ra sự cố nghiêm trọng hoặc có dấu hiệu xâm phạm dữ liệu.
- Nhà cung cấp thay đổi quyền truy cập, kiến trúc, địa điểm hoặc bên phụ.
- Chứng nhận hết hạn, bị đình chỉ hoặc xuất hiện ngoại lệ nghiêm trọng.
- Nhà cung cấp không đáp ứng SLA hoặc có phát hiện lặp lại.
- Có thay đổi về pháp luật, hợp đồng hoặc loại dữ liệu.
- Tổ chức mở rộng phạm vi sử dụng dịch vụ.
- Nhà cung cấp gặp khó khăn tài chính hoặc thay đổi sở hữu có thể ảnh hưởng dịch vụ.
- Kế hoạch khôi phục hoặc thoát dịch vụ không còn khả thi.

## 10. Quản lý sự cố liên quan nhà cung cấp

Sự cố tại nhà cung cấp có thể ảnh hưởng đến tổ chức ngay cả khi hệ thống nội bộ chưa bị xâm phạm. Tổ chức cần xác định kênh liên lạc, đầu mối, cách đánh giá ảnh hưởng và cách phối hợp.

### 10.1. Chuẩn bị trước sự cố

- Ghi nhận đầu mối kỹ thuật, quản lý dịch vụ, pháp chế và ứng phó của nhà cung cấp.
- Xác định cách nhận thông báo và cơ chế xác minh.
- Làm rõ loại dữ liệu, hệ thống và khách hàng có thể bị ảnh hưởng.
- Thống nhất cách bảo toàn nhật ký và bằng chứng.
- Xác định trách nhiệm điều tra, khắc phục và truyền thông.
- Xác định nghĩa vụ thông báo cho khách hàng, đối tác hoặc cơ quan có thẩm quyền.
- Xác định phương án hạn chế truy cập hoặc ngắt kết nối khi cần.

### 10.2. Khi sự cố xảy ra

1. Tiếp nhận thông báo hoặc tín hiệu từ giám sát nội bộ.
2. Xác minh dịch vụ, dữ liệu và hệ thống bị ảnh hưởng.
3. Kích hoạt quy trình ứng phó nội bộ và đầu mối nhà cung cấp.
4. Đánh giá phạm vi, mức độ, thời gian và khả năng lan truyền.
5. Bảo toàn bằng chứng và phối hợp điều tra.
6. Thực hiện biện pháp hạn chế, khôi phục hoặc tạm ngừng tích hợp khi cần.
7. Xác định nghĩa vụ thông báo và thực hiện theo thời hạn áp dụng.
8. Theo dõi khắc phục, xác minh kết quả và đánh giá rủi ro còn lại.
9. Cập nhật hồ sơ nhà cung cấp, sổ đăng ký rủi ro và kế hoạch giám sát.

### 10.3. Sau sự cố

Đánh giá nguyên nhân, chất lượng thông báo, hiệu lực hợp đồng, khả năng phối hợp và mức độ đáp ứng của nhà cung cấp. Xác định hành động cần thiết như bổ sung kiểm soát, thay đổi điều khoản, tăng tần suất giám sát hoặc chấm dứt dịch vụ. Bài học cần được chuyển thành thay đổi cụ thể và có người chịu trách nhiệm.

## 11. Kế hoạch liên tục và thoát dịch vụ

Một nhà cung cấp có thể ngừng hoạt động, tăng giá, thay đổi điều khoản hoặc không còn đáp ứng yêu cầu. Nếu tổ chức không có phương án chuyển đổi, sự phụ thuộc có thể trở thành rủi ro nghiêm trọng.

### 11.1. Khả năng phục hồi

Đánh giá khả năng phục hồi cần xem:

- Mục tiêu thời gian khôi phục và điểm khôi phục dữ liệu có phù hợp nhu cầu không.
- Có dự phòng địa điểm, hạ tầng hoặc nhà cung cấp không.
- Kết quả thử nghiệm khôi phục có được xác minh không.
- Tổ chức có thể truy cập dữ liệu và vận hành trong tình huống nhà cung cấp gặp sự cố không.
- Có phụ thuộc vào một khu vực, nền tảng hoặc tài khoản quản trị duy nhất không.
- Cơ chế hỗ trợ khẩn cấp có hoạt động ngoài giờ không.

### 11.2. Kế hoạch thoát (exit plan)

Kế hoạch thoát mô tả cách chấm dứt quan hệ và chuyển dịch vụ sang phương án khác. Nội dung nên gồm:

- Điều kiện kích hoạt kế hoạch thoát.
- Người quyết định và người điều phối.
- Dữ liệu cần xuất, định dạng và phương thức chuyển giao.
- Thời gian, chi phí và hỗ trợ chuyển đổi.
- Cách xác minh tính đầy đủ và toàn vẹn dữ liệu.
- Thu hồi tài khoản, khóa, chứng thư và kết nối.
- Xóa dữ liệu tại nhà cung cấp và nhà cung cấp phụ theo thỏa thuận.
- Xác nhận hoàn tất và bằng chứng xóa hoặc trả dữ liệu.
- Phương án vận hành tạm thời và nhà cung cấp thay thế.

### 11.3. Tránh khóa chặt nhà cung cấp

Khóa chặt (vendor lock-in) có thể phát sinh khi dữ liệu dùng định dạng độc quyền, ứng dụng phụ thuộc API riêng, chi phí di chuyển cao hoặc nhân sự không có kỹ năng thay thế. Cần đánh giá khả năng xuất dữ liệu, khả năng tương thích, quyền sử dụng và tài liệu kỹ thuật ngay từ giai đoạn lựa chọn.

Một kế hoạch thoát trên giấy chưa đủ. Với dịch vụ trọng yếu, tổ chức nên kiểm tra khả năng xuất dữ liệu, thời gian chuyển đổi và khả năng vận hành thay thế theo mức rủi ro.

## 12. Ví dụ thực hành: đánh giá nhà cung cấp nền tảng đám mây

Một doanh nghiệp muốn sử dụng nền tảng đám mây để lưu trữ hồ sơ khách hàng và chạy ứng dụng dịch vụ. Nhà cung cấp có hạ tầng tại nhiều khu vực, cung cấp dịch vụ sao lưu và hỗ trợ kỹ thuật từ xa.

### 12.1. Phân loại ban đầu

Dịch vụ được xếp mức cao vì:

- Xử lý dữ liệu khách hàng.
- Hỗ trợ ứng dụng phục vụ hoạt động chính.
- Có nhân sự hỗ trợ có thể truy cập môi trường.
- Việc chuyển đổi nhà cung cấp có chi phí và thời gian đáng kể.
- Có nhà cung cấp phụ tham gia vào hạ tầng và hỗ trợ.

### 12.2. Kịch bản rủi ro

| Kịch bản | Nguyên nhân/điều kiện | Hệ quả |
|---|---|---|
| Truy cập trái phép dữ liệu | Tài khoản hỗ trợ có quyền rộng hoặc bị chiếm đoạt | Lộ dữ liệu, phát sinh nghĩa vụ thông báo và ảnh hưởng khách hàng |
| Gián đoạn dịch vụ | Sự cố khu vực hoặc phụ thuộc hạ tầng | Ứng dụng không sẵn sàng, gián đoạn hoạt động |
| Không khôi phục đúng hạn | Kế hoạch sao lưu hoặc thử nghiệm không phù hợp | Mất dữ liệu hoặc thời gian gián đoạn kéo dài |
| Rủi ro từ nhà cung cấp phụ | Bên phụ xử lý dữ liệu nhưng chưa được đánh giá | Mở rộng phạm vi truy cập và khó kiểm soát chuỗi cung ứng |

### 12.3. Bằng chứng cần thu thập

- Báo cáo đánh giá độc lập và phạm vi dịch vụ được bao phủ.
- Mô tả mô hình trách nhiệm chia sẻ.
- Thông tin khu vực lưu trữ và xử lý dữ liệu.
- Cơ chế quản lý danh tính, quyền hỗ trợ và nhật ký.
- Phạm vi mã hóa, quản lý khóa và xóa dữ liệu.
- Kết quả thử khôi phục và thông tin về mục tiêu phục hồi.
- Danh sách nhà cung cấp phụ có liên quan.
- Quy trình thông báo sự cố và đầu mối hỗ trợ.
- Điều khoản kiểm toán, thay đổi dịch vụ và chấm dứt.

### 12.4. Đánh giá và quyết định

Giả sử báo cáo độc lập có phạm vi phù hợp nhưng cho thấy một số kiểm soát của dịch vụ hỗ trợ từ xa nằm ngoài phạm vi đánh giá. Tổ chức cần xác minh cách nhà cung cấp kiểm soát phiên hỗ trợ, phê duyệt, thời hạn và nhật ký. Nếu bằng chứng chưa đủ, có thể yêu cầu biện pháp bổ sung như giới hạn quyền, phê duyệt từng phiên và rà soát nhật ký.

Sau khi đánh giá rủi ro còn lại, người có thẩm quyền quyết định có cho phép triển khai hay không, kèm điều kiện và lịch giám sát. Không nên phê duyệt chỉ dựa vào thương hiệu hoặc chứng nhận chung của nhà cung cấp.

### 12.5. Giám sát sau triển khai

Trong thời gian sử dụng, tổ chức theo dõi mức sẵn sàng, sự cố, thay đổi nhà cung cấp phụ, báo cáo đảm bảo và kết quả hành động khắc phục. Trước khi gia hạn, cần xem xét lại mức độ quan trọng, rủi ro còn lại, hiệu lực kiểm soát và khả năng thoát dịch vụ.

## 13. Hồ sơ và bằng chứng quản lý nhà cung cấp

Hồ sơ cần đủ để người khác hiểu vì sao nhà cung cấp được lựa chọn, rủi ro nào được xác định, ai phê duyệt và cách tổ chức giám sát.

### 13.1. Hồ sơ tối thiểu

| Hồ sơ | Nội dung |
|---|---|
| Hồ sơ nhà cung cấp | Pháp nhân, dịch vụ, đầu mối, địa điểm và bên phụ |
| Mô tả dịch vụ | Mục tiêu, phạm vi, hệ thống, dữ liệu và tích hợp |
| Phân loại rủi ro | Mức độ quan trọng và căn cứ phân loại |
| Đánh giá vốn có | Kịch bản, khả năng, tác động và giả định |
| Hồ sơ thẩm định | Bảng hỏi, tài liệu, báo cáo và phỏng vấn |
| Đánh giá kiểm soát | Thiết kế, triển khai, vận hành, ngoại lệ và giới hạn |
| Rủi ro còn lại | Kết quả đánh giá và so sánh với khẩu vị |
| Quyết định | Người phê duyệt, lý do, điều kiện và thời hạn |
| Hợp đồng | Điều khoản bảo mật, dữ liệu, SLA, sự cố và thoát dịch vụ |
| Kế hoạch giám sát | Chỉ số, tần suất, đầu mối và ngưỡng |
| Sự cố và phát hiện | Hồ sơ, nguyên nhân, hành động và xác minh |
| Gia hạn/chấm dứt | Đánh giá lại, chuyển đổi, thu hồi quyền và xử lý dữ liệu |

### 13.2. Bảo vệ hồ sơ

Hồ sơ nhà cung cấp có thể chứa báo cáo kiểm toán, sơ đồ kiến trúc, thông tin lỗ hổng, dữ liệu cá nhân và điều khoản thương mại. Cần giới hạn người truy cập, bảo vệ khi chia sẻ, xác định thời hạn lưu giữ và lưu phiên bản. Không nên gửi báo cáo bảo mật của nhà cung cấp qua kênh không được phê duyệt hoặc lưu ở kho không có kiểm soát.

## 14. Vai trò và trách nhiệm

Quản trị rủi ro nhà cung cấp cần phối hợp giữa đơn vị sử dụng dịch vụ, mua sắm, pháp chế, an toàn thông tin, công nghệ, tuân thủ và quản trị rủi ro.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Chủ sở hữu nghiệp vụ | Xác định nhu cầu, mức quan trọng và tác động nếu dịch vụ gián đoạn |
| Mua sắm | Điều phối lựa chọn, hồ sơ nhà cung cấp và quy trình thương mại |
| An toàn thông tin | Đánh giá kiểm soát, quyền truy cập, dữ liệu, sự cố và bằng chứng |
| Pháp chế/tuân thủ | Rà soát nghĩa vụ, hợp đồng, quyền kiểm tra và điều khoản thông báo |
| Công nghệ/hạ tầng | Đánh giá kiến trúc, tích hợp, cấu hình và phụ thuộc kỹ thuật |
| Chủ sở hữu rủi ro | Xem xét rủi ro còn lại và theo dõi hành động |
| Chủ sở hữu quan hệ nhà cung cấp | Theo dõi hiệu suất, thay đổi, gia hạn và chấm dứt |
| Cấp phê duyệt | Quyết định lựa chọn, chấp nhận rủi ro hoặc ngoại lệ theo thẩm quyền |

Có thể dùng RACI để xác định ai thực hiện, ai chịu trách nhiệm cuối cùng, ai được tham vấn và ai cần được thông báo. Một người có thể kiêm nhiều vai trò, nhưng cần bảo đảm các quyết định quan trọng được rà soát phù hợp và không có khoảng trống trách nhiệm.

## 15. Những lỗi thường gặp khi đánh giá rủi ro nhà cung cấp

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Chỉ đánh giá trước khi ký | Bỏ lỡ rủi ro phát sinh trong thời gian sử dụng | Thiết lập giám sát và đánh giá lại theo sự kiện |
| Dùng một bảng hỏi cho mọi nhà cung cấp | Thẩm định quá nhẹ hoặc quá nặng | Phân loại theo dữ liệu, quyền, mức quan trọng và phụ thuộc |
| Chỉ dựa vào tự khai | Có thể chấp nhận tuyên bố chưa được xác minh | Yêu cầu bằng chứng và kiểm tra phạm vi |
| Coi chứng nhận là bảo đảm toàn diện | Bỏ qua dịch vụ, địa điểm hoặc ngoại lệ ngoài phạm vi | Kiểm tra phạm vi, kỳ, pháp nhân và ngoại lệ |
| Không hiểu luồng dữ liệu | Bỏ sót bên phụ hoặc địa điểm xử lý | Yêu cầu sơ đồ dữ liệu, tích hợp và danh sách bên liên quan |
| Bỏ qua quyền truy cập hỗ trợ | Tạo đường truy cập rộng vào môi trường | Giới hạn quyền, thời gian, phê duyệt và giám sát phiên |
| Không đánh giá rủi ro còn lại | Quyết định lựa chọn thiếu căn cứ | Liên kết kiểm soát, bằng chứng, khoảng trống và khẩu vị |
| Hợp đồng thiếu điều khoản vận hành | Khó yêu cầu thông báo, kiểm tra hoặc khắc phục | Rà soát điều khoản bảo mật và dịch vụ trước khi ký |
| Không giám sát nhà cung cấp phụ | Không nhận biết thay đổi chuỗi cung ứng | Yêu cầu thông báo và đánh giá bên phụ có ý nghĩa |
| Không có kế hoạch thoát | Bị khóa chặt hoặc gián đoạn khi chấm dứt | Chuẩn bị chuyển dữ liệu, thu hồi quyền và phương án thay thế |
| Không theo dõi phát hiện | Vấn đề lặp lại hoặc quá hạn | Gán chủ sở hữu, thời hạn và xác minh hiệu lực |
| Đóng hồ sơ khi thiếu bằng chứng | Không thể chứng minh rủi ro đã được quản lý | Ghi rõ giới hạn và điều kiện còn mở |

## 16. Quy trình thực hành đánh giá nhà cung cấp

Có thể áp dụng quy trình sau cho một dịch vụ mới hoặc đánh giá lại quan hệ hiện hữu:

1. **Xác định dịch vụ:** mô tả mục tiêu, phạm vi, dữ liệu, hệ thống và người sử dụng.
2. **Lập sơ đồ phụ thuộc:** xác định kết nối, luồng dữ liệu, nhà cung cấp trực tiếp và bên phụ.
3. **Phân loại:** đánh giá mức quan trọng, quyền truy cập, dữ liệu và khả năng thay thế.
4. **Xác định kịch bản:** nêu nguyên nhân, sự kiện và hệ quả có thể xảy ra.
5. **Lập kế hoạch thẩm định:** chọn câu hỏi, bằng chứng, phỏng vấn và mức kiểm tra phù hợp.
6. **Đánh giá kiểm soát:** xem thiết kế, triển khai, vận hành và giới hạn bằng chứng.
7. **Tính rủi ro còn lại:** so sánh với khẩu vị và tiêu chí chấp nhận.
8. **Xác định xử lý:** yêu cầu khắc phục, bổ sung kiểm soát, thay đổi phạm vi hoặc từ chối.
9. **Phê duyệt và ký kết:** xác định người có thẩm quyền và đưa yêu cầu vào hợp đồng.
10. **Triển khai an toàn:** kiểm tra tích hợp, quyền truy cập, dữ liệu và cơ chế giám sát.
11. **Theo dõi:** xem chỉ số, sự cố, báo cáo và thay đổi.
12. **Đánh giá lại hoặc thoát:** rà soát khi có sự kiện, gia hạn hoặc chấm dứt.

## 17. Tự kiểm tra

### Câu hỏi 1

Một nhà cung cấp chỉ lưu trữ dữ liệu đã mã hóa và không có quyền quản trị hệ thống. Có thể mặc định nhà cung cấp có rủi ro thấp không? Vì sao?

**Gợi ý:** cần hiểu ai quản lý khóa, dữ liệu có được mã hóa trong mọi trạng thái cần thiết không, nhà cung cấp có thể truy cập siêu dữ liệu hoặc bản sao không, dịch vụ quan trọng đến mức nào và có bên phụ nào tham gia. Mã hóa không loại bỏ mọi rủi ro.

### Câu hỏi 2

Nhà cung cấp đưa ra chứng nhận an toàn thông tin còn hiệu lực. Những nội dung nào cần kiểm tra trước khi dùng chứng nhận làm bằng chứng thẩm định?

**Gợi ý:** kiểm tra pháp nhân, dịch vụ, địa điểm, phạm vi chứng nhận, tiêu chuẩn và phiên bản, tổ chức chứng nhận, kỳ hiệu lực, ngoại lệ và các hệ thống nằm ngoài phạm vi. Cần bổ sung bằng chứng cho rủi ro riêng của dịch vụ nếu chứng nhận không bao phủ.

### Câu hỏi 3

Vì sao đánh giá nhà cung cấp cần xem xét cả nhà cung cấp phụ?

**Gợi ý:** bên phụ có thể xử lý dữ liệu, vận hành thành phần thiết yếu hoặc có quyền truy cập. Thay đổi ở bên phụ có thể làm đổi địa điểm, luồng dữ liệu, mức bảo mật và khả năng phục hồi của dịch vụ chính.

### Câu hỏi 4

Một nhà cung cấp đạt SLA về thời gian sẵn sàng nhưng có phát hiện kiểm toán nghiêm trọng chưa khắc phục. Có thể kết luận rủi ro nhà cung cấp đã được quản lý tốt không?

**Gợi ý:** không. SLA chỉ phản ánh một phần hiệu suất dịch vụ. Cần đánh giá phát hiện, phạm vi, mức ảnh hưởng, kế hoạch khắc phục, bằng chứng và rủi ro còn lại.

### Bài tập thực hành

Chọn một dịch vụ giả định như nền tảng đám mây, hệ thống quản lý nhân sự, dịch vụ thanh toán hoặc đơn vị hỗ trợ kỹ thuật. Hãy lập hồ sơ đánh giá nhà cung cấp:

| Nội dung | Yêu cầu |
|---|---|
| Dịch vụ và dữ liệu | Mô tả mục tiêu, dữ liệu, hệ thống, quyền truy cập và luồng xử lý |
| Phân loại | Xác định mức rủi ro và giải thích các yếu tố quyết định |
| Kịch bản | Viết ít nhất ba kịch bản gồm nguyên nhân, sự kiện và hệ quả |
| Thẩm định | Chuẩn bị câu hỏi và bằng chứng cho các lĩnh vực kiểm soát trọng yếu |
| Rủi ro còn lại | Ghi khoảng trống, giả định và mức rủi ro sau kiểm soát |
| Hợp đồng | Nêu điều khoản cần có về dữ liệu, sự cố, kiểm tra, bên phụ và thoát dịch vụ |
| Giám sát | Chọn chỉ số, tần suất và sự kiện kích hoạt đánh giá lại |
| Quyết định | Đề xuất chấp nhận có điều kiện, yêu cầu khắc phục hoặc phương án khác |

Sau khi hoàn thành, nhờ một người khác đọc hồ sơ và trả lời: tổ chức đang mua dịch vụ gì, dữ liệu và quyền nào được chia sẻ, rủi ro chính là gì, bằng chứng nào hỗ trợ đánh giá, ai chịu trách nhiệm và điều kiện nào làm phải đánh giá lại? Nếu chưa trả lời được, hãy bổ sung thông tin trước khi đề xuất phê duyệt.

## Ghi nhớ

Vendor risk assessment giúp tổ chức hiểu và quản lý rủi ro phát sinh từ việc sử dụng sản phẩm, dịch vụ và năng lực của bên ngoài. Đánh giá cần bắt đầu từ dịch vụ, dữ liệu, quyền truy cập và phụ thuộc; phân loại nhà cung cấp theo mức quan trọng; thẩm định kiểm soát bằng bằng chứng; đánh giá rủi ro còn lại; đưa yêu cầu vào hợp đồng; và giám sát trong toàn bộ vòng đời. Nhà cung cấp phụ, sự cố, thay đổi dịch vụ và khả năng thoát đều cần được xem xét. Thuê ngoài không làm mất trách nhiệm quản trị rủi ro của tổ chức.
