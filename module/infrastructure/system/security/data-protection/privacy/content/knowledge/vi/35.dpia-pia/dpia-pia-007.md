# Phê duyệt và ghi nhận rủi ro còn lại trong DPIA/PIA

> **Chương:** DPIA và PIA  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **rủi ro còn lại (residual risk)** là gì và phân biệt với rủi ro ban đầu, lỗ hổng kiểm soát và mức độ tuân thủ pháp luật.
2. Ghi lại một rủi ro quyền riêng tư dưới dạng **kịch bản, chủ thể bị ảnh hưởng, hậu quả, bằng chứng, biện pháp đã triển khai và mức rủi ro còn lại**.
3. Thiết lập các **tiêu chí ra quyết định và tuyến phê duyệt** tương xứng với mức rủi ro, vai trò quản lý và nghĩa vụ pháp lý.
4. Phân biệt **chấp nhận có điều kiện, yêu cầu giảm thiểu thêm, thay đổi phạm vi, tạm dừng hoặc không triển khai** và biết khi nào phải chuyển đánh giá cho bộ phận pháp chế/quyền riêng tư.
5. Tổ chức **risk register, hồ sơ phê duyệt, người chịu trách nhiệm, thời hạn, bằng chứng kiểm chứng và lịch đánh giá lại** có khả năng kiểm toán.
6. Liên hệ kết quả DPIA/PIA với Privacy by Design, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và theo dõi rủi ro sau khi sản phẩm vận hành.

## 2. Vì sao DPIA/PIA cần một quyết định phê duyệt chính thức?

DPIA (**Data Protection Impact Assessment**, đánh giá tác động bảo vệ dữ liệu) và PIA (**Privacy Impact Assessment**, đánh giá tác động quyền riêng tư) là các phương pháp giúp tổ chức xác định cách xử lý dữ liệu ảnh hưởng tới cá nhân, đánh giá rủi ro và lựa chọn biện pháp xử lý. Tên gọi, phạm vi và điều kiện bắt buộc có thể khác nhau theo pháp luật, ngành và chính sách tổ chức.

Một báo cáo DPIA/PIA chỉ liệt kê rủi ro chưa đủ để hướng dẫn đội sản phẩm. Sau đánh giá, tổ chức cần trả lời:

- Dự án đang đề nghị **được phép triển khai hoạt động xử lý nào**, cho nhóm người nào, tại địa điểm và thời điểm nào?
- Rủi ro nào đã được giảm thực sự bằng biện pháp đã triển khai hoặc được xác minh?
- Rủi ro nào **vẫn còn tồn tại**, ảnh hưởng đến ai và mức độ nghiêm trọng ra sao?
- Ai có thẩm quyền quyết định, dựa trên dữ liệu và quy định nào?
- Nếu chấp nhận rủi ro có điều kiện, **điều kiện trước khi ra mắt**, người chịu trách nhiệm và hạn chót là gì?
- Khi thiết kế, luật, nhà cung cấp hoặc số lượng người dùng thay đổi, **ai sẽ mở lại đánh giá**?

Kết quả phê duyệt phải là **một quyết định có căn cứ và phạm vi**, không phải chữ ký mang tính hình thức. Nó không miễn trừ nghĩa vụ pháp luật và không thay cho việc thiết kế kiểm soát thực tế.

### 2.1. Ai là người được bảo vệ?

DPIA/PIA quan tâm tới ảnh hưởng lên **quyền và tự do của cá nhân**, chẳng hạn mất quyền kiểm soát dữ liệu, bị phân biệt đối xử, theo dõi không mong muốn, bị lừa đảo, thiệt hại tài chính, tiết lộ thông tin riêng tư hoặc gặp nguy cơ về an toàn.

Thiệt hại của doanh nghiệp như tiền phạt, tổn hại thương hiệu và gián đoạn hoạt động có thể cần đưa vào quản trị doanh nghiệp, nhưng **không được dùng thay** mức độ ảnh hưởng lên chủ thể dữ liệu khi đánh giá rủi ro quyền riêng tư.

## 3. Rủi ro ban đầu, kiểm soát và rủi ro còn lại

**Rủi ro ban đầu (inherent risk)** là mức rủi ro của kịch bản xử lý **trước khi tính đến các biện pháp kiểm soát đang được xem xét trong đánh giá**. **Rủi ro còn lại (residual risk)** là mức rủi ro **sau khi xem xét các kiểm soát đã có hiệu lực trong điều kiện và phạm vi được nêu rõ**.

Ví dụ hư cấu: ứng dụng giao hàng lưu vị trí GPS của khách mỗi vài giây và gửi lịch sử cho đối tác phân tích. Rủi ro ban đầu là có thể suy ra nơi ở, lịch trình và hành vi cá nhân. Nhóm thiết kế đổi sang lấy một vị trí khi khách bấm “Tìm điểm nhận”, chuyển thành mã khu vực trên thiết bị, không gửi tọa độ thô cho đối tác và xóa dữ liệu tạm sau tác vụ. Rủi ro giảm đáng kể, nhưng vẫn có thể còn rủi ro liên kết mã khu vực với tài khoản hoặc lưu log không đúng cấu hình.

| Khái niệm | Ví dụ | Vai trò trong phê duyệt |
|---|---|---|
| **Nguồn nguy cơ / kịch bản** | Đối tác dùng lịch sử vị trí để lập hồ sơ khách hàng | Mô tả sự kiện có thể gây tác động |
| **Rủi ro ban đầu** | Lộ hành trình và địa điểm nhạy cảm ở quy mô lớn | Giúp hiểu mức độ cần giảm thiểu |
| **Biện pháp dự kiến** | Chuyển sang dữ liệu khu vực, chặn chia sẻ GPS, giới hạn lưu | Kế hoạch hành động chưa tự chứng minh hiệu quả |
| **Biện pháp đã triển khai và kiểm chứng** | API không gửi tọa độ; test, cấu hình và kiểm tra log đạt | Cơ sở để đánh giá rủi ro sau kiểm soát |
| **Rủi ro còn lại** | Có thể suy ra vùng hoạt động của cá nhân trong một số nhóm nhỏ | Đối tượng của quyết định chấp nhận/giảm thêm/dừng |
| **Bất định** | Chưa có log từ SDK bên thứ ba | Làm giảm độ tin cậy; có thể ngăn việc phê duyệt |

### 3.1. Phân biệt “đã triển khai” với “dự kiến sẽ triển khai”

Một biện pháp mới được lên kế hoạch nhưng chưa hoàn tất không nên mặc nhiên được coi là kiểm soát hiệu quả trong mức rủi ro còn lại **tại thời điểm hiện tại**.

Có thể ghi hai trạng thái:

- **Residual risk hiện tại:** Sau các biện pháp đã vận hành và có bằng chứng.
- **Residual risk mục tiêu:** Dự kiến sau khi những việc còn tồn đọng được hoàn thành và kiểm chứng.

Nếu phê duyệt chỉ có hiệu lực khi đạt rủi ro mục tiêu, phải ghi rõ **điều kiện chưa được ra mắt** trước khi biện pháp đạt yêu cầu. Không dùng rủi ro mục tiêu để mô tả hệ thống hiện tại.

