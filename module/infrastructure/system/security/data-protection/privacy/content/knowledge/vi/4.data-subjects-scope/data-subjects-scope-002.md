# Người dùng, khách hàng, nhân viên và đối tác

**Chương:** Chủ thể và phạm vi dữ liệu  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một hệ thống có thể xử lý dữ liệu của nhiều nhóm người cùng lúc: người thử ứng dụng, khách hàng thanh toán dịch vụ, nhân viên vận hành và người liên hệ tại doanh nghiệp đối tác. Mỗi nhóm tương tác với hệ thống vì những lý do khác nhau; một cá nhân thậm chí có thể thuộc nhiều nhóm. Nếu chỉ gắn nhãn chung là “dữ liệu người dùng”, tổ chức dễ bỏ sót mục đích xử lý, chính sách lưu giữ, quyền truy cập và kênh tiếp nhận yêu cầu phù hợp.

Bài này tập trung vào **ai là người mà dữ liệu đang nói đến**, phạm vi thông tin của họ xuất hiện ở đâu và cách chuyển việc phân loại thành quyết định bảo vệ quyền riêng tư trong thiết kế, vận hành và chia sẻ dữ liệu.

> **Lưu ý pháp lý:** Danh mục chủ thể, vai trò của tổ chức, căn cứ xử lý và nghĩa vụ cụ thể phụ thuộc pháp luật áp dụng, quan hệ hợp đồng và thực tế xử lý. Những phân loại trong bài là khung thực hành; không nên suy ra rằng mọi người dùng đều là khách hàng, mọi đối tác đều là bên xử lý dữ liệu, hoặc mọi yêu cầu xóa đều có thể thực hiện ngay không có ngoại lệ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt các nhóm **người dùng**, **khách hàng**, **nhân viên** và **người thuộc tổ chức đối tác** khi kiểm kê dữ liệu cá nhân.
2. Nhận ra sự khác biệt giữa **chủ thể dữ liệu là cá nhân** với **vai trò của tổ chức** quyết định hoặc thực hiện hoạt động xử lý.
3. Xác định các loại dữ liệu, mục đích, điểm thu thập và rủi ro thường gặp ở từng nhóm.
4. Phân tích tình huống một người vừa là nhân viên, vừa là khách hàng hoặc người dùng; tránh dùng dữ liệu sai mục đích khi liên kết hồ sơ.
5. Đề xuất cách thông báo, phân quyền, chia sẻ, lưu giữ, xóa và đáp ứng yêu cầu của các nhóm chủ thể theo nguyên tắc Privacy by Design.

## 2. Trước hết, “chủ thể dữ liệu” là ai?

**Chủ thể dữ liệu (data subject)** là **cá nhân** mà dữ liệu cá nhân đang được xử lý liên quan đến. Một người không cần tự đăng ký tài khoản hay có hợp đồng trực tiếp với tổ chức mới có thể trở thành chủ thể dữ liệu. Ví dụ, nhật ký truy cập website của khách vãng lai, thông tin ứng viên trong hồ sơ tuyển dụng hoặc tên người liên hệ trong hợp đồng nhà cung cấp đều có thể liên quan đến cá nhân.

Ba lớp khái niệm cần tách rõ:

| Lớp phân loại | Câu hỏi | Ví dụ |
|---|---|---|
| **Nhóm chủ thể dữ liệu** | Dữ liệu nói về **ai**? | Khách truy cập, học viên, người mua, ứng viên, nhân viên, người liên hệ của đối tác. |
| **Vai trò của tổ chức trong xử lý** | **Ai quyết định mục đích và cách xử lý**, ai xử lý theo chỉ dẫn? | Đơn vị vận hành nền tảng, khách hàng doanh nghiệp, nhà cung cấp hạ tầng, đơn vị phân tích. |
| **Vai trò nghiệp vụ của một người** | Người đó **làm gì trong sản phẩm hoặc quan hệ kinh doanh**? | Học viên, quản trị viên doanh nghiệp, nhân viên hỗ trợ, giảng viên, đại diện mua hàng. |

Một doanh nghiệp có thể là **khách hàng** trong hợp đồng dịch vụ, nhưng bản thân pháp nhân không phải cá nhân để được đồng nhất với chủ thể dữ liệu. Trong hồ sơ giao dịch với doanh nghiệp đó, họ tên, email công việc, số điện thoại cá nhân và hoạt động của người đại diện vẫn có thể là dữ liệu cá nhân.

Tương tự, một công ty **đối tác** có thể giữ vai trò bên xử lý dữ liệu hoặc bên kiểm soát dữ liệu, nhưng người lao động của công ty đó vẫn là **chủ thể dữ liệu** đối với thông tin về chính họ. Không nên trộn nhóm đối tượng với vai trò pháp lý.

### Người dùng, khách hàng, nhân viên và đối tác có loại trừ nhau không?

**Không.** Đây là các nhãn theo **mối quan hệ hoặc ngữ cảnh**, không phải bốn tập hợp tách biệt hoàn toàn:

- Một nhân viên tự mua khóa học cho bản thân vừa là **nhân viên** trong hệ thống nhân sự vừa là **khách hàng cá nhân** trong hệ thống bán hàng.
- Một quản trị viên khách hàng doanh nghiệp vừa là **người dùng** đăng nhập nền tảng vừa là **người liên hệ của khách hàng** trong hệ thống chăm sóc tài khoản.
- Một chuyên gia hợp đồng thuộc công ty cung ứng vừa là **người thuộc đối tác** vừa có quyền **người dùng quản trị** nếu được cấp tài khoản làm việc.
- Người truy cập trang giới thiệu chưa tạo tài khoản vẫn có thể là **người dùng/khách truy cập** theo nghĩa xử lý dữ liệu hành vi và thiết bị.

Nhận biết nhiều ngữ cảnh giúp xác định đúng mục đích, quyền truy cập, thời hạn lưu và nguồn xử lý yêu cầu. Không được mặc nhiên sử dụng dữ liệu ở ngữ cảnh này cho mục đích của ngữ cảnh khác.

## 3. Nhóm người dùng: khách truy cập, tài khoản và người sử dụng thực tế

