# Quản trị third-party risk

Doanh nghiệp ngày càng phụ thuộc vào nhà cung cấp để vận hành nền tảng cloud, xử lý thanh toán, lưu trữ dữ liệu, hỗ trợ khách hàng, quản lý nhân sự và cung cấp dịch vụ kỹ thuật. Việc thuê ngoài giúp tổ chức tiếp cận năng lực chuyên môn và triển khai nhanh, nhưng cũng mở rộng ranh giới rủi ro. Một nhà cung cấp có thể truy cập dữ liệu nhạy cảm, vận hành thành phần trọng yếu hoặc phụ thuộc vào nhiều nhà cung cấp phụ mà khách hàng không trực tiếp quản lý.

**Third-party risk management (TPRM - quản trị rủi ro bên thứ ba)** là quá trình nhận diện, đánh giá, xử lý và giám sát rủi ro phát sinh từ các tổ chức bên ngoài cung cấp sản phẩm, dịch vụ hoặc hỗ trợ cho hoạt động của doanh nghiệp. Phạm vi có thể bao gồm nhà cung cấp trực tiếp, nhà thầu, đối tác, đơn vị xử lý dữ liệu và các bên phụ có ảnh hưởng đáng kể đến dịch vụ.

Bài học sử dụng một tình huống doanh nghiệp triển khai nền tảng chăm sóc khách hàng SaaS để thực hành toàn bộ vòng đời quản trị third-party risk: xác định phạm vi, phân loại mức trọng yếu, thẩm định, đánh giá rủi ro, lựa chọn kiểm soát, đàm phán hợp đồng, phê duyệt ngoại lệ, giám sát trong vận hành, ứng phó sự cố và chấm dứt quan hệ. Tình huống cho thấy trách nhiệm không kết thúc khi hợp đồng được ký hoặc khi nhà cung cấp đưa ra chứng nhận; tổ chức cần duy trì khả năng giám sát, truy vết và kiểm soát rủi ro còn lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện rủi ro từ nhà cung cấp trực tiếp và chuỗi cung ứng bên thứ ba.
- Phân loại nhà cung cấp theo mức độ quan trọng, dữ liệu và quyền truy cập.
- Thiết kế quy trình thẩm định trước khi lựa chọn và trong suốt vòng đời hợp đồng.
- Đánh giá bằng chứng bảo mật, quyền riêng tư, liên tục kinh doanh và quản lý nhà cung cấp phụ.
- Xây dựng risk register, kế hoạch xử lý và quyết định chấp nhận rủi ro còn lại.
- Chuyển yêu cầu bảo mật thành điều khoản hợp đồng và tiêu chí dịch vụ.
- Thiết kế giám sát liên tục, chỉ số, đánh giá lại và chuyển cấp.
- Phối hợp ứng phó sự cố liên quan nhà cung cấp và bảo toàn bằng chứng.
- Quản lý thay đổi, chấm dứt dịch vụ, trả/xóa dữ liệu và phương án thoát.
- Lập hồ sơ có thể truy vết phục vụ quyết định, kiểm toán và cải tiến.

## 1. Bối cảnh tình huống

### 1.1. Doanh nghiệp và nhu cầu thuê dịch vụ

Doanh nghiệp giả định **An Phúc Retail** hoạt động trong lĩnh vực bán lẻ đa kênh. Công ty có website, ứng dụng di động, trung tâm chăm sóc khách hàng và hệ thống quản lý đơn hàng. Dữ liệu khách hàng được sử dụng để hỗ trợ giao dịch, xử lý khiếu nại và cải thiện dịch vụ.

Ban điều hành phê duyệt chương trình thay thế công cụ chăm sóc khách hàng cũ bằng nền tảng SaaS **CareCloud**. Dịch vụ mới cung cấp:

- Quản lý hồ sơ và yêu cầu hỗ trợ của khách hàng.
- Tích hợp API với hệ thống đơn hàng và CRM nội bộ.
- Lưu trữ lịch sử trao đổi, tệp đính kèm và thông tin liên hệ.
- Dashboard phân tích chất lượng dịch vụ.
- Hỗ trợ kỹ thuật và vận hành nền tảng từ nhà cung cấp.

CareCloud đề xuất sử dụng một nhà cung cấp cloud để lưu trữ nền tảng và một đơn vị hỗ trợ vận hành tại khu vực khác. Nhà cung cấp cũng sử dụng một dịch vụ gửi thông báo và một công cụ phân tích để hỗ trợ hoạt động.

### 1.2. Dữ liệu và quyền truy cập

Nền tảng dự kiến xử lý:

- Họ tên, số điện thoại, email và mã khách hàng.
- Lịch sử đơn hàng và yêu cầu hỗ trợ.
- Nội dung trao đổi và tệp khách hàng gửi lên.
- Thông tin giao dịch ở mức cần thiết để hỗ trợ.
- Dữ liệu nhân viên chăm sóc khách hàng và nhật ký thao tác.

Nhân viên An Phúc truy cập qua tài khoản định danh doanh nghiệp. Một nhóm hỗ trợ CareCloud có thể được cấp quyền truy cập kỹ thuật khi xử lý sự cố. API kết nối với CRM và hệ thống đơn hàng được xác thực bằng thông tin xác thực do hai bên quản lý.

### 1.3. Các bên liên quan

| Bên liên quan | Vai trò trong tình huống |
|---|---|
| An Phúc Retail | Khách hàng, chủ sở hữu mục đích xử lý và quyết định sử dụng dịch vụ |
| CareCloud | Nhà cung cấp SaaS trực tiếp |
| Cloud hosting provider | Nhà cung cấp hạ tầng được CareCloud sử dụng |
| Support partner | Đơn vị hỗ trợ kỹ thuật do CareCloud thuê |
| Notification provider | Dịch vụ gửi thông báo |
| Analytics provider | Dịch vụ phân tích hoạt động nền tảng |
| Khách hàng cuối | Chủ thể có dữ liệu được xử lý |
| Nhóm nội bộ An Phúc | Kinh doanh, chăm sóc khách hàng, IT, an toàn thông tin, pháp chế, mua sắm và quản lý rủi ro |

### 1.4. Quyết định cần đưa ra

An Phúc cần quyết định có được phép đưa dữ liệu khách hàng và quy trình hỗ trợ lên CareCloud hay không, trong điều kiện nào và ai có thẩm quyền chấp nhận rủi ro còn lại. Quyết định phải dựa trên mức độ trọng yếu của dịch vụ, loại dữ liệu, quyền truy cập của nhà cung cấp, khả năng phục hồi, chuỗi cung ứng và các nghĩa vụ áp dụng.

## 2. Bước 1 - Nhận diện và lập danh mục bên thứ ba

Quản trị third-party risk bắt đầu bằng việc biết tổ chức đang phụ thuộc vào ai và dịch vụ nào. Nếu chỉ quản lý các hợp đồng được bộ phận mua sắm ghi nhận, tổ chức có thể bỏ sót dịch vụ SaaS do nhóm kỹ thuật tự đăng ký, nhà thầu phụ hoặc thành phần tích hợp.

### 2.1. Xác định phạm vi nhà cung cấp

An Phúc lập danh mục cho CareCloud và các bên liên quan, ghi:

- Tên pháp nhân và tên dịch vụ.
- Chủ sở hữu nghiệp vụ và chủ sở hữu kỹ thuật nội bộ.
- Sản phẩm, chức năng và quy trình được hỗ trợ.
- Loại dữ liệu được cung cấp, lưu trữ hoặc xử lý.
- Hệ thống và API được tích hợp.
- Quyền truy cập của nhân viên nhà cung cấp.
- Vị trí cung cấp, lưu trữ và hỗ trợ dịch vụ.
- Nhà cung cấp phụ và các phụ thuộc trọng yếu đã biết.
- Hợp đồng, SLA, ngày bắt đầu và ngày hết hạn.
- Trạng thái đánh giá rủi ro và ngày đánh giá tiếp theo.

### 2.2. Phân biệt bên thứ ba và bên thứ tư

Trong tình huống này, CareCloud là nhà cung cấp trực tiếp của An Phúc. Cloud hosting provider, Support partner, Notification provider và Analytics provider là các bên phụ trong chuỗi cung ứng của CareCloud. Từ góc nhìn An Phúc, các bên phụ này thường được gọi là fourth parties (bên thứ tư).

Không phải mọi bên thứ tư đều có mức ảnh hưởng như nhau. Một nhà cung cấp phụ có quyền truy cập dữ liệu khách hàng hoặc vận hành thành phần trọng yếu có thể tạo ra rủi ro đáng kể dù An Phúc không ký hợp đồng trực tiếp với họ. Cần xác định mức độ ảnh hưởng và khả năng tiếp cận dữ liệu thay vì chỉ đếm số lượng nhà cung cấp phụ.

### 2.3. Danh mục phụ thuộc minh họa

| Nhà cung cấp | Dịch vụ | Dữ liệu/quyền liên quan | Mức quan tâm ban đầu |
|---|---|---|---|
| CareCloud | Nền tảng SaaS chăm sóc khách hàng | Hồ sơ, lịch sử hỗ trợ, tệp đính kèm | Rất cao |
| Cloud hosting provider | Hạ tầng lưu trữ và xử lý | Hạ tầng nền, dữ liệu lưu trữ theo mô hình dịch vụ | Cao |
| Support partner | Hỗ trợ vận hành và xử lý lỗi | Có thể truy cập phiên hỗ trợ hoặc môi trường thật | Cao |
| Notification provider | Gửi thông báo | Số liên hệ và nội dung thông báo theo cấu hình | Trung bình đến cao |
| Analytics provider | Phân tích sử dụng | Sự kiện sử dụng và dữ liệu được cấu hình gửi đi | Trung bình đến cao |

