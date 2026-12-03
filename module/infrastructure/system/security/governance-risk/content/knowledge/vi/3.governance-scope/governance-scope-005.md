# Phạm vi theo khu vực pháp lý

Một tổ chức có thể đặt trụ sở ở một quốc gia, phục vụ khách hàng ở nhiều quốc gia, thuê nhà cung cấp đám mây tại khu vực khác và xử lý dữ liệu của những người ở nhiều nơi. Vì vậy, phạm vi quản trị an toàn thông tin không thể chỉ được xác định theo địa chỉ trụ sở hoặc vị trí đặt máy chủ. Tổ chức cần hiểu những khu vực pháp lý nào có thể điều chỉnh pháp nhân, hoạt động, dữ liệu, nhân sự, dịch vụ và quan hệ hợp đồng của mình; từ đó xác định nghĩa vụ phải đáp ứng, người chịu trách nhiệm và bằng chứng cần lưu.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Xác định phạm vi theo khu vực pháp lý là bước nền để nhận diện nghĩa vụ và rủi ro tuân thủ một cách có căn cứ. Phạm vi này ảnh hưởng đến cách phân loại tài sản, thiết kế kiểm soát, lựa chọn nhà cung cấp, chuyển dữ liệu, xử lý sự cố và phê duyệt ngoại lệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao một tổ chức có thể chịu sự điều chỉnh của nhiều khu vực pháp lý cùng lúc.
- Phân biệt khu vực pháp lý áp dụng cho pháp nhân, hoạt động, dữ liệu, hạ tầng, nhân sự và hợp đồng.
- Xác định các yếu tố cần xem xét khi đánh giá một nghĩa vụ pháp lý có áp dụng hay không.
- Xây dựng bản đồ khu vực pháp lý và ma trận nghĩa vụ gắn với tài sản, quy trình và chủ sở hữu.
- Nhận diện rủi ro do khác biệt, chồng lấn hoặc xung đột giữa các yêu cầu pháp lý.
- Thiết lập quy trình theo dõi thay đổi và lưu bằng chứng về quyết định xác định phạm vi.

## 1. Khu vực pháp lý và phạm vi governance

**Khu vực pháp lý (jurisdiction)** là phạm vi mà một cơ quan nhà nước hoặc hệ thống pháp luật có thẩm quyền đặt ra, giải thích hoặc thực thi quy tắc đối với một chủ thể, hoạt động hay sự kiện. Khu vực pháp lý có thể là quốc gia, vùng lãnh thổ, bang, tỉnh hoặc đơn vị hành chính có thẩm quyền nhất định. Trong một số lĩnh vực, cơ quan quản lý chuyên ngành cũng có quyền giám sát các tổ chức hoặc hoạt động thuộc phạm vi điều chỉnh của mình.

**Phạm vi governance theo khu vực pháp lý** là tập hợp các khu vực pháp lý và nghĩa vụ có liên quan mà tổ chức phải xem xét khi thiết lập định hướng, chính sách, trách nhiệm, kiểm soát và cơ chế giám sát an toàn thông tin. Phạm vi này trả lời các câu hỏi:

1. Pháp nhân hoặc đơn vị nào của tổ chức đang thực hiện hoạt động?
2. Hoạt động, sản phẩm, dịch vụ và nhóm khách hàng nào có liên quan?
3. Dữ liệu được thu thập, truy cập, lưu trữ, xử lý và chuyển đi từ đâu, đến đâu?
4. Nhân sự, đối tác và nhà cung cấp tham gia hoạt động ở những địa điểm nào?
5. Cơ quan quản lý nào có thể giám sát, yêu cầu báo cáo hoặc kiểm tra?
6. Nghĩa vụ nào phát sinh từ luật, quy định, giấy phép, hợp đồng hoặc cam kết khác?

Phạm vi cần được xác định theo hoạt động thực tế và các mối liên hệ pháp lý có liên quan. Một tổ chức không nên mặc định rằng chỉ luật tại nơi thành lập pháp nhân mới có thể áp dụng. Tương tự, việc một trang web có thể truy cập từ một quốc gia khác tự nó chưa đủ để kết luận mọi quy định của quốc gia đó đều áp dụng. Cần phân tích các yếu tố kết nối cụ thể và điều kiện trong văn bản liên quan.

### Phân biệt các khái niệm thường bị nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ câu hỏi quản trị |
|---|---|---|
| Khu vực pháp lý | Nơi có hệ thống pháp luật hoặc cơ quan có thẩm quyền liên quan đến chủ thể hay hoạt động | Cơ quan nào có thẩm quyền giám sát hoạt động này? |
| Luật áp dụng cho hợp đồng | Hệ thống pháp luật được các bên chọn hoặc được xác định theo quy tắc giải quyết xung đột pháp luật để điều chỉnh hợp đồng | Hợp đồng dịch vụ quy định luật nào điều chỉnh việc diễn giải và thực hiện nghĩa vụ giữa các bên? |
| Nơi đặt dữ liệu | Địa điểm vật lý hoặc khu vực hạ tầng nơi dữ liệu được lưu trữ | Bản sao chính và bản sao dự phòng nằm ở khu vực nào? |
| Nơi xử lý dữ liệu | Địa điểm hoặc môi trường mà dữ liệu được truy cập hay thao tác | Nhân viên hỗ trợ ở quốc gia khác có thể xem dữ liệu không? |
| Yêu cầu lưu trú hoặc nội địa hóa dữ liệu | Quy định yêu cầu một số dữ liệu phải được lưu trữ hoặc xử lý trong một phạm vi địa lý nhất định | Loại dữ liệu nào phải đáp ứng yêu cầu về vị trí lưu trữ hoặc xử lý? |
| Chuyển dữ liệu xuyên biên giới | Việc đưa dữ liệu hoặc cho phép truy cập dữ liệu từ một khu vực pháp lý khác, tùy định nghĩa của quy định áp dụng | Việc hỗ trợ từ xa hoặc sao lưu ở nước ngoài có tạo ra hoạt động chuyển dữ liệu cần điều kiện riêng không? |

