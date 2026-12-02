# Dùng framework để lập roadmap cải tiến

> **Chương:** Framework và tiêu chuẩn  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn framework, tiêu chuẩn, yêu cầu pháp luật và chính sách phù hợp với bối cảnh thay vì áp dụng một danh sách kiểm tra giống nhau cho mọi tổ chức.
2. Xây dựng baseline hiện trạng từ bằng chứng, lập Current Profile/Target Profile và phân tích khoảng trống có liên quan đến tác động của dữ liệu cá nhân.
3. Ưu tiên sáng kiến cải tiến dựa trên rủi ro đối với cá nhân, nghĩa vụ, mức phụ thuộc, chi phí, năng lực và tính khả thi.
4. Chuyển khoảng trống thành roadmap có kết quả mong muốn, owner, mốc thời gian, nguồn lực, phụ thuộc, chỉ số và bằng chứng nghiệm thu.
5. Tổ chức triển khai theo đợt, kiểm soát thay đổi, theo dõi lợi ích và cập nhật roadmap khi mục đích, dữ liệu, công nghệ hoặc yêu cầu thay đổi.
6. Tránh các sai lầm phổ biến như chạy theo chứng chỉ, chỉ đếm số checklist hoàn thành hoặc chấp nhận rủi ro cao chỉ vì thiếu ngân sách.

## 1. Vì sao cần dùng framework để lập roadmap?

Tổ chức thường có nhiều yêu cầu cùng lúc: chính sách nội bộ, hợp đồng với khách hàng, yêu cầu pháp luật, hướng dẫn bảo mật, quy trình xử lý dữ liệu, tiêu chuẩn ngành và kỳ vọng của người dùng. Nếu biến tất cả thành một danh sách việc cần làm không có cấu trúc, đội dự án dễ chạy theo tài liệu, trùng lặp kiểm soát hoặc dồn nguồn lực vào những việc dễ hoàn thành nhưng ít giảm rủi ro.

**Framework giúp tổ chức có một cấu trúc chung để nhìn hiện trạng, xác định mục tiêu và sắp xếp cải tiến.** Nó không thay thế việc hiểu dữ liệu, con người bị tác động hay nghĩa vụ pháp luật. Roadmap tốt phải nối được:

> **Mục đích xử lý và bối cảnh** → **rủi ro đối với cá nhân** → **kết quả kiểm soát cần đạt** → **khoảng trống** → **sáng kiến cải tiến** → **bằng chứng hiệu quả**.

Ví dụ: một nền tảng học tập nhận ra hồ sơ học sinh được gửi tới analytics nhưng chưa có danh mục event/field được phê duyệt. Thay vì đặt mục tiêu mơ hồ “nâng cấp privacy”, roadmap có thể gồm việc kiểm kê event, xác định mục đích và bên nhận, loại bỏ trường không cần, triển khai schema allowlist, kiểm thử dữ liệu canary và xác minh retention ở nhà cung cấp. Kết quả có thể đo được: event gửi ra chỉ chứa trường được phê duyệt, các trường nhạy cảm không xuất hiện ở vendor và yêu cầu xóa có bằng chứng xử lý.

## 2. Bắt đầu bằng mục tiêu kinh doanh và tác động đến cá nhân

Roadmap không nên bắt đầu bằng câu hỏi “chúng ta muốn đạt framework nào?”. Hãy bắt đầu bằng việc tổ chức đang xử lý dữ liệu để làm gì, ai bị ảnh hưởng, những thay đổi nào sắp diễn ra và điều gì có thể gây tổn hại.

### 2.1. Xác định bối cảnh

Ghi nhận tối thiểu:

- Sản phẩm, dịch vụ, quy trình, nhóm dữ liệu và nhóm chủ thể dữ liệu trong phạm vi.
- Mục đích, cơ sở xử lý, lựa chọn/thông báo có liên quan và nghĩa vụ pháp luật/hợp đồng cần tuân thủ.
- Nguồn dữ liệu, hệ thống, API, mobile/web SDK, kho lưu, log, backup, nhà cung cấp và luồng xuyên biên giới nếu có.
- Quy mô, tần suất, độ chi tiết, thời hạn giữ và khả năng liên kết/suy luận dữ liệu.
- Nhóm có thể dễ bị tổn hại: trẻ em, người cần hỗ trợ, người phụ thuộc vào dịch vụ thiết yếu hoặc người có nguy cơ bị theo dõi.
- Các thay đổi dự kiến: sản phẩm mới, mô hình AI, analytics, vendor, thị trường, region, kiến trúc hoặc cách kiếm tiền.

### 2.2. Chuyển rủi ro thành kết quả mong muốn

| Rủi ro/tình trạng hiện tại | Kết quả mong muốn có thể kiểm tra |
| --- | --- |
| Không biết SDK đang gửi trường nào | Có inventory endpoint/event/field/recipient và bằng chứng request thực tế |
| Thu thập vị trí chính xác dù chỉ cần vị trí gần đúng | Mỗi chức năng chỉ truy cập mức chính xác và thời điểm cần thiết; có phương án thay thế phù hợp |
| Yêu cầu xóa chỉ xử lý database chính | Workflow theo dõi được xử lý tại các kho và bên nhận trong phạm vi |
| Nhân viên hỗ trợ xem được quá nhiều hồ sơ | Phân quyền theo nhiệm vụ, tenant và tài nguyên; có log kiểm tra truy cập |
| Dữ liệu test lấy từ production không kiểm soát | Non-production dùng dữ liệu tổng hợp; ngoại lệ có đánh giá và biện pháp được phê duyệt |
| DPIA được làm sau khi đã triển khai | Thay đổi có khả năng rủi ro cao được sàng lọc/đánh giá trước khi xử lý dữ liệu thật |

