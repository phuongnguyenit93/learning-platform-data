# Privacy và security liên quan thế nào

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **privacy (quyền riêng tư, bảo vệ dữ liệu cá nhân)** với **security (an toàn, bảo mật thông tin)** và giải thích vì sao hai lĩnh vực liên quan chặt chẽ nhưng không đồng nhất.
- Nhận diện các tình huống hệ thống được bảo vệ kỹ thuật tốt nhưng vẫn xâm phạm quyền riêng tư, hoặc có chính sách riêng tư hợp lý nhưng kiểm soát an ninh yếu.
- Phân tích luồng dữ liệu từ thu thập đến xóa, xác định **ranh giới tin cậy**, mục đích sử dụng và những người có thể truy cập ở từng bước.
- Kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn với các nguyên tắc privacy by design, privacy by default và giảm thiểu dữ liệu.
- Đề xuất yêu cầu, kiểm soát và bằng chứng kiểm thử để đánh giá một thiết kế trước khi triển khai.

**Bối cảnh module:** *Secure Design Principles* hướng tới xác định ranh giới tin cậy, giảm bề mặt tấn công và kiểm tra quyết định kiến trúc trước khi phát hành. Trong phần **Privacy by design**, câu hỏi không dừng ở “Dữ liệu có được bảo vệ khỏi kẻ tấn công hay không?” mà còn là “Dữ liệu nào thực sự cần, được sử dụng cho mục đích gì, bởi ai, trong bao lâu và gây ảnh hưởng gì đến con người?”. Bài học trình bày cả hai góc nhìn trong một quy trình thiết kế hệ thống.

## 1. Hai khái niệm có vùng giao nhau nhưng mục tiêu khác nhau

### 1.1. Security bảo vệ tài sản, hệ thống và hoạt động

Security tập trung bảo vệ thông tin, dịch vụ và tài nguyên trước các tác nhân hoặc hành động trái phép. Một cách tiếp cận quen thuộc là bộ ba:

- **Confidentiality (tính bí mật):** không để bên không có quyền đọc dữ liệu.
- **Integrity (tính toàn vẹn):** không để dữ liệu hoặc quyết định bị sửa trái phép, sai lệch mà không được phát hiện.
- **Availability (tính sẵn sàng):** tài nguyên và dịch vụ vẫn khả dụng cho chủ thể hợp lệ khi cần.

Các mục tiêu bảo mật bổ sung thường bao gồm xác thực danh tính, kiểm soát truy cập, khả năng truy vết trách nhiệm và chống lạm dụng. Ví dụ, hệ thống hồ sơ y tế cần xác minh nhân viên trước khi cho xem hồ sơ, ghi nhận thay đổi và giữ dịch vụ hoạt động khi có sự cố.

Security thường hỏi:

- Ai hoặc cái gì đang cố truy cập?
- Hành động có được phép và được xác thực không?
- Dữ liệu có bị đọc, thay đổi hoặc phá hủy trái phép không?
- Hệ thống có chịu được lỗi, bị lạm dụng hay tấn công không?

### 1.2. Privacy quan tâm đến cách dữ liệu gắn với con người được xử lý

Privacy liên quan đến khả năng cá nhân được bảo vệ trước việc thu thập, sử dụng, chia sẻ, kết hợp, suy luận hoặc giữ dữ liệu về họ vượt quá phạm vi phù hợp. Privacy còn xét tính minh bạch, lựa chọn hoặc quyền của chủ thể dữ liệu, công bằng, kiểm soát mục đích và tác động đối với cuộc sống của họ.

Một tổ chức có thể **được phân quyền kỹ thuật hợp lệ** để đọc dữ liệu nhưng **vẫn sử dụng dữ liệu không phù hợp với mục đích đã công bố hoặc cơ sở xử lý áp dụng**. Vì thế, “đúng quyền truy cập” và “đúng cách sử dụng dữ liệu” là hai điều kiện phải đánh giá riêng.

Privacy thường hỏi:

- Có cần thu thập trường dữ liệu này để cung cấp chức năng không?
- Người liên quan biết dữ liệu được dùng vào việc gì và có cơ chế quyền phù hợp không?
- Dữ liệu có được tái sử dụng hoặc ghép với nguồn khác để suy luận nhạy cảm không?
- Ai có thể nhìn thấy, xuất, phân tích hoặc chia sẻ dữ liệu; mục đích và thời hạn là gì?
- Hệ thống có giúp thực hiện yêu cầu truy cập, chỉnh sửa, hạn chế hoặc xóa khi pháp luật và chính sách yêu cầu không?

**Privacy không chỉ là giữ bí mật.** Một dữ kiện công khai vẫn có thể dẫn đến tác động về quyền riêng tư nếu bị tổng hợp, lập hồ sơ, theo dõi hoặc sử dụng ngoài bối cảnh phù hợp. Ngược lại, không phải mọi tài sản an ninh đều là dữ liệu cá nhân: chẳng hạn khóa triển khai, tính toàn vẹn phần mềm và khả năng chống DDoS vẫn là vấn đề security dù không trực tiếp mô tả một cá nhân.

### 1.3. So sánh theo góc nhìn thiết kế

| Câu hỏi | Security | Privacy |
| --- | --- | --- |
| Đối tượng cần bảo vệ | Dữ liệu, hệ thống, dịch vụ, tài sản và quy trình | Con người và quyền/lợi ích liên quan đến xử lý dữ liệu về họ |
| Rủi ro điển hình | Truy cập trái phép, sửa dữ liệu, đánh cắp khóa, gián đoạn | Thu thập quá mức, giám sát ngoài mục đích, lưu giữ quá lâu, suy luận hoặc chia sẻ không phù hợp |
| Ai có thể gây hại? | Kẻ tấn công bên ngoài, tài khoản bị chiếm, người nội bộ vượt quyền | Cả kẻ tấn công lẫn tổ chức/người dùng dữ liệu đúng quyền nhưng sai mục đích |
| Câu hỏi kiểm soát | “Chủ thể này có quyền thực hiện thao tác?” | “Có cần và có được phép xử lý dữ liệu này cho mục đích này, trong hoàn cảnh này?” |
| Biện pháp tiêu biểu | Xác thực, phân quyền, mã hóa, kiểm tra toàn vẹn, phục hồi | Giảm thiểu, giới hạn mục đích, minh bạch, kiểm soát vòng đời, hạn lưu và quyền của chủ thể |
| Bằng chứng phù hợp | Kết quả kiểm thử authz, cấu hình bảo vệ, log sự cố, thử nghiệm phục hồi | Data inventory, mô tả mục đích, data flow, quyết định retention, kiểm thử quyền và đánh giá tác động |