Các khái niệm này có liên quan nhưng không đồng nhất. Điều khoản chọn luật trong hợp đồng giữa hai doanh nghiệp thường không tự động loại bỏ nghĩa vụ bắt buộc của cơ quan quản lý đối với hoạt động, dữ liệu hoặc chủ thể thuộc phạm vi điều chỉnh của họ. Vị trí máy chủ cũng không phải yếu tố duy nhất quyết định luật áp dụng.

## 2. Những yếu tố làm phát sinh mối liên hệ với một khu vực pháp lý

Khi lập bản đồ khu vực pháp lý, tổ chức cần xem xét nhiều yếu tố. Không phải yếu tố nào cũng có ý nghĩa như nhau trong mọi lĩnh vực; điều kiện áp dụng phải được đối chiếu với quy định cụ thể và tư vấn pháp lý khi cần.

### Pháp nhân và hiện diện của tổ chức

Nơi thành lập, đăng ký, đặt trụ sở, có chi nhánh, văn phòng, nhân viên hoặc cơ sở kinh doanh có thể tạo ra nghĩa vụ đối với pháp nhân. Một tập đoàn có nhiều công ty con cần xác định pháp nhân nào ký hợp đồng, tuyển dụng nhân sự, sở hữu hệ thống, quyết định mục đích xử lý dữ liệu và cung cấp dịch vụ.

Không nên coi toàn bộ tập đoàn là một chủ thể duy nhất trong mọi tình huống. Các công ty liên kết có thể có tư cách pháp lý, nghĩa vụ, giấy phép và trách nhiệm khác nhau. Việc dùng chung hệ thống hoặc chính sách nội bộ không tự động hợp nhất nghĩa vụ của các pháp nhân.

### Khách hàng, người dùng và thị trường mục tiêu

Nơi khách hàng hoặc người dùng cư trú, nơi dịch vụ được cung cấp, thị trường mà tổ chức chủ động hướng tới và loại hoạt động được thực hiện có thể là yếu tố liên quan. Ví dụ, một dịch vụ trực tuyến có thể phục vụ người dùng ở nhiều quốc gia dù không có văn phòng tại tất cả các nơi đó.

Tổ chức cần phân biệt giữa khả năng truy cập ngẫu nhiên từ một quốc gia với việc chủ động cung cấp dịch vụ, quảng bá, giao kết hoặc thực hiện hoạt động tại thị trường đó. Việc phân biệt này giúp tránh cả hai lỗi: bỏ qua nghĩa vụ có thể áp dụng và mở rộng phạm vi một cách thiếu căn cứ.

### Chủ thể dữ liệu và loại dữ liệu

Thông tin cá nhân, dữ liệu tài chính, dữ liệu sức khỏe, dữ liệu trẻ em, bí mật kinh doanh, thông tin mật của cơ quan nhà nước và dữ liệu phục vụ hoạt động được quản lý chuyên ngành có thể chịu các yêu cầu khác nhau. Một số quy định xác định phạm vi dựa trên nơi cư trú của cá nhân, mối quan hệ với tổ chức, mục đích xử lý hoặc bản chất dữ liệu.

Tổ chức cần biết dữ liệu thuộc nhóm nào, ai là chủ thể dữ liệu, ai quyết định mục đích và phương tiện xử lý, ai xử lý thay, dữ liệu đi qua hệ thống nào và được chia sẻ cho bên nào. Chỉ ghi “dữ liệu khách hàng” trong danh mục tài sản thường chưa đủ để đánh giá nghĩa vụ.

### Địa điểm truy cập, lưu trữ và xử lý

Dữ liệu có thể được lưu ở một khu vực nhưng được truy cập từ khu vực khác. Nhà cung cấp có thể dùng trung tâm dữ liệu, hệ thống dự phòng, dịch vụ hỗ trợ, công cụ giám sát hoặc nhà thầu phụ ở nhiều nước. Vì vậy, cần lập sơ đồ luồng dữ liệu và xác định cả đường đi chính lẫn các đường đi phụ.

Các hoạt động như hỗ trợ kỹ thuật từ xa, phân tích nhật ký, sao lưu, phục hồi thảm họa, kiểm thử, chống gian lận và sử dụng dịch vụ AI bên ngoài có thể làm dữ liệu được truy cập hoặc xử lý ở địa điểm khác. Cần đánh giá theo định nghĩa và điều kiện của quy định liên quan, thay vì chỉ dựa vào nhãn “lưu trữ trong nước” của nhà cung cấp.