Không dùng “hoàn thành 100% framework” làm kết quả cuối cùng. Kết quả cần nói được **điều gì thay đổi trong cách dữ liệu được xử lý và tác động đến cá nhân giảm ra sao**.

## 3. Chọn framework và tiêu chí tham chiếu

Không có một framework duy nhất giải quyết mọi nhu cầu. Hãy chọn công cụ theo câu hỏi cần trả lời và yêu cầu thực tế.

| Nhóm công cụ | Vai trò trong roadmap | Lưu ý khi sử dụng |
| --- | --- | --- |
| **NIST Privacy Framework** | Cấu trúc hoạt động quản lý rủi ro quyền riêng tư, với Core, Profiles và Implementation Tiers | Công cụ tự nguyện; cần xác định phiên bản và phạm vi |
| **NIST Cybersecurity Framework** | Bổ sung góc nhìn quản trị và bảo vệ hệ thống/thông tin | Không thay cho đánh giá tác động từ mục đích và hoạt động xử lý dữ liệu |
| **ISO/IEC 27701** | Hệ thống quản lý thông tin quyền riêng tư (PIMS) và trách nhiệm liên quan | Kiểm tra phiên bản, phạm vi chứng nhận/đánh giá và điều kiện áp dụng cụ thể |
| **ISO/IEC 27001 và kiểm soát an ninh liên quan** | Quản lý an toàn thông tin, hỗ trợ bảo vệ dữ liệu và hệ thống | Không tự chứng minh mọi yêu cầu privacy như minh bạch, mục đích hay quyền chủ thể |
| **ISO/IEC 29100** | Khung thuật ngữ và nguyên tắc bảo vệ quyền riêng tư | Có thể dùng làm nền tảng khái niệm và đối chiếu chính sách |
| **Luật và quy định áp dụng** | Xác định nghĩa vụ bắt buộc theo bối cảnh, quốc gia, chủ thể và hoạt động xử lý | Phải được Legal/Privacy xác định và cập nhật; không thay bằng framework tự nguyện |
| **Hợp đồng và cam kết khách hàng** | Đặt nghĩa vụ cụ thể về xử lý, bảo mật, retention, xóa và audit | Phải xác định chủ thể chịu trách nhiệm và cách chứng minh |
| **Chính sách nội bộ** | Biến yêu cầu thành quy trình, tiêu chuẩn và trách nhiệm trong tổ chức | Cần gắn owner, bằng chứng và cơ chế ngoại lệ |

### 3.1. Dùng một khung chính và các mapping bổ sung

Một cách làm thực tế là chọn **một framework chính** để quản lý roadmap, sau đó ánh xạ các yêu cầu pháp luật, tiêu chuẩn, hợp đồng và chính sách vào các kết quả tương ứng. Ví dụ, tổ chức dùng NIST Privacy Framework để xây Current/Target Profile, còn quy định pháp luật và hợp đồng tạo ra tiêu chí bắt buộc cần được đáp ứng.

Không cần tạo sáng kiến riêng cho từng tiêu chuẩn nếu cùng một kiểm soát có thể đáp ứng nhiều yêu cầu. Ví dụ, inventory dữ liệu có thể hỗ trợ Identify-P của NIST, yêu cầu kiểm kê theo chính sách nội bộ và nghĩa vụ giải trình theo luật áp dụng. Nhưng mapping phải chứng minh **cùng kiểm soát thực sự đáp ứng nội dung từng yêu cầu**, không chỉ vì tên gọi giống nhau.

### 3.2. Không nhầm roadmap framework với chương trình chứng nhận

Roadmap cải tiến có mục tiêu giảm rủi ro và nâng năng lực thực tế. Chương trình chứng nhận/đánh giá phù hợp có tiêu chí và phạm vi riêng. Nếu tổ chức hướng tới chứng nhận, có thể đưa yêu cầu chuẩn bị audit vào roadmap, nhưng:

- Chứng nhận không tự chứng minh mọi tính năng, vendor và dữ liệu trong tổ chức đều nằm trong phạm vi.
- Có chứng chỉ không thay nghĩa vụ pháp luật hoặc trách nhiệm với người có dữ liệu.
- Một số kiểm soát cần thực hiện ngay để giảm hại, không nên chờ chu kỳ chứng nhận.
- Không được tuyên bố đạt tiêu chuẩn khi chưa đáp ứng cách đánh giá và phạm vi tương ứng.

## 4. Thiết lập baseline: hiểu trạng thái thực tế

Baseline là mô tả có bằng chứng về cách tổ chức đang vận hành tại một thời điểm. Đây là nền để xác định khoảng trống; nếu baseline chỉ dựa vào tự khai hoặc tài liệu cũ, roadmap sẽ ưu tiên sai.

### 4.1. Kết hợp nhiều nguồn