### 3.2. Rủi ro còn lại không phải “rủi ro đã hết”

Mã hóa, phân quyền và giả danh hóa giúp giảm một số kịch bản, nhưng thường còn rủi ro do người có quyền hợp lệ dùng sai mục đích, truy cập quá rộng, khả năng liên kết dữ liệu, lỗi cấu hình hoặc thay đổi bối cảnh. DPIA/PIA cần mô tả **điều gì vẫn có thể xảy ra**, dù kiểm soát được triển khai tốt.

## 4. Mô tả rủi ro dưới dạng kịch bản kiểm chứng được

Một câu như “Có rủi ro lộ PII” quá rộng để phê duyệt. Hãy viết theo cấu trúc:

> **Trong bối cảnh [hoạt động xử lý], [sự kiện/nguyên nhân] có thể dẫn đến [tác động lên nhóm chủ thể] thông qua [đường dữ liệu], vì [điểm yếu hoặc đặc điểm].**

Ví dụ:

> Khi hệ thống gửi toàn bộ lịch sử vị trí tới SDK phân tích, bên nhận có thể liên kết các điểm dừng với tài khoản và suy ra nơi ở của khách; khách có thể bị theo dõi ngoài mục đích tìm kiếm điểm nhận hàng.

Mỗi rủi ro nên có:

1. **ID riêng và tên ngắn:** Ví dụ `PRIV-LOC-04`.
2. **Mục đích và luồng dữ liệu:** Dữ liệu thu ở đâu, xử lý thế nào, chuyển cho ai.
3. **Nhóm chủ thể:** Khách hàng, trẻ em, nhân viên, người nhận hàng, người thứ ba.
4. **Dữ liệu liên quan:** Tọa độ, số định danh, lịch sử sự kiện, nội dung tài liệu hoặc dữ liệu suy luận.
5. **Kịch bản gây hại:** Sự kiện, khả năng liên kết, đối tượng truy cập, hậu quả.
6. **Mức rủi ro ban đầu:** Cách đánh giá và lý do.
7. **Kiểm soát và bằng chứng:** Ai triển khai, đã kiểm tra ra sao, giới hạn kiểm tra.
8. **Mức rủi ro còn lại và độ tin cậy:** Kể cả phần chưa chứng minh.
9. **Quyết định và điều kiện:** Chấp nhận theo phạm vi hay cần xử lý thêm.
10. **Owner, hạn chót, người phê duyệt, ngày đánh giá lại:** Để theo dõi sau quyết định.

### 4.1. Bản ghi phải đủ cụ thể để hành động

Viết “phân quyền theo nguyên tắc tối thiểu” chưa chứng minh quyền thật sự tối thiểu. Một bản ghi tốt hơn nói:

> API xem báo cáo sử dụng quyền theo từng tenant và từng bản ghi; 12 trường hợp thử truy cập chéo tenant đều bị từ chối. Quyền của tài khoản hỗ trợ bên thứ ba còn chờ xác minh khi thực hiện xuất CSV.

Cách viết này chỉ ra **đã kiểm chứng cái gì** và **chưa kiểm chứng cái gì**.

## 5. Đánh giá khả năng xảy ra, mức độ tác động và độ tin cậy

Tổ chức có thể dùng ma trận định tính hoặc thang điểm, nhưng phải **quy định tiêu chí trước** và áp dụng nhất quán. Không có công thức phổ quát chứng nhận một hoạt động xử lý an toàn hoặc hợp pháp.

### 5.1. Đánh giá tác động đối với cá nhân

| Mức minh họa | Diễn giải theo ảnh hưởng tới người | Ví dụ |
|---|---|---|
| **Thấp** | Bất tiện nhỏ, dễ khắc phục, ít kéo dài | Hiển thị sai một tùy chọn không nhạy cảm trong thời gian ngắn |
| **Trung bình** | Mất quyền kiểm soát ở mức đáng kể hoặc ảnh hưởng cần nỗ lực xử lý | Dữ liệu liên hệ bị chia sẻ nhầm cho nhóm có quyền giới hạn |
| **Cao** | Có thể gây thiệt hại nghiêm trọng, kéo dài hoặc khó đảo ngược | Lộ hồ sơ sức khỏe gắn định danh, theo dõi vị trí trẻ, lộ thông tin xác thực dẫn tới chiếm tài khoản |

Đây chỉ là **thước đo thực hành minh họa**, không phải chuẩn pháp lý. Cần xem nhóm chủ thể dễ bị tổn thương, quy mô xử lý, khả năng nhận diện, loại dữ liệu, thời gian lưu, đối tượng nhận và bối cảnh cụ thể.

### 5.2. Đánh giá khả năng xảy ra

Không nên chỉ dựa trên câu “chưa từng có sự cố” hoặc “đã ký hợp đồng”. Xem xét:

- Mức độ phơi lộ của bề mặt dữ liệu và số lượng người có quyền.
- Quyền mặc định, mức chi tiết, khả năng trích xuất hàng loạt và giới hạn truy vấn.
- Dữ liệu có thể được liên kết với nguồn khác đến đâu.
- Độ phức tạp tích hợp, thay đổi cấu hình và kiểm soát nhà cung cấp.
- Bằng chứng thực nghiệm: kiểm thử truy cập, đánh giá cấu hình, kiểm tra lưu lượng, audit.
- Khoảng trống: chưa kiểm tra SDK, không biết luồng dữ liệu nền hoặc thiếu log.

**Độ tin cậy** nên được ghi riêng với mức rủi ro. Một kịch bản “chưa biết vì thiếu bằng chứng” không tự động được xếp “khả năng thấp”.

### 5.3. Ma trận định tính tham khảo

| Khả năng \ Tác động | Thấp | Trung bình | Cao |
|---|---|---|---|
| **Thấp** | Thấp | Thấp–trung bình | Trung bình–cao |
| **Trung bình** | Thấp–trung bình | Trung bình | Cao |
| **Cao** | Trung bình | Cao | Cao |

Ma trận chỉ hỗ trợ **xếp ưu tiên theo phương pháp đã thỏa thuận**; tổ chức phải định nghĩa ý nghĩa các mức và tuyến quyết định. Số học như `3 × 4 = 12` không có ý nghĩa chính xác nếu thang đo là các nhãn chủ quan. Tránh dùng màu sắc hoặc điểm tổng làm lý do duy nhất để cho qua kịch bản gây hậu quả đặc biệt nghiêm trọng.

### 5.4. Khi thiếu bằng chứng, ghi nhận bất định

Ví dụ:

~~~text
Rủi ro: SDK bên thứ ba có thể nhận định danh thiết bị khi người dùng từ chối.
Khả năng: Chưa xác định chắc.
Tác động dự kiến: Cao nếu tạo hồ sơ hành vi liên kết với trẻ.
Bằng chứng: Có kết quả kiểm thử trình duyệt; chưa kiểm chứng luồng backend.
Quyết định tại thời điểm này: Chưa phê duyệt triển khai SDK.
Việc tiếp theo: Kiểm tra server-side forwarding, hợp đồng và cấu hình SDK.
~~~

Việc ghi **“chưa đủ căn cứ”** là kết luận có giá trị quản trị. Không nên chuyển phần chưa biết sang “thấp” để đạt mức chấp nhận.