**Người dùng (user)** là người tương tác với sản phẩm hoặc dịch vụ. Họ có thể là khách truy cập ẩn danh theo giao diện, người đăng ký tài khoản, học viên được công ty cấp chỗ học, người dùng thử hoặc quản trị viên.

| Phân nhóm | Điểm tiếp xúc với dữ liệu | Ví dụ dữ liệu có thể phát sinh | Điều cần chú ý |
|---|---|---|---|
| **Khách truy cập** | Website, ứng dụng, trang đích, biểu mẫu liên hệ. | IP, cookie, mã thiết bị, đường dẫn, thời điểm truy cập, thông tin tự nhập. | Không đăng nhập không có nghĩa là không thể nhận diện gián tiếp. |
| **Người đăng ký / người dùng thử** | Đăng ký, kích hoạt, thử tính năng, liên hệ hỗ trợ. | Email, tên hiển thị, mã tài khoản, lịch sử dùng thử, nội dung trao đổi. | Phân biệt dữ liệu cần để vận hành thử với dữ liệu muốn dùng cho quảng cáo. |
| **Người dùng đã xác thực** | Đăng nhập, học bài, thi, lưu tiến độ, cấu hình hồ sơ. | ID người dùng, tiến độ, kết quả kiểm tra, lịch sử thao tác, cài đặt riêng tư. | Gắn đúng người, hạn chế truy cập kết quả và điều chỉnh thời hạn lưu theo mục đích. |
| **Người dùng được tổ chức cấp quyền** | Tài khoản trong một tenant/doanh nghiệp. | Email công việc, lớp học, khóa được phân công, trạng thái hoàn thành. | Có thể đồng thời là dữ liệu của nhân viên khách hàng doanh nghiệp; phải xét vai trò các bên. |
| **Người dùng có quyền quản trị** | Quản lý lớp, người học, phân quyền hoặc báo cáo. | Tài khoản quản trị, nhật ký thao tác, danh sách người bị tác động. | Quyền quản trị không đồng nghĩa được xem mọi dữ liệu cho mọi mục đích. |

**Ví dụ:** khách truy cập bấm vào trang khóa học rồi rời đi. Hệ thống lưu mã cookie cố định và sự kiện xem trang. Nếu mã đó cho phép theo dõi người này qua nhiều lần truy cập hoặc liên kết với tài khoản khi họ đăng nhập sau đó, dữ liệu có thể là dữ liệu cá nhân dù lúc đầu không có tên.

### Mục đích cần phân biệt ở nhóm người dùng

- **Vận hành dịch vụ:** xác thực, quản lý tiến độ, lưu lựa chọn khóa học, đồng bộ tài khoản.
- **Bảo đảm an toàn:** phát hiện truy cập bất thường, chống gian lận hoặc lạm dụng, điều tra sự cố khi cần.
- **Hỗ trợ người dùng:** tiếp nhận ticket và xử lý vấn đề phát sinh.
- **Phân tích trải nghiệm:** đo hiệu quả tính năng, tìm lỗi, cải thiện luồng học.
- **Cá nhân hóa và tiếp thị:** đưa gợi ý khóa học, gửi nội dung quảng bá hoặc xây dựng nhóm đối tượng.

Những mục đích này không tự động dùng cùng một căn cứ xử lý, phạm vi dữ liệu, thời gian lưu hoặc cơ chế lựa chọn. Khi tích hợp công cụ theo dõi mới, cần xác định rõ nó ghi sự kiện nào, có kết hợp với danh tính hay không và bên cung cấp công cụ có dùng dữ liệu cho mục đích riêng không.

## 4. Nhóm khách hàng: cá nhân mua hàng, khách hàng doanh nghiệp và người thanh toán

**Khách hàng (customer)** là bên tham gia quan hệ mua, thuê, sử dụng dịch vụ hoặc chịu trách nhiệm thanh toán theo mô hình kinh doanh. Người dùng sản phẩm và khách hàng có thể là cùng một người, hai người khác nhau, hoặc một tổ chức và nhiều cá nhân.

### B2C: khách hàng cá nhân

Trong mô hình bán khóa học trực tiếp, người mua có thể đồng thời là người học. Dữ liệu thường xuất hiện trong các hoạt động:

| Hoạt động | Nhóm dữ liệu minh họa | Vấn đề quyền riêng tư cần xem |
|---|---|---|
| Tạo đơn hàng | Tên, liên hệ, khóa mua, mã đơn, trạng thái thanh toán. | Giảm trường biểu mẫu; tách dữ liệu học tập khỏi dữ liệu thanh toán khi không cần nối. |
| Thanh toán / hoàn tiền | Thông tin thanh toán cần thiết, tham chiếu giao dịch, chứng từ. | Chỉ lưu thông tin mà đơn vị có vai trò và nhu cầu hợp lệ; tránh tự lưu dữ liệu thẻ không cần thiết. |
| Chăm sóc khách hàng | Email liên hệ, yêu cầu hỗ trợ, lịch sử giải quyết. | Ticket có thể chứa dữ liệu người khác hoặc dữ liệu nhạy cảm do khách tự cung cấp. |
| Quản lý gói dịch vụ | Gói mua, ngày hết hạn, quyền truy cập, thay đổi gói. | Phân biệt nghĩa vụ phục vụ hợp đồng với hoạt động tiếp thị mở rộng. |

Không nên suy ra rằng vì khách đã mua một khóa học thì họ chấp thuận nhận mọi bản tin quảng cáo, bị theo dõi hành vi trên các website khác hoặc được công khai kết quả học.

### B2B: khách hàng là doanh nghiệp

Doanh nghiệp A mua 200 tài khoản cho nhân viên học. Khi đó:

1. **Doanh nghiệp A** là khách hàng theo hợp đồng.
2. **Người mua/đầu mối quản lý hợp đồng** có dữ liệu liên hệ cá nhân trong CRM, email và hồ sơ giao dịch.
3. **200 nhân viên được cấp tài khoản** là người dùng và cũng là các chủ thể dữ liệu của lịch sử học.
4. **Quản trị viên của doanh nghiệp A** có thể truy cập một số thông tin người học theo vai trò được xác định.
5. **Bên vận hành nền tảng** xử lý dữ liệu theo các mục đích và vai trò thực tế của từng hoạt động.