Hai lĩnh vực đều quan tâm kiểm soát truy cập, dữ liệu an toàn và khả năng giải trình. Tuy nhiên, một kiểm soát chung không làm mất đi yêu cầu đánh giá theo hai mục tiêu.

## 2. Security là điều kiện quan trọng, nhưng không đủ cho privacy

Hãy xét ba tình huống:

**Tình huống A — Hệ thống rất an toàn nhưng thu thập quá nhiều.** Ứng dụng học tập dùng TLS, mã hóa dữ liệu lưu trữ, MFA và RBAC; tuy nhiên SDK analytics ghi vị trí chính xác liên tục, nội dung bài người học đã đọc và hành vi chi tiết, giữ vô thời hạn để “có thể phân tích sau này”. Không nhất thiết có xâm nhập security, nhưng thiết kế đã tạo nguy cơ quyền riêng tư từ thu thập và giữ dữ liệu vượt nhu cầu.

**Tình huống B — Chính sách riêng tư tốt nhưng security yếu.** Một dịch vụ chỉ xin tên và email cần thiết, công bố mục đích rõ ràng, có lịch xóa sau thời hạn; nhưng bảng dữ liệu được truy cập qua một API thiếu kiểm tra quyền theo tenant. Kẻ khác có thể đọc email của người dùng. Mục đích xử lý hợp lý không cứu được một thiết kế bảo mật thiếu kiểm soát.

**Tình huống C — Người dùng nội bộ có quyền nhưng mục đích sai.** Nhân viên hỗ trợ có quyền đọc một phần thông tin tài khoản để xử lý yêu cầu. Nếu họ xuất toàn bộ lịch sử hành vi để dùng cho chiến dịch tiếp thị chưa được cho phép, việc truy cập có thể không vượt quyền kỹ thuật hiện có, nhưng việc **sử dụng dữ liệu** đã vượt mục đích hợp lệ.

Từ đó rút ra ba mối quan hệ:

1. **Security hỗ trợ privacy:** ngăn người không có quyền đọc hoặc sửa dữ liệu cá nhân.
2. **Privacy đặt yêu cầu cho security:** ai cần quyền, loại dữ liệu nào được ghi log, nơi nào cần phân tách, thời gian lưu và cách xóa đều được quyết định một phần bởi mục tiêu privacy.
3. **Privacy cần kiểm soát ngoài security:** thiết kế trải nghiệm đồng ý khi phù hợp, giới hạn mục đích, cơ chế thực hiện quyền, hạn lưu và xem xét tác động không thể chỉ thay bằng mã hóa hay firewall.

### 2.1. Phân biệt “được phép truy cập” và “được phép sử dụng”

Ví dụ hệ thống hỗ trợ khách hàng:

- Nhân viên hỗ trợ được xem email để trả lời yêu cầu đang mở.
- Hệ thống kiểm tra nhân viên thuộc nhóm hỗ trợ và đang được phân công ticket.
- Một truy vấn của nhân viên lấy email đó để hoàn thành ticket có thể phù hợp.
- Việc sử dụng cùng email để ghép dữ liệu quảng cáo hoặc xuất danh sách bên ngoài cần được đánh giá như một **mục đích xử lý mới**.

Security có thể cho biết truy vấn là `allow`, nhưng privacy cần thêm bối cảnh **purpose, necessity, data category, retention, sharing**. Chính sách này phải được cụ thể hóa trong sản phẩm, quyền sử dụng dữ liệu, vận hành và thỏa thuận tổ chức. Một trường `purpose=research` do client tự gửi không đủ để chứng minh mục đích hợp lệ.

## 3. Các nguyên tắc privacy by design gắn với thiết kế an toàn

**Privacy by design** là đưa yêu cầu quyền riêng tư vào các quyết định kiến trúc, phát triển và vận hành từ đầu, thay vì xử lý chỉ khi phát hiện rò rỉ hoặc có yêu cầu xóa. **Privacy by default** hướng các cấu hình mặc định về mức xử lý dữ liệu cần thiết cho chức năng.

| Nguyên tắc | Câu hỏi thiết kế | Kết nối với Secure Design Principles |
| --- | --- | --- |
| Giảm thiểu dữ liệu (*data minimization*) | Chức năng có cần dữ liệu cụ thể đến mức này không? | Giảm bề mặt tấn công và quy mô thiệt hại nếu sự cố |
| Giới hạn mục đích (*purpose limitation*) | Dữ liệu có đang được dùng đúng mục đích đã xác định? | Kiểm soát quyền theo thao tác, mục đích và bối cảnh |
| Bảo mật và toàn vẹn | Ai được đọc hoặc thay đổi dữ liệu? | Đặc quyền tối thiểu, phân quyền, mã hóa, phòng vệ chiều sâu |
| Giới hạn thời gian lưu | Khi nào hết lý do giữ dữ liệu? | Giảm dữ liệu tồn đọng và hậu quả bị đánh cắp |
| Minh bạch và quyền của cá nhân | Người liên quan biết gì và có thể yêu cầu gì? | API/luồng xử lý có thể kiểm chứng, tính giải trình |
| Mặc định riêng tư | Mặc định bật thu thập/tiết lộ những trường nào? | Mặc định an toàn, deny by default ở các đường xử lý dữ liệu |
| Giải trình và kiểm chứng | Tổ chức chứng minh việc xử lý bằng bằng chứng nào? | Audit, threat modeling, kiểm thử tự động và review kiến trúc |

Một nguyên tắc có thể được hiện thực bằng nhiều cách. **Mã hóa** là kiểm soát rất quan trọng, nhưng không biến việc thu thập quá nhiều thành phù hợp. **Ẩn một trường khỏi giao diện** cũng không xóa nó khỏi database, log, analytics hay bản sao lưu.