## 6. Rủi ro quyền riêng tư khác với điểm đạt/không đạt pháp lý

Có ít nhất hai câu hỏi song song:

1. **Nghĩa vụ và nguyên tắc pháp lý đã được đáp ứng chưa?** Ví dụ cơ sở xử lý hợp lệ, thông báo rõ ràng, mục đích cụ thể, giảm thu thập, thời hạn lưu, quyền chủ thể, yêu cầu chia sẻ xuyên biên giới nếu áp dụng.
2. **Ngay cả khi các nghĩa vụ đã được xem xét, còn rủi ro gây hại nào đối với cá nhân?** Ví dụ rủi ro tái nhận diện, bị theo dõi, quyết định thiếu công bằng, truy cập nội bộ ngoài mục đích.

Không được “chấp nhận” một hoạt động xử lý **không có cơ sở pháp lý bắt buộc** chỉ vì quản lý đồng ý với rủi ro. Tương tự, việc có căn cứ xử lý theo luật không tự chứng minh mọi rủi ro còn lại đều ở mức có thể chấp nhận.

**Quy tắc quyết định:** Nghĩa vụ pháp lý bắt buộc, điều kiện thông báo/tham vấn, yêu cầu hợp đồng hoặc chính sách cấm có hiệu lực phải được xử lý riêng. Phê duyệt rủi ro nội bộ không phải giấy phép bỏ qua chúng.

## 7. Cần những bằng chứng gì trước khi trình phê duyệt?

Hồ sơ nên có **đủ bằng chứng liên kết từ thiết kế tới thực thi**.

| Kiểm soát được đề xuất | Bằng chứng có thể chấp nhận để xem xét | Những gì vẫn cần lưu ý |
|---|---|---|
| **Giảm dữ liệu thu thập** | Data flow, schema trước/sau, request sample với dữ liệu giả, kiểm thử API | Log và SDK có thể còn gửi dữ liệu thừa |
| **Phân quyền** | Ma trận quyền, kiểm thử truy cập trái quyền, kết quả rà soát vai trò, cấu hình production | Quyền của tài khoản dịch vụ hoặc đối tác có thể khác môi trường test |
| **Mã hóa** | Thiết kế lưu/truyền, quản lý khóa, kiểm tra cấu hình và quyền giải mã | Bên có khóa/quyền hợp lệ vẫn có thể truy cập |
| **Giả danh hóa** | Cách tạo mã, quản lý bảng ánh xạ/khóa, phân quyền tái liên kết, giới hạn thời gian | Dữ liệu thường vẫn có thể liên kết với cá nhân |
| **Che dữ liệu trên UI** | Payload API không chứa dữ liệu gốc khi không có quyền, test DOM/copy/export | Chỉ che bằng CSS không bảo vệ phản hồi mạng |
| **Giới hạn bên nhận** | Bản đồ dữ liệu/SDK, cấu hình chia sẻ, hợp đồng và kết quả kiểm thử lưu lượng | Nhà cung cấp có thể có chức năng mặc định hoặc luồng server-side |
| **Lưu giữ và xóa** | TTL cấu hình, job xóa, kiểm thử trên bản sao, quy trình backup và đối tác | “Đã có chính sách” không chứng minh việc xóa thực sự xảy ra |
| **Quyền của chủ thể dữ liệu** | Quy trình yêu cầu, kiểm thử tra cứu/xóa/sửa, thời gian phản hồi theo nghĩa vụ áp dụng | Trường hợp dữ liệu giả danh, nhiều hệ thống hoặc tranh chấp thẩm quyền |
| **Giám sát và ứng cứu** | Alert, audit event tối thiểu, diễn tập sự cố, phân quyền log | Log có thể tạo thêm rủi ro quyền riêng tư |

### 7.1. Tiêu chí chất lượng bằng chứng

Một chứng cứ tốt phải rõ: **nguồn, môi trường, phiên bản hệ thống, thời điểm, người kiểm tra, phạm vi, kết quả và giới hạn**. Không tự coi ảnh chụp giao diện staging là bằng chứng cấu hình production. Cũng không dùng kết quả kiểm thử một trình duyệt để kết luận mọi nền tảng đều giống nhau.

### 7.2. Bằng chứng phải được bảo vệ

Tệp DPIA/PIA có thể chứa sơ đồ hạ tầng, danh sách vendor, dữ liệu nhạy cảm giả lập và kịch bản lạm dụng. Cần giới hạn người truy cập, tránh chèn dữ liệu cá nhân thật nếu không cần, sử dụng định danh tham chiếu đối với bằng chứng có rủi ro và quản lý thời hạn lưu phù hợp.

## 8. Quyết định phê duyệt: các trạng thái cần phân biệt

Một hệ thống quản trị có thể sử dụng các trạng thái sau; tên cụ thể tùy chính sách:

| Trạng thái | Ý nghĩa và điều kiện | Hành động tiếp theo |
|---|---|---|
| **Chưa đủ thông tin** | Còn khoảng trống lớn về luồng dữ liệu, nhóm người hoặc kiểm soát | Bổ sung đánh giá; chưa coi là đã phê duyệt |
| **Cần giảm thiểu thêm** | Rủi ro còn lại vượt mức được phép hoặc có thể giảm thêm hợp lý | Sửa thiết kế, triển khai/kiểm thử biện pháp |
| **Phê duyệt có điều kiện** | Có điều kiện cụ thể, có thể kiểm chứng, có người chịu trách nhiệm | Hoàn tất điều kiện **trước mốc đã xác định**, nhất là trước khi chạy xử lý tương ứng |
| **Được chấp nhận trong phạm vi** | Rủi ro còn lại đáp ứng tiêu chí và các nghĩa vụ bắt buộc đã được xem xét | Triển khai đúng phạm vi, giám sát và đánh giá lại |
| **Tạm dừng / không phê duyệt** | Rủi ro không thể chấp nhận, chưa đủ cơ sở hoặc có trở ngại pháp lý | Không triển khai hoạt động xử lý đang xét |
| **Cần tham vấn hoặc chuyển cấp** | Rủi ro cao còn lại, yêu cầu pháp lý đặc biệt hoặc thẩm quyền vượt cấp | Chuyển nhóm quyền riêng tư/pháp chế/cơ quan có thẩm quyền khi luật yêu cầu |

Phê duyệt có điều kiện cần phân loại rõ **điều kiện phải hoàn thành trước khi phát hành** và **việc theo dõi được phép hoàn thành sau phát hành**. Không dùng một dòng “sẽ khắc phục sau” mơ hồ để hợp thức hóa việc đưa dữ liệu nhạy cảm vào hoạt động khi chưa có kiểm soát cần thiết.

### 8.1. Chấp nhận rủi ro không đồng nghĩa chuyển giao trách nhiệm

Một hợp đồng yêu cầu nhà cung cấp bồi thường hoặc mua bảo hiểm có thể giảm **thiệt hại tài chính của doanh nghiệp**. Nó không làm biến mất nguy cơ một người bị theo dõi, lộ hồ sơ sức khỏe hay mất khả năng thực hiện quyền dữ liệu. Rủi ro đối với chủ thể vẫn phải được xử lý và ghi nhận.

### 8.2. Không nên “chấp nhận chung chung”