| Nguồn | Có thể cho biết | Cách xác minh |
| --- | --- | --- |
| Data inventory / RoPA / data flow | Dữ liệu, mục đích, hệ thống, bên nhận | Đối chiếu API, database, event và request thực tế |
| Chính sách và quy trình | Cách tổ chức dự kiến quản lý | Lấy mẫu giao dịch và phỏng vấn người thực hiện |
| Cấu hình và IaC | Baseline kỹ thuật được khai báo | Kiểm tra runtime, cloud console, remote flags và drift |
| Log/audit trail | Sự kiện truy cập, thay đổi và xử lý | Xác nhận độ bao phủ, retention và tính toàn vẹn |
| Ticket quyền dữ liệu | Xử lý truy cập, sửa, xóa, phản đối | Kiểm tra end-to-end ở các hệ thống và bên nhận |
| DPIA/PIA và risk register | Kịch bản tác động, quyết định và biện pháp | Xác nhận hành động đã triển khai, test hiệu quả |
| Hợp đồng/vendor evidence | Nghĩa vụ và cam kết của bên nhận | Đối chiếu cấu hình và dữ liệu vendor thực nhận |
| Khiếu nại/sự cố | Dấu hiệu tác động đã xảy ra hoặc khoảng trống | Phân tích nguyên nhân, phạm vi và hành động đã đóng |
| User research/feedback | Kỳ vọng, khó khăn và trải nghiệm của cá nhân | Bảo vệ dữ liệu người tham gia và tìm cả nhóm ít phản ánh |

### 4.2. Chấm trạng thái dựa trên bằng chứng

Có thể dùng thang nội bộ đơn giản:

| Trạng thái | Diễn giải | Bằng chứng điển hình |
| --- | --- | --- |
| **Chưa có** | Chưa xác định hoặc chưa thiết kế kiểm soát | Không có owner, quy trình hay cấu hình |
| **Được thiết kế** | Đã có yêu cầu và kế hoạch, chưa triển khai đầy đủ | Policy, design, ticket và owner |
| **Đã triển khai** | Kiểm soát đã tồn tại trong một phần/phạm vi xác định | Config, workflow, role hoặc API |
| **Được kiểm chứng** | Có bằng chứng kiểm tra hiệu lực trong hoạt động thực tế | Test runtime, giao dịch mẫu, canary và log |
| **Được giám sát/cải tiến** | Có đo lường, phát hiện drift và cải tiến định kỳ | Metrics, review, CAPA và test lại |

Đây là thang theo dõi nội bộ, **không phải định nghĩa chính thức của NIST Tier**. Không tự ánh xạ một trạng thái đơn lẻ thành Tier 1/2/3/4. Implementation Tiers mô tả cách tổ chức quản trị rủi ro tổng thể; cần xem nhiều khía cạnh và bối cảnh.

### 4.3. Ghi rõ phần chưa biết

Nếu tổ chức không biết SDK có gửi identifier nào hoặc vendor giữ log trong bao lâu, trạng thái nên là “chưa có bằng chứng/chưa xác minh”, không phải “đạt”. Khoảng trống về khả năng quan sát có thể là một sáng kiến ưu tiên, bởi không biết dữ liệu đang ở đâu sẽ làm giảm khả năng thực hiện quyền, điều tra sự cố và đánh giá tác động.

## 5. Xây Current Profile và Target Profile

Trong NIST Privacy Framework, Profiles giúp chọn kết quả từ Core phù hợp với mục tiêu và bối cảnh. Roadmap thường bắt đầu từ **Current Profile** rồi xác định **Target Profile**.

### 5.1. Current Profile

Current Profile trả lời: “Hiện tại tổ chức đang đạt đến đâu?”. Với từng kết quả liên quan, ghi:

- Trạng thái, phạm vi và nhóm sản phẩm/hệ thống đã kiểm tra.
- Owner và kiểm soát đang tồn tại.
- Bằng chứng, thời điểm, tần suất và độ tin cậy.
- Ngoại lệ, phụ thuộc vendor và hệ thống chưa bao phủ.
- Tác động/rủi ro đối với cá nhân nếu kiểm soát chưa hiệu quả.

Ví dụ, “đã có quy trình xóa” không đủ. Cần biết quy trình bao phủ database chính, data warehouse, log, cache, backup và bên thứ ba tới mức nào; có số liệu yêu cầu hoàn tất, lỗi và kiểm tra mẫu hay không.

### 5.2. Target Profile

Target Profile mô tả kết quả cần đạt trong một khoảng thời gian phù hợp. Không nhất thiết mọi kết quả đều có cùng mức ưu tiên hoặc phải triển khai đồng thời.

Ví dụ mục tiêu cho một nền tảng giáo dục:

- Inventory dữ liệu học sinh và bên nhận được kiểm chứng với runtime.
- Dữ liệu analytics chỉ gồm event/field có mục đích và được phê duyệt.
- Quyền truy cập được tách theo trường, tenant, vai trò và hồ sơ.
- Yêu cầu xóa/sửa được theo dõi qua các hệ thống và nhà cung cấp trong phạm vi.
- Thay đổi SDK, mô hình phân tích và mục đích xử lý kích hoạt review privacy trước release.

### 5.3. Bản đồ khoảng trống

| Kết quả cần đạt | Hiện trạng | Mục tiêu | Khoảng trống |
| --- | --- | --- | --- |
| Inventory dữ liệu | Danh sách hệ thống, thiếu SDK và export | Có luồng, trường, mục đích, bên nhận và region | Thiếu kiểm tra runtime và owner cho một số event |
| Minimization | API trả cả object hồ sơ | Schema allowlist và payload tối thiểu | Chưa có contract test và rà soát field |
| Quyền xóa | Xóa DB chính, chưa theo vendor | Theo dõi toàn bộ kho/bên nhận trong phạm vi | Thiếu deletion workflow và bằng chứng vendor |
| Governance | Product tự duyệt thay đổi SDK | Review liên chức năng với tiêu chí rủi ro | Thiếu change trigger, người phê duyệt và release gate |
| Giám sát | Rà soát thủ công hàng năm | Drift detection và test định kỳ | Thiếu chỉ số và cảnh báo dữ liệu ngoài baseline |