### 3.1. “Chỉ thu thập thứ cần” không có nghĩa “không ghi gì”

Một hệ thống vẫn cần ghi sự kiện bảo mật để phát hiện xâm nhập, xử lý gian lận hoặc kiểm toán hợp lệ. Cần xác định rõ dữ liệu tối thiểu hỗ trợ mục đích này. Ví dụ, đếm số lần xác thực thất bại và ghi ID phiên đã được kiểm soát có thể hữu ích hơn việc ghi toàn bộ header `Authorization`, password nhập sai hoặc nội dung request.

Khi security và privacy có yêu cầu căng thẳng, thiết kế phải ghi nhận mục đích, điều kiện truy cập, hạn lưu, cách giảm định danh và biện pháp bảo vệ. Không mặc định giữ mọi log “để phòng khi cần”.

## 4. Xác định dữ liệu cá nhân và ranh giới tin cậy

### 4.1. Dữ liệu có thể nhận diện trực tiếp hoặc gián tiếp

Dữ liệu cá nhân không chỉ là họ tên, số điện thoại hay email. Tùy bối cảnh, các giá trị như tài khoản nội bộ, cookie ID, địa chỉ IP, mã thiết bị, lịch sử vị trí, hồ sơ hành vi hoặc sự kết hợp của chúng có thể giúp nhận diện một cá nhân.

| Dạng dữ liệu | Ví dụ | Lưu ý thiết kế |
| --- | --- | --- |
| Nhận diện trực tiếp | Họ tên, email, số định danh | Thu thập theo nhu cầu; giới hạn quyền đọc và thời gian lưu |
| Định danh gián tiếp | Device ID, IP, user ID nội bộ, session linkage | Xem xét khả năng liên kết, kết hợp và tái nhận diện |
| Dữ liệu nhạy cảm theo bối cảnh | Sức khỏe, tài chính, vị trí chi tiết, nội dung trao đổi | Cần mức kiểm soát tương xứng, có thể có yêu cầu pháp lý riêng |
| Dữ liệu suy luận | Dự đoán sở thích, phân loại rủi ro, khả năng nghỉ việc | Vẫn có thể ảnh hưởng quyền riêng tư dù không phải trường do người dùng nhập |
| Dữ liệu gắn bối cảnh | Bản ghi tham gia khóa học, hoạt động sử dụng hệ thống | Xem ai có thể suy ra thói quen, năng lực hoặc tình trạng của cá nhân |

**Pseudonymization (giả danh hóa)** thay định danh trực tiếp bằng mã hoặc token. Nó giúp giảm rủi ro nếu khóa liên kết được bảo vệ và quyền tách biệt, nhưng dữ liệu vẫn có thể liên quan đến cá nhân khi có thể liên kết lại. **Anonymization (ẩn danh hóa)** đòi hỏi đánh giá khả năng tái nhận diện trong bối cảnh dữ liệu và kỹ thuật hiện tại; chỉ xóa cột email hoặc băm địa chỉ email không tự động tạo dữ liệu ẩn danh.

Không dựa vào tên trường để phán đoán. Dữ liệu “event id” có thể vô hại đứng riêng nhưng nhạy cảm khi join với bảng định danh; một chuỗi tìm kiếm có thể vô tình chứa thông tin sức khỏe hoặc tài chính.

### 4.2. Sơ đồ luồng dữ liệu

Ví dụ hệ thống học tập:

```mermaid
flowchart LR
    L["Người học / thiết bị"] -->|Đăng nhập, tiến độ| G["Gateway"]
    G --> A["Learning API"]
    A --> D[("Kho dữ liệu học tập")]
    A --> Q["Hàng đợi sự kiện"]
    Q --> N["Analytics pipeline"]
    N --> R[("Báo cáo tổng hợp")]
    A --> O["Security telemetry"]
    O --> S[("Log có kiểm soát")]
    A --> P["Nhà cung cấp gửi email"]
```

Trên sơ đồ cần đánh dấu tối thiểu các ranh giới:

1. **Thiết bị → gateway:** dữ liệu do client gửi không phải nguồn tin cậy để xác nhận danh tính, vai trò hay lựa chọn riêng tư nếu chưa được xác thực đúng cách.
2. **Gateway/API → kho dữ liệu:** API cần kiểm soát trường được ghi, quyền truy cập của service account và phân tách tenant.
3. **Nghiệp vụ → analytics:** dữ liệu được dùng vào mục đích mới hoặc tạo hồ sơ có thể đòi hỏi đánh giá riêng; không tự động sao chép toàn bộ event nghiệp vụ.
4. **Hệ thống → nhà cung cấp:** dữ liệu rời miền kiểm soát trực tiếp; cần làm rõ mục đích, tập dữ liệu, cơ chế bảo vệ và yêu cầu đối với bên nhận.
5. **Ứng dụng → telemetry:** log và trace là một bản sao dữ liệu tiềm năng với phạm vi truy cập và thời gian lưu riêng.

**Đường dữ liệu quan sát không nằm ngoài đánh giá privacy.** Một ứng dụng đã xóa email trong database nhưng vẫn ghi email vào trace, error tracking, dashboard và bản sao lưu thì chưa thực sự kiểm soát vòng đời dữ liệu ấy.

## 5. Threat modeling: ghép góc nhìn security và privacy

Security threat model thường hỏi kẻ tấn công có thể giả mạo, làm sai lệch, đọc trái phép hoặc làm gián đoạn cái gì. Privacy threat model mở rộng sang khả năng **liên kết các hành vi, xác định danh tính, quan sát trái mong đợi, suy luận nhạy cảm, sử dụng sai mục đích hoặc thiếu khả năng can thiệp/giải trình**.

Một sơ đồ data flow dùng cho cả hai phân tích, nhưng mỗi phân tích ghi nhận các tác nhân, tác động và bằng chứng khác nhau.