### Nhà cung cấp và chuỗi cung ứng

Nhà cung cấp dịch vụ đám mây, trung tâm dữ liệu, thanh toán, nhân sự, hỗ trợ khách hàng, phân tích dữ liệu và an ninh mạng có thể tạo ra các mối liên hệ pháp lý mới. Hợp đồng cần làm rõ địa điểm cung cấp dịch vụ, nhà thầu phụ, quyền truy cập, nghĩa vụ bảo mật, thông báo sự cố, hỗ trợ yêu cầu của cơ quan có thẩm quyền, lưu giữ và xóa dữ liệu.

Tổ chức vẫn cần đánh giá trách nhiệm của chính mình khi thuê ngoài. Việc chuyển giao một công việc cho nhà cung cấp không mặc nhiên xóa bỏ nghĩa vụ của tổ chức đối với khách hàng, người dùng, cơ quan quản lý hoặc đối tác.

### Nghĩa vụ theo ngành và loại hoạt động

Các lĩnh vực như tài chính, y tế, viễn thông, năng lượng, giáo dục, hạ tầng thiết yếu và dịch vụ công có thể có yêu cầu chuyên ngành về bảo mật, lưu trữ, báo cáo, kiểm tra, cấp phép hoặc liên tục kinh doanh. Cùng một công nghệ có thể chịu yêu cầu khác nhau tùy tổ chức dùng nó để cung cấp dịch vụ nào và trong vai trò nào.

## 3. Phân loại nguồn yêu cầu cần đưa vào phạm vi

Không phải mọi yêu cầu đều có cùng nguồn gốc hoặc mức bắt buộc. Khi lập danh mục nghĩa vụ, cần ghi rõ nguồn để người ra quyết định hiểu căn cứ, người có thẩm quyền diễn giải và hậu quả nếu không đáp ứng.

| Nguồn yêu cầu | Đặc điểm | Ví dụ cần quản trị |
|---|---|---|
| Luật và văn bản quy phạm pháp luật | Nghĩa vụ bắt buộc khi chủ thể hoặc hoạt động thuộc phạm vi áp dụng | Bảo vệ dữ liệu, an ninh mạng, lưu trữ hồ sơ, thông báo sự cố hoặc bảo vệ người tiêu dùng. |
| Quy định và yêu cầu của cơ quan quản lý | Yêu cầu chi tiết, hướng dẫn, quyết định hoặc điều kiện do cơ quan có thẩm quyền ban hành | Báo cáo định kỳ, kiểm tra, yêu cầu khắc phục hoặc điều kiện cấp phép. |
| Giấy phép và điều kiện hoạt động | Điều kiện gắn với quyền cung cấp một dịch vụ hoặc hoạt động nhất định | Yêu cầu về kiểm soát truy cập, lưu hồ sơ hoặc kế hoạch liên tục hoạt động. |
| Hợp đồng và thỏa thuận | Nghĩa vụ giữa các bên, có thể nghiêm ngặt hơn mức tối thiểu pháp luật yêu cầu | Thời hạn thông báo sự cố, vị trí xử lý dữ liệu, quyền kiểm toán hoặc tiêu chuẩn dịch vụ. |
| Tiêu chuẩn và khuôn khổ tự nguyện | Có thể được lựa chọn để quản trị, chứng minh năng lực hoặc đáp ứng yêu cầu khách hàng; đôi khi trở thành nghĩa vụ qua hợp đồng hoặc quy định viện dẫn | Hệ thống quản lý an toàn thông tin, kiểm soát an ninh hoặc yêu cầu đánh giá độc lập. |
| Chính sách nội bộ và cam kết công khai | Quy tắc tổ chức tự đặt ra hoặc tuyên bố với nhân viên, khách hàng và đối tác | Thời hạn lưu dữ liệu, quy trình cấp quyền, cam kết bảo mật hoặc quy tắc ứng xử. |

Một tiêu chuẩn tự nguyện có thể trở thành yêu cầu hợp đồng khi tổ chức cam kết áp dụng. Một chính sách nội bộ cũng có thể tạo ra kỳ vọng và rủi ro pháp lý hoặc uy tín nếu tổ chức công bố rồi không thực hiện. Do đó, cần ghi nhận cả nghĩa vụ bên ngoài lẫn cam kết do tổ chức tự tạo ra, nhưng phải phân biệt rõ nguồn và cơ chế thực thi.

## 4. Phương pháp xác định phạm vi theo khu vực pháp lý

Tổ chức có thể dùng quy trình sau để xác định phạm vi một cách nhất quán và có thể kiểm tra lại.

### Bước 1: Xác định đơn vị và hoạt động trong phạm vi

Liệt kê các pháp nhân, chi nhánh, đơn vị kinh doanh, sản phẩm, dịch vụ, quy trình và thị trường liên quan. Ghi rõ đơn vị nào sở hữu hoạt động, ký hợp đồng, kiểm soát dữ liệu và ra quyết định. Với mỗi hoạt động, mô tả mục đích, đối tượng phục vụ và vai trò của tổ chức.