Mức quan tâm ở bảng là đánh giá ban đầu để ưu tiên thẩm định, không phải kết luận cuối cùng. Cần xác minh dữ liệu, quyền, hợp đồng và vai trò thực tế của từng bên.

### 2.4. Kiểm tra tính đầy đủ của danh mục

Nhóm dự án yêu cầu CareCloud cung cấp sơ đồ kiến trúc, danh sách nhà cung cấp phụ, luồng dữ liệu và mô tả quyền hỗ trợ. An Phúc đối chiếu với:

- Kiến trúc tích hợp và danh sách API.
- Điều khoản hợp đồng và phụ lục xử lý dữ liệu.
- Danh mục dịch vụ và báo cáo bảo đảm của nhà cung cấp.
- Danh sách tài khoản hỗ trợ và cơ chế truy cập.
- Thông tin về vị trí lưu trữ, backup và hỗ trợ.
- Danh sách hệ thống nội bộ kết nối với CareCloud.

Nếu nhà cung cấp không công bố chi tiết một bên phụ vì lý do bảo mật, An Phúc vẫn cần đủ thông tin để đánh giá loại dịch vụ, vai trò, dữ liệu có thể tiếp cận, khu vực liên quan và cơ chế thông báo khi thay đổi. Không có thông tin không đồng nghĩa với không có rủi ro.

## 3. Bước 2 - Phân loại mức độ trọng yếu

Không nên áp dụng cùng một mức thẩm định cho mọi nhà cung cấp. Tổ chức cần phân loại theo tác động nếu dịch vụ bị gián đoạn, dữ liệu bị ảnh hưởng hoặc nhà cung cấp không đáp ứng nghĩa vụ.

### 3.1. Tiêu chí phân loại

An Phúc dùng các tiêu chí:

- Mức độ quan trọng của dịch vụ đối với hoạt động kinh doanh.
- Loại và độ nhạy cảm của dữ liệu được xử lý.
- Khối lượng dữ liệu và số lượng khách hàng liên quan.
- Quyền truy cập của nhà cung cấp và nhân sự hỗ trợ.
- Mức độ tích hợp với hệ thống nội bộ.
- Khả năng thay thế nhà cung cấp.
- Thời gian cần thiết để chuyển đổi hoặc khôi phục.
- Mức độ phụ thuộc vào nhà cung cấp phụ.
- Nghĩa vụ pháp lý, hợp đồng và cam kết với khách hàng.
- Lịch sử sự cố và phát hiện chưa khắc phục.

### 3.2. Mô hình phân loại minh họa

| Cấp | Mô tả | Cách quản lý |
|---|---|---|
| Cấp 1 - Trọng yếu | Dịch vụ ảnh hưởng lớn đến hoạt động, xử lý dữ liệu nhạy cảm hoặc có quyền rộng | Thẩm định chuyên sâu, phê duyệt cấp cao, giám sát thường xuyên và kế hoạch thoát |
| Cấp 2 - Quan trọng | Có ảnh hưởng đáng kể nhưng có phương án thay thế hoặc phạm vi dữ liệu hạn chế hơn | Thẩm định theo rủi ro, đánh giá định kỳ và theo dõi phát hiện |
| Cấp 3 - Thông thường | Phạm vi ảnh hưởng thấp, không xử lý dữ liệu nhạy cảm và ít phụ thuộc | Thẩm định cơ bản, điều khoản chuẩn và rà soát theo chu kỳ |

### 3.3. Phân loại CareCloud

CareCloud được xếp Cấp 1 - Trọng yếu vì:

- Hỗ trợ quy trình chăm sóc khách hàng trên nhiều kênh.
- Xử lý dữ liệu cá nhân và lịch sử trao đổi.
- Tích hợp với CRM và hệ thống đơn hàng.
- Có nhân sự nhà cung cấp có thể cần truy cập hỗ trợ.
- Gián đoạn dịch vụ ảnh hưởng hoạt động hỗ trợ và xử lý khiếu nại.
- Chuyển đổi sang nền tảng khác cần thời gian và xử lý dữ liệu.

Phân loại này quyết định độ sâu thẩm định, mức phê duyệt, tần suất giám sát và yêu cầu hợp đồng.

## 4. Bước 3 - Thẩm định trước khi ký hợp đồng

Thẩm định (due diligence) thu thập và đánh giá thông tin để xác định nhà cung cấp có năng lực, kiểm soát và cam kết phù hợp với mức rủi ro hay không. Thẩm định cần dựa trên bằng chứng và phạm vi dịch vụ cụ thể.

### 4.1. Nhóm nội dung thẩm định

| Nhóm | Câu hỏi cần xác minh |
|---|---|
| Quản trị và pháp nhân | Pháp nhân nào ký hợp đồng, ai chịu trách nhiệm dịch vụ và có thay đổi sở hữu nào không? |
| An toàn thông tin | Có chính sách, quản lý rủi ro, phân quyền, mã hóa, logging và xử lý lỗ hổng không? |
| Quyền riêng tư và dữ liệu | Dữ liệu được xử lý ở đâu, vì mục đích gì, lưu bao lâu và xóa thế nào? |
| IAM và nhân sự | Nhân viên hỗ trợ được cấp quyền ra sao, có kiểm tra nhân sự và thu hồi quyền không? |
| Kiến trúc và vận hành | Dịch vụ có phân tách tenant, quản lý cấu hình, vá lỗi và giám sát không? |
| Liên tục kinh doanh | Có backup, recovery, diễn tập và mục tiêu RTO/RPO không? |
| Sự cố | Có quy trình thông báo, điều tra, bảo toàn bằng chứng và phối hợp không? |
| Nhà cung cấp phụ | Có danh sách, tiêu chí phê duyệt, giám sát và thông báo thay đổi không? |
| Tài chính và năng lực | Có khả năng duy trì dịch vụ, hỗ trợ và đầu tư kiểm soát không? |
| Hợp đồng và tuân thủ | Có điều khoản bảo mật, quyền kiểm tra, SLA, xử lý dữ liệu và chấm dứt không? |

### 4.2. Yêu cầu bằng chứng

An Phúc yêu cầu CareCloud cung cấp các tài liệu phù hợp:

- Sơ đồ kiến trúc và luồng dữ liệu.
- Mô tả mô hình shared responsibility.
- Chính sách an toàn thông tin và quyền riêng tư.
- Báo cáo kiểm toán hoặc báo cáo đảm bảo độc lập có phạm vi liên quan.
- Chứng nhận phù hợp nếu có, kèm phạm vi và thời hạn.
- Kết quả kiểm thử xâm nhập hoặc tóm tắt khắc phục được phép chia sẻ.
- Quy trình quản lý lỗ hổng và bản vá.
- Quy trình IAM, quản lý quyền đặc quyền và truy cập hỗ trợ.
- Kế hoạch liên tục kinh doanh và phục hồi.
- Quy trình ứng phó sự cố và thông báo.
- Danh sách nhà cung cấp phụ và cơ chế quản lý thay đổi.
- Quy trình trả, xuất và xóa dữ liệu khi kết thúc dịch vụ.

Một chứng nhận hoặc báo cáo kiểm toán không chứng minh mọi cấu hình và workload của An Phúc đều an toàn. Cần xem phạm vi, thời kỳ, ngoại lệ, phát hiện, dịch vụ bao phủ và trách nhiệm khách hàng.

### 4.3. Câu hỏi thẩm định cụ thể

**Về dữ liệu**

- CareCloud xử lý dữ liệu nào và có dùng dữ liệu để huấn luyện, phân tích hoặc mục đích riêng không?
- Dữ liệu được lưu và backup tại khu vực nào?
- Ai có thể truy cập dữ liệu ở dạng rõ?
- Dữ liệu được mã hóa khi truyền và khi lưu bằng cơ chế nào?
- Khách hàng có thể yêu cầu xuất, sửa và xóa dữ liệu ra sao?

**Về truy cập hỗ trợ**

- Nhân viên hỗ trợ có tài khoản cá nhân không?
- Quyền có được cấp theo phiên và thời hạn không?
- Có phê duyệt của khách hàng trước khi truy cập môi trường thật không?
- Phiên hỗ trợ có được ghi log và giám sát không?
- Quyền có được thu hồi khi kết thúc yêu cầu không?

**Về sự cố**

- Nhà cung cấp thông báo sự cố trong thời hạn nào theo hợp đồng?
- Có cung cấp thông tin tác động và cập nhật tiến độ không?
- Có hỗ trợ bảo toàn log và bằng chứng không?
- Ai là đầu mối điều phối giữa hai bên?

**Về khả năng phục hồi**

- Dịch vụ có mục tiêu RTO/RPO được công bố không?
- Backup có được thử khôi phục không?
- Khách hàng có thể nhận bản xuất dữ liệu ở định dạng sử dụng được không?
- Có phụ thuộc vào một vùng hoặc nhà cung cấp phụ duy nhất không?

### 4.4. Đánh giá chất lượng bằng chứng

Mỗi tài liệu cần được đánh giá theo:

- Nguồn và tính xác thực.
- Phạm vi dịch vụ được bao phủ.
- Thời kỳ áp dụng và ngày hết hạn.
- Phát hiện, ngoại lệ và kế hoạch khắc phục.
- Mức độc lập của bên đánh giá.
- Mức liên quan đến dữ liệu và cấu hình An Phúc sử dụng.
- Khoảng trống chưa được chứng minh.