| Dòng dữ liệu hoặc chức năng | Mối đe dọa security | Mối đe dọa privacy | Quyết định thiết kế |
| --- | --- | --- | --- |
| API đọc điểm học tập | Truy cập chéo tenant | Người ngoài biết kết quả, thói quen học | Check quyền ở service và truy vấn; chỉ trả trường được cấp quyền |
| Sự kiện analytics | Kẻ khác sửa hoặc đọc event | Theo dõi hành vi quá chi tiết, giữ quá lâu | Thu trường tối thiểu, tách định danh, chính sách mục đích và retention |
| Trang quản trị | Chiếm tài khoản admin | Nhân viên hợp lệ xem dữ liệu ngoài nhiệm vụ | MFA, RBAC/ABAC, truy cập theo nhiệm vụ, audit và review |
| Tích hợp email | Lộ API key, giả mạo webhook | Chia sẻ danh sách người dùng quá mức | Secret manager, kiểm tra webhook, tối thiểu hóa payload và thỏa thuận |
| Bản sao lưu | Đánh cắp hoặc sửa backup | Dữ liệu tồn tại vượt thời hạn | Mã hóa, giới hạn quyền, lịch xóa, phục hồi và quy trình xử lý yêu cầu |
| Dashboard phân tích | Query API bị khai thác | Nhóm rất nhỏ bị tái nhận diện qua báo cáo | Cô lập quyền, ngưỡng tổng hợp và kiểm thử truy vấn phân rã |

### 5.1. Ba câu hỏi theo từng ranh giới

**Ai là chủ thể?** Không chỉ “user” và “admin”: còn có nhân viên hỗ trợ, tác vụ batch, ETL, service account, bên thứ ba, hệ thống giám sát và khách hàng khác tenant.

**Quyền và mục đích đến từ đâu?** Vai trò phải dựa trên danh tính đã được xác minh. Mục đích xử lý và cấu hình quyền riêng tư phải được đánh giá bằng policy mà server có thẩm quyền, không tin nguyên văn header `x-purpose` hoặc `baggage: consent=true` từ client.

**Dữ liệu có chuyển sang ngữ cảnh khác không?** Chuyển từ phục vụ bài học sang tạo hồ sơ thương mại, từ hỗ trợ vận hành sang báo cáo công khai, hoặc từ dữ liệu theo người dùng sang bảng được chia sẻ cho đối tác đều có thể phát sinh rủi ro mới ngay cả khi không có tấn công.

### 5.2. Đánh giá rủi ro theo tác động đến người bị ảnh hưởng

Ví dụ một lần lộ email và một lần lộ lịch sử học tập chi tiết đều có thể là sự cố bảo mật, nhưng tác động privacy khác nhau. Xem xét:

- Khả năng nhận diện hoặc liên kết cá nhân.
- Mức nhạy cảm và bối cảnh của dữ liệu.
- Quy mô, thời gian và nhóm người bị ảnh hưởng.
- Khả năng suy luận, phân biệt đối xử, quấy rối, giám sát hoặc mất quyền kiểm soát.
- Biện pháp giảm thiểu đã có và khả năng khắc phục sau sự cố.

Đánh giá này cần kết hợp kiến trúc, người phụ trách dữ liệu và yêu cầu pháp lý/chính sách áp dụng; không chỉ dựa vào thang điểm kỹ thuật của lỗ hổng.

## 6. Tích hợp yêu cầu privacy trong vòng đời dữ liệu

### 6.1. Thu thập: giới hạn ngay tại nguồn

Hãy bắt đầu từ mục đích và câu hỏi “Để chức năng này hoạt động, đâu là trường tối thiểu?”. Ví dụ hệ thống cấp chứng chỉ có thể cần tên hiển thị trên chứng chỉ và kết quả hoàn thành, nhưng không mặc nhiên cần vị trí GPS chính xác hay toàn bộ lịch sử duyệt web.

Một bảng inventory đơn giản:

| Trường dữ liệu | Mục đích chính | Nguồn | Người dùng/tiến trình được truy cập | Hạn lưu dự kiến |
| --- | --- | --- | --- | --- |
| `learner_id` | Gắn tiến độ với tài khoản | Identity service đã xác minh | Learning API, dịch vụ hỗ trợ theo quyền | Theo vòng đời tài khoản và nghĩa vụ liên quan |
| `lesson_completion` | Hiển thị tiến độ/chứng chỉ | Learning service | Người học, quản trị được ủy quyền | Theo nhu cầu chứng nhận được xác định |
| `device_location_precise` | Không cần cho chức năng cơ bản | Client | Không thu theo mặc định | Không áp dụng nếu không thu |
| `security_event_id` | Điều tra sự cố | Security pipeline | Nhóm vận hành có thẩm quyền | Theo chính sách giám sát bảo mật đã phê duyệt |

Đây là **mẫu ra quyết định**, không phải thời hạn pháp lý chung. Hạn lưu thực tế phụ thuộc mục đích, quyền của cá nhân, nghĩa vụ lưu trữ và chính sách áp dụng.

### 6.2. Xử lý: chỉ đúng người và đúng mục đích

Giả sử Learning API trả về đối tượng đầy đủ:

```json
{
  "learner_id": "u_042",
  "display_name": "Người học A",
  "course_progress": 0.8,
  "contact_email": "example@invalid.test",
  "billing_reference": "bill_opaque_7",
  "support_notes": "Internal-only example",
  "last_seen_location": "not-collected"
}
```

Một dashboard tiến độ thông thường chỉ cần `display_name` và `course_progress`. Nếu trả toàn bộ object rồi để frontend “ẩn” các trường còn lại, dữ liệu vẫn đã đi qua mạng và nằm trong bộ nhớ client. **Minimization cần diễn ra tại API và data layer**, dựa trên quyền và mục đích đã xác thực.

### 6.3. Lưu trữ: quyền tối thiểu và phân tách dữ liệu

- Xác định rõ chủ dữ liệu, data classification và hệ thống lưu trữ có thẩm quyền.
- Tách danh tính có thể nhận diện khỏi dữ liệu phân tích khi nghiệp vụ cho phép; quản lý khóa ánh xạ như tài sản nhạy cảm.
- Mã hóa khi truyền và khi lưu, quản lý khóa phù hợp và phân quyền truy cập dữ liệu thật.
- Tách production khỏi test; tạo dữ liệu thử tổng hợp hoặc đã xử lý phù hợp, không dùng bản sao dữ liệu thật rộng rãi chỉ vì thuận tiện.
- Áp dụng phân quyền đến cấp bản ghi/trường khi cần, có giới hạn theo tenant, nhiệm vụ và loại dữ liệu.
- Tránh phân quyền “mọi admin đều xem mọi dữ liệu” khi nghiệp vụ không đòi hỏi.