### Bước 2: Lập bản đồ dữ liệu và tài sản

Nhận diện loại dữ liệu, hệ thống, thiết bị, tài khoản, nhân sự, địa điểm, nhà cung cấp và nhà thầu phụ. Ghi nhận nơi thu thập, truy cập, lưu trữ, sao lưu, xử lý, chia sẻ và xóa dữ liệu. Sơ đồ cần thể hiện luồng dữ liệu giữa các pháp nhân và qua biên giới, kể cả truy cập hỗ trợ từ xa.

### Bước 3: Xác định các yếu tố kết nối pháp lý

Đối với từng khu vực pháp lý có khả năng liên quan, ghi nhận căn cứ như nơi thành lập pháp nhân, hiện diện kinh doanh, thị trường mục tiêu, nơi có khách hàng hoặc chủ thể dữ liệu, loại hoạt động, vị trí xử lý, giấy phép, hợp đồng và lĩnh vực chuyên ngành. Không kết luận áp dụng chỉ dựa vào một yếu tố đơn lẻ nếu quy định đòi hỏi nhiều điều kiện.

### Bước 4: Xác định nghĩa vụ và điều kiện áp dụng

Phối hợp với pháp chế hoặc chuyên gia phù hợp để tra cứu văn bản có hiệu lực, phạm vi chủ thể, hoạt động, dữ liệu, ngoại lệ, thời điểm hiệu lực và yêu cầu chuyển tiếp. Ghi rõ điều khoản hoặc nguồn tham chiếu, cách diễn giải, mức độ chắc chắn, người xác nhận và ngày rà soát. Nếu chưa đủ thông tin, đánh dấu là vấn đề cần làm rõ thay vì coi như đã tuân thủ hoặc chắc chắn không áp dụng.

### Bước 5: Chuyển nghĩa vụ thành yêu cầu kiểm soát

Mỗi nghĩa vụ cần được chuyển thành yêu cầu vận hành có thể thực hiện và kiểm chứng. Ví dụ, yêu cầu hạn chế truy cập dữ liệu phải gắn với phân quyền, xác thực, rà soát quyền và nhật ký; yêu cầu quản lý sự cố phải gắn với phát hiện, phân loại, leo thang, thời hạn thông báo và hồ sơ xử lý. Xác định hệ thống, quy trình và nhà cung cấp chịu ảnh hưởng.

### Bước 6: Đánh giá khoảng trống và rủi ro

So sánh yêu cầu với kiểm soát hiện có. Xác định khoảng trống, nguyên nhân, tác động, khả năng xảy ra, nghĩa vụ có thể bị vi phạm và thời hạn khắc phục. Ưu tiên theo mức độ nghiêm trọng, phạm vi dữ liệu, khả năng ảnh hưởng đến hoạt động và hậu quả đối với tổ chức.

### Bước 7: Phê duyệt phạm vi và kế hoạch xử lý

Chủ sở hữu nghiệp vụ, pháp chế, an toàn thông tin, quyền riêng tư, công nghệ thông tin và lãnh đạo có thẩm quyền xem xét các kết luận liên quan. Ghi lại các giả định, quyết định áp dụng hoặc không áp dụng, ngoại lệ, người phê duyệt, hành động, thời hạn và điều kiện xem xét lại.

### Bước 8: Duy trì và cập nhật

Theo dõi thay đổi về luật, hướng dẫn, quyết định của cơ quan quản lý, hợp đồng, thị trường, sản phẩm, nhà cung cấp, luồng dữ liệu và cấu trúc pháp nhân. Khi có thay đổi, đánh giá lại nghĩa vụ, rủi ro, kiểm soát và phạm vi được phê duyệt.

## 5. Ma trận khu vực pháp lý và nghĩa vụ

Một ma trận hữu ích giúp nối khu vực pháp lý với hoạt động thực tế, nghĩa vụ, kiểm soát và bằng chứng. Mẫu dưới đây là ví dụ cấu trúc; tên khu vực và yêu cầu cần được thay bằng kết quả phân tích của tổ chức.