Nếu nhà cung cấp chỉ đưa ra câu trả lời “có kiểm soát” mà không cung cấp mô tả hoặc bằng chứng phù hợp, ghi nhận là thông tin chưa được xác minh.

## 5. Bước 4 - Đánh giá rủi ro bên thứ ba

Sau thẩm định, An Phúc chuyển thông tin thành các kịch bản rủi ro có thể đánh giá và xử lý. Đánh giá cần xem cả rủi ro vốn có (inherent risk) trước kiểm soát và rủi ro còn lại (residual risk) sau khi xét kiểm soát.

### 5.1. Phát biểu rủi ro

Một phát biểu rủi ro có thể theo cấu trúc:

> Do [nguyên nhân/điều kiện], [sự kiện rủi ro] có thể xảy ra, dẫn đến [hệ quả đối với mục tiêu].

Ví dụ:

> Do nhân viên nhà cung cấp và nhà cung cấp phụ có thể truy cập dữ liệu khách hàng trong quá trình hỗ trợ nhưng phạm vi và thời hạn truy cập chưa được xác minh đầy đủ, dữ liệu có thể bị truy cập hoặc sao chép ngoài mục đích, dẫn đến vi phạm bảo mật, ảnh hưởng khách hàng và phát sinh nghĩa vụ xử lý.

### 5.2. Risk register minh họa

| ID | Kịch bản rủi ro | Tác động chính | Kiểm soát cần xác minh |
|---|---|---|---|
| TPR-01 | Tài khoản hỗ trợ nhà cung cấp bị lạm dụng | Lộ hoặc sửa đổi dữ liệu khách hàng | MFA, quyền theo phiên, phê duyệt, log và thu hồi |
| TPR-02 | Cấu hình hoặc lỗi nền tảng làm dữ liệu bị truy cập ngoài phạm vi | Mất bảo mật và nghĩa vụ xử lý | Tenant isolation, IAM, mã hóa, kiểm thử và giám sát |
| TPR-03 | Nhà cung cấp hoặc bên phụ gặp sự cố kéo dài | Gián đoạn chăm sóc khách hàng | BCP, backup, RTO/RPO, phương án thủ công |
| TPR-04 | Nhà cung cấp phụ xử lý dữ liệu ngoài phạm vi đã đánh giá | Mất kiểm soát chuỗi cung ứng | Danh sách subprocessor, thông báo thay đổi và quyền phản đối phù hợp |
| TPR-05 | Không xuất hoặc xóa được dữ liệu khi chấm dứt | Khóa chặt nhà cung cấp và tồn lưu dữ liệu | Điều khoản exit, định dạng xuất, chứng nhận xóa |
| TPR-06 | Tích hợp API dùng thông tin xác thực dài hạn | Truy cập trái phép hệ thống nội bộ | Secret management, scope hẹp, rotation và monitoring |
| TPR-07 | Bằng chứng bảo mật không bao phủ dịch vụ đang dùng | Quyết định dựa trên mức đảm bảo không phù hợp | Scope review, gap analysis và kiểm tra bổ sung |

### 5.3. Đánh giá khả năng và tác động

An Phúc dùng thang đánh giá nội bộ từ 1 đến 5 cho khả năng và tác động. Mỗi mức cần được định nghĩa trong phương pháp của tổ chức; ví dụ trong bài chỉ minh họa cách ghi nhận.

| Điểm | Khả năng | Tác động |
|---:|---|---|
| 1 | Hiếm, ít dấu hiệu và có kiểm soát mạnh | Nhỏ, phạm vi hẹp, dễ khôi phục |
| 2 | Không thường xuyên | Hạn chế, ảnh hưởng ngắn |
| 3 | Có thể xảy ra | Ảnh hưởng đáng kể đến một quy trình hoặc nhóm |
| 4 | Có khả năng cao hoặc đã có dấu hiệu | Ảnh hưởng lớn đến dữ liệu, khách hàng hoặc dịch vụ |
| 5 | Rất cao hoặc điều kiện phơi nhiễm rõ | Ảnh hưởng nghiêm trọng, rộng hoặc khó phục hồi |

Điểm rủi ro có thể tính bằng khả năng nhân tác động để hỗ trợ phân nhóm. Không nên xem phép nhân này là xác suất chính xác hoặc thay thế đánh giá định tính. Các kịch bản có nghĩa vụ hoặc tác động đặc biệt có thể cần chuyển cấp dù điểm tổng hợp chưa cao.

### 5.4. Bảng đánh giá giả định

| Rủi ro | Khả năng | Tác động | Điểm minh họa | Nhận định |
|---|---:|---:|---:|---|
| TPR-01 - Lạm dụng quyền hỗ trợ | 3 | 5 | 15 | Cao |
| TPR-02 - Truy cập dữ liệu ngoài phạm vi | 3 | 5 | 15 | Cao |
| TPR-03 - Gián đoạn nền tảng | 3 | 4 | 12 | Cao |
| TPR-04 - Rủi ro nhà cung cấp phụ | 3 | 4 | 12 | Cao |
| TPR-05 - Không thể thoát dịch vụ | 3 | 4 | 12 | Cao |
| TPR-06 - Lộ thông tin xác thực API | 3 | 5 | 15 | Cao |
| TPR-07 - Bằng chứng không đủ phạm vi | 4 | 3 | 12 | Cao |

Các điểm số là giả định phục vụ bài tập, không phải kết quả thẩm định CareCloud thực tế.

### 5.5. Xem xét rủi ro vốn có và rủi ro còn lại

Không nên giảm điểm rủi ro chỉ vì nhà cung cấp nói rằng họ có kiểm soát. Cần đánh giá thiết kế, phạm vi triển khai và bằng chứng vận hành của kiểm soát. Nếu kiểm soát chưa được xác minh, mức giảm rủi ro phải thận trọng.

Ví dụ, CareCloud cho biết hỗ trợ kỹ thuật dùng MFA. An Phúc cần xác minh MFA có áp dụng cho toàn bộ tài khoản hỗ trợ, có ngoại lệ hay không, có ghi nhận phiên và có giới hạn quyền không. Nếu chỉ xác minh được MFA nhưng chưa biết quyền truy cập dữ liệu được kiểm soát ra sao, rủi ro lạm dụng vẫn còn đáng kể.

## 6. Bước 5 - Chọn biện pháp xử lý

Sau đánh giá, tổ chức quyết định tránh, giảm, chuyển giao hoặc chấp nhận rủi ro theo chính sách và thẩm quyền. Trong thực tế, rủi ro nhà cung cấp thường cần kết hợp nhiều biện pháp.

### 6.1. Các lựa chọn xử lý

- **Avoid:** không sử dụng dịch vụ hoặc không đưa loại dữ liệu nhất định lên dịch vụ.
- **Mitigate:** bổ sung kiểm soát, giới hạn quyền, mã hóa, giám sát, dự phòng hoặc điều khoản.
- **Transfer/share:** phân bổ một phần trách nhiệm hoặc tổn thất qua hợp đồng, bảo hiểm hay cơ chế khác; việc này không xóa mọi trách nhiệm của tổ chức.
- **Accept:** chấp nhận rủi ro còn lại theo đúng thẩm quyền, có căn cứ và điều kiện xem xét lại.

### 6.2. Kế hoạch xử lý theo rủi ro

| Rủi ro | Biện pháp dự kiến | Chủ sở hữu nội bộ |
|---|---|---|
| TPR-01 - Quyền hỗ trợ | Truy cập theo phiên, phê duyệt của An Phúc, MFA, ghi log và xác minh thu hồi | IAM Lead và Service Owner |
| TPR-02 - Dữ liệu ngoài phạm vi | Xác minh phân tách tenant, mã hóa, quyền dữ liệu, kiểm thử và giám sát | Data Owner và Security |
| TPR-03 - Gián đoạn | Xác định RTO/RPO, kiểm thử phục hồi, quy trình hỗ trợ thủ công | Business Continuity Owner |
| TPR-04 - Nhà cung cấp phụ | Danh sách phụ, đánh giá theo rủi ro, thông báo thay đổi và quyền xử lý | Vendor Risk Owner |
| TPR-05 - Khó thoát dịch vụ | Kiểm thử xuất dữ liệu, định dạng mở, kế hoạch chuyển đổi và chứng nhận xóa | Procurement và IT |
| TPR-06 - API credential | Secret vault, quyền scope hẹp, xoay vòng và cảnh báo sử dụng bất thường | Integration Owner |
| TPR-07 - Bằng chứng thiếu | Yêu cầu tài liệu bổ sung, kiểm tra độc lập hoặc giới hạn phạm vi sử dụng | CISO và Compliance |

### 6.3. Điều kiện trước khi go-live

An Phúc xác định một số điều kiện phải hoàn tất trước khi đưa dữ liệu thật vào hệ thống:

- Xác minh danh sách dữ liệu và luồng xử lý.
- Hoàn tất đánh giá quyền truy cập hỗ trợ.
- Có điều khoản bảo mật và xử lý dữ liệu được phê duyệt.
- Có cơ chế thông báo sự cố và đầu mối hai bên.
- Xác minh kiểm soát IAM, mã hóa, logging và phân tách tenant phù hợp.
- Có kết quả kiểm thử tích hợp và kiểm soát API.
- Có phương án backup, xuất dữ liệu và phục hồi được chấp nhận.
- Có chủ sở hữu, chỉ số giám sát và lịch đánh giá lại.