### 6.4. Chia sẻ và xuất dữ liệu: ranh giới mới

Mỗi lần xuất dữ liệu sang email provider, data warehouse, dashboard đối tác hoặc mô hình phân tích là một luồng cần thiết kế riêng. Kiểm tra:

1. Mục đích và cơ sở xử lý/chia sẻ có phù hợp không?
2. Cần gửi những trường nào và ở mức chi tiết nào?
3. Có thể dùng dữ liệu tổng hợp hoặc giả danh hóa thay cho định danh trực tiếp không?
4. Đối tác được phép giữ dữ liệu bao lâu, chia sẻ tiếp hay dùng cho mục đích riêng không?
5. Có cơ chế bảo mật, kiểm soát quyền, ghi nhận, xử lý sự cố và yêu cầu xóa/chỉnh sửa tương ứng không?

Nếu dùng dữ liệu đào tạo mô hình hoặc profiling, cần đánh giá riêng khả năng ghi nhớ, suy luận và tái nhận diện; quyền truy cập dữ liệu cho kỹ thuật viên không tự động cho phép mọi mục đích xử lý.

### 6.5. Hạn lưu và xóa: phải tính cả bản sao

Một lệnh `DELETE FROM users WHERE id = ...` không nhất thiết hoàn tất vòng đời dữ liệu. Dữ liệu có thể xuất hiện ở cache, file export, search index, object storage, log, queue, phân tích, backup và đối tác.

```mermaid
flowchart TD
    D["Yêu cầu xóa hoặc hết hạn lưu"] --> V["Xác minh và kiểm tra điều kiện"]
    V --> P["Xác định dữ liệu và bản sao liên quan"]
    P --> A["Xóa / ẩn / hạn chế xử lý theo chính sách"]
    A --> E["Phát hành tác vụ cho cache, index, analytics, đối tác"]
    E --> C["Theo dõi kết quả và retry lỗi"]
    C --> F["Lưu bằng chứng xử lý tối thiểu"]
```

Quy trình cần phân biệt: xóa ngay trong hệ thống hoạt động, hạn chế xử lý khi có nghĩa vụ lưu dữ liệu, và xóa theo chu kỳ vòng đời backup. Không hứa “đã xóa mọi nơi tức thì” nếu bản sao lưu hoặc đối tác còn giữ theo quy trình hợp lệ. Thiết kế phải mô tả rõ giới hạn và cơ chế kiểm chứng.

## 7. Kết hợp các nguyên tắc thiết kế an toàn với privacy

### 7.1. Đặc quyền tối thiểu

Đặc quyền tối thiểu nên áp dụng cho **cả truy cập và phạm vi dữ liệu**. Không đủ nếu service account chỉ đọc nhưng lại có thể đọc mọi bảng và mọi tenant.

Một truy vấn truy xuất tiến độ học tập nên giới hạn theo định danh đã xác thực:

```sql
-- Minh họa; @verified_learner_id phải do phía server xác minh.
SELECT course_id, completion_percent
FROM course_progress
WHERE learner_id = @verified_learner_id;
```

Để hỗ trợ vai trò quản trị tổ chức, thêm giới hạn theo tenant và chính sách quyền trên từng tài nguyên. **Không** dùng learner ID hoặc tenant ID do client tự khai như căn cứ cấp quyền.

### 7.2. Mặc định an toàn và privacy by default

- Tính năng phân tích hành vi tùy chọn chỉ nên bật theo trạng thái quyền riêng tư phù hợp với chính sách và cơ sở xử lý.
- Không công khai hồ sơ hoặc tiến độ học tập theo mặc định nếu chức năng không đòi hỏi.
- Không tự kích hoạt chia sẻ dữ liệu cho mọi đối tác chỉ vì người dùng đã đăng nhập.
- Khi không xác minh được quyền đọc dữ liệu nhạy cảm, từ chối; khi chưa xác định đủ cơ sở cho việc thu thập tùy chọn, không thu.
- Khi nhận giá trị thiết lập privacy mới, kiểm tra tính hợp lệ và nguồn gốc, ghi nhận thay đổi ở mức cần thiết.

**Mặc định an toàn** không có nghĩa mặc định từ chối mọi xử lý: hệ thống vẫn phải xử lý các dữ liệu thiết yếu để vận hành. Điều quan trọng là phạm vi xử lý được xác định rõ và phù hợp với từng mục đích.

### 7.3. Phòng vệ chiều sâu

Một chính sách `Không gửi email cho analytics` phải có nhiều lớp:

1. **Ứng dụng:** không phát sinh trường email trong analytics event.
2. **Gateway/collector:** áp dụng schema allowlist, chặn trường lạ hoặc nhạy cảm.
3. **Storage:** giới hạn người xem, ngăn join định danh vượt quyền, hạn lưu.
4. **Dashboard/export:** lọc dữ liệu ở server, không cho phép vượt phạm vi truy vấn.
5. **Kiểm thử và giám sát:** phát hiện schema drift, token/email xuất hiện bất thường, export lớn hoặc quyền mới được cấp.

Nếu chỉ ẩn email trên dashboard mà pipeline vẫn giữ trường đó, nguy cơ rò rỉ vẫn còn ở các tầng trước.

### 7.4. Giảm bề mặt tấn công bằng giảm bề mặt dữ liệu

Ít dữ liệu hơn đồng nghĩa với ít điểm cần bảo vệ hơn. Một trường vị trí không được thu thì không thể vô tình xuất hiện trong database, log, cache, backup hoặc báo cáo của hệ thống đó. Hạn lưu hợp lý cũng giảm lượng dữ liệu tồn tại tại thời điểm bị xâm nhập.