| Khu vực pháp lý / nguồn | Yếu tố kết nối | Hoạt động hoặc dữ liệu liên quan | Nghĩa vụ cần xác minh | Kiểm soát và bằng chứng |
|---|---|---|---|---|
| Quốc gia nơi pháp nhân thành lập | Pháp nhân đăng ký và điều hành tại đây | Quản trị hệ thống, nhân sự, hợp đồng và hồ sơ doanh nghiệp | Nghĩa vụ bảo mật, lưu hồ sơ, báo cáo và yêu cầu chuyên ngành có liên quan | Chính sách được phê duyệt, danh mục hệ thống, hồ sơ đào tạo, nhật ký và báo cáo. |
| Quốc gia nơi dịch vụ được cung cấp | Tổ chức chủ động tiếp cận thị trường hoặc thực hiện hoạt động tại đây | Tài khoản người dùng, giao dịch, hỗ trợ và tiếp thị | Điều kiện cung cấp dịch vụ, bảo vệ người dùng, dữ liệu và nghĩa vụ ngành | Đánh giá phạm vi áp dụng, điều khoản dịch vụ, quy trình xử lý yêu cầu và hồ sơ kiểm soát. |
| Quốc gia có chủ thể dữ liệu | Dữ liệu của cá nhân thuộc nhóm được quy định bảo vệ | Thu thập, phân tích, chia sẻ và xóa dữ liệu cá nhân | Căn cứ xử lý, minh bạch, quyền của chủ thể, bảo mật và điều kiện chuyển dữ liệu nếu áp dụng | Bản đồ dữ liệu, thông báo quyền riêng tư, hồ sơ xử lý, kiểm soát truy cập và hồ sơ yêu cầu. |
| Quốc gia đặt hạ tầng hoặc nhà cung cấp | Máy chủ, nhân sự hỗ trợ hoặc nhà thầu phụ hoạt động tại đây | Lưu trữ, sao lưu, giám sát và hỗ trợ kỹ thuật | Nghĩa vụ liên quan đến hạ tầng, truy cập, yêu cầu cung cấp dữ liệu và hợp đồng | Danh sách vị trí, thẩm định nhà cung cấp, điều khoản hợp đồng, nhật ký truy cập và kiểm thử. |
| Khu vực có quy định chuyên ngành | Tổ chức hoặc dịch vụ thuộc nhóm được cấp phép hay giám sát | Hoạt động thanh toán, y tế, viễn thông hoặc dịch vụ thiết yếu | Yêu cầu chuyên ngành về bảo mật, liên tục, báo cáo và kiểm toán | Ma trận nghĩa vụ, kiểm soát chuyên ngành, biên bản kiểm tra và báo cáo tuân thủ. |

Đối với từng dòng, tổ chức nên bổ sung tối thiểu: chủ sở hữu nghĩa vụ, nguồn pháp lý cụ thể, điều kiện áp dụng, ngày hiệu lực hoặc kỳ rà soát, trạng thái tuân thủ, mức rủi ro, hành động khắc phục và nơi lưu bằng chứng. Ma trận không thay thế văn bản pháp lý gốc; nó là công cụ quản trị giúp tổ chức theo dõi cách nghĩa vụ được chuyển thành hoạt động.

## 6. Chồng lấn và xung đột giữa các yêu cầu

Một hoạt động có thể đồng thời chịu nhiều bộ yêu cầu. Có trường hợp các yêu cầu tương thích và có thể đáp ứng bằng một kiểm soát chung. Cũng có trường hợp chúng khác nhau về định nghĩa, thời hạn, vị trí lưu trữ, quyền truy cập, thời gian lưu giữ hoặc nghĩa vụ cung cấp thông tin.

### Chồng lấn

Chồng lấn xảy ra khi nhiều nguồn yêu cầu cùng điều chỉnh một hoạt động hoặc một kết quả. Ví dụ, luật, hợp đồng khách hàng và chính sách nội bộ đều có thể đặt yêu cầu về bảo vệ dữ liệu. Tổ chức có thể xây dựng một kiểm soát chung nếu kiểm soát đó đáp ứng đầy đủ từng yêu cầu và có thể chứng minh điều này.

Không nên mặc định rằng đáp ứng một tiêu chuẩn hoặc chứng nhận đồng nghĩa đáp ứng mọi luật và hợp đồng. Cần lập ánh xạ từ từng nghĩa vụ đến kiểm soát cụ thể, ghi nhận các yêu cầu bổ sung và xác định cách chứng minh.

### Xung đột hoặc khác biệt

Xung đột có thể xuất hiện khi một yêu cầu giới hạn việc chuyển dữ liệu ra ngoài lãnh thổ trong khi một yêu cầu khác đòi hỏi cung cấp thông tin cho cơ quan có thẩm quyền; khi thời hạn lưu giữ khác nhau; hoặc khi một bên yêu cầu xóa dữ liệu trong khi bên khác có nghĩa vụ lưu hồ sơ. Đây là các tình huống cần phân tích theo quy định và sự kiện cụ thể.

Khi phát hiện khác biệt, tổ chức nên:

1. Xác định chính xác các quy định, hợp đồng và chủ thể có liên quan.
2. Kiểm tra phạm vi, điều kiện, ngoại lệ, thứ tự ưu tiên và thời điểm áp dụng của từng yêu cầu.
3. Xác định dữ liệu, hệ thống, pháp nhân và hoạt động bị ảnh hưởng.
4. Đánh giá phương án kỹ thuật và tổ chức như phân vùng dữ liệu, giới hạn truy cập, mã hóa, tách khóa, giảm dữ liệu, thay đổi luồng xử lý hoặc điều chỉnh hợp đồng.
5. Xin ý kiến pháp lý có thẩm quyền trước khi đưa ra quyết định có thể ảnh hưởng đến nghĩa vụ bắt buộc.
6. Ghi lại quyết định, căn cứ, người phê duyệt, rủi ro còn lại và kế hoạch theo dõi.

Không nên tự chọn yêu cầu thuận tiện nhất hoặc giả định điều khoản hợp đồng có thể ghi đè quy định bắt buộc. Khi chưa thể giải quyết, cần ghi nhận đây là rủi ro hoặc vấn đề pháp lý đang mở, áp dụng biện pháp giảm thiểu tạm thời phù hợp và báo cáo đúng cấp.