Điều kiện nào chưa hoàn tất cần được ghi rõ, đánh giá tác động và xử lý theo thẩm quyền. Không nên coi việc ký hợp đồng là bằng chứng mọi điều kiện kỹ thuật đã được triển khai.

## 7. Bước 6 - Đưa yêu cầu vào hợp đồng

Hợp đồng là một phần quan trọng của kiểm soát third-party risk. Các yêu cầu cần đủ cụ thể để xác định trách nhiệm, thời hạn, bằng chứng và quyền xử lý khi nhà cung cấp không đáp ứng.

### 7.1. Các nhóm điều khoản

| Nhóm điều khoản | Nội dung cần xác định |
|---|---|
| Phạm vi dịch vụ | Dịch vụ, chức năng, môi trường và mức hỗ trợ |
| Dữ liệu | Loại dữ liệu, mục đích, vai trò xử lý và giới hạn sử dụng |
| Bảo mật | Kiểm soát IAM, mã hóa, logging, lỗ hổng và bảo vệ môi trường |
| Quyền truy cập | Nhân sự, hỗ trợ, quyền đặc quyền, phê duyệt và thu hồi |
| Nhà cung cấp phụ | Điều kiện sử dụng, danh sách, thông báo thay đổi và trách nhiệm |
| Sự cố | Thời hạn thông báo, nội dung cập nhật, phối hợp và bằng chứng |
| Kiểm toán | Báo cáo đảm bảo, quyền kiểm tra và xử lý phát hiện |
| SLA | Sẵn sàng, hỗ trợ, phản hồi và khắc phục |
| BCP/DR | RTO/RPO, backup, kiểm thử và hỗ trợ phục hồi |
| Lưu giữ/xóa | Thời hạn, xuất dữ liệu, xóa và chứng nhận |
| Chấm dứt | Chuyển giao, hỗ trợ thoát, xóa dữ liệu và thu hồi quyền |
| Thay đổi | Thông báo thay đổi dịch vụ, khu vực, kiến trúc hoặc bên phụ |

Điều khoản cụ thể cần được pháp chế và bộ phận chuyên môn rà soát theo loại dịch vụ, pháp luật, hợp đồng và năng lực đàm phán. Bảng trên là cấu trúc kiểm soát, không phải mẫu điều khoản pháp lý hoàn chỉnh.

### 7.2. Điều khoản thông báo sự cố

Hợp đồng nên xác định:

- Sự kiện nào thuộc phạm vi thông báo.
- Thời điểm bắt đầu tính thời hạn.
- Kênh và đầu mối nhận thông báo.
- Nội dung tối thiểu ban đầu.
- Tần suất cập nhật khi điều tra tiếp diễn.
- Hỗ trợ bảo toàn bằng chứng và điều tra.
- Phối hợp khắc phục và phục hồi.
- Cách xử lý khi nhà cung cấp phụ là nguồn sự cố.

Thời hạn phải được xác định theo nghĩa vụ áp dụng và nhu cầu quản trị của tổ chức. Không nên mặc định một thời hạn duy nhất phù hợp với mọi loại sự cố và mọi dịch vụ.

### 7.3. Điều khoản về nhà cung cấp phụ

An Phúc yêu cầu CareCloud:

- Duy trì danh sách nhà cung cấp phụ có liên quan.
- Mô tả dịch vụ và loại dữ liệu mà mỗi bên phụ xử lý.
- Thông báo trước các thay đổi trọng yếu theo cơ chế thỏa thuận.
- Bảo đảm nghĩa vụ bảo mật phù hợp được áp dụng xuống bên phụ.
- Chịu trách nhiệm theo hợp đồng đối với dịch vụ thuê phụ trong phạm vi cam kết.
- Hỗ trợ đánh giá rủi ro và điều tra sự cố có liên quan.

Quyền phản đối hoặc chấm dứt khi có thay đổi nhà cung cấp phụ cần được đàm phán và xác định rõ điều kiện, thời hạn, phương án thay thế và tác động dịch vụ.

### 7.4. SLA và chỉ số dịch vụ

SLA có thể quy định:

- Mục tiêu sẵn sàng dịch vụ và cách đo.
- Thời gian phản hồi yêu cầu hỗ trợ theo mức độ.
- Thời gian cập nhật khi có sự cố.
- Mục tiêu khôi phục và điều kiện áp dụng.
- Quy trình báo cáo vi phạm.
- Cơ chế khắc phục và rà soát nguyên nhân.

Service credit hoặc bồi thường theo hợp đồng không thay thế việc đánh giá rủi ro. Một khoản tín dụng dịch vụ không khôi phục được dữ liệu, niềm tin khách hàng hoặc nghĩa vụ của An Phúc.

## 8. Bước 7 - Phê duyệt và quản lý rủi ro còn lại

Trước khi go-live, An Phúc tổng hợp kết quả thẩm định, đánh giá rủi ro, kế hoạch xử lý và các điều kiện hợp đồng để trình phê duyệt.

### 8.1. Hồ sơ quyết định

Hồ sơ cần có:

- Mục đích sử dụng và lợi ích nghiệp vụ.
- Phạm vi dịch vụ, dữ liệu và tích hợp.
- Phân loại trọng yếu.
- Danh sách nhà cung cấp phụ.
- Kết quả due diligence và giới hạn bằng chứng.
- Risk register và điểm rủi ro vốn có.
- Kiểm soát hiện có và kiểm soát cần bổ sung.
- Rủi ro còn lại sau xử lý.
- Điều kiện go-live và ngoại lệ.
- Chủ sở hữu rủi ro và người phê duyệt.
- Ngày đánh giá lại và điều kiện tái phê duyệt.

### 8.2. Quyết định chấp nhận

Chấp nhận rủi ro phải do người có thẩm quyền thực hiện theo ma trận phê duyệt. Chủ sở hữu nghiệp vụ cần hiểu tác động; CISO hoặc chức năng rủi ro tư vấn về mức phơi nhiễm; pháp chế và tuân thủ đánh giá nghĩa vụ; bộ phận mua sắm quản lý điều khoản.

Không nên dùng một chữ ký chung để thay thế các xác nhận chuyên môn cần thiết. Nếu rủi ro vượt khẩu vị hoặc liên quan nghĩa vụ không thể miễn trừ, cần chuyển cấp hoặc không triển khai cho đến khi có phương án phù hợp.

### 8.3. Ngoại lệ có điều kiện

Giả sử CareCloud chưa thể cung cấp báo cáo kiểm thử phục hồi gần nhất trước ngày dự kiến go-live. An Phúc có thể xem xét:

- Giới hạn giai đoạn thử nghiệm với dữ liệu tổng hợp hoặc dữ liệu đã giảm định danh.
- Không đưa dữ liệu thật vào dịch vụ cho đến khi bằng chứng được xác minh.
- Yêu cầu CareCloud cung cấp kết quả kiểm thử và kế hoạch khắc phục trong thời hạn.
- Xác định người phê duyệt và ngày hết hạn ngoại lệ.
- Quy định điều kiện dừng nếu bằng chứng không đạt.

Đây là ví dụ về biện pháp giảm phạm vi trong thời gian chờ, không phải khuyến nghị chấp nhận rủi ro cho mọi tình huống. Mọi ngoại lệ phải phù hợp nghĩa vụ, chính sách và thẩm quyền.

### 8.4. Rủi ro còn lại sau xử lý

| Rủi ro | Kiểm soát được xác minh | Rủi ro còn lại minh họa | Quyết định cần thiết |
|---|---|---|---|
| Quyền hỗ trợ | MFA, truy cập theo phiên và phê duyệt | Trung bình | Chấp nhận có điều kiện, giám sát log |
| Dữ liệu ngoài phạm vi | Phân tách tenant và mã hóa được xác minh một phần | Cao | Chưa cho dữ liệu thật đến khi xác minh bổ sung |
| Gián đoạn dịch vụ | SLA và kế hoạch khôi phục đã được cung cấp | Trung bình | Yêu cầu diễn tập và kiểm tra kết quả |
| Nhà cung cấp phụ | Có danh sách nhưng thông tin một bên còn thiếu | Trung bình đến cao | Yêu cầu cập nhật trước khi mở rộng dữ liệu |
| Khó thoát dịch vụ | Có chức năng xuất nhưng chưa kiểm thử toàn bộ | Cao | Thử xuất dữ liệu trước khi cam kết dài hạn |
| API credential | Secret vault và scope hẹp đã triển khai | Thấp đến trung bình | Theo dõi rotation và truy cập bất thường |

Mức rủi ro trong bảng chỉ là giả định. Mức thực tế phải được xác định sau khi kiểm tra bằng chứng và áp dụng phương pháp đánh giá của tổ chức.

## 9. Bước 8 - Onboarding và triển khai kiểm soát

Sau phê duyệt, tổ chức cần bảo đảm các kiểm soát đã cam kết được triển khai trước khi dữ liệu hoặc quyền truy cập được mở rộng.

### 9.1. Kiểm soát danh tính

- Sử dụng federation hoặc cơ chế xác thực được phê duyệt khi phù hợp.
- Bật MFA cho tài khoản quản trị và hỗ trợ.
- Dùng tài khoản cá nhân, tránh tài khoản dùng chung.
- Giới hạn quyền theo vai trò và phạm vi dữ liệu.
- Cấp quyền hỗ trợ theo phiên, có thời hạn và phê duyệt.
- Thu hồi quyền sau khi kết thúc công việc.
- Ghi log phiên và thao tác quản trị.
- Rà soát quyền theo chu kỳ và theo sự kiện.