Tuy nhiên, “xóa dữ liệu” phải được thiết kế cùng khả năng phát hiện gian lận, điều tra, nghĩa vụ lưu trữ và phục hồi. Chính sách có thể yêu cầu loại bỏ định danh, tổng hợp hoặc hạn chế truy cập thay vì xóa đồng loạt tất cả bản ghi ngay lập tức.

### 7.5. Xử lý lỗi theo hướng bảo vệ hệ thống

Nếu service xử lý cấu hình privacy không khả dụng, không được âm thầm bật chức năng chia sẻ dữ liệu tùy chọn. Nếu policy engine mất kết nối, không chuyển kết quả từ chối thành cho phép. Nếu tác vụ xóa ở bên thứ ba thất bại, phải lưu trạng thái lỗi, retry có kiểm soát và báo cho người chịu trách nhiệm; không đánh dấu hoàn tất khi chưa có bằng chứng.

Lỗi kỹ thuật trả về cho người dùng cũng phải tránh lộ thông tin: `Không thể hoàn tất yêu cầu lúc này` kèm mã tham chiếu an toàn thường phù hợp hơn việc in raw SQL, tên bảng, tenant khác hoặc token. Lỗi và chi tiết điều tra cần được đưa vào kênh nội bộ có phân quyền, với dữ liệu tối thiểu.

## 8. Thiết kế API theo quyền truy cập và mục đích sử dụng

### 8.1. Chỉ kiểm tra RBAC là chưa đủ

Ví dụ một endpoint xuất dữ liệu người học dùng cho báo cáo nội bộ. Việc actor có role `analytics_user` chưa giải đáp được:

- Actor có được phép xử lý dữ liệu của **tenant này** không?
- Mục đích báo cáo có cần định danh cá nhân không?
- Có cần xuất dữ liệu thô hay chỉ số liệu tổng hợp?
- Dữ liệu có nằm trong phạm vi thông báo hoặc cơ sở xử lý đã xác định không?
- Report có được tải xuống, chia sẻ và giữ bao lâu?

Đây là các quyết định cần đưa vào chính sách theo bối cảnh, quyền và loại dữ liệu, không để tùy hứng ở frontend.

### 8.2. Pseudocode: chọn trường trước khi trả dữ liệu

Ví dụ sau minh họa một service sử dụng policy đáng tin cậy. Tên hàm là giả lập để mô tả kiến trúc, không phụ thuộc một framework:

```typescript
type VerifiedContext = {
  principalId: string;
  tenantId: string;
  roles: string[];
};

type RequestPurpose = "LEARNING_PROGRESS" | "AUTHORIZED_SUPPORT";

async function getLearnerSummary(
  context: VerifiedContext,
  learnerId: string,
  requestedPurpose: RequestPurpose
) {
  // Kiểm tra cả tenant, tài nguyên và quyền theo mục đích.
  // requestedPurpose là nhãn yêu cầu: server phải đánh giá
  // xem actor có được phép dùng mục đích này, không tự tin nó.
  const decision = await policy.evaluate({
    principal: context.principalId,
    tenant: context.tenantId,
    resource: learnerId,
    action: "read_learner_summary",
    purpose: requestedPurpose
  });

  if (!decision.allowed) {
    // Không tiết lộ learnerId có tồn tại ở tenant khác hay không.
    throw new PublicNotFoundError();
  }

  // Truy vấn đặt điều kiện tenant; chọn cột cần cho nghiệp vụ.
  const row = await db.findLearnerWithinTenant({
    tenantId: context.tenantId,
    learnerId
  });
  if (!row) throw new PublicNotFoundError();

  const result = {
    displayName: row.displayName,
    completionPercent: row.completionPercent
  };

  if (decision.allowedFields.includes("contact_email")) {
    // Chỉ thêm khi policy đã xác nhận nhu cầu và quyền cụ thể.
    return { ...result, contactEmail: row.contactEmail };
  }

  return result;
}
```

Các điểm cần lưu ý:

- `VerifiedContext` phải được tạo bởi bước xác thực/ủy quyền ở phía server; không lấy role và tenant trực tiếp từ request header không tin cậy.
- `requestedPurpose` không phải bằng chứng đủ cho quyền sử dụng dữ liệu; policy phải đánh giá mục đích được phép từ actor, thao tác, dữ liệu, nhiệm vụ và ràng buộc liên quan.
- `allowedFields` là tập trường đã được duyệt. Không serialize toàn bộ object rồi tin client sẽ tự ẩn.
- Cần xử lý việc policy thay đổi, quyền bị thu hồi và cache chứa dữ liệu từ phạm vi trước đó; cache key nên phản ánh tenant và quyền cần thiết, kèm cơ chế hết hạn/phá cache phù hợp.
- Các trường để lại trong log phải được giới hạn riêng; endpoint an toàn không tự động làm telemetry an toàn.

### 8.3. Log bảo mật với hạn chế thông tin cá nhân

Đây là ví dụ event theo schema có kiểm soát:

```json
{
  "event_type": "learner_summary.access",
  "event_time": "2026-12-03T08:45:00Z",
  "request_id": "req_opaque_72",
  "actor_ref": "staff_opaque_5",
  "tenant_ref": "tenant_opaque_9",
  "purpose_code": "AUTHORIZED_SUPPORT",
  "decision": "allow",
  "data_category": "learning_progress",
  "policy_version": "v7"
}
```

Không cần ghi tên thật, email, nội dung trả về hoặc access token để chứng minh có truy cập. Tùy yêu cầu điều tra, có thể cần ID tài nguyên có thể đối chiếu trong kho hạn chế quyền, hoặc một tham chiếu đã giảm định danh. Đưa các trường có cardinality cao vào metric labels bừa bãi cũng làm tăng chi phí và phạm vi dữ liệu cá nhân.

## 9. Một số hiểu lầm thường gặp