Một quyết định không đủ cụ thể:

> Chấp nhận rủi ro quyền riêng tư của dự án.

Một quyết định rõ hơn:

> Chấp nhận rủi ro còn lại `PRIV-AN-03` ở mức trung bình đối với thống kê sử dụng theo nhóm trên phiên bản v2.1, giới hạn cho tài khoản trưởng thành tại thị trường X; việc xuất dữ liệu cấp cá nhân cho đối tác chưa được phê duyệt. Tự động mở lại đánh giá nếu thêm đối tác hoặc tăng thời hạn lưu.

Ví dụ chỉ minh họa cách diễn đạt; thẩm quyền và mức chấp nhận phải do chính sách tổ chức xác định.

## 9. Ai tư vấn, ai chịu trách nhiệm và ai có quyền phê duyệt?

DPIA/PIA cần tách **người đề xuất xử lý**, **người tư vấn/chất vấn**, **người triển khai kiểm soát** và **người chịu trách nhiệm chấp nhận quyết định**.

| Vai trò | Trách nhiệm điển hình | Điểm cần giữ ranh giới |
|---|---|---|
| **Chủ sản phẩm / chủ hoạt động xử lý** | Mô tả mục đích, lợi ích, luồng dữ liệu, phương án và ưu tiên | Không tự xác nhận kiểm soát chưa được kiểm chứng |
| **Kỹ sư / chủ kiểm soát** | Thiết kế, triển khai, cung cấp bằng chứng, vận hành biện pháp | Không coi “đã phát triển xong” là đã đạt rủi ro mục tiêu |
| **Đội an ninh và quản trị dữ liệu** | Đánh giá truy cập, mã hóa, log, backup, nhà cung cấp và kiểm thử | Chứng cứ an ninh không bao trùm toàn bộ ảnh hưởng quyền riêng tư |
| **Privacy/DPO hoặc bộ phận tương đương** | Tư vấn về quyền, nguyên tắc, nguy cơ với chủ thể, tính đầy đủ DPIA/PIA và điểm cần chuyển cấp | Vai trò cụ thể phụ thuộc luật và tổ chức; tư vấn không nhất thiết là người chịu trách nhiệm cuối |
| **Pháp chế/tuân thủ** | Đánh giá nghĩa vụ bắt buộc, thông báo, tham vấn, hợp đồng, chuyển dữ liệu | Không chỉ đánh giá bằng mức điểm risk score |
| **Người có thẩm quyền phê duyệt** | Ra quyết định trong phạm vi trách nhiệm và ngưỡng được giao | Không thể phê duyệt vượt quyền hoặc miễn trách nhiệm pháp lý |
| **Kiểm toán/đánh giá độc lập** | Kiểm tra bằng chứng, tính nhất quán và hiệu lực quy trình | Không thay thế chủ thể chịu trách nhiệm vận hành |

Theo GDPR, **bên kiểm soát dữ liệu (controller)** có trách nhiệm thực hiện DPIA khi đáp ứng điều kiện; Điều 35(2) yêu cầu tìm ý kiến của DPO nếu có chỉ định. DPO có vai trò tư vấn và giám sát theo quy định, không mặc nhiên là người duy nhất quyết định chấp nhận rủi ro thay controller. Cơ cấu phê duyệt nội bộ cụ thể phải phản ánh trách nhiệm pháp lý và chính sách tổ chức.

### 9.1. Ghi nhận ý kiến bất đồng

Nếu bộ phận quyền riêng tư/DPO nêu rủi ro chưa được xử lý nhưng bên quyết định vẫn đề xuất triển khai, **không xóa hoặc sửa mất ý kiến đó**. Hồ sơ nên ghi nội dung phản đối, bằng chứng, lý do quyết định và bước chuyển cấp theo chính sách. Ý kiến phản biện là thông tin quan trọng khi đánh giá lại sau này.

## 10. Rủi ro còn lại ở mức cao: không chỉ ký ngoại lệ

Một tình huống đặc biệt là sau các biện pháp dự kiến, hoạt động xử lý vẫn có thể tạo **rủi ro cao đối với quyền và tự do của cá nhân**.

Trong phạm vi **GDPR**, Điều 36 quy định cơ chế **tham vấn trước với cơ quan giám sát** khi DPIA theo Điều 35 cho thấy hoạt động xử lý vẫn dẫn tới rủi ro cao nếu controller không thực hiện biện pháp giảm thiểu phù hợp; cách áp dụng phải được pháp chế/DPO xác định dựa trên trường hợp, luật và hướng dẫn có hiệu lực. Không nên xem đây là thủ tục “đóng dấu mọi DPIA có điểm cao” theo một ma trận nội bộ bất kỳ.

Điểm thực hành:

1. Xác định rủi ro cao là **rủi ro trước kiểm soát**, **rủi ro sau kiểm soát đã chứng minh** hay **rủi ro dự kiến sau kế hoạch**.
2. Tìm biện pháp giảm thêm, thay đổi thiết kế, giảm đối tượng hoặc thu hẹp loại dữ liệu.
3. Nếu vẫn có rủi ro cao thuộc trường hợp cần tham vấn, **chưa triển khai hoạt động xử lý tương ứng** trước khi thực hiện quy trình theo yêu cầu pháp luật.
4. Ghi lại quyết định chuyển cấp, căn cứ, tài liệu gửi, tình trạng tham vấn và những yêu cầu/điều kiện liên quan.
5. Không dùng chữ ký lãnh đạo, hợp đồng với đối tác hoặc tuyên bố “người dùng đã đồng ý” như lý do chung để bỏ qua biện pháp bắt buộc.

Ở các quốc gia khác, nghĩa vụ đánh giá tác động, nộp hồ sơ và thông báo/tham vấn có thể khác đáng kể. **Không sao chép ngưỡng hoặc thủ tục của GDPR thành quy tắc mặc định toàn cầu**.

## 11. Mẫu risk register có thể kiểm toán

Một sổ đăng ký rủi ro (*risk register*) không cần nhiều trường trang trí; nó cần đủ trường để truy ngược nguồn đánh giá, người quyết định và trạng thái xử lý.

| ID | Kịch bản rủi ro | Chủ thể / tác động | Rủi ro ban đầu | Biện pháp đã kiểm chứng | Rủi ro còn lại | Quyết định / Owner |
|---|---|---|---|---|---|---|
| PRIV-01 | SDK phân tích nhận vị trí chính xác ngoài mục đích | Người dùng, suy ra địa điểm nhạy cảm | Cao | SDK không nhận tọa độ trong test; đã loại field khỏi API | Trung bình, còn cần theo dõi cấu hình vendor | Chấp nhận theo phạm vi; Product Owner |
| PRIV-02 | Nhân viên hỗ trợ xuất danh sách hồ sơ hàng loạt | Khách hàng, rò dữ liệu liên hệ | Cao | Phân quyền theo tenant, giới hạn xuất và audit đã thử | Trung bình | Chấp nhận có điều kiện kiểm tra quyền tài khoản dịch vụ; Data Owner |
| PRIV-03 | Thời hạn dữ liệu bản sao không xác định | Người dùng, dữ liệu lưu ngoài mục đích | Cao | Mới có chính sách giấy tờ, chưa xác minh job xóa | Cao/chưa đủ chứng cứ | Chưa phê duyệt; Engineering Owner |