Khoảng trống cần gắn với **nguyên nhân**, không chỉ mô tả triệu chứng. “Thiếu test xóa vendor” có thể do không có inventory, hợp đồng không yêu cầu hỗ trợ, API không có định danh truy vết hoặc thiếu owner; mỗi nguyên nhân cần một nhóm hành động khác nhau.

## 6. Ưu tiên sáng kiến theo rủi ro và giá trị

Không nên ưu tiên chỉ theo độ dễ triển khai, chi phí thấp hay số Subcategory có thể đánh dấu. Tiêu chí trung tâm là **giảm rủi ro đối với cá nhân và đáp ứng nghĩa vụ**, sau đó cân nhắc phụ thuộc và khả năng thực hiện.

### 6.1. Các yếu tố ưu tiên

| Yếu tố | Câu hỏi |
| --- | --- |
| Tác động đến cá nhân | Mức nghiêm trọng, khả năng, nhóm dễ bị tổn hại và hậu quả kéo dài ra sao? |
| Nghĩa vụ | Có yêu cầu pháp luật, hợp đồng hoặc cam kết phải thực hiện trong thời hạn cụ thể không? |
| Khả năng xảy ra/phơi lộ | Dữ liệu đang được thu/chia sẻ thường xuyên hay đã có dấu hiệu sai lệch? |
| Phạm vi và lan truyền | Bao nhiêu hệ thống, tenant, vendor, người và bản sao bị ảnh hưởng? |
| Tính cấp bách | Có cần ngăn tiếp diễn ngay hoặc trước một mốc phát hành không? |
| Phụ thuộc | Công việc này có mở khóa nhiều kiểm soát khác không? |
| Tính khả thi | Có owner, kỹ năng, quyền truy cập, nguồn lực và cửa sổ triển khai không? |
| Chi phí/cơ hội | Tác động tới vận hành, chất lượng dịch vụ, trải nghiệm và ngân sách thế nào? |
| Bằng chứng hiệu quả | Có thể đo hoặc test rằng rủi ro đã giảm không? |

### 6.2. Phân nhóm ưu tiên vận hành

- **P0 — Ngăn hại tức thời:** dữ liệu nhạy cảm/trẻ em đang công khai, chia sẻ sai đang tiếp diễn, API trả hồ sơ chéo tenant, hoặc nguy cơ an toàn cấp bách. Hành động cô lập và xử lý sự cố ngay.
- **P1 — Khoảng trống nghiêm trọng/nghĩa vụ cấp bách:** kiểm soát không đáp ứng yêu cầu có hạn, không thể thực hiện quyền, thiếu cơ sở/kiểm soát cho một hoạt động rủi ro cao. Cần owner cấp cao và kế hoạch được ưu tiên.
- **P2 — Nền tảng giảm rủi ro:** inventory, schema allowlist, quản trị vendor, retention, IAM, DPIA triggers, release gate và giám sát giúp giảm nhiều rủi ro.
- **P3 — Tối ưu và trưởng thành:** tự động hóa, dashboard, trải nghiệm minh bạch tốt hơn và cải tiến liên tục sau khi các kiểm soát nền tảng đã đủ.

Đây là thang nội bộ minh họa. Không được dùng P2/P3 để trì hoãn một nghĩa vụ bắt buộc hoặc một nguy cơ nghiêm trọng; mức ưu tiên cần được xác định theo luật, bối cảnh và thẩm quyền có liên quan.

### 6.3. Ma trận quyết định có giải thích

Một cách thực hành là chấm riêng các yếu tố thay vì chỉ nhân một điểm tổng:

| Sáng kiến | Tác động/khẩn cấp | Nghĩa vụ | Phụ thuộc | Nỗ lực | Định hướng |
| --- | --- | --- | --- | --- | --- |
| Đóng endpoint public có dữ liệu cá nhân | Rất cao | Có thể rất cấp bách | Thấp | Thấp/trung bình | Xử lý ngay |
| Xây inventory SDK và event | Cao nếu đang chia sẻ ngoài phạm vi | Tùy bối cảnh | Cao | Trung bình | Ưu tiên sớm, mở khóa các việc khác |
| Tự động hóa dashboard maturity | Thấp nếu chưa có baseline tin cậy | Thường thấp | Trung bình | Trung bình/cao | Để sau baseline và kiểm soát thiết yếu |
| Thiết kế workflow xóa end-to-end | Cao với quyền của cá nhân và retention | Có thể bắt buộc | Cao | Cao | Chia thành các mốc có thể nghiệm thu |

Nếu dùng mô hình điểm số, phải ghi cách tính, trọng số, giả định và không để một rủi ro an toàn rất nghiêm trọng bị “bù trừ” bởi điểm chi phí hay mức độ dễ. Phần định tính và quyết định của người có thẩm quyền vẫn cần thiết.

## 7. Chuyển khoảng trống thành sáng kiến và work package

Một khoảng trống lớn thường không thể là một ticket duy nhất. Chia thành sáng kiến có kết quả đo được và các work package đủ nhỏ để sở hữu, triển khai và nghiệm thu.

### 7.1. Mẫu mô tả sáng kiến