Đây không phải quan hệ dữ liệu một chiều. Một hoạt động, chẳng hạn quản lý hợp đồng với nhân sự phụ trách mua hàng, có thể khác về mục đích và vai trò xử lý so với việc lưu tiến độ học của nhân viên theo chỉ dẫn của doanh nghiệp A.

**Điểm thiết kế quan trọng:** cần xác định doanh nghiệp có được xem báo cáo **cấp cá nhân** hay chỉ báo cáo **tổng hợp**. Việc tổ chức trả tiền cho tài khoản không tự động giải quyết tất cả câu hỏi về căn cứ, minh bạch, mục đích và phạm vi truy cập vào kết quả hoặc hành vi của nhân viên.

## 5. Nhóm nhân viên: ứng viên, người lao động và người đã nghỉ việc

**Nhân viên (employee)** trong phạm vi quyền riêng tư thường phải được xem xuyên suốt mối quan hệ công việc: từ tuyển dụng, tiếp nhận, sử dụng hệ thống nội bộ đến kết thúc hợp đồng. Tùy bối cảnh còn có người thực tập, cộng tác viên, nhân viên thuê ngoài hoặc chuyên gia làm việc theo hợp đồng.

| Giai đoạn | Dữ liệu thường gặp | Mục đích chính | Rủi ro cần lưu ý |
|---|---|---|---|
| **Ứng tuyển** | CV, liên hệ, lịch phỏng vấn, ghi chú đánh giá, tài liệu ứng viên tự cung cấp. | Xét tuyển và liên hệ. | Thu thập thông tin không liên quan vị trí; giữ hồ sơ vô thời hạn; chia sẻ đánh giá sai phạm vi. |
| **Tiếp nhận** | Thông tin định danh cần thiết, hồ sơ nhân sự, tài khoản công việc, lựa chọn phúc lợi. | Thiết lập quan hệ lao động và quyền truy cập. | Nhập thông tin trùng lặp; cấp quyền quá rộng; thu dữ liệu ngoài nhu cầu hợp lệ. |
| **Làm việc** | Lương, chấm công, lịch làm việc, đánh giá hiệu suất, hoạt động tài khoản công ty, yêu cầu hỗ trợ CNTT. | Quản trị nhân sự, vận hành, an toàn và thực hiện nghĩa vụ liên quan. | Giám sát quá mức, kết hợp log với đánh giá cá nhân ngoài mục đích đã xác định. |
| **Phát triển** | Kết quả đào tạo nội bộ, chứng nhận, phản hồi năng lực. | Lập kế hoạch đào tạo và nâng cao kỹ năng. | Công khai điểm số hoặc nhận xét cá nhân cho người không cần biết. |
| **Nghỉ việc** | Biên bản bàn giao, trạng thái quyền truy cập, hồ sơ nghĩa vụ còn tồn tại. | Hoàn tất quan hệ công việc, tuân thủ nghĩa vụ giữ hồ sơ, điều tra hợp lệ nếu có. | Tài khoản vẫn hoạt động; hồ sơ giữ quá lâu; xóa sai dữ liệu cần giữ hợp lệ. |

### Vì sao dữ liệu nhân viên cần được xem riêng?

Trong quan hệ công việc, nhân viên có thể khó từ chối một yêu cầu từ người sử dụng lao động. Vì thế **không nên mặc định sự đồng ý luôn là căn cứ phù hợp cho mọi hoạt động xử lý dữ liệu nhân sự**. Cần đánh giá các điều kiện của quy định áp dụng, tính cần thiết và các lựa chọn thực tế. Khi một hoạt động cần sự đồng ý, sự tự nguyện và khả năng từ chối/rút lại phải được xem xét nghiêm túc.

**Ví dụ về giám sát:** ghi nhật ký đăng nhập nhằm phát hiện tài khoản bị chiếm quyền có mục đích an toàn thông tin. Dùng cùng nhật ký ấy để tự động chấm điểm năng suất nhân viên là **một cách sử dụng khác** cần đánh giá riêng về mục đích, căn cứ, độ chính xác, tác động và minh bạch. Không thể chỉ dựa vào việc “log đã có sẵn”.

Thông tin về sức khỏe, hoàn cảnh riêng tư, người thân, sinh trắc học hoặc hoạt động giám sát chi tiết có thể làm tăng rủi ro. Cần giới hạn người tiếp cận, tách trường nhạy cảm khi phù hợp, thiết lập thời hạn lưu và cơ chế kiểm soát sử dụng ngoài mục đích.

## 6. Nhóm đối tác: thông tin về tổ chức và về những người làm việc cho tổ chức

**Đối tác (partner)** trong kinh doanh có thể là nhà cung cấp, nhà phân phối, khách hàng tích hợp hệ thống, đơn vị tư vấn, cộng tác viên hoặc một bên cùng triển khai dịch vụ. Trong quan hệ quyền riêng tư, phải hỏi **dữ liệu đang nói về người nào** và **đối tác thực sự xử lý dữ liệu với vai trò gì**.

### Dữ liệu cá nhân về người thuộc đối tác

Ví dụ dữ liệu có thể xuất hiện:

- Họ tên, chức danh, email công việc, số điện thoại của đầu mối hợp đồng.
- Tài khoản đối tác được cấp quyền truy cập portal, lịch sử đăng nhập và nhật ký thao tác.
- Thông tin người giao hàng, chuyên gia triển khai, người nhận hỗ trợ kỹ thuật hoặc người tham gia cuộc họp.
- Hình ảnh, giọng nói, biên bản phỏng vấn và nhận xét cá nhân trong quá trình đánh giá nhà cung cấp, nếu có.

Hợp đồng ký với **Công ty B** không làm họ tên, email hoặc hoạt động của **chị M là người liên hệ tại B** trở thành “dữ liệu của pháp nhân” không liên quan đến cá nhân. Ngược lại, tên doanh nghiệp, doanh thu công ty và điều khoản thương mại không mặc nhiên là dữ liệu cá nhân nếu không liên quan hoặc dẫn đến khả năng nhận diện một người theo bối cảnh.

### Đối tác nhận hoặc xử lý dữ liệu của nhóm khác

Một đối tác có thể còn **nhận dữ liệu người dùng, khách hàng hoặc nhân viên** để cung cấp dịch vụ:

| Tình huống | Vai trò cần xem xét | Câu hỏi trọng tâm |
|---|---|---|
| Nhà cung cấp hạ tầng lưu dữ liệu học viên theo chỉ dẫn | Có thể là **bên xử lý dữ liệu (processor)** đối với hoạt động lưu trữ đó. | Phạm vi chỉ dẫn, biện pháp bảo vệ, nhà thầu phụ, xóa/trả dữ liệu khi chấm dứt hợp đồng? |
| Đối tác tiếp thị tự chọn nhóm đối tượng và mục tiêu quảng cáo của mình | Có thể là **bên kiểm soát dữ liệu độc lập (controller)** đối với hoạt động tự quyết định. | Dữ liệu được chia sẻ với căn cứ nào, thông báo ra sao, quyền của cá nhân được xử lý thế nào? |
| Hai bên cùng quyết định mục đích và phương thức cốt lõi của một chương trình | Có thể phát sinh **đồng kiểm soát** trong hệ thống pháp luật công nhận quan hệ này. | Ai chịu trách nhiệm cho từng hoạt động, kênh thực hiện quyền và nghĩa vụ minh bạch? |
| Nhà cung cấp có hai hoạt động: lưu dữ liệu hộ khách và tự quản lý tài khoản thanh toán | Có thể có **nhiều vai trò tùy hoạt động**. | Đâu là dữ liệu xử lý theo chỉ dẫn, đâu là dữ liệu phục vụ mục đích riêng của nhà cung cấp? |

**Bên kiểm soát dữ liệu** quyết định mục đích và phương thức xử lý thiết yếu; **bên xử lý dữ liệu** xử lý theo chỉ dẫn của bên kiểm soát trong phạm vi liên quan. Tên gọi “partner”, “vendor” hoặc “service provider” trên hợp đồng không đủ để kết luận vai trò pháp lý. Phải xem hoạt động và quyền quyết định thực tế.

Trong quan hệ với bên xử lý, tổ chức thường cần các điều khoản phù hợp về phạm vi xử lý, bảo mật, nhà thầu phụ, hỗ trợ đáp ứng quyền, quản lý sự cố, việc xóa hoặc hoàn trả dữ liệu và luồng chuyển qua các quốc gia nếu có. Chi tiết nghĩa vụ phụ thuộc quy định và thỏa thuận áp dụng.

## 7. Ma trận tổng hợp bốn nhóm đối tượng

| Nhóm | Ai thường là chủ thể dữ liệu? | Nguồn thu / hệ thống thường gặp | Mục đích tiêu biểu | Điều dễ bỏ sót |
|---|---|---|---|---|
| **Người dùng** | Khách truy cập, tài khoản đăng ký, học viên, người quản trị sản phẩm. | Website, mobile app, dịch vụ đăng nhập, log, phân tích hành vi. | Cung cấp chức năng, an toàn, hỗ trợ, gợi ý, phân tích. | Dữ liệu nhận diện gián tiếp, cookie, kết quả suy luận và tài khoản được công ty khác cấp. |
| **Khách hàng** | Người mua cá nhân, người thanh toán, đầu mối khách hàng doanh nghiệp. | CRM, hợp đồng, đơn hàng, thanh toán, chăm sóc khách hàng. | Bán hàng, thực hiện hợp đồng, hóa đơn, hỗ trợ, quản lý quan hệ. | Không phải người thanh toán luôn là người dùng; dữ liệu giao dịch có thể phải giữ theo nghĩa vụ riêng. |
| **Nhân viên** | Ứng viên, nhân viên hiện tại/cũ, người thực tập hoặc làm việc theo hợp đồng tùy quan hệ. | ATS, HRIS, bảng lương, quản lý thiết bị, chấm công, LMS nội bộ. | Tuyển dụng, quan hệ lao động, đào tạo, an toàn, thực hiện nghĩa vụ. | Sự mất cân bằng quyền lực khi lấy đồng ý; dữ liệu đánh giá và giám sát; hồ sơ sau nghỉ việc. |
| **Người thuộc đối tác** | Người liên hệ, đại diện, kỹ thuật viên, nhân sự nhà cung cấp hoặc nhà phân phối. | Portal đối tác, email, hợp đồng, hệ thống cấp quyền, ticket, lịch họp. | Quản lý hợp tác, liên hệ, triển khai, an toàn truy cập. | Thông tin email công việc vẫn có thể là dữ liệu cá nhân; đối tác cũng có thể xử lý dữ liệu của các nhóm khác. |

Ma trận giúp định vị **chủ thể**, chưa đủ để kết luận **căn cứ xử lý** hay **vai trò controller/processor**. Hai kết luận này phải thực hiện ở cấp **hoạt động xử lý và mục đích cụ thể**.

## 8. Một cá nhân có nhiều vai trò: vấn đề liên kết danh tính

Giả sử anh Nam làm việc cho khách hàng doanh nghiệp A và được cấp tài khoản học. Ngoài giờ, anh Nam tự mua một khóa học riêng bằng cùng địa chỉ email; sau đó anh chuyển sang làm nhà thầu triển khai dịch vụ cho đơn vị vận hành nền tảng.

Trong ba ngữ cảnh có thể tồn tại ba hồ sơ:

~~~text
Hồ sơ 1 — Người học thuộc doanh nghiệp A
  subject: Nam
  context: corporate_learning
  data: tiến độ khóa do A phân công
  purpose: cung cấp đào tạo theo chương trình A

Hồ sơ 2 — Khách hàng cá nhân
  subject: Nam
  context: personal_purchase
  data: đơn hàng, khóa tự mua, yêu cầu hỗ trợ
  purpose: cung cấp khóa cá nhân và giao dịch

Hồ sơ 3 — Người thuộc đối tác triển khai
  subject: Nam
  context: vendor_access
  data: quyền truy cập, nhật ký quản trị, đầu mối hợp đồng
  purpose: quản lý công việc triển khai và an toàn hệ thống
~~~

Các hồ sơ có thể dùng cùng email hoặc định danh kỹ thuật nhưng **khác mục đích, khác bên có quyền truy cập, khác thời hạn lưu và khác chế độ báo cáo**.

Những lỗi thường gặp khi gộp hồ sơ:

- Báo cáo gửi cho quản trị viên doanh nghiệp A vô tình chứa tiến độ khóa Nam **tự mua**.
- Hệ thống CRM dùng thông tin về thành tích học nội bộ của Nam để gửi đề nghị bán hàng không có cơ sở phù hợp.
- Khi Nam ngừng làm nhà thầu, quy trình vô hiệu hóa tài khoản đối tác lại xóa nhầm tài khoản học cá nhân.
- Yêu cầu truy cập dữ liệu từ Nam chỉ tìm trong bảng \`users\`, bỏ sót hệ thống HR, hợp đồng hoặc log.

**Nguyên tắc thiết kế:** liên kết danh tính chỉ khi có mục đích rõ ràng, căn cứ phù hợp, kiểm soát truy cập theo **ngữ cảnh** và biện pháp ngăn dữ liệu chảy sang ngữ cảnh không liên quan. Cần phân biệt một người có nhiều **vai trò** với một tài khoản có nhiều **quyền**.

### Ví dụ cấu trúc phân loại

Một mô hình metadata đơn giản có thể được biểu diễn:

~~~json
{
  "subject_key": "subj_7d9c",
  "relationship": "enterprise_learner",
  "processing_context": "tenant_a_training",
  "purpose": "deliver_assigned_courses",
  "data_categories": ["account", "learning_progress"],
  "authorized_audience": ["subject", "authorized_tenant_admin"],
  "retention_rule": "review_against_policy",
  "rights_contact": "privacy_contact_for_this_context"
}
~~~

Đây là mô hình minh họa cách gắn **ngữ cảnh xử lý** với dữ liệu, không phải hợp đồng hay cấu hình tuân thủ hoàn chỉnh. \`subject_key\` có thể vẫn là dữ liệu cá nhân nếu liên kết được với Nam; gán mã ngẫu nhiên không tự biến hồ sơ thành ẩn danh. Cần xác định cụ thể phạm vi báo cáo, thời hạn và vai trò từng bên trong sản phẩm thực tế.

## 9. Vòng đời dữ liệu theo từng nhóm: cùng nguyên tắc, khác chi tiết

~~~mermaid
flowchart LR
    A["Xác định nhóm chủ thể và ngữ cảnh"] --> B["Mục đích, căn cứ, thông báo"]
    B --> C["Thu dữ liệu tối thiểu"]
    C --> D["Dùng và phân quyền theo ngữ cảnh"]
    D --> E["Chia sẻ có kiểm soát"]
    E --> F["Rà soát thời hạn lưu"]
    F --> G["Xóa / hủy / ẩn danh khi phù hợp"]
    D --> H["Tiếp nhận và xử lý yêu cầu của cá nhân"]
    H --> F
~~~

### Xác định mục đích và giảm thiểu thu thập

**Người dùng:** để lưu tiến độ học, hệ thống thường cần mã học viên và trạng thái bài học; không mặc nhiên cần địa chỉ nhà, ngày sinh hoặc vị trí chính xác.  
**Khách hàng:** để xử lý đơn hàng, chỉ lấy dữ liệu giao dịch và thông tin liên hệ cần thiết; tránh truyền toàn bộ dữ liệu thanh toán sang hệ thống gợi ý.  
**Nhân viên:** trong tuyển dụng, không yêu cầu những thông tin đời sống riêng tư không liên quan đến việc xét tuyển nếu không có yêu cầu hợp lệ.  
**Người thuộc đối tác:** để cấp quyền truy cập portal, chỉ thu thông tin xác định tài khoản và quyền nhiệm vụ; không tự thu dữ liệu cá nhân của toàn bộ nhân sự đối tác.

### Thông báo minh bạch đúng thời điểm

Một thông báo quyền riêng tư hữu ích cần trả lời: ai xử lý, nhóm thông tin nào, mục đích, căn cứ theo quy định áp dụng, nguồn thu khi phù hợp, bên nhận hoặc nhóm bên nhận, thời hạn hoặc tiêu chí lưu, quyền của cá nhân và kênh liên hệ. Cách trình bày cần phù hợp với từng quan hệ:

| Nhóm | Điểm đặt thông báo hợp lý |
|---|---|
| Người dùng | Khi đăng ký, lần đầu dùng tính năng thu dữ liệu mới, tại cài đặt riêng tư hoặc trang cung cấp thông tin truy cập. |
| Khách hàng | Trong quy trình đặt hàng, hợp đồng, biểu mẫu tư vấn hoặc tương tác với CRM. |
| Nhân viên / ứng viên | Trên biểu mẫu tuyển dụng, tài liệu tiếp nhận, chính sách nội bộ hoặc trước khi triển khai hoạt động giám sát mới. |
| Người thuộc đối tác | Khi điền thông tin liên hệ, nhận tài khoản portal, ký kết hoặc trao đổi về việc xử lý dữ liệu trong quá trình hợp tác. |

**Thông báo** và **đồng ý** là hai khái niệm khác nhau. Việc công bố chính sách không tự chứng minh đã nhận được sự đồng ý hợp lệ khi cần có sự đồng ý. Ngược lại, không phải mọi hoạt động xử lý đều có cùng yêu cầu về đồng ý; phải xác định căn cứ và điều kiện tương ứng.

### Chia sẻ, truy cập và lưu giữ

| Nhóm | Quyền truy cập cần giới hạn | Ví dụ quy tắc lưu giữ cần thiết kế |
|---|---|---|
| Người dùng | Học viên chỉ xem dữ liệu của mình; nhân sự hỗ trợ xem đúng trường cần xử lý; quản trị viên tenant chỉ thấy dữ liệu thuộc tenant và phạm vi quyền. | Sự kiện truy cập, tiến độ học và ticket hỗ trợ có thể có thời hạn khác nhau. |
| Khách hàng | Nhân viên kế toán xem dữ liệu thanh toán; nhân viên chăm sóc xem hồ sơ giao dịch theo nhiệm vụ. | Bản ghi giao dịch có thể chịu nghĩa vụ lưu riêng; dữ liệu tiếp thị nên có quy tắc ngừng sử dụng và xóa khác. |
| Nhân viên | HR xem hồ sơ nhân sự; quản lý chỉ xem phần cần cho công việc; bộ phận kỹ thuật không mặc nhiên có quyền xem dữ liệu sức khỏe. | Hồ sơ ứng viên không trúng tuyển, bảng lương và log bảo mật cần tiêu chí lưu riêng. |
| Người thuộc đối tác | Tài khoản nhà cung cấp bị giới hạn theo dự án, hệ thống và thời gian được giao nhiệm vụ. | Thu hồi quyền khi kết thúc hợp tác; rà soát thời hạn lưu biên bản, liên hệ và log truy cập. |

Chính sách phải tính đến bản sao dữ liệu ở hệ thống phân tích, bộ nhớ đệm, bản xuất, công cụ hỗ trợ, nhà cung cấp và bản sao lưu. **Xóa một tài khoản hiển thị trên giao diện** không tự động có nghĩa là mọi dữ liệu liên quan đã được xử lý theo yêu cầu hợp lệ.

## 10. Quyền của chủ thể dữ liệu: một yêu cầu có thể đi qua nhiều hệ thống

Các quyền có thể bao gồm được thông tin, truy cập, chỉnh sửa, yêu cầu xóa, rút lại sự đồng ý, phản đối/hạn chế xử lý hoặc nhận/chuyển dữ liệu theo phạm vi pháp luật. **Loại quyền, điều kiện áp dụng, giới hạn, trường hợp ngoại lệ và thời hạn xử lý** phụ thuộc quy định liên quan.

Một yêu cầu cần được xử lý theo **dữ liệu của người yêu cầu**, không đơn thuần theo nhãn “khách hàng” hay “nhân viên”. Ví dụ, một nhân viên có tài khoản học cá nhân có thể có dữ liệu ở nhiều ngữ cảnh, và mỗi ngữ cảnh có đầu mối cùng căn cứ lưu giữ khác nhau.

Quy trình thực hành:

1. **Tiếp nhận** qua kênh phù hợp và ghi nhận loại quyền yêu cầu.
2. **Xác minh danh tính tương xứng**; không thu giấy tờ nhạy cảm hơn mức cần thiết chỉ để xử lý một yêu cầu đơn giản.
3. **Xác định các ngữ cảnh liên quan**: tài khoản học, CRM, HR, portal đối tác, nhật ký, kho phân tích.
4. **Xác định trách nhiệm các bên**: bên nào quyết định, bên nào phải hỗ trợ theo thỏa thuận, bên nào có nghĩa vụ phản hồi.
5. **Đánh giá phạm vi, căn cứ và ngoại lệ** đối với từng nhóm dữ liệu; tránh tiết lộ dữ liệu người thứ ba.
6. **Thực hiện, ghi nhận và phản hồi** trong thời hạn theo quy định; xử lý bản sao và bên nhận dữ liệu ở mức cần thiết.

~~~mermaid
flowchart TD
    A["Yêu cầu của một cá nhân"] --> B["Xác minh phù hợp"]
    B --> C["Tìm các quan hệ / ngữ cảnh dữ liệu"]
    C --> D{"Ai phụ trách từng hoạt động xử lý?"}
    D --> E["Đơn vị kiểm soát: quyết định và phản hồi"]
    D --> F["Bên xử lý: hỗ trợ theo chỉ dẫn / thỏa thuận"]
    E --> G["Đánh giá quyền, ngoại lệ, thời hạn"]
    F --> G
    G --> H["Thực hiện thay đổi / cung cấp thông tin phù hợp"]
    H --> I["Ghi nhận và thông báo kết quả"]
~~~

**Tình huống:** học viên nghỉ việc tại khách hàng doanh nghiệp A và yêu cầu xóa tiến độ học. Nhóm vận hành không nên tự hứa xóa toàn bộ ngay khi nhận tin nhắn. Trước tiên cần xác định vai trò kiểm soát và xử lý giữa nền tảng với A, mục đích lưu, điều kiện thực hiện quyền và nghĩa vụ lưu giữ còn tồn tại. Đồng thời phải phân biệt dữ liệu học thuộc chương trình A với tài khoản và khóa học cá nhân của chính người đó. Kết quả cần giải thích rõ phần nào đã xử lý, phần nào còn được giữ hợp lệ và vì sao, trong phạm vi được phép.

## 11. Thiết kế quản lý phạm vi chủ thể bằng Privacy by Design

Khi bắt đầu tính năng mới, hãy lập **bản đồ chủ thể dữ liệu (data subject mapping)** trước khi chốt schema, API và công cụ theo dõi. Một bản đồ tối thiểu cần xác định:

| Trường kiểm kê | Câu hỏi cần trả lời |
|---|---|
| **Nhóm và vai trò chủ thể** | Ai là người có dữ liệu; có người dùng khách vãng lai, ứng viên, người liên hệ đối tác hoặc người thứ ba nào? |
| **Ngữ cảnh quan hệ** | Người này là người học thuộc công ty, khách mua cá nhân, nhân viên hay người được cấp quyền bởi đối tác? |
| **Mục đích và căn cứ** | Vì sao xử lý dữ liệu của người này; căn cứ nào theo quy định áp dụng? |
| **Nguồn và loại dữ liệu** | Dữ liệu tự cung cấp, được quan sát, từ tổ chức khác cung cấp hay suy luận bằng mô hình? |
| **Ranh giới quyền truy cập** | Ai xem được dữ liệu cá nhân, dữ liệu tổng hợp, thông tin suy luận; quyền đó phụ thuộc tenant hoặc nhiệm vụ nào? |
| **Bên nhận / vai trò xử lý** | Dữ liệu đến nhà cung cấp nào, bên nào là controller/processor theo từng hoạt động và có chuyển xuyên biên giới không? |
| **Thời hạn và kết thúc vòng đời** | Khi tài khoản bị khóa, hợp đồng kết thúc hoặc nhân viên nghỉ việc, trường nào cần giữ, xóa hoặc ẩn danh? |
| **Quyền và tác động** | Cá nhân gửi yêu cầu ở đâu; có rủi ro giám sát, phân loại bất lợi hoặc tái nhận diện cần PIA/DPIA không? |

Trong thực thi kỹ thuật, nên cân nhắc các cơ chế tương ứng:

- **Phân tách tenant và ngữ cảnh:** kiểm tra quyền truy cập ở API, truy vấn dữ liệu và báo cáo; không chỉ ẩn nút trên giao diện.
- **Quyền hạn tối thiểu:** nhân viên hỗ trợ, người mua của khách hàng, giảng viên và nhà cung cấp chỉ thấy dữ liệu thực sự cần cho nhiệm vụ.
- **Giảm trường và tách định danh:** dịch vụ phân tích nhận dữ liệu phù hợp mục đích; bảng ánh xạ danh tính được giới hạn người truy cập, khi có lợi và khả thi.
- **Kiểm soát luồng tích hợp:** đánh giá mục đích, bên nhận và hợp đồng trước khi đẩy dữ liệu vào công cụ tiếp thị, BI hoặc AI.
- **Lưu vết phù hợp:** ghi nhận hoạt động có ích cho an toàn, trách nhiệm giải trình và xử lý yêu cầu nhưng giới hạn bản thân log, dữ liệu trong log và thời hạn lưu.
- **Cơ chế kết thúc quan hệ:** phân biệt vô hiệu hóa tài khoản công việc, chấm dứt hợp đồng, hết hạn dùng thử và yêu cầu xóa dữ liệu có căn cứ.

### Khi nào nên đánh giá tác động quyền riêng tư?

Một **Privacy Impact Assessment (PIA)** giúp xem xét rủi ro đối với cá nhân, mục đích, tính cần thiết, lựa chọn ít xâm phạm và biện pháp giảm thiểu. **Data Protection Impact Assessment (DPIA)** có thể là nghĩa vụ theo luật đối với một số hoạt động rủi ro cao; ngưỡng và nội dung bắt buộc cần được xác định theo chế độ pháp lý áp dụng.

Những thay đổi đáng đưa vào bước rà soát sớm gồm: kết hợp dữ liệu nhân viên với hành vi học tập để chấm điểm hiệu suất; cung cấp báo cáo hành vi chi tiết cho khách hàng doanh nghiệp; dùng dữ liệu sinh trắc học để xác thực thi; chia sẻ dữ liệu nhiều nhóm người sang bên quảng cáo; hoặc xây mô hình AI có thể đưa ra kết luận ảnh hưởng đáng kể đến cá nhân.

## 12. Tình huống xuyên suốt: nền tảng học cho doanh nghiệp và người mua lẻ

**Bối cảnh:** Công ty vận hành nền tảng học \`LearnHub\` cung cấp khóa học cho cá nhân và bán gói đào tạo cho doanh nghiệp \`GreenCo\`. LearnHub thuê một nhà cung cấp \`CloudHost\` lưu trữ, hợp tác với \`ChannelPartner\` để triển khai và sử dụng nhà cung cấp email cho thông báo. Tên các đơn vị chỉ dùng cho ví dụ.

Trong cùng một ngày, hệ thống ghi nhận:

1. **Lan** truy cập website và xem bài giới thiệu nhưng chưa đăng ký.
2. **Minh** mua khóa học cá nhân, nhập email để nhận hóa đơn.
3. **Hà**, nhân viên GreenCo, hoàn thành khóa được công ty phân công.
4. **Quân**, nhân viên LearnHub, mở ticket để hỗ trợ Hà.
5. **Vy**, kỹ thuật viên ChannelPartner, được cấp quyền truy cập portal tích hợp.

### Phân tích dữ liệu theo chủ thể và quan hệ

| Cá nhân | Nhóm quan hệ với LearnHub | Dữ liệu có thể phát sinh | Câu hỏi cần giải quyết |
|---|---|---|---|
| Lan | Người dùng/khách truy cập | IP, cookie, sự kiện xem trang. | Có theo dõi xuyên phiên hoặc liên kết định danh không; mục đích và cơ chế thông báo/lựa chọn là gì? |
| Minh | Người dùng **và** khách hàng cá nhân | Tài khoản, đơn hàng, email, tiến độ, yêu cầu hỗ trợ. | Dữ liệu hóa đơn, học tập và email tiếp thị có được tách theo mục đích không? |
| Hà | Người dùng được khách hàng doanh nghiệp cấp quyền; có quan hệ lao động với GreenCo. | Email công việc, khóa được phân công, kết quả, thời điểm học. | GreenCo có quyền xem mức chi tiết nào; LearnHub và GreenCo có vai trò xử lý nào đối với từng hoạt động? |
| Quân | Nhân viên LearnHub, đồng thời là người dùng công cụ nội bộ. | Hồ sơ nhân sự, tài khoản hỗ trợ, nhật ký truy cập ticket. | Quyền truy cập ticket có giới hạn và được rà soát không; log của Quân dùng cho mục đích gì? |
| Vy | Người thuộc đối tác, có tài khoản kỹ thuật. | Họ tên liên hệ, mã tài khoản, quyền hệ thống, nhật ký hành động. | Khi dự án kết thúc, ai thu hồi quyền và xử lý dữ liệu truy cập? |

**CloudHost** là một tổ chức tham gia xử lý; không phải một “chủ thể dữ liệu” của các bản ghi học viên. Tuy nhiên, nhân viên của CloudHost có dữ liệu cá nhân của riêng họ trong quá trình giao dịch và truy cập. Vai trò của CloudHost đối với dữ liệu người học cần xác định theo hợp đồng và cách xử lý thực tế; thường có thể là bên xử lý dữ liệu trong hoạt động lưu trữ theo chỉ dẫn.

### Quyết định thiết kế cho ba yêu cầu mới

**Yêu cầu A:** “Cho GreenCo tải báo cáo tiến độ học của Hà”.

Trước khi xây API, cần xác định mục đích của chương trình đào tạo, báo cáo nào GreenCo được nhận, cơ chế thông báo cho Hà, vai trò của các bên, mức chi tiết phù hợp và các điều kiện bảo vệ. Báo cáo toàn bộ lịch sử học cá nhân ngoài chương trình GreenCo sẽ tạo nguy cơ chia sẻ sai ngữ cảnh.

**Yêu cầu B:** “Dùng lịch sử thao tác hỗ trợ của Quân để đánh giá tốc độ làm việc”.

Đây có thể là cách xử lý dữ liệu nhân viên phục vụ đánh giá hiệu suất, khác với mục đích an toàn và giải quyết ticket. Cần đánh giá mục đích, tính cần thiết, độ chính xác của chỉ số, căn cứ, minh bạch, quyền truy cập và tác động lên Quân. Việc đã có log không tự động đủ để sử dụng cho mục đích mới.

**Yêu cầu C:** “Cấp cho Vy tài khoản quản trị không hết hạn để tiện hỗ trợ”.

Thiết kế này có nguy cơ quyền truy cập kéo dài quá nhu cầu. Nên cấp quyền theo nhiệm vụ, giới hạn thời hạn phù hợp, ghi nhận truy cập cần thiết, có người phê duyệt và thu hồi khi kết thúc công việc. Nhật ký truy cập của Vy cũng cần được quản lý như dữ liệu liên quan đến một cá nhân khi có thể gắn với Vy.

### Bài học rút ra

Mỗi yêu cầu đều có hai câu hỏi độc lập nhưng liên hệ chặt chẽ: **“Thông tin đang nói về ai?”** và **“Ai được quyết định, sử dụng, tiếp cận thông tin đó cho mục đích gì?”**. Nếu chỉ dựa trên bảng tài khoản hoặc đơn vị trả tiền, hệ thống rất dễ gộp nhầm dữ liệu và mở rộng quyền truy cập ngoài bối cảnh ban đầu.

## 13. Các nhận định sai thường gặp

1. **“Khách hàng và người dùng luôn là một.”** Trong B2B, khách hàng có thể là công ty mua gói còn người dùng là hàng trăm nhân viên được cấp tài khoản.
2. **“Chỉ người đã đăng ký mới là chủ thể dữ liệu.”** Khách truy cập, ứng viên hoặc người liên hệ đối tác có thể là chủ thể dữ liệu ngay cả khi không có tài khoản.
3. **“Dữ liệu nhân viên trên thiết bị công ty không còn quyền riêng tư.”** Dữ liệu vẫn liên quan đến cá nhân; việc theo dõi và sử dụng phải tuân theo mục đích, căn cứ và nghĩa vụ áp dụng.
4. **“Dữ liệu email công việc của đầu mối đối tác là dữ liệu công ty, không phải dữ liệu cá nhân.”** Email có thể xác định hoặc liên kết với một người cụ thể.
5. **“Đối tác nào cũng là bên xử lý dữ liệu.”** Vai trò tùy từng hoạt động; đối tác có thể quyết định mục đích độc lập hoặc cùng quyết định với bên khác.
6. **“Tài khoản có cùng email thì được gộp toàn bộ thông tin.”** Cùng danh tính không đồng nghĩa cùng mục đích, quyền truy cập hoặc thời hạn lưu.
7. **“Doanh nghiệp trả tiền thì được xem mọi hoạt động của nhân viên trên nền tảng.”** Phải xác định phạm vi chức năng, vai trò các bên, thông báo và căn cứ xử lý phù hợp.
8. **“Đã đăng chính sách quyền riêng tư là đủ cho mọi cách dùng dữ liệu.”** Thông báo không thay thế việc xác định mục đích, căn cứ, giới hạn và các điều kiện xử lý khác.
9. **“Người đã nghỉ việc thì cứ xóa mọi hồ sơ ngay.”** Cần phân loại dữ liệu và nghĩa vụ lưu giữ hợp lệ, thu hồi quyền truy cập, xử lý các yêu cầu theo phạm vi và thời hạn áp dụng.
10. **“Mọi câu hỏi của chủ thể dữ liệu phải do đội hỗ trợ kỹ thuật tự quyết định.”** Cần có đầu mối, phân định vai trò kiểm soát/xử lý và quy trình phối hợp trên nhiều hệ thống.

## 14. Checklist trước khi thu thập hoặc chia sẻ dữ liệu

Hãy dùng bảng kiểm này trong buổi thiết kế tính năng, tích hợp đối tác hoặc rà soát hệ thống:

- [ ] Đã liệt kê đầy đủ nhóm **người dùng, khách hàng, nhân viên, người thuộc đối tác** và những người thứ ba có dữ liệu xuất hiện chưa?
- [ ] Đã phân biệt **chủ thể là cá nhân**, **bên ký hợp đồng là tổ chức** và **vai trò controller/processor** của từng hoạt động chưa?
- [ ] Đã xác định mục đích, căn cứ, nguồn và mức tối thiểu của từng nhóm dữ liệu theo ngữ cảnh chưa?
- [ ] Nếu một cá nhân có nhiều vai trò, có tránh ghép dữ liệu và chia sẻ xuyên ngữ cảnh không có cơ sở phù hợp chưa?
- [ ] Đã thông báo rõ ràng cho những nhóm người liên quan đúng thời điểm và bố trí cơ chế lựa chọn khi cần chưa?
- [ ] Có cơ chế quyền truy cập tối thiểu, giới hạn tenant, kiểm soát đối tác và thu hồi quyền đúng thời điểm chưa?
- [ ] Đã xác định thời hạn lưu theo **loại dữ liệu và mục đích**, cùng cách xóa hoặc xử lý bản sao chưa?
- [ ] Có thể tiếp nhận, xác minh và điều phối yêu cầu quyền của một cá nhân qua nhiều hệ thống không?
- [ ] Đã xem rủi ro của giám sát, kết hợp hồ sơ, sử dụng dữ liệu nhạy cảm, tái nhận diện và nhu cầu thực hiện PIA/DPIA chưa?
- [ ] Có đầu mối chịu trách nhiệm cập nhật bản đồ chủ thể khi thêm sản phẩm, tenant, nhà cung cấp hoặc mục đích mới chưa?

**Ghi nhớ:** “Người dùng”, “khách hàng”, “nhân viên” và “đối tác” mô tả **những mối quan hệ và ngữ cảnh** khác nhau của dữ liệu. Để bảo vệ quyền riêng tư hiệu quả, cần xác định **cá nhân nào có dữ liệu**, **mục đích nào được thực hiện**, **bên nào chịu trách nhiệm**, **ai được tiếp cận** và **dữ liệu tồn tại bao lâu**. Phân loại đúng ngay từ thiết kế là nền tảng cho thu thập tối thiểu, minh bạch, quyền của chủ thể dữ liệu và quản lý trọn vòng đời dữ liệu cá nhân.