### 9.2. Kiểm soát tích hợp API

- Tách credential theo môi trường và mục đích.
- Dùng secret vault hoặc cơ chế quản lý bí mật được phê duyệt.
- Giới hạn scope và tài nguyên có thể truy cập.
- Xoay vòng và thu hồi credential.
- Theo dõi bất thường về lưu lượng và phạm vi truy cập.
- Không ghi secret vào mã nguồn, ticket hoặc log.
- Có quy trình xử lý khi credential bị lộ.

### 9.3. Kiểm soát dữ liệu

- Chỉ chuyển dữ liệu cần thiết cho mục đích dịch vụ.
- Xác định trường dữ liệu được gửi qua API.
- Phân loại dữ liệu và gắn nhãn phù hợp.
- Kiểm soát tệp đính kèm và quyền xuất.
- Xác minh mã hóa và quản lý khóa theo trách nhiệm.
- Thiết lập thời hạn lưu giữ và xử lý yêu cầu xóa.
- Kiểm tra dữ liệu trong môi trường thử nghiệm.

### 9.4. Kiểm soát vận hành

- Ghi nhận tài sản, chủ sở hữu và phụ thuộc.
- Bật log cần thiết và kiểm tra khả năng truy xuất.
- Xác định đầu mối hỗ trợ và chuyển cấp.
- Tích hợp cảnh báo sự cố phù hợp.
- Kiểm thử backup, xuất dữ liệu và phục hồi.
- Lưu hồ sơ cấu hình, thay đổi và phê duyệt.
- Thiết lập dashboard giám sát nhà cung cấp.

## 10. Bước 9 - Giám sát trong suốt vòng đời

Thẩm định ban đầu chỉ phản ánh tình trạng tại thời điểm đánh giá. Nhà cung cấp có thể thay đổi kiến trúc, nhân sự, nhà cung cấp phụ, khu vực lưu trữ, quyền hỗ trợ hoặc tình hình tài chính. An Phúc cần giám sát liên tục và đánh giá lại theo rủi ro.

### 10.1. Các hoạt động giám sát

- Rà soát SLA và chất lượng dịch vụ.
- Theo dõi sự cố và thông báo từ nhà cung cấp.
- Xem xét báo cáo kiểm toán, chứng nhận và phát hiện mới.
- Theo dõi lỗ hổng và thời hạn khắc phục.
- Rà soát quyền truy cập hỗ trợ.
- Kiểm tra danh sách nhà cung cấp phụ.
- Theo dõi thay đổi về kiến trúc, dữ liệu và khu vực.
- Kiểm tra backup, recovery và kết quả diễn tập.
- Theo dõi vi phạm hợp đồng hoặc cam kết.
- Đánh giá tài chính và khả năng duy trì dịch vụ khi phù hợp.

### 10.2. Chu kỳ đánh giá theo rủi ro

| Mức nhà cung cấp | Chu kỳ tham khảo | Sự kiện cần đánh giá lại |
|---|---|---|
| Trọng yếu | Ít nhất hằng năm và theo dõi các chỉ số thường xuyên hơn | Sự cố nghiêm trọng, thay đổi bên phụ, thay đổi dữ liệu hoặc kiến trúc |
| Quan trọng | Theo chu kỳ được xác định trong chính sách, thường xuyên hơn khi có phát hiện | Thay đổi dịch vụ, hợp đồng hoặc mức truy cập |
| Thông thường | Theo chu kỳ dài hơn và theo sự kiện | Mở rộng phạm vi, xử lý dữ liệu mới hoặc phát hiện rủi ro |

Chu kỳ cụ thể cần dựa trên khẩu vị rủi ro, nghĩa vụ và chính sách của tổ chức. Theo dõi liên tục không nhất thiết có nghĩa con người phải đánh giá mọi chỉ số mỗi ngày; có thể dùng cảnh báo tự động kết hợp rà soát định kỳ.

### 10.3. KRI cho nhà cung cấp

| KRI | Cách đo | Tín hiệu cần quan tâm |
|---|---|---|
| Đánh giá nhà cung cấp trọng yếu quá hạn | Số hoặc tỷ lệ hồ sơ đến hạn chưa hoàn tất | Thiếu thông tin cập nhật về kiểm soát |
| Phát hiện nghiêm trọng còn mở | Số phát hiện chưa có bằng chứng khắc phục | Khoảng trống kiểm soát kéo dài |
| Sự cố vượt thời hạn thông báo | Số sự cố không đáp ứng thời hạn thỏa thuận | Khả năng phối hợp và nghĩa vụ |
| Nhà cung cấp phụ chưa được đánh giá | Số bên phụ trọng yếu chưa có đánh giá phù hợp | Điểm mù chuỗi cung ứng |
| Vi phạm SLA trọng yếu | Số lần vi phạm theo kỳ | Khả năng cung cấp dịch vụ |
| Kiểm thử recovery không đạt | Số lần không đáp ứng mục tiêu được phê duyệt | Khả năng phục hồi chưa đủ |
| Quyền hỗ trợ quá hạn | Số phiên/quyền chưa thu hồi đúng hạn | Rủi ro truy cập tồn dư |
| Kế hoạch thoát chưa được kiểm thử | Trạng thái kiểm tra khả năng xuất/chuyển dữ liệu | Phụ thuộc và khóa chặt nhà cung cấp |

KRI cần có định nghĩa, nguồn, ngưỡng, chủ sở hữu và hành động. Không nên dùng một tỷ lệ tổng thể để che khuất một phát hiện nghiêm trọng tại nhà cung cấp trọng yếu.

### 10.4. Thay đổi nhà cung cấp phụ

Khi CareCloud đề xuất dùng một nhà cung cấp phân tích mới, An Phúc cần:

1. Xác định dữ liệu nào sẽ được gửi.
2. Xác định mục đích và quyền truy cập.
3. Kiểm tra khu vực xử lý và lưu trữ.
4. Đánh giá kiểm soát và hợp đồng liên quan.
5. Xem xét tác động đến nghĩa vụ và luồng dữ liệu.
6. Phê duyệt hoặc phản đối theo điều khoản đã thỏa thuận.
7. Cập nhật danh mục, risk register và hồ sơ xử lý dữ liệu.

Không nên cho rằng nhà cung cấp trực tiếp đã được phê duyệt thì mọi nhà cung cấp phụ mới cũng tự động được chấp nhận.

## 11. Bước 10 - Ứng phó sự cố trong chuỗi cung ứng

Trong giai đoạn vận hành, An Phúc nhận được thông báo từ CareCloud rằng tài khoản hỗ trợ của một đối tác kỹ thuật có hoạt động bất thường. Nhà cung cấp tạm khóa tài khoản và đang điều tra. Chưa xác định được dữ liệu nào bị truy cập.

### 11.1. Kích hoạt quy trình

An Phúc mở hồ sơ sự cố bên thứ ba, chỉ định người điều phối và tập hợp:

- Chủ sở hữu dịch vụ CareCloud.
- SOC và nhóm an toàn thông tin.
- IAM và nhóm tích hợp.
- Chủ sở hữu dữ liệu.
- Pháp chế/quyền riêng tư.
- Vendor manager và bộ phận mua sắm.
- Đại diện CareCloud theo kênh hợp đồng.

### 11.2. Các câu hỏi ban đầu

- Tài khoản nào có hoạt động bất thường?
- Tài khoản thuộc CareCloud hay Support partner?
- Quyền của tài khoản cho phép truy cập những hệ thống và dữ liệu nào?
- Có MFA, ghi log phiên và phê duyệt truy cập không?
- Khoảng thời gian hoạt động cần kiểm tra là gì?
- Có bằng chứng truy cập, xuất hoặc sửa dữ liệu không?
- Tài khoản có được dùng để truy cập hệ thống khác không?
- Nhà cung cấp phụ hoặc dịch vụ tích hợp nào liên quan?

### 11.3. Hành động kiểm soát

An Phúc phối hợp với CareCloud để:

- Tạm dừng quyền hỗ trợ liên quan theo cơ chế được phê duyệt.
- Thu hồi hoặc thay credential có nguy cơ bị ảnh hưởng.
- Kiểm tra log truy cập và hoạt động API.
- Bảo toàn bằng chứng theo quy trình.
- Xác định dữ liệu và khách hàng có thể bị ảnh hưởng.
- Theo dõi các dấu hiệu liên quan trên hệ thống nội bộ.
- Đánh giá khả năng tiếp tục dịch vụ với quyền bị giới hạn.

Không nên tự ý xóa log hoặc thay đổi môi trường trước khi phối hợp bảo toàn bằng chứng. Mọi hành động khẩn cấp cần được ghi nhận theo quy trình ứng phó.

### 11.4. Phối hợp thông báo

Pháp chế và quyền riêng tư đánh giá nghĩa vụ thông báo theo luật, hợp đồng và vai trò xử lý dữ liệu. An Phúc cần yêu cầu CareCloud cập nhật:

- Phạm vi sự cố đã xác nhận.
- Dữ liệu và dịch vụ có thể bị ảnh hưởng.
- Biện pháp cô lập và khắc phục.
- Các bên phụ liên quan.
- Bằng chứng và giới hạn điều tra.
- Thời điểm cập nhật tiếp theo.