| Nhận định | Vì sao chưa chính xác | Cách hiểu đúng |
| --- | --- | --- |
| “Có TLS và mã hóa database là đã bảo vệ privacy.” | Bên có quyền vẫn có thể thu thập, kết hợp hoặc chia sẻ quá mức. | Mã hóa bảo vệ dữ liệu; còn cần kiểm soát mục đích và vòng đời. |
| “Dữ liệu không có tên thì chắc chắn ẩn danh.” | ID, hành vi và nguồn khác có thể liên kết để tái nhận diện. | Đánh giá khả năng nhận diện trong ngữ cảnh và có biện pháp chống liên kết. |
| “Người dùng đã đồng ý thì xử lý thế nào cũng được.” | Sự đồng ý, nếu là cơ sở áp dụng, có phạm vi và điều kiện; còn có nguyên tắc khác cần đáp ứng. | Xác định cơ sở xử lý phù hợp, minh bạch về mục đích, phạm vi, quyền và giới hạn. |
| “Quản trị viên có quyền đọc nên xem dữ liệu không thành vấn đề.” | Quyền kỹ thuật rộng không đồng nghĩa có mục đích nghiệp vụ hợp lệ cho mọi lần truy cập. | Cấp quyền theo nhiệm vụ, tenant, trường và mục đích; audit sử dụng. |
| “Chỉ cần xóa bản ghi chính là đã xóa dữ liệu.” | Cache, log, index, export, backup và đối tác có thể còn bản sao. | Quản lý vòng đời toàn bộ dữ liệu, có bằng chứng thực hiện và ngoại lệ hợp lệ. |
| “Thêm mọi trường vào log để chống tấn công.” | Log trở thành kho dữ liệu nhạy cảm mới, dễ bị lạm dụng. | Thu đủ dữ liệu cho mục đích bảo mật, lọc bí mật và kiểm soát quyền/retention. |
| “Đã bảo vệ tốt thì không cần privacy review.” | Rủi ro riêng tư có thể đến từ quy trình hoàn toàn được phép về kỹ thuật. | Thực hiện cả security review và privacy review trên cùng data flow. |

### 9.1. Đồng ý không phải cơ sở duy nhất trong mọi trường hợp

Tùy pháp luật và bối cảnh, việc xử lý có thể dựa trên các cơ sở khác nhau, chẳng hạn thực hiện hợp đồng hoặc nghĩa vụ pháp lý. Không nên áp dụng quy tắc máy móc “mọi xử lý đều phải có ô đồng ý”. Ngược lại, một checkbox chung không thay thế việc xác định mục đích, điều kiện áp dụng và quyền của cá nhân.

Những nghĩa vụ cụ thể phụ thuộc hệ thống, đối tượng dữ liệu, nơi hoạt động và khuôn khổ pháp lý liên quan. Trong thiết kế kỹ thuật, hãy thể hiện các yêu cầu đã được tổ chức xác định thành chính sách và test có thể kiểm chứng.

## 10. Đánh giá privacy và security trong một vòng review kiến trúc

Một phiên review có thể dùng chung sơ đồ hệ thống, nhưng chia câu hỏi theo nhóm bằng chứng.

### 10.1. Mô tả hệ thống và inventory

Cần có tối thiểu:

1. **Luồng dữ liệu:** nguồn, loại dữ liệu, các service nhận, vendor, kho lưu, cache và đường export.
2. **Mục đích:** mỗi dữ liệu được thu, xử lý hoặc chia sẻ cho chức năng nào.
3. **Chủ thể và quyền:** người dùng, nhân viên, service account, hệ thống hỗ trợ, tenant.
4. **Vòng đời:** nơi phát sinh, thời gian lưu, điều kiện xóa, dữ liệu dẫn xuất và bản sao.
5. **Ranh giới tin cậy:** nơi dữ liệu được chuyển giữa các vai trò, tenant, nhóm vận hành hoặc tổ chức.

Không cần một tài liệu quá dài để bắt đầu, nhưng mỗi quyết định quan trọng phải có chủ sở hữu và cách kiểm chứng.

### 10.2. Security review

Xác nhận xác thực và phân quyền tại điểm thực thi; tài nguyên của tenant A không bị đọc từ tenant B; storage và transport có biện pháp bảo vệ phù hợp; secret được quản lý an toàn; audit chống sửa/xóa trái phép; hệ thống vẫn mặc định an toàn khi policy hoặc dependency lỗi.

### 10.3. Privacy review

Xác nhận từng trường có mục đích rõ, phạm vi người nhận được xác định, các mặc định phù hợp, cơ chế retention hoạt động, quyền và yêu cầu của chủ thể dữ liệu được hỗ trợ khi áp dụng, analytics và telemetry không thu dữ liệu không cần, chia sẻ cho vendor được kiểm soát, và nguy cơ suy luận/tái nhận diện đã được xem xét.

Một hoạt động đánh giá tác động quyền riêng tư có thể cần thiết tùy loại xử lý và yêu cầu áp dụng. Mục tiêu là phát hiện sớm nguy cơ với con người, không đơn thuần thêm thủ tục sau khi sản phẩm hoàn thành.

### 10.4. Ma trận bằng chứng

| Yêu cầu | Bằng chứng review hoặc kiểm thử | Ai cần xác nhận |
| --- | --- | --- |
| Tenant isolation | Test truy vấn và API với actor tenant khác; kiểm tra điều kiện tại data layer | Chủ sở hữu service/security |
| Mục đích và dữ liệu tối thiểu | Data inventory, mapping trường → mục đích, API schema và test không trả trường thừa | Product/data owner/privacy |
| Quyền truy cập hỗ trợ | Role/attribute policy, test actor không được giao ticket, audit truy cập | Security và operations |
| Retention | Cấu hình TTL, lịch công việc xóa, thử nghiệm xóa và kiểm tra hệ thống liên quan | Data owner và operations |
| Chia sẻ bên thứ ba | Danh sách trường xuất, hợp đồng/thoả thuận áp dụng, cấu hình exporter | Owner tích hợp và privacy |
| Telemetry an toàn | Test canary không rò token/PII trong log, trace, error tracker | Security và SRE |
| Fail securely | Kiểm thử policy engine/collector/deletion worker bị lỗi | Backend và operations |

## 11. Bài tập tình huống: nền tảng học tập muốn tăng tỷ lệ hoàn thành

Một nhóm sản phẩm đề xuất tính năng “nhắc học thông minh” dựa trên lịch sử hoạt động người học. Kiến trúc hiện tại có API học tập, hệ thống phân tích, dashboard cho giáo viên và dịch vụ gửi thông báo.