| Trường | Nội dung |
| --- | --- |
| Mã/tên | Dễ truy vết, gắn với kết quả mong muốn |
| Vấn đề/rủi ro | Khoảng trống và tác động đến cá nhân |
| Kết quả cần đạt | Điều gì sẽ khác sau khi hoàn thành |
| Phạm vi | Sản phẩm, dữ liệu, tenant, hệ thống và bên nhận |
| Owner/accountable | Người chịu trách nhiệm cuối cùng và nhóm thực hiện |
| Deliverables | Thiết kế, quy trình, cấu hình, API, test, báo cáo |
| Phụ thuộc | Inventory, hợp đồng, migration, vendor, kiến trúc hoặc phê duyệt |
| Mốc | Milestone và điều kiện hoàn thành |
| Nguồn lực | Kỹ năng, ngân sách, công cụ, thời gian và năng lực vận hành |
| KPI/KRI | Chỉ số kết quả và chỉ báo rủi ro |
| Evidence/acceptance | Phép thử, dữ liệu đầu ra và người xác minh |
| Residual risk | Rủi ro còn lại, ngoại lệ và quyết định cần có |

### 7.2. Viết tiêu chí nghiệm thu theo kết quả

**Mục tiêu kém rõ:** “Cải thiện quy trình quản lý consent.”

**Mục tiêu có thể kiểm tra:** “Với các mục đích tracking yêu cầu lựa chọn trước theo chính sách áp dụng, request của web/mobile/server-side không được gửi trước lựa chọn hợp lệ; từ chối/rút lại phải ngăn gửi tiếp ở các điểm gửi đã lập inventory, và bộ test canary xác minh không có event thuộc phạm vi trong log/analytics sau trạng thái từ chối.”

Tiêu chí tốt xác định **đối tượng, trạng thái, phạm vi, kết quả và bằng chứng**. Nó không nên chỉ yêu cầu hoàn thành tài liệu hoặc triển khai một nút giao diện.

## 8. Lập thứ tự và phụ thuộc giữa các sáng kiến

Một roadmap không phải danh sách việc xếp theo ngày bắt đầu. Nhiều sáng kiến phụ thuộc dữ liệu, quyền, hợp đồng hoặc nền tảng khác.

~~~mermaid
flowchart TD
    A["Inventory dữ liệu và bên nhận"] --> B["Phân loại, mục đích và owner"]
    B --> C["Schema allowlist và minimization"]
    B --> D["Retention register và deletion workflow"]
    B --> E["Vendor governance và hợp đồng"]
    C --> F["Contract test / network canary"]
    E --> D
    D --> G["Kiểm thử quyền truy cập, xóa và vendor"]
    F --> H["Release gate và drift monitoring"]
    G --> H
    H --> I["Profile cập nhật và đo hiệu quả"]
~~~

Ví dụ, khó xây workflow xóa nếu tổ chức chưa biết dữ liệu được sao chép tới đâu. Khó giới hạn event nếu chưa có inventory SDK và mục đích. Khó tự động hóa kiểm soát nếu tiêu chí chưa rõ. Roadmap nên đầu tư các **nền tảng dùng chung** trước hoặc song song với những biện pháp ngăn hại tức thời.

### 8.1. Tránh tạo phụ thuộc giả

Không phải việc nào cũng cần chờ hoàn thành inventory toàn tổ chức. Nếu phát hiện một API đang làm lộ dữ liệu vị trí trẻ em, cần chặn ngay trong khi inventory tiếp tục. Có thể chia phạm vi theo sản phẩm/luồng và mở rộng dần, đồng thời giữ hành động khẩn cấp độc lập với chương trình dài hạn.

## 9. Phân kỳ roadmap

Roadmap thường dễ quản lý hơn khi được chia theo **kết quả và độ phụ thuộc**, không phải chia đều theo quý.

| Giai đoạn | Mục tiêu | Ví dụ deliverables |
| --- | --- | --- |
| **0. Ngăn hại và thiết lập quản trị** | Giải quyết rủi ro cấp bách, xác định owner và quyền quyết định | Cô lập luồng sai, lập sponsor/owner, risk register, tiêu chí ưu tiên |
| **1. Hiểu hiện trạng** | Biết dữ liệu, mục đích, bên nhận và kiểm soát | Inventory, data flow, vendor list, Current Profile, baseline evidence |
| **2. Kiểm soát nền tảng** | Giảm thu thập/chia sẻ, thực thi quyền và retention | Schema allowlist, consent/state control phù hợp, IAM, deletion workflow, retention register |
| **3. Tích hợp vòng đời sản phẩm** | Đưa privacy vào design/release/change | DPIA triggers, privacy review, CI gate, SDK/vendor review, test matrix |
| **4. Đo lường và cải tiến** | Giám sát drift, chứng minh hiệu quả và cập nhật mục tiêu | KPI/KRI, sampling, audit, CAPA, Target Profile mới |

Không áp dụng các giai đoạn này một cách cứng nhắc. Tình huống có nghĩa vụ thời hạn, sự cố đang tiếp diễn hoặc nhóm người dễ tổn hại có thể cần xử lý trước cả hoạt động inventory diện rộng. Mỗi giai đoạn nên có checkpoint để điều chỉnh theo bằng chứng.

### 9.1. Ví dụ timeline rút gọn

~~~text
Tháng 1
  - Ngăn luồng chia sẻ sai và phân công accountable owner
  - Chọn phạm vi pilot, tiêu chí và risk baseline

Tháng 2-3
  - Kiểm kê dữ liệu/SDK/vendor của pilot
  - Xây Current Profile và xác định Target Profile
  - Bắt đầu minimization, quyền và retention gap ưu tiên cao