## 7. Chuyển phạm vi pháp lý thành kiểm soát an toàn thông tin

Sau khi xác định nghĩa vụ, tổ chức cần chuyển chúng thành quy trình và kiểm soát cụ thể. Một số nhóm kiểm soát thường gặp gồm:

- **Quản trị dữ liệu:** phân loại dữ liệu, xác định chủ sở hữu, mục đích xử lý, thời hạn lưu giữ, quy tắc chia sẻ, xóa và tiêu hủy.
- **Quản lý danh tính và truy cập:** cấp quyền theo vai trò, nguyên tắc quyền tối thiểu, xác thực mạnh, rà soát quyền định kỳ và kiểm soát truy cập của bên thứ ba.
- **Mã hóa và quản lý khóa:** bảo vệ dữ liệu khi lưu trữ và truyền, quản lý vòng đời khóa, phân tách trách nhiệm và kiểm soát quyền giải mã.
- **Quản lý nhà cung cấp:** thẩm định trước khi thuê, xác định vị trí xử lý và nhà thầu phụ, điều khoản bảo mật, quyền kiểm toán, thông báo sự cố và chấm dứt dịch vụ.
- **Quản lý sự cố:** phân loại sự cố theo dữ liệu và khu vực liên quan, xác định người quyết định, kênh leo thang, nghĩa vụ thông báo, thời hạn và bằng chứng.
- **Quản lý thay đổi:** đánh giá tác động pháp lý trước khi mở thị trường, chuyển dữ liệu, thay nhà cung cấp, thay kiến trúc hoặc sử dụng dữ liệu cho mục đích mới.
- **Lưu hồ sơ và khả năng truy xuất:** lưu quyết định, nhật ký, hồ sơ xử lý, bằng chứng kiểm soát và tài liệu trao đổi với cơ quan quản lý theo thời hạn phù hợp.

Một kiểm soát có thể hỗ trợ nhiều nghĩa vụ, nhưng cần kiểm tra xem nó có đáp ứng đầy đủ yêu cầu về phạm vi, mức độ, tần suất và bằng chứng của từng nghĩa vụ hay không. Ví dụ, một hệ thống ghi nhật ký có thể hỗ trợ điều tra và truy vết, nhưng thời hạn lưu nhật ký, quyền truy cập và vị trí lưu vẫn phải được đánh giá theo yêu cầu cụ thể.

## 8. Tình huống thực hành: dịch vụ phần mềm xử lý dữ liệu nhiều quốc gia

Một doanh nghiệp cung cấp phần mềm quản lý khách hàng. Pháp nhân chính được thành lập tại quốc gia A. Dịch vụ được tiếp thị cho khách hàng tại quốc gia B và C. Hạ tầng đám mây chính đặt tại quốc gia D; bản sao dự phòng ở quốc gia E. Nhóm hỗ trợ của nhà cung cấp có nhân viên tại quốc gia F và có thể truy cập nhật ký, thông tin tài khoản khi xử lý yêu cầu hỗ trợ. Khách hàng doanh nghiệp tải lên dữ liệu nhân viên và khách hàng của họ.

### Nhận diện phạm vi

Không thể kết luận chỉ quốc gia A và D có liên quan. Cần lập bản đồ các yếu tố:

- Pháp nhân nào ký hợp đồng, thu phí, quyết định mục đích và phương tiện xử lý dữ liệu?
- Dịch vụ có được chủ động cung cấp cho khách hàng tại B và C hay không; những hoạt động nào được thực hiện tại đó?
- Dữ liệu của cá nhân nào được tải lên, loại dữ liệu gì và tổ chức giữ vai trò gì đối với dữ liệu đó?
- Dữ liệu chính, bản sao dự phòng, nhật ký và bản xuất hỗ trợ nằm ở đâu?
- Nhân viên tại F có thể truy cập loại dữ liệu nào, trong điều kiện nào và có lưu nhật ký không?
- Nhà cung cấp có nhà thầu phụ nào khác và các bên có quyền sử dụng dữ liệu cho mục đích riêng không?
- Hợp đồng với khách hàng đặt ra yêu cầu bổ sung nào về vị trí dữ liệu, thông báo sự cố, xóa dữ liệu hoặc quyền kiểm toán?

### Xác định nghĩa vụ và khoảng trống

Pháp chế và nhóm quyền riêng tư cần xác định quy định nào áp dụng cho từng pháp nhân, hoạt động và nhóm dữ liệu; xác minh điều kiện xử lý và chuyển dữ liệu; đồng thời kiểm tra nghĩa vụ theo hợp đồng. Nhóm an toàn thông tin ánh xạ các nghĩa vụ đã xác nhận thành kiểm soát và bằng chứng.

Ví dụ, nếu việc truy cập hỗ trợ từ F được xác định là hoạt động chuyển hoặc cho phép truy cập dữ liệu chịu điều kiện pháp lý, tổ chức cần xác định cơ chế hợp lệ, phạm vi dữ liệu được truy cập, biện pháp bảo vệ và hồ sơ chứng minh. Nếu hợp đồng yêu cầu dữ liệu khách hàng chỉ được xử lý ở một khu vực cụ thể, cần xác minh cả bản sao dự phòng, nhật ký, công cụ hỗ trợ và nhà thầu phụ có tuân thủ điều kiện đó không.