**Lưu ý:** Tên, mức và quyết định trong bảng hoàn toàn giả định. Rủi ro `PRIV-03` không nên được đánh giá xuống thấp chỉ vì dự án hứa sẽ viết một job xóa trong tương lai.

### 11.1. Hồ sơ chi tiết cho một dòng rủi ro

~~~yaml
# Ví dụ minh họa, không phải biểu mẫu pháp lý bắt buộc.
assessment:
  id: DPIA-DEMO-2026-007
  version: 2
  processing_activity: "Phân tích hành vi sử dụng ứng dụng"
  scope: "Phiên bản ứng dụng 2.1, người trưởng thành, thị trường thử nghiệm X"
  date_utc: "2026-11-30T04:00:00Z"

risk:
  id: PRIV-02
  scenario: "Nhân viên hỗ trợ có thể tải dữ liệu khách hàng ngoài phạm vi"
  affected_people: "Người dùng ứng dụng thuộc những tenant liên quan"
  potential_harm: "Tiết lộ lịch sử giao dịch và dữ liệu liên hệ"
  inherent:
    likelihood: high
    impact: high
    confidence: medium
  controls:
    - id: CTRL-RBAC-01
      description: "Phân quyền theo tenant và đối tượng"
      status: verified
      evidence_ref: "restricted://evidence/rbac-test-v2"
    - id: CTRL-EXPORT-02
      description: "Rà soát tài khoản dịch vụ phục vụ export"
      status: pending
      owner_role: "Platform engineering"
      due_date: "2026-12-10"
  residual_current:
    likelihood: medium
    impact: high
    rating: high
    confidence: medium
  residual_target:
    rating: medium
    conditional_on: ["CTRL-EXPORT-02 được triển khai và thử nghiệm"]
  decision:
    status: "not_approved_for_launch"
    rationale: "Kiểm soát xuất dữ liệu chưa được chứng minh"
    approving_role: "Controller-appointed risk authority"
    decided_at_utc: "2026-11-30T05:00:00Z"
    conditions_before_launch: ["Hoàn thành CTRL-EXPORT-02 và cập nhật DPIA"]
  next_review:
    trigger: "Kiểm chứng export hoặc thay đổi hệ thống hỗ trợ"
    owner_role: "Privacy program manager"
~~~

**Điểm quan trọng của ví dụ:** `residual_current` vẫn là **cao**; `residual_target` là mức **dự kiến**. `status: not_approved_for_launch` giúp tránh hiểu nhầm rằng một bản ghi có người phê duyệt đã đồng nghĩa được ra mắt.

### 11.2. Quản lý phiên bản và lịch sử quyết định

Đừng ghi đè kết luận cũ khi có biện pháp mới. Cần biết ở phiên bản 1 dự án ra sao, phiên bản 2 kiểm soát nào hoàn thành và ai thay đổi quyết định. Nếu không lưu lịch sử, tổ chức khó giải thích tại sao một quyết định từng phù hợp rồi không còn phù hợp sau khi thay nhà cung cấp hoặc mở rộng dữ liệu.

## 12. Hồ sơ phê duyệt: một quyết định cần ghi gì?

Một bản **decision record** rõ ràng nên có:

- **Thông tin quyết định:** Mã DPIA/PIA, phiên bản, ngày giờ, người và vai trò phê duyệt.
- **Phạm vi được phép:** Hệ thống, bản phát hành, nhóm người, quốc gia, mục đích, loại dữ liệu, bên nhận và thời hạn.
- **Tóm tắt rủi ro:** ID rủi ro, hậu quả và mức còn lại; trường hợp đặc biệt nghiêm trọng cần mô tả riêng.
- **Bằng chứng:** Tài liệu kiến trúc, kiểm thử, đánh giá vendor, kết quả rà soát quyền và luồng dữ liệu.
- **Điều kiện và giới hạn:** Việc phải làm trước launch, giới hạn số người dùng, feature flag, điều kiện tắt hoặc rollback.
- **Quan điểm tư vấn:** Ý kiến của DPO/privacy, an ninh, pháp chế; các ý kiến chưa thống nhất.
- **Nghĩa vụ đặc thù:** Kết luận có cần tham vấn/đăng ký/thông báo hoặc yêu cầu khác theo luật áp dụng.
- **Chủ sở hữu rủi ro:** Người chịu trách nhiệm theo dõi sau phê duyệt.
- **Thời điểm hoặc sự kiện đánh giá lại:** Ngày rà soát định kỳ và các trigger thay đổi.
- **Trạng thái cuối:** Được phép, được phép có điều kiện, tạm dừng, từ chối hoặc chuyển cấp.

Không lưu một chữ ký không gắn với **phiên bản đánh giá và phạm vi cụ thể**. Nếu đối tác hoặc tập dữ liệu thay đổi sau đó, chữ ký cũ không tự động áp dụng.

### 12.1. Phê duyệt có thời hạn và điều kiện hết hiệu lực

Có thể quy định một quyết định hết hiệu lực khi: hết thời hạn, mở rộng quy mô, đổi mục đích, đổi bên nhận, dữ liệu nhạy cảm mới, thay kiến trúc, xuất hiện sự cố, kiểm soát ngừng hoạt động hoặc cơ sở pháp lý thay đổi. Không nên cấp ngoại lệ mở vô thời hạn mà thiếu đánh giá lại.

### 12.2. Phân biệt người thực hiện, người kiểm tra và người chấp thuận

Ví dụ, nhóm phát triển triển khai tính năng xóa, QA thử nghiệm và privacy rà soát tác động; người có thẩm quyền cuối cùng phê duyệt trong phạm vi được giao. Việc phân tách giúp hạn chế tình trạng **tự chấm đạt cho kiểm soát của chính mình** trong tình huống có rủi ro đáng kể.

## 13. Luồng phê duyệt từ đánh giá đến vận hành

~~~mermaid
flowchart TD
    A["Xác định hoạt động xử lý, mục đích và phạm vi DPIA/PIA"] --> B["Xác định rủi ro đối với cá nhân"]
    B --> C["Thiết kế và triển khai kiểm soát"]
    C --> D["Thu thập bằng chứng, đánh giá rủi ro còn lại hiện tại"]
    D --> E{"Hồ sơ đầy đủ và đáng tin cậy?"}
    E -->|Không| F["Bổ sung bằng chứng hoặc kiểm soát"]
    F --> D
    E -->|Có| G{"Đã đáp ứng nghĩa vụ bắt buộc?"}
    G -->|Chưa| H["Tạm dừng, sửa phương án và chuyển pháp chế/privacy"]
    H --> C
    G -->|Có| I{"Rủi ro còn lại trong mức có thể chấp nhận?"}
    I -->|Không| J["Giảm thêm, đổi thiết kế hoặc đánh giá yêu cầu tham vấn"]
    J --> C
    I -->|Có, có điều kiện| K["Ghi điều kiện rõ và cổng kiểm chứng trước launch"]
    I -->|Có, đủ cơ sở| L["Phê duyệt theo phạm vi, thời hạn, trách nhiệm"]
    K --> M{"Điều kiện phải hoàn thành đã đạt?"}
    M -->|Chưa| K
    M -->|Rồi| L
    L --> N["Giám sát, kiểm toán, lưu giữ/xóa, quyền dữ liệu"]
    N --> O{"Có thay đổi hoặc rủi ro mới?"}
    O -->|Có| B
    O -->|Không| N