Không nên đưa ra kết luận “không có dữ liệu bị ảnh hưởng” chỉ vì nhà cung cấp chưa phát hiện dấu hiệu. Cần ghi rõ nguồn, phạm vi log và giới hạn điều tra.

### 11.5. Sau sự cố

An Phúc tổ chức post-incident review để đánh giá:

- Vì sao tài khoản đối tác có quyền truy cập và quyền có phù hợp không.
- Cơ chế phê duyệt và giám sát phiên hỗ trợ.
- Chất lượng thông báo và phối hợp nhà cung cấp.
- Khả năng truy xuất log và bằng chứng.
- Tác động đến dữ liệu và nghĩa vụ.
- Tính đầy đủ của điều khoản hợp đồng.
- Cần thay đổi KRI, guardrails hoặc chu kỳ rà soát nào.

Kết quả được đưa vào risk register, hồ sơ nhà cung cấp và action register.

## 12. Bước 11 - Quản lý thay đổi và gia hạn hợp đồng

Rủi ro có thể thay đổi khi nhà cung cấp mở rộng dịch vụ, thay đổi kiến trúc, tăng quyền truy cập hoặc điều chỉnh điều khoản. Mọi thay đổi trọng yếu cần được đánh giá trước khi áp dụng.

### 12.1. Sự kiện kích hoạt đánh giá lại

- Thêm loại dữ liệu hoặc mục đích xử lý.
- Mở rộng quyền truy cập cho nhà cung cấp.
- Thay đổi khu vực lưu trữ hoặc hỗ trợ.
- Bổ sung hoặc thay thế nhà cung cấp phụ.
- Thay đổi kiến trúc, mô hình tenant hoặc API.
- Có sự cố nghiêm trọng hoặc phát hiện kiểm toán.
- Thay đổi quyền sở hữu hoặc tình hình tài chính.
- Gia hạn hợp đồng hoặc thay đổi SLA.
- Thay đổi yêu cầu pháp lý, quản lý hoặc khách hàng.

### 12.2. Quy trình thay đổi

1. Nhà cung cấp hoặc chủ sở hữu nội bộ ghi nhận thay đổi.
2. Xác định dịch vụ, dữ liệu và bên phụ bị ảnh hưởng.
3. Đánh giá rủi ro và nghĩa vụ.
4. Xác định kiểm soát hoặc điều khoản cần thay đổi.
5. Tham vấn các bên liên quan.
6. Phê duyệt theo thẩm quyền.
7. Triển khai và xác minh.
8. Cập nhật danh mục, hợp đồng, risk register và hồ sơ bằng chứng.

### 12.3. Gia hạn hợp đồng

Trước khi gia hạn, An Phúc đánh giá lại:

- Mức độ đáp ứng SLA.
- Sự cố và phát hiện trong kỳ.
- Trạng thái khắc phục.
- Bằng chứng bảo mật mới nhất.
- Thay đổi nhà cung cấp phụ.
- Mức độ phù hợp của dịch vụ và dữ liệu.
- Chi phí và khả năng thay thế.
- Kết quả kiểm thử xuất dữ liệu và thoát dịch vụ.

Gia hạn không nên chỉ là thao tác mua sắm. Đây là điểm kiểm soát để xác nhận rủi ro còn lại vẫn phù hợp với quyết định của tổ chức.

## 13. Bước 12 - Chấm dứt dịch vụ và kế hoạch thoát

Quan hệ với nhà cung cấp kết thúc có thể do hết hạn hợp đồng, chuyển đổi nền tảng, sự cố nghiêm trọng hoặc nhà cung cấp không còn đáp ứng yêu cầu. Nếu không chuẩn bị trước, tổ chức có thể mất dữ liệu, gián đoạn dịch vụ hoặc để quyền truy cập tồn tại sau khi hợp đồng chấm dứt.

### 13.1. Kế hoạch thoát

Kế hoạch cần xác định:

- Điều kiện kích hoạt thoát.
- Người có thẩm quyền quyết định.
- Dịch vụ và quy trình nghiệp vụ bị ảnh hưởng.
- Dữ liệu cần xuất và định dạng.
- Cách xác minh tính đầy đủ và toàn vẹn dữ liệu.
- Nền tảng hoặc nhà cung cấp thay thế.
- Thời gian chuyển đổi và phương án vận hành tạm thời.
- Chi phí, nhân lực và phụ thuộc.
- Thu hồi quyền, token, khóa và kết nối.
- Xóa dữ liệu và chứng nhận từ nhà cung cấp.
- Bằng chứng và người xác minh.

### 13.2. Trả và xóa dữ liệu

An Phúc cần xác định:

- Dữ liệu nào được xuất và ai xác nhận.
- Định dạng có thể sử dụng và khả năng nhập vào hệ thống khác.
- Metadata, tệp đính kèm, nhật ký và cấu hình có được bao gồm không.
- Dữ liệu trong backup và bản sao được xử lý thế nào.
- Thời hạn xóa và ngoại lệ lưu giữ hợp pháp.
- Cách nhận chứng nhận xóa hoặc bằng chứng tương đương.

Không nên coi việc xóa tài khoản hoặc đóng tenant là bằng chứng toàn bộ dữ liệu đã được xóa khỏi bản sao, backup và hệ thống phụ.

### 13.3. Thu hồi quyền và kết nối

- Thu hồi tài khoản nhà cung cấp và nhà cung cấp phụ.
- Thu hồi token, API key, chứng thư và secret.
- Hủy federation hoặc trust relationship.
- Chấm dứt kết nối mạng và whitelist.
- Thu hồi quyền truy cập hỗ trợ.
- Xác minh log và lưu bằng chứng cần thiết.
- Cập nhật danh mục tài sản và nhà cung cấp.

### 13.4. Kiểm tra hoàn tất

Chỉ đóng hồ sơ chấm dứt khi:

- Dữ liệu cần thiết đã được xuất và xác minh.
- Dịch vụ thay thế hoặc quy trình tạm thời hoạt động.
- Quyền và kết nối đã được thu hồi.
- Nghĩa vụ lưu giữ và xóa đã được xử lý.
- Bằng chứng hoàn tất được lưu.
- Rủi ro còn lại đã được chấp nhận hoặc xử lý theo thẩm quyền.

## 14. Quản trị và phân công trách nhiệm

TPRM cần phối hợp giữa nghiệp vụ, kỹ thuật, an toàn thông tin, pháp chế, mua sắm, tài chính và quản lý rủi ro. Nếu trách nhiệm không rõ, việc thẩm định có thể bị xem là nhiệm vụ riêng của bộ phận mua sắm hoặc an toàn thông tin.

### 14.1. Vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác định nhu cầu, tác động nghiệp vụ và chịu trách nhiệm dịch vụ |
| Vendor manager | Quản lý quan hệ, hồ sơ, SLA và đánh giá định kỳ |
| Procurement | Quy trình lựa chọn, thương mại và hợp đồng |
| Legal/Privacy | Rà soát điều khoản, dữ liệu và nghĩa vụ áp dụng |
| CISO/Security | Đánh giá kiểm soát, rủi ro an toàn thông tin và sự cố |
| Risk function | Phương pháp đánh giá, khẩu vị, chuyển cấp và rủi ro còn lại |
| IT/Architecture | Kiến trúc, tích hợp, IAM, logging và vận hành |
| Data owner | Phân loại, mục đích và quyền truy cập dữ liệu |
| Finance | Năng lực tài chính, ngân sách và rủi ro chi phí |
| Approver | Phê duyệt theo mức độ trọng yếu và thẩm quyền |
| Internal Audit | Đánh giá độc lập thiết kế và hiệu lực quản trị |

### 14.2. RACI minh họa

| Hoạt động | Business owner | Vendor manager | Security/Risk | Legal/Privacy | IT/Data | Approver |
|---|---|---|---|---|---|---|
| Đề xuất nhà cung cấp | A/R | C | C | C | C | I |
| Phân loại trọng yếu | A | R | R | C | C | I |
| Due diligence | C | R | A/R | R/C | R/C | I |
| Đánh giá rủi ro | A | C | R | C | R/C | I |
| Đàm phán điều khoản | C | R | C | A/R | C | I |
| Phê duyệt rủi ro còn lại | R | C | C | C | C | A |
| Giám sát định kỳ | A | R | R | C | R/C | I |
| Ứng phó sự cố | A | R | R | R/C | R | I |
| Chấm dứt dịch vụ | A | R | C | C | R | I |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Đây là ví dụ; tổ chức cần điều chỉnh theo cơ cấu, ma trận thẩm quyền và yêu cầu phân tách nhiệm vụ.

## 15. Hồ sơ và bằng chứng quản trị third-party risk

Hồ sơ phải cho phép truy lại từ quyết định sử dụng dịch vụ đến bằng chứng, rủi ro, kiểm soát và người chịu trách nhiệm.

### 15.1. Bộ hồ sơ tối thiểu

| Hồ sơ | Nội dung |
|---|---|
| Third-party inventory | Danh mục nhà cung cấp, dịch vụ, owner và trạng thái |
| Criticality assessment | Căn cứ phân loại trọng yếu |
| Due diligence questionnaire | Câu trả lời và bằng chứng thẩm định |
| Evidence register | Tài liệu, nguồn, phạm vi, thời hạn và người xác minh |
| Data flow map | Luồng dữ liệu và bên xử lý |
| Shared responsibility matrix | Phân định trách nhiệm nhà cung cấp/khách hàng |
| Risk assessment | Kịch bản, điểm rủi ro và kiểm soát |
| Risk treatment plan | Biện pháp, owner, hạn và trạng thái |
| Contract/SLA | Điều khoản, phụ lục và cam kết |
| Approval/exception | Quyết định, thẩm quyền và điều kiện |
| Monitoring record | KRI, SLA, sự cố và đánh giá định kỳ |
| Incident record | Sự cố, tác động, bằng chứng và phối hợp |
| Exit plan | Chuyển dữ liệu, thu hồi quyền và xóa dữ liệu |
| Closure evidence | Xác minh chấm dứt và nghĩa vụ còn lại |