Tháng 4-6
  - Triển khai schema/consent/access/deletion theo từng workstream
  - Kiểm thử canary, vendor, queue, backup và quyền chủ thể
  - Bổ sung privacy review vào release process

Tháng 7-9
  - Mở rộng sang sản phẩm/luồng kế tiếp
  - Đưa drift monitoring, audit và CAPA vào vận hành
  - Đánh giá lại rủi ro còn lại và Target Profile
~~~

Đây là ví dụ minh họa nhịp triển khai, không phải thời hạn chung. Thời gian thực tế phụ thuộc phạm vi, số hệ thống, năng lực, hợp đồng, yêu cầu pháp lý và mức độ rủi ro.

## 10. Quản trị roadmap và trách nhiệm

Roadmap privacy là công việc liên chức năng. Nếu chỉ giao cho Privacy Office, nhiều kiểm soát kỹ thuật và nghiệp vụ sẽ không có owner thực thi.

| Vai trò | Trách nhiệm trong roadmap |
| --- | --- |
| **Executive sponsor** | Định hướng, cấp nguồn lực và quyết định ưu tiên/rủi ro trong thẩm quyền |
| **Privacy lead/DPO hoặc đầu mối phù hợp** | Điều phối chuyên môn, nghĩa vụ, tác động, DPIA/PIA và theo dõi kết quả |
| **Product owner** | Chuyển yêu cầu thành hành vi sản phẩm và trải nghiệm minh bạch |
| **Engineering/SRE/Data** | Triển khai API, schema, IAM, log, retention, deletion, lineage và test |
| **Security** | Hỗ trợ bảo vệ dữ liệu, danh tính, mã hóa, giám sát và ứng phó sự cố |
| **Legal/Compliance** | Xác định luật, hợp đồng, chuyển dữ liệu, thời hạn và nghĩa vụ có liên quan |
| **Procurement/Vendor owner** | Thẩm định nhà cung cấp, điều khoản, bên phụ, evidence và quyền kiểm tra |
| **Internal audit/Risk** | Đánh giá độc lập phù hợp, kiểm tra bằng chứng, theo dõi phát hiện |
| **Data subject support/Customer care** | Ghi nhận nhu cầu, khó khăn và phản hồi của cá nhân; vận hành kênh quyền |

Một RACI đơn giản có thể xác định:

- **R (Responsible):** nhóm trực tiếp thực hiện work package.
- **A (Accountable):** một owner chịu trách nhiệm cuối cùng về kết quả.
- **C (Consulted):** nhóm cần tham vấn trước quyết định.
- **I (Informed):** nhóm cần được cập nhật.

Tránh gán nhiều A cho một sáng kiến mà không có cơ chế giải quyết xung đột. Auditor có thể xác minh độc lập nhưng không trở thành người chịu trách nhiệm triển khai và tự đóng phát hiện.

## 11. KPI, KRI và bằng chứng giá trị

Chỉ số cần phản ánh **kết quả bảo vệ dữ liệu và quyền của cá nhân**, không chỉ số lượng hoạt động đã thực hiện.

| Chỉ số | Loại | Ý nghĩa | Cần tránh |
| --- | --- | --- | --- |
| Tỷ lệ data flow có owner, mục đích và bên nhận đã xác minh | KPI | Mức bao phủ inventory có chất lượng | Tính các record chỉ được nhập từ tài liệu cũ |
| Tỷ lệ API/event tuân thủ schema allowlist | KPI | Hiệu quả minimization | Chỉ test một endpoint hoặc bỏ qua SDK metadata |
| Tỷ lệ yêu cầu quyền dữ liệu hoàn thành end-to-end theo quy trình | KPI | Khả năng thực thi quyền | Tính hoàn tất khi chỉ xóa DB chính |
| Số luồng gửi tới endpoint/vendor ngoài allowlist | KRI | Rủi ro chia sẻ ngoài kiểm soát | Không có quan sát network nhưng báo cáo bằng 0 |
| Số bản sao dữ liệu quá hạn | KRI | Rủi ro retention | Chỉ quét database, bỏ log/backup/vendor |
| Tỷ lệ CAPA được re-test đạt | KPI | Hiệu quả khắc phục | Đóng ticket chỉ dựa trên cam kết |
| Số sự cố/near-miss privacy theo mức tác động | KRI | Tín hiệu rủi ro trong vận hành | Khuyến khích che giấu báo cáo để giữ chỉ số thấp |
| Tỷ lệ thay đổi rủi ro cao được review trước release | KPI | Mức tích hợp Privacy by Design | Đếm review sau khi tính năng đã xử lý dữ liệu thật |
| Mức độ hiểu lựa chọn và thông báo qua user research | KPI | Tính minh bạch dễ hiểu | Chỉ đo lượt bấm hoặc số banner hiển thị |

### 11.1. Kết hợp chỉ số định lượng và bằng chứng định tính

Số yêu cầu xóa giảm có thể do UX khiến người dùng khó tìm chức năng, không phải vì quyền được thực hiện tốt hơn. Tỷ lệ consent cao có thể do giao diện gây áp lực. Số sự cố thấp có thể do thiếu quan sát hoặc thiếu kênh báo cáo.

Vì vậy, kết hợp số liệu với kiểm thử, audit, phản hồi người dùng, review UX, kiểm tra vendor và phân tích nguyên nhân. Khi trình bày cho lãnh đạo, nên chỉ ra **hậu quả được giảm, nhóm được bảo vệ, rủi ro còn lại và giới hạn bằng chứng**.