~~~

**Chú ý:** Sơ đồ minh họa quy trình quản trị; nếu luật yêu cầu tham vấn trước, hồ sơ cần qua đúng quy trình đó **trước khi hoạt động xử lý liên quan được triển khai**. Không dùng nhánh chấp nhận của nội bộ để vượt yêu cầu pháp lý.

## 14. Vai trò của rủi ro còn lại trong quyết định sản phẩm

### 14.1. Tối thiểu hóa trước khi bổ sung kiểm soát phức tạp

Nếu chỉ cần đếm lượt sử dụng theo tuần, không nhất thiết phải lưu toàn bộ lịch sử hành vi cấp người rồi áp thêm hàng loạt công cụ bảo vệ. Loại bỏ trường, giảm độ chính xác hoặc dùng thống kê tổng hợp có thể **giảm nguồn tạo rủi ro** hiệu quả hơn việc chấp nhận một kho dữ liệu quá chi tiết.

### 14.2. Chấp nhận có điều kiện không phải cách trì hoãn mọi việc

Ví dụ có thể hợp lý: dự án vận hành với tập người dùng nhỏ, chỉ có dữ liệu giả hoặc dữ liệu đã tổng hợp, trong khi hoàn thiện kiểm thử một công cụ phân tích trước khi mở tính năng thu dữ liệu cấp người. Điều kiện phải giới hạn **chính phần hoạt động chưa được kiểm soát**.

Ví dụ không phù hợp: cho phép SDK thu vị trí chính xác của mọi khách hàng ngay lập tức, chỉ vì nhóm phát triển cam kết giảm mức chi tiết trong một bản cập nhật tương lai.

### 14.3. Thay đổi mục đích cần đánh giá lại

Một DPIA/PIA đã phê duyệt cho mục đích “điều phối chuyến xe” không mặc nhiên phê duyệt dùng lịch sử vị trí để đánh giá hành vi học sinh hoặc lập hồ sơ quảng cáo. Việc dùng mới có thể thay đổi nhóm người chịu ảnh hưởng, hệ quả và nghĩa vụ thông báo. Phải quay lại phạm vi đánh giá.

## 15. Tình huống thực hành: ứng dụng theo dõi chuyến xe học sinh

**Bối cảnh giả định:** Một trường cung cấp ứng dụng cho phụ huynh xem chuyến xe đưa đón. Phương án ban đầu thu GPS từ điện thoại học sinh cả ngày, lưu 12 tháng và cho nhân viên trường xem lịch sử chi tiết.

### 15.1. Xác định rủi ro ban đầu

- **R1 — Theo dõi lịch trình:** Tọa độ liên tục có thể tiết lộ nhà ở, trường học và nơi trẻ sinh hoạt; tác động có thể nghiêm trọng.
- **R2 — Truy cập sai người:** Người không còn quyền giám hộ hoặc nhân viên khác vẫn có thể xem vị trí.
- **R3 — Lưu giữ quá mức:** Lịch sử dài hạn làm tăng hậu quả khi dữ liệu bị truy cập trái phép.
- **R4 — Sai lệch dữ liệu:** GPS điện thoại không chứng minh trẻ đã lên xe, có thể tạo cảnh báo sai hoặc phán đoán thiếu căn cứ.

### 15.2. Biện pháp Privacy by Design

Nhóm dự án đổi thiết kế:

1. Dùng vị trí **của phương tiện trong chuyến** và trạng thái đón/trả được xác nhận, thay vì thu GPS điện thoại của trẻ liên tục.
2. Phụ huynh chỉ xem chuyến liên quan đến trẻ mà họ có quan hệ hợp lệ; quyền được kiểm tra trên máy chủ.
3. Hiển thị trạng thái “đã đến điểm đón/đã đến trường” nếu đủ mục đích; hạn chế tọa độ thời gian thực.
4. Kết thúc khả năng xem vị trí khi chuyến xe hoàn thành.
5. Giới hạn lưu vị trí chi tiết ngắn hơn theo mục đích được phê duyệt, có job xóa và kiểm tra bản sao.
6. Tách nhật ký vận hành khỏi dữ liệu định vị và kiểm soát nhà cung cấp bản đồ.
7. Cung cấp cơ chế xác minh, sửa cảnh báo sai và xử lý trường hợp quan hệ giám hộ thay đổi.

### 15.3. Đánh giá và quyết định ví dụ

| Rủi ro | Ban đầu | Kiểm soát đã có bằng chứng | Còn lại | Quyết định mẫu |
|---|---|---|---|---|
| R1 — Theo dõi trẻ | Cao | Không thu GPS trẻ; chuyến xe tự hết hiệu lực; API chỉ trả trạng thái cần thiết | Trung bình | Xem xét chấp nhận trong phạm vi chuyến |
| R2 — Xem sai quyền | Cao | Kiểm thử phân quyền từng chuyến và quan hệ giám hộ đạt | Trung bình | Theo dõi định kỳ quan hệ và audit |
| R3 — Lưu quá lâu | Cao | Đã thiết kế TTL nhưng job xóa chưa kiểm chứng | Cao/chưa đủ bằng chứng | **Chưa phê duyệt** lưu dữ liệu thực theo phương án |
| R4 — Cảnh báo sai | Trung bình–cao | Có sự kiện xác nhận độc lập với GPS, cơ chế sửa | Thấp–trung bình | Chấp nhận theo tiêu chí kiểm thử đã duyệt |

**Kết quả:** Nếu R3 là điều kiện bắt buộc trước khi vận hành, người phê duyệt không thể coi toàn bộ sản phẩm đã sẵn sàng chỉ vì ba kịch bản còn lại đã được xử lý. Có thể giới hạn một bản thử nghiệm sử dụng dữ liệu giả hoặc phương án không tạo lịch sử chờ kiểm chứng; quyết định phải nêu đúng phạm vi đó.

### 15.4. Mẫu câu phê duyệt có điều kiện

> Cho phép thử nghiệm tính năng trạng thái chuyến xe bằng dữ liệu giả, tối đa trong phạm vi nhóm QA. Chưa cho phép vận hành với dữ liệu trẻ em thật cho đến khi hoàn tất và kiểm chứng kiểm soát thời hạn lưu, rà soát quyền của người giám hộ và cập nhật DPIA. Quyết định được rà soát lại khi các bằng chứng được đính kèm.

Câu này phân biệt rõ **điều gì được phép thực hiện ngay** và **điều gì vẫn bị chặn**.

## 16. Ghi nhận rủi ro sau khi ra mắt: vận hành là một phần của phê duyệt

Một số kiểm soát có thể giảm hiệu quả theo thời gian. Ví dụ: tài khoản hỗ trợ được cấp thêm quyền, vendor SDK phát hành tính năng mới, hệ thống ngừng job xóa, hoặc dữ liệu mới làm tăng khả năng tái nhận diện.

Để giữ quyết định còn hiệu lực, cần giám sát:

| Tín hiệu | Điều cần theo dõi | Khi nào cần xem lại |
|---|---|---|
| **Thay đổi trường dữ liệu** | Thêm số định danh, vị trí, dữ liệu trẻ em, sự kiện chi tiết | Trước khi trường đi vào thu thập thực |
| **Thay đổi mục đích** | Dữ liệu phục vụ analytics chuyển sang marketing hoặc chấm điểm | Trước khi sử dụng mới |
| **Thay đổi bên nhận** | Vendor mới, chia sẻ xuyên biên giới, API mới | Trước khi tích hợp hoặc chia sẻ |
| **Quyền truy cập** | Vai trò mới, quyền hàng loạt, tài khoản dịch vụ | Khi cấu hình thay đổi hoặc phát hiện sai lệch |
| **Lưu giữ/xóa** | Job không chạy, bản sao không được dọn, thời hạn bị kéo dài | Ngay khi phát hiện sai lệch đáng kể |
| **Sự cố và phản ánh người dùng** | Khiếu nại, truy cập bất thường, nhầm thông báo | Khi có dấu hiệu hậu quả chưa đánh giá |
| **Công nghệ và dữ liệu phụ trợ** | Mô hình AI mới, nguồn liên kết mới, cơ chế định danh mới | Khi nguy cơ tái nhận diện hoặc suy luận tăng |
| **Quy định hoặc chính sách** | Nghĩa vụ mới, thay đổi phạm vi pháp lý | Theo quy trình cập nhật tuân thủ |

### 16.1. Lập chỉ số để biết kiểm soát có còn hoạt động

Có thể theo dõi số trường PII xuất hiện trái phép trong log, số lần API truy cập sai quyền bị từ chối, số job xóa trễ, số quyền tồn đọng của nhân viên nghỉ việc, số lần vendor thay đổi cấu hình mà chưa đánh giá hoặc số yêu cầu quyền dữ liệu quá hạn.

**Tránh biến giám sát quyền riêng tư thành hoạt động thu thập thêm dữ liệu cá nhân không cần thiết.** Chỉ dùng metric và log tối thiểu, giới hạn quyền người xem và thời hạn lưu.

### 16.2. Review theo lịch và theo sự kiện

Một số tổ chức đặt lịch rà soát định kỳ; ngoài lịch, những thay đổi có ý nghĩa phải tạo **trigger** đánh giá lại ngay. Không có chu kỳ cố định dùng được cho mọi hoạt động. Mức rủi ro, thay đổi công nghệ, nhóm chủ thể và điều kiện pháp lý quyết định mức độ thường xuyên.

## 17. Mối liên hệ với thông báo, quyền chủ thể và lưu giữ dữ liệu

Phê duyệt rủi ro không thể tách khỏi các nghĩa vụ liên quan đến cá nhân:

- **Thông báo minh bạch:** DPIA/PIA có thể kết luận rủi ro hiểu nhầm mục đích thấp hơn sau khi thông báo được viết rõ và giao diện thử nghiệm được cải thiện. Phải kiểm tra nội dung và cách trình bày thực tế.
- **Quyền truy cập, chỉnh sửa, xóa, phản đối và các quyền áp dụng khác:** Kiểm chứng quy trình vận hành, bao gồm dữ liệu trong vendor, bản sao, token và dữ liệu phái sinh.
- **Giảm thu thập:** Không sử dụng mức rủi ro “đã được chấp nhận” để giữ dữ liệu không cần cho mục đích.
- **Chia sẻ:** Quyết định phê duyệt phải mô tả bên nhận, mục đích của họ và quyền truy cập; mở rộng bên nhận có thể làm quyết định hết hiệu lực.
- **Lưu giữ và xóa:** Có bằng chứng thời hạn được cấu hình và thực thi; xử lý bản sao dự phòng, log và tệp export theo quy định áp dụng.
- **Ứng cứu sự cố:** Khi xảy ra vi phạm, đánh giá lại các giả định về khả năng xảy ra, mức độ tác động và hiệu quả kiểm soát; không sử dụng phê duyệt DPIA trước đó để né tránh điều tra hoặc nghĩa vụ thông báo.

Một hệ thống có thể đạt điểm rủi ro thấp tại thời điểm đánh giá, nhưng nếu thêm mục đích xử lý hoặc mất một kiểm soát quan trọng thì **quyết định cũ phải được xem xét lại**.

## 18. Những sai lầm thường gặp

- **“Có chữ ký quản lý nghĩa là tuân thủ pháp luật.”** Sai: phê duyệt nội bộ không làm biến mất nghĩa vụ bắt buộc.
- **“Control đã có trong backlog nên được tính là đã giảm rủi ro.”** Sai: tách mức hiện tại và mức mục tiêu; đánh giá bằng bằng chứng.
- **“Chỉ cần một risk score tổng cho cả DPIA.”** Sai: có thể che khuất một kịch bản rất nghiêm trọng, đặc biệt với dữ liệu trẻ em hoặc dữ liệu nhạy cảm.
- **“Rủi ro với doanh nghiệp thấp là rủi ro riêng tư thấp.”** Sai: cần xét tác động đến cá nhân.
- **“DPO phê duyệt thay mọi vai trò khác.”** Không mặc định đúng: trách nhiệm controller và vai trò tư vấn phải được xác định theo luật và cơ cấu tổ chức.
- **“Đã có hợp đồng xử lý dữ liệu thì đối tác không còn là rủi ro.”** Sai: vẫn cần kiểm chứng dữ liệu thực tế, quyền truy cập và hành vi kỹ thuật.
- **“Dữ liệu đã mã hóa hoặc giả danh thì không còn quyền riêng tư phải bảo vệ.”** Sai: khả năng giải mã, liên kết và truy cập hợp lệ vẫn cần đánh giá.
- **“Đã đồng ý thì chấp nhận được mọi hình thức theo dõi.”** Sai: mục đích, phạm vi, tính hợp lệ và các nghĩa vụ khác vẫn có hiệu lực.
- **“Bằng chứng từ môi trường thử nghiệm đủ cho mọi điều kiện vận hành.”** Sai: phải ghi giới hạn và kiểm tra cấu hình triển khai thực tế.
- **“Không cần ghi nhận ý kiến phản đối nếu cuối cùng vẫn phê duyệt.”** Sai: thiếu lịch sử ý kiến làm giảm trách nhiệm giải trình.
- **“DPIA đã làm một lần thì dùng mãi.”** Sai: thay đổi dữ liệu, mục đích, công nghệ hoặc bên nhận có thể làm rủi ro khác đi.
- **“Rủi ro còn lại ở mức cao chỉ cần ký ngoại lệ.”** Sai: phải xem biện pháp giảm thêm và nghĩa vụ chuyển cấp/tham vấn nếu áp dụng.

## 19. Bài tập thực hành

### Bài tập A — Rủi ro hiện tại hay mục tiêu?

Một dự án đang lưu địa chỉ khách hàng trong log truy cập. Nhóm phát triển hứa sẽ che các địa chỉ đó trong bản cập nhật kế tiếp; QA chưa kiểm chứng. Báo cáo DPIA ghi “rủi ro còn lại: thấp” vì “đã có kế hoạch masking”.

**Yêu cầu:** Chỉ ra lỗi phương pháp và viết lại kết luận.