### 15.2. Chất lượng bằng chứng

Bằng chứng cần:

- Có nguồn, ngày và phạm vi rõ ràng.
- Bao phủ đúng dịch vụ đang sử dụng.
- Còn hiệu lực tại thời điểm đánh giá.
- Ghi nhận ngoại lệ và phát hiện chưa khắc phục.
- Có người rà soát và kết luận.
- Được lưu an toàn, giới hạn quyền truy cập.
- Có khả năng truy vết đến quyết định và hành động.

### 15.3. Quản lý thông tin nhạy cảm

Hồ sơ nhà cung cấp có thể chứa kiến trúc, điểm yếu, thông tin hợp đồng, dữ liệu cá nhân và chi tiết kiểm thử. Cần phân loại, giới hạn truy cập, quản lý phiên bản và lưu giữ theo chính sách. Không gửi bảng câu hỏi hoặc báo cáo kỹ thuật nhạy cảm qua kênh không được phê duyệt.

## 16. Chỉ số theo dõi chương trình TPRM

Chỉ số cần phản ánh mức độ bao phủ, chất lượng thẩm định, hiệu lực giám sát và khả năng xử lý rủi ro.

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ nhà cung cấp trọng yếu có đánh giá còn hiệu lực | Số hồ sơ còn hiệu lực / tổng nhà cung cấp trọng yếu | Bao phủ thẩm định |
| Tỷ lệ phát hiện nghiêm trọng quá hạn | Phát hiện nghiêm trọng quá hạn / tổng phát hiện nghiêm trọng mở | Rủi ro bên thứ ba tồn đọng |
| Tỷ lệ nhà cung cấp phụ đã được đánh giá | Bên phụ có đánh giá / bên phụ thuộc phạm vi | Mức độ quan sát chuỗi cung ứng |
| Tỷ lệ hợp đồng trọng yếu có điều khoản sự cố | Hợp đồng đáp ứng / tổng hợp đồng trọng yếu | Khả năng phối hợp và thông báo |
| Tỷ lệ dịch vụ trọng yếu có exit plan được kiểm tra | Kế hoạch đã kiểm tra / tổng dịch vụ trọng yếu | Khả năng thay thế |
| Số sự cố nhà cung cấp theo mức độ | Đếm theo kỳ và loại | Xu hướng tác động |
| Tỷ lệ quyền hỗ trợ thu hồi đúng hạn | Phiên/quyền thu hồi đúng hạn / tổng phiên kết thúc | Kiểm soát truy cập |
| Tỷ lệ đánh giá định kỳ quá hạn | Hồ sơ quá hạn / hồ sơ đến hạn | Kỷ luật giám sát |

Không nên đánh giá hiệu quả TPRM chỉ bằng tỷ lệ hoàn thành bảng câu hỏi. Cần xem chất lượng bằng chứng, phát hiện, mức rủi ro còn lại và khả năng xử lý khi có sự cố.

## 17. Các quyết định khó trong tình huống

### 17.1. Nhà cung cấp có chứng nhận nhưng không cung cấp báo cáo chi tiết

**Tình huống:** CareCloud cung cấp chứng nhận an toàn thông tin còn hiệu lực nhưng không chia sẻ báo cáo kiểm toán chi tiết vì lý do bảo mật.

**Cách phân tích:**

- Xem phạm vi chứng nhận có bao phủ dịch vụ CareCloud An Phúc sử dụng không.
- Kiểm tra pháp nhân, địa điểm, dịch vụ và thời kỳ.
- Yêu cầu bản tóm tắt độc lập về phát hiện và khắc phục.
- Xác định ngoại lệ hoặc thành phần không nằm trong phạm vi.
- Xem xét câu hỏi bổ sung, cuộc họp assurance hoặc quyền kiểm tra theo hợp đồng.
- Ghi rõ phần bằng chứng chưa được cung cấp và ảnh hưởng đến mức đảm bảo.

**Quyết định:** chứng nhận là một nguồn bằng chứng, không phải bằng chứng duy nhất. Mức chấp nhận phụ thuộc độ trọng yếu, dữ liệu, quyền truy cập và các kiểm soát bổ sung.

### 17.2. Nhà cung cấp muốn thêm bên phụ mới

**Tình huống:** CareCloud muốn dùng một nền tảng phân tích mới và gửi một phần sự kiện sử dụng.

**Cách phân tích:**

- Xác định trường dữ liệu được gửi và liệu có thể định danh khách hàng không.
- Xác định mục đích, thời gian lưu và vị trí xử lý.
- Kiểm tra quyền truy cập và nhà cung cấp phụ tiếp theo.
- Đánh giá điều khoản và nghĩa vụ liên quan.
- Cân nhắc giảm thiểu dữ liệu hoặc tắt tích hợp nếu không cần.

**Quyết định:** chỉ cho phép sau khi hoàn thành đánh giá và phê duyệt theo quy trình thay đổi bên phụ.

### 17.3. Phát hiện nghiêm trọng chưa khắc phục

**Tình huống:** báo cáo mới cho thấy CareCloud còn một phát hiện nghiêm trọng có liên quan đến quyền truy cập quản trị.

**Cách phân tích:**

- Yêu cầu mô tả tác động và phạm vi.
- Kiểm tra biện pháp tạm thời.
- Xác định thời hạn và bằng chứng khắc phục.
- Đánh giá quyền truy cập dữ liệu của An Phúc có liên quan không.
- Xem xét giới hạn quyền hoặc tạm dừng một chức năng.
- Chuyển cấp nếu rủi ro vượt khẩu vị.

**Quyết định:** không tự động chấp nhận chỉ vì nhà cung cấp đã có kế hoạch. Cần đánh giá rủi ro còn lại và thẩm quyền quyết định.

### 17.4. Dịch vụ có SLA tốt nhưng không có kế hoạch thoát kiểm thử

**Tình huống:** CareCloud đáp ứng SLA trong kỳ nhưng An Phúc chưa từng thử xuất dữ liệu đầy đủ.

**Cách phân tích:**

- Xác định dữ liệu, metadata và tệp cần xuất.
- Thử xuất trên môi trường phù hợp.
- Kiểm tra tính đầy đủ, định dạng và khả năng nhập lại.
- Đo thời gian và nguồn lực chuyển đổi.
- Xác định dữ liệu còn trong backup và cách xóa.

**Quyết định:** SLA tốt không giải quyết rủi ro khóa chặt nhà cung cấp. Cần kiểm thử khả năng thoát như một kiểm soát riêng.

## 18. Bài tập tình huống tổng hợp

An Phúc chuẩn bị gia hạn CareCloud. Trong kỳ vừa qua:

- Một nhà cung cấp phụ mới được bổ sung vào luồng phân tích.
- Một phát hiện về quyền quản trị chưa có bằng chứng khắc phục.
- Một lần hỗ trợ kỹ thuật kết thúc nhưng quyền truy cập bị thu hồi chậm.
- Báo cáo kiểm thử phục hồi đã cũ hơn kỳ đánh giá nội bộ.
- Bộ phận kinh doanh muốn mở rộng dữ liệu tệp đính kèm để hỗ trợ khách hàng nhanh hơn.

Hãy thực hiện các nhiệm vụ:

1. Cập nhật danh mục nhà cung cấp và sơ đồ luồng dữ liệu.
2. Xác định sự kiện nào kích hoạt đánh giá lại rủi ro.
3. Cập nhật risk register với ít nhất bốn kịch bản.
4. Đánh giá mức độ ảnh hưởng của việc mở rộng dữ liệu tệp đính kèm.
5. Xác định bằng chứng còn thiếu và câu hỏi gửi CareCloud.
6. Đề xuất điều kiện gia hạn và điều kiện go-live cho phạm vi mới.
7. Xây dựng KRI, ngưỡng và hành động khi vượt ngưỡng.
8. Xác định ai có thẩm quyền chấp nhận rủi ro còn lại.
9. Đề xuất cách kiểm tra quyền hỗ trợ và thu hồi quyền đúng hạn.
10. Cập nhật kế hoạch thoát và kiểm thử xuất dữ liệu.

### 18.1. Gợi ý phân tích

| Tình huống | Rủi ro cần xem | Bằng chứng/hành động |
|---|---|---|
| Thêm nhà cung cấp phụ | Dữ liệu được chia sẻ ngoài phạm vi đánh giá | Data flow, due diligence, hợp đồng và phê duyệt |
| Phát hiện quản trị chưa khắc phục | Truy cập đặc quyền hoặc cấu hình không an toàn | Phạm vi, biện pháp bù trừ, hạn khắc phục và xác minh |
| Thu hồi quyền chậm | Quyền hỗ trợ tồn dư | Log phiên, thời điểm kết thúc, thời điểm thu hồi và nguyên nhân |
| Báo cáo recovery cũ | Năng lực phục hồi chưa được xác minh | Kết quả diễn tập mới và đối chiếu RTO/RPO |
| Mở rộng tệp đính kèm | Thu thập thêm dữ liệu nhạy cảm hoặc mã độc | Phân loại, quét tệp, giới hạn kích thước, lưu giữ và quyền truy cập |