Đề xuất:

- Thu sự kiện mỗi lần mở bài, dừng video, nhấn xem lại và thời gian hoạt động trên thiết bị.
- Gửi event trực tiếp kèm email cho nhà cung cấp analytics bên ngoài.
- Cho giáo viên xem danh sách học sinh “có nguy cơ bỏ học” dựa trên dữ liệu suy luận.
- Giữ dữ liệu sự kiện không giới hạn để có thể phát triển mô hình trong tương lai.
- Chỉ bổ sung MFA và mã hóa vì nhóm nhận định dữ liệu đã được bảo vệ.

**Nhiệm vụ phân tích:**

1. Chỉ ra các vấn đề security và privacy riêng trong đề xuất.
2. Những trường nào thực sự cần để nhắc học, trường nào nên bỏ hoặc rút gọn?
3. Nên đặt ranh giới kiểm soát ở đâu khi đi từ hệ thống học tập sang analytics/vendor và dashboard?
4. Làm sao giảm thiểu rủi ro của dữ liệu suy luận “nguy cơ bỏ học”?
5. Thiết kế kiểm thử và bằng chứng nào cần hoàn tất trước khi bật tính năng?

### 11.1. Gợi ý giải quyết

**Về security:** kiểm soát xác thực và quyền của giáo viên theo lớp/trường/tenant; xác minh nguồn event; giới hạn quyền và khóa của hệ thống analytics; mã hóa, audit export và phát hiện lạm dụng. MFA giúp giảm chiếm tài khoản nhưng không kiểm soát mọi việc chia sẻ dữ liệu qua pipeline.

**Về privacy:** bắt đầu với mục tiêu “nhắc người học tiếp tục bài”, xem liệu chỉ cần `last_active_day`, `current_course_id` và trạng thái hoàn thành thay vì hành vi từng giây, email và vị trí thiết bị. Nếu không cần vị trí chính xác, đừng thu; nếu không cần email tại analytics, không gửi. Có thể tính toán nhắc học ngay trong service nội bộ rồi chỉ gửi kênh thông báo cần thiết.

**Về trust boundary:** tách luồng nghiệp vụ với luồng phân tích; event schema chỉ cho các trường được duyệt, mapping danh tính lưu ở môi trường có quyền hạn chế. Dashboard phải giới hạn theo quyền giáo viên trên tập học viên, tránh truy vấn hàng loạt/chéo tenant. Vendor chỉ nhận dữ liệu và mục đích đã thỏa thuận.

**Về suy luận nhạy cảm:** “có nguy cơ bỏ học” là kết luận có thể sai và ảnh hưởng đến cách đối xử với người học. Cần xác định ai xem được, dùng cho hành động gì, khi nào cần giải thích hoặc cho phép phản hồi/sửa sai, và đánh giá tác động đối với các nhóm người dùng. Không coi kết quả mô hình là sự thật tuyệt đối.

**Về vận hành:** đặt retention và cách xử lý xóa/điều chỉnh dữ liệu dẫn xuất; kiểm thử analytics không nhận email, quyền giáo viên không xem người học ngoài lớp, quyền mới không mở rộng log, xử lý lỗi khi permission service ngừng hoạt động vẫn từ chối truy cập trái quyền. Các yêu cầu minh bạch/quyền cụ thể phải phản ánh chính sách và pháp luật áp dụng.

## 12. Checklist trước khi triển khai

- [ ] Có sơ đồ luồng dữ liệu ghi rõ nguồn, loại dữ liệu cá nhân, bên nhận và trust boundary.
- [ ] Mỗi trường được thu thập có mục đích, lý do cần thiết và chủ sở hữu xác định.
- [ ] Có cơ sở xử lý/chia sẻ và thông báo phù hợp với chính sách, bối cảnh pháp lý được xác định.
- [ ] Các cấu hình mặc định tránh xử lý/tiết lộ không cần thiết; tính năng tùy chọn có cơ chế phù hợp.
- [ ] Xác thực, phân quyền và cô lập tenant được kiểm tra tại service/data layer; không tin vai trò hoặc mục đích tự khai từ client.
- [ ] API, analytics, telemetry và export chỉ có trường được phép; không ẩn dữ liệu thừa chỉ ở frontend.
- [ ] Quyền của nhân viên hỗ trợ/admin và service account gắn với nhiệm vụ, tenant và loại dữ liệu.
- [ ] Có giới hạn lưu giữ, xóa hoặc hạn chế xử lý ở cache, index, log, backup, data warehouse và vendor khi áp dụng.
- [ ] Rủi ro liên kết, tái nhận diện và dữ liệu suy luận đã được đánh giá theo bối cảnh.
- [ ] Có kiểm thử phân quyền, dữ liệu thừa, schema event, retention và lỗi dependency; lưu bằng chứng kết quả.
- [ ] Có quy trình phản hồi yêu cầu liên quan đến dữ liệu cá nhân và xử lý sự cố theo trách nhiệm được phân công.
- [ ] Review và quyết định rủi ro được ghi nhận trước khi dữ liệu đi vào production hoặc sang mục đích mới.

## 13. Kết luận

**Security giúp bảo vệ dữ liệu và hệ thống; privacy giúp bảo vệ con người trước việc xử lý dữ liệu về họ không phù hợp.** Hai lĩnh vực cần phối hợp nhưng giải quyết những câu hỏi khác nhau. Một hệ thống chống xâm nhập tốt vẫn có thể thu thập quá nhiều hoặc sử dụng sai mục đích; một chính sách quyền riêng tư rõ ràng vẫn có thể thất bại khi API thiếu phân quyền.

Trong Secure Design Principles, cách tiếp cận thực tế là **thiết kế từ data flow và trust boundary**, xác định nhu cầu dữ liệu ngay tại nguồn, áp dụng đặc quyền tối thiểu và mặc định an toàn cho mọi luồng, giới hạn vòng đời, phòng vệ nhiều lớp và kiểm chứng kết quả bằng test. Khi những quyết định này được thể hiện thành kiến trúc, schema, policy và quy trình vận hành, quyền riêng tư trở thành thuộc tính có thể kiểm tra của sản phẩm thay vì chỉ là một tuyên bố.