**Gợi ý:** Hiện tại chưa chứng minh việc log đã che; rủi ro còn lại phải phản ánh cấu hình đang có. Có thể ghi “mục tiêu thấp sau khi biện pháp được triển khai và kiểm chứng”, cùng điều kiện trước phát hành và người chịu trách nhiệm.

### Bài tập B — Đủ chứng cứ để chấp nhận?

Nhóm hỗ trợ nói “không còn ai tải dữ liệu người khác” nhưng chưa thử API export, trong khi chức năng xem giao diện đã được phân quyền đúng.

**Yêu cầu:** Liệt kê bằng chứng cần bổ sung và trạng thái phê duyệt phù hợp.

**Gợi ý:** Kiểm thử API export theo tenant/bản ghi, rà soát tài khoản dịch vụ, audit và giới hạn trích xuất. Đánh giá mức bất định là chưa rõ; chưa phê duyệt luồng export nếu kiểm soát quan trọng chưa đạt.

### Bài tập C — Ai chịu trách nhiệm phê duyệt?

Chủ sản phẩm, nhóm an ninh và DPO có các nhận định khác nhau về tính cần thiết của lịch sử vị trí. Chủ sản phẩm muốn dùng một chữ ký duy nhất để đóng DPIA.

**Yêu cầu:** Thiết kế quy trình phản biện, quyền quyết định và lưu ý pháp lý.

**Gợi ý:** Ghi từng quan điểm và bằng chứng; xác định controller/người có thẩm quyền; tư vấn DPO và pháp chế; đánh giá nghĩa vụ bắt buộc, rủi ro còn lại và việc giảm thiểu; lưu quyết định theo phạm vi.

### Bài tập D — Khi nào cần mở lại?

Một DPIA đã phê duyệt analytics tổng hợp. Sau sáu tháng, dự án thêm SDK quảng cáo và chia sẻ ID ổn định xuyên dịch vụ cho một đối tác mới.

**Yêu cầu:** Vì sao quyết định cũ có thể không còn áp dụng? Cần cập nhật những gì?

**Gợi ý:** Mục đích, bên nhận, khả năng liên kết và thời hạn lưu có thể đã đổi. Cần lập lại data flow, đánh giá nguy cơ theo dõi cá nhân, nghĩa vụ thông báo/quyền dữ liệu, hiệu quả kiểm soát và phê duyệt theo phạm vi mới.

## 20. Checklist trước khi ký phê duyệt

- [ ] Đã xác định mục đích, cơ sở xử lý, phạm vi dữ liệu, nhóm chủ thể và bên nhận.
- [ ] Đã lập đầy đủ các kịch bản rủi ro đối với cá nhân, gồm trường hợp trẻ em hoặc dữ liệu nhạy cảm khi liên quan.
- [ ] Rủi ro ban đầu và rủi ro còn lại được đánh giá theo phương pháp nhất quán, có lý do.
- [ ] Đã tách **kiểm soát triển khai/đã kiểm chứng** khỏi kiểm soát mới lên kế hoạch.
- [ ] Có bằng chứng theo phiên bản, môi trường, thời điểm, người kiểm tra và giới hạn.
- [ ] Khoảng trống và độ bất định được ghi rõ; không tự diễn giải thiếu bằng chứng thành rủi ro thấp.
- [ ] Có chủ thể chịu trách nhiệm cho từng rủi ro, hành động, hạn chót và việc đánh giá lại.
- [ ] Đã rà soát nghĩa vụ pháp luật bắt buộc và yêu cầu tham vấn/chuyển cấp theo phạm vi áp dụng.
- [ ] Có ý kiến của Privacy/DPO, pháp chế, an ninh và các nhóm cần thiết; bất đồng không bị xóa.
- [ ] Quyết định ghi **mức rủi ro được chấp nhận, phạm vi, điều kiện, thời hạn và thẩm quyền**.
- [ ] Điều kiện phải hoàn thành trước khi vận hành được gắn với cổng kiểm chứng cụ thể.
- [ ] Không dùng phê duyệt nội bộ để hợp thức hóa hoạt động xử lý trái quy định hoặc ngoài mục đích.
- [ ] Đã xem xét thông báo minh bạch, quyền của chủ thể, chia sẻ, lưu giữ và xóa trong thực tế.
- [ ] Có kế hoạch giám sát hiệu lực kiểm soát, xử lý sự cố và mở lại đánh giá khi thay đổi.
- [ ] Hồ sơ DPIA/PIA và bằng chứng được bảo vệ, quản lý phiên bản và kiểm soát truy cập.
- [ ] Việc phê duyệt cuối cùng đúng vai trò, được ghi nhận ngày giờ, không bị hiểu là áp dụng vô hạn.

## 21. Ghi nhớ

**Rủi ro còn lại là rủi ro vẫn có thể ảnh hưởng đến cá nhân sau các biện pháp đã thực sự triển khai và được đánh giá.** DPIA/PIA chỉ hữu ích khi quyết định cuối cùng nối được kịch bản gây hại, bằng chứng kiểm soát, giới hạn pháp lý, thẩm quyền và kế hoạch theo dõi.

Một quyết định tốt ghi rõ **được làm gì, chưa được làm gì, vì sao, ai chịu trách nhiệm và khi nào phải đánh giá lại**. Nếu kiểm soát quan trọng chưa có bằng chứng hoặc rủi ro còn lại vượt mức được phép, cần sửa thiết kế, giảm phạm vi, tạm dừng hoặc chuyển cấp theo quy định. Đây là một phần thực hành của Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và bảo vệ quyền của chủ thể dữ liệu trong học phần SECURITY_DATA_PROTECTION_PRIVACY.

### Tài liệu tham khảo định hướng

- **Quy định (EU) 2016/679 (GDPR)** — Điều 5 (nguyên tắc xử lý), Điều 24–25 (trách nhiệm controller và bảo vệ dữ liệu theo thiết kế), Điều 35 (DPIA), Điều 36 (tham vấn trước), Điều 39 (nhiệm vụ DPO): https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **European Data Protection Board / WP29 — Guidelines on Data Protection Impact Assessment (WP248 rev.01):** nhận diện xử lý có khả năng gây rủi ro cao và cách tổ chức DPIA trong phạm vi GDPR: https://ec.europa.eu/newsroom/article29/items/611236
- **ICO — Data protection impact assessments:** tài liệu hướng dẫn thực hiện, tài liệu hóa và rà soát DPIA trong phạm vi luật liên quan: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/data-protection-impact-assessments/
- **NIST Privacy Framework:** phương pháp xác định, đánh giá và quản trị rủi ro quyền riêng tư: https://www.nist.gov/privacy-framework
- **ISO/IEC 29134 — Guidelines for privacy impact assessment:** hướng dẫn phương pháp PIA; cần đối chiếu phiên bản và điều kiện tiếp cận tài liệu của tổ chức tiêu chuẩn hóa.

Đây là bài học về phương pháp và trách nhiệm giải trình, không thay thế tư vấn pháp lý. Mọi nghĩa vụ tham vấn, phê duyệt, thông báo hoặc thời hạn cụ thể phải được kiểm tra theo văn bản có hiệu lực tại quốc gia, ngành và thời điểm triển khai.