### 18.2. Tiêu chí đánh giá bài làm

- Phạm vi nhà cung cấp và bên phụ được xác định rõ.
- Rủi ro được viết theo nguyên nhân, sự kiện và hệ quả.
- Đánh giá dựa trên bằng chứng, ghi rõ giới hạn.
- Biện pháp xử lý có owner, thời hạn và cách xác minh.
- Điều khoản hợp đồng phản ánh rủi ro thực tế.
- Quyết định chấp nhận đúng thẩm quyền.
- Chỉ số có định nghĩa, nguồn và ngưỡng.
- Có kế hoạch ứng phó và thoát dịch vụ.

## 19. Mẫu hồ sơ third-party risk assessment

Mẫu dưới đây có thể dùng để ghi nhận đánh giá một nhà cung cấp:

```text
TPRM_ID:
VENDOR_LEGAL_NAME:
SERVICE_NAME:
BUSINESS_OWNER:
VENDOR_MANAGER:
TECHNICAL_OWNER:
CRITICALITY_TIER:
ASSESSMENT_DATE:
NEXT_REVIEW_DATE:

1. SERVICE SCOPE
   Business purpose:
   Service description:
   Systems and integrations:
   Data categories:
   Data locations:
   Access types:

2. SUPPLY CHAIN
   Direct vendor:
   Subprocessors:
   Critical dependencies:
   Changes requiring notification:

3. DUE DILIGENCE
   Security evidence:
   Privacy evidence:
   IAM and privileged access:
   Vulnerability management:
   Logging and monitoring:
   Incident response:
   Business continuity:
   Financial/operational capability:
   Contract/SLA:
   Evidence limitations:

4. RISK ASSESSMENT
   Risk ID:
   Risk statement:
   Inherent likelihood:
   Inherent impact:
   Existing controls:
   Control evidence:
   Residual risk:
   Risk appetite decision:

5. TREATMENT PLAN
   Treatment:
   Action:
   Owner:
   Due date:
   Interim measure:
   Verification evidence:

6. APPROVAL
   Business approval:
   Security/Risk review:
   Legal/Privacy review:
   Residual risk approver:
   Exceptions and expiry:

7. MONITORING
   KRI:
   SLA:
   Review frequency:
   Incident contacts:
   Escalation criteria:

8. EXIT
   Data export:
   Data deletion:
   Access revocation:
   Transition plan:
   Exit test date:
   Closure evidence:
```

Không đưa mật khẩu, token, khóa riêng hoặc bí mật vào hồ sơ. Chỉ lưu tham chiếu đến kho được kiểm soát khi cần. Trường chưa xác minh phải được ghi rõ thay vì tự điền.

## 20. Danh sách kiểm tra

**Trước khi lựa chọn và ký hợp đồng**

- Nhà cung cấp và dịch vụ đã có owner chưa?
- Mức trọng yếu đã được xác định chưa?
- Dữ liệu, mục đích, luồng và khu vực xử lý đã rõ chưa?
- Quyền truy cập của nhân sự và bên phụ đã được xác minh chưa?
- Due diligence có bằng chứng và giới hạn rõ ràng không?
- Rủi ro vốn có, kiểm soát và rủi ro còn lại đã được đánh giá chưa?
- Hợp đồng có điều khoản bảo mật, sự cố, bên phụ, SLA và thoát dịch vụ không?
- Người phê duyệt có đúng thẩm quyền không?

**Trong onboarding và vận hành**

- Quyền và tích hợp đã được cấu hình theo least privilege chưa?
- Log và giám sát có hoạt động không?
- Quyền hỗ trợ có thời hạn và được thu hồi không?
- KRI, SLA và lịch đánh giá lại đã được thiết lập chưa?
- Thay đổi nhà cung cấp phụ có được thông báo và đánh giá không?
- Phát hiện và ngoại lệ có owner, hạn và biện pháp bù trừ không?
- Backup, recovery và xuất dữ liệu có được kiểm thử không?

**Khi sự cố hoặc chấm dứt**

- Đầu mối và quy trình phối hợp đã được kích hoạt chưa?
- Bằng chứng và log có được bảo toàn không?
- Phạm vi dữ liệu và nghĩa vụ thông báo đã được đánh giá chưa?
- Quyền, token và kết nối có được thu hồi không?
- Dữ liệu đã được xuất, xác minh và xóa theo yêu cầu chưa?
- Kế hoạch chuyển đổi và dịch vụ thay thế có hoạt động không?
- Hồ sơ đóng và rủi ro còn lại có được phê duyệt không?

## 21. Tự kiểm tra

### Câu hỏi 1

CareCloud có chứng nhận an toàn thông tin còn hiệu lực. An Phúc có thể bỏ qua đánh giá rủi ro riêng cho dịch vụ đang sử dụng không?

**Gợi ý:** không. Cần kiểm tra phạm vi chứng nhận, dịch vụ và pháp nhân được bao phủ, thời kỳ, ngoại lệ và trách nhiệm khách hàng. An Phúc vẫn phải đánh giá dữ liệu, cấu hình, tích hợp, quyền truy cập và rủi ro còn lại của cách sử dụng cụ thể.

### Câu hỏi 2

CareCloud không trực tiếp lưu dữ liệu tại Support partner. Có cần đánh giá Support partner không?

**Gợi ý:** cần xem quyền truy cập và vai trò thực tế. Nếu nhân sự của đối tác có thể truy cập phiên hỗ trợ hoặc môi trường thật, họ vẫn có thể tạo rủi ro đáng kể dù dữ liệu được lưu ở hạ tầng khác.

### Câu hỏi 3

Nhà cung cấp thông báo đã khắc phục phát hiện nghiêm trọng. An Phúc nên đóng phát hiện ngay không?

**Gợi ý:** chưa. Cần nhận bằng chứng, xác định phạm vi, kiểm tra biện pháp đã triển khai và đánh giá hiệu lực. Nếu chưa thể xác minh độc lập, ghi rõ mức đảm bảo và rủi ro còn lại.

### Câu hỏi 4

Một dịch vụ có SLA cao nhưng không thể xuất dữ liệu đầy đủ trong thời gian hợp lý. Rủi ro nào còn tồn tại?

**Gợi ý:** rủi ro khóa chặt nhà cung cấp, gián đoạn khi chuyển đổi, mất metadata hoặc không đáp ứng nghĩa vụ trả/xóa dữ liệu. Cần kiểm thử exit plan và có điều khoản hỗ trợ chuyển đổi.

### Câu hỏi 5

Một nhà cung cấp phụ mới chỉ xử lý dữ liệu phân tích đã giảm định danh. Có thể tự động miễn đánh giá không?

**Gợi ý:** không. Cần xác minh mức giảm định danh, khả năng tái nhận diện, mục đích, quyền truy cập, khu vực và điều khoản. Phạm vi đánh giá có thể tương xứng với rủi ro nhưng không nên bỏ qua bên phụ.

### Bài tập thực hành

Chọn một dịch vụ bên thứ ba giả định như nền tảng SaaS nhân sự, dịch vụ cloud, cổng thanh toán hoặc trung tâm hỗ trợ khách hàng. Hãy xây dựng hồ sơ TPRM:

| Nội dung | Yêu cầu |
|---|---|
| Danh mục | Xác định nhà cung cấp trực tiếp và bên phụ |
| Trọng yếu | Đề xuất cấp phân loại và căn cứ |
| Dữ liệu | Vẽ luồng dữ liệu, vị trí và quyền truy cập |
| Thẩm định | Lập câu hỏi và danh sách bằng chứng |
| Rủi ro | Viết ít nhất năm kịch bản rủi ro |
| Kiểm soát | Xác định kiểm soát và bằng chứng cần xác minh |
| Hợp đồng | Đề xuất điều khoản bảo mật, sự cố, SLA và exit |
| Phê duyệt | Xác định risk owner, approver và ngoại lệ |
| Giám sát | Thiết kế ít nhất bốn KRI và lịch đánh giá |
| Sự cố | Xây dựng quy trình phối hợp khi nhà cung cấp gặp sự cố |
| Chấm dứt | Lập kế hoạch xuất/xóa dữ liệu và thu hồi quyền |

Sau khi hoàn thành, hãy mô phỏng một phát hiện nghiêm trọng mới từ nhà cung cấp. Cập nhật risk register, đánh giá rủi ro còn lại, đề xuất hành động và xác định người có thẩm quyền quyết định tiếp tục, giới hạn hoặc chấm dứt dịch vụ.

## Ghi nhớ

Quản trị third-party risk phải bao phủ toàn bộ vòng đời của nhà cung cấp, từ nhận diện và phân loại đến thẩm định, hợp đồng, onboarding, giám sát, ứng phó sự cố và chấm dứt. Mức độ thẩm định phụ thuộc vào tính trọng yếu, dữ liệu, quyền truy cập, tích hợp và chuỗi cung ứng. Chứng nhận hoặc bảng câu hỏi chỉ là một phần bằng chứng; tổ chức cần xác minh phạm vi, ngoại lệ và kiểm soát thực tế. Rủi ro còn lại phải được quyết định đúng thẩm quyền, có điều kiện và ngày đánh giá lại. Hợp đồng cần hỗ trợ thông báo sự cố, quản lý nhà cung cấp phụ, kiểm tra, phục hồi và thoát dịch vụ. Mọi quyết định và hành động cần có chủ sở hữu, thời hạn, bằng chứng và khả năng truy vết.