## 12. Theo dõi thay đổi và cập nhật roadmap

Roadmap không phải tài liệu lập một lần rồi giữ nguyên. Mọi thay đổi làm thay đổi mục đích, loại dữ liệu, quy mô, bên nhận, nơi xử lý hoặc khả năng của mô hình đều có thể làm thay đổi rủi ro.

### 12.1. Trigger đánh giá lại

- Tính năng mới thu dữ liệu nhạy cảm, dữ liệu trẻ em hoặc vị trí chính xác.
- Thêm SDK, API, vendor, bên phụ, mô hình AI hoặc hoạt động profiling.
- Dùng dữ liệu cho mục đích mới, thay đổi cơ sở xử lý hoặc thay đổi lựa chọn.
- Chuyển cloud/region, thay hợp đồng hoặc hỗ trợ từ xa.
- Tăng retention, thêm data lake, export, vector index hoặc pipeline phân tích.
- Có sự cố, khiếu nại, kết quả audit, phát hiện drift hoặc CAPA quá hạn.
- Yêu cầu pháp luật/hợp đồng thay đổi hoặc xuất hiện hướng dẫn mới có liên quan.

### 12.2. Quản lý thay đổi

Với mỗi thay đổi, ghi:

1. Phạm vi dữ liệu, nhóm người, mục đích và bên nhận bị ảnh hưởng.
2. Kết quả framework/Profile liên quan.
3. Rủi ro mới và tác động dự kiến tới cá nhân.
4. Có cần DPIA/PIA, đánh giá vendor, review pháp lý hoặc thông báo mới không.
5. Sáng kiến roadmap cần thêm, thay đổi hoặc hoãn.
6. Người quyết định, bằng chứng nghiệm thu và thời điểm review lại.

Nếu xuất hiện nguy cơ nghiêm trọng, cần hành động cô lập hoặc giảm thiểu ngay; không chờ lần cập nhật roadmap định kỳ tiếp theo.

## 13. Tình huống thực hành: roadmap quyền riêng tư cho nền tảng giáo dục

Một nền tảng giáo dục xử lý hồ sơ học sinh, kết quả học tập, thông tin phụ huynh, lịch sử tương tác và sự kiện ứng dụng. Tổ chức đã có chính sách privacy, sử dụng một số nhà cung cấp cloud/analytics và đang muốn mở thêm tính năng gợi ý học tập dựa trên AI.

### 13.1. Hiện trạng giả định

- Inventory liệt kê database chính và một số API, nhưng thiếu mobile SDK, log pipeline, export và vector index dự kiến.
- Một số event analytics có mã học sinh và nhóm lớp; chưa có schema allowlist đầy đủ.
- Yêu cầu xóa xử lý tài khoản chính, chưa theo dõi bằng chứng tại vendor và backup.
- DPIA cho AI chưa được thực hiện; đội sản phẩm đang xây prototype.
- Quyền giáo viên, phụ huynh và hỗ trợ còn có vai trò rộng ở một số màn hình.

### 13.2. Ưu tiên theo tác động

| Ưu tiên | Khoảng trống | Sáng kiến | Bằng chứng đầu ra |
| --- | --- | --- | --- |
| P0/P1 | Dữ liệu học sinh nhạy cảm có thể chia sẻ rộng | Rà quyền, khóa luồng không cần thiết, kiểm tra tenant/resource | Test truy cập chéo, log đã giới hạn và endpoint inventory |
| P1 | Chưa biết đầy đủ SDK/event/bên nhận | Hoàn thiện data flow và vendor inventory | Network canary, event schema, owner và mục đích |
| P1 | Rủi ro AI chưa được đánh giá trước khi dùng dữ liệu thật | Sàng lọc/DPIA, provenance, minimization và test rò rỉ | Hồ sơ đánh giá, dataset record, quyết định và release gate |
| P1/P2 | Quyền xóa chưa end-to-end | Deletion workflow có trạng thái từng kho/vendor | Test yêu cầu synthetic và bằng chứng xử lý bên nhận |
| P2 | Quyền truy cập hỗ trợ rộng | Role theo trường/tenant/hồ sơ và phê duyệt truy cập đặc biệt | RACI, IAM config, test negative và audit trail |
| P2 | Không có giám sát drift privacy | Canh endpoint, field, retention và feature flag | Alert, dashboard và playbook xác minh |

### 13.3. Roadmap theo đợt

**Đợt 1 — Giảm nguy cơ ngay:** rà quyền truy cập, giới hạn event rủi ro cao, dừng trường nhạy cảm không cần thiết và xác định owner.

**Đợt 2 — Tạo nền tảng dữ liệu:** kiểm kê luồng, SDK, vendor, backup; xác định mục đích, cơ sở xử lý, retention và data lineage.

**Đợt 3 — Hoàn thiện kiểm soát:** schema allowlist, quyền theo tenant, quy trình xóa, quản trị vendor và đánh giá tác động AI.

**Đợt 4 — Tích hợp và giám sát:** release gate, kiểm thử canary, drift detection, audit và re-test CAPA.

### 13.4. Điều kiện nghiệm thu