### Quyết định quản trị

Tổ chức có thể cân nhắc phân vùng môi trường theo khách hàng hoặc khu vực, hạn chế dữ liệu trong công cụ hỗ trợ, che hoặc giả danh dữ liệu khi xử lý yêu cầu, cấp quyền tạm thời có phê duyệt, kiểm soát phiên truy cập, mã hóa và tách quyền quản lý khóa. Có thể cần thay đổi vị trí sao lưu, cấu hình dịch vụ, hợp đồng hoặc mô hình hỗ trợ.

Mỗi phương án cần được đánh giá cả về tuân thủ, an toàn, chi phí, độ phức tạp và ảnh hưởng đến khả năng vận hành. Nếu có yêu cầu chưa được xác minh, người có thẩm quyền cần ghi nhận giả định và rủi ro, giao người xử lý, đặt thời hạn và quyết định có cần giới hạn hoạt động trong thời gian chờ kết luận hay không.

### Bằng chứng cần lưu

- Danh sách pháp nhân, chi nhánh, sản phẩm, dịch vụ và thị trường được đánh giá.
- Bản đồ dữ liệu, luồng truy cập, vị trí lưu trữ, xử lý, sao lưu và nhà thầu phụ.
- Danh mục nghĩa vụ với nguồn tham chiếu, điều kiện áp dụng, ngày hiệu lực và người xác nhận.
- Ma trận ánh xạ nghĩa vụ với chính sách, kiểm soát, hệ thống và chủ sở hữu.
- Hồ sơ thẩm định nhà cung cấp, hợp đồng, phụ lục xử lý dữ liệu và đánh giá nhà thầu phụ.
- Hồ sơ phê duyệt chuyển dữ liệu hoặc truy cập xuyên biên giới khi yêu cầu áp dụng.
- Nhật ký truy cập, kết quả rà soát quyền, cấu hình mã hóa và kết quả kiểm thử.
- Biên bản xử lý xung đột, quyết định ngoại lệ, kế hoạch khắc phục và báo cáo lãnh đạo.

Các bằng chứng phải phản ánh hoạt động thực tế và có thể truy xuất đến nghĩa vụ cụ thể. Một sơ đồ kiến trúc cũ hoặc một tuyên bố chung của nhà cung cấp không đủ để chứng minh mọi luồng dữ liệu hiện tại đều nằm trong phạm vi đã được đánh giá.

## 9. Trách nhiệm quản trị và cơ chế xem xét

Việc xác định phạm vi pháp lý cần phối hợp giữa nhiều chức năng. Có thể phân công trách nhiệm như sau:

| Vai trò | Trách nhiệm |
|---|---|
| Lãnh đạo cấp cao hoặc cơ quan quản trị | Phê duyệt nguyên tắc quản trị, mức chấp nhận rủi ro trọng yếu và nguồn lực để đáp ứng nghĩa vụ. |
| Pháp chế | Xác định, diễn giải và xác nhận nghĩa vụ pháp lý; tư vấn xung đột pháp luật và trao đổi với cơ quan có thẩm quyền. |
| Chủ sở hữu nghiệp vụ hoặc sản phẩm | Cung cấp thông tin hoạt động, thị trường, khách hàng và tác động; bảo đảm quy trình đáp ứng yêu cầu đã được xác định. |
| Bộ phận quyền riêng tư hoặc quản trị dữ liệu | Lập bản đồ dữ liệu, xác định vai trò xử lý, mục đích, quyền của chủ thể và điều kiện chuyển dữ liệu. |
| An toàn thông tin và quản trị rủi ro | Chuyển nghĩa vụ thành yêu cầu kiểm soát; đánh giá rủi ro; theo dõi khoảng trống và báo cáo. |
| Công nghệ thông tin và vận hành | Triển khai cấu hình, phân vùng, truy cập, mã hóa, nhật ký, sao lưu và biện pháp kỹ thuật. |
| Mua sắm và quản lý nhà cung cấp | Thu thập thông tin địa điểm, nhà thầu phụ, điều khoản dịch vụ và bằng chứng từ nhà cung cấp. |
| Kiểm toán nội bộ hoặc chức năng đảm bảo | Đánh giá độc lập tính đầy đủ của bản đồ, việc thực hiện kiểm soát và khả năng chứng minh tuân thủ. |

Phân công cụ thể phụ thuộc vào quy mô và mô hình tổ chức. Cần chỉ định một đầu mối chịu trách nhiệm duy trì danh mục nghĩa vụ và một người có thẩm quyền phê duyệt kết luận về phạm vi. Việc diễn giải pháp luật cần có chuyên môn phù hợp; nhóm kỹ thuật không nên tự đưa ra kết luận pháp lý chỉ từ vị trí máy chủ hoặc cấu hình mạng.

### Các sự kiện cần kích hoạt rà soát

Phạm vi nên được xem xét lại khi:

- Thành lập, sáp nhập, giải thể pháp nhân hoặc mở văn phòng tại khu vực mới.
- Ra mắt sản phẩm, cung cấp dịch vụ hoặc tiếp cận thị trường mới.
- Thu thập loại dữ liệu mới hoặc thay đổi mục đích xử lý.
- Chuyển hạ tầng, sao lưu, nhật ký hoặc dịch vụ hỗ trợ sang khu vực khác.
- Thay nhà cung cấp, thêm nhà thầu phụ hoặc thay đổi điều khoản hợp đồng.
- Có luật mới, sửa đổi quy định, hướng dẫn hoặc quyết định của cơ quan quản lý.
- Xảy ra sự cố, khiếu nại, yêu cầu cung cấp dữ liệu hoặc kết quả kiểm toán cho thấy giả định trước đây không còn đúng.

Ngoài các sự kiện trên, tổ chức nên đặt chu kỳ rà soát định kỳ dựa trên mức độ rủi ro và tốc độ thay đổi của hoạt động. Các khu vực có thay đổi pháp lý nhanh hoặc xử lý dữ liệu nhạy cảm có thể cần được rà soát thường xuyên hơn.

## 10. Những sai lầm thường gặp

**Chỉ xem xét nơi đặt trụ sở.** Cách làm này bỏ qua khách hàng, thị trường, dữ liệu, nhà cung cấp và hoạt động ở các khu vực khác. Hãy bắt đầu từ bản đồ pháp nhân, hoạt động và luồng dữ liệu.

**Đồng nhất vị trí máy chủ với khu vực pháp lý áp dụng.** Máy chủ là một yếu tố quan trọng nhưng không quyết định toàn bộ phạm vi. Cần xem xét ai xử lý dữ liệu, ai có thể truy cập, chủ thể dữ liệu ở đâu và hoạt động nào được thực hiện.

**Cho rằng điều khoản chọn luật giải quyết mọi nghĩa vụ.** Điều khoản hợp đồng điều chỉnh quan hệ giữa các bên trong phạm vi nhất định; nó không mặc nhiên loại trừ quy định bắt buộc hoặc quyền của cơ quan quản lý.

**Bỏ qua truy cập từ xa và bản sao phụ.** Dữ liệu có thể được truy cập qua công cụ hỗ trợ, lưu trong nhật ký, bản sao lưu, môi trường kiểm thử hoặc hệ thống của nhà thầu phụ. Bản đồ chỉ có máy chủ chính sẽ không phản ánh đầy đủ hoạt động xử lý.

**Gộp mọi pháp nhân trong tập đoàn.** Các công ty con có thể có vai trò và nghĩa vụ khác nhau. Cần xác định chủ thể ký hợp đồng, kiểm soát dữ liệu, cung cấp dịch vụ và chịu trách nhiệm cho từng hoạt động.

**Coi tiêu chuẩn hoặc chứng nhận là bằng chứng tuân thủ toàn diện.** Chứng nhận có phạm vi, thời kỳ và tiêu chí cụ thể. Cần ánh xạ từng nghĩa vụ pháp lý và hợp đồng với kiểm soát, đồng thời ghi nhận khoảng trống ngoài phạm vi chứng nhận.

**Không cập nhật khi hoạt động thay đổi.** Một kết luận đúng tại thời điểm đánh giá có thể không còn phù hợp khi mở thị trường, thay nhà cung cấp hoặc thay luồng dữ liệu. Cần gắn việc rà soát phạm vi với quy trình quản lý thay đổi.

## 11. Câu hỏi tự kiểm tra

1. Vì sao vị trí đặt máy chủ không đủ để xác định toàn bộ khu vực pháp lý liên quan đến một dịch vụ trực tuyến?
2. Hãy nêu ít nhất bốn yếu tố kết nối có thể khiến một khu vực pháp lý cần được đưa vào đánh giá.
3. Phân biệt luật áp dụng cho hợp đồng với quy định bắt buộc có thể điều chỉnh hoạt động của tổ chức.
4. Vì sao truy cập dữ liệu từ xa của nhân viên hỗ trợ cần được đưa vào bản đồ dữ liệu?
5. Khi hai yêu cầu về lưu giữ và xóa dữ liệu khác nhau, tổ chức cần thực hiện những bước nào trước khi quyết định?
6. Hãy nêu ba sự kiện có thể kích hoạt việc rà soát lại phạm vi pháp lý.

## Kết luận

Phạm vi governance theo khu vực pháp lý được xác định từ các mối liên hệ thực tế giữa pháp nhân, hoạt động, thị trường, dữ liệu, nhân sự, hạ tầng, nhà cung cấp và hợp đồng với các hệ thống pháp luật có liên quan. Tổ chức cần lập bản đồ những mối liên hệ này, xác minh điều kiện áp dụng của từng nghĩa vụ, chuyển nghĩa vụ thành kiểm soát có chủ sở hữu và bằng chứng, rồi cập nhật khi hoạt động hoặc quy định thay đổi. Khi có chồng lấn hay xung đột, quyết định phải dựa trên phân tích pháp lý phù hợp, được phê duyệt đúng thẩm quyền và gắn với rủi ro còn lại. Cách làm đó giúp governance phản ánh đúng môi trường tổ chức đang hoạt động và hỗ trợ các quyết định an toàn thông tin có thể giải trình.