- Tất cả luồng liên quan dữ liệu học sinh trong phạm vi pilot có owner, mục đích, bên nhận và trường đã xác minh.
- Không có event ngoài allowlist chứa mã học sinh hoặc thuộc tính nhạy cảm gửi tới analytics.
- Người dùng/nhân sự không có quyền không thể đọc hồ sơ giữa trường, lớp hoặc tenant.
- Yêu cầu xóa thử nghiệm được theo dõi qua các kho và bên nhận trong phạm vi; ngoại lệ được ghi rõ.
- AI chỉ dùng dataset đã được đánh giá nguồn gốc, quyền sử dụng, minimization và tác động; model test có canary/output leakage.
- Các phát hiện còn lại có owner, thời hạn, biện pháp tạm thời và quyết định có thẩm quyền.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Bắt đầu bằng mục tiêu “đạt Tier 4” | Theo đuổi nhãn trưởng thành thay vì giảm rủi ro thực tế | Bắt đầu từ bối cảnh, tác động và kết quả cần đạt |
| Áp dụng mọi Subcategory như nhau | Roadmap quá lớn, thiếu ưu tiên và nguồn lực | Chọn theo phạm vi, rủi ro, nghĩa vụ và phụ thuộc |
| Chỉ dùng self-assessment | Baseline có thể lạc quan hoặc thiếu bằng chứng | Kiểm tra runtime, giao dịch, audit và ý kiến người dùng |
| Có nhiều framework nên có nhiều checklist trùng | Đội thực thi lặp công việc, khó truy vết | Dùng mapping, kiểm soát dùng chung và tiêu chí riêng cho nghĩa vụ khác biệt |
| Ưu tiên việc dễ hoàn thành | Rủi ro nghiêm trọng tồn tại lâu | Ưu tiên theo tác động cá nhân và tính cấp bách |
| Dùng điểm số tổng hợp che rủi ro cao | Một hậu quả nghiêm trọng bị bù bởi chi phí thấp hoặc xác suất thấp | Giữ severity, likelihood, nghĩa vụ và quyết định riêng |
| Đếm policy ban hành là đã triển khai | Không có bằng chứng kiểm soát có hiệu lực | Kiểm thử thiết kế và vận hành |
| Roadmap không có owner hoặc nguồn lực | Sáng kiến không được thực hiện | Gán A/R, năng lực, ngân sách và mốc |
| Chấp nhận rủi ro nội bộ để bỏ nghĩa vụ | Có thể vi phạm quyền và luật áp dụng | Phân biệt risk acceptance với nghĩa vụ bắt buộc |
| Đóng action khi vừa merge code | Chưa xác minh dữ liệu lịch sử, vendor hoặc luồng khác | Re-test end-to-end và xử lý bản sao |
| Không cập nhật khi hệ thống đổi | Profile/roadmap nhanh chóng lỗi thời | Dùng trigger thay đổi và giám sát drift |

## 15. Checklist xây dựng roadmap cải tiến

### Bối cảnh và baseline

- [ ] Xác định phạm vi sản phẩm, hoạt động xử lý, nhóm cá nhân và thị trường.
- [ ] Chọn framework chính, phiên bản, tiêu chí pháp luật/hợp đồng và mapping cần thiết.
- [ ] Lập inventory dữ liệu, luồng, vendor, log, backup, retention và quyền.
- [ ] Đối chiếu tài liệu với cấu hình runtime và hành vi thực tế.
- [ ] Ghi Current Profile, bằng chứng, khoảng trống và điểm chưa biết.

### Ưu tiên và thiết kế roadmap

- [ ] Mỗi khoảng trống có kịch bản tác động đến cá nhân và mức rủi ro.
- [ ] Nghĩa vụ cấp bách và nguy cơ gây hại được xử lý trước công việc tối ưu.
- [ ] Có Target Profile phù hợp bối cảnh, không chạy theo nhãn Tier.
- [ ] Sáng kiến có kết quả, scope, owner, phụ thuộc, deliverable và nguồn lực.
- [ ] Roadmap có milestone, checkpoint, KPI/KRI, acceptance criteria và evidence.
- [ ] Các công việc nền tảng và việc giảm hại khẩn cấp được sắp xếp song song khi cần.

### Triển khai và cải tiến

- [ ] Privacy được tích hợp vào design, vendor onboarding, build, release và change management.
- [ ] Đã kiểm thử quyền, minimization, chia sẻ, retention, xóa và bên nhận.
- [ ] CAPA được xác minh hiệu lực, không chỉ đóng ticket.
- [ ] Có cơ chế giám sát drift và trigger đánh giá lại.
- [ ] Risk acceptance/ngoại lệ có thẩm quyền, lý do, thời hạn và biện pháp bù đắp.
- [ ] Người bị ảnh hưởng và phản hồi của họ được xem xét phù hợp.
- [ ] Current/Target Profile, roadmap và risk register được cập nhật theo bằng chứng mới.

## 16. Ghi nhớ

**Dùng framework để lập roadmap cải tiến là quá trình biến yêu cầu và rủi ro quyền riêng tư thành các kết quả có thể thực hiện, đo lường và kiểm chứng.** Framework cung cấp cấu trúc chung; Current Profile cho thấy trạng thái thực tế; Target Profile xác định điều cần đạt; phân tích khoảng trống và ưu tiên giúp phân bổ nguồn lực vào các kiểm soát có giá trị nhất.

Một roadmap tốt phải xuất phát từ **tác động đối với cá nhân**, tôn trọng nghĩa vụ pháp luật/hợp đồng, có owner và phụ thuộc rõ, chia thành mốc thực hiện, đo hiệu quả bằng bằng chứng và được cập nhật khi bối cảnh thay đổi. Khi làm được điều đó, Privacy by Design trở thành một phần của quyết định sản phẩm và vận hành, hỗ trợ bảo vệ dữ liệu trong toàn bộ vòng đời thay vì chỉ tồn tại trong tài liệu.
